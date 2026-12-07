"""Experimental night-economy light (L_NE) and NEI, VIIRS 2014–2025 only. Not official app data.

Definition (project NEI note):
    NTL = L_res + L_road + L_ind + L_NE + ε
    NEI = L_NE / NTL (share)  or  L_NE / area, population (intensity)

What this script does, per 500 m cell and year:
1. NTL = median of monthly VIIRS radiance (CLAUDE.md), after the 0.5 nW/cm²/sr
   background and dropping pixels with cf_cvg < 2 when the raster carries cf_cvg.
2. L_res + L_road: a model of light from population, road density and residential
   area, trained only on pure residential cells (WorldPop density above a threshold,
   no night POI of ANY kind, even with --poi-set strict, no non-NE source). Training
   cells far brighter than the model expects (out-of-fold residual > Q3 + 3*IQR,
   likely unmapped shops) are dropped and the model is refitted. Cells with a
   feature above the training maximum are flagged as extrapolated.
3. L_ind: cells touching industry, ports, airports (and lit orchards in Binh Thuan,
   Long An, Tien Giang) are masked; cells whose centre is at sea are not in the grid.
4. L_NE = residual, only in unmasked cells with night POIs, and only where the
   residual exceeds the out-of-fold 95th percentile of residuals on pure residential
   cells. Everywhere else L_NE = 0.

DMSP is deliberately not used (user decision 06/12/2026): no in-house calibration,
no series crossing 2010 or 2013. COVID comparisons are descriptive, one national
window for every province (user decision), not a validated causal DiD.

Inputs, relative to the repository root:
- data/worldpop/: exactly one population density raster (people/km², NOT counts).
- VIIRS monthly rasters, band 1 radiance, optional band 2 cf_cvg, from EITHER
  * --manifest: manifest_candidates.csv written by backend.data.prepare_demo, i.e. the
    province-clipped images already audited for the app (one image per province-month); or
  * data/ntl/viirs/: national rasters named YYYY-MM, YYYY_MM, YYYYMM or EOG
    "SVDNB_npp_YYYYMMDD-YYYYMMDD_..._cYYYYMMDD...".
  Province images keep pixels that touch the boundary, so neighbours overlap; each
  pixel is taken only from the image of the province its grid cell belongs to.
- research/nei outputs of 01_fetch_data_config.py, GADM boundaries (ma_tinh, ten_tinh).
"""
import argparse
import gc
import importlib.util
import json
from pathlib import Path
import re
import warnings

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
import shapely
from pyproj import Transformer
from scipy.stats import pearsonr, spearmanr
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import KFold

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
_spec = importlib.util.spec_from_file_location("nte_config", HERE / "01_fetch_data_config.py")
_config = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_config)
PROJECT_CONFIG = _config.PROJECT_CONFIG
CRS = PROJECT_CONFIG["CRS"]
AREA_CRS = PROJECT_CONFIG["AREA_CRS"]
NEI_YEARS = PROJECT_CONFIG["NEI_YEARS"]
VIIRS_YEARS = PROJECT_CONFIG["VIIRS_YEARS"]
BACKGROUND = PROJECT_CONFIG["VIIRS_BACKGROUND"]
MIN_CLOUD_FREE_OBS = PROJECT_CONFIG["MIN_CLOUD_FREE_OBS"]
PURE_MIN_POP = PROJECT_CONFIG["PURE_RESIDENTIAL_MIN_POP_DENSITY"]
RESIDUAL_QUANTILE = PROJECT_CONFIG["RESIDUAL_QUANTILE"]
WORLDPOP_DIR = ROOT / "data/worldpop"
VIIRS_DIR = ROOT / "data/ntl/viirs"
VIIRS_SOURCE = VIIRS_DIR  # replaced by a ProvinceManifest with --manifest
OUTPUT_DIR = ROOT / _config.OUTPUT_DIR
BOUNDARIES_PATH = _config.DEFAULT_BOUNDARIES
POI_SET = "all"  # --poi-set; see 01_fetch_data_config._flag_night_pois
FEATURES = ["pop_density", "road_density", "residential_area"]
MASK_COLUMNS = ["has_industrial", "has_port", "has_airport", "has_lit_agriculture"]
MIN_TRAIN_CELLS = 10
TRIM_IQR_K = 3.0  # fix A: drop training cells with OOF residual > Q3 + 3*IQR, then refit
CHECK_PROVINCES = {"01": "Ha Noi", "79": "Ho Chi Minh City"}


# ---------------------------------------------------------------- file names

_CREATION_STAMP = re.compile(r"_c\d{6,14}")
_RANGE = re.compile(r"(?<!\d)(20\d{2})(0[1-9]|1[0-2])(\d{2})-(20\d{2})(0[1-9]|1[0-2])(\d{2})(?!\d)")
_MONTH_SEP = re.compile(r"(?<!\d)(20\d{2})[-_](0[1-9]|1[0-2])(?!\d)")
_MONTH_COMPACT = re.compile(r"(?<!\d)(20\d{2})(0[1-9]|1[0-2])(?!\d)")
_YEAR = re.compile(r"(?:(?<!\d)|(?<=F\d\d))(20\d{2})(?!\d)")


def parse_period(path):
    """(year, month) of a raster from its name; month 0 = annual; None = unknown.

    EOG creation stamps (_cYYYYMM...) are ignored. A YYYYMMDD-YYYYMMDD range is
    monthly when it stays inside one month and annual when it spans Jan–Dec.
    """
    stem = _CREATION_STAMP.sub("", Path(path).name.split(".")[0])
    match = _RANGE.search(stem)
    if match:
        y1, m1, _, y2, m2, _ = (int(g) for g in match.groups())
        if (y1, m1) == (y2, m2):
            return y1, m1
        if y1 == y2 and (m1, m2) == (1, 12):
            return y1, 0
        return None
    for pattern in (_MONTH_SEP, _MONTH_COMPACT):
        found = {(int(y), int(m)) for y, m in pattern.findall(stem)}
        if len(found) == 1:
            return found.pop()
        if len(found) > 1:
            raise ValueError(f"Ambiguous months in raster name: {path}")
    years = {int(y) for y in _YEAR.findall(stem)}
    if len(years) == 1:
        return years.pop(), 0
    if len(years) > 1:
        raise ValueError(f"Ambiguous years in raster name: {path}")
    return None


def raster_files(directory):
    return sorted(p for p in Path(directory).glob("*") if p.suffix.lower() in {".tif", ".tiff"})


class ProvinceManifest:
    """Province-clipped VIIRS images listed by prepare_demo (manifest_candidates.csv)."""

    def __init__(self, rows):
        rows = rows.copy()
        rows["province_code"] = rows["province_code"].astype(str).str.zfill(2)
        rows["year"] = rows["year"].astype(int)
        rows["month"] = pd.to_numeric(rows["month"], errors="coerce").fillna(0).astype(int)
        duplicated = rows.duplicated(["province_code", "year", "month"], keep=False)
        if duplicated.any():
            raise ValueError("Several images for one province-month: "
                             + ", ".join(rows.loc[duplicated, "path"].astype(str).head(6)))
        self.rows = rows

    @classmethod
    def from_csv(cls, path):
        rows = pd.read_csv(path, dtype=str, keep_default_na=False)
        missing = {"province_code", "year", "month", "source", "path"} - set(rows)
        if missing:
            raise ValueError(f"{path} lacks columns {sorted(missing)}")
        return cls(rows[rows["source"].str.upper() == "VIIRS"])

    def _group(self, rows):
        return [(Path(p), code) for p, code in zip(rows["path"], rows["province_code"])]

    def months(self, lower, upper):
        rows = self.rows[self.rows["month"] > 0]
        keys = rows["year"] * 100 + rows["month"]
        rows = rows[(keys >= lower) & (keys <= upper)]
        return [self._group(group) for _, group in rows.groupby(["year", "month"], sort=True)]

    def annual(self, year):
        rows = self.rows[(self.rows["year"] == year) & (self.rows["month"] == 0)]
        return [self._group(rows)] if len(rows) else []


def monthly_files(source, start, end):
    """Images per month in [start, end]: a list of groups, one group per month.

    A group is a list of (path, province_code); province_code is None for a
    national raster.
    """
    lower, upper = int(start.replace("-", "")), int(end.replace("-", ""))
    if isinstance(source, ProvinceManifest):
        return source.months(lower, upper)
    selected = {}
    for path in raster_files(source):
        period = parse_period(path)
        if period is None or period[1] == 0:
            continue
        key = period[0] * 100 + period[1]
        if lower <= key <= upper:
            if key in selected:
                raise ValueError(f"Multiple national rasters for month {key}")
            selected[key] = path
    return [[(selected[k], None)] for k in sorted(selected)]


def annual_files(source, year):
    if isinstance(source, ProvinceManifest):
        return source.annual(year)
    return [[(p, None)] for p in raster_files(source) if parse_period(p) == (year, 0)]


# ---------------------------------------------------------------- grid

def grid_geometry(grid):
    """(x0, y0, size) of the regular grid the cells were cut from."""
    first = grid.iloc[0]
    minx, miny, maxx, _ = first.geometry.bounds
    size = maxx - minx
    return minx - first["col"] * size, miny - first["row"] * size, size


def create_grid(bounds, cell_size, crs, prefix, origin=None):
    """All cells of a regular grid inside bounds, aligned on origin (default: bounds)."""
    x0, y0 = origin if origin is not None else bounds[:2]
    minx, miny, maxx, maxy = bounds
    c0, c1 = int(np.floor((minx - x0) / cell_size)), int(np.ceil((maxx - x0) / cell_size))
    r0, r1 = int(np.floor((miny - y0) / cell_size)), int(np.ceil((maxy - y0) / cell_size))
    cols, rows = np.meshgrid(np.arange(c0, c1), np.arange(r0, r1), indexing="ij")
    cols, rows = cols.ravel(), rows.ravel()
    xs, ys = x0 + cols * cell_size, y0 + rows * cell_size
    ids = np.char.add(np.char.add(f"{prefix}_", cols.astype(str)), np.char.add("_", rows.astype(str)))
    return gpd.GeoDataFrame({"grid_id": ids, "col": cols, "row": rows},
                            geometry=shapely.box(xs, ys, xs + cell_size, ys + cell_size), crs=crs)


def create_land_grid(boundaries, cell_size, crs, prefix):
    """Cells around each land polygon only, not the whole bounding box (islands far
    offshore would otherwise add millions of empty cells)."""
    projected = boundaries.to_crs(crs)
    total = projected.total_bounds
    origin = (np.floor(total[0] / cell_size) * cell_size, np.floor(total[1] / cell_size) * cell_size)
    parts = projected.geometry.explode(index_parts=False)
    pieces = [create_grid(part.bounds, cell_size, crs, prefix, origin) for part in parts if not part.is_empty]
    grid = pd.concat(pieces, ignore_index=True).drop_duplicates("grid_id").reset_index(drop=True)
    return gpd.GeoDataFrame(grid, geometry="geometry", crs=crs)


def assign_province_to_grid(grid, boundaries):
    """Keep cells whose centre is inside a province (sea-centred cells are dropped).

    Adds inside_fraction and edge_cell: cells partly outside Vietnam's land polygons
    (coast or national border) are flagged for separate checks (boat light blooms
    into coastal cells).
    """
    boundaries = boundaries.to_crs(grid.crs)
    keep = [c for c in ("province_code", "province") if c in boundaries]
    centres = gpd.GeoDataFrame(grid[["grid_id"]], geometry=grid.geometry.centroid, crs=grid.crs)
    joined = gpd.sjoin(centres, boundaries[keep + ["geometry"]], how="inner", predicate="intersects")
    joined = joined.sort_values(keep).drop_duplicates("grid_id").set_index("grid_id")
    result = grid[grid["grid_id"].isin(joined.index)].copy()
    for column in keep:
        result[column] = result["grid_id"].map(joined[column])
    land = shapely.union_all(boundaries.geometry.to_numpy())
    result = result.reset_index(drop=True)
    edge = np.zeros(len(result), dtype=bool)
    edge[result.sindex.query(land.boundary, predicate="intersects")] = True
    fraction = np.ones(len(result))
    if edge.any():
        cells = result.geometry.to_numpy()[edge]
        fraction[edge] = shapely.area(shapely.intersection(cells, land)) / shapely.area(cells)
    result["inside_fraction"] = fraction
    result["edge_cell"] = fraction < 0.999
    return result.reset_index(drop=True)


# ---------------------------------------------------------------- rasters

_PIXEL_CACHE = {}
_PIXEL_CACHE_SIZE = 256  # 63 province image footprints, reused every month


def _pixel_cell_index(grid, crs, transform, shape):
    """Cell index (or -1) for each pixel centre; cached per raster geometry."""
    x0, y0, size = grid_geometry(grid)
    key = (id(grid), len(grid), x0, y0, size, str(crs), tuple(transform)[:6], shape)
    if key in _PIXEL_CACHE:
        return _PIXEL_CACHE[key]
    rows, cols = np.indices(shape)
    px = transform.c + (cols + 0.5) * transform.a + (rows + 0.5) * transform.b
    py = transform.f + (cols + 0.5) * transform.d + (rows + 0.5) * transform.e
    if crs is None:
        raise ValueError("Raster missing CRS")
    if rasterio.crs.CRS.from_user_input(crs) != rasterio.crs.CRS.from_user_input(grid.crs):
        px, py = Transformer.from_crs(crs, grid.crs, always_xy=True).transform(px, py)
    gcol = np.floor((np.asarray(px) - x0) / size).astype(np.int64).ravel()
    grow = np.floor((np.asarray(py) - y0) / size).astype(np.int64).ravel()
    lookup = pd.Series(np.arange(len(grid)), index=pd.MultiIndex.from_arrays([grid["col"], grid["row"]]))
    index = lookup.reindex(pd.MultiIndex.from_arrays([gcol, grow])).fillna(-1).to_numpy(np.int64)
    if len(_PIXEL_CACHE) >= _PIXEL_CACHE_SIZE:
        _PIXEL_CACHE.pop(next(iter(_PIXEL_CACHE)))
    _PIXEL_CACHE[key] = index
    return index


def read_radiance(path, background=0.0, min_cloud_free=None):
    """Band 1 radiance as float with NaN for NoData, background set to 0, and cloudy
    pixels (band "cf_cvg" below min_cloud_free) set to NaN. Returns (array, src meta, cloud_filtered)."""
    with rasterio.open(path) as src:
        values = src.read(1, masked=True).astype("float64").filled(np.nan)
        cloud_filtered = False
        if min_cloud_free is not None and src.count >= 2 and (src.descriptions[1] or "").lower() == "cf_cvg":
            cloud = src.read(2, masked=True).astype("float64").filled(np.nan)
            values[~(cloud >= min_cloud_free)] = np.nan
            cloud_filtered = True
        meta = (src.crs, src.transform, (src.height, src.width))
    values[values < 0] = np.nan
    if background:
        values[values < background] = 0.0
    return values, meta, cloud_filtered


def cell_means(grid, image, background=0.0, min_cloud_free=None, fill_value=np.nan):
    """Mean of valid pixel centres per cell (NaN = no valid pixel, not darkness).

    image is a path or a group [(path, province_code), ...]. With a province code,
    only pixels falling in cells of that province are used, so pixels shared by
    neighbouring province images are counted once.
    """
    group = [(image, None)] if isinstance(image, (str, Path)) else list(image)
    total = np.zeros(len(grid))
    count = np.zeros(len(grid), dtype=np.int64)
    codes = grid["province_code"].astype(str).to_numpy() if "province_code" in grid else None
    for path, code in group:
        values, (crs, transform, shape), _ = read_radiance(path, background, min_cloud_free)
        index = _pixel_cell_index(grid, crs, transform, shape)
        flat = values.ravel()
        ok = (index >= 0) & np.isfinite(flat)
        if code is not None:
            if codes is None:
                raise ValueError("Province images need a grid with province_code")
            ok[ok] = codes[index[ok]] == str(code).zfill(2)
        total += np.bincount(index[ok], weights=flat[ok], minlength=len(grid))
        count += np.bincount(index[ok], minlength=len(grid))
    means = np.divide(total, count, out=np.full(len(grid), np.nan), where=count > 0)
    return np.where(np.isfinite(means), means, fill_value)


def sample_at_centroids(grid, path):
    """Raster value under each cell centre (for rasters coarser than the grid,
    e.g. 1 km WorldPop on 500 m cells, where most cells hold no pixel centre)."""
    with rasterio.open(path) as src:
        centres = grid.geometry.centroid.to_crs(src.crs)
        values = np.array([v[0] for v in src.sample(zip(centres.x, centres.y), masked=True)
                           ], dtype=object)
        nodata = src.nodata
    out = np.array([np.nan if (v is np.ma.masked or v is None) else float(v) for v in values])
    if nodata is not None:
        out[out == nodata] = np.nan
    out[out < 0] = np.nan
    return out


def population_density(grid, path):
    """WorldPop density per cell: mean of pixel centres, else the pixel under the
    cell centre; 0 only where WorldPop itself has no data."""
    values = cell_means(grid, path)
    missing = ~np.isfinite(values)
    if missing.any():
        values[missing] = sample_at_centroids(grid[missing], path)
    return np.nan_to_num(values, nan=0.0)


def viirs_cell_means(grid, image):
    return cell_means(grid, image, background=BACKGROUND, min_cloud_free=MIN_CLOUD_FREE_OBS)


def stack_months(grid, groups):
    """(cells × months) array of monthly cell means; one group of images per month."""
    if not groups:
        return np.full((len(grid), 0), np.nan)
    return np.column_stack([viirs_cell_means(grid, group) for group in groups])


def annual_values(grid, source, year):
    """Annual NTL per cell = median of observed months (CLAUDE.md: ntl_annual).

    An annual raster is used only when the year has no monthly raster at all.
    Returns (values, n_months_valid_per_cell).
    """
    months = monthly_files(source, f"{year}-01", f"{year}-12")
    if months:
        if len(months) != 12:
            print(f"[WARN] {year}: {len(months)}/12 monthly rasters")
        stacked = stack_months(grid, months)
        valid = np.isfinite(stacked).sum(axis=1)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)  # all-NaN cells
            median = np.nanmedian(stacked, axis=1)
        return np.where(valid > 0, median, np.nan), valid
    annual = annual_files(source, year)
    if len(annual) > 1:
        raise ValueError(f"Ambiguous annual national rasters for {year}: {annual}")
    if annual:
        print(f"[WARN] {year}: no monthly raster, using {len(annual[0])} annual image(s)")
        values = viirs_cell_means(grid, annual[0])
        return values, np.where(np.isfinite(values), 12, 0)
    return np.full(len(grid), np.nan), np.zeros(len(grid), dtype=int)


# ---------------------------------------------------------------- features

def _poi_counts(result, pois):
    """Points per cell; a POI on a cell edge is counted once."""
    if pois.empty:
        return pd.Series(0.0, index=result.index)
    points = pois.to_crs(result.crs).reset_index(drop=True)[["geometry"]].copy()
    points.geometry = points.geometry.representative_point()
    joined = gpd.sjoin(result[["grid_id", "geometry"]], points, how="inner", predicate="intersects")
    joined = joined.sort_values("grid_id").drop_duplicates("index_right")
    return result["grid_id"].map(joined.groupby("grid_id").size()).fillna(0).astype(float)


def compute_grid_poi_features(grid, night_pois, baseline_pois, cell_size_m, all_pois=None):
    """POI and land-use features per cell.

    night_pois  set that allows L_NE in a cell (--poi-set)
    all_pois    every non-closed night POI (set "all"); a cell holding any of them
                is never used to train the L_res+L_road model, even when L_NE is
                restricted to the strict set (fix A). Defaults to night_pois.
    """
    result = grid.copy()
    area_km2 = (cell_size_m / 1000) ** 2
    night = night_pois.to_crs(grid.crs).reset_index(drop=True).copy()
    baseline = baseline_pois.to_crs(grid.crs).reset_index(drop=True)
    for column in _config.TAG_COLUMNS:
        if column not in baseline:
            baseline[column] = None
    night.geometry = night.geometry.representative_point()

    def counts(features):
        if features.empty:
            return np.zeros(len(result))
        joined = gpd.sjoin(result[["grid_id", "geometry"]], features[["geometry"]],
                           how="inner", predicate="intersects")
        return result["grid_id"].map(joined.groupby("grid_id").size()).fillna(0).to_numpy()

    def selected(selection):
        if baseline.empty:
            return baseline
        return baseline[baseline.apply(lambda row: _config._matches(row, selection), axis=1)]

    if night.empty:
        result["night_poi_count"] = 0.0
    else:
        joined = gpd.sjoin(result[["grid_id", "geometry"]], night[["geometry"]],
                           how="inner", predicate="intersects")
        # A POI on a cell edge is counted once.
        joined = joined.sort_values("grid_id").drop_duplicates("index_right")
        result["night_poi_count"] = result["grid_id"].map(joined.groupby("grid_id").size()).fillna(0)
    result["night_poi_density"] = result["night_poi_count"] / area_km2
    result["any_poi_count"] = (result["night_poi_count"] if all_pois is None
                               else _poi_counts(result, all_pois))
    residential = selected(_config.RESIDENTIAL_TAGS)
    roads = selected(_config.ROAD_TAGS)
    result["residential_count"] = counts(residential)
    for name, sources in _config.NON_NE_SOURCES.items():
        result[f"has_{name}"] = counts(selected(sources)) > 0
    if "province_code" in result:
        result["has_lit_agriculture"] &= result["province_code"].isin(_config.LIT_AGRICULTURE_PROVINCES)
    else:
        print("[WARN] grid has no province_code; lit-agriculture mask disabled")
        result["has_lit_agriculture"] = False
    result["masked_non_ne"] = result[MASK_COLUMNS].any(axis=1)
    for name, features, measure in [("road_density", roads, "length"),
                                     ("residential_area", residential, "area")]:
        result[name] = measure_in_cells(result, features, measure)
        if name == "road_density":
            result[name] /= 1000 * area_km2  # km of road per km²
    return result


LINE_TYPES = {"LineString", "LinearRing"}
POLYGON_TYPES = {"Polygon"}


def measure_in_cells(grid, features, measure):
    """Total line length or polygon area of features inside each cell (map units).

    OSM features clipped to provinces mix LineString, MultiLineString, Polygon,
    Point and GeometryCollection; they are split into single parts and only the
    relevant family is measured (geopandas.overlay refuses mixed types).
    """
    if features.empty:
        return np.zeros(len(grid))
    parts = features.geometry.explode(index_parts=False)
    parts = parts[~parts.is_empty & parts.geom_type.isin(LINE_TYPES if measure == "length" else POLYGON_TYPES)]
    if parts.empty:
        return np.zeros(len(grid))
    shapes = parts.to_numpy()
    cells = grid.geometry.to_numpy()
    feature_idx, cell_idx = grid.sindex.query(shapes, predicate="intersects")
    pieces = shapely.intersection(shapes[feature_idx], cells[cell_idx])
    values = shapely.length(pieces) if measure == "length" else shapely.area(pieces)
    return np.bincount(cell_idx, weights=values, minlength=len(grid))


def pure_residential(grid):
    """Cells that light up only from homes and streets: populated, no night POI of
    ANY kind (any_poi_count: the whole "all" set, not only the --poi-set in use),
    no industry/port/airport/lit orchard."""
    poi_count = grid["any_poi_count"] if "any_poi_count" in grid else grid["night_poi_count"]
    return ((grid["pop_density"] >= PURE_MIN_POP) & (poi_count == 0)
            & ~grid["masked_non_ne"].astype(bool))


def _oof_residuals(x, y, model_type):
    oof = np.full(len(y), np.nan)
    for fit_idx, test_idx in KFold(5, shuffle=True, random_state=42).split(x):
        oof[test_idx] = _model(model_type).fit(x[fit_idx], y[fit_idx]).predict(x[test_idx])
    return y - oof


def trim_outliers(residual, k=TRIM_IQR_K):
    """True for training cells whose out-of-fold residual is far above the rest
    (> Q3 + k*IQR): bright cells with no mapped POI, most likely unmapped shops or
    workshops. Only the high side is trimmed; dark cells are not night economy."""
    q1, q3 = np.quantile(residual, [0.25, 0.75])
    return residual > q3 + k * (q3 - q1)


# ---------------------------------------------------------------- residual model

def _model(model_type):
    if model_type == "ols":
        return LinearRegression()
    return RandomForestRegressor(n_estimators=100, max_depth=12, random_state=42, n_jobs=-1)


def spatial_residual(grid, years, prefix, model_type="rf", quantile=RESIDUAL_QUANTILE):
    """Estimate L_res+L_road and L_NE per cell and year.

    Columns added per year:
      l_res_road_Y   model prediction (homes + street lighting)
      l_ne_Y         night-economy light (see module docstring); 0 outside NE cells
      l_ne_unmasked_Y  same rule without the non-NE mask (before/after comparison)
      l_ne_legacy_Y  old rule max(0, residual) in every cell (shows the inflation)
      extrapolated_Y a feature above the training maximum (model is extrapolating)
    Diagnostics are returned in grid.attrs["residual_diagnostics"].
    """
    if model_type not in {"rf", "ols"}:
        raise ValueError("model_type must be rf or ols")
    features = grid[FEATURES].replace([np.inf, -np.inf], np.nan).fillna(0).to_numpy(dtype=float)
    pure = pure_residential(grid).to_numpy()
    poi = (grid["night_poi_count"] > 0).to_numpy()
    masked = grid["masked_non_ne"].astype(bool).to_numpy()
    diagnostics = []
    for year in years:
        actual = grid[f"{prefix}_{year}"].to_numpy(dtype=float)
        valid = np.isfinite(actual) & (actual >= 0)
        train = pure & valid
        for column in ("l_res_road", "l_ne", "l_ne_unmasked", "l_ne_legacy"):
            grid[f"{column}_{year}"] = np.nan
        grid[f"extrapolated_{year}"] = False
        row = {"year": year, "train_cells": int(train.sum())}
        if "province_code" in grid:
            row["train_cells_by_province"] = (grid.loc[train, "province_code"].value_counts().sort_index().to_dict())
        if train.sum() < MIN_TRAIN_CELLS:
            print(f"[WARN] {year}: {train.sum()} pure residential cells (< {MIN_TRAIN_CELLS}); residual unavailable")
            diagnostics.append(row)
            continue
        # Fix A: cells with no mapped POI can still hold unmapped commercial light.
        # First pass flags training cells far brighter than the model expects;
        # they are removed and everything below is recomputed without them.
        outliers = trim_outliers(_oof_residuals(features[train], actual[train], model_type))
        trimmed = train.copy()
        trimmed[np.flatnonzero(train)[outliers]] = False
        row["trimmed_cells"] = int(outliers.sum())
        row["train_cells_after_trim"] = int(trimmed.sum())
        if "province_code" in grid:
            row["train_cells_by_province"] = (grid.loc[trimmed, "province_code"].value_counts().sort_index().to_dict())
        train = trimmed
        x_train, y_train = features[train], actual[train]
        oof_residual = _oof_residuals(x_train, y_train, model_type)
        threshold = float(np.quantile(oof_residual, quantile))
        ss_tot = float(((y_train - y_train.mean()) ** 2).sum())
        row.update({"oof_r2": 1 - float((oof_residual ** 2).sum()) / ss_tot if ss_tot > 0 else np.nan,
                    "oof_rmse": float(np.sqrt((oof_residual ** 2).mean())),
                    "residual_threshold": threshold, "quantile": quantile, "model": model_type})
        model = _model(model_type).fit(x_train, y_train)
        predicted = np.maximum(0, model.predict(features))
        residual = actual - predicted
        significant = valid & poi & (residual > threshold)
        # Fix B: only values ABOVE the training maximum are extrapolation that can
        # bias L_res+L_road; sparse cells below PURE_MIN_POP are expected and only
        # get a small prediction.
        extrapolated = (features > x_train.max(axis=0)).any(axis=1)
        grid[f"l_res_road_{year}"] = np.where(valid, predicted, np.nan)
        grid[f"l_ne_{year}"] = np.where(valid, np.where(significant & ~masked, residual, 0.0), np.nan)
        grid[f"l_ne_unmasked_{year}"] = np.where(valid, np.where(significant, residual, 0.0), np.nan)
        grid[f"l_ne_legacy_{year}"] = np.where(valid, np.maximum(0, residual), np.nan)
        grid[f"extrapolated_{year}"] = extrapolated & valid
        row["extrapolated_cells"] = int((extrapolated & valid).sum())
        row["extrapolated_poi_cells"] = int((extrapolated & valid & poi).sum())
        row["ne_cells"] = int((significant & ~masked).sum())
        diagnostics.append(row)
    grid.attrs["residual_diagnostics"] = diagnostics
    return grid


def step2_spatial_residual_model(g2, model_type="rf"):
    g2 = spatial_residual(g2, NEI_YEARS, "ntl_viirs", model_type)
    gc.collect()
    return g2


# ---------------------------------------------------------------- COVID

def _period_mean(grid, period):
    paths = monthly_files(VIIRS_SOURCE, period["start"], period["end"])
    stacked = stack_months(grid, paths)
    valid = np.isfinite(stacked).sum(axis=1)
    total = np.nansum(stacked, axis=1) if stacked.size else np.zeros(len(grid))
    return np.divide(total, valid, out=np.full(len(grid), np.nan), where=valid > 0), valid, len(paths)


def step3_covid_natural_experiment(grid):
    """Excess RELATIVE decline of night-POI cells over pure residential cells.

    One national lockdown window for every province (user decision); the baseline is
    the same calendar months of 2019. Months/pixels with cf_cvg < 2 are dropped.
    """
    base, base_valid, base_files = _period_mean(grid, PROJECT_CONFIG["COVID_BASELINE"])
    lock, lock_valid, lock_files = _period_mean(grid, PROJECT_CONFIG["COVID_LOCKDOWN"])
    if base_files == 0 or lock_files == 0:
        raise ValueError("Monthly observations required in both COVID periods; no annual fallback")
    print(f"COVID rasters: baseline={base_files}, lockdown={lock_files}")
    grid["ntl_baseline_covid"], grid["ntl_lockdown"] = base, lock
    grid["covid_baseline_months"], grid["covid_lockdown_months"] = base_valid, lock_valid
    with np.errstate(divide="ignore", invalid="ignore"):
        grid["decline_pct"] = np.where(base > 0, (base - lock) / base * 100, np.nan)
    valid = np.isfinite(grid["decline_pct"])
    eligible = valid & (grid["night_poi_density"] > 0) & ~grid["masked_non_ne"].astype(bool)
    positive = grid.loc[eligible, "night_poi_density"]
    cutoff = positive.quantile(0.8) if len(positive) else np.inf
    treatment = eligible & (grid["night_poi_density"] >= cutoff)
    control = valid & pure_residential(grid)
    if not treatment.any() or not control.any():
        raise ValueError("Observed Treatment and Control cells are both required")
    grid["did_group"] = np.where(treatment, "Treatment", np.where(control, "Control", "Other"))
    control_mean = grid.loc[control, "decline_pct"].mean()
    # Signed excess decline in percentage points; negative effects are kept.
    grid["l_ne_covid"] = np.where(treatment, grid["decline_pct"] - control_mean, np.nan)
    rows = []
    for name, mask in [("Treatment", treatment), ("Control", control)]:
        rows.append({"group": name, "n_cells": int(mask.sum()),
                     "mean_ntl_baseline_covid": grid.loc[mask, "ntl_baseline_covid"].mean(),
                     "mean_ntl_lockdown": grid.loc[mask, "ntl_lockdown"].mean(),
                     "mean_decline_pct": grid.loc[mask, "decline_pct"].mean(),
                     "excess_decline_pp": grid.loc[mask, "decline_pct"].mean() - control_mean,
                     "baseline_period": "{start}..{end}".format(**PROJECT_CONFIG["COVID_BASELINE"]),
                     "lockdown_period": "{start}..{end}".format(**PROJECT_CONFIG["COVID_LOCKDOWN"]),
                     "baseline_rasters": base_files, "lockdown_rasters": lock_files,
                     "interpretation": "Descriptive difference in relative declines, one national window; "
                                       "not a validated causal DiD (parallel trends untested)"})
    months = None
    if "province_code" in grid:
        months = grid.groupby("province_code")[["covid_baseline_months", "covid_lockdown_months"]].mean().reset_index()
    gc.collect()
    return grid, pd.DataFrame(rows), months


def covid_correlation(grid, year=2021):
    """Correlate RELATIVE quantities, and partial out brightness, so that bright
    cells do not create a correlation by scale alone."""
    share = grid[f"l_ne_{year}"] / grid[f"ntl_viirs_{year}"].where(grid[f"ntl_viirs_{year}"] > 0)
    mask = (grid["did_group"] == "Treatment") & np.isfinite(share) & np.isfinite(grid["l_ne_covid"])
    out = {"n_pairs": int(mask.sum()), "pearson_r_share": np.nan,
           "spearman_rho_share": np.nan, "partial_r_given_log_ntl": np.nan}
    x, y = share[mask].to_numpy(), grid.loc[mask, "l_ne_covid"].to_numpy()
    if len(x) < 3 or np.allclose(x, x[0]) or np.allclose(y, y[0]):
        print("[WARN] Correlation unavailable: insufficient paired cells or zero variance")
        return out
    out["pearson_r_share"] = float(pearsonr(x, y).statistic)
    out["spearman_rho_share"] = float(spearmanr(x, y).statistic)
    control = np.log1p(grid.loc[mask, "ntl_baseline_covid"].to_numpy()).reshape(-1, 1)
    rx = x - LinearRegression().fit(control, x).predict(control)
    ry = y - LinearRegression().fit(control, y).predict(control)
    if rx.std() > 0 and ry.std() > 0:
        out["partial_r_given_log_ntl"] = float(pearsonr(rx, ry).statistic)
    return out


# ---------------------------------------------------------------- aggregation

def province_areas(boundaries):
    """Natural area per province in EPSG:6933 (CLAUDE.md)."""
    frame = boundaries.to_crs(AREA_CRS)
    return pd.Series(frame.geometry.area.to_numpy() / 1e6, index=frame["province_code"].to_numpy())


def aggregate_province_yearly(grid, years, prefix, source, areas=None, cell_size_m=500):
    """One row per province_code + year (month = 0). NEI = sum L_NE / sum NTL."""
    cell_km2 = (cell_size_m / 1000) ** 2
    rows = []
    for year in years:
        ntl = f"{prefix}_{year}"
        valid = np.isfinite(grid[ntl]) & np.isfinite(grid[f"l_ne_{year}"])
        frame = grid.loc[valid].assign(
            population=grid.loc[valid, "pop_density"] * cell_km2,
            poi_cell=grid.loc[valid, "night_poi_count"] > 0)
        sums = {"ntl_sum": (ntl, "sum"), "l_ne": (f"l_ne_{year}", "sum"),
                "l_ne_unmasked": (f"l_ne_unmasked_{year}", "sum"),
                "l_ne_legacy": (f"l_ne_legacy_{year}", "sum"),
                "l_res_road": (f"l_res_road_{year}", "sum"),
                "population": ("population", "sum"), "n_cells": (ntl, "size"),
                "n_poi_cells": ("poi_cell", "sum"), "n_masked_cells": ("masked_non_ne", "sum"),
                "n_edge_cells": ("edge_cell", "sum"),
                "n_extrapolated_cells": (f"extrapolated_{year}", "sum")}
        if f"n_months_{year}" in frame:
            sums["mean_months_used"] = (f"n_months_{year}", "mean")
        grouped = frame.groupby(["province_code", "province"]).agg(**sums).reset_index()
        ntl_sum = grouped["ntl_sum"].where(grouped["ntl_sum"] > 0)
        grouped["nei"] = grouped["l_ne"] / ntl_sum
        grouped["nei_unmasked"] = grouped["l_ne_unmasked"] / ntl_sum
        grouped["nei_legacy"] = grouped["l_ne_legacy"] / ntl_sum
        if areas is not None:
            grouped["area_km2"] = grouped["province_code"].map(areas)
            grouped["l_ne_density"] = grouped["l_ne"] / grouped["area_km2"]
        grouped["l_ne_per_1k_pop"] = grouped["l_ne"] / grouped["population"].where(grouped["population"] > 0) * 1000
        grouped["year"], grouped["month"], grouped["period"] = year, 0, str(year)
        grouped["frequency"], grouped["source"] = "annual", source
        rows.append(grouped)
    return pd.concat(rows, ignore_index=True)


def mask_comparison(final):
    """NEI before and after masking non-NE light; flags large drops in Ha Noi / HCMC."""
    table = final[["province_code", "province", "year", "nei_unmasked", "nei"]].copy()
    table["nei_change_pct"] = (table["nei"] - table["nei_unmasked"]) / table["nei_unmasked"].where(table["nei_unmasked"] > 0) * 100
    warnings_ = []
    for code, name in CHECK_PROVINCES.items():
        drop = table.loc[table["province_code"] == code, "nei_change_pct"]
        if len(drop) and drop.mean() < -50:
            warnings_.append(f"{name}: masking lowers NEI by {-drop.mean():.0f}% on average — review masks before changing tier")
    for message in warnings_:
        print(f"[WARN] {message}")
    return table, warnings_


# ---------------------------------------------------------------- outputs

def plot_results(final, did):
    colors = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4"]
    styles = ["-", "--", "-.", ":", (0, (3, 1, 1, 1))]
    if not final.empty and final["nei"].notna().any():
        top = sorted(final.groupby("province")["nei"].mean().nlargest(5).index)
        fig, ax = plt.subplots(figsize=(12, 6), layout="constrained")
        for i, province in enumerate(top):
            series = final[final["province"] == province].set_index("year")["nei"].reindex(NEI_YEARS)
            ax.plot(series, label=province, color=colors[i], linestyle=styles[i], marker="o", markersize=8, linewidth=2)
        ax.set(title="Experimental NEI (VIIRS) — top 5 provinces by mean NEI",
               xlabel="Year", ylabel="NEI (night-economy light / NTL)", ylim=(0, 1.05))
        ax.grid(axis="y", color="#e0e0df", linewidth=0.5)
        ax.legend(loc="upper left", bbox_to_anchor=(1, 1))
        fig.savefig(OUTPUT_DIR / f"nei_trend_top5_provinces_{NEI_YEARS[0]}_{NEI_YEARS[-1]}.png", dpi=160)
        plt.close(fig)
    fig, ax = plt.subplots(figsize=(9, 5), layout="constrained")
    bars = ax.bar(did["group"], did["mean_decline_pct"], color=colors[:2], width=0.45, label=did["group"].tolist())
    for bar, hatch in zip(bars, ["/", "\\"]):
        bar.set_hatch(hatch)
    ax.bar_label(bars, fmt="%.3g", padding=5)
    ax.axhline(0, color="#52514e", linewidth=0.7)
    ax.set(title="COVID-period relative decline — Treatment vs Control",
           ylabel="Mean decline vs same months 2019 (%)")
    ax.legend()
    fig.savefig(OUTPUT_DIR / "did_covid_treatment_vs_control.png", dpi=160)
    plt.close(fig)


def step4_validate_and_export(g2, did, covid_months=None, areas=None):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    correlation = covid_correlation(g2) if {"l_ne_2021", "did_group", "l_ne_covid"} <= set(g2) else {}
    for key, value in correlation.items():
        did[key] = value
    final = aggregate_province_yearly(g2, NEI_YEARS, "ntl_viirs", "VIIRS", areas).sort_values(["province_code", "year"])
    final["poi_set"] = POI_SET
    final["research_status"] = "EXPERIMENTAL_NOT_OFFICIAL_APP_DATA"
    final["series_warning"] = "VIIRS only; static reference OSM/WorldPop; grid-scale boundary approximation"
    comparison, warnings_ = mask_comparison(final)
    final.to_csv(OUTPUT_DIR / "final_nei_province_yearly.csv", index=False, encoding="utf-8-sig")
    comparison.to_csv(OUTPUT_DIR / "nei_mask_comparison.csv", index=False, encoding="utf-8-sig")
    did.to_csv(OUTPUT_DIR / "did_covid_results.csv", index=False, encoding="utf-8-sig")
    if covid_months is not None:
        covid_months.to_csv(OUTPUT_DIR / "covid_months_by_province.csv", index=False, encoding="utf-8-sig")
    diagnostics = g2.attrs.get("residual_diagnostics", [])
    metadata = {
        "years": NEI_YEARS, "source": "VIIRS only (no DMSP, no in-house calibration)",
        "annual_value": "median of monthly cell means", "background_threshold": BACKGROUND,
        "cloud_filter": f"pixels with cf_cvg < {MIN_CLOUD_FREE_OBS} dropped when band 2 is cf_cvg",
        "pure_residential": (f"pop_density >= {PURE_MIN_POP}/km², no night POI of any kind (set all), not masked; "
                             f"training cells with OOF residual > Q3 + {TRIM_IQR_K:g}*IQR trimmed, model refitted"),
        "extrapolated": "a feature above the training maximum",
        "l_res_road": "model of homes + street light from " + ", ".join(FEATURES),
        "poi_set": POI_SET,
        "l_ne_rule": f"residual > out-of-fold q{RESIDUAL_QUANTILE:g} threshold, only in unmasked night-POI cells; else 0",
        "masks": {name: tags for name, tags in _config.NON_NE_SOURCES.items()},
        "lit_agriculture_provinces": sorted(_config.LIT_AGRICULTURE_PROVINCES),
        "sea": "cells centred at sea are excluded; edge_cell flags coast/border cells",
        "covid": {"baseline": PROJECT_CONFIG["COVID_BASELINE"], "lockdown": PROJECT_CONFIG["COVID_LOCKDOWN"],
                  "window": "one national window for all provinces (user decision)"},
        "covariates": "Static reference WorldPop density and current OSM, not historical covariates",
        "residual_diagnostics": diagnostics, "correlation": correlation, "warnings": warnings_,
    }
    (OUTPUT_DIR / "nei_experimental_metadata.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False, default=float), encoding="utf-8")
    plot_results(final, did)
    gc.collect()
    return final, did


# ---------------------------------------------------------------- official table

OFFICIAL_POI_SET = "strict"   # user decision 07/12/2026
OFFICIAL_MODEL = "ols"
OFFICIAL_CSV = ROOT / "data_processed" / "nei_annual.csv"
OFFICIAL_METADATA = ROOT / "data_processed" / "metadata" / "nei_method.json"
OFFICIAL_MONTHLY_CSV = ROOT / "data_processed" / "nei_monthly.csv"
OFFICIAL_MONTHLY_METADATA = ROOT / "data_processed" / "metadata" / "nei_monthly_method.json"
# Exactly these columns reach the app (docs/PROMPT_DUA_NEI_CHINH_THUC.md, phần 2).
# The denominator (sum of 500 m cell NTL) is NOT one of them: the app shows sol only.
OFFICIAL_COLUMNS = ["province_code", "province_name", "year", "month", "period", "frequency",
                    "source", "area_km2", "l_res_road", "l_ne", "nei_pct"]


def official_table(final, expected_provinces, years):
    """Experimental province-year table -> the 11-column official nei_annual table.

    Refuses (ValueError) instead of writing a partial or inconsistent table.
    """
    final = final.copy()
    final["province_code"] = final["province_code"].astype(str).str.zfill(2)
    problems = []
    expected = {(code, year) for code in expected_provinces for year in years}
    present = set(zip(final["province_code"], final["year"].astype(int)))
    if final.duplicated(["province_code", "year"]).any():
        problems.append("duplicate province_code + year")
    if present != expected:
        missing, extra = sorted(expected - present), sorted(present - expected)
        problems.append(f"rows missing {missing[:5]}{'…' if len(missing) > 5 else ''}, unexpected {extra[:5]}")
    for column in ("l_ne", "l_res_road", "ntl_sum", "nei"):
        if final[column].isna().any():
            problems.append(f"{column} is empty in {int(final[column].isna().sum())} rows")
    if (final["l_ne"] < 0).any() or (final["l_res_road"] < 0).any():
        problems.append("negative l_ne or l_res_road")
    if (final["l_ne"] > final["ntl_sum"] * (1 + 1e-9)).any():
        problems.append("l_ne larger than the cell NTL sum")
    out = final.rename(columns={"province": "province_name"})
    out["nei_pct"] = 100 * out["nei"]
    if not out["nei_pct"].between(0, 100).all():
        problems.append("nei_pct outside 0–100")
    if problems:
        raise ValueError("Official NEI table refused: " + "; ".join(problems))
    out["month"] = 0
    return out[OFFICIAL_COLUMNS].sort_values(["province_code", "year"]).reset_index(drop=True)


def _sha256(path):
    import hashlib
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def write_official(g2, areas, expected_provinces, csv_path=OFFICIAL_CSV, metadata_path=OFFICIAL_METADATA):
    final = aggregate_province_yearly(g2, NEI_YEARS, "ntl_viirs", "VIIRS", areas)
    table = official_table(final, expected_provinces, NEI_YEARS)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    metadata_path.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(csv_path, index=False, encoding="utf-8-sig")
    worldpop = raster_files(WORLDPOP_DIR)
    inputs = {"night_pois": ROOT / _config.NIGHT_POIS_PATH, "baseline_pois": ROOT / _config.BASELINE_POIS_PATH,
              "worldpop": worldpop[0] if worldpop else None}
    national = final.groupby("year")[["ntl_sum", "l_ne"]].sum()
    metadata = {
        "table": "nei_annual", "rows": len(table), "columns": OFFICIAL_COLUMNS,
        "created": pd.Timestamp.now().isoformat(timespec="seconds"),
        "years": NEI_YEARS, "poi_set": OFFICIAL_POI_SET, "model": OFFICIAL_MODEL,
        "definition": "NEI = L_NE / NTL; nei_pct = 100 * l_ne / (sum of 500 m cell NTL), NOT / sol",
        "annual_value": "median of monthly VIIRS cell means", "background_threshold": BACKGROUND,
        "cloud_filter": f"pixels with cf_cvg < {MIN_CLOUD_FREE_OBS} dropped",
        "pure_residential": (f"pop_density >= {PURE_MIN_POP}/km², no night POI of any kind (set all), not masked; "
                             f"training cells with OOF residual > Q3 + {TRIM_IQR_K:g}*IQR trimmed, model refitted"),
        "l_res_road": "OLS of cell NTL on " + ", ".join(FEATURES),
        "l_ne_rule": f"residual > out-of-fold q{RESIDUAL_QUANTILE:g}, only in unmasked cells with a strict night POI; else 0",
        "masks": {name: tags for name, tags in _config.NON_NE_SOURCES.items()},
        "lit_agriculture_provinces": sorted(_config.LIT_AGRICULTURE_PROVINCES),
        "population": "WorldPop 2020 density, model covariate only",
        "national_cell_ntl_sum": national["ntl_sum"].round(3).to_dict(),
        "national_l_ne": national["l_ne"].round(3).to_dict(),
        "residual_diagnostics": g2.attrs.get("residual_diagnostics", []),
        "inputs_sha256": {name: _sha256(path) for name, path in inputs.items() if path and Path(path).is_file()},
        "csv_sha256": _sha256(csv_path),
    }
    metadata_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False, default=float), encoding="utf-8")
    print(f"Official table: {csv_path} ({len(table)} rows)\nMethod: {metadata_path}")
    return table


def monthly_table(frames):
    """Monthly province rows -> official columns. Unlike the annual table, a province-month
    with no valid cell (cloud, missing image) is simply absent: months are not imputed."""
    final = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    if final.empty:
        raise ValueError("Official monthly NEI refused: no month produced a result")
    final["province_code"] = final["province_code"].astype(str).str.zfill(2)
    final = final[final["l_ne"].notna() & final["ntl_sum"].notna() & (final["ntl_sum"] > 0)].copy()
    problems = []
    if final.duplicated(["province_code", "year", "month"]).any():
        problems.append("duplicate province_code + year + month")
    if (final["l_ne"] < 0).any() or (final["l_res_road"] < 0).any():
        problems.append("negative l_ne or l_res_road")
    if (final["l_ne"] > final["ntl_sum"] * (1 + 1e-9)).any():
        problems.append("l_ne larger than the cell NTL sum")
    out = final.rename(columns={"province": "province_name"})
    out["nei_pct"] = 100 * out["nei"]
    if problems:
        raise ValueError("Official monthly NEI refused: " + "; ".join(problems))
    return out[OFFICIAL_COLUMNS].sort_values(["province_code", "year", "month"]).reset_index(drop=True)


def monthly_nei(grid, areas, model_type=OFFICIAL_MODEL):
    """One residual model per month (2014-01..2025-12), same rules as the annual table.

    Each month's cell NTL is the mean of that month's VIIRS pixels (cf_cvg >= 2, background
    0.5). Columns are dropped after each month so memory stays flat.
    Returns (list of province frames, diagnostics).
    """
    frames, diagnostics = [], []
    for year in NEI_YEARS:
        for month in range(1, 13):
            key = f"{year}{month:02d}"
            groups = monthly_files(VIIRS_SOURCE, f"{year}-{month:02d}", f"{year}-{month:02d}")
            if not groups:
                print(f"[WARN] {year}-{month:02d}: no image, month skipped")
                continue
            grid[f"ntlm_{key}"] = viirs_cell_means(grid, groups[0])
            spatial_residual(grid, [key], "ntlm", model_type)
            row = grid.attrs["residual_diagnostics"][0]
            diagnostics.append(dict(row, year=year, month=month))
            if f"l_ne_{key}" in grid and grid[f"l_ne_{key}"].notna().any():
                frame = aggregate_province_yearly(grid, [key], "ntlm", "VIIRS", areas)
                frame["year"], frame["month"] = year, month
                frame["period"], frame["frequency"] = f"{year}-{month:02d}", "monthly"
                frames.append(frame)
            grid.drop(columns=[c for c in grid.columns if c.endswith(f"_{key}")], inplace=True)
            print(f"  {year}-{month:02d}: {row.get('ne_cells', 0)} NE cells")
            gc.collect()
    return frames, diagnostics


def write_official_monthly(grid, areas, csv_path=OFFICIAL_MONTHLY_CSV, metadata_path=OFFICIAL_MONTHLY_METADATA):
    frames, diagnostics = monthly_nei(grid, areas)
    table = monthly_table(frames)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    metadata_path.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(csv_path, index=False, encoding="utf-8-sig")
    metadata = {
        "table": "nei_monthly", "rows": len(table), "columns": OFFICIAL_COLUMNS,
        "created": pd.Timestamp.now().isoformat(timespec="seconds"),
        "years": NEI_YEARS, "poi_set": OFFICIAL_POI_SET, "model": OFFICIAL_MODEL,
        "monthly_value": "mean of the month's VIIRS pixels per 500 m cell; one model per month",
        "definition": "nei_pct = 100 * l_ne / (sum of 500 m cell NTL of the month), NOT / sol",
        "missing": "province-months without a valid cell are absent, not imputed",
        "residual_diagnostics": diagnostics, "csv_sha256": _sha256(csv_path),
    }
    metadata_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False, default=float), encoding="utf-8")
    print(f"Official monthly table: {csv_path} ({len(table)} rows of {63 * 12 * len(NEI_YEARS)} possible)")
    return table


def select_night_pois(night, poi_set):
    """Night POIs used to decide where L_NE may exist: all (default), strict, 0130."""
    if poi_set not in _config.POI_SETS:
        raise ValueError(f"poi_set must be one of {_config.POI_SETS}")
    if "strict" not in night:
        # Written by the earlier step 1, which saved the strict set only.
        if poi_set == "all":
            raise ValueError("Night POI file holds only the strict set (earlier step 1): use --poi-set strict, "
                             "or delete data_processed/experimental_nei/osm_*_pois_vn.gpkg and rerun 01_fetch_data_config.py")
        night = night.assign(strict=True)
    if poi_set == "strict":
        return night[night["strict"].astype(bool)].copy()
    if poi_set == "0130":
        return night[night["open_at_0130"].astype(bool)].copy()
    return night


def step1_init_grid_and_data(provinces=None, official=False, monthly=False):
    saved = gpd.read_file(ROOT / _config.NIGHT_POIS_PATH)
    if official and "strict" not in saved:
        raise ValueError("--official needs the night POI file with a 'strict' column: delete "
                         "data_processed/experimental_nei/osm_*_pois_vn.gpkg and rerun 01_fetch_data_config.py")
    night = select_night_pois(saved, POI_SET).to_crs(CRS)
    print(f"Night POIs (set '{POI_SET}'): {len(night):,}")
    if "strict" in saved:
        all_pois = saved.to_crs(CRS)
        print(f"Training excludes cells with any of {len(all_pois):,} night POIs (set 'all')")
    else:
        all_pois = night
        print("[WARN] night POI file has the strict set only: training excludes strict POI cells only. "
              "Delete data_processed/experimental_nei/osm_*_pois_vn.gpkg and rerun 01_fetch_data_config.py")
    baseline = gpd.read_file(ROOT / _config.BASELINE_POIS_PATH).to_crs(CRS)
    boundaries = _config.load_boundaries(BOUNDARIES_PATH, CRS)
    if provinces:
        codes = {str(code).zfill(2) for code in provinces}
        unknown = codes - set(boundaries["province_code"])
        if unknown:
            raise ValueError(f"Unknown province codes: {sorted(unknown)}")
        boundaries = boundaries[boundaries["province_code"].isin(codes)].copy()
        print(f"TRIAL RUN on provinces {sorted(codes)}: numbers are not national results")
    size = PROJECT_CONFIG["GRID_500M"]["width"]
    grid = assign_province_to_grid(create_land_grid(boundaries, size, CRS, "g500m"), boundaries)
    print(f"Grid: {len(grid)} cells of {size} m on land")
    worldpop = raster_files(WORLDPOP_DIR)
    if len(worldpop) != 1:
        raise ValueError("Provide exactly one reference WorldPop density raster in data/worldpop/")
    print(f"Fixed-reference WorldPop density: {worldpop[0]}")
    grid["pop_density"] = population_density(grid, worldpop[0])
    for year in ([] if monthly else NEI_YEARS):  # monthly run reads months one by one later
        grid[f"ntl_viirs_{year}"], grid[f"n_months_{year}"] = annual_values(grid, VIIRS_SOURCE, year)
    grid = compute_grid_poi_features(grid, night, baseline, size, all_pois=all_pois)
    gc.collect()
    return grid, boundaries


def main(argv=None):
    global VIIRS_SOURCE, NEI_YEARS, POI_SET, OUTPUT_DIR
    parser = argparse.ArgumentParser(description="Experimental L_NE / NEI from VIIRS 2014–2025")
    parser.add_argument("--manifest", type=Path,
                        help="manifest_candidates.csv from backend.data.prepare_demo (province-clipped images)")
    parser.add_argument("--model", choices=["rf", "ols"], default="rf")
    parser.add_argument("--provinces", nargs="+", help="trial run on these province codes, e.g. 01 79")
    parser.add_argument("--years", nargs="+", type=int, help="subset of 2014–2025 for a trial run")
    parser.add_argument("--poi-set", choices=_config.POI_SETS, default="all",
                        help="night POIs that allow L_NE in a cell: all (default), strict (open past 22:00 "
                             "or bar/pub/nightclub), 0130 (open at the VIIRS overpass)")
    parser.add_argument("--official", action="store_true",
                        help="write the official data_processed/nei_annual.csv: strict POIs, OLS, "
                             "all 63 provinces and 2014–2025; refuses trial options")
    parser.add_argument("--official-monthly", action="store_true",
                        help="write data_processed/nei_monthly.csv: same rules, one model per month 2014–2025")
    args = parser.parse_args(argv)
    if args.official_monthly and args.official:
        parser.error("run --official and --official-monthly separately")
    if args.official_monthly:
        if args.provinces or args.years:
            parser.error("--official-monthly refuses --provinces/--years")
        args.poi_set, args.model = OFFICIAL_POI_SET, OFFICIAL_MODEL
    if args.official:
        if args.provinces or args.years:
            parser.error("--official refuses --provinces/--years: the official table covers 63 provinces, 2014–2025")
        args.poi_set, args.model = OFFICIAL_POI_SET, OFFICIAL_MODEL
    POI_SET = args.poi_set
    OUTPUT_DIR = OUTPUT_DIR / f"poi_{POI_SET}"
    print(f"Outputs: {OUTPUT_DIR}")
    if args.years:
        if not set(args.years) <= set(PROJECT_CONFIG["NEI_YEARS"]):
            parser.error("--years must lie in 2014–2025")
        NEI_YEARS = sorted(args.years)
    if args.manifest:
        VIIRS_SOURCE = ProvinceManifest.from_csv(args.manifest)
        print(f"VIIRS images: {len(VIIRS_SOURCE.rows)} province images from {args.manifest}")
    else:
        print(f"VIIRS images: national rasters in {VIIRS_DIR}")
    if args.official_monthly:
        print(f"OFFICIAL MONTHLY RUN: poi_set={OFFICIAL_POI_SET}, model={OFFICIAL_MODEL}")
        grid, boundaries = step1_init_grid_and_data(None, official=True, monthly=True)
        write_official_monthly(grid, province_areas(boundaries))
        return
    if args.official:
        print(f"OFFICIAL RUN: poi_set={OFFICIAL_POI_SET}, model={OFFICIAL_MODEL}, years {NEI_YEARS[0]}–{NEI_YEARS[-1]}")
        grid, boundaries = step1_init_grid_and_data(None, official=True)
        grid = step2_spatial_residual_model(grid, args.model)
        write_official(grid, province_areas(boundaries), sorted(boundaries["province_code"]))
        return
    print("EXPERIMENTAL ONLY: VIIRS 2014–2025, not official app data, no validated causal DiD")
    grid, boundaries = step1_init_grid_and_data(args.provinces)
    grid = step2_spatial_residual_model(grid, args.model)
    grid, did, months = step3_covid_natural_experiment(grid)
    step4_validate_and_export(grid, did, months, province_areas(boundaries))


if __name__ == "__main__":
    main()

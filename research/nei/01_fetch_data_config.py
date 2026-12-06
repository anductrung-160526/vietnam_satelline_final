"""Shared configuration and offline PBF extraction for 63 old Vietnamese provinces.

Experimental research code for the night-economy index (NEI), not official app data.
See docs/PROMPT_SUA_NEI.md for the list of issues this version fixes.
"""
import json
import os
import re
import argparse
from collections import Counter
from pathlib import Path
import gc
import time

import osmium
from shapely import from_wkb
from shapely.geometry import box
from typing import Any

import geopandas as gpd
import pandas as pd

PROJECT_CONFIG: dict[str, Any] = {
    # Metric CRS for building the analysis grid only. Areas are reported in AREA_CRS.
    "CRS": "EPSG:32648",
    "AREA_CRS": "EPSG:6933",
    "GRID_1KM": {"width": 1000, "height": 1000},
    "GRID_500M": {"width": 500, "height": 500},
    # One national lockdown window (user decision 06/12/2026). Baseline = the same
    # calendar months of 2019, so seasonality (rainy season, clouds) cancels out.
    "COVID_BASELINE": {"start": "2019-07", "end": "2019-09"},
    "COVID_LOCKDOWN": {"start": "2021-07", "end": "2021-09"},
    "DMSP_YEARS": list(range(2004, 2014)),
    "VIIRS_YEARS": list(range(2014, 2026)),
    # First NEI release is VIIRS-only: no sensor break inside the series.
    "NEI_YEARS": list(range(2014, 2026)),
    # CLAUDE.md: VIIRS background threshold, and cloud_free_obs < 2 means flag U.
    "VIIRS_BACKGROUND": 0.5,
    "MIN_CLOUD_FREE_OBS": 2,
    # Cells at or above this WorldPop density (people/km²) can be "pure residential".
    "PURE_RESIDENTIAL_MIN_POP_DENSITY": 100.0,
    # A residual counts as night-economy light only above this out-of-fold quantile.
    "RESIDUAL_QUANTILE": 0.95,
    "MIN_NIGHT_POIS_PER_PROVINCE": 10,
}
VIETNAM_PROVINCES = [
    "An Giang", "Ba Ria - Vung Tau", "Bac Giang", "Bac Kan", "Bac Lieu",
    "Bac Ninh", "Ben Tre", "Binh Dinh", "Binh Duong", "Binh Phuoc", "Binh Thuan",
    "Ca Mau", "Can Tho", "Cao Bang", "Da Nang", "Dak Lak", "Dak Nong", "Dien Bien",
    "Dong Nai", "Dong Thap", "Gia Lai", "Ha Giang", "Ha Nam", "Ha Noi", "Ha Tinh",
    "Hai Duong", "Hai Phong", "Hau Giang", "Ho Chi Minh City", "Hoa Binh", "Hung Yen",
    "Khanh Hoa", "Kien Giang", "Kon Tum", "Lai Chau", "Lam Dong", "Lang Son",
    "Lao Cai", "Long An", "Nam Dinh", "Nghe An", "Ninh Binh", "Ninh Thuan",
    "Phu Tho", "Phu Yen", "Quang Binh", "Quang Nam", "Quang Ngai", "Quang Ninh",
    "Quang Tri", "Soc Trang", "Son La", "Tay Ninh", "Thai Binh", "Thai Nguyen",
    "Thanh Hoa", "Thua Thien Hue", "Tien Giang", "Tra Vinh", "Tuyen Quang",
    "Vinh Long", "Vinh Phuc", "Yen Bai",
]
ANY = None  # tag selector: any non-empty value
NIGHT_TAGS = {
    "amenity": ["restaurant", "fast_food", "cafe", "bar", "pub", "nightclub"],
    "tourism": ["hotel", "guest_house", "hostel"],
    "shop": ["convenience", "mall", "supermarket"],
}
RESIDENTIAL_TAGS = {
    "building": ["residential", "apartments", "house"],
    "landuse": ["residential"],
}
ROAD_TAGS = {"highway": ["motorway", "trunk", "primary", "secondary", "tertiary"]}
# Light sources that are NOT night economy (L_ind). Cells touching them are masked.
NON_NE_SOURCES = {
    "industrial": {"landuse": ["industrial"]},
    "port": {"landuse": ["port"], "industrial": ["port"], "harbour": ANY},
    "airport": {"aeroway": ["aerodrome"]},
    # Lit agriculture (dragon fruit). User decision 06/12/2026: masked like L_ind,
    # but only in the provinces below. Not in the original NEI note's definition.
    "lit_agriculture": {"landuse": ["orchard", "plantation"]},
}
LIT_AGRICULTURE_PROVINCES = {"60", "80", "82"}  # Binh Thuan, Long An, Tien Giang


def _merge_selections(*selections):
    merged = {}
    for selection in selections:
        for key, values in selection.items():
            if values is ANY or merged.get(key, []) is ANY:
                merged[key] = ANY
            else:
                merged[key] = sorted(set(merged.get(key, [])) | set(values))
    return merged


BASELINE_TAGS = _merge_selections(RESIDENTIAL_TAGS, ROAD_TAGS, *NON_NE_SOURCES.values())
ALWAYS_NIGHT_AMENITIES = {"bar", "pub", "nightclub"}
OUTPUT_DIR = os.path.join("data_processed", "experimental_nei")
NIGHT_POIS_PATH = os.path.join(OUTPUT_DIR, "osm_night_pois_vn.gpkg")
BASELINE_POIS_PATH = os.path.join(OUTPUT_DIR, "osm_baseline_pois_vn.gpkg")

DAY_SELECTOR = r"(?:Mo|Tu|We|Th|Fr|Sa|Su|PH|SH)"
DAYS = rf"(?:{DAY_SELECTOR}(?:\s*[-,]\s*{DAY_SELECTOR})*\s+)?"
TIME_RANGE = r"\d{1,2}:\d{2}\s*-\s*\d{1,2}:\d{2}"
OPEN_END = r"\d{1,2}:\d{2}\+"
SPAN = rf"(?:{TIME_RANGE}|{OPEN_END}|sunset\s*-\s*sunrise)"
OPEN_RULE_PATTERN = re.compile(rf"{DAYS}(?P<hours>24/7|{SPAN}(?:\s*,\s*{SPAN})*)(?:\s+open)?")
CLOSED_RULE_PATTERN = re.compile(rf"{DAYS}(?:24/7\s+|{TIME_RANGE}\s+)?(?:off|closed)")
SPAN_PATTERN = re.compile(r"(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})|(\d{1,2}):(\d{2})\+|(sunset\s*-\s*sunrise)")
CUTOFF_MINUTES = 22 * 60
VIIRS_OVERPASS_MINUTES = 1 * 60 + 30
# An open-ended "HH:MM+" counts as open past 22:00 only when it starts in the evening.
OPEN_END_EVENING_START = 18 * 60


def _rules(opening_hours):
    if not isinstance(opening_hours, str):
        return []
    text = re.sub(r'"[^"]*"', "", opening_hours).strip()
    return [rule.strip() for rule in text.split(";")] if text else []


def _is_closed(opening_hours: Any) -> bool:
    """True when every rule of the value says off/closed (e.g. "off", "Mo-Su closed")."""
    rules = _rules(opening_hours)
    return bool(rules) and all(CLOSED_RULE_PATTERN.fullmatch(rule) for rule in rules)


def _parse_spans(opening_hours):
    """Return [(start_min, end_min_or_None, kind)] or None when not confidently parsable.

    Not a full parser of the OSM grammar: any rule outside the supported subset
    (including closure overrides such as "PH off") rejects the whole value.
    """
    rules = _rules(opening_hours)
    matches = [OPEN_RULE_PATTERN.fullmatch(rule) for rule in rules]
    if not matches or any(match is None for match in matches):
        return None
    spans = []
    for match in matches:
        hours = match.group("hours")
        if hours == "24/7":
            spans.append((0, 24 * 60, "always"))
            continue
        for sh, sm, eh, em, oh, om, sun in SPAN_PATTERN.findall(hours):
            if sun:
                spans.append((None, None, "sunset_sunrise"))
                continue
            if oh:
                h, mi = int(oh), int(om)
                if not (0 <= h < 24 and 0 <= mi < 60):
                    return None
                spans.append((h * 60 + mi, None, "open_end"))
                continue
            sh, sm, eh, em = map(int, (sh, sm, eh, em))
            if not (0 <= sh < 24 and 0 <= sm < 60 and 0 <= eh <= 24
                    and 0 <= em < 60 and (eh != 24 or em == 0)):
                return None
            start, end = sh * 60 + sm, eh * 60 + em
            if start == end:
                return None
            spans.append((start, end, "range"))
    return spans


def _is_open_past_22(opening_hours: Any) -> bool:
    """Open after 22:00 on at least one day rule."""
    spans = _parse_spans(opening_hours)
    if not spans:
        return False
    for start, end, kind in spans:
        if kind in {"always", "sunset_sunrise"}:
            return True
        if kind == "open_end" and start >= OPEN_END_EVENING_START:
            return True
        if kind == "range" and (end > CUTOFF_MINUTES or end < start):
            return True
    return False


def _is_open_at(opening_hours: Any, minute: int) -> bool:
    """Open at a given minute after midnight; open-ended hours are unknown, so False."""
    spans = _parse_spans(opening_hours)
    if not spans:
        return False
    for start, end, kind in spans:
        if kind in {"always", "sunset_sunrise"}:
            return True
        if kind != "range":
            continue
        if start < end and start <= minute < end:
            return True
        if end < start and (minute >= start or minute < end):
            return True
    return False


POI_SETS = ("all", "strict", "0130")


def _flag_night_pois(gdf):
    """All night-economy POIs except those explicitly closed, with three flags:

    strict        bar/pub/nightclub, or opening hours past 22:00
    open_past_22  opening hours past 22:00
    open_at_0130  opening hours cover 01:30, when VIIRS passes over
    Only about one POI in ten has opening_hours in Vietnamese OSM, so "all" is the
    default set for NEI and the flags serve as sensitivity checks (user decision
    07/12/2026).
    """
    if gdf.empty:
        result = gdf.copy()
        for column in ("strict", "open_past_22", "open_at_0130"):
            result[column] = pd.Series(dtype=bool)
        return result
    hours = gdf["opening_hours"] if "opening_hours" in gdf else pd.Series(None, index=gdf.index, dtype=object)
    always = (gdf["amenity"].isin(ALWAYS_NIGHT_AMENITIES) if "amenity" in gdf
              else pd.Series(False, index=gdf.index))
    closed = hours.apply(_is_closed)
    late = hours.apply(_is_open_past_22)
    result = gdf[~closed].copy()
    result["strict"] = (always | late)[result.index]
    result["open_past_22"] = late[result.index]
    result["open_at_0130"] = hours[result.index].apply(lambda v: _is_open_at(v, VIIRS_OVERPASS_MINUTES))
    return result


def _filter_strict_night_pois(gdf):
    """Bars/pubs/nightclubs unless explicitly closed, plus anything open past 22:00."""
    flagged = _flag_night_pois(gdf)
    return flagged[flagged["strict"].astype(bool)].copy()


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PBF = ROOT / "data/osm/vietnam_download/vietnam-latest.osm.pbf"
DEFAULT_BOUNDARIES = ROOT / "backend/core/ranh_gioi/config/boundaries.geojson"
TAG_COLUMNS = ["name", "amenity", "tourism", "shop", "building", "landuse", "highway",
               "aeroway", "industrial", "harbour", "opening_hours"]


def _matches(tags, selection):
    for key, values in selection.items():
        value = tags.get(key)
        if value is None or (isinstance(value, float) and pd.isna(value)) or value == "":
            continue
        if values is ANY or value in values:
            return True
    return False


def load_boundaries(boundaries_path=DEFAULT_BOUNDARIES, crs="EPSG:4326"):
    """Province polygons with province_code (2 digits) and province (name)."""
    boundaries = gpd.read_file(boundaries_path).to_crs(crs)
    boundaries = boundaries.rename(columns={"ma_tinh": "province_code", "ten_tinh": "province"})
    if "province_code" not in boundaries:
        raise ValueError(f"{boundaries_path} has no ma_tinh/province_code column")
    boundaries["province_code"] = boundaries["province_code"].astype(str).str.zfill(2)
    return boundaries


class _PBFReader(osmium.SimpleHandler):
    """Assemble relevant nodes, linear ways and areas, including relations."""
    def __init__(self, bounds):
        super().__init__()
        self.bounds = box(*bounds)
        self.factory = osmium.geom.WKBFactory()
        self.rows = []
        self.geometry_errors = 0
        self.seen = {"node": 0, "way": 0, "area": 0}
        self.started = time.monotonic()
        self.progress_every = 5_000_000

    def _tick(self, kind):
        self.seen[kind] += 1
        if self.seen[kind] % self.progress_every == 0:
            minutes = (time.monotonic() - self.started) / 60
            print(f"  ... {minutes:5.1f} min | nodes {self.seen['node']:,} | ways {self.seen['way']:,} "
                  f"| areas {self.seen['area']:,} | kept {len(self.rows):,}", flush=True)

    def _wanted(self, obj):
        return _matches(obj.tags, NIGHT_TAGS) or _matches(obj.tags, BASELINE_TAGS)

    def _add(self, obj, kind, osm_id, geometry):
        if not geometry.is_empty and geometry.intersects(self.bounds):
            tags = dict(obj.tags)
            self.rows.append({"osm_type": kind, "osm_id": str(osm_id),
                              **{key: tags.get(key) for key in TAG_COLUMNS}, "geometry": geometry})

    def node(self, node):
        self._tick("node")
        if self._wanted(node):
            self._add(node, "node", node.id, from_wkb(self.factory.create_point(node)))

    def way(self, way):
        self._tick("way")
        if not self._wanted(way):
            return
        if way.is_closed() and not way.tags.get("highway") and way.tags.get("area") != "no":
            return  # Closed polygons are emitted once by area().
        try:
            self._add(way, "way", way.id, from_wkb(self.factory.create_linestring(way)))
        except (osmium.InvalidLocationError, RuntimeError):
            self.geometry_errors += 1

    def area(self, area):
        self._tick("area")
        if not self._wanted(area):
            return
        if area.from_way() and (area.tags.get("highway") or area.tags.get("area") == "no"):
            return
        try:
            self._add(area, "way" if area.from_way() else "relation", area.orig_id(),
                      from_wkb(self.factory.create_multipolygon(area)))
        except (osmium.InvalidLocationError, RuntimeError):
            self.geometry_errors += 1


def _assign_provinces(frame, boundaries, clip=False):
    if frame.empty:
        result = frame.copy()
        result["province_code"] = pd.Series(dtype=str)
        result["province"] = pd.Series(dtype=str)
        return result
    if clip:
        result = gpd.overlay(frame, boundaries, how="intersection", keep_geom_type=False)
        return result[~result.geometry.is_empty].reset_index(drop=True)
    points = frame.copy()
    points.geometry = points.geometry.representative_point()
    joined = gpd.sjoin(points, boundaries, how="inner", predicate="intersects")
    joined = joined.sort_values("province_code").drop_duplicates(["osm_type", "osm_id"])
    result = frame.loc[joined.index].copy()
    result["province_code"] = joined["province_code"]
    result["province"] = joined["province"]
    return result.reset_index(drop=True)


def fetch_osm_data(provinces=None, pbf_path=DEFAULT_PBF, output_dir=None,
                   boundaries_path=DEFAULT_BOUNDARIES):
    """Extract local PBF without network requests. Never overwrite existing GPKGs.

    Province selectors are old statistical codes or Vietnamese boundary names.
    Night POIs are assigned by representative point; baseline geometry is clipped.
    """
    pbf_path = Path(pbf_path).resolve()
    if not pbf_path.is_file():
        raise FileNotFoundError(pbf_path)
    boundaries = load_boundaries(boundaries_path)
    if provinces is not None:
        requested = set(provinces)
        known = set(boundaries["province_code"]) | set(boundaries["province"])
        if requested - known:
            raise ValueError(f"Unknown provinces: {requested - known}")
        boundaries = boundaries[boundaries["province_code"].isin(requested) | boundaries["province"].isin(requested)]
    if boundaries.empty:
        raise ValueError("No province selected")
    boundaries = boundaries[["province_code", "province", "geometry"]].copy()
    destination = Path(output_dir) if output_dir is not None else ROOT / OUTPUT_DIR
    paths = [destination / Path(NIGHT_POIS_PATH).name, destination / Path(BASELINE_POIS_PATH).name]
    for path in paths:
        if path.exists():
            raise FileExistsError(f"Refusing to overwrite {path}; select a new --output-dir")
    destination.mkdir(parents=True, exist_ok=True)
    reader = _PBFReader(boundaries.total_bounds)
    started = time.monotonic()
    step = lambda message: print(f"[{(time.monotonic() - started) / 60:5.1f} min] {message}", flush=True)
    step(f"1/4 Reading local PBF (progress every {reader.progress_every:,} objects): {pbf_path}")
    reader.apply_file(str(pbf_path), locations=True, idx="flex_mem")
    step(f"    read {reader.seen['node']:,} nodes, {reader.seen['way']:,} ways, {reader.seen['area']:,} areas; kept {len(reader.rows):,}")
    gc.collect()
    frame = gpd.GeoDataFrame(reader.rows, columns=["osm_type", "osm_id", *TAG_COLUMNS, "geometry"], crs="EPSG:4326")
    frame = frame.drop_duplicates(["osm_type", "osm_id"]).reset_index(drop=True)
    night = frame[frame.apply(lambda row: _matches(row, NIGHT_TAGS), axis=1)].copy() if len(frame) else frame.copy()
    step(f"2/4 Assigning {len(night):,} night POI candidates to provinces")
    night = _assign_provinces(night, boundaries)
    candidates = len(night)
    with_hours = int(night["opening_hours"].notna().sum())
    closed_dropped = candidates - len(_flag_night_pois(night))
    night = _flag_night_pois(night)
    baseline = frame[frame.apply(lambda row: _matches(row, BASELINE_TAGS), axis=1)].copy() if len(frame) else frame.copy()
    step(f"3/4 Clipping {len(baseline):,} baseline features (roads, homes, industry) to provinces")
    # overlay requires uniform geometry families; OSM baseline contains all three.
    parts = [_assign_provinces(group, boundaries, clip=True)
             for _, group in baseline.groupby(baseline.geometry.geom_type)]
    baseline = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=frame.crs) if parts else _assign_provinces(baseline, boundaries)
    step("4/4 Writing GeoPackages")
    for data, path in zip((night, baseline), paths):
        data.to_file(path, layer="pois", driver="GPKG", index=False)
        print(f"Saved {len(data)} features: {path}", flush=True)
    def by_province(frame):
        counts = Counter(frame["province_code"]) if len(frame) else Counter()
        return {code: counts.get(code, 0) for code in boundaries["province_code"]}
    per_province = by_province(night)
    per_province_strict = by_province(night[night["strict"].astype(bool)]) if len(night) else by_province(night)
    per_province_0130 = by_province(night[night["open_at_0130"].astype(bool)]) if len(night) else by_province(night)
    minimum = PROJECT_CONFIG["MIN_NIGHT_POIS_PER_PROVINCE"]
    sparse = sorted(code for code, count in per_province.items() if count < minimum)
    sparse_strict = sorted(code for code, count in per_province_strict.items() if count < minimum)
    if sparse:
        print(f"[WARN] {len(sparse)} provinces have fewer than {minimum} night POIs (set 'all'): {sparse}", flush=True)
    print(f"[INFO] set 'strict' would leave {len(sparse_strict)} provinces below {minimum} POIs", flush=True)
    report = {"source": str(pbf_path), "source_bytes": pbf_path.stat().st_size,
              "boundary_source": str(boundaries_path), "province_codes": boundaries["province_code"].tolist(),
              "night_candidates": candidates, "night_candidates_with_hours": with_hours,
              "night_closed_dropped": closed_dropped,
              "night_retained": len(night),
              "night_strict": int(night["strict"].sum()) if len(night) else 0,
              "night_open_at_0130": int(night["open_at_0130"].sum()) if len(night) else 0,
              "night_retained_by_province": per_province,
              "night_strict_by_province": per_province_strict,
              "night_0130_by_province": per_province_0130,
              "provinces_below_min_night_pois": sparse,
              "provinces_below_min_night_pois_strict": sparse_strict,
              "baseline_features": len(baseline),
              "geometry_errors": reader.geometry_errors,
              "attribution": "© OpenStreetMap contributors, ODbL",
              "limitations": "Current OSM, not historical; conservative opening hours parser; GADM research boundaries"}
    (destination / "osm_extraction_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=True, indent=2), flush=True)
    return night, baseline


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Extract POIs from local Vietnam PBF without web queries")
    parser.add_argument("--pbf", type=Path, default=DEFAULT_PBF)
    parser.add_argument("--provinces", nargs="+", help="Old province codes, e.g. 27 for Bac Ninh")
    parser.add_argument("--output-dir", type=Path, default=ROOT / OUTPUT_DIR)
    args = parser.parse_args()
    print(json.dumps(PROJECT_CONFIG, indent=4, ensure_ascii=False))
    fetch_osm_data(args.provinces, args.pbf, args.output_dir)

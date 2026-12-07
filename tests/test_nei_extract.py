"""Small synthetic tests for research/nei/02_extract_L_NE.py; no real data or network access."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

try:
    import geopandas as gpd
    import numpy as np
    import pandas as pd
    import rasterio
    from rasterio.transform import from_origin
    from shapely.geometry import Point, box
    import sklearn  # noqa: F401
    import osmium  # noqa: F401
except ImportError:  # optional research dependencies
    gpd = None

ROOT = Path(__file__).resolve().parents[1]


def load_module():
    spec = importlib.util.spec_from_file_location("nei_extract", ROOT / "research/nei/02_extract_L_NE.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@unittest.skipIf(gpd is None, "research dependencies not installed")
class ExtractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = load_module()

    def grid(self):
        return self.m.create_grid((0, 0, 2000, 1000), 1000, self.m.CRS, "g1km")

    def raster(self, directory, name, value, cloud=None):
        path = Path(directory) / name
        count = 1 if cloud is None else 2
        with rasterio.open(path, "w", driver="GTiff", height=2, width=4, count=count,
                           dtype="float32", crs=self.m.CRS, nodata=-9999,
                           transform=from_origin(0, 1000, 500, 500)) as dst:
            data = np.asarray(value, dtype="float32")
            dst.write(np.broadcast_to(data, (2, 4)) if data.ndim < 2 else data, 1)
            if cloud is not None:
                dst.write(np.broadcast_to(np.asarray(cloud, dtype="float32"), (2, 4)), 2)
                dst.set_band_description(1, "avg_rad")
                dst.set_band_description(2, "cf_cvg")
        return path

    # ------------------------------------------------------------ file names
    def test_parse_period(self):
        parse = self.m.parse_period
        cases = {
            "viirs_2021-01.tif": (2021, 1), "viirs_2021_02.tif": (2021, 2), "viirs_202103.tif": (2021, 3),
            # EOG monthly: the creation stamp c202102... must not be read as February.
            "SVDNB_npp_20210101-20210131_75N060E_vcmslcfg_v10_c202102062300.avg_rade9h.tif": (2021, 1),
            "SVDNB_npp_20210101-20211231_75N060E_vcmslcfg_c202203.avg_rade9h.tif": (2021, 0),
            "VNL_v21_npp_2021_global_vcmslcfg_c202205302300.median_masked.tif": (2021, 0),
            "F182013.v4c_web.stable_lights.avg_vis.tif": (2013, 0),
            "annual_2021.tif": (2021, 0), "worldpop.tif": None,
        }
        for name, expected in cases.items():
            with self.subTest(name=name):
                self.assertEqual(parse(name), expected)
        with self.assertRaises(ValueError):
            parse("viirs_2020-01_2021-01.tif")

    # ------------------------------------------------------------ annual values
    def test_annual_median_background_and_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            self.raster(directory, "viirs_2021-01.tif", 2)
            self.raster(directory, "viirs_202102.tif", 6)
            self.raster(directory, "viirs_2021-03.tif", 100)
            self.raster(directory, "viirs_2021-04.tif", -9999)
            values, months = self.m.annual_values(self.grid(), directory, 2021)
            # Median of observed months (2, 6, 100), not the mean 36.
            np.testing.assert_allclose(values, [6, 6])
            np.testing.assert_array_equal(months, [3, 3])
            empty, none = self.m.annual_values(self.grid(), directory, 2020)
            self.assertTrue(np.isnan(empty).all())
            np.testing.assert_array_equal(none, [0, 0])
            # Monthly rasters win over an annual raster of the same year.
            self.raster(directory, "annual_2021.tif", 10)
            np.testing.assert_allclose(self.m.annual_values(self.grid(), directory, 2021)[0], [6, 6])
        with tempfile.TemporaryDirectory() as directory:
            self.raster(directory, "annual_2019.tif", 10)
            np.testing.assert_allclose(self.m.annual_values(self.grid(), directory, 2019)[0], [10, 10])
            self.raster(directory, "duplicate_2019.tif", 20)
            with self.assertRaises(ValueError):
                self.m.annual_values(self.grid(), directory, 2019)

    def test_background_and_cloud_filter(self):
        with tempfile.TemporaryDirectory() as directory:
            # Left cell: four pixels 0.4 (below background) -> 0. Right cell: 3.
            values = np.array([[0.4, 0.4, 3, 3], [0.4, 0.4, 3, 3]])
            path = self.raster(directory, "viirs_2021-01.tif", values)
            np.testing.assert_allclose(self.m.viirs_cell_means(self.grid(), path), [0, 3])
            # Pixels with cf_cvg < 2 are dropped, not treated as dark.
            cloudy = self.raster(directory, "viirs_2021-02.tif", values,
                                 cloud=np.array([[5, 5, 1, 1], [5, 5, 1, 1]]))
            result = self.m.viirs_cell_means(self.grid(), cloudy)
            self.assertEqual(result[0], 0)
            self.assertTrue(np.isnan(result[1]))

    # ------------------------------------------------------------ province images
    def test_province_images_overlap_counted_once(self):
        grid = self.grid()
        grid["province_code"] = ["01", "02"]
        with tempfile.TemporaryDirectory() as directory:
            # Each province image also keeps the neighbour's boundary pixels (value 99).
            a = self.raster(directory, "01_viirs_2021-01.tif", np.array([[2, 2, 99, 99], [2, 2, 99, 99]]))
            b = self.raster(directory, "02_viirs_2021-01.tif", np.array([[99, 99, 4, 4], [99, 99, 4, 4]]))
            np.testing.assert_allclose(self.m.viirs_cell_means(grid, [(a, "01"), (b, "02")]), [2, 4])
            # A missing province image leaves that province NaN for the month, not dark.
            only_a = self.m.viirs_cell_means(grid, [(a, "01")])
            self.assertEqual(only_a[0], 2)
            self.assertTrue(np.isnan(only_a[1]))

    def test_coarse_population_raster_fills_every_cell(self):
        grid = self.m.create_grid((0, 0, 2000, 2000), 500, self.m.CRS, "g")  # 16 cells of 500 m
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pop.tif"
            with rasterio.open(path, "w", driver="GTiff", height=2, width=2, count=1, dtype="float32",
                               crs=self.m.CRS, nodata=-9999, transform=from_origin(0, 2000, 1000, 1000)) as dst:
                dst.write(np.array([[100, 200], [300, -9999]], dtype="float32"), 1)
            # Pixel centres hit only 4 of 16 cells; the rest must not become 0.
            self.assertEqual(np.isfinite(self.m.cell_means(grid, path)).sum(), 3)  # 4th centre is NoData
            values = self.m.population_density(grid, path)
            self.assertEqual(sorted(set(values)), [0, 100, 200, 300])
            self.assertEqual((values == 0).sum(), 4)  # only the NoData kilometre

    def test_manifest_source(self):
        grid = self.grid()
        grid["province_code"] = ["01", "02"]
        with tempfile.TemporaryDirectory() as directory:
            rows = []
            for month, (va, vb) in enumerate([(2, 4), (6, 8), (100, 0.2)], 1):
                for code, value in (("01", va), ("02", vb)):
                    path = self.raster(directory, f"{code}_viirs_2021-{month:02d}.tif", value)
                    rows.append({"province_code": int(code), "province_name": code, "year": "2021",
                                 "month": str(month), "source": "VIIRS", "path": str(path)})
            rows.append({"province_code": "1", "province_name": "x", "year": "2010", "month": "",
                         "source": "DMSP", "path": "ignored.tif"})
            csv = Path(directory) / "manifest_candidates.csv"
            pd.DataFrame(rows).to_csv(csv, index=False)
            source = self.m.ProvinceManifest.from_csv(csv)
            self.assertEqual(len(source.rows), 6)  # DMSP row dropped
            self.assertEqual(len(self.m.monthly_files(source, "2021-02", "2021-03")), 2)
            values, months = self.m.annual_values(grid, source, 2021)
            # Median per province; 0.2 is below the 0.5 background, so it becomes 0.
            np.testing.assert_allclose(values, [6, 4])
            np.testing.assert_array_equal(months, [3, 3])
            pd.DataFrame(rows + [rows[0]]).to_csv(csv, index=False)
            with self.assertRaises(ValueError):
                self.m.ProvinceManifest.from_csv(csv)

    def test_poi_sets(self):
        night = gpd.GeoDataFrame({"strict": [True, False, True], "open_at_0130": [False, False, True]},
                                 geometry=[Point(0, 0)] * 3, crs=self.m.CRS)
        self.assertEqual(len(self.m.select_night_pois(night, "all")), 3)
        self.assertEqual(len(self.m.select_night_pois(night, "strict")), 2)
        self.assertEqual(len(self.m.select_night_pois(night, "0130")), 1)
        old = night.drop(columns="strict")  # file written by the earlier step 1: strict set only
        with self.assertRaises(ValueError):
            self.m.select_night_pois(old, "all")
        self.assertEqual(len(self.m.select_night_pois(old, "strict")), 3)
        self.assertEqual(len(self.m.select_night_pois(old, "0130")), 1)

    # ------------------------------------------------------------ grid
    def test_land_grid_and_edge_cells(self):
        provinces = gpd.GeoDataFrame({"province_code": ["01", "02"], "province": ["A", "B"],
                                      "geometry": [box(0, 0, 1000, 1000), box(1000, 0, 1750, 1000)]}, crs=self.m.CRS)
        # A far island must not create the cells in between.
        island = gpd.GeoDataFrame({"province_code": ["02"], "province": ["B"],
                                   "geometry": [box(100000, 0, 101000, 1000)]}, crs=self.m.CRS)
        with_island = pd.concat([provinces, island], ignore_index=True)
        grid = self.m.create_land_grid(with_island, 500, self.m.CRS, "g")
        self.assertLess(len(grid), 20)
        assigned = self.m.assign_province_to_grid(grid, with_island)
        self.assertEqual(sorted(assigned["province_code"].unique()), ["01", "02"])
        # Cells of the 1750 m-wide province: the last column is half outside (coast).
        b = assigned[(assigned["province_code"] == "02") & (assigned.geometry.bounds.maxx <= 2000)]
        self.assertTrue(b["edge_cell"].any())
        self.assertAlmostEqual(b["inside_fraction"].min(), 0.5)
        self.assertFalse(assigned.loc[assigned["province_code"] == "01", "edge_cell"].any())

    # ------------------------------------------------------------ features
    def test_spatial_features_and_masks(self):
        grid = self.m.create_grid((0, 0, 4000, 1000), 1000, self.m.CRS, "g1km")
        grid["province_code"] = ["01", "01", "60", "01"]
        night = gpd.GeoDataFrame(geometry=[Point(1000, 500)], crs=self.m.CRS)
        base = gpd.GeoDataFrame({
            "building": ["residential", None, None, None],
            "landuse": [None, "industrial", "orchard", "orchard"],
            "geometry": [box(100, 100, 200, 200), box(1100, 100, 1200, 200),
                         box(2100, 100, 2200, 200), box(3100, 100, 3200, 200)]}, crs=self.m.CRS)
        features = self.m.compute_grid_poi_features(grid, night, base, 1000)
        self.assertEqual(features["night_poi_count"].sum(), 1)
        self.assertEqual(features["residential_area"].tolist(), [10000, 0, 0, 0])
        self.assertEqual(features["has_industrial"].tolist(), [False, True, False, False])
        # Orchards are masked only in the lit-agriculture provinces (60 = Binh Thuan).
        self.assertEqual(features["has_lit_agriculture"].tolist(), [False, False, True, False])
        self.assertEqual(features["masked_non_ne"].tolist(), [False, True, True, False])
        self.assertEqual(features["any_poi_count"].tolist(), features["night_poi_count"].tolist())
        # Fix A: a cafe (set "all") in cell 3 keeps it out of training, though L_NE uses strict.
        cafe = gpd.GeoDataFrame(geometry=[Point(1000, 500), Point(3500, 500)], crs=self.m.CRS)
        features = self.m.compute_grid_poi_features(grid, night, base, 1000, all_pois=cafe)
        self.assertEqual(features["night_poi_count"].tolist(), [1, 0, 0, 0])
        self.assertEqual(features["any_poi_count"].tolist(), [1, 0, 0, 1])
        features["pop_density"] = 500.0
        self.assertEqual(self.m.pure_residential(features).tolist(), [False, False, False, False])

    def test_measures_with_mixed_geometry_types(self):
        from shapely.geometry import LineString, MultiLineString, GeometryCollection, MultiPolygon
        grid = self.m.create_grid((0, 0, 2000, 1000), 1000, self.m.CRS, "g")
        roads = gpd.GeoDataFrame(geometry=[
            LineString([(0, 500), (2000, 500)]),                                  # 1 km in each cell
            MultiLineString([[(100, 100), (300, 100)], [(1100, 100), (1200, 100)]]),
            Point(50, 50),                                                        # clipping leftovers
            GeometryCollection([Point(1, 1), LineString([(1500, 900), (1500, 800)])]),
            box(10, 10, 20, 20)], crs=self.m.CRS)
        np.testing.assert_allclose(self.m.measure_in_cells(grid, roads, "length"), [1200, 1200])
        homes = gpd.GeoDataFrame(geometry=[
            box(900, 0, 1100, 100), MultiPolygon([box(0, 0, 10, 10), box(1500, 0, 1510, 10)]),
            LineString([(0, 0), (5, 5)])], crs=self.m.CRS)
        np.testing.assert_allclose(self.m.measure_in_cells(grid, homes, "area"), [10100, 10100])
        np.testing.assert_allclose(self.m.measure_in_cells(grid, homes.iloc[:0], "area"), [0, 0])

    # ------------------------------------------------------------ residual model
    def residual_grid(self, n=40, seed=0):
        rng = np.random.default_rng(seed)
        pop = np.linspace(200, 2000, n)
        grid = pd.DataFrame({"pop_density": pop, "road_density": 0.0, "residential_area": 0.0,
                             "night_poi_count": 0, "masked_non_ne": False,
                             "province_code": "01", "province": "A"})
        grid["ntl_viirs_2021"] = 0.01 * pop + rng.normal(0, 0.5, n)
        return grid

    def test_noise_only_gives_no_night_economy(self):
        grid = self.residual_grid()
        # Half the cells have POIs but no extra light: only noise.
        grid.loc[::2, "night_poi_count"] = 1
        result = self.m.spatial_residual(grid, [2021], "ntl_viirs", "ols")
        legacy, ne = result["l_ne_legacy_2021"].sum(), result["l_ne_2021"].sum()
        self.assertGreater(legacy, 3)          # old rule: noise adds up
        self.assertLess(ne, 0.25 * legacy)      # new rule: mostly removed

    def test_night_economy_only_in_poi_cells_and_not_masked(self):
        grid = self.residual_grid()
        bright = [5, 15, 25]
        grid.loc[bright, "ntl_viirs_2021"] += 20     # extra light
        grid.loc[[5, 15], "night_poi_count"] = 3      # two of them have night POIs
        grid.loc[15, "masked_non_ne"] = True          # one of those is an industrial zone
        result = self.m.spatial_residual(grid, [2021], "ntl_viirs", "ols")
        ne = result["l_ne_2021"]
        self.assertGreater(ne[5], 15)
        self.assertEqual(ne[15], 0)                   # masked
        self.assertEqual(ne[25], 0)                   # bright but no night POI
        self.assertGreater(result["l_ne_unmasked_2021"][15], 15)
        self.assertEqual((ne > 0).sum(), 1)
        diagnostics = result.attrs["residual_diagnostics"][0]
        # Fix A: cell 25 (bright, no POI = unmapped shop) is trimmed from training.
        self.assertEqual(diagnostics["train_cells"], 38)
        self.assertEqual(diagnostics["trimmed_cells"], 1)
        self.assertEqual(diagnostics["train_cells_by_province"], {"01": 37})
        self.assertGreater(diagnostics["oof_r2"], 0.9)
        self.assertLess(result["l_res_road_2021"][25], 25)  # model not pulled up by it
        self.assertIn("residual_threshold", diagnostics)

    def test_missing_ntl_and_too_few_training_cells(self):
        grid = self.residual_grid()
        grid.loc[3, "ntl_viirs_2021"] = np.nan
        result = self.m.spatial_residual(grid, [2021], "ntl_viirs", "ols")
        self.assertTrue(np.isnan(result["l_ne_2021"][3]))
        grid["pop_density"] = 10.0  # nobody is "pure residential" any more
        self.assertTrue(self.m.spatial_residual(grid, [2021], "ntl_viirs", "ols")["l_ne_2021"].isna().all())

    def test_extrapolation_flag(self):
        grid = self.residual_grid()
        grid.loc[0, "pop_density"] = 50000.0
        grid.loc[0, "night_poi_count"] = 1  # not a training cell
        grid.loc[1, "pop_density"] = 5.0    # sparse (e.g. Can Gio): below training, not flagged (fix B)
        result = self.m.spatial_residual(grid, [2021], "ntl_viirs", "ols")
        self.assertTrue(result["extrapolated_2021"][0])
        self.assertFalse(result["extrapolated_2021"][1])
        self.assertEqual(result["extrapolated_2021"].sum(), 1)
        self.assertEqual(result.attrs["residual_diagnostics"][0]["extrapolated_poi_cells"], 1)

    def test_trim_outliers(self):
        residual = np.array([0.1, -0.2, 0.3, 0.0, -0.1, 0.2, 15.0, -5.0])
        # Only the high side is trimmed.
        self.assertEqual(self.m.trim_outliers(residual).tolist(), [False] * 6 + [True, False])

    # ------------------------------------------------------------ COVID
    def test_covid_relative_decline(self):
        grid = pd.DataFrame({"night_poi_density": [10, 10, 0, 0, 0], "night_poi_count": [10, 10, 0, 0, 0],
                             "pop_density": [500] * 5, "masked_non_ne": [False, False, False, False, True],
                             "province_code": ["79"] * 5})
        months = [np.column_stack([[100, 10, 10, 20, 50]] * 3), np.column_stack([[50, 9, 8, 16, 0]] * 3)]
        with patch.object(self.m, "monthly_files", return_value=["a.tif", "b.tif", "c.tif"]), \
             patch.object(self.m, "stack_months", side_effect=months):
            result, summary, by_province = self.m.step3_covid_natural_experiment(grid)
        # Declines 50 %, 10 %; control (pure residential, industrial cell excluded) 20 %.
        np.testing.assert_allclose(result["decline_pct"][:4], [50, 10, 20, 20])
        self.assertEqual(result["did_group"].tolist(), ["Treatment", "Treatment", "Control", "Control", "Other"])
        np.testing.assert_allclose(result["l_ne_covid"][:2], [30, -10])
        self.assertAlmostEqual(summary.loc[0, "excess_decline_pp"], 10)
        self.assertEqual(by_province["covid_lockdown_months"].iloc[0], 3)
        with patch.object(self.m, "monthly_files", return_value=[]):
            with self.assertRaises(ValueError):
                self.m.step3_covid_natural_experiment(grid)

    def test_covid_correlation_uses_relative_quantities(self):
        n = 30
        rng = np.random.default_rng(1)
        ntl = np.linspace(10, 300, n)
        grid = pd.DataFrame({"did_group": "Treatment", "ntl_viirs_2021": ntl, "ntl_baseline_covid": ntl,
                             "l_ne_2021": 0.3 * ntl, "l_ne_covid": rng.normal(0, 1, n)})
        out = self.m.covid_correlation(grid)
        self.assertEqual(out["n_pairs"], n)
        # Share is constant (0.3): no correlation can come from brightness alone.
        self.assertTrue(np.isnan(out["pearson_r_share"]))

    # ------------------------------------------------------------ export
    def test_exports_keys_intensity_and_mask_comparison(self):
        frame = pd.DataFrame({"province_code": ["01", "01", "79"], "province": ["Ha Noi", "Ha Noi", "HCM"],
                              "pop_density": [4000., 4000., 2000.], "night_poi_count": [1, 0, 1],
                              "masked_non_ne": [False, True, False], "edge_cell": [False, False, True]})
        for year in self.m.NEI_YEARS:
            frame[f"ntl_viirs_{year}"] = [10., 10., 20.]
            frame[f"l_ne_{year}"] = [2., 0., 6.]
            frame[f"l_ne_unmasked_{year}"] = [2., 0., 6.]
            frame[f"l_ne_legacy_{year}"] = [3., 4., 8.]
            frame[f"l_res_road_{year}"] = [8., 6., 14.]
            frame[f"extrapolated_{year}"] = [False, False, True]
            frame[f"n_months_{year}"] = [12, 12, 11]
        did = pd.DataFrame({"group": ["Treatment", "Control"], "mean_decline_pct": [30., 20.]})
        areas = pd.Series({"01": 100.0, "79": 50.0})
        with tempfile.TemporaryDirectory() as directory, patch.object(self.m, "OUTPUT_DIR", Path(directory)):
            final, _ = self.m.step4_validate_and_export(frame, did, None, areas)
            self.assertEqual(len(final), 2 * len(self.m.NEI_YEARS))
            hanoi = final[(final["province_code"] == "01") & (final["year"] == 2021)].iloc[0]
            self.assertAlmostEqual(hanoi["nei"], 0.1)              # sum L_NE / sum NTL = 2 / 20
            self.assertAlmostEqual(hanoi["nei_legacy"], 0.35)
            self.assertAlmostEqual(hanoi["l_ne_density"], 0.02)    # 2 / 100 km²
            self.assertAlmostEqual(hanoi["l_ne_per_1k_pop"], 2 / 2000 * 1000)
            self.assertEqual((hanoi["month"], hanoi["period"], hanoi["frequency"]), (0, "2021", "annual"))
            self.assertEqual(hanoi["n_masked_cells"], 1)
            self.assertEqual(set(final["source"]), {"VIIRS"})
            for name in ["final_nei_province_yearly.csv", "nei_mask_comparison.csv", "did_covid_results.csv",
                         "nei_experimental_metadata.json", "nei_trend_top5_provinces_2014_2025.png",
                         "did_covid_treatment_vs_control.png"]:
                self.assertTrue((Path(directory) / name).is_file(), name)

    def test_mask_comparison_warns_on_large_city_drop(self):
        final = pd.DataFrame({"province_code": ["01", "79"], "province": ["Ha Noi", "HCM"], "year": [2021, 2021],
                              "nei_unmasked": [0.4, 0.3], "nei": [0.1, 0.29]})
        table, warnings = self.m.mask_comparison(final)
        np.testing.assert_allclose(table["nei_change_pct"], [-75, -100 / 30])
        self.assertEqual(len(warnings), 1)
        self.assertIn("Ha Noi", warnings[0])

    # ------------------------------------------------------------ official table
    def experimental_rows(self):
        rows = []
        for code, name in [("01", "Ha Noi"), ("79", "HCM")]:
            for year in (2014, 2015):
                rows.append({"province_code": code, "province": name, "year": year, "month": 0,
                             "period": str(year), "frequency": "annual", "source": "VIIRS",
                             "area_km2": 3300.0, "ntl_sum": 100.0, "l_ne": 2.0, "l_res_road": 90.0,
                             "nei": 0.02, "l_ne_unmasked": 3.0, "nei_unmasked": 0.03,
                             "l_ne_density": 0.1, "population": 1e6, "l_ne_per_1k_pop": 0.002,
                             "n_cells": 10, "n_poi_cells": 2})
        return pd.DataFrame(rows)

    def test_official_table_has_exactly_the_eleven_columns(self):
        table = self.m.official_table(self.experimental_rows(), ["01", "79"], [2014, 2015])
        self.assertEqual(list(table.columns), self.m.OFFICIAL_COLUMNS)
        self.assertEqual(len(self.m.OFFICIAL_COLUMNS), 11)
        self.assertEqual(len(table), 4)
        np.testing.assert_allclose(table["nei_pct"], 2.0)  # 100 * l_ne / cell NTL sum
        for hidden in ["ntl_sum", "ntl_cell_sum", "l_ne_unmasked", "nei_unmasked_pct", "l_ne_density",
                       "population", "l_ne_per_1k_pop", "n_cells", "n_poi_cells", "poi_set", "model",
                       "obs_status", "note"]:
            self.assertNotIn(hidden, table)

    def test_official_table_refuses_incomplete_or_inconsistent_input(self):
        good = self.experimental_rows()
        cases = {
            "missing year": good[good["year"] == 2014],
            "duplicate": pd.concat([good, good.iloc[[0]]]),
            "empty l_ne": good.assign(l_ne=[np.nan, 2, 2, 2]),
            "l_ne above NTL": good.assign(l_ne=[200.0, 2, 2, 2], nei=[2.0, .02, .02, .02]),
            "negative": good.assign(l_res_road=[-1.0, 90, 90, 90]),
        }
        for name, frame in cases.items():
            with self.subTest(case=name), self.assertRaises(ValueError):
                self.m.official_table(frame, ["01", "79"], [2014, 2015])

    def test_official_flag_refuses_trial_options(self):
        for argv in (["--official", "--provinces", "01"], ["--official", "--years", "2021"]):
            with self.subTest(argv=argv), self.assertRaises(SystemExit):
                self.m.main(argv)

    def test_official_run_refuses_the_old_strict_only_poi_file(self):
        old = gpd.GeoDataFrame({"amenity": ["bar"]}, geometry=[Point(105, 21)], crs="EPSG:4326")
        with patch.object(self.m.gpd, "read_file", return_value=old), self.assertRaises(ValueError):
            self.m.step1_init_grid_and_data(None, official=True)

    def test_monthly_nei_one_model_per_month_and_missing_months_absent(self):
        grid = self.residual_grid()
        grid["edge_cell"] = False
        grid.loc[[5, 15], "night_poi_count"] = 3
        base = grid["ntl_viirs_2021"].to_numpy()
        bright = base.copy(); bright[5] += 20
        images = {"2021-01": [("a.tif", None)], "2021-02": [("b.tif", None)]}
        values = {"a.tif": bright, "b.tif": base}
        with patch.object(self.m, "NEI_YEARS", [2021]), \
             patch.object(self.m, "monthly_files", side_effect=lambda src, a, b: [images[a]] if a in images else []), \
             patch.object(self.m, "viirs_cell_means", side_effect=lambda g, group: values[group[0][0]]):
            frames, diagnostics = self.m.monthly_nei(grid, pd.Series({"01": 1000.0}))
        table = self.m.monthly_table(frames)
        self.assertEqual(list(table.columns), self.m.OFFICIAL_COLUMNS)
        self.assertEqual(table["period"].tolist(), ["2021-01", "2021-02"])  # 10 months without image absent
        self.assertEqual(set(table["frequency"]), {"monthly"})
        self.assertGreater(table.loc[0, "nei_pct"], table.loc[1, "nei_pct"])
        self.assertEqual(len(diagnostics), 2)
        self.assertFalse([c for c in grid.columns if c.endswith("_202101")])  # memory released

    def test_official_monthly_refuses_trial_options(self):
        with self.assertRaises(SystemExit):
            self.m.main(["--official-monthly", "--provinces", "01"])
        with self.assertRaises(SystemExit):
            self.m.main(["--official-monthly", "--official"])


if __name__ == "__main__":
    unittest.main()

"""Offline checks for research/nei/01_fetch_data_config.py (OSM config and night-POI filter)."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

try:
    import geopandas as gpd
    import osmium  # noqa: F401
    import pandas as pd
    from shapely.geometry import Point, box
except ImportError:  # optional research dependencies
    gpd = None

ROOT = Path(__file__).resolve().parents[1]


def load_config():
    spec = importlib.util.spec_from_file_location("nei_fetch_config", ROOT / "research/nei/01_fetch_data_config.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@unittest.skipIf(gpd is None, "geopandas/osmium not installed")
class FetchDataConfigTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = load_config()

    def test_configuration(self):
        config = self.config.PROJECT_CONFIG
        self.assertEqual(len(self.config.VIETNAM_PROVINCES), 63)
        self.assertEqual(len(set(self.config.VIETNAM_PROVINCES)), 63)
        self.assertEqual(config["AREA_CRS"], "EPSG:6933")
        self.assertEqual(config["VIIRS_BACKGROUND"], 0.5)
        self.assertEqual(config["MIN_CLOUD_FREE_OBS"], 2)
        self.assertEqual(config["NEI_YEARS"], list(range(2014, 2026)))
        # Baseline = same calendar months one year before COVID, not a span with lockdowns.
        self.assertEqual(config["COVID_BASELINE"], {"start": "2019-07", "end": "2019-09"})
        self.assertEqual(config["COVID_LOCKDOWN"], {"start": "2021-07", "end": "2021-09"})
        self.assertEqual(self.config.LIT_AGRICULTURE_PROVINCES, {"60", "80", "82"})
        self.assertEqual(Path(self.config.DEFAULT_BOUNDARIES).parts[-5:],
                         ("backend", "core", "ranh_gioi", "config", "boundaries.geojson"))
        self.assertIn("experimental_nei", self.config.OUTPUT_DIR)

    def test_opening_hours(self):
        late = self.config._is_open_past_22
        accepted = [
            "24/7", "Mo-Su 08:00-23:00", "18:00-02:00", "20:00-00:00",
            "00:00-24:00", "10:00-22:01", "09:00-12:00,18:00-23:00",
            "Mo-Fr 09:00-21:00; Sa-Su 10:00-23:00", "Fr 20:00-02:00 open",
            "sunset-sunrise", "22:00+", "Mo-Su 19:00+",
        ]
        rejected = [
            None, float("nan"), pd.NA, [], "", "off", "closed", "unknown",
            "09:00-21:59", "09:00-22:00", "24/7 off", "10:00-23:00 closed",
            "25:00-26:00", "18:90-23:00", "18:00-24:30", "10:00-10:00",
            '"24/7"', '"18:00-23:00"', '09:00-21:00 "sometimes 24/7"',
            "Mo-Su 10:00-23:00; PH off", "08:00+",
        ]
        for value in accepted:
            with self.subTest(value=value):
                self.assertTrue(late(value))
        for value in rejected:
            with self.subTest(value=value):
                self.assertFalse(late(value))

    def test_open_at_viirs_overpass(self):
        at = lambda value: self.config._is_open_at(value, 90)  # 01:30
        for value in ["24/7", "18:00-02:00", "sunset-sunrise", "00:00-24:00"]:
            with self.subTest(value=value):
                self.assertTrue(at(value))
        for value in ["18:00-23:00", "20:00-00:00", "22:00+", "18:00-01:30", None, "off"]:
            with self.subTest(value=value):
                self.assertFalse(at(value))

    def test_closed_values(self):
        closed = self.config._is_closed
        for value in ["off", "closed", "Mo-Su off", "24/7 off", "10:00-23:00 closed", '"note" off']:
            with self.subTest(value=value):
                self.assertTrue(closed(value))
        for value in [None, "", "24/7", "Mo-Su 10:00-23:00; PH off", "unknown"]:
            with self.subTest(value=value):
                self.assertFalse(closed(value))

    def test_strict_filter(self):
        frame = gpd.GeoDataFrame({
            "amenity": ["bar", "pub", "nightclub", "restaurant", "cafe", None, None, "bar"],
            "shop": [None] * 6 + ["supermarket", None],
            "tourism": [None] * 5 + ["hotel", None, None],
            "opening_hours": [None, "off", None, "18:00-02:00", None, "24/7", "08:00-22:00", "closed"],
            "geometry": [Point(105, 21)] * 8,
        }, crs="EPSG:4326")
        result = self.config._filter_strict_night_pois(frame)
        # The pub marked "off" and the bar marked "closed" are dropped.
        self.assertEqual(list(result.index), [0, 2, 3, 5])
        self.assertEqual(result["open_at_0130"].tolist(), [False, False, True, True])
        self.assertEqual(result["open_past_22"].tolist(), [False, False, True, True])
        self.assertEqual(len(self.config._filter_strict_night_pois(frame.drop(columns="opening_hours"))), 4)
        self.assertEqual(len(self.config._filter_strict_night_pois(frame.drop(columns="amenity"))), 2)

    def test_flag_keeps_all_but_closed(self):
        frame = gpd.GeoDataFrame({
            "amenity": ["cafe", "restaurant", "bar", "pub"],
            "opening_hours": [None, "07:00-21:00", None, "off"],
            "geometry": [Point(105, 21)] * 4}, crs="EPSG:4326")
        flagged = self.config._flag_night_pois(frame)
        self.assertEqual(list(flagged.index), [0, 1, 2])
        self.assertEqual(flagged["strict"].tolist(), [False, False, True])

    def test_non_ne_source_tags(self):
        matches = self.config._matches
        sources = self.config.NON_NE_SOURCES
        self.assertTrue(matches({"harbour": "yes"}, sources["port"]))
        self.assertTrue(matches({"landuse": "port"}, sources["port"]))
        self.assertTrue(matches({"aeroway": "aerodrome"}, sources["airport"]))
        self.assertTrue(matches({"landuse": "orchard"}, sources["lit_agriculture"]))
        self.assertFalse(matches({"harbour": ""}, sources["port"]))
        self.assertFalse(matches({"aeroway": "runway"}, sources["airport"]))
        self.assertTrue(matches({"landuse": "residential"}, self.config.BASELINE_TAGS))
        self.assertTrue(matches({"building": "house"}, self.config.BASELINE_TAGS))

    def test_pbf_read_filter_clip_and_export(self):
        import osmium
        config = self.config
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pbf = root / "tiny.osm.pbf"
            with osmium.SimpleWriter(str(pbf)) as writer:
                for i, location in enumerate([(105.1, 21.1), (105.2, 21.2), (105.3, 21.3),
                                              (104.5, 21.4), (105.5, 21.4), (105.6, 21.6), (105.7, 21.6),
                                              (105.7, 21.7), (105.4, 21.5), (105.45, 21.5)], 1):
                    tags = {1: {"amenity": "bar"}, 2: {"amenity": "cafe"},
                            3: {"shop": "convenience", "opening_hours": "24/7"},
                            9: {"amenity": "pub", "opening_hours": "off"}}.get(i, {})
                    writer.add_node(osmium.osm.mutable.Node(id=i, location=location, tags=tags))
                writer.add_way(osmium.osm.mutable.Way(id=10, nodes=[4, 5], tags={"highway": "primary"}))
                writer.add_way(osmium.osm.mutable.Way(id=11, nodes=[6, 7, 8, 6], tags={"building": "residential"}))
                writer.add_way(osmium.osm.mutable.Way(id=12, nodes=[6, 7, 8, 6]))
                writer.add_way(osmium.osm.mutable.Way(id=13, nodes=[9, 10], tags={"aeroway": "runway"}))
                writer.add_relation(osmium.osm.mutable.Relation(id=20, members=[("w", 12, "outer")],
                                    tags={"type": "multipolygon", "landuse": "industrial"}))
            boundaries = gpd.GeoDataFrame({"ma_tinh": ["27"], "ten_tinh": ["Bac Ninh"],
                                           "geometry": [box(105, 21, 106, 22)]}, crs="EPSG:4326")
            boundary_path = root / "boundaries.gpkg"
            boundaries.to_file(boundary_path)
            with patch("socket.socket.connect", side_effect=AssertionError("Network forbidden")):
                night, baseline = config.fetch_osm_data(["27"], pbf, root / "out", boundary_path)
            # Set "all": the cafe without hours is kept, the pub marked "off" is not.
            self.assertEqual(set(night["osm_id"]), {"1", "2", "3"})
            self.assertEqual(set(night.loc[night["strict"], "osm_id"]), {"1", "3"})
            self.assertEqual(set(baseline["osm_id"]), {"10", "11", "20"})
            self.assertEqual(baseline.loc[baseline["osm_id"] == "20", "osm_type"].iloc[0], "relation")
            self.assertTrue((baseline.bounds.minx >= 105).all())
            self.assertTrue((night["province_code"] == "27").all())
            saved = gpd.read_file(root / "out/osm_night_pois_vn.gpkg")
            self.assertEqual(len(saved), 3)
            self.assertIn("strict", saved)
            report = (root / "out/osm_extraction_report.json").read_text(encoding="utf-8")
            self.assertIn('"provinces_below_min_night_pois": [\n    "27"', report)
            self.assertIn('"night_closed_dropped": 1', report)
            self.assertIn('"night_strict": 2', report)
            with self.assertRaises(FileExistsError):
                config.fetch_osm_data(["27"], pbf, root / "out", boundary_path)
            with self.assertRaises(ValueError):
                config.fetch_osm_data(["99"], pbf, root / "bad", boundary_path)


if __name__ == "__main__":
    unittest.main()

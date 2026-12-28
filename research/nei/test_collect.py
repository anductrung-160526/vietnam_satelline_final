"""Offline smoke tests; no credentials, network, or real data required."""
import argparse
from pathlib import Path
import tempfile
import unittest
import zipfile

from collect import years_arg, snapshot, extract_osm, parser, stage_drive


class CollectTests(unittest.TestCase):
    def test_years(self):
        self.assertEqual(years_arg('2020:2024'), [2020, 2021, 2022, 2023, 2024])
        self.assertEqual(years_arg('2024'), [2024])
        self.assertEqual(snapshot(2024), '250101')
        for invalid in ('2019', '2024:2020', '2025', 'abc', '2020:2021:2022'):
            with self.assertRaises(argparse.ArgumentTypeError):
                years_arg(invalid)

    def test_extract_only_allowed_layers(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            archive = root / 'osm.zip'
            required = ['landuse_a', 'pois', 'pois_a', 'buildings_a', 'roads']
            with zipfile.ZipFile(archive, 'w') as z:
                for kind in required:
                    z.writestr(f'folder/gis_osm_{kind}_free_1.shp', 'fixture')
                z.writestr('unrelated.txt', 'not extracted')
            out = root / 'extract'
            extract_osm(archive, out)
            self.assertEqual(len(list(out.glob('*.shp'))), 5)
            self.assertFalse((out / 'unrelated.txt').exists())
            extract_osm(archive, out)

    def test_stage_drive(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            src = root / 'drive' / 'NEI_VIIRS_Vietnam'
            src.mkdir(parents=True)
            (src / 'VN_VIIRS_2024_01.tif').write_bytes(b'fixture')
            args = parser().parse_args(['--root', str(root / 'data'), 'stage-drive', '--drive-dir', str(root / 'drive')])
            stage_drive(args)
            dest = args.root / 'raw/VIIRS/VN_VIIRS_2024_01.tif'
            self.assertEqual(dest.read_bytes(), b'fixture')
            stage_drive(args)


if __name__ == '__main__':
    unittest.main()

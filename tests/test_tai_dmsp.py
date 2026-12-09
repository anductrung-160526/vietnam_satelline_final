"""Phần không cần Earth Engine của scripts/tai_dmsp_len_drive.py."""
import importlib.util
import json
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('tai_dmsp', Path(__file__).resolve().parent.parent / 'scripts' / 'tai_dmsp_len_drive.py')
tai = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tai)

IDS = ['F152004', 'F162004', 'F152007', 'F162007', 'F162009', 'F182010', 'F182013']


def test_newest_satellite_per_year():
    assert tai.newest_satellite(IDS, 2004) == 'F162004'
    assert tai.newest_satellite(IDS, 2007) == 'F162007'
    assert tai.newest_satellite(IDS, 2010) == 'F182010'
    with pytest.raises(ValueError):
        tai.newest_satellite(IDS, 2005)


def _boundaries(tmp_path, n=63):
    features = [{'type': 'Feature', 'properties': {'province_code': f'{i:02d}', 'province_name': f'T{i}'},
                 'geometry': {'type': 'Polygon', 'coordinates': [[[i, 0], [i + 1, 0], [i + 1, 1], [i, 1], [i, 0]]]}}
                for i in range(1, n + 1)]
    path = tmp_path / 'p.geojson'
    path.write_text(json.dumps({'type': 'FeatureCollection', 'features': features}), encoding='utf-8')
    return path


def test_plan_has_one_national_and_63_province_images_per_year(tmp_path):
    provinces = tai.load_provinces(_boundaries(tmp_path))
    jobs = tai.plan(provinces, [2004, 2010], {2004: 'F162004', 2010: 'F182010'})
    assert len(jobs) == 2 * 64 and len({j[0] for j in jobs}) == len(jobs)
    assert jobs[0][:3] == ('VN_DMSP_2004_F16', tai.FOLDER_NATIONAL, 'VN')
    assert ('01_DMSP_2010_F18', tai.FOLDER_PROVINCE, '01', 2010, 'F182010') in jobs


def test_refuses_boundaries_without_63_provinces(tmp_path):
    with pytest.raises(ValueError):
        tai.load_provinces(_boundaries(tmp_path, 62))


def test_refuses_years_outside_dmsp_period():
    with pytest.raises(SystemExit):
        tai.main(['--project', 'x', '--years', '2014'])

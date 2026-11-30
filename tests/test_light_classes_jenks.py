"""Bộ phân lớp Jenks chạy đầu-cuối trên ẢNH TỔNG HỢP, cho cả VIIRS và DMSP.

Mọi ảnh và mọi con số ở đây do test tự dựng; KHÔNG phải dữ liệu vệ tinh thật và
không có mốc thật nào của dự án trong tệp này. Cần rasterio.
"""
import json
import sqlite3

import numpy as np
import pytest

rasterio = pytest.importorskip('rasterio')
from rasterio.transform import from_origin

from backend.core import jenks
from backend.data.build_light_classes import (build, choose_thresholds, classify_image,
                                              saved_areas, validate_method)
from backend.data.build_indices import mo
from backend.data.load_demo import SCHEMA


def raster(path, values, nodata=-9999.0):
    values = np.asarray(values, dtype='float32')
    with rasterio.open(path, 'w', driver='GTiff', width=values.shape[1], height=values.shape[0],
                       count=1, dtype='float32', crs='EPSG:6933', nodata=nodata,
                       transform=from_origin(0, 1000, 1000, 1000)) as image:
        image.write(values, 1)
        image.set_band_description(1, 'avg_rad')
    return path


def database(tmp_path, rows):
    db = tmp_path/'test.db'
    con = mo(db)
    con.executescript(SCHEMA.read_text(encoding='utf-8'))
    con.executemany('INSERT INTO demo_asset VALUES(?,?,?,?,?,?,?)', rows)
    con.commit()
    con.close()
    return db


def test_viirs_build_ghi_method_jenks_va_khong_co_nam_tham_chieu(tmp_path):
    paths = []
    for year, scale in ((2014, 1.0), (2015, 1.0)):
        p = raster(tmp_path/f'viirs_{year}.tif', [[0.1, 0.8, 3.0*scale, 9.0*scale, 40.0*scale, -9999]])
        paths.append(('01', year, 0, 'processed', str(p), 'VIIRS', '[]'))
    db = database(tmp_path, paths)
    report = build(tmp_path, db, 'VIIRS')
    method = json.loads((tmp_path/'cog/light_classes').glob('*/method.json').__next__().read_text(encoding='utf-8'))
    assert method['method'] == 'JENKS_LI2024_MEAN_IMAGE'
    assert method['source'] == 'VIIRS' and method['unit'] == 'nW/cm²/sr'
    assert method['reference_year'] == 0            # bộ Jenks không có năm tham chiếu
    assert method['mean_period_years'] == [2014, 2015]
    assert method['mean_period_complete'] is False  # 2014-2025 chỉ có hai năm
    assert method['bin_mode'] == 'linear' and method['bins'] == 2048
    assert method['class_names'] == jenks.TEN_LOP and method['jenks_k'] == 4
    assert report['breaks'][0] == 0.5 and len(report['breaks']) == 4
    assert validate_method(method, 'VIIRS') == report['breaks']
    with pytest.raises(ValueError, match='không áp cho DMSP'):
        validate_method(method, 'DMSP')
    with sqlite3.connect(db) as con:
        units = {r[0] for r in con.execute('SELECT unit FROM light_class')}
        sources = {r[0] for r in con.execute('SELECT source FROM light_class')}
        years = {r[0] for r in con.execute('SELECT year FROM light_class')}
        ref = {r[0] for r in con.execute('SELECT reference_year FROM light_class_summary')}
    assert units == {'nW/cm²/sr'} and sources == {'VIIRS'} and years == {2014, 2015} and ref == {0}
    assert list((tmp_path/'cog/light_classes').glob('*/01_VIIRS_2014_00_classes.tif'))


def test_dmsp_build_dung_bo_moc_dn_rieng(tmp_path):
    rows = [('01', year, 0, 'processed',
             str(raster(tmp_path/f'dmsp_{year}.tif', [[0, 2, 6, 20, 55, -9999]])),
             'DMSP', '[]') for year in (2004, 2005)]
    db = database(tmp_path, rows)
    report = build(tmp_path, db, 'DMSP')
    assert report['unit'] == 'DN'
    breaks = report['breaks']
    assert breaks[0] == 1.0 and all(float(b).is_integer() for b in breaks)
    method = json.loads((tmp_path/'cog/light_classes').glob('*/method.json').__next__().read_text(encoding='utf-8'))
    assert method['bin_mode'] == 'integer_dn' and method['source'] == 'DMSP'
    assert 'F16' in method['known_limitation'] and 'F18' in method['known_limitation']
    with sqlite3.connect(db) as con:
        units = {r[0] for r in con.execute('SELECT unit FROM light_class')}
    assert units == {'DN'}
    assert list((tmp_path/'cog/light_classes').glob('*/01_DMSP_2004_00_classes.tif'))


def test_khong_ap_bo_moc_cua_nguon_kia_len_anh(tmp_path):
    source = raster(tmp_path/'source.tif', [[0, 2, 6, 20, 55, -9999]])
    target = tmp_path/'classes.tif'
    viirs, dmsp = [0.5, 4.0, 16.0, 37.0], [1.0, 10.0, 30.0, 50.0]
    with pytest.raises(ValueError, match='không thuộc nguồn DMSP'):
        classify_image(source, target, viirs, 0, 'DMSP')
    with pytest.raises(ValueError, match='không thuộc nguồn VIIRS'):
        classify_image(source, target, dmsp, 0, 'VIIRS')
    classify_image(source, target, dmsp, 0, 'DMSP')
    with pytest.raises(ValueError, match='không thuộc nguồn VIIRS'):
        saved_areas(target, source, dmsp, 0, kind='VIIRS')


def test_dien_tich_sang_theo_nguong_sang_chu_khong_theo_ma_lop(tmp_path):
    # Mốc Jenks giả định 4,0 nằm TRÊN ngưỡng sáng 1,5: pixel 2,0 là lớp 1 nhưng vẫn sáng.
    source = raster(tmp_path/'source.tif', [[0.2, 2.0, 20.0]])
    target = tmp_path/'classes.tif'
    breaks = [0.5, 4.0, 16.0, 37.0]
    classify_image(source, target, breaks, 0, 'VIIRS')
    checked = saved_areas(target, source, breaks, 0, details=True, kind='VIIRS')
    with rasterio.open(target) as image:
        assert image.read(1).tolist() == [[0, 1, 3]]
    pixel = checked['valid_area_km2']/3
    assert checked['lit_threshold'] == 1.5
    assert checked['lit_area_km2'] == pytest.approx(2*pixel)   # cả 2,0 và 20,0
    assert checked['areas'][2] == 0                            # không pixel nào ở lớp 2


def test_choose_thresholds_canh_bao_giai_doan_thieu_va_tu_choi_2013(tmp_path, capsys):
    p = raster(tmp_path/'v.tif', [[0.6, 3.0, 11.0, 44.0]])
    assets = [dict(province_code='01', year=2020, month=0, path=str(p))]
    breaks, detail = choose_thresholds(assets, 'VIIRS', expected_codes={'01'})
    out = capsys.readouterr().out
    assert 'CẢNH BÁO' in out and 'chỉ có 1/12 năm' in out
    assert detail['missing_years'] and 2020 not in detail['missing_years']
    assert detail['pixels'] == 4 and breaks[0] == 0.5
    # Ảnh tháng và VIIRS 2013 không vào ảnh trung bình.
    with pytest.raises(ValueError, match='Không có ảnh VIIRS theo năm'):
        choose_thresholds([dict(province_code='01', year=2020, month=3, path=str(p))], 'VIIRS')
    with pytest.raises(ValueError, match='Không có ảnh VIIRS theo năm'):
        choose_thresholds([dict(province_code='01', year=2013, month=0, path=str(p))], 'VIIRS')


def test_xoa_ban_kiem_chung_cu_cua_anh_phan_lop_da_bi_thay(tmp_path):
    """Lượt mới ghi ảnh phân lớp mới, nên bản kiểm chứng cũ của ảnh đó phải biến mất.

    Giữ lại thì backend/api/provenance.py so chữ ký thấy lệch và báo "Ảnh nguồn/bản
    xuất đã đổi hoặc mất", chặn lớp bản đồ dù ảnh mới hợp lệ.
    """
    rows = [('01', year, 0, 'processed',
             str(raster(tmp_path/f'v_{year}.tif', [[0.1, 0.8, 3.0, 9.0, 40.0, -9999]])),
             'VIIRS', '[]') for year in (2020, 2021)]
    db = database(tmp_path, rows)
    with sqlite3.connect(db) as con:
        con.executemany('INSERT INTO demo_asset_check VALUES(?,?,?,?,?)', [
            ('01', 2020, 0, 'classes', json.dumps({'source': {'path': 'cu.tif', 'sha256': 'cu'}})),
            ('01', 2020, 0, 'processed', json.dumps({'source': {'path': 'giu.tif', 'sha256': 'giu'}}))])
    build(tmp_path, db, 'VIIRS')
    with sqlite3.connect(db) as con:
        con.row_factory = sqlite3.Row
        con_rows = [dict(r) for r in con.execute('SELECT * FROM demo_asset_check')]
    kinds = {r['kind'] for r in con_rows}
    assert 'classes' not in kinds          # bản kiểm chứng cũ đã bị xoá
    assert 'processed' in kinds            # ảnh bức xạ nguồn không bị đụng tới

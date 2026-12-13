"""Gói bàn giao theo kế hoạch quản lý dữ liệu: log, codebook, xlsx/dta, biên bản kiểm tra."""
import csv
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import goi_ban_giao as bg  # noqa: E402


def _csv(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8-sig', newline='') as s:
        w = csv.writer(s)
        w.writerow(header)
        w.writerows(rows)


def _read(path):
    with path.open(encoding='utf-8-sig', newline='') as s:
        return list(csv.reader(s))


def test_download_log_keeps_only_night_images(tmp_path):
    log = tmp_path / 'VN_NTL_Panel_2004_2025' / 'logs' / 'nhat_ky_cap_nhat.txt'
    log.parent.mkdir(parents=True)
    log.write_text('Ngày cập nhật | Người thực hiện | Loại ảnh cập nhật | Nội dung chi tiết\n'
                   '2026-11-20 14:03:11 | AD | VIIRS | 01 Hà Nội 2024-01: a.tif (1.2 MB)\n'
                   '2026-11-20 14:04:00 | AD | Landsat | 01 Hà Nội 2024: b.tif\n'
                   '2026-11-21 08:00:00 | AD | DMSP | VN 2010: c.tif\n'
                   '2026-11-21 09:00:00 | AD | Chuyển cấu trúc | 10 file\n', encoding='utf-8')
    rows = bg.nhat_ky_tai_anh(log.parent.parent)
    assert rows == [['20/11/2026 14:03:11', 'AD', 'VIIRS', '01 Hà Nội 2024-01: a.tif (1.2 MB)'],
                    ['21/11/2026 08:00:00', 'AD', 'DMSP', 'VN 2010: c.tif']]


def test_error_log_lists_failures_and_retries(tmp_path):
    state = tmp_path / '_control' / '001_011' / '.local_state' / 'state.json'
    state.parent.mkdir(parents=True)
    p = dict(ma_tinh='01', ten_tinh='Hà Nội')
    jobs = {
        'a': dict(product='VIIRS_MONTHLY', province=p, period='2024-01', status='DONE_LOCAL', attempt=1),
        'b': dict(product='VIIRS_MONTHLY', province=p, period='2024-02', status='DONE_LOCAL', attempt=3),
        'c': dict(product='VIIRS_MONTHLY', province=p, period='2024-03', status='FAILED', attempt=4, error_type='HttpError'),
        'd': dict(product='DMSP', province=p, period='2010', status='INSUFFICIENT_QUALITY', attempt=1, error='NO_VALID_PIXELS'),
        'e': dict(product='LANDSAT', province=p, period='2010', status='FAILED', attempt=4),
    }
    state.write_text(json.dumps(dict(jobs=jobs)), encoding='utf-8')
    rows = bg.loi_xu_ly(tmp_path / '_control')
    assert [r[3] for r in rows] == ['2010', '2024-02', '2024-03']
    assert rows[0][4] == 'Có ảnh nhưng không có pixel hợp lệ' and rows[0][5] == 'NO_VALID_PIXELS'
    assert rows[1][4] == 'Thành công sau 3 lần thử'
    assert rows[2][4].startswith('Thất bại') and rows[2][5] == 'HttpError' and rows[2][7] == '001_011'


def test_update_log_uses_plan_header_and_fixes_old_file(tmp_path):
    log = tmp_path / 'nhat_ky_cap_nhat.csv'
    _csv(log, ['Ngày cập nhật', 'Người thực hiện', 'Loại ảnh', 'Nội dung'],
         [['01/12/2026', 'A', 'VIIRS/bảng chỉ số', 'Chép 10 tệp']])
    bg.nhat_ky_cap_nhat(log, [['13/12/2026', 'A', 'DMSP', 'Sắp xếp']])
    rows = _read(log)
    assert rows[0] == bg.LOG_HEADER
    assert rows[1][2] == 'VIIRS' and rows[2] == ['13/12/2026', 'A', 'DMSP', 'Sắp xếp']


def test_xlsx_and_dta_keep_codes_and_labels(tmp_path):
    path = tmp_path / 'ntl_annual.csv'
    _csv(path, ['province_code', 'province_name', 'year', 'source', 'sol', 'note'],
         [['01', 'Hà Nội', 2010, 'DMSP', 12.5, ''], ['02', 'Hà Giang', 2010, 'DMSP', '', 'x']])
    assert bg.can_xuat(path)
    bg.xuat_dinh_dang(path)
    assert not bg.can_xuat(path)
    excel = pd.read_excel(path.with_suffix('.xlsx'), dtype={'province_code': str})
    assert list(excel['province_code']) == ['01', '02']
    with pd.io.stata.StataReader(path.with_suffix('.dta')) as reader:
        labels = reader.variable_labels()
        stata = reader.read()
    assert list(stata['province_code']) == ['01', '02'] and pd.isna(stata['sol'][1])
    assert labels['sol'].startswith('Tổng ánh sáng đêm')


def test_codebook_maps_plan_names_to_columns():
    rows = bg.codebook({'ntl_annual': ['province_code', 'year', 'sol', 'sol_density', 'sol_change_pct']})
    by = {r[1]: r for r in rows}
    assert set(by) == {'province_code', 'year', 'sol', 'sol_density', 'sol_change_pct'}
    assert by['province_code'][0] == 'ma_tinh' and by['sol'][0] == 'sol_ntl'
    assert by['sol_density'][0] == 'mat_do_ntl' and by['sol_change_pct'][0] == 'thay_doi_ntl'
    assert by['sol'][3] == 'Numeric' and by['sol'][5] == 'ntl_annual'


def test_report_checks_tables_and_images(tmp_path):
    pkg = tmp_path / 'VN_NTL_Panel_2004_2025'
    rows = [[f'{i:02}', 2020, 0, 'VIIRS', 1.0 + i, 'A'] for i in range(1, 64)]
    _csv(pkg / 'data_processed' / 'ntl_annual.csv',
         ['province_code', 'year', 'month', 'source', 'sol', 'obs_status'], rows)
    _csv(pkg / 'data_processed' / 'ntl_monthly.csv',
         ['province_code', 'year', 'month', 'source', 'sol'], rows[:2] + [rows[0]])
    tif = pkg / 'data_intermediate' / 'VIIRS_MONTHLY' / '01_Ha_Noi' / '01_VIIRS_2020-01_filtered.tif'
    tif.parent.mkdir(parents=True)
    tif.write_bytes(b'x')
    text = bg.bien_ban(pkg, 'Người A', [])
    line = next(l for l in text.splitlines() if 'ntl_annual.csv' in l and l.startswith('|'))
    assert '| 63 |' in line and 'Đạt' in line
    bad = next(l for l in text.splitlines() if 'ntl_monthly.csv' in l and l.startswith('|'))
    assert 'Cần xem lại' in bad and '| 1 |' in bad   # trùng khoá, thiếu tỉnh
    assert '| 2020 |' in text and 'Người A' in text
    assert 'Không có lượt tải ảnh đêm nào lỗi' in text


def test_code_filter_drops_notes_and_private_drive_id():
    assert bg._lay_ma('task_pipeline/local.py') and bg._lay_ma('province_pipeline/config/provinces.json')
    assert not bg._lay_ma('task_pipeline/SETUP_LUONG_GEE_VI.md')
    assert not bg._lay_ma('pipeline_core/__pycache__/utils.cpython-312.pyc')
    cleaned = json.loads(bg._lam_sach('c.json', json.dumps(dict(project='p', drive_root_id='abc')).encode()))
    assert cleaned == dict(project='p', drive_root_id='')


def test_full_package_matches_plan(tmp_path, monkeypatch):
    import sqlite3
    import dung_goi_ntl_drive as dg
    monkeypatch.setattr(bg, 'ma_xu_ly', lambda: [('task_pipeline/local.py', b'print(1)\n')])
    e = tmp_path / 'E' / 'VN_NTL_Panel_2004_2025'
    rows = [[f'{i:02}', 'X', 2020, 0, 'VIIRS', 1.0 + i] for i in range(1, 64)]
    _csv(e / 'data_processed' / 'ntl_annual.csv', ['province_code', 'province_name', 'year', 'month', 'source', 'sol'], rows)
    for sub, name in [('raw_data/NTL/VIIRS/01_Ha_Noi', '01_VIIRS_2020-01.tif'),
                      ('data_intermediate/VIIRS_MONTHLY/01_Ha_Noi', '01_VIIRS_2020-01_filtered.tif'),
                      ('data_intermediate/VIIRS_ANNUAL/01_Ha_Noi', '01_VIIRS_2020_annual.tif')]:
        (e / sub).mkdir(parents=True)
        (e / sub / name).write_bytes(b'tif')
    (e / 'logs').mkdir()
    (e / 'logs' / 'nhat_ky_cap_nhat.txt').write_text(
        '2026-11-20 14:03:11 | AD | VIIRS | 01 Hà Nội 2020-01: 01_VIIRS_2020-01.tif\n', encoding='utf-8')
    state = e.parent / '_control' / '001_011' / '.local_state' / 'state.json'
    state.parent.mkdir(parents=True)
    state.write_text(json.dumps(dict(jobs={'x': dict(product='VIIRS_MONTHLY', province=dict(ma_tinh='01', ten_tinh='Hà Nội'),
                                                     period='2020-02', status='FAILED', attempt=4)})), encoding='utf-8')
    db = tmp_path / 'app.db'
    sqlite3.connect(db).close()
    geo = tmp_path / 'provinces.geojson'
    geo.write_text(json.dumps(dict(type='FeatureCollection', features=[
        dict(type='Feature', properties=dict(province_code=f'{i:02}', province_name=f'Tinh {i}'), geometry=None)
        for i in range(1, 64)])), encoding='utf-8')
    dich = tmp_path / 'Drive'
    stale = dich / 'VN_NTL_Panel_2004_2025' / 'docs' / 'TINH_TRANG.md'
    stale.parent.mkdir(parents=True)
    stale.write_text('cũ', encoding='utf-8')
    assert dg.main(['--dich', str(dich), '--e-goi', str(e), '--db', str(db), '--nguoi', 'Người A', '--boundaries', str(geo), '--apply']) == 0
    pkg = dich / 'VN_NTL_Panel_2004_2025'
    for rel in ['README.md', 'data_processed/ntl_annual.xlsx', 'data_processed/ntl_annual.dta',
                'metadata/CODEBOOK.csv', 'metadata/CODEBOOK.xlsx', 'metadata/TRICH_DAN_NGUON_ANH.md',
                'code/xu_ly_anh/task_pipeline/local.py', 'code/research/nei/02_extract_L_NE.py',
                'docs/HUONG_DAN_CAP_NHAT.md', 'docs/BIEN_BAN_KIEM_TRA_DU_LIEU.md',
                'dashboard/HUONG_DAN_SU_DUNG.md', 'data_intermediate/VIIRS_ANNUAL/01_Ha_Noi/01_VIIRS_2020_annual.tif',
                'logs/nhat_ky_tai_anh.csv', 'logs/loi_xu_ly.csv', 'logs/nhat_ky_cap_nhat.csv']:
        assert (pkg / rel).is_file(), rel
    assert not stale.exists()
    assert _read(pkg / 'logs' / 'nhat_ky_cap_nhat.csv')[0] == bg.LOG_HEADER
    assert _read(pkg / 'logs' / 'nhat_ky_cap_nhat.csv')[1][2] == 'VIIRS'
    assert len(_read(pkg / 'logs' / 'loi_xu_ly.csv')) == 2
    readme = (pkg / 'README.md').read_text(encoding='utf-8')
    assert 'Môi trường chạy mã xử lý ảnh' in readme and 'VIIRS_ANNUAL' in readme
    assert 'Đạt' in (pkg / 'docs' / 'BIEN_BAN_KIEM_TRA_DU_LIEU.md').read_text(encoding='utf-8')

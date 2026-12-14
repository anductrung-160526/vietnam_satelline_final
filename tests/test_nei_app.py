"""Bảng chính thức nei_annual: nạp, API, màn kinh tế, Export.

Theo CLAUDE.md (mục NEI): đúng 11 cột, không trả các trường đã loại khỏi
app, không cảnh báo NEI, bảng rỗng hoặc chưa có thì app vẫn chạy.
"""
import csv
import io
import sqlite3
import zipfile

import pytest
from fastapi.testclient import TestClient

from backend.api.main import app
from backend.data import build_indices
from backend.data.load_nei import COLUMNS, load
from test_integration_f import integrated  # noqa: F401  (fixture)

HIDDEN = {'l_ne_per_1k_pop', 'population', 'population_source', 'n_cells', 'n_poi_cells',
          'n_masked_cells', 'n_edge_cells', 'n_extrapolated_cells', 'cell_months_used', 'poi_set',
          'model', 'obs_status', 'note', 'l_ne_unmasked', 'nei_unmasked_pct', 'l_ne_density',
          'ntl_cell_sum', 'ntl_sum'}


def provinces(db):
    with sqlite3.connect(db) as connection:
        return [r for r in connection.execute('SELECT province_code,province_name FROM province ORDER BY number')]


def write_csv(path, rows, header=COLUMNS):
    with path.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=header, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)
    return path


def official_rows(db):
    rows = []
    for i, (code, name) in enumerate(provinces(db)):
        for year in range(2014, 2026):
            rows.append(dict(province_code=code, province_name=name, year=year, month=0, period=str(year),
                             frequency='annual', source='VIIRS', area_km2=1000.0, l_res_road=50.0 + i,
                             l_ne=float(i % 7), nei_pct=float(i % 7) / 2))
    return rows


@pytest.fixture
def database(tmp_path, monkeypatch):
    db = tmp_path / 'vngis.db'
    build_indices.build(str(tmp_path), db, repo_fallback=False)
    monkeypatch.setenv('VNGIS_DB', str(db))
    return db


def test_loader_replaces_only_nei_rows_and_records_provenance(database, tmp_path):
    rows = official_rows(database)
    path = write_csv(tmp_path / 'nei_annual.csv', rows)
    (tmp_path / 'metadata').mkdir()
    (tmp_path / 'metadata' / 'nei_method.json').write_text('{}', encoding='utf-8')
    report = load(path, database)
    assert report['rows'] == 63 * 12 == len(rows) and report['backup'] and report['method_found']
    report = load(path, database)  # nạp lại: thay, không nhân đôi
    with sqlite3.connect(database) as connection:
        assert connection.execute('SELECT COUNT(*) FROM nei_annual').fetchone()[0] == 756
        assert connection.execute('SELECT COUNT(*) FROM nei_provenance').fetchone()[0] == 2
        assert [r[1] for r in connection.execute('PRAGMA table_info(nei_annual)')] == COLUMNS
        assert connection.execute('SELECT COUNT(*) FROM province').fetchone()[0] == 63


@pytest.mark.parametrize('damage', ['extra_column', 'missing_row', 'duplicate', 'nei_over_100', 'dmsp_year'])
def test_loader_refuses_a_bad_csv_and_changes_nothing(database, tmp_path, damage):
    rows = official_rows(database)
    header = COLUMNS
    if damage == 'extra_column':
        header = COLUMNS + ['l_ne_density']
        for r in rows:
            r['l_ne_density'] = 1
    elif damage == 'missing_row':
        rows = rows[1:]
    elif damage == 'duplicate':
        rows = rows + rows[:1]
    elif damage == 'nei_over_100':
        rows[0]['nei_pct'] = 140
    else:
        rows[0]['year'] = 2010
    with pytest.raises(ValueError):
        load(write_csv(tmp_path / 'bad.csv', rows, header), database)
    with sqlite3.connect(database) as connection:
        assert connection.execute('SELECT COUNT(*) FROM nei_annual').fetchone()[0] == 0


def test_api_reads_nei_without_hidden_fields_or_warnings(database, tmp_path):
    load(write_csv(tmp_path / 'nei_annual.csv', official_rows(database)), database)
    client = TestClient(app)
    series = client.get('/api/nei?province_code=01').json()['dong']
    assert len(series) == 12 and set(series[0]) == set(COLUMNS)
    ranked = client.get('/api/nei?nam=2021').json()['dong']
    assert len(ranked) == 63 and [r['hang'] for r in ranked[:3]] == [1, 2, 3]
    assert ranked[0]['nei_pct'] >= ranked[1]['nei_pct']
    assert client.get('/api/nei').status_code == 400
    assert client.get('/api/nei?province_code=99').status_code == 404
    panel = client.get('/api/panel?chi_so=nei_pct,l_ne&moc=2013,2021&province_code=01').json()
    assert [d['chi_so'] for d in panel['dong']] == ['nei_pct', 'l_ne']
    assert panel['dong'][0]['gia_tri'] == [None, 0.0]  # Hà Nội i=0 → l_ne 0; 2013 không có NEI
    assert panel['canh_bao'] == []                     # không cảnh báo NEI (quyết định 4)
    choropleth = client.get('/api/choropleth?chi_so=nei_pct&nam=2021').json()
    assert len(choropleth['gia_tri']) == 63 and choropleth['lon_nhat'] == 3.0
    codes = {e['ma'] for e in client.get('/api/indicators').json()['chi_so']}
    assert not HIDDEN & codes
    # Export: tệp NEI có đúng 11 cột.
    archive = zipfile.ZipFile(io.BytesIO(client.get('/api/export.zip?province_code=01&kem_anh=false').content))
    with archive.open('chi_so_kinh_te_dem_nei.csv') as stream:
        reader = csv.DictReader(io.TextIOWrapper(stream, encoding='utf-8-sig'))
        assert reader.fieldnames == COLUMNS and len(list(reader)) == 12


def test_an_empty_or_missing_nei_table_never_breaks_the_app(database):
    client = TestClient(app)
    assert client.get('/api/nei?province_code=01').json()['dong'] == []
    with sqlite3.connect(database) as connection:
        connection.execute('DROP TABLE nei_annual')  # cơ sở dữ liệu cũ, trước schema 11
    assert client.get('/api/nei?province_code=01').json()['dong'] == []
    assert client.get('/api/nei?nam=2021').json()['dong'] == []
    panel = client.get('/api/panel?chi_so=nei_pct&moc=2021').status_code
    assert panel == 200
    assert client.get('/api/choropleth?chi_so=nei_pct&nam=2021').json()['gia_tri'] == {}
    archive = zipfile.ZipFile(io.BytesIO(client.get('/api/export.zip?province_code=01&kem_anh=false').content))
    assert 'chi_so_kinh_te_dem_nei.csv' in archive.namelist()


def test_the_economy_screen_shows_the_three_nei_fields(integrated, tmp_path):  # noqa: F811
    db, *_ = integrated
    with sqlite3.connect(db) as connection:
        build_indices.mo(db).close()
        connection.execute("INSERT INTO nei_annual(province_code,province_name,year,month,period,frequency,"
                           "source,area_km2,l_res_road,l_ne,nei_pct) "
                           "VALUES('01','Hà Nội',2022,0,'2022','annual','VIIRS',3300,15,1.5,7.5)")
    client = TestClient(app)
    data = client.get('/api/demo/economy?province_code=01&nam_tu=2022&nam_den=2022').json()
    fields = [c['field'] for c in data['columns']]
    assert {'l_res_road', 'l_ne', 'nei_pct'} <= set(fields) and not HIDDEN & set(fields)
    row = data['dong'][0]
    assert (row['l_res_road'], row['l_ne'], row['nei_pct']) == (15, 1.5, 7.5)
    monthly = client.get('/api/demo/economy?province_code=01&nam_tu=2022&nam_den=2022&thang=7').json()['dong'][0]
    assert monthly['nei_pct'] is None  # chưa nạp nei_monthly
    with sqlite3.connect(db) as connection:
        connection.execute("INSERT INTO nei_monthly VALUES('01','Hà Nội',2022,7,'2022-07','monthly','VIIRS',3300,14,1.2,6.5)")
    monthly = client.get('/api/demo/economy?province_code=01&nam_tu=2022&nam_den=2022&thang=7').json()['dong'][0]
    assert monthly['nei_pct'] == 6.5
    # Cửa sổ chi tiết trên màn ảnh đêm gọi đúng kiểu này rồi lọc theo tháng đang xem.
    rows = client.get('/api/demo/economy?province_code=01&nam_tu=2022&nam_den=2022'
                      '&view_frequency=monthly').json()['dong']
    july = [r for r in rows if r['month'] == 7]
    assert len(july) == 1 and july[0]['nei_pct'] == 6.5 and july[0]['grdp_so_sanh'] is None
    exported = client.get('/api/demo/economy.csv?province_code=01&nam_tu=2022&nam_den=2022&fields=sol,nei_pct')
    first = next(csv.DictReader(io.StringIO(exported.content.decode('utf-8-sig'))))
    assert first['nei_pct'] == '7.5'


def test_loader_takes_a_partial_monthly_csv_into_nei_monthly(database, tmp_path):
    rows = [dict(r, month=m, period=f"{r['year']}-{m:02d}", frequency='monthly')
            for r in official_rows(database)[:24] for m in (1, 2)]
    report = load(write_csv(tmp_path / 'nei_monthly.csv', rows), database)
    assert report['table'] == 'nei_monthly' and report['rows'] == 48
    client = TestClient(app)
    series = client.get('/api/nei?province_code=01&tan_suat=thang').json()['dong']
    assert len(series) == 24 and series[0]['month'] == 1
    with sqlite3.connect(database) as connection:
        assert connection.execute('SELECT COUNT(*) FROM nei_annual').fetchone()[0] == 0
    archive = zipfile.ZipFile(io.BytesIO(client.get('/api/export.zip?province_code=01&kem_anh=false').content))
    assert 'chi_so_kinh_te_dem_nei_thang.csv' in archive.namelist()
    mixed = rows + official_rows(database)[:1]
    with pytest.raises(ValueError):
        load(write_csv(tmp_path / 'mixed.csv', mixed), database)

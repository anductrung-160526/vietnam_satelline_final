"""Gói tải từ Drive về máy khác: đường dẫn và mtime đổi, app phải chạy lại đủ sau doi_goc."""
import json
import shutil
import sqlite3
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from test_integration_f import integrated  # noqa: F401  (fixture)
from backend.api.main import app
from backend.data import doi_goc

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))


def probe(client):
    d = client.get('/api/demo/province?province_code=01&nam=2022').json()
    e = client.get('/api/demo/economy?province_code=01&nam_tu=2022&nam_den=2022&price_basis=hien_hanh').json()
    t = client.get('/api/demo/data?moc=2022&province_code=01').json()
    return dict(
        processed=d['processed_asset']['available'], consistent=d['provenance']['consistent'],
        sol=next(r for r in d['fields'] if r['field'] == 'sol')['value'],
        paired=e['paired_count'], dataset=client.get('/api/demo/dataset').json()['datasets'][0]['available'],
        image=client.get('/api/demo/image?province_code=01&nam=2022&kind=processed').status_code,
        raw=client.get('/api/demo/image?province_code=01&nam=2022&thang=8&kind=raw').status_code,
        warnings=sorted(t.get('warnings') or []))


def tai_ve(src, monkeypatch):
    """Chép như tải từ Drive (mtime mới), xoá bản gốc, trỏ app sang db mới."""
    dst = src.parent / (src.name + '_may_khac')
    shutil.copytree(src, dst, copy_function=shutil.copyfile)
    shutil.rmtree(src)
    return dst


@pytest.fixture
def relocated(integrated, tmp_path, monkeypatch):
    db, *_ = integrated
    before = probe(TestClient(app))
    goi = tai_ve(tmp_path, monkeypatch)
    new_db = goi / Path(db).relative_to(tmp_path)
    monkeypatch.setenv('VNGIS_DB', str(new_db))
    return before, goi, new_db


def test_moved_package_is_broken_then_fixed(relocated):
    before, goi, db = relocated
    client = TestClient(app)
    assert probe(client) != before  # chưa đổi gốc: ảnh 410, mất cặp hồi quy
    result = doi_goc.run(db, goi, log=lambda *a: None)
    assert result['changed'] > 0 and not result['missing']
    assert probe(client) == before
    backups = len(list(goi.rglob('*.db.backup_*')))
    # Lần sau không làm gì, không sao lưu thêm.
    assert doi_goc.run(db, goi, log=lambda *a: None)['changed'] == 0
    assert len(list(goi.rglob('*.db.backup_*'))) == backups


def test_changed_content_is_not_accepted(relocated):
    before, goi, db = relocated
    with sqlite3.connect(db) as connection:
        payload = json.loads(connection.execute(
            "SELECT payload FROM demo_asset_check WHERE province_code='01' AND year=2022 AND month=0 "
            "AND kind='processed'").fetchone()[0])
    name = doi_goc.cac_phan(payload['source']['path'])[-1]
    target = next(p for p in goi.rglob(name) if p.stat().st_size == payload['source']['size'])
    data = bytearray(target.read_bytes())
    data[-1] ^= 1  # cùng tên, cùng kích thước, khác nội dung
    target.write_bytes(bytes(data))
    result = doi_goc.run(db, goi, log=lambda *a: None)
    assert payload['source']['path'] in result['missing']
    d = TestClient(app).get('/api/demo/province?province_code=01&nam=2022').json()
    assert not d['processed_asset']['available']


def test_dry_run_writes_nothing(relocated):
    before, goi, db = relocated
    raw = db.read_bytes()
    result = doi_goc.run(db, goi, thu=True, log=lambda *a: None)
    assert result['mapped'] > 0 and result['changed'] == 0 and db.read_bytes() == raw


def test_windows_paths_from_packing_machine_are_found(integrated, tmp_path, monkeypatch):
    """Db đóng gói trên Windows (E:\\SatelliteData\\...), mở trên máy khác."""
    db, *_ = integrated
    before = probe(TestClient(app))
    goi = tai_ve(tmp_path, monkeypatch)
    new_db = goi / Path(db).relative_to(tmp_path)
    prefix = str(tmp_path)
    def win(text):
        if isinstance(text, str) and text.startswith(prefix):
            return 'E:\\SatelliteData' + text[len(prefix):].replace('/', '\\')
        if isinstance(text, dict):
            return {k: win(v) for k, v in text.items()}
        if isinstance(text, list):
            return [win(v) for v in text]
        return text
    with sqlite3.connect(new_db) as connection:
        for table, rowid, column, value in list(doi_goc._cac_o(connection)):
            data = doi_goc._doc_json(value)
            text = json.dumps(win(data), ensure_ascii=False) if data is not None else win(value)
            if text != value:
                connection.execute(f'UPDATE "{table}" SET "{column}"=? WHERE rowid=?', (text, rowid))
    monkeypatch.setenv('VNGIS_DB', str(new_db))
    result = doi_goc.run(new_db, goi, log=lambda *a: None)
    assert not result['missing']
    assert probe(TestClient(app)) == before


def test_packing_copies_files_the_db_needs(integrated, tmp_path, monkeypatch):
    """dung_goi_ntl_drive: tệp db trỏ tới mà gói chưa có → dashboard/du_lieu_app/, doi_goc tìm ra."""
    from dung_goi_ntl_drive import app_files, copy_jobs
    db, *_ = integrated
    before = probe(TestClient(app))
    pkg = tmp_path.parent / (tmp_path.name + '_goi') / 'VN_NTL_Panel_2004_2025'
    pairs, gone = app_files(db, pkg, [])
    assert pairs and not gone
    assert all('du_lieu_app' in d.parts for _, d in pairs)
    for src, dst in copy_jobs(pairs):
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
    app_db = pkg / 'dashboard' / 'backend' / 'data' / 'vngis.db'
    app_db.parent.mkdir(parents=True)
    shutil.copyfile(db, app_db)
    assert app_files(db, pkg, [])[0] == []  # chạy lại không chép thêm
    for item in tmp_path.iterdir():  # máy khác: không còn bản gốc
        shutil.rmtree(item) if item.is_dir() else item.unlink()
    result = doi_goc.run(app_db, pkg, log=lambda *a: None)
    assert result['changed'] > 0
    # Mọi tham chiếu là tệp đều đã trỏ vào gói.
    with sqlite3.connect(app_db) as connection:
        refs = doi_goc.tham_chieu(connection)
    files = [p for p in refs if not Path(p).is_dir()]
    assert files and all(Path(p).is_relative_to(pkg.resolve()) for p in files)
    monkeypatch.setenv('VNGIS_DB', str(app_db))
    assert probe(TestClient(app)) == before


@pytest.mark.parametrize('xoa_goc', [True, False])
def test_zip_chay_ngay_runs_from_extracted_copy(integrated, tmp_path, tmp_path_factory, monkeypatch, xoa_goc):
    """dong_goi_chay_ngay: một zip; giải nén ở chỗ khác, app đọc đúng tệp TRONG bản giải nén."""
    import zipfile
    from dong_goi_chay_ngay import main as dong_goi
    db, *_ = integrated
    before = probe(TestClient(app))
    work = tmp_path_factory.mktemp('chay_ngay')
    assert dong_goi(['--dich', str(work), '--db', str(db), '--khong-python', '--apply']) == 0
    out = tmp_path_factory.mktemp('may_co')
    with zipfile.ZipFile(work / 'VNGISDash_chay_ngay.zip') as z:
        z.extractall(out)
    goi = out / 'VNGISDash'
    assert (goi / 'CHAY_APP.bat').read_bytes().count(b'\r\n') > 3
    assert not (goi / 'du_lieu_app').exists()  # zip ngoài ít tệp; dữ liệu nằm trong du_lieu.zip
    from chay_app import giai_nen
    assert giai_nen(goi) > 0 and not (goi / 'du_lieu.zip').exists()
    assert giai_nen(goi) == 0
    if xoa_goc:  # máy của cô: không có dữ liệu gốc, không có bản dựng
        shutil.rmtree(tmp_path)
        shutil.rmtree(work)
    app_db = goi / 'app' / 'backend' / 'data' / 'vngis.db'
    result = doi_goc.run(app_db, goi, log=lambda *a: None)
    assert result['changed'] > 0 and not result['missing']
    with sqlite3.connect(app_db) as connection:
        refs = doi_goc.tham_chieu(connection)
    assert refs and all(Path(p).resolve().is_relative_to(goi.resolve()) for p in refs)
    monkeypatch.setenv('VNGIS_DB', str(app_db))
    assert probe(TestClient(app)) == before
    assert doi_goc.run(app_db, goi, log=lambda *a: None)['changed'] == 0  # lần sau bật ngay

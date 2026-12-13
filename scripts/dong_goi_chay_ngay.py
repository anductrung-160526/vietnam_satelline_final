"""Tạo VNGISDash_chay_ngay.zip: MỘT tệp, giải nén rồi nhấp đúp CHAY_APP.bat là app chạy (Windows).

Khác gói dữ liệu đầy đủ VN_NTL_Panel_2004_2025 (giữ nguyên, theo kế hoạch quản lý dữ liệu):
bản này chỉ chứa thứ app đọc, và có sẵn Python + thư viện nên máy nhận không cần cài gì,
không cần Internet.

    VNGISDash/
      CHAY_APP.bat         nhấp đúp
      python/              Python 3.12 bản nhúng (embeddable) của python.org + thư viện app
      app/                 frontend/, backend/ (vngis.db, provinces.geojson), chay_app.py
      du_lieu_app/<mã>/    đúng những tệp vngis.db trỏ tới, mỗi thư mục gốc một <mã> ngắn
                           (đường dẫn ngắn: tránh giới hạn 260 ký tự của Windows)

vngis.db trong gói đã được ghi lại để trỏ vào du_lieu_app/ của chính gói. Sang máy khác,
chay_app.py (backend/data/doi_goc.py) chỉ còn phải đổi phần ổ đĩa phía trước và kiểm SHA-256.

Chạy trên máy Windows có ổ dữ liệu (E:) và có Internet (tải Python nhúng + thư viện):
    python scripts\\dong_goi_chay_ngay.py --dich E:\\chay_ngay            (xem kế hoạch)
    python scripts\\dong_goi_chay_ngay.py --dich E:\\chay_ngay --apply    (làm thật)
"""
import argparse
import hashlib
import os
import shutil
import sqlite3
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from backend.data.doi_goc import ap_dung, cac_phan, tham_chieu  # noqa: E402

NAME = 'VNGISDash'
PY_VERSION = '3.12.10'  # bản 3.12 cuối cùng python.org còn phát hành gói nhúng cho Windows
APP_ITEMS = ['frontend', 'backend', 'chay_app.py']
SKIP_DIRS = {'__pycache__', '.venv', '.pytest_cache', 'ranh_gioi'}
STORE = {'.tif', '.tiff', '.zip', '.png', '.jpg', '.gz', '.pyd', '.dll'}  # nén lại chỉ tốn thời gian

BAT = r'''@echo off
REM Nhap dup de chay VNGISDash. Khong can cai Python, khong can Internet.
cd /d "%~dp0"
title VNGISDash
echo Dang mo ung dung. Lan dau mat 2-4 phut de giai nen va kiem du lieu, cac lan sau bat ngay.
echo Trinh duyet se tu mo http://localhost:8000 . Tat: dong cua so nay.
"python\python.exe" "app\chay_app.py" --goi "%~dp0." --mo-trinh-duyet
pause
'''

README = '''VNGISDash - Ứng dụng ánh sáng ban đêm và kinh tế đêm 63 tỉnh, thành phố Việt Nam

CÁCH MỞ ỨNG DỤNG
1. Bấm đúp vào tệp CHAY_APP.bat trong thư mục này.
2. Một cửa sổ màu đen hiện ra. Giữ cửa sổ này mở trong khi dùng ứng dụng.
3. Trình duyệt tự mở trang VNGISDash (địa chỉ http://localhost:8000).
   Lần mở đầu tiên mất khoảng 2-4 phút; các lần sau chỉ vài giây.

Nếu Windows hiện "Windows protected your PC": bấm More info, rồi bấm Run anyway.
Tắt ứng dụng: đóng cửa sổ màu đen.

Hướng dẫn sử dụng chi tiết: mở tệp HUONG_DAN_SU_DUNG.md bằng Notepad
(bấm chuột phải vào tệp, chọn Open with, chọn Notepad).
'''


def _short(folder):
    """Mã 8 ký tự cho một thư mục gốc: giữ đường dẫn ngắn, không trùng giữa các thư mục."""
    return hashlib.sha1('/'.join(p.lower() for p in cac_phan(folder)).encode()).hexdigest()[:8]


def plan_data(db):
    """[(tệp nguồn, đường dẫn tương đối trong gói)], {thư mục cũ: tương đối}, [tệp đã mất]."""
    with sqlite3.connect(f'file:{db}?mode=ro', uri=True) as connection:
        refs = tham_chieu(connection)
    files, dirs, gone = [], {}, []
    for old in sorted(refs):
        p = Path(old)
        if p.is_dir():
            dirs[old] = Path('du_lieu_app') / _short(old)
        elif p.is_file():
            files.append((p, Path('du_lieu_app') / _short(str(p.parent)) / p.name))
        else:
            gone.append(old)
    return files, dirs, gone


def app_files():
    out = []
    for item in APP_ITEMS:
        src = ROOT / item
        if src.is_file():
            out.append((src, Path('app') / item))
            continue
        for f in sorted(src.rglob('*')):
            rel = f.relative_to(ROOT)
            if not f.is_file() or set(rel.parts) & SKIP_DIRS or '.db.backup_' in f.name \
                    or f.name.endswith('.doi_goc_tmp') or f.name == 'vngis.db':
                continue
            out.append((f, Path('app') / rel))
    return out


def copy_db(src, dst):
    """Chép SQLite bằng backup API: an toàn cả khi app đang mở db để đọc."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        dst.unlink()
    with sqlite3.connect(f'file:{src}?mode=ro', uri=True) as s, sqlite3.connect(dst) as d:
        s.backup(d)


def build_python(target, requirements, python_zip=None):
    """Python nhúng + thư viện (bánh xe win_amd64 cp312) vào target."""
    target.mkdir(parents=True, exist_ok=True)
    if python_zip is None:
        python_zip = target.parent / f'python-{PY_VERSION}-embed-amd64.zip'
        if not python_zip.exists():
            url = f'https://www.python.org/ftp/python/{PY_VERSION}/{python_zip.name}'
            print(f'  tải {url}', flush=True)
            urllib.request.urlretrieve(url, python_zip)
    with zipfile.ZipFile(python_zip) as z:
        z.extractall(target)
    # Bản nhúng bỏ qua site-packages trừ khi khai báo trong ._pth.
    pth = next(target.glob('python3*._pth'))
    lines = [l for l in pth.read_text().splitlines() if l.strip() and l.strip() != '#import site']
    pth.write_text('\n'.join(lines + ['Lib\\site-packages', 'import site']) + '\n')
    print('  cài thư viện (pip, chỉ bánh xe Windows 64-bit cho Python 3.12) ...', flush=True)
    subprocess.run([sys.executable, '-m', 'pip', 'install', '--disable-pip-version-check', '--no-compile',
                    '--target', str(target / 'Lib' / 'site-packages'), '--platform', 'win_amd64',
                    '--python-version', '3.12', '--implementation', 'cp', '--only-binary=:all:',
                    '-r', str(requirements)], check=True)


def check_python(python):
    """Thử nạp thư viện app bằng chính Python nhúng (chỉ chạy được trên Windows)."""
    if os.name != 'nt':
        print('  (bỏ qua thử Python nhúng: máy này không phải Windows)')
        return
    subprocess.run([str(python), '-c', 'import fastapi, uvicorn, rasterio, titiler.core, numpy; print("  thư viện OK")'],
                   check=True)


INNER = ('du_lieu_app', 'python/Lib')  # hàng chục nghìn tệp: vào du_lieu.zip, chay_app.py tự giải nén


def _inner(rel):
    return any(rel.as_posix() == p or rel.as_posix().startswith(p + '/') for p in INNER)


def _add(z, f, arcname, n):
    kind = zipfile.ZIP_STORED if f.suffix.lower() in STORE else zipfile.ZIP_DEFLATED
    z.write(f, arcname, compress_type=kind)
    if (n + 1) % 2000 == 0:
        print(f'  đã nén {n + 1} tệp', flush=True)
    return n + 1


def write_zip(folder, out):
    """Zip ngoài ít tệp (Explorer giải nén vài giây) + du_lieu.zip (lưu, không nén lại) bên trong."""
    files = [f for f in sorted(folder.rglob('*')) if f.is_file()]
    inner = folder.parent / 'du_lieu.zip'
    n = 0
    with zipfile.ZipFile(inner, 'w', allowZip64=True) as z:
        for f in files:
            rel = f.relative_to(folder)
            if _inner(rel):
                n = _add(z, f, rel, n)
    tmp = out.with_suffix('.zip.tmp')
    with zipfile.ZipFile(tmp, 'w', allowZip64=True) as z:
        for f in files:
            rel = f.relative_to(folder)
            if not _inner(rel):
                n = _add(z, f, Path(folder.name) / rel, n)
        z.write(inner, Path(folder.name) / 'du_lieu.zip', compress_type=zipfile.ZIP_STORED)
    inner.unlink()
    os.replace(tmp, out)
    return n


def main(argv=None):
    ap = argparse.ArgumentParser(description='Tạo VNGISDash_chay_ngay.zip (Windows, có sẵn Python)')
    ap.add_argument('--dich', type=Path, required=True, help='thư mục làm việc, ví dụ E:\\chay_ngay')
    ap.add_argument('--db', type=Path, default=ROOT / 'backend' / 'data' / 'vngis.db')
    ap.add_argument('--python-zip', type=Path, help='tệp python-3.12.x-embed-amd64.zip đã tải sẵn')
    ap.add_argument('--khong-python', action='store_true', help='không kèm Python (chỉ để thử)')
    ap.add_argument('--khong-zip', action='store_true', help='dựng thư mục, không nén')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args(argv)

    if not a.db.is_file():
        print(f'Không thấy {a.db}')
        return 1
    files, dirs, gone = plan_data(a.db)
    code = app_files()
    gb = lambda pairs: sum(s.stat().st_size for s, _ in pairs) / 1e9  # noqa: E731
    size_db = a.db.stat().st_size / 1e9
    print(f'Dữ liệu app đọc: {len(files)} tệp, {gb(files):.2f} GB')
    print(f'Mã app: {len(code)} tệp, {gb(code):.2f} GB; vngis.db {size_db:.2f} GB; Python + thư viện ~0,2 GB')
    print(f'Ước tính zip: ~{gb(files) + gb(code) + size_db + 0.2:.1f} GB')
    if gone:
        print(f'CẢNH BÁO: {len(gone)} tệp vngis.db trỏ tới không có trên máy này (cắm ổ E chưa?), ví dụ {gone[0]}')
    if not a.apply:
        print('(chưa làm gì; đúng rồi thì chạy lại thêm --apply)')
        return 0

    stage = a.dich / NAME
    if stage.exists():
        print(f'Xoá bản dựng cũ {stage}', flush=True)
        shutil.rmtree(stage)
    print('1/4 Chép mã app và vngis.db', flush=True)
    for src, rel in code:
        (stage / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, stage / rel)
    db = stage / 'app' / 'backend' / 'data' / 'vngis.db'
    copy_db(a.db, db)
    (stage / 'CHAY_APP.bat').write_text(BAT, encoding='ascii', newline='\r\n')
    (stage / 'DOC_TRUOC.txt').write_text(README, encoding='utf-8-sig', newline='\r\n')
    shutil.copy2(ROOT / 'docs' / 'HUONG_DAN_SU_DUNG.md', stage / 'HUONG_DAN_SU_DUNG.md')

    print(f'2/4 Chép {len(files)} tệp dữ liệu', flush=True)
    mapping = {}
    for i, (src, rel) in enumerate(files, 1):
        (stage / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, stage / rel)
        mapping[str(src)] = (stage / rel).resolve()
        if i % 2000 == 0:
            print(f'  đã chép {i}/{len(files)}', flush=True)
    for old, rel in dirs.items():
        (stage / rel).mkdir(parents=True, exist_ok=True)
        mapping[old] = (stage / rel).resolve()
    with sqlite3.connect(db) as connection:
        changed = ap_dung(connection, mapping)
        connection.execute('VACUUM')
    print(f'  vngis.db trong gói: đã trỏ {changed} ô vào du_lieu_app/', flush=True)

    if a.khong_python:
        print('3/4 Bỏ qua Python (--khong-python)')
    else:
        print('3/4 Python nhúng + thư viện', flush=True)
        build_python(stage / 'python', ROOT / 'backend' / 'requirements.txt', a.python_zip)
        check_python(stage / 'python' / 'python.exe')

    if a.khong_zip:
        print(f'Xong (không nén): {stage}')
        return 0
    out = a.dich / f'{NAME}_chay_ngay.zip'
    print('4/4 Nén', flush=True)
    n = write_zip(stage, out)
    print(f'Xong: {out} ({out.stat().st_size / 1e9:.2f} GB, {n} tệp).')
    print(f'Thử: giải nén vào thư mục khác (vd D:\\thu_nhanh), nhấp đúp {NAME}\\CHAY_APP.bat.')
    return 0


if __name__ == '__main__':
    sys.exit(main())

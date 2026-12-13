"""Dựng gói VN_NTL_Panel_2004_2025 trên Drive đúng cây thư mục của kế hoạch quản lý dữ liệu.

    <đích>/VN_NTL_Panel_2004_2025/
      README.md
      raw_data/NTL/DMSP/                 VN_DMSP_<năm>.tif (ảnh toàn quốc, chưa cắt tỉnh)
      raw_data/NTL/VIIRS/                ảnh VIIRS thô (chép từ ổ E)
      data_intermediate/DMSP_ANNUAL/<mã_tên>/<mã>_DMSP_<năm>.tif
      data_intermediate/VIIRS_MONTHLY/<mã_tên>/…   (chép từ ổ E)
      data_processed/                    ntl_*.csv, nei_annual.csv, nei_monthly.csv
      metadata/                          ranh giới 63 tỉnh, từ điển biến, ve_tinh_dmsp.csv, nei_method.json
      code/                              script tải và tính chỉ số
      dashboard/                         ứng dụng; chạy: python dashboard/chay_app.py
      dashboard/du_lieu_app/             tệp vngis.db trỏ tới (ảnh tỉnh, COG, CSV snapshot) mà gói chưa có
      docs/                              tài liệu bộ dữ liệu
      logs/nhat_ky_cap_nhat.csv          Ngày | Người thực hiện | Loại ảnh | Nội dung

DMSP trên Drive được DI CHUYỂN (cùng ổ, không tốn dung lượng); mọi thứ khác được CHÉP.
Không ghi đè: tệp đã có ở đích cùng kích thước thì bỏ qua, nên chạy lại bao nhiêu lần cũng được.
Mặc định chỉ in kế hoạch; thêm --apply để làm thật.

    python scripts\\dung_goi_ntl_drive.py --dich "G:\\My Drive\\NTL" ^
        --dmsp "G:\\My Drive\\NTL\\DMSP" "G:\\My Drive\\NTL_DMSP_tinh" "G:\\My Drive\\NTL_DMSP_toan_quoc" ^
        --e-goi "E:\\SatelliteData\\VN_NTL_Panel_2004_2025" --nguoi "An Đức Trung"
"""
import argparse
import csv
import datetime as dt
import hashlib
import os
import sqlite3
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sap_xep_dmsp import NATIONAL_FOLDER, province_folders  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backend.data.doi_goc import cac_phan, tham_chieu  # noqa: E402
import goi_ban_giao as bg  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = 'VN_NTL_Panel_2004_2025'
_DMSP = re.compile(r'^(VN|\d{2})_DMSP_(\d{4})(?:_(F\d{2}))?(?:-\d+-\d+)?\.tif$', re.IGNORECASE)

CSV_NAMES = ['ntl_panel.csv', 'ntl_annual.csv', 'ntl_monthly.csv', 'ntl_overlap_2013.csv',
             'nei_annual.csv', 'nei_monthly.csv']
REPO_METADATA = ['backend/data/provinces.geojson', 'docs/NIGHT_DATA_DICTIONARY.md', 'docs/TRICH_DAN_NGUON_ANH.md']
# docs/ theo kế hoạch: hướng dẫn cập nhật cho các năm sau + biên bản kiểm tra (sinh khi --apply);
# thêm tài liệu phương pháp chỉ số kinh tế đêm.
REPO_DOCS = ['docs/HUONG_DAN_CAP_NHAT.md', 'docs/CHI_SO_KINH_TE_DEM.md']
# Tệp do các phiên bản trước của script đặt vào gói, nay không thuộc gói nữa.
OBSOLETE = ['docs/HUONG_DAN_CHAY_APP.md', 'docs/HUONG_DAN_SU_DUNG.md', 'docs/NIGHT_DATA_DICTIONARY.md',
            'docs/BANG_DU_LIEU_THEO_THANG.md', 'docs/XUAT_ANH_DEM_RA_DRIVE.md', 'docs/TINH_TRANG.md',
            'dashboard/README.md', 'code/02_extract_L_NE.py']
# Ứng dụng VNGISDash (dashboard/): mã frontend + backend; kèm vngis.db để chạy được ngay.
REPO_DASHBOARD = ['frontend', 'backend', 'chay_app.py', 'CHAY_APP.bat', 'Dockerfile.backend']
DASHBOARD_GUIDE = 'docs/HUONG_DAN_SU_DUNG.md'
SKIP_DIRS = {'__pycache__', '.venv', '.pytest_cache', 'ranh_gioi'}
REPO_CODE = ['scripts/tai_dmsp_len_drive.py', 'scripts/sap_xep_dmsp.py', 'scripts/dung_goi_ntl_drive.py',
             'scripts/kiem_tra_truoc_khi_upload.py', 'backend/data/calculate_ntl.py',
             'scripts/goi_ban_giao.py',
             'research/nei/01_fetch_data_config.py', 'research/nei/02_extract_L_NE.py',
             'research/nei/requirements.txt']


def dmsp_moves(sources, folders, pkg):
    """(chuyển, vệ tinh theo năm, tệp lạ). Nhận cả tên cũ có _F16/_F18 lẫn tên đã sắp xếp."""
    moves, satellites, unknown = [], {}, []
    for f in (f for d in sources if Path(d).is_dir() for f in sorted(Path(d).rglob('*.tif'))):
        m = _DMSP.match(f.name)
        if not m or m.group(1).upper() not in folders:
            unknown.append(f)
            continue
        code, year = m.group(1).upper(), int(m.group(2))
        if m.group(3):
            satellites.setdefault(year, m.group(3).upper())
        if code == 'VN':
            dst = pkg / 'raw_data' / 'NTL' / 'DMSP' / f'VN_DMSP_{year}.tif'
        else:
            dst = pkg / 'data_intermediate' / 'DMSP_ANNUAL' / folders[code] / f'{code}_DMSP_{year}.tif'
        if f.resolve() != dst.resolve():
            moves.append((f, dst))
    return moves, satellites, unknown


SMALL = 50 * 1024 * 1024


def _sha(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def same_file(src, dst):
    """Đích đã có đúng tệp này. Tệp nhỏ (mã, CSV, vngis.db) so cả nội dung: SQLite sửa tại chỗ
    thường giữ nguyên kích thước, so kích thước thôi thì bản db mới không bao giờ lên Drive."""
    if not dst.exists():
        return False
    s, d = src.stat(), dst.stat()
    if s.st_size != d.st_size:
        return False
    # Tệp đã chép bằng copy2 giữ nguyên mtime: trùng mtime (sai số 2 giây của FAT/Drive) thì
    # coi là giống, khỏi băm. Chỉ băm khi mtime khác mà kích thước trùng (vd. vngis.db sửa tại chỗ).
    if abs(s.st_mtime - d.st_mtime) <= 2:
        return True
    return s.st_size > SMALL or _sha(src) == _sha(dst)


def copy_jobs(pairs):
    """[(nguồn tệp hoặc thư mục, đích)] → từng tệp cần chép (bỏ qua tệp đích đã giống hệt)."""
    jobs = []
    for src, dst in pairs:
        src = Path(src)
        files = [(src, dst)] if src.is_file() else [
            (f, dst / f.relative_to(src)) for f in sorted(src.rglob('*')) if f.is_file()] if src.is_dir() else []
        files = [(s, d) for s, d in files if not (set(s.parts) & SKIP_DIRS or '.db.backup_' in s.name
                                                  or s.name.endswith('.doi_goc_tmp'))]
        for s, d in files:
            _checked[0] += 1
            if _checked[0] % 2000 == 0:
                print(f'  đã kiểm {_checked[0]} tệp ...', flush=True)
            if not same_file(s, d):
                jobs.append((s, d))
    return jobs


_checked = [0]


def app_files(db, pkg, planned):
    """Tệp vngis.db trỏ tới mà gói chưa có (kể cả sau khi chép theo kế hoạch) → dashboard/du_lieu_app/.

    Gói đã có tệp cùng tên và cùng kích thước thì thôi: doi_goc sẽ tìm ra nó khi tải về.
    Thư mục đích giữ nguyên đường dẫn cũ (bỏ ký tự ổ) để doi_goc khớp được đuôi đường dẫn."""
    if not Path(db).is_file():
        return [], []
    with sqlite3.connect(f'file:{db}?mode=ro', uri=True) as connection:
        refs = tham_chieu(connection)
    have = {}
    for folder, dirs, files in os.walk(pkg) if pkg.is_dir() else []:
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            have.setdefault((name.lower(), (Path(folder) / name).stat().st_size), True)
    for src, dst in planned:
        have.setdefault((dst.name.lower(), src.stat().st_size), True)
    pairs, gone = [], []
    for old in sorted(refs):
        src = Path(old)
        if src.is_dir():
            continue
        if not src.is_file():
            gone.append(old)
            continue
        if (src.name.lower(), src.stat().st_size) in have:
            continue
        have[(src.name.lower(), src.stat().st_size)] = True
        pairs.append((src, pkg / 'dashboard' / 'du_lieu_app' / Path(*cac_phan(old))))
    return pairs, gone


def find_csvs(roots):
    """Tìm mỗi bảng chỉ số ở thư mục đầu tiên có nó."""
    found = {}
    for name in CSV_NAMES + ['metadata/nei_method.json', 'metadata/hieu_chinh_dmsp_viirs.json']:
        for r in roots:
            if (Path(r) / name).is_file():
                found[name] = Path(r) / name
                break
    return found


def readme(satellites, csvs, annual=True):
    sat = ', '.join(f'{y}: {s}' for y, s in sorted(satellites.items())) or 'xem metadata/ve_tinh_dmsp.csv'
    tables = '\n'.join(f'| `{n}` | {TABLE_NOTES.get(n, "")} |' for n in CSV_NAMES if n in csvs) or '| (chưa có) | |'
    return f"""# {PACKAGE} — Bộ dữ liệu ánh sáng ban đêm 63 tỉnh, thành phố Việt Nam 2004–2025

Cập nhật: {dt.date.today():%d/%m/%Y}

## 1. Mô tả bộ dữ liệu
Bộ dữ liệu gồm ảnh vệ tinh ánh sáng ban đêm, ảnh đã xử lý theo tỉnh và bảng chỉ số kinh tế đêm
của **63 tỉnh, thành phố trước sáp nhập**, giai đoạn **2004–2025**. Chỉ số đầu ra chính: quy mô
kinh tế đêm (tổng lượng ánh sáng, SOL), mật độ kinh tế đêm (SOL chia diện tích tự nhiên của tỉnh)
và mức độ thay đổi (tốc độ tăng, giảm SOL so với năm trước).

Khoá của mọi bảng: mã tỉnh theo danh mục của Cục Thống kê + năm (+ tháng với dòng theo tháng).

## 2. Nguồn ảnh vệ tinh ban đêm
- **DMSP-OLS** (NOAA/NCEI), ảnh tổng hợp năm 2004–2013, độ phân giải ~1 km, giá trị số DN 0–63,
  băng `stable_lights`. Năm có nhiều vệ tinh dùng vệ tinh mới nhất ({sat}).
- **SNPP-VIIRS DNB** (Earth Observation Group), ảnh tổng hợp tháng 2013–2025, độ phân giải ~500 m,
  đơn vị nW/cm²/sr. Ảnh năm là trung vị các tháng đã lọc. VIIRS 2013 dùng làm năm chồng lấn để
  hiệu chỉnh liên kết DMSP–VIIRS.
- Truy xuất qua Google Earth Engine. Ranh giới tỉnh: GADM 4.1, 63 tỉnh, thành phố trước sáp nhập.
- Trích dẫn đầy đủ: `metadata/TRICH_DAN_NGUON_ANH.md`.

## 3. Cấu trúc thư mục
| Thư mục | Nội dung |
|---|---|
| `raw_data/NTL/DMSP/` | Ảnh DMSP thô toàn quốc theo năm (`VN_DMSP_<năm>.tif`) |
| `raw_data/NTL/VIIRS/` | Ảnh VIIRS thô theo tỉnh, theo tháng |
| `data_intermediate/` | Ảnh đã lọc nhiễu và cắt theo ranh giới tỉnh: `DMSP_ANNUAL/` (theo năm), `VIIRS_MONTHLY/` (theo tháng){', `VIIRS_ANNUAL/` (theo năm)' if annual else ''} |
| `data_processed/` | Bảng chỉ số, mỗi bảng ở ba định dạng `.csv`, `.xlsx`, `.dta` |
| `metadata/` | Codebook (`CODEBOOK.xlsx`, `NIGHT_DATA_DICTIONARY.md`), trích dẫn nguồn ảnh, ranh giới tỉnh, vệ tinh DMSP theo năm, tham số hiệu chỉnh |
| `code/` | Script tải ảnh, xử lý ảnh và tính chỉ số (`code/xu_ly_anh/`: bộ tải và xử lý ảnh qua Earth Engine) |
| `dashboard/` | Ứng dụng VNGISDash và hướng dẫn sử dụng (`HUONG_DAN_SU_DUNG.md`) |
| `docs/` | Hướng dẫn cập nhật cho các năm sau, biên bản kiểm tra dữ liệu, tài liệu phương pháp |
| `logs/` | Nhật ký tải ảnh, lỗi khi chạy mã xử lý, nhật ký cập nhật |

## 4. Bảng chỉ số (`data_processed/`)
| Bảng | Nội dung |
|---|---|
{tables}

Ý nghĩa, kiểu dữ liệu và đơn vị từng cột: `metadata/CODEBOOK.xlsx`. Cột đầu tiên của codebook ghi
tên biến theo kế hoạch quản lý dữ liệu (`ma_tinh`, `nam`, `sol_ntl`, `mat_do_ntl`, `thay_doi_ntl`…)
tương ứng với tên cột trong bảng (`province_code`, `year`, `sol`, `sol_density`, `sol_change_pct`…).

## 5. Môi trường chạy mã xử lý ảnh
1. **Python 3.12** (https://www.python.org/downloads/), khi cài tick "Add python.exe to PATH".
2. Cài thư viện, chạy trong thư mục `code/xu_ly_anh/`:
   ```
   pip install -r requirements.txt
   ```
3. **Google Earth Engine** (chỉ cần khi tải ảnh mới): một tài khoản Google đã đăng ký Earth Engine và
   một project Google Cloud bật Earth Engine API. Đăng nhập một lần:
   ```
   python -m task_pipeline.local authenticate --project <mã project>
   ```
Các bước tải ảnh năm mới, xử lý và tính bảng chỉ số: `docs/HUONG_DAN_CAP_NHAT.md`.

## 6. Xử lý dữ liệu
- Lọc nhiễu: bỏ pixel không có lượt quan sát sạch mây; giá trị âm đưa về 0; đột biến tạm thời (cháy,
  tàu thuyền, khí đốt) được thay bằng trung vị năm của pixel; trừ ánh sáng
  nền (VIIRS 0,5 nW/cm²/sr; DMSP 0 vì `stable_lights` đã loại nền).
- Hiệu chỉnh liên kết DMSP–VIIRS: hồi quy log–log trên 63 tỉnh năm 2013, quy DMSP về thang VIIRS.
  Kết quả nằm ở các cột `_cal` của bảng chỉ số; ảnh trong `data_intermediate/` giữ giá trị gốc.
- Cắt ảnh và tính chỉ số theo ranh giới 63 tỉnh, thành phố.

## 7. Lưu ý khi dùng số liệu
- DMSP (DN) và VIIRS (nW/cm²/sr) khác thang đo; so sánh xuyên mốc 2013/2014 dùng các cột `_cal`.
- Ảnh DMSP 2004–2009 là vệ tinh F16, 2010–2013 là F18, không được hiệu chuẩn với nhau: so sánh bắc
  qua năm 2010 không hợp lệ.

## 8. Ứng dụng VNGISDash
Cách nhanh nhất: tải tệp `VNGISDash_chay_ngay.zip` cùng thư mục Drive, giải nén và bấm đúp
`CHAY_APP.bat`. Hướng dẫn từng bước: `dashboard/HUONG_DAN_SU_DUNG.md`.
"""


TABLE_NOTES = {
    'ntl_panel.csv': 'Bộ chính: DMSP theo năm 2004–2013 và VIIRS theo tháng 2014–2025',
    'ntl_annual.csv': 'Chuỗi theo năm 2004–2025',
    'ntl_monthly.csv': 'Mọi tháng VIIRS có ảnh, 2013–2025',
    'ntl_overlap_2013.csv': 'Cặp DMSP–VIIRS năm 2013 dùng để hiệu chỉnh liên kết',
    'nei_annual.csv': 'Chỉ số kinh tế đêm (NEI) theo năm, VIIRS 2014–2025',
    'nei_monthly.csv': 'Chỉ số kinh tế đêm (NEI) theo tháng, VIIRS 2014–2025',
}


def main(argv=None):
    ap = argparse.ArgumentParser(description='Dựng gói VN_NTL_Panel_2004_2025 theo kế hoạch quản lý dữ liệu')
    ap.add_argument('--dich', required=True, type=Path, help='thư mục chứa gói, ví dụ G:\\My Drive\\NTL')
    ap.add_argument('--dmsp', nargs='*', default=[], type=Path, help='các thư mục đang chứa ảnh DMSP trên Drive')
    ap.add_argument('--e-goi', type=Path, help='gói trên ổ E (chứa raw_data/NTL/VIIRS, data_intermediate/VIIRS_MONTHLY)')
    ap.add_argument('--csv', nargs='*', default=[], type=Path, help='thêm thư mục để tìm các bảng chỉ số')
    ap.add_argument('--nguoi', default='', help='người thực hiện, ghi vào nhật ký')
    ap.add_argument('--bo-viirs', action='store_true', help='không chép ảnh VIIRS (khi Drive chưa đủ dung lượng)')
    ap.add_argument('--boundaries', type=Path, default=ROOT / 'backend' / 'data' / 'provinces.geojson')
    ap.add_argument('--db', type=Path, default=ROOT / 'backend' / 'data' / 'vngis.db',
                    help='cơ sở dữ liệu của app; mọi tệp nó trỏ tới được đưa vào gói')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args(argv)

    pkg = a.dich / PACKAGE
    folders = province_folders(a.boundaries)
    folders['VN'] = NATIONAL_FOLDER
    moves, satellites, unknown = dmsp_moves(a.dmsp, folders, pkg)
    old_record = [Path(d) / 've_tinh_dmsp.csv' for d in a.dmsp if (Path(d) / 've_tinh_dmsp.csv').is_file()]
    for rec in old_record:
        with rec.open(encoding='utf-8-sig', newline='') as s:
            for row in csv.DictReader(s):
                satellites.setdefault(int(row['year']), row['satellite'])

    roots = list(a.csv) + [ROOT / 'data_processed']
    if a.e_goi:
        roots.append(a.e_goi / 'data_processed')
    csvs = find_csvs(roots)
    pairs = [(p, pkg / 'data_processed' / n) for n, p in csvs.items() if not n.startswith('metadata/')]
    pairs += [(p, pkg / n) for n, p in csvs.items() if n.startswith('metadata/')]
    pairs += [(a.boundaries, pkg / 'metadata' / 'provinces.geojson')]
    pairs += [(ROOT / f, pkg / 'metadata' / Path(f).name) for f in REPO_METADATA[1:]]
    pairs += [(ROOT / f, pkg / 'docs' / Path(f).name) for f in REPO_DOCS]
    # Mã NEI giữ đường dẫn research/nei/ vì script tìm dữ liệu theo vị trí của chính nó.
    pairs += [(ROOT / f, pkg / 'code' / (f if f.startswith('research/') else Path(f).name)) for f in REPO_CODE]
    pairs += [(ROOT / f, pkg / 'dashboard' / f) for f in REPO_DASHBOARD]
    pairs += [(ROOT / DASHBOARD_GUIDE, pkg / 'dashboard' / Path(DASHBOARD_GUIDE).name)]
    if a.e_goi and not a.bo_viirs:
        pairs += [(a.e_goi / 'raw_data' / 'NTL' / 'VIIRS', pkg / 'raw_data' / 'NTL' / 'VIIRS'),
                  (a.e_goi / 'data_intermediate' / 'VIIRS_MONTHLY', pkg / 'data_intermediate' / 'VIIRS_MONTHLY')]
        if (a.e_goi / 'data_intermediate' / 'VIIRS_ANNUAL').is_dir():
            pairs.append((a.e_goi / 'data_intermediate' / 'VIIRS_ANNUAL', pkg / 'data_intermediate' / 'VIIRS_ANNUAL'))
    print('Đang so với gói đích (mỗi 2000 tệp in một dòng) ...', flush=True)
    jobs = copy_jobs(pairs)
    extra, gone = app_files(a.db, pkg, jobs + [(s, d) for s, d in moves])
    jobs += copy_jobs(extra)

    n_nat = sum(1 for _, d in moves if d.parent.name == 'DMSP')
    print(f'Gói: {pkg}')
    print(f'DMSP: chuyển {len(moves)} ảnh ({n_nat} toàn quốc → raw_data, {len(moves) - n_nat} tỉnh → data_intermediate)')
    print('  vệ tinh theo năm:', ', '.join(f'{y}={s}' for y, s in sorted(satellites.items())) or '(không rõ)')
    if unknown:
        print(f'  bỏ qua {len(unknown)} tệp không đúng mẫu tên, ví dụ {unknown[0].name}')
    print(f'Chép {len(jobs)} tệp ({sum(s.stat().st_size for s, _ in jobs) / 1e9:.2f} GB)')
    print(f'Tệp app cần mà gói chưa có → dashboard/du_lieu_app/: {len(extra)} tệp '
          f'({sum(s.stat().st_size for s, _ in extra) / 1e9:.2f} GB)')
    if gone:
        print(f'  CẢNH BÁO: {len(gone)} tệp vngis.db trỏ tới đã không còn trên máy này, ví dụ {gone[0]};'
              ' app sẽ báo mất ở các mục đó')
    print('Bảng chỉ số tìm thấy:', ', '.join(csvs) or '(không có)')
    missing = [n for n in CSV_NAMES if n not in csvs]
    if missing:
        print('  CHƯA TÌM THẤY:', ', '.join(missing), '→ thêm --csv <thư mục chứa chúng>')
    # Phần bàn giao theo kế hoạch: log, mã xử lý ảnh, xlsx/dta.
    tai_anh = bg.nhat_ky_tai_anh(a.e_goi) if a.e_goi else []
    loi = bg.loi_xu_ly(a.e_goi.parent / '_control') if a.e_goi and (a.e_goi.parent / '_control').is_dir() else None
    print(f'Nhật ký tải ảnh (logs/nhat_ky_tai_anh.csv): {len(tai_anh)} lượt tải ảnh đêm')
    print('Lỗi khi tải/xử lý (logs/loi_xu_ly.csv): '
          + ('không thấy thư mục _control cạnh gói trên ổ E' if loi is None else f'{len(loi)} lượt'))
    ma = bg.ma_xu_ly()
    print(f'Mã tải và xử lý ảnh (code/xu_ly_anh/): {len(ma)} tệp'
          + ('' if ma else ' — KHÔNG lấy được từ nhánh inspriring-newton (cần git và mạng)'))
    try:
        import pandas  # noqa: F401
        import openpyxl  # noqa: F401
        has_pandas = True
    except ImportError:
        has_pandas = False
        print('  CẢNH BÁO: thiếu thư viện để xuất .xlsx/.dta → chạy: pip install pandas openpyxl')
    old = [pkg / f for f in OBSOLETE if (pkg / f).exists()]
    if old:
        print(f'Bỏ {len(old)} tệp cũ không còn thuộc gói:', ', '.join(str(p.relative_to(pkg)) for p in old))
    clash = [d for _, d in moves if d.exists()]
    if clash:
        print(f'DỪNG: {len(clash)} ảnh DMSP đã có ở đích, ví dụ {clash[0]}; không ghi đè.')
        return 1
    if not a.apply:
        print('(chưa làm gì; đúng rồi thì chạy lại thêm --apply)')
        return 0
    if not has_pandas:
        print('DỪNG: cài pandas và openpyxl trước (pip install pandas openpyxl).')
        return 1

    for sub in ['raw_data/NTL/DMSP', 'raw_data/NTL/VIIRS', 'data_intermediate/DMSP_ANNUAL',
                'data_intermediate/VIIRS_MONTHLY', 'data_processed', 'metadata', 'code', 'dashboard', 'docs', 'logs']:
        (pkg / sub).mkdir(parents=True, exist_ok=True)
    for src, dst in moves:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
    for i, (src, dst) in enumerate(jobs, 1):
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        if i % 500 == 0:
            print(f'  đã chép {i}/{len(jobs)}', flush=True)
    rec = pkg / 'metadata' / 've_tinh_dmsp.csv'
    with (rec.open('w', encoding='utf-8-sig', newline='') if satellites or not rec.exists() else open(__import__('os').devnull, 'w')) as s:
        w = csv.writer(s)
        w.writerow(['year', 'satellite', 'source'])
        for y, sat in sorted(satellites.items()):
            w.writerow([y, sat, 'NOAA/DMSP-OLS/NIGHTTIME_LIGHTS stable_lights'])
    for p in old:
        p.unlink()
    for rel, data in ma:
        dst = pkg / 'code' / 'xu_ly_anh' / rel
        if not dst.exists() or dst.read_bytes() != data:
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(data)
    tables = sorted((pkg / 'data_processed').glob('*.csv'))
    for path in tables:
        if bg.can_xuat(path):
            print(f'  xuất .xlsx/.dta: {path.name}', flush=True)
            bg.xuat_dinh_dang(path)
    headers = {}
    for path in tables:
        with path.open(encoding='utf-8-sig', newline='') as s:
            headers[path.stem] = next(csv.reader(s), [])
    book = bg.codebook(headers)
    bg.ghi_csv(pkg / 'metadata' / 'CODEBOOK.csv', bg.CODEBOOK_HEADER, book)
    import pandas as pd
    pd.DataFrame(book, columns=bg.CODEBOOK_HEADER).to_excel(pkg / 'metadata' / 'CODEBOOK.xlsx', index=False, sheet_name='Codebook')
    if a.e_goi:
        bg.ghi_csv(pkg / 'logs' / 'nhat_ky_tai_anh.csv', bg.LOG_HEADER, tai_anh)
    if loi is not None:
        bg.ghi_csv(pkg / 'logs' / 'loi_xu_ly.csv', bg.ERROR_HEADER, loi)
    today = f'{dt.date.today():%d/%m/%Y}'
    n_viirs = sum(1 for _, d in jobs if d.suffix.lower() == '.tif' and 'VIIRS' in d.name.upper()
                  and {'raw_data', 'data_intermediate'} & set(d.relative_to(pkg).parts[:1]))
    new_rows = []
    if moves:
        new_rows.append([today, a.nguoi, 'DMSP', f'Sắp xếp {len(moves)} ảnh DMSP (toàn quốc và 63 tỉnh) vào gói'])
    if n_viirs:
        new_rows.append([today, a.nguoi, 'VIIRS', f'Bổ sung {n_viirs} ảnh VIIRS (thô và đã lọc theo tỉnh) vào gói'])
    bg.nhat_ky_cap_nhat(pkg / 'logs' / 'nhat_ky_cap_nhat.csv', new_rows)
    (pkg / 'docs' / 'BIEN_BAN_KIEM_TRA_DU_LIEU.md').write_text(bg.bien_ban(pkg, a.nguoi, loi), encoding='utf-8')
    (pkg / 'README.md').write_text(readme(satellites, csvs, (pkg / 'data_intermediate' / 'VIIRS_ANNUAL').is_dir()), encoding='utf-8')
    print(f'Xong. Mở {pkg / "README.md"} để kiểm tra.')
    return 0


if __name__ == '__main__':
    sys.exit(main())

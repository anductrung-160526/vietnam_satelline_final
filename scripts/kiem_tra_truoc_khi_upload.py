"""Kiểm tra bộ dữ liệu trước khi đưa lên Google Drive (thư mục NTL).

Chỉ đọc, không sửa, không xoá gì. Chạy trên máy có dữ liệu, ví dụ:

    python scripts\\kiem_tra_truoc_khi_upload.py --dmsp E:\\SatelliteData\\DMSP --viirs E:\\SatelliteData\\VIIRS ^
        --ranh-gioi E:\\SatelliteData\\ranh_gioi --csv data_processed

Kiểm:
  1. Ảnh DMSP 2004–2013 (theo năm) và VIIRS 2013–2025 (theo tháng): đếm tệp .tif theo
     từng kỳ, báo kỳ thiếu hoặc số tệp lệch (cắt theo tỉnh thì mỗi kỳ phải 63 tệp).
  2. Ranh giới tỉnh: có tệp ranh giới, đọc được và đủ 63 tỉnh (nếu có geopandas).
  3. CSV trích xuất: đủ các bảng chính, đếm dòng, có thư mục metadata.
Mỗi mục in OK / THIẾU / CẢNH BÁO; cuối cùng ghi tổng dung lượng để ước thời gian tải lên.
"""
import argparse
import csv
import re
import sys
from collections import Counter
from pathlib import Path

DMSP_YEARS = range(2004, 2014)
VIIRS_PERIODS = [(y, m) for y in range(2013, 2026) for m in range(1, 13)]
TINH = 63
CSV_CAN_CO = ['ntl_panel.csv', 'ntl_annual.csv', 'ntl_monthly.csv', 'ntl_overlap_2013.csv',
              'nei_annual.csv', 'nei_monthly.csv']
RANH_GIOI_DUOI = {'.geojson', '.json', '.gpkg', '.shp', '.zip'}

_RANGE = re.compile(r'(?<!\d)(20\d{2})(0[1-9]|1[0-2])\d{2}-(20\d{2})(0[1-9]|1[0-2])\d{2}(?!\d)')
_THANG = re.compile(r'(?<!\d)(20\d{2})[-_.]?(0[1-9]|1[0-2])(?!\d)')
_NAM = re.compile(r'(?<!\d)(20\d{2})(?!\d)')
_DAU_TAO = re.compile(r'_c\d{6,}')  # dấu thời gian tạo tệp của EOG, không phải kỳ ảnh


def ky_anh(path, theo_thang):
    """(năm, tháng) đọc từ tên tệp và tên thư mục; tháng 0 = theo năm; None = không rõ."""
    ten = _DAU_TAO.sub('', '/'.join(path.parts[-3:]))
    found = _RANGE.search(ten)
    if found:
        return int(found.group(1)), int(found.group(2)) if theo_thang else 0
    if theo_thang:
        thang = {(int(y), int(m)) for y, m in _THANG.findall(ten)}
        if len(thang) == 1:
            return thang.pop()
    nam = {int(y) for y in _NAM.findall(ten)}
    if len(nam) == 1:
        return nam.pop(), 0
    return None


def dung_luong(files):
    return sum(f.stat().st_size for f in files)


def gb(n):
    return f'{n / 1024 ** 3:.2f} GB'


def kiem_anh(ten, thu_muc, can_co, theo_thang):
    print(f'\n=== {ten}: {thu_muc}')
    if not thu_muc or not Path(thu_muc).is_dir():
        print('  THIẾU: không thấy thư mục')
        return False, 0
    files = [p for p in Path(thu_muc).rglob('*') if p.suffix.lower() in {'.tif', '.tiff'}]
    if not files:
        print('  THIẾU: không có tệp .tif nào')
        return False, 0
    toan_quoc = [f for f in files if f.name.upper().startswith('VN_')]
    if toan_quoc and len(toan_quoc) < len(files):  # thư mục gộp: đếm riêng ảnh toàn quốc
        nam_qg = {ky_anh(f, theo_thang) for f in toan_quoc}
        print(f'  Ảnh toàn quốc: {len(toan_quoc)} tệp, thiếu kỳ: '
              + (', '.join(str(k[0]) + (f'-{k[1]:02d}' if theo_thang else '') for k in can_co if k not in nam_qg) or 'không'))
        files = [f for f in files if f not in toan_quoc]
    dem = Counter()
    khong_ro = []
    for f in files:
        k = ky_anh(f, theo_thang)
        (dem.update([k]) if k else khong_ro.append(f))
    so_tep_moi_ky = Counter(dem[k] for k in can_co if dem[k])
    pho_bien = so_tep_moi_ky.most_common(1)[0][0] if so_tep_moi_ky else 0
    kieu = 'cắt theo tỉnh' if pho_bien >= TINH else ('ảnh toàn quốc' if pho_bien == 1 else f'{pho_bien} tệp/kỳ')
    print(f'  {len(files)} tệp .tif, {gb(dung_luong(files))}; thường {pho_bien} tệp mỗi kỳ ({kieu})')
    thieu = [k for k in can_co if dem[k] == 0]
    mong_doi = TINH if pho_bien >= TINH else pho_bien
    lech = [(k, dem[k]) for k in can_co if 0 < dem[k] != mong_doi]
    du = sorted(k for k in dem if k not in can_co)
    nhan = (lambda k: f'{k[0]}-{k[1]:02d}') if theo_thang else (lambda k: str(k[0]))
    ok = not thieu and not lech
    print(f'  {"OK" if not thieu else "THIẾU"}: {len(can_co) - len(thieu)}/{len(can_co)} kỳ có ảnh')
    if thieu:
        print('    Kỳ thiếu: ' + ', '.join(nhan(k) for k in thieu))
    if lech:
        print(f'  CẢNH BÁO: {len(lech)} kỳ không đủ {mong_doi} tệp: '
              + ', '.join(f'{nhan(k)} ({n})' for k, n in lech[:30]) + (' …' if len(lech) > 30 else ''))
    if du:
        print('  Ghi chú: có kỳ ngoài giai đoạn quy định: ' + ', '.join(nhan(k) for k in du[:20]))
    if khong_ro:
        print(f'  CẢNH BÁO: {len(khong_ro)} tệp không đọc được kỳ từ tên, ví dụ: {khong_ro[0]}')
    return ok, dung_luong(files)


def kiem_ranh_gioi(thu_muc):
    print(f'\n=== Ranh giới tỉnh: {thu_muc}')
    if not thu_muc or not Path(thu_muc).exists():
        print('  THIẾU: không thấy tệp/thư mục ranh giới')
        return False, 0
    p = Path(thu_muc)
    files = [p] if p.is_file() else [f for f in p.rglob('*') if f.suffix.lower() in RANH_GIOI_DUOI]
    if not files:
        print('  THIẾU: không có tệp .geojson/.gpkg/.shp/.zip')
        return False, 0
    for f in files:
        print(f'  - {f.name} ({f.stat().st_size / 1024 ** 2:.1f} MB)')
    shp = [f for f in files if f.suffix.lower() == '.shp']
    for s in shp:
        thieu = [d for d in ('.shx', '.dbf', '.prj') if not s.with_suffix(d).exists()]
        if thieu:
            print(f'  THIẾU: {s.name} thiếu tệp đi kèm {", ".join(thieu)} (shapefile phải đủ bộ)')
            return False, dung_luong(files)
    try:
        import geopandas as gpd
    except ImportError:
        print('  (không có geopandas nên không đếm số tỉnh; mở thử bằng QGIS để chắc chắn)')
        return True, dung_luong(files)
    ok = False
    for f in files:
        if f.suffix.lower() in {'.zip'}:
            continue
        try:
            so = len(gpd.read_file(f))
        except Exception as e:  # tệp hỏng hoặc không phải lớp ranh giới
            print(f'  CẢNH BÁO: không đọc được {f.name}: {e}')
            continue
        print(f'  {f.name}: {so} đối tượng' + ('  OK (63 tỉnh)' if so == TINH else ''))
        ok |= so == TINH
    if not ok:
        print('  CẢNH BÁO: không có tệp nào đúng 63 tỉnh (63 tỉnh trước sáp nhập)')
    return ok, dung_luong(files)


def kiem_csv(thu_muc):
    print(f'\n=== CSV trích xuất: {thu_muc}')
    p = Path(thu_muc) if thu_muc else None
    if not p or not p.is_dir():
        print('  THIẾU: không thấy thư mục')
        return False, 0
    ok = True
    files = []
    for ten in CSV_CAN_CO:
        f = p / ten
        if not f.is_file():
            print(f'  THIẾU: {ten}')
            ok = False
            continue
        files.append(f)
        with f.open(encoding='utf-8-sig', newline='') as stream:
            reader = csv.DictReader(stream)
            rows = list(reader)
        tinh = {r.get('province_code') for r in rows}
        nam = sorted({r.get('year') for r in rows if r.get('year')})
        print(f'  OK: {ten}: {len(rows)} dòng, {len(tinh)} tỉnh, năm {nam[0] if nam else "?"}–{nam[-1] if nam else "?"}')
        if len(tinh) != TINH:
            print(f'    CẢNH BÁO: {len(tinh)} tỉnh, cần {TINH}')
    khac = sorted(f.name for f in p.glob('*.csv') if f.name not in CSV_CAN_CO)
    if khac:
        print('  Tệp CSV khác (nên đưa lên luôn nếu cần): ' + ', '.join(khac))
        files += [p / n for n in khac]
    meta = p / 'metadata'
    if meta.is_dir():
        m = list(meta.glob('*'))
        print(f'  OK: thư mục metadata ({len(m)} tệp) — đưa lên cùng CSV')
        files += [f for f in m if f.is_file()]
    else:
        print('  CẢNH BÁO: không có thư mục metadata (tham số hiệu chỉnh, phương pháp NEI)')
    return ok, dung_luong(files)


def main():
    ap = argparse.ArgumentParser(description='Kiểm tra dữ liệu trước khi đưa lên Drive')
    ap.add_argument('--dmsp', help='thư mục ảnh DMSP')
    ap.add_argument('--viirs', help='thư mục ảnh VIIRS')
    ap.add_argument('--ranh-gioi', help='tệp hoặc thư mục ranh giới tỉnh')
    ap.add_argument('--csv', default='data_processed', help='thư mục CSV (mặc định data_processed)')
    a = ap.parse_args()
    ket_qua = [
        ('Ảnh DMSP 2004–2013', *kiem_anh('Ảnh DMSP 2004–2013', a.dmsp, [(y, 0) for y in DMSP_YEARS], False)),
        ('Ảnh VIIRS 2013–2025', *kiem_anh('Ảnh VIIRS 2013–2025 (2013 để hiệu chỉnh)', a.viirs, VIIRS_PERIODS, True)),
        ('Ranh giới tỉnh', *kiem_ranh_gioi(a.ranh_gioi)),
        ('CSV trích xuất', *kiem_csv(a.csv)),
    ]
    print('\n=== TÓM TẮT')
    for ten, ok, size in ket_qua:
        print(f'  {"OK   " if ok else "CHƯA "} {ten:<22} {gb(size)}')
    tong = sum(s for _, _, s in ket_qua)
    print(f'  Tổng dung lượng: {gb(tong)}')
    return 0 if all(ok for _, ok, _ in ket_qua) else 1


if __name__ == '__main__':
    sys.exit(main())

"""Sắp xếp ảnh DMSP đã xuất từ Earth Engine vào MỘT thư mục, mỗi tỉnh một thư mục con.

Trước (do scripts/tai_dmsp_len_drive.py tạo):
    NTL_DMSP_tinh/01_DMSP_2004_F16.tif …           NTL_DMSP_toan_quoc/VN_DMSP_2004_F16.tif …
Sau:
    <đích>/00_toan_quoc/VN_DMSP_2004.tif
    <đích>/01_ha_noi/01_DMSP_2004.tif
    <đích>/79_ho_chi_minh/79_DMSP_2004.tif
    <đích>/ve_tinh_dmsp.csv          năm → vệ tinh (F16/F18), vì tên tệp không còn ghi vệ tinh

Tên thư mục tỉnh theo kiểu của VIIRS_MONTHLY (mã_tên không dấu). Mặc định chỉ in kế hoạch;
thêm --apply để chuyển thật. Tệp được DI CHUYỂN (không chép), không ghi đè tệp đã có ở đích.

    python scripts\\sap_xep_dmsp.py --nguon "G:\\My Drive\\NTL_DMSP_tinh" "G:\\My Drive\\NTL_DMSP_toan_quoc" ^
        --dich "G:\\My Drive\\NTL\\DMSP"
    (xem kế hoạch, đúng rồi thì chạy lại thêm --apply)
"""
import argparse
import csv
import json
import re
import shutil
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BOUNDARIES = ROOT / 'backend' / 'data' / 'provinces.geojson'
NATIONAL_FOLDER = '00_toan_quoc'
_NAME = re.compile(r'^(VN|\d{2})_DMSP_(\d{4})_(F\d{2})(?:-\d+-\d+)?\.tif$', re.IGNORECASE)


def slug(text):
    """'Hồ Chí Minh' → 'ho_chi_minh' (bỏ dấu, đ → d, chữ thường, nối bằng _)."""
    text = text.replace('Đ', 'D').replace('đ', 'd')
    text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode()
    text = re.sub(r'^(tinh|thanh pho|tp\.?)\s+', '', text.strip(), flags=re.IGNORECASE)
    return re.sub(r'[^a-z0-9]+', '_', text.lower()).strip('_')


def province_folders(boundaries):
    data = json.loads(Path(boundaries).read_text(encoding='utf-8'))
    folders = {}
    for feature in data['features']:
        props = feature.get('properties', {})
        code = str(props.get('province_code') or props.get('ma_tinh')).zfill(2)
        folders[code] = f"{code}_{slug(props.get('province_name') or props.get('ten_tinh') or code)}"
    if len(folders) != 63:
        raise ValueError(f'{boundaries}: cần 63 tỉnh, thấy {len(folders)}')
    folders['VN'] = NATIONAL_FOLDER
    return folders


def plan(files, folders, target):
    """[(nguồn, đích)], {năm: vệ tinh}, [tệp không nhận ra]."""
    moves, satellites, unknown = [], {}, []
    for f in files:
        match = _NAME.match(f.name)
        if not match or match.group(1).upper() not in folders and match.group(1) not in folders:
            unknown.append(f)
            continue
        code, year, satellite = match.group(1).upper(), int(match.group(2)), match.group(3).upper()
        if satellites.setdefault(year, satellite) != satellite:
            raise ValueError(f'Năm {year} có hai vệ tinh ({satellites[year]}, {satellite}): kiểm tra lại {f}')
        moves.append((f, Path(target) / folders[code] / f'{code}_DMSP_{year}.tif'))
    return moves, satellites, unknown


def main(argv=None):
    ap = argparse.ArgumentParser(description='Gom ảnh DMSP vào một thư mục, mỗi tỉnh một thư mục con')
    ap.add_argument('--nguon', nargs='+', required=True, type=Path, help='thư mục ảnh vừa xuất')
    ap.add_argument('--dich', required=True, type=Path, help='thư mục đích, ví dụ G:\\My Drive\\NTL\\DMSP')
    ap.add_argument('--boundaries', type=Path, default=DEFAULT_BOUNDARIES)
    ap.add_argument('--apply', action='store_true', help='di chuyển thật (mặc định chỉ in kế hoạch)')
    a = ap.parse_args(argv)
    missing = [d for d in a.nguon if not Path(d).is_dir()]
    if missing:
        print('DỪNG: không thấy thư mục nguồn: ' + '; '.join(map(str, missing)))
        return 1
    # rglob: nhận cả ảnh đã bị kéo vào thư mục con
    files = [f for d in a.nguon for f in sorted(Path(d).rglob('*.tif')) if f.is_file()]
    if not files:
        print('DỪNG: thư mục nguồn có, nhưng không có tệp .tif nào (Drive có thể chưa đồng bộ xong về máy)')
        return 1
    moves, satellites, unknown = plan(files, province_folders(a.boundaries), a.dich)
    clash = [d for _, d in moves if d.exists()]
    print(f'{len(moves)} ảnh sẽ chuyển vào {a.dich} ({len({d.parent for _, d in moves})} thư mục con)')
    print('Vệ tinh theo năm:', ', '.join(f'{y}={s}' for y, s in sorted(satellites.items())))
    for src, dst in moves[:5]:
        print(f'  {src.name}  →  {dst.relative_to(a.dich)}')
    if unknown:
        print(f'Bỏ qua {len(unknown)} tệp không đúng mẫu tên, ví dụ: {unknown[0].name}')
    if clash:
        print(f'DỪNG: {len(clash)} tệp đã có ở đích, ví dụ {clash[0]}; không ghi đè.')
        return 1
    if not a.apply:
        print('(chưa chuyển gì; đúng rồi thì chạy lại thêm --apply)')
        return 0
    for src, dst in moves:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
    record = Path(a.dich) / 've_tinh_dmsp.csv'
    if record.exists():  # chạy nhiều lượt: giữ các năm đã ghi ở lượt trước
        with record.open(encoding='utf-8-sig', newline='') as stream:
            for row in csv.DictReader(stream):
                satellites.setdefault(int(row['year']), row['satellite'])
    with record.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['year', 'satellite', 'source'])
        for year, satellite in sorted(satellites.items()):
            writer.writerow([year, satellite, 'NOAA/DMSP-OLS/NIGHTTIME_LIGHTS stable_lights'])
    print(f'Đã chuyển {len(moves)} ảnh; ghi {Path(a.dich) / "ve_tinh_dmsp.csv"}.')
    return 0


if __name__ == '__main__':
    sys.exit(main())

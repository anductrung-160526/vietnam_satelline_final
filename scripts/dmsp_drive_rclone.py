"""Chuyển ảnh DMSP NGAY TRÊN Google Drive vào gói VN_NTL_Panel_2004_2025 bằng rclone (không cần ổ G:).

Ảnh toàn quốc → <gói>/raw_data/NTL/DMSP/VN_DMSP_<năm>.tif
Ảnh tỉnh      → <gói>/data_intermediate/DMSP_ANNUAL/<mã_tên>/<mã>_DMSP_<năm>.tif
Chuyển phía máy chủ (không tải về máy). Ghi năm → vệ tinh vào --ve-tinh (CSV cục bộ) để chép lên metadata/.

    python scripts\\dmsp_drive_rclone.py --remote gdrive: --nguon NTL_DMSP_tinh NTL_DMSP_toan_quoc NTL/DMSP ^
        --goi NTL/VN_NTL_Panel_2004_2025 --ve-tinh E:\\goi_ntl\\VN_NTL_Panel_2004_2025\\metadata\\ve_tinh_dmsp.csv
    (xem kế hoạch rồi chạy lại thêm --apply)
"""
import argparse
import csv
import subprocess
import sys
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dung_goi_ntl_drive import _DMSP, ROOT  # noqa: E402
from sap_xep_dmsp import province_folders  # noqa: E402


def remote_files(remote, folder):
    out = subprocess.run(['rclone', 'lsf', '-R', '--files-only', '--include', '*.tif', remote + folder],
                         capture_output=True, text=True, encoding='utf-8')
    if out.returncode:
        print(f'  (bỏ qua {folder}: {out.stderr.strip().splitlines()[-1] if out.stderr.strip() else "không đọc được"})')
        return []
    return [str(PurePosixPath(folder) / line) for line in out.stdout.splitlines() if line]


def plan(paths, folders, goi):
    moves, satellites, unknown = [], {}, []
    for p in paths:
        m = _DMSP.match(PurePosixPath(p).name)
        if not m or m.group(1).upper() not in folders:
            unknown.append(p)
            continue
        code, year = m.group(1).upper(), int(m.group(2))
        if m.group(3):
            satellites.setdefault(year, m.group(3).upper())
        dst = (f'{goi}/raw_data/NTL/DMSP/VN_DMSP_{year}.tif' if code == 'VN'
               else f'{goi}/data_intermediate/DMSP_ANNUAL/{folders[code]}/{code}_DMSP_{year}.tif')
        if p != dst:
            moves.append((p, dst))
    return moves, satellites, unknown


def main(argv=None):
    ap = argparse.ArgumentParser(description='Chuyển ảnh DMSP trên Drive vào gói bằng rclone')
    ap.add_argument('--remote', default='gdrive:', help='tên remote rclone, có dấu hai chấm')
    ap.add_argument('--nguon', nargs='+', required=True, help='thư mục trên Drive đang chứa ảnh DMSP')
    ap.add_argument('--goi', default='NTL/VN_NTL_Panel_2004_2025')
    ap.add_argument('--boundaries', type=Path, default=ROOT / 'backend' / 'data' / 'provinces.geojson')
    ap.add_argument('--ve-tinh', type=Path, help='nơi ghi CSV năm → vệ tinh')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args(argv)
    folders = province_folders(a.boundaries)
    paths = [p for d in a.nguon for p in remote_files(a.remote, d)]
    moves, satellites, unknown = plan(paths, folders, a.goi)
    nat = sum(1 for _, d in moves if '/raw_data/' in d)
    print(f'{len(paths)} ảnh DMSP trên Drive; chuyển {len(moves)} ({nat} toàn quốc, {len(moves) - nat} tỉnh)')
    print('Vệ tinh theo năm:', ', '.join(f'{y}={s}' for y, s in sorted(satellites.items())) or '(tên tệp đã bỏ F16/F18)')
    for s, d in moves[:3]:
        print(f'  {s}  →  {d}')
    if unknown:
        print(f'Bỏ qua {len(unknown)} tệp không đúng mẫu tên, ví dụ {unknown[0]}')
    if not a.apply:
        print('(chưa chuyển gì; đúng rồi thì chạy lại thêm --apply)')
        return 0
    if a.ve_tinh:  # kiểm tra nơi ghi TRƯỚC khi chuyển, để ổ ngoài rút ra không làm hỏng giữa chừng
        a.ve_tinh.parent.mkdir(parents=True, exist_ok=True)
    failed = 0
    for i, (s, d) in enumerate(moves, 1):
        r = subprocess.run(['rclone', 'moveto', a.remote + s, a.remote + d], capture_output=True, text=True)
        failed += r.returncode != 0
        if i % 50 == 0:
            print(f'  đã chuyển {i}/{len(moves)}')
    if a.ve_tinh:
        for y in range(2004, 2014):  # năm mà tên tệp đã bỏ F16/F18: theo lần tải từ Earth Engine
            satellites.setdefault(y, 'F16' if y <= 2009 else 'F18')
        a.ve_tinh.parent.mkdir(parents=True, exist_ok=True)
        with a.ve_tinh.open('w', encoding='utf-8-sig', newline='') as f:
            w = csv.writer(f)
            w.writerow(['year', 'satellite', 'source'])
            for y, sat in sorted(satellites.items()):
                w.writerow([y, sat, 'NOAA/DMSP-OLS/NIGHTTIME_LIGHTS stable_lights'])
    print(f'Xong: {len(moves) - failed} ảnh đã chuyển, {failed} lỗi (chạy lại để thử lại các ảnh lỗi).')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())

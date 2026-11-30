r"""Vì sao ảnh DMSP bị loại khỏi manifest? Đọc kết quả kiểm kê của prepare_demo.

CHỈ ĐỌC. Không ghi cơ sở dữ liệu, không sửa ảnh.

prepare_demo chỉ đưa vào manifest những dòng KHÔNG có issues. Một lỗi nhỏ ở
metadata cũng đủ làm cả 630 ảnh DMSP biến mất khỏi app mà không ai thấy vì sao.

    python scripts\kiem_dmsp.py --chuan-bi "E:\SatelliteData\_demo_preparation\20261130_104819_973735"
"""
import argparse
import csv
from collections import Counter, defaultdict
from pathlib import Path


def doc(path):
    if not path.is_file():
        return []
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--chuan-bi', dest='chuan_bi', type=Path, required=True)
    p.add_argument('--nguon', default='DMSP')
    a = p.parse_args()

    kiem_ke = doc(a.chuan_bi/'image_inventory.csv')
    loi = doc(a.chuan_bi/'image_errors.csv')
    bo = doc(a.chuan_bi/'excluded_images.csv')
    print(f'image_inventory.csv: {len(kiem_ke):,} dòng · image_errors.csv: {len(loi):,} · '
          f'excluded_images.csv: {len(bo):,}')

    hop = [r for r in kiem_ke if r.get('source') == a.nguon]
    print(f'\nDòng mang nguồn {a.nguon}: {len(hop):,}')
    if not hop:
        print(f'  Không dòng nào được nhận là {a.nguon}. Xem thử các đường dẫn có chữ '
              f'{a.nguon} trong ba tệp trên:')
        for ten, bang in (('image_errors', loi), ('excluded_images', bo), ('image_inventory', kiem_ke)):
            mau = [r for r in bang if a.nguon.lower() in r.get('path', '').lower()][:5]
            print(f'  {ten}: {sum(1 for r in bang if a.nguon.lower() in r.get("path","" ).lower()):,} dòng')
            for r in mau:
                print('    ', r.get('reason') or r.get('issues') or '(không ghi lý do)', '·', r['path'][:110])
        return

    theo_nam = Counter(int(r['year']) for r in hop if r.get('year'))
    print('  theo năm:', dict(sorted(theo_nam.items())))
    sach = [r for r in hop if not r.get('issues')]
    print(f'  không có issues (vào được manifest): {len(sach):,}')

    dem = Counter()
    vi_du = defaultdict(list)
    for r in hop:
        for m in (r.get('issues') or '').replace(';', ' ').split():
            dem[m] += 1
            if len(vi_du[m]) < 2:
                vi_du[m].append(r)
    print('\n=== LÝ DO BỊ LOẠI, nhiều nhất trước ===')
    for ma, n in dem.most_common():
        print(f'  {n:>6}  {ma}')
        for r in vi_du[ma]:
            print(f'          nodata={r.get("nodata")} dtype={r.get("dtype")} crs={r.get("crs")} '
                  f'scales={r.get("scales")} bands={r.get("band_names")}')
            print(f'          {r["path"][:110]}')
    if not dem:
        print('  (không có issues nào — ảnh hợp lệ, vấn đề nằm chỗ khác)')


if __name__ == '__main__':
    main()

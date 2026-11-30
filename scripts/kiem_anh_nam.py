r"""Năm nào có ảnh NĂM, năm nào chỉ có ảnh tháng? Đọc kết quả của prepare_demo.

CHỈ ĐỌC. Không ghi cơ sở dữ liệu, không tạo ảnh.

Ảnh năm quyết định build_light_classes chạy được tới đâu: ảnh trung bình toàn
giai đoạn chỉ dựng từ ảnh NĂM. Ảnh tháng nhiều không thay được việc đó.

    python scripts\kiem_anh_nam.py --chuan-bi "E:\SatelliteData\_demo_preparation\20261130_104819_973735"
"""
import argparse
import csv
from collections import defaultdict
from pathlib import Path


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--chuan-bi', dest='chuan_bi', type=Path, required=True,
                   help='Thư mục _demo_preparation của lượt prepare_demo')
    a = p.parse_args()

    bao = a.chuan_bi/'coverage_province_year.csv'
    if not bao.is_file():
        raise SystemExit(f'Không thấy {bao}')
    theo_nam = defaultdict(int)
    tinh_theo_nam = defaultdict(set)
    with bao.open(encoding='utf-8-sig', newline='') as stream:
        for r in csv.DictReader(stream):
            nam = int(r['year'])
            if int(r['annual_candidates']) > 0:
                theo_nam[nam] += 1
                tinh_theo_nam[nam].add(r['province_code'])

    moc = a.chuan_bi/'manifest_candidates.csv'
    thang = defaultdict(int)
    nguon_nam = {}
    if moc.is_file():
        with moc.open(encoding='utf-8-sig', newline='') as stream:
            for r in csv.DictReader(stream):
                nam, th = int(r['year']), int(r['month'] or 0)
                if th:
                    thang[nam] += 1
                else:
                    nguon_nam[nam] = r['source']

    print(f'{"năm":>6}{"tỉnh có ảnh NĂM":>18}{"nguồn":>10}{"số ảnh THÁNG":>16}')
    for nam in range(2004, 2026):
        n = theo_nam.get(nam, 0)
        dau = '  <<< THIẾU' if 0 < n < 63 else ('  <<< KHÔNG CÓ' if n == 0 else '')
        print(f'{nam:>6}{n:>18}{nguon_nam.get(nam, "—"):>10}{thang.get(nam, 0):>16}{dau}')

    du = sorted(n for n, v in theo_nam.items() if v == 63)
    viirs = [n for n in du if nguon_nam.get(n) == 'VIIRS']
    dmsp = [n for n in du if nguon_nam.get(n) == 'DMSP']
    print(f'\nĐủ 63 tỉnh ảnh năm: {len(du)} năm')
    print(f'  VIIRS: {viirs or "không có"}')
    print(f'  DMSP : {dmsp or "không có"}')
    print('\nĐỌC KẾT QUẢ')
    print('  build_light_classes --source VIIRS chỉ lấy ảnh NĂM trong 2014-2025;')
    print('  --source DMSP chỉ lấy ảnh NĂM trong 2004-2013. Năm nào không có ảnh năm')
    print('  thì không vào ảnh trung bình, dù có đủ 12 ảnh tháng.')


if __name__ == '__main__':
    main()

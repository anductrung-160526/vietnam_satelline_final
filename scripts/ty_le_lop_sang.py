r"""Năm lớp sáng chia diện tích ra sao? Đọc light_class_areas.csv của một lượt phân lớp.

CHỈ ĐỌC. Không ghi cơ sở dữ liệu, không tạo ảnh, không sửa gì.

Câu hỏi: bộ mốc vừa tính có thực sự chia được dữ liệu, hay dồn gần hết diện tích
vào một lớp? Bộ nào dồn hết vào một lớp thì bản đồ năm màu gần như một màu, dù
thuật toán đặt mốc nghe có căn cứ tới đâu.

    python scripts\ty_le_lop_sang.py --luot "E:\SatelliteData\cog\light_classes\20261130_101431_831365"
"""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

TEN_LOP = ['Không sáng', 'Sáng yếu', 'Sáng trung bình', 'Sáng mạnh', 'Sáng cực mạnh']


def doc(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def so(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--luot', type=Path, required=True, help='Thư mục lượt phân lớp có method.json')
    p.add_argument('--nam', type=int, help='Chỉ xét một năm; bỏ trống thì xét mọi dòng theo năm')
    p.add_argument('--tinh', nargs='*', help='Mã tỉnh để in bảng từng lớp, ví dụ 01 79 60 80')
    a = p.parse_args()

    method = json.loads((a.luot/'method.json').read_text(encoding='utf-8'))
    rows = doc(a.luot/'light_class_areas.csv')
    print(f"Nguồn {method['source']} · đơn vị {method['unit']} · phương pháp {method['method']}")
    print('Mốc: ' + ' · '.join(f'{b:.4f}' for b in method['breaks']))
    print(f"Ảnh trung bình các năm: {method['mean_period_years']} "
          f"(đủ giai đoạn: {method['mean_period_complete']})")
    print(f"Pixel vào Jenks: {method['pixels_into_jenks']:,} · GVF {method['gvf']:.4f}")

    # Chỉ lấy dòng theo NĂM: dòng tháng lặp lại cùng một tỉnh nên cộng vào sẽ sai trọng số.
    annual = [r for r in rows if int(r['month']) == 0]
    if a.nam:
        annual = [r for r in annual if int(r['year']) == a.nam]
    if not annual:
        raise SystemExit('Không có dòng theo năm nào khớp.')
    nam_co = sorted({int(r['year']) for r in annual})

    dien_tich = defaultdict(float)
    for r in annual:
        v = so(r['class_area_km2'])
        if v is not None:
            dien_tich[int(r['class_index'])] += v
    tong = sum(dien_tich.values())
    print(f'\n=== DIỆN TÍCH TỪNG LỚP, gộp {len(nam_co)} năm {nam_co} ===')
    print(f'  {"lớp":<18}{"km²":>16}{"% diện tích có dữ liệu":>26}')
    for i in range(5):
        print(f'  {TEN_LOP[i]:<18}{dien_tich[i]:>16,.1f}{100*dien_tich[i]/tong:>25.3f}%')

    sang = tong - dien_tich[0]
    if sang > 0:
        print(f'\n  Trong phần SÁNG (bỏ lớp 0, {sang:,.1f} km²):')
        for i in range(1, 5):
            print(f'    {TEN_LOP[i]:<18}{100*dien_tich[i]/sang:>8.3f}%')

    # Tỉnh nào không có lớp 3 và 4: bộ mốc không phân biệt được gì ở tỉnh đó.
    theo_tinh = defaultdict(lambda: defaultdict(float))
    for r in annual:
        v = so(r['class_area_km2'])
        if v is not None:
            theo_tinh[r['province_code']][int(r['class_index'])] += v
    trong = [c for c, d in theo_tinh.items() if d[3] == 0 and d[4] == 0]
    chi_mot = [c for c, d in theo_tinh.items() if sum(1 for i in range(1, 5) if d[i] > 0) <= 1]
    print(f'\n  Tỉnh KHÔNG có pixel nào ở lớp 3 và 4: {len(trong)}/{len(theo_tinh)}')
    print(f'  Tỉnh chỉ có đúng MỘT lớp sáng: {len(chi_mot)}/{len(theo_tinh)}')

    top = sorted(theo_tinh.items(), key=lambda kv: -kv[1][4])[:5]
    print('\n  Năm tỉnh có diện tích lớp "Sáng cực mạnh" lớn nhất (km²):')
    for code, d in top:
        print(f'    {code}  {d[4]:>10,.2f}')

    if a.tinh:
        print('\n=== TỪNG TỈNH CHỈ ĐỊNH, km² mỗi lớp (gộp các năm) ===')
        print(f'  {"mã":<5}' + ''.join(f'{TEN_LOP[i]:>18}' for i in range(5)))
        for ma in [m.zfill(2) for m in a.tinh]:
            d = theo_tinh.get(ma)
            if d is None:
                print(f'  {ma:<5}  (không có dòng nào)')
                continue
            print(f'  {ma:<5}' + ''.join(f'{d[i]:>18,.2f}' for i in range(5)))
        print('  So Hà Nội (01) và TP.HCM (79) với các tỉnh ven biển: nếu lớp "Sáng cực')
        print('  mạnh" của tỉnh ven biển LỚN HƠN hai thành phố này thì lớp đó không đo')
        print('  độ sáng đô thị. Nghi vấn đầu tiên là đèn tàu cá trên mặt nước.')

    print('\nĐỌC KẾT QUẢ')
    print('  Nếu phần SÁNG dồn trên ~90% vào lớp 1, bộ mốc không chia được dữ liệu:')
    print('  bản đồ năm màu sẽ gần như một màu. Đó là hệ quả của việc chạy Jenks trên')
    print('  thang TUYẾN TÍNH với bức xạ đuôi nặng, không phải lỗi cài đặt.')
    print('  Số này để QUYẾT ĐỊNH, không phải để tự sửa mốc cho đẹp.')


if __name__ == '__main__':
    main()

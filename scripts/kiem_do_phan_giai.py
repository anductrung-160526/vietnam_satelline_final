r"""Ảnh đêm đang ở độ phân giải nào? Đọc kết quả kiểm kê của prepare_demo.

CHỈ ĐỌC. Không ghi cơ sở dữ liệu, không sửa ảnh, không tạo ảnh.

Vì sao cần: ảnh tải từ Earth Engine mang độ phân giải do tham số `scale` lúc xuất
quyết định, không phải do bước cắt theo ranh giới. Bước dựng COG của dự án CỐ Ý
không đổi độ phân giải ảnh đêm (`build_cogs.ntl_cog`: không có `-tr`), vì giảm mẫu
làm đổi tổng bức xạ, tức đổi `sol` và `sol_density`. Chỉ ảnh NGÀY mới bị giảm mẫu
(`day_cog`: `-tr ... -r average`), và chỉ để nhìn.

Nên "đã chạy bước giảm độ phân giải chưa" không trả lời được bằng mắt: phải đo
chính các ảnh đang dùng. Cột pixel_size của image_inventory.csv là số đo đó.

Đối chiếu kỳ vọng (CLAUDE.md): VIIRS 500 m, DMSP 1 km. Ảnh để ở EPSG:4326 thì
pixel tính bằng ĐỘ, không phải mét: 15 giây cung = 1/240 độ ~ 0,004167 (~463 m ở
xích đạo) cho VIIRS, 30 giây cung = 1/120 độ ~ 0,008333 (~927 m) cho DMSP.

    python scripts\kiem_do_phan_giai.py --chuan-bi "E:\SatelliteData\_demo_preparation\20261130_112440_866114"
"""
import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

# Lưới gốc của hai sản phẩm, tính bằng độ. Đây là kỳ vọng để ĐỐI CHIẾU, không phải
# ngưỡng để tự sửa ảnh: lệch thì báo ra để người đọc quyết định.
MONG_DOI = {'VIIRS': 1/240, 'DMSP': 1/120}
SAI_SO = 0.02          # 2%: đủ rộng cho sai số làm tròn khi xuất ảnh, đủ chặt để thấy lệch thật


def met_xap_xi(do):
    """Đổi độ sang mét ở xích đạo, chỉ để người đọc hình dung; không dùng để tính toán."""
    return do * 111_320


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--chuan-bi', dest='chuan_bi', type=Path, required=True,
                   help='Thư mục _demo_preparation của lượt prepare_demo')
    a = p.parse_args()

    bao = a.chuan_bi/'image_inventory.csv'
    if not bao.is_file():
        raise SystemExit(f'Không thấy {bao}')

    theo_nguon = defaultdict(Counter)
    crs_theo_nguon = defaultdict(Counter)
    bo_qua = 0
    with bao.open(encoding='utf-8-sig', newline='') as stream:
        for row in csv.DictReader(stream):
            nguon, kich_thuoc = row.get('source', ''), row.get('pixel_size', '')
            if not nguon or not kich_thuoc:
                bo_qua += 1
                continue
            try:
                x, y = json.loads(kich_thuoc)
            except (ValueError, TypeError):
                bo_qua += 1
                continue
            theo_nguon[nguon][(round(float(x), 9), round(float(y), 9))] += 1
            crs_theo_nguon[nguon][row.get('crs', '')] += 1

    if not theo_nguon:
        raise SystemExit('Inventory không có dòng nào đọc được cả nguồn lẫn pixel_size.')

    print('ĐỘ PHÂN GIẢI THỰC TẾ CỦA ẢNH ĐANG DÙNG')
    print(f'Đọc: {bao}')
    if bo_qua:
        print(f'Bỏ qua {bo_qua} dòng không đọc được nguồn/pixel_size (ảnh lỗi hoặc ngoài phạm vi).')
    lech_tong = 0
    for nguon in sorted(theo_nguon):
        dem = theo_nguon[nguon]
        tong = sum(dem.values())
        mong = MONG_DOI.get(nguon)
        print(f'\n=== {nguon} · {tong:,} ảnh · {len(dem)} cỡ pixel khác nhau ===')
        if mong:
            print(f'  Kỳ vọng lưới gốc: {mong:.9f} độ (~{met_xap_xi(mong):.0f} m ở xích đạo)')
        print(f'  {"cỡ pixel (độ)":>34}  {"~m":>7}  {"số ảnh":>8}  nhận xét')
        for (x, y), so in dem.most_common():
            if mong is None:
                nhan_xet = 'không có kỳ vọng cho nguồn này'
            elif abs(x - mong)/mong <= SAI_SO and abs(y - mong)/mong <= SAI_SO:
                nhan_xet = 'khớp lưới gốc'
            elif x > mong or y > mong:
                nhan_xet = 'THÔ HƠN lưới gốc — đã bị giảm mẫu ở đâu đó'
                lech_tong += so
            else:
                nhan_xet = 'MỊN HƠN lưới gốc — đã bị tăng mẫu, không thêm thông tin thật'
                lech_tong += so
            print(f'  {x:>16.9f} x {y:<15.9f}  {met_xap_xi(x):>7.0f}  {so:>8,}  {nhan_xet}')
        he_toa_do = crs_theo_nguon[nguon]
        if len(he_toa_do) > 1:
            print(f'  Cảnh báo: {len(he_toa_do)} hệ toạ độ khác nhau trong cùng nguồn; '
                  'cỡ pixel của hai hệ không so trực tiếp với nhau được.')
        for ten, so in he_toa_do.most_common(3):
            print(f'    {so:>8,} ảnh ở {ten or "(không ghi CRS)"}')

    print('\nĐỌC KẾT QUẢ')
    if lech_tong:
        print(f'  {lech_tong:,} ảnh KHÔNG ở lưới gốc. Cần tìm bước nào đã đổi độ phân giải,')
        print('  vì đổi độ phân giải là đổi tổng bức xạ, tức đổi sol và sol_density.')
    else:
        print('  Mọi ảnh đều ở lưới gốc của sản phẩm: chưa có bước giảm mẫu nào chạm vào ảnh đêm.')
        print('  Đó là trạng thái ĐÚNG cho việc tính chỉ số. Nếu muốn ảnh nhẹ hơn để hiển thị,')
        print('  làm bản giảm mẫu RIÊNG cho bản đồ và giữ ảnh gốc cho phần tính toán.')
    print('  Số này để đối chiếu với tham số scale lúc xuất ảnh từ Earth Engine,')
    print('  không phải để tự sửa ảnh cho khớp.')


if __name__ == '__main__':
    main()

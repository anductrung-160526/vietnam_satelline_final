r"""Dựng cây thư mục ảnh đêm để đẩy lên Google Drive cho cô dùng.

Hai bước tách rời: script này chỉ DỰNG CÂY trên ổ cứng; việc đẩy lên Drive dùng
rclone. Tách ra vì nếu mạng đứt giữa chừng thì chỉ phải chạy lại bước đẩy, không
phải dựng lại từ đầu.

Hướng dẫn đầy đủ cả hai bước: docs/XUAT_ANH_DEM_RA_DRIVE.md

CẤU TRÚC DỰNG RA

    <đích>/
    ├── 00 - Toan quoc/          ảnh ghép toàn quốc, đã cắt theo ranh giới
    ├── 01 - An Giang/
    ├── 02 - Ba Ria - Vung Tau/
    ├── ...
    ├── 63 - Yen Bai/
    ├── DANH_MUC.csv             từng tệp: tỉnh, năm, tháng, nguồn, dung lượng, SHA-256
    └── DOC_TRUOC.txt            giải thích cho người nhận

VÌ SAO ĐÁNH SỐ Ở ĐẦU TÊN THƯ MỤC. Tiếng Việt xếp a < ă < â < b < c < d < đ < e,
nhưng Google Drive, Windows Explorer và macOS mỗi nơi xếp một kiểu với dấu tiếng
Việt. Đánh số theo đúng thứ tự tiếng Việt thì MỌI hệ thống đều hiện đúng thứ tự.
Muốn tên trần thì dùng --ten-tran, nhưng lúc đó thứ tự tuỳ máy người xem.

KIỂM TRA ĐÃ CẮT RANH GIỚI. Ảnh tỉnh lẽ ra đã cắt sẵn (ngoài ranh giới là NoData).
Script đo tỷ lệ NoData của từng tệp; tệp nào có 0 % NoData gần như chắc chắn CHƯA
cắt, là hình chữ nhật chứ không phải hình tỉnh. Những tệp đó bị liệt kê riêng và
không chép, trừ khi dùng --ke-ca-chua-cat.

    python scripts\xuat_anh_dem_ra_drive.py --root E:\SatelliteData --kiem-ke
    python scripts\xuat_anh_dem_ra_drive.py --root E:\SatelliteData --dich E:\Drive_CoDung
    python scripts\xuat_anh_dem_ra_drive.py --root E:\SatelliteData --dich E:\Drive_CoDung --tu 2020 --den 2024
"""
import argparse
import csv
import hashlib
import json
import re
import shutil
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

GOC = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(GOC))

KY_THANG = re.compile(r'_(VIIRS|DMSP)_(\d{4})(?:-(\d{2}))?[_.]')
# Thứ tự chữ cái tiếng Việt. Dùng để xếp tên tỉnh, không phải để hiển thị.
BANG_CHU = 'aăâbcdđeêghiklmnoôơpqrstuưvxy'


def khoa_tieng_viet(ten):
    """Khoá sắp xếp theo thứ tự chữ cái tiếng Việt, bỏ dấu thanh, giữ dấu chữ.

    Bỏ dấu thanh (sắc huyền hỏi ngã nặng) nhưng GIỮ ă â ê ô ơ ư đ, vì tiếng Việt
    xếp a < ă < â chứ không gộp chúng làm một.
    """
    tach = unicodedata.normalize('NFD', ten.lower())
    # U+0300..U+0323 là dấu thanh; U+0306 (breve) và U+0302 (circumflex) và
    # U+031B (horn) là dấu chữ, phải giữ.
    dau_thanh = {'\u0300', '\u0301', '\u0303', '\u0309', '\u0323'}
    giu = ''.join(c for c in tach if c not in dau_thanh)
    giu = unicodedata.normalize('NFC', giu)

    def hang(c):
        # Dấu cách và gạch nối xếp TRƯỚC mọi chữ cái: "Bà Rịa" phải đứng trước
        # "Bạc Liêu", vì sau "Ba" thì hết từ đến trước chữ c. Xếp dấu cách sau chữ
        # cái là đảo ngược hai tỉnh này — đã mắc lỗi đó một lần.
        if c in ' -':
            return -1
        return BANG_CHU.index(c) if c in BANG_CHU else len(BANG_CHU) + ord(c)

    return tuple(hang(c) for c in giu)


def khong_dau(ten):
    """Tên chỉ ASCII cho tên thư mục: Drive và Windows ít sinh chuyện hơn."""
    ten = ten.replace('Đ', 'D').replace('đ', 'd')
    bo = unicodedata.normalize('NFD', ten)
    bo = ''.join(c for c in bo if unicodedata.category(c) != 'Mn')
    return re.sub(r'\s+', ' ', re.sub(r'[^A-Za-z0-9 \-]', '', bo)).strip()


def danh_sach_tinh():
    path = GOC / 'backend' / 'core' / 'ranh_gioi' / 'config' / 'danh_muc_tinh.json'
    tinh = json.loads(path.read_text(encoding='utf-8'))
    return sorted(tinh, key=lambda t: khoa_tieng_viet(t['ten_tinh']))


def ty_le_nodata(path):
    """Tỷ lệ ô NoData. 0 % nghĩa là ảnh CHƯA cắt theo ranh giới."""
    import numpy as np
    import rasterio
    with rasterio.open(path) as image:
        mask = image.read_masks(1)
        return 1.0 - float(np.count_nonzero(mask)) / mask.size


def bam(path, khoi=1 << 20):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for mieng in iter(lambda: f.read(khoi), b''):
            h.update(mieng)
    return h.hexdigest()


def gom_anh_tinh(root, ma_tinh, slug, tu, den):
    """Ảnh đêm của một tỉnh: ưu tiên ảnh đã lọc nhiễu, không có thì lấy ảnh thô."""
    goc = Path(root) / 'VN_NTL_Panel_2004_2025'
    thu_muc = [goc / 'data_intermediate' / 'VIIRS_MONTHLY' / f'{ma_tinh}_{slug}',
               goc / 'raw_data' / 'NTL' / 'VIIRS' / f'{ma_tinh}_{slug}',
               goc / 'raw_data' / 'NTL' / 'DMSP' / f'{ma_tinh}_{slug}']
    ra = []
    for d in thu_muc:
        if not d.is_dir():
            continue
        for path in sorted(d.rglob('*.tif')):
            khop = KY_THANG.search(path.name)
            if not khop:
                continue
            nam = int(khop.group(2))
            if not (tu <= nam <= den):
                continue
            ra.append({'path': path, 'nguon': khop.group(1), 'nam': nam,
                       'thang': int(khop.group(3)) if khop.group(3) else 0})
    return ra


def gom_anh_toan_quoc(root, tu, den):
    """Ảnh ghép cả nước. Ba kiểu tên tệp, do hai bộ dựng khác nhau sinh ra:

        NTL_2020-07_cog.tif   build_monthly_cogs — VIIRS theo tháng
        VIIRS_2020_cog.tif    build_cogs        — VIIRS theo năm
        DMSP_2010_cog.tif     build_cogs        — DMSP theo năm

    Bắt sót kiểu nào là giai đoạn ấy không có ảnh toàn quốc mà không báo gì.
    """
    cog = Path(root) / 'cog'
    if not cog.is_dir():
        return []
    ra = []
    for path in sorted(cog.rglob('*.tif')):
        thang = re.search(r'NTL_(\d{4})-(\d{2})', path.name)
        nam_ = re.search(r'^(VIIRS|DMSP)_(\d{4})_cog', path.name)
        if thang:
            n, t, nguon = int(thang.group(1)), int(thang.group(2)), 'VIIRS'
        elif nam_:
            n, t, nguon = int(nam_.group(2)), 0, nam_.group(1)
        else:
            continue
        if tu <= n <= den:
            ra.append({'path': path, 'nguon': nguon, 'nam': n, 'thang': t})
    return ra


def doc_truoc(so_tinh, so_tep, dung_luong, tu, den):
    return f"""ẢNH ÁNH SÁNG BAN ĐÊM — 63 TỈNH TRƯỚC SÁP NHẬP

Nội dung: {so_tep:,} tệp GeoTIFF, {dung_luong/1e9:.1f} GB, giai đoạn {tu}–{den}.

CÁCH SẮP XẾP
  Thư mục "00 - Toan quoc" chứa ảnh ghép cả nước theo từng tháng.
  Các thư mục còn lại là {so_tinh} tỉnh, đánh số theo thứ tự chữ cái tiếng Việt.
  Đánh số để mọi máy đều hiện đúng thứ tự; dấu tiếng Việt xếp khác nhau tuỳ hệ điều hành.

TÊN TỆP
  <mã tỉnh>_<tên tỉnh>_<nguồn>_<năm>-<tháng>_...tif
  Nguồn VIIRS là ảnh theo tháng, 500 m. Nguồn DMSP là ảnh theo năm, 1 km.

ĐÃ CẮT THEO RANH GIỚI
  Vùng ngoài ranh giới tỉnh là NoData, không phải số 0. Mở bằng QGIS sẽ thấy đúng
  hình tỉnh. Số 0 là một giá trị bức xạ hợp lệ, nên đừng coi NoData và 0 như nhau.

ĐƠN VỊ
  VIIRS: nW/cm²/sr.  DMSP: DN (số nguyên 0-63, thang riêng của vệ tinh).
  HAI THANG ĐO KHÁC NHAU, KHÔNG SO SÁNH TRỰC TIẾP ẢNH DMSP VỚI ẢNH VIIRS.

DANH_MUC.csv
  Liệt kê từng tệp kèm SHA-256 để đối chiếu sau khi tải về, phòng tệp hỏng khi truyền.

MỞ BẰNG GÌ
  QGIS (miễn phí) mở trực tiếp. Excel không mở được GeoTIFF.
"""


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--root', type=Path, required=True, help=r'Ổ dữ liệu, ví dụ E:\SatelliteData')
    p.add_argument('--dich', type=Path, help='Thư mục dựng cây; bỏ trống thì chỉ kiểm kê')
    p.add_argument('--tu', type=int, default=2004)
    p.add_argument('--den', type=int, default=2025)
    p.add_argument('--kiem-ke', action='store_true', dest='kiem_ke',
                   help='Chỉ đếm và đo dung lượng, không chép gì')
    p.add_argument('--gop-nguon', action='store_true', dest='gop_nguon',
                   help='Để chung DMSP và VIIRS trong một thư mục tỉnh. Mặc định TÁCH, '
                        'vì hai nguồn khác đơn vị đo và để lẫn là mời người đọc so nhầm.')
    p.add_argument('--ten-tran', action='store_true', dest='ten_tran',
                   help='Tên thư mục không đánh số (thứ tự hiển thị tuỳ máy người xem)')
    p.add_argument('--ke-ca-chua-cat', action='store_true', dest='ke_ca',
                   help='Chép cả tệp không phát hiện NoData (nghi chưa cắt ranh giới)')
    p.add_argument('--bo-qua-bam', action='store_true', dest='bo_bam',
                   help='Không tính SHA-256; nhanh hơn nhiều nhưng mất phép đối chiếu')
    a = p.parse_args()

    if not a.root.is_dir():
        raise SystemExit(f'Không thấy {a.root}')
    if not a.kiem_ke and not a.dich:
        raise SystemExit('Cần --dich để dựng cây, hoặc --kiem-ke để chỉ xem.')

    tinh = danh_sach_tinh()
    nhom = {}
    for thu_tu, t in enumerate(tinh, 1):
        nhom[t['ma_tinh']] = (thu_tu, t, gom_anh_tinh(a.root, t['ma_tinh'], t['slug'], a.tu, a.den))
    toan_quoc = gom_anh_toan_quoc(a.root, a.tu, a.den)

    tong_tep = sum(len(v[2]) for v in nhom.values()) + len(toan_quoc)
    tong_byte = (sum(x['path'].stat().st_size for v in nhom.values() for x in v[2])
                 + sum(x['path'].stat().st_size for x in toan_quoc))
    trong = [v[1]['ten_tinh'] for v in nhom.values() if not v[2]]

    print(f'Ổ dữ liệu : {a.root}')
    print(f'Giai đoạn : {a.tu}–{a.den}')
    print(f'Ảnh tỉnh  : {tong_tep - len(toan_quoc):,} tệp · {len(tinh) - len(trong)}/{len(tinh)} tỉnh có ảnh')
    print(f'Toàn quốc : {len(toan_quoc):,} tệp'
          + ('' if toan_quoc else '   <<< CHƯA CÓ. Chạy build_monthly_cogs trước.'))
    print(f'Tổng      : {tong_tep:,} tệp · {tong_byte/1e9:.2f} GB')
    if trong:
        print(f'\nTỈNH KHÔNG CÓ ẢNH ({len(trong)}): ' + ', '.join(trong[:10])
              + (' …' if len(trong) > 10 else ''))

    theo_nam = defaultdict(lambda: [0, 0])
    for v in nhom.values():
        for x in v[2]:
            theo_nam[x['nam']][0] += 1
            theo_nam[x['nam']][1] += x['path'].stat().st_size
    print('\nTheo năm:')
    for nam in sorted(theo_nam):
        so, byte = theo_nam[nam]
        print(f'  {nam}  {so:>6,} tệp  {byte/1e9:>7.2f} GB')

    if tong_byte > 15e9:
        print(f'\nCẢNH BÁO: {tong_byte/1e9:.1f} GB vượt 15 GB miễn phí của Google Drive.')
        print('  Thu hẹp bằng --tu/--den, hoặc cô cần tài khoản có dung lượng lớn hơn.')
    if tong_tep > 5000:
        print(f'\nLƯU Ý: {tong_tep:,} tệp nhỏ. Drive giới hạn số lượt gọi nên đẩy lên sẽ')
        print('  chậm hơn nhiều so với vài tệp lớn. Xem phần rclone ở cuối.')

    if a.kiem_ke:
        print('\n(chế độ kiểm kê: chưa chép gì)')
        return 0

    a.dich.mkdir(parents=True, exist_ok=True)
    danh_muc, chua_cat = [], []
    da_chep = 0

    # Tên thư mục con mang luôn đơn vị đo: người mở thư mục thấy ngay hai nguồn
    # không cùng thang, trước khi kịp so hai con số với nhau.
    THU_MUC_NGUON = {'DMSP': 'DMSP - theo nam - don vi DN',
                     'VIIRS': 'VIIRS - theo thang - don vi nW tren cm2 tren sr'}

    def chep_nhom(ten_thu_muc, cac_anh, ten_tinh, ma_tinh):
        nonlocal da_chep
        for x in cac_anh:
            d = a.dich / ten_thu_muc
            if not a.gop_nguon and ma_tinh and x['nguon'] in THU_MUC_NGUON:
                d = d / THU_MUC_NGUON[x['nguon']]
            d.mkdir(parents=True, exist_ok=True)
            try:
                rong = ty_le_nodata(x['path'])
            except Exception as loi:                                   # noqa: BLE001
                print(f"  BỎ QUA (mở không được): {x['path'].name} — {loi}")
                continue
            if rong == 0.0 and not a.ke_ca:
                chua_cat.append(str(x['path']))
                continue
            dich = d / x['path'].name
            if not dich.exists() or dich.stat().st_size != x['path'].stat().st_size:
                shutil.copy2(x['path'], dich)
            da_chep += 1
            danh_muc.append({'thu_muc': str(d.relative_to(a.dich)), 'province_code': ma_tinh,
                             'province_name': ten_tinh, 'source': x['nguon'],
                             'year': x['nam'], 'month': x['thang'],
                             'file': dich.name, 'size_bytes': dich.stat().st_size,
                             'nodata_pct': round(rong * 100, 2),
                             'sha256': '' if a.bo_bam else bam(dich)})
            if da_chep % 200 == 0:
                print(f'  … {da_chep:,}/{tong_tep:,} tệp', flush=True)

    print('\nĐang dựng cây…')
    if toan_quoc:
        chep_nhom('00 - Toan quoc', toan_quoc, 'Toàn quốc', '')
    for ma, (thu_tu, t, cac_anh) in sorted(nhom.items(), key=lambda kv: kv[1][0]):
        if not cac_anh:
            continue
        ten = khong_dau(t['ten_tinh'])
        chep_nhom(ten if a.ten_tran else f'{thu_tu:02d} - {ten}', cac_anh, t['ten_tinh'], ma)

    with (a.dich / 'DANH_MUC.csv').open('w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=['thu_muc', 'province_code', 'province_name',
                                          'source', 'year', 'month', 'file',
                                          'size_bytes', 'nodata_pct', 'sha256'])
        w.writeheader()
        w.writerows(danh_muc)
    thuc = sum(r['size_bytes'] for r in danh_muc)
    (a.dich / 'DOC_TRUOC.txt').write_text(
        doc_truoc(len({r['province_code'] for r in danh_muc if r['province_code']}),
                  len(danh_muc), thuc, a.tu, a.den), encoding='utf-8')

    print(f'\nXong: {len(danh_muc):,} tệp · {thuc/1e9:.2f} GB vào {a.dich}')
    if chua_cat:
        print(f'\nKHÔNG CHÉP {len(chua_cat)} tệp vì 0 % NoData — nhiều khả năng CHƯA cắt')
        print('  theo ranh giới, tức là hình chữ nhật chứ không phải hình tỉnh:')
        for x in chua_cat[:5]:
            print(f'    {x}')
        if len(chua_cat) > 5:
            print(f'    … còn {len(chua_cat) - 5} tệp')
        print('  Muốn chép cả chúng thì thêm --ke-ca-chua-cat.')
    print(f'\nĐẨY LÊN DRIVE (hướng dẫn đầy đủ: docs/XUAT_ANH_DEM_RA_DRIVE.md):')
    print(f'  rclone copy "{a.dich}" drive_co:Anh_dem_VN --progress --transfers 8 --tpslimit 8')
    return 0


if __name__ == '__main__':
    sys.exit(main())

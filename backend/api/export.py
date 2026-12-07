"""Nút Export: một ZIP gồm 4 phần đúng yêu cầu của giảng viên.

    (a) ảnh đêm của tỉnh đã chọn   (b) chỉ số ảnh ngày
    (c) chỉ số ảnh đêm             (d) chỉ số kinh tế

Sinh trực tiếp khi người dùng bấm, không tiền tạo file. Phần nào chưa có dữ liệu thì vẫn
có file nhưng chỉ chứa dòng tiêu đề và một ghi chú — người dùng phải thấy rõ là thiếu,
chứ không phải lặng lẽ biến mất.
"""
import csv
import io
import zipfile
from pathlib import Path

from . import store

README = """VNGISDash — dữ liệu trích xuất
Tỉnh: {province_name} (mã {province_code})
Giai đoạn: {nam_tu}-{nam_den}
Ngày trích xuất: {thoi_diem}

Nội dung:
  chi_so_dem.csv       chỉ số ánh sáng ban đêm theo năm
  chi_so_kinh_te.csv   dân số, GDP (nguồn: giảng viên cung cấp)
  chi_so_kinh_te_dem_nei.csv  chỉ số kinh tế đêm theo năm, VIIRS 2014-2025:
                       l_res_road ánh sáng nhà ở + đường (mô hình OLS),
                       l_ne ánh sáng kinh tế đêm, nei_pct = 100 x l_ne / tổng ánh
                       sáng theo ô 500 m (không phải sol). Nguồn: VIIRS DNB, điểm
                       dịch vụ đêm OpenStreetMap, mật độ dân số WorldPop 2020.
  chi_so_kinh_te_dem_nei_thang.csv  cùng chỉ số theo tháng (mỗi tháng một mô hình
                       trên ảnh tháng); tỉnh-tháng thiếu ảnh không có dòng.
  anh_dem/             ảnh ánh sáng ban đêm (GeoTIFF) của các năm đã chọn

Nguồn ảnh:
  Ảnh đêm  DMSP-OLS 2004-2013 (1 km), VIIRS DNB 2014-2025 (500 m)
  Ảnh ngày Landsat 2004-2014 (30 m), Sentinel-2 2015-2025 (10 m)

Lưu ý phương pháp (bắt buộc đọc trước khi phân tích):
{canh_bao}

Ảnh ngày bản gốc (đầy đủ độ phân giải, ~24 GB mỗi năm) không kèm trong gói này; ảnh
được lưu ở tầng lạnh. Liên hệ nhóm dữ liệu để lấy liên kết tải.
"""


def _csv_bytes(rows, fields, note):
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(fields), extrasaction='ignore')
    writer.writeheader()
    writer.writerows(rows)
    if not rows:
        buffer.write(f'# {note}\n')
    return buffer.getvalue().encode('utf-8-sig')


def build(code, year_from, year_to, include_images=True, timestamp=''):
    """Trả về (tên file, bytes của ZIP). None nếu mã tỉnh không tồn tại."""
    data = store.indices(code, year_from, year_to)
    if data is None:
        return None
    warnings = '\n'.join(f'  - {w}' for w in data['canh_bao']) or '  (không có)'
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('DOC_TRUOC.txt', README.format(
            province_name=data['province_name'], province_code=code, nam_tu=year_from, nam_den=year_to,
            thoi_diem=timestamp, canh_bao=warnings).encode('utf-8'))
        archive.writestr('chi_so_dem.csv', _csv_bytes(
            data['dem'], store.NIGHT_FIELDS,
            'Chưa có chỉ số ánh sáng đêm cho tỉnh/giai đoạn này.'))
        archive.writestr('chi_so_kinh_te.csv', _csv_bytes(
            data['economy'], store.ECONOMY_FIELDS,
            'Chưa có dữ liệu kinh tế (dân số, GDP) — chờ giảng viên cung cấp.'))
        archive.writestr('chi_so_kinh_te_dem_nei.csv', _csv_bytes(
            store.nei(code, max(year_from, 2014), year_to) if year_to >= 2014 else [],
            store.NEI_FIELDS,
            'Chưa có chỉ số kinh tế đêm (NEI) cho tỉnh/giai đoạn này; NEI chỉ có 2014–2025.'))
        archive.writestr('chi_so_kinh_te_dem_nei_thang.csv', _csv_bytes(
            store.nei(code, max(year_from, 2014), year_to, thang=True) if year_to >= 2014 else [],
            store.NEI_FIELDS,
            'Chưa có chỉ số kinh tế đêm theo tháng cho tỉnh/giai đoạn này.'))
        if include_images:
            added = 0
            for entry in store.cog_years('NTL'):
                if not (year_from <= entry['year'] <= year_to):
                    continue
                path = Path(entry['path'])
                if path.is_file():
                    archive.write(path, f'anh_dem/{path.name}')
                    added += 1
            if not added:
                archive.writestr('anh_dem/CHUA_CO_ANH.txt',
                                 'Chưa có ảnh đêm dạng COG trong khoảng năm đã chọn.\n'
                                 'Chạy: python3 -m backend.data.build_cogs\n'.encode('utf-8'))
    # slug không dấu: tên file đi vào HTTP header, mà header chỉ nhận latin-1.
    name = f"vngisdash_{data['slug']}_{year_from}_{year_to}.zip"
    return name, buffer.getvalue()


# Hai dạng bảng, đúng như World Development Indicators cho tải về:
#   'rong' — mỗi dòng một tỉnh, mỗi cột một năm. Dễ đọc, dễ dán vào Excel.
#   'dai'  — mỗi dòng một cặp tỉnh-năm. Dạng Stata/R/pandas hay dùng để hồi quy.
def panel_csv(data, shape='rong'):
    """Bảng nhiều chỉ số × nhiều mốc. Cột mốc là '2010' hoặc '2024-07'."""
    moc = data['moc']
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    for entry in data['chi_so']:
        writer.writerow([f"# {entry['ten']} ({entry['don_vi']}) · mã {entry['ma']}"])
        writer.writerow([f"# {entry['mo_ta']}"])
    for warning in data.get('canh_bao', []):
        writer.writerow([f'# LƯU Ý: {warning}'])
    writer.writerow([])
    if shape == 'rong':
        writer.writerow(['province_code', 'province_name', 'chi_so', 'don_vi', 'source', *moc])
        for row in data['dong']:
            writer.writerow([row['province_code'], row['province_name'], row['chi_so'],
                             row['don_vi'], row['source'] or '',
                             *['' if v is None else v for v in row['gia_tri']]])
    else:
        writer.writerow(['province_code', 'province_name', 'period', 'chi_so', 'don_vi',
                         'gia_tri', 'source'])
        for row in data['dong']:
            for ky, value in zip(moc, row['gia_tri']):
                if value is None:
                    continue
                writer.writerow([row['province_code'], row['province_name'], ky,
                                 row['chi_so'], row['don_vi'], value, row['source'] or ''])
    return buffer.getvalue().encode('utf-8-sig')

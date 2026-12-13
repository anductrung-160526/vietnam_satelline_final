# Hướng dẫn cập nhật ảnh vệ tinh ban đêm cho các năm sau

Tài liệu này hướng dẫn bổ sung ảnh VIIRS của một năm mới vào bộ dữ liệu
`VN_NTL_Panel_2004_2025`, tính lại bảng chỉ số và ghi nhật ký. Ảnh DMSP đã ngừng phát hành
sau năm 2013 nên chỉ ảnh VIIRS được cập nhật.

## Nguyên tắc
- **Giữ nguyên kiến trúc:** không đổi cấu trúc thư mục, quy cách đặt tên tệp, tên cột và định
  dạng dữ liệu. Số liệu năm mới được nối tiếp vào chuỗi thời gian hiện có.
- **Không ghi đè ảnh cũ:** công cụ tải chỉ tải phần còn thiếu; ảnh đã có và hợp lệ được giữ nguyên.
- **Ghi nhật ký mọi lượt cập nhật** tại `logs/` theo mẫu:
  `Ngày cập nhật | Người thực hiện | Loại ảnh cập nhật (DMSP/VIIRS) | Nội dung chi tiết`.

## Chuẩn bị (một lần)
1. Cài môi trường theo mục 5 của `README.md`: Python 3.12, thư viện trong
   `code/xu_ly_anh/requirements.txt`, tài khoản và project Google Earth Engine.
2. Chép thư mục `code/xu_ly_anh/` và `dashboard/` ra máy làm việc (máy Windows có ổ đĩa đủ trống).
3. Đặt bộ dữ liệu trong một thư mục gốc, ví dụ `E:\SatelliteData\VN_NTL_Panel_2004_2025\`.
   Thư mục gốc (`E:\SatelliteData`) là giá trị của tham số `--root` ở các lệnh dưới đây.

## Bước 1. Mở rộng giai đoạn của phần mềm
Phần mềm hiện cố định giai đoạn 2004–2025. Khi thêm năm từ 2026 trở đi, nâng năm cuối ở các chỗ sau:

| Tệp | Nội dung cần sửa |
|---|---|
| `code/xu_ly_anh/province_pipeline/config/full_2004_2025.json` | thêm năm mới vào danh sách `years` |
| `dashboard/backend/data/calculate_ntl.py` | kiểm tra năm trong `read_manifest` (`2004 <= year <= 2025`) |
| `dashboard/backend/api/main.py` | `YEAR_MAX` và các giới hạn `le=2025` của tham số năm |
| `dashboard/backend/api/data_table.py`, `dashboard/backend/api/store.py` | mốc 2025 trong kiểm tra năm và giá trị mặc định |
| `dashboard/frontend/app.js` | hằng số `NAM_CUOI` |

## Bước 2. Tải ảnh VIIRS năm mới
Mở PowerShell trong thư mục `code\xu_ly_anh\`:

```
python -m task_pipeline.local authenticate --project <mã project Earth Engine>
python -m task_pipeline.local run --mode full --root E:\SatelliteData --range 1-63 --project <mã project Earth Engine>
```

- Ảnh thô được ghi vào `raw_data/NTL/VIIRS/<mã tỉnh_tên tỉnh>/`, mỗi tỉnh một ảnh mỗi tháng.
- Mỗi ảnh tải xong được tự động ghi một dòng vào `logs/nhat_ky_cap_nhat.txt`.
- Nếu lệnh dừng giữa chừng (mất mạng, hết hạn mức Earth Engine) hoặc có ảnh tải lỗi, chạy lại
  đúng lệnh trên: chỉ phần còn thiếu được tải. Mỗi ảnh được thử tối đa 4 lần; trạng thái từng ảnh
  lưu trong `E:\SatelliteData\_control\`.
- Có thể chia 63 tỉnh cho nhiều máy hoặc nhiều tài khoản bằng `--range`, ví dụ `--range 1-11`,
  `--range 12-22`…

## Bước 3. Lọc nhiễu và cắt theo tỉnh

```
python -m task_pipeline.local derive --mode full --root E:\SatelliteData --range 1-63 --only night
```

Kết quả: `data_intermediate/VIIRS_MONTHLY/` (ảnh tháng đã lọc) và `data_intermediate/VIIRS_ANNUAL/`
(ảnh năm, trung vị các tháng đã lọc). Lọc gồm: bỏ pixel không có quan sát sạch mây, đưa giá trị âm về 0,
thay đột biến tạm thời (cháy, tàu thuyền, khí đốt) bằng trung vị năm của pixel.

## Bước 4. Tính bảng chỉ số
Mở PowerShell trong thư mục `dashboard\`.

1. Lập danh sách ảnh đầu vào (mỗi dòng một ảnh tỉnh đã lọc):
   ```
   python -m backend.data.prepare_demo --root E:\SatelliteData
   ```
   Lệnh tạo `E:\SatelliteData\_demo_preparation\<thời điểm>\manifest_candidates.csv`. Mẫu cột ở
   `backend/data/ntl_images_mau.csv`.
2. Tính chỉ số ánh sáng đêm, kèm hiệu chỉnh liên kết DMSP–VIIRS:
   ```
   python -m backend.data.calculate_ntl --manifest <đường dẫn manifest_candidates.csv> --root E:\SatelliteData --calibrate
   ```
   Kết quả ghi vào `VN_NTL_Panel_2004_2025/data_processed/` (`ntl_panel.csv`, `ntl_annual.csv`,
   `ntl_monthly.csv`). Lệnh cũng ghi `ntl_overlap_2013.csv` (cặp DMSP–VIIRS 2013 dùng khớp hiệu
   chỉnh); tệp này là bảng phụ, không đưa vào gói bàn giao.
3. Tính chỉ số kinh tế đêm (NEI), trong thư mục `code\research\nei\`:
   - Cài thư viện riêng: `pip install -r requirements.txt`.
   - Chuẩn bị dữ liệu phụ trợ trong `code\data\`: một ảnh mật độ dân số WorldPop ở
     `data\worldpop\`, và tệp OpenStreetMap Việt Nam `vietnam-latest.osm.pbf` (tải tại
     https://download.geofabrik.de/asia/vietnam.html) ở `data\osm\vietnam_download\`.
   - Trích đường giao thông và điểm dịch vụ ban đêm, rồi tính NEI theo năm và theo tháng:
   ```
   python 01_fetch_data_config.py
   python 02_extract_L_NE.py --manifest <đường dẫn manifest_candidates.csv> --official
   python 02_extract_L_NE.py --manifest <đường dẫn manifest_candidates.csv> --official-monthly
   ```
   Kết quả: `nei_annual.csv`, `nei_monthly.csv` và `metadata/nei_method.json`. Phương pháp:
   `docs/CHI_SO_KINH_TE_DEM.md`.

## Bước 5. Kiểm tra và đóng gói
Chạy lại công cụ dựng gói `dung_goi_ntl_drive.py` (có trong `code\`, chạy từ thư mục mã nguồn dự án
`vietnam_satelline_final`, nơi có đủ `backend\`, `frontend\`, `docs\`):

```
python scripts\dung_goi_ntl_drive.py --dich <thư mục chứa gói> --e-goi E:\SatelliteData\VN_NTL_Panel_2004_2025 --nguoi "<họ tên>" --apply
```

Công cụ tự động:
- cập nhật `metadata/CODEBOOK.csv`;
- gom nhật ký tải ảnh (`logs/nhat_ky_tai_anh.csv`) và lỗi khi chạy mã (`logs/loi_xu_ly.csv`);
- ghi một dòng vào `logs/nhat_ky_cap_nhat.csv`;
- lập lại `docs/BIEN_BAN_KIEM_TRA_DU_LIEU.md`.

Mở biên bản kiểm tra và xác nhận:
- mọi bảng có đủ 63 tỉnh, không trùng khoá, không có SOL âm (cột "Kết luận" ghi "Đạt");
- năm mới có đủ 63 × 12 ảnh VIIRS thô và đã lọc (trừ tháng nguồn không phát hành ảnh);
- các tháng thiếu ảnh có ghi trong `logs/loi_xu_ly.csv`.

## Bước 6. Ghi nhật ký cập nhật
Kiểm tra dòng mới trong `logs/nhat_ky_cap_nhat.csv`, bổ sung nội dung chi tiết nếu cần, ví dụ:

| Ngày cập nhật | Người thực hiện | Loại ảnh cập nhật | Nội dung chi tiết |
|---|---|---|---|
| 15/02/2027 | Nguyễn Văn A | VIIRS | Bổ sung 756 ảnh VIIRS tháng 01–12/2026 của 63 tỉnh; tính lại ntl_* và nei_* |

## Bước 7. Cập nhật ứng dụng VNGISDash
Ứng dụng đọc cơ sở dữ liệu `dashboard/backend/data/vngis.db`. Sau khi có bảng mới, nạp vào ứng dụng
(thư mục `dashboard\`):

```
python -m backend.data.load_nei --csv <thư mục gói>\data_processed\nei_annual.csv
python -m backend.data.load_nei --csv <thư mục gói>\data_processed\nei_monthly.csv
python -m backend.data.load_demo --root E:\SatelliteData --prepared <thư mục _demo_preparation\<thời điểm>> --indices-dir <thư mục gói>\data_processed
```

Các lệnh nạp tự sao lưu `vngis.db` trước khi ghi. Mở ứng dụng và kiểm tra năm mới hiển thị trên
cả ba màn hình.

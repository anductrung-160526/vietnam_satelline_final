# NEI — thu thập dữ liệu pilot Hà Nội 2024

Pipeline độc lập dành cho nghiên cứu nguồn ánh sáng kinh tế đêm (POTLUM-inspired). Không sửa dashboard, không thay đổi quy tắc tính SOL hiện tại, không commit dữ liệu lớn. Chưa chạy mô hình phân rã hoặc tự gán nhãn anchor.

## 1. Mở nhánh bằng Antigravity (Windows / PowerShell)

Mở repository hiện có trong Antigravity, mở terminal ở thư mục repo. Kiểm tra `git status` trước; nếu có sửa đổi chưa commit, lưu/commit chúng theo quy trình của bạn trước khi chuyển nhánh, không dùng `reset --hard`.

```powershell
git fetch origin
git switch --track origin/nei-research
# Nếu đã có nhánh local: git switch nei-research; git pull --ff-only
python -m venv .venv-nei
.\.venv-nei\Scripts\python.exe -m pip install -r research/nei/requirements.txt
$PY = ".\.venv-nei\Scripts\python.exe"
$ROOT = "E:\SatelliteData\NEI_Research"
$PROJECT = "vngis-ee-2"
```

Dùng Python 3.11 hoặc 3.12. Thay `$ROOT` nếu ổ dữ liệu của bạn khác. `$PROJECT` đã đặt theo project Earth Engine `vngis-ee-2`; có thể đổi nếu cần. Không ghi email, token, credentials hoặc file dữ liệu vào Git. Với Linux/macOS, dùng `python3`, `.venv-nei/bin/python` và đường dẫn tương ứng; cú pháp biến trên là PowerShell.

## 2. Ranh giới nghiên cứu

Tái sử dụng GADM gốc ở `backend/core/ranh_gioi/config/boundaries.geojson`. Nếu chưa có (file này không được commit):

```powershell
& $PY -m backend.data.build_boundaries --tai-gadm
```

GADM là footprint nghiên cứu, không phải chứng nhận pháp lý địa giới 2024. Không dùng `backend/data/provinces.geojson` đã đơn giản hóa. Nếu ranh giới đang nằm nơi khác, truyền `--boundary "duong-dan.geojson"` trước tên lệnh. Hà Nội được chọn theo mã 01; dữ liệu chuẩn bị dùng đệm 1 km.

## 3. OSM lịch sử — tải trực tiếp về ổ cứng

```powershell
& $PY research/nei/collect.py --root $ROOT osm --years 2024 --pbf
```

Snapshot ngày 01/01/2025 đại diện cho cuối năm 2024. Gói SHP: ~608 MB; PBF bổ sung ~292 MB. Bỏ `--pbf` nếu cần tiết kiệm dung lượng. SHP được kiểm CRC khi tải mới; bản PBF lưu nguyên trạng để khai thác tag `opening_hours`, `building:levels` khi cần (chưa parse PBF). SHA-256, URL, kích thước lưu tại `metadata/osm_2024.json`. Không suy diễn dữ liệu không được lập bản đồ thành không có cửa hàng.

## 4. Earth Engine — tự động gửi tác vụ xuất ảnh

```powershell
& $PY research/nei/collect.py --root $ROOT --project $PROJECT export-viirs --years 2024 --authenticate
& $PY research/nei/collect.py --root $ROOT --project $PROJECT export-dw --years 2024
& $PY research/nei/collect.py --root $ROOT --project $PROJECT status
```

Lần đầu xác thực sẽ mở luồng đăng nhập Earth Engine trên máy bạn. Project phải đã đăng ký và có quyền dùng GEE. Sau đó không cần `--authenticate` trừ khi cần xác thực lại. Tác vụ chạy bất đồng bộ; `status` hiển thị trạng thái. Đợi tất cả `COMPLETED` rồi đồng bộ file. Record task giúp tránh nộp trùng: nếu FAILED, xem lỗi, sửa nguyên nhân rồi *chỉ* xóa file JSON tương ứng trong `metadata/gee_tasks` sau khi xác nhận task cũ đã kết thúc. Không nộp trùng hàng loạt.

- VIIRS: `NOAA/VIIRS/DNB/MONTHLY_V1/VCMSLCFG`. 12 tháng, toàn bộ hình chữ nhật bao ranh giới 63 tỉnh; giữ hai band `avg_rad`, `cf_cvg`, CRS/affine nguồn; không cắt đỉnh, không lọc giá trị 0, không nội suy. Kiểm tra số ảnh và grid của cả hai band trước khi gửi. Thư mục Drive `NEI_VIIRS_Vietnam`.
- Dynamic World: `GOOGLE/DYNAMICWORLD/V1`, Hà Nội + đệm 1 km, 10 m UTM 48N, tổng hợp năm: label_mode, built_prob (mean), n_obs. Thư mục Drive `NEI_DynamicWorld_Hanoi`. Đây là lớp phủ, không phải chức năng sử dụng đất.
- NoData = -9999; `cf_cvg=0` vẫn được lưu và loại khỏi quan sát hợp lệ khi audit. 12 tháng không nhất thiết có đủ dữ liệu tốt cho từng pixel.
- Export có thể xuất nhiều tile nếu ảnh lớn. VIIRS toàn quốc hình chữ nhật thông thường dự kiến một file/tháng; nếu có nhiều tile, bước clip sẽ báo thiếu file đơn, không nối bằng cách đổi tên. Giữ các tile và xử lý mosaic trên đúng grid trước khi chạy clip. Dynamic World có thể nhiều tile, script stage giữ nguyên.

## 5. Đồng bộ Drive về ổ dữ liệu

GEE chỉ xuất vào Drive, không tự tải vào ổ E. Dùng Google Drive Desktop hoặc tải hai thư mục đã hoàn thành từ Drive vào cùng một thư mục local (giữ tên thư mục, giải nén nếu tải ZIP). Ví dụ:

```powershell
$DRIVE = "G:\My Drive"
& $PY research/nei/collect.py --root $ROOT stage-drive --drive-dir $DRIVE
```

Thay đường dẫn bằng đường dẫn thật chứa `NEI_VIIRS_Vietnam` và `NEI_DynamicWorld_Hanoi`. Stage chỉ copy GeoTIFF, không ghi đè file đã có. Có thể copy thủ công vào `raw/VIIRS` và `raw/DynamicWorld` nếu không dùng Drive Desktop.

## 6. Cắt Hà Nội và kiểm tra chất lượng

```powershell
& $PY research/nei/collect.py --root $ROOT clip --years 2024
& $PY research/nei/collect.py --root $ROOT audit --years 2024
```

Clip giữ lưới gốc và hai band VIIRS, OSM cắt theo đệm 1 km và giữ thuộc tính. Audit kiểm tra đủ 12 tháng, đúng 2 band, grid trùng nhau, pixel có `cf_cvg > 0`; báo JSON `metadata/hanoi_viirs_audit.json`. Đây là kiểm kê kỹ thuật cơ bản, *chưa* kiểm chứng chất lượng radiance hoặc độ phủ POI theo quận. Audit không khẳng định ảnh đạt điều kiện POTLUM. Đừng dùng dữ liệu VIIRS 1 band hoặc SOL cấp tỉnh thay cho dữ liệu pixel.

## 7. Đầu ra

```text
NEI_Research/
  raw/VIIRS/VN_VIIRS_2024_01.tif ...
  raw/OSM/vietnam-250101-free.shp.zip
  raw/OSM/vietnam-250101.osm.pbf  (optional)
  raw/OSM/2024/*.shp + shapefile sidecars
  raw/DynamicWorld/DynamicWorld_Hanoi_2024*.tif
  processed/Hanoi/VIIRS/Hanoi_VIIRS_2024_01.tif ...
  processed/Hanoi/OSM/2024/*.gpkg
  metadata/gee_tasks/*.json
  metadata/osm_2024.json
  metadata/hanoi_viirs_audit.json
```

Mọi lệnh xử lý dùng đường dẫn ngoài repo. Không commit `.venv-nei` (đã có ignore riêng ở nhánh này). Không tự động ghi đè kết quả đã tồn tại; nếu thay nguồn hoặc sửa dữ liệu, dùng thư mục root mới hoặc chủ động lưu phiên bản cũ trước.

## 8. Mở rộng 2020–2024 (chỉ sau khi pilot đạt yêu cầu)

Thay `--years 2024` bằng `--years 2020:2024` ở `osm`, `export-viirs`, `export-dw`, `clip`, `audit`. Cần kiểm tra đặc trưng thời gian, những địa điểm đã tồn tại vào từng năm và độ phủ OSM trên Hà Nội, không tái sử dụng nhãn 2024 nếu không xác minh lịch sử.

## 9. Nguồn và giới hạn

- https://developers.google.com/earth-engine/datasets/catalog/NOAA_VIIRS_DNB_MONTHLY_V1_VCMSLCFG
- https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_DYNAMICWORLD_V1
- https://developers.google.com/earth-engine/guides/exporting_images
- https://download.geofabrik.de/asia/vietnam/
- https://doi.org/10.3390/rs12121922 (Ren et al., 2020)

OSM có giấy phép ODbL; ghi nguồn OpenStreetMap contributors khi phân phối/sử dụng công khai, kiểm tra điều khoản phân phối dẫn xuất. GADM có điều khoản riêng cho sử dụng nghiên cứu. Thiết kế hiện chỉ thu thập dữ liệu; WorldPop, ảnh kiểm chứng ban ngày, hồ sơ hoạt động, phân loại chức năng, bộ anchor, kiểm định nguồn và mô hình phân rã thuộc bước sau. Chưa chạy thử truy cập GEE hoặc tải hết dữ liệu trên máy người dùng. Test offline:

```powershell
& $PY -m unittest discover -s research/nei -p 'test_collect.py' -v
```

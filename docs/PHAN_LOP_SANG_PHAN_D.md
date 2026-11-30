# Phần D — phân lớp sáng, diện tích và kiểm chứng

**Cập nhật v9:** để sửa diện tích vượt 100% và kiểm tra/phục hồi tháng thiếu, dùng [SUA_DIEN_TICH_VA_THANG_THIEU.md](SUA_DIEN_TICH_VA_THANG_THIEU.md). Các lệnh/giới hạn v2/v8 dưới đây mô tả phiên bản trước sửa.

Phạm vi: VIIRS 2014–2025 và DMSP 2004–2013, cấp 63 tỉnh trước sáp nhập. Bộ phân lớp không dùng học máy. Code, CSV, API và tài liệu đã được kiểm tra trên ảnh biết trước; chưa coi là đã nghiệm thu toàn bộ ảnh thật trên máy Windows.

## 1. Đầu ra đã bổ sung

Trong thư mục của lượt phân lớp `<root>/cog/light_classes/<lượt chạy>/`:

| File | Nội dung |
|---|---|
| `*_classes.tif` | COG một băng uint8: mã lớp 0–4, NoData=255; không sửa raster bức xạ nguồn |
| `method.json` | Tên phương pháp, nguồn, các năm của ảnh trung bình, số pixel vào Jenks, kiểu/số bin, đơn vị, bốn mốc, tên lớp, phiên bản mã và GVF; giữ nguyên khi tiếp tục lượt cũ |
| `light_class_areas.csv` | Năm dòng mỗi tỉnh–năm–tháng, diện tích và % diện tích tự nhiên, cận ngưỡng, đơn vị, phiên bản |
| `light_class_validation.csv` | Một dòng mỗi ảnh: diện tích tỉnh, nguồn mẫu số, số pixel hợp lệ/NoData, diện tích có dữ liệu, độ phủ, diện tích sáng, sai lệch tổng lớp, trạng thái, đường dẫn ảnh |
| `validation_report.json` | Tổng số ảnh kiểm tra, ảnh dùng lại, ảnh rỗng, ảnh thiếu mẫu số, ảnh có độ phủ trên 100%, sai lệch lớn nhất và danh sách phép kiểm tra |

CSV dùng UTF-8 BOM để Excel Windows đọc tiếng Việt. Các file báo cáo được ghi sau khi tất cả ảnh đã qua kiểm tra; SQLite chỉ cập nhật dữ liệu lớp/summary trong một transaction sau đó, có backup trước cập nhật. Nếu lỗi ghi file hoặc database, đọc thông báo cuối; có file báo cáo không đồng nghĩa đã nạp SQLite thành công. Lượt chạy lại có thể thay các CSV/JSON kiểm chứng trong cùng thư mục, không sửa method.json cũ hoặc raster phân lớp đã dùng lại.

SQLite giữ bảng `light_class` cũ và thêm `light_class_summary`; tỷ lệ năm lớp lưu JSON tại `class_area_pcts`. API chỉ đọc kết quả đã lưu, không xử lý raster theo yêu cầu HTTP.

## 2. Ngưỡng và quy tắc phân lớp — Jenks Natural Breaks

Nguồn phương pháp: Li, T., Chen, H., & Ma, C. (2024). China's urbanisation evolution and metropolitan area expansion, based on the Prolonged Artificial Nighttime-light Dataset (PANDA, 1984–2020). *International Journal of Digital Earth*, 17(1), 2347448. doi:[10.1080/17538947.2024.2347448](https://doi.org/10.1080/17538947.2024.2347448) — mục 3, 3.1 và Hình 2.
Thuật toán gốc: Jenks, G. F. (1967). The data model concept in statistical mapping.
*International Yearbook of Cartography*, 7, 186–190.

### Cách đặt mốc

Mốc do **Jenks Natural Breaks với k = 4** đặt: cực đại hoá phương sai giữa các lớp, cực tiểu hoá phương sai trong lớp. Giải bằng quy hoạch động Fisher–Jenks nên **tối ưu toàn cục** với k đã cho — không phải k-means, không học máy, không có bước chọn k bằng chỉ số thống kê. Bốn lớp là **quy ước của bài báo**, đối chiếu bằng dữ liệu ngoài (mục 7), không phải số lớp dữ liệu tự bộc lộ.

Jenks chạy **một lần** trên **ảnh trung bình từng pixel của toàn bộ giai đoạn** (bài báo dùng DN trung bình 1984–2020 của PANDA), rồi áp cố định cho mọi năm và mọi tỉnh, để cùng một giá trị bức xạ luôn thuộc cùng một lớp ở mọi năm. Không chạy lại từng năm, không fit theo max từng ảnh.

Lớp 0 ("Không sáng", ký hiệu N của bài) **không do Jenks tạo ra**; Jenks chỉ chia các mã 1–4.

| Mã | Tên | Khoảng | Ghi chú |
|---|---|---|---|
| 0 | Không sáng | VIIRS: r < 0,5 · DMSP: DN = 0 | Trạng thái "Without NTL"; NoData=255 **không** thuộc lớp này |
| 1 | Sáng yếu | mốc₁ ≤ v < j1 | mốc₁ = 0,5 (VIIRS) hoặc DN 1 (DMSP) |
| 2 | Sáng trung bình | j1 ≤ v < j2 | j1, j2, j3 là ba mốc trong của Jenks k=4 |
| 3 | Sáng mạnh | j2 ≤ v < j3 | |
| 4 | Sáng cực mạnh | v ≥ j3 | Cận trên không hữu hạn |

Khoảng **đóng bên trái, mở bên phải**: bằng mốc thì thuộc lớp **cao hơn** (bài báo ghi low (0, 4), medium [4, 16), high [16, 37), extremely-high [37, 63]). Mã lớp tính bằng `np.searchsorted(mốc, giá_trị, side='right')`.

### Hai bộ mốc riêng, không dùng chéo

| Nguồn | Giai đoạn | Đơn vị | Cận dưới lớp 1 | Bin của histogram |
|---|---|---|---|---|
| VIIRS | 2014–2025 (ảnh năm; **không** lấy 2013) | nW/cm²/sr | 0,5 (ngưỡng nền dự án) | 2048 bin tuyến tính từ 0,5 tới giá trị lớn nhất; mốc làm tròn về cạnh bin |
| DMSP | 2004–2013, mỗi năm lấy vệ tinh mới nhất | DN | DN 1 (vì DN 0 là lớp 0: `stable_lights` của NOAA đã loại nền) | từng giá trị DN nguyên, không gộp bin → **chính xác tuyệt đối** |

Dự án **không có thang pixel chung** giữa hai nguồn (hiệu chỉnh DMSP→VIIRS hiện có chỉ ở cấp tỉnh, trên tổng `sol`), nên hai bộ mốc tính độc lập và `validate_breaks` **chặn** việc áp bộ mốc của nguồn này cho nguồn kia. Jenks chạy trên **giá trị tuyến tính**, đúng như bài báo (bài không dùng log).

Ảnh trung bình DMSP được **quy về DN nguyên** trước khi đặt mốc, vì thang của ảnh từng năm — nơi bộ mốc sẽ được áp — là DN nguyên 0–63.

### Thang tuyến tính so với thang log — tuỳ chọn `--scale`

Mặc định là **tuyến tính, đúng như bài báo**. Nhưng lượt VIIRS 2020–2024 ngày 30/11 cho thấy hệ quả: với mốc `0,5 · 13,62 · 64,68 · 149,08`, **95,92% diện tích sáng dồn vào lớp 1** và **32/63 tỉnh không có pixel nào ở lớp 3 hoặc 4**. Bản đồ năm màu gần như một màu.

Nguyên nhân không phải lỗi cài đặt: Jenks tối thiểu **bình phương** sai lệch, nên trên thang tuyến tính vài pixel cực sáng kéo hết mốc về phía sáng. Bài báo chạy tuyến tính được vì PANDA là **DN bị chặn 0–63**; bức xạ VIIRS **không chặn trên** và đuôi rất nặng.

`--scale log` đặt mốc trên `log(giá trị)` rồi quy mốc về đơn vị gốc, nên việc phân lớp ảnh vẫn so với bức xạ gốc. Đây là **đi lệch khỏi bài báo** và `method.json` ghi `jenks_scale: "log"` cùng câu cảnh báo. Nếu dùng, **phải khai báo trong báo cáo**: "Jenks theo Li, Chen & Ma (2024), nhưng áp trên log(bức xạ) vì VIIRS không bị chặn trên, khác PANDA là DN 0–63". Không được trình bày như thể làm y hệt bài.

Cận dưới lớp 1 (0,5 / DN 1) **không đổi** theo tuỳ chọn này. DMSP mặc định vẫn là DN nguyên, chính xác tuyệt đối; DMSP là thang bị chặn 0–63 **giống PANDA** nên không có lý do dùng log.

### Trung thực về cái này là gì

Đây là **quy ước phân loại thống kê có đối chiếu ngoài**, không phải cấu trúc tự nhiên của dữ liệu. Kết quả `scripts/do_so_lop_sang.py` ngày 30/11 cho thấy dữ liệu ánh sáng đêm **không có số lớp tự nhiên**: GVF giảm đều theo k, không sụp ở đâu, giống phân bố log-chuẩn không cụm. Vì vậy GVF ghi trong `method.json` là **số mô tả** của phép chia, **không** phải căn cứ chọn k. Không gán lớp sáng với mức kinh tế, loại đất hay mức sống.

### Hai điều đã biết, phải ghi kèm mọi bảng

1. **Mốc DMSP đi qua mốc đổi vệ tinh F16→F18 năm 2010 chưa hiệu chỉnh.** Ảnh trung bình 2004–2013 trộn F16 (2004–2009) và F18 (2010–2013); NOAA không hiệu chuẩn các vệ tinh DMSP với nhau và hai vệ tinh **không có năm chồng lấn** nên không đo được độ lệch bằng bộ dữ liệu này. `sol_ntl_hc` chỉ xử lý mốc 2013, không sửa mốc 2010.
2. **Không so mốc giữa hai nguồn, và không so mốc của dự án với 4/16/37 của bài báo.** Bài dùng PANDA đã hài hoà DMSP–VIIRS về một thang chung; dự án không có thang đó.

### Các mốc khác KHÔNG thay đổi

Ngưỡng nền (VIIRS 0,5; DMSP 0), ngưỡng sáng `lit_threshold` (VIIRS 1,5; DMSP DN 5) và các cột `lit_*` nằm **ngoài** việc phân lớp và giữ nguyên. Từ bản Jenks trở đi, `lit_area_km2` và lớp thay đổi của phần P1 tính **trực tiếp** từ ngưỡng sáng, không còn suy từ "mã lớp ≥ 2" — vì mốc Jenks không còn trùng ngưỡng sáng như bộ `[0,5 · 1,5 · P50 · P90]` cũ.

Moran dùng `sol_density` và trọng số tiếp giáp tỉnh, không dùng mã lớp 0–4, nên đổi mốc không trực tiếp đi vào Moran.

Giá trị âm trong ảnh đã lọc làm dừng. Ảnh đầu vào cần băng bức xạ scale=1, offset=0; một băng hoặc hai băng avg_rad/cf_cvg.

### Bộ mốc cũ đã bị thay

Bộ `[0,5 · 1,5 · P50 · P90]` (năm tham chiếu 2020; q50=3,0850000381469727 và q90=17,459999084472656) **không còn dùng**. Mọi ảnh phân lớp, `method.json` và snapshot mang bộ đó bị `validate_method` từ chối: phải chạy lại từ đầu. Giữ dòng này chỉ để đọc được các báo cáo cũ.

## 3. Diện tích và mẫu số

A_k = tổng diện tích các pixel hợp lệ thuộc lớp k. A_valid = tổng diện tích tất cả pixel hợp lệ. A_lit = A_2 + A_3 + A_4. Không nhân cố định mỗi pixel với 0,25 km².

- Với EPSG:4326: a_i = abs(dlon × dlat) × 111,320² × cos(vĩ độ tâm pixel). Đây là xấp xỉ đang dùng trong bộ tính; không gọi là diện tích ellipsoid chính xác.
- Với lưới chiếu mét: a_i = abs(dx × dy)/10⁶. Lưới xoay/CRS không hỗ trợ làm dừng.
- `class_area_pct = 100 × A_k / area_km2`.
- `valid_area_pct = 100 × A_valid / area_km2`.
- `lit_area_pct = 100 × A_lit / area_km2`.

Mẫu số `area_km2` là diện tích tự nhiên tỉnh, lấy từ CSV `province_areas.csv` phần A nếu có `--areas`; nếu không, lấy dòng tương ứng đúng tỉnh/năm/tháng trong `ntl_annual` hoặc `ntl_monthly`. Nguồn mẫu số lưu ở `area_source`; không thay bằng tổng diện tích pixel. Thiếu hoặc không có mẫu số dương thì tỷ lệ để trống, báo `missing_province_area`; không kết luận kiểm chứng tỷ lệ đã hoàn tất.

Theo quy tắc phần A, tính cả diện tích pixel giao biên tỉnh. Độ phủ có thể vượt 100%; giữ số và cờ `coverage_above_polygon`, không cắt về 100% hoặc tự sửa mask. Không tự kết luận mọi trường hợp vượt đều do pixel giao biên: cần đối chiếu mask và mẫu số, đặc biệt khi vượt nhiều. Muốn loại sai số giao biên phải làm bước diện tích phần giao polygon–pixel riêng, chưa triển khai ở đây.

Toàn NoData: diện tích hợp lệ bằng 0, các diện tích lớp bằng 0, nhưng tỷ lệ lớp và tỷ lệ diện tích sáng để trống, trạng thái `no_valid_pixels`; không kết luận tỉnh tối. `nodata_pixels` gồm ô ngoài tỉnh trong hình chữ nhật raster, không phải số pixel mây.

## 4. Phép kiểm chứng khi chạy

- Đối chiếu kích thước, CRS, transform, nguồn ảnh, ngưỡng và năm tham chiếu giữa COG và raster nguồn.
- Đối chiếu mask với tập pixel bức xạ nguồn hợp lệ, kể cả giá trị 0.
- Tính lại mã lớp từ bức xạ từng pixel, so với COG đã tạo; không chỉ tin tag THRESHOLDS.
- Kiểm tra vùng không hợp lệ được ghi 255, mã hợp lệ thuộc 0–4.
- Cộng diện tích từng lớp; đối chiếu với diện tích hợp lệ từ mask nguồn bằng rtol=1e−10, atol=1e−8 km². Sai lệch số thực rất nhỏ vẫn ghi lại đầy đủ trong CSV.
- Chỉ ghi kết quả SQLite khi toàn bộ ảnh vượt các kiểm tra trên. `passed` xác nhận các kiểm tra kỹ thuật, không có nghĩa đã xác nhận ý nghĩa kinh tế hay độ chính xác diện tích phần giao biên.

## 5. Lệnh chạy trên máy demo

Dừng uvicorn trước khi cập nhật dữ liệu. Không cần chạy lại `load_demo` nếu lần nạp trước đã thành công.

```powershell
git pull origin night-app
Test-Path "E:\SatelliteData\_demo_preparation\20261121_224811_221282\province_areas.csv"
Get-ChildItem "E:\SatelliteData\cog\light_classes" -Directory
```

**Lượt Jenks đầu tiên phải chạy mới cho từng nguồn** (bộ mốc cũ bị từ chối, nên `--resume-latest` trên lượt cũ sẽ dừng với lỗi "không phải JENKS_LI2024_MEAN_IMAGE"):

```powershell
python -m backend.data.build_light_classes --root "E:\SatelliteData" --source VIIRS --fractional-area --areas "E:\SatelliteData\_demo_preparation\20261121_224811_221282\province_areas.csv"
python -m backend.data.build_light_classes --root "E:\SatelliteData" --source DMSP --fractional-area --areas "E:\SatelliteData\_demo_preparation\20261121_224811_221282\province_areas.csv"
```

Mỗi nguồn ra một thư mục lượt riêng với `method.json` riêng. `--bins` chỉ đổi số bin của VIIRS (mặc định 2048); DMSP luôn theo DN nguyên.

Nếu thư mục lượt Jenks đã có method.json và ảnh phân lớp, tiếp tục để kiểm chứng/xuất CSV, không tạo lại COG đã có (phải truyền đúng `--source` của lượt đó):

```powershell
python -m backend.data.build_light_classes --root "E:\SatelliteData" --source VIIRS --resume-latest --areas "E:\SatelliteData\_demo_preparation\20261121_224811_221282\province_areas.csv"
```

Chỉ dùng đường dẫn `--areas` khi Test-Path=True; nếu dữ liệu chuẩn bị được chuyển thư mục, sửa theo vị trí thật. Có thể bỏ `--areas` để dùng diện tích trong SQLite, nhưng cần kiểm tra `missing_province_area` và `area_source`.

Nếu `--resume-latest` không tìm thấy method.json như lỗi đã gặp, chưa chạy lại phân lớp ngay. Tìm đường dẫn thật:

```powershell
Get-ChildItem "E:\" -Filter method.json -File -Recurse -ErrorAction SilentlyContinue | Select-Object FullName
```

Dùng `--resume-dir "THU_MUC_CHA_CUA_METHOD_JSON"` thay cho `--resume-latest`, đồng thời sửa `--root` về đúng kho dữ liệu. Nếu thật sự không còn kết quả cũ, bỏ hai tùy chọn resume để tạo lượt mới; bước này sẽ phân lớp lại các ảnh.

Chương trình vẫn đọc và đối chiếu từng pixel khi dùng lại ảnh nên cần thời gian. Kết thúc thành công sẽ in đường dẫn báo cáo và các số đếm. Chỉ sau đó khởi động app:

```powershell
python -m uvicorn backend.api.main:app --reload --port 8000
```

## 6. Kiểm tra trên app và đầu ra cần gửi lại

Chọn tỉnh, năm/tháng ở thanh chung, mở màn Ảnh đêm và lớp “năm mức sáng”. Bảng cột trái có km² và % tỉnh từng lớp, diện tích có dữ liệu/độ phủ, số pixel hợp lệ/NoData và trạng thái kiểm chứng. Có nút tải CSV đúng tỉnh/mốc đang chọn; API tương ứng `/api/demo/classes.csv?province_code=01&nam=2024&thang=0`. GeoTIFF tải qua nút ảnh hiện có. Số liệu vắng chưa được thay bằng 0.

Đã nhận đủ `validation_report.json`, `light_class_validation.csv`, `light_class_areas.csv` và `method.json` ngày 22/11. Đối chiếu số học đạt, nhưng chưa nghiệm thu độ chính xác diện tích và chuỗi tháng: 57 ảnh tháng rỗng, mọi ảnh năm có độ phủ vượt 100%, 20 mốc tỷ lệ sáng vượt 100%. Xem [báo cáo và việc cần xử lý](DOI_CHIEU_KET_QUA_PHAN_D.md). Sau khi xử lý cần xuất lại báo cáo và đối chiếu vài tỉnh/năm với raster/bản đồ thực tế.

## 7. Kiểm chứng ngoài bộ mốc (tinh thần Hình 3 của bài báo)

Bài báo kiểm chứng lớp sáng bằng cách đối chiếu với mật độ dân số, mật độ GDP và lớp phủ (Hình 3, Bắc Kinh). Dự án **thay bằng GRDP trên diện tích** của bảng kinh tế sẵn có, vì chưa có bộ điểm mẫu lớp phủ và phạm vi đã thu về chỉ còn kinh tế đêm.

Cách làm, **chỉ để báo cáo**: với mỗi nguồn, so tỷ lệ diện tích từng lớp theo tỉnh với `grdp_so_sanh`/`area_km2` bằng **tương quan hạng Spearman**. Báo kết quả như số mô tả.

Ba điều không được làm:
- Không kết luận nhân quả từ tương quan hạng.
- **Không chỉnh mốc để tăng tương quan.** Mốc do Jenks đặt trên ảnh trung bình, chốt một lần.
- Không gán lớp sáng với mức sống hay trình độ phát triển.

Chưa chạy: cần cơ sở dữ liệu có cả `light_class` của lượt Jenks và cột `grdp_*`, tức sau khi chạy xong `build_indices` và `build_light_classes` trên máy có dữ liệu.

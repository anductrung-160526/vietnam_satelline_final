# PHẦN B — GIAO DIỆN RAW / PROCESSED VÀ ĐỐI CHIẾU GRDP

## 1. Chức năng đã thực hiện

- Thanh phạm vi dùng chung: tỉnh, năm, cả năm hoặc tháng. Mặc định Hà Nội, 2024, cả năm.
- Chọn tỉnh trên bản đồ hoặc cột bên trái cập nhật phạm vi chung và bảng so sánh.
- Màn Chỉ số đêm hiển thị định danh trước, Raw trước Processed; số 0 được giữ, thiếu số có lý do.
- Raw gồm băng VIIRS gốc `avg_rad`, `cf_cvg`, dân số, GRDP so sánh và hiện hành. Hai băng ảnh chỉ có khi đã đăng ký file gốc phù hợp; ảnh năm tổng hợp không bị gán nhãn Raw.
- Trường Processed hiển thị tên dictionary, có ánh xạ tên cột SQLite cũ; `sol_raw` và `tnl` luôn ở nhóm Processed.
- Bảng so sánh nhiều tỉnh/nhiều năm giữ bộ lọc riêng. Khi chọn đúng một tỉnh và một mốc, phạm vi chung được cập nhật; các giá trị hiển thị luôn ghi rõ tỉnh/năm/tháng.
- Màn Ảnh đêm có lựa chọn bức xạ đã xử lý, hai băng Raw và năm mức sáng; chú giải ghi đơn vị/ngưỡng và diện tích từng mức.
- Thẻ diện tích trên bản đồ được đặt tên **Diện tích sáng**, không dùng diện tích tự nhiên tỉnh thay cho vùng sáng.
- Màn Kinh tế đêm có giá so sánh (mặc định), hiện hành và đối chiếu. Hai hồi quy dùng chung các tỉnh–năm có đủ hai loại GRDP và SOL dương, cùng đơn vị tỷ đồng.
- Các kết quả thiếu dân số/ảnh/mô hình không được thay bằng 0. Một tỉnh trong một năm không đủ mẫu hồi quy sẽ có lời giải thích, không tạo β giả.
- Khi chọn tháng, GRDP vẫn là số theo năm, được ghi rõ; không nội suy thành GRDP tháng.
- CSV tải xuống theo cùng phạm vi, giữ riêng hai cơ sở giá và nhãn loại giá dùng cho cột dẫn xuất.
- Dữ liệu giả nếu dùng kiểm thử có nhãn rõ; bộ nạp dữ liệu thật không tự gọi demo_seed.

## 2. Cách nạp dữ liệu thật trên máy demo

Đóng tiến trình uvicorn đang chạy trước khi nạp; giữ các bản sao database mà chương trình tạo.

```powershell
git pull origin night-app
python -m backend.data.load_demo --root "E:\SatelliteData" --prepared "E:\SatelliteData\_demo_preparation\20261121_224811_221282"
python -m backend.data.build_light_classes --root "E:\SatelliteData"
python -m uvicorn backend.api.main:app --reload --port 8000
```

Mở `http://localhost:8000`, tải lại trang để lấy frontend mới.

### Khôi phục lượt phân lớp bị lỗi bảng mã Windows

Nếu đã xử lý hết ảnh nhưng dừng tại `SCHEMA.read_text()` với `UnicodeDecodeError` (cp1252), cập nhật code và chạy:

```powershell
git pull origin night-app
python -m backend.data.build_light_classes --root "E:\SatelliteData" --resume-latest
```

Lệnh chọn thư mục mới nhất có `method.json` trong `E:\SatelliteData\cog\light_classes`, giữ bộ ngưỡng đã tính, đọc COG cũ để lấy diện tích và hoàn tất nạp SQLite. Không phân lớp lại những ảnh đã có. Vẫn cần thời gian đọc và kiểm tra 4.095 ảnh. Dừng app trước khi chạy. Nếu một ảnh còn thiếu, chỉ ảnh đó được phân lớp; ảnh có metadata/mask không khớp sẽ báo lỗi thay vì tự bỏ qua. Có thể chỉ định lượt cụ thể bằng `--resume-dir "E:\SatelliteData\cog\light_classes\TEN_THU_MUC"`.

Lần `load_demo` đã báo thành công thì không cần nạp lại chỉ để khắc phục lỗi này. Nếu cần nạp lại mà thiếu `grdp_all_prices.csv`, kiểm tra đúng thư mục chuẩn bị:

```powershell
Test-Path "E:\SatelliteData\_demo_preparation\20261121_224811_221282\grdp_all_prices.csv"
Get-ChildItem "E:\SatelliteData\_demo_preparation" -Filter grdp_all_prices.csv -Recurse
```

Đường dẫn dùng `_demo_preparation`, không có dấu gạch chéo giữa `_` và `demo_preparation`. Dùng thư mục cha của CSV tìm thấy cho `--prepared`; không cần chạy lại toàn bộ phần A chỉ vì nhập sai đường dẫn.

`load_demo`:

- Đọc `grdp_all_prices.csv`, `manifest_candidates.csv`, `image_inventory.csv` từ phần A.
- Lưu GRDP vào bảng `economy_prices` với khóa **tỉnh + năm + cơ sở giá**. Không ghi đè bảng `economy` cũ.
- Đăng ký đường dẫn ảnh tỉnh; Raw lấy đúng file hai băng avg_rad/cf_cvg trong raw_data.
- Nạp `ntl_annual.csv`, `ntl_monthly.csv`, và các CSV dictionary nếu có ở `<root>/VN_NTL_Panel_2004_2025/data_processed/`.
- Có thể dùng `--indices-dir "DUONG_DAN_KET_QUA_CHI_SO"` nếu kết quả tính nằm ở thư mục khác.
- Báo số dòng đã nạp từng bảng. Nếu indices là 0, màn hình sẽ ghi thiếu kết quả; kiểm tra CSV đầu vào hoặc chạy bước tính chỉ số trước.
- Sao lưu SQLite trước khi nạp, bổ sung bảng mới, giữ sổ COG và dữ liệu đang có. File backup được bỏ qua bởi Git.
- Kết quả dictionary ghép kinh tế phải có `grdp_price_basis` để được dùng ở đúng cơ sở giá; không tự gán kết quả thiếu nhãn thành giá so sánh.

`build_light_classes`:

- Cần đủ 63 ảnh năm VIIRS 2020 đã đăng ký; thiếu ảnh tham chiếu thì dừng, không khớp ngưỡng trên một mẫu thiếu.
- Chọn ngưỡng một lần từ năm tham chiếu, phân lớp các ảnh VIIRS 2020–2024 đã đăng ký, bao gồm ảnh tháng có mặt.
- In bốn mốc số thực tế, đường dẫn `method.json` và số ảnh đã phân lớp.
- Xuất COG lớp sáng vào `<root>/cog/light_classes/<thời điểm>/`; không sửa ảnh bức xạ gốc.
- Nạp diện tích từng lớp và đường dẫn COG vào database. Chỉ cập nhật sau khi cả lượt tạo ảnh thành công.
- Nếu Jenks không tạo được các mốc tăng nghiêm ngặt, dừng để rà soát, không tự nới mốc cho đủ năm lớp.

## 3. Căn cứ của năm mức sáng

Đây là **phân loại bức xạ thực nghiệm cho demo**, không phải chuẩn phân loại hoạt động kinh tế, đất đô thị hoặc mức sống. Không khẳng định các tài liệu tham khảo quy định chính xác năm khoảng này cho Việt Nam.

Hai bộ mốc riêng: **VIIRS** tính bằng nW/cm²/sr (2014–2025), **DMSP** tính bằng DN (2004–2013). Không dùng chung mốc giữa hai nguồn.

Ba mốc trên do **Jenks Natural Breaks k = 4** đặt trên **ảnh trung bình toàn giai đoạn**, theo Li, T., Chen, H., & Ma, C. (2024). China's urbanisation evolution and metropolitan area expansion, based on the Prolonged Artificial Nighttime-light Dataset (PANDA, 1984–2020). *International Journal of Digital Earth*, 17(1), 2347448. doi:[10.1080/17538947.2024.2347448](https://doi.org/10.1080/17538947.2024.2347448). Mốc đầu là cận dưới lớp 1 (VIIRS 0,5; DMSP DN 1).

| Mức | Khoảng | Căn cứ |
|---|---|---|
| Không sáng | VIIRS r < 0,5 · DMSP DN = 0 | Trạng thái "Without NTL" của bài báo; ngưỡng nền của dự án, không khẳng định pixel tối tuyệt đối |
| Sáng yếu | mốc₁ ≤ v < j1 | Lớp Low của bài báo |
| Sáng trung bình | j1 ≤ v < j2 | Lớp Medium |
| Sáng mạnh | j2 ≤ v < j3 | Lớp High |
| Sáng cực mạnh | v ≥ j3 | Lớp Extremely-high; cận trên không hữu hạn |

Bốn lớp sáng là **quy ước của bài báo có đối chiếu ngoài**, không phải cấu trúc tự nhiên của dữ liệu: `scripts/do_so_lop_sang.py` ngày 30/11 cho thấy GVF giảm đều theo k, không sụp ở đâu, nên dữ liệu không có số lớp tự nhiên. Không gán lớp với mức kinh tế hay mức sống.

- Mốc nền 0,5 (VIIRS): quy tắc loại nền đã có trong `CLAUDE.md` và `calculate_ntl.py`.
- DMSP lấy DN 0 là lớp 0 vì `stable_lights` của NOAA đã loại nền; trừ nữa là trừ hai lần.
- Ngưỡng sáng 1,5 (VIIRS) và DN 5 (DMSP) **không** còn là mốc phân lớp; chúng chỉ quyết định `lit_pixels`, `lit_area_km2` và giữ nguyên.
- Ba mốc Jenks phải được tính trên máy chứa ảnh thật; không dùng số từ ảnh mẫu kiểm thử thay thế.
- Jenks lấy theo **số pixel**, không theo trọng số diện tích. Pixel giao hai tỉnh có thể xuất hiện trong cả hai ảnh.
- Mốc DMSP đi qua mốc đổi vệ tinh F16→F18 năm 2010 **chưa hiệu chỉnh**; ảnh trung bình 2004–2013 trộn hai vệ tinh.
- Không so mốc của dự án với 4/16/37 của bài báo: bài dùng PANDA đã hài hoà, dự án không có thang chung.
- Các mốc được giữ nguyên giữa các năm và các tháng để thay đổi màu phản ánh thay đổi bức xạ, không phải thay đổi bộ chia mỗi năm.
- NoData được gán 255, không xếp vào lớp "Không sáng"; biên bằng mốc thuộc lớp cao hơn.
- Diện tích lớp là tổng diện tích pixel hợp lệ, có điều chỉnh theo vĩ độ ở EPSG:4326; pixel giao biên được tính cả pixel theo quy tắc phần A.
- Tổng diện tích năm lớp bằng diện tích pixel có dữ liệu, không ép bằng diện tích tự nhiên tỉnh khi thiếu quan sát.

### Tài liệu đối chiếu phương pháp

- [EOG — VIIRS Nighttime Light](https://eogdata.mines.edu/products/vnl/index.html): đơn vị bức xạ, vai trò cf_cvg, ảnh hưởng chất lượng quan sát và nguyên tắc xử lý/ngưỡng nhất quán theo thời gian. EOG không quy định năm khoảng phân loại của bản demo này.
- [Elvidge và cộng sự, 2021 — Annual Time Series of Global VIIRS Nighttime Lights](https://doi.org/10.3390/rs13050922): xử lý nền và tính nhất quán chuỗi thời gian. Ngưỡng data-range trong sản phẩm EOG khác ngưỡng cường độ r đang chia ở đây; không đánh đồng hai loại ngưỡng.
- [Liu và cộng sự, 2019 — Automated Extraction of Built-Up Areas](https://doi.org/10.3390/rs11131571): ví dụ xác định ngưỡng theo dữ liệu và đối chiếu với thông tin khác khi suy ra đất xây dựng. Dự án này không triển khai bộ phân loại học máy của bài báo và không gán mức sáng thành loại đất.

## 4. Kiểm tra trước khi demo trên Windows

- [ ] Bộ nạp báo đủ dòng hai loại GRDP và đường dẫn ảnh, có bản sao database.
- [ ] Không nhầm CSV chứa cả hai cơ sở giá với bộ đọc cũ chỉ có khóa tỉnh–năm.
- [ ] Đổi tỉnh trên bản đồ và trên thanh chung, đối chiếu tên tỉnh/năm ở cả ba màn.
- [ ] Chọn ảnh tháng để xem/tải Raw hai băng; ảnh năm hiển thị đúng thông báo khi không có Raw năm.
- [ ] Raw nằm trước Processed; số 0 vẫn là 0, thiếu dữ liệu có lý do.
- [ ] Bốn mốc thật trong method.json khớp chú giải và TIFF phân lớp; không dùng ngưỡng test.
- [ ] Diện tích năm lớp khớp kết quả xuất; raster bức xạ nguồn không bị thay đổi.
- [ ] Đối chiếu hai cơ sở giá, xem cờ sơ bộ 2024 và cờ cần rà soát nguồn.
- [ ] File CSV/GeoTIFF tải đúng tỉnh/năm đang chọn.

Đã kiểm tra tự động API, bộ nạp, phép chia lớp và diện tích trên dữ liệu biết trước; đã thử luồng trình duyệt desktop/mobile với ảnh tổng hợp có nhãn kiểm thử. Việc nạp và kiểm tra trực tiếp bộ ảnh thật ở ổ E: vẫn cần chạy trên máy demo.

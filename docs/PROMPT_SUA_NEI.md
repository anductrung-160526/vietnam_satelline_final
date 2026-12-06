# Prompt: sửa mã tách ánh sáng kinh tế đêm (L_NE) và chỉ số NEI

> Dán nguyên văn tệp này vào phiên làm việc mới. Viết ngày 06/12/2026, sau khi rà
> `01_fetch_data_config.py`, `02_extract_L_NE.py` và hai tệp test đi kèm.

---

## 0. Bối cảnh

Đọc `CLAUDE.md` và `docs/TINH_TRANG.md` trước. Dự án tính chỉ số kinh tế đêm cho
63 tỉnh (trước sáp nhập) từ ảnh DMSP 2004–2013 và VIIRS 2014–2025.

Bốn tệp cần sửa:

| Tệp | Vai trò |
|---|---|
| `01_fetch_data_config.py` (gốc repo) | Cấu hình chung + trích POI và lớp nền từ OSM PBF, không cần mạng |
| `tests/pycache/02_extract_L_NE.py` | Lưới, hiệu chỉnh, mô hình phần dư, thí nghiệm COVID, xuất NEI |
| `tests/test_fetch_data_config.py` | Test cho tệp 01 |
| `tests/test_extract_l_ne.py` | Test cho tệp 02 |

**Định nghĩa phải tuân theo** (ghi chú NEI của dự án):

```
NTL = L_res (nhà ở) + L_road (đèn đường) + L_ind (KCN, cảng, tàu cá) + L_NE (ăn uống, giải trí, du lịch, bán lẻ đêm) + ε
NEI = L_NE / NTL (tỷ trọng)   hoặc   L_NE / diện tích, dân số (cường độ)
```

`L_NE` là phần dư dương **sau khi đã trừ cả ba thành phần** L_res, L_road, L_ind.

---

## 1. Lỗi làm sai ý nghĩa NEI (ưu tiên cao nhất)

### 1.1. `l_ne_poi` đang được tính cho MỌI ô
`spatial_residual()`:
```python
grid[f"l_ne_poi_{year}"] = np.where(valid, np.maximum(0, actual - predicted), np.nan)
```
Ô công nghiệp chỉ bị loại khỏi **tập huấn luyện**, không bị loại khi dự báo. Vì vậy ánh
sáng KCN, cảng, sân bay, đuốc khí, tàu cá ven bờ đều bị tính thành L_NE.

**Sửa:**
- Chỉ tính `L_NE` ở ô có POI kinh tế đêm (`night_poi_count > 0`). Ô khác thì `L_NE = 0`,
  ghi rõ trong metadata.
- Che bỏ ô công nghiệp, cảng, sân bay và vùng biển (xem mục 2).

### 1.2. Cắt phần dư về 0 ở từng ô làm L_NE luôn bị thổi phồng
`max(0, phần dư)` giữ nửa dương của nhiễu ε và bỏ nửa âm. Cộng trên hàng trăm nghìn ô,
một tỉnh không có kinh tế đêm vẫn ra L_NE lớn.

**Sửa** (chọn một, ghi lựa chọn vào metadata):
- (a) Gộp phần dư có dấu lên tỉnh rồi mới chặn ở 0; hoặc
- (b) Chỉ nhận phần dư vượt ngưỡng sai số của mô hình, ví dụ phân vị 95 của phần dư
  trên tập kiểm định nhà ở thuần (out-of-fold, không dùng phần dư trên chính tập huấn luyện).

### 1.3. Tập "nhà ở thuần" dựa vào nhãn OSM rất thưa
`BASELINE_TAGS["building"] = ["residential", "apartments"]`. Ở Việt Nam phần lớn nhà gắn
`building=yes`, nên tập huấn luyện ít ô và dồn về đô thị. RandomForest không ngoại suy được
ra ngoài khoảng đã học, nên L_res ở lõi đô thị bị ước thấp và phần dư bị đẩy lên.

**Sửa:**
- Định nghĩa "nhà ở thuần" bằng WorldPop (mật độ dân > ngưỡng), Open Buildings, hoặc
  thêm `landuse=residential`, `building=yes|house`. Phải in ra số ô huấn luyện theo tỉnh.
- Cảnh báo, hoặc loại khỏi kết quả, những ô có biến dự báo nằm ngoài khoảng của tập
  huấn luyện.
- Báo cáo R² và sai số trên tập kiểm định của mô hình L_res cho từng năm.

### 1.4. Hệ số chặn dương của hiệu chỉnh DMSP làm ô tối thành ô sáng
```python
ntl_cal = np.maximum(0, slope * ntl_dmsp + intercept)
```
Ô có DMSP = 0 nhận `ntl_cal = intercept > 0`, tức ánh sáng giả rải khắp nông thôn
2004–2013. Lỗi này bị thay thế khi làm mục 3.1.

---

## 2. Che bỏ nguồn sáng không phải kinh tế đêm (L_ind)

**Lý do:** mô hình chỉ học quan hệ "dân số, đường, nhà ở → độ sáng". Nguồn sáng công
nghiệp không có trong mô hình nên toàn bộ ánh sáng của nó rơi vào phần dư. Các nguồn này
lại sáng hơn hàng quán nhiều lần nên lấn át tín hiệu cần đo.

| Nguồn | Cách lấy |
|---|---|
| Khu công nghiệp | `landuse=industrial` (đã có) |
| Cảng | Thêm `landuse=port`, `harbour=*`, `industrial=port` |
| Sân bay | Thêm `aeroway=aerodrome` |
| Biển, tàu cá | Mặt nạ đường bờ biển từ ranh giới GADM. Đánh dấu ô ven bờ (ô có một phần là biển) để kiểm riêng |
| Nông nghiệp chiếu sáng (thanh long: Bình Thuận, Long An, Tiền Giang) | **Chưa có trong định nghĩa** — cần hỏi người dùng có thêm thành phần này không |

**Cách làm theo bậc** — bắt đầu bậc 1, chỉ lên bậc trên nếu số liệu cho thấy cần:
1. Che cả ô có giao với các vùng trên, cộng mặt nạ biển.
2. Che theo diện tích: chỉ trừ phần diện tích công nghiệp, cảng trong ô.
3. Ước lượng L_ind: thêm diện tích KCN, cảng làm biến vào mô hình rồi trừ.

**Bắt buộc:** xuất bảng so sánh NEI theo tỉnh **trước và sau khi che**, để thấy tác động.
Nếu NEI của Hà Nội và TP.HCM giảm mạnh thì báo lại, đừng tự chuyển bậc.

Liên quan tới nghi vấn đang treo trong `TINH_TRANG.md`: Bình Thuận, Long An, Tiền Giang
dẫn đầu lớp "Sáng cực mạnh", không có Hà Nội và TP.HCM.

---

## 3. Trái với quyết định đã chốt trong CLAUDE.md

| # | Mã hiện tại | Phải theo |
|---|---|---|
| 3.1 | Hiệu chỉnh **tuyến tính**, cấp **ô 1 km**, năm **2012+2013** | **Log–log** `sol_viirs = a·sol_dmsp^b`, cấp **63 tỉnh**, **chỉ 2013** |
| 3.2 | Áp hiệu chỉnh cho cả 2004–2009 (F16) | Không có hiệu chỉnh nào sửa được mốc F16→F18 năm 2010; so sánh qua 2010 không hợp lệ |
| 3.3 | Giá trị năm VIIRS = **trung bình** các tháng | **Trung vị** các tháng (như `ntl_annual`) |
| 3.4 | Không trừ ngưỡng nền | Trừ nền VIIRS **0,5 nW/cm²/sr**; DMSP 0 |
| 3.5 | Không lọc chất lượng quan sát | Bỏ hoặc gắn cờ tháng ít lượt quan sát sạch mây (`cf_cvg`, cờ `U`) |
| 3.6 | Khoá dòng là `province` (tên) | `province_code` + `year` + `month` (`month = 0` với dòng năm) |
| 3.7 | Cột mới chưa đăng ký | Thêm `l_ne`, `l_res`, `nei`, … vào `CODEBOOK` của `backend/core/chi_so.py` nếu đưa vào bảng chính thức |
| 3.8 | CRS `EPSG:32648` | Diện tích tính theo `EPSG:6933` như phần còn lại của dự án |

**Đề xuất cho 3.1 + 3.2 (cần người dùng xác nhận trước khi làm):**
- Bỏ hàm `calibrate_dmsp_viirs` tự viết. Nếu cần chuỗi DMSP thì dùng `sol_cal` đã có
  của dự án.
- **Bản đầu tiên chỉ tính NEI cho VIIRS 2014–2025** (giai đoạn sạch, không có mốc nối).
  DMSP để giai đoạn sau, và không bao giờ vẽ liền qua 2010.

---

## 4. Thí nghiệm tự nhiên COVID

| # | Vấn đề | Sửa |
|---|---|---|
| 4.1 | Một khung giãn cách cho cả 63 tỉnh | Khung **theo từng tỉnh**. Tham khảo: TP.HCM Chỉ thị 16 từ 09/7 đến 30/9/2021; Hà Nội từ 24/7 đến khoảng 21/9/2021 — **phải đối chiếu văn bản gốc trước khi dùng**. Tỉnh không giãn cách thì không vào thí nghiệm |
| 4.2 | Mốc nền 2019-01 → 2021-06 chứa đợt giãn cách 4/2020 và 5–6/2021 | Mốc nền = **cùng các tháng của năm 2019**, loại ảnh hưởng mùa (tháng 7–9 là mùa mưa, nhiều mây) |
| 4.3 | Nhóm đối chứng có cả ô công nghiệp | Chỉ lấy ô nhà ở thuần, không công nghiệp, không POI |
| 4.4 | Dùng mức sụt tuyệt đối | Dùng **% thay đổi** hoặc log, vì ô sáng sụt nhiều hơn chỉ do sáng hơn |
| 4.5 | Tương quan `l_ne_poi_2021` với `l_ne_covid` tăng theo độ sáng một cách cơ học | Tương quan trên đại lượng tương đối, hoặc kiểm soát mức NTL (tương quan riêng phần) |
| 4.6 | Không lọc tháng mây | Bỏ tháng có `cf_cvg` thấp; in số tháng dùng được theo tỉnh |

Giữ nguyên nhãn "mô tả, chưa phải DiD nhân quả đã kiểm định" cho tới khi kiểm xu hướng
song song.

---

## 5. Lỗi ở tệp 01 (bộ lọc POI)

| # | Vấn đề | Sửa |
|---|---|---|
| 5.1 | Bar, pub, hộp đêm có `opening_hours="off"` hoặc `"closed"` vẫn được giữ (`always \| late`) | Loại điểm ghi rõ đóng cửa: `always & ~closed` |
| 5.2 | `"sunset-sunrise"`, `"22:00+"` bị loại dù là mở về đêm | Nhận hai dạng này |
| 5.3 | Tiêu chí "đóng sau 22:00", trong khi VIIRS chụp khoảng 01:30 | Thêm cờ `open_at_0130`; giữ cả hai, ghi rõ VIIRS chỉ thấy phần còn mở lúc khoảng 01:30 |
| 5.4 | Thiếu cảng, sân bay | Thêm thẻ như mục 2 |
| 5.5 | OSM ít có `opening_hours` | In số POI còn lại sau lọc theo từng tỉnh; cảnh báo tỉnh quá ít |

Sửa test tương ứng: hiện `test_strict_filter` **kỳ vọng sai** (giữ pub "off") và
`test_opening_hours` đặt `"sunset-sunrise"`, `"22:00+"` vào danh sách loại.

---

## 6. Lỗi khi chạy thật

| # | Vấn đề | Sửa |
|---|---|---|
| 6.1 | Ranh giới `province_pipeline/config/boundaries.geojson` không còn trong repo | Dùng `backend/core/ranh_gioi/config/boundaries.geojson` (cột `ma_tinh`, `ten_tinh`) |
| 6.2 | Biểu thức tìm năm, tháng trong tên tệp: `F182013…` không nhận ra 2013; `SVDNB_npp_20210101-20210131_…_c202102…` bị nhận là tháng 02 (ngày tạo tệp) | Viết hàm đọc tên tệp theo đúng quy ước tên trong `E:\SatelliteData`; thêm test cho tên thật của NOAA/EOG |
| 6.3 | Lưới tạo bằng vòng lặp Python trên cả khung bao; nếu ranh giới có Hoàng Sa, Trường Sa thì khung kéo tới 117°E, ngoài múi UTM 48 | Chỉ tạo ô giao với đất liền; tạo bằng mảng numpy; cân nhắc tính trực tiếp trên lưới pixel gốc của ảnh thay vì `zonal_stats` hàng trăm lượt |
| 6.4 | Ghi vào `data_processed/` chung với bảng chính thức | Ghi vào thư mục riêng, ví dụ `data_processed/experimental_nei/` |
| 6.5 | Mã nằm trong `tests/pycache/` (dễ nhầm với `__pycache__` bị `.gitignore` bỏ qua) | Chuyển `01_…` và `02_…` vào một thư mục mã, ví dụ `research/nei/`; sửa đường dẫn trong test |

---

## 7. Bổ sung còn thiếu so với định nghĩa

- **NEI cường độ:** `L_NE / area_km2` và `L_NE / dân số` — hiện chỉ có tỷ trọng.
- Các chỉ số con NEI-E, NEI-V, NEI-G: **chưa làm ở bản này**, chỉ ghi lại.

---

## 8. Quy tắc khi sửa

1. **Hỏi người dùng trước** khi làm các mục đổi phương pháp: 1.2 (chọn a hay b),
   2 (thêm nông nghiệp chiếu sáng?), 3.1–3.2 (chỉ VIIRS trước?), 4.1 (ngày giãn cách).
2. Không đổi `STATS_VERSION`, `calculate_ntl.py`, `build_indices` hay snapshot cơ sở dữ
   liệu. Mã NEI là thực nghiệm, **không** đổ vào bảng chính thức cho tới khi được duyệt.
   **Không chạy `build_indices`.**
3. Mỗi lỗi sửa xong phải có test tổng hợp (dữ liệu giả nhỏ, không mạng) chứng minh lỗi
   đã hết. Ví dụ: ô KCN không có POI thì `L_NE = 0`; tỉnh chỉ có nhiễu thì `L_NE ≈ 0`;
   pub "off" bị loại.
4. Chạy toàn bộ test của dự án (hiện 195 test pass) và báo kết quả thật.
5. Xong thì cập nhật `docs/TINH_TRANG.md`; commit lên nhánh đang làm, không tạo PR khi
   chưa được yêu cầu.

## 9. Kết quả cần báo lại

- Danh sách mục đã sửa, mục chưa sửa và lý do.
- Bảng NEI theo tỉnh trước và sau khi che (khi có dữ liệu thật).
- Số ô huấn luyện, R² của mô hình L_res theo năm.
- Những gì phải chạy trên máy có dữ liệu (`E:\SatelliteData`), theo thứ tự.

# NEI — Phase 0: kiểm kê repo và dữ liệu (đặc tả SVNCKH 2027)

Lập ngày 28/12/2026 theo `docs/SVNCKH_2027_NEI_Research_Spec.md` (mục 0.2–0.3, 5.4, 10.2, 11 Phase 0).
Tương ứng với `docs/data_audit.md` trong cấu trúc mà đặc tả gợi ý; tên tệp theo quy ước của repo.

**Phạm vi của báo cáo này.** Phiên lập báo cáo chạy trên máy ảo đám mây và chỉ có repo trong tay.
Dữ liệu thật nằm ở `E:\SatelliteData` và `data/` trên máy Windows, không có trong repo. Mạng của phiên
cũng không tới được Geofabrik, WorldPop hay Earth Engine. Vì vậy:

- Mục 1–3 là kiểm kê **mã nguồn**, có dẫn tệp và dòng: đây là phần đã xác minh.
- Mục 4 (gap dữ liệu) chỉ ghi điều suy ra được từ mã. Mọi ô về dữ liệu thật đều để `NOT_VERIFIED`
  cho tới khi chạy `scripts/kiem_ke_nei_phase0.py` trên máy có ổ E (mục 6).
- Không sửa pipeline chính, không tải dữ liệu, không tạo số liệu.

Trạng thái theo đặc tả: `AVAILABLE / PARTIAL / MISSING / INCOMPATIBLE / NOT_VERIFIED`.

---

## 1. Repo hiện có gì liên quan đến đặc tả

| Thành phần | Vị trí | Ghi chú |
|---|---|---|
| Luồng tải ảnh (Earth Engine) | nhánh `inspriring-newton`: `province_pipeline/`, `task_pipeline/` | Không nằm ở nhánh này. Tải VIIRS tháng `avg_rad` + `cf_cvg`, cắt theo 63 tỉnh |
| Lọc ảnh VIIRS tháng | `inspriring-newton:task_pipeline/derive.py: viirs_filtered` | Ghi `data_intermediate/VIIRS_MONTHLY/<NN_slug>/..._filtered.tif` |
| Kiểm kê ảnh cho app | `backend/data/prepare_demo.py: inventory` | Ra `manifest_candidates.csv`. Chỉ nhận ảnh tháng có tag `FILTER`, tức **ảnh đã lọc** |
| Trích POI OSM | `research/nei/01_fetch_data_config.py` | osmium đọc **một** tệp `data/osm/vietnam_download/vietnam-latest.osm.pbf` |
| Mô hình NEI hiện hành | `research/nei/02_extract_L_NE.py` | RF/OLS trên ô nhà ở thuần, L_NE = phần dư > q95. Lưới 500 m EPSG:32648 |
| Ranh giới | `backend/core/ranh_gioi/` | GADM 4.1, 63 tỉnh cũ. `boundaries.geojson` không commit (`.gitignore`) |
| Test | `tests/test_nei_extract.py`, `tests/test_nei_fetch.py` | Test logic NEI hiện hành, không có test nào cho M1–M4 |
| Thư viện | `research/nei/requirements.txt` | geopandas, rasterio, osmium, scikit-learn, scipy, pyproj, shapely ≥ 2. **Đủ để làm NNLS** (`scipy.optimize.nnls`). Không có cvxpy, pyarrow |

Repo **không có**: `configs/`, `data/` (bị `.gitignore`), mã Dynamic World, mã anchor, POTLUM, NNLS,
kiểm tra khả năng nhận dạng, Black Marble, CNEI, đầu ra raster/GeoParquet cấp ô.

## 2. Phát hiện ảnh hưởng trực tiếp tới đặc tả

### F1 — Ảnh VIIRS đã lọc bị chặn spike theo trung vị năm (ảnh hưởng nặng tới M2/M3)

`task_pipeline/derive.py` (nhánh `inspriring-newton`, dòng ~212–221): với mỗi pixel, giá trị nào
`> max(3 × trung vị năm, trung vị + 5)` bị **thay bằng trung vị năm**. Sau đó `prepare_demo` chỉ đưa
ảnh đã lọc vào manifest, và `02_extract_L_NE.py --manifest` đọc chính các ảnh này.

Đặc tả mục 6.2.3 viết: "Không tự động loại ánh sáng thay đổi mạnh vì có thể là tín hiệu kinh tế."
Phân rã theo chuỗi thời gian (M2/M3) dựa hoàn toàn vào **hình dạng 12 tháng**, nên làm phẳng các đỉnh
sẽ làm méo hồ sơ endmember.

→ **M0–M3 phải đọc ảnh thô** `raw_data/NTL/VIIRS/` (còn giữ `avg_rad` và `cf_cvg`), không đọc ảnh đã lọc.
Ảnh lọc chỉ dùng làm biến thể độ vững. Script kiểm kê đếm số pixel bị chặn từng tháng của Hà Nội
(cột `pixels_changed_by_filter`) để biết mức ảnh hưởng thật.

### F2 — Ngưỡng cf_cvg ≥ 2 của NEI hiện hành không được áp dụng, nhưng metadata ghi là có

Ảnh đã lọc chỉ có **một băng** `avg_rad_filtered` (`derive.py` ghi chú "Băng cf_cvg … bị bỏ khi ghi ảnh
đã lọc"). `02_extract_L_NE.py: read_radiance` (dòng 283–299) chỉ lọc khi băng 2 tên là `cf_cvg`, nên với
ảnh từ manifest bước lọc này **không chạy**. Cờ `cloud_filtered` được trả về nhưng không nơi nào dùng.
Trong khi đó `nei_method.json` (dòng 872) ghi vô điều kiện `"pixels with cf_cvg < 2 dropped"`.

Hệ quả thực tế: chỉ có `cf_cvg = 0` bị bỏ (do bộ lọc gốc); pixel có 1 lượt quan sát vẫn vào NEI.
Đây là lỗi của `nei_annual`/`nei_monthly` hiện hành, nằm ngoài Phase 0. **Chưa sửa**, cần người dùng quyết.

### F3 — Có thể đã trộn VCMSLCFG và VCMCFG trong cùng chuỗi

`task_pipeline/stats.py` (dòng 133) và README gói dữ liệu: "VCMSLCFG, thiếu tháng dùng VCMCFG".
Đặc tả mục 5.1 yêu cầu không trộn phiên bản/thuật toán trong một chuỗi. Không xác định được từ repo
tháng nào đã dùng VCMCFG. Script ghi tag `SOURCE_COLLECTION` của từng ảnh thô Hà Nội nếu tag tồn tại.
Nếu không có tag thì phải tra bảng `source_collection` mà `stats.py` xuất ra.

### F4 — Số âm bị đưa về 0 trước mọi bước; giá trị thiếu của WorldPop thành 0

- Bộ lọc đưa radiance âm về 0 trước khi lấy trung vị. Đặc tả (6.2.3) muốn so hai phương án clip/không
  clip, nên phải dùng ảnh thô.
- `02_extract_L_NE.py: population_density` (dòng 343–350) đổi NaN của WorldPop thành 0. Điều này trái
  với nguyên tắc 0.2.5 của đặc tả (thiếu dữ liệu ≠ 0). Ảnh hưởng nhỏ với NEI hiện hành.

### F5 — OSM chỉ có bản "latest", không có snapshot lịch sử

`DEFAULT_PBF = data/osm/vietnam_download/vietnam-latest.osm.pbf`. Đặc tả cần 5 bản
`vietnam-{210101,220101,230101,240101,250101}.osm.pbf` để gắn POI đúng năm và tránh look-ahead.
Bộ phân loại POI hiện tại (`NIGHT_TAGS`) mới gồm restaurant/fast_food/cafe/bar/pub/nightclub,
hotel/guest_house/hostel, convenience/mall/supermarket. Còn thiếu cinema/theatre/karaoke, toàn bộ
touring và fitness, marketplace, motel; chưa tách đúng 6 nhóm của Lin, chưa dedup node/way.
Bộ phân tích `opening_hours` chỉ hiểu một phần cú pháp, giá trị không phân tích được → unknown. Điều
này khớp với đặc tả.

### F6 — Lưới phân tích khác lưới gốc VIIRS

NEI hiện hành dựng lưới vuông 500 m trong EPSG:32648 rồi lấy trung bình pixel VIIRS rơi vào ô.
Đặc tả (6.1) ưu tiên giữ lưới gốc 15″. Với M2/M3 nên dùng chính lưới của ảnh VIIRS thô
(EPSG:4326, ~0,004167°) và tính diện tích ô bằng EPSG:6933.

## 3. Đối chiếu dữ liệu có sẵn → dữ liệu đặc tả cần

| Đặc tả cần | Repo/ổ E đang có (theo mã) | Việc phải làm |
|---|---|---|
| VIIRS tháng thô 2020–2024 + cf_cvg | `raw_data/NTL/VIIRS/<NN_slug>/` cắt theo tỉnh, 2013–2025 | Chạy script để xác nhận đủ 60 tháng × Hà Nội; kiểm tra bộ sưu tập (F3) |
| VIIRS tháng đã lọc | `data_intermediate/VIIRS_MONTHLY/` | Chỉ dùng cho kiểm tra độ vững (F1) |
| Ảnh năm EOG V2.2 (D08) | Không có. `VIIRS_ANNUAL` là trung vị ảnh tháng đã lọc, **không phải** EOG annual | Tải nếu cần benchmark M0 |
| Dynamic World (D02) | Không có | Viết script xuất GEE: xác suất built trung vị theo năm, số quan sát, Hà Nội 2024 trước |
| OSM lịch sử (D03) | Một PBF latest | Tải 5 PBF snapshot (~mỗi tệp vài trăm MB) |
| Ranh giới 2024 (D04) | GADM 4.1 63 tỉnh, không có cấp huyện | Đặc tả cần cấp quận/huyện cho tổng hợp; quyết nguồn |
| WorldPop (D05) | Đúng một raster mật độ (người/km²), năm 2020, dùng cho mọi năm | Tải R2025A (hoặc một bản) cho 2020–2024 cùng phiên bản |
| Anchor labels (D06) | Không có | **Nút thắt.** Cần quy trình gán nhãn + người duyệt |
| D07, D09–D18 | Không có | Theo ưu tiên mục 5.2; không chặn baseline |

## 4. Báo cáo gap (trạng thái hiện tại)

| ID | Tập dữ liệu | Trạng thái | Căn cứ |
|---|---|---|---|
| D01 | VIIRS Monthly V1 + cf_cvg | NOT_VERIFIED | Mã cho thấy có tải 2013–2025 kèm cf_cvg; chưa đọc tệp. Rủi ro F1, F3 |
| D02 | Dynamic World V1 | MISSING | Không có mã, không có đường dẫn |
| D03 | OSM PBF lịch sử 2020–2024 | MISSING (lịch sử) | Chỉ có bản latest (F5) |
| D04 | Ranh giới cố định 2024 | PARTIAL | GADM 4.1 63 tỉnh; chưa đối chiếu NSO/geoBoundaries; thiếu cấp huyện |
| D05 | WorldPop 2020–2024 | PARTIAL | Một năm (2020) theo `CLAUDE.md` và mã |
| D06 | Anchor labels | MISSING | Chưa có tệp hay quy trình |
| D07 | Black Marble VNP46A2 | MISSING | Không có mã |
| D08 | EOG annual V2.2 | MISSING | `VIIRS_ANNUAL` của repo là sản phẩm khác |
| D09 | ESA WorldCover | MISSING | — |
| D10 | SERVIR RLCMS | MISSING | — |
| D11 | Bản đồ đất/KCN chính thức | NOT_VERIFIED | Cần hỏi nhóm về quyền truy cập |
| D12 | Thống kê bán lẻ, lưu trú–ăn uống | PARTIAL | Repo chỉ có GRDP tỉnh (`prepare_grdp.py`); chưa có số bán lẻ/dịch vụ theo tháng |
| D13 | Lịch giãn cách COVID theo địa phương | MISSING | NEI hiện hành dùng **một** cửa sổ toàn quốc 07–09/2021; đặc tả 8.3 yêu cầu theo từng địa phương |
| D14 | NDVI | MISSING | Luồng ảnh ngày có NDVI Landsat/S2 cấp tỉnh, không phải MOD13A1 theo ô |
| D15–D18 | SDGSAT-1, giờ mở cửa, ERA5, flare/tàu cá | MISSING | Có `opening_hours` từ OSM latest; có che thanh long ở 60/80/82 (một phần D18) |

## 5. Chi phí, lưu trữ, quyền truy cập (ước lượng để quyết, chưa đo)

| Hạng mục | Ước lượng | Ghi chú |
|---|---|---|
| VIIRS thô Hà Nội 2024 | rất nhỏ (12 ảnh × vài trăm KB) | Đã có trên E nếu luồng tải chạy đủ |
| Dynamic World Hà Nội 2024, 10 m | vài trăm MB/năm nếu xuất 10 m; nhỏ nếu tổng hợp sẵn UAR ở lưới 500 m trên GEE | Nên tính UAR trên GEE rồi xuất ở lưới VIIRS. Dùng một trong mười project ở `CLAUDE.md`, không chia sẻ credential |
| 5 PBF OSM | khoảng 1,5–2,5 GB tổng | Geofabrik, giấy phép ODbL, phải ghi công |
| WorldPop 100 m, 5 năm | vài trăm MB | Kiểm tra giấy phép và covariates (có thể dùng NTL làm covariate → nguy cơ vòng tròn) |
| Anchor labels | công người, không phải dung lượng | 300–500 pixel/parcel cho pilot, cần ≥ 1 người duyệt |

## 6. Việc phải làm trên máy có ổ E để chốt mục 4

```bat
python scripts\kiem_ke_nei_phase0.py --root E:\SatelliteData
```

Script chỉ đọc: không ghi gì dưới `--root`, và từ chối nếu thư mục kết quả nằm trong `--root`.
Kết quả ghi vào `outputs\nei_phase0\` (không commit):

- `manifest.jsonl`: khuôn mục 10.2 (CRS, transform, độ phân giải, băng, nodata, tag, kích thước, sha256
  với OSM/WorldPop/ranh giới; thêm `--sha256-all` để băm cả ảnh VIIRS).
- `coverage.csv`: có/không theo tỉnh × năm × tháng 2020–2024, ảnh thô và đã lọc.
- `pilot_viirs_qa.csv`: Hà Nội từng tháng: phân bố cf_cvg (0/1/2/3/≥4), số pixel âm, số 0,
  số pixel bị bộ lọc spike thay đổi và lượng radiance bị bớt (F1), bộ sưu tập (F3).
- `gap_report.csv` + `summary.md`: tự chấm D01–D05; D06–D18 để `NOT_VERIFIED` cho kiểm tay.

Gửi lại `summary.md` và `pilot_viirs_qa.csv` để cập nhật mục 4 của báo cáo này.
Manifest mẫu theo mục 10.2, điền sẵn những gì biết từ mã: `docs/nei_phase0_manifest.yaml`.

## 7. Cần người dùng/nhóm quyết trước Phase 1

1. **F2**: sửa `02_extract_L_NE.py` (đọc cf_cvg từ ảnh thô, hoặc sửa metadata cho đúng) rồi tính lại
   `nei_annual`/`nei_monthly`? Hay giữ nguyên bảng chính thức và chỉ ghi giới hạn?
2. **Đặc tả và NEI chính thức là hai hướng khác nhau.** `nei_annual` (đã chốt 07/12/2026) là hồi quy
   phần dư, gần với phương án dự phòng 7.7 của đặc tả. Đặc tả yêu cầu M3 (NNLS theo chuỗi tháng).
   Có giữ cả hai (NEI hiện hành thành một benchmark M_MASK/hồi quy), hay đặc tả thay thế?
3. Giai đoạn: đặc tả 2020–2024, app 2014–2025. Pilot 2024 không xung đột, nhưng sản phẩm cuối cần chốt.
4. Ranh giới cấp huyện cho tổng hợp (đặc tả 1.5) — GADM 4.1 cấp 2 hay nguồn khác?
5. Ai gán nhãn anchor, theo quy trình nào (đặc tả 7.2)?
6. Tải 5 PBF OSM + WorldPop 5 năm + viết script Dynamic World trên GEE: cần đồng ý vì là thay đổi ngoài repo.

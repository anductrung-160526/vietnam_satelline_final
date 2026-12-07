# Prompt: đưa chỉ số kinh tế đêm (NEI) vào dữ liệu chính thức

> Viết 07/12/2026. Đây là bản kế hoạch, **chưa thực hiện**. Đọc `CLAUDE.md` và
> `docs/TINH_TRANG.md` trước. Làm theo đúng thứ tự các phần; phần 0 phải xong trước
> khi động vào app.

## Bối cảnh

`research/nei/02_extract_L_NE.py` tính NEI thực nghiệm, ghi vào
`data_processed/experimental_nei/poi_<bộ>/`. Định nghĩa (ghi chú NEI của dự án):

    NTL = L_res + L_road + L_ind + L_NE + ε
    NEI = L_NE / NTL   hoặc   L_NE / diện tích, dân số

Lượt toàn quốc đầu tiên (07/12, `--poi-set strict --model ols`, 63 tỉnh, 2014–2025)
chạy trọn vẹn nhưng còn các vấn đề ở phần 0. Mục tiêu: biến kết quả đó thành một
bảng chính thức `nei_annual`, có trong dictionary, SQLite, API, giao diện và Export,
mà **không phá** hợp đồng hiện có (app chỉ đọc; không tính chỉ số trong API; không
chạy `build_indices`).

---

## Phần 0 — Việc phải xong TRƯỚC khi đưa vào chính thức

Không có những việc này, bảng chính thức sẽ chứa số sai mà không có gì báo lỗi.

### 0.1 Quyết định của người dùng (hỏi bằng AskUserQuestion, không tự chọn)

| # | Câu hỏi | Đề xuất mặc định |
|---|---|---|
| Q1 | Bộ POI chính thức: `strict`, `all` hay `0130`? | `strict` (người dùng đã chọn khi chạy) |
| Q2 | Mô hình chính thức: `ols` hay `rf`? | `ols`; `rf` làm phép kiểm độ nhạy |
| Q3 | Dân số cho `l_ne_per_1k_pop`: WorldPop 2020 hay số cô cung cấp (bảng `economy.population`)? | Số của cô khi có; WorldPop chỉ làm dự phòng, ghi nguồn ở cột riêng |
| Q4 | Có công bố chuỗi NEI theo thời gian không, hay chỉ so sánh giữa các tỉnh trong cùng năm? | Công bố, nhưng gắn cảnh báo "POI tĩnh" ở mọi năm (xem 0.4) |
| Q5 | Có đưa kết quả COVID vào app không? | Không; giữ ở thực nghiệm (chỉ là mô tả, chưa kiểm chứng) |
| Q6 | Che thanh long ở 60/80/82 là **mở rộng định nghĩa** so với ghi chú NEI — đã báo cô chưa? | Phải báo cô trước khi công bố |

### 0.2 Sửa C — chỉ số COVID (chỉ cần nếu Q5 = có)

Hiện `mean_decline_pct` là trung bình % thay đổi của từng ô. Hàng trăm nghìn ô có mốc
nền gần 0 làm trung bình méo: lượt toàn quốc báo nhóm đối chứng "sáng lên 54%" trong
khi trung bình tuyệt đối giảm 3,53 → 2,58 (−27%).
- Báo `ratio_decline_pct = 100 × (Σbase − Σlock) / Σbase` và `median_decline_pct`.
- Chỉ xét ô có mốc nền ≥ 1,5 nW/cm²/sr (ngưỡng "có ánh sáng" của dự án).
- `excess_decline_pp` tính trên tỷ lệ của tổng, không trên trung bình %.
- Test: ô nền 0,01 → 0,2 không được kéo lệch kết quả.

### 0.3 Tìm nguyên nhân tổng độ sáng cả nước nhảy ±25%/năm

`ntl_sum` cả nước: 2019 1,99 tr → 2020 1,48 tr → 2021 1,82 tr → 2022 1,40 tr, trong khi
Hà Nội, TP.HCM, Đà Nẵng tăng mượt. Đã loại: thiếu tháng (đủ 12 tháng/năm), trộn sản
phẩm VIIRS (mã tải luôn lấy VCMSLCFG), mây (10–11,8 tháng/ô, không khớp), nền nhiễu
vùng núi (tỉnh núi chỉ đóng góp < 0,1%).
- Chạy lệnh tìm tỉnh đóng góp nhiều nhất vào từng cú nhảy (đã gửi người dùng 07/12).
- Nghi phạm: thanh long thắp đèn (60, 80, 82), tàu cá sát bờ (ô ven biển, ô đảo).
- Tuỳ kết quả, đề xuất một trong các cách, **hỏi người dùng trước khi làm**:
  (a) mẫu số NEI bỏ các ô đã che (NTL "đất liền không công nghiệp"); (b) bỏ ô
  `edge_cell` ven biển khỏi cả tử và mẫu; (c) giữ nguyên nhưng gắn cờ tỉnh bất ổn.
- Lý do quan trọng: ngưỡng phần dư q95 tính **chung cả nước**, nên nhiễu ở vài tỉnh
  kéo theo L_NE của mọi tỉnh khác (L_NE Hà Nội giảm ~60% 2014→2021 chủ yếu vì ngưỡng
  tăng 0,80 → 1,58).

### 0.4 Ghi rõ giới hạn so sánh theo thời gian

- POI lấy từ OSM hiện tại cho mọi năm; quán mở 2023 vẫn tính là có ở 2014.
- WorldPop 2020 cố định, không có chuỗi dân số theo năm.
- Ngưỡng phần dư tăng theo độ sáng chung (0,80 → 1,84), nên L_NE gần như đứng yên khi
  NTL tăng; NEI giảm theo năm có thể là do cách tính.
→ Mọi dòng NEI mang cờ cảnh báo (phần 2, cột `note`); API trả cảnh báo khi người dùng
xem nhiều năm (phần 6).

---

## Phần 1 — Nơi tính và luồng dữ liệu

Giữ đúng kiến trúc trong `CLAUDE.md`:
- **Tính offline**, không trong API. NEI cần geopandas, rasterio, scikit-learn — không
  đưa các gói này vào `backend/requirements.txt` hay Docker của app.
- Chuyển `research/nei/` thành bước sản xuất có tên rõ: giữ thư mục nhưng thêm lệnh
  `--official`, ghi **một** tệp `data_processed/nei_annual.csv` (cạnh `ntl_annual.csv`),
  kèm `metadata/nei_method.json` (tham số, bộ POI, mô hình, chẩn đoán từng năm, hash
  tệp POI và WorldPop, ngày chạy). Chế độ thực nghiệm giữ nguyên thư mục cũ.
- `--official` từ chối chạy nếu: thiếu năm nào trong 2014–2025, thiếu tỉnh nào trong 63,
  tệp POI không có cột `strict` (tệp cũ), hoặc chạy thử `--provinces`/`--years`.
- Nhánh: mã nghiên cứu ở nhánh hiện tại; phần app (phần 4–7) phải làm trên `night-app`
  (`prepare_demo` báo `WRONG_BRANCH` nếu khác). Hỏi người dùng cách gộp hai nhánh.

---

## Phần 2 — Bảng chính thức `nei_annual`

Khoá chung của dự án: `province_code` + `year` + `month` (`month` = 0). Tên cột tiếng
Anh. Đổi tên so với tệp thực nghiệm để không nhầm với cột đã có:

| Cột chính thức | Từ cột thực nghiệm | Ghi chú |
|---|---|---|
| `province_code`, `year`, `month`, `period`, `frequency`, `source` | giữ | `month`=0, `frequency`=annual, `source`=VIIRS |
| `province_name` | `province` | theo quy ước SQLite/API (CSV dictionary là `name_1`) |
| `area_km2` | giữ | cùng định nghĩa với `ntl_annual` (GADM 4.1, EPSG:6933) |
| `ntl_cell_sum` | `ntl_sum` | **đổi tên**: KHÔNG bằng `sol` (ô 500 m, trung vị theo ô, bỏ pixel cf_cvg<2, bỏ ô biển) |
| `l_res_road` | giữ | ánh sáng nhà ở + đường do mô hình dự đoán |
| `l_ne` | giữ | ánh sáng kinh tế đêm |
| `l_ne_unmasked` | giữ | như `l_ne` khi không che; để đo tác động bước che |
| `nei_pct` | `nei` × 100 | **đổi sang %** theo quy ước `*_pct` của dictionary |
| `nei_unmasked_pct` | `nei_unmasked` × 100 | |
| `l_ne_density` | giữ | l_ne / area_km2 |
| `l_ne_per_1k_pop` | giữ | mẫu số theo Q3 |
| `population`, `population_source` | `population` + cột mới | ghi rõ WorldPop 2020 hay nguồn của cô |
| `n_cells`, `n_poi_cells`, `n_masked_cells`, `n_edge_cells`, `n_extrapolated_cells` | giữ | |
| `cell_months_used` | `mean_months_used` | đổi tên để không trùng nghĩa với `months_used` |
| `poi_set`, `model` | `poi_set` + cột mới | |
| `obs_status` | mới | theo CL_OBS_STATUS như `ntl_annual`: `O` không có ảnh, `L` không ô hợp lệ, `U` tỉnh < 10 ô có POI (`MIN_NIGHT_POIS_PER_PROVINCE`) nên NEI kém tin cậy, `A` bình thường |
| `note` | mới | `POI_TINH` ở mọi dòng (POI và dân số cố định, xem 0.4); thêm `NGOAI_SUY` nếu `n_extrapolated_cells` > 0 |

**Bỏ khỏi bảng chính thức** (chỉ giữ ở thực nghiệm): `l_ne_legacy`, `nei_legacy`,
mọi cột COVID, `nei_change_pct`.

Kiểm khi ghi (test hoá): 63 × 12 = 756 dòng; không trùng khoá; `0 ≤ nei_pct ≤ 100`;
`l_ne ≤ l_ne_unmasked`; `l_ne + l_res_road` không âm.

---

## Phần 3 — Dictionary và các danh mục trường

Các nơi phải sửa **cùng lúc** (test đối chiếu chúng với nhau):

1. `docs/NIGHT_DATA_DICTIONARY.md`: thêm các dòng bảng `Night Economy`, nhóm mới
   `Kinh tế đêm (NEI)`, `note` = `Processed`, tên trường chữ thường, có cột formula,
   unit, frequency = `Năm`, storage = `nei_annual.csv; SQLite nei_annual; API`. Giữ quy
   tắc của `scripts/build_demo_dictionary_doc.py` (dòng Raw đứng trước, không trùng tên).
   Trường tối thiểu: `ntl_cell_sum`, `l_res_road`, `l_ne`, `l_ne_unmasked`, `nei_pct`,
   `nei_unmasked_pct`, `l_ne_density`, `l_ne_per_1k_pop`, `poi_set`, `n_poi_cells`.
2. `backend/core/indicator_catalog.py: CATALOG`: thêm cùng các trường, cùng định nghĩa.
3. `backend/core/public_fields.py: PUBLIC_FIELDS`: thêm trường công khai; trường chẩn
   đoán (`n_*_cells`, `cell_months_used`, `model`) giữ nội bộ.
4. `backend/core/chi_so.py: CODEBOOK`: thêm cột `nei_annual`; chạy lại để sinh bảng mô
   tả trường trong `CLAUDE.md`; thêm dòng `nei_annual` vào bảng "Bảng nào có cột nào".
5. `backend/data/field_contract.py`, `scripts/doi_chieu_tu_dien.py`: thêm `nei_annual`
   vào phần đối chiếu.
6. Sinh lại Word phần C: `python scripts/build_demo_dictionary_doc.py`.

### 3.1 Sửa mô tả các trường cũ (số giữ nguyên, chỉ đổi lời)

Theo khung NEI, `sol` là **tổng ánh sáng đêm từ mọi nguồn**, không còn là "quy mô kinh
tế đêm". Sửa mô tả ở dictionary, `CATALOG`, `CODEBOOK` (→ `CLAUDE.md`) và chú thích
`schema.sql`:

| Trường | Mô tả mới |
|---|---|
| `sol` | Tổng ánh sáng đêm (NTL) sau lọc nền, gồm nhà ở, đường, công nghiệp và kinh tế đêm |
| `sol_density` | Mật độ ánh sáng đêm |
| `sol_change_pct` | Tốc độ thay đổi tổng ánh sáng đêm |
| `light_gdp_elasticity` | Tăng trưởng ánh sáng đêm / tăng trưởng GRDP |

Không đổi tên cột, không đổi công thức. Ghi trong dictionary: "thành phần kinh tế đêm
của sol là `l_ne` ở bảng `nei_annual`; không chia `l_ne` cho `sol`".

---

## Phần 4 — SQLite và bước nạp

- `backend/data/schema.sql`: `CREATE TABLE IF NOT EXISTS nei_annual(...)`, PRIMARY KEY
  (`province_code`, `year`), chú thích từng cột như `ntl_annual`.
- Nạp bằng bước riêng `python -m backend.data.load_nei --csv data_processed/nei_annual.csv`
  hoặc thêm vào `load_demo --indices-dir`: transaction, sao lưu SQLite trước, kiểm 756
  dòng và 63 mã tỉnh khớp bảng `province`, ghi vào `demo_provenance` (hash CSV, hash
  `nei_method.json`).
- **Không** gọi `build_indices`, không xoá/ghi lại bảng khác.

---

## Phần 5 — Công thức trong `backend/core`

API không tính NEI. Chỉ thêm vào `backend/core/chi_so.py` các hàm thuần, không cần
geopandas, nếu màn hình cần:
- xếp hạng tỉnh theo `nei_pct` / `l_ne_density` trong một năm;
- (tuỳ Q3) `l_ne_per_1k_pop` từ `l_ne` và dân số của cô, nếu dân số được thay sau khi
  CSV đã tính.

---

## Phần 6 — API (`backend/api`)

- `store.py`: hàm `nei(code, year_from=2014, year_to=2025)` và `nei_nam(year)` đọc
  `nei_annual`; bảng rỗng thì trả mảng rỗng kèm cảnh báo, không lỗi (như `kinh_te_dem`).
- `/api/indicators`: liệt kê `nei_pct`, `l_ne`, `l_ne_density`, `l_ne_per_1k_pop`.
- `/api/panel`, `/api/panel.csv`: chọn được các chỉ số NEI; năm < 2014 trả trống, có
  cảnh báo "NEI chỉ có giai đoạn VIIRS".
- `/api/choropleth`: tô màu theo `nei_pct` hoặc `l_ne_density`.
- `/api/demo/economy`: thêm cột `l_ne`, `nei_pct`; **không** đổi hồi quy β hiện có
  (vẫn trên `sol`) trừ khi người dùng yêu cầu.
- `/api/export.zip`: thêm `chi_so_kinh_te_dem_nei.csv` cho tỉnh đã chọn, README ghi
  phương pháp và giới hạn (POI tĩnh, mở rộng định nghĩa thanh long, VIIRS-only).
- Cảnh báo (`_panel_warnings`): xem NEI nhiều năm → nhắc 0.4; tỉnh `obs_status` = U →
  nhắc "ít POI, NEI kém tin cậy"; không bao giờ ghép NEI với DMSP.

---

## Phần 7 — Giao diện (`frontend/`)

Giữ yêu cầu của cô: nhẹ, bản đồ đêm làm chủ đạo.
- Thêm "Chỉ số kinh tế đêm (NEI, %)" và "Mật độ ánh sáng kinh tế đêm" vào danh mục chỉ
  số và lựa chọn tô màu bản đồ (dùng `/api/indicators`, không mã cứng).
- Bảng tỉnh hiển thị `nei_pct` kèm biểu tượng cảnh báo khi `obs_status` = U.
- Chú giải ghi: "Ước lượng thấp: chỉ tính ô có quán mở khuya vượt mức sáng kỳ vọng".

---

## Phần 8 — Test

- `tests/test_nei_extract.py`: chế độ `--official` từ chối chạy thử/thiếu năm/tệp POI cũ;
  tên cột và `nei_pct` = 100 × `nei`; cờ `obs_status`, `note`.
- `tests/test_app_api.py`: CODEBOOK ↔ CLAUDE.md ↔ dictionary ↔ CATALOG khớp; bảng
  `nei_annual` rỗng không làm hỏng API; endpoint trả đúng cột; Export có tệp NEI.
- Test nạp: 756 dòng, không trùng khoá, sao lưu được tạo.
- Chạy toàn bộ `python -m pytest -q` (hiện 227 test) trước khi commit.

---

## Phần 9 — Tài liệu

- `CLAUDE.md` "Quyết định đã chốt": thêm mục NEI (định nghĩa, VIIRS 2014–2025, che
  L_ind + thanh long, ngưỡng q95 out-of-fold, loại mọi ô có POI và ô sáng bất thường
  khỏi huấn luyện, bộ POI và mô hình chính thức, giới hạn so sánh theo thời gian).
- `docs/TINH_TRANG.md`: cập nhật trạng thái, lệnh chạy lại, số test.
- `docs/NIGHT_DATA_DICTIONARY.md` + Word phần C (phần 3).

---

## Ngoài phạm vi (không làm trong lượt này)

- Thêm loại POI mới (karaoke, rạp phim, chợ đêm...) — người dùng hoãn.
- NEI theo tháng, NEI cấp xã, NEI giai đoạn DMSP.
- Tái dựng POI/dân số theo từng năm lịch sử.
- Đưa COVID vào app khi chưa xong 0.2.

## Thứ tự chạy cho người dùng (sau khi xong mã)

1. `python research\nei\02_extract_L_NE.py --manifest <...>\manifest_candidates.csv --poi-set strict --model ols --official`
2. Kiểm `data_processed\nei_annual.csv` (756 dòng) và `metadata\nei_method.json`.
3. `python -m backend.data.load_nei --csv data_processed\nei_annual.csv` (trên nhánh `night-app`).
4. `python -m uvicorn backend.api.main:app --reload --port 8000`, mở bản đồ, chọn NEI.

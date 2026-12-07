# Prompt: đưa chỉ số kinh tế đêm (NEI) vào dữ liệu chính thức

> Viết 07/12/2026, cập nhật theo quyết định của người dùng cùng ngày. Đây là bản kế
> hoạch, **đã thực hiện 07/12** (mã + test; chưa chạy trên dữ liệu thật). Chỗ làm khác
> kế hoạch ghi ở mục cuối "Khác kế hoạch". Đọc `CLAUDE.md` và `docs/TINH_TRANG.md` trước (giới hạn
> của NEI ghi ở mục "Giới hạn của NEI" trong `TINH_TRANG.md`).

## Bối cảnh

`research/nei/02_extract_L_NE.py` tính NEI thực nghiệm, ghi vào
`data_processed/experimental_nei/poi_<bộ>/`. Định nghĩa (ghi chú NEI của dự án):

    NTL = L_res + L_road + L_ind + L_NE + ε
    NEI = L_NE / NTL   hoặc   L_NE / diện tích

Lượt toàn quốc 07/12 (`--poi-set strict --model ols`, 63 tỉnh, 2014–2025, 756 dòng)
chạy trọn vẹn, không cảnh báo. Mục tiêu: biến kết quả đó thành bảng chính thức
`nei_annual`, có trong dictionary, SQLite, API, giao diện và Export, mà **không phá**
hợp đồng hiện có (app chỉ đọc; không tính chỉ số trong API; không chạy `build_indices`).

## Quyết định đã chốt (07/12/2026)

| # | Nội dung | Quyết định |
|---|---|---|
| 1 | Bộ POI chính thức | **`strict`** (3.154 điểm). Bộ `all` (42.963) chỉ dùng loại ô khỏi tập huấn luyện |
| 2 | Mô hình chính thức | **`ols`**. Chưa chạy `rf` |
| 3 | Dân số | Tạm theo **WorldPop 2020** (biến của mô hình) |
| 4 | Chuỗi NEI | **Công bố chuỗi NEI theo năm**, **không** gắn cảnh báo trên app |
| 5 | COVID | **Không** đưa vào app. **Không** sửa chỉ số COVID (sửa C) |
| 6 | Che thanh long (60, 80, 82) | Đã báo cô |
| 7 | Tổng độ sáng cả nước nhảy ±25%/năm | **Không** truy nguyên; chỉ ghi giới hạn ở `TINH_TRANG.md` |
| 8 | Trường không tính/không hiển thị trên app | `l_ne_per_1k_pop`, `population`, `population_source`, `n_cells`, `n_poi_cells`, `n_masked_cells`, `n_edge_cells`, `n_extrapolated_cells`, `cell_months_used`, `poi_set`, `model`, `obs_status`, `note`, `l_ne_unmasked`, `nei_unmasked_pct`, `l_ne_density`, `ntl_cell_sum` (tổng ánh sáng theo ô; app chỉ hiển thị `sol`) |

Giới hạn (POI tĩnh, ước lượng thấp, ngưỡng chung cả nước, tổng cả nước nhảy, COVID
méo...) **chỉ ghi ở `docs/TINH_TRANG.md`**, không đưa lên app, API hay Export.

---

## Phần 1 — Nơi tính và luồng dữ liệu

Giữ đúng kiến trúc trong `CLAUDE.md`:
- **Tính offline**, không trong API. NEI cần geopandas, rasterio, scikit-learn — không
  đưa các gói này vào `backend/requirements.txt` hay Docker của app.
- Thêm cờ `--official` cho `research/nei/02_extract_L_NE.py`: ghi **một** tệp
  `data_processed/nei_annual.csv` (cạnh `ntl_annual.csv`) chỉ gồm các cột ở phần 2, kèm
  `metadata/nei_method.json` (tham số, bộ POI, mô hình, chẩn đoán từng năm, hash tệp POI
  và WorldPop, ngày chạy). Thông tin bộ POI, mô hình, số ô... nằm ở tệp metadata này,
  **không** thành cột của bảng.
- `--official` cố định `--poi-set strict --model ols`, và từ chối chạy nếu: thiếu năm
  nào trong 2014–2025, thiếu tỉnh nào trong 63, tệp POI không có cột `strict` (tệp cũ),
  hoặc có `--provinces`/`--years` (chạy thử).
- Chế độ thực nghiệm giữ nguyên thư mục và cột cũ (kể cả COVID, legacy, chẩn đoán).
- Nhánh: mã nghiên cứu ở nhánh hiện tại; phần app (phần 4–7) phải làm trên `night-app`
  (`prepare_demo` báo `WRONG_BRANCH` nếu khác). Hỏi người dùng cách gộp hai nhánh.

---

## Phần 2 — Bảng chính thức `nei_annual`

Khoá chung của dự án: `province_code` + `year` + `month` (`month` = 0). Tên cột tiếng
Anh. **Chỉ các cột sau** (đổi tên so với tệp thực nghiệm để không nhầm với cột đã có):

| Cột chính thức | Từ cột thực nghiệm | Ghi chú |
|---|---|---|
| `province_code`, `year`, `month`, `period`, `frequency`, `source` | giữ | `month`=0, `frequency`=annual, `source`=VIIRS |
| `province_name` | `province` | theo quy ước SQLite/API (CSV dictionary là `name_1`) |
| `area_km2` | giữ | cùng định nghĩa với `ntl_annual` (GADM 4.1, EPSG:6933) |
| `l_res_road` | giữ | ánh sáng nhà ở + đường do mô hình dự đoán |
| `l_ne` | giữ | ánh sáng kinh tế đêm |
| `nei_pct` | `nei` × 100 | **đổi sang %** theo quy ước `*_pct` của dictionary. Mẫu số là tổng ánh sáng theo ô 500 m (`ntl_sum` thực nghiệm), **không phải `sol`**; mẫu số này không có trong bảng, chỉ ghi tổng theo năm ở `nei_method.json` |

**Không có trong bảng chính thức**: mọi trường ở quyết định 8, cùng `l_ne_legacy`,
`nei_legacy`, mọi cột COVID, `nei_change_pct`.

Kiểm khi ghi (test hoá): 63 × 12 = 756 dòng; không trùng khoá; `0 ≤ nei_pct ≤ 100`;
`l_ne ≥ 0`; `l_res_road ≥ 0`; (trong script, trước khi bỏ cột mẫu số: `l_ne ≤ ntl_sum`); không có cột nào ngoài danh sách trên.

---

## Phần 3 — Dictionary và các danh mục trường

Các nơi phải sửa **cùng lúc** (test đối chiếu chúng với nhau):

1. `docs/NIGHT_DATA_DICTIONARY.md`: thêm các dòng bảng `Night Economy`, nhóm mới
   `Kinh tế đêm (NEI)`, `note` = `Processed`, tên trường chữ thường, có cột formula,
   unit, frequency = `Năm`, storage = `nei_annual.csv; SQLite nei_annual; API`. Giữ quy
   tắc của `scripts/build_demo_dictionary_doc.py` (dòng Raw đứng trước, không trùng tên).
   Trường: `l_res_road`, `l_ne`, `nei_pct`. Công thức `nei_pct` ghi rõ mẫu số là tổng
   ánh sáng theo ô 500 m của bước NEI, không phải `sol`. Mô tả chỉ nêu định nghĩa và công thức, không
   kèm phần giới hạn.
2. `backend/core/indicator_catalog.py: CATALOG`: thêm cùng các trường, cùng định nghĩa.
3. `backend/core/public_fields.py: PUBLIC_FIELDS`: thêm 3 trường trên.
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

- `backend/data/schema.sql`: `CREATE TABLE IF NOT EXISTS nei_annual(...)` đúng các cột
  phần 2, PRIMARY KEY (`province_code`, `year`), chú thích từng cột như `ntl_annual`.
- Nạp bằng bước riêng `python -m backend.data.load_nei --csv data_processed/nei_annual.csv`:
  transaction, sao lưu SQLite trước, kiểm 756 dòng và 63 mã tỉnh khớp bảng `province`,
  từ chối CSV có cột ngoài danh sách, ghi vào `demo_provenance` (hash CSV, hash
  `nei_method.json`).
- **Không** gọi `build_indices`, không xoá/ghi lại bảng khác.

---

## Phần 5 — Công thức trong `backend/core`

API không tính NEI. Chỉ thêm vào `backend/core/chi_so.py` hàm thuần (không geopandas)
nếu màn hình cần, ví dụ xếp hạng tỉnh theo `nei_pct` trong một năm.
Không thêm hàm nào cho các trường ở quyết định 8.

---

## Phần 6 — API (`backend/api`)

- `store.py`: hàm `nei(code, year_from=2014, year_to=2025)` và `nei_nam(year)` đọc
  `nei_annual`; bảng rỗng thì trả mảng rỗng, không lỗi (như `kinh_te_dem`).
- `/api/indicators`: liệt kê `nei_pct`, `l_ne` (và các trường còn lại
  của phần 2 nếu màn hình danh mục cần).
- `/api/panel`, `/api/panel.csv`: chọn được các chỉ số NEI, chuỗi 2014–2025; năm < 2014
  không có dòng.
- `/api/choropleth`: tô màu theo `nei_pct`.
- `/api/demo/economy`: thêm cột `l_ne`, `nei_pct`; **không** đổi hồi quy β hiện có
  (vẫn trên `sol`).
- `/api/export.zip`: thêm `chi_so_kinh_te_dem_nei.csv` cho tỉnh đã chọn (chỉ cột phần 2);
  README ghi định nghĩa và nguồn (VIIRS 2014–2025, POI OSM, WorldPop 2020).
- **Không** thêm cảnh báo nào về NEI (quyết định 4). Không trả trường ở quyết định 8.

---

## Phần 7 — Giao diện (`frontend/`)

Giữ yêu cầu của cô: nhẹ, bản đồ đêm làm chủ đạo.
- Thêm "Chỉ số kinh tế đêm (NEI, %)" vào danh mục chỉ số và lựa chọn tô màu bản đồ (dùng `/api/indicators`, không mã cứng).
- Bảng tỉnh và biểu đồ theo năm hiển thị `nei_pct` (và `l_ne` nếu cần số tuyệt đối).
- Không hiển thị cảnh báo hay chú thích giới hạn về NEI.

---

## Phần 8 — Test

- `tests/test_nei_extract.py`: `--official` từ chối chạy thử/thiếu năm/tệp POI cũ;
  `nei_annual.csv` có đúng và chỉ đúng các cột phần 2; `nei_pct` = 100 × l_ne / ntl_sum tính trong script; cột `ntl_sum`/`ntl_cell_sum` không có trong CSV.
- `tests/test_app_api.py`: CODEBOOK ↔ CLAUDE.md ↔ dictionary ↔ CATALOG khớp; bảng
  `nei_annual` rỗng không làm hỏng API; endpoint trả đúng cột và **không** trả trường ở
  quyết định 8; Export có tệp NEI; không có cảnh báo NEI.
- Test nạp: 756 dòng, không trùng khoá, sao lưu được tạo, CSV thừa cột bị từ chối.
- Chạy toàn bộ `python -m pytest -q` (hiện 227 test) trước khi commit.

---

## Phần 9 — Tài liệu

- `CLAUDE.md` "Quyết định đã chốt": thêm mục NEI (định nghĩa, VIIRS 2014–2025, che
  L_ind + thanh long đã báo cô, ngưỡng q95 out-of-fold, loại mọi ô có POI và ô sáng bất
  thường khỏi huấn luyện, bộ `strict`, mô hình `ols`, WorldPop 2020, không COVID, danh
  sách trường không đưa lên app).
- `docs/TINH_TRANG.md`: cập nhật trạng thái, lệnh chạy lại, số test; giữ mục giới hạn.
- `docs/NIGHT_DATA_DICTIONARY.md` + Word phần C (phần 3).

---

## Ngoài phạm vi (không làm trong lượt này)

- Thêm loại POI mới (karaoke, rạp phim, chợ đêm...).
- Chạy `rf`; sửa chỉ số COVID; truy nguyên tổng độ sáng cả nước nhảy.
- NEI theo tháng, cấp xã, giai đoạn DMSP; tái dựng POI/dân số theo năm.
- Dân số của cô thay WorldPop (làm sau khi có số).

## Thứ tự chạy cho người dùng (sau khi xong mã)

1. `python research\nei\02_extract_L_NE.py --manifest <...>\manifest_candidates.csv --official`
2. Kiểm `data_processed\nei_annual.csv` (756 dòng, 11 cột) và `metadata\nei_method.json`.
3. `python -m backend.data.load_nei --csv data_processed\nei_annual.csv` (trên nhánh `night-app`).
4. `python -m uvicorn backend.api.main:app --reload --port 8000`, mở bản đồ, chọn NEI.

## Khác kế hoạch (khi thực hiện 07/12)

- `nei_method.json` ghi vào `data_processed/metadata/` (cạnh CSV, cùng nằm ngoài Git).
- Nguồn gốc lần nạp ghi vào bảng riêng `nei_provenance`, không vào `demo_provenance`:
  `demo_provenance` gắn với snapshot của màn kinh tế, ghi chung dễ làm lệch kiểm tra snapshot.
- `/api/indicators` không liệt kê NEI: hàm này cố ý loại mọi trường bảng Night Economy
  (kể cả `sol`) vì chúng thuộc màn Chỉ số kinh tế đêm. NEI hiện ở màn kinh tế và đọc được
  qua `/api/panel`, `/api/choropleth`, `/api/nei`.
- Frontend chưa có bản đồ tô màu theo chỉ số, nên không thêm lựa chọn tô màu NEI.
- Thêm `/api/nei` (một tỉnh theo năm, hoặc mọi tỉnh một năm có xếp hạng) và
  `backend/core/chi_so.py: xep_hang`.
- Đổi thêm tên hiển thị ba trường tháng (`sol_ma3`, `sol_change_mom_pct`,
  `sol_change_yoy_pct`) cho thống nhất "tổng ánh sáng đêm".

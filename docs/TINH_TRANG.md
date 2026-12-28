# Tình trạng dự án — cập nhật 28/12/2026

Tệp này cố ý NGẮN. Nó để một phiên làm việc mới đọc trong vài giây rồi bắt tay ngay,
không phải đọc lại 21 tài liệu hay một cuộc trò chuyện dài.

**Ai sửa gì cũng cập nhật tệp này.** Lỗi thời là nó phản tác dụng.

## Đang ở đâu

- Nhánh làm việc: **`night-app`** (ứng dụng). Nhánh `inspriring-newton` giữ luồng tải
  ảnh đầy đủ. Kiểm bằng `git branch --show-current` trước khi làm gì.
- Ứng dụng chạy được: `python -m uvicorn backend.api.main:app --reload --port 8000`
- 268 test pass (28/12, gồm 40 test NEI và 5 test kiểm kê Phase 0).
- Dữ liệu thật ở `E:\SatelliteData`, **không** nằm trong repo.

## Vừa xong (28/12): Phase 0 của đặc tả NEI SVNCKH 2027
- Đặc tả: `docs/SVNCKH_2027_NEI_Research_Spec.md` (phân rã nguồn sáng theo chuỗi tháng, NNLS,
  pilot Hà Nội 2024, 2020–2024). Khác hướng với `nei_annual` hiện hành (hồi quy phần dư).
- Báo cáo: `docs/NEI_PHASE0_KIEM_KE_DU_LIEU.md`; manifest mẫu `docs/nei_phase0_manifest.yaml`.
- Script chỉ đọc: `python scripts\kiem_ke_nei_phase0.py --root E:\SatelliteData` → `outputs\nei_phase0\`
  (không commit). **Chưa chạy trên dữ liệu thật**: mục 4 (gap) của báo cáo chờ kết quả này.
- Phát hiện chưa sửa, chờ quyết: (F1) ảnh VIIRS đã lọc bị chặn spike về trung vị năm, phân rã
  theo tháng phải đọc ảnh thô; (F2) ảnh đã lọc mất băng cf_cvg nên `02_extract_L_NE.py` không lọc
  cf_cvg < 2, trong khi `nei_method.json` ghi là có; (F3) có thể lẫn VCMCFG; (F5) OSM chỉ có bản latest.

## Vừa xong (14/12): cửa sổ "Chi tiết chỉ số kinh tế đêm" trên màn Ảnh đêm
- Trước: lọc từ `/api/demo/province`, chỉ có GRDP + tỷ số tăng trưởng (số lưu sẵn, snapshot cũ,
  ví dụ Hòa Bình 2024 ra -1,20) + GRDP ước lượng; thiếu L_res+L_road, L_NE, NEI.
- Nay: `frontend/demo.js: veChiTietKinhTe` gọi `/api/demo/economy` cho tỉnh/năm đang xem
  (`view_frequency=monthly` khi đang xem tháng, lọc đúng tháng), hiện đúng danh sách cột của màn
  Chỉ số kinh tế đêm (ẩn GRDP ước lượng như ở đó), chia 3 nhóm: GRDP · NEI · ánh sáng và quan hệ
  với GRDP. Trường chỉ có ở tần suất kia thì ẩn. Cửa sổ "Chi tiết chỉ số đêm" không đổi.
- Test: `tests/test_chi_tiet_popup.cjs` (mock economy, cấm số lưu sẵn), `tests/test_nei_app.py`.
- Cần đóng lại `VNGISDash_chay_ngay.zip` và gói Drive để cô nhận bản mới.

## Vừa xong (13/12): bỏ Moran khỏi app, bỏ overlap khỏi gói
- Người dùng yêu cầu: gỡ mục "Tự tương quan không gian · Moran's I" khỏi tab Phân tích định lượng
  (xoá `frontend/spatial.js`, khối HTML/CSS và lời gọi trong `demo.js`). API `/api/spatial` và
  `build_spatial` vẫn giữ trong backend, không giao diện nào gọi.
- `ntl_overlap_2013.csv` không vào `data_processed/` của gói (vẫn do `calculate_ntl` ghi, app không đọc).

## Vừa xong (13/12): gói Drive theo kế hoạch bàn giao bản 16/10
Đối chiếu `26.10.16_KẾ_HOẠCH_QUẢN_LÝ_DỮ_LIỆU`. Giữ `dashboard/` (người dùng chọn, dù kế hoạch mới
không liệt kê). `scripts/dung_goi_ntl_drive.py` + `scripts/goi_ban_giao.py` nay dựng thêm:
- chỉ bảng `.csv` (người dùng chốt 13/12: không xuất .xlsx/.dta dù kế hoạch ghi; bản cũ bị xoá khi --apply);
- `metadata/CODEBOOK.csv` (cột đầu: tên biến theo kế hoạch `ma_tinh`, `sol_ntl`… → tên cột thật),
  `metadata/TRICH_DAN_NGUON_ANH.md`;
- `code/xu_ly_anh/`: `task_pipeline`, `province_pipeline`, `pipeline_core` lấy bằng `git archive`
  từ `origin/inspriring-newton` (bỏ `.md`, xoá `drive_root_id`); `code/research/nei/` giữ đường dẫn;
- `data_intermediate/VIIRS_ANNUAL/` nếu có trên ổ E;
- `docs/HUONG_DAN_CAP_NHAT.md`, `docs/BIEN_BAN_KIEM_TRA_DU_LIEU.md` (sinh từ bảng và ảnh thật);
- `logs/nhat_ky_tai_anh.csv` (từ `logs/nhat_ky_cap_nhat.txt` của luồng tải trên E),
  `logs/loi_xu_ly.csv` (từ `_control/*/.local_state/state.json`), `logs/nhat_ky_cap_nhat.csv` đúng mẫu mục 5;
- `dashboard/HUONG_DAN_SU_DUNG.md`; bỏ khỏi gói các tệp cũ (`OBSOLETE`), kể cả `dashboard/README.md`.
Trên Drive, `rclone copy` không xoá tệp cũ: phải xoá tay các tệp trong `OBSOLETE`.
Chưa làm: năm cuối 2025 cố định trong mã (liệt kê ở bước 1 của HUONG_DAN_CAP_NHAT).

## Vừa xong (13/12): dọn tài liệu, hướng dẫn sử dụng
- Hướng dẫn cho người dùng: `docs/HUONG_DAN_SU_DUNG.md` (thay `HUONG_DAN_CHAY_APP.md`). Được
  chép vào gói Drive (`docs/`) và vào gốc `VNGISDash_chay_ngay.zip`; `DOC_TRUOC.txt` của bản
  chạy nhanh nay tiếng Việt có dấu (UTF-8). Sửa giao diện thì sửa hướng dẫn theo.
- Đã xoá ghi chú làm việc: các `docs/PROMPT_*.md`, `KE_HOACH_DEMO`, `CHUAN_BI_DEMO_PHAN_A`,
  `KET_QUA_SAU_SUA_V9`, `GIAO_DIEN_HOI_QUY_VA_MORAN`, `KHOI_PHUC_DATABASE_DEMO` (còn trong lịch
  sử git). Gói Drive không còn kèm `TINH_TRANG.md`.
- Màn Chỉ số đêm: ô tỉnh không còn tick sẵn (trước đó hiện tick nhưng thực ra chưa chọn).

## Vừa xong (13/12): hồi quy ánh sáng–GRDP n = 0
- Trên DB thật, cả 630 tỉnh–năm 2015–2024 bị loại với lý do "Ảnh và kết quả kinh tế không
  cùng snapshot": dòng `night_economy` trong `demo_provenance` mang mã snapshot khác dòng
  `ntl_annual`. Hồi quy và các cột kinh tế vốn tính lại ngay từ `ntl_annual` + GRDP hiện tại,
  nên `demo_view.economic_view` nay chỉ **ẩn** kết quả lưu sẵn lệch snapshot (cờ
  `saved_result_stale` + cảnh báo), không loại dòng khỏi mẫu. Ảnh mất/đổi vẫn loại như cũ.
- DB thật không còn `current_dataset` (bảng chỉ số được nạp lại từ CSV chưa có manifest, nên
  `ntl_annual` không có dòng `demo_provenance`); lượt Moran duy nhất ở bộ `8f7799734c1d`.
  `spatial_view.read_spatial`: khi DB không có snapshot hiện hành thì hiển thị lượt Moran kèm
  ghi chú (`note`) nói rõ bộ nào, vẫn kiểm CSV và ảnh nguồn của lượt. Có snapshot mới hơn thì
  vẫn báo cũ như trước. Muốn đối chiếu trọn vẹn: nạp bộ chỉ số có manifest rồi chạy lại
  `backend.data.build_spatial`. `scripts/kiem_hoi_quy.py` in mã snapshot từng bảng và lượt Moran.

## Vừa xong (13/12): bản chạy nhanh VNGISDash_chay_ngay.zip

`scripts/dong_goi_chay_ngay.py --dich E:\chay_ngay [--apply]`: một tệp zip gồm Python 3.12 nhúng
+ thư viện (bánh xe win_amd64, ~0,2 GB), mã app, vngis.db đã trỏ vào `du_lieu_app/<mã 8 ký tự>/`
(chỉ tệp db đọc, đường dẫn ngắn). Nhận: giải nén vào `D:\NTL\`, nhấp đúp `VNGISDash\CHAY_APP.bat`.
`doi_goc` giờ ưu tiên tệp trong gói và coi tham chiếu ra ngoài gói (khi gói có `du_lieu_app/`) là
phải đổi, nên thử ngay trên máy đóng gói vẫn đúng nghĩa. Test zip (máy khác/chính máy) qua; Python
nhúng + import thư viện CHƯA chạy thử trên Windows (script tự thử khi chạy trên Windows).
Zip ngoài chỉ ~100 tệp; thư viện + dữ liệu (~36.000 tệp, ~2,8 GB) nằm trong `du_lieu.zip`, `chay_app.py` tự giải nén lần đầu (Explorer giải nén 30.000 tệp mất 10–20 phút).
Gói dữ liệu đầy đủ VN_NTL_Panel_2004_2025 vẫn giữ; `dashboard/CHAY_APP.bat` trong đó cần Python sẵn.

## Vừa xong (11/12): gói Drive chạy được ngay trên máy khác

Thử mô phỏng tải gói về máy khác: app vẫn mở, số vẫn hiện, nhưng ảnh tỉnh 410, màn kinh tế
mất cặp hồi quy (β), bảng báo "CSV snapshot nền đã mất/đổi" — vì `vngis.db` ghi đường dẫn
tuyệt đối `E:\SatelliteData\...` và chữ ký mtime đổi khi tải về.
- `backend/data/doi_goc.py`: tìm lại mọi tệp db trỏ tới trong gói (tên + đuôi thư mục +
  kích thước, **SHA-256 nếu chữ ký có**), ghi đường dẫn và mtime mới; sao lưu db trước khi
  ghi; tệp khác nội dung thì để nguyên (app vẫn báo đổi). `--thu` chỉ báo.
- `chay_app.py` (gốc repo, chép vào `dashboard/`): gọi `doi_goc` rồi bật uvicorn. Lệnh chạy gói:
  `cd dashboard && pip install -r backend/requirements.txt && python chay_app.py`.
- `scripts/dung_goi_ntl_drive.py`: chép thêm mọi tệp db trỏ tới mà gói chưa có vào
  `dashboard/du_lieu_app/` (gồm ảnh `cog/`, ảnh tỉnh, CSV snapshot); tệp < 50 MB so cả nội
  dung, nên `vngis.db` sửa tại chỗ (cùng kích thước) vẫn được chép lại; README gói có mục chạy app.
- `tests/test_doi_goc.py` (5 test); 252 test qua. Đã chạy thật `chay_app.py` trên gói mô phỏng.

**Còn phải làm trên Windows:** chạy lại `dung_goi_ntl_drive.py` (xem kế hoạch: số GB của
`du_lieu_app/`), rồi `--apply`; tải gói về một thư mục khác/máy khác để thử `python chay_app.py`.
Bảng `cog_image` đang rỗng nên bản đồ nền vẫn trống cho tới khi chạy `build_cogs`.

## Vừa xong (07/12): đưa NEI vào dữ liệu chính thức — mã xong, CHƯA chạy trên dữ liệu thật

Kế hoạch gốc (đã xoá khỏi docs/, còn trong lịch sử git). Mã nằm ở nhánh `claude/exciting-hypatia-rer7m8`
(tách từ `night-app`, gộp vào `night-app` là fast-forward).
- `research/nei/02_extract_L_NE.py --official`: cố định strict + OLS, đủ 63 tỉnh × 2014–2025,
  từ chối chạy thử và tệp POI cũ; ghi `data_processed/nei_annual.csv` (11 cột) +
  `data_processed/metadata/nei_method.json` (tham số, chẩn đoán, hash đầu vào, tổng theo ô cả nước).
- SQLite: bảng `nei_annual` + `nei_provenance`, `SCHEMA_VERSION` 10 → 11 (thêm bảng, giữ dữ liệu).
  Nạp: `python -m backend.data.load_nei --csv data_processed\nei_annual.csv` (sao lưu trước,
  kiểm 756 dòng, từ chối cột thừa; KHÔNG chạy `build_indices`).
- App: màn **Chỉ số kinh tế đêm** có thêm 3 cột `l_res_road`, `l_ne`, `nei_pct` (theo năm; bảng
  tháng để trống); `/api/nei`, `/api/panel`, `/api/choropleth` đọc được NEI; Export có
  `chi_so_kinh_te_dem_nei.csv`. `/api/indicators` (màn Chỉ số đêm) KHÔNG liệt kê NEI — cùng
  quy tắc với `sol`: trường bảng Night Economy thuộc màn kinh tế. Frontend không có bản đồ tô
  màu theo chỉ số nên chưa có lựa chọn tô màu NEI (API đã sẵn).
- Đổi lời mô tả `sol`, `sol_density`, `sol_change_pct`, `light_gdp_elasticity` (và tên ba
  trường tháng) từ "quy mô kinh tế đêm" sang "tổng ánh sáng đêm" ở dictionary, CATALOG,
  CODEBOOK/CLAUDE.md, giao diện, Word phần C. Số liệu không đổi.

Còn treo — bạn chạy trên máy Windows:
1. `python research\nei\02_extract_L_NE.py --manifest E:\SatelliteData\_demo_preparation\20261207_020858_156411\manifest_candidates.csv --official`
2. Kiểm `data_processed\nei_annual.csv` (756 dòng, 11 cột).
3. `python -m backend.data.load_nei --csv data_processed\nei_annual.csv`
4. Mở app, tab Chỉ số kinh tế đêm, chọn khoảng năm từ 2014.

## Trước đó (06/12): mã thực nghiệm tách ánh sáng kinh tế đêm (NEI)

`research/nei/01_fetch_data_config.py` và `research/nei/02_extract_L_NE.py`, test ở
`tests/test_nei_fetch.py`, `tests/test_nei_extract.py`. Sửa theo bản rà soát 06/12 (lịch sử git).
**Thực nghiệm, không vào bảng chính thức**; ghi ra `data_processed/experimental_nei/`.

Quyết định của người dùng (06/12):
- Phần dư: chỉ nhận ở ô có POI đêm, vượt phân vị 95 của phần dư out-of-fold trên ô nhà ở thuần.
- Che vườn cây (thanh long) như L_ind ở Bình Thuận, Long An, Tiền Giang (mã 60, 80, 82).
  **Đây là mở rộng định nghĩa** so với ghi chú NEI — **đã báo cô** (07/12).
- Chỉ VIIRS 2014–2025; bỏ hiệu chỉnh tuyến tính tự viết, không dùng DMSP.
- COVID: **một khung giãn cách chung cho cả nước** (07–09/2021), mốc nền cùng tháng 2019.
- Điểm dịch vụ (07/12): OSM Việt Nam chỉ ~11% điểm có giờ mở cửa; lọc "chắc chắn mở đêm"
  còn 3.154 điểm, 29/63 tỉnh dưới 10 điểm. **Chọn cách A**: mặc định dùng cả ~43.000 điểm
  (`--poi-set all`), hai mức `strict` và `0130` để kiểm độ nhạy. Kết quả mỗi mức vào
  `data_processed/experimental_nei/poi_<mức>/`.
- Người dùng chạy thử `--poi-set strict` trên tệp POI cũ (chỉ có điểm strict). Lượt thử
  HN + HCM năm 2021 (OLS): nei 0,31% / 1,82%, oof_r2 0,596, ngưỡng 11,28, 87 ô có L_NE.
- **Sửa A và B (07/12), chưa thêm loại POI mới** (karaoke, rạp... để sau):
  - A — ô huấn luyện "nhà ở thuần" loại mọi ô có **bất kỳ** POI đêm nào (bộ `all`, cả khi
    L_NE dùng `strict`); sau đó bỏ các ô huấn luyện có phần dư out-of-fold > Q3 + 3·IQR
    (sáng bất thường, nghi là cửa hàng chưa vẽ trên OSM) rồi khớp lại mô hình.
    Chẩn đoán mới: `trimmed_cells`, `train_cells_after_trim`.
  - B — cờ `extrapolated` chỉ bật khi đặc trưng **vượt trên** max tập huấn luyện
    (ô thưa dân như Cần Giờ không còn bị gắn cờ). Thêm `extrapolated_poi_cells`.
  - Sửa A cần tệp POI mới có cột `strict`: xoá `osm_*_pois_vn.gpkg` rồi chạy lại bước 1;
    tệp cũ vẫn chạy nhưng in [WARN] và chỉ loại ô có POI strict.
  - Chạy thử lại sau sửa (HN + HCM 2021, OLS, strict, tệp POI mới): nei 0,51% / 1,86%;
    huấn luyện 16.799 ô, bỏ 596 ô sáng bất thường còn 16.203; oof_r2 0,618; RMSE 5,80→3,12;
    ngưỡng 11,28→6,47; 110 ô có L_NE; ô ngoại suy 1.630→24. COVID: nhóm POI giảm 4,6%,
    nhóm đối chứng **sáng lên** 30,1% (ở nhà), chênh 34,7 điểm %; tương quan với L_NE
    vẫn yếu (r 0,17; riêng phần 0,04). Bước tiếp: chạy toàn quốc.
    (Sau đó phát hiện chỉ số COVID bị méo do lấy trung bình % từng ô — xem giới hạn bên dưới.)

- Chạy toàn quốc (07/12, `--poi-set strict --model ols`, 63 tỉnh × 2014–2025 = 756 dòng):
  không cảnh báo; R² 0,65–0,68 mọi năm; 34–38 ô ngoại suy; năm 2021 có 6 tỉnh NEI = 0;
  NEI 2021 cao nhất Đà Nẵng 6,2%, Khánh Hòa 4,7%, Lâm Đồng 3,8%; Hà Nội 0,9%, TP.HCM 2,1%.

**Quyết định đưa NEI vào chính thức (07/12)** — kế hoạch gốc trong lịch sử git,
chưa thực hiện: bộ POI `strict`; mô hình `ols` (chưa chạy `rf`); dân số tạm theo WorldPop
2020; công bố chuỗi NEI theo năm, không gắn cảnh báo trên app; không đưa kết quả COVID;
không sửa chỉ số COVID; không truy nguyên tổng độ sáng cả nước nhảy.

### Giới hạn của NEI (ghi ở đây, KHÔNG hiển thị trên app — quyết định 07/12)
- **POI tĩnh**: một bản OSM (tải 07/12/2026) dùng cho mọi năm 2014–2025; quán mở sau
  vẫn được tính là có ở năm trước. OSM Việt Nam chỉ ~11% điểm có giờ mở cửa, nên bộ
  `strict` thiên về bar/pub/nightclub; 29/63 tỉnh có dưới 10 điểm strict.
- **Ước lượng thấp**: L_NE chỉ nhận ở ô có điểm strict và sáng vượt ngưỡng q95; ô có quán
  nhưng vượt ít thì tính 0.
- **Dân số tĩnh**: WorldPop 2020 cho mọi năm (chỉ dùng làm biến của mô hình).
- **Ngưỡng phần dư chung cả nước** tăng 0,80 → 1,84 (2014 → 2025) theo độ sáng chung;
  L_NE gần như đứng yên (11–13 nghìn) trong khi NTL tăng, nên NEI giảm theo năm (cả nước
  1,04% → 0,61% năm 2021) có thể một phần do cách tính, không hẳn do kinh tế đêm.
- **Tổng độ sáng cả nước nhảy ±25%/năm** (2019 1,99 tr → 2020 1,48 tr → 2021 1,82 tr →
  2022 1,40 tr) trong khi Hà Nội, TP.HCM, Đà Nẵng tăng mượt. Đã loại: thiếu tháng, trộn
  sản phẩm VIIRS, mây, nền nhiễu vùng núi. Nguyên nhân chưa rõ (nghi thanh long, tàu cá
  ven bờ); quyết định không truy thêm. Vì ngưỡng tính chung, nhiễu này ảnh hưởng mọi tỉnh.
- **`ntl_sum` của NEI khác `sol`** của app; app chỉ hiển thị `sol`, `ntl_sum` chỉ làm mẫu số của `nei_pct` (ô 500 m, trung vị theo ô, bỏ pixel cf_cvg<2,
  bỏ ô biển); không chia `l_ne` cho `sol`.
- **Tỷ lệ NEI không ổn định ở tỉnh tối**: vài ô sáng đã đẩy tỷ lệ lên (Cao Bằng, Quảng Bình
  lọt top 10 năm 2021); `l_ne_density` cho xếp hạng ổn hơn nhưng không đưa lên app (quyết định 07/12), chỉ có ở tệp thực nghiệm.
- **COVID không dùng được**: `mean_decline_pct` là trung bình % từng ô, bị ô mốc nền gần 0
  làm méo (toàn quốc báo đối chứng "sáng lên 54%" trong khi trung bình giảm 3,53 → 2,58).
  Tính theo tổng: ô có quán giảm 9%, ô nhà ở giảm 27%. Tương quan với L_NE ≈ 0.
- **Che thanh long** (60, 80, 82) là mở rộng định nghĩa NEI, đã báo cô.

Đưa vào app: xem mục "Vừa xong (07/12)" ở đầu tệp. Mã đọc thẳng **ảnh VIIRS cắt theo tỉnh** qua
`manifest_candidates.csv` của `prepare_demo` (pixel giáp ranh chỉ lấy từ ảnh của tỉnh sở hữu ô).
Quét `prepare_demo` phải gồm **2019** (mốc nền COVID) và 2014–2025. Thiếu WorldPop (một ảnh mật độ
người/km² vào `data/worldpop/`) và OSM PBF. Chạy: `python research/nei/01_fetch_data_config.py`, rồi
`python research/nei/02_extract_L_NE.py --manifest E:\SatelliteData\_demo_preparation\<MỚI>\manifest_candidates.csv`;
xem `nei_mask_comparison.csv` trước khi tin số.
## Bổ sung (06/12)

- [Danh mục trường dữ liệu khi tính NEI](THAY_DOI_TRUONG_DU_LIEU_NEI.md): phân biệt
  đầu ra thử nghiệm, trường cần tính nếu tích hợp và trường app giữ nguyên.
  Lượt PBF Bắc Ninh đã xong: giữ 12/805 POI ứng viên (9 có giờ mở cửa), xuất
  2.971 đối tượng nền; đây chưa phải lượt chạy NEI trên dữ liệu thật.

- File 01 đã chuyển sang đọc PBF offline bằng `osmium` (đã cài trong `.venv`),
  không dùng OSMnx/Overpass/Nominatim hoặc sleep. Giữ bộ lọc giờ nghiêm ngặt;
  đọc node/way/multipolygon relation và giữ loại+ID OSM. Gán mã/tên tỉnh từ
  GADM 63 tỉnh cũ; Night POI theo điểm đại diện, nền được cắt theo biên tỉnh.
  Có CLI `--pbf`, `--provinces 27` (Bắc Ninh cũ), `--output-dir`; từ chối ghi đè.
  Dùng chỉ mục vị trí trong RAM `flex_mem` vì chỉ mục file bị khóa trên Windows.
  4 test file 01 đạt với PBF tổng hợp, kể cả multipolygon, cắt biên, chặn kết nối
  mạng và chống ghi đè; 6 test file 02 vẫn đạt. Chưa chạy toàn bộ test app.

- Đối chiếu `01_fetch_data_config.py` với yêu cầu OSM: cấu hình hai lưới,
  giai đoạn, 63 tỉnh và nhóm tag đã khớp. Siết bộ lọc giờ: đóng đúng 22:00
  không tính; nhận giờ đóng muộn/qua đêm và `24/7`; không nhận giờ sai,
  giờ chỉ nằm trong chú thích hoặc quy tắc đóng cửa. Chỉ hỗ trợ khoảng giờ
  tường minh, selector thứ/ngày lễ và nhiều ca; cú pháp phức tạp/ghi đè bị
  loại bảo thủ, không phải parser đầy đủ chuẩn OSM.
- 4 test offline đạt bằng `.venv/Scripts/python.exe -m unittest discover -s tests -p test_fetch_data_config.py -v`,
  có kiểm tra ghi/đọc GPKG tạm và tiếp tục khi một lượt tải lỗi. Chưa tải OSM
  thật, chưa xác minh truy vấn tên tỉnh hiện nay trả đúng ranh giới 63 tỉnh cũ.
  Chưa chạy lại toàn bộ test app. Hướng POI chưa tích hợp vào API.

- Chuyển và sửa script nghiên cứu độc lập thành `tests/pycache/02_extract_L_NE.py`
  (không phải `__pycache__`). Đọc config từ gốc repo, không phụ thuộc thư mục chạy.
  Theo lựa chọn người dùng, hiệu chuẩn tuyến tính lưới trên các năm chồng lấn
  2012/2013 có sẵn là THỬ NGHIỆM RIÊNG, không thay hiệu chỉnh chính thức của app;
  thiếu chồng lấn thì dừng, không dùng hệ số đồng nhất. Không tải thêm ảnh.
  NTL năm dùng ảnh năm hoặc trung bình tháng quan sát, không chọn tháng đầu;
  COVID bắt buộc ảnh tháng ở cả hai kỳ, không thay bằng ảnh năm. Dùng ranh giới
  tỉnh gán tâm ô; ô biên vẫn là xấp xỉ toàn ô. Cần đúng một WorldPop mật độ
  người/km² tham chiếu, không đưa sản phẩm số người/pixel vào trực tiếp.
  POI/WorldPop tham chiếu cố định không tái dựng lịch sử; chênh lệch COVID chỉ
  mô tả, chưa chứng minh nhân quả; mốc 2010 vẫn không so sánh được.
- `test_extract_l_ne.py`: 6 test tổng hợp đạt, kiểm raster/NoData, gộp lưới,
  hiệu chuẩn, biến dân số/phần dư, COVID và CSV/PNG; đã xem hai PNG mẫu.
  Chạy: `.venv/Scripts/python.exe -m unittest discover -s tests -p test_extract_l_ne.py -v`.
  Chưa chạy dữ liệu thật/toàn quốc hoặc toàn bộ test app. Đã cài rasterstats,
  matplotlib, scipy, scikit-learn vào `.venv`. File 01 bị mất giữa phiên đã được
  khôi phục theo yêu cầu người dùng, 4 test cấu hình/bộ lọc vẫn đạt.

## Vừa xong (30/11)

**Phân lớp sáng chuyển sang Jenks Natural Breaks** theo Li, Chen & Ma (2024):
`backend/core/jenks.py` (mới), `build_light_classes.py` (có `--source VIIRS|DMSP`),
`spatial_analysis.py` (pixel sáng lấy từ ngưỡng sáng, không từ mã lớp). Phân vị đã
bị xoá khỏi mã phân lớp. Tên lớp mới: Không sáng / Sáng yếu / Sáng trung bình /
Sáng mạnh / Sáng cực mạnh. Silhouette đã bị xoá khỏi `do_so_lop_sang.py`.

Ba lỗi phát hiện khi chạy thật trong ngày, đã sửa:

| Lỗi | Hậu quả | Commit |
|---|---|---|
| `demo_asset_check` còn chữ ký ảnh phân lớp CŨ | API báo "Ảnh nguồn/bản xuất đã đổi hoặc mất", **lớp bản đồ không hiện** dù ảnh mới hợp lệ | `3bbf1b5` |
| Ảnh DMSP có hai bản y hệt (raw_data và data_intermediate), không bản nào mang thẻ phân biệt như VIIRS | cả 1.260 ảnh nhận `DUPLICATE_CANDIDATE`, **toàn bộ 2004–2013 biến mất khỏi app** | `3c9d4bd` |
| Mốc tuyến tính dồn hết diện tích vào một lớp | thêm `--scale log` làm phương án dự phòng, **mặc định vẫn tuyến tính như bài báo** | `878e177` |

## Lượt phân lớp đã chạy (30/11)

**VIIRS, mốc Jenks trên trung bình 2020–2024** — chỉ 5/12 năm, vì lúc đó `demo_asset`
chưa có ảnh năm 2014–2019 và 2025.
Thư mục: `E:\SatelliteData\cog\light_classes\20261130_101431_831365`

```
mốc: 0,5 · 13,620438194274904 · 64,6837652206421 · 149,0800973892212  nW/cm²/sr
4.095 ảnh · 492.773 pixel vào Jenks · GVF 0,8987
57 ảnh tháng rỗng (đã biết) · coverage_above_100 = 0 · sai lệch diện tích 3,6e-12 km²
```

Kiểm chứng kỹ thuật **sạch tuyệt đối**. Nhưng đo bằng `scripts\ty_le_lop_sang.py`
thì bộ mốc này **không chia được dữ liệu**:

| Trong phần SÁNG | % |
|---|---|
| Sáng yếu | **95,92** |
| Sáng trung bình | 3,47 |
| Sáng mạnh | 0,40 |
| Sáng cực mạnh | 0,21 |

**32/63 tỉnh không có một pixel nào ở lớp 3 hoặc 4.** Hà Nội tháng 01/2020 có
**0,00%** ở lớp cao nhất. Trong khi năm tỉnh dẫn đầu lớp "Sáng cực mạnh" là
Bình Thuận 809,53 km², Long An 206,36, Tiền Giang 163,11, Bà Rịa–Vũng Tàu 6,84,
Lâm Đồng 5,83 — **không có Hà Nội và TP.HCM**.

Nguyên nhân kỹ thuật: Jenks tối thiểu BÌNH PHƯƠNG sai lệch, nên trên thang TUYẾN
TÍNH vài pixel cực sáng kéo hết mốc về phía sáng. Bài báo chạy tuyến tính được vì
PANDA là DN bị chặn 0–63; bức xạ VIIRS không chặn trên.

**Nghi vấn chưa kiểm:** ba tỉnh dẫn đầu đều ven biển có đội tàu cá lớn, và VIIRS thu
được đèn tàu cá trên mặt nước. Nếu đúng thì cái đuôi cực sáng **không phải hoạt động
kinh tế trên đất liền**, và việc đó ảnh hưởng cả `sol`, `sol_density` của các tỉnh ven
biển, không chỉ phân lớp. Người dùng nói các tỉnh không có vấn đề; **chưa ai mở ảnh
Bình Thuận ra xem pixel cực sáng nằm trên đất hay trên biển**. Việc này còn treo.

DMSP: **chưa chạy lần nào.**

## Kiểm kê ảnh (30/11)

`prepare_demo` quét 2004–2025, thư mục `_demo_preparation\20261130_104819_973735`:
**22.183 ảnh đêm**, 10.647 ứng viên manifest, **819/1.386 tỉnh-năm có ảnh năm**.

819 = 63 × 13 = **ảnh năm VIIRS 2013–2025**. DMSP 2004–2012 bằng **0 tuyệt đối** vì
lỗi `DUPLICATE_CANDIDATE` nói trên. Sau khi sửa (`3c9d4bd`) **phải quét lại**, vì
`prepare_demo` quyết định ứng viên ngay lúc kiểm kê.

Nghĩa là ảnh năm VIIRS **có đủ 2014–2025**, tức chạy được đúng "trung bình toàn giai
đoạn" của bài báo; bộ mốc hiện tại chỉ dựng trên 2020–2024 vì chưa nạp.

## Việc đang làm

**Nạp đủ dữ liệu mọi năm rồi chạy lại cả hai nguồn.** Thứ tự ở mục dưới.

Xuất ảnh đêm lên Google Drive cho cô (yêu cầu 29/11) đang tạm gác:
`docs/XUAT_ANH_DEM_RA_DRIVE.md`.

## Phải chạy lại trên máy có dữ liệu

Theo thứ tự này, vì bước sau phụ thuộc bước trước. Tắt uvicorn trước mỗi lệnh ghi
cơ sở dữ liệu. `<MỚI>` là thư mục `_demo_preparation` của lần quét mới nhất.

```
python -m backend.data.prepare_demo --root E:\SatelliteData --years 2004 2005 ... 2025
python -m backend.data.load_demo --root E:\SatelliteData --prepared E:\SatelliteData\_demo_preparation\<MỚI>
python -m backend.data.build_light_classes --root E:\SatelliteData --source VIIRS --fractional-area --areas ...\<MỚI>\province_areas.csv
python -m backend.data.build_light_classes --root E:\SatelliteData --source DMSP  --fractional-area --areas ...\<MỚI>\province_areas.csv
python -m backend.data.build_cogs --root E:\SatelliteData --kinds VIIRS DMSP
python -m backend.data.build_monthly_cogs --root E:\SatelliteData
```

Lý do từng bước:
- `prepare_demo`: quét lại sau khi sửa `3c9d4bd`, nếu không DMSP vẫn trống. Quét
  toàn ổ bất kể chọn bao nhiêu năm, nên quét 22 năm tốn đúng bằng quét 5 năm.
  **Không ghi vào `vngis.db`**, chạy được khi app đang bật.
- `load_demo`: xong bước này app đã có ảnh mọi năm. Không đọc `blockers`.
- `build_light_classes`: chạy **hai lần**, mỗi lần một `--source`. Ảnh phân lớp cũ và
  mọi `method.json` kiểu `[0,5 · 1,5 · P50 · P90]` bị từ chối, không resume được.
- Hai lệnh COG: bảng `cog_image` và `source_image` **đang rỗng**, nghĩa là bản đồ đêm
  không có ảnh nền ở bất kỳ mốc nào. Đây là thứ dễ mất điểm nhất khi trình bày.

**KHÔNG chạy `build_indices`.** Cơ sở dữ liệu đang là snapshot F/P1 đã published nên
nó dừng với lỗi, và đó là chốt chặn đúng: chạy được thì nó nạp đè mất snapshot. Nếu
thiếu cột `grdp_*` thì đi đường `load_demo`/`verify_demo`/`recover_demo`.

## Chờ quyết định — chưa làm vì đụng thứ đã chốt với cô

1. **Bốn mâu thuẫn trong danh sách xoá trường** (`docs/LOC_TRUONG_PROCESSED.md`):
   - `sol_cal` nằm trong nhóm bị xoá, nhưng CLAUDE.md chốt CÓ hiệu chỉnh DMSP→VIIRS
   - nhóm Mẫu hồi quy (`alpha`, `beta`, `r2`, `n`, `theo_tinh`) — xoá là mất hệ số β,
     thứ cô dặn đích danh
   - `obs_status` — xoá là mất toàn bộ cờ chất lượng IMF
   - `tnl` bị xoá nhưng `tnl_ma3`, `tnl_mom_growth_pct` được giữ, mà hai cái sau tính
     từ `tnl`
2. ~~**Ngưỡng phân lớp**: giữ P50/P90 hay chuyển Jenks.~~ **ĐÃ QUYẾT 30/11: chuyển
   Jenks** theo Li, Chen & Ma (2024), hai bộ mốc riêng VIIRS/DMSP. Phân vị đã bị xoá
   khỏi mã. Xem `docs/PHAN_LOP_SANG_PHAN_D.md` mục 2.
3. **Thang đo của Jenks: tuyến tính hay log.** Tuyến tính là đúng bài báo nhưng dồn
   95,92% diện tích sáng vào một lớp (số đo ở trên). `--scale log` đã có sẵn, vẫn là
   Jenks, vẫn một bộ mốc cố định, chỉ khác thang — nhưng **đi lệch khỏi bài báo** nên
   phải khai báo rõ với cô. Lựa chọn thứ ba: giữ tuyến tính cho số liệu, làm thang màu
   riêng cho bản đồ. **Chưa quyết.**
4. **Ảnh ngày trong CLAUDE.md**: phạm vi đã thu về chỉ còn kinh tế đêm từ 16/11,
   nhưng các mục Landsat/Sentinel-2/lớp phủ trong CLAUDE.md chưa sửa theo.

## Công cụ đo (chỉ đọc, không ghi gì)

| Lệnh | Trả lời câu gì |
|---|---|
| `python scripts\do_so_lop_sang.py` | dữ liệu đỡ được mấy lớp sáng (chạy 30/11: GVF giảm đều, KHÔNG có số lớp tự nhiên → 4 lớp là quy ước) |
| `python scripts\so_sanh_nguong_phan_lop.py` | k-means so với Jenks trên log, chỉ để đối chứng; không đặt mốc cho dự án |
| `python scripts\ty_le_lop_sang.py --luot <thư mục lượt> --tinh 01 79 60` | bộ mốc có chia được diện tích, hay dồn hết vào một lớp (đã chạy 30/11) |
| `python scripts\kiem_anh_nam.py --chuan-bi <thư mục>` | năm nào có ảnh NĂM, năm nào chỉ có ảnh tháng |
| `python scripts\kiem_dmsp.py --chuan-bi <thư mục> --trung 4` | vì sao ảnh một nguồn bị loại khỏi manifest |
| `python scripts\cot_rong.py` | cột nào toàn NULL, bảng nào rỗng |
| `python scripts\doi_chieu_tu_dien.py` | bốn tầng có khớp từ điển không |

## Cảnh báo còn hiệu lực

- **Mạch dữ liệu giả lập đã bị gỡ hết** (23/11). Nếu cơ sở dữ liệu còn dòng
  `GIA_LAP` thì **không còn cảnh báo đỏ nào** báo đó là số bịa.
- **Thư mục dự án nằm trong OneDrive.** `vngis.db` bị đồng bộ trong lúc ghi, dễ lỗi
  khoá tệp. Gặp `database is locked` thì tạm dừng OneDrive.
- **Mốc 2010 (DMSP F16→F18) chưa hiệu chỉnh và không thể hiệu chỉnh** bằng bộ dữ
  liệu này. Mọi so sánh bắc qua 2010 không hợp lệ, kể cả trên cột `_cal`.

## Tra ở đâu

| Cần gì | Đọc tệp nào |
|---|---|
| Quy tắc bắt buộc, quyết định đã chốt | `CLAUDE.md` |
| Định nghĩa từng trường dữ liệu | `docs/NIGHT_DATA_DICTIONARY.md` |
| Ý nghĩa chỉ số kinh tế đêm, công thức | `docs/CHI_SO_KINH_TE_DEM.md` |
| Đặc tả ba màn hình | `docs/DAC_TA_MAN_HINH.md` |
| Trường nào thừa, nên bỏ gì | `docs/LOC_TRUONG_PROCESSED.md` |
| Xuất ảnh lên Drive | `docs/XUAT_ANH_DEM_RA_DRIVE.md` |


## NEI theo tháng (07/12/2026)
- Thêm bảng `nei_monthly` (schema 12): mỗi tháng một mô hình OLS trên ảnh tháng; nhiễu hơn
  bản năm, tỉnh-tháng thiếu ảnh không có dòng. Màn kinh tế đêm theo tháng, `/api/nei?tan_suat=thang`
  và Export (`chi_so_kinh_te_dem_nei_thang.csv`) đọc bảng này.
- **Cần chạy trên Windows:**
  `python research\nei\02_extract_L_NE.py --manifest <manifest_candidates.csv> --official-monthly`
  rồi `python -m backend.data.load_nei --csv data_processed\nei_monthly.csv`.
- 243 test qua.

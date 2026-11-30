# Prompt: phân lớp sáng bằng Jenks Natural Breaks theo Li, Chen & Ma (2024)

> Dán toàn bộ phần dưới dòng kẻ vào một phiên Claude Code mới trên nhánh `night-app`.
> Nguồn phương pháp: Li, T., Chen, H., Ma, C. (2024). *China's urbanisation evolution and
> metropolitan area expansion, based on the Prolonged Artificial Nighttime-light Dataset
> (PANDA, 1984–2020).* International Journal of Digital Earth, 17(1), 2347448,
> doi:10.1080/17538947.2024.2347448 — mục 3 (Methods), mục 3.1 và Hình 2.

---

## Vai trò và bối cảnh

Bạn đang làm trong repo `vietnam_satelline_final`, nhánh `night-app` (kiểm bằng
`git branch --show-current`; không đổi nhánh, không tạo PR). Đọc `CLAUDE.md` và
`docs/TINH_TRANG.md` trước; mọi quy tắc trong đó vẫn có hiệu lực. Trả lời bằng tiếng Việt.

Nhiệm vụ: thay cách đặt mốc của bộ phân lớp ánh sáng đêm (hiện là `[0,5 · 1,5 · P50 · P90]`)
bằng **Jenks Natural Breaks theo đúng cách bài báo trên đã làm**, áp riêng cho VIIRS và
riêng cho DMSP. Đồng thời **xoá mọi dấu vết của Silhouette và của phân vị** khỏi mã phân lớp.

## Phương pháp của bài báo (chép nguyên tắc, không tự sáng tạo thêm)

1. Phân loại độ sáng bằng **Jenks Natural Breaks**: cực đại hoá phương sai giữa các lớp và
   cực tiểu hoá phương sai trong lớp (Jenks 1967). Không dùng k-means, không học máy.
2. Jenks chạy trên **ảnh giá trị trung bình của toàn bộ giai đoạn** (bài: DN trung bình
   1984–2020 của PANDA), không chạy riêng từng năm.
3. Bốn loại sáng: Low, Medium, High, Extremely-high. Cộng thêm trạng thái **"Without NTL"
   (ký hiệu N)** cho pixel không có ánh sáng; N **không** do Jenks tạo ra.
4. **Một chuẩn thống nhất cho mọi năm**: mốc tính một lần rồi áp cho tất cả năm, để cùng một
   giá trị bức xạ luôn thuộc cùng một lớp ở mọi năm và mọi tỉnh.
5. Khoảng lớp đóng bên trái, mở bên phải: bài ghi low (0, 4), medium [4, 16), high [16, 37),
   extremely-high [37, 63]. Bằng mốc thì thuộc lớp cao hơn.
6. Bài kiểm chứng lớp sáng bằng đối chiếu với mật độ dân số, mật độ GDP và lớp phủ
   (Hình 3, Bắc Kinh). Dự án thay bằng GRDP/diện tích của bảng kinh tế sẵn có (bước 8).

Bài **không** chọn số lớp bằng chỉ số thống kê nào; bốn lớp là quy ước có đối chiếu ngoài.
Không thêm chỉ số chọn k vào mã.

## Quyết định đã chốt cho kế hoạch này (đừng hỏi lại)

- **Hai bộ mốc riêng**, không gộp: VIIRS (nW/cm²/sr, 2014–2025) và DMSP (DN, 2004–2013).
  Không có thang pixel chung (hiệu chỉnh hiện có chỉ ở cấp tỉnh trên tổng `sol`). Không hiệu
  chỉnh pixel, không dùng PANDA hay bộ hài hoà bên ngoài.
- **Giữ 5 mã lớp 0–4** để không đổi schema: 0 = Không sáng (N), 1 = Sáng yếu, 2 = Sáng
  trung bình, 3 = Sáng mạnh, 4 = Sáng cực mạnh. Jenks với **k = 4** cho các mã 1–4.
- **Lớp 0 (N):** VIIRS: giá trị dưới ngưỡng nền **0,5** (theo `CLAUDE.md`). DMSP: DN = 0 (ngưỡng
  nền DMSP là 0 vì `stable_lights` đã loại nền). Jenks chỉ chạy trên pixel hợp lệ **không
  thuộc lớp 0**. Không đổi ngưỡng nền 0,5, ngưỡng `lit_threshold` (1,5 / DN 5) và các cột
  `lit_*`; những thứ đó nằm ngoài việc này.
- Jenks chạy trên **giá trị tuyến tính**, đúng như bài (bài không nói dùng log). Tên lớp tiếng
  Việt thống nhất: Không sáng / Sáng yếu / Sáng trung bình / Sáng mạnh / Sáng cực mạnh.

## Các bước thực hiện

### Bước 0 — Khảo sát, chưa sửa gì
1. Chạy:
   ```bash
   grep -rIniE "q50|q90|p50|p90|percentile|quantile|phân vị|silhouette" --exclude-dir=.git --exclude-dir=vendor --exclude-dir=.pytest_cache .
   ```
   Danh sách tệp dự kiến: `backend/data/build_light_classes.py`, `backend/core/indicator_catalog.py`,
   `frontend/demo.js`, `scripts/so_sanh_nguong_phan_lop.py`, `scripts/do_so_lop_sang.py`,
   `tests/test_do_so_lop_sang.py` và các tài liệu trong `docs/`. Mỗi lượt khớp phải được xử lý
   hoặc giải thích vì sao giữ (ví dụ chữ "quantile" trong thư viện bên thứ ba `vendor/` thì bỏ qua).
2. Đọc `choose_thresholds` và phần còn lại của `build_light_classes.py`, `scripts/so_sanh_nguong_phan_lop.py`
   (hàm `anh_nam_tham_chieu`, `doc_pixel_sang`), `scripts/do_so_lop_sang.py` (`jenks_moi_k`).
3. Xác định: (a) bảng `demo_asset` có những năm VIIRS nào trong 2014–2025; (b) ảnh DMSP
   2004–2013 nằm ở đâu và `build_light_classes` hiện có xử lý được không (tài liệu phần D nói
   hiện chỉ VIIRS và không áp bộ ngưỡng VIIRS cho DN DMSP). Nếu ảnh DMSP không có trong
   `demo_asset`, tra `docs/` và bố cục `E:\SatelliteData`; **không tự bịa đường dẫn**, báo cáo
   rõ rồi hỏi người dùng.
4. Báo cáo ngắn kết quả khảo sát và kế hoạch sửa **trước khi** viết mã. Không chờ trả lời
   nếu mọi thứ rõ ràng.

### Bước 1 — Mô-đun Jenks
Tạo một mô-đun dùng chung (đặt tên theo quy ước của repo, ví dụ `backend/core/jenks.py`) có:
- Hàm Fisher–Jenks **tối ưu toàn cục** bằng quy hoạch động, trả mốc cho k lớp, trên histogram
  có trọng số (tâm bin, số pixel). Tận dụng và dọn lại `jenks_moi_k` của `do_so_lop_sang.py`
  thay vì viết bản thứ hai; sau khi chuyển, script không được giữ bản sao.
- DMSP: giá trị DN nguyên nên histogram theo **từng giá trị DN nguyên**, không gộp bin, nên
  kết quả là chính xác tuyệt đối.
- VIIRS: bin **tuyến tính** mịn (mặc định 2048 bin trải từ ngưỡng nền tới giá trị lớn nhất).
  Ghi số bin và độ rộng bin vào metadata. Mốc đặt ở **ranh giới giữa hai bin liền kề**, làm
  tròn theo độ rộng bin.
- Quy ước khoảng: nhãn lớp tính bằng `np.searchsorted(mốc, giá_trị, side='right')`, tức bằng
  mốc thì thuộc lớp cao hơn, khớp mục 5 của bài.
- Không có tham số "chọn k", không phân vị, không Silhouette.

### Bước 2 — Ảnh trung bình toàn giai đoạn
- **VIIRS:** trung bình **từng pixel** của các ảnh năm trong 2014–2025 có trong dữ liệu (chỉ
  tính năm nào pixel có giá trị hợp lệ; ghi danh sách năm đã dùng). **Không** đưa VIIRS 2013 vào.
  Nếu chỉ có một phần năm (ví dụ 2020–2024), vẫn chạy nhưng in cảnh báo rõ và ghi vào metadata.
- **DMSP:** trung bình từng pixel của DN các năm 2004–2013, mỗi năm dùng vệ tinh mới nhất
  (quy tắc trong `CLAUDE.md`).
- Gộp pixel của 63 ảnh tỉnh thành một tập; ghi nhận (như phần D đã ghi) rằng pixel giao biên
  có thể lặp giữa các tỉnh và Jenks lấy theo số pixel, không theo diện tích.
- Chỉ pixel **hợp lệ và không thuộc lớp 0** đi vào Jenks. NoData không thuộc lớp 0.

### Bước 3 — Tính mốc, một lần, cố định
- Tính 3 mốc bên trong của Jenks k=4 cho VIIRS và cho DMSP riêng.
- Bộ mốc đầy đủ mỗi nguồn: VIIRS `[0,5, j1, j2, j3]`, DMSP `[1, j1, j2, j3]` (lớp 0 là DN = 0,
  lớp 1 bắt đầu từ DN ≥ 1). Với DMSP chốt cách biểu diễn sao cho khớp
  quy ước "bằng mốc thì thuộc lớp cao hơn" và ghi rõ trong tài liệu.
- Ghi ra `method.json` (cùng thư mục lượt chạy): `method` = `JENKS_LI2024_MEAN_IMAGE`, nguồn
  (VIIRS/DMSP), các năm đã dùng, số pixel đưa vào Jenks, kiểu bin và số bin, đơn vị, mốc,
  tên lớp, phiên bản mã. Kèm GVF của phép chia (đại lượng mô tả, không dùng để chọn k).

### Bước 4 — Thay vào `build_light_classes.py`
- Thay `choose_thresholds` để gọi mô-đun Jenks; bỏ năm tham chiếu 2020 và mọi tính toán
  phân vị. Đổi `METHOD` thành tên mới. `THRESHOLDS` đổi giá trị nên **ảnh phân lớp cũ tự bị từ
  chối**, đúng ý (xem `docs/TINH_TRANG.md`).
- Hỗ trợ nguồn DMSP bằng bộ mốc DMSP riêng, đơn vị DN. **Không bao giờ áp mốc VIIRS cho DN DMSP**
  và ngược lại; thêm kiểm tra chặn lỗi này, có test.
- Giữ nguyên: 5 mã 0–4, NoData = 255, cách tính diện tích, các kiểm chứng trong phần 4 của
  `PHAN_LOP_SANG_PHAN_D.md`, cờ `coverage_above_polygon`.
- Cập nhật nhãn lớp trong `frontend/demo.js` (`CLASS_NAMES`) và mọi nơi khác dùng tên cũ
  (kiểm bằng grep "Sáng vừa", "Rất sáng", "Tối / dưới ngưỡng nền").

### Bước 5 — Xoá Silhouette và phân vị
- `scripts/do_so_lop_sang.py`: xoá `silhouette_bin`, `duong_silhouette`, mọi biến/bảng/dòng kết
  luận liên quan, và đoạn Silhouette trong docstring. Giữ phần GVF và hai đường đối chứng nếu vẫn
  còn dùng được; nếu sau khi xoá script không còn mục đích rõ ràng thì **hỏi người dùng**, không
  tự xoá cả tệp.
- `tests/test_do_so_lop_sang.py`: bỏ mọi test Silhouette; viết lại test cho phần còn lại.
- `scripts/so_sanh_nguong_phan_lop.py`: bỏ phương pháp phân vị khỏi bảng so sánh.
- Mã sản phẩm: không còn `np.quantile`, `percentile`, `q50`, `q90`, `P50`, `P90` trong logic phân lớp.
- Chạy lại grep của bước 0; kết quả cho mã (`.py`, `.js`) phải sạch. Trong `docs/`, mô tả
  phương pháp cũ phải viết lại thành phương pháp mới; chỉ giữ chỗ nhắc lịch sử nếu cần, đánh
  dấu rõ là bộ mốc cũ đã bị thay. Không sửa `frontend/vendor/`.

### Bước 6 — Test (không cần dữ liệu thật)
Thêm test dùng dữ liệu tổng hợp, chạy được không cần `rasterio` nếu tách phần thuần numpy:
1. Jenks k=4 tìm lại đúng ranh giới trên mẫu có bốn cụm tách rõ.
2. SSE của Jenks không lớn hơn SSE của mọi cách chia thử ngẫu nhiên cùng k.
3. Biên: giá trị đúng bằng mốc thuộc lớp cao hơn; giá trị 0 / dưới nền là lớp 0; NaN không thành lớp.
4. DMSP theo DN nguyên cho kết quả chính xác, khớp với vét cạn trên mẫu nhỏ.
5. Mốc ổn định khi đổi số bin VIIRS (1024 so với 2048): lệch không quá hai độ rộng bin.
6. Chặn áp nhầm bộ mốc của nguồn kia.
Nếu môi trường thiếu `rasterio`, nói rõ test nào không chạy được; không đánh dấu là đã qua.

### Bước 7 — Chạy trên máy có dữ liệu (chỉ hướng dẫn, trừ khi có máy gắn)
Nếu phiên không gắn được `E:\SatelliteData`, **không chạy và không bịa số**. Viết sẵn đúng
lệnh cho người dùng (thứ tự: `build_indices` → `build_light_classes` cho VIIRS → cho DMSP →
COG), và nêu những gì cần gửi lại: `method.json`, `validation_report.json`, hai bộ mốc.

### Bước 8 — Kiểm chứng ngoài (theo tinh thần Hình 3 của bài; chỉ báo cáo, không điều chỉnh mốc)
Nếu có dữ liệu: với mỗi nguồn, so tỷ lệ diện tích từng lớp theo tỉnh với GRDP/diện tích
(cột `grdp_*` của schema hiện có) bằng tương quan hạng (Spearman). Báo kết quả như
số mô tả. Không kết luận nhân quả, không chỉnh mốc để tăng tương quan.

### Bước 9 — Tài liệu và quy tắc dự án
- Viết lại mục 2 của `docs/PHAN_LOP_SANG_PHAN_D.md`, cập nhật `docs/NIGHT_DATA_DICTIONARY.md`,
  `docs/GIAO_DIEN_DEMO_PHAN_B.md`, `docs/KE_HOACH_DEMO.md`, `docs/DOI_CHIEU_KET_QUA_PHAN_D.md`
  và các tài liệu bước 0 nêu. Thêm trích dẫn bài báo đầy đủ.
- Mô tả trung thực: đây là **quy ước phân loại thống kê có đối chiếu ngoài**, không phải cấu
  trúc tự nhiên của dữ liệu (kết quả `do_so_lop_sang.py` ngày 30/11 cho thấy dữ liệu không có
  số lớp tự nhiên: GVF giảm đều, không sụp). Không gán lớp với mức kinh tế hay mức sống.
- Ghi hai điều đã biết: (a) mốc DMSP đi qua mốc đổi vệ tinh F16→F18 năm 2010 chưa hiệu chỉnh,
  ảnh trung bình 2004–2013 trộn hai vệ tinh; (b) bài dùng PANDA đã hài hoà còn dự án không có
  thang chung nên không so mốc hai nguồn với nhau và không so mốc dự án với 4/16/37 của bài.
- Cập nhật `docs/TINH_TRANG.md` (việc đã làm, lệnh phải chạy lại, mục "Chờ quyết định" số 2 về
  Jenks đã được quyết). `CLAUDE.md` chỉ sửa nếu mâu thuẫn trực tiếp; nếu sửa thì nêu rõ trong báo cáo.
- Commit trên `night-app`, không tạo PR, không push sang nhánh khác.

## Ràng buộc chung
- Không sửa dữ liệu thật, không đổi schema, không đụng `frontend/vendor/`.
- Không giả lập số liệu thật; kết quả từ mẫu tổng hợp phải ghi rõ là tổng hợp.
- Đổi công thức trong `derive.ntl_stats`/`day_stats` thì phải tăng `STATS_VERSION`; việc này
  **không** đụng tới hai hàm đó, nên không tăng.
- Trước khi kết thúc: chạy lại grep của bước 0, chạy test được, liệt kê test nào không chạy
  được và vì sao, và nói rõ chưa có mốc thật nào cho tới khi chạy trên máy có dữ liệu.

## Báo cáo cuối (ngắn)
1. Tệp đã đổi. 2. Kết quả grep sau khi xoá. 3. Test chạy và không chạy. 4. Lệnh cần chạy trên
máy Windows. 5. Các điểm còn mở cần người dùng quyết.

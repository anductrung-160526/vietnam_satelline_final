# Tình trạng dự án — cập nhật 30/11/2026

Tệp này cố ý NGẮN. Nó để một phiên làm việc mới đọc trong vài giây rồi bắt tay ngay,
không phải đọc lại 21 tài liệu hay một cuộc trò chuyện dài.

**Ai sửa gì cũng cập nhật tệp này.** Lỗi thời là nó phản tác dụng.

## Đang ở đâu

- Nhánh làm việc: **`night-app`** (ứng dụng). Nhánh `inspriring-newton` giữ luồng tải
  ảnh đầy đủ. Kiểm bằng `git branch --show-current` trước khi làm gì.
- Ứng dụng chạy được: `python -m uvicorn backend.api.main:app --reload --port 8000`
- 182 test pass (thêm `tests/test_jenks.py`).
- Dữ liệu thật ở `E:\SatelliteData`, **không** nằm trong repo.

## Vừa xong (30/11)

**Phân lớp sáng chuyển sang Jenks Natural Breaks** theo Li, Chen & Ma (2024):
`backend/core/jenks.py` (mới), `build_light_classes.py` (có `--source VIIRS|DMSP`),
`spatial_analysis.py` (pixel sáng lấy từ ngưỡng sáng, không từ mã lớp). Phân vị đã
bị xoá khỏi mã phân lớp. Tên lớp mới: Không sáng / Sáng yếu / Sáng trung bình /
Sáng mạnh / Sáng cực mạnh. Silhouette (thêm cùng ngày ở nhánh remote) đã bị xoá khỏi
`do_so_lop_sang.py`; `tests/test_do_so_lop_sang.py` viết lại cho GVF và hai đường đối chứng.

## Việc đang làm

**Xuất ảnh đêm lên Google Drive cho cô** — yêu cầu ngày 29/11.
Giai đoạn 2004–2025, có cả DMSP. Drive của người dùng còn 300 GB.
Hướng dẫn: `docs/XUAT_ANH_DEM_RA_DRIVE.md`. Bước tiếp theo là chạy `--kiem-ke`
rồi đọc ba dòng: số tệp toàn quốc, bảng theo năm, số tỉnh có ảnh.

## Lượt phân lớp đã chạy (30/11)

**VIIRS, mốc Jenks trên trung bình 2020–2024** (chỉ 5/12 năm — `demo_asset` chưa có
ảnh năm 2014–2019 và 2025): `E:\SatelliteData\cog\light_classes\20261130_101431_831365`.

```
mốc: 0,5 · 13,620438194274904 · 64,6837652206421 · 149,0800973892212  nW/cm²/sr
4.095 ảnh · 57 ảnh tháng rỗng (đã biết) · coverage_above_100 = 0 · sai lệch diện tích 3,6e-12 km²
```

**Cần xem trước khi dùng:** mốc dưới cùng ở 13,62 là rất cao, nên gần như toàn bộ
diện tích sáng có thể dồn vào lớp 1 và bản đồ năm màu thành gần một màu. Nguyên nhân:
Jenks tối thiểu bình phương sai lệch, chạy trên thang TUYẾN TÍNH với bức xạ đuôi nặng
thì vài pixel cực sáng kéo hết mốc về phía sáng. Bài báo chạy tuyến tính được vì PANDA
là DN bị chặn 0–63. Đo bằng `scripts\ty_le_lop_sang.py` rồi quyết — **chưa quyết**.

DMSP: **chưa chạy**, `demo_asset` chưa có ảnh DMSP 2004–2013.

## Phải chạy lại trên máy có dữ liệu

Theo thứ tự này, vì bước sau phụ thuộc bước trước:

```
python -m backend.data.build_indices --root E:\SatelliteData       # SCHEMA_VERSION=10, dựng lại DB
python -m backend.data.build_light_classes --root E:\SatelliteData --source VIIRS --fractional-area
python -m backend.data.build_light_classes --root E:\SatelliteData --source DMSP --fractional-area
python -m backend.data.build_cogs --root E:\SatelliteData --kinds VIIRS DMSP
python -m backend.data.build_monthly_cogs --root E:\SatelliteData
```

Lý do từng bước:
- `build_indices`: `SCHEMA_VERSION` lên 10 (thêm `grdp_so_sanh`, `grdp_hien_hanh`),
  cơ sở dữ liệu cũ không dùng được. **Chạy trước `build_cogs`**, nếu không sổ ảnh
  COG bị xoá theo.
- `build_light_classes`: ngày 30/11 bộ mốc đã chuyển sang **Jenks Natural Breaks k=4**
  trên ảnh trung bình toàn giai đoạn (Li, Chen & Ma 2024), tính RIÊNG cho VIIRS và
  cho DMSP — nên phải chạy **hai lần**, mỗi lần một `--source`. Ảnh phân lớp cũ và
  mọi `method.json` kiểu `[0,5 · 1,5 · P50 · P90]` bị từ chối, không resume được.
  **Chưa có bộ mốc thật nào** cho tới khi chạy trên máy có dữ liệu; cần gửi lại
  `method.json` + `validation_report.json` của cả hai nguồn.
- Hai lệnh COG: bảng `cog_image` và `source_image` **đang rỗng**, nghĩa là bản đồ đêm
  không có ảnh nền ở bất kỳ mốc nào. Đây là thứ dễ mất điểm nhất khi trình bày.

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
3. **Ảnh ngày trong CLAUDE.md**: phạm vi đã thu về chỉ còn kinh tế đêm từ 16/11,
   nhưng các mục Landsat/Sentinel-2/lớp phủ trong CLAUDE.md chưa sửa theo.

## Đo chưa chạy — script viết xong, chờ dữ liệu thật

| Lệnh | Trả lời câu gì |
|---|---|
| `python scripts\do_so_lop_sang.py` | dữ liệu đỡ được mấy lớp sáng (chạy 30/11: GVF giảm đều, KHÔNG có số lớp tự nhiên → 4 lớp là quy ước) |
| `python scripts\so_sanh_nguong_phan_lop.py` | k-means so với Jenks trên log, chỉ để đối chứng; không đặt mốc cho dự án |
| `python scripts\ty_le_lop_sang.py --luot <thư mục lượt>` | bộ mốc có chia được diện tích, hay dồn hết vào một lớp |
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

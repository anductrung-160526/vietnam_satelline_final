# Xuất ảnh đêm từ ổ E lên Google Drive cho cô

Yêu cầu của cô (29/11/2026): ảnh đêm trên Drive, thư mục con theo tên tỉnh xếp
alphabet, cùng Drive có ảnh toàn quốc, tất cả đã cắt theo ranh giới.

Làm hai bước tách rời: **dựng cây trên ổ cứng**, rồi **đẩy lên Drive**. Tách ra vì
mạng đứt giữa chừng thì chỉ chạy lại bước đẩy, không phải dựng lại từ đầu.

---

## Bước 0 — Kiểm kê trước khi làm gì

Bước này bắt buộc. Nó quyết định các bước sau, và mất chưa tới một phút.

```powershell
python scripts\xuat_anh_dem_ra_drive.py --root E:\SatelliteData --kiem-ke
```

Đọc ba con số trong kết quả:

| Thấy gì | Nghĩa là | Làm gì |
|---|---|---|
| **Tổng dung lượng > 15 GB** | vượt mức miễn phí của Drive | thu hẹp bằng `--tu 2020 --den 2025`, hoặc hỏi cô dung lượng Drive |
| **Toàn quốc: 0 tệp** | chưa ghép ảnh cả nước | chạy `build_monthly_cogs` trước, xem Bước 1b |
| **Tỉnh không có ảnh: nhiều** | thiếu dữ liệu, không phải lỗi script | kiểm lại `--tu/--den` có đúng giai đoạn không |

---

## Bước 1 — Dựng cây

```powershell
python scripts\xuat_anh_dem_ra_drive.py --root E:\SatelliteData --dich E:\Drive_CoDung
```

Giới hạn giai đoạn nếu dung lượng lớn:

```powershell
python scripts\xuat_anh_dem_ra_drive.py --root E:\SatelliteData --dich E:\Drive_CoDung --tu 2020 --den 2025
```

Cây dựng ra:

```
E:\Drive_CoDung\
├── 00 - Toan quoc\        ảnh ghép cả nước: DMSP theo năm, VIIRS theo năm và theo tháng
├── 01 - An Giang\
│   ├── DMSP - theo nam - don vi DN\
│   └── VIIRS - theo thang - don vi nW tren cm2 tren sr\
├── 02 - Ba Ria - Vung Tau\
├── ...
├── 63 - Yen Bai\
├── DANH_MUC.csv           từng tệp: tỉnh, năm, tháng, nguồn, dung lượng, % NoData, SHA-256
└── DOC_TRUOC.txt          giải thích cho cô: đơn vị, cách đọc, mở bằng gì
```

### Vì sao tách DMSP và VIIRS thành hai thư mục con

Hai nguồn **khác đơn vị đo**: DMSP tính bằng DN (0–63), VIIRS tính bằng nW/cm²/sr.
Để lẫn trong một thư mục là mời người đọc mở hai ảnh cạnh nhau rồi so số — và nhìn
ảnh thì không có gì cảnh báo. Tên thư mục mang luôn đơn vị để thấy ngay trước khi
kịp so.

Muốn gộp chung thì thêm `--gop-nguon`.

### Vì sao đánh số ở đầu tên thư mục

Tiếng Việt xếp **a < ă < â < b < c < d < đ < e**, nhưng Google Drive, Windows
Explorer và macOS mỗi nơi xử lý dấu tiếng Việt một kiểu. Đánh số theo đúng thứ tự
tiếng Việt thì **mọi máy đều hiện đúng**, kể cả máy của cô có cấu hình ngôn ngữ khác.

Thứ tự đã kiểm trên các cặp dễ sai: `Bà Rịa - Vũng Tàu` trước `Bạc Liêu` (sau "Ba"
thì hết từ, xếp trước chữ c), `Bình Dương` trước `Bình Định` (d trước đ).

Muốn tên trần không số thì thêm `--ten-tran`, nhưng lúc đó thứ tự hiển thị tuỳ máy
người xem.

### Script tự loại tệp chưa cắt ranh giới

Ảnh tỉnh lẽ ra đã cắt sẵn: ngoài ranh giới là NoData. Script đo tỷ lệ NoData từng
tệp; tệp nào **0 % NoData** gần như chắc chắn là hình chữ nhật chứ không phải hình
tỉnh, nên bị liệt kê riêng và **không chép**.

Nếu danh sách đó dài, đừng vội thêm `--ke-ca-chua-cat`: nghĩa là khâu cắt ảnh có vấn
đề, và gửi cô ảnh hình chữ nhật thì cô sẽ hỏi lại.

### Bước 1b — nếu chưa có ảnh toàn quốc

```powershell
python -m backend.data.build_monthly_cogs --root E:\SatelliteData --kiem-ke
python -m backend.data.build_monthly_cogs --root E:\SatelliteData
```

Lệnh này ghép 63 ảnh tỉnh của mỗi tháng thành một ảnh cả nước. Không gọi Earth
Engine, chạy hoàn toàn trên ổ E.

---

## Bước 2 — Đẩy lên Drive bằng rclone

Đừng kéo thả qua trình duyệt: hàng nghìn tệp nhỏ sẽ đứt giữa chừng và không biết
thiếu tệp nào.

### Cài một lần

```powershell
winget install Rclone.Rclone
rclone config
```

Trong `rclone config`: `n` (remote mới) → tên **`drive_co`** → chọn `drive` →
để trống `client_id` và `client_secret` → chọn phạm vi `1` (toàn quyền) →
`y` để mở trình duyệt đăng nhập.

> **Đăng nhập bằng tài khoản nào.** Nếu đăng nhập bằng tài khoản của chính anh thì
> ảnh nằm trên Drive của anh và tính vào dung lượng của anh; muốn cô dùng thì phải
> chia sẻ thư mục cho cô. Nếu cô muốn ảnh nằm trên Drive của cô thì phải đăng nhập
> bằng tài khoản cô — **đừng nhập mật khẩu của cô vào máy anh**, nhờ cô tự đăng nhập
> trên máy anh một lần, hoặc anh tải lên Drive mình rồi chia sẻ.

### Đẩy lên

```powershell
rclone copy "E:\Drive_CoDung" drive_co:Anh_dem_VN --progress --transfers 8 --tpslimit 8 --retries 10
```

- `--tpslimit 8` giới hạn số lượt gọi mỗi giây. Drive chặn khi gọi quá nhanh; bỏ cờ
  này là dễ bị lỗi 403 giữa chừng.
- `--transfers 8` số tệp tải song song.
- `copy` **không xoá** gì trên Drive. Đừng dùng `sync` — nó xoá mọi thứ ở đích mà
  nguồn không có.

Đứt mạng thì chạy lại đúng lệnh trên: rclone bỏ qua tệp đã có, chỉ tải phần thiếu.

### Kiểm sau khi đẩy

```powershell
rclone check "E:\Drive_CoDung" drive_co:Anh_dem_VN --one-way
```

In ra tệp nào thiếu hoặc khác. Không báo gì là đủ.

---

## Bước 3 — Chia sẻ cho cô

Mở Drive trên trình duyệt, chuột phải thư mục `Anh_dem_VN` → Chia sẻ → thêm email
của cô, quyền **Người xem**.

Nhắn cô kèm ba ý:

1. Mở bằng **QGIS** (miễn phí). Excel không mở được GeoTIFF.
2. Vùng ngoài ranh giới là **NoData**, không phải số 0 — số 0 là một giá trị bức xạ
   hợp lệ.
3. **VIIRS tính bằng nW/cm²/sr, DMSP tính bằng DN (0–63)** — hai thang đo khác nhau,
   không so sánh trực tiếp ảnh DMSP với ảnh VIIRS. Mốc chuyển là năm 2013/2014.

Ý thứ ba quan trọng nhất. Nếu cô mở hai ảnh hai giai đoạn rồi so số với nhau, kết
luận sẽ sai hoàn toàn — và nhìn ảnh thì không có gì cảnh báo.

---

## Những chỗ dễ hỏng

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| rclone báo lỗi 403 liên tục | gọi Drive quá nhanh | giảm `--tpslimit 4 --transfers 4` |
| Tải rất chậm | hàng nghìn tệp nhỏ, mỗi tệp một lượt gọi | bình thường; để chạy qua đêm |
| Thư mục xếp sai thứ tự trên Drive | dùng `--ten-tran` | dựng lại không có cờ đó |
| Thiếu nhiều tỉnh | `--tu/--den` cắt mất giai đoạn có dữ liệu | xem lại Bước 0 |
| Hết dung lượng Drive | bộ ảnh lớn hơn 15 GB | thu hẹp giai đoạn, hoặc cô nâng dung lượng |

**Thư mục dự án nằm trong OneDrive.** Đừng dựng cây xuất vào trong OneDrive — OneDrive
sẽ đồng bộ toàn bộ bản sao đó lên mây lần nữa, tốn gấp đôi. Dựng thẳng ra `E:\`.

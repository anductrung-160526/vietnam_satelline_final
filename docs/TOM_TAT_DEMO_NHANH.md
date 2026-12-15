# Tóm tắt: demo VNGISDash nhanh nhất có thể

## 1. Kết luận
Dùng **một tệp `VNGISDash_chay_ngay.zip`** đặt ở gốc thư mục Drive
`NTL/VN_NTL_Panel_2004_2025/`. Người nhận chỉ cần tải tệp này về, giải nén, rồi bấm đúp
`CHAY_APP.bat`. Máy không cần cài Python và không cần Internet.

| | Dùng zip chạy nhanh | Tải cả thư mục gói dữ liệu |
|---|---|---|
| Phần phải tải | 1 tệp, khoảng 2,7–2,9 GB | Hơn 30.000 tệp; Drive nén và tách thành nhiều zip khoảng 2 GB |
| Cài Python | Không cần, đã có sẵn trong zip | Phải cài Python 3.12, chọn "Add to PATH" |
| Internet khi chạy | Không cần | Cần để `pip install` |
| Giải nén | Vài giây (khoảng 100 tệp) | 3–10 phút; phải giải nén **mọi** zip con vào cùng một thư mục |
| Lần chạy đầu | 2–4 phút | Vài phút |
| **Tổng thời gian** | **Khoảng 6–8 phút** (tải 4 phút ở mạng 100 Mbps + 2–4 phút lần đầu) | **30–60 phút** |
| Từ lần thứ hai | Vài giây | Vài giây |

Gói đầy đủ `VN_NTL_Panel_2004_2025` là bộ dữ liệu bàn giao theo kế hoạch quản lý dữ liệu.
Gói này vẫn chạy được app (phụ lục của `dashboard/HUONG_DAN_SU_DUNG.md`), nhưng không dùng
để demo nhanh. Không thể chỉ tải riêng thư mục `dashboard/`, vì app còn cần ảnh ở các thư mục khác.

## 2. Vì sao bản zip chạy nhanh
1. **Có sẵn Python và thư viện.** Zip chứa Python 3.12 bản nhúng cho Windows, đã cài sẵn
   FastAPI, rasterio, numpy… Nhờ vậy không phải cài Python và không cần mạng.
2. **Chỉ chứa dữ liệu app thực sự đọc.** Lúc đóng gói, script đọc `vngis.db` để lấy danh
   sách tệp mà app dùng. Ảnh thô và phần chỉ dùng cho xử lý thì bỏ ra ngoài.
3. **Zip lồng zip.** Khoảng 36.000 tệp được gom vào `du_lieu.zip` nằm bên trong, nên Explorer
   chỉ giải nén khoảng 100 tệp. Giải nén thẳng 36.000 tệp bằng Explorer mất 10–20 phút. Lần mở
   đầu, Python tự giải nén `du_lieu.zip` (nhanh hơn nhiều) rồi xoá nó.
4. **Không nén lại ảnh.** Các tệp `.tif`, `.dll` và `.pyd` đã nén sẵn, nên chỉ được cất
   nguyên vào zip. Giải nén chúng gần như chỉ là chép.
5. **Đường dẫn ngắn, tự trỏ lại.** Thư mục dữ liệu là `du_lieu_app/<mã 8 ký tự>/`, để không
   vượt giới hạn 260 ký tự đường dẫn của Windows. Lần mở đầu, app tìm lại từng tệp, đối chiếu
   SHA-256 rồi ghi đường dẫn mới vào database. Từ lần sau thì không phải làm lại bước này.

## 3. Người nhận (giảng viên) làm gì
1. Mở thư mục Drive, bấm chuột phải vào `VNGISDash_chay_ngay.zip`, chọn **Tải xuống**.
2. Tạo thư mục có đường dẫn ngắn, ví dụ `D:\NTL`, rồi chép zip vào đó. **Không** giải nén
   sâu trong Downloads hoặc trong thư mục OneDrive.
3. Bấm chuột phải vào zip, chọn **Extract All**, rồi bấm **Extract**.
4. Mở thư mục `VNGISDash`, bấm đúp `CHAY_APP.bat`. Nếu Windows báo "Windows protected your PC",
   bấm **More info**, rồi **Run anyway**.
5. Giữ cửa sổ đen mở. Trình duyệt sẽ tự mở http://localhost:8000; nếu không tự mở thì gõ
   địa chỉ này.

Yêu cầu máy: Windows 10/11, ổ trống khoảng 6 GB, có Chrome, Edge hoặc Firefox.

## 4. Người làm demo chuẩn bị gì (PowerShell, trên máy có ổ E)
Mỗi lần mã nguồn hoặc dữ liệu đổi thì làm lại từ bước 1.

1. Lấy mã mới:
   ```bash
   git pull
   ```
2. Đóng lại zip (lần đầu mất khoảng 20–40 phút):
   ```bash
   python scripts\dong_goi_chay_ngay.py --dich E:\chay_ngay --apply
   ```
   Đúng khi bước 3/4 in ra `thư viện OK` và có tệp `E:\chay_ngay\VNGISDash_chay_ngay.zip`.
3. Bấm giờ thử, đúng như người nhận sẽ làm: giải nén vào một thư mục khác, ví dụ `C:\thu_nhanh\`,
   rồi bấm đúp `CHAY_APP.bat`.
   Đúng khi lần lượt thấy các dòng `giải nén … tệp dữ liệu` và `tìm được … tệp, còn thiếu 0`,
   rồi trình duyệt tự mở. Đóng cửa sổ và mở lại: lần này app phải bật trong vài giây.
4. Đẩy lên Drive:
   ```bash
   rclone copyto E:\chay_ngay\VNGISDash_chay_ngay.zip gdrive:NTL/VN_NTL_Panel_2004_2025/VNGISDash_chay_ngay.zip --progress
   ```
5. Nếu gói đầy đủ cũng đổi, dựng lại rồi đẩy lên:
   ```bash
   python scripts\dung_goi_ntl_drive.py --dich "E:\goi_ntl" --e-goi "E:\SatelliteData\VN_NTL_Panel_2004_2025" --nguoi "<họ tên>" --apply
   ```
   ```bash
   rclone copy "E:\goi_ntl\VN_NTL_Panel_2004_2025" gdrive:NTL/VN_NTL_Panel_2004_2025 --transfers 16 --checksum --progress
   ```
   `rclone copy` không xoá tệp cũ trên Drive. Tệp nào đã bỏ khỏi gói (danh sách `OBSOLETE`
   trong `dung_goi_ntl_drive.py`) thì xoá tay bằng vòng lặp PowerShell, ví dụ:
   ```bash
   foreach ($f in 'data_processed/ntl_overlap_2013.csv','docs/TINH_TRANG.md') { rclone deletefile "gdrive:NTL/VN_NTL_Panel_2004_2025/$f" }
   ```
   (Cú pháp `for %f in (...)` của cmd không chạy được trong PowerShell.)
6. Kiểm tra cuối: tải zip từ trang web Drive về, rồi làm lại bước 3.

## 5. Trong buổi demo
- **Phương án chính:** chạy app trên laptop của người demo, vì app đã sẵn ở đó và mở trong vài giây.
- **Để người nhận tự chạy:** chỉ đưa tệp zip. Nói rõ lần đầu mất khoảng 6–8 phút, các lần sau mở
  trong vài giây.
- Chưa đẩy xong zip mới lên Drive thì **đừng nói "tải về là chạy được ngay"**, vì bản trên Drive
  có thể vẫn là bản cũ.
- Muốn dưới 5 phút thì phải bớt dữ liệu: khoảng 2,6 GB là toàn bộ ảnh tỉnh mà app đọc, bỏ bớt
  thì một số tỉnh hoặc tháng sẽ báo thiếu ảnh. Cách này cần quyết định riêng, chưa làm.

## 6. Sự cố hay gặp
| Hiện tượng | Cách xử lý |
|---|---|
| Trình duyệt không tự mở | Gõ http://localhost:8000 |
| Báo "còn thiếu …" khác 0 | Giải nén lại vào thư mục ngắn (`D:\NTL`); kiểm tra zip đã tải trọn vẹn |
| Giao diện vẫn là bản cũ | Bấm Ctrl + F5 trong trình duyệt |
| Bị chặn "Windows protected your PC" | More info, rồi Run anyway |
| Gói đầy đủ báo thiếu tệp | Drive đã tách thành nhiều zip: phải giải nén tất cả vào cùng một thư mục |

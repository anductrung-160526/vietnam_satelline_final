# Hướng dẫn chạy ứng dụng VNGISDash từ gói dữ liệu trên Drive

Ứng dụng chạy trên máy của người dùng, mở bằng trình duyệt. Không cần Internet sau khi
cài đặt, không cần Google Earth Engine, không cần ổ dữ liệu gốc.

## 1. Cài Python (một lần)

- Windows: tải Python 3.12 tại https://www.python.org/downloads/ . Khi cài, **tích ô
  "Add python.exe to PATH"** ở màn hình đầu tiên.
- macOS: tải cùng trang trên; ở các lệnh bên dưới dùng `python3` thay cho `python`.

Kiểm tra: mở PowerShell (Windows) hoặc Terminal (macOS), gõ `python --version`, phải thấy
`Python 3.10` trở lên.

## 2. Tải gói từ Drive

1. Mở thư mục `VN_NTL_Panel_2004_2025` trên Google Drive, bấm chuột phải → **Tải xuống**.
2. Drive nén thành một hoặc nhiều tệp `.zip`. **Giải nén tất cả vào cùng một thư mục**
   (thiếu một tệp zip thì ứng dụng sẽ báo thiếu ảnh ở một số tỉnh/tháng).
3. Sau khi giải nén phải thấy thư mục `VN_NTL_Panel_2004_2025` chứa `dashboard`,
   `data_processed`, `data_intermediate`, `raw_data`, `metadata`...

**Giải nén vào đường dẫn ngắn**, ví dụ `D:\NTL\`, không giải nén sâu trong `Downloads`:
trong `dashboard\du_lieu_app\` có thư mục lồng sâu, Windows mặc định không xử lý đường
dẫn dài hơn 260 ký tự nên giải nén chỗ sâu sẽ lỗi hoặc thiếu tệp. Tránh thư mục đang đồng
bộ OneDrive/Drive (cơ sở dữ liệu có thể bị khoá khi đang ghi) và thư mục chỉ đọc.

## 3. Cách nhanh nhất (Windows): nhấp đúp `CHAY_APP.bat`

Vào thư mục `dashboard`, **nhấp đúp `CHAY_APP.bat`**. Lần đầu nó tự cài thư viện (cần
Internet, 2–5 phút), tự chuyển đường dẫn dữ liệu sang máy này, rồi tự mở trình duyệt tại
http://localhost:8000. Các lần sau nhấp đúp là chạy. Tắt: đóng cửa sổ đen.
Nếu máy chưa có Python, tệp sẽ mở trang tải Python (bước 1).

Bỏ qua bước 4–5 nếu cách này chạy được.

## 4. Cài thư viện (một lần, nếu chạy bằng lệnh)

Mở PowerShell **trong thư mục `dashboard`** (trong File Explorer: vào `dashboard`, gõ
`powershell` vào thanh địa chỉ rồi Enter), chạy:

```
pip install -r backend\requirements.txt
```

Mất khoảng 2–5 phút. (macOS: `pip3 install -r backend/requirements.txt`.)

## 5. Chạy

Vẫn trong thư mục `dashboard`:

```
python chay_app.py
```

Mở trình duyệt tại **http://localhost:8000**.

- **Lần chạy đầu tiên** sẽ in `... đường dẫn trong vngis.db không khớp máy này; tìm lại ...`
  rồi `tìm được N tệp/thư mục, còn thiếu 0`. Đây là bước ứng dụng tự chuyển đường dẫn sang
  thư mục gói trên máy này và đối chiếu mã SHA-256 từng tệp; có thể mất vài phút. Các lần
  sau bật ngay.
- Tắt ứng dụng: bấm `Ctrl + C` trong cửa sổ PowerShell.

## 6. Nếu gặp lỗi

| Thông báo | Cách xử lý |
|---|---|
| `python` không được nhận ra | Cài lại Python, nhớ tích "Add python.exe to PATH"; hoặc thử `py chay_app.py` |
| `No module named ...` | Chưa chạy bước 4, hoặc chạy ở sai thư mục |
| `còn thiếu N` với N > 0 | Một phần gói chưa tải/giải nén đủ; tải lại phần thiếu rồi chạy lại `python chay_app.py` |
| `address already in use` | Đã có ứng dụng khác dùng cổng 8000: `python chay_app.py --port 8001`, mở http://localhost:8001 |
| Giải nén báo lỗi "path too long" / thiếu tệp trong `du_lieu_app` | Giải nén lại vào đường dẫn ngắn như `D:\NTL\` |
| `database is locked` | Thư mục nằm trong OneDrive/Drive đang đồng bộ: chuyển gói ra ổ khác |

## Ba màn hình

| Màn | Xem gì |
|---|---|
| Ảnh đêm | Bản đồ ánh sáng ban đêm theo tỉnh, tải ảnh `.tif` |
| Chỉ số đêm | Bảng và biểu đồ chỉ số theo tỉnh, năm/tháng, tải CSV |
| Chỉ số kinh tế đêm | Chỉ số kinh tế đêm (NEI), quan hệ ánh sáng–GRDP |

# Hướng dẫn sử dụng VNGISDash

VNGISDash là ứng dụng xem ánh sáng ban đêm và chỉ số kinh tế đêm của 63 tỉnh, thành phố
Việt Nam giai đoạn 2004–2025. Ứng dụng chạy ngay trên máy tính của bạn và mở bằng trình
duyệt web. Không cần kết nối Internet, không cần tài khoản.

---

## Phần 1. Cài đặt và mở ứng dụng

### Yêu cầu
- Máy tính chạy Windows 10 hoặc Windows 11.
- Ổ đĩa còn trống khoảng 6 GB.
- Một trình duyệt web: Chrome, Edge hoặc Firefox.

### Bước 1. Tải ứng dụng
1. Mở thư mục Google Drive được chia sẻ.
2. Bấm chuột phải vào tệp **`VNGISDash_chay_ngay.zip`** (khoảng 2,7 GB), chọn **Tải xuống**.
3. Chờ trình duyệt tải xong.

### Bước 2. Giải nén
1. Tạo một thư mục có đường dẫn ngắn, ví dụ **`D:\NTL`** (hoặc `C:\NTL` nếu máy chỉ có ổ C).
2. Chép tệp `VNGISDash_chay_ngay.zip` vừa tải vào thư mục đó.
3. Bấm chuột phải vào tệp zip, chọn **Extract All… (Giải nén tất cả)**, rồi bấm **Extract**.
4. Sau khi giải nén, bạn sẽ thấy thư mục **`VNGISDash`**.

> Nên giải nén vào thư mục có đường dẫn ngắn như `D:\NTL`. Không nên giải nén vào sâu
> trong thư mục Downloads hoặc thư mục đang đồng bộ OneDrive, vì có thể gặp lỗi khi chạy.

### Bước 3. Mở ứng dụng
1. Mở thư mục `VNGISDash`.
2. Bấm đúp vào tệp **`CHAY_APP.bat`**.
3. Một cửa sổ màu đen hiện ra. **Giữ cửa sổ này mở** trong suốt thời gian dùng ứng dụng.
4. Sau ít giây, trình duyệt tự mở trang VNGISDash.

**Lần mở đầu tiên** mất khoảng 2–4 phút vì ứng dụng chuẩn bị dữ liệu. Từ lần sau, ứng dụng
mở chỉ trong vài giây.

Nếu Windows hiện thông báo **"Windows protected your PC"**, bấm **More info**, rồi bấm
**Run anyway**.

Nếu trình duyệt không tự mở, bạn mở trình duyệt và gõ địa chỉ: **http://localhost:8000**

### Bước 4. Tắt ứng dụng
Đóng cửa sổ màu đen. Lần sau muốn dùng lại, chỉ cần bấm đúp `CHAY_APP.bat`.

---

## Phần 2. Giao diện

Thanh trên cùng có ba thẻ, tương ứng ba màn hình:

| Thẻ | Dùng để |
|---|---|
| **Ảnh đêm** | Xem bản đồ ánh sáng ban đêm của từng tỉnh, tải ảnh |
| **Chỉ số đêm** | Xem bảng và biểu đồ các chỉ số ánh sáng, so sánh nhiều tỉnh, nhiều năm |
| **Chỉ số kinh tế đêm** | Xem chỉ số kinh tế đêm, GRDP và quan hệ giữa ánh sáng với GRDP |

Ngay dưới thanh thẻ là ba ô dùng chung cho cả ứng dụng: **Tỉnh**, **Năm** và **Thời gian**.
Khi bạn chọn ở đây, các màn hình khác cũng theo lựa chọn này.

Khi mới mở, ứng dụng chưa hiển thị số liệu nào. Số liệu chỉ hiện ra sau khi bạn chọn tỉnh,
năm hoặc chỉ số.

---

## Phần 3. Màn Ảnh đêm

### Xem ảnh ánh sáng ban đêm của một tỉnh
1. Bấm thẻ **Ảnh đêm**.
2. Chọn tỉnh bằng một trong ba cách:
   - gõ tên tỉnh vào ô **Phạm vi — tỉnh / thành phố** (gõ có dấu hoặc không dấu đều được);
   - chọn trong danh sách ngay bên dưới;
   - hoặc bấm trực tiếp vào tỉnh trên bản đồ.
3. Ở mục **Thời điểm**, chọn **Theo năm** hoặc **Theo tháng**, rồi chọn mốc thời gian
   trong danh sách (hoặc kéo thanh trượt bên dưới).
4. Ảnh của tỉnh hiện trên bản đồ. Các thẻ số phía trên bản đồ cho biết tổng ánh sáng,
   diện tích sáng và các chỉ số chính của mốc đã chọn.

Muốn quay lại xem cả nước, bấm **↩ Xem toàn quốc**.

### Đổi kiểu bản đồ
Ở mục **Dữ liệu bản đồ**, chọn:
- **Bản đồ bức xạ ban đêm**: độ sáng thực tế của từng điểm ảnh;
- **Phân vùng cường độ ánh sáng**: chia tỉnh thành các vùng từ tối đến rất sáng. Bảng diện
  tích từng vùng hiện ngay bên dưới, kèm nút tải CSV.

### Xem nhanh chỉ số của tỉnh đang chọn
Bấm **Chi tiết chỉ số đêm** hoặc **Chi tiết chỉ số kinh tế đêm** phía trên bản đồ. Một bảng nhỏ
hiện đè lên bản đồ. Bấm **✕** để ẩn bảng và xem lại ảnh.

Bảng **Chi tiết chỉ số kinh tế đêm** có cùng các chỉ số và cùng số liệu với màn **Chỉ số kinh tế
đêm**: GRDP, chỉ số kinh tế đêm (ánh sáng nhà ở và đường, ánh sáng kinh tế đêm L_NE, NEI) và các
chỉ số ánh sáng đi kèm. Khi đang xem một tháng, bảng hiện số của tháng đó; GRDP chỉ có theo năm.

### Tải ảnh
Bấm **Tải ảnh đêm (.tif)** để tải ảnh của tỉnh và mốc đang xem. Ảnh mở được bằng QGIS,
ArcGIS hoặc các phần mềm GIS khác.

---

## Phần 4. Màn Chỉ số đêm

Màn này dùng để lập bảng hoặc vẽ biểu đồ cho nhiều tỉnh, nhiều chỉ số và nhiều mốc thời gian
cùng lúc.

### Lập bảng
Ở cột bên trái, chọn đủ ba mục:

1. **Phạm vi**: tick các tỉnh cần xem. Dùng ô tìm kiếm để lọc nhanh; nút **✓** chọn tất cả
   các tỉnh đang hiện, nút **✕** bỏ chọn tất cả.
2. **Chỉ số**: tick các chỉ số cần xem. Bấm nút **i** bên cạnh một chỉ số để đọc định nghĩa,
   công thức và đơn vị.
3. **Thời gian**: tick các năm cần xem.
   - Muốn xem theo tháng (có từ năm 2014), bấm mũi tên **▸** cạnh năm, rồi tick từng tháng
     hoặc bấm **cả 12 tháng**.
   - Các nút **Xem gần đây 5 / 10 / 15 / 20** chọn nhanh 5, 10, 15 hoặc 20 năm gần nhất.

Bảng hiện ra ngay khi đã chọn đủ ba mục.

Mục **Hàm thời gian** (không bắt buộc) thêm các cột tính trên cả khoảng thời gian đã chọn:
tổng, trung bình, thay đổi toàn kỳ, tốc độ tăng trưởng bình quân năm.

### Xem biểu đồ
Bấm **Biểu đồ** phía trên bảng. Bấm **Bảng** để quay lại.

### Tải số liệu
Bấm **Tải CSV** để tải đúng bảng đang xem. Tệp CSV mở được bằng Excel.

### Lưu ý khi đọc số liệu
- Giai đoạn 2004–2013 dùng ảnh vệ tinh DMSP (theo năm), giai đoạn 2014–2025 dùng ảnh VIIRS
  (theo tháng). Hai loại ảnh có thang đo khác nhau, không so sánh trực tiếp giá trị gốc giữa
  hai giai đoạn. Để so sánh xuyên suốt 2004–2025, dùng các chỉ số **đã hiệu chỉnh**.
- Ảnh DMSP đổi vệ tinh vào năm 2010. Số liệu năm 2010 so với năm 2009 có thể tăng vọt do đổi
  vệ tinh, không phản ánh thay đổi kinh tế.

---

## Phần 5. Màn Chỉ số kinh tế đêm

### Chọn phạm vi
Ở cột bên trái, chọn:
1. **Từ năm** và **Đến năm**.
2. **Phạm vi phân tích**: **Toàn bộ tỉnh** hoặc một tỉnh cụ thể.
3. **Cơ sở giá GRDP**: **Giá so sánh** (mặc định, khuyến nghị), **Giá hiện hành**, hoặc
   **Đối chiếu hai cơ sở giá**.

Kết quả hiện ra khi đã chọn đủ năm bắt đầu, năm kết thúc và phạm vi.

### Thẻ "Dữ liệu thống kê"
Bảng gồm GRDP, tổng ánh sáng và chỉ số kinh tế đêm của từng tỉnh, từng năm.
- **Tần suất bảng dữ liệu**: xem theo năm, theo tháng hoặc cả hai.
- Tick các chỉ số muốn đưa vào bảng.
- Bấm **Tải CSV theo bộ lọc** để tải bảng về máy.

Chỉ số kinh tế đêm có từ năm 2014 đến 2025. GRDP chỉ có theo năm, nên ở dòng theo tháng ô GRDP
để trống.

### Thẻ "Phân tích định lượng"
- **Biểu đồ phân tán và đường hồi quy** giữa tổng ánh sáng ban đêm và GRDP (dạng logarit).
  Hệ số **β** cho biết khi ánh sáng tăng 1% thì GRDP thay đổi khoảng β%. **n** là số cặp
  tỉnh–năm dùng để ước lượng.

Hồi quy chỉ dùng số liệu ảnh VIIRS (từ 2014), các năm có đủ GRDP ở cả hai cơ sở giá.

---

## Phần 6. Xử lý sự cố

| Hiện tượng | Cách xử lý |
|---|---|
| Bấm đúp `CHAY_APP.bat` nhưng cửa sổ đen tắt ngay | Kiểm tra lại đã giải nén hết tệp zip chưa; giải nén lại vào `D:\NTL` |
| Windows báo "Windows protected your PC" | Bấm **More info** → **Run anyway** |
| Trình duyệt không tự mở | Mở trình duyệt, gõ **http://localhost:8000** |
| Cửa sổ đen báo `address already in use` | Ứng dụng đang mở ở một cửa sổ khác. Đóng hết các cửa sổ đen rồi bấm đúp `CHAY_APP.bat` lại |
| Giải nén báo lỗi đường dẫn quá dài | Giải nén lại vào thư mục ngắn như `D:\NTL` |
| Cửa sổ đen báo `database is locked` | Thư mục đang nằm trong OneDrive. Chuyển thư mục `VNGISDash` ra ổ D hoặc ổ C ngoài OneDrive |
| Màn hình trống, không có số liệu | Chọn tỉnh và năm ở thanh trên cùng hoặc ở cột bên trái |
| Giao diện hiển thị lạ sau khi cập nhật | Bấm **Ctrl + F5** trong trình duyệt để tải lại trang |

---

## Phụ lục. Chạy ứng dụng từ bộ dữ liệu đầy đủ

Bộ dữ liệu đầy đủ `VN_NTL_Panel_2004_2025` (ảnh gốc, bảng chỉ số, mã nguồn) cũng chứa ứng dụng
trong thư mục `dashboard`. Cách này cần cài Python và kết nối Internet ở lần chạy đầu.

1. Cài **Python 3.12** từ https://www.python.org/downloads/. Ở màn hình cài đặt đầu tiên,
   **tick ô "Add python.exe to PATH"**.
2. Tải cả thư mục `VN_NTL_Panel_2004_2025` từ Drive và giải nén **tất cả** các tệp zip vào cùng
   một thư mục ngắn, ví dụ `D:\NTL`.
3. Mở thư mục `VN_NTL_Panel_2004_2025\dashboard` và bấm đúp **`CHAY_APP.bat`**. Lần đầu, ứng
   dụng tự cài thư viện (khoảng 2–5 phút), sau đó tự mở trình duyệt.

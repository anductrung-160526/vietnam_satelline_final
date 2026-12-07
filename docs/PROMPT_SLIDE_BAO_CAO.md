# Prompt dựng bộ slide báo cáo

Dán nguyên phần dưới đây (kèm 5 tệp PDF) vào công cụ làm slide.

---

**Vai trò.** Bạn là người thiết kế slide học thuật. Hãy dựng một bộ slide **tiếng Việt**,
khoảng **14–16 slide, trình bày 15–20 phút**, để sinh viên báo cáo tiến độ đề tài trước hội
đồng thầy cô. Giọng văn khoa học, ngắn gọn: mỗi slide tối đa 5 ý, mỗi ý không quá 2 dòng.
Không bịa số liệu: chỗ nào cần số của đề tài mà prompt không cho thì để ô `[ĐIỀN SỐ]`.

**Đề tài.** Ứng dụng ảnh vệ tinh ánh sáng ban đêm đo lường kinh tế đêm cấp tỉnh ở Việt Nam,
giai đoạn 2004–2025, và xây dựng ứng dụng web VNGISDash.

## 1. Thiết kế (bám sát mẫu "Blue Yellow Modern Geometry Data Analytics")
- Nền trắng, lưới ô vuông xám rất nhạt phủ mờ toàn slide.
- Hai màu nhấn: **xanh navy đậm (#2E2A6E)** và **vàng cam (#FDB447)**. Chữ thân màu xám đậm.
- Họa tiết hình học: tam giác, nửa hình tròn và hình tròn navy/vàng xếp ở mép phải hoặc góc dưới, không che nội dung.
- Thanh điều hướng trên cùng: logo nhỏ + tên "VNGISDash" ở trái; ba mục "Mở đầu · Phương pháp ·
  Kết quả" ở phải, mục đang ở được gạch chân màu vàng.
- Phông không chân (Poppins hoặc tương đương):
  - tiêu đề lớn, mảnh (light), có thể ngắt 2 dòng;
  - chữ thân 14–16 pt;
  - tiêu đề phụ của từng khối tô xen kẽ navy/vàng.
- Bố cục mẫu cần tái dùng:
  - (a) slide bìa: tiêu đề cực lớn căn trái, câu khẩu hiệu nhỏ, khối hình học ở góc phải;
  - (b) slide 4 khối, mỗi khối có icon nét mảnh + tiêu đề màu + câu hỏi + 2 dòng mô tả;
    một bên là tiêu đề lớn với đoạn giải thích;
  - (c) slide tiêu đề giữa, có câu dẫn, bên dưới chia 2 cột ngăn bởi vạch dọc, mỗi cột 2 khối icon + chữ.

## 2. Nội dung từng slide
1. **Bìa**:
   - tiêu đề "Kinh tế đêm Việt Nam từ ảnh vệ tinh";
   - phụ đề: "Chỉ số kinh tế đêm (NEI) cấp tỉnh, 2014–2025";
   - tên sinh viên, giảng viên hướng dẫn, ngày báo cáo `[ĐIỀN]`.
2. **Bối cảnh** (bố cục c): kinh tế đêm là động lực tiêu dùng và việc làm; thống kê chính thức
   không tách được phần "đêm"; ảnh vệ tinh ánh sáng đêm (NTL) là nguồn khách quan, phủ toàn quốc, cập nhật hằng tháng.
3. **Câu hỏi nghiên cứu và mục tiêu**:
   - (1) đo ánh sáng đêm 63 tỉnh 2004–2025;
   - (2) tách phần ánh sáng do hoạt động kinh tế đêm khỏi ánh sáng nhà ở và đường;
   - (3) đưa lên ứng dụng web cho người dùng tra cứu và xuất dữ liệu.
4. **Tổng quan tài liệu** (bố cục b, 4 khối, mỗi khối: tác giả, năm, dữ liệu, phương pháp, điểm học được):
   - Cui và cộng sự (2021), *IEEE GRSL*:
     - chỉ số kinh tế đêm tổng hợp CNEI = cường độ NTL (NPP-VIIRS) kết hợp mật độ POI;
     - kiểm chứng bằng số liệu kinh doanh và thống kê; CNEI tương quan cao;
     - phương Nam cao hơn phương Bắc.
   - Lin và cộng sự (2022), *NTEVI*:
     - 44 chỉ tiêu cung–cầu, 6 tiểu ngành (ăn uống, mua sắm, giải trí, lưu trú, tham quan, thể thao);
     - dữ liệu giao dịch theo giờ, điện tiêu thụ ban đêm, Chiết Giang 2019–2020;
     - NTEVI tương quan chặt với chỉ số ánh sáng đêm.
   - Yan, Zou, Liu (2024), *Applied Sciences*:
     - POI kết hợp ảnh NTL không gian hóa kinh tế đêm vùng đồng bằng sông Dương Tử;
     - cấu trúc lõi–ngoại vi; chính sách và hạ tầng là nhân tố ảnh hưởng.
   - Wan và cộng sự (2024), *IJGI*:
     - hợp nhất NTL + POI + dữ liệu check-in (góc nhìn bên cung và bên cầu);
     - phương pháp hai bước tìm điểm nóng, phân cấp cụm kinh tế đêm.
5. **Khoảng trống và đóng góp** (bố cục c, 2 cột):
   - trái: các nghiên cứu chủ yếu ở Trung Quốc, cấp thành phố, cần dữ liệu giao dịch/check-in khó có ở Việt Nam;
   - phải: đề tài dùng dữ liệu mở (VIIRS, OSM, WorldPop), phủ 63 tỉnh, chuỗi dài,
     tách phần ánh sáng nền bằng mô hình phần dư thay vì cộng gộp chỉ số.
6. **Dữ liệu** (bảng gọn):

   | Nguồn | Giai đoạn | Độ phân giải |
   |---|---|---|
   | DMSP | 2004–2013 | 1 km, theo năm |
   | VIIRS | 2014–2025 | 500 m, theo tháng |
   | Điểm dịch vụ đêm OpenStreetMap | bộ "strict" | — |
   | Mật độ dân số WorldPop | 2020 | — |

   Ngoài ra: mạng đường, diện tích nhà ở, ranh giới GADM 4.1 (63 tỉnh trước sáp nhập), GRDP do cô cung cấp.
7. **Xử lý ánh sáng đêm**:
   - trừ nền (VIIRS 0,5 nW/cm²/sr; DMSP 0);
   - ngưỡng "sáng" (VIIRS 1,5; DMSP DN 5);
   - chỉ số SOL, mật độ, diện tích sáng;
   - hiệu chỉnh DMSP→VIIRS bằng hồi quy log–log trên năm chồng lấn 2013;
   - lưu ý mốc đổi vệ tinh F16→F18 năm 2010 không hiệu chỉnh được.
8. **Phương pháp NEI (1): ý tưởng**: NTL = L_nhà ở + L_đường + L_công nghiệp + L_kinh tế đêm + ε.
   Vẽ sơ đồ phân rã dạng thanh xếp chồng.
9. **Phương pháp NEI (2): các bước** (sơ đồ 4 bước có icon):
   - (1) lưới ô 500 m;
   - (2) OLS học ánh sáng nhà ở + đường trên ô "nhà ở thuần" theo mật độ dân, mật độ đường, diện tích nhà ở, loại ô sáng bất thường (Q3 + 3·IQR);
   - (3) phần dư out-of-fold > phân vị 95 ở ô có điểm dịch vụ đêm = L_NE, che vùng công nghiệp, cảng, sân bay, thanh long thắp đèn;
   - (4) NEI = 100 × L_NE / tổng ánh sáng theo ô, tính theo năm và theo tháng.
10. **So sánh với tài liệu**: bảng 3 cột "Cui 2021 / Wan 2024 / Đề tài" theo các dòng dữ liệu, cách kết hợp POI, đơn vị không gian, kiểm chứng.
11. **Ứng dụng VNGISDash**:
    - kiến trúc: FastAPI + SQLite + ảnh COG + frontend tĩnh;
    - chức năng: bản đồ nền ban đêm, chọn tỉnh, bảng chỉ số năm/tháng, màn kinh tế đêm, nút Export;
    - chèn ảnh chụp màn hình `[ẢNH CHỤP APP]`.
12. **Kết quả (1)**: bản đồ NEI 63 tỉnh năm gần nhất `[ẢNH BẢN ĐỒ]`, top 5 tỉnh `[ĐIỀN SỐ]`.
13. **Kết quả (2)**: chuỗi NEI 2014–2025 của 2–3 tỉnh tiêu biểu (Hà Nội, TP.HCM, Đà Nẵng) `[BIỂU ĐỒ]`; quan hệ ánh sáng–GRDP (β, R²) `[ĐIỀN SỐ]`.
14. **Hạn chế** (bố cục c):
    - POI là ảnh chụp hiện tại, không theo năm; dân số cố định năm 2020;
    - tỉnh nhỏ, tối thì NEI dao động mạnh; NEI tháng nhiễu hơn năm;
    - chưa kiểm chứng bằng số liệu doanh thu dịch vụ đêm.
15. **Hướng phát triển**:
    - mở rộng xuống cấp xã;
    - dân số theo năm;
    - thêm mô hình random forest;
    - kiểm chứng NEI bằng thống kê bán lẻ, du lịch (như Cui 2021, Lin 2022).
16. **Kết luận + Cảm ơn**: bố cục giống bìa, 3 ý chốt, dòng "Xin cảm ơn quý thầy cô — rất mong nhận góp ý".

## 3. Yêu cầu khác
- Trích nguồn ngắn ở chân slide tổng quan, ví dụ "Cui et al., 2021".
- Slide cuối có danh mục 4 tài liệu tham khảo theo APA.
- Ghi chú người nói (speaker notes) 3–4 câu cho mỗi slide.
- Xuất PPTX 16:9.

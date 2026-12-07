# Prompt dựng bộ slide báo cáo

Dán nguyên phần dưới đây (kèm 6 tệp PDF: 5 bài báo + mẫu thiết kế) vào công cụ làm slide.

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
Không có slide bối cảnh chung. Vào thẳng vấn đề: đề tài đo cái gì, trả lời câu hỏi khoa học nào.
Đặt mục tiêu theo cùng kiểu với các nghiên cứu tham khảo (nhận diện, đo lường, mô tả phân bố
không gian–thời gian, kiểm chứng), không theo kiểu "xây phần mềm".

1. **Bìa**:
   - tiêu đề "Nhận diện và đo lường kinh tế đêm cấp tỉnh ở Việt Nam từ ảnh ánh sáng ban đêm";
   - phụ đề: "Tách ánh sáng kinh tế đêm khỏi ánh sáng dân cư và đường giao thông, VIIRS 2014–2025";
   - tên sinh viên, giảng viên hướng dẫn, ngày báo cáo `[ĐIỀN]`.
2. **Vấn đề nghiên cứu** (bố cục c, câu dẫn một dòng):
   - "Ánh sáng ban đêm phản ánh tổng hoạt động con người, nhưng không phải mọi ánh sáng đều là kinh tế đêm."
   - Cột trái, vấn đề:
     - tổng ánh sáng đêm (NTL) gộp chung nhà ở, đường, công nghiệp và dịch vụ đêm;
     - dùng thẳng NTL làm thước đo kinh tế đêm sẽ thổi phồng vùng đông dân và vùng công nghiệp.
   - Cột phải, cách tiếp cận:
     - phân rã NTL thành các thành phần;
     - lấy phần vượt trội so với mức "nền dân cư–đường" tại nơi có dịch vụ đêm làm thước đo kinh tế đêm.
3. **Câu hỏi nghiên cứu** (bố cục b, 4 khối icon, mỗi khối một câu hỏi + một dòng cách trả lời):
   - **CH1. Nhận diện:**
     - câu hỏi: phần ánh sáng nào là kinh tế đêm?
     - cách trả lời: mô hình phần dư trên lưới 500 m, kết hợp điểm dịch vụ đêm (POI).
   - **CH2. Đo lường:**
     - câu hỏi: quy mô và tỷ trọng kinh tế đêm của từng tỉnh là bao nhiêu?
     - cách trả lời: chỉ số L_NE và NEI (%) cho 63 tỉnh.
   - **CH3. Phân bố không gian:**
     - câu hỏi: kinh tế đêm tập trung ở đâu, có cấu trúc lõi–ngoại vi không?
     - cách trả lời: so sánh như Yan 2024 và Ou 2024.
   - **CH4. Biến động thời gian:**
     - câu hỏi: kinh tế đêm thay đổi thế nào 2014–2025, theo năm và theo tháng (mùa vụ)?
     - kèm câu hỏi kiểm chứng: NEI có quan hệ với GRDP không?
4. **Tổng quan tài liệu (1)** (bố cục b, 4 khối; mỗi khối ghi mục đích khoa học, dữ liệu, phương pháp, phát hiện):
   - Cui và cộng sự (2021), *IEEE GRSL*:
     - mục đích: nhận diện và đánh giá kinh tế đêm Trung Quốc ở nhiều cấp;
     - phương pháp: chỉ số CNEI = cường độ NPP-VIIRS × mật độ POI;
     - kiểm chứng: số liệu kinh doanh;
     - phát hiện: phương Nam cao hơn phương Bắc, kết tụ cấp huyện mạnh hơn cấp thành phố.
   - Lin và cộng sự (2022), *NTEVI*:
     - mục đích: đo sức sống kinh tế đêm đa chiều;
     - dữ liệu và phương pháp: 44 chỉ tiêu cung–cầu, 6 tiểu ngành, giao dịch theo giờ và điện ban đêm (Chiết Giang 2019–2020);
     - phát hiện: NTEVI tương quan chặt với chỉ số ánh sáng đêm, nên ánh sáng đêm là đại diện hợp lệ.
   - Yan, Zou, Liu (2024), *Applied Sciences*:
     - mục đích: tìm mẫu hình không gian và nhân tố ảnh hưởng;
     - dữ liệu: POI + NTL, đồng bằng sông Dương Tử;
     - phát hiện: cấu trúc lõi–ngoại vi; chính sách, hạ tầng là nhân tố.
   - Wan và cộng sự (2024), *IJGI*:
     - mục đích: nhận diện phân cấp cụm kinh tế đêm;
     - phương pháp: hợp nhất NTL + POI + check-in, phát hiện điểm nóng hai bước.
5. **Tổng quan tài liệu (2)** + khoảng trống (bố cục c):
   - Ou và cộng sự (2024), *Applied Spatial Analysis and Policy*:
     - nội dung: góc quan sát của ảnh Black Marble ảnh hưởng độ chính xác nhận diện cụm kinh tế đêm;
     - phát hiện: ảnh gần thiên đỉnh (near-nadir) chính xác hơn, hạn chế "đơn vị chính xác giả".
   - Cột khoảng trống:
     - nghiên cứu tập trung ở Trung Quốc, cấp đô thị;
     - phụ thuộc dữ liệu giao dịch, check-in khó có ở Việt Nam;
     - đa số cộng gộp NTL với POI, chưa tách ánh sáng dân cư và đường;
     - chưa có chuỗi cấp tỉnh toàn quốc cho Việt Nam.
6. **Đóng góp của đề tài** (3 khối):
   - (1) phương pháp phân rã ánh sáng dựa trên phần dư, chỉ dùng dữ liệu mở;
   - (2) chuỗi NEI 63 tỉnh, 2014–2025, theo năm và theo tháng;
   - (3) công cụ web VNGISDash để tra cứu và xuất dữ liệu.
7. **Dữ liệu** (bảng gọn):

   | Nguồn | Giai đoạn | Độ phân giải / ghi chú |
   |---|---|---|
   | VIIRS | 2014–2025 | 500 m, theo tháng |
   | DMSP (chuỗi ánh sáng dài hạn) | 2004–2013 | 1 km, theo năm |
   | Điểm dịch vụ đêm OpenStreetMap | bộ "strict" | — |
   | Mật độ dân số WorldPop | 2020 | — |
   | Đường, nhà ở | — | — |
   | Ranh giới GADM 4.1 | — | 63 tỉnh |
   | GRDP | — | do cô cung cấp |

8. **Xử lý ánh sáng đêm**:
   - trừ nền (VIIRS 0,5 nW/cm²/sr);
   - ngưỡng pixel sáng (VIIRS 1,5; DMSP DN 5);
   - chỉ số tổng ánh sáng (SOL), mật độ ánh sáng, diện tích được chiếu sáng.
9. **Phương pháp NEI (1): mô hình phân rã**:
   - công thức: NTL = L_nhà ở + L_đường + L_công nghiệp + L_kinh tế đêm + ε;
   - minh họa: sơ đồ thanh xếp chồng.
10. **Phương pháp NEI (2): các bước** (sơ đồ 4 bước có icon):
    - (1) lưới ô 500 m;
    - (2) OLS học ánh sáng nhà ở + đường trên ô nhà ở thuần, theo mật độ dân, mật độ đường, diện tích nhà ở; loại ô sáng bất thường (Q3 + 3·IQR);
    - (3) L_NE = phần dư out-of-fold > phân vị 95 tại ô có điểm dịch vụ đêm; che công nghiệp, cảng, sân bay, thanh long thắp đèn;
    - (4) NEI = 100 × L_NE / tổng ánh sáng theo ô, tính theo năm và theo tháng.
11. **Đối chiếu phương pháp**: bảng 4 cột "Cui 2021 / Wan 2024 / Ou 2024 / Đề tài", các dòng:
    - mục đích;
    - dữ liệu;
    - cách dùng POI;
    - đơn vị không gian;
    - kiểm chứng.
12. **Kết quả CH1–CH2**: bản đồ NEI 63 tỉnh năm gần nhất `[ẢNH BẢN ĐỒ]`, top 5 tỉnh `[ĐIỀN SỐ]`.
13. **Kết quả CH3–CH4**:
    - chuỗi NEI 2014–2025 của Hà Nội, TP.HCM, Đà Nẵng `[BIỂU ĐỒ]`;
    - dao động theo tháng `[BIỂU ĐỒ]`;
    - quan hệ ánh sáng–GRDP (β, R²) `[ĐIỀN SỐ]`.
14. **Công cụ VNGISDash**: ảnh chụp màn hình `[ẢNH CHỤP APP]`; bản đồ ban đêm, chọn tỉnh, bảng chỉ số, Export.
15. **Hạn chế và hướng tiếp theo** (bố cục c):
    - Cột hạn chế:
      - POI là ảnh chụp hiện tại; dân số cố định năm 2020;
      - tỉnh nhỏ, tối thì dao động mạnh; NEI theo tháng nhiễu;
      - chưa xét góc quan sát (Ou 2024).
    - Cột hướng tiếp theo:
      - mở rộng xuống cấp xã;
      - dùng ảnh gần thiên đỉnh;
      - kiểm chứng bằng thống kê bán lẻ, du lịch (như Cui 2021, Lin 2022).
16. **Kết luận + Cảm ơn**: bố cục giống bìa, 3 ý trả lời ngắn cho các câu hỏi nghiên cứu, dòng "Xin cảm ơn quý thầy cô — rất mong nhận góp ý".

## 3. Yêu cầu khác
- Trích nguồn ngắn ở chân slide tổng quan, ví dụ "Cui et al., 2021".
- Slide cuối có danh mục 5 tài liệu tham khảo theo APA.
- Ghi chú người nói (speaker notes) 3–4 câu cho mỗi slide.
- Xuất PPTX 16:9.

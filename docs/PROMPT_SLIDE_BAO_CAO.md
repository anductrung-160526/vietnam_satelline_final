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
Không có slide bối cảnh chung. Vào thẳng vấn đề, và diễn đạt đề tài bằng chính ngôn ngữ mục đích
của các bài tham khảo: **nhận diện (identify) – đánh giá/đo lường (evaluate/measure) – mẫu hình
không gian (spatial pattern) – kiểm chứng (validate) – cơ sở cho quy hoạch, chính sách**.
Mỗi mục tiêu của đề tài phải chỉ rõ đang nối tiếp bài nào.

1. **Bìa**:
   - tiêu đề "Nhận diện và đánh giá kinh tế đêm cấp tỉnh ở Việt Nam từ ảnh ánh sáng ban đêm và dữ liệu POI";
   - phụ đề: "Bộ chỉ số kinh tế đêm (NEI) 63 tỉnh, VIIRS 2014–2025";
   - tên sinh viên, giảng viên hướng dẫn, ngày báo cáo `[ĐIỀN]`.
2. **Vấn đề khoa học** (bố cục c). Câu dẫn: "Ánh sáng đêm phản ánh cường độ hoạt động ban đêm,
   nhưng không tự phân biệt được đâu là kinh tế đêm."
   - Cột trái, hai giới hạn đã được các nghiên cứu chỉ ra:
     - ánh sáng đêm không tránh được ảnh hưởng của đèn đường, sân bay, nhà máy, nên ước lượng kinh tế đêm bị sai lệch (Cui et al., 2021);
     - POI cho biết vị trí cơ sở kinh doanh đêm nhưng không cho biết cường độ hoạt động (Cui et al., 2021);
     - nhận diện bằng một nguồn dữ liệu đơn lẻ thì kém tin cậy (Wan et al., 2024);
     - bản thân ảnh vệ tinh có thể tạo "đơn vị chính xác giả" (Ou et al., 2024).
   - Cột phải, hướng giải quyết của đề tài:
     - kết hợp ánh sáng đêm (cường độ) với POI (vị trí);
     - không cộng gộp hai nguồn mà **tách bỏ** phần ánh sáng dân cư, đường, công nghiệp, sân bay, cảng trước khi đo kinh tế đêm.
3. **Mục tiêu và câu hỏi nghiên cứu** (bố cục b, 4 khối icon; mỗi khối ghi câu hỏi + bài tham khảo cùng hướng):
   - **Mục tiêu tổng quát:** nhận diện và đánh giá kinh tế đêm Việt Nam ở cấp tỉnh từ dữ liệu đa nguồn, tạo bộ dữ liệu chỉ số kinh tế đêm làm cơ sở tham khảo cho quy hoạch và chính sách (cùng mục tiêu với Cui et al., 2021 cho Trung Quốc).
   - **CH1. Nhận diện:**
     - câu hỏi: phần ánh sáng đêm nào thực sự do hoạt động kinh tế đêm tạo ra?
     - cùng hướng: Cui 2021, Wan 2024.
   - **CH2. Đo lường:**
     - câu hỏi: xây dựng chỉ số nào để đo quy mô và mức độ kinh tế đêm của từng tỉnh?
     - cùng hướng: CNEI của Cui 2021, NTEVI của Lin 2022.
   - **CH3. Mẫu hình không gian:**
     - câu hỏi: kinh tế đêm phân bố thế nào giữa 63 tỉnh, có cấu trúc lõi–ngoại vi và khác biệt Bắc–Nam không?
     - cùng hướng: Yan 2024, Ou 2024, Cui 2021.
   - **CH4. Biến động và kiểm chứng:**
     - câu hỏi: kinh tế đêm biến động thế nào theo thời gian (năm, tháng), và chỉ số có phù hợp với số liệu kinh tế (GRDP) không?
     - cùng hướng: Lin 2022 kiểm chứng với chỉ số kinh tế; Cui 2021 kiểm chứng với số liệu thống kê.
4. **Tổng quan tài liệu** (bố cục b, 4 khối; mỗi khối ghi **mục đích – dữ liệu – phương pháp – phát hiện**, trích đúng mục đích tác giả tự nêu):
   - Cui và cộng sự (2021), *IEEE GRSL*:
     - mục đích: "nhận diện và đánh giá kinh tế đêm Trung Quốc từ nhiều góc độ", tạo bộ dữ liệu chỉ số kinh tế đêm;
     - phương pháp: chỉ số CNEI kết hợp NPP-VIIRS với POI, kiểm chứng bằng báo cáo kinh doanh và thống kê;
     - phát hiện: miền Nam cao hơn miền Bắc; kết tụ cấp huyện mạnh hơn cấp thành phố.
   - Lin và cộng sự (2022):
     - mục đích: xây chỉ số sức sống kinh tế đêm đa chiều (NTEVI) cho Chiết Giang, 11 thành phố, 90 huyện;
     - dữ liệu: 44 chỉ tiêu cung–cầu, 6 tiểu ngành; giao dịch theo giờ, điện ban đêm;
     - phát hiện: NTEVI tương quan chặt với chỉ số ánh sáng đêm và chỉ số kinh tế, giúp nhận ra khác biệt vùng và thời gian (COVID-19).
   - Yan, Zou, Liu (2024), *Applied Sciences*:
     - mục đích: tìm mẫu hình không gian và cơ chế ảnh hưởng của kinh tế đêm, làm tham chiếu cho quy hoạch vùng;
     - dữ liệu: POI + ánh sáng đêm, đồng bằng sông Dương Tử;
     - phát hiện: cấu trúc lõi–ngoại vi, chồng khớp với hệ thống đô thị hành chính.
   - Wan và cộng sự (2024), *IJGI*:
     - mục đích: nhận diện định lượng cấp bậc và ranh giới cụm kinh tế đêm;
     - phương pháp: hợp nhất ánh sáng đêm + POI + check-in (bên cung và bên cầu), phát hiện điểm nóng hai bước (Getis-Ord Gi*);
     - đóng góp: khắc phục giới hạn của dữ liệu đơn nguồn.
5. **Tổng quan (tiếp) và khoảng trống** (bố cục c):
   - Cột trái, Ou và cộng sự (2024), *Applied Spatial Analysis and Policy*:
     - mục đích: đánh giá ảnh hưởng của góc quan sát vệ tinh tới độ chính xác nhận diện cụm kinh tế đêm (Black Marble + POI, Thượng Hải);
     - phát hiện: ảnh gần thiên đỉnh chính xác nhất; cấu trúc tâm–ngoại vi.
   - Cột phải, khoảng trống:
     - các nghiên cứu đều ở Trung Quốc, cấp đô thị hoặc vùng;
     - dữ liệu giao dịch, check-in khó tiếp cận ở Việt Nam;
     - cách kết hợp NTL–POI phổ biến là cộng gộp hoặc nhân chỉ số, chưa loại trực tiếp ánh sáng dân cư–đường mà Cui 2021 đã nêu là nguồn sai lệch;
     - chưa có bộ chỉ số kinh tế đêm cấp tỉnh, chuỗi nhiều năm cho Việt Nam.
6. **Đóng góp của đề tài** (3 khối, viết theo cách Wan 2024 liệt kê đóng góp):
   - (1) **Phương pháp:**
     - nhận diện kinh tế đêm bằng mô hình phần dư;
     - ánh sáng dân cư và đường được mô hình hóa rồi loại ra;
     - công nghiệp, cảng, sân bay bị che;
     - chỉ dùng dữ liệu mở (VIIRS, OpenStreetMap, WorldPop).
   - (2) **Dữ liệu:** bộ chỉ số kinh tế đêm 63 tỉnh, 2014–2025, theo năm và theo tháng, như bộ dữ liệu CNEI của Cui 2021.
   - (3) **Ứng dụng:** công cụ web VNGISDash giúp tra cứu và xuất dữ liệu, làm cơ sở tham khảo cho quy hoạch và chính sách.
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
16. **Kết luận + Cảm ơn**: bố cục giống bìa. Trả lời ngắn từng câu hỏi CH1–CH4; mỗi câu kèm
    một câu so sánh với phát hiện của bài tham khảo tương ứng (ví dụ: có/không thấy cấu trúc lõi–ngoại vi
    như Yan 2024), số liệu để `[ĐIỀN]`; dòng "Xin cảm ơn quý thầy cô — rất mong nhận góp ý".

## 3. Yêu cầu khác
- Trích nguồn ngắn ở chân slide tổng quan, ví dụ "Cui et al., 2021".
- Slide cuối có danh mục 5 tài liệu tham khảo theo APA.
- Ghi chú người nói (speaker notes) 3–4 câu cho mỗi slide.
- Xuất PPTX 16:9.

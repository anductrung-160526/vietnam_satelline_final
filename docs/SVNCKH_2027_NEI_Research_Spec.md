# SVNCKH 2027 — Đề cương kỹ thuật và đặc tả triển khai NEI từ VIIRS tại Việt Nam

**Tên đề tài làm việc (chưa chốt):** Đo lường ánh sáng gắn với kinh tế đêm tại Việt Nam bằng dữ liệu vệ tinh VIIRS và phân rã nguồn sáng đa nguồn, 2020–2024.

**Working title:** Measuring Nighttime Economy–Associated Lights in Vietnam: A Multisource, Constrained Temporal Unmixing Approach Using VIIRS.

**Ngày tổng hợp:** 28/12/2026.  
**Phiên bản:** 1.0 — đặc tả nghiên cứu, chưa phải kết quả thực nghiệm.  
**Đối tượng sử dụng:** Nhóm SVNCKH 2027 và coding/research agent được cung cấp repo và các dữ liệu hiện có.  
**Ngôn ngữ triển khai:** Ưu tiên tiếp tục stack sẵn có trong repo. Tên biến, đường dẫn và tên hàm tiếng Anh; tài liệu nghiên cứu tiếng Việt hoặc tiếng Anh tùy đầu ra.

---

## 0. Hướng dẫn đọc và thực thi cho agent

### 0.1. Phân biệt trạng thái

- **[VERIFIED]**: đã đọc nguồn hoặc trực tiếp kiểm tra dữ liệu; không đồng nghĩa đã xử lý toàn bộ.
- **[PROPOSED]**: thiết kế/giả định đề xuất, cần thử nghiệm.
- **[TO VERIFY]**: cần kiểm tra trong repo, tải dữ liệu, đối chiếu nguồn, hoặc xin ý kiến nhóm.
- **[OPTIONAL]**: bổ sung nếu có dữ liệu/nguồn lực; không chặn baseline.

### 0.2. Nguyên tắc trước khi bắt đầu

1. Đọc toàn bộ file này, README, AGENTS.md, cấu hình, scripts/notebooks, manifest dữ liệu và báo cáo đã có của repo. Xem git status; bảo toàn thay đổi của người dùng. **Repo chưa được cung cấp tên/đường dẫn trong lần lập đặc tả này**, do đó không giả định cấu trúc hay dữ liệu đã có.
2. Kiểm kê file thực tế: nguồn, năm/tháng, phạm vi, CRS, độ phân giải, band/cột, đơn vị, nodata, QA, giấy phép, checksum nếu có. Đối chiếu với các yêu cầu ở mục 5. Không tải lại dữ liệu đã đủ, không ghi đè raw, không xóa hoặc đổi cấu trúc repo tùy tiện. Không commit/push nếu chưa được yêu cầu.
3. Tạo báo cáo gap dữ liệu trước khi viết pipeline: `AVAILABLE / PARTIAL / MISSING / INCOMPATIBLE / NOT_VERIFIED`. Ghi rõ dữ liệu nào thực sự đọc được, dữ liệu nào chỉ có link, dữ liệu nào cần quyền truy cập.
4. Ưu tiên **pilot năm 2024 tại Hà Nội**, không triển khai toàn quốc hoặc Deep Learning ngay. Chỉ mở rộng sau khi kiểm tra nhận dạng nguồn sáng và kiểm định ngoài mẫu.
5. Không đánh đồng dữ liệu thiếu với số 0, POI không có với không có cơ sở, hoặc ngày cập nhật OSM với ngày mở cửa. Không tự tạo số liệu thực nghiệm.
6. Các ngưỡng, tham số, seed, phân nhóm, ngày snapshot, bộ lọc QA phải nằm trong cấu hình và được log. Không tối ưu trên tập kiểm định cuối cùng.
7. Dữ liệu đo được và dữ liệu ước tính phải được lưu riêng, có đơn vị, nguồn gốc và giới hạn diễn giải. Không tuyên bố "tách chính xác ánh sáng kinh tế" nếu chưa có ground truth phù hợp.
8. Tất cả đường dẫn thư mục và tên module ở đây là **gợi ý**, không phải xác nhận các file đó đang tồn tại. Dùng quy ước tương thích của repo nếu có.

### 0.3. Nhiệm vụ ưu tiên ngay sau khi agent nhận spec

- [ ] Audit repo và các dữ liệu hiện có; lập manifest (mục 10.2).
- [ ] Kiểm tra có đủ VIIRS monthly 2024, QA, ranh giới Hà Nội cố định, OSM cùng năm, lớp xây dựng hay chưa.
- [ ] Xây dựng bảng mapping dữ liệu đang có → dữ liệu cần bổ sung; báo cáo chi phí/lưu trữ/quyền truy cập.
- [ ] Đọc/kiểm tra các bài nền tảng và đối chiếu mã nguồn nếu tác giả công bố; không dựng phương trình từ abstract.
- [ ] Thực hiện M0/M1/M2/M3 theo thứ tự, kiểm tra từng cổng nghiệm thu.
- [ ] Chỉ thử POI-assisted model M4 khi baseline có khả năng nhận dạng và có thông tin nhãn đủ tốt.
- [ ] Lưu kết quả, metadata, báo cáo kiểm định và giới hạn; đề xuất quyết định mở rộng.

---

## 1. Mục tiêu, câu hỏi nghiên cứu, phạm vi

### 1.1. Vấn đề nghiên cứu

VIIRS Day/Night Band quan sát bức xạ ánh sáng ban đêm tổng hợp. Một pixel có thể bao gồm nhiều nguồn: cơ sở kinh doanh, nhà ở, đường giao thông, công nghiệp, bệnh viện/cơ quan công cộng, biển quảng cáo, ánh sáng an ninh, nguồn ngoài pixel và nguồn khác. Dùng NTL tổng thể làm proxy kinh tế đêm có thể gây sai lệch vì các nguồn đó không cùng phản ánh hoạt động tiêu dùng ban đêm.

Bài toán của nhóm không chỉ là tìm **nơi kinh tế đêm tập trung** hoặc cộng gộp POI và NTL vào một chỉ số. Bài toán trọng tâm là **ước lượng riêng phần bức xạ ánh sáng gắn với các chức năng kinh tế đêm** từ tổng bức xạ quan sát, với độ bất định và kiểm định độc lập.

### 1.2. Phạm vi kinh tế đêm chính

Theo cách vận hành hóa sáu phân ngành của Lin et al. (2022), nghiên cứu tập trung kinh tế đêm theo **nghĩa hẹp hướng tiêu dùng – dịch vụ – du lịch**:

| Nhóm | Ví dụ tại Việt Nam |
|---|---|
| Catering | Nhà hàng, quán ăn, quán cà phê, dịch vụ ăn uống |
| Shopping | Cửa hàng bán lẻ, siêu thị, trung tâm thương mại, chợ phục vụ tiêu dùng |
| Recreation | Bar, pub, karaoke, rạp chiếu phim, vui chơi giải trí |
| Accommodation | Khách sạn, nhà nghỉ, hostel, cơ sở lưu trú |
| Touring | Điểm tham quan, không gian du lịch, hoạt động tham quan đêm có chức năng dịch vụ |
| Fitness | Cơ sở thể thao, gym, sân thể thao phục vụ tiêu dùng |

**Chú ý:** Tham quan và thể thao có thể thuộc đất dịch vụ công, không mặc nhiên là thương mại; cần thông tin chức năng/hoạt động cụ thể. Sáu nhóm dùng để định nghĩa phạm vi và tạo đặc trưng POI, **không bắt buộc phân rã riêng sáu cường độ sáng** từ VIIRS. Một POI có thể thuộc nhiều nhóm; cần quy tắc phân loại nhất quán, tránh đếm trùng.

Công nghiệp, logistics, vận tải và dịch vụ khác có thể là hoạt động kinh tế theo nghĩa rộng nhưng nằm ngoài chỉ số chính nói trên. Giữ lớp công nghiệp riêng; có thể xây chỉ số mở rộng NEL_broad = NEL_narrow + ánh sáng sản xuất/logistics theo mục tiêu nghiên cứu riêng, không nhầm với NEI chính. Không tự động cộng tất cả ánh sáng giao thông. Chiếu sáng sinh hoạt, đường phố công cộng, an ninh, chiếu sáng thụ động và nguồn khác không được mặc định là kinh tế đêm.

### 1.3. Định nghĩa vận hành và giới hạn quan sát

- **NTL**: bức xạ quan sát toàn pixel, đơn vị thường nW cm⁻² sr⁻¹.
- **L_NE / NEL**: thành phần bức xạ ước tính gắn với các chức năng kinh tế đêm theo nghĩa hẹp ở thời điểm vệ tinh quan sát.
- **NEI**: chỉ số kinh tế đêm được xây dựng từ L_NE; có thể là radiance gốc hoặc chuẩn hóa nhất quán; trong báo cáo cần nêu chính xác định nghĩa và đơn vị. Không gọi CNEI của Cui là thành phần radiance.
- **L_COM**: ánh sáng gắn với chức năng thương mại nói chung; không đồng nhất L_NE. Có thể bao gồm văn phòng, cửa hàng không hoạt động, bảng hiệu, an ninh.
- **NEI_active** (OPTIONAL): proxy phần ánh sáng liên quan đến hoạt động kinh doanh thực sự xảy ra, cần dữ liệu giờ hoạt động/kiểm định độc lập. Không phải đại lượng quan sát trực tiếp.

Khung kinh tế đêm trong tài liệu kinh tế thường 18:00–06:00. Suomi NPP VIIRS có giờ qua xích đạo ban đêm danh nghĩa khoảng 01:30 giờ mặt trời địa phương (giờ qua cụ thể thay đổi theo vị trí/ngày); không có chuỗi quan sát mọi giờ tối. Vì vậy kết quả chính mô tả **late-night economy-associated light**, không đo toàn bộ kinh tế đêm 18h–6h, doanh thu, lượng khách, giờ lao động hoặc ánh sáng từ giao dịch kinh tế một cách trực tiếp.

**Định nghĩa đề xuất:** Ánh sáng gắn với kinh tế đêm là phần bức xạ ánh sáng nhân tạo quan sát được vào đêm muộn, được mô hình ước lượng là liên quan đến các hoạt động/phân ngành tiêu dùng, dịch vụ và du lịch trên cơ sở thông tin chức năng không gian và đặc trưng biến động theo thời gian, sau khi kiểm soát nhiễu nền và nguồn phát không thuộc phạm vi nghiên cứu.

### 1.4. Câu hỏi nghiên cứu [PROPOSED]

- RQ1: Có thể nhận dạng và ước lượng thành phần ánh sáng kinh tế đêm từ VIIRS bằng dữ liệu mở tại Việt Nam với độ tin cậy nào?
- RQ2: Phương pháp tích hợp hiệu chỉnh nền, phân rã theo chuỗi thời gian và thông tin POI/chức năng đất cải thiện kết quả so với NTL nguyên bản, chỉ số CNEI và POTLUM nguyên bản thế nào?
- RQ3: Cấu trúc không gian và diễn biến ánh sáng gắn với kinh tế đêm tại Việt Nam giai đoạn 2020–2024 khác với NTL tổng thể ra sao?
- RQ4: Chỉ số có phản ánh biến động độc lập của hoạt động thương mại/dịch vụ (giãn cách, mở cửa, phục hồi) tốt hơn benchmark không?

Giả thuyết kiểm định (chưa có kết quả): thành phần L_NE có dấu hiệu phân biệt được vùng giàu chức năng kinh tế đêm và vùng dân cư/công nghiệp; có thể phản ánh tương đối tốt hơn biến động hoạt động dịch vụ trong các cú sốc đã xác minh. Không đặt giả thuyết rằng mọi đèn ở khu kinh doanh đều là ánh sáng kinh tế, hoặc mọi khu dân cư đều không kinh doanh.

### 1.5. Không gian, thời gian, đơn vị phân tích

- Pilot: Hà Nội năm 2024; sau đó TP.HCM và Bình Dương theo ranh giới trước sắp xếp năm 2025 (đa dạng thương mại, công nghiệp, pha trộn đô thị); mở rộng Đà Nẵng/Hải Phòng nếu cần kiểm định chuyển giao.
- Nghiên cứu chính: 2020–2024, 5 năm, 60 tháng theo lịch. Nếu đủ QA, khai thác daily bổ sung (1.827 ngày theo lịch, không phải số quan sát hợp lệ).
- Cấp gốc: lưới VIIRS 15 arc-sec (~500 m danh nghĩa; kích thước/diện tích thực theo vĩ độ). Giữ grid gốc hoặc một lưới chuẩn đã thống nhất, không tăng độ phân giải giả. 
- Cấp tổng hợp: quận/huyện/tỉnh thành hoặc vùng nghiên cứu với ranh giới cố định nhất quán (ưu tiên 63 tỉnh/thành theo địa giới 2024). Không trộn ranh giới sau sắp xếp năm 2025 với chuỗi cũ.
- Phạm vi mở rộng toàn quốc là **có điều kiện**, không bắt buộc. Các khu vực thiếu dữ liệu/không nhận dạng được nguồn sáng phải được gắn cờ, không ngoại suy tùy tiện.
- Bối cảnh chính sách: Quyết định 1129/QĐ-TTg ngày 27/07/2020 [P1]; có thể dùng làm bối cảnh, không coi chính sách là treatment nhân quả đồng nhất nếu không có thiết kế và dữ liệu triển khai.

---

## 2. Cơ sở học thuật và bài học phương pháp

| Nghiên cứu | Phương pháp/đối tượng | Vai trò của dữ liệu bổ trợ | Đã tách nguồn sáng? | Vai trò cho đề tài |
|---|---|---|---|---|
| Lin et al. (2022) [R1] | NTEVI 44 biến cung/cầu, sáu phân ngành, Chiết Giang 2019–2020 | Giao dịch trực tuyến theo giờ, điện đêm, thống kê; NTL dùng đối chiếu | Không | Định nghĩa phạm vi kinh tế đêm, validation kinh tế |
| Cui et al. (2021) [R2] | CNEI tích hợp HSI (VIIRS+NDVI), mật độ POI, cost distance; 2018, Trung Quốc | POI và chức năng đất phục vụ tổng hợp/mask đô thị | Không | Benchmark composite NEI |
| Zhang et al. (2022) [R3] | NTL là proxy nighttime vitality; MGWR giải thích đa dạng đô thị, so sánh tuần lễ và không lễ ở Thâm Quyến | Giao thông công cộng, taxi, POI | Không | Tham khảo kiểm định đa nguồn/biến động thời gian |
| Wan et al. (2024) [R4] | QPW, hotspot, Getis-Ord Gi*, phân cấp cụm ở Tây An | QMX-1 25 m, Gaode POI, Weibo check-in | Không | Benchmark tư tưởng nhận diện cụm/kiểm định vị trí |
| Ren et al. (2020) [R5] | POTLUM, 12 ảnh VIIRS tháng 2018, mẫu polygon thuần, năm nhóm chức năng | EULUC-China 2018 và khảo sát thực địa | Có, theo chức năng đất, không kiểm chứng trực tiếp mọi nguồn | Phương pháp phân rã nền tảng |
| Liu et al. (2026) [R6] | LNV sau hiệu chỉnh nền UAR, chuẩn hóa, Thành Đô 2018–2024 | CLCD; POI dùng kiểm định, không trực tiếp tạo LNV | Chỉ giảm nền, không tách riêng dân cư/thương mại | Hiệu chỉnh nền và benchmark LNV |
| Li et al. (2014) [R7] | Unmixing theo loại sử dụng đất, có ràng buộc không âm theo thảo luận của Ren | Land use | Có | Đọc toàn văn trước khi tuyên bố tính mới về ràng buộc |
| Chen et al. (2019) [R8] | Liên hệ mùa vụ giữa VIIRS và hoạt động ở Thượng Hải | POI, Random Forest theo Ren | Đánh giá đóng góp qua mô hình; không mặc nhiên là bức xạ vật lý | Đọc toàn văn để định vị phần POI+ML |
| Ma (2018) [R9] | Liên hệ pixel NTL với đặc trưng sử dụng đất | Lớp phủ/chức năng đất | Liên hệ, cần đọc kỹ cách ước lượng | Tham khảo thêm |

Tình trạng đọc: đã đọc toàn văn Lin, Zhang, Liu, Ren từ PDF được cung cấp; Cui từ bản toàn văn tác giả chia sẻ và Wan từ bài báo open access. R7–R9 mới được nhận diện từ tài liệu/thảo luận của Ren, cần đọc toàn văn trước khi chốt claim. Đây chưa phải systematic review, đặc biệt chưa phủ đầy đủ nghiên cứu tiếng Trung và công bố gần đây.

### 2.1. Cui — benchmark không nên nhầm là phân rã

CNEI_i = [∏_(j=1..3)(a_ij + 1)]^(1/3), với a_ij là ba thành phần chuẩn hóa: HSI, KDE POI, POI cost distance. Tác giả dùng mask NTL 2015, xử lý ngoại lai/âm, NDVI và mask vùng đô thị; không tách radiance từng nguồn. Kết quả CNEI tương quan với tổng doanh số bán lẻ 2017 ở 254 thành phố (R² = 0,76) so với CNEI 2018, kiểm chứng mức tiêu dùng tổng quát chứ không phải tỷ phần ánh sáng hay giao dịch riêng lúc đêm. Nếu tái lập cần đọc nguyên phương trình HSI, quy tắc chuẩn hóa/cost distance; nếu thiếu chi tiết gắn nhãn `CNEI-inspired` chứ không tuyên bố replication chính xác.

### 2.2. Wan — nhận diện cụm không phải nguồn sáng

QPW_i = 0.3 QMX'_i + 0.3 POI'_i + 0.4 WB'_i. Ảnh QMX-1 25 m ngày 09/04/2022, POI 11/2022, check-in dữ liệu theo tuần được chọn trong tháng 6/2022 theo bài, lọc 18h–6h. Chuẩn hóa Min-Max, KDE (bandwidth 500 m), hotspot và Getis-Ord Gi*, phân cấp cụm. 34 địa điểm trong 7 cụm chính thức đều nằm trong vùng nhận diện; đây là validation vị trí, không có tỷ lệ false positive hay độ chính xác phân rã radiance. Không có dữ liệu check-in lịch sử tương đương ở Việt Nam đã xác nhận; không đặt QPW nguyên bản làm điều kiện bắt buộc.

### 2.3. Ren — POTLUM và hạn chế chính

Năm nhóm nguồn: Residential, Commercial, Industrial, Transportation, Public management/service. Chọn các polygon khảo sát thực địa (original/refined parcels), lấy trung bình NTL theo từng tháng trong cùng nhóm để tạo endmember. Công thức gốc (mục 3.1):

```text
F = N E^+  (dùng pseudoinverse khi triển khai; bài viết ký hiệu E^-1)
N: số pixel × 12 tháng
E: 5 nhóm × 12 tháng
F: số pixel × 5 hệ số
N_hat = F E
```

Không ràng buộc không âm hoặc tổng hệ số khi giải. Hệ số F có thể âm hoặc > 1, và không tự động là tỷ phần radiance: lượng sáng do nhóm k ước tính tại tháng m = F_ik * E_km (khi hệ số phù hợp).

| Mẫu tinh lọc (5 nhóm), bảng 3–4 | Thượng Hải | Cù Châu |
|---|---:|---:|
| rRMSE tái tạo | 3,38% | 1,04% |
| PPI tổng thể (PPOA) | 54,48% | 64,09% |
| SSI tổng thể (SSOA) | 96,53% | 99,55% |
| PPI riêng Commercial | 57,88% | 30,04% |

PPI là tỷ lệ hệ số trong [0,1]; SSI là tỷ lệ pixel có tổng hệ số trong [0,1]. rRMSE thấp không chứng minh chính xác từng thành phần vật lý. Tinh lọc mẫu làm tăng PPI, nhưng ở Cù Châu rRMSE của điểm ngẫu nhiên 0,71% nhỏ hơn polygon tinh lọc 1,04%; không khẳng định mọi chỉ tiêu cùng cải thiện. Sự tương đồng giữa chuỗi nguồn, thiếu nguồn, khác biệt vùng và độ thuần mẫu là vấn đề then chốt. PPI/SSI không còn là thước đo độc lập nếu chính các điều kiện này đã bị ép trong mô hình.

### 2.4. Liu — hiệu chỉnh UAR

CLCD 30 m → mask built-up, resample 10 m để tính UAR theo pixel 500 m. Dùng nhóm UAR ≤ 0,2 làm tham chiếu nền, trừ mức nền trung bình khỏi NTL nhóm xây dựng, clip âm về 0, min-max chung giai đoạn 2018–2024. Ở quận/huyện, tổng NTL đã hiệu chỉnh chia diện tích built-up trước chuẩn hóa.

LNV còn bao gồm đèn đường, đèn an ninh, công nghiệp, dân cư; POI kiểm định tương quan, không tham gia trực tiếp công thức. Pearson 0,306–0,395; Spearman 0,407–0,506. Không diễn giải LNV như cường độ ánh sáng kinh tế riêng. Đọc phương trình và mục 2.3.4–2.3.7 (trang 6–9), cũng như giới hạn trang 20.

---

## 3. Khoảng trống, đóng góp và giới hạn tuyên bố

### 3.1. Khoảng trống có cơ sở từ các bài đã đọc

1. **Composite vs source decomposition:** Cui/Wan tổng hợp dữ liệu, chưa ước lượng riêng phần radiance gắn với kinh tế đêm.
2. **Land use vs economic activity:** Ren phân rã nguồn theo chức năng đất, chưa vận hành hóa riêng phạm vi sáu ngành dịch vụ/tiêu dùng/du lịch; commercial rộng hơn kinh tế đêm.
3. **Data-scarce mixed-use setting:** Việt Nam thiếu bản đồ chức năng sử dụng đất chi tiết, hoàn chỉnh, liên tục toàn quốc 2020–2024. Cần thiết kế linh hoạt dùng dữ liệu mở không đầy đủ, đặc biệt POI và anchor samples.
4. **Activity attribution:** Ánh sáng cơ sở đang hoạt động không đồng nhất chiếu sáng an ninh/trang trí/biển hiệu khi đóng cửa. Tầng phân biệt hoạt động có tiềm năng, nhưng khó nhận dạng nếu không có dữ liệu phù hợp.
5. **Validation:** Cần đánh giá riêng khả năng phân rã nguồn, độ bất định, khả năng chuyển giao và phản ứng trước biến động kinh tế, thay vì chỉ dùng correlation/rRMSE tổng NTL.

### 3.2. Đóng góp dự kiến

- Khung kết hợp phạm vi kinh tế đêm (Lin), hiệu chỉnh nền (Liu), temporal unmixing (Ren), ràng buộc và thông tin POI lịch sử.
- Định lượng phần radiance gắn với chức năng kinh tế đêm bằng đơn vị vật lý còn giữ được, không chỉ composite score; tách nguồn chưa chắc chắn.
- Kiểm tra độ phủ dữ liệu OSM/Dynamic World, nhạy cảm theo năm, đánh giá chuyên biệt các nguồn và kiểm định ngoài mẫu ở Việt Nam.
- Bản đồ/chỉ số 2020–2024 và phân tích cú sốc COVID nếu dữ liệu và nhận dạng đạt yêu cầu.

**Không được tuyên bố:** "nghiên cứu đầu tiên dùng NTL+POI", "đầu tiên phân rã ánh sáng", "đầu tiên dùng NNLS", "chiết tách chính xác mọi ánh sáng hoạt động kinh tế", "nghiên cứu đầu tiên tại Việt Nam/thế giới" khi chưa hoàn tất rà soát có hệ thống. Li (2014) và Ren (2020) đã nghiên cứu unmixing; Chen (2019) đã kết hợp POI và phương pháp ML theo mô tả của Ren. Li et al. (2024) [R10] phân tích nighttime economy–housing separation bằng dữ liệu điện thoại, khác bài toán phân rã radiance. Tính mới là **giả thuyết đóng góp cần chứng minh**, không phải kết quả sẵn.

---

## 4. Khung phương pháp chính (proposed)

Tên làm việc: **POI-Assisted Constrained Temporal Linear Unmixing (CPA-TLU)**. Đây là tên đề xuất, không phải tên thuật toán đã được công bố. Phân biệt:

- **Tầng 0:** hiệu chỉnh ảnh/ánh sáng nền, căn chỉnh lưới, kiểm soát chất lượng.
- **Tầng 1:** phân rã nguồn sáng theo chức năng không gian, với mục tiêu L_NE_candidate (ước tính ánh sáng của chức năng kinh tế đêm).
- **Tầng 2 [OPTIONAL]:** phân biệt nguồn gắn với hoạt động thực tế và ánh sáng thụ động bằng thông tin giờ hoạt động và dữ liệu độc lập. Không bắt buộc để hoàn thành baseline.

```mermaid
flowchart TD
    A[VIIRS Monthly 2020-2024 + QA] --> C[Grid chuẩn và hiệu chỉnh nền]
    B[Dynamic World - built-up] --> C
    D[OSM lịch sử: POI, Land use, Roads, Buildings] --> E[Đặc trưng không gian và anchor samples]
    F[WorldPop + validation labels] --> E
    C --> G[Endmember theo nguồn và thời gian]
    E --> G
    G --> H[POTLUM và constrained unmixing]
    E --> H
    H --> I[L_NE candidate + RES + IND + TRA + PUB + Unresolved]
    I --> J[Kiểm định và báo cáo độ bất định]
    J --> K[NEI theo pixel, năm, địa phương]
    I -. nếu đủ dữ liệu giờ hoạt động .-> L[Activity attribution - tùy chọn]
```

Mô hình khái niệm (đối với radiance quan sát, không phải công suất phát vật lý):

```text
L_obs ≈ B + L_NE + L_RES + L_IND + L_TRA + L_PUB + L_OTHER + error
L_corr = max(0, L_obs - B_est)
L_NE ⊆ phần phát sáng liên quan tới chức năng thương mại/dịch vụ nghiên cứu
```

Các nguồn thành phần chỉ được ước lượng; ánh sáng lan tỏa, góc nhìn, mây, vật liệu, khác biệt phổ và LED khiến tính tuyến tính là xấp xỉ, không đảm bảo tính duy nhất. Nguồn khác có thể gồm nông nghiệp chiếu đèn (thanh long), nuôi trồng/thủy sản/tàu cá, flare, xây dựng, đèn an ninh, chiếu sáng ngoài phạm vi, sai số hoặc lẫn nguồn. Không mặc định phần dư là một loại nguồn sáng thực tế.

---

## 5. Data plan — nguồn, độ phủ, biến cần lấy

### 5.1. Nguồn bắt buộc hoặc ưu tiên cho baseline

| ID | Tập dữ liệu | Phạm vi/độ phân giải | Dữ liệu cần lấy | Link chính thức | Tình trạng |
|---|---|---|---|---|---|
| D01 | EOG VIIRS Monthly V1 | 2020–2024 đủ kỳ theo catalog; 15 arc-sec/~500m | avg_rad, cf_cvg, thời gian, scale/nodata | [GEE VCMSLCFG](https://developers.google.com/earth-engine/datasets/catalog/NOAA_VIIRS_DNB_MONTHLY_V1_VCMSLCFG), [EOG](https://eogdata.mines.edu/products/vnl/) | VERIFIED catalog; kiểm tra repo/độ phủ pixel |
| D02 | Dynamic World V1 | 10 m, từ 2015, 2020–2024 | built probability, label, số lần quan sát hợp lệ; classes khác nếu cần | [Google Earth Engine](https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_DYNAMICWORLD_V1) | VERIFIED catalog; cần composite theo năm |
| D03 | OSM historical PBF Vietnam | snapshot năm 2020–2024 | POI, tag gốc, mở cửa nếu có, polygon đất, tòa nhà, đường, metadata ngày snapshot | [Geofabrik Vietnam](https://download.geofabrik.de/asia/vietnam.html), raw directory index | VERIFIED 5 snapshot; phạm vi POI không đầy đủ |
| D04 | Ranh giới hành chính/area of interest | Địa giới cố định 2024, 63 tỉnh nếu toàn quốc | geometries, mã tỉnh/huyện, tên, CRS, version, mapping | Nguồn dữ liệu trong repo; đối chiếu [NSO](https://www.nso.gov.vn/); [geoBoundaries](https://www.geoboundaries.org/) hoặc nguồn GIS có giấy phép phù hợp | TO VERIFY exact vintage, ranh giới và quyền sử dụng |
| D05 | WorldPop | Vietnam, 100 m danh nghĩa, sản phẩm annual 2015–2030 | số người/pixel, năm, version, constrained/unconstrained | [WorldPop Hub](https://hub.worldpop.org/), [WorldPop STAC](https://stac.worldpop.org/collections/VNM), [R2025A ví dụ Vietnam](https://hub.worldpop.org/geodata/summary?id=75397) | VERIFIED family; tải đúng 5 năm cùng version, không trộn bộ |
| D06 | Anchor labels | Tập polygon/pixel được thẩm định | geometry, nhãn, năm hiệu lực, nguồn bằng chứng, mức tin cậy, ID nhóm | Tự xây, OSM, ảnh ban ngày/historical imagery hợp pháp, hồ sơ công trình, khảo sát | TO VERIFY; **critical bottleneck** |

Chọn một sản phẩm VIIRS monthly làm chính, tránh trộn phiên bản, vệ tinh và thuật toán hiệu chỉnh trong cùng chuỗi. D01 VCMSLCFG là tùy chọn phù hợp để tái lập gần Ren; VCMCFG non-stray-light có thể dùng độ vững nếu hợp lệ. Kiểm tra catalog, band và QA trước khi chạy. Dùng EOG annual làm đối chứng, không xây dựng endmember từ chỉ 5 ảnh năm.

OSM và WorldPop đều có khả năng sai lệch và phân bố không đầy đủ; WorldPop là ước tính dân số cư trú (không phải dân số hiện diện lúc 1h30), có thể phụ thuộc covariates viễn thám/NTL. Không dùng nó làm validation độc lập của radiance nếu có nguy cơ vòng tròn. Kiểm tra giấy phép/covariates/vintage trước khi khai thác.

### 5.2. Nguồn bổ sung, kiểm định, kiểm tra độ vững

| ID | Nguồn | Vai trò | Truy cập | Ưu tiên |
|---|---|---|---|---|
| D07 | NASA Black Marble VNP46A2 Collection 2 daily | Giờ quan sát đêm muộn, biến động theo ngày, QA, COVID, ngày cuối tuần | [GEE](https://developers.google.com/earth-engine/datasets/catalog/NASA_VIIRS_002_VNP46A2), [NASA Black Marble](https://viirsland.gsfc.nasa.gov/Products/NASA/BlackMarble.html), [User Guide C2](https://viirsland.gsfc.nasa.gov/PDF/BlackMarbleUserGuide_Collection2.0.pdf) | Cao nếu daily validation |
| D08 | EOG annual V2.2 | Benchmark NTL năm; masks/eligible radiance | [GEE](https://developers.google.com/earth-engine/datasets/catalog/NOAA_VIIRS_DNB_ANNUAL_V22) | Cao |
| D09 | ESA WorldCover | Đối chiếu built-up 10 m năm 2020/2021 | [Data access](https://esa-worldcover.org/en/data-access) | Trung bình; không đủ 5 năm |
| D10 | SERVIR RLCMS | Kiểm tra chéo regional land cover 30 m | [SERVIR Southeast Asia](https://servir.adpc.net/) | Trung bình; tài liệu xác nhận tới 2023, kiểm tra 2024 |
| D11 | Bản đồ sử dụng đất, ranh giới KCN, danh mục cơ sở | Bổ sung anchor labels, xác thực chức năng đất; không chỉ OSM | Cơ quan quản lý đất đai/chính quyền địa phương/BQL KCN, hồ sơ chính thức | Cao cho pilot; TO VERIFY access |
| D12 | Thống kê bán lẻ hàng hóa và doanh thu dịch vụ tiêu dùng; lưu trú/ăn uống; khách du lịch | Validation kinh tế tháng/năm, không đặc hiệu ban đêm | [Cục Thống kê](https://www.nso.gov.vn/), niên giám thống kê tỉnh, báo cáo KT-XH, cổng du lịch | Cao; TO VERIFY độ phủ từng cấp và năm |
| D13 | Văn bản giãn cách, hạn chế và mở cửa COVID 2020–2022 | Thiết kế event study/kiểm định cú sốc | Cổng chính phủ, UBND tỉnh, văn bản có ngày hiệu lực | Cao; TO VERIFY calendar từng địa phương |
| D14 | NDVI | Tái lập HSI của Cui; kiểm tra mùa vụ/lớp phủ | [MODIS MOD13A1](https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MOD13A1), hoặc nguồn NDVI có QA phù hợp | Benchmark M_CNEI |
| D15 | SDGSAT-1 / ảnh đêm độ phân giải cao | Validation nguồn phát/PSF hoặc calibration | [SDGSAT-1 data platform](https://data.sdgsat.ac.cn/); [Guo et al. 2023](https://doi.org/10.1016/j.jag.2023.103313) | OPTIONAL; chưa xác nhận cảnh Việt Nam, đồng bộ giờ/năm |
| D16 | Dữ liệu giờ mở cửa, khảo sát thực địa, POS/số khách, điện thương mại theo giờ, mobility/check-in | Tầng activity attribution hoặc validation độc lập | Tag OSM opening_hours, hồ sơ có quyền truy cập, khảo sát, EVN/đơn vị thống kê/dữ liệu được cấp phép | OPTIONAL; chưa xác nhận độ phủ lịch sử |
| D17 | Weather / cloud / illumination | QA và kiểm tra thiên lệch thời gian | QA VIIRS, [ERA5-Land](https://developers.google.com/earth-engine/datasets/catalog/ECMWF_ERA5_LAND_HOURLY) nếu cần | OPTIONAL |
| D18 | Dữ liệu nguồn khác (flare, tàu cá, nông nghiệp chiếu sáng) | Loại trừ hoặc gắn cờ ngoài phạm vi | [EOG products](https://eogdata.mines.edu/), thông tin nông nghiệp địa phương, lớp mặt nước/crops | OPTIONAL; cần xác minh nguồn/phạm vi |

**Chú ý truy cập:** D01–D03 có dữ liệu mở; GEE cần project/tài khoản và quota phù hợp; không chia sẻ credentials. OSM ODbL cần ghi công và đánh giá nghĩa vụ cấp phép nếu phát hành cơ sở dữ liệu dẫn xuất. Không coi Google Maps/Overture hiện tại có POI 2020–2024 lịch sử hoàn chỉnh; Overture chỉ có từ 2023, chưa kiểm tra snapshot Vietnam. Không lấy dữ liệu thương mại hoặc ảnh lịch sử bằng phương thức vi phạm điều khoản. Không tải toàn bộ daily Việt Nam trước khi đánh giá kích thước và nhu cầu.

### 5.3. Kiểm tra thực tế OSM đã thực hiện (28/12/2026)

[VERIFIED] Trước khi lập spec, đã kiểm tra raw directory Geofabrik và đọc trực tiếp DBF từ các archive shapefile dùng HTTP range (không phải tải toàn bộ bộ dữ liệu). Năm nghiên cứu dùng snapshot xấp xỉ cuối năm/đầu năm kế tiếp. Agent cần ghi rõ ngày snapshot và cân nhắc snapshot đầu năm cho dự báo/validation để tránh look-ahead; ảnh năm có thể chứa biến động trước ngày POI xuất hiện trên bản đồ.

| Năm nghiên cứu | Archive snapshot | PBF | Shapefile |
|---|---|---|---|
| 2020 | 210101 | vietnam-210101.osm.pbf | vietnam-210101-free.shp.zip |
| 2021 | 220101 | vietnam-220101.osm.pbf | vietnam-220101-free.shp.zip |
| 2022 | 230101 | vietnam-230101.osm.pbf | vietnam-230101-free.shp.zip |
| 2023 | 240101 | vietnam-240101.osm.pbf | vietnam-240101-free.shp.zip |
| 2024 | 250101 | vietnam-250101.osm.pbf | vietnam-250101-free.shp.zip |

Tải từ https://download.geofabrik.de/asia/vietnam/ hoặc qua raw directory được liên kết tại https://download.geofabrik.de/asia/vietnam.html; kiểm tra HTTP/Checksum/danh mục thực tế trước khi tạo download job. Nếu link trực tiếp thay đổi, tìm trong official directory thay vì lấy từ nguồn không xác định.

**Audit số bản ghi (số liệu trực tiếp đọc DBF, không phải số cơ sở độc lập đã dedup):**

| Năm | POI point | POI polygon | Tổng POI record | Buildings polygon | Landuse polygon |
|---|---:|---:|---:|---:|---:|
| 2020 | 56.772 | 14.915 | 71.687 | 665.296 | 27.450 |
| 2021 | 56.759 | 19.116 | 75.875 | 773.186 | 31.210 |
| 2022 | 55.532 | 23.071 | 78.603 | 840.744 | 36.559 |
| 2023 | 59.402 | 28.131 | 87.533 | 882.209 | 51.236 |
| 2024 | 62.068 | 33.494 | 95.562 | 1.164.656 | 57.457 |

Chi tiết lớp `gis_osm_pois_free_1`, `gis_osm_pois_a_free_1`, `gis_osm_landuse_a_free_1`, `gis_osm_buildings_a_free_1`. Shapefile POI point có trường osm_id, code, fclass, name; **không có opening_hours trong lớp đã đọc**, lý do phải ưu tiên PBF gốc để truy xuất tag chi tiết.

| fclass (point + polygon) | 2020 | 2021 | 2022 | 2023 | 2024 |
|---|---:|---:|---:|---:|---:|
| restaurant | 7.887 | 7.971 | 8.057 | 8.688 | 9.561 |
| cafe | 6.263 | 6.229 | 6.481 | 6.951 | 7.654 |
| fast_food | 1.038 | 1.091 | 1.041 | 1.152 | 1.315 |
| convenience | 7.285 | 6.267 | 5.705 | 6.107 | 6.385 |
| supermarket | 1.364 | 1.440 | 1.354 | 1.406 | 1.343 |
| mall | 153 | 169 | 205 | 222 | 225 |
| bar | 839 | 839 | 808 | 851 | 899 |
| pub | 150 | 148 | 153 | 164 | 177 |
| nightclub | 103 | 105 | 91 | 96 | 104 |
| hotel | 4.434 | 4.488 | 4.579 | 4.875 | 5.378 |
| pharmacy | 1.838 | 1.934 | 1.693 | 2.382 | 2.511 |
| market_place | 0* | 1.098 | 1.177 | 1.343 | 1.438 |

*0 record mang đúng nhãn fclass market_place năm 2020; không có nghĩa Việt Nam không có chợ. Taxonomy/sự ghi nhận có thể thay đổi giữa bản xuất. Pharmacy có thể ngoài scope chính, giữ riêng khi phân loại.*

| Chức năng landuse | 2020 | 2021 | 2022 | 2023 | 2024 |
|---|---:|---:|---:|---:|---:|
| residential | 8.600 | 8.904 | 9.420 | 10.945 | 11.298 |
| industrial | 1.490 | 1.678 | 1.836 | 2.050 | 2.192 |
| commercial | 1.082 | 1.599 | 2.050 | 2.616 | 2.854 |
| retail | 399 | 477 | 594 | 669 | 692 |

Audit diện tích geometry tải được (EPSG:6933 equal-area; tổng diện tích polygon, **chưa dissolve/loại chồng lấn**):

| Loại | 2020 km² | 2023 km² | 2024 km² |
|---|---:|---:|---:|
| residential | 2.619,98 | 2.857,43 | 2.880,48 |
| industrial | 688,31 | 856,74 | 929,93 |
| commercial | 11,11 | 24,90 | 28,60 |
| retail | 4,04 | 6,09 | 6,58 |

Giới hạn audit: geometry 2021 và 2022 chưa tải thành công trong lần kiểm tra, chưa có diện tích cho hai năm; chưa kiểm tra độ phủ từng tỉnh/pixel, chưa audit toàn bộ đường/transport hay opening_hours. Tổng POI tăng không chứng minh kinh tế tăng; OSM có độ phủ mapping, cập nhật và phân loại không đồng nhất. Tổng diện tích commercial+retail 2024 chỉ khoảng 35,18 km² đã được gắn nhãn trong những lớp này, không phải diện tích thương mại thực tế của Việt Nam. Do đó không dùng mask commercial OSM làm điều kiện duy nhất.

### 5.4. Cần kiểm tra độ phủ ngay khi agent nhận dữ liệu

- Cấp năm/tháng/pixel: số observation hợp lệ, phần trăm thiếu theo VIIRS cf_cvg/QA, không nội suy trước khi biết nguồn thiếu.
- Cấp năm/tỉnh/đô thị: đếm POI có/không dedup, density trên built-up area, phân ngành, opening_hours có thể đọc hợp lệ, tỷ lệ đối tượng ổn định qua năm.
- Cấp năm/tỉnh: tỷ lệ diện tích built-up có chức năng được gắn nhãn bằng hợp geometry, không cộng chồng lấn:
  - Coverage = Area(Built ∩ Union(Functional polygons)) / Area(Built).
  - Báo cáo riêng coverage của từng class và unknown/mixed, số pixel dưới ngưỡng đủ dữ liệu.
- Kiểm tra landuse hợp lệ (geometry invalid, self-intersection, clipping, duplicate, overlap), nhóm POI gốc, PBF đầy đủ tag.
- Dùng cơ sở kinh doanh/đăng ký hoặc survey có nguồn độc lập để kiểm tra omission theo nhóm nếu có; không suy ra tỷ lệ đầy đủ chỉ dựa trên số POI.
- So sánh các năm với cùng taxonomy; phân biệt object mapping change và thay đổi thực tế. Báo cáo end-of-year snapshot vs fixed/matched POI ở mục 7.5.
- Không sử dụng file audit trước đây như input sản xuất nếu không có raw provenance. Các số audit ở trên là điểm kiểm tra chéo, không phải dữ liệu trực tiếp đủ để tạo map.

---

## 6. Tiền xử lý và xây dựng panel không gian

### 6.1. Grid chuẩn

- Chọn pixel grid gốc từ D01: lưu CRS, affine transform, resolution, extent, row/col, cell ID ổn định. Nếu cần reproject để tính area, dùng CRS equal area phù hợp, ví dụ EPSG:6933 hoặc lựa chọn đã kiểm định cho Vietnam; không thay đổi radiance nếu không cần.
- Không dùng bilinear cho lớp categorical. Tính diện tích giao thật, rasterization theo diện tích/probability, count POI theo điểm/representative point; giữ quy tắc cho polygon cắt pixel. Nếu dùng nearest neighbor/mask phải giải thích.
- Radiance là intensity trên pixel, không phải tổng công suất; giữ đơn vị. Khi tổng hợp diện tích, phân biệt mean có trọng số diện tích với area-weighted sum như proxy; không gọi sum pixel radiance là năng lượng watt.
- Đối chiếu map với ảnh/OSM, kiểm tra offset, lon/lat axis, nodata, biên hành chính. Không raster hóa thành 10 m rồi tuyên bố độ phân giải thực của VIIRS là 10 m.

### 6.2. VIIRS monthly

1. Lọc 2020-01-01 đến trước 2025-01-01; pilot 2024.
2. Tải avg_rad và cf_cvg. Mask cf_cvg=0 thành missing, không coi radiance=0 khi chưa quan sát. Khám phá phân bố cf_cvg và ngưỡng; thử n_min=1, 2, 3 hoặc tùy thực tế (tham số, không phải ngưỡng gốc Ren). Lưu số ngày quan sát/quality kèm pixel-month.
3. Giữ raw radiance/QA. Negative radiance: thử clip về 0 sau QA (baseline Liu/Cui), so sánh với phương án giữ để ước tính noise. Không tự động loại ánh sáng thay đổi mạnh vì có thể là tín hiệu kinh tế. Dùng rule outlier được kiểm tra.
4. Tạm thời không trộn EOG annual vào monthly source model. Comp annual cần xử lý thống nhất theo calendar/weights; nếu thiếu tháng, nêu cách xử lý và độ bất định.
5. Nếu dùng Black Marble daily: kiểm tra band corrected **không gap-filled** làm chính cho event study; loại cloud/QA kém theo bitmask/doc phiên bản, dùng gap-filled để kiểm tra độ vững, không coi dữ liệu fill là quan sát mới. Cần timestamp, quality, lunar/geometry nếu cần. Tránh trộn daily và monthly từ pipeline khác mà không kiểm định tương thích.

### 6.3. Dynamic World

- Từ ảnh từng năm (Sentinel-2), tạo yearly composite dựa trên observation hợp lệ, xây built probability/label và số quan sát. Chọn một rule chính (ví dụ median probability, confidence threshold) sau audit; thử ngưỡng probability 0,4/0,5/0,6 nếu phù hợp. Không coi missing là non-built.
- UAR_i,y = diện tích built-up hợp lệ trong pixel / diện tích pixel (hoặc mẫu số diện tích có dữ liệu, đồng thời lưu valid area; định nghĩa phải nhất quán).
- Dynamic World chỉ là **land cover**, không phân được commercial vs residential vs industrial. Kết hợp OSM.
- Đối chiếu ESA WorldCover năm 2020/2021 khi cần; thay đổi đất xây dựng có thể do noise/classification. Không resample thô làm tăng chi tiết.

### 6.4. OSM: taxonomy và xử lý feature

Ưu tiên PBF (osmium, pyosmium, ogr hoặc công cụ hiện có). Dùng versioned mapping từ raw tags. Bảng dưới là seed taxonomy cần review bằng dữ liệu thực tế; không coi tag là bằng chứng mở cửa đêm.

| Mã | Ví dụ OSM tags | Ghi chú |
|---|---|---|
| food | amenity=restaurant,cafe,fast_food,food_court | Tách bar/pub qua recreation |
| shopping | shop=*, amenity=marketplace | Lọc danh mục có liên quan; loại wholesale/không phục vụ phạm vi nếu cần |
| recreation | amenity=bar,pub,nightclub,cinema,theatre; leisure/entertainment tags phù hợp | Karaoke có tag đa dạng; xác minh theo raw data, không suy ra mọi quán hoạt động đêm |
| accommodation | tourism=hotel,guest_house,hostel,motel,apartment | Không mặc định toàn bộ ánh sáng lưu trú là hoạt động giao dịch |
| touring | tourism=attraction,museum,theme_park; historic=* có điều kiện | Công trình/di tích không vận hành dịch vụ đêm phải được đánh dấu |
| fitness | leisure=fitness_centre,sports_centre,pitch,stadium có điều kiện | Phân biệt cơ sở thương mại và công viên/điểm công cộng |
| residential | landuse=residential, building residential/house/apartments | Shop house có thể mixed |
| commercial | landuse=commercial,retail; building commercial/retail; POI | Commercial không phải L_NE; có văn phòng |
| industrial | landuse=industrial, building=industrial/warehouse, các tag công nghiệp | Ranh giới KCN bổ sung |
| road/transport | highway=*, lit=*, aeroway, railway, public_transport | lit=* thiếu phổ biến; road density là proxy, không phải số đèn |
| public | amenity=hospital,school,townhall,...; landuse/civic tags | Đánh dấu bệnh viện, công trình công cộng; phân loại tư nhân/công nếu có bằng chứng |
| outside/other | farmland, water, quarry, construction, lighting/flare nếu có | Không tự động loại nguồn kinh tế ngoài scope khỏi mọi phân tích |

- Dedup OSM node/way/relation cùng cơ sở bằng ID + normalized name + geometry/proximity + category; tránh đếm một POI nhiều lần; giữ raw mapping và audit.
- Phân loại polygon theo geometry, dissolve từng class, xử lý overlaps bằng quy tắc ưu tiên hoặc mixed flags; không cộng dồn area_share >1 nếu gọi là phân hoạch.
- Tạo count/density, area share, distance/KDE (tùy thử nghiệm) cho các nhóm. Với POI polygon, có thể count bằng point representative nhưng giữ diện tích riêng.
- opening_hours: parser hỗ trợ cú pháp OSM (kiểm tra cả khoảng qua nửa đêm, ngày trong tuần, 24/7 và trường hợp không parse được). Mỗi timestamp phù hợp múi giờ Asia/Ho_Chi_Minh; ghi actual satellite observation time nếu có. Tag missing/invalid => unknown, KHÔNG phải closed/open mặc định. Không dùng giờ năm 2024 để suy ngược 2020.
- Công bố thống kê độ đầy đủ opening_hours theo năm và ngành; nếu quá thấp, tầng hoạt động thực tế chỉ dùng mẫu khảo sát/validation.

### 6.5. Đặc trưng panel tối thiểu

| Tên | Nội dung/đơn vị |
|---|---|
| grid_id, year, month, date, province_id_2024 | khóa định danh/thời gian; month/date tùy bảng |
| ntl_raw, ntl_corr, background_est | radiance và mức nền, đơn vị nW cm^-2 sr^-1 |
| cf_cvg, valid, n_obs, qa_flags | chất lượng |
| cell_area_m2, built_area_m2, uar, dw_obs, landuse_known_share | diện tích, tỷ lệ, độ phủ |
| poi_food_n, poi_shopping_n, poi_recreation_n, poi_accom_n, poi_touring_n, poi_fitness_n | số cơ sở được gắn nhãn |
| poi_[group]_density | trên km² pixel/built-up (ghi mẫu số) |
| poi_open_known_n, poi_open_at_obs_n, opening_hours_coverage | chỉ tính nếu có giờ hoạt động; unknown flags |
| res_share, com_share, retail_share, ind_share, pub_share | tỷ lệ geometry được gắn nhãn; phân biệt denominator |
| pop_count, pop_density | estimated residents |
| building_area_share, building_n | đặc trưng công trình |
| road_length_m, road_density, road_class_features | đặc trưng giao thông |
| osm_snapshot, mapping_version, source_quality, mixed_flag | provenance |
| anchor_class, anchor_confidence, anchor_group_id, split | nhãn chỉ dùng trong mẫu tham chiếu/kiểm định |

Tách bảng spatial/yearly (hàng grid-year) và radiance monthly/daily (grid-date) tránh lặp geometry quá lớn. Join qua grid_id và năm. Bảng GeoParquet hoặc Parquet + grid geometry; GeoTIFF/COG cho raster publish. Khóa duy nhất và valid / missing flags bắt buộc.


---

## 7. Thuật toán và thực nghiệm

### 7.1. M1 – Hiệu chỉnh nền theo Liu và cải tiến

**Baseline gần nguyên bản:** UAR threshold τ = 0,20. Tính mean radiance (area-weighted nếu cần theo grid) của các pixel UAR ≤ τ trong vùng nghiên cứu; trừ nền cho pixel UAR > τ, clip về zero; giữ mask/eligible flags. Tái lập chỉ số min-max LNV theo tác giả nếu có đủ thời kỳ, dùng chung bounds so sánh thời gian; không coi LNV là L_NE. Do dữ liệu và địa bàn khác, gọi là Liu-inspired khi không tái lập đúng mọi bước.

**Cải tiến [PROPOSED]:** Ước lượng B_(region,month) từ các pixel tham chiếu được xác định đáng tin cậy là không có nguồn sáng kinh tế/dân cư/đường lớn được biết, có UAR thấp và QA phù hợp:

```text
reference = low_built AND high_DW_coverage AND valid_NTL
            AND no_known_industrial_or_bright_isolated_source
            AND reasonable_distance_from_major_built/road/bright_clusters
B_r,m = robust_statistic(NTL of eligible reference pixels in region r, month m)
L_corr_i,m = max(0, L_obs_i,m - B_r,m)
```

- `median / trimmed mean / mean` là các lựa chọn cần so sánh; baseline mean theo Liu. Chọn stat và region size bằng validation, không để lựa chọn phụ thuộc effect size COVID.
- POI vắng không có nghĩa không có nguồn sáng. Kiểm tra thêm vùng nông nghiệp chiếu sáng, tàu cá, flare, KCN biệt lập, nguồn ngoài pixel; có buffer để giảm spillover.
- Không hard-mask tất cả pixel UAR thấp trong mô hình chính. Chúng có thể chứa nguồn sáng kinh tế rõ ràng; chỉ dùng UAR để lựa chọn background/reference và đánh dấu độ tin cậy.
- Cần đủ pixel nền mỗi vùng-tháng; fallback vùng lân cận hoặc robust global estimate được log, không tự trừ background không đáng tin. Lưu NTL raw, B, corrected, QA, clipping rate, mask.
- Test τ=0,10/0,20/0,30; background pooled vs local; không correction vs correction; so sánh hotspot/radiance.
- Không khẳng định background mean là giá trị ánh sáng dân cư/đèn đường: đây chỉ là noise/ambient proxy. Subtraction có thể loại cả tín hiệu thực, cần sensitivity analysis.

### 7.2. Anchor samples — critical gate

Mục đích: chọn tập vùng tương đối đồng nhất về loại nguồn phát để xây profile, **không cần bản đồ chức năng đất hoàn chỉnh toàn Việt Nam**.

| Anchor class | Tiêu chí gợi ý | Cần kiểm tra |
|---|---|---|
| NE / target commerce-services | Cụm POI thuộc 6 ngành; polygon thương mại/bán lẻ/du lịch/thể thao phù hợp; bằng chứng hoạt động đêm nếu có | Văn phòng/ngân hàng, nhà dân, biển hiệu, đường; không coi mọi mall sáng là đang hoạt động |
| COM_nonNE (nếu đủ mẫu) | Văn phòng, cơ sở thương mại ngoài 6 ngành hoặc khu thương mại không có hoạt động đêm được xác minh | Phân biệt passive/active cần dữ liệu độc lập; nếu profile không khác, gộp COM |
| RES | Khu ở, building/population cao, ít nguồn kinh tế/industrial nổi bật | Nhà phố kinh doanh, khu dân cư hỗn hợp, đèn đường |
| IND | KCN/nhà máy/kho lớn, ít dân cư/retail | Chiếu sáng an ninh, mật độ công trình, ca làm |
| TRA | Nút giao/tuyến đường/sân bay/ga biệt lập nếu phù hợp | Airport thương mại/bán lẻ, các nguồn sáng lân cận; không khẳng định là đèn đường thuần |
| PUB | Cơ sở bệnh viện/công trình công cộng có chức năng rõ | Hoạt động dịch vụ thương mại hoặc chiếu sáng thụ động |
| OTHER/mixed | Nguồn không thuộc phạm vi, đa chức năng, thiếu bằng chứng | Không tự gán class; dùng làm stress test/unknown |

Nhóm chính thử K=5 như Ren (COM hoặc NE-target, RES, IND, TRA, PUB), kèm unresolved; nếu có mẫu riêng đáng tin mới thêm COM_nonNE. Định nghĩa nhãn không chồng lấn về mục tiêu. Nếu không thể tách NE nhắm tới sáu ngành khỏi COM tổng quát, **trả L_COM candidate và ghi giới hạn**, không đổi tên thành L_NE đã đo chính xác. Có thể dùng nhóm NE candidate, non-target commerce, RES, IND, TRA/PUB gộp nếu profile không phân biệt, nhưng phải định nghĩa ghi rõ.

Quy trình:

1. Tạo danh sách candidate dựa trên geometry OSM, built-up, POI, dân số, hồ sơ cơ sở. Không chọn chỉ vì NTL sáng cao.
2. Kiểm tra phần diện tích trong pixel, vòng đệm lân cận, hoạt động/chức năng tại năm nghiên cứu và thời điểm quan sát. Thử purity threshold 70/80/90% khi có bản đồ đủ tin; đó là độ thuần chức năng không gian, **không phải tỷ trọng radiance**. Có thể sử dụng confidence rank nếu không đo được area share đầy đủ.
3. Dự kiến 300–500 pixel/parcel đại diện cho pilot nếu đủ, phân bổ cân bằng nhóm, trải rộng theo không gian; không quyết định cỡ mẫu cuối cùng trước khi audit. Ưu tiên nhiều khu độc lập hơn nhiều pixel liền kề trong cùng địa điểm.
4. Nhãn thủ công bởi reviewer, lưu evidence URL/nguồn có quyền sử dụng, năm/vintage, geometry, nhận xét mixed, uncertainty; nếu có hai người đánh giá, đo agreement.
5. Phân tách theo anchor_group/site/khối không gian **trước khi xây endmembers**, khoảng buffer đủ giảm leakage do pixel liền kề/PSF. Mẫu holdout không được tham gia huấn luyện, lựa chọn tham số hoặc tính endmember. 
6. Không đưa mẫu năm 2024 vào model năm 2020 như thể không đổi; kiểm chứng địa điểm ổn định theo historical records. Nếu không đủ anchor historical, ghi hạn chế và test restricted/stable panel.

### 7.3. M2 – POTLUM nguyên bản / tái lập có điều kiện

Đối với mỗi vùng r và năm y, lấy trung bình NTL của anchor k qua từng tháng m, tạo matrix E (K×M) từ train anchors. Dùng NTL gốc cho replication và NTL đã hiệu chỉnh cho biến thể Liu+Ren.

```python
# Pseudocode, không phải dữ liệu/đường dẫn hiện có
E = build_endmembers(train_anchors, monthly_radiance, region, year)
# Rows: K source types; columns: 12 calendar months
N = monthly_radiance_matrix(grid_cells, year, aligned_months)
F = N @ pinv(E)
N_hat = F @ E
C = F[:, :, None] * E[None, :, :]  # source contributions by pixel, k, month
```

- Trường hợp missing month: chọn mask tháng hợp lệ từng pixel, giải trên E cùng cột và y cùng tháng. Cần đủ số quan sát so với K, đủ rank và kiểm tra stability; nếu không đủ, gắn `not_identifiable`.
- Tính raw coefficients ngoài [0,1], PPI, SSI và reconstruction error như Ren để đối chứng. Giữ hệ số âm/thừa trong **diagnostic output**; không dùng làm chỉ số kinh tế cuối cùng.
- Không coi F là phần trăm radiance nếu profiles khác mức sáng trung bình. Muốn tính tỷ phần radiance phải dùng C hoặc chuẩn hóa endmember tương ứng.
- M2 tập replication method chứ không phải tái lập dữ liệu Trung Quốc. Nếu thiếu chi tiết gốc, ghi rõ `POTLUM-inspired`.

### 7.4. M3 – Constrained temporal unmixing (mô hình tối thiểu chính)

Mục đích: bảo đảm các thành phần có ý nghĩa không âm và không gán toàn bộ ánh sáng khi bằng chứng không đủ. Kế thừa Ren nhưng dùng chuẩn hóa profile và tối ưu có ràng buộc.

Định nghĩa:

- y: năm, m: tháng, i: grid, k: nhóm nguồn, r: vùng.
- e_(r,y,k,m): mean/robust mean radiance đã hiệu chỉnh của train anchors cùng nhóm. Lưu số mẫu/n_obs và độ phân tán.
- S_(r,y,k,m) = e_(r,y,k,m) / mean_m(e_(r,y,k,m)), cho mean 12 tháng S = 1; nếu mean≤0 hoặc profile lỗi, không dùng class đó.
- a_(i,y,k) ≥ 0: mức radiance bình quân năm ước tính của nguồn k, theo calendar chuẩn của profile (không phải tỷ trọng land area).
- C_(i,y,k,m) = a_(i,y,k) × S_(r,y,k,m).
- L_(i,y,m) = ntl_corr, w_(i,y,m) ≥ 0: trọng số chất lượng quan sát.

Hàm mục tiêu:

```text
min_{a >= 0} Σ_{m in valid months} w_m * (L_m - Σ_k a_k S_km)^2
```

Giải NNLS (scipy.optimize.nnls / lsq_linear) hoặc QP có ràng buộc. Với vector `A = S.T` và trọng số w, solve `sqrt(w) * A` và `sqrt(w) * L`. Không chỉ clip nghiệm OLS sau khi solve vì đó không phải nghiệm NNLS.

Ràng buộc bảo toàn mức sáng bình quân (biến thể QP):

```text
Σ_k a_k <= mean_12(L)  khi đủ 12 tháng và calendar chuẩn mean(S)=1.
```

Nếu thiếu tháng, **không** áp mean của những tháng quan sát cho hệ số annual calendar một cách máy móc. Dùng cùng tập M_valid và cùng trọng số ở hai vế:

```text
Σ_k a_k * mean_w_valid(S_k) <= mean_w_valid(L)
```

Sau đó chỉ báo cáo annual calendar model estimate nếu đủ hỗ trợ dữ liệu; nếu không, trả observed-window estimate và cờ missing/incomparable. Không coi ước lượng tháng thiếu là observation. Ràng buộc average không đảm bảo mọi tháng đều recon ≤ observed; báo cáo signed residual theo tháng. Nếu cần physically bounded per-month shares, cân nhắc model ràng buộc per-month C_sum ≤ L trong QA hợp lệ, đánh giá tradeoff noise/underfit; không chuyển residual âm thành nguồn vật lý.

**Phần chưa xác định:** `unallocated_mean = obs_mean - modeled_mean` trên cùng cửa sổ/weights. Bao gồm cả sai số và nguồn thiếu; không gọi là nguồn thứ sáu đã đo. Báo cáo signed monthly residual và uncertainty. Không buộc tổng nguồn bằng observed cho mọi trường hợp, không phân bổ hết residual cho kinh tế đêm.

Tùy chọn regularization coefs hoặc local pooled endmembers khi mẫu ít (cần cross-validation). Nếu nguồn có S giống nhau, NNLS vẫn có thể cho nghiệm không duy nhất/không ổn định. Không dùng ràng buộc để che lỗi nhận dạng.

### 7.5. Kiểm tra khả năng nhận dạng (bắt buộc trước M4)

Với K nguồn, M tháng quan sát, thiết kế A=M×K:

- `rank(A) == K` là điều kiện cần trong mô hình tuyến tính không bị ràng buộc (không đủ để xác định nguồn chính xác).
- Correlation/cosine similarity giữa profiles (đặc biệt NE vs RES, COM_nonNE vs NE), singular values và condition number; kiểm tra trên valid months và weight tương ứng.
- Bootstrap anchor parcels theo nhóm không gian (không bootstrap các pixel phụ thuộc như độc lập), rebuild endmembers, estimate lại a. Báo cáo dispersion/interval/sensitivity.
- Synthetic mixture: lấy profiles của **held-out anchors** hoặc tín hiệu độc lập, tạo radiance hỗn hợp biết a_true, thêm noise/missing thực tế. Không chỉ trộn từ đúng E_train vì dễ cho đánh giá lạc quan.
- Hiệu chỉnh lựa chọn K theo khả năng phân biệt, không cố định 6 nhóm kinh tế nếu không đủ thông tin. Nếu profile tương tự nhau, gộp lớp có cơ sở lý thuyết, tăng dữ liệu thời gian/độc lập hoặc báo cáo khoảng ước tính thay vì point estimate.
- Ngưỡng số tháng valid/condition number là tham số đề xuất cần pilot. Rule sơ bộ để audit: 9/12 tháng valid (với K=5), kiểm định nhạy 8/10/12; condition number cao hoặc rank deficient phải flag. Không xem ngưỡng chung là bảo đảm chính xác.
- Nếu FAIL: dừng triển khai unmixing toàn quốc; cân nhắc proxy trọng số không gian (mục 7.7) và đổi claim, hoặc thu thập ground truth.

### 7.6. M4 – POI-assisted constrained unmixing + ML (sau M3)

Mục tiêu: dùng POI, land use, built-up, population, roads để cung cấp thêm thông tin về nguồn phát khi pixel mixed và OSM thiếu.

Có hai cách ưu tiên theo thứ tự:

1. **Rule/regularization mềm, dễ giải thích:** tạo score tin cậy theo class từ POI, polygon, dân số, building, roads; weight phụ thuộc data coverage. Không có POI không bao giờ là hard-zero. Dùng score như khả năng/tính tương thích, không đồng nhất score với tỷ trọng radiance.
2. **ML (RF/XGBoost hoặc multinomial baseline) nếu có label chuẩn:** phân loại chức năng không gian hoặc dự đoán intensity prior chỉ khi có target radiance độc lập/ước tính được hiệu chỉnh từ anchor. Tránh dùng raw feature importance/SHAP như tỷ phần radiance vật lý. Chia train/val theo địa điểm, cân bằng class; không leakage từ holdout.

Hàm mục tiêu tổng quát:

```text
min_a >= 0 [ Σ_m w_m (L_m - Σ_k a_k S_km)^2
             + λ * R(a, X_i, coverage_i) ]
subject to optional average-radiance budget (see 7.4)
```

Ví dụ implement đơn giản có thể dùng penalty một phía đối với contribution lớn ở class bị bằng chứng độc lập mạnh phản bác (không áp cho thiếu mapping), hoặc ridge về radiance prior `μ_k(X_i)` đã được calibration trên train: `R=Σ_k q_ik*(a_k-μ_ik)^2`. Điểm q_ik phản ánh độ tin cậy dữ liệu. Chọn λ=0 và các giá trị dương trên validation; so sánh M3 vs M4. Nếu chỉ có class probabilities, chúng chỉ định hướng penalty/anchors, không biến thành radiance target. Cần nêu rõ prior/penalty ở report; không ghi chung chung "AI tách ánh sáng".

Kiểm soát bias OSM:

- Fixed POI: dùng bản đồ tại năm cơ sở đã xác minh; cố định chức năng để theo dõi radiance, tránh mapping growth bị hiểu nhầm economic growth; hạn chế không phản ánh thay đổi thật. Nếu dùng 2024 làm fixed reference cho quá khứ, công khai look-ahead và chỉ dùng hồi cứu/sensitivity, không dự báo.
- Dynamic historical POI: năm nào dùng snapshot năm đó; phản ánh thay đổi nhưng chứa mapping bias.
- Stable/matched POI: đối tượng match qua nhiều năm; audit sự xuất hiện/mất do thay ID/tag; có selection bias.
- So sánh các phương án và độ nhạy theo provider completeness. Thử PBF taxonomy ổn định, không dùng record count thô như tăng trưởng kinh tế.

### 7.7. Fallback nếu unmixing không nhận dạng tốt

Nếu S_k gần đồng tuyến giữa các nguồn hoặc không đủ anchor:

- **Mask/score baseline:** dùng xác suất chức năng kinh tế đêm từ POI/land use, nhân NTL corrected để xây proxy weighted commercial-associated light. Công bố rõ đây là score-weighted NTL, không phải tỷ trọng nguồn phát xác thực.
- Hoặc spatial regression/positive additive model theo đặc trưng không gian để ước lượng phần ánh sáng liên quan thống kê với chức năng kinh tế; residual không mặc nhiên là NE. Kiểm định ngoài mẫu, giải thích confounding.
- Có thể xác định vùng reliably commercial-associated thay vì chiết tách mọi pixel.
- Phương án fallback không được báo cáo như đã hoàn thành physical source separation. Cần đánh giá lại hướng đóng góp và scope với nhóm.

### 7.8. Tầng activity attribution (OPTIONAL, coi là nghiên cứu mở rộng)

Ánh sáng ở cơ sở thuộc 6 ngành có thể gồm hoạt động, biển hiệu, an ninh ngay cả khi đóng cửa. Để phân biệt active/passive cần dữ liệu quan sát độc lập (giờ mở cửa contemporaneous, khảo sát ban đêm, doanh số giờ, mobility, ảnh nguồn sáng đồng thời). Không có quan sát đó, không thể đảm bảo nhận dạng hai thành phần chỉ bằng NTL ở một thời điểm.

Thiết kế mở rộng:

- Dùng daily VIIRS Black Marble + observation time + QA. Xây đặc trưng số POI được xác nhận mở cửa lúc quan sát, tỷ lệ known hours, ngày trong tuần, holiday, policy restriction, weather, matched controls.
- So sánh cơ sở/khu vực active vs closed được xác minh, cân nhắc illuminance đo được và thời gian bật đèn. Phân biệt quan sát hiện tại với lịch sử.
- Có thể ước lượng activity-responsive component tương đối với baseline passive trong cùng vùng/nguồn và event windows; đây là proxy phản ứng, không đo toàn bộ giao dịch.
- Không mặc định min radiance trong tháng = passive background hoặc residual = active. Nhà máy/khách sạn và đèn đường hoạt động liên tục; ngày lễ làm thay đổi đèn trang trí dân cư.
- Khi đủ evidence mới xây NEI_active; nếu thiếu thì chỉ báo cáo L_NE_associated/NEI theo chức năng, không đánh giá thấp nghiên cứu chỉ vì không hoàn thành extension.

---

## 8. Thiết kế kiểm định và đối chứng

### 8.1. Danh sách mô hình

| ID | Phương pháp | Mục đích |
|---|---|---|
| M0 | VIIRS raw / annual aggregate có QA | Benchmark NTL tổng thể |
| M1 | Liu-inspired background corrected + UAR/LNV | So sánh hiệu chỉnh nền |
| M2 | Ren POTLUM (unconstrained; raw/corrected variants) | Benchmark source decomposition |
| M3 | Constrained temporal unmixing (NNLS + budget option) | **Mô hình ưu tiên** |
| M4 | M3 + POI-informed penalty/prior; ML nếu đủ nhãn | Extension chính cần chứng minh cải thiện |
| M_CNEI | Cui-inspired HSI + POI KDE + cost distance | Đối chứng composite indicator, không so RMSE radiance trực tiếp |
| M_MASK | L_corr × functional score hoặc mask | Fallback/benchmark dễ triển khai |
| M_ACTIVE | Activity attribution từ daily + opening evidence | OPTIONAL; không chặn M3 |

Wan QPW nguyên bản không bắt buộc vì thiếu QMX-1/check-in. Có thể chọn hotspot/cluster comparison trên output NEI để so vị trí; nếu dùng NTL+POI substitute, ghi là proxy/inspired.

### 8.2. Kiểm định độc lập theo tầng

| Loại validation | Thực hiện | Metrics / bằng chứng | Hạn chế |
|---|---|---|---|
| Internal reconstruction | So NTL corr vs reconstructed trên valid months | MAE, RMSE, rRMSE (ghi denominator), residual bias, outlier maps | Tái tạo tốt không chứng minh tách đúng |
| Source reference holdout | Grouped spatial CV trên các parcel/pixel có nhãn độc lập | Tỷ lệ source dominant, MAE nguồn khi có radiance truth, confusion matrix/F1/balanced accuracy nếu nhãn categorical | Nhãn đất chỉ cho chức năng, không phải tỷ lệ radiance |
| Synthetic mixture | Biết mixture từ held-out templates + noise/missing | Per-source MAE, bias, interval coverage, failure rate | Dữ liệu mô phỏng không thay được truth ngoài thực tế |
| Temporal/region holdout | Giữ lại tháng, năm, thành phố; không để target vào train/template selection | Error, stability, transfer | Nếu build E theo năm phải tách samples/chọn thiết kế ex ante, phân biệt retrospective vs predictive |
| Independent high-res imagery | Nếu có imagery gần thời điểm, thẩm định nguồn và tổng hợp theo footprint VIIRS | Radiance agreement, source share nếu calibrated/time-matched; map overlap | Ảnh khác giờ/góc/phổ chỉ hỗ trợ vị trí, không ground truth radiance |
| Survey / opening data | Thẩm định cơ sở đang hoạt động lúc qua ảnh | Precision/recall theo open status, actual observed activity | Khảo sát năm hiện tại không phải ground truth 2020–2024 |
| Economic validation | Đối chiếu bán lẻ, ăn uống/lưu trú, khách, số liệu theo giờ nếu có | Pearson/Spearman, held-out prediction MAE/RMSE, association after controls | Thống kê thường cả ngày; không chứng minh source decomposition |
| Shock validation | COVID restriction/reopening + treatment vs comparison | Event study, pretrend, placebo, group heterogeneity, sensitivity | Không coi mọi thay đổi là kinh tế đêm |

Chia train/tune/holdout theo spatial block hoặc site group; có buffer chống spatial leakage, ưu tiên một thành phố giữ lại. Dùng time split cho temporal evaluation và không dùng holdout để chuẩn hóa/chọn λ. Với retrospective E riêng từng năm, chỉ gọi temporal cross-validation khi thực sự giữ kỳ/thông tin cần đánh giá ngoài fit. Tách POI nguồn huấn luyện với kiểm định kinh tế độc lập; nếu dùng cùng POI, gọi consistency check chứ không validation độc lập.

Báo cáo bootstrap uncertainty cho source coefficients, uncertainty do anchor purity/profile similarity, background threshold, POI mapping, thiếu observation; map uncertainty flag. Không dùng PPI/SSI bị ép bởi constraints làm thành tích mới.

### 8.3. COVID-19: thiết kế kiểm định, không áp đặt kết quả

- Lấy lịch thời điểm áp dụng/hủy hạn chế theo từng địa phương (đặc biệt 2021), mức độ ngành và địa bàn thực tế; không giả định một ngày toàn quốc.
- Xác định high-exposure cells bằng chức năng/POI **trước treatment**, so với low-exposure residential comparators có đặc điểm baseline phù hợp. Đối chiếu cả NTL, L_NE_candidate, L_RES, L_IND. Kiểm soát mùa vụ (lịch Tết/ngày trong tuần), mây/QA, thời tiết/góc nhìn, dịch chuyển dân số/giao thông, thay đổi chiếu sáng, xu hướng trước cú sốc.
- Daily (nếu đủ QA) hoặc monthly; giai đoạn 2019 [OPTIONAL] phục vụ pretrend/pre-COVID nếu chuẩn bị dữ liệu tương thích. 2020 không mặc định là pre-pandemic bình thường; sample chính vẫn 2020–2024.
- Mô hình event study gợi ý (ít nhất có cell FE và period FE, xem staggered timing/khác biệt treatment):
  - outcome L_NE hay outcome standardized theo baseline cố định; treatment interactions với pre-defined exposure; event time; comparison group.
  - Với treatment staggered và heterogeneous effects, chọn estimator phù hợp thay vì mặc định TWFE cổ điển tự động đúng. Kiểm tra pretrend, placebo periods, uncertainty clustered/spatial robust.
- So sánh khả năng giải thích/đáp ứng kinh tế trên **out-of-sample events**, không điều chỉnh mô hình để ép NEI giảm 2021. Nếu COVID dùng để calibrate tầng activity, dành event/địa phương khác để kiểm định.
- Không kết luận nhân quả nếu không đáp ứng giả định nhận dạng. Cú sốc không tự động xác định lượng ánh sáng kinh tế vì đồng thời tác động giao thông, dân cư và công nghiệp.

### 8.4. Sensitivity/ablation cần báo cáo

- M0 → M1 → M2 → M3 → M4; so raw/corrected, unconstrained vs constrained, POI/no POI; fixed vs dynamic OSM.
- Threshold UAR/built-up, background region/statistic, minimum QA observations, số tháng đủ, minority classes, sample purity.
- Endmembers theo vùng/năm vs pooled; K=3/4/5/6 nếu phù hợp và được nhận dạng.
- Thay đổi λ, weight/penalty, số anchor; bootstrap grouped samples.
- Độ ổn định theo độ phân giải tổng hợp (grid vs huyện/tỉnh); mask/cell area; common calendar.
- Monthly EOG vs Black Marble tùy điều kiện; fix version. Không sử dụng kết quả sensitivity tốt nhất thay cho specification đã đăng ký nếu không công khai.

---

## 9. Chỉ số và sản phẩm dự kiến

### 9.1. Pixel-level

```text
NEL_associated_i,y = a_i,y,NE  (mean-normalized template; if identified)
share_NE_i,y = NEL_associated_i,y / L_corr_mean_i,y 
               ONLY over same calendar/weights and L_corr_mean>0
L_COM_candidate = commercial-associated component if six-sector NE cannot be isolated
unallocated = L_corr_mean - combined model-estimated components over same calendar
```

Lưu radiance gốc và share. Nếu annual calendar estimate chưa đủ tháng quan sát, tách metric observed_window và estimated_calendar. Không dùng share của pixel zero/NA (missing, không gán 0 tùy tiện). Bound share khi ràng buộc budget cùng kỳ hợp lệ; báo cáo trường hợp mismatch. Nếu model chỉ nhận dạng COM thì không tự biến thành L_NE.

Nếu cần NEI không thứ nguyên 0–1: min-max theo **bounds cố định** của training/reference period hoặc toàn bộ thời gian đối với mục tiêu hồi cứu, lưu metadata. Không normalize riêng từng năm vì làm mất biến động thời gian. Nên ưu tiên radiance giữ đơn vị và chỉ normalized score cho visualization. Khi dùng out-of-sample, ghi nếu giá trị vượt reference bounds; clip chỉ cho display nếu cần.

### 9.2. Tổng hợp địa phương

Dùng fixed boundary, area weights giao giữa pixel và địa phương. Các chỉ số riêng:

- Mean radiance of NE-associated light = Σ(L_NE × area_overlap) / Σ(area_overlap hợp lệ).
- Sum-area-weighted radiance = Σ(L_NE × area_overlap) là proxy tổng hợp không gian (không phải tổng công suất vật lý).
- NE light per built-up area nếu cần: Σ(L_NE × area_overlap) / tổng built-up area hợp lệ. Nêu cách xử lý mẫu số và đơn vị, số pixel/coverage.
- Local NE share = Σ(L_NE × area_overlap) / Σ(L_corr × area_overlap) trên tập pixel và kỳ giống nhau; không lấy trung bình tỷ trọng pixel không trọng số.
- Year-on-year change/index baseline cố định (2020 hoặc 2024 theo mục tiêu, chốt trước), ghi missing & uncertainty. So sánh với kinh tế ngoài trời, doanh thu không trực tiếp suy ra.

### 9.3. Sản phẩm

- Raster COG/GeoTIFF: NTL raw/corr, UAR, L_NE hoặc COM_candidate, RES, IND, TRA, PUB, unresolved, confidence/valid_mask, uncertainty interval/sd; theo năm hoặc tháng nếu hợp lệ.
- Panel GeoParquet/Parquet: grid-year/grid-month; bảng tỉnh-năm/tỉnh-tháng.
- Bản đồ thay đổi 2020–2024, hotspot, xếp hạng khi đủ coverage, không tạo "top" từ missing.
- Báo cáo QA, source identification diagnostics, validation, comparison, ablation, data gaps; reproducible references và metadata.
- [OPTIONAL] Web/app tương tác nếu repo hướng sản phẩm: layer toggles, time slider, legend đơn vị, uncertainty overlays, explicit "estimated" badge. Không ưu tiên làm frontend trước khi mô hình/method được kiểm chứng.

---

## 10. Hướng dẫn tích hợp repo và reproducibility

### 10.1. Cấu trúc thư mục gợi ý — không áp đặt repo mới

```text
repo/
  README.md
  AGENTS.md                       # hướng dẫn repo nếu đã có
  docs/
    SVNCKH_2027_NEI_Research_Spec.md
    data_audit.md
    methodology.md
    decisions.md
  configs/
    pilot_2024_hanoi.yaml
    study_2020_2024.yaml
    osm_taxonomy.yaml
  data/
    raw/                          # immutable, không commit raw lớn
    interim/
    processed/
    reference/                    # anchor labels/validation evidence metadata
  src/
    data_inventory.py
    viirs.py
    osm_features.py
    landcover.py
    grid.py
    background.py
    anchors.py
    endmembers.py
    unmixing.py
    validation.py
    aggregation.py
  tests/
  outputs/
    audit/
    maps/
    metrics/
    tables/
  scripts/                        # CLI/pipeline entrypoints
```

Đây là gợi ý module và outputs. Agent phải điều chỉnh theo structure hiện hữu, ưu tiên tái sử dụng thay vì tạo mới chồng lặp. Không rename/move file raw nếu chưa thống nhất.

### 10.2. Data manifest (tạo trước khi chạy)

Một record cho mỗi nguồn/tile/snapshot hoặc artifact có thể truy vết:

```yaml
dataset_id: D01
product: EOG VIIRS Monthly V1 VCMSLCFG
provider: Earth Observation Group
source_url: https://developers.google.com/earth-engine/datasets/catalog/NOAA_VIIRS_DNB_MONTHLY_V1_VCMSLCFG
version: TBD
temporal_start: 2024-01-01
temporal_end_exclusive: 2025-01-01
coverage: TBD
local_path: TBD
format: TBD
crs: TBD
transform: TBD
bands_or_fields: [avg_rad, cf_cvg]
unit: nW cm^-2 sr^-1
nodata: TBD
qa_rule: TBD
download_date: TBD
license: TBD
checksum_sha256: TBD
status: NOT_VERIFIED
notes: Fill from actual metadata; no invented values.
```

Một `audit.csv` / `manifest.jsonl` chứa dữ liệu thật, missing periods, verified file paths, version, hash, row counts. Dữ liệu derived phải tham chiếu inputs & run_id; tất cả bước reproducible. Có thể dùng DVC/STAC nếu repo dùng sẵn.

### 10.3. Sample config [PROPOSED]

```yaml
study:
  pilot_region: Hanoi
  years: [2024]
  target_scope: narrow_consumption_services_tourism
  reference_boundary_year: 2024
  timezone: Asia/Ho_Chi_Minh
  grid: viirs_native
  output_unit: nW cm^-2 sr^-1
  seed: 2027
data:
  viirs_monthly_collection: NOAA/VIIRS/DNB/MONTHLY_V1/VCMSLCFG
  dynamic_world: GOOGLE/DYNAMICWORLD/V1
  osm_snapshot_mode: end_of_year
  # Resolve actual local paths from manifest; do not assume.
qa:
  cf_cvg_min_candidates: [1, 2, 3]
  min_valid_months_candidates: [8, 9, 10, 12]
  zero_observation_is_missing: true
background:
  uar_threshold_candidates: [0.10, 0.20, 0.30]
  estimators: [mean, median, trimmed_mean]
anchors:
  target_count_initial: [300, 500]
  purity_candidates: [0.70, 0.80, 0.90]
  split_by: spatial_site_group
model:
  primary: constrained_temporal_unmixing
  base_classes: [NE_or_COM, RES, IND, TRA, PUB]
  allow_unresolved: true
  fit_POTLUM_reference: true
  fit_poi_prior_only_after_identifiability: true
validation:
  independent_holdout: true
  bootstrap_by: parcel_group
  covid_test: after_baseline
```

Đây là candidate config minh họa, không coi các tham số là đã được chốt. `NE_or_COM` cần đổi thành đúng class được chứng minh; không cho phép chạy cả hai chung một ID. Chốt parameter sau pilot và ghi rationale, không dựa vào kết quả kỳ vọng.

### 10.4. Gợi ý công cụ

- GEE cho VIIRS/Dynamic World export và aggregate nhanh nếu repo đã tích hợp; lưu scripts/metadata, chia theo AOI/tháng tránh memory/quota; không đòi cấp credential trong output.
- Python: geopandas, shapely, pyproj, rasterio/rioxarray, xarray/dask (nếu lớn), GDAL, pyosmium/osmium, pyarrow, numpy, scipy, scikit-learn; CVXPY hoặc scipy.optimize với constraints; XGBoost optional. Dùng version pin hiện có, không tự upgrade toàn bộ môi trường.
- QGIS/GDAL để kiểm tra hình học và nhãn thủ công; Stata/R/Python cho econometric validation tùy workflow nhóm.
- Tối ưu compute bằng tiles, spatial index, parquet, cache features theo năm; không vectorize toàn bộ pixel national trong RAM nếu không đủ. Tách raw vs derived, ghi log resumable.
- Mọi run nên có config hash, data manifest hash, git commit nếu có, seed, environment/requirements, timestamps, metrics.

### 10.5. Test tự động tối thiểu

- CRS, alignment, pixel bounds, grid id uniqueness, topology/geometry validity.
- Tất cả radiance units thống nhất; nodata ≠ 0; cf_cvg=0 → masked; không corrupt source.
- POI dedup/id mapping reproducible; overlaps được xử lý, shares trong [0,1] (hoặc ghi rõ overlapping indicators).
- UAR nằm [0,1]; denominator không zero nếu tính; background clipping được report.
- Synthetic solver test: biết E và a_true khác biệt, recon đúng trong tolerance; case noisy/missing/rank-deficient; coefficients nonnegative; budget satisfied cùng thời gian.
- Loss and residual signed test; không lấy max(min) sai; no share nếu total zero; unresolved không bị gán cho NE.
- Temporal/spatial split leak test: holdout không xuất hiện trong training/endmember; spatial groups không overlap.
- Aggregation: cell area phần giao hợp lý và thống nhất; single-cell toy case; missing coverage; stable province code; không cộng hai lần.
- Export georeferencing, nodata tags, output shape/units và run provenance.

---

## 11. Lộ trình và cổng nghiệm thu

| Phase | Công việc | Sản phẩm / điều kiện chuyển giai đoạn |
|---|---|---|
| 0. Inventory | Đọc repo, kiểm tra dữ liệu hiện có, phiên bản, quyền truy cập, gaps | data_audit.md + manifest; chưa sửa pipeline chính |
| 1. Pilot data | Hà Nội 2024, 12 ảnh monthly + QA, DW, OSM, boundaries, population | Valid grid, panel, QA maps, class coverage; xác minh 12 kỳ theo catalog và valid pixel-month |
| 2. Anchor feasibility | Gán nhãn, thẩm định, split theo site, kiểm tra class count & profile | Endmember matrix + figures, SVD/rank, uncertainty; **stop/go** khả năng phân biệt NE/COM vs RES |
| 3. Baseline experiment | M0/M1/M2/M3, synthetic & holdout | Metrics per source, reconstruction, residual, sensitivity; nếu không nhận dạng, fallback/điều chỉnh mục tiêu |
| 4. POI model | M4 (nếu M3 và data đủ) | Ablation có validation độc lập; chỉ dùng M4 nếu cải thiện có bằng chứng, không vì phức tạp |
| 5. Temporal extension | Pilot 2020–2024, historical taxonomy, stable/fixed/dynamic comparisons | 5 năm outputs, reproducible metadata, uncertainty/coverage; kiểm định khả năng chuyển giao TP.HCM/Bình Dương |
| 6. Economic validation | Thống kê; event study COVID giữ riêng; kiểm định thêm daily tùy QA | Robustness tables, limitation and external comparison |
| 7. National expansion | Mở rộng 63 tỉnh cố định nếu gates pass, ưu tiên vùng đủ tin cậy | National maps/panel, coverage flags, documented scope |
| 8. Report/product | Viết phương pháp/kết quả, tài liệu agent, app (nếu đề tài cần) | Artifacts kiểm chứng, không ghi kết quả chưa chạy |

### Go / No-go tiêu chí

- **GO pilot → temporal extension:** đủ dữ liệu sạch và provenance; có anchor samples đáng tin cho nhóm chính; có phân biệt ngoài mẫu tốt hơn proxy đơn giản, stable ở mức chấp nhận được với uncertainty; thông số/metric ngưỡng được chốt dựa trên pilot và scientific context.
- **NO-GO:** thiếu nhãn chức năng, E rank deficient hoặc rất ill-conditioned, source estimates bất ổn, coverage quá thấp, external validation thất bại. Không tạo map quốc gia chỉ để hoàn thành pipeline; thông báo hạn chế và đề xuất dữ liệu bổ sung/đổi scope.
- **GO M4:** chỉ khi independent validation cho thấy cải thiện vượt M3 về metrics source attribution hoặc proxy validation, không chỉ reconstruction RMSE.
- **GO national:** khi city/region holdout đủ ổn, provenance và coverage rõ, xử lý region-specific profiles phù hợp; báo cáo coverage/unknown thay vì ngụy tạo số liệu đủ 63 tỉnh.
- **GO active layer:** khi đủ dữ liệu operation contemporaneous hoặc độc lập mạnh; nếu không giữ nghiên cứu ở functional-associated light.

Các cổng là quy tắc nghiên cứu đề xuất. Không tự đặt mục tiêu R²/accuracy tùy tiện (ví dụ 90%) vì thiếu ground truth. Chốt metric/threshold sau giai đoạn audit, đặt trước khi xem final holdout.

---

## 12. Việc cần chốt với nhóm nghiên cứu

- [ ] Xác nhận tên đề tài và dùng NEI nghĩa hẹp (6 phân ngành) làm chính; công nghiệp/broad là phân tích bổ sung.
- [ ] Xác nhận nghiên cứu đo late-night associated light, không phải 18h–6h toàn bộ hay doanh thu trực tiếp.
- [ ] Chọn fixed boundaries chính xác năm 2024 và cấp phân tích.
- [ ] Xác nhận repo, raw data và pipeline đang có; agent tự audit, không đoán.
- [ ] Chọn sản phẩm VIIRS chính (EOG monthly), cách xử lý QA và composite; daily chỉ tải theo nhu cầu.
- [ ] Đánh giá số lượng/độ đầy đủ nhãn anchor và opening_hours trước khi chốt M4/active layer.
- [ ] Làm rõ dữ liệu kiểm định độc lập có thể tiếp cận (khảo sát, thống kê chính thức, giờ hoạt động, ảnh độ phân giải cao).
- [ ] Đọc toàn văn Li (2014), Chen (2019), Ma (2018) và review bổ sung bài 2024–2026, tiếng Trung/Vietnam-specific trước khi viết claim tính mới.
- [ ] Xác nhận có được sử dụng COVID như kiểm định và cách thiết kế treatment/comparison.
- [ ] Chọn deliverable chính: bài nghiên cứu + bộ dữ liệu/bản đồ; app/web chỉ sau baseline có kiểm định.

**Điểm quyết định quan trọng nhất:** Agent không nên triển khai ngay một mô hình AI phức tạp. Nhiệm vụ đầu tiên sau inventory là thực nghiệm khả năng phân biệt ánh sáng thương mại/NE với ánh sáng dân cư và công nghiệp trên các mẫu xác minh ở Hà Nội trong 12 tháng 2024. Nếu endmembers không phân biệt được hoặc không có bằng chứng độc lập, cần điều chỉnh mục tiêu/thu thập dữ liệu chứ không gán tỷ lệ theo suy đoán.

---

## 13. Tài liệu tham khảo và nguồn kiểm chứng

### 13.1. Nghiên cứu đã đọc trực tiếp

- **[R1]** Lin, V. S., Qin, Y., Ying, T., Shen, S., & Lyu, G. (2022). Night-time economy vitality index: Framework and evidence. *Tourism Economics*, 28(3), 665–691. https://doi.org/10.1177/13548166211042970. PDF nhóm có: `20210810_TE_Night-time Economy Vitality Index.pdf` (accepted manuscript, online 2021; số tạp chí 2022).
- **[R2]** Cui, Y., Shi, K., Jiang, L., Qiu, L., & Wu, S. (2021). Identifying and Evaluating the Nighttime Economy in China Using Multisource Data. *IEEE Geoscience and Remote Sensing Letters*, 18(11), 1906–1910. https://doi.org/10.1109/LGRS.2020.3010936. [Toàn văn bản tác giả](https://www.researchgate.net/publication/343331788_Identifying_and_Evaluating_the_Nighttime_Economy_in_China_Using_Multisource_Data). Section II Data, III Methodology, equations (1)–(2), IV (validation), V (limitations). Online 2020/số tạp chí 2021.
- **[R3]** Zhang, J., Liu, X., Tan, X., Jia, T., Senousi, A. M., Huang, J., Yin, L., & Zhang, F. (2022). Nighttime Vitality and Its Relationship to Urban Diversity: An Exploratory Analysis in Shenzhen, China. *IEEE Journal of Selected Topics in Applied Earth Observations and Remote Sensing*, 15. https://doi.org/10.1109/JSTARS.2021.3130763. PDF nhóm có: `Nighttime_Vitality_and_Its_Relationship_to_Urban_Diversity_An_Exploratory_Analysis_in_Shenzhen_China.pdf`.
- **[R4]** Wan, W., Chen, H., Yang, X., Li, R., Cui, Y., & Hu, Y. (2024). Identifying the Hierarchical Structure of Nighttime Economic Agglomerations Based on the Fusion of Multisource Data. *ISPRS International Journal of Geo-Information*, 13(6), 188. https://doi.org/10.3390/ijgi13060188. [Full text](https://www.mdpi.com/2220-9964/13/6/188), §2.2–2.3 equation (3), §3.2 validation, §4.3 limitations.
- **[R5]** Ren, Z., Liu, Y., Chen, B., & Xu, B. (2020). Where Does Nighttime Light Come From? Insights from Source Detection and Error Attribution. *Remote Sensing*, 12(12), 1922. https://doi.org/10.3390/rs12121922. [Full text](https://www.mdpi.com/2072-4292/12/12/1922). PDF nhóm có: `remotesensing-12-01922-v2.pdf`. §2 Data (tr. 2–3), §3.1 POTLUM, §3.2–3.3 PPI/SSI (tr. 5–6), Tables 3–4 (tr. 7), §5 Discussion.
- **[R6]** Liu, X., Lin, X., Zeng, R., Yang, Y., & Liu, Z. (2026). Measuring Late-Night Vitality in Chengdu Using NPP-VIIRS Nighttime Light Data: Spatiotemporal Patterns and Policy Responses. *Land*, 15(12), 2447. https://doi.org/10.3390/land15122447. PDF nhóm có: `land-15-02447.pdf`. §2.3.4–2.3.7, tr. 6–9; §5 limitations, tr. 20.

### 13.2. Nghiên cứu cần đọc tiếp để chốt literature gap (không coi như đã đọc toàn văn)

- **[R7]** Li, X., Ge, L., & Chen, X. (2014). Quantifying Contribution of Land Use Types to Nighttime Light Using an Unmixing Model. *IEEE Geoscience and Remote Sensing Letters*, 11, 1667–1671. Ref. 18 trong Ren. Tìm DOI/phiên bản hợp pháp và đọc đầy đủ.
- **[R8]** Chen, Z., Yu, B., Ta, N., Shi, K., Yang, C., Wang, C., Zhao, X., Deng, S., & Wu, J. (2019). Delineating Seasonal Relationships Between Suomi NPP-VIIRS Nighttime Light and Human Activity Across Shanghai, China. *IEEE Journal of Selected Topics in Applied Earth Observations and Remote Sensing*, 12, 4275–4283. Ref. 20 trong Ren.
- **[R9]** Ma, T. (2018). An Estimate of the Pixel-Level Connection between Visible Infrared Imaging Radiometer Suite Day/Night Band (VIIRS DNB) Nighttime Lights and Land Features across China. *Remote Sensing*, 10(5), 723. https://doi.org/10.3390/rs10050723.
- **[R10]** Li, M., et al. (2024). Quantifying the nighttime economy–housing separation from a human activity standpoint: A case study in Shenzhen, China. *Cities*, 104894. https://doi.org/10.1016/j.cities.2024.104894. Đã kiểm tra abstract/method scope; dữ liệu điện thoại, không phải radiance unmixing.
- **[R11]** Guo, B., Hu, D., & Zheng, Q. (2023). Potentiality of SDGSAT-1 glimmer imagery to investigate the spatial variability in nighttime lights. *International Journal of Applied Earth Observation and Geoinformation*, 103313. https://doi.org/10.1016/j.jag.2023.103313. Tham khảo high-resolution validation.
- **[R12]** Quantifying nighttime light emission by land use from the stratosphere (2023). *Journal of Quantitative Spectroscopy and Radiative Transfer*, 310, 108739. https://doi.org/10.1016/j.jqsrt.2023.108739. Tham khảo sự khác biệt về cường độ sáng theo land-use.
- **[R13]** The Spatial Pattern and Influencing Factors of China's Nighttime Economy Utilizing POI and Remote Sensing Data (2024). *Applied Sciences*, 14(1), 400. https://doi.org/10.3390/app14010400. Đọc full text trước khi kết luận.
- **[R14]** Nighttime light remote sensing for urban applications: Progress, challenges, and prospects (2023). [Bản toàn văn lưu trữ tại PolyU](https://ira.lib.polyu.edu.hk/bitstream/10397/102180/1/1-s2.0-S0924271623001521-main.pdf). Đã xác định mục 5.1.2 về phân rã nguồn biến động NTL; đọc toàn văn khi lập review.
- **[R15]** Bài về góc quan sát Black Marble và nighttime economic agglomeration (2024), https://doi.org/10.1007/s12061-024-09616-4. Kiểm tra đầy đủ bibliographic metadata và method.

Search terms đề xuất: `nighttime economy radiance source separation`, `nighttime lights temporal unmixing commercial residential`, `POI assisted light source decomposition`, `nighttime economy Vietnam VIIRS` và từ khóa tiếng Trung tương đương. Lưu evidence table cho từng paper: input, time window, definition, output unit, source separation/aggregation, ground truth, validation, limitation và DOI. Không đánh đồng “extraction of night economy agglomeration” với “unmixing nighttime light radiance”.

### 13.3. Nguồn chính sách và dữ liệu chính thức

- **[P1]** Quyết định số 1129/QĐ-TTg ngày 27/07/2020 phê duyệt Đề án phát triển kinh tế ban đêm ở Việt Nam. [Văn bản Chính phủ](https://chinhphu.vn/default.aspx?docid=200607&pageid=27160). Cần đọc văn bản và tài liệu địa phương khi xây treatment; không giả định có chỉ số định lượng quốc gia đã được xác định sẵn.
- Các link data D01–D18 ở §5 dẫn đến danh mục/đơn vị chính thức. Agent kiểm tra metadata và tình trạng tải thực tế trước mỗi run; catalog availability không đồng nghĩa valid coverage từng pixel. 
- Geofabrik snapshot archive audit ở §5.3 là thống kê của nhóm từ shapefile, không trích dẫn như số liệu thống kê chính thức về cơ sở hoạt động kinh tế. 
- Nguồn OSM: © OpenStreetMap contributors, https://www.openstreetmap.org/copyright ; có thể dùng Geofabrik làm đường tải và ghi provenance/version.

---

## 14. Tóm tắt quyết định có thể chuyển giao cho agent

**Hướng chính:** Phân rã ánh sáng ban đêm VIIRS theo chuỗi thời gian có ràng buộc, dùng POI lịch sử và chức năng đất hỗ trợ, nhằm ước tính radiance gắn với kinh tế đêm nghĩa hẹp tại Việt Nam 2020–2024.

**Phương pháp nền tảng:** Ren (POTLUM) + Liu (UAR/background) + Lin (scope). Cui/Wan là đối chứng về composite/nhận diện cluster.

**Dữ liệu tối thiểu:** VIIRS Monthly + QA; Dynamic World built-up; OSM historical POI/landuse/roads/buildings; ranh giới cố định; WorldPop; anchor labels độc lập.

**Bắt đầu:** inventory repo → Hà Nội 2024 → anchors → identifiability → M0/M1/M2/M3 → holdout → M4 nếu cần → 5 năm → validation/expansion.

**Giới hạn cốt lõi:** VIIRS không trực tiếp quan sát nguồn sáng hoặc giao dịch, OSM không đầy đủ, profile có thể đồng tuyến, chiếu sáng thụ động không đồng nghĩa hoạt động. Chỉ tuyên bố mức đóng góp được bằng chứng hỗ trợ. Không có kết quả thực nghiệm nào của Vietnamese unmixing đã được hoàn thành trong tài liệu này.

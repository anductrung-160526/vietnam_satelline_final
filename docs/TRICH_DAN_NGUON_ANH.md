# Nguồn dữ liệu và trích dẫn

Khi sử dụng bộ dữ liệu `VN_NTL_Panel_2004_2025`, đề nghị trích dẫn các nguồn gốc dưới đây.

## 1. Ảnh vệ tinh ánh sáng ban đêm

### DMSP-OLS (2004–2013)
- Sản phẩm: Version 4 DMSP-OLS Nighttime Lights Time Series, băng `stable_lights`
  (ảnh tổng hợp năm, ~1 km, giá trị số DN 0–63).
- Bộ sưu tập Google Earth Engine: `NOAA/DMSP-OLS/NIGHTTIME_LIGHTS`.
- Ghi nguồn theo yêu cầu của nhà cung cấp: *Image and data processing by NOAA's National
  Geophysical Data Center. DMSP data collected by US Air Force Weather Agency.*
- Trích dẫn: Baugh, K., Elvidge, C. D., Ghosh, T., & Ziskin, D. (2010). Development of a
  2009 Stable Lights Product using DMSP-OLS data. *Proceedings of the Asia-Pacific Advanced
  Network*, 30, 114–130.

### SNPP-VIIRS Day/Night Band (2013–2025)
- Sản phẩm: VIIRS Nighttime Day/Night Band Composites Version 1, ảnh tổng hợp tháng
  (~500 m, nW/cm²/sr), Earth Observation Group, Payne Institute for Public Policy,
  Colorado School of Mines.
- Bộ sưu tập Google Earth Engine: `NOAA/VIIRS/DNB/MONTHLY_V1/VCMSLCFG` (đã hiệu chỉnh ánh
  sáng tán xạ); tháng không có ảnh ở bộ này dùng `NOAA/VIIRS/DNB/MONTHLY_V1/VCMCFG`.
- Trích dẫn: Elvidge, C. D., Baugh, K., Zhizhin, M., Hsu, F. C., & Ghosh, T. (2017). VIIRS
  night-time lights. *International Journal of Remote Sensing*, 38(21), 5860–5879.

## 2. Nền tảng truy xuất ảnh
- Gorelick, N., Hancher, M., Dixon, M., Ilyushchenko, S., Thau, D., & Moore, R. (2017).
  Google Earth Engine: Planetary-scale geospatial analysis for everyone. *Remote Sensing of
  Environment*, 202, 18–27.

## 3. Dữ liệu phụ trợ
- **Ranh giới hành chính:** GADM, Database of Global Administrative Areas, phiên bản 4.1
  (https://gadm.org), 63 tỉnh, thành phố trước sáp nhập; mã tỉnh theo danh mục đơn vị hành
  chính của Cục Thống kê.
- **Dân số lưới** (dùng cho chỉ số kinh tế đêm): WorldPop (www.worldpop.org), năm 2020.
  Tatem, A. J. (2017). WorldPop, open data for spatial demography. *Scientific Data*, 4, 170004.
- **Đường giao thông và điểm dịch vụ ban đêm** (dùng cho chỉ số kinh tế đêm): © OpenStreetMap
  contributors, cấp phép theo Open Database License (ODbL).

## 4. Phương pháp riêng của bộ dữ liệu
- Hiệu chỉnh liên kết DMSP–VIIRS: mô hình hồi quy log–log tự khớp trên năm chồng lấn 2013 của
  chính bộ dữ liệu (63 tỉnh), quy DMSP về thang VIIRS. Tham số: `metadata/hieu_chinh_dmsp_viirs.json`.
- Chỉ số kinh tế đêm (NEI): `docs/CHI_SO_KINH_TE_DEM.md`, tham số: `metadata/nei_method.json`.

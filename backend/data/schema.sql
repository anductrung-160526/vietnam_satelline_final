-- VNGISDash: lớp đọc cho web. Mọi con số ở đây do backend/core/chi_so.py tính ra;
-- build_indices.py chỉ nạp CSV của data_processed vào đây, không tính thêm gì.
--
-- Tên cột của các bảng SỐ LIỆU bằng tiếng Anh và phải TRÙNG KHỚP tên cột trong
-- data_processed/*.csv (xem bảng mô tả trường trong CLAUDE.md). Lệch tên thì dòng vẫn
-- vào bảng nhưng cột để rỗng và không có gì báo lỗi — đã xảy ra thật.
-- Hai bảng cog_image và source_image là sổ tay nội bộ của app chứ không phải cột dữ
-- liệu, nhưng vẫn đặt tên tiếng Anh để cả cơ sở dữ liệu nhất quán một thứ tiếng.

CREATE TABLE IF NOT EXISTS province(
  province_code TEXT PRIMARY KEY,
  number        INTEGER NOT NULL,
  province_name TEXT NOT NULL,
  slug          TEXT NOT NULL,
  gid_1         TEXT
);

-- Chỉ số ảnh đêm theo năm: DMSP 2004-2013, VIIRS 2014-2025.
CREATE TABLE IF NOT EXISTS ntl_annual(
  province_code TEXT NOT NULL, province_name TEXT, year INTEGER NOT NULL, source TEXT,
  sol REAL,                  -- tổng ánh sáng đêm (mọi nguồn), SAU khi lọc nền; phần kinh tế đêm là nei_annual.l_ne
  sol_raw REAL,              -- tổng trước khi trừ nền, để đo tác động bước lọc
  background_threshold REAL, -- ngưỡng nền: VIIRS 0,5; DMSP 0 (stable_lights đã loại nền)
  background_pixels INTEGER, -- số điểm dưới ngưỡng nền
  sol_density REAL,          -- mật độ: sol / area_km2
  sol_change_pct REAL,       -- % so năm trước, CHỈ trong cùng một nguồn
  -- Sau hiệu chỉnh liên kết DMSP->VIIRS: so sánh được xuyên mốc 2013.
  -- Chỉ sol_cal. Night Data Dictionary ghi rõ "không thêm field sol_density_cal vào
  -- dictionary", và sol_change_cal_pct cũng không có trong từ điển: chuỗi đã hiệu
  -- chỉnh là một chế độ xem ghi ở light_basis, không phải bộ cột song song.
  sol_cal REAL,
  rad_mean REAL,             -- trung bình mỗi điểm ảnh
  rad_std REAL,              -- độ lệch chuẩn
  rad_min REAL, rad_max REAL,
  rad_cv REAL,               -- std/mean: chênh lệch sáng-tối trong tỉnh
  valid_pixels INTEGER,      -- số điểm ảnh có dữ liệu
  lit_pixels INTEGER,        -- số điểm vượt ngưỡng sáng
  lit_area_km2 REAL,         -- diện tích được chiếu sáng
  lit_area_pct REAL,         -- lit_area_km2 / area_km2
  lit_pixel_pct REAL,        -- lit_pixels / valid_pixels
  lit_sol REAL,              -- tổng bức xạ chỉ trên vùng sáng
  lit_threshold REAL,        -- ngưỡng đã dùng: VIIRS 1,5 nW/cm²/sr, DMSP DN 5
  cloud_free_obs REAL,       -- số lượt quan sát sạch mây trung bình (trống với DMSP)
  area_km2 REAL,
  note TEXT, calibration TEXT, status TEXT,
  -- Cờ theo CL_OBS_STATUS của IMF: A bình thường · B đứt gãy chuỗi do đổi vệ tinh
  -- · L có ảnh nhưng không pixel nào hợp lệ · O không có ảnh · U kém tin cậy.
  obs_status TEXT,
  PRIMARY KEY(province_code,year)
);

-- Chỉ số ảnh đêm theo THÁNG: VIIRS 2013-2025. DMSP không có vì NOAA chỉ phát hành
-- sản phẩm tổng hợp năm. Tháng 2013 có mặt ở đây nhưng không vào chuỗi chỉ số năm.
CREATE TABLE IF NOT EXISTS ntl_monthly(
  province_code TEXT NOT NULL, province_name TEXT,
  year INTEGER NOT NULL, month INTEGER NOT NULL,
  period TEXT, source TEXT,
  sol REAL, sol_raw REAL,
  background_threshold REAL, background_pixels INTEGER,
  sol_density REAL,
  sol_change_yoy_pct REAL,   -- so với cùng tháng năm trước
  sol_change_mom_pct REAL,   -- so với tháng liền trước; trống nếu tháng trước thiếu
  sol_ma3 REAL,              -- trung bình trượt 3 tháng, làm mượt dao động mùa
  rad_mean REAL, rad_std REAL, rad_min REAL, rad_max REAL, rad_cv REAL,
  valid_pixels INTEGER, lit_pixels INTEGER,
  lit_area_km2 REAL, lit_area_pct REAL, lit_pixel_pct REAL, lit_sol REAL,
  lit_threshold REAL,
  cloud_free_obs REAL,       -- ít lượt quan sát sạch mây thì con số tháng đó kém tin cậy
  area_km2 REAL,
  calibration TEXT, status TEXT, obs_status TEXT,
  PRIMARY KEY(province_code,year,month)
);

-- Không có bảng day_annual: Night Data Dictionary không định nghĩa chỉ số ảnh ngày,
-- và phạm vi dự án đã thu về chỉ còn kinh tế đêm.

-- Chỉ số kinh tế do giảng viên cung cấp. Bảng rỗng là trạng thái hợp lệ: app vẫn chạy.
CREATE TABLE IF NOT EXISTS economy(
  province_code TEXT NOT NULL, year INTEGER NOT NULL,
  population REAL,            -- dân số trung bình năm
  grdp REAL,                  -- GRDP của cơ sở giá ghi ở grdp_price_basis
  -- Hai cột tách theo cơ sở giá, để bộ lọc bày được cả hai cạnh nhau. Một dòng
  -- economy chỉ mang MỘT cơ sở giá, nên build_indices rót grdp vào đúng cột theo
  -- grdp_price_basis; CSV nào có sẵn hai cột thì nạp thẳng.
  grdp_so_sanh REAL,          -- giá so sánh, năm gốc 2010
  grdp_hien_hanh REAL,        -- giá hiện hành
  gdp REAL,                   -- giữ tên cũ để không phá dữ liệu đã nạp
  gdp_per_capita REAL,
  -- 'so_sanh' hoặc 'hien_hanh'. Trường quan trọng nhất của bảng này: GRDP giá hiện hành
  -- làm hệ số co giãn bị lạm phát thổi lên, vì GRDP danh nghĩa tăng một phần chỉ vì giá
  -- còn ánh sáng không phản ứng với giá.
  grdp_price_basis TEXT,
  source TEXT,
  PRIMARY KEY(province_code,year)
);

-- Chỉ số kinh tế đêm (NEI) theo năm, VIIRS 2014–2025. Tính offline bằng
-- research/nei/02_extract_L_NE.py --official, nạp bằng python -m backend.data.load_nei.
-- NTL = L_res + L_road + L_ind + L_NE + ε. Bảng rỗng là trạng thái hợp lệ: app vẫn chạy.
CREATE TABLE IF NOT EXISTS nei_annual(
  province_code TEXT NOT NULL, province_name TEXT,
  year INTEGER NOT NULL,
  month INTEGER NOT NULL DEFAULT 0,  -- luôn 0: dòng theo năm
  period TEXT, frequency TEXT, source TEXT,
  area_km2 REAL,             -- diện tích tự nhiên, cùng định nghĩa ntl_annual
  l_res_road REAL,           -- ánh sáng nhà ở + đường do mô hình OLS dự đoán
  l_ne REAL,                 -- ánh sáng kinh tế đêm: phần dư vượt ngưỡng ở ô có quán, không bị che
  -- 100 × l_ne / tổng ánh sáng theo ô 500 m của bước NEI. Mẫu số KHÔNG phải sol và
  -- không lưu ở bảng này; không chia l_ne cho sol.
  nei_pct REAL,
  PRIMARY KEY(province_code,year)
);

-- NEI theo tháng: cùng cột, month 1..12, mỗi tháng một mô hình riêng trên ảnh tháng.
-- Tỉnh-tháng không có ô hợp lệ (mây, thiếu ảnh) thì không có dòng, không nội suy.
CREATE TABLE IF NOT EXISTS nei_monthly(
  province_code TEXT NOT NULL, province_name TEXT,
  year INTEGER NOT NULL, month INTEGER NOT NULL,
  period TEXT, frequency TEXT, source TEXT,
  area_km2 REAL, l_res_road REAL, l_ne REAL,
  nei_pct REAL,              -- 100 × l_ne / tổng ánh sáng theo ô của tháng đó; KHÔNG phải sol
  PRIMARY KEY(province_code,year,month)
);

-- Mỗi lần nạp nei_annual/nei_monthly một dòng: truy được bảng đang dùng đến từ tệp nào.
CREATE TABLE IF NOT EXISTS nei_provenance(
  loaded_at TEXT PRIMARY KEY, csv_path TEXT NOT NULL, csv_sha256 TEXT NOT NULL,
  method_path TEXT, method_sha256 TEXT, rows INTEGER NOT NULL
);

-- Ảnh COG phục vụ bản đồ: mỗi (loại, năm, tháng) một ảnh. Sổ tay nội bộ của app.
CREATE TABLE IF NOT EXISTS cog_image(
  kind TEXT NOT NULL,          -- 'NTL' hoặc 'DAY'
  year INTEGER NOT NULL,
  -- 0 = ảnh tổng hợp cả năm; 1..12 = ảnh của tháng đó. Dùng 0 chứ không phải NULL vì
  -- NULL trong khoá chính của SQLite không coi là trùng nhau, sẽ sinh ra dòng lặp.
  month INTEGER NOT NULL DEFAULT 0,
  path TEXT NOT NULL,          -- đường dẫn cục bộ hoặc gs:// cho TiTiler
  source TEXT,
  size_bytes INTEGER,
  -- Phạm vi ảnh (WGS84). Thiếu nó thì bản đồ xin ô khắp thế giới và TiTiler trả 500
  -- cho mọi ô nằm ngoài ảnh.
  west REAL, south REAL, east REAL, north REAL,
  PRIMARY KEY(kind,year,month)
);

-- Ảnh gốc ở tầng lạnh (ổ E / NAS). Chỉ ghi nhận, không phục vụ qua đám mây.
CREATE TABLE IF NOT EXISTS source_image(
  kind TEXT NOT NULL, year INTEGER NOT NULL,
  path TEXT NOT NULL, size_bytes INTEGER, note TEXT,
  PRIMARY KEY(kind,year)
);

CREATE INDEX IF NOT EXISTS ix_ntl_year ON ntl_annual(year);
CREATE INDEX IF NOT EXISTS ix_ntl_thang ON ntl_monthly(year,month);
CREATE INDEX IF NOT EXISTS ix_nei_year ON nei_annual(year);

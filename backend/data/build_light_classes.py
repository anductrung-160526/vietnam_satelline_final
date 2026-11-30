r"""Năm mức sáng, mốc đặt bằng Jenks Natural Breaks theo Li, Chen & Ma (2024).

Mốc tính MỘT LẦN trên ảnh trung bình của toàn bộ giai đoạn, rồi áp cố định cho mọi
năm và mọi tỉnh. Lớp 0 ("Không sáng") không do Jenks tạo ra: VIIRS dưới ngưỡng nền
0,5; DMSP là DN 0. Jenks k=4 chia các mã 1..4. Bằng mốc thì thuộc lớp cao hơn.

Hai nguồn có hai bộ mốc RIÊNG vì hai thang đo khác nhau (VIIRS nW/cm²/sr, DMSP DN);
không bao giờ dùng chéo. Chi tiết phương pháp và trích dẫn: backend/core/jenks.py,
docs/PHAN_LOP_SANG_PHAN_D.md.

Đây là quy ước phân loại thống kê, không phải chuẩn phân lớp kinh tế hay đô thị.

    python -m backend.data.build_light_classes --root E:\SatelliteData --source VIIRS
    python -m backend.data.build_light_classes --root E:\SatelliteData --source DMSP
"""
import argparse
import csv
from datetime import datetime
import json
from pathlib import Path
import sqlite3

import numpy as np
import rasterio
from rasterio.shutil import copy as raster_copy

from ..core import jenks
from .calculate_ntl import windows, pixel_area_km2
from .load_demo import backup_database, SCHEMA
from .prepare_grdp import provinces

METHOD_VERSION = 'night_brightness_classes_jenks_v1'
# Lượt Jenks không có năm tham chiếu; cột reference_year là NOT NULL trong schema nên
# ghi 0 với nghĩa "mốc từ ảnh trung bình toàn giai đoạn", giai đoạn ghi ở method.json.
KHONG_CO_NAM_THAM_CHIEU = 0


def validate_breaks(breaks, source='VIIRS'):
    """Chuyển cho backend/core/jenks.py; cũng là chốt chặn dùng chéo hai nguồn."""
    return jenks.validate_breaks(breaks, source)


def validate_radiance(image):
    valid_bands = image.count == 1 or (image.count == 2 and image.descriptions == ('avg_rad', 'cf_cvg'))
    if not valid_bands or image.scales[0] != 1 or image.offsets[0] != 0:
        raise ValueError('Cần băng bức xạ đã xử lý scale=1, offset=0; một băng hoặc avg_rad/cf_cvg.')


def mean_period_image(assets, source, expected_codes=None):
    """Ảnh trung bình từng pixel của các năm trong giai đoạn của nguồn (bước 2 của bài).

    Chỉ dùng ảnh THEO NĂM (month=0): VIIRS 2014-2025 (không lấy 2013), DMSP 2004-2013.
    Mỗi pixel lấy trung bình trên những năm nó có giá trị hợp lệ; năm thiếu không bị
    coi là 0. Gộp pixel của 63 ảnh tỉnh thành một tập: pixel giao biên tỉnh có thể
    LẶP giữa hai tỉnh, và Jenks tính theo số pixel chứ không theo diện tích.

    Trả (giá trị pixel của ảnh trung bình đã bỏ lớp 0, metadata).
    """
    info = jenks.spec(source)
    dau, cuoi = info['years']
    expected = expected_codes or {p['ma_tinh'] for p in provinces()}
    annual = [r for r in assets if not r['month'] and dau <= r['year'] <= cuoi]
    if not annual:
        raise ValueError(f'Không có ảnh {source} theo năm trong {dau}-{cuoi}; không khớp mốc từ tập rỗng.')
    years = sorted({r['year'] for r in annual})
    by_province = {}
    for row in annual:
        by_province.setdefault(row['province_code'], []).append(row)
    thieu_nam = [y for y in range(dau, cuoi + 1) if y not in years]
    thieu_tinh = sorted(expected - set(by_province))
    if thieu_nam:
        print(f'CẢNH BÁO: giai đoạn {source} chỉ có {len(years)}/{cuoi - dau + 1} năm '
              f'({years[0]}-{years[-1]}); thiếu {thieu_nam}. Mốc khớp trên giai đoạn '
              'KHÔNG đủ, đã ghi vào method.json.', flush=True)
    if thieu_tinh:
        print(f'CẢNH BÁO: thiếu ảnh năm của {len(thieu_tinh)} tỉnh: {thieu_tinh}.', flush=True)
    samples = []
    for code, rows in sorted(by_province.items()):
        total = count = None
        grid = None
        for row in sorted(rows, key=lambda r: r['year']):
            with rasterio.open(row['path']) as image:
                validate_radiance(image)
                if image.scales[0] != 1 or image.offsets[0] != 0:
                    raise ValueError('Cần chuẩn hóa scale/offset bức xạ trước khi chọn ngưỡng.')
                if grid is None:
                    grid = (image.shape, image.crs, image.transform)
                    total = np.zeros(image.shape, dtype='float64')
                    count = np.zeros(image.shape, dtype='int64')
                elif (image.shape, image.crs, image.transform) != grid:
                    raise ValueError(f'Ảnh các năm của tỉnh {code} không cùng lưới; '
                                     'không trung bình theo pixel trên lưới khác nhau.')
                for window in windows(image.height, image.width):
                    data = image.read(1, window=window).astype(float)
                    valid = (image.read_masks(1, window=window).astype(bool)
                             & np.isfinite(data) & (data != -9999))
                    if (data[valid] < 0).any():
                        raise ValueError(f'Ảnh đã xử lý còn bức xạ âm: {row["path"]}')
                    piece = window.toslices()
                    total[piece] += np.where(valid, data, 0.0)
                    count[piece] += valid
        mean = np.divide(total, count, out=np.full(total.shape, np.nan), where=count > 0)
        if info['bin_mode'] == 'integer':
            # Thang DMSP là DN nguyên 0-63, nên ảnh trung bình phải quy về DN nguyên
            # trước khi đặt mốc; nếu không, mốc rơi vào giá trị không tồn tại trên
            # thang của ảnh từng năm mà bộ mốc sẽ được áp lên.
            mean = np.rint(mean)
        values = mean[np.isfinite(mean) & (mean >= info['floor'])]
        if values.size:
            samples.append(values.astype('float64'))
    if not samples:
        raise ValueError(f'Ảnh trung bình {source} không có pixel nào trên ngưỡng lớp 0.')
    meta = dict(source=source, mean_period_years=years, mean_period_complete=not thieu_nam,
                missing_years=thieu_nam, provinces=len(by_province),
                missing_provinces=thieu_tinh,
                sampling='Pixel của ảnh trung bình toàn giai đoạn, gộp 63 ảnh tỉnh; '
                         'pixel giao biên có thể lặp giữa tỉnh, Jenks tính theo số pixel '
                         'chứ không theo diện tích.')
    return np.concatenate(samples), meta


def choose_thresholds(assets, source='VIIRS', bins=None, expected_codes=None, scale='linear', cap=None):
    """Bốn mốc Jenks của một nguồn: [cận dưới lớp 1, j1, j2, j3]. Không phân vị."""
    values, meta = mean_period_image(assets, source, expected_codes)
    breaks, detail = jenks.breaks_from_values(values, source, bins, scale, cap)
    return breaks, dict(meta, **detail)


def validate_method(method, kind):
    """method.json của lượt cũ phải cùng phương pháp VÀ cùng nguồn mới dùng lại được."""
    breaks = method.get('breaks')
    if method.get('method') != jenks.METHOD_NAME:
        raise ValueError(f'method.json không phải {jenks.METHOD_NAME}; bộ mốc cũ '
                         '(0,5 · 1,5 · P50 · P90) đã bị thay, phải chạy lại từ đầu.')
    if method.get('source') != kind:
        raise ValueError(f'method.json của nguồn {method.get("source")!r}, không áp cho {kind}.')
    if method.get('reference_year') != KHONG_CO_NAM_THAM_CHIEU or method.get('status') != 'empirical_demo':
        raise ValueError('method.json không khớp phương pháp Jenks (không có năm tham chiếu).')
    return validate_breaks(breaks, kind)


def classify_image(source, target, breaks, reference_year=None, kind='VIIRS'):
    """Mỗi pixel hợp lệ thuộc đúng một lớp 0..4; NoData=255, không biến mây thành tối."""
    validate_breaks(breaks, kind)
    areas = np.zeros(5)
    target = Path(target)
    temporary = target.with_suffix('.temporary.tif')
    try:
        with rasterio.open(source) as image:
            validate_radiance(image)
            profile = image.profile.copy()
            profile.update(driver='GTiff', dtype='uint8', count=1, nodata=255,
                           compress='DEFLATE', predictor=1, tiled=True, blockxsize=256, blockysize=256)
            with rasterio.open(temporary, 'w', **profile) as result:
                for window in windows(image.height, image.width):
                    data = image.read(1, window=window).astype(float)
                    valid = image.read_masks(1, window=window).astype(bool) & np.isfinite(data) & (data != -9999)
                    if (data[valid] < 0).any():
                        raise ValueError('Ảnh đã xử lý còn bức xạ âm; cần kiểm tra trước khi phân lớp.')
                    classes = np.digitize(data, breaks, right=False).astype('uint8')
                    classes[~valid] = 255
                    result.write(classes, 1, window=window)
                    weights = np.broadcast_to(pixel_area_km2(image.transform, window, image.crs), data.shape)
                    for index in range(5):
                        areas[index] += float(weights[classes == index].sum())
                result.set_band_description(1, 'light_class')
                result.update_tags(THRESHOLDS=json.dumps(breaks), METHOD=jenks.METHOD_NAME,
                                   CODE_VERSION=jenks.CODE_VERSION, KIND=kind,
                                   UNIT=jenks.spec(kind)['unit'],
                                   BOUNDARY_RULE='source_intersecting_pixel', SOURCE_IMAGE=str(source),
                                   REFERENCE_YEAR=str(reference_year) if reference_year is not None else 'test_or_unspecified')
        raster_copy(temporary, target, driver='COG', COMPRESS='DEFLATE', RESAMPLING='NEAREST')
    finally:
        temporary.unlink(missing_ok=True)
    return areas.tolist()


def saved_areas(target, source, breaks, reference_year, details=False, area_weights=None, kind='VIIRS'):
    """Đọc diện tích từ COG đã tạo; chỉ dùng lại khi khớp nguồn và phương pháp."""
    areas = np.zeros(5)
    valid_pixels = nodata_pixels = 0
    valid_area = lit_area = 0.0
    validate_breaks(breaks, kind)
    # Diện tích sáng tính TRỰC TIẾP từ ngưỡng sáng của nguồn, không suy từ mã lớp:
    # mốc Jenks không còn trùng ngưỡng sáng như bộ 0,5 · 1,5 · P50 · P90 trước đây.
    nguong_sang = jenks.NGUONG_SANG[kind]
    with rasterio.open(target) as image, rasterio.open(source) as original:
        validate_radiance(original)
        tags = image.tags()
        if (json.loads(tags.get('THRESHOLDS', 'null')) != breaks
                or tags.get('REFERENCE_YEAR') != str(reference_year)
                or Path(tags.get('SOURCE_IMAGE', '')).resolve() != Path(source).resolve()
                or image.count != 1 or image.dtypes[0] != 'uint8' or image.nodata != 255
                or image.crs != original.crs or image.transform != original.transform
                or image.shape != original.shape):
            raise ValueError(f'Ảnh phân lớp không khớp nguồn/ngưỡng: {target}')
        for window in windows(image.height, image.width):
            values = image.read(1, window=window)
            valid = image.read_masks(1, window=window).astype(bool)
            source_data = original.read(1, window=window)
            source_valid = (original.read_masks(1, window=window).astype(bool)
                            & np.isfinite(source_data) & (source_data != -9999))
            if not np.array_equal(valid, source_valid) or (values[valid] > 4).any():
                raise ValueError(f'Mask hoặc mã lớp không hợp lệ: {target}')
            expected = np.digitize(source_data[source_valid], breaks, right=False)
            if ((source_data[source_valid] < 0).any() or (values[~valid] != 255).any()
                    or not np.array_equal(values[valid], expected)):
                raise ValueError(f'Giá trị lớp không khớp ngưỡng/NoData của ảnh nguồn: {target}')
            weights = (area_weights[window.toslices()] if area_weights is not None else
                       np.broadcast_to(pixel_area_km2(image.transform, window, image.crs), values.shape))
            effective = valid & (weights > 0)
            valid_pixels += int(effective.sum())
            nodata_pixels += int((~effective).sum())
            valid_area += float(weights[effective].sum())
            lit_area += float(weights[effective & (source_data >= nguong_sang)].sum())
            for index in range(5):
                areas[index] += float(weights[effective & (values == index)].sum())
    error = float(areas.sum()) - valid_area
    if not np.isclose(areas.sum(), valid_area, rtol=1e-10, atol=1e-8):
        raise ValueError(f'Tổng diện tích lớp không bằng diện tích hợp lệ: {target}')
    result = dict(areas=areas.tolist(), valid_pixels=valid_pixels, nodata_pixels=nodata_pixels,
                  valid_area_km2=valid_area, lit_area_km2=lit_area,
                  lit_threshold=nguong_sang, area_balance_error_km2=error)
    return result if details else result['areas']


def province_areas(connection, assets, areas_csv=None):
    """Mẫu số tự nhiên từ bảng chỉ số đã nạp, hoặc CSV diện tích phần A chỉ định rõ."""
    explicit = {}
    if areas_csv is not None:
        with Path(areas_csv).open(encoding='utf-8-sig', newline='') as stream:
            for row in csv.DictReader(stream):
                code, value = row['province_code'].zfill(2), float(row['area_km2'])
                if code in explicit or not np.isfinite(value) or value <= 0:
                    raise ValueError('CSV diện tích phải có mã duy nhất, diện tích hữu hạn dương.')
                explicit[code] = value
    result = {}
    for row in assets:
        key = (row['province_code'], row['year'], row['month'])
        if areas_csv is not None:
            result[key] = (explicit.get(key[0]), str(Path(areas_csv).resolve()))
            continue
        table = 'ntl_monthly' if row['month'] else 'ntl_annual'
        query = f'SELECT area_km2 FROM {table} WHERE province_code=? AND year=?'
        args = [row['province_code'], row['year']]
        if row['month']:
            query += ' AND month=?'
            args.append(row['month'])
        found = connection.execute(query, args).fetchone()
        value = found[0] if found else None
        result[key] = (float(value) if value is not None and np.isfinite(value) and value > 0 else None,
                       table+'.area_km2')
    return result


def write_report(path, rows):
    """UTF-8 BOM để Excel Windows đọc tiếng Việt; thay file sau khi ghi xong."""
    temporary = path.with_suffix('.csv.tmp')
    with temporary.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(path)


def build(root, db, kind='VIIRS', resume_dir=None, areas_csv=None,
          area_model=None, method_file=None, reuse_registered=False, bins=None, scale='linear', cap=None):
    root, db = Path(root).resolve(), Path(db)
    info = jenks.spec(kind)
    unit, (nam_dau, nam_cuoi) = info['unit'], info['years']
    reference_year = KHONG_CO_NAM_THAM_CHIEU
    # Đọc UTF-8 ngay từ đầu: Windows có thể mặc định cp1252.
    schema_sql = SCHEMA.read_text(encoding='utf-8')
    with sqlite3.connect(db) as connection:
        connection.row_factory = sqlite3.Row
        assets = [dict(r) for r in connection.execute(
            "SELECT * FROM demo_asset WHERE kind='processed' AND source=? AND year BETWEEN ? AND ?",
            (kind, nam_dau, nam_cuoi))]
        denominators = province_areas(connection, assets, areas_csv)
        registered = {(r['province_code'], r['year'], r['month']): r['path'] for r in connection.execute(
            "SELECT * FROM demo_asset WHERE kind='classes'")} if reuse_registered else {}
    fractional = area_model is not None
    version = METHOD_VERSION + ('_fractional' if fractional else '')
    if fractional:
        for row in assets:
            key = (row['province_code'], row['year'], row['month'])
            expected = area_model.areas[row['province_code']]
            if areas_csv is not None and (denominators[key][0] is None or not np.isclose(denominators[key][0], expected, rtol=1e-8)):
                raise ValueError('CSV diện tích không khớp ranh giới đã xác minh; không trộn hai mẫu số.')
            denominators[key] = (expected, 'verified_polygon_epsg6933:'+area_model.metadata['sha256'])
    if not assets:
        raise ValueError(f'Chưa nạp ảnh {kind} {nam_dau}-{nam_cuoi} cho demo; chạy load_demo trước.')
    for row in assets:
        if not Path(row['path']).resolve().is_relative_to(root):
            raise ValueError('Ảnh tham chiếu nằm ngoài --root.')
    if resume_dir is not None:
        directory = Path(resume_dir).resolve()
        if not directory.is_relative_to(root/'cog/light_classes'):
            raise ValueError('Thư mục tiếp tục phải nằm trong <root>/cog/light_classes.')
        method = json.loads((directory/'method.json').read_text(encoding='utf-8'))
        breaks = validate_method(method, kind)
        print(f'Tiếp tục từ: {directory}', flush=True)
    elif method_file is not None:
        method = json.loads(Path(method_file).read_text(encoding='utf-8'))
        breaks = validate_method(method, kind)
        directory = root/'cog/light_classes'/datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        directory.mkdir(parents=True)
        method = dict(method, preserved_reference_snapshot=str(Path(method_file).resolve()))
        (directory/'method.json').write_text(json.dumps(method, ensure_ascii=False, indent=2), encoding='utf-8')
    else:
        breaks, detail = choose_thresholds(assets, kind, bins, scale=scale, cap=cap)
        directory = root/'cog/light_classes'/datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        directory.mkdir(parents=True, exist_ok=False)
        method = {'method': jenks.METHOD_NAME, 'code_version': jenks.CODE_VERSION,
              'source': kind, 'unit': unit, 'breaks': breaks,
              'class_names': jenks.TEN_LOP, 'classes': 5, 'jenks_k': jenks.SO_LOP_SANG,
              'class_interval_rule': 'đóng bên trái, mở bên phải; bằng mốc thuộc lớp cao hơn',
              'class_zero': ('giá trị dưới ngưỡng nền 0,5' if kind == 'VIIRS' else
                             'DN 0, vì stable_lights của NOAA đã loại nền'),
              'reference_year': reference_year, 'status': 'empirical_demo',
              'gvf': detail['gvf'], 'sse': detail['sse'],
              'gvf_note': 'GVF chỉ là số mô tả của phép chia; KHÔNG dùng để chọn số lớp.',
              'pixels_into_jenks': detail['pixels'],
              'bin_mode': detail['bin_mode'], 'bins': detail['bins'],
              'bins_used': detail['bins_used'], 'bin_width': detail['bin_width'],
              'bin_edges_from': detail['bin_edges_from'], 'bin_edges_to': detail['bin_edges_to'],
              'bin_note': detail['exact'], 'jenks_scale': detail['jenks_scale'],
              'jenks_cap': detail['cap'], 'pixels_above_cap': detail['pixels_above_cap'],
              'cap_note': ('ĐI LỆCH KHỎI BÀI BÁO: giá trị trên cap được kẹp về cap CHỈ khi tìm mốc '
                           'Jenks (mô phỏng dữ liệu chặn trên của PANDA). Ảnh nguồn và sol không '
                           'đổi; pixel vượt cap vẫn thuộc lớp cao nhất. PHẢI khai báo cap.'
                           if detail['cap'] is not None else 'Không đặt cap.'),
              'mean_period_years': detail['mean_period_years'],
              'mean_period_complete': detail['mean_period_complete'],
              'missing_years': detail['missing_years'],
              'provinces': detail['provinces'], 'missing_provinces': detail['missing_provinces'],
              'sampling': detail['sampling'],
              'scale_note': ('ĐI LỆCH KHỎI BÀI BÁO: Jenks chạy trên log(giá trị), vì thang '
                             'tuyến tính dồn gần hết diện tích sáng vào một lớp. Bài chạy tuyến '
                             'tính được vì PANDA là DN bị chặn 0-63; bức xạ VIIRS không chặn '
                             'trên. Mốc ghi ở đây đã quy về đơn vị gốc. PHẢI khai báo khi báo cáo.'
                             if detail['jenks_scale'] == 'log' else
                             'DMSP: ảnh trung bình quy về DN nguyên trước khi đặt mốc.'
                             if kind == 'DMSP' else
                             'VIIRS: bin tuyến tính trên giá trị gốc, không lấy log, đúng như bài báo.'),
              'interpretation': 'Quy ước phân loại thống kê theo độ sáng tương đối; không chứng '
                                'minh loại đất, mức kinh tế hay mức sống. Không so mốc giữa hai '
                                'nguồn và không so với 4/16/37 của bài báo (bài dùng PANDA đã hài hoà).',
              'sources': ['Li, T., Chen, H., & Ma, C. (2024). China\'s urbanisation evolution and '
                          'metropolitan area expansion, based on the Prolonged Artificial '
                          'Nighttime-light Dataset (PANDA, 1984-2020). International Journal of '
                          'Digital Earth, 17(1), 2347448. doi:10.1080/17538947.2024.2347448',
                          'Jenks, G. F. (1967). The data model concept in statistical mapping. '
                          'International Yearbook of Cartography, 7, 186-190.',
                          'CLAUDE.md (ngưỡng nền VIIRS 0,5; DMSP 0 vì stable_lights đã loại nền)']}
        if kind == 'DMSP':
            method['known_limitation'] = ('Ảnh trung bình 2004-2013 trộn DMSP F16 (2004-2009) và '
                                          'F18 (2010-2013); mốc đổi vệ tinh 2010 CHƯA hiệu chỉnh '
                                          'và không hiệu chỉnh được bằng bộ dữ liệu này.')
        (directory/'method.json').write_text(json.dumps(method, ensure_ascii=False, indent=2), encoding='utf-8')
    records, paths = [], []
    summaries, class_report, summary_report = [], [], []
    reused = 0
    for i, row in enumerate(assets, 1):
        target = directory/f"{row['province_code']}_{kind}_{row['year']}_{row['month']:02}_classes.tif"
        candidate = registered.get((row['province_code'], row['year'], row['month']))
        if candidate and Path(candidate).is_file():
            with rasterio.open(candidate) as old:
                tags = old.tags()
                if (Path(tags.get('SOURCE_IMAGE', '')).resolve() == Path(row['path']).resolve()
                        and json.loads(tags.get('THRESHOLDS', 'null')) == breaks
                        and tags.get('METHOD') == jenks.METHOD_NAME and tags.get('KIND') == kind
                        and tags.get('REFERENCE_YEAR') == str(reference_year)):
                    target = Path(candidate)
        if (resume_dir is not None or candidate) and target.exists():
            reused += 1
        else:
            classify_image(row['path'], target, breaks, reference_year, kind)
        # Đối chiếu mã lớp từng pixel với ảnh nguồn kể cả khi dùng lại COG cũ.
        weights = None
        if fractional:
            with rasterio.open(row['path']) as source:
                weights = area_model.weights(row['province_code'], source)
        checked = saved_areas(target, row['path'], breaks, reference_year, details=True,
                              area_weights=weights, kind=kind)
        areas = checked['areas']
        key = (row['province_code'], row['year'], row['month'])
        area, area_source = denominators[key]
        valid_area = checked['valid_area_km2']
        valid_pct = 100*valid_area/area if area is not None else None
        lit_area = checked['lit_area_km2']
        lit_pct = 100*lit_area/area if area is not None and checked['valid_pixels'] else None
        class_percentages = [100*a/area if area is not None and checked['valid_pixels'] else None for a in areas]
        if fractional:
            from .fractional_area import percent_area
            valid_pct = percent_area(valid_area, area)
            lit_pct = percent_area(lit_area, area) if checked['valid_pixels'] else None
            class_percentages = [percent_area(a, area) if checked['valid_pixels'] else None for a in areas]
        validation = 'no_valid_pixels' if not checked['valid_pixels'] else 'passed'
        summary = dict(province_code=key[0], year=key[1], month=key[2], area_km2=area,
                       area_source=area_source, valid_pixels=checked['valid_pixels'],
                       nodata_pixels=checked['nodata_pixels'], valid_area_km2=valid_area,
                       valid_area_pct=valid_pct, lit_area_km2=lit_area, lit_area_pct=lit_pct,
                       area_balance_error_km2=checked['area_balance_error_km2'], validation_status=validation,
                       reference_year=reference_year, method_version=version,
                       class_area_pcts=json.dumps(class_percentages))
        summaries.append(tuple(summary.values()))
        summary_report.append(dict(summary, coverage_note='missing_province_area' if area is None else
                                   'coverage_above_polygon' if valid_pct > 100 else 'fractional_intersection' if fractional else 'intersecting_pixel',
                                   source_path=row['path'], class_path=str(target)))
        for index, area in enumerate(areas):
            records.append((row['province_code'], row['year'], row['month'], index,
                            0 if index == 0 else breaks[index-1], breaks[index] if index < 4 else None,
                            area, f'{jenks.METHOD_NAME}_{kind}', unit, kind))
            class_report.append(dict(province_code=key[0], year=key[1], month=key[2],
                                     class_index=index, lower_bound=0 if index == 0 else breaks[index-1],
                                     upper_bound=breaks[index] if index < 4 else None,
                                     class_area_km2=area,
                                     class_area_pct=class_percentages[index],
                                     area_km2=summary['area_km2'], valid_area_km2=valid_area,
                                     unit=unit, reference_year=reference_year,
                                     method_version=version, validation_status=validation))
        paths.append((row['province_code'], row['year'], row['month'], 'classes', str(target), kind, '["light_class"]'))
        if i % 100 == 0:
            print(f'Đã kiểm tra/xử lý {i}/{len(assets)} ảnh (dùng lại {reused})', flush=True)
    write_report(directory/'light_class_areas.csv', class_report)
    write_report(directory/'light_class_validation.csv', summary_report)
    # Giữ method gốc khi tiếp tục; nhật ký kiểm chứng có phiên bản riêng.
    report = dict(method=jenks.METHOD_NAME, source=kind, unit=unit, method_version=version,
                  images=len(assets), reused_images=reused,
                  empty_images=sum(r['valid_pixels'] == 0 for r in summary_report),
                  missing_province_area=sum(r['area_km2'] is None for r in summary_report),
                  coverage_above_100=sum((r['valid_area_pct'] or 0) > 100 for r in summary_report),
                  max_area_balance_error_km2=max(abs(r['area_balance_error_km2']) for r in summary_report),
                  breaks=breaks, reference_year=reference_year,
                  boundary_rule='pixel_polygon_intersection' if fractional else 'source_intersecting_pixel',
                  area_method='pixel_polygon_intersection_epsg6933_v1' if fractional else 'calculate_ntl.pixel_area_km2',
                  boundary_sha256=area_model.metadata['sha256'] if fractional else None,
                  checks=['threshold_values', 'source_mask', 'nodata_255', 'class_area_balance',
                          'source_specific_breaks'],
                  completed_at=datetime.now().isoformat())
    (directory/'validation_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    backup = backup_database(db)
    with sqlite3.connect(db) as connection:
        connection.executescript(schema_sql)
        with connection:
            connection.executemany('INSERT OR REPLACE INTO light_class VALUES(?,?,?,?,?,?,?,?,?,?)', records)
            connection.executemany('INSERT OR REPLACE INTO demo_asset VALUES(?,?,?,?,?,?,?)', paths)
            # Bản kiểm chứng cũ mô tả ảnh phân lớp ĐÃ BỊ THAY: giữ lại thì API so chữ ký
            # thấy lệch và báo "Ảnh nguồn/bản xuất đã đổi hoặc mất", chặn lớp bản đồ dù ảnh
            # mới hợp lệ. Xoá đi để provenance rơi về trạng thái "chưa kiểm chứng" đúng thật;
            # kiểm chứng lại là việc của verify_demo, không phải của bước này.
            connection.executemany(
                "DELETE FROM demo_asset_check WHERE province_code=? AND year=? AND month=? AND kind='classes'",
                [(row[0], row[1], row[2]) for row in paths])
            connection.executemany('INSERT OR REPLACE INTO light_class_summary VALUES('+','.join(['?']*16)+')', summaries)
    return {'breaks': breaks, 'source': kind, 'unit': unit, 'images': len(assets), 'reused_images': reused,
            'method': str(directory/'method.json'), 'backup': backup,
            'class_csv': str(directory/'light_class_areas.csv'),
            'validation_csv': str(directory/'light_class_validation.csv'),
            'validation_report': str(directory/'validation_report.json'), **{k: report[k] for k in
                ('empty_images', 'missing_province_area', 'coverage_above_100', 'max_area_balance_error_km2')}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--db', type=Path, default=Path(__file__).with_name('vngis.db'))
    parser.add_argument('--source', choices=sorted(jenks.NGUON), default='VIIRS',
                        help='VIIRS 2014-2025 (nW/cm²/sr) hoặc DMSP 2004-2013 (DN); hai bộ mốc riêng.')
    parser.add_argument('--bins', type=int, help='Số bin tuyến tính cho VIIRS (mặc định 2048); DMSP luôn theo DN nguyên.')
    parser.add_argument('--scale', choices=['linear', 'log'], default='linear',
                        help='linear = đúng như bài báo (mặc định). log ĐI LỆCH khỏi bài, chỉ dùng '
                             'khi thang tuyến tính dồn hết diện tích vào một lớp; phải khai báo rõ.')
    parser.add_argument('--cap', type=float, help='Trần bức xạ chỉ để TÌM MỐC Jenks (pixel vượt cap được kẹp về cap; '
                        'ảnh nguồn không đổi). ĐI LỆCH khỏi bài báo; phải khai báo giá trị.')
    parser.add_argument('--areas', type=Path, help='CSV province_areas.csv của phần A để chỉ định mẫu số tự nhiên.')
    parser.add_argument('--fractional-area', action='store_true', help='Diện tích phần giao pixel–tỉnh trong EPSG:6933.')
    parser.add_argument('--boundaries', type=Path)
    parser.add_argument('--boundary-metadata', type=Path)
    parser.add_argument('--method-file', type=Path, help='Giữ ngưỡng của snapshot tham chiếu đã chọn, tạo báo cáo mới.')
    parser.add_argument('--reuse-registered', action='store_true', help='Dùng COG đã đăng ký nếu đúng nguồn/ngưỡng.')
    resume = parser.add_mutually_exclusive_group()
    resume.add_argument('--resume-dir', type=Path, help='Thư mục phân lớp đã có method.json.')
    resume.add_argument('--resume-latest', action='store_true', help='Dùng lại lượt phân lớp mới nhất.')
    args = parser.parse_args()
    if (args.resume_dir or args.resume_latest) and args.method_file:
        parser.error('--method-file tạo lượt mới; không dùng cùng tùy chọn resume.')
    if args.resume_latest:
        candidates = sorted(p.parent for p in (args.root/'cog/light_classes').glob('*/method.json'))
        if not candidates:
            parser.error('Không tìm thấy lượt phân lớp cũ có method.json.')
        args.resume_dir = candidates[-1]
    area_model = None
    if args.fractional_area:
        from .fractional_area import load_area_model
        area_model = load_area_model(args.root, args.boundaries, args.boundary_metadata)
    print(json.dumps(build(args.root, args.db, args.source, args.resume_dir, args.areas,
                           area_model, args.method_file, args.reuse_registered, args.bins, args.scale, args.cap),
                     ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()

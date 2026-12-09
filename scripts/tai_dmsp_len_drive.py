"""Tải lại ảnh DMSP-OLS 2004–2013 từ Google Earth Engine thẳng lên Google Drive.

Mỗi năm xuất:
  - 1 ảnh toàn quốc (cắt theo ranh giới cả nước), tên  VN_DMSP_<năm>_<vệ tinh>
  - 63 ảnh tỉnh (cắt đúng ranh giới tỉnh),          tên  <mã>_DMSP_<năm>_<vệ tinh>
→ 10 năm × 64 = 640 ảnh GeoTIFF.

Theo hợp đồng dữ liệu trong CLAUDE.md:
  - băng stable_lights (DN 0–63) của NOAA/DMSP-OLS/NIGHTTIME_LIGHTS, 1 km (30 giây cung);
  - năm có nhiều vệ tinh thì lấy vệ tinh MỚI NHẤT (F16 cho 2004–2009, F18 cho 2010–2013);
  - giữ lưới gốc của ảnh (không nội suy); ngoài ranh giới = NoData 255.

Earth Engine chỉ cho chọn MỘT tên thư mục Drive (tạo ở gốc My Drive nếu chưa có), không đặt
được đường dẫn lồng nhau. Mặc định: thư mục "NTL_DMSP_toan_quoc" và "NTL_DMSP_tinh". Xuất xong,
kéo hai thư mục này vào My Drive/NTL/DMSP.

Cách chạy (Windows, trong venv của repo):
    pip install earthengine-api shapely
    earthengine authenticate
    python scripts\\tai_dmsp_len_drive.py --project vngis-ee-2 --dry-run      # xem trước
    python scripts\\tai_dmsp_len_drive.py --project vngis-ee-2                # gửi tác vụ

Chạy lại an toàn: tác vụ cùng tên đang chờ, đang chạy hoặc đã xong sẽ được bỏ qua.
Theo dõi tiến độ: https://code.earthengine.google.com/tasks hoặc `--status`.
"""
import argparse
import json
import re
import sys
from pathlib import Path

COLLECTION = 'NOAA/DMSP-OLS/NIGHTTIME_LIGHTS'
BAND = 'stable_lights'
YEARS = range(2004, 2014)
NODATA = 255
ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BOUNDARIES = ROOT / 'backend' / 'data' / 'provinces.geojson'
FOLDER_NATIONAL = 'NTL_DMSP_toan_quoc'
FOLDER_PROVINCE = 'NTL_DMSP_tinh'
SIMPLIFY_DEG = 0.001  # ~100 m, nhỏ hơn nhiều so với pixel 1 km; giữ yêu cầu gửi Earth Engine gọn
_ID = re.compile(r'^F(\d{2})(\d{4})$')


def newest_satellite(image_ids, year):
    """Mã ảnh của vệ tinh mới nhất trong năm, ví dụ ['F152007', 'F162007'] → 'F162007'."""
    found = []
    for image_id in image_ids:
        match = _ID.match(image_id.split('/')[-1])
        if match and int(match.group(2)) == year:
            found.append((int(match.group(1)), match.group(0)))
    if not found:
        raise ValueError(f'Không có ảnh DMSP nào cho năm {year}')
    return max(found)[1]


def task_name(code, year, image_id):
    satellite = image_id.split('/')[-1][:3]
    return f'{code}_DMSP_{year}_{satellite}'


def load_provinces(path, simplify=SIMPLIFY_DEG):
    """[(mã, tên, hình học shapely)] cho 63 tỉnh; từ chối nếu không đủ 63."""
    from shapely.geometry import shape
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    provinces = []
    for feature in data['features']:
        props = feature.get('properties', {})
        code = str(props.get('province_code') or props.get('ma_tinh') or '').zfill(2)
        name = props.get('province_name') or props.get('ten_tinh') or code
        geometry = shape(feature['geometry']).buffer(0)
        provinces.append((code, name, geometry.simplify(simplify, preserve_topology=True)))
    codes = {p[0] for p in provinces}
    if len(provinces) != 63 or len(codes) != 63:
        raise ValueError(f'{path}: cần đúng 63 tỉnh có mã khác nhau, thấy {len(provinces)} ({len(codes)} mã)')
    return sorted(provinces)


def plan(provinces, years, satellites):
    """Danh sách tác vụ (tên, thư mục, mã tỉnh hoặc 'VN', năm, mã ảnh)."""
    jobs = []
    for year in years:
        image_id = satellites[year]
        jobs.append((task_name('VN', year, image_id), FOLDER_NATIONAL, 'VN', year, image_id))
        for code, _, _ in provinces:
            jobs.append((task_name(code, year, image_id), FOLDER_PROVINCE, code, year, image_id))
    return jobs


def _ee_geometry(ee, geometry):
    from shapely.geometry import mapping
    return ee.Geometry(mapping(geometry), proj='EPSG:4326', geodesic=False)


def existing_tasks(ee):
    """Tên các tác vụ đang chờ/đang chạy/đã xong, để chạy lại không gửi trùng."""
    keep = {'READY', 'RUNNING', 'COMPLETED', 'SUBMITTED', 'PENDING'}
    statuses = [t.status() for t in ee.batch.Task.list()]
    return {s.get('description') for s in statuses if s.get('state') in keep}


def show_status(ee):
    counts = {}
    for task in ee.batch.Task.list():
        status = task.status()
        if '_DMSP_' not in status.get('description', ''):
            continue
        counts[status['state']] = counts.get(status['state'], 0) + 1
        if status['state'] == 'FAILED':
            print(f"  LỖI {status['description']}: {status.get('error_message')}")
    print('Tác vụ DMSP theo trạng thái:', counts or 'chưa có')


def main(argv=None):
    ap = argparse.ArgumentParser(description='Xuất DMSP-OLS 2004–2013 (toàn quốc + 63 tỉnh) lên Google Drive')
    ap.add_argument('--project', required=True, help='project Earth Engine, ví dụ vngis-ee-2')
    ap.add_argument('--boundaries', type=Path, default=DEFAULT_BOUNDARIES, help='GeoJSON 63 tỉnh')
    ap.add_argument('--years', nargs='+', type=int, default=list(YEARS))
    ap.add_argument('--only', choices=['all', 'national', 'provinces'], default='all')
    ap.add_argument('--dry-run', action='store_true', help='chỉ in kế hoạch, không gửi tác vụ')
    ap.add_argument('--status', action='store_true', help='chỉ xem trạng thái các tác vụ DMSP')
    a = ap.parse_args(argv)
    bad = [y for y in a.years if y not in YEARS]
    if bad:
        ap.error(f'DMSP chỉ dùng 2004–2013 (CLAUDE.md); năm không hợp lệ: {bad}')

    import ee
    ee.Initialize(project=a.project)
    if a.status:
        show_status(ee)
        return 0

    provinces = load_provinces(a.boundaries)
    collection = ee.ImageCollection(COLLECTION)
    ids = collection.aggregate_array('system:index').getInfo()
    satellites = {year: newest_satellite(ids, year) for year in a.years}
    print('Vệ tinh dùng mỗi năm:', ', '.join(f'{y}={s[:3]}' for y, s in satellites.items()))

    jobs = plan(provinces, a.years, satellites)
    if a.only == 'national':
        jobs = [j for j in jobs if j[2] == 'VN']
    elif a.only == 'provinces':
        jobs = [j for j in jobs if j[2] != 'VN']
    done = existing_tasks(ee)
    todo = [j for j in jobs if j[0] not in done]
    print(f'{len(jobs)} ảnh trong kế hoạch, {len(jobs) - len(todo)} đã có tác vụ, {len(todo)} sẽ gửi.')
    if a.dry_run:
        for job in todo[:10]:
            print('  ', job[0], '→ Drive/' + job[1])
        print('  …' if len(todo) > 10 else '', '(dry-run: chưa gửi gì)')
        return 0

    from shapely.ops import unary_union
    geometries = {code: geom for code, _, geom in provinces}
    geometries['VN'] = unary_union(list(geometries.values())).simplify(SIMPLIFY_DEG)
    projections = {}
    for name, folder, code, year, image_id in todo:
        image = ee.Image(f'{COLLECTION}/{image_id}').select(BAND)
        if image_id not in projections:
            projections[image_id] = image.projection().getInfo()  # lưới gốc 30 giây cung
        projection = projections[image_id]
        region = _ee_geometry(ee, geometries[code])
        out = image.clip(region).unmask(NODATA).toUint8()
        task = ee.batch.Export.image.toDrive(
            image=out, description=name, folder=folder, fileNamePrefix=name,
            region=region.bounds(), crs=projection['crs'], crsTransform=projection['transform'],
            maxPixels=1e9, fileFormat='GeoTIFF',
            formatOptions={'cloudOptimized': True, 'noData': NODATA})
        task.start()
        print('  đã gửi', name)
    print('Xong. Theo dõi: https://code.earthengine.google.com/tasks  hoặc  --status')
    return 0


if __name__ == '__main__':
    sys.exit(main())

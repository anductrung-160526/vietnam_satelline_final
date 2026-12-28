"""NEI data acquisition, isolated from the legacy dashboard pipeline.
Run from repo root: python research/nei/collect.py --help
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import urllib.request
import zipfile

REPO = Path(__file__).resolve().parents[2]
GADM = REPO / 'backend/core/ranh_gioi/config/boundaries.geojson'
VIIRS = 'NOAA/VIIRS/DNB/MONTHLY_V1/VCMSLCFG'
DW = 'GOOGLE/DYNAMICWORLD/V1'
OSM_BASE = 'https://download.geofabrik.de/asia/vietnam'
NODATA = -9999
LAYERS = ('gis_osm_landuse_a_', 'gis_osm_pois_', 'gis_osm_buildings_a_',
          'gis_osm_roads_', 'gis_osm_traffic_', 'gis_osm_transport_')
DRIVE_FOLDERS = {'viirs': 'NEI_VIIRS_Vietnam', 'dw': 'NEI_DynamicWorld_Hanoi'}


def years_arg(raw):
    try:
        parts = raw.split(':')
        years = [int(raw)] if len(parts) == 1 else list(range(int(parts[0]), int(parts[1])+1))
        if len(parts) > 2 or not years or min(years) < 2020 or max(years) > 2024:
            raise ValueError
        return years
    except ValueError as exc:
        raise argparse.ArgumentTypeError('Use 2024 or 2020:2024 (inclusive).') from exc


def snapshot(year):
    return f'{(year+1)%100:02d}0101'


def digest(path):
    with path.open('rb') as fp:
        return hashlib.file_digest(fp, 'sha256').hexdigest()


def download(url, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        print('EXISTS', dest)
        return
    temp = dest.with_suffix(dest.suffix + '.part')
    req = urllib.request.Request(url, headers={'User-Agent': 'NEI-research-data/1.0'})
    with urllib.request.urlopen(req, timeout=180) as response, temp.open('wb') as fp:
        expected = response.headers.get('Content-Length')
        shutil.copyfileobj(response, fp, 1024*1024)
    if expected and temp.stat().st_size != int(expected):
        raise IOError(f'Incomplete download: {temp}')
    if dest.suffix == '.zip':
        with zipfile.ZipFile(temp) as archive:
            bad = archive.testzip()
            if bad:
                raise IOError(f'Corrupt ZIP entry: {bad}')
    temp.replace(dest)
    print('DOWNLOADED', dest)


def extract_osm(archive, out):
    out.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        for member in z.infolist():
            name = Path(member.filename).name
            if member.is_dir() or not name.startswith(LAYERS):
                continue
            target = out / name
            if target.exists() and target.stat().st_size == member.file_size:
                continue
            temp = target.with_suffix(target.suffix + '.part')
            with z.open(member) as src, temp.open('wb') as dst:
                shutil.copyfileobj(src, dst)
            temp.replace(target)
    required = ['landuse_a', 'pois', 'pois_a', 'buildings_a', 'roads']
    for key in required:
        if not (out / f'gis_osm_{key}_free_1.shp').exists():
            raise FileNotFoundError(f'Missing OSM layer: {key} in {out}')


def collect_osm(args):
    out = args.root / 'raw' / 'OSM'
    for year in args.years:
        stamp = snapshot(year)
        archive = out / f'vietnam-{stamp}-free.shp.zip'
        download(f'{OSM_BASE}/{archive.name}', archive)
        extract_osm(archive, out / str(year))
        files = [archive]
        if args.pbf:
            pbf = out / f'vietnam-{stamp}.osm.pbf'
            download(f'{OSM_BASE}/{pbf.name}', pbf)
            files.append(pbf)
        record = {'year': year, 'snapshot': stamp, 'files': [
            {'name': p.name, 'url': f'{OSM_BASE}/{p.name}', 'bytes': p.stat().st_size,
             'sha256': digest(p)} for p in files]}
        write_json(args.root / 'metadata' / f'osm_{year}.json', record)


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding='utf-8')
    tmp.replace(path)


def boundaries(args):
    import geopandas as gpd
    if not args.boundary.exists():
        raise FileNotFoundError('Missing GADM. From repo root run: python -m backend.data.build_boundaries --tai-gadm')
    frame = gpd.read_file(args.boundary).to_crs(4326)
    key = 'ma_tinh' if 'ma_tinh' in frame else 'province_code'
    hn = frame[frame[key].astype(str).str.zfill(2) == '01']
    if hn.empty:
        raise ValueError('Hanoi code 01 not found in boundary file.')
    buffer = hn.to_crs(32648).geometry.buffer(1000).to_crs(4326)
    aoi = gpd.GeoDataFrame(geometry=buffer, crs=4326)
    return frame, aoi


def initialize(args):
    import ee
    if not args.project:
        raise ValueError('Set --project YOUR_GEE_PROJECT or EE_PROJECT environment variable.')
    if getattr(args, 'authenticate', False):
        ee.Authenticate()
    ee.Initialize(project=args.project)
    return ee


def submit(args, ee, image, name, folder, region, projection, metadata):
    path = args.root / 'metadata' / 'gee_tasks' / f'{name}.json'
    if path.exists():
        old = json.loads(path.read_text(encoding='utf-8'))
        print('SKIP existing task record', name, old.get('task_id'), '(use status; delete record only after verifying failed task)')
        return
    task = ee.batch.Export.image.toDrive(
        image=image.toFloat().unmask(NODATA, sameFootprint=False),
        description=name, folder=folder, fileNamePrefix=name, region=region,
        maxPixels=10**10, fileFormat='GeoTIFF',
        formatOptions={'cloudOptimized': True, 'noData': NODATA}, **projection)
    task.start()
    write_json(path, {'task_id': task.id, 'name': name, 'folder': folder,
                      'project': args.project, **metadata})
    print('SUBMITTED', name, task.id)


def export_viirs(args):
    ee = initialize(args)
    frame, _ = boundaries(args)
    # Rectangular extent intentionally preserves nearby sources across admin borders.
    region = ee.Geometry.Rectangle(frame.total_bounds.tolist(), geodesic=False)
    collection = ee.ImageCollection(VIIRS)
    reference = ee.Image(collection.filterDate('2024-01-01', '2024-02-01').first()).select('avg_rad').projection().getInfo()
    projection = {'crs': reference['crs'], 'crsTransform': reference['transform']}
    # Check actual month count and exact source grid before submitting any jobs.
    images = []
    for year in args.years:
        for month in range(1, 13):
            start = ee.Date.fromYMD(year, month, 1)
            c = collection.filterDate(start, start.advance(1, 'month'))
            if c.size().getInfo() != 1:
                raise ValueError(f'Expected exactly one VIIRS image: {year}-{month:02d}')
            image = ee.Image(c.first()).select(['avg_rad', 'cf_cvg'])
            for band in ('avg_rad', 'cf_cvg'):
                p = image.select(band).projection().getInfo()
                if p['crs'] != reference['crs'] or p['transform'] != reference['transform']:
                    raise ValueError(f'Source grid differs: {year}-{month:02d} {band}')
            images.append((year, month, image))
    for year, month, image in images:
        name = f'VN_VIIRS_{year}_{month:02d}'
        submit(args, ee, image, name, DRIVE_FOLDERS['viirs'], region, projection,
               {'collection': VIIRS, 'bands': ['avg_rad', 'cf_cvg'], 'year': year,
                'month': month, 'projection': projection})


def export_dw(args):
    ee = initialize(args)
    _, aoi = boundaries(args)
    region = ee.Geometry.Rectangle(aoi.total_bounds.tolist(), geodesic=False)
    for year in args.years:
        c = ee.ImageCollection(DW).filterBounds(region).filterDate(f'{year}-01-01', f'{year+1}-01-01')
        n = c.size().getInfo()
        if n == 0:
            raise ValueError(f'No Dynamic World observations: {year}')
        label = c.select('label').mode().rename('label_mode')
        prob = c.select('built').mean().rename('built_prob')
        count = c.select('label').count().rename('n_obs')
        name = f'DynamicWorld_Hanoi_{year}'
        submit(args, ee, label.addBands(prob).addBands(count), name, DRIVE_FOLDERS['dw'],
               region, {'crs': 'EPSG:32648', 'scale': 10},
               {'collection': DW, 'year': year, 'collection_size': n,
                'bands': ['label_mode', 'built_prob', 'n_obs'], 'aoi': 'Hanoi + 1 km buffer'})


def status(args):
    ee = initialize(args)
    records = sorted((args.root / 'metadata' / 'gee_tasks').glob('*.json'))
    for path in records:
        data = json.loads(path.read_text(encoding='utf-8'))
        if data['project'] != args.project:
            print('OTHER PROJECT', data['name'], data['project'])
            continue
        result = ee.data.getTaskStatus(data['task_id'])[0]
        print(data['name'], result.get('state'), result.get('error_message', ''))


def stage_drive(args):
    # Local Drive sync folder or manually downloaded folders; no OAuth Drive scope required.
    for key, folder in DRIVE_FOLDERS.items():
        src = args.drive_dir / folder
        dst = args.root / 'raw' / ('VIIRS' if key == 'viirs' else 'DynamicWorld')
        dst.mkdir(parents=True, exist_ok=True)
        if not src.is_dir():
            print('NOT FOUND', src)
            continue
        for tif in src.glob('*.tif'):
            target = dst / tif.name
            if target.exists():
                print('EXISTS', target)
                continue
            tmp = target.with_suffix('.tif.part')
            shutil.copy2(tif, tmp)
            tmp.replace(target)
            print('COPIED', target)


def clip_hanoi(args):
    import geopandas as gpd
    import rasterio
    from rasterio.mask import mask
    from shapely.geometry import mapping
    _, aoi = boundaries(args)
    for year in args.years:
        vrt = args.root / 'raw' / 'VIIRS'
        out = args.root / 'processed' / 'Hanoi' / 'VIIRS'
        out.mkdir(parents=True, exist_ok=True)
        for month in range(1, 13):
            source = vrt / f'VN_VIIRS_{year}_{month:02d}.tif'
            target = out / f'Hanoi_VIIRS_{year}_{month:02d}.tif'
            if not source.exists():
                print('MISSING single-file VIIRS (check Drive/tiled exports)', source)
                continue
            if target.exists():
                print('EXISTS', target)
                continue
            with rasterio.open(source) as src:
                if src.count != 2 or src.crs is None:
                    raise ValueError(f'Expected 2-band georeferenced VIIRS: {source}')
                geom = aoi.to_crs(src.crs).geometry.union_all()
                arr, transform = mask(src, [mapping(geom)], crop=True, nodata=NODATA)
                profile = src.profile.copy()
                profile.update(height=arr.shape[1], width=arr.shape[2], transform=transform,
                               dtype='float32', nodata=NODATA, compress='deflate')
                tmp = target.with_suffix('.tmp.tif')
                with rasterio.open(tmp, 'w', **profile) as dst:
                    dst.write(arr.astype('float32'))
                    dst.set_band_description(1, 'avg_rad')
                    dst.set_band_description(2, 'cf_cvg')
                tmp.replace(target)
            print('CLIPPED', target)
        src_dir = args.root / 'raw' / 'OSM' / str(year)
        dst_dir = args.root / 'processed' / 'Hanoi' / 'OSM' / str(year)
        dst_dir.mkdir(parents=True, exist_ok=True)
        for shp in sorted(src_dir.glob('*.shp')):
            target = dst_dir / (shp.stem + '.gpkg')
            if target.exists():
                continue
            # Geofabrik free shapefiles use WGS84; preserve the original attributes.
            data = gpd.read_file(shp, bbox=tuple(aoi.total_bounds)).to_crs(4326)
            data = data[data.geometry.notna() & ~data.geometry.is_empty].copy()
            if data.empty:
                continue
            data.geometry = data.geometry.make_valid()
            result = gpd.clip(data, aoi, keep_geom_type=True)
            if result.empty:
                continue
            tmp = target.with_suffix('.tmp.gpkg')
            result.to_file(tmp, driver='GPKG', layer='features', index=False)
            tmp.replace(target)
            print('CLIPPED', target, len(result))


def audit(args):
    import numpy as np
    import rasterio
    rows = []
    for year in args.years:
        grid = None
        for month in range(1, 13):
            p = args.root / 'processed' / 'Hanoi' / 'VIIRS' / f'Hanoi_VIIRS_{year}_{month:02d}.tif'
            record = {'year': year, 'month': month, 'path': str(p)}
            if not p.exists():
                record['status'] = 'MISSING'
            else:
                with rasterio.open(p) as src:
                    signature = (str(src.crs), tuple(src.transform), src.width, src.height)
                    if grid is None:
                        grid = signature
                    record.update(bands=src.count, crs=str(src.crs), transform=list(src.transform),
                                  width=src.width, height=src.height)
                    if src.count != 2:
                        record['status'] = 'BAD_BANDS'
                    elif signature != grid:
                        record['status'] = 'GRID_MISMATCH'
                    else:
                        rad, qa = src.read(masked=True)
                        valid = (~np.ma.getmaskarray(rad) & ~np.ma.getmaskarray(qa)
                                 & np.isfinite(rad.data) & np.isfinite(qa.data) & (qa.data > 0))
                        observed = int(valid.sum())
                        record.update(status='OK' if observed else 'NO_VALID_OBSERVATIONS',
                                      valid_pixels=observed, cloud_free_mean=float(qa.data[valid].mean()) if observed else None)
            rows.append(record)
            print(year, month, record['status'], record.get('valid_pixels', ''))
    write_json(args.root / 'metadata' / 'hanoi_viirs_audit.json', rows)
    if any(r['status'] != 'OK' for r in rows):
        raise SystemExit('Audit found missing/invalid months. See JSON report.')


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', required=True, type=Path, help='External data directory, outside Git repo')
    p.add_argument('--boundary', type=Path, default=GADM, help='Original GADM GeoJSON, not simplified web layer')
    p.add_argument('--project', default=os.environ.get('EE_PROJECT'))
    sub = p.add_subparsers(dest='command', required=True)
    osm = sub.add_parser('osm', help='Download and extract historical Vietnam OSM')
    osm.add_argument('--pbf', action='store_true')
    osm.add_argument('--years', type=years_arg, default=[2024])
    osm.set_defaults(run=collect_osm)
    for name, fn in [('export-viirs', export_viirs), ('export-dw', export_dw)]:
        q = sub.add_parser(name)
        q.add_argument('--years', type=years_arg, default=[2024])
        q.add_argument('--authenticate', action='store_true')
        q.set_defaults(run=fn)
    q = sub.add_parser('status'); q.set_defaults(run=status)
    q = sub.add_parser('stage-drive'); q.add_argument('--drive-dir', type=Path, required=True); q.set_defaults(run=stage_drive)
    for name, fn in [('clip', clip_hanoi), ('audit', audit)]:
        q = sub.add_parser(name); q.add_argument('--years', type=years_arg, default=[2024]); q.set_defaults(run=fn)
    return p


def main():
    args = parser().parse_args()
    args.root = args.root.expanduser().resolve()
    if args.root == REPO or REPO in args.root.parents:
        raise SystemExit('Choose a data root outside the Git repository.')
    args.run(args)


if __name__ == '__main__':
    main()

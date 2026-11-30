import csv
import json
from pathlib import Path

import numpy as np
import openpyxl
import pytest
import rasterio
from rasterio.transform import from_origin

from backend.data.prepare_grdp import prepare_grdp, provinces
from backend.data.prepare_demo import inventory, image_identity, verify_annual


def make_image(path, values, year=2020, month=0):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = np.array(values, dtype='float32')
    with rasterio.open(path, 'w', driver='GTiff', height=data.shape[0], width=data.shape[1],
                       count=1, dtype='float32', crs='EPSG:4326', nodata=-9999,
                       transform=from_origin(105, 22, .01, .01)) as dst:
        dst.write(data, 1)
        dst.update_tags(SOURCE='VIIRS_MONTHLY' if month else 'MEDIAN_OF_FILTERED_VIIRS_MONTHS',
                        PERIOD=f'{year}-{month:02}' if month else str(year),
                        FILTER='cf_cvg=0->NoData; negative->0', MONTHS_USED='2')


def test_grdp_63_provinces_both_prices_and_missing(tmp_path):
    workbook = openpyxl.Workbook()
    workbook.remove(workbook.active)
    for name, basis in [('GRDP_So Sánh', 'so_sanh'), ('GRDP_Hiện hành', 'hien_hanh')]:
        s = workbook.create_sheet(name)
        s.append(['Title'])
        s.append(['Source'])
        s.append(['', 'Loại', '2015', 'Sơ bộ 2024'] if basis == 'so_sanh' else ['', '2015', 'Sơ bộ 2024'])
        for i, province in enumerate(provinces()):
            label = 'TP.Hồ Chí Minh' if province['ma_tinh'] == '79' else province['ten_tinh']
            if basis == 'so_sanh':
                s.append([label, 'Tổng số', 100+i, 104+i])
                for sector, value in [('Nông nghiệp', 25), ('Công nghiệp', 25), ('Dịch vụ', 25), ('Thuế', 25+i)]:
                    s.append([label, sector, value, value+1])
            else:
                s.append([label, 'N/a' if i == 0 else 200+i, 204+i])
    source = tmp_path/'source.xlsx'
    workbook.save(source)
    output = tmp_path/'prepared'
    summary = prepare_grdp(source, output)
    assert summary['rows'] == 252 and summary['missing_values'] == 1
    with (output/'grdp_all_prices.csv').open(encoding='utf-8-sig') as stream:
        rows = list(csv.DictReader(stream))
    assert len({(r['province_code'], r['year'], r['grdp_price_basis']) for r in rows}) == 252
    assert all(r['is_provisional'] == '1' for r in rows if r['year'] == '2024')
    assert next(r for r in rows if r['province_code'] == '01' and r['year'] == '2015' and r['grdp_price_basis'] == 'hien_hanh')['grdp'] == ''
    assert next(r for r in rows if r['province_code'] == '79')['province_name'] == next(p['ten_tinh'] for p in provinces() if p['ma_tinh'] == '79')


def test_manifest_no_duplicate_choice_and_mask_failure(tmp_path):
    root = tmp_path/'data'
    a = root/'01_ha_noi_VIIRS_2020-01_filtered.tif'
    make_image(a, [[0, 2]], month=1)
    # Polygon covers only the first pixel: zero inside valid, brightness outside invalid.
    feature = {'geometry': {'type': 'Polygon', 'coordinates': [[[105,21.99],[105.009,21.99],[105.009,22],[105,22],[105,21.99]]]}}
    output = tmp_path/'report'
    output.mkdir()
    catalog = {'01': provinces()[0]}
    summary = inventory(root, output, catalog, {'01': feature}, {'01': 10}, [2020], {'01'})
    assert summary['files'] == 1 and summary['manifest_candidates'] == 0
    with (output/'image_inventory.csv').open(encoding='utf-8-sig') as f:
        row = next(csv.DictReader(f))
    assert 'VALID_PIXELS_OUTSIDE_PROVINCE' in row['issues']
    assert json.loads(row['pixel_audit'])['valid_zero_pixels'] == 1
    # Without pixel sampling, duplicate candidates must be quarantined, not silently selected.
    b = root/'copy/01_ha_noi_VIIRS_2020-01_filtered.tif'
    make_image(b, [[0, 2]], month=1)
    summary = inventory(root, output, catalog, {}, {'01': 10}, [2020], set())
    assert summary['manifest_candidates'] == 0
    assert 'DUPLICATE_CANDIDATE' in (output/'image_inventory.csv').read_text(encoding='utf-8-sig')


def test_pixel_median_is_not_median_of_sols(tmp_path):
    first = tmp_path/'01_VIIRS_2020-01.tif'
    second = tmp_path/'01_VIIRS_2020-02.tif'
    annual = tmp_path/'01_VIIRS_2020.tif'
    make_image(first, [[1, -9999]], month=1)
    make_image(second, [[3, 10]], month=2)
    make_image(annual, [[2, 10]])
    assert verify_annual(annual, [first, second]).startswith('PASS_PIXEL_MEDIAN')
    make_image(annual, [[2, 5]])
    assert verify_annual(annual, [first, second]) == 'FAIL_PIXEL_MEDIAN'


def test_identity_rejects_ambiguous_and_nonstatistical_codes():
    catalog = {p['ma_tinh']: p for p in provinces()}
    with pytest.raises(ValueError):
        image_identity(Path('01_ha_noi/27_bac_ninh_VIIRS_2020.tif'), {}, catalog)
    with pytest.raises(ValueError):
        image_identity(Path('03_unknown_VIIRS_2020.tif'), {}, catalog)


def test_missing_data_root_is_reported_not_ready(tmp_path):
    output = tmp_path/'report'; output.mkdir()
    summary = inventory(tmp_path/'missing', output, {'01': provinces()[0]}, {}, {}, [2020,2021], {'01'})
    assert summary['files'] == 0 and summary['annual_candidate_province_years'] == 0
    assert summary['expected_province_years'] == 2
    assert 'DATA_ROOT_NOT_ACCESSIBLE' in (output/'image_errors.csv').read_text()


def test_environment_snapshot_preserves_staged_and_worktree(tmp_path, monkeypatch):
    import subprocess
    from backend.data import prepare_demo
    repo = tmp_path/'repo'; repo.mkdir()
    def command(*args):
        return subprocess.run(['git', '-C', str(repo), *args], capture_output=True, text=True, check=True).stdout
    command('init', '-b', 'night-app')
    command('config', 'user.name', 'Test')
    command('config', 'user.email', 'test@example.invalid')
    file = repo/'file.txt'; file.write_text('original\n')
    command('add', 'file.txt'); command('commit', '-m', 'initial')
    command('remote', 'add', 'origin', str(repo))
    file.write_text('staged\n'); command('add', 'file.txt')
    file.write_text('worktree\n')
    (repo/'untracked.txt').write_text('not in patch')
    before = command('status', '--short')
    monkeypatch.setattr(prepare_demo, 'REPO', repo)
    output = tmp_path/'output'; output.mkdir()
    report = prepare_demo.environment_report(output)
    assert report['branch'] == 'night-app' and report['head_matches_remote']
    assert command('status', '--short') == before
    assert file.read_text() == 'worktree\n'
    assert b'+worktree' in (output/'git_backup/working_changes.patch').read_bytes()
    assert b'+staged' in (output/'git_backup/staged_changes.patch').read_bytes()


def test_excluded_rasters_are_not_corrupt_province_images(tmp_path):
    from backend.data.prepare_demo import excluded_raster_reason
    assert excluded_raster_reason(r'E:\SatelliteData\VN_LandCover_Panel_2004_2025\raw_data\DAY\VN_SENTINEL2_2024\tiles\r000_10.tif') == 'DAYTIME_IMAGE'
    assert excluded_raster_reason(r'E:\SatelliteData\cog\VIIRS_2024_cog.tif') == 'DISPLAY_COG_OR_PREVIEW'
    assert excluded_raster_reason(r'E:\SatelliteData\VN_NTL_Panel_2004_2025\raw_data\NTL\VIIRS\VN_VIIRS_2024\tiles\r000_10.tif') == 'NATIONAL_TILE_NOT_PROVINCE_IMAGE'
    assert excluded_raster_reason(r'E:\SatelliteData\_control\001_011\.work\image.tif') == 'TEMPORARY_OR_CONTROL_FILE'
    assert excluded_raster_reason(r'E:\SatelliteData\VN_NTL_Panel_2004_2025\data_intermediate\VIIRS_MONTHLY\01_ha_noi\01_ha_noi_VIIRS_2024-01_filtered.tif') is None
    root = tmp_path/'images'
    day = root/'VN_LandCover_Panel_2004_2025/raw_data/DAY/invalid.tif'
    day.parent.mkdir(parents=True); day.write_bytes(b'not a TIFF')
    unexpected = root/'unknown.tif'; unexpected.write_bytes(b'not a TIFF')
    output = tmp_path/'report'; output.mkdir()
    result = inventory(root, output, {'01': provinces()[0]}, {}, {}, [2024], set())
    assert result['excluded_files'] == 1 and result['errors'] == 1
    assert 'DAYTIME_IMAGE' in (output/'excluded_images.csv').read_text(encoding='utf-8-sig')
    assert 'unknown.tif' in (output/'image_errors.csv').read_text(encoding='utf-8-sig')


def test_boundary_fringe_separate_from_fully_outside(tmp_path):
    from backend.data.prepare_demo import audit_pixels
    path = tmp_path/'01_VIIRS_2020.tif'
    make_image(path, [[1, 2, 3]])
    # Second pixel intersects the polygon but its center is outside; third fully outside.
    feature = {'geometry': {'type': 'Polygon', 'coordinates': [[[105,21.99],[105.012,21.99],[105.012,22],[105,22],[105,21.99]]]}}
    with rasterio.open(path) as ds:
        result = audit_pixels(ds, feature)
    assert result['outside_valid_pixels'] == 2
    assert result['boundary_fringe_valid_pixels'] == 1
    assert result['outside_touched_valid_pixels'] == 1


def test_mask_failure_does_not_prevent_annual_median_diagnosis(tmp_path):
    root = tmp_path/'data'
    first = root/'01_VIIRS_2020-01.tif'
    second = root/'01_VIIRS_2020-02.tif'
    annual = root/'01_VIIRS_2020.tif'
    make_image(first, [[1, 4]], month=1)
    make_image(second, [[3, 6]], month=2)
    make_image(annual, [[2, 5]])
    feature = {'geometry': {'type': 'Polygon', 'coordinates': [[[105,21.99],[105.009,21.99],[105.009,22],[105,22],[105,21.99]]]}}
    output = tmp_path/'report'; output.mkdir()
    summary = inventory(root, output, {'01': provinces()[0]}, {'01': feature}, {'01': 10}, [2020], {'01'})
    assert summary['manifest_candidates'] == 0  # Mask failure is not waived.
    assert summary['annual_pixel_checks'] == {'PASS_PIXEL_MEDIAN_FOR_DISCOVERED_MONTHS': 1}


def test_targeted_review_only_opens_selected_paths(tmp_path):
    from backend.data.prepare_demo import sample_paths_from_inventory
    root = tmp_path/'data'
    first = root/'01_VIIRS_2020-01.tif'
    make_image(first, [[1, 2]], month=1)
    unselected = root/'broken.tif'; unselected.write_bytes(b'broken')
    old = tmp_path/'old.csv'
    old.write_text('province_code,year,path\n01,2020,'+str(first)+'\n02,2020,'+str(unselected)+'\n')
    selected = sample_paths_from_inventory(old, root, {'01'}, [2020])
    assert selected == [first.resolve()]
    output = tmp_path/'report'; output.mkdir()
    summary = inventory(root, output, {'01': provinces()[0]}, {}, {'01':10}, [2020], set(), selected)
    assert summary['files'] == 1 and summary['errors'] == 0


def test_intersecting_border_pixels_are_warnings_not_dropped(tmp_path):
    root = tmp_path/'data'
    first = root/'01_VIIRS_2020-01.tif'
    second = root/'01_VIIRS_2020-02.tif'
    annual = root/'01_VIIRS_2020.tif'
    make_image(first, [[1, 4]], month=1)
    make_image(second, [[3, 6]], month=2)
    make_image(annual, [[2, 5]])
    before = annual.read_bytes()
    feature = {'geometry': {'type': 'Polygon', 'coordinates': [[[105,21.99],[105.012,21.99],[105.012,22],[105,22],[105,21.99]]]}}
    output = tmp_path/'report'; output.mkdir()
    summary = inventory(root, output, {'01': provinces()[0]}, {'01': feature}, {'01':10}, [2020], {'01'})
    assert summary['manifest_candidates'] == 3
    assert summary['sampled_boundary_warnings'] == 3
    assert summary['annual_pixel_checks'] == {'PASS_PIXEL_MEDIAN_FOR_DISCOVERED_MONTHS': 1}
    assert annual.read_bytes() == before
    with (output/'image_inventory.csv').open(encoding='utf-8-sig') as f:
        rows = list(csv.DictReader(f))
    assert all(not r['issues'] and r['warnings'] == 'BOUNDARY_INTERSECTION_PIXELS_INCLUDED' for r in rows)
    with (output/'manifest_candidates.csv').open(encoding='utf-8-sig') as f:
        assert all(r['boundary_rule'] == 'intersecting_pixel' for r in csv.DictReader(f))


def make_dmsp(path, year):
    """Ảnh DMSP theo năm: băng stable_lights, không có thẻ lọc nào như VIIRS."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = np.array([[0, 7]], dtype='float32')
    with rasterio.open(path, 'w', driver='GTiff', height=1, width=2, count=1, dtype='float32',
                       crs='EPSG:4326', nodata=-9999, transform=from_origin(105, 22, .01, .01)) as dst:
        dst.write(data, 1)
        dst.set_band_description(1, 'stable_lights')
        dst.update_tags(SOURCE='DMSP', PERIOD=str(year))


def test_ban_dmsp_duoi_raw_data_khong_chan_ban_da_xu_ly(tmp_path):
    """Hai bản DMSP mỗi tỉnh-năm: bản thô dưới raw_data KHÔNG được chặn bản panel.

    Trước khi sửa, cả hai bản đều sạch nên nhận DUPLICATE_CANDIDATE và KHÔNG ảnh
    DMSP nào vào được manifest — toàn bộ chuỗi 2004-2013 biến mất khỏi app.
    """
    root = tmp_path/'data'
    xu_ly = root/'VN_NTL_Panel_2004_2025/data_intermediate/DMSP/01_ha_noi/01_ha_noi_DMSP_2004.tif'
    tho = root/'VN_NTL_Panel_2004_2025/raw_data/NTL/DMSP/01_ha_noi/01_ha_noi_DMSP_2004_province_v004.tif'
    make_dmsp(xu_ly, 2004)
    make_dmsp(tho, 2004)
    output = tmp_path/'report'
    output.mkdir()
    summary = inventory(root, output, {'01': provinces()[0]}, {}, {'01': 10}, [2004], set())
    assert summary['files'] == 2
    assert summary['manifest_candidates'] == 1
    with (output/'manifest_candidates.csv').open(encoding='utf-8-sig') as f:
        chon = [r['path'] for r in csv.DictReader(f)]
    assert chon == [str(xu_ly.resolve())]       # bản panel được chọn
    with (output/'image_inventory.csv').open(encoding='utf-8-sig') as f:
        theo_duong_dan = {r['path']: r['issues'] for r in csv.DictReader(f)}
    assert theo_duong_dan[str(tho.resolve())] == 'DMSP_RAW_COPY_NOT_PROCESSED'
    assert theo_duong_dan[str(xu_ly.resolve())] == ''
    assert 'DUPLICATE_CANDIDATE' not in (output/'image_inventory.csv').read_text(encoding='utf-8-sig')

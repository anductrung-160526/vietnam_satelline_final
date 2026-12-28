"""Phase 0 inventory: chỉ đọc, phân loại đúng, đo được tác động của bộ lọc spike."""
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("kk", ROOT / "scripts/kiem_ke_nei_phase0.py")
kk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kk)

TRANSFORM = from_origin(105.0, 21.5, 0.004166667, 0.004166667)


def write_tif(path, bands, names, tags=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(path, "w", driver="GTiff", width=bands[0].shape[1], height=bands[0].shape[0],
                       count=len(bands), dtype="float32", crs="EPSG:4326", transform=TRANSFORM,
                       nodata=-9999) as dst:
        for i, (band, name) in enumerate(zip(bands, names), start=1):
            dst.write(band.astype("float32"), i)
            dst.set_band_description(i, name)
        if tags:
            dst.update_tags(**tags)


@pytest.fixture
def data_root(tmp_path):
    root = tmp_path / "SatelliteData"
    pkg = root / "VN_NTL_Panel_2004_2025"
    rad = np.array([[1.0, -0.2, 50.0], [3.0, 2.0, -9999]])
    cov = np.array([[0, 1, 2], [3, 5, -9999]])
    for month in range(1, 13):
        write_tif(pkg / "raw_data/NTL/VIIRS/01_ha_noi" / f"01_ha_noi_VIIRS_2024-{month:02}.tif",
                  [rad, cov], ["avg_rad", "cf_cvg"], {"SOURCE_COLLECTION": "NOAA/VIIRS/DNB/MONTHLY_V1/VCMSLCFG"})
    # Ảnh lọc tháng 3: pixel 50 bị chặn về 10 (spike), pixel âm thành 0, pixel cf_cvg=0 thành NoData.
    flt = np.array([[-9999, 0.0, 10.0], [3.0, 2.0, -9999]])
    write_tif(pkg / "data_intermediate/VIIRS_MONTHLY/01_ha_noi/01_ha_noi_VIIRS_2024-03_filtered.tif",
              [flt], ["avg_rad_filtered"], {"FILTER": "cf_cvg=0->NoData; negative->0; spike", "PERIOD": "2024-03"})
    write_tif(pkg / "raw_data/NTL/VIIRS/79_ho_chi_minh/79_ho_chi_minh_VIIRS_2021-06.tif",
              [rad, cov], ["avg_rad", "cf_cvg"])
    write_tif(pkg / "raw_data/NTL/DMSP/01_ha_noi/01_ha_noi_DMSP_2010.tif", [rad], ["stable_lights"])
    return root


@pytest.fixture
def repo_data(tmp_path):
    data = tmp_path / "data"
    (data / "osm/vietnam_download").mkdir(parents=True)
    (data / "osm/vietnam_download/vietnam-latest.osm.pbf").write_bytes(b"pbf")
    (data / "osm/vietnam_download/vietnam-250101.osm.pbf").write_bytes(b"pbf2")
    write_tif(data / "worldpop/vnm_pd_2020_1km_UNadj.tif", [np.ones((2, 2))], ["density"])
    return data


def test_classify_and_identity():
    assert kk.classify(Path("E:/x/raw_data/NTL/VIIRS/01_ha_noi/01_ha_noi_VIIRS_2024-01.tif")) == ("D01", "viirs_raw")
    assert kk.classify(Path("x/data_intermediate/VIIRS_MONTHLY/01_a/01_a_VIIRS_2024-01_filtered.tif"))[1] == "viirs_filtered"
    assert kk.classify(Path("x/VIIRS_ANNUAL/01_a/01_a_VIIRS_2024_annual.tif"))[1] == "viirs_annual"
    assert kk.classify(Path("x/raw_data/NTL/DMSP/01_a/01_a_DMSP_2010.tif")) is None
    assert kk.classify(Path("x/vietnam-210101-free.shp.zip")) == ("D03", "osm")
    assert kk.classify(Path("x/boundaries.metadata.json")) is None
    assert kk.identity(Path("a/01_ha_noi/01_ha_noi_VIIRS_2024-03.tif")) == ("01", 2024, 3)
    assert kk.identity(Path("a/01_ha_noi/01_ha_noi_VIIRS_2024_annual.tif")) == ("01", 2024, 0)
    assert kk.osm_snapshot("vietnam-230101.osm.pbf") == "230101"
    assert kk.osm_snapshot("vietnam-latest.osm.pbf") == "latest"


def test_run_reports_without_touching_root(data_root, repo_data, tmp_path):
    before = {p: p.stat().st_mtime_ns for p in data_root.rglob("*") if p.is_file()}
    out = tmp_path / "out"
    result = kk.run(data_root, repo_data, tmp_path / "nope/boundaries.geojson", out)
    assert before == {p: p.stat().st_mtime_ns for p in data_root.rglob("*") if p.is_file()}
    for name in ("manifest.jsonl", "coverage.csv", "pilot_viirs_qa.csv", "gap_report.csv", "summary.md"):
        assert (out / name).is_file()
    records = [json.loads(line) for line in (out / "manifest.jsonl").read_text(encoding="utf-8").splitlines()]
    assert not any("DMSP" in r["local_path"] for r in records)
    raw = [r for r in records if r["kind"] == "viirs_raw" and r["province_code"] == "01"]
    assert len(raw) == 12 and raw[0]["bands_or_fields"] == ["avg_rad", "cf_cvg"] and raw[0]["nodata"] == -9999
    gaps = {g["dataset_id"]: g for g in result["gaps"]}
    assert gaps["D01"]["status"] == "AVAILABLE"
    assert gaps["D02"]["status"] == "MISSING"
    assert gaps["D03"]["status"] == "PARTIAL" and "210101" in gaps["D03"]["evidence"]
    assert gaps["D04"]["status"] == "MISSING"
    assert gaps["D05"]["status"] == "PARTIAL"  # chỉ có 2020
    assert gaps["D06"]["status"] == "NOT_VERIFIED"
    assert set(g["status"] for g in result["gaps"]) <= set(kk.GAP_STATES)
    assert all(r.get("checksum_sha256") for r in records if r["kind"] in ("osm", "worldpop"))


def test_pilot_qa_counts_cf_cvg_and_spike_capping(data_root, repo_data, tmp_path):
    result = kk.run(data_root, repo_data, tmp_path / "b.geojson", tmp_path / "out")
    march = next(q for q in result["pilot_qa"] if q["month"] == 3)
    assert march["pixels_with_data"] == 5
    assert (march["cf_cvg_0"], march["cf_cvg_1"], march["cf_cvg_2"], march["cf_cvg_3"], march["cf_cvg_ge4"]) == (1, 1, 1, 1, 1)
    assert march["valid_pixels_cf_gt0"] == 4 and march["negative_valid"] == 1
    assert march["filtered_has_cf_cvg"] == 0
    assert march["pixels_changed_by_filter"] == 1  # chỉ pixel spike; âm→0 là thay đổi đã biết
    assert march["radiance_removed_by_filter"] == pytest.approx(40.0)
    jan = next(q for q in result["pilot_qa"] if q["month"] == 1)
    assert "pixels_changed_by_filter" not in jan  # không có ảnh lọc


def test_refuses_output_inside_root(data_root, repo_data):
    with pytest.raises(SystemExit):
        kk.run(data_root, repo_data, data_root / "b.geojson", data_root / "audit")


def test_incompatible_when_cf_cvg_missing(tmp_path, repo_data):
    root = tmp_path / "R"
    for month in range(1, 13):
        write_tif(root / "raw_data/NTL/VIIRS/01_ha_noi" / f"01_ha_noi_VIIRS_2024-{month:02}.tif",
                  [np.ones((2, 2))], ["avg_rad"])
    gaps = {g["dataset_id"]: g for g in kk.run(root, repo_data, tmp_path / "b", tmp_path / "o")["gaps"]}
    assert gaps["D01"]["status"] == "INCOMPATIBLE"

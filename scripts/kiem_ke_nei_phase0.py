"""Phase 0 của đặc tả SVNCKH 2027 (docs/SVNCKH_2027_NEI_Research_Spec.md, mục 0.3, 5.4, 10.2).

CHỈ ĐỌC. Kiểm kê dữ liệu đang có trên ổ dữ liệu và trong data/ của repo, rồi ghi:
  manifest.jsonl          một bản ghi cho mỗi tệp (khuôn mục 10.2), giá trị đọc từ tệp thật
  coverage.csv            có/không theo nguồn × tỉnh × năm × tháng (ảnh thô và ảnh đã lọc)
  pilot_viirs_qa.csv      QA từng tháng của tỉnh pilot: phân bố cf_cvg, số âm, pixel bị chặn spike
  gap_report.csv          D01..D18: AVAILABLE / PARTIAL / MISSING / INCOMPATIBLE / NOT_VERIFIED
  summary.md              tóm tắt để dán vào docs/NEI_PHASE0_KIEM_KE_DU_LIEU.md

Không tải gì từ mạng, không sửa tệp nào dưới --root. Thư mục kết quả không được nằm trong --root.

Windows:
  python scripts\\kiem_ke_nei_phase0.py --root E:\\SatelliteData
  python scripts\\kiem_ke_nei_phase0.py --root E:\\SatelliteData --sha256-all   (băm cả ảnh VIIRS, chậm)
"""
import argparse
import csv
import datetime as dt
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PILOT_CODE = "01"  # Hà Nội, mã Cục Thống kê (gadm41_province_crosswalk.csv)
STUDY_YEARS = list(range(2020, 2025))
PILOT_YEAR = 2024
RASTER_EXT = {".tif", ".tiff", ".vrt"}
VECTOR_EXT = {".gpkg", ".geojson", ".shp", ".parquet"}
TAG_KEYS = ("SOURCE", "PERIOD", "UNIT", "FILTER", "SOURCE_COLLECTION", "CF_CVG_MEAN",
            "HARMONIZATION", "SPIKES_CAPPED_IN_YEAR", "province_code", "ma_tinh")
GAP_STATES = ("AVAILABLE", "PARTIAL", "MISSING", "INCOMPATIBLE", "NOT_VERIFIED")
# Các nguồn mục 5.1–5.2 mà máy không thể tự xác nhận bằng cách đọc tệp.
MANUAL_SOURCES = {
    "D06": "Anchor labels: tự xây, chưa có quy trình/tệp nào trong repo",
    "D07": "Black Marble VNP46A2 daily",
    "D08": "EOG annual V2.2",
    "D09": "ESA WorldCover",
    "D10": "SERVIR RLCMS",
    "D11": "Bản đồ sử dụng đất / ranh giới KCN chính thức",
    "D12": "Thống kê bán lẻ, lưu trú–ăn uống, khách du lịch",
    "D13": "Văn bản giãn cách/mở cửa COVID theo địa phương",
    "D14": "NDVI (MODIS MOD13A1)",
    "D15": "SDGSAT-1",
    "D16": "Giờ mở cửa / khảo sát / POS / mobility",
    "D17": "ERA5-Land / thời tiết",
    "D18": "Flare, tàu cá, nông nghiệp chiếu sáng",
}


def classify(path):
    """(dataset_id, kind) theo đường dẫn; None nếu không thuộc dữ liệu NEI."""
    text = str(path).replace("\\", "/").lower()
    name = path.name.lower()
    if name.endswith(".osm.pbf") or re.match(r"vietnam-\d{6}-free\.shp\.zip$", name):
        return "D03", "osm"
    if "worldpop" in text or re.search(r"(^|_)(ppp|pd)_\d{4}", name):
        return "D05", "worldpop"
    if "dynamic" in text and "world" in text or re.match(r"^dw_", name):
        return "D02", "dynamic_world"
    if path.suffix.lower() in VECTOR_EXT and ("boundar" in name or "gadm" in name):
        return "D04", "boundary"
    if "dmsp" in text:
        return None
    if "viirs" in text and path.suffix.lower() in RASTER_EXT:
        if "annual" in text:
            return "D01", "viirs_annual"
        if "filtered" in name or "data_intermediate" in text:
            return "D01", "viirs_filtered"
        return "D01", "viirs_raw"
    return None


def identity(path, tags=None):
    """(province_code, year, month) từ thư mục 'NN_...' / tag và chuỗi YYYY-MM; month 0 nếu theo năm."""
    tags = tags or {}
    code = tags.get("province_code") or tags.get("ma_tinh")
    if not code:
        codes = {m[1] for part in path.parts if (m := re.match(r"^(\d{2})_", part))}
        code = next(iter(codes)) if len(codes) == 1 else ""
    period = str(tags.get("PERIOD") or path.name)
    match = re.search(r"(20\d{2})[-_]?(0[1-9]|1[0-2])?(?!\d)", period)
    year = int(match[1]) if match else None
    month = int(match[2]) if match and match[2] else 0
    return str(code).zfill(2) if code else "", year, month


def osm_snapshot(name):
    """'250101' từ vietnam-250101.osm.pbf; 'latest' nếu là bản latest; '' nếu không rõ."""
    if "latest" in name.lower():
        return "latest"
    match = re.search(r"vietnam-(\d{6})", name.lower())
    return match[1] if match else ""


def sha256(path, chunk=1 << 20):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while block := handle.read(chunk):
            digest.update(block)
    return digest.hexdigest()


def raster_header(path):
    import rasterio
    with rasterio.open(path) as src:
        tags = src.tags()
        return {
            "crs": str(src.crs) if src.crs else None,
            "transform": list(src.transform)[:6],
            "resolution": list(src.res),
            "width": src.width, "height": src.height,
            "bands_or_fields": list(src.descriptions),
            "dtype": list(src.dtypes),
            "nodata": src.nodata,
            "scales": list(src.scales), "offsets": list(src.offsets),
            "unit": tags.get("UNIT"),
            "tags": {k: tags[k] for k in TAG_KEYS if k in tags},
        }


def viirs_month_qa(raw_path, filtered_path=None):
    """Thống kê pixel của một tháng: cf_cvg, số âm; nếu có ảnh lọc thì đếm pixel bị đổi giá trị."""
    import numpy as np
    import rasterio
    row = {"raw_path": str(raw_path) if raw_path else "", "filtered_path": str(filtered_path or "")}
    raw = None
    if raw_path:
        with rasterio.open(raw_path) as src:
            rad = src.read(1, masked=True).astype("float64")
            row["raw_band_count"] = src.count
            row["raw_bands"] = "|".join(d or "" for d in src.descriptions)
            row["source_collection"] = src.tags().get("SOURCE_COLLECTION", "")
            cov = src.read(2, masked=True).astype("float64") if src.count >= 2 else None
        inside = ~np.ma.getmaskarray(rad)
        row["pixels_with_data"] = int(inside.sum())
        if cov is not None:
            c = np.ma.filled(cov, -1)
            for label, sel in (("0", c == 0), ("1", c == 1), ("2", c == 2), ("3", c == 3), ("ge4", c >= 4)):
                row[f"cf_cvg_{label}"] = int((sel & inside).sum())
            valid = inside & (c > 0)
            row["cf_cvg_median_valid"] = float(np.median(c[valid])) if valid.any() else ""
        else:
            valid = inside
            row["cf_cvg_note"] = "NO_CF_CVG_BAND"
        r = np.ma.filled(rad, np.nan)
        row["valid_pixels_cf_gt0"] = int(valid.sum())
        row["negative_valid"] = int((valid & (r < 0)).sum())
        row["zero_valid"] = int((valid & (r == 0)).sum())
        raw = (r, valid)
    if filtered_path:
        with rasterio.open(filtered_path) as src:
            f = src.read(1, masked=True).astype("float64")
            row["filtered_band_count"] = src.count
            row["filtered_has_cf_cvg"] = int(src.count >= 2)
            row["filter_tag"] = src.tags().get("FILTER", "")
            row["spikes_capped_in_year_tag"] = src.tags().get("SPIKES_CAPPED_IN_YEAR", "")
        if raw is not None and f.shape == raw[0].shape:
            r, valid = raw
            fv = np.ma.filled(f, np.nan)
            expected = np.maximum(r, 0)
            changed = valid & np.isfinite(fv) & ~np.isclose(fv, expected, atol=1e-4)
            row["pixels_changed_by_filter"] = int(changed.sum())
            row["radiance_removed_by_filter"] = float(np.nansum((expected - fv)[changed]))
        elif raw is not None:
            row["pixels_changed_by_filter"] = "SHAPE_MISMATCH"
    return row


def walk(roots, output):
    for root in roots:
        if not root.is_dir():
            continue
        for path in root.rglob("*"):
            if not path.is_file() or output in path.parents:
                continue
            if "_demo_preparation" in path.parts:
                continue
            hit = classify(path)
            if hit:
                yield root, path, hit


def gap_status(records, coverage, pilot_qa, pilot=PILOT_CODE):
    def has(dataset, kind=None):
        return [r for r in records if r["dataset_id"] == dataset and (kind is None or r["kind"] == kind)]

    gaps = []
    # D01: đủ 12 tháng thô của Hà Nội 2024, có cf_cvg, cùng một bộ sưu tập.
    pilot_raw = [q for q in pilot_qa if q["year"] == PILOT_YEAR and q.get("raw_path")]
    with_cf = [q for q in pilot_raw if q.get("raw_band_count", 0) >= 2]
    collections = {q.get("source_collection") or "UNTAGGED" for q in pilot_raw}
    study_months = {(c["year"], c["month"]) for c in coverage
                    if c["province_code"] == pilot and c["kind"] == "viirs_raw" and c["year"] in STUDY_YEARS}
    if not pilot_raw:
        state, note = "MISSING", "Không thấy ảnh VIIRS tháng thô của tỉnh pilot năm 2024"
    elif len(with_cf) < len(pilot_raw):
        state, note = "INCOMPATIBLE", f"{len(pilot_raw) - len(with_cf)} tháng 2024 thiếu băng cf_cvg"
    elif len({q['month'] for q in pilot_raw}) < 12:
        state, note = "PARTIAL", f"Hà Nội 2024 có {len({q['month'] for q in pilot_raw})}/12 tháng"
    else:
        state, note = "AVAILABLE", "Hà Nội 2024 đủ 12 tháng thô có cf_cvg"
    note += f"; 2020–2024 tỉnh pilot: {len(study_months)}/60 tháng; bộ sưu tập ghi trong tag: {sorted(collections)}"
    gaps.append({"dataset_id": "D01", "status": state, "evidence": note})

    dw = has("D02")
    gaps.append({"dataset_id": "D02", "status": "PARTIAL" if dw else "MISSING",
                 "evidence": f"{len(dw)} tệp Dynamic World" if dw else "Không có tệp Dynamic World; repo chưa có mã xuất"})

    snaps = sorted({r.get("osm_snapshot") for r in has("D03")})
    wanted = {"210101", "220101", "230101", "240101", "250101"}
    got = wanted & set(snaps)
    state = "AVAILABLE" if got == wanted else "PARTIAL" if snaps else "MISSING"
    gaps.append({"dataset_id": "D03", "status": state,
                 "evidence": f"snapshot thấy: {snaps or 'không'}; cần đủ {sorted(wanted)}; còn thiếu {sorted(wanted - got)}"})

    bnd = has("D04")
    gaps.append({"dataset_id": "D04", "status": "PARTIAL" if bnd else "MISSING",
                 "evidence": (f"{len(bnd)} tệp ranh giới (GADM 4.1, 63 tỉnh cũ); chưa đối chiếu NSO/geoBoundaries, "
                              "chưa có cấp huyện" if bnd else "Không thấy boundaries.geojson")})

    wp = has("D05")
    years = sorted({y for r in wp if (y := identity(Path(r["local_path"]))[1])})
    want = set(STUDY_YEARS)
    state = "AVAILABLE" if want <= set(years) else "PARTIAL" if wp else "MISSING"
    gaps.append({"dataset_id": "D05", "status": state,
                 "evidence": f"{len(wp)} tệp WorldPop, năm đọc được từ tên: {years or 'không rõ'}; cần 2020–2024 cùng phiên bản"})
    for dataset, label in MANUAL_SOURCES.items():
        gaps.append({"dataset_id": dataset, "status": "NOT_VERIFIED",
                     "evidence": f"{label}: script không xác nhận được, kiểm tay"})
    return gaps


def write_csv(path, rows):
    fields = []
    for row in rows:
        fields += [k for k in row if k not in fields]
    with open(path, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields or ["empty"])
        writer.writeheader()
        writer.writerows(rows)


def run(root, repo_data, boundaries, output, pilot=PILOT_CODE, hash_all=False):
    output = output.resolve()
    roots = [p.resolve() for p in (root, repo_data, boundaries.parent) if p]
    if root and (output == root.resolve() or root.resolve() in output.parents):
        raise SystemExit("Thư mục kết quả không được nằm trong ổ dữ liệu (--root): script chỉ đọc.")
    output.mkdir(parents=True, exist_ok=True)
    records, coverage, errors = [], [], []
    viirs_pairs = defaultdict(dict)
    seen = set()
    for base, path, (dataset, kind) in walk(roots, output):
        if path in seen:
            continue
        seen.add(path)
        stat = path.stat()
        rec = {"dataset_id": dataset, "kind": kind, "local_path": str(path), "base": str(base),
               "format": "".join(path.suffixes[-2:]).lower(), "bytes": stat.st_size,
               "modified": dt.datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds"),
               "status": "NOT_VERIFIED"}
        if kind == "osm":
            rec["osm_snapshot"] = osm_snapshot(path.name)
        tags = {}
        if path.suffix.lower() in RASTER_EXT:
            code, year, month = identity(path)
            in_scope = kind != "viirs_raw" and kind != "viirs_filtered" or (year in STUDY_YEARS)
            if in_scope:
                try:
                    rec.update(raster_header(path))
                    tags = rec.get("tags", {})
                    code, year, month = identity(path, tags)
                except Exception as error:  # tệp hỏng vẫn được liệt kê
                    rec["error"] = str(error)
                    errors.append({"path": str(path), "error": str(error)})
            rec.update(province_code=code, year=year, month=month)
            if kind.startswith("viirs") and year in STUDY_YEARS:
                coverage.append({"kind": kind, "province_code": code, "year": year, "month": month})
                if code == pilot and month and kind in ("viirs_raw", "viirs_filtered"):
                    viirs_pairs[(year, month)][kind] = path
        if kind in ("osm", "worldpop", "boundary", "dynamic_world") or hash_all:
            try:
                rec["checksum_sha256"] = sha256(path)
            except OSError as error:
                rec["checksum_sha256"] = f"ERROR: {error}"
        records.append(rec)

    pilot_qa = []
    for (year, month), pair in sorted(viirs_pairs.items()):
        try:
            row = viirs_month_qa(pair.get("viirs_raw"), pair.get("viirs_filtered"))
        except Exception as error:
            row = {"error": str(error)}
            errors.append({"path": str(pair), "error": str(error)})
        pilot_qa.append({"province_code": pilot, "year": year, "month": month, **row})

    gaps = gap_status(records, coverage, pilot_qa, pilot)
    with open(output / "manifest.jsonl", "w", encoding="utf-8") as handle:
        for rec in records:
            handle.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
    write_csv(output / "coverage.csv", coverage)
    write_csv(output / "pilot_viirs_qa.csv", pilot_qa)
    write_csv(output / "gap_report.csv", gaps)
    write_csv(output / "errors.csv", errors)
    summary = summarize(records, coverage, pilot_qa, gaps, root, pilot)
    (output / "summary.md").write_text(summary, encoding="utf-8")
    return {"records": records, "coverage": coverage, "pilot_qa": pilot_qa, "gaps": gaps, "errors": errors}


def summarize(records, coverage, pilot_qa, gaps, root, pilot):
    counts = defaultdict(int)
    for rec in records:
        counts[(rec["dataset_id"], rec["kind"])] += 1
    lines = [f"# Kết quả kiểm kê Phase 0 — {dt.date.today().isoformat()}", "",
             f"Ổ dữ liệu: `{root}`. Tỉnh pilot: `{pilot}`.", "", "## Số tệp theo loại", "",
             "| dataset | loại | số tệp |", "|---|---|---:|"]
    lines += [f"| {d} | {k} | {n} |" for (d, k), n in sorted(counts.items())]
    lines += ["", "## Độ phủ VIIRS tháng 2020–2024 (số tỉnh–tháng)", "", "| năm | thô | đã lọc |", "|---|---:|---:|"]
    for year in STUDY_YEARS:
        raw = sum(1 for c in coverage if c["year"] == year and c["kind"] == "viirs_raw" and c["month"])
        flt = sum(1 for c in coverage if c["year"] == year and c["kind"] == "viirs_filtered" and c["month"])
        lines.append(f"| {year} | {raw} / {63 * 12} | {flt} / {63 * 12} |")
    lines += ["", f"## QA VIIRS tỉnh pilot {PILOT_YEAR}", "",
              "| tháng | pixel có dữ liệu | cf_cvg=0 | cf_cvg=1 | cf_cvg≥2 | âm | bị bộ lọc đổi |", "|---|---:|---:|---:|---:|---:|---:|"]
    for q in pilot_qa:
        if q["year"] != PILOT_YEAR:
            continue
        ge2 = sum(int(q.get(k, 0) or 0) for k in ("cf_cvg_2", "cf_cvg_3", "cf_cvg_ge4")) if "cf_cvg_0" in q else "—"
        lines.append(f"| {q['month']:02} | {q.get('pixels_with_data', '—')} | {q.get('cf_cvg_0', '—')} | "
                     f"{q.get('cf_cvg_1', '—')} | {ge2} | {q.get('negative_valid', '—')} | {q.get('pixels_changed_by_filter', '—')} |")
    lines += ["", "## Gap", "", "| dataset | trạng thái | căn cứ |", "|---|---|---|"]
    lines += [f"| {g['dataset_id']} | {g['status']} | {g['evidence']} |" for g in gaps]
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, help="Ổ dữ liệu, ví dụ E:\\SatelliteData")
    parser.add_argument("--repo-data", type=Path, default=ROOT / "data", help="data/ của research/nei")
    parser.add_argument("--boundaries", type=Path, default=ROOT / "backend/core/ranh_gioi/config/boundaries.geojson")
    parser.add_argument("--output", type=Path, default=ROOT / "outputs/nei_phase0")
    parser.add_argument("--pilot", default=PILOT_CODE, help="mã tỉnh pilot, mặc định 01 (Hà Nội)")
    parser.add_argument("--sha256-all", action="store_true", help="băm cả ảnh VIIRS (chậm)")
    args = parser.parse_args(argv)
    if args.root and not args.root.is_dir():
        print(f"CẢNH BÁO: không mở được --root {args.root}; mọi nguồn trên ổ dữ liệu sẽ bị chấm MISSING.")
    result = run(args.root, args.repo_data, args.boundaries, args.output, args.pilot, args.sha256_all)
    print(f"{len(result['records'])} tệp; {len(result['errors'])} lỗi đọc. Kết quả: {args.output}")
    for gap in result["gaps"][:5]:
        print(f"  {gap['dataset_id']}: {gap['status']} — {gap['evidence']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Vì sao hồi quy ánh sáng–GRDP có n = 0? Đếm lý do từng tỉnh–năm bị loại khỏi mẫu. Chỉ đọc.

    python scripts\\kiem_hoi_quy.py                      (db của repo)
    python scripts\\kiem_hoi_quy.py --db C:\\thu_nhanh\\VNGISDash\\app\\backend\\data\\vngis.db
"""
import argparse
import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def ly_do(r):
    out = []
    if not (r['grdp_so_sanh'] or 0) > 0:
        out.append('thiếu GRDP giá so sánh')
    if not (r['grdp_hien_hanh'] or 0) > 0:
        out.append('thiếu GRDP giá hiện hành')
    if not (r['sol'] or 0) > 0:
        out.append('thiếu SOL năm (ntl_annual)')
    if r['sol_unit'] != 'nW/cm²/sr' and r['sol'] is not None:
        out.append('nguồn ảnh không phải VIIRS')
    if r['unit'] != 'ty_vnd':
        out.append(f"đơn vị GRDP {r['unit']}")
    if r['is_simulated']:
        out.append('số giả lập')
    if not r['provenance_consistent']:
        out.append('nguồn gốc: ' + (r['provenance_reason'] or 'không rõ'))
    return out or ['(loại vì lý do khác)']


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', type=Path)
    ap.add_argument('--tu', type=int, default=2015)
    ap.add_argument('--den', type=int, default=2024)
    a = ap.parse_args(argv)
    if a.db:
        os.environ['VNGIS_DB'] = str(a.db)
    from backend.api.demo_view import economic_view
    from backend.api import store
    print('db:', store.database_path())
    data = economic_view(a.tu, a.den, None, 'so_sanh')
    rows = data['dong']
    print(f'{len(rows)} tỉnh–năm trong {a.tu}–{a.den}; đưa vào hồi quy: {data["paired_count"]}')
    counts = Counter(x for r in rows if not r['paired'] for x in ly_do(r))
    for reason, n in counts.most_common(12):
        print(f'  {n:5d}  {reason}')
    for price, fit in data['hoi_quy'].items():
        print(f'  hồi quy {price}: beta={fit.get("beta")} n={fit.get("n")}')
    for w in data['canh_bao']:
        print('  cảnh báo:', w)
    snapshot(store)


def snapshot(store):
    """Mã snapshot của từng bảng: lệch nhau là lý do Moran báo "snapshot cũ"."""
    with store.connect() as c:
        bang = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        hien = (c.execute("SELECT value FROM demo_schema_meta WHERE key='current_dataset'").fetchone()
                if 'demo_schema_meta' in bang else None)
        hien = hien[0] if hien else None
        print('snapshot hiện tại:', (hien or '(không có)')[:12])
        if 'demo_dataset' in bang:
            for r in c.execute('SELECT dataset_id, indices_dir FROM demo_dataset'):
                print(f'  bộ đã nạp {r[0][:12]}  {r[1]}')
        if 'demo_provenance' in bang:
            for r in c.execute('SELECT table_name, dataset_id, COUNT(*) FROM demo_provenance '
                               'GROUP BY table_name, dataset_id ORDER BY table_name'):
                print(f'  {r[0]:14s} {str(r[1])[:12]:12s} {r[2]:6d} dòng')
        if 'spatial_run' in bang:
            for r in c.execute('SELECT dataset_id, payload FROM spatial_run'):
                import json
                p = json.loads(r[1])
                print(f"  Moran {p.get('year_start')}–{p.get('year_end')}: {r[0][:12]}"
                      f"{'  (khớp)' if r[0] == hien else '  (LỆCH)'}  {p.get('output', '')}")


if __name__ == '__main__':
    main()

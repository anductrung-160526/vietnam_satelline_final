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


if __name__ == '__main__':
    main()

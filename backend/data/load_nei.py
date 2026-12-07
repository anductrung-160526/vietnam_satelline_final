"""Nạp bảng chỉ số kinh tế đêm chính thức (nei_annual) vào SQLite.

    python -m backend.data.load_nei --csv data_processed/nei_annual.csv
    python -m backend.data.load_nei --csv data_processed/nei_annual.csv --db backend/data/vngis.db
    python -m backend.data.load_nei --csv data_processed/nei_monthly.csv

Bảng đích tự nhận theo cột month: toàn 0 -> nei_annual (bắt buộc đủ 63 × 12 năm);
1..12 -> nei_monthly (tỉnh-tháng thiếu ảnh được phép vắng).

CSV do research/nei/02_extract_L_NE.py --official ghi ra. Bước này KHÔNG tính gì và
KHÔNG gọi build_indices: chỉ kiểm tệp, sao lưu cơ sở dữ liệu, thay toàn bộ dòng của
riêng bảng nei_annual trong một transaction, rồi ghi nguồn gốc vào nei_provenance.
Mọi bảng khác giữ nguyên.
"""
import argparse
import csv
from datetime import datetime
import hashlib
from pathlib import Path

from .build_indices import mo, number
from .load_demo import backup_database

HERE = Path(__file__).resolve().parent
COLUMNS = ['province_code', 'province_name', 'year', 'month', 'period', 'frequency',
           'source', 'area_km2', 'l_res_road', 'l_ne', 'nei_pct']
TEXT = {'province_code', 'province_name', 'period', 'frequency', 'source'}
YEARS = range(2014, 2026)


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def read_checked(path, province_codes):
    """Đọc và kiểm CSV; sai thì ValueError, không nạp một phần. Trả (bảng đích, dòng)."""
    with Path(path).open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        header = reader.fieldnames or []
        rows = list(reader)
    if header != COLUMNS:
        extra = [c for c in header if c not in COLUMNS]
        missing = [c for c in COLUMNS if c not in header]
        raise ValueError(f'Cột nei_annual sai. Thừa: {extra or "không"}; thiếu: {missing or "không"}.')
    out, seen, problems = [], set(), []
    for line, row in enumerate(rows, 2):
        record = {c: (row[c].strip() if c in TEXT else number(row[c])) for c in COLUMNS}
        record['province_code'] = record['province_code'].zfill(2)
        try:
            record['year'], record['month'] = int(record['year']), int(record['month'] or 0)
        except (TypeError, ValueError):
            problems.append(f'dòng {line}: năm/tháng không hợp lệ'); continue
        key = (record['province_code'], record['year'], record['month'])
        if key in seen:
            problems.append(f'dòng {line}: trùng {key}')
        seen.add(key)
        if not 0 <= record['month'] <= 12 or record['year'] not in YEARS or record['source'] != 'VIIRS':
            problems.append(f'dòng {line}: chỉ nhận VIIRS 2014–2025, tháng 0..12')
        if record['province_code'] not in province_codes:
            problems.append(f'dòng {line}: mã tỉnh lạ {record["province_code"]}')
        nei, l_ne, l_res = record['nei_pct'], record['l_ne'], record['l_res_road']
        if nei is None or not 0 <= nei <= 100:
            problems.append(f'dòng {line}: nei_pct ngoài 0–100')
        if l_ne is None or l_ne < 0 or l_res is None or l_res < 0:
            problems.append(f'dòng {line}: l_ne/l_res_road thiếu hoặc âm')
        out.append(record)
    months = {k[2] for k in seen}
    if months - {0} and 0 in months:
        problems.append('trộn dòng năm (month=0) và dòng tháng trong một tệp')
    table = 'nei_monthly' if months and 0 not in months else 'nei_annual'
    expected = {(code, year, 0) for code in province_codes for year in YEARS}
    if table == 'nei_annual' and seen != expected:
        problems.append(f'cần đủ {len(province_codes)} tỉnh × {len(YEARS)} năm = {len(expected)} dòng, '
                        f'có {len(seen)}; thiếu {sorted(expected - seen)[:5]}, lạ {sorted(seen - expected)[:5]}')
    if problems:
        raise ValueError(f'Không nạp {table}: ' + '; '.join(problems[:10]))
    return table, out


def load(csv_path, db, method_path=None):
    csv_path = Path(csv_path).resolve()
    if method_path is None:
        method_path = csv_path.parent / 'metadata' / (
            'nei_monthly_method.json' if 'monthly' in csv_path.name else 'nei_method.json')
    method_path = Path(method_path)
    backup = backup_database(db)
    connection = mo(db)
    try:
        codes = [r[0] for r in connection.execute('SELECT province_code FROM province')]
        table, rows = read_checked(csv_path, codes)
        with connection:
            connection.execute(f'DELETE FROM {table}')
            names = ','.join(COLUMNS)
            connection.executemany(
                f'INSERT INTO {table}({names}) VALUES({",".join("?" * len(COLUMNS))})',
                [tuple(r[c] for c in COLUMNS) for r in rows])
            connection.execute(
                'INSERT INTO nei_provenance VALUES(?,?,?,?,?,?)',
                (datetime.now().isoformat(timespec='microseconds'), str(csv_path), sha256(csv_path),
                 str(method_path) if method_path.is_file() else None,
                 sha256(method_path) if method_path.is_file() else None, len(rows)))
    finally:
        connection.close()
    return {'table': table, 'rows': len(rows), 'backup': backup, 'method_found': method_path.is_file()}


def main(argv=None):
    parser = argparse.ArgumentParser(description='Nạp nei_annual.csv hoặc nei_monthly.csv vào SQLite')
    parser.add_argument('--csv', required=True, type=Path)
    parser.add_argument('--db', type=Path, default=HERE / 'vngis.db')
    parser.add_argument('--method', type=Path, help='nei_method.json; mặc định <thư mục CSV>/metadata/')
    args = parser.parse_args(argv)
    report = load(args.csv, args.db, args.method)
    print(f"Đã nạp {report['rows']} dòng {report['table']}. Sao lưu: {report['backup'] or '(chưa có DB cũ)'}")
    if not report['method_found']:
        print('[WARN] Không thấy nei_method.json cạnh CSV: nguồn gốc phương pháp không được ghi hash.')


if __name__ == '__main__':
    main()

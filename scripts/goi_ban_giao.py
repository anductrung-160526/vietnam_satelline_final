"""Các phần của gói bàn giao theo kế hoạch quản lý dữ liệu (bản 16/10/2026).

Gọi từ dung_goi_ntl_drive.py:
  - logs/: nhật ký tải ảnh (từ logs/nhat_ky_cap_nhat.txt của luồng tải trên ổ E), lỗi khi
    chạy mã (từ _control/<nhánh>/.local_state/state.json), nhật ký cập nhật đúng mẫu mục 5;
  - data_processed/: bản .xlsx và .dta cho mọi bảng .csv;
  - metadata/: CODEBOOK (tên biến theo kế hoạch → tên cột, nhãn, kiểu, đơn vị);
  - code/xu_ly_anh/: mã tải và xử lý ảnh lấy từ nhánh inspriring-newton;
  - docs/BIEN_BAN_KIEM_TRA_DU_LIEU.md: kiểm tra số liệu thật trong gói.
"""
import csv
import datetime as dt
import io
import json
import re
import subprocess
import sys
import tarfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

LOG_HEADER = ['Ngày cập nhật', 'Người thực hiện', 'Loại ảnh cập nhật', 'Nội dung chi tiết']
ERROR_HEADER = ['Mã tỉnh', 'Tên tỉnh', 'Loại ảnh', 'Kỳ', 'Trạng thái', 'Lỗi', 'Số lần thử', 'Nhóm tỉnh']
NTL_TYPES = {'DMSP': 'DMSP', 'VIIRS': 'VIIRS', 'VIIRS_MONTHLY': 'VIIRS'}
TRANG_THAI = {
    'FAILED': 'Thất bại sau số lần thử tối đa',
    'RETRY_PENDING': 'Lỗi, chưa thử lại',
    'RUNNING_LOCAL': 'Bị ngắt khi đang tải',
    'INSUFFICIENT_QUALITY': 'Có ảnh nhưng không có pixel hợp lệ',
    'MISSING_SOURCE': 'Nguồn không có ảnh cho kỳ này',
}
DONE = {'DONE_LOCAL', 'DONE', 'RECEIVED'}

# Tên biến trong kế hoạch (mục 4) → tên cột trong bảng.
TEN_KE_HOACH = {
    'province_code': 'ma_tinh', 'province_name': 'ten_tinh', 'year': 'nam', 'month': 'thang',
    'source': 'nguon_anh', 'sol': 'sol_ntl', 'sol_density': 'mat_do_ntl',
    'sol_change_pct': 'thay_doi_ntl', 'sol_raw': 'sol_ntl_tho', 'sol_cal': 'sol_ntl_hc',
    'sol_density_cal': 'mat_do_ntl_hc', 'sol_change_cal_pct': 'thay_doi_ntl_hc',
    'calibration': 'hieu_chinh',
}
CODEBOOK_HEADER = ['Tên biến theo kế hoạch', 'Tên cột trong bảng', 'Nhãn/Mô tả', 'Kiểu dữ liệu',
                   'Đơn vị đo', 'Có trong bảng']


def _ngay(text):
    """'2026-11-20 14:03:11' → '20/11/2026 14:03:11'; giữ nguyên nếu không đọc được."""
    for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d'):
        try:
            return dt.datetime.strptime(text.strip(), fmt).strftime('%d/%m/%Y %H:%M:%S' if ' ' in text.strip() else '%d/%m/%Y')
        except ValueError:
            pass
    return text.strip()


def nhat_ky_tai_anh(e_goi):
    """Mỗi ảnh đêm đã tải: dòng 'ngày | người | loại | nội dung' của luồng tải."""
    rows = []
    for path in sorted((Path(e_goi) / 'logs').glob('*.txt')):
        for line in path.read_text(encoding='utf-8', errors='replace').splitlines():
            parts = [p.strip() for p in line.split(' | ')]
            if len(parts) < 4 or parts[0] == LOG_HEADER[0]:
                continue
            kind = NTL_TYPES.get(parts[2])
            if kind:
                rows.append([_ngay(parts[0]), parts[1], kind, ' | '.join(parts[3:])])
    return rows


def loi_xu_ly(control):
    """Lượt tải ảnh đêm lỗi hoặc phải thử lại, từ sổ trạng thái của từng nhóm tỉnh."""
    rows = []
    for path in sorted(Path(control).glob('*/.local_state/state.json')) + sorted(Path(control).glob('*/state.json')):
        try:
            state = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        group = path.relative_to(control).parts[0]
        for job in (state.get('jobs') or {}).values():
            if not isinstance(job, dict):
                continue
            kind = NTL_TYPES.get(str(job.get('product', '')))
            status = str(job.get('status', ''))
            attempt = int(job.get('attempt') or 0)
            if not kind or (status in DONE and attempt <= 1):
                continue
            label = (f'Thành công sau {attempt} lần thử' if status in DONE
                     else TRANG_THAI.get(status, status))
            province = job.get('province') or {}
            rows.append([province.get('ma_tinh', ''), province.get('ten_tinh', ''), kind,
                         job.get('period', ''), label,
                         job.get('error') or job.get('error_type') or '', attempt, group])
    rows.sort(key=lambda r: (str(r[0]), r[2], str(r[3])))
    return rows


def ghi_csv(path, header, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8-sig', newline='') as s:
        w = csv.writer(s)
        w.writerow(header)
        w.writerows(rows)


def nhat_ky_cap_nhat(path, new_rows):
    """Nối dòng mới vào nhật ký cập nhật, đúng tiêu đề kế hoạch; sửa tệp theo mẫu cũ."""
    path = Path(path)
    old = []
    if path.exists():
        with path.open(encoding='utf-8-sig', newline='') as s:
            old = [r for r in csv.reader(s)][1:]
        old = [[r[0], r[1], 'VIIRS' if r[2].startswith('VIIRS') else r[2], *r[3:4]] for r in old if len(r) >= 4]
    ghi_csv(path, LOG_HEADER, old + new_rows)


def codebook(headers):
    """Dòng codebook cho mọi cột có trong các bảng (headers: {tên bảng: [cột]})."""
    from backend.core.chi_so import CODEBOOK
    present = {}
    for table, cols in headers.items():
        for c in cols:
            present.setdefault(c, []).append(table)
    rows = []
    for field, label, kind, unit in CODEBOOK:
        if headers and field not in present:
            continue
        rows.append([TEN_KE_HOACH.get(field, ''), field, label, kind, unit or '—',
                     ', '.join(present.get(field, []))])
    return rows


def _labels():
    from backend.core.chi_so import CODEBOOK
    return {f: l for f, l, *_ in CODEBOOK}


def xuat_dinh_dang(csv_path):
    """Ghi .xlsx và .dta cạnh tệp .csv. Trả về danh sách tệp đã ghi."""
    import pandas as pd
    csv_path = Path(csv_path)
    frame = pd.read_csv(csv_path, dtype={'province_code': str}, encoding='utf-8-sig', low_memory=False)
    out = []
    xlsx = csv_path.with_suffix('.xlsx')
    frame.to_excel(xlsx, index=False, sheet_name=csv_path.stem[:31])
    out.append(xlsx)
    stata = frame.copy()
    for col in stata.columns:
        if stata[col].dtype == object:
            stata[col] = stata[col].fillna('').astype(str)
    labels = _labels()
    dta = csv_path.with_suffix('.dta')
    stata.to_stata(dta, write_index=False, version=118,
                   variable_labels={c: labels[c][:80] for c in stata.columns if c in labels},
                   data_label=csv_path.stem[:80])
    out.append(dta)
    return out


def can_xuat(csv_path):
    """Chưa có .xlsx/.dta hoặc chúng cũ hơn .csv."""
    csv_path = Path(csv_path)
    t = csv_path.stat().st_mtime
    return any(not p.exists() or p.stat().st_mtime < t for p in (csv_path.with_suffix('.xlsx'), csv_path.with_suffix('.dta')))


# --- Mã tải và xử lý ảnh (nhánh inspriring-newton) ---------------------------------
NHANH_MA = 'origin/inspriring-newton'
THU_MUC_MA = ('task_pipeline', 'province_pipeline', 'pipeline_core')
TEP_MA = ('requirements.txt',)


def _lay_ma(path):
    """Chỉ mã và dữ liệu cấu hình cần để chạy: bỏ ghi chú nội bộ (.md) và tệp biên dịch."""
    if '__pycache__' in path or path.endswith(('.md', '.pyc', '.yml')):
        return False
    return path.endswith(('.py', '.json', '.csv', '.txt'))


def _lam_sach(name, data):
    """Không đưa mã thư mục Drive riêng của nhóm vào gói."""
    if name.endswith('.json'):
        try:
            obj = json.loads(data)
        except ValueError:
            return data
        if isinstance(obj, dict) and obj.get('drive_root_id'):
            obj['drive_root_id'] = ''
            return (json.dumps(obj, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    return data


def ma_xu_ly(nhanh=NHANH_MA):
    """[(đường dẫn tương đối, bytes)] của bộ mã tải/xử lý ảnh; [] nếu git không lấy được."""
    def git(*args):
        return subprocess.run(['git', '-C', str(ROOT), *args], capture_output=True, check=True).stdout
    try:
        git('fetch', '-q', 'origin', nhanh.split('/', 1)[1])
    except (OSError, subprocess.CalledProcessError):
        pass  # không mạng: dùng bản đã fetch trước đó nếu có
    try:
        raw = git('archive', '--format=tar', nhanh, *THU_MUC_MA, *TEP_MA)
    except (OSError, subprocess.CalledProcessError):
        return []
    out = []
    with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
        for member in tar.getmembers():
            if member.isfile() and _lay_ma(member.name):
                out.append((member.name, _lam_sach(member.name, tar.extractfile(member).read())))
    return out


# --- Biên bản kiểm tra dữ liệu ----------------------------------------------------
def _doc(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as s:
        return list(csv.DictReader(s))


def _so(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _dem_anh(folder):
    """{năm: số ảnh .tif} trong một thư mục ảnh."""
    count = Counter()
    if Path(folder).is_dir():
        for p in Path(folder).rglob('*.tif'):
            m = re.search(r'(?<!\d)(20\d\d)(?!\d)', p.name)
            if m:
                count[int(m.group(1))] += 1
    return count


def bien_ban(pkg, nguoi='', loi=None):
    """Nội dung Markdown của biên bản kiểm tra, tính từ các tệp thật trong gói."""
    pkg = Path(pkg)
    today = dt.date.today().strftime('%d/%m/%Y')
    out = [f'# Biên bản kiểm tra dữ liệu — {pkg.name}', '',
           f'Ngày kiểm tra: {today}' + (f'  ·  Người thực hiện: {nguoi}' if nguoi else ''), '',
           'Biên bản được lập tự động từ các tệp trong gói tại thời điểm đóng gói.', '',
           '## 1. Bảng chỉ số (data_processed/)', '',
           '| Bảng | Số dòng | Số tỉnh | Năm | Trùng khoá | Thiếu SOL | SOL âm | Kết luận |',
           '|---|---|---|---|---|---|---|---|']
    notes = []
    for path in sorted((pkg / 'data_processed').glob('*.csv')):
        rows = _doc(path)
        if not rows:
            out.append(f'| `{path.name}` | 0 | — | — | — | — | — | Bảng rỗng |')
            continue
        cols = rows[0].keys()
        codes = {r.get('province_code', '').zfill(2) for r in rows if r.get('province_code')}
        years = sorted({int(float(r['year'])) for r in rows if _so(r.get('year')) is not None})
        keys = Counter((r.get('province_code', '').zfill(2), r.get('year'), r.get('month') or '0') for r in rows)
        dup = sum(n - 1 for n in keys.values() if n > 1)
        value_col = 'sol' if 'sol' in cols else ('l_ne' if 'l_ne' in cols else None)
        missing = sum(1 for r in rows if value_col and _so(r.get(value_col)) is None) if value_col else '—'
        negative = sum(1 for r in rows if value_col and (_so(r.get(value_col)) or 0) < 0) if value_col else '—'
        ok = len(codes) == 63 and dup == 0 and negative in (0, '—')
        verdict = 'Đạt' if ok else 'Cần xem lại'
        span = f'{years[0]}–{years[-1]}' if years else '—'
        out.append(f'| `{path.name}` | {len(rows):,} | {len(codes)} | {span} | {dup} | {missing} | {negative} | {verdict} |'
                   .replace(',', '.'))
        if 'obs_status' in cols:
            flags = Counter(r.get('obs_status') or '' for r in rows)
            text = ', '.join(f'{k or "trống"}: {v}' for k, v in sorted(flags.items()))
            notes.append(f'- `{path.name}`, cờ quan sát (`obs_status`): {text}.')
    out += ['', 'Khoá mỗi dòng là `province_code` + `year` + `month` (`month` = 0 với dòng theo năm). '
            '"Thiếu SOL" là dòng không có giá trị tổng ánh sáng (thường do tháng không có quan sát sạch mây); '
            'các dòng này được giữ và gắn cờ, không thay bằng 0.', '']
    if notes:
        out += ['Cờ quan sát: A bình thường · B đứt gãy chuỗi do đổi vệ tinh · L có ảnh nhưng không có pixel hợp lệ · '
                'O không có ảnh · U ít lượt quan sát sạch mây.', ''] + notes + ['']
    out += ['## 2. Ảnh (số tệp .tif theo năm)', '']
    folders = [('raw_data/NTL/DMSP', 'Ảnh thô DMSP'), ('raw_data/NTL/VIIRS', 'Ảnh thô VIIRS'),
               ('data_intermediate/DMSP_ANNUAL', 'DMSP theo tỉnh'),
               ('data_intermediate/VIIRS_MONTHLY', 'VIIRS tháng đã lọc'),
               ('data_intermediate/VIIRS_ANNUAL', 'VIIRS năm đã lọc')]
    counts = [(label, _dem_anh(pkg / f)) for f, label in folders]
    years = sorted({y for _, c in counts for y in c})
    if years:
        out.append('| Năm | ' + ' | '.join(label for label, _ in counts) + ' |')
        out.append('|---' * (len(counts) + 1) + '|')
        for y in years:
            out.append(f'| {y} | ' + ' | '.join(str(c.get(y, 0)) for _, c in counts) + ' |')
        out.append('')
        out.append('Đối chiếu: DMSP 2004–2013 mỗi năm 1 ảnh toàn quốc + 63 ảnh tỉnh; '
                   'VIIRS mỗi năm 63 tỉnh × 12 tháng (trừ tháng nguồn không có ảnh).')
    else:
        out.append('Chưa có ảnh trong gói.')
    out += ['', '## 3. Lỗi khi tải và xử lý ảnh', '']
    if loi is None:
        out.append('Không đọc được sổ trạng thái của luồng tải ảnh.')
    elif not loi:
        out.append('Không có lượt tải ảnh đêm nào lỗi hoặc phải thử lại.')
    else:
        by = Counter(r[4] for r in loi)
        out += [f'- {k}: {v} lượt' for k, v in by.most_common()]
        out.append('')
        out.append('Chi tiết từng lượt: `logs/loi_xu_ly.csv`.')
    out += ['', '## 4. Ghi chú phương pháp', '',
            '- Ảnh DMSP (DN, 2004–2013) và VIIRS (nW/cm²/sr, 2014–2025) khác thang đo. Hiệu chỉnh liên kết '
            'DMSP–VIIRS được áp lên bảng chỉ số (các cột `_cal`), ảnh giữ nguyên giá trị gốc.',
            '- DMSP 2004–2009 là vệ tinh F16, 2010–2013 là F18, không có năm chồng lấn để hiệu chỉnh: '
            'so sánh bắc qua năm 2010 không hợp lệ (cờ `B`).', '']
    return '\n'.join(out)

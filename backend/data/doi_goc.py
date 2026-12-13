"""Đổi gốc đường dẫn trong vngis.db sau khi chép gói dữ liệu sang máy khác (tải từ Drive).

vngis.db ghi đường dẫn tuyệt đối (E:\\SatelliteData\\...) và chữ ký tệp (kích thước, mtime,
SHA-256). Sang máy khác thì đường dẫn không còn, và tải về làm đổi mtime, nên app coi
mọi ảnh/CSV là "mất hoặc đổi". Lệnh này tìm lại từng tệp TRONG GÓI rồi ghi đường dẫn mới.

Không nới kiểm tra: tệp chỉ được nhận khi
- chữ ký có SHA-256: băm tệp tìm được phải trùng (khi đó mới cập nhật mtime);
- chữ ký chỉ có kích thước: kích thước phải trùng;
- đường dẫn trơn (cog_image.path...): tên tệp trùng và khớp đuôi thư mục dài nhất, không hoà.
Tệp không tìm thấy hoặc khác nội dung thì để nguyên: app vẫn báo mất/đổi như trước.

Chỉ ghi cơ sở dữ liệu khi có gì đổi, sao lưu trước (vngis.db.backup_<thời điểm>).
Tắt uvicorn trước khi chạy; `chay_app.py` tự gọi lệnh này trước khi bật app.

    python -m backend.data.doi_goc --goi <thư mục VN_NTL_Panel_2004_2025> [--thu]
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import sys
from datetime import datetime
from pathlib import Path, PurePosixPath, PureWindowsPath

DEFAULT_DB = Path(__file__).resolve().with_name('vngis.db')
SKIP_DIRS = {'__pycache__', '.venv', '.git', '.pytest_cache', 'node_modules'}
_WINDOWS = re.compile(r'^[A-Za-z]:[\\/]')


def la_duong_dan(text):
    """Chuỗi trông như đường dẫn tuyệt đối trên Windows hoặc Linux (không phải URL, không phải /api)."""
    if not isinstance(text, str) or len(text) > 1000 or '\n' in text:
        return False
    if _WINDOWS.match(text):
        return True
    return text.startswith('/') and not text.startswith('//') and text.count('/') >= 2 and not text.startswith('/api/')


def tach_duoi(text):
    """'…/a.tif#band=1' → ('…/a.tif', '#band=1'): ô dữ liệu tham chiếu băng ảnh bằng đuôi #."""
    head, sep, tail = text.partition('#')
    return head, sep + tail


def cac_phan(text):
    """Các thành phần của đường dẫn, bỏ gốc ổ đĩa; đọc được đường dẫn Windows trên Linux và ngược lại."""
    pure = PureWindowsPath(text) if _WINDOWS.match(text) or '\\' in text else PurePosixPath(text)
    return [p for p in pure.parts if p not in (pure.anchor, '/', '\\')]


def la_chu_ky(value):
    return isinstance(value, dict) and isinstance(value.get('path'), str) and 'size' in value and 'mtime_ns' in value


def _duyet(value, gap):
    """Gọi gap(chuỗi đường dẫn, chữ ký hoặc None) cho mọi đường dẫn trong một giá trị JSON."""
    if la_chu_ky(value):
        gap(value['path'], value)
    if isinstance(value, dict):
        for k, v in value.items():
            if k == 'path' and la_chu_ky(value):
                continue
            _duyet(v, gap)
    elif isinstance(value, list):
        for v in value:
            _duyet(v, gap)
    elif la_duong_dan(value):
        gap(tach_duoi(value)[0], None)


def _doc_json(text):
    if isinstance(text, str) and text[:1] in '{[':
        try:
            return json.loads(text)
        except ValueError:
            return None
    return None


def _cac_o(connection):
    """(bảng, rowid, cột, giá trị) cho mọi ô chuỗi có thể chứa đường dẫn."""
    tables = [r[0] for r in connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
    for table in tables:
        columns = [r[1] for r in connection.execute(f'PRAGMA table_info("{table}")')]
        for row in connection.execute(f'SELECT rowid,* FROM "{table}"'):
            for column, value in zip(columns, row[1:]):
                if isinstance(value, str) and (la_duong_dan(value) or value[:1] in '{['):
                    yield table, row[0], column, value


def tham_chieu(connection):
    """{đường dẫn cũ: {'size':..., 'sha256':...}} của mọi tệp/thư mục cơ sở dữ liệu nhắc tới."""
    refs = {}

    def gap(path, sig):
        item = refs.setdefault(path, {})
        if sig:
            for key in ('size', 'sha256'):
                if sig.get(key) is not None:
                    item.setdefault(key, sig[key])
    for _, _, _, value in _cac_o(connection):
        data = _doc_json(value)
        _duyet(data if data is not None else value, gap)
    return refs


def _bam(path, cache):
    key = str(path)
    if key not in cache:
        digest = hashlib.sha256()
        with open(path, 'rb') as stream:
            for chunk in iter(lambda: stream.read(1 << 20), b''):
                digest.update(chunk)
        cache[key] = digest.hexdigest()
    return cache[key]


def _chu_ky_con_dung(sig, path):
    try:
        stat = Path(path).stat()
    except OSError:
        return False
    return stat.st_size == sig['size'] and stat.st_mtime_ns == sig['mtime_ns']


def can_doi(connection, goi=None):
    """Có tham chiếu nào trỏ tới tệp không còn, hoặc chữ ký đã lệch không? (nhanh, không băm)

    Cho goi thì tham chiếu ra NGOÀI gói cũng tính là lệch: app chạy từ gói phải đọc tệp của gói."""
    lech = []

    def gap(path, sig):
        if goi is not None and not (_WINDOWS.match(path) and os.name != 'nt') and not _trong(path, goi):
            lech.append(path)
        elif sig is not None:
            if not _chu_ky_con_dung(sig, path):
                lech.append(path)
        elif not os.path.exists(path):
            lech.append(path)
    for _, _, _, value in _cac_o(connection):
        data = _doc_json(value)
        _duyet(data if data is not None else value, gap)
    return lech


def chi_muc(goi):
    """{tên tệp viết thường: [đường dẫn]} của mọi tệp trong gói."""
    index = {}
    for folder, dirs, files in os.walk(goi):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            index.setdefault(name.lower(), []).append(Path(folder) / name)
    return index


def _duoi_chung(a, b):
    n = 0
    for x, y in zip(reversed(a), reversed(b)):
        if x.lower() != y.lower():
            break
        n += 1
    return n


def tim_tep(old, info, index, cache):
    """Tệp trong gói ứng với đường dẫn cũ, hoặc (None, lý do)."""
    parts = cac_phan(old)
    if not parts:
        return None, 'đường dẫn rỗng'
    candidates = index.get(parts[-1].lower(), [])
    if 'size' in info:
        candidates = [c for c in candidates if c.stat().st_size == info['size']]
    if not candidates:
        return None, 'không có trong gói'
    ranked = sorted(candidates, key=lambda c: -_duoi_chung(parts, c.resolve().parts))
    if 'sha256' in info:
        for c in ranked:
            if _bam(c, cache) == info['sha256']:
                return c.resolve(), None
        return None, 'có tệp cùng tên nhưng khác nội dung (SHA-256)'
    if len(ranked) > 1 and _duoi_chung(parts, ranked[0].resolve().parts) == _duoi_chung(parts, ranked[1].resolve().parts):
        return None, f'{len(ranked)} tệp cùng tên, không phân biệt được'
    return ranked[0].resolve(), None


def _tu_thu_muc(old, mapping):
    """Thư mục cũ → thư mục mới, suy ra từ một tệp bên trong đã tìm được."""
    parts = cac_phan(old)
    for old_file, new_file in mapping.items():
        file_parts = cac_phan(old_file)
        if len(file_parts) > len(parts) and [p.lower() for p in file_parts[:len(parts)]] == [p.lower() for p in parts]:
            tail = len(file_parts) - len(parts)
            new = Path(new_file)
            for _ in range(tail):
                new = new.parent
            return new
    return None


def _trong(path, goi):
    try:
        return Path(path).resolve().is_relative_to(goi)
    except OSError:
        return False


def lap_ban_do(refs, goi, kiem_bam=True):
    """(ánh xạ {cũ: mới}, {cũ: lý do không tìm được}).

    Ưu tiên tệp TRONG gói: đường dẫn cũ còn tồn tại ở chỗ khác trên máy này (vd. thử gói
    ngay trên máy đóng gói) thì vẫn trỏ vào gói, chỉ dùng chỗ cũ khi gói không có."""
    goi = Path(goi).resolve()
    index, cache = chi_muc(goi), {}
    mapping, missing, dirs_out = {}, {}, []

    def hop_le(path, info):
        return path.is_file() and ('sha256' not in info or _bam(path, cache) == info['sha256'])

    for old, info in sorted(refs.items()):
        info = info if kiem_bam else {k: v for k, v in info.items() if k != 'sha256'}
        here = Path(old) if not _WINDOWS.match(old) or os.name == 'nt' else None
        if here is not None and here.is_dir():
            if not _trong(here, goi):
                dirs_out.append(old)
            continue
        if here is not None and _trong(here, goi) and hop_le(here, info):
            mapping[old] = here.resolve()
            continue
        found, reason = tim_tep(old, info, index, cache)
        if found is not None:
            mapping[old] = found
        elif here is not None and hop_le(here, info):
            mapping[old] = here.resolve()
        else:
            missing[old] = reason
    for old in list(missing) + dirs_out:
        if not cac_phan(old) or '.' in cac_phan(old)[-1]:
            continue
        folder = _tu_thu_muc(old, {k: v for k, v in mapping.items() if _trong(v, goi)} or mapping)
        if folder is not None and folder.is_dir():
            mapping[old] = folder.resolve()
            missing.pop(old, None)
    return mapping, missing


def _viet_lai(value, mapping):
    """Bản sao của giá trị với đường dẫn mới; chữ ký được cập nhật mtime theo tệp mới."""
    if la_chu_ky(value) and value['path'] in mapping:
        new = Path(mapping[value['path']])
        out = {k: _viet_lai(v, mapping) for k, v in value.items() if k != 'path'}
        out['path'] = str(new)
        if new.is_file():
            out['mtime_ns'] = new.stat().st_mtime_ns
        return {k: out[k] for k in value}
    if isinstance(value, dict):
        return {k: _viet_lai(v, mapping) for k, v in value.items()}
    if isinstance(value, list):
        return [_viet_lai(v, mapping) for v in value]
    if isinstance(value, str) and la_duong_dan(value):
        head, tail = tach_duoi(value)
        if head in mapping:
            return str(mapping[head]) + tail
    return value


def ap_dung(connection, mapping):
    """Ghi đường dẫn mới vào mọi ô; trả về số ô đã đổi."""
    updates = []
    for table, rowid, column, value in list(_cac_o(connection)):
        data = _doc_json(value)
        if data is not None:
            new = _viet_lai(data, mapping)
            text = json.dumps(new, ensure_ascii=False) if new != data else value
        else:
            text = _viet_lai(value, mapping)
        if text != value:
            updates.append((table, column, text, rowid))
    with connection:
        for table, column, text, rowid in updates:
            connection.execute(f'UPDATE "{table}" SET "{column}"=? WHERE rowid=?', (text, rowid))
    return len(updates)


def run(db=DEFAULT_DB, goi=None, kiem_bam=True, thu=False, log=print):
    """Đổi gốc nếu cần. Trả về dict tóm tắt; không đổi gì nếu mọi tham chiếu đã đúng."""
    db = Path(db)
    if not db.is_file():
        raise FileNotFoundError(f'Không thấy cơ sở dữ liệu {db}')
    goi = Path(goi or db.resolve().parents[3]).resolve()
    la_goi = (goi / 'du_lieu_app').is_dir() or (goi / 'dashboard' / 'du_lieu_app').is_dir()
    with sqlite3.connect(db) as connection:
        lech = can_doi(connection, goi if la_goi else None)
        if not lech:
            return dict(changed=0, mapped=0, missing={}, goi=str(goi))
        log(f'{len(lech)} đường dẫn trong {db.name} không khớp máy này; tìm lại trong {goi} ...')
        refs = tham_chieu(connection)
    mapping, missing = lap_ban_do(refs, goi, kiem_bam)
    mapping = {old: new for old, new in mapping.items() if str(new) != old or old in lech}
    log(f'  tìm được {len(mapping)} tệp/thư mục, còn thiếu {len(missing)}')
    if thu or not mapping:
        return dict(changed=0, mapped=len(mapping), missing=missing, goi=str(goi))
    backup = db.with_name(f'{db.name}.backup_{datetime.now():%Y%m%d_%H%M%S}')
    shutil.copy2(db, backup)
    draft = db.with_name(db.name + '.doi_goc_tmp')
    shutil.copy2(db, draft)
    try:
        with sqlite3.connect(draft) as connection:
            changed = ap_dung(connection, mapping)
        connection.close()
        os.replace(draft, db)
    finally:
        if draft.exists():
            draft.unlink()
    log(f'  đã ghi {changed} ô; bản sao lưu: {backup.name}')
    return dict(changed=changed, mapped=len(mapping), missing=missing, goi=str(goi), backup=str(backup))


def main(argv=None):
    ap = argparse.ArgumentParser(description='Đổi gốc đường dẫn trong vngis.db sang gói dữ liệu trên máy này')
    ap.add_argument('--db', type=Path, default=Path(os.environ.get('VNGIS_DB', DEFAULT_DB)))
    ap.add_argument('--goi', type=Path, help='thư mục gói VN_NTL_Panel_2004_2025 (mặc định: suy từ vị trí db)')
    ap.add_argument('--thu', action='store_true', help='chỉ báo, không ghi')
    ap.add_argument('--khong-bam', action='store_true',
                    help='chỉ so tên + kích thước, không băm SHA-256 (nhanh hơn, kém chắc chắn hơn)')
    a = ap.parse_args(argv)
    result = run(a.db, a.goi, kiem_bam=not a.khong_bam, thu=a.thu)
    if result['missing']:
        print(f'Không tìm được {len(result["missing"])} tệp (app sẽ báo mất/đổi ở các mục này), ví dụ:')
        for old, reason in list(result['missing'].items())[:10]:
            print(f'  {old}: {reason}')
    if not result['changed'] and not result['missing'] and not result['mapped']:
        print('Mọi đường dẫn đã khớp, không cần đổi.')
    return 0


if __name__ == '__main__':
    sys.exit(main())

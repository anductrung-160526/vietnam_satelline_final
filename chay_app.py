"""Chạy VNGISDash bằng một lệnh, kể cả ngay sau khi tải gói từ Drive về máy khác.

    cd VN_NTL_Panel_2004_2025/dashboard
    pip install -r backend/requirements.txt
    python chay_app.py                 # rồi mở http://localhost:8000

Trước khi bật app, lệnh này kiểm đường dẫn trong backend/data/vngis.db. Nếu chúng trỏ tới
ổ của máy đã đóng gói (E:\\SatelliteData...), nó tìm lại từng tệp trong gói, đối chiếu
SHA-256 rồi ghi đường dẫn mới (backend/data/doi_goc.py). Lần chạy sau không phải làm lại.
"""
import argparse
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def thu_muc_goi():
    """Gói VN_NTL_Panel_2004_2025 nếu app nằm trong dashboard/ của gói, nếu không thì chính repo."""
    return HERE.parent if (HERE.parent / 'data_processed').is_dir() else HERE


def main(argv=None):
    ap = argparse.ArgumentParser(description='Chạy VNGISDash')
    ap.add_argument('--port', type=int, default=8000)
    ap.add_argument('--host', default='127.0.0.1')
    ap.add_argument('--goi', type=Path, default=None, help='thư mục gói (mặc định: thư mục cha của dashboard/)')
    ap.add_argument('--khong-doi-goc', action='store_true', help='không kiểm/đổi đường dẫn trong vngis.db')
    ap.add_argument('--mo-trinh-duyet', action='store_true', help='tự mở trình duyệt khi app đã sẵn sàng')
    a = ap.parse_args(argv)

    from backend.data import doi_goc
    db = Path(os.environ.get('VNGIS_DB', doi_goc.DEFAULT_DB))
    if not db.is_file():
        print(f'Không thấy {db}. Gói tải về phải có dashboard/backend/data/vngis.db.')
        return 1
    if not (HERE / 'backend' / 'data' / 'provinces.geojson').is_file() and 'VNGIS_BOUNDARIES' not in os.environ:
        print('CẢNH BÁO: thiếu backend/data/provinces.geojson, bản đồ sẽ không có ranh giới tỉnh.')
    if not a.khong_doi_goc:
        result = doi_goc.run(db, a.goi or thu_muc_goi())
        if result['missing']:
            print(f'CẢNH BÁO: {len(result["missing"])} tệp app cần không có trong gói; '
                  'các mục đó sẽ hiện "mất/đổi". Xem: python -m backend.data.doi_goc --thu')

    import uvicorn
    print(f'Mở http://{a.host}:{a.port}')
    if a.mo_trinh_duyet:
        import threading
        import webbrowser
        threading.Timer(3, webbrowser.open, args=[f'http://localhost:{a.port}']).start()
    uvicorn.run('backend.api.main:app', host=a.host, port=a.port)
    return 0


if __name__ == '__main__':
    sys.exit(main())

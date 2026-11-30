"""Kiểm tra phần còn lại của scripts/do_so_lop_sang.py: GVF và hai đường đối chứng.

Silhouette đã bị xoá khỏi script (30/11) cùng lúc chuyển bộ phân lớp sang Jenks
Natural Breaks, nên không còn test nào cho nó. Script này chỉ ĐO dữ liệu đỡ được
mấy lớp; nó KHÔNG đặt mốc cho dự án (mốc do backend/data/build_light_classes.py
tính bằng Jenks trên ảnh trung bình toàn giai đoạn, trên thang tuyến tính).

Mọi mẫu ở đây là dữ liệu tổng hợp.
"""
import importlib.util
from pathlib import Path

import numpy as np

GOC = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('do_so', GOC / 'scripts' / 'do_so_lop_sang.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def _hist(mau, so_bin=256):
    return mod.hist_tu_mau(mau, so_bin)


def test_khong_con_silhouette_trong_script():
    assert not hasattr(mod, 'silhouette_bin') and not hasattr(mod, 'duong_silhouette')
    assert 'ilhouette' not in (mod.__doc__ or '')


def test_gvf_tang_dan_va_khong_vuot_1():
    rng = np.random.default_rng(2)
    mau = np.exp(rng.normal(1.0, 1.0, 20000))
    tam, dem = _hist(mau)
    gvf, _ = mod.duong_gvf(tam, dem, 6)
    assert gvf[1] == 0.0
    assert all(gvf[k] <= gvf[k + 1] + 1e-12 for k in range(1, 6))
    assert gvf[6] < 1.0


def test_doi_chung_co_cum_sup_o_k3_con_doi_chung_tron_thi_khong():
    """Dấu hiệu đọc được: mức tăng GVF SỤP ngay sau số lớp thật, chứ không phải GVF cao."""
    rng = np.random.default_rng(2)
    n = 20000
    cum = np.concatenate([np.exp(rng.normal(np.log(3), .15, int(n * .6))),
                          np.exp(rng.normal(np.log(30), .15, int(n * .3))),
                          np.exp(rng.normal(np.log(300), .15, int(n * .1)))])
    tron = np.exp(rng.normal(np.log(cum).mean(), np.log(cum).std(), n))

    def tang(gvf, k):
        return gvf[k] - gvf[k - 1]

    def k_tu_nhien(gvf, k_max=6):
        for k in range(2, k_max):
            if tang(gvf, k) > 0 and tang(gvf, k + 1) < 0.05 * tang(gvf, k):
                return k
        return None

    gvf_cum, _ = mod.duong_gvf(*_hist(cum), 6)
    gvf_tron, _ = mod.duong_gvf(*_hist(tron), 6)
    assert k_tu_nhien(gvf_cum) == 3          # bộ có đáp án biết trước
    assert k_tu_nhien(gvf_tron) is None      # bộ không có cụm nào


def test_moc_tra_ve_dung_so_ranh_va_tang_dan():
    rng = np.random.default_rng(5)
    mau = np.concatenate([rng.lognormal(c, .1, 2000) for c in (0.0, 2.0, 4.0, 6.0)])
    tam, dem = _hist(mau)
    _, moc = mod.duong_gvf(tam, dem, 6)
    for k in (2, 4, 6):
        ranh = moc(k)
        assert len(ranh) == k - 1
        assert all(a < b for a, b in zip(ranh, ranh[1:]))
        assert tam[0] < ranh[0] and ranh[-1] < tam[-1]

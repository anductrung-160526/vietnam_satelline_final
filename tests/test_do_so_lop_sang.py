import importlib.util
from pathlib import Path

import numpy as np

GOC = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('do_so', GOC / 'scripts' / 'do_so_lop_sang.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def _hist(mau, so_bin=256):
    return mod.hist_tu_mau(mau, so_bin)


def test_silhouette_khop_tinh_tung_diem():
    rng = np.random.default_rng(1)
    x = np.sort(np.concatenate([rng.normal(1, .3, 60), rng.normal(2.5, .3, 40),
                                rng.normal(4, .3, 30)]))
    nhan = np.searchsorted([1.8, 3.2], x)
    d = np.abs(x[:, None] - x[None, :])
    s = []
    for i in range(len(x)):
        c = nhan == nhan[i]
        a_ = d[i, c].sum() / (c.sum() - 1)
        b_ = min(d[i, nhan == k].mean() for k in set(nhan) if k != nhan[i])
        s.append((b_ - a_) / max(a_, b_))
    # mỗi điểm là một bin riêng, trọng số 1: phải khớp phép tính định nghĩa
    assert abs(mod.silhouette_bin(x, np.ones(len(x)), nhan) - np.mean(s)) < 1e-9


def test_cum_k3_cao_hon_tron():
    rng = np.random.default_rng(2)
    n = 20000
    cum = np.concatenate([np.exp(rng.normal(np.log(3), .15, int(n * .6))),
                          np.exp(rng.normal(np.log(30), .15, int(n * .3))),
                          np.exp(rng.normal(np.log(300), .15, int(n * .1)))])
    tron = np.exp(rng.normal(np.log(cum).mean(), np.log(cum).std(), n))
    kq = {}
    for ten, m in (('cum', cum), ('tron', tron)):
        tam, dem = _hist(m)
        _, moc = mod.duong_gvf(tam, dem, 6)
        kq[ten] = mod.duong_silhouette(tam, dem, moc, 6)
    assert max(kq['cum'], key=kq['cum'].get) == 3
    assert kq['cum'][3] > kq['tron'][3] + 0.3


def test_mot_lop_tra_none():
    assert mod.silhouette_bin(np.array([1., 2.]), np.array([5., 5.]), np.array([0, 0])) is None

"""Kiểm tra mô-đun Jenks trên DỮ LIỆU TỔNG HỢP.

Mọi số trong tệp này do test tự dựng, KHÔNG phải ảnh vệ tinh thật. Không test nào
ở đây chứng minh mốc thật của dự án; mốc thật chỉ có sau khi chạy trên máy có
E:\\SatelliteData. Thuần numpy, không cần rasterio.
"""
import itertools

import numpy as np
import pytest

from backend.core.jenks import (SO_LOP_SANG, TEN_LOP, breaks_from_values, classify,
                                fisher_jenks_moi_k, gvf, histogram, validate_breaks)


def test_ten_lop_du_nam_ma():
    assert TEN_LOP == ['Không sáng', 'Sáng yếu', 'Sáng trung bình', 'Sáng mạnh', 'Sáng cực mạnh']
    assert SO_LOP_SANG == 4


def test_jenks_tim_lai_bon_cum_tach_ro():
    """Bốn cụm tách hẳn nhau: mốc phải nằm đúng vào bốn khoảng trống giữa các cụm."""
    rng = np.random.default_rng(20261130)
    cum = [rng.normal(c, 0.4, 500) for c in (2.0, 20.0, 60.0, 150.0)]
    mau = np.concatenate(cum)
    breaks, chi_tiet = breaks_from_values(mau, 'VIIRS', bins=2048)
    assert breaks[0] == 0.5
    assert 2.0 < breaks[1] < 20.0
    assert 20.0 < breaks[2] < 60.0
    assert 60.0 < breaks[3] < 150.0
    # Mỗi cụm nằm trọn trong một lớp.
    for i, c in enumerate(cum, start=1):
        assert set(np.unique(classify(c, breaks, 'VIIRS'))) == {i}
    assert chi_tiet['gvf'] > 0.99
    assert chi_tiet['bins'] == 2048


def _sse(mau, moc):
    nhan = np.searchsorted(moc, mau, side='right')
    return sum(float(((mau[nhan == j] - mau[nhan == j].mean()) ** 2).sum())
               for j in range(len(moc) + 1) if np.any(nhan == j))


def test_sse_jenks_khong_lon_hon_moi_cach_chia_ngau_nhien():
    rng = np.random.default_rng(7)
    mau = np.concatenate([rng.normal(c, 1.5, 300) for c in (3.0, 12.0, 40.0, 90.0)])
    mau = mau[mau >= 0.5]
    tam, dem, meta = histogram(mau, 'VIIRS', bins=2048)
    breaks, _ = breaks_from_values(mau, 'VIIRS', bins=2048)
    # So trên CHÍNH histogram Jenks đã dùng, nếu không là so hai hàm mục tiêu khác nhau.
    def sse_hist(moc):
        nhan = np.searchsorted(moc, tam, side='right')
        tong = 0.0
        for j in range(len(moc) + 1):
            o = nhan == j
            if np.any(o):
                tb = np.average(tam[o], weights=dem[o])
                tong += float(np.sum(dem[o] * (tam[o] - tb) ** 2))
        return tong
    toi_uu = sse_hist(breaks[1:])
    for _ in range(200):
        thu = np.sort(rng.choice(tam, size=SO_LOP_SANG - 1, replace=False))
        assert sse_hist(list(thu)) >= toi_uu - 1e-6


def test_bien_bang_moc_thuoc_lop_cao_hon_va_nan_khong_thanh_lop():
    breaks = [0.5, 4.0, 16.0, 37.0]
    gia_tri = np.array([0.0, 0.49, 0.5, 3.99, 4.0, 15.99, 16.0, 36.99, 37.0, 63.0])
    assert classify(gia_tri, breaks, 'VIIRS').tolist() == [0, 0, 1, 1, 2, 2, 3, 3, 4, 4]
    assert classify(np.array([np.nan, np.inf, -np.inf]), breaks, 'VIIRS').tolist() == [-1, -1, -1]


def test_dmsp_dn_nguyen_khop_vet_can():
    """Bin nguyên nên Jenks là chính xác tuyệt đối: so với vét cạn mọi cách chia."""
    dn = np.array([1, 1, 2, 2, 3, 9, 10, 10, 30, 31, 55, 58, 60], dtype='float64')
    breaks, chi_tiet = breaks_from_values(dn, 'DMSP')
    assert breaks[0] == 1.0
    assert chi_tiet['bin_mode'] == 'integer_dn'
    gia_tri = np.unique(dn)
    tot = min(itertools.combinations(list(gia_tri[1:]), SO_LOP_SANG - 1),
              key=lambda m: _sse(dn, list(m)))
    assert _sse(dn, breaks[1:]) == pytest.approx(_sse(dn, list(tot)))
    # Mốc là chính giá trị DN, nên DN bằng mốc rơi vào lớp trên, không có nửa đơn vị.
    assert all(float(b).is_integer() for b in breaks[1:])


def test_moc_viirs_on_dinh_khi_doi_so_bin():
    rng = np.random.default_rng(11)
    mau = np.concatenate([rng.normal(c, 1.0, 400) for c in (2.0, 11.0, 35.0, 80.0)])
    mau = mau[mau >= 0.5]
    b2048, m2048 = breaks_from_values(mau, 'VIIRS', bins=2048)
    b1024, m1024 = breaks_from_values(mau, 'VIIRS', bins=1024)
    rong = max(m2048['bin_width'], m1024['bin_width'])
    assert np.allclose(b2048[1:], b1024[1:], atol=2 * rong)


def test_chan_ap_nham_bo_moc_cua_nguon_kia():
    viirs = [0.5, 4.0, 16.0, 37.0]
    dmsp = [1.0, 10.0, 30.0, 50.0]
    validate_breaks(viirs, 'VIIRS')
    validate_breaks(dmsp, 'DMSP')
    with pytest.raises(ValueError, match='không thuộc nguồn DMSP'):
        validate_breaks(viirs, 'DMSP')
    with pytest.raises(ValueError, match='không thuộc nguồn VIIRS'):
        validate_breaks(dmsp, 'VIIRS')
    with pytest.raises(ValueError, match='không thuộc nguồn DMSP'):
        classify(np.array([5.0]), viirs, 'DMSP')
    with pytest.raises(ValueError, match='VIIRS hoặc DMSP'):
        validate_breaks(viirs, 'PANDA')


def test_tu_choi_moc_khong_tang_va_tap_rong():
    with pytest.raises(ValueError, match='tăng nghiêm ngặt'):
        validate_breaks([0.5, 4.0, 4.0, 37.0], 'VIIRS')
    with pytest.raises(ValueError, match='bốn ngưỡng hữu hạn'):
        validate_breaks([0.5, 4.0, 16.0], 'VIIRS')
    with pytest.raises(ValueError, match='không khớp mốc từ tập rỗng'):
        breaks_from_values(np.array([0.0, 0.1, 0.49]), 'VIIRS')
    with pytest.raises(ValueError, match='DN nguyên'):
        breaks_from_values(np.array([1.5, 2.5, 3.5, 9.5]), 'DMSP')


def test_gvf_la_so_mo_ta_tang_theo_k():
    rng = np.random.default_rng(3)
    mau = np.exp(rng.normal(1.0, 1.0, 5000))
    mau = mau[mau >= 0.5]
    tam, dem, _ = histogram(mau, 'VIIRS', bins=512)
    gia = [gvf(tam, dem, k) for k in range(1, 7)]
    assert gia[0] == 0.0
    assert all(a <= b + 1e-12 for a, b in zip(gia, gia[1:]))


def test_fisher_jenks_tra_sse_moi_k_giam_dan():
    tam = np.arange(1.0, 21.0)
    dem = np.ones_like(tam)
    sse, cat = fisher_jenks_moi_k(tam, dem, 5)
    assert all(sse[k] >= sse[k + 1] - 1e-9 for k in range(1, 5))
    assert len(cat(4)) == 3


def test_thang_log_di_lech_khoi_bai_nhung_chia_duoc_duoi_nang():
    """Phân bố đuôi nặng: thang tuyến tính dồn gần hết vào lớp 1, thang log thì không.

    Dữ liệu tổng hợp mô phỏng hình dạng của bức xạ VIIRS, KHÔNG phải số thật.
    """
    rng = np.random.default_rng(31)
    mau = np.concatenate([rng.lognormal(0.2, .5, 200000),      # nền đô thị mờ
                          rng.lognormal(5.5, .4, 300)])        # ít pixel cực sáng
    mau = mau[mau >= 0.5]

    def ty_le_lop1(breaks):
        nhan = classify(mau, breaks, 'VIIRS')
        sang = nhan > 0
        return float((nhan[sang] == 1).sum())/float(sang.sum())

    tuyen_tinh, ct_tt = breaks_from_values(mau, 'VIIRS', bins=2048)
    log, ct_log = breaks_from_values(mau, 'VIIRS', bins=2048, scale='log')
    assert ct_tt['jenks_scale'] == 'linear' and ct_log['jenks_scale'] == 'log'
    assert log[0] == 0.5                      # cận dưới lớp 1 không đổi
    assert all(a < b for a, b in zip(log, log[1:]))
    assert ty_le_lop1(tuyen_tinh) > 0.95      # thang tuyến tính: gần như một lớp
    assert ty_le_lop1(log) < 0.80             # thang log chia được hơn
    assert log[1] < tuyen_tinh[1]             # mốc đầu tiên thấp hơn hẳn


def test_scale_khong_hop_le_bi_tu_choi():
    with pytest.raises(ValueError, match="'linear'"):
        breaks_from_values(np.array([1.0, 2.0, 3.0, 9.0]), 'VIIRS', scale='log10')


def test_cap_chi_kep_khi_tim_moc_va_ghi_lai_so_pixel_vuot():
    """Cap chỉ đổi mốc: ảnh nguồn không đổi, pixel vượt cap vẫn vào lớp cao nhất."""
    rng = np.random.default_rng(7)
    mau = np.concatenate([rng.lognormal(0.2, .5, 100000), rng.lognormal(5.5, .4, 300)])
    mau = mau[mau >= 0.5]
    goc = mau.copy()
    khong_cap, ct0 = breaks_from_values(mau, 'VIIRS', bins=2048)
    co_cap, ct1 = breaks_from_values(mau, 'VIIRS', bins=2048, cap=100.0)
    assert np.array_equal(mau, goc)                       # không sửa dữ liệu đầu vào
    assert ct0['cap'] is None and ct0['pixels_above_cap'] == 0
    assert ct1['cap'] == 100.0 and ct1['pixels_above_cap'] == int((mau > 100.0).sum()) > 0
    assert max(co_cap) <= 100.0 and max(khong_cap) > 100.0
    assert classify(np.array([1e6]), co_cap, 'VIIRS')[0] == 4   # vượt cap vẫn lớp cao nhất


@pytest.mark.parametrize('cap', [0.5, 0.1, float('nan'), float('inf')])
def test_cap_khong_hop_le_bi_tu_choi(cap):
    with pytest.raises(ValueError, match='cap'):
        breaks_from_values(np.array([1.0, 2.0, 3.0, 9.0]), 'VIIRS', cap=cap)

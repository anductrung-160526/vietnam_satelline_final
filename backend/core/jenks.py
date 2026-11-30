"""Jenks Natural Breaks cho phân lớp sáng, theo Li, Chen & Ma (2024).

Li, T., Chen, H., & Ma, C. (2024). China's urbanisation evolution and metropolitan
area expansion, based on the Prolonged Artificial Nighttime-light Dataset
(PANDA, 1984-2020). International Journal of Digital Earth, 17(1), 2347448.
https://doi.org/10.1080/17538947.2024.2347448 - mục 3, 3.1 và Hình 2.

Nguyên tắc lấy từ bài, KHÔNG thêm gì:

1. Jenks Natural Breaks (Jenks 1967): cực đại hoá phương sai giữa các lớp, cực
   tiểu hoá phương sai trong lớp. Ở đây giải bằng quy hoạch động Fisher-Jenks nên
   là tối ưu TOÀN CỤC với mỗi k, không phải k-means, không học máy.
2. Mốc tính trên ẢNH TRUNG BÌNH của toàn bộ giai đoạn, không chạy lại từng năm.
3. k = 4 lớp sáng (bài: Low, Medium, High, Extremely-high), cộng trạng thái
   "Without NTL" cho pixel không sáng. Trạng thái đó KHÔNG do Jenks tạo ra.
4. Một bộ mốc duy nhất áp cho mọi năm và mọi tỉnh.
5. Khoảng đóng bên trái, mở bên phải: bằng mốc thì thuộc lớp CAO hơn.

Bài không chọn số lớp bằng chỉ số thống kê nào, nên mô-đun này KHÔNG có tham số
"chọn k", không phân vị, không Silhouette. GVF chỉ là số mô tả để báo cáo.

Hai nguồn có hai thang đo khác nhau nên có HAI bộ mốc riêng, không bao giờ dùng
chéo (xem `validate_breaks`): VIIRS tính bằng nW/cm²/sr, DMSP tính bằng DN 0-63.
Dự án không có thang pixel chung giữa hai nguồn, vì hiệu chỉnh DMSP->VIIRS hiện
có chỉ ở cấp tỉnh trên tổng `sol`.
"""
import numpy as np

CODE_VERSION = 'jenks_li2024_v1'
METHOD_NAME = 'JENKS_LI2024_MEAN_IMAGE'
SO_LOP_SANG = 4                 # k của Jenks; mã lớp 1..4. Quy ước của bài, không tự chọn.

TEN_LOP = ['Không sáng', 'Sáng yếu', 'Sáng trung bình', 'Sáng mạnh', 'Sáng cực mạnh']

# `floor` là cận dưới của lớp 1, tức cũng là mốc đầu của bộ bốn mốc.
#   VIIRS: ngưỡng nền 0,5 của dự án (CLAUDE.md); dưới mức đó là lớp 0.
#   DMSP : DN 0 là lớp 0 vì `stable_lights` của NOAA đã loại nền; lớp 1 từ DN >= 1.
NGUON = {
    'VIIRS': dict(floor=0.5, unit='nW/cm²/sr', bin_mode='linear', bins=2048,
                  years=(2014, 2025)),
    'DMSP': dict(floor=1.0, unit='DN', bin_mode='integer', bins=None,
                 years=(2004, 2013)),
}

# Ngưỡng "có ánh sáng" (lit_threshold) KHÁC ngưỡng nền và nằm ngoài việc phân lớp;
# để ở đây chỉ để mã khác khỏi suy ra nó từ mã lớp.
NGUONG_SANG = {'VIIRS': 1.5, 'DMSP': 5.0}


def spec(source):
    if source not in NGUON:
        raise ValueError(f'Nguồn phải là VIIRS hoặc DMSP, nhận {source!r}.')
    return NGUON[source]


def fisher_jenks_moi_k(tam, dem, k_max):
    """Một lượt quy hoạch động cho SSE tối ưu của MỌI k từ 1 đến k_max.

    Bảng chi_phi[lop, n] chính là SSE tối ưu khi chia thành `lop` nhóm, nên không
    phải chạy lại từ đầu cho từng k. Vector hoá theo i để chạy được với nhiều bin.

    Trả về (sse, chi_so_cat): `sse[k]` là SSE tối ưu; `chi_so_cat(k)` trả danh sách
    chỉ số bin bắt đầu của các lớp 2..k (dùng để đặt mốc theo lưới bin).
    """
    tam = np.asarray(tam, dtype='float64')
    dem = np.asarray(dem, dtype='float64')
    if tam.ndim != 1 or tam.shape != dem.shape or tam.size == 0:
        raise ValueError('Cần hai mảng một chiều cùng độ dài, không rỗng.')
    if np.any(np.diff(tam) <= 0):
        raise ValueError('Tâm bin phải tăng nghiêm ngặt.')
    if np.any(dem <= 0) or not np.all(np.isfinite(dem)) or not np.all(np.isfinite(tam)):
        raise ValueError('Số pixel mỗi bin phải dương hữu hạn; bỏ bin rỗng trước khi gọi.')
    n = tam.size
    if k_max < 1 or k_max > n:
        raise ValueError(f'k phải trong 1..{n} với {n} bin có dữ liệu.')

    w = np.concatenate([[0.0], np.cumsum(dem)])
    s = np.concatenate([[0.0], np.cumsum(dem * tam)])
    s2 = np.concatenate([[0.0], np.cumsum(dem * tam * tam)])

    def sse_den(j):                       # sai lệch của bin i..j-1, với mọi i < j
        i = np.arange(j)
        n_ = w[j] - w[i]
        with np.errstate(divide='ignore', invalid='ignore'):
            gia = s2[j] - s2[i] - np.where(n_ > 0, (s[j] - s[i]) ** 2 / n_, 0.0)
        return np.maximum(gia, 0.0)

    chi_phi = np.full((k_max + 1, n + 1), np.inf)
    cat = np.zeros((k_max + 1, n + 1), dtype=int)
    chi_phi[0, 0] = 0.0
    for lop in range(1, k_max + 1):
        for j in range(lop, n + 1):
            gia = chi_phi[lop - 1, :j] + sse_den(j)
            i = int(np.argmin(gia))
            chi_phi[lop, j] = gia[i]
            cat[lop, j] = i
    sse = {k: float(chi_phi[k, n]) for k in range(1, k_max + 1)}

    def chi_so_cat(k):
        if k not in sse:
            raise ValueError(f'Chưa tính k={k}.')
        ranh, j = [], n
        for lop in range(k, 1, -1):
            j = int(cat[lop, j])
            ranh.append(j)
        return sorted(ranh)

    return sse, chi_so_cat


def gvf(tam, dem, k):
    """Goodness of variance fit: 1 - SSE(k)/SSE(1). Số MÔ TẢ, không dùng để chọn k."""
    sse, _ = fisher_jenks_moi_k(tam, dem, k)
    goc = sse[1]
    return 1.0 - sse[k] / goc if goc > 0 else 0.0


def histogram(values, source, bins=None, scale='linear', cap=None):
    """Histogram có trọng số của các pixel SẼ vào Jenks (đã bỏ lớp 0 và NoData).

    DMSP: DN là số nguyên nên đếm theo từng giá trị DN, không gộp bin -> Jenks
    chạy trên phân bố đầy đủ, kết quả chính xác tuyệt đối.
    VIIRS: bin tuyến tính mịn từ ngưỡng nền tới giá trị lớn nhất.

    `scale='log'` ĐI LỆCH khỏi bài báo: bin đều trên log(giá trị). Chỉ dùng khi thang
    tuyến tính không chia được dữ liệu, và phải khai báo rõ trong báo cáo. Bài chạy
    tuyến tính được vì PANDA là DN bị chặn 0-63; bức xạ VIIRS không chặn trên.

    `cap` (tuỳ chọn) đặt TRẦN chỉ để TÌM MỐC: giá trị lớn hơn cap được kẹp về cap trước
    khi gom histogram, mô phỏng điều kiện dữ liệu bị chặn trên của PANDA. Cap KHÔNG sửa
    ảnh nguồn và không đổi `sol`; khi phân lớp, pixel vượt cap vẫn rơi vào lớp cao nhất.
    Đây là điều chỉnh đi lệch khỏi bài báo, phải khai báo cùng giá trị cap.

    Trả (tam, dem, meta) với meta ghi kiểu bin, số bin, độ rộng bin và cạnh bin.
    """
    if scale not in ('linear', 'log'):
        raise ValueError("scale phải là 'linear' (như bài báo) hoặc 'log'.")
    info = spec(source)
    values = np.asarray(values, dtype='float64').ravel()
    values = values[np.isfinite(values)]
    values = values[values >= info['floor']]
    if values.size == 0:
        raise ValueError(f'Không có pixel nào >= ngưỡng lớp 0 của {source}; không khớp mốc từ tập rỗng.')
    tren_cap = 0
    if cap is not None:
        cap = float(cap)
        if not np.isfinite(cap) or cap <= info['floor']:
            raise ValueError(f"cap phải hữu hạn và lớn hơn ngưỡng lớp 0 ({info['floor']}), nhận {cap}.")
        tren_cap = int((values > cap).sum())
        values = np.minimum(values, cap)
    extra = dict(cap=cap, pixels_above_cap=tren_cap)
    if info['bin_mode'] == 'integer' and scale == 'linear':
        nguyen = np.rint(values).astype('int64')
        if np.any(np.abs(values - nguyen) > 1e-6):
            raise ValueError('Ảnh DMSP phải là DN nguyên; giá trị thực không dùng bin nguyên.')
        dem_day = np.bincount(nguyen)
        dn = np.nonzero(dem_day)[0]
        meta = dict(bin_mode='integer_dn', bins=int(dn.size), bin_width=1.0,
                    bin_edges_from=float(dn.min()), bin_edges_to=float(dn.max()),
                    exact='mỗi giá trị DN một bin, không gộp')
        return dn.astype('float64'), dem_day[dn].astype('float64'), (meta | extra)
    so_bin = int(bins or info['bins'])
    if so_bin < 2:
        raise ValueError('Cần ít nhất 2 bin.')
    if scale == 'log':
        x = np.log(values)
        lo, hi = float(np.log(info['floor'])), float(x.max())
        if not hi > lo:
            raise ValueError('Giá trị lớn nhất không vượt ngưỡng nền; phân bố suy biến.')
        dem_day, canh = np.histogram(x, bins=so_bin, range=(lo, hi))
        tam = (canh[:-1] + canh[1:]) / 2
        giu = dem_day > 0
        meta = dict(bin_mode='log', bins=so_bin, bin_width=float(canh[1] - canh[0]),
                    bin_edges_from=lo, bin_edges_to=hi, scale='log',
                    exact='bin đều trên log(giá trị); mốc quy về đơn vị gốc bằng exp')
        return tam[giu], dem_day[giu].astype('float64'), (meta | extra | dict(canh=canh))
    lo, hi = float(info['floor']), float(values.max())
    if not hi > lo:
        raise ValueError('Giá trị lớn nhất không vượt ngưỡng nền; phân bố suy biến.')
    dem_day, canh = np.histogram(values, bins=so_bin, range=(lo, hi))
    tam = (canh[:-1] + canh[1:]) / 2
    giu = dem_day > 0
    meta = dict(bin_mode='linear', bins=so_bin, bin_width=float(canh[1] - canh[0]),
                bin_edges_from=lo, bin_edges_to=hi, scale='linear',
                exact='mốc làm tròn về cạnh bin; sai số tối đa một độ rộng bin')
    return tam[giu], dem_day[giu].astype('float64'), (meta | extra | dict(canh=canh))


def _moc_tu_bin(tam, chi_so, meta):
    """Đặt mốc ở ranh giới giữa hai bin liền kề, làm tròn theo lưới bin.

    DMSP: mốc là chính giá trị DN đầu của lớp trên, nên "bằng mốc thuộc lớp cao
    hơn" khớp đúng với DN nguyên, không có nửa đơn vị lơ lửng.
    VIIRS: mốc là cạnh bin nằm giữa hai bin, nên luôn nằm trên lưới bin.
    """
    if meta['bin_mode'] == 'integer_dn':
        return [float(tam[i]) for i in chi_so]
    if meta['bin_mode'] == 'log':
        # Mốc đặt ở cạnh bin trên thang log rồi quy về đơn vị gốc: mã lớp vẫn so
        # với bức xạ gốc, không ai phải lấy log khi phân lớp ảnh.
        canh = meta['canh']
        lo, rong = float(canh[0]), float(meta['bin_width'])
        return [float(np.exp(lo + round(((tam[i - 1] + tam[i]) / 2 - lo) / rong) * rong))
                for i in chi_so]
    canh = meta['canh']
    lo, rong = float(canh[0]), float(meta['bin_width'])
    moc = []
    for i in chi_so:
        giua = (tam[i - 1] + tam[i]) / 2
        moc.append(float(lo + round((giua - lo) / rong) * rong))
    return moc


def breaks_from_histogram(tam, dem, source, meta):
    """Ba mốc trong của Jenks k=4, ghép với cận dưới lớp 1 thành bộ bốn mốc."""
    info = spec(source)
    sse, chi_so_cat = fisher_jenks_moi_k(tam, dem, SO_LOP_SANG)
    trong = _moc_tu_bin(tam, chi_so_cat(SO_LOP_SANG), meta)
    breaks = [float(info['floor'])] + trong
    if not all(a < b for a, b in zip(breaks, breaks[1:])):
        raise ValueError(f'Mốc Jenks không tăng nghiêm ngặt: {breaks}. Phân bố quá hẹp '
                         'hoặc bin quá thô; không tự nới mốc để đủ bốn lớp.')
    validate_breaks(breaks, source)
    goc = sse[1]
    chi_tiet = dict(breaks=breaks, sse=sse[SO_LOP_SANG], jenks_scale=meta.get('scale', 'linear'),
                    gvf=(1.0 - sse[SO_LOP_SANG] / goc) if goc > 0 else 0.0,
                    pixels=int(dem.sum()), bins_used=int(len(tam)),
                    **{k: v for k, v in meta.items() if k != 'canh'})
    return breaks, chi_tiet


def breaks_from_values(values, source, bins=None, scale='linear', cap=None):
    """Bộ bốn mốc từ giá trị pixel của ảnh trung bình toàn giai đoạn."""
    tam, dem, meta = histogram(values, source, bins, scale, cap)
    return breaks_from_histogram(tam, dem, source, meta)


def validate_breaks(breaks, source='VIIRS'):
    """Bốn mốc hữu hạn tăng nghiêm ngặt, mốc đầu đúng bằng cận dưới lớp 1 của nguồn.

    Đây cũng là chốt chặn dùng chéo hai nguồn: bộ VIIRS bắt đầu 0,5 nên bị từ chối
    khi áp cho DN của DMSP, và bộ DMSP bắt đầu 1 nên bị từ chối khi áp cho VIIRS.
    """
    info = spec(source)
    breaks = list(breaks)
    if len(breaks) != 4 or not all(np.isfinite(b) for b in breaks):
        raise ValueError('Cần đúng bốn ngưỡng hữu hạn.')
    if not all(a < b for a, b in zip(breaks, breaks[1:])):
        raise ValueError('Bốn ngưỡng phải tăng nghiêm ngặt.')
    if float(breaks[0]) != float(info['floor']):
        raise ValueError(f"Bộ mốc không thuộc nguồn {source}: mốc đầu phải là "
                         f"{info['floor']} ({info['unit']}), nhận {breaks[0]}. "
                         'Không áp bộ mốc của nguồn kia.')
    return breaks


def classify(values, breaks, source='VIIRS'):
    """Mã lớp 0..4 theo quy ước đóng-trái mở-phải: bằng mốc thì thuộc lớp cao hơn.

    NaN không thành lớp: trả về -1 để người gọi gắn NoData, không gộp vào lớp 0.
    """
    breaks = validate_breaks(breaks, source)
    values = np.asarray(values, dtype='float64')
    nhan = np.searchsorted(np.asarray(breaks, dtype='float64'), values, side='right')
    return np.where(np.isfinite(values), nhan, -1).astype('int64')

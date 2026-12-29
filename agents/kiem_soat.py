"""AGENT KIỂM SOÁT – bạn Kiểm soát phụ trách. Thuần Python, không gọi AI.

Giao kèo:
    soat(don: list[dict]) -> list[dict]
        Nhận danh sách dòng từ mua_hang.lap_don, trả lại ĐÚNG các dòng đó
        + "muc": "on" | "canh_bao" | "chan"
        + "ly_do_soat": câu tiếng Việt dễ hiểu ("" nếu ổn)

4 luật (dính nhiều luật → lấy mức nặng nhất, ghi đủ lý do):
    1. Số lượng > 3 lần trung bình 4 tuần trước của nguyên liệu đó      → canh_bao
       Gấp 10 lần trở lên (hay gặp khi gõ dư số 0)                       → chan
       Hàng khô mà một lần đặt đủ dùng hơn 12 ngày (dòng từ 1 triệu)  → chan
    2. Tổng chi tuần > ngân sách co giãn theo doanh thu                  → canh_bao
       Tổng chi tuần > 130% ngân sách                                    → chan  (áp cho cả đơn)
    3. Số lượng > lượng dùng kịp trước hạn:
         - vẫn hơn mức đặt tối thiểu của NCC                             → chan
         - đã ở mức tối thiểu (không thể đặt ít hơn)                     → canh_bao (+ gợi ý NCC bán lẻ hơn)
    4. Đơn giá > giá trong BangGia của đúng NCC đó quá 5%                → canh_bao

Ngân sách tuần (luật 2) = doanh thu tuần dự kiến × TY_LE_NGAN_SACH (mặc định 30%).
Dữ liệu đọc qua luu_tru.doc_bang; "hôm nay" lấy qua cau_hinh.hom_nay().
Thiếu dữ liệu cho luật nào thì luật đó bỏ qua / dùng phương án dự phòng, không làm sập vòng 21h.
"""
import json
import math
from datetime import timedelta

import pandas as pd

import cau_hinh
import luu_tru

HE_SO_GAP_BA = 3            # luật 1
HE_SO_GO_NHAM = 10          # luật 1: gấp 10 lần thường là gõ dư số 0 → chặn, dù ngân sách còn nhiều
TRU_TOI_DA_NGAY = 12        # luật 1: hàng khô nhập khoảng 1 tuần/lần, lần lớn nhất trong 178 đêm chạy thử là 9 ngày dùng
TRU_XET_TU_VND = 1_000_000  # dòng dưới 1 triệu (muối, hạt...) mua dư chút không đáng chặn
HAN_HANG_KHO = 30           # hạn dùng trên 30 ngày thì coi là hàng khô
SO_NGAY_LICH_SU = 28        # 4 tuần
SO_NGAY_TOI_THIEU = 7       # ít hơn 7 ngày dữ liệu thì trung bình bị nhiễu → dùng TonKhoBanDau
NGUONG_TANG_GIA = 0.05      # luật 4: 5%
TY_LE_NGAN_SACH_MAC_DINH = 0.30   # luật 2: ngân sách = 30% doanh thu tuần dự kiến
PHAN_TRAM_CHAN = 130              # luật 2: vượt 130% ngân sách thì chặn
TRANG_THAI_DA_DUYET = ("da_duyet", "da_gui")

# Tên cột có thể khác nhau chút ở file Excel → thử lần lượt
_COT_DUNG_MOI_NGAY = ["can_dung_trong_ngay", "dung_trong_ngay", "da_dung", "tieu_thu", "su_dung", "luong_dung"]
_COT_GIA = ["don_gia_vnd", "don_gia", "gia", "gia_mua"]

_NANG = {"on": 0, "canh_bao": 1, "chan": 2}


# ------------------------------------------------------------------ tiện ích nhỏ
def _doc(ten: str) -> pd.DataFrame:
    """Đọc bảng; lỗi/thiếu bảng → bảng rỗng (luật liên quan sẽ bỏ qua)."""
    try:
        return luu_tru.doc_bang(ten)
    except Exception:
        return pd.DataFrame()


def _tim_cot(df: pd.DataFrame, ung_vien: list):
    for cot in ung_vien:
        if cot in df.columns:
            return cot
    return None


def _so(chuoi) -> pd.Series:
    return pd.to_numeric(chuoi, errors="coerce")


def _ngay(chuoi) -> pd.Series:
    return pd.to_datetime(chuoi, errors="coerce")


def _tien(x) -> str:
    return f"{int(round(x)):,}".replace(",", ".") + "đ"


def _sl(x) -> str:
    return f"{round(float(x), 2):g}"


def _ty_le_ngan_sach() -> float:
    """Tỉ lệ ngân sách/doanh thu. Leader thêm TY_LE_NGAN_SACH vào cau_hinh sau; chưa có thì 30%."""
    try:
        ty = float(getattr(cau_hinh, "TY_LE_NGAN_SACH", TY_LE_NGAN_SACH_MAC_DINH))
    except (TypeError, ValueError):
        return TY_LE_NGAN_SACH_MAC_DINH
    return ty if ty > 0 else TY_LE_NGAN_SACH_MAC_DINH


# ------------------------------------------------------------------ số liệu nền (luật 1, 3, 4)
def _trung_binh_4_tuan(ma_nl, hom_nay, don_cu, ton_kho):
    """Số lượng đặt trung bình mỗi lần trong 4 tuần trước. None nếu chưa có dữ liệu."""
    dau = pd.Timestamp(hom_nay - timedelta(days=SO_NGAY_LICH_SU))
    cuoi = pd.Timestamp(hom_nay)

    # Ưu tiên: bảng DonDeXuat các ngày trước (bỏ đơn đã bỏ)
    if {"ma_nl", "ngay_lap", "so_luong"} <= set(don_cu.columns):
        d = don_cu[(don_cu["ma_nl"] == ma_nl)
                   & (_ngay(don_cu["ngay_lap"]) >= dau)
                   & (_ngay(don_cu["ngay_lap"]) < cuoi)]
        if "trang_thai" in d.columns:
            d = d[d["trang_thai"] != "da_bo"]
        sl = _so(d["so_luong"]).dropna()
        if len(sl):
            return float(sl.mean())

    # Chưa có → TonKhoTheoNgay: những ngày chính sách "Agent" có đặt hàng
    if {"ma_nl", "ngay", "dat_hang_toi_nay", "chinh_sach"} <= set(ton_kho.columns):
        t = ton_kho[(ton_kho["ma_nl"] == ma_nl)
                    & (ton_kho["chinh_sach"] == "Agent")
                    & (_ngay(ton_kho["ngay"]) >= dau)
                    & (_ngay(ton_kho["ngay"]) < cuoi)]
        sl = _so(t["dat_hang_toi_nay"]).dropna()
        sl = sl[sl > 0]
        if len(sl):
            return float(sl.mean())
    return None


def _dung_trung_binh_ngay(ma_nl, hom_nay, ton_kho, ton_ban_dau):
    """Lượng dùng trung bình mỗi ngày (đơn vị mua). None nếu không có số liệu.

    Ưu tiên 4 tuần trước trong TonKhoTheoNgay. Chưa đủ 7 ngày dữ liệu (đêm đầu chạy)
    → dùng số trung bình sẵn trong TonKhoBanDau.
    """
    cot = _tim_cot(ton_kho, _COT_DUNG_MOI_NGAY)
    if cot is not None and {"ma_nl", "ngay"} <= set(ton_kho.columns):
        dau = pd.Timestamp(hom_nay - timedelta(days=SO_NGAY_LICH_SU))
        cuoi = pd.Timestamp(hom_nay)
        t = ton_kho[(ton_kho["ma_nl"] == ma_nl)
                    & (_ngay(ton_kho["ngay"]) >= dau)
                    & (_ngay(ton_kho["ngay"]) < cuoi)]
        # 2 chính sách (Agent / Kinh nghiệm) cùng nhu cầu → mỗi ngày chỉ tính 1 lần
        dung = _so(t.drop_duplicates(subset="ngay")[cot]).dropna()
        if len(dung) >= SO_NGAY_TOI_THIEU:
            return float(dung.mean())
    if {"ma_nl", "dung_tb_ngay_theo_don_vi_mua"} <= set(ton_ban_dau.columns):
        dung = _so(ton_ban_dau.loc[ton_ban_dau["ma_nl"] == ma_nl, "dung_tb_ngay_theo_don_vi_mua"]).dropna()
        if len(dung):
            return float(dung.iloc[0])
    return None


def _da_duyet_trong_tuan(hom_nay, don_cu) -> float:
    """Tổng tiền các đơn đã duyệt/đã gửi từ thứ Hai tuần này tới hôm nay."""
    if not {"ngay_lap", "thanh_tien", "trang_thai"} <= set(don_cu.columns):
        return 0.0
    don_cu = _bo_giao_bu(don_cu)
    thu_hai = pd.Timestamp(hom_nay - timedelta(days=hom_nay.weekday()))
    d = don_cu[don_cu["trang_thai"].isin(TRANG_THAI_DA_DUYET)
               & (_ngay(don_cu["ngay_lap"]) >= thu_hai)
               & (_ngay(don_cu["ngay_lap"]) <= pd.Timestamp(hom_nay))]
    return float(_so(d["thanh_tien"]).fillna(0).sum())


def _gia_bang_gia(ma_nl, ma_ncc, bang_gia):
    """Giá thỏa thuận của đúng NCC đó. None nếu BangGia không có."""
    cot_gia = _tim_cot(bang_gia, _COT_GIA)
    if cot_gia is None or "ma_nl" not in bang_gia.columns:
        return None
    b = bang_gia[bang_gia["ma_nl"] == ma_nl]
    if "ma_ncc" in b.columns:
        b = b[b["ma_ncc"] == ma_ncc]
    gia = _so(b[cot_gia]).dropna()
    return float(gia.iloc[-1]) if len(gia) else None


# ------------------------------------------------------------------ luật 2: ngân sách co giãn theo doanh thu
def _doanh_thu_theo_ngay(ban_hang, danh_muc) -> dict:
    """{ngày (Timestamp): doanh thu} = BanHang.so_luong × DanhMucMon.gia_ban_vnd, nối theo ma_mon."""
    if not {"ngay", "ma_mon", "so_luong"} <= set(ban_hang.columns):
        return {}
    if not {"ma_mon", "gia_ban_vnd"} <= set(danh_muc.columns):
        return {}
    b = ban_hang[["ngay", "ma_mon", "so_luong"]].copy()
    b["ngay"] = _ngay(b["ngay"]).dt.normalize()
    gia = danh_muc.drop_duplicates("ma_mon").set_index("ma_mon")["gia_ban_vnd"]
    b["tien"] = _so(b["so_luong"]) * _so(b["ma_mon"].map(gia))
    b = b.dropna(subset=["ngay", "tien"])
    return b.groupby("ngay")["tien"].sum().to_dict()


def _doanh_thu_tuan(thu_hai, theo_ngay):
    """Doanh thu tuần (thứ Hai → Chủ nhật). None nếu thiếu dù chỉ 1 ngày (tuần không trọn vẹn)."""
    tong = 0.0
    for i in range(7):
        khoa = pd.Timestamp(thu_hai + timedelta(days=i))
        if khoa not in theo_ngay:
            return None
        tong += float(theo_ngay[khoa])
    return tong


def _tb_4_tuan_truoc(thu_hai, theo_ngay):
    """Trung bình doanh thu/tuần của 4 tuần trọn vẹn ngay trước tuần bắt đầu ở `thu_hai`. None nếu thiếu."""
    tuan = [_doanh_thu_tuan(thu_hai - timedelta(days=7 * k), theo_ngay) for k in range(1, 5)]
    if any(t is None for t in tuan):
        return None
    return sum(tuan) / 4


def _ngan_sach_tuan(hom_nay, ban_hang, danh_muc):
    """Trả (ngân sách tuần làm tròn đồng, cụm giải thích nguồn con số)."""
    theo_ngay = _doanh_thu_theo_ngay(ban_hang, danh_muc)
    thu_hai = hom_nay - timedelta(days=hom_nay.weekday())
    tb4_nay = _tb_4_tuan_truoc(thu_hai, theo_ngay)
    if not tb4_nay or tb4_nay <= 0:                      # thiếu cả hai → số cố định
        return int(cau_hinh.NGAN_SACH_TUAN_VND), "ngân sách cố định trong cấu hình"

    ty = _ty_le_ngan_sach()
    thu_hai_cu = thu_hai - timedelta(days=364)           # đúng 52 tuần trước, cùng thứ
    cung_ky = _doanh_thu_tuan(thu_hai_cu, theo_ngay)
    tb4_nam_truoc = _tb_4_tuan_truoc(thu_hai_cu, theo_ngay)
    if cung_ky is not None and tb4_nam_truoc and tb4_nam_truoc > 0:
        du_kien = cung_ky * tb4_nay / tb4_nam_truoc
        nguon = "doanh thu dự kiến theo cùng kỳ năm trước"
    else:
        du_kien = tb4_nay
        nguon = "doanh thu trung bình 4 tuần gần nhất"
    return int(round(du_kien * ty)), f"{ty * 100:g}% {nguon}"


def ngan_sach_tuan(hom_nay):
    """Cho Bot / Dashboard dùng: (ngân sách tuần, cụm giải thích nguồn con số)."""
    return _ngan_sach_tuan(hom_nay, _doc("BanHang"), _doc("DanhMucMon"))


def da_chi_tuan(hom_nay) -> float:
    """Cho Bot / Dashboard dùng: tổng tiền đơn đã duyệt/đã gửi từ thứ Hai tới hôm nay."""
    return _da_duyet_trong_tuan(hom_nay, _doc("DonDeXuat"))


def _bo_giao_bu(don):
    """Chuyến giao bù không phải mua mới: tiền và lượng đã tính trong đơn gốc."""
    return don[~don["ma_don"].astype(str).str.endswith("-bu")] if "ma_don" in don.columns else don


# ------------------------------------------------------------------ luật 3: hạn dùng + đơn tối thiểu của NCC
def _min_dat(ma_nl, ma_ncc, bang_gia):
    """Số lượng đặt tối thiểu của đúng NCC cho nguyên liệu. None nếu BangGia không có."""
    if not {"ma_nl", "ma_ncc", "so_luong_dat_toi_thieu"} <= set(bang_gia.columns):
        return None
    b = bang_gia[(bang_gia["ma_nl"] == ma_nl) & (bang_gia["ma_ncc"] == ma_ncc)]
    gia_tri = _so(b["so_luong_dat_toi_thieu"]).dropna()
    return float(gia_tri.iloc[0]) if len(gia_tri) else None


def _ncc_ban_le_hon(ma_nl, ma_ncc, so_luong, dung_kip, bang_gia):
    """NCC khác bán cùng nguyên liệu mà đặt tối thiểu < so_luong; chọn NCC có tổng tiền thấp nhất.

    Số nên mua n = max(đơn tối thiểu của NCC đó, làm tròn lên lượng dùng kịp).
    Trả (ma_ncc_khac, n, gia, tong_tien) hoặc None.
    """
    cot_gia = _tim_cot(bang_gia, _COT_GIA)
    if cot_gia is None or not {"ma_nl", "ma_ncc", "so_luong_dat_toi_thieu"} <= set(bang_gia.columns):
        return None
    tot_nhat = None
    khac = bang_gia[(bang_gia["ma_nl"] == ma_nl) & (bang_gia["ma_ncc"] != ma_ncc)]
    for r in khac.to_dict("records"):
        gia = pd.to_numeric(r.get(cot_gia), errors="coerce")
        min_khac = pd.to_numeric(r.get("so_luong_dat_toi_thieu"), errors="coerce")
        if pd.isna(gia) or pd.isna(min_khac) or min_khac >= so_luong:
            continue
        n = max(float(min_khac), float(math.ceil(round(dung_kip, 6))))
        if n >= so_luong:                 # mua như vậy cũng không bớt được phần dư → không đáng gợi ý
            continue
        tong = n * float(gia)
        if tot_nhat is None or tong < tot_nhat[3]:
            tot_nhat = (r["ma_ncc"], n, float(gia), tong)
    return tot_nhat


# ------------------------------------------------------------------ hàm chính
def soat(don: list) -> list:
    if not don:
        return []

    hom_nay = cau_hinh.hom_nay()
    don_cu = _bo_giao_bu(_doc("DonDeXuat"))
    ton_kho = _doc("TonKhoTheoNgay")
    nguyen_lieu = _doc("NguyenLieu")
    bang_gia = _doc("BangGia")
    ton_ban_dau = _doc("TonKhoBanDau")
    ban_hang = _doc("BanHang")
    danh_muc = _doc("DanhMucMon")

    # Luật 2 tính 1 lần cho cả đơn
    da_duyet = _da_duyet_trong_tuan(hom_nay, don_cu)
    tong_moi = sum(float(d.get("thanh_tien") or 0) for d in don)
    tong = int(round(da_duyet + tong_moi))
    ngan_sach, nguon_ngan_sach = _ngan_sach_tuan(hom_nay, ban_hang, danh_muc)
    muc_ngan_sach = "on"
    if ngan_sach > 0 and tong * 100 > ngan_sach * PHAN_TRAM_CHAN:   # số nguyên → so sánh chính xác
        muc_ngan_sach = "chan"
    elif tong > ngan_sach:
        muc_ngan_sach = "canh_bao"
    if muc_ngan_sach != "on":
        ti_le = f"{tong * 100 / ngan_sach:.0f}%" if ngan_sach > 0 else "vượt mức"
        cau_ngan_sach = (f"Tổng chi tuần {_tien(tong)} = {ti_le} ngân sách {_tien(ngan_sach)} "
                         f"({nguon_ngan_sach}; gồm đã duyệt {_tien(da_duyet)} + đơn mới {_tien(tong_moi)}).")
    else:
        cau_ngan_sach = ""

    ket_qua = []
    for dong in don:
        ma_nl, ma_ncc = dong.get("ma_nl"), dong.get("ma_ncc")
        so_luong = float(dong.get("so_luong") or 0)
        don_gia = float(dong.get("don_gia") or 0)
        dv = dong.get("don_vi", "")
        ten = dong.get("ten_nl") or ma_nl
        loi = []   # danh sách (mức, câu)

        # Luật 1: gấp 3 lần bình thường → cảnh báo
        tb = _trung_binh_4_tuan(ma_nl, hom_nay, don_cu, ton_kho)
        if tb and so_luong > HE_SO_GAP_BA * tb:
            loi.append(("chan" if so_luong >= HE_SO_GO_NHAM * tb else "canh_bao",
                        f"{ten}: đặt {_sl(so_luong)} {dv}, gấp {so_luong / tb:.1f} lần mức "
                        f"trung bình 4 tuần trước ({_sl(tb)} {dv}/lần)."))

        # Luật 2: ngân sách tuần co giãn theo doanh thu → cảnh báo / chặn (cả đơn)
        if muc_ngan_sach != "on":
            loi.append((muc_ngan_sach, cau_ngan_sach))

        # Luật 3: dùng không kịp trước khi hết hạn
        if {"ma_nl", "han_dung_ngay"} <= set(nguyen_lieu.columns):
            han = _so(nguyen_lieu.loc[nguyen_lieu["ma_nl"] == ma_nl, "han_dung_ngay"]).dropna()
            dung_ngay = _dung_trung_binh_ngay(ma_nl, hom_nay, ton_kho, ton_ban_dau)
            min_ncc = _min_dat(ma_nl, ma_ncc, bang_gia)
            if len(han) and float(han.iloc[0]) > HAN_HANG_KHO and dung_ngay and so_luong * don_gia >= TRU_XET_TU_VND and so_luong > max(TRU_TOI_DA_NGAY * dung_ngay, min_ncc or 0):
                loi.append(("chan", f"{ten}: đặt {_sl(so_luong)} {dv}, đủ dùng tới {so_luong / dung_ngay:.0f} ngày, "
                                    f"trong khi quán chỉ nhập khoảng 1 tuần một lần."))
            if len(han) and dung_ngay is not None and min_ncc is not None:
                so_ngay_han = float(han.iloc[0])
                dung_kip = so_ngay_han * dung_ngay
                du = so_luong - dung_kip
                if du > 0:
                    if so_luong > min_ncc:
                        # Đặt nhiều hơn mức tối thiểu mà vẫn dư → đặt bớt được → chặn
                        loi.append(("chan",
                                    f"{ten}: đặt {_sl(so_luong)} {dv} nhưng chỉ dùng được khoảng "
                                    f"{_sl(dung_kip)} {dv} trước khi hết hạn "
                                    f"({_sl(so_ngay_han)} ngày × {_sl(dung_ngay)} {dv}/ngày), phần dư sẽ hỏng."))
                    else:
                        # Đã ở mức tối thiểu của NCC → không thể đặt ít hơn → chỉ cảnh báo
                        tien_hu = du * don_gia
                        goi_y = _ncc_ban_le_hon(ma_nl, ma_ncc, so_luong, dung_kip, bang_gia)
                        if goi_y is None:
                            loi.append(("canh_bao",
                                        f"{ten}: đặt mức tối thiểu của {ma_ncc} ({_sl(so_luong)} {dv}), "
                                        f"chỉ dùng kịp ~{_sl(dung_kip)} {dv} trước hạn → dự kiến hư "
                                        f"~{_sl(du)} {dv} (≈{_tien(tien_hu)})."))
                        else:
                            ncc_khac, n, gia_khac, tong_khac = goi_y
                            loi.append(("canh_bao",
                                        f"{ten}: đặt {_sl(so_luong)} {dv} ở {ma_ncc} dự kiến hư "
                                        f"~{_sl(du)} {dv} (≈{_tien(tien_hu)}). Gợi ý: mua {_sl(n)} {dv} ở "
                                        f"{ncc_khac} giá {_tien(gia_khac)}, tổng {_tien(tong_khac)} "
                                        f"so với {_tien(so_luong * don_gia)} hiện tại."))

        # Luật 4: giá tăng quá 5% so với BangGia của đúng NCC → cảnh báo
        gia_bg = _gia_bang_gia(ma_nl, ma_ncc, bang_gia)
        if gia_bg and don_gia > gia_bg * (1 + NGUONG_TANG_GIA):
            tang = (don_gia / gia_bg - 1) * 100
            loi.append(("canh_bao",
                        f"{ten}: giá {_tien(don_gia)} cao hơn giá thỏa thuận {_tien(gia_bg)} "
                        f"của {ma_ncc} tới {tang:.1f}% (cho phép tối đa 5%)."))

        muc = max((m for m, _ in loi), key=lambda m: _NANG[m], default="on")
        loi.sort(key=lambda x: -_NANG[x[0]])          # lý do nặng nhất đứng đầu
        ket_qua.append({**dong, "muc": muc, "ly_do_soat": " ".join(c for _, c in loi)})
    return ket_qua


if __name__ == "__main__":
    # Demo: python -m agents.kiem_soat  → soát đơn bất thường trong du_lieu/don_bat_thuong.json
    duong_dan = cau_hinh.THU_MUC_GOC / "du_lieu" / "don_bat_thuong.json"
    don_mau = json.loads(duong_dan.read_text(encoding="utf-8"))
    for d in soat(don_mau):
        print(f"[{d['muc'].upper():8}] {d['ma_nl']} x {d['so_luong']}: {d['ly_do_soat'] or 'ổn'}")
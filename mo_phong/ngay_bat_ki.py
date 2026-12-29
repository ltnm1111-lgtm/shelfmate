"""DEMO MỘT NGÀY BẤT KÌ: dựng sổ tới tối hôm trước, vẽ phiếu giao khớp với đơn sáng đó, xuất file số bán của ngày đó.

THẬT:     số bán từng món từng ngày (tiệm bánh ở Pháp, xem tham_khao/build_ban_hang.py).
GIẢ LẬP:  các đêm trước đó coi như chủ quán duyệt đơn, nhà cung cấp giao đủ, tiền trả đều mỗi tuần; phiếu giao do máy vẽ; giá, giờ bán.
"""
import io
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

import cau_hinh
import luu_tru
from mo_phong import dong_ho, ton_kho

MOT = timedelta(days=1)
NGAY_DAU = ton_kho.MOC + MOT
KIEU = {"dung": "Giao đúng hết", "thieu": "Thiếu một món", "du": "Dư một món"}
MAU = {"NCC01": "phu_hung", "NCC02": "minh_anh", "NCC03": "dai_phat", "NCC04": "co_ba"}
BAN = ("go", "inox", "da")
THU = ("Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật")


def quy_ngay(d: date) -> tuple:
    """(ngày demo được, lời giải thích). Ngày trong dữ liệu thì giữ nguyên, ngoài dữ liệu thì mượn một ngày có số bán thật và nói rõ."""
    if ton_kho.MOC <= d <= dong_ho.NGAY_CUOI:              # 3/7 là tối đầu tiên của sổ: chọn được, mở thẳng tối đó
        return d, ""
    vi = f"Số bán thật chỉ có tới {dong_ho.NGAY_CUOI:%d/%m/%Y}" if d > dong_ho.NGAY_CUOI else f"Sổ kho của quán bắt đầu từ tối {ton_kho.MOC:%d/%m/%Y}"
    nghi = ngay_nghi()
    cac = [NGAY_DAU + i * MOT for i in range((dong_ho.NGAY_CUOI - NGAY_DAU).days + 1)]
    cac = [x for x in cac if x not in nghi]
    trung = [x for x in [ton_kho.MOC, *cac] if (x.day, x.month) == (d.day, d.month)]
    if trung:
        return trung[0], f"{vi}, nên mượn đúng ngày này của năm 2022."
    m = min((x for x in cac if x.weekday() == d.weekday()), key=lambda x: (abs(x.day - d.day), -x.toordinal()))
    return m, f"{vi}, nên mượn {THU[m.weekday()]} {m:%d/%m/%Y}, cùng thứ trong tuần."


def _ban_goc() -> pd.DataFrame:
    b = pd.read_excel(cau_hinh.FILE_EXCEL_GOC, sheet_name="BanHang")
    return b.assign(ngay=pd.to_datetime(b["ngay"]).dt.date)


def ngay_nghi() -> set:
    """Các ngày tiệm đóng cửa trong khoảng demo được: bán 0 cái."""
    s = _ban_goc().groupby("ngay")["so_luong"].sum()
    return {n for n, q in s.items() if q == 0 and NGAY_DAU <= n <= dong_ho.NGAY_CUOI}


def toi_mo(d: date) -> date:
    """Chọn ngày d thì sổ mở ở tối nào: tối hôm trước, để duyệt đơn rồi sang ngày d nhận hàng. Riêng 3/7 không có hôm trước nên mở đúng tối 3/7."""
    return max(d - MOT, ton_kho.MOC)


def dung_toi(d: date, bao=None) -> str:
    """Cất sổ đang dùng, dựng sổ mới tới toi_mo(d), đơn đang chờ chủ quán duyệt. Trả câu báo lỗi, hoặc "" nếu ổn."""
    if not ton_kho.MOC <= d <= dong_ho.NGAY_CUOI:
        return f"Chọn ngày từ {ton_kho.MOC:%d/%m} tới {dong_ho.NGAY_CUOI:%d/%m/%Y} giúp em nha."
    loi = dong_ho.chay_lai()
    if loi:
        return loi
    import thong_bao
    thong_bao.HOP_THU.clear()                              # lời chỉ đường của "chạy lại từ 3/7" không còn đúng
    if toi_mo(d) == ton_kho.MOC:
        dong_ho.vong_21h.chay_vong(ton_kho.MOC)
        return ""
    loi = dong_ho.tua_toi(d - MOT, bao)
    if not loi:
        _tra_deu(d - 2 * MOT)
    return loi


def _tra_deu(den: date) -> None:
    """Giả lập chủ quán trả tiền đều: Chủ nhật trả hết nợ nhà cung cấp, cuối tháng trả thuê, lương, điện. Không thì mở ngày 18/8 thấy nợ dồn cả trăm triệu."""
    import dong_tien
    import so_sach
    with luu_tru.gom_ghi():
        s = NGAY_DAU
        while s <= den:
            if s.weekday() == 6:
                for ma, no in so_sach.cong_no(s)["no"].items():
                    if no >= 1:
                        so_sach.ghi_tra_tien(s, ma, int(no), "Giả lập: trả cuối tuần")
            if (s + MOT).month != s.month:
                for k in dong_tien.CO_DINH:
                    phai = dong_tien.con_phai_tra_thang(k, s)
                    if phai > 0:
                        dong_tien.ghi_khoan(s, k, phai, ghi_chu="Giả lập: trả cuối tháng")
            s += MOT


def file_ban(d: date):
    """File máy tính tiền của ngày d: tổng từng món là số thật, giờ và hóa đơn là giả định. None nếu hôm đó tiệm nghỉ."""
    from tham_khao import build_ban_hang as bh
    b = _ban_goc()
    so = b[b["ngay"] == d].set_index("ma_mon")["so_luong"].astype(int).to_dict()
    if not sum(so.values()):
        return None
    ra = io.BytesIO()
    bh.ghi(ra, bh.mot_ngay(d, so, pd.read_excel(cau_hinh.FILE_EXCEL_GOC, sheet_name="DanhMucMon").set_index("ma_mon")), bh.NGUON)
    return ra.getvalue()


# ------------------------------------------------------------------ phiếu giao
def ve_duoc() -> bool:
    """Vẽ phiếu cần Chrome hoặc Edge và numpy, nên chỉ chạy trên máy tính, web công khai thì không."""
    try:
        from tham_khao import build_hoa_don as hd
    except ImportError:
        return False
    return any(p.exists() for p in hd.CHROME)


def _bot(ma, x):                                           # bột tính theo bao 25 kg
    return 25 if ma == "NL01" else 1


def noi_dung(d: date, kieu: str = "dung") -> list:
    """Phiếu của từng nơi giao sáng ngày d, lấy từ chính đơn đã gửi: [{ma_ncc, bu, dong: [(tên, số lượng, đơn vị, giá)]}].

    Ngày không có chuyến nào thì trả một phiếu một món giao ngoài đơn, để vẫn thử được khâu nhận hàng.
    """
    import so_sach
    don = luu_tru.doc_bang("DonDeXuat")
    gia_don = {(r["ma_don"], r["ma_nl"]): float(r["don_gia"]) for r in don.to_dict("records")} if len(don) else {}
    bg = luu_tru.doc_bang("BangGia")
    gia_bang = {(r["ma_ncc"], r["ma_nl"]): float(r["don_gia_vnd"]) for r in bg.to_dict("records")}
    ten_goc = luu_tru.doc_bang("NguyenLieu").set_index("ma_nl")
    ra = []
    for c in so_sach.gom_chuyen(dong_ho.chuyen_hang(d)):
        dong = []
        for x in c["dong"]:
            if x["tong"] <= 0:
                continue
            gia = next((gia_don[h["ma_don"], x["ma_nl"]] for h in c["cac"] if (h["ma_don"], x["ma_nl"]) in gia_don), gia_bang.get((c["ma_ncc"], x["ma_nl"]), 0))
            dong.append([x["ma_nl"], x["ten_nl"], round(x["tong"], 2), x["don_vi"], gia])
        if dong:
            ra.append({"ma_ncc": c["ma_ncc"], "bu": any(h["giao_bu"] for h in c["cac"]), "dong": dong})
    if not ra:
        # chọn món mà 2 ngày qua nơi đó không giao, kẻo Thủ kho tưởng là phiếu tới trễ của chuyến trước
        gan = {(h["ma_ncc"], x["ma_nl"]) for i in range(3) for h in dong_ho.chuyen_hang(d - i * MOT) for x in h["dong"]}
        ncc, ma, q = next((c for c in (("NCC04", "NL11", 0.5), ("NCC04", "NL10", 0.5), ("NCC01", "NL09", 1), ("NCC02", "NL08", 1), ("NCC03", "NL09", 1)) if c[:2] not in gan), ("NCC03", "NL09", 1))
        r = ten_goc.loc[ma]
        return [{"ma_ncc": ncc, "bu": False, "dong": [(r["ten_nl"], q, r["don_vi_mua"], gia_bang[ncc, ma])]}]
    if kieu != "dung":
        moi = [x for p in ra for x in p["dong"]]
        # thiếu thì chọn món nhiều tiền nhất còn chia được, để thấy app xử lý chuyện đáng tiền; dư thì chọn món rẻ, giống giao nhầm
        chia = [x for x in moi if x[2] >= 2 * _bot(x[0], x)] or moi
        x = max(chia, key=lambda x: x[2] * x[4]) if kieu == "thieu" else min(moi, key=lambda x: x[2] * x[4])
        buoc = _bot(x[0], x)
        if kieu == "du":
            x[2] += 0.5 if x[0] in ("NL10", "NL11") else 10 if x[3] == "quả" else buoc      # trứng dư 1 quả thì chẳng ai đi trả
        elif x[2] >= 2 * buoc:
            x[2] = max(1, int(x[2] * 0.6 / buoc)) * buoc
        elif len(moi) > 1:
            for p in ra:                                   # chỉ đặt 1 mà thiếu thì là không giao món đó
                p["dong"] = [y for y in p["dong"] if y is not x]
            ra = [p for p in ra if p["dong"]]
        else:
            x[2] = round(x[2] / 2, 2)
    for p in ra:
        p["dong"] = [(("Bột mì số 11 (bao 25kg)" if x[0] == "NL01" else x[1]), *x[2:]) for x in p["dong"]]
    return ra


def ve_bo_phieu(d: date, kieu: str = "dung") -> bytes:
    """Một file PDF, mỗi trang là ảnh chụp phiếu của một nhà cung cấp."""
    from tham_khao import build_hoa_don as hd
    cac = noi_dung(d, kieu)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        def lam(i):
            p = cac[i]
            hat = d.toordinal() % 9973 + 17 * i + len(kieu)
            so = {"NCC01": f"PH-{d:%m%d}/{hat % 90 + 10:03d}", "NCC02": f"{2400 + (d - NGAY_DAU).days * 14 + hat % 9:07d}", "NCC03": f"BL{d:%y%m%d}-{hat % 90 + 10:04d}"}.get(p["ma_ncc"], "")
            anh = hd.ve(MAU[p["ma_ncc"]], d, so, p["dong"], hat, Path(t), f"p{i}", dat=None, bu=p["bu"])
            return hd.chup(anh, BAN[(hat + i) % 3], hat)
        with ThreadPoolExecutor(1 if hd.MAY_CHU else 3) as tho:      # máy chủ miễn phí ít RAM: vẽ lần lượt
            trang = list(tho.map(lam, range(len(cac))))
    ra = io.BytesIO()
    trang[0].save(ra, "PDF", save_all=True, append_images=trang[1:], resolution=150, quality=88)
    return ra.getvalue()

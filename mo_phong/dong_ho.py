"""ĐỒNG HỒ CỦA QUÁN: cho thời gian trôi qua từng ngày trên dữ liệu bán thật (3/7 → 30/9/2022).

Mỗi lần sang ngày: mở số bán thật của ngày đó → trừ kho → 5 agent lập đơn cho tối đó, không có gì dựng sẵn.
Chỉ chạy khi --demo (đang dùng bản sao Excel).
"""
from datetime import date, timedelta

import pandas as pd

import cau_hinh
import luu_tru
import vong_21h
from mo_phong import ton_kho

NGAY_CUOI = date(2022, 9, 30)        # hết dữ liệu bán
MOT = timedelta(days=1)


def _so(x):
    return f"{x:,.1f}".replace(",", "_").replace(".", ",").replace("_", ".").removesuffix(",0")


def _chot_ngay(d: date) -> pd.DataFrame:
    """Đóng sổ ngày d: nhận hàng đã đặt, trừ nguyên liệu theo số bán thật, ghi tồn."""
    cau_hinh.NGAY_GIA_LAP = str(d)
    tk = ton_kho.tao_lai(d)
    luu_tru.ghi_bang("TonKho", tk[ton_kho.COT])
    tk = tk[tk["ngay"] > ton_kho.MOC]
    luu_tru.ghi_bang("TonKhoTheoNgay", tk.assign(chinh_sach="Agent", can_dung_trong_ngay=tk["nhu_cau"],
                                                 ton_cuoi_ngay=tk["ton_hien_tai"]))
    hom = tk[tk["ngay"] == d]
    thieu = hom[hom["thieu"] > ton_kho.EPS]
    luu_tru.ghi_nhat_ky("thu_kho", "Chốt kho cuối ngày",
                        f"Nhận {int((hom['nhap'] > 0).sum())} món, " + (f"hụt {len(thieu)} món" if len(thieu) else "không hụt món nào"))
    return hom


def _bo_don_cho(d: date) -> bool:
    """Đơn chưa duyệt mà đã qua ngày thì bỏ. ShelfMate không bao giờ tự gửi."""
    don = luu_tru.doc_bang("DonDeXuat")
    cho = don["trang_thai"].eq("cho_duyet") if len(don) else pd.Series(dtype=bool)
    if not cho.any():
        return False
    don.loc[cho, "trang_thai"] = "da_bo"
    luu_tru.ghi_bang("DonDeXuat", don)
    return True


def _tong_ket(d: date, hom: pd.DataFrame) -> str:
    ten = luu_tru.doc_bang("NguyenLieu").set_index("ma_nl")
    ban = luu_tru.doc_bang("BanHang")
    that = ban[pd.to_datetime(ban["ngay"]).dt.date == d]["so_luong"].sum()
    doan = vong_21h.du_bao.du_bao(d, so_ngay=1)["du_bao"].sum()

    def ke(cot):
        return "\n".join(f"• {ten.at[r.ma_nl, 'ten_nl']}: {_so(getattr(r, cot))} {ten.at[r.ma_nl, 'don_vi_mua']}"
                         for r in hom[hom[cot] >= 0.05].itertuples())
    ra = [f"<b>☀️ Hết ngày {d:%d/%m}: bán {_so(that)} cái</b> (em dự báo {_so(round(doan))})"]
    if ke("nhap"):
        ra.append("\n🚚 Đã nhận:\n" + ke("nhap"))
    ra.append("\n⚠️ Hụt:\n" + ke("thieu") if ke("thieu") else "\n✅ Không hụt món nào")
    if ke("huy"):
        ra.append("\n🗑️ Hết hạn, phải bỏ:\n" + ke("huy"))
    return "\n".join(ra)


def _kiem_tra(dich: date):
    if not cau_hinh.DANG_DEMO:
        return "Chỉ tua ngày được khi mở bằng --demo, để không đụng sổ thật của quán."
    if dich > NGAY_CUOI:
        return f"Dữ liệu bán chỉ có tới {NGAY_CUOI:%d/%m/%Y}."
    if dich <= cau_hinh.hom_nay():
        return f"Quán đang ở ngày {cau_hinh.hom_nay():%d/%m}. Muốn quay lại từ 03/07 thì tắt web rồi mở lại."
    return ""


def sang_ngay_moi() -> str:
    """Sang ngày kế tiếp rồi lập đơn tối đó. Trả câu báo lỗi, hoặc "" nếu ổn."""
    d = cau_hinh.hom_nay() + MOT
    loi = _kiem_tra(d)
    if loi:
        return loi
    bo = _bo_don_cho(d)
    tin = _tong_ket(d, _chot_ngay(d))
    if bo:
        tin += "\nĐơn tối qua chị chưa duyệt nên em không gửi cho ai."
    vong_21h.gui(tin)
    vong_21h.chay_vong(d)
    return ""


def tua_toi(dich: date, bao=None) -> str:
    """Tua nhiều ngày. Các đêm ở giữa coi như chủ quán duyệt đơn (trừ món bị chặn), nhà cung cấp giao đủ."""
    loi = _kiem_tra(dich)
    if loi:
        return loi
    dau = cau_hinh.hom_nay()
    hut, hop = 0, []
    d = dau
    don = luu_tru.doc_bang("DonDeXuat")
    # Đơn tối nay chủ quán đã tự gửi thì giữ nguyên, còn lại để agent lập và coi như duyệt.
    da_gui = len(don) and ((don["ngay_lap"].astype(str).str[:10] == str(d)) & don["trang_thai"].isin(["da_duyet", "da_gui"])).any()
    with luu_tru.gom_ghi():
        if not da_gui:
            vong_21h.chay_vong(d, tu_duyet=True)
        while d < dich:
            d += MOT
            hom = _chot_ngay(d)
            n = int((hom["thieu"] > ton_kho.EPS).sum())
            hut += n
            if n:
                hop.append(f"{d:%d/%m}")
            if d < dich:
                vong_21h.chay_vong(d, tu_duyet=True)
            if bao:
                bao((d - dau).days / (dich - dau).days, d)
    tin = f"<b>⏩ Đã tua từ {dau:%d/%m} tới {dich:%d/%m}</b>\nCác đêm ở giữa coi như chị duyệt đơn và nhà cung cấp giao đủ.\n"
    tin += f"Hụt hàng {hut} lượt, vào ngày {', '.join(hop)}." if hut else "Không hụt món nào."
    vong_21h.gui(tin)
    vong_21h.gui(_tong_ket(dich, hom))
    vong_21h.chay_vong(dich)
    return ""

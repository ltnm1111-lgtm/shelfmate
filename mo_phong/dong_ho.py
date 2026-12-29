"""ĐỒNG HỒ CỦA QUÁN: cho thời gian trôi qua từng ngày trên dữ liệu bán thật (3/7 → 30/9/2022).

Một ngày có hai ca:
    sang_ngay_moi() → CA NGÀY: hàng về, Thủ kho đọc phiếu, sửa kho, chốt hàng giao sai. Chưa biết bán bao nhiêu, chưa lập đơn.
    toi_21h()       → CA ĐÊM: mở số bán thật của ngày đó → trừ kho → đội agent lập đơn cho sáng mai.
Chỉ chạy khi --demo (đang dùng bản sao Excel).
"""
import shutil
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd

import cau_hinh
import luu_tru
import phong
import vong_21h
from mo_phong import ton_kho

NGAY_CUOI = date(2022, 9, 30)        # hết dữ liệu bán
MOT = timedelta(days=1)


def _so(x):
    return f"{x:,.1f}".replace(",", "_").replace(".", ",").replace("_", ".").removesuffix(",0")


def _chot_ngay(d: date) -> pd.DataFrame:
    """Đóng sổ ngày d: nhận hàng đã đặt, trừ nguyên liệu theo số bán thật, ghi tồn."""
    cau_hinh.NGAY_GIA_LAP = str(d)
    tk = ton_kho.tao_lai(d, ban_ngay=False)
    luu_tru.ghi_bang("TonKho", tk[ton_kho.COT])
    tk = tk[tk["ngay"] > ton_kho.MOC]
    luu_tru.ghi_bang("TonKhoTheoNgay", tk.assign(chinh_sach="Agent", can_dung_trong_ngay=tk["nhu_cau"],
                                                 ton_cuoi_ngay=tk["ton_hien_tai"]))
    hom = tk[tk["ngay"] == d]
    thieu = hom[hom["thieu"] > ton_kho.EPS]
    luu_tru.ghi_nhat_ky("thu_kho", ton_kho.CHOT_KHO,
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
    ra = [f"<b>🌙 Hết ngày {d:%d/%m}: bán {_so(that)} cái</b> (em dự báo {_so(round(doan))})" if that else
          f"<b>🌙 Hết ngày {d:%d/%m}: tiệm nghỉ, bán 0 cái</b>\nEm không được báo trước nên vẫn dự báo {_so(round(doan))} cái."]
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
        return f"Quán đang ở ngày {cau_hinh.hom_nay():%d/%m}. Muốn quay lại từ đầu thì bấm “Chạy lại từ 03/07”."
    return ""


def chuyen_hang(d: date) -> list:
    """Các chuyến hàng giao sáng ngày d, lấy từ hành trình đơn trong Sổ sách."""
    import so_sach
    return [h for h in so_sach.hanh_trinh(d) if h["ngay_giao"] == d and h["da_ve"]]


def _phan_bu(c) -> str:
    bu = sum(d["bu"] > 0 for d in c["dong"])
    return "" if not bu else " giao bù" if all(h["giao_bu"] for h in c["cac"]) else f", trong đó {bu} món có phần giao bù"


def sang_ngay_moi() -> str:
    """Sang SÁNG ngày kế tiếp: hàng về, chờ phiếu. Tối 21h mới chốt số bán và lập đơn. Trả câu báo lỗi, hoặc "" nếu ổn."""
    import so_sach
    nay = cau_hinh.hom_nay()
    d = nay + MOT
    loi = _kiem_tra(d)
    if loi:
        return loi
    if ton_kho.dang_ban_ngay(nay):
        return f"Ngày {nay:%d/%m} chưa tới tối. Chị bấm “Tới 21h” hoặc nhắn “chạy ngay” để chốt ngày này trước nha."
    bo = _bo_don_cho(d)
    cau_hinh.NGAY_GIA_LAP = str(d)
    luu_tru.ghi_nhat_ky("thu_kho", ton_kho.MO_CUA, f"{d}")
    ton_kho.cap_nhat_ton_kho(d)
    ve = chuyen_hang(d)
    tin = [f"<b>☀️ Sáng {d:%d/%m}, ca ngày</b>"]
    if ve:
        tin += ["Hôm nay có hàng về:", *(f"• {c['ten']}: {len(c['dong'])} món{_phan_bu(c)}" for c in so_sach.gom_chuyen(ve)),
                "", "Hàng tới, chị chụp phiếu giao gửi vào đây. Em so với đơn rồi sửa kho ngay."]
    else:
        tin.append("Hôm nay không có chuyến hàng nào.")
    if bo:
        tin.append("Đơn tối qua chị chưa duyệt nên em không gửi cho ai.")
    vong_21h.gui("\n".join([*tin, "Tới 21h đội ca đêm mới chốt số bán và soạn đơn mới."]))
    return ""


def toi_21h(don_mau=False) -> list:
    """Hết ca ngày: chốt số bán, trừ kho, rồi đội ca đêm lập đơn. chay_vong tự gọi hàm này khi quán còn đang ca ngày."""
    d = cau_hinh.hom_nay()
    tin = _tong_ket(d, _chot_ngay(d))
    cho = [h["ten"] for h in chuyen_hang(d) if not h["co_hd"]]
    if cho:
        tin += "\n\n🧾 Chưa có phiếu giao, em tạm tính là giao đủ:\n" + "\n".join(f"• {t}" for t in cho)
    lech = [h["ten"] for h in chuyen_hang(d) if h["co_hd"] and h["lech"] and not h["da_bao"]]
    if lech:
        tin += "\n\n⚠️ Còn hàng giao sai chưa chốt:\n" + "\n".join(f"• {t}" for t in lech)
    vong_21h.gui(tin)
    return vong_21h.chay_vong(d, don_mau=don_mau)


def chay_lai() -> str:
    """Đưa quán về tối 3/7 với sổ mới tinh. Sổ đang dùng được cất vào so_da_luu/ trước. Trả câu báo lỗi, hoặc "" nếu ổn."""
    if not cau_hinh.DANG_DEMO:
        return "Chỉ chạy lại được khi mở bằng --demo, để không đụng sổ thật của quán."
    if not luu_tru.ghi_het():
        return "Em chưa lưu được sổ hiện tại nên chưa chạy lại. Chị đóng file Excel đang mở rồi bấm lại giúp em nha."
    from bot import xu_ly
    import thong_bao
    cat = cau_hinh.THU_MUC_GOC / "so_da_luu" / f"so_ngay_{cau_hinh.hom_nay():%d-%m}_luu_{datetime.now():%Y%m%d_%H%M%S}.xlsx"
    try:
        if not phong.hien_tai():                     # bản web: sổ thử của khách thì không cất
            cat.parent.mkdir(exist_ok=True)
            shutil.copyfile(cau_hinh.FILE_EXCEL, cat)
        moi = Path(tempfile.mkdtemp(dir=phong.thu_muc())) / cau_hinh.FILE_EXCEL_GOC.name
        shutil.copyfile(cau_hinh.FILE_EXCEL_GOC, moi)
    except OSError as loi:
        print("⚠️ Chưa chạy lại được:", loi)
        return "Em chưa lưu được sổ hiện tại nên chưa chạy lại. Sổ vẫn giữ nguyên."
    if phong.hien_tai():
        luu_tru.quen(cau_hinh.FILE_EXCEL)
    cau_hinh.FILE_EXCEL, cau_hinh.NGAY_GIA_LAP = moi, str(ton_kho.MOC)
    xu_ly.quen_het()
    thong_bao.HOP_THU.clear()
    vong_21h.gui(f"<b>↺ Quán đã về tối {ton_kho.MOC:%d/%m}</b>\n{'' if phong.hien_tai() else f'Sổ cũ em cất ở so_da_luu/{cat.name}.' + chr(10)}\nĐể tới ca sáng {ton_kho.MOC + MOT:%d/%m}:\n"
                 "• Bấm Tới 21h\n• Bấm Duyệt trong khung chat\n• Bấm Sang ngày mai\n• Gửi phiếu giao vào đây")
    return ""


def _dem_tu_dung(d: date) -> None:
    """Một đêm app tự dựng khi tua: đơn coi như đã duyệt và đã gửi. Để "da_duyet" thì sổ hiện "Chưa gửi được" như bị lỗi."""
    vong_21h.chay_vong(d, tu_duyet=True)
    don = luu_tru.doc_bang("DonDeXuat")
    if len(don):
        don.loc[(don["ma_don"].astype(str) == f"D{d:%Y%m%d}") & (don["trang_thai"] == "da_duyet"), "trang_thai"] = "da_gui"
        luu_tru.ghi_bang("DonDeXuat", don)


def tua_toi(dich: date, bao=None) -> str:
    """Tua nhiều ngày. Các đêm ở giữa coi như chủ quán duyệt đơn (trừ món bị chặn), nhà cung cấp giao đủ."""
    loi = _kiem_tra(dich)
    if loi:
        return loi
    dau = cau_hinh.hom_nay()
    if ton_kho.dang_ban_ngay(dau):
        _chot_ngay(dau)                                   # đang ca ngày thì chốt nốt ngày này rồi mới tua
    hut, hop = 0, []
    d = dau
    don = luu_tru.doc_bang("DonDeXuat")
    # Đơn tối nay chủ quán đã tự gửi thì giữ nguyên, còn lại để agent lập và coi như duyệt.
    da_gui = len(don) and ((don["ma_don"].astype(str) == f"D{d:%Y%m%d}") & don["trang_thai"].isin(["da_duyet", "da_gui"])).any()
    with luu_tru.gom_ghi():
        if not da_gui:
            _dem_tu_dung(d)
        while d < dich:
            d += MOT
            hom = _chot_ngay(d)
            n = int((hom["thieu"] > ton_kho.EPS).sum())
            hut += n
            if n:
                hop.append(f"{d:%d/%m}")
            if d < dich:
                _dem_tu_dung(d)
            if bao:
                bao((d - dau).days / (dich - dau).days, d)
    tin = f"<b>⏩ Đã tua từ {dau:%d/%m} tới {dich:%d/%m}</b>\nCác đêm ở giữa coi như chị duyệt đơn và nhà cung cấp giao đủ.\n"
    tin += f"Hụt hàng {hut} lượt, vào ngày {', '.join(hop)}." if hut else "Không hụt món nào."
    vong_21h.gui(tin)
    vong_21h.gui(_tong_ket(dich, hom))
    vong_21h.chay_vong(dich)
    return ""

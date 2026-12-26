"""VÒNG 21H – chạy 1 vòng đặt hàng: dự báo → lập đơn → soát → ghi DonDeXuat → gửi chủ quán duyệt.

    python vong_21h.py                      # chạy cho "hôm nay" (NGAY_GIA_LAP hoặc ngày thật)
    python vong_21h.py --ngay 2022-07-10    # chạy cho 1 ngày bất kỳ
    python vong_21h.py --tua 2022-07-03 2022-09-29   # bạn Số liệu: chạy liền nhiều ngày, tự duyệt, không gửi tin

File này chỉ GHÉP các agent lại. Logic nằm trong agents/. Mẫn phụ trách.
Local: chay_local.py gọi chay_vong() lúc 21h. Server: GitHub Actions gọi `python vong_21h.py`.
"""
import argparse
import json
from datetime import date, timedelta

import pandas as pd

import cau_hinh
import luu_tru
from agents import du_bao, kiem_soat, mua_hang
from thong_bao import gui

DON_DEMO = False     # True = dùng đơn 900kg bột dựng sẵn thay cho đơn agent lập (chỉ để thử Kiểm soát)


def ton_kho_hien_tai(ngay: date) -> pd.DataFrame:
    """Trả kho cuối ngày, trước khi lập đơn tối nay (Phiếu 08)."""
    from mo_phong.ton_kho import doc_ton_kho
    return doc_ton_kho(ngay)


def chay_vong(ngay: date = None, tu_duyet: bool = False, don_mau: bool = False) -> list:
    ngay = ngay or cau_hinh.hom_nay()
    ma_don = f"D{ngay:%Y%m%d}"
    from mo_phong import ton_kho
    if not tu_duyet and ton_kho.dang_ban_ngay(ngay):      # còn ca ngày: phải chốt số bán hôm nay trước, không thì đơn tính trên kho chưa trừ
        from mo_phong import dong_ho
        return dong_ho.toi_21h(don_mau)

    if not tu_duyet:                       # đơn tối nay đã gửi NCC rồi thì không lập đè, tránh đặt trùng
        cu = luu_tru.doc_bang("DonDeXuat")
        da_gui = cu[(cu["ma_don"] == ma_don) & cu["trang_thai"].isin(["da_duyet", "da_gui"])]
        if not da_gui.empty:
            gui(f"Đơn tối {ngay:%d/%m} chị đã duyệt rồi, em không lập lại nha.")
            return da_gui.to_dict("records")

    viec = []
    if (DON_DEMO or don_mau) and not tu_duyet:
        mau = cau_hinh.THU_MUC_GOC / "du_lieu" / "don_bat_thuong.json"
        don = json.loads(mau.read_text(encoding="utf-8"))
        for d in don:
            d["ngay_giao"] = str(ngay + timedelta(days=1))
        viec.append(("mua_hang", "Đơn sai cố ý để thử Kiểm soát", "Dựng sẵn, không phải agent lập"))
    else:
        bang_du_bao = du_bao.du_bao(ngay + timedelta(days=1), so_ngay=mua_hang.SO_NGAY_CAN_DU_BAO)
        bang_du_bao = du_bao.cong_chinh_tay(bang_du_bao)
        don = mua_hang.lap_don(bang_du_bao, ton_kho_hien_tai(ngay), ngay)
        mai = bang_du_bao[pd.to_datetime(bang_du_bao["ngay"]).dt.date == ngay + timedelta(days=1)]["du_bao"].sum()
        viec.append(("du_bao", "Dự báo ngày mai", f"{mai:.0f} cái"))
        viec.append(("mua_hang", "Lập đơn từ dự báo và tồn kho", f"{len(don)} món" if don else "Tồn kho đủ, không đặt"))
    don = kiem_soat.soat(don)

    n_chan, n_cb = (sum(d["muc"] == m for d in don) for m in ("chan", "canh_bao"))
    viec.append(("kiem_soat", "Soát đơn theo 4 luật",
                 f"{n_chan} món bị chặn, {n_cb} lưu ý" if n_chan or n_cb else "Ổn"))
    cu = luu_tru.doc_bang("DonDeXuat")
    if not cu.empty:
        cu = cu[cu["ma_don"] != ma_don]
    moi = pd.DataFrame([{**d, "ma_don": ma_don, "ngay_lap": str(ngay),
                         "trang_thai": "cho_duyet" if not tu_duyet else "da_bo" if d["muc"] == "chan" else "da_duyet"}
                        for d in don], columns=luu_tru.BANG_MOI["DonDeXuat"])
    luu_tru.ghi_bang("DonDeXuat", moi if cu.empty else pd.concat([cu, moi], ignore_index=True))
    luc = cau_hinh.bay_gio().strftime("%H:%M:%S")
    luu_tru.them_dong("NhatKy", [{"luc": f"{ngay} {luc}", "ai": a, "viec": v, "chi_tiet": c} for a, v, c in viec])

    if not tu_duyet:
        if don:
            from bot.xu_ly import dinh_dang_don      # 1 mẫu tin chung với bot
            tin, nut = dinh_dang_don(ma_don)
            gui(tin, nut=nut)
        else:
            gui(f"<b>{cau_hinh.TEN_QUAN} · {ngay:%d/%m}</b>\nTồn kho đủ, tối nay không cần đặt gì.")
    return don


def nhac_chua_duyet() -> None:
    """22h: đơn hôm nay còn chờ duyệt thì nhắc 1 lần. Không bao giờ tự gửi đơn."""
    ma_don = f"D{cau_hinh.hom_nay():%Y%m%d}"
    don = luu_tru.doc_bang("DonDeXuat")
    if not don.empty and ((don["ma_don"] == ma_don) & (don["trang_thai"] == "cho_duyet")).any():
        gui(f"⏰ Đơn tối {cau_hinh.hom_nay():%d/%m} vẫn chờ chị duyệt. Chưa duyệt thì ShelfMate KHÔNG gửi cho NCC.",
            nut=[[("✅ Duyệt", f"duyet:{ma_don}"), ("❌ Bỏ", f"bo:{ma_don}")]])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--ngay", type=date.fromisoformat)
    p.add_argument("--tua", nargs=2, type=date.fromisoformat, metavar=("TU", "DEN"))
    a = p.parse_args()
    print(cau_hinh.tom_tat())
    if a.tua:
        d = a.tua[0]
        while d <= a.tua[1]:
            print(d, len(chay_vong(d, tu_duyet=True)), "dòng")
            d += timedelta(days=1)
    else:
        chay_vong(a.ngay)

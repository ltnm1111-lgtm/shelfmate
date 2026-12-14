"""VÒNG 21H – chạy 1 vòng đặt hàng: dự báo → lập đơn → soát → ghi DonDeXuat → gửi chủ quán duyệt.

    python vong_21h.py                      # chạy cho "hôm nay" (NGAY_GIA_LAP hoặc ngày thật)
    python vong_21h.py --ngay 2022-07-10    # chạy cho 1 ngày bất kỳ
    python vong_21h.py --tua 2022-07-03 2022-09-29   # bạn Số liệu: chạy liền nhiều ngày, tự duyệt, không gửi tin

File này chỉ GHÉP các agent lại. Logic nằm trong agents/. Mẫn phụ trách.
Local: chay_local.py gọi chay_vong() lúc 21h. Server: GitHub Actions gọi `python vong_21h.py`.
"""
import argparse
from datetime import date, timedelta

import pandas as pd

import cau_hinh
import luu_tru
from agents import du_bao, kiem_soat, mua_hang
from thong_bao import gui

NHAN_MUC = {"on": "", "canh_bao": " ⚠️", "chan": " ⛔"}


def ton_kho_hien_tai(ngay: date) -> pd.DataFrame:
    """Tồn kho cuối ngày `ngay`. Cột: ma_nl, ton_hien_tai, dang_ve.
    TODO bạn Số liệu: tồn hôm nay = tồn hôm qua + hàng nhập − hàng dùng − hàng hủy hết hạn
    (lấy ý từ tham_khao/mo_phong_ton_kho.py). Viết hàm vào mo_phong/ton_kho.py rồi gọi ở đây.
    Bản khung: lấy TonKhoBanDau (cuối ngày 3/7/2022)."""
    return luu_tru.doc_bang("TonKhoBanDau")[["ma_nl", "ton_hien_tai", "dang_ve"]]


def _tin_duyet(ma_don: str, ngay: date, don: list) -> str:
    if not don:
        return f"<b>{cau_hinh.TEN_QUAN} – {ngay:%d/%m}</b>\nTồn kho đủ, tối nay không cần đặt gì."
    ncc = luu_tru.doc_bang("NhaCungCap").set_index("ma_ncc")["ten_ncc"]
    dong = [f"<b>{cau_hinh.TEN_QUAN} – đơn đề xuất tối {ngay:%d/%m}</b> ({ma_don})"]
    for ma_ncc, nhom in pd.DataFrame(don).groupby("ma_ncc"):
        dong.append(f"\n<b>{ncc.get(ma_ncc, ma_ncc)}</b>")
        for _, d in nhom.iterrows():
            dong.append(f"• {d['ten_nl']}: {d['so_luong']:g} {d['don_vi']} – "
                        f"{d['thanh_tien']:,.0f}đ{NHAN_MUC.get(d['muc'], '')}")
            if d["ly_do_soat"]:
                dong.append(f"   ↳ {d['ly_do_soat']}")
    tong = sum(d["thanh_tien"] for d in don)
    dong.append(f"\nTổng: <b>{tong:,.0f}đ</b>")
    if any(d["muc"] == "chan" for d in don):
        dong.append("Có dòng bị CHẶN – bấm Sửa để chỉnh trước khi duyệt.")
    return "\n".join(dong)


def chay_vong(ngay: date = None, tu_duyet: bool = False) -> list:
    ngay = ngay or cau_hinh.hom_nay()
    ma_don = f"D{ngay:%Y%m%d}"

    bang_du_bao = du_bao.du_bao(ngay + timedelta(days=1), so_ngay=7)
    don = mua_hang.lap_don(bang_du_bao, ton_kho_hien_tai(ngay), ngay)
    don = kiem_soat.soat(don)

    trang_thai = "da_duyet" if tu_duyet else "cho_duyet"
    cu = luu_tru.doc_bang("DonDeXuat")
    if not cu.empty:
        cu = cu[cu["ma_don"] != ma_don]
    moi = pd.DataFrame([{**d, "ma_don": ma_don, "ngay_lap": str(ngay), "trang_thai": trang_thai}
                        for d in don], columns=luu_tru.BANG_MOI["DonDeXuat"])
    luu_tru.ghi_bang("DonDeXuat", moi if cu.empty else pd.concat([cu, moi], ignore_index=True))
    luu_tru.ghi_nhat_ky("vong_21h", "lap_don", f"{ma_don}: {len(don)} dòng")

    if not tu_duyet:
        nut = [[("✅ Duyệt", f"duyet:{ma_don}"), ("✏️ Sửa", f"sua:{ma_don}"),
                ("❌ Bỏ", f"bo:{ma_don}")]] if don else None
        gui(_tin_duyet(ma_don, ngay, don), nut=nut)
    return don


def nhac_chua_duyet() -> None:
    """22h: đơn hôm nay còn chờ duyệt thì nhắc 1 lần. Không bao giờ tự gửi đơn."""
    ma_don = f"D{cau_hinh.hom_nay():%Y%m%d}"
    don = luu_tru.doc_bang("DonDeXuat")
    if not don.empty and ((don["ma_don"] == ma_don) & (don["trang_thai"] == "cho_duyet")).any():
        gui(f"⏰ Đơn {ma_don} vẫn chờ chị duyệt. Chưa duyệt thì ShelfMate KHÔNG gửi cho NCC.",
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

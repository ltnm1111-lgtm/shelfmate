"""Xuất số liệu 13 tuần chạy bằng agent THẬT cho Dashboard đọc.

    python mo_phong/xuat_dashboard.py      (chạy lại mỗi khi agent Dự báo / Mua hàng / Kiểm soát đổi)

Ghi 3 file nhỏ, đưa lên GitHub cùng code:
    mo_phong/so_lieu_13_tuan.csv   mỗi dòng = 1 ngày × 1 nguyên liệu × 1 cách đặt
    mo_phong/nhat_ky_89_dem.json   từng đêm: agent dự báo gì, đặt gì, vì sao, hôm sau bán thật ra sao
    mo_phong/don_13_tuan.csv       mọi dòng đơn ShelfMate đã lập + kết quả Kiểm soát
"""
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import luu_tru
import vong_21h
from agents.lien_lac_ncc import soan_tin
from mo_phong import do_ket_qua as do

THU_MUC = Path(__file__).resolve().parent
COT = ["ngay", "chinh_sach", "ma_nl", "nhu_cau", "da_dung", "thieu", "huy", "tien_huy", "ton_hien_tai"]


def _nhat_ky(don, doan, sm):
    """Ghép quyết định của agent tối d với chuyện xảy ra thật ngày d+1. Không có dòng nào viết tay."""
    pd = do.pd
    ban = luu_tru.doc_bang("BanHang")
    that = ban.groupby(pd.to_datetime(ban["ngay"]).dt.date)["so_luong"].sum()
    nl = luu_tru.doc_bang("NguyenLieu").set_index("ma_nl")
    don = don.assign(ngay_lap=pd.to_datetime(don["ngay_lap"]).dt.date)
    sm = sm.assign(ngay=pd.to_datetime(sm["ngay"]).dt.date)

    def ke(g, cot):
        return [{"ten": nl.at[r.ma_nl, "ten_nl"], "sl": round(float(getattr(r, cot)), 2), "dv": nl.at[r.ma_nl, "don_vi_mua"]}
                for r in g[g[cot] > 0.005].itertuples()]
    ra = []
    for d in do.NGAY:
        g, h = don[don["ngay_lap"] == d], sm[sm["ngay"] == d + do.MOT]
        ra.append({
            "ngay": str(d), "du_bao": round(doan[d]), "ban_that": int(that[d + do.MOT]),
            "don": g[["ten_nl", "so_luong", "don_vi", "thanh_tien", "ma_ncc", "ly_do", "muc", "ly_do_soat"]].to_dict("records"),
            "tin": {ma: soan_tin(ma, x.to_dict("records")) for ma, x in g.groupby("ma_ncc")},
            "nhan": ke(h, "nhap"), "thieu": ke(h, "thieu"), "huy": ke(h, "huy")})
    return ra


def main():
    giu, doan = {}, {}
    goc = do.do_shelfmate

    def boc(toi):                       # sổ trong RAM mất khi đo xong, nên chép đơn ra ngay lúc đó
        kq = goc(toi)
        giu["don"] = luu_tru.doc_bang("DonDeXuat")
        return kq
    goc_doan = vong_21h.du_bao.du_bao

    def nghe(ngay, so_ngay=7):          # chép lại con số agent Dự báo đưa ra mỗi tối
        df = goc_doan(ngay, so_ngay)
        doan[ngay - do.MOT] = float(df[do.pd.to_datetime(df["ngay"]).dt.date == ngay]["du_bao"].sum())
        return df
    do.do_shelfmate, vong_21h.du_bao.du_bao = boc, nghe
    try:
        bang, _, sm, kn = do.chay()
    finally:
        do.do_shelfmate, vong_21h.du_bao.du_bao = goc, goc_doan
    tk = do.pd.concat([sm.assign(chinh_sach="Agent"), kn.assign(chinh_sach="Kinh nghiệm")])
    tk[COT].round(5).to_csv(THU_MUC / "so_lieu_13_tuan.csv", index=False)
    giu["don"][["ma_don", "ngay_lap", "ma_nl", "ma_ncc", "so_luong", "don_gia", "thanh_tien", "muc"]].to_csv(
        THU_MUC / "don_13_tuan.csv", index=False)
    (THU_MUC / "nhat_ky_89_dem.json").write_text(
        json.dumps(_nhat_ky(giu["don"], doan, sm), ensure_ascii=False, indent=0, default=str), encoding="utf-8")
    print(bang.to_string(index=False))


if __name__ == "__main__":
    main()

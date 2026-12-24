"""Xuất số liệu 13 tuần chạy bằng agent THẬT cho Dashboard đọc.

    python mo_phong/xuat_dashboard.py      (chạy lại mỗi khi agent Dự báo / Mua hàng / Kiểm soát đổi)

Ghi 4 file nhỏ, đưa lên GitHub cùng code:
    mo_phong/so_lieu_13_tuan.csv   mỗi dòng = 1 ngày × 1 nguyên liệu × 1 cách đặt
    mo_phong/nhat_ky_89_dem.json   từng đêm: agent dự báo gì, đặt gì, vì sao, hôm sau bán thật ra sao
    mo_phong/do_chinh_xac.json     sai số dự báo từng món, so với cách đoán "bằng tuần trước"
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


def _do_chinh_xac(tung_mon):
    """WAPE = tổng độ lệch ÷ tổng số bán, tính trên từng món từng ngày, bỏ ngày tiệm nghỉ. Hai cách đoán chấm trên CÙNG các dòng."""
    pd = do.pd
    ban = luu_tru.doc_bang("BanHang")
    ban = ban.assign(ngay=pd.to_datetime(ban["ngay"]).dt.date)
    that = ban.groupby(["ngay", "ma_mon"])["so_luong"].sum()
    mo = set(ban.groupby("ngay")["so_luong"].sum().loc[lambda s: s > 0].index)
    df = tung_mon[tung_mon["ngay"].isin(mo)].copy()
    lay = lambda lui: [float(that.get((n - do.MOT * lui, m), 0)) for n, m in zip(df["ngay"], df["ma_mon"])]
    df["that"], df["tuan_truoc"] = lay(0), lay(7)
    lech = lambda cot: round(float((df[cot] - df["that"]).abs().sum() / df["that"].sum() * 100), 1)
    return {"agent": lech("du_bao"), "tuan_truoc": lech("tuan_truoc"), "so_mon": int(df["ma_mon"].nunique()), "so_ngay": int(df["ngay"].nunique())}


def _nhat_ky(don, doan, sm, o):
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
        g = g.assign(o=[[t for _, t in o[d].get(m, [])] for m in g["ma_nl"]])
        ra.append({
            "ngay": str(d), "du_bao": round(doan[d]), "ban_that": int(that[d + do.MOT]),
            "don": g[["ten_nl", "so_luong", "don_vi", "thanh_tien", "ma_ncc", "ly_do", "muc", "ly_do_soat", "o"]].to_dict("records"),
            "tin": {ma: soan_tin(ma, x.to_dict("records")) for ma, x in g.groupby("ma_ncc")},
            "nhan": ke(h, "nhap"), "thieu": ke(h, "thieu"), "huy": ke(h, "huy")})
    return ra


def main():
    giu, doan, tung_mon, o = {}, {}, [], {}
    goc = do.do_shelfmate

    def boc(toi):                       # sổ trong RAM mất khi đo xong, nên chép đơn ra ngay lúc đó
        kq = goc(toi)
        giu["don"] = luu_tru.doc_bang("DonDeXuat")
        return kq
    goc_doan = vong_21h.du_bao.du_bao

    def nghe(ngay, so_ngay=7):          # chép lại con số agent Dự báo đưa ra mỗi tối
        df = goc_doan(ngay, so_ngay)
        mai = df[do.pd.to_datetime(df["ngay"]).dt.date == ngay]
        doan[ngay - do.MOT] = float(mai["du_bao"].sum())
        tung_mon.append(mai[["ma_mon", "du_bao"]].assign(ngay=ngay))
        return df
    goc_don = vong_21h.mua_hang.lap_don

    def nghe_don(du_bao, ton, ngay):    # ô ngày đủ dùng, tính ngay trên tồn và dự báo của tối đó
        don = goc_don(du_bao, ton, ngay)
        o[ngay] = vong_21h.mua_hang.o_ngay(du_bao, ton, don, ngay)
        return don
    do.do_shelfmate, vong_21h.du_bao.du_bao, vong_21h.mua_hang.lap_don = boc, nghe, nghe_don
    try:
        bang, _, sm, kn = do.chay()
    finally:
        do.do_shelfmate, vong_21h.du_bao.du_bao, vong_21h.mua_hang.lap_don = goc, goc_doan, goc_don
    tk = do.pd.concat([sm.assign(chinh_sach="Agent"), kn.assign(chinh_sach="Kinh nghiệm")])
    tk[COT].round(5).to_csv(THU_MUC / "so_lieu_13_tuan.csv", index=False)
    giu["don"][["ma_don", "ngay_lap", "ma_nl", "ma_ncc", "so_luong", "don_gia", "thanh_tien", "muc"]].to_csv(
        THU_MUC / "don_13_tuan.csv", index=False)
    (THU_MUC / "nhat_ky_89_dem.json").write_text(
        json.dumps(_nhat_ky(giu["don"], doan, sm, o), ensure_ascii=False, indent=0, default=str), encoding="utf-8")
    cx = _do_chinh_xac(do.pd.concat(tung_mon))
    (THU_MUC / "do_chinh_xac.json").write_text(json.dumps(cx), encoding="utf-8")
    print(bang.to_string(index=False))
    print("Sai số dự báo:", cx)


if __name__ == "__main__":
    main()

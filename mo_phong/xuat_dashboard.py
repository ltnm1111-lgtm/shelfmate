"""Xuất số liệu 13 tuần chạy bằng agent THẬT cho Dashboard đọc.

    python mo_phong/xuat_dashboard.py      (chạy lại mỗi khi agent Dự báo / Mua hàng / Kiểm soát đổi)

Ghi 2 file nhỏ, đưa lên GitHub cùng code:
    mo_phong/so_lieu_13_tuan.csv   mỗi dòng = 1 ngày × 1 nguyên liệu × 1 cách đặt
    mo_phong/don_13_tuan.csv       mọi dòng đơn ShelfMate đã lập + kết quả Kiểm soát
"""
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import luu_tru
from mo_phong import do_ket_qua as do

THU_MUC = Path(__file__).resolve().parent
COT = ["ngay", "chinh_sach", "ma_nl", "nhu_cau", "da_dung", "thieu", "huy", "tien_huy", "ton_hien_tai"]


def main():
    giu = {}
    goc = do.do_shelfmate

    def boc(toi):                       # sổ trong RAM mất khi đo xong, nên chép đơn ra ngay lúc đó
        kq = goc(toi)
        giu["don"] = luu_tru.doc_bang("DonDeXuat")
        return kq
    do.do_shelfmate = boc
    try:
        bang, _, sm, kn = do.chay()
    finally:
        do.do_shelfmate = goc
    tk = do.pd.concat([sm.assign(chinh_sach="Agent"), kn.assign(chinh_sach="Kinh nghiệm")])
    tk[COT].round(5).to_csv(THU_MUC / "so_lieu_13_tuan.csv", index=False)
    giu["don"][["ma_don", "ngay_lap", "ma_nl", "ma_ncc", "so_luong", "don_gia", "thanh_tien", "muc"]].to_csv(
        THU_MUC / "don_13_tuan.csv", index=False)
    print(bang.to_string(index=False))


if __name__ == "__main__":
    main()

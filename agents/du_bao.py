"""AGENT DỰ BÁO – bạn Dự báo phụ trách.

Giao kèo:
    du_bao(ngay: date, so_ngay: int = 7) -> pd.DataFrame
        cột: ngay (date), ma_mon (str "M01".."M10"), du_bao (float, số cái), do_lech (float)
        ngay chạy từ `ngay` tới `ngay + so_ngay - 1`.
        CHỈ được dùng dữ liệu bán hàng TỚI ngày (ngay - 1). Không gọi AI.

Bản hiện tại là BẢN GIẢ: lấy trung bình cùng thứ trong 4 tuần trước (cách "kinh nghiệm").
bạn Dự báo thay bằng LightGBM: train 1 lần → mo_hinh/du_bao.pkl, ở đây chỉ load & dự báo.
"""
from datetime import date, timedelta

import pandas as pd

import luu_tru


def du_bao(ngay: date, so_ngay: int = 7) -> pd.DataFrame:
    ban = luu_tru.doc_bang("BanHang")
    ban["ngay"] = pd.to_datetime(ban["ngay"]).dt.date
    ban = ban[(ban["ngay"] < ngay) & (ban["dong_cua"] == 0)]   # không nhìn tương lai

    dong = []
    for i in range(so_ngay):
        d = ngay + timedelta(days=i)
        cung_thu = [d - timedelta(weeks=k) for k in range(1, 5)]
        mau = ban[ban["ngay"].isin(cung_thu)]
        for ma_mon, nhom in mau.groupby("ma_mon"):
            dong.append({"ngay": d, "ma_mon": ma_mon,
                         "du_bao": float(nhom["so_luong"].mean()),
                         "do_lech": float(nhom["so_luong"].std(ddof=0) or 0)})
    return pd.DataFrame(dong, columns=["ngay", "ma_mon", "du_bao", "do_lech"])

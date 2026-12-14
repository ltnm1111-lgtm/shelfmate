"""AGENT MUA HÀNG – bạn Mua hàng phụ trách. Thuần Python, không gọi AI.

Giao kèo:
    lap_don(du_bao: pd.DataFrame, ton_kho: pd.DataFrame, ngay: date) -> list[dict]
        du_bao : bảng từ agents.du_bao.du_bao()
        ton_kho: cột ma_nl, ton_hien_tai, dang_ve (đơn vị mua: kg, gói, hộp...)
        mỗi dòng trả về:
        {"ma_nl", "ten_nl", "ma_ncc", "so_luong", "don_vi", "don_gia", "thanh_tien",
         "ngay_giao" (str YYYY-MM-DD), "ly_do" (1 câu tiếng Việt)}
        Không cần đặt thì không có dòng.

Bản hiện tại là BẢN GIẢ (đơn giản): nhu cầu 2 ngày tới - tồn - đang về, làm tròn gói,
chọn NCC rẻ nhất. CHƯA tính: dự phòng theo độ lệch, hạn dùng, Phú Hưng nghỉ CN,
đơn tối thiểu, chiết khấu 5%. bạn Mua hàng làm đủ theo tab phân công.
"""
import math
from datetime import date, timedelta

import pandas as pd

import luu_tru

SO_NGAY_PHU = 2   # TODO bạn Mua hàng: thay bằng "tới lúc lô sau về" theo lịch NCC


def lap_don(du_bao: pd.DataFrame, ton_kho: pd.DataFrame, ngay: date) -> list:
    dinh_luong = luu_tru.doc_bang("DinhLuong")
    nguyen_lieu = luu_tru.doc_bang("NguyenLieu").set_index("ma_nl")
    bang_gia = luu_tru.doc_bang("BangGia")

    cua_so = du_bao[du_bao["ngay"] < ngay + timedelta(days=SO_NGAY_PHU)]
    can = (cua_so.merge(dinh_luong, on="ma_mon")
           .assign(luong=lambda d: d["du_bao"] * d["luong_tren_1_mon"])
           .groupby("ma_nl")["luong"].sum())

    ton = ton_kho.set_index("ma_nl")
    don = []
    for ma_nl, luong_g in can.items():
        nl = nguyen_lieu.loc[ma_nl]
        can_mua = luong_g / nl["quy_doi_1_don_vi_mua"]
        thieu = can_mua - ton.at[ma_nl, "ton_hien_tai"] - ton.at[ma_nl, "dang_ve"]
        if thieu <= 0:
            continue
        gia = bang_gia[bang_gia["ma_nl"] == ma_nl].sort_values("don_gia_vnd").iloc[0]
        goi = gia["so_luong_dat_toi_thieu"]
        so_luong = math.ceil(thieu / goi) * goi
        don.append({
            "ma_nl": ma_nl, "ten_nl": nl["ten_nl"], "ma_ncc": gia["ma_ncc"],
            "so_luong": float(so_luong), "don_vi": nl["don_vi_mua"],
            "don_gia": int(gia["don_gia_vnd"]),
            "thanh_tien": int(so_luong * gia["don_gia_vnd"]),
            "ngay_giao": str(ngay + timedelta(days=1)),
            "ly_do": f"{SO_NGAY_PHU} ngày tới cần {can_mua:.1f} {nl['don_vi_mua']}, "
                     f"tồn {ton.at[ma_nl, 'ton_hien_tai']:.1f} → đặt {so_luong:g}",
        })
    return don

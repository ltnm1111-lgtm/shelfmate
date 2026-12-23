"""Test agent dự báo.

    python tests/test_du_bao.py        (chạy cả 3 phần, in WAPE)
    pytest tests/test_du_bao.py -s     (nếu nhóm dùng pytest)

Phần 1: đúng giao kèo (cột, kiểu, số dòng).
Phần 2: không nhìn tương lai (xóa dữ liệu từ `ngay` trở đi thì kết quả KHÔNG đổi).
Phần 3: backtest từng tuần 4/7 → 30/9/2022 bằng mô hình trong du_bao.pkl (train 1 lần tới 3/7),
        in WAPE từng món và trung bình.
"""
import sys
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # để import được luu_tru, agents...

import numpy as np
import pandas as pd

import luu_tru
from agents.du_bao import chuan_bi_chuoi, du_bao

NGAY_BAT_DAU = date(2022, 7, 4)
NGAY_KET_THUC = date(2022, 9, 30)
MUC_TIEU_WAPE = 22.0
MOC_CU_WAPE = 19.2


def wape(thuc, du_doan) -> float:
    return float(np.abs(thuc - du_doan).sum() / thuc.sum() * 100)


# ------------------------------------------------------------------ Phần 1
def test_giao_keo():
    kq = du_bao(NGAY_BAT_DAU, 7)
    assert list(kq.columns) == ["ngay", "ma_mon", "du_bao", "do_lech"]
    assert len(kq) == 7 * kq["ma_mon"].nunique() and kq["ma_mon"].nunique() == 10
    assert kq["ngay"].min() == NGAY_BAT_DAU
    assert kq["ngay"].max() == NGAY_BAT_DAU + timedelta(days=6)
    assert all(type(x) is date for x in kq["ngay"])
    assert all(isinstance(x, str) for x in kq["ma_mon"])
    assert kq["du_bao"].dtype == float and kq["do_lech"].dtype == float
    assert (kq["du_bao"] >= 0).all() and (kq["do_lech"] >= 0).all()
    print("✔ Giao kèo: đúng cột, kiểu, số dòng")


# ------------------------------------------------------------------ Phần 2
def test_khong_nhin_tuong_lai():
    ngay = date(2022, 8, 1)
    day_du = du_bao(ngay, 7)

    ban = luu_tru.doc_bang("BanHang")
    chi_den_hom_qua = ban[pd.to_datetime(ban["ngay"]).dt.date < ngay].copy()
    with mock.patch("luu_tru.doc_bang", return_value=chi_den_hom_qua):
        cat_tuong_lai = du_bao(ngay, 7)

    pd.testing.assert_frame_equal(day_du, cat_tuong_lai)
    print("✔ Không nhìn tương lai: bỏ hết dữ liệu từ ngày dự báo trở đi, kết quả vẫn y hệt")


# ------------------------------------------------------------------ Phần 3
def chay_backtest() -> float:
    # Số bán thực tế: ngày đóng cửa = NaN → bị loại khi tính
    thuc_rong = chuan_bi_chuoi(luu_tru.doc_bang("BanHang"),
                               truoc_ngay=NGAY_KET_THUC + timedelta(days=1))

    # Dự báo từng tuần (mỗi lần chỉ dùng dữ liệu bán trước ngày đầu tuần)
    cac_tuan, d = [], NGAY_BAT_DAU
    while d <= NGAY_KET_THUC:
        so_ngay = min(7, (NGAY_KET_THUC - d).days + 1)
        cac_tuan.append(du_bao(d, so_ngay))
        d += timedelta(days=7)
    dbao = pd.concat(cac_tuan, ignore_index=True)
    dbao["ngay"] = pd.to_datetime(dbao["ngay"])

    # Bản giả cũ (TB 4 tuần cùng thứ) để so sánh; lag 7..28 ngày nên không rò rỉ
    ban_gia = sum(thuc_rong.shift(7 * k) for k in range(1, 5))
    dem = sum(thuc_rong.shift(7 * k).notna().astype(int) for k in range(1, 5))
    ban_gia = (ban_gia / dem.replace(0, np.nan))

    thuc = thuc_rong.stack().rename("thuc").reset_index()
    thuc.columns = ["ngay", "ma_mon", "thuc"]
    gia = ban_gia.stack().rename("ban_gia").reset_index()
    gia.columns = ["ngay", "ma_mon", "ban_gia"]

    kq = dbao.merge(thuc, on=["ngay", "ma_mon"]).merge(gia, on=["ngay", "ma_mon"], how="left")
    kq["ban_gia"] = kq["ban_gia"].fillna(kq["du_bao"])     # thiếu lag thì coi như bằng mô hình

    print(f"\nBacktest {NGAY_BAT_DAU} → {NGAY_KET_THUC} (mô hình train 1 lần tới 3/7): "
          f"{kq['ngay'].nunique()} ngày mở cửa, {kq['ma_mon'].nunique()} món")
    print(f"{'Món':<6}{'Bán TB/ngày':>12}{'WAPE mô hình':>14}{'WAPE bản giả':>14}")
    tung_mon = []
    for ma, nhom in kq.groupby("ma_mon"):
        w_mh, w_gia = wape(nhom["thuc"], nhom["du_bao"]), wape(nhom["thuc"], nhom["ban_gia"])
        tung_mon.append(w_mh)
        print(f"{ma:<6}{nhom['thuc'].mean():>12.1f}{w_mh:>13.1f}%{w_gia:>13.1f}%")

    w_tong = wape(kq["thuc"], kq["du_bao"])
    w_tong_gia = wape(kq["thuc"], kq["ban_gia"])
    print("-" * 46)
    print(f"{'TB gộp (tổng lệch / tổng bán)':<32}{w_tong:>6.1f}%   (bản giả {w_tong_gia:.1f}%)")
    print(f"{'TB cộng đơn giản các món':<32}{np.mean(tung_mon):>6.1f}%")
    print(f"Mục tiêu ≤ {MUC_TIEU_WAPE}% | mốc cũ {MOC_CU_WAPE}% → "
          f"{'ĐẠT' if w_tong <= MUC_TIEU_WAPE else 'CHƯA ĐẠT'}")
    return w_tong


def test_wape():
    assert chay_backtest() <= MUC_TIEU_WAPE


if __name__ == "__main__":
    test_giao_keo()
    test_khong_nhin_tuong_lai()
    sys.exit(0 if chay_backtest() <= MUC_TIEU_WAPE else 1)

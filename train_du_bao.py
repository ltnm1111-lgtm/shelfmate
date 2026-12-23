"""Train mô hình dự báo.

    python train_du_bao.py

Đọc BanHang qua luu_tru, train LightGBM trên dữ liệu tới hết 3/7/2022,
lưu vào mo_hinh/du_bao.pkl. Không gọi AI.

Hàm train() cũng được tests/test_du_bao.py gọi để train lại mỗi tuần (không ghi file).
Khi chạy thật nên chạy lại file này mỗi tuần (sáng thứ Hai) cho mô hình luôn "tươi".
"""
import pickle
from datetime import date, timedelta

import lightgbm as lgb
import numpy as np
import pandas as pd

import cau_hinh
import luu_tru
from agents.du_bao import (DAC_TRUNG, TEN_FILE_MO_HINH,
                           chuan_bi_chuoi, tao_dac_trung)

NGAY_CUOI_TRAIN = date(2022, 7, 3)      # bản lưu pkl train tới hết ngày này
SO_NGAY_KIEM_TRA = 56                   # 8 tuần cuối dùng để đo sai số thật (cho do_lech)


def tao_mo_hinh() -> lgb.LGBMRegressor:
    return lgb.LGBMRegressor(
        n_estimators=400, learning_rate=0.03, num_leaves=31, min_child_samples=20,
        subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
        objective="poisson", random_state=42, verbose=-1)


def huan_luyen(tap: pd.DataFrame) -> lgb.LGBMRegressor:
    mo_hinh = tao_mo_hinh()
    mo_hinh.fit(tap[DAC_TRUNG], tap["qty"], categorical_feature=["item_code"])
    return mo_hinh


def wape(thuc, du_doan) -> float:
    return float(np.abs(thuc - du_doan).sum() / thuc.sum() * 100)


def train(ngay_cuoi_train: date, tinh_do_lech: bool = True, im_lang: bool = False) -> dict:
    """Train bằng dữ liệu tới hết `ngay_cuoi_train`, trả về gói để lưu pkl (không tự ghi file)."""
    def noi(*a):
        if not im_lang:
            print(*a)

    # 1) Đọc dữ liệu, chỉ lấy tới hết ngay_cuoi_train
    ban = luu_tru.doc_bang("BanHang")
    qty = chuan_bi_chuoi(ban, truoc_ngay=ngay_cuoi_train + timedelta(days=1))
    ma_mon = sorted(qty.columns)
    noi(f"Dữ liệu: {qty.index.min().date()} → {qty.index.max().date()}, {len(ma_mon)} món")

    # 2) Đặc trưng; chỉ giữ ngày mở cửa và có ít nhất 1 lag
    df = tao_dac_trung(qty, ma_mon)
    tap = df[df["qty"].notna() & df["mean4"].notna()].copy()
    noi(f"Số dòng để train: {len(tap)}")

    # 3) Ước lượng do_lech: train thử trên phần cũ, đo sai số ở 8 tuần cuối của tập train.
    ti_le_lech = {}
    if tinh_do_lech:
        moc = pd.Timestamp(ngay_cuoi_train) - pd.Timedelta(days=SO_NGAY_KIEM_TRA)
        tap_hoc, tap_kt = tap[tap["ngay"] <= moc], tap[tap["ngay"] > moc]
        if len(tap_hoc) < 200 or tap_kt.empty:
            noi("⚠ Dữ liệu ít, đo sai số ngay trên tập train (sẽ hơi lạc quan).")
            tap_hoc, tap_kt = tap, tap
        mo_hinh_thu = huan_luyen(tap_hoc)
        du_doan_kt = np.clip(mo_hinh_thu.predict(tap_kt[DAC_TRUNG]), 0, None)
        noi(f"WAPE trên 8 tuần kiểm tra cuối: {wape(tap_kt['qty'], du_doan_kt):.1f}%")

        sai = pd.DataFrame({"ma_mon": tap_kt["ma_mon"].values,
                            "sai_so_binh": (tap_kt["qty"].values - du_doan_kt) ** 2,
                            "du_doan": du_doan_kt})
        nhom = sai.groupby("ma_mon")
        rmse = np.sqrt(nhom["sai_so_binh"].mean())        # độ lệch chuẩn của sai số, đơn vị: cái
        ti_le = rmse / nhom["du_doan"].mean()             # quy ra % so với mức bán TB của món
        ti_le_lech = {m: float(v) for m, v in ti_le.items() if np.isfinite(v)}
        noi("\nĐộ lệch (% so với số bán TB) từng món:")
        for m in ma_mon:
            noi(f"  {m}: {ti_le_lech.get(m, float('nan')) * 100:5.1f}%")

    # 4) Bản chính: train trên TOÀN BỘ dữ liệu tới ngay_cuoi_train
    mo_hinh = huan_luyen(tap)
    return {"mo_hinh": mo_hinh, "ma_mon": ma_mon, "dac_trung": DAC_TRUNG,
            "ti_le_lech": ti_le_lech, "ngay_cuoi_train": ngay_cuoi_train.isoformat()}


def main():
    goi = train(NGAY_CUOI_TRAIN)
    cau_hinh.THU_MUC_MO_HINH.mkdir(parents=True, exist_ok=True)
    duong_dan = cau_hinh.THU_MUC_MO_HINH / TEN_FILE_MO_HINH
    with open(duong_dan, "wb") as f:
        pickle.dump(goi, f)
    print(f"\nĐã lưu mô hình: {duong_dan}")


if __name__ == "__main__":
    main()

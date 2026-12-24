"""Kiểm lại trên giai đoạn KHÁC (3/4 → 1/7/2022) để chắc kết quả 13 tuần không phải ăn may.

    python mo_phong/kiem_lai.py      (khoảng 1 phút, ghi mo_phong/kiem_lai.json)

Mô hình dự báo được học lại, chỉ thấy số bán TRƯỚC ngày 3/4. Kho đầu kỳ dùng cùng số với lần chạy chính.
"""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import train_du_bao
from agents import du_bao
from mo_phong import do_ket_qua as do
from mo_phong import ton_kho

DAU, CUOI = date(2022, 4, 3), date(2022, 7, 1)


def main():
    du_bao._mo_hinh_da_nap = train_du_bao.train(DAU, im_lang=True)
    ton_kho.MOC = do.MOC = DAU
    do.CUOI = CUOI
    do.NGAY = [DAU + timedelta(days=i) for i in range((CUOI - DAU).days)]
    _, _, sm, kn = do.chay()
    ra = {"dau": str(DAU + do.MOT), "cuoi": str(CUOI)}
    for ten, x in (("shelfmate", sm), ("don_gian", kn)):
        ra[ten] = {"luot_thieu": int((x["thieu"] > 1e-6).sum()), "huy": round(float(x["tien_huy"].sum()))}
    (Path(__file__).resolve().parent / "kiem_lai.json").write_text(json.dumps(ra), encoding="utf-8")
    print(ra)


if __name__ == "__main__":
    main()

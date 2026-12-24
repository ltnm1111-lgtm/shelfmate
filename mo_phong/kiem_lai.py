"""Kiểm lại trên giai đoạn KHÁC (3/4 → 1/7/2022) để chắc kết quả 13 tuần không phải ăn may.

    python mo_phong/kiem_lai.py      (khoảng 1 phút, ghi mo_phong/kiem_lai.json)

Có thêm phép thử BỎ AI: giữ nguyên luật đặt hàng, chỉ thay Dự báo bằng cách nhẩm "trung bình 14 ngày gần nhất".
Nhờ vậy biết phần nào là nhờ luật đặt hàng, phần nào là nhờ AI.

Mô hình dự báo được học lại, chỉ thấy số bán TRƯỚC ngày 3/4. Kho đầu kỳ dùng cùng số với lần chạy chính.
"""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd

import luu_tru
import train_du_bao
import vong_21h
from agents import du_bao
from mo_phong import do_ket_qua as do
from mo_phong import ton_kho

DAU, CUOI = date(2022, 4, 3), date(2022, 7, 1)


def _tom(x):
    return {"luot_thieu": int((x["thieu"] > 1e-6).sum()), "huy": round(float(x["tien_huy"].sum()))}


def _nham(ngay, so_ngay=7):
    """Chủ quán nhẩm: mai bán bằng trung bình 14 ngày gần nhất, chừa hao 30%."""
    ban = luu_tru.doc_bang("BanHang")
    ban["ngay"] = pd.to_datetime(ban["ngay"]).dt.date
    tb = ban[(ban["ngay"] < ngay) & (ban["ngay"] >= ngay - timedelta(days=14))].groupby("ma_mon")["so_luong"].mean()
    return pd.DataFrame([{"ngay": ngay + timedelta(days=i), "ma_mon": m, "du_bao": v, "do_lech": 0.3 * v} for i in range(so_ngay) for m, v in tb.items()])


def _bo_ai():
    goc, vong_21h.du_bao.du_bao = vong_21h.du_bao.du_bao, _nham
    try:
        return do.chay()[2]
    finally:
        vong_21h.du_bao.du_bao = goc


def main():
    goc = do.CUOI, do.NGAY, ton_kho.MOC, do.MOC
    du_bao._mo_hinh_da_nap = train_du_bao.train(DAU, im_lang=True)
    ton_kho.MOC = do.MOC = DAU
    do.CUOI = CUOI
    do.NGAY = [DAU + timedelta(days=i) for i in range((CUOI - DAU).days)]
    _, _, sm, kn = do.chay()
    ra = {"dau": str(DAU + do.MOT), "cuoi": str(CUOI), "shelfmate": _tom(sm), "don_gian": _tom(kn), "bo_ai": _tom(_bo_ai())}
    do.CUOI, do.NGAY, ton_kho.MOC, do.MOC = goc                  # rồi thử bỏ AI ở chính giai đoạn 13 tuần
    ra["bo_ai_13_tuan"] = _tom(_bo_ai())
    (Path(__file__).resolve().parent / "kiem_lai.json").write_text(json.dumps(ra), encoding="utf-8")
    print(ra)


if __name__ == "__main__":
    main()

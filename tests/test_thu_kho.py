"""Chấm điểm Thủ kho trên ảnh thật.

    python tests/test_thu_kho.py        (hoặc: python -m pytest tests/test_thu_kho.py -s)

Cần có khóa AI trong .env. Một dòng đúng = đúng cả ma_nl và so_luong.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # để import được từ thư mục gốc

import cau_hinh
import luu_tru
from agents import thu_kho

MUC_TIEU = 0.9


def _ten_goc(ten):
    """'hd01.jpg' và 'hd01' coi là một."""
    return Path(str(ten).strip()).stem.lower()


def _ma(x):
    return None if x is None or pd.isna(x) or not str(x).strip() else str(x).strip()


def cham_diem() -> float:
    dap_an = luu_tru.doc_bang("BoTestHoaDon")
    anh_co = {p.stem.lower(): p for p in cau_hinh.THU_MUC_ANH_TEST.iterdir()
              if p.suffix.lower() in (".jpg", ".jpeg", ".png")}
    tong_dung = tong_dong = 0

    for ten, nhom in dap_an.groupby(dap_an["anh"].map(_ten_goc)):
        can = [(_ma(r.ma_nl), float(r.so_luong)) for r in nhom.itertuples()]
        if ten not in anh_co:
            print(f"{ten}: THIẾU FILE ẢNH")
            tong_dong += len(can)
            continue
        kq = thu_kho.doc_anh(anh_co[ten].read_bytes())
        doc = [(d["ma_nl"], d["so_luong"]) for d in kq["dong"]]

        con_lai = list(doc)
        sai = []
        for ma, sl in can:
            khop = next((x for x in con_lai if x[0] == ma and abs(x[1] - sl) < 0.001), None)
            if khop:
                con_lai.remove(khop)
            else:
                sai.append((ma, sl))
        dung = len(can) - len(sai)
        so_dong = max(len(can), len(doc))      # AI bịa thêm dòng cũng bị trừ điểm
        tong_dung += dung
        tong_dong += so_dong
        print(f"{ten}: {dung}/{so_dong} đúng | tin cậy {kq['do_tin_cay']} | {kq['ghi_chu']}")
        if sai or con_lai:
            print(f"    đáp án chưa đọc ra: {sai}")
            print(f"    đọc ra nhưng sai  : {con_lai}")

    ty_le = tong_dung / tong_dong if tong_dong else 0.0
    print(f"\nTỶ LỆ DÒNG ĐÚNG: {tong_dung}/{tong_dong} = {ty_le:.1%} (mục tiêu {MUC_TIEU:.0%})")
    return ty_le


def test_doc_hoa_don():
    if cau_hinh.AI_GIA:
        import pytest
        pytest.skip("Chưa có khóa AI, không chấm được ảnh thật")
    assert cham_diem() >= MUC_TIEU


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if cau_hinh.AI_GIA:
        print("Đang ở chế độ AI GIẢ. Thêm khóa AI vào .env (và bỏ AI_GIA=1) rồi chạy lại.")
        sys.exit(1)
    sys.exit(0 if cham_diem() >= MUC_TIEU else 1)

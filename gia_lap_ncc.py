"""Nhà cung cấp GIẢ để thử nhanh, không cần điện thoại.

    python gia_lap_ncc.py 2     -> chạy tin mẫu số 2 trong bảng KichBanNCC
    python gia_lap_ncc.py       -> chạy lần lượt cả 9 tin mẫu (bỏ dòng khong_tra_loi)

Không có TELEGRAM_TOKEN thì tin báo chủ quán tự in ra màn hình (chế độ console).
"""
import sys

import luu_tru
from agents import lien_lac_ncc


def _bang_kich_ban():
    df = luu_tru.doc_bang("KichBanNCC")
    return df.to_dict("records")


def _hop_le(r) -> bool:
    nhan = str(r.get("phan_loai_dung", "")).strip()
    tin = str(r.get("tin_nhan_ncc", "")).strip()
    return nhan != "khong_tra_loi" and tin not in ("", "nan")


def tin_mau(stt: int):
    """Trả (ma_ncc, tin_nhan_ncc) của dòng stt trong KichBanNCC."""
    for r in _bang_kich_ban():
        if int(r["stt"]) == int(stt):
            return str(r["ma_ncc"]).strip(), str(r["tin_nhan_ncc"]).strip()
    raise KeyError(f"Không có tin mẫu số {stt} trong KichBanNCC")


def chay_mot(stt: int):
    ma_ncc, tin = tin_mau(stt)
    print(f"\n##### Tin mẫu {stt} · NCC {ma_ncc}\nNCC nhắn: {tin}")
    kq = lien_lac_ncc.xu_ly_tra_loi(None, ma_ncc, tin)
    print("Kết quả:", kq)
    return kq


def main():
    if len(sys.argv) > 1:
        chay_mot(int(sys.argv[1]))
        return
    for r in _bang_kich_ban():
        if _hop_le(r):
            chay_mot(int(r["stt"]))


if __name__ == "__main__":
    main()

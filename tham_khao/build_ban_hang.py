"""Tạo file bán hàng từng ngày, giống file máy tính tiền xuất ra, để tải lên ở Sổ sách, mục Số bán.

    py tham_khao/build_ban_hang.py                              # 14 ngày, 04/07 tới 17/07/2022 + một file giả sử có khách đặt tiệc
    py tham_khao/build_ban_hang.py --tu 2022-08-01 --den 2022-08-07

THẬT:      tổng số cái mỗi món mỗi ngày, lấy từ bảng BanHang (French Bakery Daily Sales, tác giả Matthieu Gimbert, Kaggle
           matthieugimbert/french-bakery-daily-sales; Kaggle ghi "Data files © Original Authors", nên luôn ghi nguồn).
GIẢ ĐỊNH:  giờ bán, số hóa đơn, cách chia số bánh vào từng hóa đơn. Giá bán lấy từ DanhMucMon, cũng là giả định của nhóm.
"""
import argparse
import random
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import cau_hinh

RA = cau_hinh.THU_MUC_GOC / "du_lieu" / "ban_hang_ngay"
TIEC = {"M02": 150, "M03": 100}                                      # giả sử: công ty gần quán đặt tiệc 150 croissant, 100 bánh sô-cô-la
GIO = {6: 2, 7: 8, 8: 13, 9: 13, 10: 13, 11: 12, 12: 6, 13: 3, 14: 3, 15: 5, 16: 7, 17: 8, 18: 5, 19: 2}      # sáng đông, chiều tan làm đông lại
NGUON = ["Tổng số cái của mỗi món trong ngày là SỐ THẬT của một tiệm bánh ở Pháp, tên món đổi sang tiếng Việt.",
         "Nguồn: French Bakery Daily Sales, tác giả Matthieu Gimbert, Kaggle (matthieugimbert/french-bakery-daily-sales). Quyền thuộc về tác giả gốc.",
         "Giờ bán, số hóa đơn, cách chia bánh vào từng hóa đơn là GIẢ ĐỊNH để file giống máy tính tiền. Giá bán cũng là giả định của nhóm."]


def mot_ngay(ngay: date, so_ban: dict, mon: pd.DataFrame, tiec: dict = {}) -> pd.DataFrame:
    """Chia số bán thật của một ngày thành các hóa đơn. Cộng lại luôn đúng bằng số ban đầu. tiec: thêm một hóa đơn lớn lúc 14h30."""
    r = random.Random(ngay.toordinal())                           # cùng ngày thì lần nào chạy cũng ra đúng file đó
    cai = [m for m, q in so_ban.items() for _ in range(q)]
    r.shuffle(cai)
    don = []
    while cai:
        n = r.choices([1, 2, 3, 4, 5], [38, 30, 17, 10, 5])[0]
        don.append(cai[:n])
        cai = cai[n:]
    gio = sorted(datetime.combine(ngay, time(h, r.randrange(60), r.randrange(60))) for h in r.choices(list(GIO), list(GIO.values()), k=len(don)))
    if tiec:
        vt = sum(g < datetime.combine(ngay, time(14, 30)) for g in gio)
        gio.insert(vt, datetime.combine(ngay, time(14, 30)))
        don.insert(vt, [m for m, q in tiec.items() for _ in range(q)])
    dong = []
    for i, (luc, d) in enumerate(zip(gio, don), 1):
        for m in sorted(set(d)):
            q, gia = d.count(m), int(mon.at[m, "gia_ban_vnd"])
            dong.append((f"{ngay:%d/%m/%Y}", f"{luc:%H:%M}", f"HD{ngay:%y%m%d}-{i:03d}", mon.at[m, "ten_mon"], q, gia, q * gia))
    return pd.DataFrame(dong, columns=["Ngày", "Giờ", "Số hóa đơn", "Tên món", "Số lượng", "Đơn giá", "Thành tiền"])


def ghi(tep: Path, d: pd.DataFrame, ghi_chu: list):
    from openpyxl.styles import Font
    with pd.ExcelWriter(tep, engine="openpyxl") as w:
        d.to_excel(w, sheet_name="Bán hàng", index=False)         # app chỉ đọc sheet đầu
        pd.DataFrame({"Ghi chú": ghi_chu}).to_excel(w, sheet_name="Ghi chú", index=False)
        ws = w.sheets["Bán hàng"]
        for c, rong in zip("ABCDEFG", (12, 8, 16, 28, 10, 11, 12)):
            ws.column_dimensions[c].width = rong
        for o in ws[1]:
            o.font = Font(bold=True)
        for hang in ws.iter_rows(min_row=2, min_col=6, max_col=7):
            for o in hang:
                o.number_format = "#,##0"
        ws.freeze_panes = "A2"
        w.sheets["Ghi chú"].column_dimensions["A"].width = 130


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--tu", type=date.fromisoformat, default=date(2022, 7, 4))
    p.add_argument("--den", type=date.fromisoformat, default=date(2022, 7, 17))
    a = p.parse_args()
    x = pd.read_excel(cau_hinh.FILE_EXCEL, sheet_name=["BanHang", "DanhMucMon"])      # đọc sổ gốc, không ghi gì vào đó
    ban, mon = x["BanHang"], x["DanhMucMon"].set_index("ma_mon")
    ban["ngay"] = pd.to_datetime(ban["ngay"]).dt.date
    RA.mkdir(parents=True, exist_ok=True)
    d = a.tu
    while d <= a.den:
        so = ban[ban["ngay"] == d].set_index("ma_mon")["so_luong"].astype(int).to_dict()
        if sum(so.values()):
            ghi(RA / f"ban_hang_{d}.xlsx", mot_ngay(d, so, mon), NGUON)
            print(f"{d:%d/%m/%Y}: {sum(so.values())} cái")
        else:
            print(f"{d:%d/%m/%Y}: tiệm nghỉ hoặc không có số, bỏ qua")
        if d == date(2022, 7, 4):
            ghi(RA / f"thu_khach_dat_tiec_{d}.xlsx", mot_ngay(d, so, mon, TIEC),
                ["CÓ SỐ GIẢ SỬ: số bán thật của ngày này cộng thêm một hóa đơn tiệc 150 croissant và 100 bánh sô-cô-la lúc 14:30, để thử xem đơn tối có đổi theo không.", *NGUON[1:]])
        d += timedelta(days=1)


if __name__ == "__main__":
    main()

"""Chạy ShelfMate trên laptop.

    python chay_local.py --thu     # kiểm tra cài đặt: chạy 1 vòng giả rồi thoát
    python chay_local.py --demo    # bật bot với đơn demo dựng sẵn, chạy trên bản sao (tập bao nhiêu lần cũng sạch)
    python chay_local.py           # bật bot, 21h tự lập đơn, 22h nhắc. Nhắn "chạy ngay" để demo.

Laptop phải bật và có mạng. Lên server thì KHÔNG dùng file này (Mẫn lo 19/12).
"""
import shutil
import sys
import tempfile
from pathlib import Path

import cau_hinh
import vong_21h
from bot.xu_ly import xu_ly_anh, xu_ly_chu, xu_ly_nut
from thong_bao import chay_bot, gui
from vong_21h import chay_vong, nhac_chua_duyet


def dung_ban_sao():
    """Chạy trên bản sao Excel → không để lại đơn rác trong file thật."""
    sao = Path(tempfile.mkdtemp()) / cau_hinh.FILE_EXCEL.name
    shutil.copyfile(cau_hinh.FILE_EXCEL, sao)
    cau_hinh.FILE_EXCEL = sao
    cau_hinh.DANG_DEMO = True


def thu():
    dung_ban_sao()
    print(cau_hinh.tom_tat())
    gui("ShelfMate sẵn sàng ✅")
    don = chay_vong()
    print(f"\nVòng thử xong: {len(don)} dòng đề xuất.")
    print(xu_ly_nut(f"duyet:D{cau_hinh.hom_nay():%Y%m%d}"))
    print(xu_ly_chu("Tuần này đặt bao nhiêu tiền rồi?"))
    if cau_hinh.AI_GIA:
        print("\n(Chưa có khóa Gemini nên AI đang chạy chế độ giả – vẫn OK để bắt đầu.)")
    print("\n>>> CÀI ĐẶT OK. Giờ mở phiếu việc của bạn trên Drive (thư mục 2_Phieu_viec).")


if __name__ == "__main__":
    if "--thu" in sys.argv:
        thu()
    elif cau_hinh.TELEGRAM_CONSOLE:
        print("Chưa có TELEGRAM_TOKEN trong .env → chỉ chạy được chế độ thử: python chay_local.py --thu")
    else:
        if "--demo" in sys.argv:
            dung_ban_sao()
            print("CHẾ ĐỘ DEMO: nhắn 'chạy ngay', 'sang ngày mai' hoặc 'tua tới 14/07'. Tắt rồi bật lại là về từ đầu.")
        print(cau_hinh.tom_tat())
        print("Bot đang chạy. Ctrl+C để tắt.")
        chay_bot(xu_ly_nut, xu_ly_anh, xu_ly_chu,
                 viec_hen_gio=[(cau_hinh.GIO_CHAY, chay_vong),
                               (cau_hinh.GIO_NHAC, nhac_chua_duyet)])

"""Chạy Dashboard + khung chat của chủ quán + bot nhà cung cấp trong MỘT chương trình.

    python chay_web.py           # dữ liệu thật
    python chay_web.py --demo    # chạy trên bản sao Excel, tua ngày được
    python chay_web.py --tiep    # như --demo, nhưng mở tiếp sổ đang dở lần trước (máy tắt đột ngột cũng còn)

Chủ quán chat ngay trên web. Nhà cung cấp nhắn qua Zalo (ZALO_BOT_TOKEN) hoặc Telegram (TELEGRAM_TOKEN).
Đừng chạy cùng lúc với chay_local.py: hai chương trình dùng chung một bot sẽ đá nhau.
"""
import os
import sys
import threading

import cau_hinh
import chay_local
import luu_tru
import so_dang_mo
import thong_bao
import vong_21h
import zalo
from bot.xu_ly import xu_ly_anh, xu_ly_chu, xu_ly_nut


def _hen_gio():
    """Không có Telegram thì tự canh giờ 21h / 22h."""
    import time
    da = set()
    while True:
        gio = cau_hinh.bay_gio()
        for moc, ham in ((cau_hinh.GIO_CHAY, vong_21h.chay_vong), (cau_hinh.GIO_NHAC, vong_21h.nhac_chua_duyet)):
            khoa = (gio.date(), moc)
            if f"{gio:%H:%M}" == moc and khoa not in da:
                da.add(khoa)
                try:
                    ham()
                except Exception as loi:
                    print("⚠️ Việc hẹn giờ lỗi:", loi)
        time.sleep(20)


def _dang_chay() -> bool:
    import socket
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", 8501)) == 0


def main():
    may_minh = cau_hinh.CHE_DO != "server"
    if may_minh and _dang_chay():                       # mở hai lần là hai bên giành một con bot Zalo
        import webbrowser
        print("ShelfMate đang chạy sẵn rồi, mở lại trang web thôi: http://localhost:8501")
        webbrowser.open("http://localhost:8501")
        return
    if "--tiep" in sys.argv and so_dang_mo.mo_tiep():
        print(f"MỞ TIẾP SỔ ĐANG DỞ: ngày {cau_hinh.hom_nay():%d/%m/%Y}. Khung chat trống, sổ thì còn đủ.")
    elif "--demo" in sys.argv or "--tiep" in sys.argv:
        if may_minh:
            so_dang_mo.cat_so_cu()
        chay_local.dung_ban_sao()
        print("CHẾ ĐỘ DEMO: bắt đầu từ tối 03/07/2022, tua ngày được tới 30/09. Tắt rồi bật lại là về từ đầu.")
    thong_bao.CHU_TREN_WEB = True
    os.environ["SHELFMATE_CHAT"] = "1"
    luu_tru.bat_ghi_nen()
    if cau_hinh.DANG_DEMO and may_minh:
        so_dang_mo.bat_canh()
    print(cau_hinh.tom_tat())
    if not cau_hinh.MA_WEB:
        print("⚠️ Chưa đặt MA_WEB trong .env: ai mở được web cũng duyệt được đơn. Chỉ nên dùng trên máy mình.")

    if cau_hinh.TELEGRAM_CONSOLE:
        threading.Thread(target=_hen_gio, daemon=True).start()
    else:
        threading.Thread(target=thong_bao.chay_bot, args=(xu_ly_nut, xu_ly_anh, xu_ly_chu), daemon=True, kwargs={
            "viec_hen_gio": [(cau_hinh.GIO_CHAY, vong_21h.chay_vong), (cau_hinh.GIO_NHAC, vong_21h.nhac_chua_duyet)]}).start()

    zalo.bat_nghe()

    from streamlit.web import bootstrap
    tuy_chon = {"server_fileWatcherType": "none", "browser_gatherUsageStats": False,
                "client_toolbarMode": "minimal",       # ẩn nút Deploy cho khỏi đè khung chat
                "logger_hideWelcomeMessage": True,     # tắt ô quảng cáo "Install skills" của Streamlit, nó đè lên thanh 5 màn
                "server_port": cau_hinh.PORT if cau_hinh.CHE_DO == "server" else 8501,
                "server_headless": cau_hinh.CHE_DO == "server"}
    print(f"Mở web ở: http://localhost:{tuy_chon['server_port']}")
    bootstrap.load_config_options(tuy_chon)
    bootstrap.run(str(cau_hinh.THU_MUC_GOC / "dashboard" / "app.py"), False, [], tuy_chon)


if __name__ == "__main__":
    main()

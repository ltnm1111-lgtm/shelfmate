"""Chạy Dashboard + khung chat của chủ quán + bot nhà cung cấp trong MỘT chương trình.

    python chay_web.py           # dữ liệu thật
    python chay_web.py --demo    # đơn 900kg bột dựng sẵn, chạy trên bản sao Excel

Chủ quán chat ngay trên web. Nhà cung cấp nhắn qua Zalo (ZALO_BOT_TOKEN) hoặc Telegram (TELEGRAM_TOKEN).
Đừng chạy cùng lúc với chay_local.py: hai chương trình dùng chung một bot sẽ đá nhau.
"""
import os
import sys
import threading

import cau_hinh
import chay_local
import luu_tru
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


def main():
    if "--demo" in sys.argv:
        chay_local.dung_ban_sao()
        vong_21h.DON_DEMO = True
        print("CHẾ ĐỘ DEMO: nhắn 'chạy ngay' trong khung chat ra đơn 900kg bột.")
    thong_bao.CHU_TREN_WEB = True
    os.environ["SHELFMATE_CHAT"] = "1"
    luu_tru.bat_ghi_nen()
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
                "server_port": cau_hinh.PORT if cau_hinh.CHE_DO == "server" else 8501,
                "server_headless": cau_hinh.CHE_DO == "server"}
    bootstrap.load_config_options(tuy_chon)
    bootstrap.run(str(cau_hinh.THU_MUC_GOC / "dashboard" / "app.py"), False, [], tuy_chon)


if __name__ == "__main__":
    main()

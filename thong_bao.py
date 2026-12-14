"""Ổ cắm 4/4 – THÔNG BÁO (Telegram). Chỉ file này được nói chuyện với Telegram.

GỬI (dùng được ở bất kỳ đâu, kể cả vòng 21h chạy trên GitHub Actions):
    from thong_bao import gui, gui_anh
    gui("Đơn ngày mai: ...", nut=[[("Duyệt", "duyet:D001"), ("Sửa", "sua:D001"), ("Bỏ", "bo:D001")]])

NHẬN (bot lắng nghe chủ quán – chạy trong chay_local.py hoặc trên Render):
    chay_bot(xu_ly_nut=..., xu_ly_anh=..., xu_ly_chu=..., viec_hen_gio=[...])
    - CHE_DO=local  → polling (bot tự hỏi Telegram liên tục)
    - CHE_DO=server → webhook (Telegram gọi tới WEBHOOK_URL)

Không có TELEGRAM_TOKEN → mọi tin in ra màn hình (chế độ console) để test.
`nut` = list các hàng, mỗi hàng là list (chữ hiện, mã gửi về). Mã ≤ 64 ký tự.
"""
import json

import requests

import cau_hinh
import luu_tru

_API = "https://api.telegram.org/bot{token}/{ham}"


def _ban_phim(nut):
    if not nut:
        return None
    return {"inline_keyboard": [[{"text": chu, "callback_data": ma} for chu, ma in hang]
                                for hang in nut]}


def gui(tin: str, nut=None, chat_id: str = None) -> None:
    """Gửi 1 tin nhắn (kèm nút nếu có) cho chủ quán."""
    chat_id = chat_id or cau_hinh.TELEGRAM_CHAT_ID
    if cau_hinh.TELEGRAM_CONSOLE or not chat_id:
        print("\n" + "=" * 60 + "\n[TIN GỬI CHỦ QUÁN]\n" + tin)
        if nut:
            print("Nút: " + "  ".join(f"[{c}→{m}]" for hang in nut for c, m in hang))
        print("=" * 60)
        return
    du_lieu = {"chat_id": chat_id, "text": tin, "parse_mode": "HTML"}
    if nut:
        du_lieu["reply_markup"] = json.dumps(_ban_phim(nut))
    r = requests.post(_API.format(token=cau_hinh.TELEGRAM_TOKEN, ham="sendMessage"),
                      data=du_lieu, timeout=20)
    if not r.ok:
        luu_tru.ghi_nhat_ky("thong_bao", "gui_LOI", r.text)
        raise RuntimeError(f"Telegram từ chối: {r.text}")


def gui_anh(duong_dan_anh, chu_thich: str = "", chat_id: str = None) -> None:
    chat_id = chat_id or cau_hinh.TELEGRAM_CHAT_ID
    if cau_hinh.TELEGRAM_CONSOLE or not chat_id:
        print(f"[ẢNH GỬI CHỦ QUÁN] {duong_dan_anh} – {chu_thich}")
        return
    with open(duong_dan_anh, "rb") as f:
        requests.post(_API.format(token=cau_hinh.TELEGRAM_TOKEN, ham="sendPhoto"),
                      data={"chat_id": chat_id, "caption": chu_thich},
                      files={"photo": f}, timeout=60).raise_for_status()


def chay_bot(xu_ly_nut, xu_ly_anh, xu_ly_chu, viec_hen_gio=()):
    """Bật bot lắng nghe chủ quán.

    xu_ly_nut(ma: str) -> str|None        : chủ quán bấm nút, trả chữ để trả lời
    xu_ly_anh(anh: bytes) -> str          : chủ quán gửi ảnh hóa đơn
    xu_ly_chu(chu: str) -> str            : chủ quán nhắn chữ
    viec_hen_gio: list (giờ "HH:MM", hàm không tham số) – chạy mỗi ngày theo giờ VN
    Các hàm xử lý viết ở bot/xu_ly.py (bạn Bot Telegram), KHÔNG viết ở đây.
    """
    from datetime import time as gio
    from telegram import Update
    from telegram.ext import (Application, CallbackQueryHandler, CommandHandler,
                              MessageHandler, filters)

    async def _start(update: Update, _):
        await update.message.reply_text(
            f"ShelfMate sẵn sàng cho {cau_hinh.TEN_QUAN}.\n"
            f"Chat ID của bạn: {update.effective_chat.id}\n"
            "(Dán số này vào TELEGRAM_CHAT_ID trong .env)")

    async def _nut(update: Update, _):
        q = update.callback_query
        await q.answer()
        tra_loi = xu_ly_nut(q.data)
        if tra_loi:
            await q.message.reply_text(tra_loi, parse_mode="HTML")

    async def _anh(update: Update, _):
        f = await update.message.photo[-1].get_file()
        anh = bytes(await f.download_as_bytearray())
        await update.message.reply_text("Đang đọc hóa đơn...")
        await update.message.reply_text(xu_ly_anh(anh), parse_mode="HTML")

    async def _chu(update: Update, _):
        await update.message.reply_text(xu_ly_chu(update.message.text), parse_mode="HTML")

    app = Application.builder().token(cau_hinh.TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", _start))
    app.add_handler(CallbackQueryHandler(_nut))
    app.add_handler(MessageHandler(filters.PHOTO, _anh))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, _chu))

    for chuoi_gio, ham in viec_hen_gio:
        h, m = map(int, chuoi_gio.split(":"))
        app.job_queue.run_daily(lambda _ctx, ham=ham: ham(),
                                time=gio(h, m, tzinfo=cau_hinh.MUI_GIO))

    if cau_hinh.CHE_DO == "server":
        app.run_webhook(listen="0.0.0.0", port=cau_hinh.PORT, url_path="telegram",
                        webhook_url=f"{cau_hinh.WEBHOOK_URL.rstrip('/')}/telegram")
    else:
        app.run_polling()

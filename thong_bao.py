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
import asyncio
import json
from contextvars import ContextVar
import re
import threading

import requests

import cau_hinh
import luu_tru
import phong

_API = "https://api.telegram.org/bot{token}/{ham}"


def _ban_phim(nut):
    if not nut:
        return None
    return {"inline_keyboard": [[{"text": chu, "callback_data": ma} for chu, ma in hang]
                                for hang in nut]}


# Chủ quán chat trên web (chay_web.py): tin cho chủ quán vào HOP_THU thay vì Telegram.
CHU_TREN_WEB = False
HOP_THU = phong.DanhSach("hop_thu")           # [{"ai": "bot" | "chu", "tin": HTML, "nut": [[(chữ, mã)]] | None, "anh": JPEG | None}]


NGUOI = ContextVar("nguoi", default="chu")     # đang trả lời ai: "chu" hay "nv". Nhân viên chỉ thấy phần chat của nhân viên, chủ quán thấy hết


def vao_hop_thu(ai: str, tin: str, nut=None, anh: bytes = None) -> None:
    HOP_THU.append({"ai": ai, "tin": tin, "nut": nut, "anh": anh, "vai": NGUOI.get()})
    del HOP_THU[:-200]


def gui(tin: str, nut=None, chat_id: str = None) -> None:
    """Gửi 1 tin nhắn (kèm nút nếu có) cho chủ quán."""
    if CHU_TREN_WEB and not chat_id:
        vao_hop_thu("bot", tin, nut)
        return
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


# ------------------------------------------------------------------ Máy nhà cung cấp
_TIN_NCC = {}          # (chat_id, message_id) -> ma_ncc, để biết NCC đang trả lời tin nào
_NCC_GAN_NHAT = {}     # chat_id -> ma_ncc được gửi tin gần nhất


LY_DO_NCC = ""         # vì sao lần gửi NCC gần nhất không được, viết cho người đọc


def _vi_sao(tra_loi: str) -> str:
    t = tra_loi.lower()
    if "chat not found" in t:
        return "số Chat ID của máy nhà cung cấp sai, hoặc máy đó chưa bấm Start đúng con bot này"
    if "blocked" in t or "deactivated" in t:
        return "máy nhà cung cấp đã chặn bot, mở bot lên bấm Start lại"
    if "unauthorized" in t or "not found" in t:
        return "token Telegram trong file .env không đúng"
    return "Telegram từ chối: " + tra_loi[:120]


def _hong(ma_ncc: str, viec: str, chi_tiet: str, ly_do: str) -> bool:
    global LY_DO_NCC
    LY_DO_NCC = ly_do
    print(f"⚠️ Không gửi được cho {ma_ncc}: {ly_do}")
    luu_tru.ghi_nhat_ky("thong_bao", viec, f"{ma_ncc}: {chi_tiet}")
    return False


def _gui_ncc(ma_ncc: str, tin: str) -> bool:
    """Gửi tin đặt hàng sang máy đóng vai NCC. False = chưa gửi được, lý do nằm ở LY_DO_NCC."""
    global LY_DO_NCC
    LY_DO_NCC = ""
    import zalo
    chat_id = cau_hinh.TELEGRAM_NCC_CHAT_IDS.get(ma_ncc)
    if zalo.bat():                                 # Zalo trước; ai chưa kết nối Zalo thì dùng Telegram nếu có
        z = zalo.danh_ba().get(ma_ncc)
        if z:
            ly_do = zalo.gui(z["chat_id"], tin)
            if ly_do:
                return _hong(ma_ncc, "gui_ncc_LOI", "zalo", ly_do)
            _NCC_GAN_NHAT["zalo:" + z["chat_id"]] = ma_ncc
            return True
        if not chat_id:
            return _hong(ma_ncc, "gui_ncc_THIEU_MAY", "chưa kết nối Zalo",
                         "nhà cung cấp này chưa kết nối Zalo, chị bấm Mời nhà cung cấp giúp em")
    if not chat_id:
        return _hong(ma_ncc, "gui_ncc_THIEU_MAY", "chưa khai máy",
                     "chưa khai số máy của nhà cung cấp này trong file .env")
    if cau_hinh.TELEGRAM_CONSOLE:
        print(f"\n[TIN GỬI {ma_ncc}]\n{tin}")
        _NCC_GAN_NHAT[chat_id] = ma_ncc
        return True
    try:
        r = requests.post(_API.format(token=cau_hinh.TELEGRAM_TOKEN, ham="sendMessage"),
                          data={"chat_id": chat_id, "text": tin}, timeout=20)
    except requests.RequestException as loi:      # chỉ ghi tên lỗi: nội dung lỗi có kèm token
        return _hong(ma_ncc, "gui_ncc_LOI", type(loi).__name__, "mạng tới Telegram bị ngắt, tin có thể đã đi hoặc chưa")
    if not r.ok:
        return _hong(ma_ncc, "gui_ncc_LOI", r.text, _vi_sao(r.text))
    _TIN_NCC[(chat_id, r.json()["result"]["message_id"])] = ma_ncc
    _NCC_GAN_NHAT[chat_id] = ma_ncc
    return True


# Chưa khai máy NCC nào → None, bot sẽ nói thật là "mới ghi sổ, chưa gửi qua điện thoại".
gui_ncc = _gui_ncc if cau_hinh.TELEGRAM_NCC_CHAT_IDS or cau_hinh.ZALO_BOT_TOKEN else None


def _tim_ten_ncc(ma_ncc: str, chu: str):
    """Vị trí (đầu, cuối) của tên NCC trong tin, không kể dấu/hoa thường. Không có → None."""
    from agents.lien_lac_ncc import _bang_ten, _bo_dau, _ten_rut
    ten = _bo_dau(_ten_rut(_bang_ten().get(ma_ncc, ""))).split()
    tu = list(re.finditer(r"\w+", chu))
    for i in range(len(tu) - len(ten) + 1):
        if ten and [_bo_dau(x.group()) for x in tu[i:i + len(ten)]] == ten:
            return tu[i].start(), tu[i + len(ten) - 1].end()
    return None


def doan_ncc(chat_id: str, chu: str, tra_loi_tin=None):
    """1 máy đóng nhiều NCC → đoán NCC nào đang nhắn. Lần lượt:
    trả lời thẳng 1 tin → có ghi tên NCC ("Phú Hưng xác nhận") → có nhắc tên món trong đơn đã gửi → NCC được gửi tin gần nhất."""
    if chat_id.startswith("zalo:"):
        import zalo
        cua_may = [m for m, z in zalo.danh_ba().items() if "zalo:" + z["chat_id"] == chat_id]
    else:
        cua_may = [m for m, c in cau_hinh.TELEGRAM_NCC_CHAT_IDS.items() if c == chat_id]
    if len(cua_may) <= 1:
        return cua_may[0] if cua_may else None
    if (chat_id, tra_loi_tin) in _TIN_NCC:
        return _TIN_NCC[(chat_id, tra_loi_tin)]

    from agents.lien_lac_ncc import _bo_dau
    neu_ten = [m for m in cua_may if _tim_ten_ncc(m, chu)]      # "Phú Hưng xác nhận"
    if len(neu_ten) == 1:
        return neu_ten[0]
    don = luu_tru.doc_bang("DonDeXuat")
    don = don[don["ma_ncc"].isin(cua_may) & (don["trang_thai"] == "da_gui")]
    if not don.empty:
        don = don[don["ngay_lap"].astype(str) == don["ngay_lap"].astype(str).max()]
        # So từng từ CÒN DẤU (để "bơ" không lẫn "bỏ"); nhắn không dấu thì so không dấu
        def tu(s):
            return re.findall(r"\w+", str(s).lower())
        trong_tin = tu(chu)
        if _bo_dau(chu) == " ".join(str(chu).lower().split()):
            def tu(s):
                return re.findall(r"\w+", _bo_dau(s))
        diem = {}
        for d in don.to_dict("records"):
            ten = tu(re.sub(r"\(.*?\)", " ", str(d["ten_nl"])))
            if ten and ten[0] in trong_tin:
                diem[d["ma_ncc"]] = max(diem.get(d["ma_ncc"], 0), sum(t in trong_tin for t in ten))
        cao = [m for m, x in diem.items() if x == max(diem.values())]
        if len(cao) == 1:
            return cao[0]
    if chat_id in _NCC_GAN_NHAT:
        return _NCC_GAN_NHAT[chat_id]
    tin = luu_tru.doc_bang("TinNhanNCC")               # bot vừa khởi động lại: đọc sổ
    tin = tin[(tin["chieu"] == "di") & tin["ma_ncc"].isin(cua_may)]
    return tin.iloc[-1]["ma_ncc"] if not tin.empty else cua_may[0]


def vai(chat_id) -> str:
    """Ai đang nhắn: 'chu' | 'ncc' | 'la'. Chỉ chủ quán mới được bấm Duyệt."""
    chat_id = str(chat_id)
    if not cau_hinh.TELEGRAM_CHAT_ID or chat_id == cau_hinh.TELEGRAM_CHAT_ID:
        return "chu"                                    # chưa điền Chat ID = đang cài đặt
    return "ncc" if chat_id in cau_hinh.TELEGRAM_NCC_CHAT_IDS.values() else "la"


def nhan_tin_ncc(chat_id, chu: str, tra_loi_tin=None) -> None:
    """Tin từ máy NCC → Liên lạc NCC đọc hiểu và báo chủ quán (kèm nút)."""
    from agents import lien_lac_ncc
    from bot.xu_ly import _KHOA
    with _KHOA:                            # chủ quán có thể đang bấm nút trên web cùng lúc
        _nhan_tin_ncc(lien_lac_ncc, chat_id, chu, tra_loi_tin)


def _nhan_tin_ncc(lien_lac_ncc, chat_id, chu, tra_loi_tin):
    ma_ncc = doan_ncc(str(chat_id), chu, tra_loi_tin)
    vt = _tim_ten_ncc(ma_ncc, chu)
    if vt:                                 # bỏ tên tự xưng, chỉ giữ phần nội dung
        chu = (chu[:vt[0]] + chu[vt[1]:]).strip(" :,.-–") or chu
    if lien_lac_ncc._tu_khoa(chu) is None and not cau_hinh.AI_GIA:
        gui("💬 Nhà cung cấp vừa nhắn, em đang đọc…")      # phải hỏi AI, có thể mất vài giây
    lien_lac_ncc.xu_ly_tra_loi(None, ma_ncc, chu)


def chay_bot(xu_ly_nut, xu_ly_anh, xu_ly_chu, viec_hen_gio=()):
    """Bật bot lắng nghe chủ quán.

    xu_ly_nut(ma: str) -> str|None        : chủ quán bấm nút, trả chữ để trả lời
    xu_ly_anh(anh: bytes) -> str          : chủ quán gửi ảnh hóa đơn
    xu_ly_chu(chu: str) -> str            : chủ quán nhắn chữ
    viec_hen_gio: list (giờ "HH:MM", hàm không tham số) – chạy mỗi ngày theo giờ VN
    Các hàm xử lý viết ở bot/xu_ly.py (bạn Bot Telegram), KHÔNG viết ở đây.
    """
    from datetime import time as gio
    from telegram import ReplyKeyboardMarkup, ReplyKeyboardRemove, Update
    from telegram.ext import (Application, CallbackQueryHandler, CommandHandler,
                              MessageHandler, filters)

    from bot.xu_ly import NUT_DAY
    ban_phim = ReplyKeyboardMarkup([NUT_DAY[i:i + 2] for i in range(0, len(NUT_DAY), 2)],
                                   resize_keyboard=True, is_persistent=True)

    luu_tru.bat_ghi_nen()

    async def _tra_loi(tin_nhan, chu):
        if chu:                    # "" = hàm xử lý đã tự gửi tin kèm nút rồi
            await tin_nhan.reply_text(chu, parse_mode="HTML")

    async def _start(update: Update, _):
        chat_id = update.effective_chat.id
        ai = vai(chat_id)
        if ai == "chu" and CHU_TREN_WEB:
            await update.message.reply_text(f"Chat ID của máy này: {chat_id}\nChủ quán đang dùng khung chat trên web.")
            return
        if ai == "ncc":
            await update.message.reply_text("Máy này đóng vai nhà cung cấp. Có đơn em sẽ nhắn ở đây.",
                                            reply_markup=ReplyKeyboardRemove())
        elif ai == "la":
            await update.message.reply_text(f"Chat ID của máy này: {chat_id}\n"
                                            "Muốn đóng vai NCC thì gửi số này cho Mẫn.")
        else:
            await update.message.reply_text(
                f"ShelfMate sẵn sàng cho {cau_hinh.TEN_QUAN}.\nChat ID của bạn: {chat_id}"
                + ("" if cau_hinh.TELEGRAM_CHAT_ID else "\n(Dán số này vào TELEGRAM_CHAT_ID trong .env)"),
                reply_markup=ban_phim)

    async def _nut(update: Update, _):
        q = update.callback_query
        await q.answer()
        if vai(q.message.chat.id) == "chu" and not CHU_TREN_WEB:
            await _tra_loi(q.message, xu_ly_nut(q.data))

    async def _anh(update: Update, _):
        if vai(update.effective_chat.id) != "chu" or CHU_TREN_WEB:
            return
        f = await update.message.photo[-1].get_file()
        anh = bytes(await f.download_as_bytearray())
        await update.message.reply_text("Đang đọc hóa đơn...")
        await _tra_loi(update.message, xu_ly_anh(anh))

    async def _chu(update: Update, _):
        tn, ai = update.message, vai(update.effective_chat.id)
        if ai == "chu" and CHU_TREN_WEB:
            await tn.reply_text("Chủ quán đang dùng khung chat trên web, chị nhắn ở đó giúp em nha.")
            return
        if ai == "chu":
            await _tra_loi(tn, xu_ly_chu(tn.text))
        elif ai == "ncc":
            goc = tn.reply_to_message
            nhan_tin_ncc(tn.chat.id, tn.text, goc.message_id if goc else None)
        else:
            await tn.reply_text("Bot này chỉ phục vụ chủ quán.")

    def _viec(ham):
        async def chay(_ctx):
            ham()
        return chay

    thieu = set(luu_tru.doc_bang("NhaCungCap")["ma_ncc"]) - set(cau_hinh.TELEGRAM_NCC_CHAT_IDS)
    if cau_hinh.TELEGRAM_NCC_CHAT_IDS and thieu:
        print("⚠️ Chưa có máy cho:", ", ".join(sorted(thieu)), "→ điền thêm vào TELEGRAM_NCC_CHAT_IDS")

    app = Application.builder().token(cau_hinh.TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", _start))
    app.add_handler(CallbackQueryHandler(_nut))
    app.add_handler(MessageHandler(filters.PHOTO, _anh))
    app.add_handler(MessageHandler(filters.UpdateType.MESSAGE & filters.TEXT & ~filters.COMMAND, _chu))

    for chuoi_gio, ham in viec_hen_gio:
        h, m = map(int, chuoi_gio.split(":"))
        app.job_queue.run_daily(_viec(ham),
                                time=gio(h, m, tzinfo=cau_hinh.MUI_GIO))

    asyncio.set_event_loop(asyncio.new_event_loop())   # Python 3.14 không tự tạo vòng lặp nữa
    # Chạy ở luồng phụ (chay_web.py): cổng mạng dành cho web, nên bot tự hỏi Telegram, và không đụng tới Ctrl+C
    phu = threading.current_thread() is not threading.main_thread()
    if cau_hinh.CHE_DO == "server" and not phu:
        app.run_webhook(listen="0.0.0.0", port=cau_hinh.PORT, url_path="telegram",
                        webhook_url=f"{cau_hinh.WEBHOOK_URL.rstrip('/')}/telegram")
    else:
        app.run_polling(**({"stop_signals": None} if phu else {}))

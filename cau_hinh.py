"""Ổ cắm 1/4 – CẤU HÌNH. Mọi thứ phụ thuộc máy chạy đều đọc từ đây.

Luật vàng: không file nào khác được tự đọc .env, tự ghi đường dẫn cứng,
hay tự gọi datetime.now() / date.today(). Muốn biết "bây giờ" → cau_hinh.bay_gio().
"""
import os
import sys
from datetime import datetime, date
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

import phong

THU_MUC_GOC = Path(__file__).resolve().parent
load_dotenv(THU_MUC_GOC / ".env")

MUI_GIO = ZoneInfo("Asia/Ho_Chi_Minh")


def _env(ten, mac_dinh=None):
    gia_tri = os.getenv(ten, mac_dinh)
    return gia_tri.strip() if isinstance(gia_tri, str) else gia_tri


# ---- Chuyển local <-> server: chỉ đổi 2 dòng này trong .env ----
LUU_TRU = _env("LUU_TRU", "excel")      # excel | sheet
CHE_DO = _env("CHE_DO", "local")        # local | server

# ---- Dữ liệu ----
FILE_EXCEL = THU_MUC_GOC / _env("FILE_EXCEL", "du_lieu/ShelfMate_DuLieu_QuanAo.xlsx")
GOOGLE_SHEET_ID = _env("GOOGLE_SHEET_ID", "")
GOOGLE_SERVICE_ACCOUNT_JSON = _env("GOOGLE_SERVICE_ACCOUNT_JSON", "")
THU_MUC_MO_HINH = THU_MUC_GOC / "mo_hinh"
THU_MUC_ANH_TEST = THU_MUC_GOC / "du_lieu" / "hoa_don_test"   # 8 ảnh hd01–hd08, đáp án ở bảng BoTestHoaDon

# ---- AI ----
GEMINI_API_KEY = _env("GEMINI_API_KEY", "")
GEMINI_MODEL = _env("GEMINI_MODEL", "gemini-flash-latest")
# Model chính kẹt thì thử model phụ (nhẹ hơn, ít bị quá tải hơn)
GEMINI_MODELS = [m.strip() for m in _env("GEMINI_MODELS", f"{GEMINI_MODEL},gemini-flash-lite-latest").split(",") if m.strip()]
# Nhớ câu trả lời của AI để chạy lại không tốn lượt
AI_NHO = _env("AI_NHO", "1") == "1"
THU_MUC_NHO_AI = THU_MUC_GOC / ".bo_nho_ai"
# Model dự phòng khi model chính quá tải (lỗi 503)
GEMINI_MODEL_DU_PHONG = _env("GEMINI_MODEL_DU_PHONG", "gemini-flash-lite-latest")
GROQ_API_KEY = _env("GROQ_API_KEY", "")
MISTRAL_API_KEY = _env("MISTRAL_API_KEY", "")
MISTRAL_MODEL = _env("MISTRAL_MODEL", "mistral-small-latest")      # đọc được cả ảnh
OPENROUTER_API_KEY = _env("OPENROUTER_API_KEY", "")
OPENROUTER_MODEL = _env("OPENROUTER_MODEL", "openrouter/free")      # danh sách model free hay đổi
GROQ_MODEL = _env("GROQ_MODEL", "llama-3.3-70b-versatile")
GROQ_MODEL_ANH = _env("GROQ_MODEL_ANH", "meta-llama/llama-4-scout-17b-16e-instruct")
# Không có khóa nào → AI trả lời giả để khung vẫn chạy được
AI_GIA = _env("AI_GIA", "0") == "1" or not (GEMINI_API_KEY or GROQ_API_KEY or MISTRAL_API_KEY or OPENROUTER_API_KEY)

# ---- Telegram ----
TELEGRAM_TOKEN = _env("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = _env("TELEGRAM_CHAT_ID", "")   # chat của chủ quán
# Máy đóng vai nhà cung cấp, vd "NCC01:123,NCC02:123,NCC03:456" (1 máy đóng nhiều NCC cũng được)
TELEGRAM_NCC_CHAT_IDS = {}
for _cap in (_env("TELEGRAM_NCC_CHAT_IDS", "") or "").split(","):
    _ma, _, _so_chat = _cap.partition(":")
    if _ma.strip() and _so_chat.strip():
        TELEGRAM_NCC_CHAT_IDS[_ma.strip().upper()] = _so_chat.strip()
ZALO_BOT_TOKEN = _env("ZALO_BOT_TOKEN", "")       # tạo ở Zalo Bot Creator, để trống = không dùng Zalo
ZALO_BOT_LINK = _env("ZALO_BOT_LINK", "")         # link chia sẻ của bot, để đưa vào lời mời NCC
MA_WEB = _env("MA_WEB", "")                       # mã chủ quán nhập để mở khung chat trên web
MA_NHAN_VIEN = _env("MA_NHAN_VIEN", "")           # mã cho nhân viên: nhập số bán, kiểm kho, gửi hóa đơn; không duyệt đơn, không xem tiền
WEBHOOK_URL = _env("WEBHOOK_URL", "")             # chỉ dùng khi CHE_DO=server
PORT = int(_env("PORT", "8080"))
# Không có token → tin nhắn in ra màn hình (chế độ console)
TELEGRAM_CONSOLE = not TELEGRAM_TOKEN

# ---- Nghiệp vụ quán ----
GIO_CHAY = _env("GIO_CHAY", "21:00")
GIO_NHAC = _env("GIO_NHAC", "22:00")
NGAN_SACH_TUAN_VND = int(_env("NGAN_SACH_TUAN_VND", "15000000"))  # dự phòng khi chưa đủ dữ liệu doanh thu
TY_LE_NGAN_SACH = float(_env("TY_LE_NGAN_SACH", "0.30"))  # ngân sách tuần = 30% doanh thu dự kiến (luật 2 Kiểm soát)
TEN_QUAN = _env("TEN_QUAN", "Tiệm bánh Mây")
FILE_EXCEL_GOC = FILE_EXCEL    # sổ gốc, để demo chạy lại từ đầu; FILE_EXCEL thì đổi sang bản sao khi --demo
DANG_DEMO = False       # chay_*.py --demo bật lên: đang chạy trên bản sao Excel, được phép tua ngày
NGAY_GIA_LAP = _env("NGAY_GIA_LAP", "2022-07-03")  # tối 3/7 = điểm bắt đầu 13 tuần test; trống = ngày thật


_toi = sys.modules[__name__]
if phong.NHIEU_NGUOI:                   # bản web nhiều người: ba biến này mỗi khách một giá trị (xem phong.py)
    _toi.__class__ = phong.mo_dun_rieng("FILE_EXCEL", "NGAY_GIA_LAP", "DANG_DEMO")


def bay_gio() -> datetime:
    """Giờ hiện tại theo giờ Việt Nam. Đang giả lập thì lấy ngày của quán, để sổ sách ghi đúng ngày của quán."""
    gio = datetime.now(MUI_GIO)
    if _toi.NGAY_GIA_LAP:
        n = date.fromisoformat(_toi.NGAY_GIA_LAP)
        gio = gio.replace(year=n.year, month=n.month, day=n.day)
    return gio


def hom_nay() -> date:
    """'Hôm nay' của quán. Demo trên dữ liệu 2022 thì lấy NGAY_GIA_LAP."""
    if _toi.NGAY_GIA_LAP:
        return date.fromisoformat(_toi.NGAY_GIA_LAP)
    return bay_gio().date()


def tom_tat() -> str:
    return (f"Lưu trữ: {LUU_TRU} | Chế độ: {CHE_DO} | "
            f"AI: {'GIẢ' if AI_GIA else 'thật'} | "
            f"Telegram: {'console' if TELEGRAM_CONSOLE else 'thật'} | "
            f"Hôm nay của quán: {hom_nay()}")

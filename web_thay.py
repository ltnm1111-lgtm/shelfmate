"""BẢN WEB CHO NGƯỜI NGOÀI BẤM THỬ. Trên trang quản lý web, chọn file chạy chính là file này.

Khác bản trên máy quán (chay_web.py): mỗi trình duyệt một sổ riêng bắt đầu từ tối 3/7/2022, tin cho nhà cung cấp
hiện trong khung chat chứ không gửi Zalo thật, lượt gọi AI có trần. Khóa AI và MA_WEB dán ở phần Secrets của trang quản lý.
Thử trên máy:  py -m streamlit run web_thay.py --server.port 8533
"""
import os
import runpy
import shutil
import sys
import tempfile
from pathlib import Path

GOC = Path(__file__).resolve().parent
sys.path.insert(0, str(GOC))
import streamlit as st  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(line_buffering=True)  # không có dòng này thì chữ in ra nằm lại trong bộ đệm, nhật ký máy chủ trống trơn

try:                                         # Secrets dán trên trang quản lý → biến môi trường, để cau_hinh đọc như .env
    for k, v in st.secrets.items():
        if k in ("GEMINI_API_KEY", "GEMINI_MODELS", "GROQ_API_KEY", "MISTRAL_API_KEY", "OPENROUTER_API_KEY", "MA_WEB", "MA_NHAN_VIEN",
                 "ZALO_BOT_TOKEN_WEB", "ZALO_BOT_LINK", "LUOT_AI_MOI_KHACH", "LUOT_AI_MOI_NGAY", "TOI_DA_PHONG"):
            os.environ.setdefault(k, str(v))
except Exception:                            # không có secrets: chạy thử trên máy, dùng .env
    pass

os.environ.update(SHELFMATE_CHAT="1", SHELFMATE_NHIEU_NGUOI="1", CHE_DO="server", LUU_TRU="excel", NGAY_GIA_LAP="2022-07-03",
                  ZALO_BOT_TOKEN=os.environ.get("ZALO_BOT_TOKEN_WEB", ""), TELEGRAM_TOKEN="", TELEGRAM_CHAT_ID="", TELEGRAM_NCC_CHAT_IDS="")      # không bao giờ dùng bot của máy quán

import cau_hinh  # noqa: E402
import luu_tru  # noqa: E402
import ncc_man_hinh  # noqa: E402
import thong_bao  # noqa: E402
import zalo  # noqa: E402

if cau_hinh.FILE_EXCEL == cau_hinh.FILE_EXCEL_GOC:      # lớp phòng hờ: ngoài mọi phòng thì cũng là bản sao, không phải sổ gốc
    sao = Path(tempfile.mkdtemp()) / cau_hinh.FILE_EXCEL_GOC.name
    shutil.copyfile(cau_hinh.FILE_EXCEL_GOC, sao)
    cau_hinh.FILE_EXCEL = sao
thong_bao.CHU_TREN_WEB, thong_bao.gui_ncc = True, ncc_man_hinh.gui
luu_tru.bat_ghi_nen()


@st.cache_resource(show_spinner=False)
def _nghe_zalo():
    """Muốn khách nối Zalo thật thì tạo MỘT BOT RIÊNG cho web, dán vào Secrets tên ZALO_BOT_TOKEN_WEB. Hai nơi nghe chung một bot sẽ giành tin nhau."""
    zalo.bat_nghe()


_nghe_zalo()
runpy.run_path(str(GOC / "dashboard" / "app.py"), run_name="__main__")

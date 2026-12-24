"""DASHBOARD SHELFMATE – 1 web, 2 mục. Chạy: python -m streamlit run dashboard/app.py

Trang 1 "Chủ quán": giúp chủ quán quyết định duyệt đơn tối nay. Trang 2 "Kết quả & đội agent": cho thầy cô xem kết quả thử nghiệm.
Chỉ ĐỌC dữ liệu; không ghi gì; không gọi AI.
"""
import sys
from pathlib import Path

# Streamlit chạy file từ thư mục dashboard/ → thêm thư mục gốc để import cau_hinh, luu_tru, agents
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import streamlit as st  # noqa: E402

st.set_page_config(page_title="ShelfMate", layout="wide")

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600&family=Playfair+Display:wght@600;700&display=swap');
html, body, .stApp, .stMarkdown, p, li, label, h1, h2, h3, h4, button, input, select, textarea, td, th, summary {
  font-family: 'Be Vietnam Pro', sans-serif;
}
.stApp { background: radial-gradient(900px 420px at 90% -80px, @BOT@ 0%, rgba(246,220,196,0) 70%), @NEN@; color: @CHU@;
         font-variant-numeric: lining-nums tabular-nums; }
header[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 2.2rem; padding-bottom: 0; }
.stMarkdown p { margin: 0; }
[data-testid="stHorizontalBlock"] { gap: 24px; }
.serif { font-family: 'Playfair Display', Georgia, 'Times New Roman', serif; }

/* ---------- đầu trang ---------- */
.hero { display: flex; align-items: center; justify-content: space-between; gap: 20px; overflow: hidden;
        background: linear-gradient(120deg, @KEM@ 0%, @BOT@ 100%); border: 1px solid @VIEN@; border-radius: 28px; padding: 26px 30px; }
.hero-chu { min-width: 0; }
.mat-nho { font-size: 13px; font-weight: 500; letter-spacing: 0.18em; text-transform: uppercase; color: @CARAMEL@; }
.hero-tieu-de { font-family: 'Playfair Display', Georgia, serif; font-size: 40px; font-weight: 700; line-height: 1.1; color: @SOCOLA@; margin: 6px 0 8px; }
.hero-phu { font-size: 16px; line-height: 1.5; color: @CHU@; }
.hero-hinh { display: flex; align-items: flex-end; gap: 10px; flex: none; }
.vom { width: 86px; display: flex; align-items: center; justify-content: center; background: rgba(255,241,223,0.85);
       border: 1px solid @VIEN@; border-radius: 44px 44px 14px 14px; }

/* ---------- tiêu đề phần ---------- */
.muc-tieu { display: flex; align-items: baseline; gap: 12px; margin: 34px 0 14px; }
.muc-so { font-size: 13px; font-weight: 600; letter-spacing: 0.14em; color: @CARAMEL@; }
.muc-ten { font-family: 'Playfair Display', Georgia, serif; font-size: 25px; font-weight: 600; color: @SOCOLA@; line-height: 1.2; }
.muc-dong { flex: 1; height: 1px; background: @VIEN@; align-self: center; min-width: 20px; }
.muc-phu { font-size: 13px; color: @PHU@; }

/* ---------- chữ ---------- */
.tieu-the { font-size: 13px; font-weight: 500; text-transform: uppercase; letter-spacing: 0.08em; color: @PHU@; }
.noi-dung { font-size: 16px; line-height: 1.5; color: @CHU@; }
.chu-thich { font-size: 13px; line-height: 1.5; color: @PHU@; }
.so { font-family: 'Playfair Display', Georgia, serif; font-size: 44px; font-weight: 700; line-height: 1.05; color: @SOCOLA@; }
.so-nho { font-family: 'Playfair Display', Georgia, serif; font-size: 30px; font-weight: 700; line-height: 1.1; color: @SOCOLA@; }
.so-nhan { color: @NHAN@; }
.dam { font-weight: 600; }
.dong-dau { display: flex; align-items: baseline; gap: 10px; flex-wrap: wrap; }

/* ---------- nhãn trạng thái ---------- */
.nhan { display: inline-block; padding: 3px 12px; border-radius: 999px; font-size: 13px; font-weight: 500; white-space: nowrap; }
.nhan-on { background: @ON_NEN@; color: @NHAN@; }
.nhan-de_y { background: @DE_Y_NEN@; color: @DE_Y@; }
.nhan-can_sua { background: @CAN_SUA_NEN@; color: @CAN_SUA@; }
.nhan-trung { background: @LUOI@; color: @PHU@; }
.qd .nhan { background: rgba(255,253,249,0.92); }
.stButton { margin-top: 12px; }

/* ---------- thẻ ---------- */
.the { background: @THE@; border: 1px solid @VIEN@; border-radius: 20px; padding: 20px 22px; }
.the > * + * { margin-top: 10px; }
[class*="st-key-the_"] { background: @THE@; border: 1px solid @VIEN@; border-radius: 20px; padding: 20px 22px; margin-bottom: 8px; }
.luoi-4 { display: grid; grid-template-columns: repeat(4, 1fr); gap: 20px; }
.luoi-2 { display: grid; grid-template-columns: repeat(2, 1fr); gap: 20px; }
.o-icon { display: flex; align-items: center; justify-content: center; border-radius: 16px; flex: none; }
.t-bot { background: @BOT@; } .t-hat_de { background: @HAT_DE@; } .t-hong { background: @HONG@; } .t-kem { background: @KEM@; }
.kpi { display: flex; gap: 14px; align-items: flex-start; }
.kpi-than { min-width: 0; flex: 1; }
.kpi .so { font-size: 36px; }
.kpi-than > * + * { margin-top: 6px; }

/* ---------- quyết định ---------- */
.qd { border-radius: 24px; padding: 24px 26px; border: 1px solid @VIEN@; border-left-width: 8px; }
.qd-on { background: @ON_NEN@; border-left-color: @NHAN@; }
.qd-de_y { background: @DE_Y_NEN@; border-left-color: @DE_Y@; }
.qd-can_sua { background: @CAN_SUA_NEN@; border-left-color: @CAN_SUA@; }
.qd-tieu-de { font-family: 'Playfair Display', Georgia, serif; font-size: 30px; font-weight: 700; line-height: 1.2; color: @SOCOLA@; margin: 10px 0 6px; }
.qd-chips { display: flex; flex-wrap: wrap; gap: 8px; margin: 14px 0 4px; }
.chip-so { display: inline-flex; align-items: center; gap: 8px; background: rgba(255,253,249,0.85); border: 1px solid @VIEN@;
           border-radius: 999px; padding: 5px 14px 5px 6px; font-size: 14px; color: @CHU@; }
.chip-so .o-icon { border-radius: 999px; }
.viec { display: flex; gap: 10px; align-items: flex-start; padding: 7px 0; }
.viec .cham { width: 8px; height: 8px; border-radius: 999px; margin-top: 9px; flex: none; }
.cta { display: inline-block; margin-top: 14px; padding: 8px 18px; border-radius: 999px; background: @SOCOLA@; color: @KEM@; font-size: 15px; font-weight: 500; }

/* ---------- chuỗi logic ---------- */
.chuoi { display: grid; grid-template-columns: repeat(4, 1fr); gap: 22px; }
.buoc { position: relative; }
.buoc > * + * { margin-top: 8px; }
.buoc:not(:last-child)::after { content: "›"; position: absolute; right: -17px; top: 44px; font-size: 26px; color: @DON_GIAN@; }
.buoc-so { font-size: 13px; font-weight: 600; letter-spacing: 0.12em; color: @CARAMEL@; }

/* ---------- hàng nguyên liệu, thanh ---------- */
.hang { display: flex; align-items: center; gap: 14px; padding: 12px 0; border-bottom: 1px solid @LUOI@; }
.hang:last-child { border-bottom: none; }
.hang-than { flex: 1; min-width: 0; }
.hang-than > * + * { margin-top: 5px; }
.hang-ten { font-size: 16px; font-weight: 600; color: @CHU@; }
.thanh { height: 8px; background: @LUOI@; border-radius: 999px; overflow: hidden; }
.thanh > div { height: 100%; border-radius: 999px; }

/* ---------- thước ngân sách ---------- */
.thuoc-khung { position: relative; margin-top: 34px; }
.thuoc-khung > .chu-thich { margin: 10px 0 5px; color: @CHU@; font-size: 14px; }
.thuoc { position: relative; height: 16px; border-radius: 999px; overflow: hidden; display: flex; }
.vung-ok { background: @ON_NEN@; } .vung-de_y { background: @DE_Y_NEN@; } .vung-can_sua { background: @CAN_SUA_NEN@; }
.thuoc-da { position: absolute; left: 0; top: 0; height: 100%; border-radius: 999px; }
.moc { position: absolute; top: -30px; transform: translateX(-50%); font-size: 13px; font-weight: 600; white-space: nowrap; line-height: 1.2; }
.vach { position: absolute; top: -8px; bottom: 0; width: 2px; background: currentColor; opacity: 0.4; z-index: 2; }
.thuoc-chu { display: flex; justify-content: space-between; flex-wrap: wrap; gap: 6px; font-size: 14px; color: @CHU@; margin-top: 14px; }

.st-key-tua_ngay [data-testid="stHorizontalBlock"] { flex-wrap: nowrap; gap: 10px; }
.st-key-tua_ngay [data-testid="stColumn"] { min-width: 0; }
.st-key-tua_ngay .stButton > button { white-space: nowrap; padding: 6px 16px; }
/* ---------- ô ngày đủ dùng ---------- */
.o-ngay { display: inline-flex; gap: 4px; }
.o-ngay > span, .chu-o > span { display: inline-block; min-width: 30px; padding: 4px 0; border-radius: 7px; text-align: center; font-size: 12px; font-weight: 600; box-sizing: border-box; }
.on-du { background: @NHAN@; color: @THE@; } .on-sau { background: @LUOI@; color: @PHU@; } .on-thieu { background: @CAN_SUA@; color: @THE@; }
.chu-o { font-size: 13px; color: @PHU@; margin-top: 12px; line-height: 2.1; } .chu-o > span { margin: 0 4px 0 12px; } .chu-o > span:first-child { margin-left: 0; }
.dong-don { display: grid; grid-template-columns: minmax(0, 1fr) 92px auto; gap: 14px; align-items: center; padding: 10px 0; border-bottom: 1px solid @LUOI@; }
.dong-don:last-of-type { border-bottom: none; }
.dong-don .sl { font-size: 16px; font-weight: 600; text-align: right; color: @SOCOLA@; }

/* ---------- bán 7 ngày + vòm món ---------- */
.cot-7 { display: flex; align-items: flex-end; gap: 10px; height: 150px; }
.cot { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: flex-end; height: 100%; gap: 5px; min-width: 0; }
.cot-gt { font-size: 13px; color: @PHU@; }
.cot-thanh { width: 100%; border-radius: 10px 10px 4px 4px; background: @BOT@; }
.cot-max .cot-thanh { background: @CARAMEL@; }
.cot-max .cot-gt, .cot-max .cot-nhan { color: @SOCOLA@; font-weight: 600; }
.cot-nhan { font-size: 13px; color: @PHU@; }
.dac-biet { display: grid; grid-template-columns: repeat(5, 1fr); gap: 12px; }
.vom-mon { background: @KEM@; border: 1px solid @VIEN@; border-radius: 60px 60px 16px 16px; padding: 20px 8px 14px; text-align: center; }
.vom-mon > * + * { margin-top: 6px; }
.vom-mon .ico { display: flex; justify-content: center; }
.vom-ten { font-size: 14px; font-weight: 600; line-height: 1.3; color: @CHU@; overflow-wrap: anywhere; }
.vom-so { font-family: 'Playfair Display', Georgia, serif; font-size: 20px; font-weight: 700; color: @CARAMEL@; }

/* ---------- bảng gập ---------- */
details.gap { margin-top: 12px; border-top: 1px solid @VIEN@; padding-top: 10px; }
details.gap summary { cursor: pointer; font-size: 15px; font-weight: 600; color: @NHAN@; list-style: none; }
details.gap summary::-webkit-details-marker { display: none; }
details.gap summary::before { content: "＋ "; }
details.gap[open] summary::before { content: "－ "; }
.bang { width: 100%; border-collapse: collapse; margin-top: 8px; }
.bang th { font-size: 13px; font-weight: 500; text-transform: uppercase; letter-spacing: 0.08em; color: @PHU@; text-align: left; padding: 6px 8px 6px 0; border-bottom: 1px solid @VIEN@; }
.bang td { font-size: 16px; text-align: left; vertical-align: top; padding: 9px 8px 9px 0; border-bottom: 1px solid @LUOI@; overflow-wrap: anywhere; }
.bang tr.nhom td { font-size: 13px; font-weight: 600; color: @CARAMEL@; letter-spacing: 0.06em; text-transform: uppercase; padding-top: 16px; border-bottom: 1px solid @VIEN@; }
.bang td .chu-thich { margin-top: 2px; }

/* ---------- phương trình kết luận (trang 2) ---------- */
.pt { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; margin-top: 16px; }
.pt-o { background: rgba(255,253,249,0.9); border: 1px solid @VIEN@; border-radius: 18px; padding: 12px 18px; }
.pt-o .so-nho { margin-top: 2px; }
.pt-toan { font-family: 'Playfair Display', Georgia, serif; font-size: 30px; color: @PHU@; }
.kpi-dau { background: @ON_NEN@; border-color: @NHAN@; }

/* ---------- sơ đồ đội agent ---------- */
.so-do { display: grid; grid-template-columns: 1fr 18px 1fr 18px 1fr 18px 1fr; grid-template-rows: auto 26px auto; align-items: stretch; }
.nut { border-radius: 18px; box-sizing: border-box; min-width: 0; padding: 12px 10px; display: flex; flex-direction: column; gap: 6px; align-items: flex-start; }
.nut-dang { background: @ON_NEN@; border: 2px solid @NHAN@; padding: 11px 9px; }
.nut-xong { background: @THE@; border: 1px solid @VIEN@; }
.nut-chua { background: @KEM@; border: 1px solid @VIEN@; opacity: 0.55; }
.nut-ten { font-size: 13px; font-weight: 600; line-height: 1.35; color: @CHU@; overflow-wrap: anywhere; }
.mui-ten { text-align: center; align-self: center; color: @DON_GIAN@; font-size: 18px; }

/* ---------- chân trang ---------- */
.chan-tr { margin: 44px 0 0; }
.chan-chu { background: @SOCOLA@; color: @KEM@; padding: 6px 28px 34px; font-size: 15px; display: flex; flex-direction: column; gap: 6px; border-radius: 0 0 28px 28px; }
.chan-tieu-de { font-family: 'Playfair Display', Georgia, serif; font-size: 24px; font-weight: 700; color: @BOT@; }

/* ---------- nút, ô chọn, mục gập của Streamlit ---------- */
.stButton > button { background: @SOCOLA@; border: none; border-radius: 999px; color: @KEM@; font-size: 15px; padding: 6px 20px; }
.stButton > button:hover { background: @CARAMEL@; color: @SOCOLA@; }
.stButton > button p { color: inherit; }
[data-testid="stExpander"] details { border: 1px solid @VIEN@; border-radius: 16px; background: @THE@; }
[class*="st-key-the_"] [data-testid="stExpander"] details { border: none; border-top: 1px solid @VIEN@; border-radius: 0; background: transparent; }
[data-testid="stExpander"] summary p { font-size: 16px; }

/* ---------- màn hình hẹp (điện thoại) ---------- */
@media (max-width: 900px) {
  .luoi-4 { grid-template-columns: repeat(2, 1fr); }
  .chuoi { grid-template-columns: repeat(2, 1fr); row-gap: 18px; }
  .buoc:nth-child(2)::after, .buoc:nth-child(4)::after { display: none; }
  .buoc:nth-child(1)::after, .buoc:nth-child(3)::after { right: -15px; }
  .dac-biet { grid-template-columns: repeat(3, 1fr); }
}
@media (max-width: 560px) {
  .hero { padding: 20px 18px; flex-direction: column; align-items: flex-start; gap: 14px; }
  .hero-tieu-de { font-size: 32px; }
  .hero-hinh { gap: 8px; align-items: flex-end; }
  .vom { width: 58px; height: 74px !important; border-radius: 29px 29px 12px 12px; }
  .vom svg { width: 36px; height: 36px; }
  .qd { padding: 20px 18px; }
  .qd-tieu-de { font-size: 25px; }
  .so { font-size: 36px; }
  .luoi-2 { grid-template-columns: 1fr; }
  .dac-biet { grid-template-columns: repeat(2, 1fr); }
  .cot-7 { gap: 5px; }
  .cot-gt { font-size: 11px; }
  .muc-ten { font-size: 21px; }
  .luoi-4 { grid-template-columns: 1fr; }
  .luoi-4 > * { min-width: 0; }
  .so-do { grid-template-columns: 1fr 1fr; grid-template-rows: none; gap: 10px; }
  .so-do .nut { grid-column: auto !important; grid-row: auto !important; }
  .so-do .mui-ten { display: none; }
  .hang { flex-wrap: wrap; }
  .st-key-tua_ngay [data-testid="stHorizontalBlock"] { flex-wrap: wrap; }
  .dong-don { grid-template-columns: minmax(0, 1fr) auto; } .dong-don .o-ngay { grid-column: 1 / -1; }
  .hang > div:last-child { flex-basis: 100%; padding-left: 70px; }
  .muc-tieu { flex-wrap: wrap; row-gap: 2px; }
  .muc-dong { display: none; }
  .muc-phu { width: 100%; }
  .chan-tr { margin: 36px 0 0; }
}
</style>
"""

# Mỗi mã @TÊN@ trong CSS lấy từ bảng màu chung (chung.MAU); 4 màu chính của bảng này đọc từ .streamlit/config.toml
import chung  # noqa: E402

for _tu, _khoa in {"@NEN@": "nen", "@CHU@": "chu", "@PHU@": "phu", "@NHAN@": "shelf", "@ON_NEN@": "on_nen",
                   "@DE_Y_NEN@": "de_y_nen", "@DE_Y@": "de_y", "@CAN_SUA_NEN@": "can_sua_nen", "@CAN_SUA@": "can_sua",
                   "@THE@": "the", "@VIEN@": "vien", "@LUOI@": "luoi", "@DON_GIAN@": "don_gian", "@SOCOLA@": "socola",
                   "@CARAMEL@": "caramel", "@BOT@": "bot", "@HONG@": "hong", "@HAT_DE@": "hat_de", "@KEM@": "kem"}.items():
    CSS = CSS.replace(_tu, chung.MAU[_khoa])
st.markdown(CSS, unsafe_allow_html=True)

import trang_chu_quan  # noqa: E402
import trang_ket_qua   # noqa: E402

TRANG = [
    st.Page(trang_chu_quan.hien_thi, title="Chủ quán", url_path="chu-quan", default=True),
    st.Page(trang_ket_qua.hien_thi, title="Kết quả & đội agent", url_path="ket-qua"),
]
try:
    dieu_huong = st.navigation(TRANG, position="top")
except TypeError:      # Streamlit cũ chưa có position="top": vẫn chạy được (thanh bên) – nâng cấp để có thanh trên cùng
    dieu_huong = st.navigation(TRANG)
    st.sidebar.caption("Để thanh điều hướng nằm trên cùng, chạy: pip install --upgrade streamlit")
dieu_huong.run()

import khung_chat  # noqa: E402
khung_chat.hien()

"""DASHBOARD SHELFMATE – 1 web, 4 mục. Chạy: python -m streamlit run dashboard/app.py

"Vào tiệm": tiệm 3D diễn đúng việc của đội agent, bấm vào ai thì tới mục đó ở trang Chủ quán. "Chủ quán": duyệt đơn tối nay trong vài giây.
"Sổ sách": in phiếu, nhập số bán, kiểm kho, công nợ. "Kết quả chạy thử": bằng chứng và giả định. Trang nào cũng không gọi AI.
"""
import os
import sys
from pathlib import Path

# Streamlit chạy file từ thư mục dashboard/ → thêm thư mục gốc để import cau_hinh, luu_tru, agents
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import streamlit as st  # noqa: E402

st.set_page_config(page_title="ShelfMate", page_icon=str(Path(__file__).resolve().parent.parent / "anh" / "logo.png"), layout="wide")

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600&family=Playfair+Display:wght@600;700&display=swap');
html, body, .stApp, .stMarkdown, p, li, label, h1, h2, h3, h4, button, input, select, textarea, td, th, summary {
  font-family: 'Be Vietnam Pro', 'Segoe UI', sans-serif;
}
[data-testid="stMarkdownContainer"] { font-family: 'Be Vietnam Pro', 'Segoe UI', sans-serif !important; }
.stApp { background: radial-gradient(900px 420px at 90% -80px, @BOT@ 0%, rgba(246,220,196,0) 70%), @NEN@; color: @CHU@;
         font-variant-numeric: lining-nums tabular-nums; }
header[data-testid="stHeader"] { background: radial-gradient(900px 420px at 90% -80px, @BOT@ 0%, rgba(246,220,196,0) 70%), @NEN@; }
.block-container { padding: 2.2rem 1rem 0; }
/* chữ đứng riêng ngay trên ô nhập hay nút: Streamlit kéo ô dưới lên 1rem, bỏ đi cho dễ thở */
[data-testid="stMarkdownContainer"]:has(> .chu-thich), [data-testid="stMarkdownContainer"]:has(> .nhac), [data-testid="stMarkdownContainer"]:has(> .tieu-the:last-child) { margin-bottom: 0; }
.stMarkdown p { margin: 0; }
[data-testid="stHorizontalBlock"] { gap: 24px; }
.serif { font-family: 'Playfair Display', Georgia, 'Times New Roman', serif; }

/* ---------- đầu trang ---------- */
.hero { display: flex; align-items: center; justify-content: space-between; gap: 20px; overflow: hidden;
        background: linear-gradient(120deg, @KEM@ 0%, @BOT@ 100%); border: 1px solid @VIEN@; border-radius: 24px; padding: 12px 26px; }
.hero-chu { min-width: 0; }
.mat-nho { font-size: 14px; font-weight: 500; letter-spacing: 0.18em; text-transform: uppercase; color: @DE_Y@; }
.hero-tieu-de { font-family: 'Playfair Display', Georgia, serif; font-size: 32px; font-weight: 700; line-height: 1.15; color: @SOCOLA@; margin: 2px 0 4px; }
.hero-phu { font-size: 16px; line-height: 1.5; color: @CHU@; }
.hero-hinh { display: flex; align-items: flex-end; gap: 10px; flex: none; }
.vom { width: 66px; display: flex; align-items: center; justify-content: center; background: rgba(255,241,223,0.85);
       border: 1px solid @VIEN@; border-radius: 44px 44px 14px 14px; }

/* ---------- thanh lối tắt (trang Chủ quán) ---------- */
/* 60px = chiều cao thanh menu trên cùng, nó nằm đè và nuốt cú bấm nên thanh này dừng ngay dưới */
[data-testid="stLayoutWrapper"]:has(> .st-key-loi_tat) { position: sticky; top: 60px; z-index: 50; margin-bottom: 14px; background: @NEN@; }
.loi-tat { display: flex; gap: 6px; overflow-x: auto; scrollbar-width: none; background: @THE@; border: 1px solid @VIEN@; border-radius: 999px;
           padding: 6px; box-shadow: 0 6px 18px rgba(74,44,33,0.08); scroll-target-group: auto; }
.loi-tat::-webkit-scrollbar { display: none; }
.stMarkdown .loi-tat a { flex: 1 0 auto; text-align: center; white-space: nowrap; padding: 8px 12px; border-radius: 999px; font-size: 15px; font-weight: 500;
             color: @SOCOLA@; text-decoration: none; }
.stMarkdown .loi-tat a:hover, .stMarkdown .loi-tat a:focus-visible { background: @BOT@; }
.stMarkdown .loi-tat a:target-current { background: @SOCOLA@; color: @KEM@; }
.muc-tieu[id], .qd[id] { scroll-margin-top: 136px; }

/* ---------- tiêu đề phần ---------- */
.muc-tieu { display: flex; align-items: baseline; gap: 12px; margin: 34px 0 14px; }
.muc-so { font-size: 14px; font-weight: 600; letter-spacing: 0.14em; color: @DE_Y@; }
.muc-ten { font-family: 'Playfair Display', Georgia, serif; font-size: 25px; font-weight: 600; color: @SOCOLA@; line-height: 1.2; }
.muc-dong { flex: 1; height: 1px; background: @VIEN@; align-self: center; min-width: 20px; }
.muc-phu { font-size: 15px; color: @PHU@; }

/* ---------- chữ ---------- */
.tieu-the { font-size: 14px; font-weight: 500; text-transform: uppercase; letter-spacing: 0.08em; color: @PHU@; }
.noi-dung { font-size: 16px; line-height: 1.5; color: @CHU@; }
.chu-thich { font-size: 15px; line-height: 1.5; color: @PHU@; }
.so { font-family: 'Playfair Display', Georgia, serif; font-size: 44px; font-weight: 700; line-height: 1.05; color: @SOCOLA@; }
.so-nho { font-family: 'Playfair Display', Georgia, serif; font-size: 30px; font-weight: 700; line-height: 1.1; color: @SOCOLA@; }
.so-nhan { color: @NHAN@; }
.dam { font-weight: 600; }
.dong-dau { display: flex; align-items: baseline; gap: 10px; flex-wrap: wrap; }

/* ---------- nhãn trạng thái ---------- */
.nhan { display: inline-block; padding: 3px 12px; border-radius: 999px; font-size: 15px; font-weight: 500; white-space: nowrap; }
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
.qd { border-radius: 20px; padding: 24px 26px; border: 1px solid @VIEN@; }
.qd-on { background: @ON_NEN@; border-color: rgba(94,128,71,.35); }
.qd-de_y { background: @DE_Y_NEN@; border-color: rgba(193,113,30,.35); }
.qd-can_sua { background: @CAN_SUA_NEN@; border-color: rgba(176,58,46,.35); }
.qd-tieu-de { font-family: 'Playfair Display', Georgia, serif; font-size: 30px; font-weight: 700; line-height: 1.2; color: @SOCOLA@; margin: 10px 0 6px; }
.qd-chips { display: flex; flex-wrap: wrap; gap: 8px; margin: 14px 0 4px; }
.chip-so { display: inline-flex; align-items: center; gap: 8px; background: rgba(255,253,249,0.85); border: 1px solid @VIEN@;
           border-radius: 999px; padding: 5px 14px 5px 6px; font-size: 15px; color: @CHU@; }
.chip-so .o-icon { border-radius: 999px; }
.viec { display: flex; gap: 10px; align-items: flex-start; padding: 7px 0; }
.viec .cham { width: 8px; height: 8px; border-radius: 999px; margin-top: 9px; flex: none; }
.cta { margin-top: 14px; font-size: 15px; font-weight: 500; color: @SOCOLA@; }
.qd-dau { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.st-key-mo_chat { margin-top: -4px; } .st-key-mo_chat button { font-size: 17px; padding: 10px 26px; }

/* ---------- hành trình đơn ---------- */
[class*="st-key-hd_"] { background: @THE@; border: 1px solid @VIEN@; border-radius: 20px; padding: 18px 22px; margin-bottom: 14px; gap: 10px; }
[class*="st-key-hd_"] .stButton { margin-top: 12px; }
.hd-dau { display: flex; justify-content: space-between; align-items: baseline; gap: 6px 14px; flex-wrap: wrap; }
.hd-ten { font-size: 18px; font-weight: 600; color: @SOCOLA@; }
.hd-tien { font-family: 'Playfair Display', Georgia, serif; font-size: 22px; font-weight: 700; color: @SOCOLA@; white-space: nowrap; }
.hd-buoc { display: grid; grid-template-columns: repeat(auto-fit, minmax(0, 1fr)); grid-auto-flow: column; margin: 14px 0 8px; }
.hb { position: relative; text-align: center; font-size: 15px; line-height: 1.35; color: @PHU@; padding: 0 4px; }
.hb i { display: flex; align-items: center; justify-content: center; width: 26px; height: 26px; margin: 0 auto 6px; border-radius: 50%; font-style: normal; font-size: 13px; font-weight: 700; background: @LUOI@; color: @PHU@; position: relative; z-index: 1; }
.hb:not(:first-child)::before { content: ""; position: absolute; left: -50%; right: 50%; top: 12px; height: 2px; background: @VIEN@; }
.hb-xong i { background: @NHAN@; color: @THE@; } .hb-xong { color: @CHU@; } .hb-xong:not(:first-child)::before { background: @NHAN@; }
.hb-dang i { background: @DE_Y@; color: @THE@; } .hb-dang { color: @SOCOLA@; font-weight: 600; }
.hb-loi i { background: @CAN_SUA@; color: @THE@; } .hb-loi { color: @CAN_SUA@; font-weight: 600; }
.hm { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 2px 16px; padding: 10px 0; border-top: 1px solid @LUOI@; align-items: baseline; }
.hm .sl { font-size: 16px; font-weight: 600; color: @SOCOLA@; text-align: right; white-space: nowrap; }
.hm-y { color: @DE_Y@; } .hm-loi { color: @CAN_SUA@; }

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
.thuoc-khung > .chu-thich { margin: 10px 0 5px; color: @CHU@; font-size: 15px; }
.thuoc { position: relative; height: 16px; border-radius: 999px; overflow: hidden; display: flex; }
.vung-ok { background: @ON_NEN@; } .vung-de_y { background: @DE_Y_NEN@; } .vung-can_sua { background: @CAN_SUA_NEN@; }
.thuoc-da { position: absolute; left: 0; top: 0; height: 100%; border-radius: 999px; }
.moc { position: absolute; top: -30px; transform: translateX(-50%); font-size: 15px; font-weight: 600; white-space: nowrap; line-height: 1.2; }
.vach { position: absolute; top: -8px; bottom: 0; width: 2px; background: currentColor; opacity: 0.4; z-index: 2; }
.thuoc-chu { display: flex; justify-content: space-between; flex-wrap: wrap; gap: 6px; font-size: 15px; color: @CHU@; margin-top: 14px; }

[data-testid="stHorizontalBlock"].st-key-tua_ngay, .st-key-tua_ngay { margin: 14px 0 0; flex-wrap: wrap; gap: 10px; }
.st-key-cho_viec { margin-top: 18vh; } .st-key-tua_ngay .stButton { margin-top: 0; } .st-key-tua_ngay button { white-space: nowrap; }
.cach-nho2 { margin-top: 18px; }
.st-key-the_phieu_mau { margin-top: 14px; gap: 12px; } .st-key-the_phieu_mau .chu-thich { margin-bottom: 2px; }
/* ---------- ô ngày đủ dùng ---------- */
.o-ngay { display: inline-flex; gap: 4px; }
.o-ngay > span, .chu-o > span { display: inline-block; min-width: 30px; padding: 4px 0; border-radius: 7px; text-align: center; font-size: 14px; font-weight: 600; box-sizing: border-box; }
.on-du { background: @NHAN@; color: @THE@; } .on-sau { background: @LUOI@; color: @PHU@; } .on-thieu { background: @CAN_SUA@; color: @THE@; }
.chu-o { font-size: 15px; color: @PHU@; margin-top: 12px; line-height: 2.1; } .chu-o > span { margin: 0 4px 0 12px; } .chu-o > span:first-child { margin-left: 0; }
.dong-don { display: grid; grid-template-columns: minmax(0, 1fr) 92px auto; gap: 14px; align-items: center; padding: 10px 0; border-bottom: 1px solid @LUOI@; }
.dong-don:last-of-type { border-bottom: none; }
.dong-don .sl { font-size: 16px; font-weight: 600; text-align: right; color: @SOCOLA@; }

/* ---------- bán 7 ngày + vòm món ---------- */
.cot-7 { display: flex; align-items: flex-end; gap: 10px; height: 150px; }
.cot { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: flex-end; height: 100%; gap: 5px; min-width: 0; }
.cot-gt { font-size: 15px; color: @PHU@; }
.cot-thanh { width: 100%; border-radius: 10px 10px 4px 4px; background: @BOT@; }
.cot-max .cot-thanh { background: @CARAMEL@; }
.cot-max .cot-gt, .cot-max .cot-nhan { color: @SOCOLA@; font-weight: 600; }
.cot-nhan { font-size: 15px; color: @PHU@; }
.dac-biet { display: grid; grid-template-columns: repeat(5, 1fr); gap: 12px; }
.vom-mon { background: @KEM@; border: 1px solid @VIEN@; border-radius: 60px 60px 16px 16px; padding: 20px 8px 14px; text-align: center; }
.vom-mon > * + * { margin-top: 6px; }
.vom-mon .ico { display: flex; justify-content: center; }
.vom-ten { font-size: 15px; font-weight: 600; line-height: 1.3; color: @CHU@; overflow-wrap: anywhere; }
.vom-so { font-family: 'Playfair Display', Georgia, serif; font-size: 20px; font-weight: 700; color: @DE_Y@; }

/* ---------- bảng gập ---------- */
details.gap { margin-top: 12px; border-top: 1px solid @VIEN@; padding-top: 10px; }
details.gap summary { cursor: pointer; font-size: 15px; font-weight: 600; color: @NHAN@; list-style: none; }
details.gap summary::-webkit-details-marker { display: none; }
details.gap summary::before { content: "＋ "; }
details.gap[open] summary::before { content: "－ "; }
.bang { width: 100%; border-collapse: collapse; margin-top: 8px; }
.bang th { font-size: 14px; font-weight: 500; text-transform: uppercase; letter-spacing: 0.08em; color: @PHU@; text-align: left; padding: 6px 8px 6px 0; border-bottom: 1px solid @VIEN@; }
.bang td { font-size: 16px; text-align: left; vertical-align: top; padding: 9px 8px 9px 0; border-bottom: 1px solid @LUOI@; overflow-wrap: anywhere; }
.stMarkdown .bang th, .stMarkdown .bang td { border-left: none; border-right: none; border-top: none; }
.bang tr.nhom td { font-size: 14px; font-weight: 600; color: @DE_Y@; letter-spacing: 0.06em; text-transform: uppercase; padding-top: 16px; border-bottom: 1px solid @VIEN@; }
.bang td .chu-thich { margin-top: 2px; }
.bang th.cot-so, .bang td.cot-so { text-align: right; padding-right: 22px; white-space: nowrap; } .bang .cot-so:last-child { padding-right: 0; }

/* ---------- phương trình kết luận (trang 2) ---------- */
.pt { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; margin-top: 16px; }
.pt-o { background: rgba(255,253,249,0.9); border: 1px solid @VIEN@; border-radius: 18px; padding: 12px 18px; }
.pt-o .so-nho { margin-top: 2px; }
.pt-toan { font-family: 'Playfair Display', Georgia, serif; font-size: 30px; color: @PHU@; }
.kpi-dau { background: @ON_NEN@; border-color: @NHAN@; }

/* ---------- trang mở đầu và trang Kết quả chạy thử ---------- */
.td-ten { font-size: 18px; } .td-so { display: flex; align-items: baseline; gap: 12px; font-family: 'Playfair Display', Georgia, serif; font-weight: 700; color: @SOCOLA@; font-size: 34px; line-height: 1.1; }
.td-so s { font-size: 22px; font-weight: 600; color: @PHU@; }
.loi { font-family: 'Playfair Display', Georgia, serif; font-size: 42px; font-weight: 700; line-height: 1.18; color: @SOCOLA@; text-align: center; max-width: 900px; margin: 26px auto 0; text-wrap: balance; }
.loi-phu { font-size: 18px; line-height: 1.5; color: @PHU@; text-align: center; max-width: 720px; margin: 12px auto 0; text-wrap: balance; }
.td-loi { font-size: 34px; margin-top: 4px; max-width: 1000px; } .td-phu { margin-top: 6px; font-size: 16.5px; max-width: 1000px; }
.can-giua { text-align: center; margin: 14px 0; }
.ba-o.hai { grid-template-columns: repeat(2, 1fr) !important; }
.ba-o { display: grid; grid-template-columns: repeat(3, 1fr); gap: 20px; margin: 18px 0; }
.nhac { background: @KEM@; border-radius: 18px; padding: 18px 22px; font-size: 16px; line-height: 1.6; color: @CHU@; margin: 4px 0; }
.nam-o { display: grid; grid-template-columns: repeat(5, 1fr); gap: 14px; margin: 12px 0 18px; }
.bo { background: @THE@; border: 1px solid @VIEN@; border-radius: 18px; padding: 16px; transition: opacity .3s; min-width: 0; }
.bo > * + * { margin-top: 8px; }
.bo-so { font-family: 'Playfair Display', Georgia, serif; font-size: 25px; font-weight: 700; line-height: 1.15; color: @SOCOLA@; }
.ss { display: grid; grid-template-columns: 250px minmax(0, 1fr); gap: 24px; align-items: center; padding: 16px 0; border-bottom: 1px solid @LUOI@; }
.the > .ss:last-child { border-bottom: none; } .the > .ss + .ss { margin-top: 0; }
.ss-hang { display: grid; grid-template-columns: 112px minmax(0, 1fr) 104px; gap: 12px; align-items: center; margin: 5px 0; }
.ss-ai { font-size: 15px; color: @PHU@; } .ss-ray { height: 20px; }
.ss-thanh { height: 100%; border-radius: 6px; } .ss-sf { background: @NHAN@; } .ss-dg { background: @DON_GIAN@; }
.ss-so { font-size: 17px; font-weight: 600; white-space: nowrap; } .ss-sf-chu { color: @NHAN@; } .ss-dg-chu { color: @PHU@; }
.that { display: grid; grid-template-columns: 96px minmax(0, 1fr); gap: 14px; padding: 12px 0; border-bottom: 1px solid @LUOI@; } .that:last-child { border-bottom: none; } .the > .that + .that { margin-top: 0; }
.cach { margin-top: 28px; }
.cach-nho { margin-top: 14px; }

/* ---------- chân trang ---------- */
.chan-tr { margin: 44px 0 0; }
.chan-chu { background: @SOCOLA@; color: @KEM@; padding: 6px 28px 34px; font-size: 15px; display: flex; flex-direction: column; gap: 6px; border-radius: 0 0 28px 28px; }
.chan-tieu-de { font-family: 'Playfair Display', Georgia, serif; font-size: 24px; font-weight: 700; color: @BOT@; }

/* ---------- nút, ô chọn, mục gập của Streamlit ---------- */
/* một kiểu nút cho cả web: chính = nền socola, phụ = viền. Mỗi chỗ chỉ một nút chính. */
.stButton button, .stDownloadButton button, .stFormSubmitButton button, .stPopover button { border-radius: 12px; font-size: 15px; font-weight: 500; min-height: 42px; padding: 6px 16px; transition: background .15s, border-color .15s; }
[data-testid$="utton-secondary"], [data-testid$="utton-secondaryFormSubmit"], .stPopover button { background: @THE@; color: @SOCOLA@; border: 1px solid @DON_GIAN@; }
[data-testid$="utton-secondary"]:hover, .stPopover button:hover { background: @BOT@; border-color: @CARAMEL@; color: @SOCOLA@; }
[data-testid$="utton-primary"], [data-testid$="utton-primaryFormSubmit"] { background: @SOCOLA@; color: @KEM@; border: 1px solid @SOCOLA@; }
[data-testid$="utton-primary"]:hover, [data-testid$="utton-primaryFormSubmit"]:hover { background: #6a4234; border-color: #6a4234; color: @KEM@; }
.stButton button:focus-visible, .stDownloadButton button:focus-visible, .stFormSubmitButton button:focus-visible, .stPopover button:focus-visible { outline: 3px solid @CARAMEL@; outline-offset: 2px; }
.stButton button:disabled { background: @LUOI@; border-color: @VIEN@; color: @PHU@; }
.stButton button p, .stDownloadButton button p, .stFormSubmitButton button p, .stPopover button p { color: inherit; }
[data-testid="stWidgetLabel"] p { font-size: 15px; font-weight: 500; }
.stDateInput input, .stTextInput input, .stNumberInput input, .stSelectbox [data-baseweb="select"] { font-size: 16px; font-variant-numeric: tabular-nums; }
/* ô thả file: Streamlit chỉ có chữ tiếng Anh nên thay bằng tiếng Việt */
[data-testid="stFileUploaderDropzone"] { background: @KEM@; border: 2px dashed @O_NHAP@; border-radius: 16px; padding: 18px 20px; }
[data-testid="stFileUploaderDropzone"] button p, [data-testid="stFileUploaderDropzoneInstructions"] span { font-size: 0 !important; }
[data-testid="stFileUploaderDropzone"] button p::after { content: "Chọn file"; font-size: 15px; }
[data-testid="stFileUploaderDropzoneInstructions"] span::after { content: "hoặc kéo thả file Excel, CSV vào đây"; font-size: 15px; color: @PHU@; }
/* ô nhập phải có viền mới biết là bấm được */
[data-testid="stNumberInputContainer"], [data-testid="stTextInputRootElement"], [data-testid="stDateInputField"], .stSelectbox [role="group"] { border: 1px solid @O_NHAP@ !important; border-radius: 12px !important; background: @THE@; }
[data-testid="stNumberInputContainer"]:focus-within, [data-testid="stTextInputRootElement"]:focus-within, [data-testid="stDateInputField"]:focus-within, .stSelectbox [role="group"]:focus-within { border-color: @SOCOLA@ !important; box-shadow: 0 0 0 1px @SOCOLA@; }
.stSelectbox input, [data-testid="stDateInputField"] [role="spinbutton"] { font-size: 16px; }
/* thanh chọn mục: mục đang mở nền socola như thanh lối tắt; thanh con bên dưới dùng nền nhạt hơn */
[role="radiogroup"] button[data-variant="segmented_control"] { min-height: 40px; padding: 6px 15px; }
[role="radiogroup"] button[data-variant="segmented_control"] p { font-size: 15px; }
[role="radiogroup"] button[data-variant="segmented_control"][data-selected="true"] { background: @BOT@; border-color: @DE_Y@; color: @SOCOLA@; font-weight: 600; }
.st-key-viec_so [role="radiogroup"] button[data-selected="true"] { background: @SOCOLA@; border-color: @SOCOLA@; color: @KEM@; }
[role="radiogroup"] button p { color: inherit; }
[data-testid="stDialog"] { background: rgba(62,42,33,.45) !important; }
[data-testid="stDialog"] h2 p { font-family: 'Playfair Display', Georgia, serif; font-size: 25px; font-weight: 700; color: @SOCOLA@; }
[data-testid="stExpander"] details { border: 1px solid @VIEN@; border-radius: 16px; background: @THE@; }
[class*="st-key-the_"] [data-testid="stExpander"] details { border: none; border-top: 1px solid @VIEN@; border-radius: 0; background: transparent; }
[data-testid="stExpander"] summary p { font-size: 16px; }

/* ---------- màn hình hẹp (điện thoại) ---------- */
@media (max-width: 900px) {
  .luoi-4 { grid-template-columns: repeat(2, 1fr); }
  .dac-biet { grid-template-columns: repeat(3, 1fr); }
}
/* ---------- ngày mai làm bánh gì, bảng cả tuần, kho đã cập nhật ---------- */
.lam-luoi { display: grid; grid-template-columns: 1fr 1fr; gap: 0 28px; }
.lam { display: flex; align-items: center; gap: 12px; padding: 11px 0; border-top: 1px solid @LUOI@; }
.lam-so { font-family: 'Playfair Display', Georgia, serif; font-size: 28px; font-weight: 700; color: @SOCOLA@; white-space: nowrap; }
.lam-so span { font-family: 'Be Vietnam Pro', sans-serif; font-size: 15px; font-weight: 400; color: @PHU@; }
.stMarkdown table.lich-me { width: 100%; border-collapse: separate; border-spacing: 3px; margin-top: 10px; font-size: 15px; }
.stMarkdown .lich-me th, .stMarkdown .lich-me td { border: none; padding: 7px 6px; text-align: center; white-space: nowrap; }
.stMarkdown .lich-me td { border-radius: 7px; }
.stMarkdown .lich-me thead th { font-size: 15px; font-weight: 600; color: @SOCOLA@; line-height: 1.3; } .lich-me thead span { font-weight: 400; color: @PHU@; font-size: 14px; }
.stMarkdown .lich-me th:first-child { text-align: left; font-weight: 500; white-space: normal; min-width: 104px; position: sticky; left: 0; background: @THE@; }
.stMarkdown .lich-me .ca, .stMarkdown .lich-me .cong td, .stMarkdown .lich-me .cong th { font-weight: 700; color: @SOCOLA@; }
.hai-ca { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin: 4px 0 14px; }
.ca { border: 1px solid @VIEN@; border-radius: 16px; padding: 10px 16px; font-size: 15px; line-height: 1.45; color: @PHU@; }
.ca b { font-size: 16px; } .ca span { display: inline-block; white-space: nowrap; margin-left: 8px; padding: 1px 9px; border-radius: 99px; background: @SOCOLA@; color: @KEM@; font-size: 14px; }
.ca-gon { padding: 9px 16px; } .ca-gon div { display: inline; margin-left: 8px; }
.ca-dang { background: @DE_Y_NEN@; border-color: @DE_Y@; color: @CHU@; }
.kho-doi { background: @THE@; border: 1px solid @VIEN@; border-radius: 16px; padding: 14px 18px; margin-bottom: 12px; }
.kho-doi-xong { background: @ON_NEN@; border-color: @NHAN@; } .kho-doi-cho { background: @DE_Y_NEN@; border-color: @DE_Y@; }
.kho-doi .nhan { background: rgba(255,253,249,0.92); }
.st-key-tai_kho { margin-top: 12px; } .st-key-tai_kho button { width: auto; }
/* ---------- lời khuyên ---------- */
.khuyen { display: grid; grid-template-columns: 50px minmax(0, 1fr); gap: 4px 16px; padding: 14px 0; border-top: 1px solid @VIEN@; }
.khuyen:first-of-type { border-top: 0; }
.khuyen > :first-child { grid-row: 1 / span 2; }
.khuyen-viec { font-size: 18px; font-weight: 600; line-height: 1.4; color: @SOCOLA@; }
.tien-4 { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin-top: 14px; }
.tien-4 > div { background: @KEM@; border: 1px solid @VIEN@; border-radius: 16px; padding: 12px 14px; }
.tien-4 .chot { background: @HAT_DE@; }
.bang-me { overflow-x: auto; }
/* ---------- sổ sách ---------- */
.ss-hero { display: flex; align-items: center; gap: 18px; margin-bottom: 18px; }
.ss-dau { margin: 26px 0 14px; }
.cach-nho { height: 20px; }
.st-key-tiem_3d { margin-top: 14px; }
.st-key-xem_phieu img { border: 1px solid @VIEN@; border-radius: 10px; box-shadow: 0 10px 30px rgba(74,44,33,0.10); }
.stDownloadButton button { white-space: nowrap; }
@media (max-width: 560px) {
  .tien-4 { grid-template-columns: 1fr 1fr; }
  .lam-luoi { grid-template-columns: 1fr; }
  .khuyen { grid-template-columns: 50px minmax(0, 1fr); gap: 4px 12px; }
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
  .cot-gt { font-size: 13px; }
  .muc-ten { font-size: 21px; }
  .luoi-4 { grid-template-columns: 1fr; }
  .luoi-4 > * { min-width: 0; }
  .loi { font-size: 29px; margin-top: 16px; } .loi-phu { font-size: 16px; }
  .td-loi { font-size: 25px; margin-top: 0; } .td-phu { font-size: 15px; }
  .ba-o, .ba-o.hai { grid-template-columns: 1fr !important; } .ca-gon div { display: block; margin-left: 0; }
  .nam-o { grid-template-columns: 1fr 1fr; }
  .ss { grid-template-columns: 1fr; gap: 6px; } .ss-hang { grid-template-columns: 92px minmax(0, 1fr) 84px; gap: 8px; } .ss-so { font-size: 15px; }
  .hang { flex-wrap: wrap; }
  .dong-don { grid-template-columns: minmax(0, 1fr) auto; } .dong-don .o-ngay { grid-column: 1 / -1; }
  .hang > div:last-child { flex-basis: 100%; padding-left: 70px; }
  .muc-tieu { flex-wrap: wrap; row-gap: 2px; }
  .bang .cot-so { padding-right: 12px; } .bang th { letter-spacing: 0; font-size: 13px; }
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
                   "@THE@": "the", "@VIEN@": "vien", "@LUOI@": "luoi", "@DON_GIAN@": "don_gian", "@O_NHAP@": "o_nhap", "@SOCOLA@": "socola",
                   "@CARAMEL@": "caramel", "@BOT@": "bot", "@HONG@": "hong", "@HAT_DE@": "hat_de", "@KEM@": "kem"}.items():
    CSS = CSS.replace(_tu, chung.MAU[_khoa])
st.markdown(CSS, unsafe_allow_html=True)

import chung           # noqa: E402
chung.vao_phong()
import trang_chu_quan  # noqa: E402
import trang_dau       # noqa: E402
import trang_ket_qua   # noqa: E402
import trang_so_sach   # noqa: E402

CO_CHAT = os.getenv("SHELFMATE_CHAT") == "1"
CHU_TRUOC = CO_CHAT and not chung.cau_hinh.DANG_DEMO       # quán dùng thật thì vào thẳng việc; demo và web công khai thì vào tiệm 3D trước
chung.TRANG_CHU_QUAN = st.Page(trang_chu_quan.hien_thi, title="Chủ quán", url_path=None if CHU_TRUOC else "chu-quan", default=CHU_TRUOC)
chung.TRANG_DAU = st.Page(trang_dau.hien_thi, title="Vào tiệm", url_path="tiem" if CHU_TRUOC else None, default=not CHU_TRUOC)
chung.TRANG_SO_SACH = st.Page(trang_so_sach.hien_thi, title="Sổ sách", url_path="so-sach")
chung.TRANG_KET_QUA = st.Page(trang_ket_qua.hien_thi, title="Kết quả chạy thử", url_path="ket-qua")
TRANG = [chung.TRANG_CHU_QUAN, chung.TRANG_SO_SACH, chung.TRANG_DAU, chung.TRANG_KET_QUA] if CHU_TRUOC else [chung.TRANG_DAU, chung.TRANG_CHU_QUAN, chung.TRANG_SO_SACH, chung.TRANG_KET_QUA]
if CHU_TRUOC:
    try:               # trang mở đầu nằm ở "/", thêm lối vào ẩn để đường dẫn /chu-quan vẫn mở được
        TRANG.append(st.Page(trang_chu_quan.hien_thi, title="Chủ quán", url_path="chu-quan", visibility="hidden"))
    except TypeError:  # Streamlit cũ chưa có trang ẩn
        pass
try:
    dieu_huong = st.navigation(TRANG, position="top")
except TypeError:      # Streamlit cũ chưa có position="top": vẫn chạy được (thanh bên) – nâng cấp để có thanh trên cùng
    dieu_huong = st.navigation(TRANG)
    st.sidebar.caption("Để thanh điều hướng nằm trên cùng, chạy: pip install --upgrade streamlit")
try:
    st.logo(str(Path(__file__).resolve().parent.parent / "anh" / "logo.png"), size="large")
except Exception:      # Streamlit cũ chưa có logo
    pass
trang_chu_quan.cho_viec_nen()
dieu_huong.run()

import khung_chat  # noqa: E402
if dieu_huong.title != chung.TRANG_DAU.title:      # tiệm 3D cần cả bề ngang; muốn nhắn thì bấm vào tiệm là tới trang Chủ quán
    khung_chat.hien()
chung.nho_phong()

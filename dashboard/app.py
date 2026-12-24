"""DASHBOARD SHELFMATE – 1 web, 3 mục. Chạy: python -m streamlit run dashboard/app.py

Trang 1 "Chủ quán": giúp chủ quán quyết định duyệt đơn tối nay. Trang 2 "Kết quả & đội agent": cho thầy cô xem kết quả thử nghiệm.
Trang 3 "Sổ sách": in phiếu, nhập số bán, kiểm kho, công nợ. Hai trang đầu chỉ ĐỌC dữ liệu; trang nào cũng không gọi AI.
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

/* ---------- trang Kết quả: 5 màn thuyết trình ---------- */
.loi { font-family: 'Playfair Display', Georgia, serif; font-size: 42px; font-weight: 700; line-height: 1.18; color: @SOCOLA@; text-align: center; max-width: 900px; margin: 26px auto 0; text-wrap: balance; }
.loi-phu { font-size: 18px; line-height: 1.5; color: @PHU@; text-align: center; max-width: 720px; margin: 12px auto 0; text-wrap: balance; }
.can-giua { text-align: center; margin: 14px 0; }
.hai-ve { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-top: 30px; }
.ve-the { display: flex; gap: 20px; align-items: center; border-radius: 24px; padding: 26px 28px; background: @BOT@; }
.ve-ten { font-size: 17px; font-weight: 600; color: @CHU@; margin-bottom: 8px; }
.ba-o { display: grid; grid-template-columns: repeat(3, 1fr); gap: 20px; margin: 18px 0; }
.nhac { background: @KEM@; border-radius: 18px; padding: 18px 22px; font-size: 16px; line-height: 1.6; color: @CHU@; margin: 16px 0; }
.nhan-chu { background: @SOCOLA@; color: @KEM@; }
.dong-ho { margin-top: 28px; padding: 10px 24px; }
.dong-ho > * + * { margin-top: 0; }
.dh { display: grid; grid-template-columns: 76px 46px minmax(0, 1fr) auto; gap: 18px; align-items: center; padding: 13px 12px; border-bottom: 1px solid @LUOI@; }
.dh:last-child { border-bottom: none; }
.dh-chu { background: @KEM@; border-radius: 14px; border-bottom-color: transparent; }
.dh-gio { font-family: 'Playfair Display', Georgia, serif; font-size: 18px; font-weight: 700; color: @CARAMEL@; }
.lich-89 { display: grid; grid-template-columns: 26px repeat(14, minmax(0, 28px)); grid-auto-rows: 22px; gap: 4px; margin-top: 26px; justify-content: center; }
.lo { border-radius: 5px; } .lo-on { background: @NHAN@; opacity: 0.75; } .lo-hut { background: @CAN_SUA@; } .lo-nghi { background: @DON_GIAN@; opacity: 0.5; }
.lo-chon { opacity: 1; outline: 3px solid @SOCOLA@; outline-offset: 1px; }
.lo-chu { font-size: 12px; color: @PHU@; line-height: 22px; white-space: nowrap; }
.lo-chu-thich { text-align: center; margin-top: 12px; } .lo-chu-thich .lo { display: inline-block; width: 13px; height: 13px; margin: 0 4px 0 14px; vertical-align: -2px; }
.nam-o { display: grid; grid-template-columns: repeat(5, 1fr); gap: 14px; margin: 12px 0 18px; }
.bo { background: @THE@; border: 1px solid @VIEN@; border-radius: 18px; padding: 16px; transition: opacity .3s; min-width: 0; }
.bo > * + * { margin-top: 8px; }
.bo-so { font-family: 'Playfair Display', Georgia, serif; font-size: 25px; font-weight: 700; line-height: 1.15; color: @SOCOLA@; }
.bo-on { background: @ON_NEN@; border-color: @NHAN@; } .bo-hut { background: @CAN_SUA_NEN@; border-color: @CAN_SUA@; } .bo-mo { opacity: 0.18; }
.ss { display: grid; grid-template-columns: 250px minmax(0, 1fr); gap: 24px; align-items: center; padding: 16px 0; border-bottom: 1px solid @LUOI@; }
.the > .ss:last-child { border-bottom: none; } .the > .ss + .ss { margin-top: 0; }
.ss-hang { display: grid; grid-template-columns: 112px minmax(0, 1fr) 104px; gap: 12px; align-items: center; margin: 5px 0; }
.ss-ai { font-size: 14px; color: @PHU@; } .ss-ray { height: 20px; }
.ss-thanh { height: 100%; border-radius: 6px; } .ss-sf { background: @NHAN@; } .ss-dg { background: @DON_GIAN@; }
.ss-so { font-size: 17px; font-weight: 600; white-space: nowrap; } .ss-sf-chu { color: @NHAN@; } .ss-dg-chu { color: @PHU@; }
.that { display: grid; grid-template-columns: 96px minmax(0, 1fr); gap: 14px; padding: 12px 0; border-bottom: 1px solid @LUOI@; } .that:last-child { border-bottom: none; } .the > .that + .that { margin-top: 0; }
.st-key-thanh_man { align-items: center; }
.st-key-chuyen_man { margin-top: 26px; }
.cach { margin-top: 28px; }
.cach-nho { margin-top: 14px; }
.st-key-dau_dem { margin-top: 20px; }
.st-key-man_sau .stButton > button, .st-key-sang_chu_quan .stButton > button { font-size: 18px; padding: 10px 28px; }
.st-key-man_truoc .stButton > button, .st-key-nut_phu .stButton > button { background: transparent; color: @CHU@; border: 1px solid @DON_GIAN@; }
.st-key-man_truoc .stButton > button:hover, .st-key-nut_phu .stButton > button:hover { background: @BOT@; color: @SOCOLA@; }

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
.stDownloadButton > button { width: 100%; white-space: nowrap; }
@media (max-width: 560px) {
  .tien-4 { grid-template-columns: 1fr 1fr; }
  .khuyen { grid-template-columns: 40px minmax(0, 1fr); gap: 4px 12px; }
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
  .loi { font-size: 29px; margin-top: 16px; } .loi-phu { font-size: 16px; }
  .hai-ve, .ba-o { grid-template-columns: 1fr; }
  .nam-o { grid-template-columns: 1fr 1fr; }
  .ve-the { padding: 20px; }
  .ss { grid-template-columns: 1fr; gap: 6px; } .ss-hang { grid-template-columns: 92px minmax(0, 1fr) 84px; gap: 8px; } .ss-so { font-size: 15px; }
  .dong-ho { padding: 6px 12px; }
  .dh { grid-template-columns: 46px minmax(0, 1fr); gap: 4px 12px; padding: 12px 8px; } .dh-gio, .dh-nhan { grid-column: 2; } .dh-gio:empty { display: none; }
  .dh-cham { grid-column: 1; grid-row: 1 / span 3; }
  .lich-89 { gap: 3px; grid-template-columns: 22px repeat(14, minmax(0, 1fr)); grid-auto-rows: 18px; }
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
import trang_so_sach   # noqa: E402

CO_CHAT = os.getenv("SHELFMATE_CHAT") == "1"
TRANG = [
    st.Page(trang_chu_quan.hien_thi, title="Chủ quán", url_path="chu-quan", default=CO_CHAT),
    st.Page(trang_ket_qua.hien_thi, title="Kết quả & đội agent", url_path="ket-qua", default=not CO_CHAT),
]
chung.TRANG_CHU_QUAN = TRANG[0]
if not CO_CHAT:            # web công khai: người lạ xem câu chuyện trước, trang của chủ quán sau
    TRANG.reverse()
TRANG.append(st.Page(trang_so_sach.hien_thi, title="Sổ sách", url_path="so-sach"))
try:
    dieu_huong = st.navigation(TRANG, position="top")
except TypeError:      # Streamlit cũ chưa có position="top": vẫn chạy được (thanh bên) – nâng cấp để có thanh trên cùng
    dieu_huong = st.navigation(TRANG)
    st.sidebar.caption("Để thanh điều hướng nằm trên cùng, chạy: pip install --upgrade streamlit")
dieu_huong.run()

import khung_chat  # noqa: E402
khung_chat.hien()

"""KHUNG CHAT ghim góc phải: chủ quán nói chuyện với ShelfMate ngay trên web.

Không có logic riêng: bấm nút / nhắn chữ / gửi ảnh đều gọi đúng 3 hàm trong bot/xu_ly.py như Telegram.
Chỉ hiện khi chạy bằng chay_web.py (biến SHELFMATE_CHAT=1).
"""
import hmac
import io
import os

import streamlit as st
from PIL import Image, ImageOps

import cau_hinh
import chung
import thong_bao
import zalo
from bot import xu_ly
from chung import MAU, esc

CSS = f"""<style>
.st-key-chat_mo {{ position: fixed; right: 24px; bottom: 24px; z-index: 1000; width: auto !important; }}
.st-key-chat_mo button {{ background: {MAU["caramel"]}; color: {MAU["socola"]}; font-size: 17px; font-weight: 600; padding: 12px 24px;
  box-shadow: 0 8px 24px rgba(74,44,33,0.28); }}
.st-key-chat_khung {{ position: fixed; right: 24px; bottom: 24px; z-index: 1000; width: 390px !important; max-width: calc(100vw - 24px);
  max-height: calc(100dvh - 92px); overflow: auto; background: {MAU["the"]}; border: 1px solid {MAU["vien"]}; border-radius: 22px;
  padding: 14px 16px; box-shadow: 0 16px 48px rgba(74,44,33,0.30); gap: 10px; }}
/* thanh menu của web nằm đè lên mép trên màn hình và nuốt cú bấm: khung chat luôn dừng dưới nó (92px = 68 menu + 24 lề dưới).
   Hàng tên + nút Thu nhỏ dính trên đầu khung, cuộn tới đâu cũng bấm được. */
.st-key-chat_khung > [data-testid="stLayoutWrapper"]:first-child {{ position: sticky; top: -14px; z-index: 5; background: {MAU["the"]}; padding: 8px 0 6px; margin-top: -8px; }}
.st-key-chat_khung [data-testid="stHorizontalBlock"] {{ flex-wrap: nowrap; }}
.st-key-chat_khung [data-testid="stColumn"] {{ min-width: 0 !important; }}
.st-key-nhanh_dong button {{ min-height: 40px !important; padding: 6px 14px !important; touch-action: manipulation; }}
.chat-ten {{ font-family: 'Playfair Display', Georgia, serif; font-size: 20px; font-weight: 700; color: {MAU["socola"]}; }}
.bong {{ font-size: 15px; line-height: 1.5; padding: 9px 13px; border-radius: 16px; width: fit-content; max-width: 92%; overflow-wrap: anywhere; }}
.bong-bot {{ background: {MAU["kem"]}; border: 1px solid {MAU["vien"]}; color: {MAU["chu"]}; border-bottom-left-radius: 4px; }}
.bong-chu {{ background: {MAU["socola"]}; color: {MAU["kem"]}; margin-left: auto; border-bottom-right-radius: 4px; }}
.st-key-chat_tin, .st-key-chat_khung [data-testid="stLayoutWrapper"]:has(> .st-key-chat_tin) {{
  height: auto !important; flex: none !important; min-height: 0 !important; max-height: clamp(110px, calc(100dvh - {420 if zalo.bat() else 376}px), 380px) !important; }}
.st-key-chat_khung .stButton {{ margin-top: 0; }}
.st-key-chat_khung .stButton > button {{ font-size: 13.5px; padding: 4px 9px; width: auto; min-height: 32px; white-space: nowrap; }}
.st-key-chat_khung .stButton > button * {{ overflow: visible; text-overflow: clip; }}
.st-key-chat_khung [class*="st-key-nhanh_"] button {{ background: {MAU["bot"]}; color: {MAU["socola"]}; }}
.st-key-chat_tin [class*="st-key-anh_"] {{ align-items: flex-end; gap: 4px; }}
.st-key-chat_tin [class*="st-key-anh_"] img {{ border-radius: 14px; border: 1px solid {MAU["vien"]}; }}
.st-key-chat_tin [class*="st-key-xem_"] button {{ background: transparent; color: {MAU["phu"]}; }}
[data-testid="stDialog"] [data-testid="stImage"] img {{ max-height: 74vh; width: auto !important; max-width: 100%; margin: 0 auto; }}
@media (max-width: 560px) {{ .st-key-chat_khung {{ right: 8px; bottom: 8px; width: calc(100vw - 16px) !important; }}
  .st-key-chat_mo {{ right: 12px; bottom: 12px; }} }}
</style>"""


def _xong(tra_loi):
    if tra_loi:                                  # "" = hàm xử lý đã tự gửi tin kèm nút rồi
        thong_bao.vao_hop_thu("bot", tra_loi)
    chung.doc.clear()                            # Dashboard phía sau thấy đơn mới ngay


NV_DUOC_BAM = ("dung", "sai", "khonggiao")          # nhân viên chỉ xác nhận hóa đơn
NV_DUOC_HOI = ("🚚 Mai giao gì", "📷 Gửi hóa đơn")


def _khong_duoc() -> None:
    thong_bao.vao_hop_thu("bot", "Việc này chỉ chủ quán làm được ạ. Em nhận ảnh hóa đơn và câu hỏi mai giao gì từ nhân viên.")


def _bam(chu, ma):
    thong_bao.NGUOI.set(chung.vai() or "nv")
    if chung.vai() != "chu" and ma.split(":")[0] not in NV_DUOC_BAM:
        return _khong_duoc()
    thong_bao.vao_hop_thu("chu", esc(chu))
    _xong(xu_ly.xu_ly_nut(ma))


def _nhan(chu):
    thong_bao.NGUOI.set(chung.vai() or "nv")
    if chung.vai() != "chu" and chu not in NV_DUOC_HOI:
        return _khong_duoc()
    thong_bao.vao_hop_thu("chu", esc(chu))
    _xong(xu_ly.xu_ly_chu(chu))


def _thu_anh(goc: bytes):
    """Bản nhẹ của ảnh để xem lại trong khung chat (AI vẫn đọc ảnh gốc)."""
    try:
        anh = ImageOps.exif_transpose(Image.open(io.BytesIO(goc))).convert("RGB")
        anh.thumbnail((1400, 1400))
        b = io.BytesIO()
        anh.save(b, "JPEG", quality=82)
        return b.getvalue()
    except Exception:
        return None


@st.dialog("Hóa đơn đã gửi", width="small")
def _xem_anh(anh):
    st.image(anh, width="stretch")


def _moi():
    """Lời mời kết nối Zalo cho từng nhà cung cấp chưa quen bot."""
    thong_bao.vao_hop_thu("chu", "🤝 Mời nhà cung cấp")
    moi = zalo.loi_moi()
    if not moi:
        thong_bao.vao_hop_thu("bot", "✅ Mọi nhà cung cấp đều đã kết nối Zalo rồi ạ.")
        return
    thong_bao.vao_hop_thu("bot", f"<b>Còn {len(moi)} nhà cung cấp chưa kết nối.</b>\n"
                          "Chị chép từng lời mời dưới đây, gửi cho họ bằng Zalo của chị nha.")
    for ten, loi in moi:
        thong_bao.vao_hop_thu("bot", f"<b>{esc(ten)}</b>\n{esc(loi)}")


def _mo(gia_tri):
    st.session_state["chat_dang_mo"] = gia_tri


def _dung_ma(cho: str = "chat") -> bool:
    """Nhập mã một lần, dùng cho cả khung chat và trang Sổ sách. Mã chủ quán và mã nhân viên cho quyền khác nhau."""
    if not cau_hinh.MA_WEB or st.session_state.get("chat_da_vao"):
        return True
    nhap = st.text_input("Mã chủ quán hoặc nhân viên" if cau_hinh.MA_NHAN_VIEN else "Mã chủ quán", type="password", key=f"{cho}_ma")
    for vai, ma in (("chu", cau_hinh.MA_WEB), ("nv", cau_hinh.MA_NHAN_VIEN)):
        if nhap and ma and hmac.compare_digest(nhap.encode(), ma.encode()):
            st.session_state["chat_da_vao"], st.session_state["vai"] = True, vai
            st.rerun()                           # vẽ lại để ô nhập mã biến mất
    if nhap:
        st.caption("Mã chưa đúng, chị thử lại nha.")
    return False


@st.fragment(run_every=2)
def _tin_nhan():
    """Tự làm mới 2 giây/lần để thấy tin nhà cung cấp vừa báo."""
    thu = [t for t in list(thong_bao.HOP_THU) if chung.vai() == "chu" or t["vai"] == "nv"]
    if len(thu) != st.session_state.get("chat_so_tin", len(thu)):
        st.session_state["chat_so_tin"] = len(thu)
        chung.doc.clear()
        st.rerun(scope="app")
    st.session_state["chat_so_tin"] = len(thu)
    cuoi_co_nut = max((i for i, t in enumerate(thu) if t["nut"]), default=-1)
    with st.container(height=380, border=False, autoscroll=True, key="chat_tin"):
        if not thu:
            st.markdown(f'<div class="bong bong-bot">Chào chị, em là ShelfMate của {esc(cau_hinh.TEN_QUAN)}. '
                        'Chị nhắn “chạy ngay” để em lập đơn, hoặc bấm nút bên dưới nha.</div>', unsafe_allow_html=True)
        for i, t in enumerate(thu):
            st.markdown(f'<div class="bong bong-{t["ai"]}">' + t["tin"].replace("\n", "<br>") + "</div>", unsafe_allow_html=True)
            if t.get("anh"):
                with st.container(key=f"anh_{i}"):
                    st.image(t["anh"], width=170)
                    if st.button("🔍 Xem lớn", key=f"xem_{i}"):
                        st.session_state["chat_xem_anh"] = t["anh"]
                        st.rerun(scope="app")
            if t["nut"] and i >= cuoi_co_nut - 2 and (chung.vai() == "chu" or t["nut"][0][0][1].split(":")[0] in NV_DUOC_BAM):           # nút cũ quá thì ẩn cho gọn
                for h, hang in enumerate(t["nut"]):
                    for c, (cot, (chu, ma)) in enumerate(zip(st.columns(len(hang), gap="small"), hang)):
                        cot.button(chu, key=f"nut_{i}_{h}_{c}_{ma}", on_click=_bam, args=(chu, ma))


def hien():
    if os.getenv("SHELFMATE_CHAT") != "1":
        return
    st.markdown(CSS, unsafe_allow_html=True)
    if not st.session_state.get("chat_dang_mo"):
        with st.container(key="chat_mo"):
            st.button("💬 Nhắn ShelfMate", on_click=_mo, args=(True,))
        return
    # màn rộng: đẩy trang sang trái để khung chat không che đơn
    st.markdown("<style>@media (min-width:1200px){.block-container{margin-left:max(0px,calc((100vw - 1240px)/2)) !important}}</style>", unsafe_allow_html=True)
    if st.session_state.get("chat_xem_anh"):
        _xem_anh(st.session_state.pop("chat_xem_anh"))
    with st.container(key="chat_khung"):
        a, b = st.columns([4, 1.3], vertical_alignment="center")
        a.markdown('<div class="chat-ten">Trợ lý ShelfMate</div>', unsafe_allow_html=True)
        b.button("Thu nhỏ", key="nhanh_dong", on_click=_mo, args=(False,))
        if not _dung_ma():
            return
        _tin_nhan()
        nut = xu_ly.NUT_DAY if chung.vai() == "chu" else [c for c in xu_ly.NUT_DAY if c in NV_DUOC_HOI]
        for r in range(0, len(nut), 2):
            for cot, chu in zip(st.columns(2, gap="small"), nut[r:r + 2]):
                cot.button(chu, key=f"nhanh_{chu}", on_click=_nhan, args=(chu,))
        if zalo.bat():
            st.button("🤝 Mời nhà cung cấp kết nối Zalo", key="nhanh_moi", on_click=_moi)
        nhap = st.chat_input("Nhắn hoặc gửi ảnh hóa đơn", key="chat_nhap", accept_file=True, file_type=["jpg", "jpeg", "png"])
        if nhap:
            if nhap.files:
                goc = nhap.files[0].getvalue()
                thong_bao.NGUOI.set(chung.vai() or "nv")
                thong_bao.vao_hop_thu("chu", f"📷 {esc(nhap.files[0].name)}", anh=_thu_anh(goc))
                with st.spinner("Đang đọc hóa đơn..."):
                    _xong(xu_ly.xu_ly_anh(goc))
            if nhap.text.strip():
                _nhan(nhap.text)
            st.session_state["chat_so_tin"] = len(thong_bao.HOP_THU)
            st.rerun()

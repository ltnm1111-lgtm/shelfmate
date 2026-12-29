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
import ncc_man_hinh
import phong
import thong_bao
import zalo
from bot import xu_ly
from chung import MAU, esc
from mo_phong import viec_nen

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
.bong-ncc {{ background: {MAU["bot"]}; border: 1px dashed {MAU["de_y"]}; color: {MAU["chu"]}; border-bottom-left-radius: 4px; }}
.bong-chu {{ background: {MAU["socola"]}; color: {MAU["kem"]}; margin-left: auto; border-bottom-right-radius: 4px; }}
.st-key-chat_tin, .st-key-chat_khung [data-testid="stLayoutWrapper"]:has(> .st-key-chat_tin) {{
  height: auto !important; flex: none !important; min-height: 0 !important; max-height: clamp(110px, calc(100dvh - var(--bot-cao, 418px)), var(--cao-nhat, 380px)) !important; }}
.st-key-goi_y_nut button {{ background: transparent !important; border: 0 !important; box-shadow: none !important; color: {MAU["phu"]} !important; }}
.st-key-chat_khung .stButton {{ margin-top: 0; }}
.st-key-chat_khung .stButton > button {{ font-size: 14px; padding: 4px 9px; width: auto; min-height: 32px; white-space: nowrap; }}
.st-key-chat_khung .stButton > button * {{ overflow: visible; text-overflow: clip; }}
/* tên món dài thì xuống dòng, không bị cắt */
.st-key-chat_khung .st-key-chat_tin [class*="nhanmon"] .stButton > button, .st-key-chat_khung .st-key-chat_tin [class*="nhanmon"] .stButton > button * {{ white-space: normal; max-width: 100%; text-align: left; }}
.st-key-chat_khung [class*="st-key-nhanh_"] button {{ background: {MAU["bot"]}; color: {MAU["socola"]}; }}
.st-key-chat_tin [class*="st-key-anh_"] {{ align-items: flex-end; gap: 4px; }}
.st-key-chat_tin [class*="st-key-anh_"] img {{ border-radius: 14px; border: 1px solid {MAU["vien"]}; }}
.st-key-chat_tin [class*="st-key-xem_"] button {{ background: transparent; color: {MAU["phu"]}; }}
[data-testid="stDialog"] [data-testid="stImage"] img {{ max-height: 74vh; width: auto !important; max-width: 100%; margin: 0 auto; }}
@media (max-width: 560px) {{ .st-key-chat_khung {{ right: 8px; bottom: 8px; width: calc(100vw - 16px) !important; }}
  .st-key-chat_mo {{ right: 12px; bottom: 12px; }} .st-key-chat_mo button {{ width: 56px; height: 56px; padding: 0; border-radius: 50%; }} .st-key-chat_mo button p {{ font-size: 0; }} }}      /* điện thoại: nút tròn, khỏi che chữ */
</style>"""


def _tach_trang(tep) -> list:
    """Ảnh → chính nó. PDF gom nhiều phiếu → mỗi trang một ảnh."""
    goc = tep.getvalue()
    if goc[:4] != b"%PDF":
        return [goc]
    import pypdfium2
    ra = []
    for trang in list(pypdfium2.PdfDocument(goc))[:TOI_DA_PHIEU]:
        b = io.BytesIO()
        trang.render(scale=1600 / max(trang.get_size())).to_pil().convert("RGB").save(b, "JPEG", quality=88)
        ra.append(b.getvalue())
    return ra


def _xong(tra_loi):
    if tra_loi:                                  # "" = hàm xử lý đã tự gửi tin kèm nút rồi
        thong_bao.vao_hop_thu("bot", tra_loi)
    chung.doc.clear()                            # Dashboard phía sau thấy đơn mới ngay


TOI_DA_PHIEU = 6                                    # mỗi lần gửi, đủ cho một buổi sáng nhận hàng
NV_DUOC_BAM = ("dung", "sai", "khonggiao", "suanhan", "nhanmon")          # nhân viên chỉ xác nhận hóa đơn và số nhận thật
NV_DUOC_HOI = ("🚚 Mai giao gì", "📷 Gửi hóa đơn")


def _khong_duoc() -> None:
    thong_bao.vao_hop_thu("bot", "Việc này chỉ chủ quán làm được ạ. Em nhận ảnh hóa đơn và câu hỏi mai giao gì từ nhân viên.")


def _bam(chu, ma):
    if viec_nen.dang_chay():             # đang dựng sổ: nút của trang cũ không còn đúng
        return
    thong_bao.NGUOI.set(chung.vai() or "nv")
    if chung.vai() != "chu" and ma.split(":")[0] not in NV_DUOC_BAM:
        return _khong_duoc()
    if ma.startswith(ncc_man_hinh.NUT):              # bản web: người xem đóng vai nhà cung cấp
        return _xong(ncc_man_hinh.bam(ma))
    thong_bao.vao_hop_thu("chu", esc(chu))
    _xong(xu_ly.xu_ly_nut(ma))


def _dang_mo_goi_y() -> bool:
    """Các nút hỏi nhanh: mới vào thì bày ra cho biết, nhắn hay bấm một lần rồi thì cuộn lại, ai cần thì bật lên."""
    tu_chon = st.session_state.get("chat_goi_y")
    return not any(t["ai"] == "chu" for t in thong_bao.HOP_THU) if tu_chon is None else tu_chon


def _nhan(chu):
    if viec_nen.dang_chay():
        return
    st.session_state["chat_goi_y"] = False
    thong_bao.NGUOI.set(chung.vai() or "nv")
    if chung.vai() != "chu" and chu not in NV_DUOC_HOI and "hoa_don" not in xu_ly._CHO_NHAP_SO:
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
    st.session_state["chat_goi_y"] = False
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
    # Chỉ để nút còn dùng được: phiếu đã bấm rồi thì ẩn, cùng một đơn thì giữ nút ở tin mới nhất.
    con_nut, d = {}, chung.doc("DonDeXuat")
    cho_duyet = set(d.loc[d["trang_thai"] == "cho_duyet", "ma_don"].astype(str)) if len(d) else set()
    for i, t in enumerate(thu):
        if t["nut"]:
            viec, _, ma = t["nut"][0][0][1].partition(":")
            if viec == "chot":
                ma = ma.split(":")[0]                        # cùng một chuyến thì chỉ giữ nút ở câu hỏi mới nhất
            if viec == "duyet" and ma not in cho_duyet:
                continue                                     # đơn đã duyệt hoặc đã bỏ
            if not (viec in ("dung", "nhanmon") and ma.split(":")[0] in xu_ly._DA_XAC_NHAN or viec in ("baoncc", "chot") and ma not in xu_ly._CHO_BAO):
                con_nut.pop((viec, ma), None)
                con_nut[viec, ma] = i
    con_nut = set(list(con_nut.values())[-TOI_DA_PHIEU:])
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
            if i in con_nut:
                for h, hang in enumerate(t["nut"]):
                    if chung.vai() != "chu" and hang[0][1].split(":")[0] not in NV_DUOC_BAM:
                        continue
                    for c, (cot, (chu, ma)) in enumerate(zip(st.columns(len(hang), gap="small"), hang)):
                        cot.button(chu, key=f"nut_{i}_{h}_{c}_{ma}", type="primary" if ma.split(":")[0] in ("duyet", "dung") else "secondary", on_click=_bam, args=(chu, ma))


def hien():
    if os.getenv("SHELFMATE_CHAT") != "1":
        return
    st.markdown(CSS, unsafe_allow_html=True)
    if phong.NHIEU_NGUOI:
        st.session_state.setdefault("chat_dang_mo", True)       # khách mở link lần đầu thấy ngay chỗ nhập mã
    if not st.session_state.get("chat_dang_mo"):
        with st.container(key="chat_mo"):
            st.button("Nhắn ShelfMate", icon=":material/chat:", on_click=_mo, args=(True,))
        return
    # màn rộng: trang co lại và nằm bên trái, khung chat không che gì
    st.markdown("<style>@media (min-width:1100px){.block-container{max-width:min(960px,calc(100vw - 440px)) !important;margin-left:max(0px,calc((100vw - 1390px)/2)) !important;margin-right:auto !important}}</style>", unsafe_allow_html=True)
    if st.session_state.get("chat_xem_anh"):
        _xem_anh(st.session_state.pop("chat_xem_anh"))
    with st.container(key="chat_khung"):
        a, b = st.columns([4, 1.3], vertical_alignment="center")
        a.markdown('<div class="chat-ten">Trợ lý ShelfMate</div>', unsafe_allow_html=True)
        b.button("Thu nhỏ", key="nhanh_dong", on_click=_mo, args=(False,))
        if not _dung_ma():
            return
        _tin_nhan()
        mo_goi_y = _dang_mo_goi_y()
        st.markdown(f"<style>.st-key-chat_khung {{ --bot-cao: {(462 if zalo.bat() else 418) if mo_goi_y else 322}px; --cao-nhat: {380 if mo_goi_y else 520}px }}</style>", unsafe_allow_html=True)
        st.button("💡 Ẩn gợi ý ▾" if mo_goi_y else "💡 Gợi ý câu hỏi ▴", key="goi_y_nut", on_click=lambda: st.session_state.update(chat_goi_y=not mo_goi_y))
        nut = [] if not mo_goi_y else xu_ly.NUT_DAY if chung.vai() == "chu" else [c for c in xu_ly.NUT_DAY if c in NV_DUOC_HOI]
        for r in range(0, len(nut), 2):
            for cot, chu in zip(st.columns(2, gap="small"), nut[r:r + 2]):
                cot.button(chu, key=f"nhanh_{chu}", on_click=_nhan, args=(chu,))
        if mo_goi_y and zalo.bat():
            st.button("🤝 Mời nhà cung cấp kết nối Zalo", key="nhanh_moi", on_click=_moi)
        nhap = st.chat_input("Nhắn hoặc gửi ảnh hóa đơn", key="chat_nhap", accept_file="multiple", file_type=["jpg", "jpeg", "png", "pdf"])
        cho_doc = st.session_state.pop("chat_gui_tep", None)          # phiếu mẫu gửi từ trang Chủ quán: đi đúng đường của phiếu thật
        if nhap or cho_doc:
            tep_gui = cho_doc or nhap.files
            if tep_gui:
                thong_bao.NGUOI.set(chung.vai() or "nv")
                trang = []
                for tep in tep_gui:
                    try:
                        anh = _tach_trang(tep)
                    except Exception:
                        thong_bao.vao_hop_thu("bot", f"Em chưa mở được file {esc(tep.name)}, chị gửi ảnh giúp em nha.")
                        continue
                    trang += [(tep.name if len(anh) == 1 else f"{tep.name}, trang {k}", a) for k, a in enumerate(anh, 1)]
                for k, (ten, goc) in enumerate(trang[:TOI_DA_PHIEU], 1):
                    thong_bao.vao_hop_thu("chu", f"📷 {esc(ten)}", anh=_thu_anh(goc))
                    with st.spinner(f"Đang đọc phiếu {k}/{min(len(trang), TOI_DA_PHIEU)}..."):
                        _xong(xu_ly.xu_ly_anh(goc))
                if len(trang) > TOI_DA_PHIEU:
                    thong_bao.vao_hop_thu("bot", f"Mỗi lần em đọc {TOI_DA_PHIEU} phiếu thôi, chị gửi tiếp mấy phiếu còn lại nha.")
            if nhap and nhap.text.strip():
                _nhan(nhap.text)
            st.session_state["chat_so_tin"] = len(thong_bao.HOP_THU)
            st.rerun()

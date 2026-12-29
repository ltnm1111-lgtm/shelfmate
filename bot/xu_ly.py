"""ShelfMate – giao diện chủ quán, không phụ thuộc trực tiếp vào Telegram.

thong_bao chuyển mã nút, ảnh và chữ vào ba hàm xu_ly_*. Chuỗi rỗng nghĩa là
đã gửi tin kèm nút qua gui(), phía gọi không cần trả lời thêm.
Mọi đơn, kể cả đơn thay nhà cung cấp do chị chọn, đều đi qua _duyet().
"""
import html
import math
import re
import unicodedata
import uuid
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP
from functools import wraps

import pandas as pd

import cau_hinh
import don_vi
import goi_ai
import luu_tru
import phong
import thong_bao
from agents import kiem_soat, lien_lac_ncc, thu_kho, tu_van

NUT_DAY = ["📋 Đơn tối nay", "💰 Tiền tuần này", "🚚 Mai giao gì", "📷 Gửi hóa đơn", "💡 Tuần này nên làm gì"]

# Bot dành cho một chủ quán. Khóa ngăn hai lần bấm cùng xử lý một đơn.
_KHOA = phong.Khoa()
_CHO_NHAP_SO = phong.TuDien("cho_nhap_so")
_CHO_XAC_NHAN = phong.TuDien("cho_xac_nhan")
_DA_XAC_NHAN = phong.TuDien("da_xac_nhan")      # mã hóa đơn -> True (đã ghi kho) / False (đã bỏ)
_CHO_BAO = phong.TuDien("cho_bao")          # mã hóa đơn -> chỗ lệch so với đơn, chờ chủ quán bấm Báo nhà cung cấp
_TOI_DA_CHO = 20


def quen_het():
    """Quán chạy lại từ đầu: quên phiếu đã đọc, nếu không gửi lại đúng phiếu cũ sẽ bị báo là đã ghi kho."""
    for nho in (_CHO_NHAP_SO, _CHO_XAC_NHAN, _DA_XAC_NHAN, _CHO_BAO):
        nho.clear()


_DA_DUYET = ("da_duyet", "da_gui")
_MA = re.compile(r"(?:NCC|NL)\d+|D\d{8}(?:-\d+)*", re.I)
_LUONG = re.compile(r"([+-]?\d+(?:[.,]\d+)?)\s*([a-zA-ZÀ-ỹ]*)")
_KHONG_CO_DON = "<b>Em chưa tìm thấy đơn này.</b>\nChị bấm Đơn tối nay để xem lại nha."


def _nhat_ky(viec, chi_tiet):
    try:
        luu_tru.ghi_nhat_ky("bot", viec, str(chi_tiet))
    except Exception:
        # Nhật ký lỗi không được làm người dùng tưởng cần gửi lại đơn.
        pass


def _an_toan(ham):
    @wraps(ham)
    def xu_ly(*args, **kwargs):
        with _KHOA:
            try:
                return ham(*args, **kwargs)
            except Exception as loi:
                _nhat_ky(ham.__name__ + "_LOI", loi)
                return _tin("⚠️ Em chưa xử lý xong.", "Chị kiểm tra lại đơn trước khi thử lại nha.")
    return xu_ly


# ---------- Chữ, số, tiền, ngày và HTML ----------
def _chu(x):
    return "" if pd.isna(x) else str(x).strip()


def _bo_dau(chu):
    s = unicodedata.normalize("NFD", str(chu).casefold().replace("đ", "d"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def _khoa(chu):
    return " ".join(re.findall(r"[a-z0-9]+", _bo_dau(chu)))


def _so(x):
    s = format(Decimal(str(x)), "f")
    return (s.rstrip("0").rstrip(".") if "." in s else s).replace(".", ",")


def _tien(x):
    return f"{float(x):,.0f}đ".replace(",", ".")


def _gon(x):
    if float(x) < 1_000_000:
        return _tien(x)
    trieu = (Decimal(str(x)) / 1_000_000).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    return _so(trieu) + " triệu"


def _thanh_tien(sl, gia):
    if not all(math.isfinite(float(x)) and float(x) > 0 for x in (sl, gia)):
        raise ValueError("Số lượng và đơn giá phải dương")
    return int((Decimal(str(sl)) * Decimal(str(gia))).to_integral_value(rounding=ROUND_HALF_UP))


def _ngay_ngan(x):
    m = re.match(r"\d{4}-(\d\d)-(\d\d)", _chu(x))
    return f"{m[2]}/{m[1]}" if m else (_chu(x) or "chưa rõ ngày")


def _sach(x, ten=None):
    """Dùng cho cả chữ tự do từ Kiểm soát, Thủ kho và nhãn nút."""
    def thay_ma(m):
        ma = m[0].upper()
        mac_dinh = "nhà cung cấp" if ma.startswith("NCC") else (
            "nguyên liệu" if ma.startswith("NL") else "đơn hàng")
        return (ten or {}).get(ma) or mac_dinh

    s = re.sub(r"\s*\(tên giả\)", "", _chu(x), flags=re.I)
    s = _MA.sub(thay_ma, s)
    s = re.sub(r"\b\d{4}-(\d\d)-(\d\d)\b", r"\2/\1", s)
    s = re.sub(r"\s*(?:→|->|↳)\s*", ", nên ", s)
    # Đổi phần lẻ, giữ dấu chấm phân cách hàng nghìn của số tiền.
    s = re.sub(r"(?<![\d.])\d+\.\d{1,2}(?![\d.])", lambda m: _so(m[0]), s)
    return " ".join(s.split())


def _tin(dau, *dong):
    """Dòng đầu in đậm, mỗi ý một dòng riêng. Không dồn nhiều ý vào một dòng cho ngắn: rất khó đọc."""
    def esc(s):
        return html.escape(_sach(s), quote=False)

    chi_tiet = [esc(d) for d in dong if d is not None]
    return "\n".join([f"<b>{esc(dau)}</b>", *chi_tiet])


def _ke(nhan, mon):
    """Một món thì viết liền sau nhãn, nhiều món thì mỗi món một gạch đầu dòng."""
    mon = list(mon)
    return [f"{nhan}: {mon[0]}"] if len(mon) == 1 and ": " not in mon[0] else [f"{nhan}:", *(f"• {m}" for m in mon)] if mon else []


def gui(tin, nut=None):
    """Giữ điểm gọi cũ, tra hàm thực tế lúc gửi để dùng được cả bản thử."""
    return thong_bao.gui(tin, nut=nut)


def _gui(tin, nut=None):
    try:
        return gui(tin, nut=nut) is not False
    except Exception as loi:
        _nhat_ky("gui_LOI", loi)
        return False


def _gui_kem_nut(tin, nut):
    return "" if _gui(tin, nut) else tin


def _ten_ncc():
    try:
        b = luu_tru.doc_bang("NhaCungCap")
        return {_chu(k): _sach(v) for k, v in zip(b["ma_ncc"], b["ten_ncc"]) if _chu(v)}
    except Exception:
        return {}


def _doc_don(bang_goc=None):
    if bang_goc is None:
        bang_goc = luu_tru.doc_bang("DonDeXuat")
    don = bang_goc.copy().reset_index(drop=True)
    if don.empty:
        return pd.DataFrame(columns=["ma_don", "ngay_lap", "ma_nl", "ten_nl", "ma_ncc",
                                    "so_luong", "don_vi", "don_gia", "thanh_tien", "ngay_giao",
                                    "ly_do", "muc", "ly_do_soat", "trang_thai"])
    for cot in ("so_luong", "don_gia", "thanh_tien"):
        don[cot] = pd.to_numeric(don[cot], errors="raise")
    for cot in ("ly_do", "ly_do_soat"):
        don[cot] = don[cot].fillna("") if cot in don else ""
    return don


def _moi_nhat(don):
    if don.empty:
        return None
    # Hậu tố đơn thay thế là số, nên -10 mới hơn -9.
    ngay = don["ngay_lap"].astype(str).str[:10]
    ma = don.loc[ngay == ngay.max(), "ma_don"].astype(str)
    return max(ma, key=lambda s: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", s)])


def _kiem_tra_cho(dong):
    if dong.empty:
        return _KHONG_CO_DON
    tt = set(dong["trang_thai"])
    if "da_duyet" in tt:
        return _tin("⚠️ Đơn đã duyệt, cần kiểm tra việc gửi.",
                    "Chị kiểm tra với nhà cung cấp giúp em để tránh đặt trùng nha.")
    if "da_gui" in tt:
        if not callable(getattr(thong_bao, "gui_ncc", None)):
            return _tin("Đơn này đã được ghi sổ rồi ạ.",
                        "Em không đặt lại, sửa hay bỏ đơn này.")
        return _tin("Đơn này đã gửi rồi ạ.", "Em không gửi lại, sửa hay bỏ đơn này.")
    if "da_bo" in tt:
        return _tin("Đơn này đã bỏ rồi ạ.")
    if tt != {"cho_duyet"}:
        return _tin("⚠️ Em chưa xác định được trạng thái đơn.")
    return ""


def _ly_do_ngan(d):
    ly = _sach(d["ly_do_soat"])
    # Kiểm soát xếp lý do nặng nhất trước. Chỉ rút gọn lý do đầu.
    ly = re.split(r"\.\s+(?=[A-ZÀ-Ỹ])", ly, maxsplit=1)[0]
    if "ngan sach" in _bo_dau(ly):
        m = re.search(r"(\d+(?:,\d+)?)\s*%", ly)
        return "vượt ngân sách tuần" + (f" ({m[1]}%)" if m else "")
    m = re.search(r"(?:giá|cao hơn|tăng).*?(\d+(?:,\d+)?)\s*%", ly, re.I)
    if m:
        return f"giá cao hơn {m[1]}%"
    m = re.search(r"(?:hư|hỏng)\s*~?\s*(\d+(?:,\d+)?)\s*(\w+)", ly, re.I)
    if m:
        return f"dự kiến hư ~{m[1]} {m[2]}"
    m = re.search(r"gấp\s+(\d+(?:,\d+)?)\s*lần", ly, re.I)
    if m:
        return f"gấp {m[1]} lần bình thường"
    if "hạn" in ly.lower():
        return "dùng không kịp trước hạn"
    return (ly[:52].rstrip() + "…" if len(ly) > 55 else ly) or "cần kiểm tra lại"


def _nut_don(ma_don):
    return [[("✅ Duyệt", f"duyet:{ma_don}"), ("✏️ Sửa món", f"suamon:{ma_don}"),
             ("❌ Bỏ", f"bo:{ma_don}")]]


def _mon(d):
    return _sach(f"{d['ten_nl']}: {_so(d['so_luong'])} {d['don_vi']}")


def _la_bu(ma_don) -> bool:
    from mo_phong import ton_kho
    return ton_kho.la_giao_bu(ma_don)


def _hang_bu(don, ma_ncc, ngay_giao) -> list:
    """Các món nhà cung cấp này đã hẹn giao bù đúng ngày đó."""
    x = don[(don["ma_ncc"] == ma_ncc) & (don["ngay_giao"].astype(str).str[:10] == str(ngay_giao)[:10]) & don["trang_thai"].isin(_DA_DUYET)]
    return [d for d in x.to_dict("records") if _la_bu(d["ma_don"])]


def dinh_dang_don(ma_don: str) -> tuple:
    """Mẫu dùng chung cho vòng 21h, xem đơn, sửa món và đổi nhà cung cấp."""
    try:
        don = _doc_don()
        dong = don[don["ma_don"] == ma_don]
        if dong.empty:
            return _KHONG_CO_DON, None
        ngay = _ngay_ngan(dong.iloc[0]["ngay_lap"])
        con = dong[dong["trang_thai"] != "da_bo"]
        if con.empty:
            return _tin(f"Đơn tối {ngay} đã bỏ."), None
        cho = not _kiem_tra_cho(dong)
        chan = int((con["muc"] == "chan").sum())
        canh = int((con["muc"] == "canh_bao").sum())
        if not cho:
            if not con["trang_thai"].eq("da_gui").all():
                tom = "⚠️ Chị kiểm tra lại tình trạng gửi nha."
            elif callable(getattr(thong_bao, "gui_ncc", None)):
                tom = "✅ Đơn đã gửi"
            else:
                tom = "✅ Đơn đã ghi sổ · chưa kết nối điện thoại nhà cung cấp"
        elif chan:
            tom = f"⛔ {chan} món cần sửa trước khi duyệt"
        elif canh:
            tom = f"⚠️ {canh} món cần xem"
        else:
            tom = "✅ Kiểm soát: ổn"
        ten = _ten_ncc()
        esc = lambda x: html.escape(_sach(x), quote=False)
        ra = [esc(tom)]
        for (ncc, giao), nhom in con.groupby(["ma_ncc", "ngay_giao"], sort=False, dropna=False):
            ra += ["", f"🚚 <b>{esc(ten.get(ncc, 'Nhà cung cấp'))}</b> · giao sáng {_ngay_ngan(giao)} · {_gon(nhom['thanh_tien'].sum())}"]
            for d in nhom.to_dict("records"):
                dau = {"chan": "⛔", "canh_bao": "⚠️"}.get(d["muc"])
                ra.append(f"• {esc(d['ten_nl'])}: <b>{esc(_so(d['so_luong']) + ' ' + str(d['don_vi']))}</b>")
                if dau:
                    ra.append(f"\u00a0\u00a0\u00a0{dau} {esc(_ly_do_ngan(d))}")
            bu = _hang_bu(don, ncc, giao) if not _la_bu(ma_don) else []
            if bu:
                moi = nhom.groupby("ma_nl")["so_luong"].sum()
                ra.append("🔁 Cùng chuyến còn giao bù, đã hẹn từ trước:")
                ra += [f"• {esc(_mon(d))}" + (f", cả chuyến <b>{esc(_so(round(float(moi[d['ma_nl']]) + float(d['so_luong']), 3)))} {esc(d['don_vi'])}</b>" if d["ma_nl"] in moi.index else "") for d in bu]
        tieu_de = f"🧾 Đơn tối {ngay} · {_gon(con['thanh_tien'].sum())}"
        return "\n".join([_tin(tieu_de), *ra]), _nut_don(ma_don) if cho else None
    except Exception as loi:
        _nhat_ky("dinh_dang_don_LOI", loi)
        return _tin("⚠️ Em chưa đọc được đơn.", "Chị thử xem lại sau nha."), None


def _xem_don():
    don = _doc_don()
    ma = _moi_nhat(don[don["trang_thai"] == "cho_duyet"]) or _moi_nhat(don)
    if not ma:
        return _tin("Chưa có đơn nào.", "Chị nhắn “chạy ngay” để em lập đơn nha.")
    tin, nut = dinh_dang_don(ma)
    return _gui_kem_nut(tin, nut) if nut else tin


# ---------- Duyệt, bỏ đơn và xử lý phản hồi của nhà cung cấp ----------
def _bao_chan(ma_don, dong, ten):
    ten.update(dict(zip(dong["ma_nl"], dong["ten_nl"])))
    nhom = {}
    for d in dong[dong["muc"] == "chan"].to_dict("records"):
        ly = _sach(d["ly_do_soat"], ten) or "chị kiểm tra lại số lượng giúp em nha."
        mon = _chu(d["ten_nl"])
        # Luật ngân sách trả cùng một câu cho cả đơn. Hiện đủ lý do mỗi loại một lần.
        for cau in re.split(r"(?<=\.)\s+(?=[A-ZÀ-Ỹ])", ly):
            cau = cau.removeprefix(mon + ":").strip()
            nhom.setdefault(cau, []).append(mon)
    ds = [f"{', '.join(mon)}: {cau}" for cau, mon in nhom.items()]
    tin = _tin("⛔ Em chưa duyệt được", *ds, "Chị bấm ✏️ Sửa món để chỉnh nha.")
    return _gui_kem_nut(tin, [[("✏️ Sửa món", f"suamon:{ma_don}")]])


def _da_ghi_tin_di(ma_don):
    """Chống bấm lại nếu vòng 21h cũ lập lại cùng mã sau khi đã gửi."""
    try:
        bang = luu_tru.doc_bang("TinNhanNCC")
    except KeyError:
        return False  # Bản thử chưa khởi tạo bảng.
    return not bang.empty and ((bang["ma_don"] == ma_don) & (bang["chieu"] == "di")).any()


def _duyet(ma_don, *, thay_ncc=False):
    """Cửa duyệt duy nhất. Chỉ gọi từ nút Duyệt hoặc nút xác nhận đổi NCC."""
    don = _doc_don()
    chon = don["ma_don"] == ma_don
    dong = don[chon]
    loi = _kiem_tra_cho(dong)
    if loi:
        return loi
    ten = _ten_ncc()
    if dong["muc"].eq("chan").any():
        return _bao_chan(ma_don, dong, ten)
    if not dong["muc"].isin(["on", "canh_bao"]).all():
        return _tin("⛔ Đơn chưa có kết quả kiểm soát đầy đủ.")
    if _da_ghi_tin_di(ma_don):
        return _tin("⚠️ Đơn này đã có tin đặt hàng trong sổ.",
                    "Em không gửi lại để tránh đặt trùng. Chị kiểm tra giúp em nha.")
    for d in dong.to_dict("records"):
        if (not _chu(d["ma_ncc"]) or not _chu(d["ma_nl"]) or
                not all(math.isfinite(float(d[k])) and float(d[k]) > 0
                        for k in ("so_luong", "don_gia", "thanh_tien"))):
            return _tin("⛔ Đơn thiếu thông tin hoặc số tiền chưa hợp lệ.")

    # Soạn đủ trước khi đổi trạng thái. Nếu soạn lỗi thì chưa gửi cho ai.
    ds = []
    try:
        for ma, nhom in dong.groupby("ma_ncc", sort=False):
            tin = lien_lac_ncc.soan_tin(ma, nhom.to_dict("records"), _hang_bu(don, ma, nhom["ngay_giao"].iloc[0]))
            if not isinstance(tin, str) or not tin.strip():
                raise ValueError("Thiếu nội dung gửi nhà cung cấp")
            ds.append((ma, tin, len(nhom)))
    except Exception as loi:
        _nhat_ky("soan_tin_LOI", loi)
        return _tin("⚠️ Em chưa soạn được tin đặt hàng.", "Đơn vẫn chờ duyệt, chị thử lại sau nha.")

    gui_ncc = getattr(thong_bao, "gui_ncc", None)
    don.loc[chon, "trang_thai"] = "da_duyet"
    if callable(gui_ncc):
        # Ghi trước khi gửi thật, kể cả khi mạng ngắt sau khi nhà cung cấp nhận tin.
        luu_tru.ghi_bang("DonDeXuat", don)
    tin_di = [dict(luc=cau_hinh.bay_gio().isoformat(), ma_don=ma_don, ma_ncc=ma,
                   chieu="di", noi_dung=tin) for ma, tin, _ in ds]
    xong, chua, ly_do = [], [], ""
    try:
        if not callable(gui_ncc):
            # Một lần lưu Excel cho cả danh sách. Mỗi NCC vẫn có một dòng riêng.
            luu_tru.them_dong("TinNhanNCC", tin_di if len(tin_di) > 1 else tin_di[0])
        for (ma, tin, so_mon), ban_ghi in zip(ds, tin_di):
            if callable(gui_ncc):
                try:                                  # một nơi lỗi thì vẫn nhắn các nơi còn lại
                    luu_tru.them_dong("TinNhanNCC", ban_ghi)
                    if gui_ncc(ma, tin) is False:
                        raise RuntimeError("Không xác nhận được việc gửi tin")
                except Exception as loi:
                    _nhat_ky("gui_ncc_LOI", f"{ma_don}: {loi}")
                    chua.append(ten.get(ma, "Nhà cung cấp"))
                    ly_do = ly_do or getattr(thong_bao, "LY_DO_NCC", "")
                    continue
            don.loc[chon & (don["ma_ncc"] == ma), "trang_thai"] = "da_gui"
            xong.append(f"{ten.get(ma, 'Nhà cung cấp')} ({so_mon} món)")
    except Exception as loi:
        _nhat_ky("gui_ncc_LOI", f"{ma_don}: {loi}")
        chua = [ten.get(ma, "Nhà cung cấp") for ma, _, _ in ds]
    if chua:
        luu_tru.ghi_bang("DonDeXuat", don)
        return _tin("⚠️ Đã duyệt, em chưa xác nhận được hết các tin.",
                    *_ke("Đã gửi", xong), *_ke("Chưa gửi được", chua),
                    f"Lý do: {ly_do}." if ly_do else None,
                    "Chị kiểm tra với nhà cung cấp giúp em để tránh đặt trùng nha.")
    luu_tru.ghi_bang("DonDeXuat", don)
    if callable(gui_ncc):
        _nhat_ky("duyet", ma_don)
    d = dong.iloc[0]
    # Theo giao kèo, bản chưa nối điện thoại vẫn ghi da_gui sau khi ghi sổ.
    chua_noi = None if callable(gui_ncc) else "Em mới ghi sổ, chưa gửi qua điện thoại."
    if thay_ncc:
        return _tin(f"✅ Đã đặt {ten.get(d['ma_ncc'], 'nhà cung cấp mới')}",
                    f"{_mon(d)} · {_tien(d['thanh_tien'])}", chua_noi)
    nhan = "Đã gửi" if callable(gui_ncc) else "Đã ghi sổ"
    return _tin(f"✅ Đã duyệt đơn tối {_ngay_ngan(d['ngay_lap'])} · {_gon(dong['thanh_tien'].sum())}",
                *_ke(nhan, xong),
                "Chưa kết nối điện thoại nhà cung cấp." if chua_noi else None)


def _bo(ma_don):
    don = _doc_don()
    chon = don["ma_don"] == ma_don
    loi = _kiem_tra_cho(don[chon])
    if loi:
        return loi
    don.loc[chon, "trang_thai"] = "da_bo"
    luu_tru.ghi_bang("DonDeXuat", don)
    _nhat_ky("bo", ma_don)
    return _tin(f"✅ Đã bỏ đơn tối {_ngay_ngan(don.loc[chon, 'ngay_lap'].iloc[0])}.")


def _soat(dong):
    """Chỉ chép hai cột kiểm soát, không nhận sửa giá, tiền hay trạng thái."""
    ds = kiem_soat.soat(dong.to_dict("records"))
    kq = {d["ma_nl"]: d for d in ds}
    if (len(ds) != len(dong) or len(kq) != len(ds) or set(kq) != set(dong["ma_nl"])
            or any(d.get("muc") not in ("on", "canh_bao", "chan") for d in ds)):
        raise ValueError("Kết quả kiểm soát thiếu hoặc trùng món")
    return kq


def _tra_loi_ncc(ma_don, ma_nl, gia_tri, doi):
    # Nếu soát lỗi, khôi phục cả kiểu cột, ô trống và chỉ mục trước khi chuẩn hóa.
    bang_goc = luu_tru.doc_bang("DonDeXuat")
    don = _doc_don(bang_goc)
    dong = don[(don["ma_don"] == ma_don) & (don["ma_nl"] == ma_nl)]
    if len(dong) != 1 or dong.iloc[0]["trang_thai"] != "da_gui":
        return _tin("Em không tìm thấy món đã gửi hoặc chị đã xử lý món này rồi ạ.")
    i = dong.index[0]
    cu = dong.iloc[0].to_dict()
    ten_cu = _ten_ncc().get(cu["ma_ncc"], "nhà cung cấp cũ")
    if not doi:
        if gia_tri in ("het_hang", "tu_choi"):
            don.at[i, "trang_thai"] = "da_bo"
            luu_tru.ghi_bang("DonDeXuat", don)
            return _tin(f"Dạ, lần này mình không mua {cu['ten_nl'].lower()} nha chị.")
        return _tin(f"Dạ, mình vẫn đặt {ten_cu} như cũ nha chị.")

    moi = gia_tri
    if moi == cu["ma_ncc"]:
        return _tin("Đây vẫn là nhà cung cấp cũ, em chưa đổi đơn ạ.")
    bg = luu_tru.doc_bang("BangGia")
    gia = bg[(bg["ma_nl"] == ma_nl) & (bg["ma_ncc"] == moi)]
    if len(gia) != 1:
        return _tin("⚠️ Em chưa xác định được giá bên mới.", "Em giữ nguyên đơn cũ nha chị.")
    try:
        dong_gia = gia.iloc[0]
        gia_moi = float(dong_gia["don_gia_vnd"])
        toi_thieu = float(_chu(dong_gia.get("so_luong_dat_toi_thieu")) or 0)
        if not math.isfinite(toi_thieu) or toi_thieu < 0:
            raise ValueError("Lượng tối thiểu không hợp lệ")
        sl = max(float(cu["so_luong"]), toi_thieu)
        tien = _thanh_tien(sl, gia_moi)
    except (KeyError, ValueError, TypeError, ArithmeticError):
        return _tin("⚠️ Bảng giá chưa hợp lệ, em giữ nguyên đơn cũ nha chị.")

    so = 2
    da_co = set(don["ma_don"])
    while f"{ma_don}-{so}" in da_co:
        so += 1
    ma_moi = f"{ma_don}-{so}"
    thay = dict(cu, ma_don=ma_moi, ma_ncc=moi, so_luong=sl, don_gia=gia_moi,
                thanh_tien=tien, ly_do=f"Thay cho {ten_cu} báo không giao được",
                muc="chan", ly_do_soat="Chưa kiểm soát xong", trang_thai="cho_duyet")

    # soat() tự đọc DonDeXuat. Phải bỏ chi phí dòng cũ trước để không tính hai lần.
    # Lưu cả hai dòng cùng lúc. Dòng mới bị chặn cho đến khi soát thành công.
    cap_nhat = pd.concat([don, pd.DataFrame([thay])], ignore_index=True)
    cap_nhat.at[i, "trang_thai"] = "da_bo"
    cap_nhat.at[i, "ly_do_soat"] = (_chu(cu["ly_do_soat"]) + " NCC cũ không giao được").strip()
    luu_tru.ghi_bang("DonDeXuat", cap_nhat)
    try:
        kq = _soat(cap_nhat.tail(1))[ma_nl]
        cap_nhat.at[len(don), "muc"] = kq["muc"]
        cap_nhat.at[len(don), "ly_do_soat"] = _chu(kq["ly_do_soat"])
        luu_tru.ghi_bang("DonDeXuat", cap_nhat)
    except Exception as loi:
        luu_tru.ghi_bang("DonDeXuat", bang_goc)
        _nhat_ky("doi_ncc_LOI", loi)
        return _tin("⚠️ Em chưa soát được đơn thay thế.", "Em đã giữ nguyên đơn cũ nha chị.")
    if kq["muc"] == "chan":
        return _gui_kem_nut(*dinh_dang_don(ma_moi))
    return _duyet(ma_moi, thay_ncc=True)


def _tim_ten(tu, danh_sach):
    """Khớp cả từ, ưu tiên tên đầy đủ. 'bơ' không khớp 'bột'."""
    tu = _khoa(tu)
    if not tu:
        return []
    khop = [k for k, v in danh_sach.items() if tu == _khoa(v)]
    return khop or [k for k, v in danh_sach.items() if f" {tu} " in f" {_khoa(v)} "]


def _tin_ncc(chu):
    f = getattr(lien_lac_ncc, "xu_ly_tra_loi", None)
    if not callable(f):
        return _tin("Phần đọc tin nhà cung cấp chưa sẵn sàng.")
    ten, _, tin = chu.partition(":")
    if not tin.strip():
        return _tin("Chị nhắn theo mẫu “ncc Minh Anh: bơ lạt hết rồi chị ơi” nha.")
    ma = _tim_ten(ten[3:], _ten_ncc())
    if len(ma) != 1:
        return _tin("Chị ghi rõ tên một nhà cung cấp giúp em nha.")
    don = _doc_don()
    ma_don = _moi_nhat(don[(don["ma_ncc"] == ma[0]) & (don["trang_thai"] == "da_gui")])
    if not ma_don:
        return _tin("Em chưa thấy đơn nào đã gửi cho bên này.")
    f(ma_don, ma[0], tin.strip())
    return ""


# ---------- Ngân sách và số đã chi: ưu tiên đúng hàm bên Kiểm soát ----------
def _trong_tuan(don, nay):
    ngay = don["ngay_lap"].astype(str).str[:10]
    return don[ngay.between(str(nay - timedelta(days=nay.weekday())), str(nay))]


def _so_tuan(don):
    nay = cau_hinh.hom_nay()
    ns, nguon = None, ""
    try:
        f = getattr(kiem_soat, "ngan_sach_tuan", None)
        cu = getattr(kiem_soat, "_ngan_sach_tuan", None)
        if callable(f):
            ns, nguon = f(nay)
        elif callable(cu):
            ns, nguon = cu(nay, luu_tru.doc_bang("BanHang"), luu_tru.doc_bang("DanhMucMon"))
        else:
            ns, nguon = getattr(cau_hinh, "NGAN_SACH_TUAN_VND", None), "cố định"
        ns = float(ns) if ns is not None else None
    except Exception as loi:
        _nhat_ky("ngan_sach_LOI", loi)
        ns = None
    tuan = _trong_tuan(don, nay)
    da = tuan[tuan["trang_thai"].isin(_DA_DUYET) & ~tuan["ma_don"].astype(str).str.endswith("-bu")]
    try:
        f = getattr(kiem_soat, "da_chi_tuan", None)
        cu = getattr(kiem_soat, "_da_duyet_trong_tuan", None)
        if callable(f):
            chi = float(f(nay))
        elif callable(cu):
            chi = float(cu(nay, don))
        else:
            chi = float(da["thanh_tien"].sum())
    except Exception as loi:
        _nhat_ky("da_chi_LOI", loi)
        chi = float(da["thanh_tien"].sum())
    return ns, nguon, chi, da, tuan[tuan["trang_thai"] == "cho_duyet"]


def _chi_tuan():
    ns, nguon, chi, da, cho = _so_tuan(_doc_don())
    ra = []
    if ns and ns > 0:
        muc = max(0, min(10, round(10 * chi / ns)))
        ra += [("🟩" if chi <= ns else "🟥") * muc + "⬜" * (10 - muc), f"{chi / ns:.0%} của ngân sách {_gon(ns)}"]
    elif ns == 0:
        ra.append("Ngân sách tuần này là 0đ.")
    else:
        ra.append("Em chưa lấy được ngân sách tuần này.")
    if not da.empty:
        ten = _ten_ncc()
        tong = da.groupby("ma_ncc")["thanh_tien"].sum().sort_values(ascending=False)
        ra += ["", "Đã chi cho:", *(f"• {ten.get(k, 'Nhà cung cấp')}: {_gon(v)}" for k, v in tong.items())]
    if not cho.empty:
        sau = chi + cho["thanh_tien"].sum()
        phan_tram = f" ({sau / ns:.0%})" if ns and ns > 0 else ""
        nhan = "đơn tối nay" if cho["ngay_lap"].astype(str).str[:10].eq(str(cau_hinh.hom_nay())).all() else "các đơn chờ"
        ra += ["", f"Nếu duyệt {nhan}: lên {_gon(sau)}{phan_tram}"]
    if ns is not None:
        ty = re.search(r"[\d.,]+\s*%", _chu(nguon))
        if "co dinh" in _bo_dau(nguon):
            ra += ["", "Em dùng ngân sách cố định của quán."]
        else:
            pct = ty[0] if ty else f"{float(getattr(cau_hinh, 'TY_LE_NGAN_SACH', 0.30)):.0%}"
            ra += ["", f"Ngân sách = {pct} doanh thu dự kiến tuần này."]
    return _tin(f"💰 Tuần này đã chi {_gon(chi)}", *ra)


# ---------- Sửa món ----------
def _chon_mon(ma_don, ma_nl=None):
    don = _doc_don()
    dong = don[don["ma_don"] == ma_don]
    loi = _kiem_tra_cho(dong)
    if loi:
        return loi
    if ma_nl is None:
        nut = [[(_mon(d), f"suamot:{ma_don}:{d['ma_nl']}")] for d in dong.to_dict("records")]
        return _gui_kem_nut(_tin("Chị muốn sửa món nào?"), nut)
    mon = dong[dong["ma_nl"] == ma_nl]
    if len(mon) != 1:
        return _tin("Em chưa xác định được món, chị chọn lại giúp em nha.")
    d = mon.iloc[0]
    _CHO_NHAP_SO.update(ma_don=ma_don, ma_nl=ma_nl)
    return _tin(f"Chị muốn đặt bao nhiêu {d['don_vi']} {d['ten_nl'].lower()}?",
                f"(đang {_so(d['so_luong'])} {d['don_vi']})")


def _sua_don(chu):
    m = re.fullmatch(r"(.+?)\s+([+-]?\d+(?:[.,]\d+)?\s*[a-zA-ZÀ-ỹ]*)", chu)
    if not m:
        return _tin("Chị nhắn tên món và số lượng mới nha.", "Ví dụ: sửa bột 300")
    don = _doc_don()
    ma = _moi_nhat(don[don["trang_thai"] == "cho_duyet"])
    if not ma:
        return _tin("Chưa có đơn nào đang chờ duyệt để sửa ạ.")
    dong = don[don["ma_don"] == ma]
    ten = dict(zip(dong["ma_nl"], dong["ten_nl"]))
    tu = m[1].strip().upper()
    ds = [tu] if tu in ten else _tim_ten(tu, ten)
    if not ds:
        return _tin("Đơn này không có món chị muốn sửa.", *_ke("Đơn gồm", ten.values()))
    if len(ds) > 1:
        return _chon_mon(ma)
    return _ap_dung_sua(ma, ds[0], _LUONG.fullmatch(m[2]))


def _ap_dung_sua(ma_don, ma_nl, nhap):
    # Đọc lại theo đúng đơn trên nút, kể cả khi đã xuất hiện một đơn mới hơn.
    don = _doc_don()
    cua_don = don["ma_don"] == ma_don
    loi = _kiem_tra_cho(don[cua_don])
    if loi:
        return loi
    dong = don[cua_don & (don["ma_nl"] == ma_nl)]
    if len(dong) != 1:
        return _tin("Em chưa xác định được món, chị chọn lại giúp em nha.")
    d = dong.iloc[0]
    dv = _chu(d["don_vi"])
    sl = float(nhap[1].replace(",", "."))
    if not math.isfinite(sl) or sl <= 0 or (nhap[2] and _khoa(nhap[2]) != _khoa(dv)):
        _CHO_NHAP_SO.update(ma_don=ma_don, ma_nl=ma_nl)
        return _tin(f"Chị nhập số lớn hơn 0 theo đơn vị {dv} giúp em nha.")
    tien = _thanh_tien(sl, d["don_gia"])
    if tien < 1:
        return _tin("Số lượng này quá nhỏ, chị kiểm tra lại nha.")
    i = dong.index[0]
    don["so_luong"] = don["so_luong"].astype(float)
    don.at[i, "so_luong"] = sl
    don.at[i, "thanh_tien"] = tien
    try:
        kq = _soat(don[cua_don])
    except Exception as loi:
        _nhat_ky("soat_LOI", loi)
        return _tin("⚠️ Em chưa kiểm soát lại được.", "Em vẫn giữ số lượng cũ nha chị.")
    for j in don.index[cua_don]:
        ket_qua = kq[don.at[j, "ma_nl"]]
        don.at[j, "muc"] = ket_qua["muc"]
        don.at[j, "ly_do_soat"] = _chu(ket_qua["ly_do_soat"])
    luu_tru.ghi_bang("DonDeXuat", don)
    ns, _, chi, _, _ = _so_tuan(don)
    ty = (chi + don.loc[cua_don, "thanh_tien"].sum()) / ns if ns and ns > 0 else None
    chan = [x for x in kq.values() if x["muc"] == "chan"]
    canh = [x for x in kq.values() if x["muc"] == "canh_bao"]
    bao = f"⛔ Còn {len(chan)} món cần sửa" if chan else "✅ Kiểm soát: ổn"
    if ty is not None:
        bao += f" · tổng chi tuần {ty:.0%} ngân sách nếu duyệt"
    luu_y = []
    for x in chan + canh:
        mon = don.loc[cua_don & (don["ma_nl"] == x["ma_nl"]), "ten_nl"].iloc[0]
        if x["muc"] == "chan":
            luu_y.append(f"⛔ {mon}: {_ly_do_ngan(x)}")
        else:
            them = "" if chan else " (vẫn duyệt được)"
            luu_y.append(f"⚠️ Còn lưu ý: {mon.lower()} {_ly_do_ngan(x)}{them}")
    tom = _tin(f"✏️ {d['ten_nl']}: từ {_so(d['so_luong'])} thành {_so(sl)} {dv}", bao, *luu_y)
    # Gửi đúng thứ tự: kết quả sửa trước, đơn có nút sau.
    tin, nut = dinh_dang_don(ma_don)
    if _gui(tom):
        tra_loi = _gui_kem_nut(tin, nut)
    else:
        tra_loi = tom + "\nChị bấm Đơn tối nay để xem lại nha."
    _nhat_ky("sua", f"{ma_don} {ma_nl}: {d['so_luong']} -> {sl}")
    return tra_loi


# ---------- Hỏi đáp ----------
def _giao_ngay_mai():
    mai = cau_hinh.hom_nay() + timedelta(days=1)
    don = _doc_don()
    giao = don[don["ngay_giao"].astype(str).str[:10] == str(mai)]
    da = giao[giao["trang_thai"] == "da_gui"]
    cho = giao[giao["trang_thai"] == "cho_duyet"]
    dang = giao[giao["trang_thai"] == "da_duyet"]
    ten = _ten_ncc()
    ra = []
    # Bên nào vừa giao đơn mới vừa giao bù thì cộng lại thành một mục: tổng trước, từng phần trong ngoặc
    con = giao[giao["trang_thai"].isin(["da_gui", "da_duyet", "cho_duyet"])]
    la_bu = con["ma_don"].map(_la_bu).astype(bool)
    hai_phan = [m for m in con["ma_ncc"].unique() if la_bu[con["ma_ncc"] == m].nunique() == 2]
    for ma in hai_phan:
        x = con[con["ma_ncc"] == ma]
        ra += ["", f"🚚 {ten.get(ma, 'Nhà cung cấp')}, đơn mới và giao bù chung một chuyến" + (" (đơn mới chưa duyệt)" if x["trang_thai"].eq("cho_duyet").any() else "")]
        for _, g in x.groupby("ma_nl", sort=False):
            b = float(g.loc[la_bu[g.index], "so_luong"].sum())
            m = float(g["so_luong"].sum()) - b
            ra.append(f"• {_mon({**g.iloc[0].to_dict(), 'so_luong': round(m + b, 3)})}" + (f" (đơn mới {_so(round(m, 3))}, bù {_so(round(b, 3))})" if m and b else " (bù)" if b else ""))
    n = da["ma_ncc"].nunique()
    da, cho, dang = (x[~x["ma_ncc"].isin(hai_phan)] for x in (da, cho, dang))
    for nhom, nhan in ((da, ""), (cho, " (chưa duyệt, chưa gửi NCC)"),
                       (dang, " (đã duyệt, cần kiểm tra việc gửi)")):
        for ma, ds in nhom.groupby("ma_ncc", sort=False):
            ra += ["", f"🚚 {ten.get(ma, 'Nhà cung cấp')}{nhan}", *(f"• {_mon(d)}" for d in ds.to_dict("records"))]
    dau = f"có {n} nơi giao" + (", còn đơn mới chờ chị duyệt" if giao["trang_thai"].eq("cho_duyet").any() else "") if n else "chưa có lịch giao chính thức"
    if n and not callable(getattr(thong_bao, "gui_ncc", None)):
        ra += ["", "Lịch dự kiến theo sổ, chưa kết nối điện thoại nhà cung cấp."]
    return _tin(f"📅 Sáng mai {mai:%d/%m} {dau}", *ra)


def _dien_dat(su_that):
    """AI chỉ diễn đạt lý do. Giữ nguyên số, đơn vị, thứ tự và phần kết luận."""
    if not su_that:
        return ""
    f = getattr(goi_ai, "hoi", None)
    if not callable(f):
        return su_that
    lenh = ("Viết lại lý do mua nguyên liệu cho dễ hiểu bằng một câu tiếng Việt, "
            "xưng em, gọi chị. Giữ nguyên mọi con số, đơn vị và thứ tự. "
            "Không suy đoán, không thêm dữ kiện, mã hay định dạng. Dữ kiện: " + su_that)
    try:
        tra_loi = f(lenh, tra_json=False, mau_gia=su_that, ai_goi="bot")
    except Exception:
        return su_that
    if not isinstance(tra_loi, str) or not tra_loi.strip() or len(tra_loi) > 240:
        return su_that
    # So chuỗi số nguyên vẹn: 0,5 khác 05 và 1,2 khác 12.
    so = r"[+-]?\d+(?:[.,/]\d+)*(?:\s*(?:%|đ|kg|gói|hộp|quả|lít|ngày|triệu|g\b))?"
    if (re.findall(so, tra_loi, re.I) != re.findall(so, su_that, re.I)
            or _MA.search(tra_loi) or re.search(r"[<>*#\n→]", tra_loi)):
        _nhat_ky("ai_so_la", "Giữ lời giải thích của Python")
        return su_that
    return _sach(tra_loi)


def _tu_hoi(chu):
    # Giữ dấu ở tên món để trả đúng "sữa" nếu người hỏi gõ có dấu.
    tu = re.findall(r"\w+", chu.lower())
    bo = {"sao", "tai", "vi", "ly", "do", "ma", "lai", "dat", "mua", "nhieu",
          "it", "vay", "the", "qua", "hom", "nay", "mai", "toi", "don",
          "hang", "chi", "em", "oi", "a", "nhe", "minh", "can", "phai", "gi",
          "nhu", "sang", "mot", "du", "nguyen", "lieu", "nao", "lam"}
    return " ".join(x for x in tu if _bo_dau(x) not in bo)


def _giai_thich(chu):
    don = _doc_don()
    con = don[don["trang_thai"].isin(["cho_duyet", *_DA_DUYET])]
    if con.empty:
        return _tin("Em chưa có đơn để giải thích.", "Chị nhắn “chạy ngay” để em lập đơn nha.")
    # Gộp món còn hiệu lực của tối đó, bao gồm những món đã đổi nhà cung cấp.
    ngay = con["ngay_lap"].astype(str).str[:10].max()
    dong = con[con["ngay_lap"].astype(str).str[:10] == ngay]
    nhan = "Đơn tối nay" if ngay == str(cau_hinh.hom_nay()) else f"Đơn tối {_ngay_ngan(ngay)}"
    tu = _tu_hoi(chu)
    if not tu:
        top = dong.sort_values("thanh_tien", ascending=False).head(3)
        return _tin(f"{len(top)} món có thành tiền cao nhất",
                    *(f"• {_mon(d)} · {_tien(d['thanh_tien'])}" for d in top.to_dict("records")))
    ds = _tim_ten(tu, dong["ten_nl"].to_dict())
    if not ds:
        mon = ", ".join(dict.fromkeys(str(v).lower() for v in dong["ten_nl"]))
        return _tin(f"{nhan} không có {_sach(tu)} ạ.", f"Đơn gồm: {mon}.")
    if len(ds) > 1:
        return _tin("Chị muốn hỏi món nào ạ?", ", ".join(dong.loc[ds, "ten_nl"]))
    d = dong.loc[ds[0]]
    ten = _ten_ncc()
    ten.update(dict(zip(dong["ma_nl"], dong["ten_nl"])))
    ly = _chu(d["ly_do"])
    # Sau khi sửa tay, lý do ban đầu có thể còn số lượng đặt cũ.
    ly = re.split(r"(?:→|->)\s*đặt\b", ly, flags=re.I)[0].strip()
    if ly.startswith("ĐƠN DEMO:"):
        ly = "Số lượng này thuộc đơn mẫu để chị kiểm tra trước khi duyệt."
    ly = don_vi.trong_cau(_sach(ly, ten))
    ngay_phu = re.search(r"(\d+)\s*ngày\s*(?:tới|tiếp theo)", ly, re.I)
    han = f" cho {ngay_phu[1]} ngày tới" if ngay_phu else ""
    dau = f"{d['ten_nl']}: đặt {_so(d['so_luong'])} {d['don_vi']}{han}"
    ra = [_dien_dat(ly) if ly else f"Dự kiến giao {_ngay_ngan(d['ngay_giao'])}, thành tiền {_tien(d['thanh_tien'])}."]
    truoc = don[(don["ma_nl"] == d["ma_nl"]) & don["trang_thai"].isin(_DA_DUYET)
                & (don["ngay_lap"].astype(str).str[:10] < ngay)]
    if not truoc.empty:
        cu = truoc[truoc["ma_don"] == _moi_nhat(truoc)].iloc[-1]
        ra.append(f"Lần trước ({_ngay_ngan(cu['ngay_lap'])}): {_so(cu['so_luong'])} {cu['don_vi']}.")
    else:
        ra.append("Em chưa thấy lần đặt trước của món này.")
    if d["muc"] != "on":
        ra.append(("⛔ " if d["muc"] == "chan" else "⚠️ ") + _ly_do_ngan(d))
    return _tin(dau, *ra)


# ---------- Hóa đơn: Thủ kho đọc, đối chiếu và ghi kho ----------
@_an_toan
def xu_ly_anh(anh: bytes) -> str:
    _CHO_NHAP_SO.clear()
    try:
        kq = thu_kho.doc_anh(anh)
        do_tin_cay = float(kq.get("do_tin_cay") or 0)
    except Exception as loi:
        _nhat_ky("doc_anh_LOI", loi)
        return _tin("Em chưa đọc được hóa đơn.", "Chị gửi lại ảnh sau ít phút nha.")
    if kq.get("loi_ai"):                 # lỗi của AI thì nói là AI, đừng đổ cho ảnh mờ
        return _tin("Em chưa đọc được phiếu này.", f"{kq['ghi_chu']}. Kho chưa ghi gì.")
    if not 0.7 <= do_tin_cay <= 1:
        return _tin("Ảnh hơi mờ, chị chụp lại giúp em nha.")
    dong = kq.get("dong") or []
    if not dong:
        return _tin("Em chưa thấy dòng hàng nào.", "Chị chụp rõ phần bảng hàng giúp em nha.")
    ma = uuid.uuid4().hex[:12]
    if not _gui(*_the_hoa_don(ma, kq)):
        return _tin("Em chưa gửi được nút xác nhận.", "Chưa ghi kho, chị gửi lại ảnh giúp em nha.")
    _CHO_XAC_NHAN[ma] = kq
    while len(_CHO_XAC_NHAN) > _TOI_DA_CHO:
        _CHO_XAC_NHAN.pop(next(iter(_CHO_XAC_NHAN)))
    _nhat_ky("doc_anh", f"{len(dong)} dòng, tin cậy {do_tin_cay}")
    return ""


def _the_hoa_don(ma, kq):
    """Bảng hàng đọc từ phiếu kèm nút xác nhận. Sửa số nhận thật xong thì gửi lại thẻ này."""
    dong, do_tin_cay = kq["dong"], float(kq.get("do_tin_cay") or 0)
    ten = _ten_ncc()
    ncc = ten.get(kq.get("ma_ncc")) or _sach(kq.get("ten_ncc")) or "chưa rõ nhà cung cấp"
    ra = []
    for d in dong:
        mon = _sach(d.get("ten_tren_anh")) or _sach(d.get("ten_nl")) or "Món chưa rõ tên"
        if d.get("ma_nl"):
            ten[d["ma_nl"]] = mon
        sl = _so(d["so_luong"]) if _chu(d.get("so_luong")) else "?"
        if d.get("nhan") is not None:
            sl = f"nhận {_so(d['nhan'])} {_chu(d.get('don_vi'))}, phiếu ghi {sl}"
        gia = _tien(d["don_gia"]) if _chu(d.get("don_gia")) else "chưa rõ giá"
        tien = " = " + _tien(d["thanh_tien"]) if _chu(d.get("thanh_tien")) else ""
        ra.append(f"• {mon}: {sl} {_chu(d.get('don_vi'))} × {gia}{tien}")
    if _chu(kq.get("ghi_chu")):
        ra.append("⚠️ " + _sach(kq["ghi_chu"], ten))
    doi_chieu = kq.get("so_voi_don") or []
    if isinstance(doi_chieu, str):
        doi_chieu = [doi_chieu]
    ra.extend("⚠️ " + _sach(cau, ten) for cau in doi_chieu if _chu(cau))
    if do_tin_cay < 0.85:
        ra.append("Em đọc chưa chắc lắm, chị xem kỹ giúp em.")
    tong = _gon(kq["tong_tien"]) if _chu(kq.get("tong_tien")) else "chưa rõ tổng tiền"
    tin = _tin(f"🧾 Hóa đơn {ncc} · {_ngay_ngan(kq.get('ngay'))} · {tong}", *ra)
    return tin, [[("✅ Đúng – ghi vào kho", f"dung:{ma}"), ("❌ Sai", f"sai:{ma}")], [("✏️ Số nhận khác phiếu", f"suanhan:{ma}")]]


def _chon_mon_nhan(ma):
    """Phiếu ghi một đằng, hàng tới một nẻo: chọn món rồi nhắn số đếm được."""
    kq = _CHO_XAC_NHAN.get(ma)
    if kq is None:
        return _xac_nhan_hoa_don(ma, True)               # đã ghi, đã bỏ, hoặc bot vừa khởi động lại: dùng chung câu trả lời
    return _gui_kem_nut(_tin("Món nào nhận khác với phiếu?"), [
        [(f"{_sach(d.get('ten_tren_anh'))}: phiếu ghi {_so(d['so_luong'])} {_chu(d.get('don_vi'))}", f"nhanmon:{ma}:{i}")]
        for i, d in enumerate(kq["dong"]) if d.get("ma_nl") and float(d.get("so_luong") or 0) > 0])


def _hoi_so_nhan(ma, i):
    kq = _CHO_XAC_NHAN.get(ma)
    if kq is None or not i.isdigit() or int(i) >= len(kq["dong"]):
        return _tin("Phiếu này không còn chờ xác nhận ạ.")
    d = kq["dong"][int(i)]
    _CHO_NHAP_SO.update(hoa_don=ma, dong=int(i))
    return _tin(f"Chị nhận thật bao nhiêu {_chu(d.get('don_vi'))} {_sach(d.get('ten_tren_anh')).lower()}?", "Chị nhắn một con số, không nhận được thì nhắn 0.")


def _ghi_so_nhan(ma, i, nhap):
    kq = _CHO_XAC_NHAN.get(ma)
    if kq is None:
        return _tin("Phiếu này không còn chờ xác nhận ạ.")
    d, chu = kq["dong"][i], nhap[1].replace(",", ".")
    dv = nhap[2].lower()
    if chu[0] in "+-" or dv and dv != _chu(d.get("don_vi")).lower():
        _CHO_NHAP_SO.update(hoa_don=ma, dong=i)
        return _tin(f"Chị nhắn số {_chu(d.get('don_vi'))} nhận được giúp em, ví dụ {_so(d['so_luong'])}.")
    nhan = float(chu)
    d["nhan"] = None if nhan == float(d["so_luong"]) else nhan
    return _gui_kem_nut(*_the_hoa_don(ma, kq))


def _xac_nhan_hoa_don(ma, dung):
    kq = _CHO_XAC_NHAN.pop(ma, None)
    if kq is None:
        if ma in _DA_XAC_NHAN:
            return _tin("Hóa đơn này đã ghi vào kho rồi ạ, em không ghi lần nữa." if _DA_XAC_NHAN[ma]
                        else "Hóa đơn này chị đã bấm Sai, em bỏ rồi ạ.")
        # Kết quả chờ chỉ nằm trong bộ nhớ, tắt bật bot là mất.
        return _tin("Em không còn giữ hóa đơn này vì bot vừa khởi động lại.",
                    "Chưa ghi kho. Chị gửi lại ảnh giúp em nha.")
    _DA_XAC_NHAN[ma] = dung
    try:
        truoc = thu_kho.da_nhap(kq) if dung else None
    except Exception as loi:
        _nhat_ky("kiem_trung_LOI", loi)
        truoc = None
    if truoc:
        return _tin(f"Hóa đơn này đã ghi vào kho lúc {truoc[11:16]} rồi ạ.", "Em không cộng lần nữa, tồn kho giữ nguyên.")
    if not dung:
        _nhat_ky("hoa_don_SAI", len(kq["dong"]))
        return _tin("Em đã bỏ kết quả, chưa ghi kho.", "Chị chụp lại rõ hơn giúp em nha.")
    try:
        lech = thu_kho.so_voi_don(kq)
    except Exception as loi:
        _nhat_ky("so_voi_don_LOI", loi)
        lech = {}
    try:
        ra = thu_kho.nhap_kho(kq, ten_anh="telegram")
        if ra is False:
            raise RuntimeError("Thủ kho chưa xác nhận")
    except Exception as loi:
        _nhat_ky("nhap_kho_LOI", loi)
        return _tin("⚠️ Em chưa xác nhận được việc ghi kho.", "Chị kiểm tra kho giúp em để tránh ghi trùng nha.")
    _nhat_ky("hoa_don_DUNG", len(kq["dong"]))
    ra = ra or {}
    cau = []
    for c in ra.get("cong", []):
        con = f", kho còn {don_vi.luong(c['ton'], c['don_vi'], c['ten_nl'], True)}" if "ton" in c else ""
        cau.append(f"• {c['ten_nl']}: +{_so(round(c['so_luong'], 2))} {c['don_vi']}{con}")
    if ra.get("chua_cong"):
        cau += ["", *_ke("⚠️ Chưa cộng được, em chưa khớp được tên hoặc đơn vị", [_sach(t) for t in ra["chua_cong"]])]
    if ra.get("cong") and not ra.get("da_tinh_ton"):
        cau.append("⚠️ Em đã lưu hóa đơn nhưng chưa tính lại được tồn kho.")
    so, vang = _cau_so_don(lech)
    khac = bool(lech and (lech["lech"] or vang or lech["ngoai"] or lech["doi"]))
    doi = thu_kho.tinh_du(kq)
    if doi and not lech:
        so += ["", *_cau_doi(doi)]
    if ra.get("da_tinh_ton") and _con_don_cho() and not khac:
        cau.append("Đơn đang chờ duyệt được lập trước khi có hàng này. Chị nhắn “chạy ngay” nếu muốn em tính lại.")
    nut = []
    if khac:
        hoi, nut = _hoi_chot(lech)
        so += ["", *hoi]
    tin = _tin(f"✅ Đã ghi {len(kq['dong'])} dòng của hóa đơn vào kho.", *cau, *so)
    return _gui_kem_nut(tin, nut) if nut else tin


def _hoi_chot(lech):
    """Kho đã ghi số nhận thật. Phần chênh là việc riêng với nhà cung cấp, chủ quán chọn cách chốt. Trả (các dòng, nút)."""
    ma = f"{lech['ma_don']}.{lech['ma_ncc']}"
    lech.setdefault("chot", {})
    _CHO_BAO[ma] = lech
    while len(_CHO_BAO) > _TOI_DA_CHO:
        _CHO_BAO.pop(next(iter(_CHO_BAO)))
    ten = _ten_ncc().get(lech["ma_ncc"], "nhà cung cấp")
    if "khuyen" not in lech:
        try:
            lech["khuyen"] = thu_kho.khuyen_chot(lech)
        except Exception as loi:
            _nhat_ky("khuyen_chot_LOI", loi)
            lech["khuyen"] = {}
    thieu, du = thu_kho.phan_lech(lech)
    dong, nut = [], []
    for loai, mon, dau in (("thieu", thieu, "Phần thiếu"), ("du", du, "Phần dư")):
        if not mon or loai in lech["chot"]:
            continue
        nen, vi_sao = lech["khuyen"].get(loai, ("", ""))
        if nen:
            dong.append(f"💡 {dau}: em khuyên {_CHOT[nen][1]}, vì {vi_sao}.")
        nut.append([(f"⭐ {_CHOT[m][0].split(' ', 1)[1]}" if m == nen else _CHOT[m][0], f"chot:{ma}:{m}") for m in (("bu", "khoi") if loai == "thieu" else ("giu", "tra"))])
    if not nut:
        nut = [[(f"📨 Báo {ten}", f"baoncc:{ma}")]]
    if thong_bao.NGUOI.get() != "chu":
        return [f"Em đã chuyển chỗ lệch cho chủ quán. Chủ quán chọn xong thì em nhắn {ten}."], nut
    return [*dong, f"Chị chọn xong thì em nhắn {ten}." if thieu or du else f"Chị bấm Báo để em nhắn {ten}."], nut


_CHOT = {"bu": ("🔁 Giao bù", "xin giao bù"), "khoi": ("✋ Khỏi bù", "khỏi bù"), "giu": ("👍 Giữ phần dư", "giữ lại"), "tra": ("↩️ Trả phần dư", "trả lại")}


def _chot_lech(ma, chon):
    """Chủ quán chọn xong mọi phần lệch thì mới nhắn nhà cung cấp, một tin duy nhất."""
    lech = _CHO_BAO.get(ma)
    if lech is None or chon not in _CHOT:
        return _bao_loi_ncc(ma) if lech is None else _tin("Em chưa hiểu nút này.")
    lech["chot"]["thieu" if chon in ("bu", "khoi") else "du"] = chon
    thieu, du = thu_kho.phan_lech(lech)
    if (thieu and "thieu" not in lech["chot"]) or (du and "du" not in lech["chot"]):
        dong, nut = _hoi_chot(lech)
        return _gui_kem_nut(_tin("Còn một phần nữa chị chọn giúp em", *dong), nut)
    return _bao_loi_ncc(ma)


def chot_tu_so(h: dict) -> str:
    """Mở lại việc chốt từ Sổ sách, phòng khi tin trong khung chat đã mất. h = một đơn trong so_sach.hanh_trinh."""
    goc = lambda d: {"ma_nl": d["ma_nl"], "ten_nl": d["ten_nl"], "don_vi": d["don_vi"], "dat": float(d["so_luong"]), "nhan": float(d["nhan"] or 0)}
    trong = [d for d in h["dong"] if d["so_luong"]]
    lech = {"ma_don": h["ma_don"], "ma_ncc": h["ma_ncc"], "khop": 0, "gia_nhe": [], "doi": [],
            "lech": [{**goc(d), "loai": "thieu" if d["lech"] < 0 else "du"} for d in trong if d["co_hd"] and d["lech"]],
            "vang": [goc(d) for d in trong if not d["co_hd"]],
            "ngoai": [{**goc(d), "so_luong": float(d["nhan"])} for d in h["dong"] if not d["so_luong"]]}
    cau, _ = _cau_so_don(lech)
    dong, nut = _hoi_chot(lech)
    return _gui_kem_nut(_tin("🧾 Hàng giao sai cần chốt", *cau, "", *dong), nut)


def _don_toi_nay_cho():
    """Đơn tối nay đã lập và còn chờ duyệt thì mới được tính lại."""
    don = _doc_don()
    don = don[don["ma_don"] == f"D{cau_hinh.hom_nay():%Y%m%d}"]
    return not don.empty and don["trang_thai"].eq("cho_duyet").all()


def _bao_loi_ncc(ma):
    """Chủ quán bấm Báo: nhắn nhà cung cấp chỗ lệch, trừ món không giao khỏi kho, tính lại đơn tối nay."""
    lech = _CHO_BAO.pop(ma, None)
    if lech is None:
        return _tin("Phiếu này đã báo rồi, hoặc bot vừa khởi động lại ạ.", "Em không nhắn lần nữa để tránh báo trùng.")
    ma_ncc, ten = lech["ma_ncc"], _ten_ncc().get(lech["ma_ncc"], "nhà cung cấp")
    don, chot = _doc_don(), lech.get("chot", {})
    if chot.get("thieu") == "bu":
        lech["ngay_bu"] = str(thu_kho.ngay_giao_bu(ma_ncc))
    giao = don[(don["ma_don"] == lech["ma_don"]) & (don["ma_ncc"] == ma_ncc)]["ngay_giao"]
    tin = lien_lac_ncc.soan_bao_loi(lech, str(giao.iloc[0])[:10] if len(giao) else "")
    gui_ncc = getattr(thong_bao, "gui_ncc", None)
    if callable(gui_ncc) and gui_ncc(ma_ncc, tin) is False:
        _CHO_BAO[ma] = lech                              # chưa đi thì cho bấm lại
        return _gui_kem_nut(_tin(f"⚠️ Em chưa nhắn được cho {ten}.", f"Lý do: {thong_bao.LY_DO_NCC}." if thong_bao.LY_DO_NCC else None),
                            [[(f"📨 Báo lại {ten}", f"baoncc:{ma}")]])
    cach = [{"bu": f"Phần thiếu hẹn giao bù sáng {_ngay_ngan(lech.get('ngay_bu'))}", "khoi": "Phần thiếu khỏi bù, tính vào đơn sau"}.get(chot.get("thieu")),
            {"giu": "Phần dư giữ lại, trả tiền theo số nhận", "tra": "Phần dư trả lại, chờ trừ tiền"}.get(chot.get("du"))]
    luu_tru.them_dong("TinNhanNCC", {"luc": cau_hinh.bay_gio().isoformat(), "ma_don": lech["ma_don"], "ma_ncc": ma_ncc,
                                     "chieu": "di", "noi_dung": tin, "loai": "bao_loi", "chi_tiet": ". ".join(c for c in cach if c)})
    if lech["vang"]:
        thu_kho.bao_khong_giao(lech["ma_don"], ma_ncc)
    if chot.get("du") == "tra":
        thu_kho.tra_lai_du(lech)
    if chot.get("thieu") == "bu":
        thu_kho.hen_giao_bu(lech)
    dau = f"📨 Đã báo {ten}" if callable(gui_ncc) else f"📝 Đã ghi sổ tin báo {ten}, chưa gửi vì chưa kết nối điện thoại"
    _gui(_tin(dau, *tin.split("\n")[1:-1]))
    thieu = [d for d in lech["lech"] if d["loai"] == "thieu"] + lech["vang"]
    if not _don_toi_nay_cho():
        ket = []
        if chot.get("thieu") == "bu":
            ket.append(f"Kho chỉ tính hàng đã nhận. Phần thiếu em ghi là đang về sáng {_ngay_ngan(lech['ngay_bu'])}, nên đơn tối nay không đặt trùng.")
        elif thieu:
            ket.append("Kho đã trừ phần thiếu. Lần lập đơn tới em tự tính từ số hàng thật.")
        if chot.get("du"):
            ket.append("Phần dư đã trừ khỏi kho, em ghi khoản chờ trừ tiền trong Công nợ." if chot["du"] == "tra" else "Phần dư nằm trong kho, tiền tính theo số nhận thật.")
        return _tin("✅ Kho và sổ đã khớp", *ket) if ket else ""
    loi = _chay_ngay()
    if loi or not thieu or chot.get("thieu") == "bu":
        return loi
    from mo_phong.ton_kho import doc_ton_kho
    don = _doc_don()
    moi = don[don["ma_don"] == f"D{cau_hinh.hom_nay():%Y%m%d}"].set_index("ma_nl")
    ton = doc_ton_kho(cau_hinh.hom_nay()).set_index("ma_nl")["ton_hien_tai"]
    return _tin(f"🔁 Phần {ten} giao thiếu, em tính lại rồi", *(
        f"• {d['ten_nl']}: " + (f"đơn tối nay đặt {_so(moi.at[d['ma_nl'], 'so_luong'])} {d['don_vi']}" if d["ma_nl"] in moi.index
                                else f"kho còn {don_vi.luong(ton[d['ma_nl']], d['don_vi'], d['ten_nl'], True)}, chưa cần đặt lại") for d in thieu),
                "Đơn mới ở ngay trên, chị xem rồi duyệt nha.")


def _cau_doi(doi):
    return [*(f"• {d['ten_nl']}: phiếu tính {_so(round(d['phieu'], 2))} {d['don_vi']}, nhận {_so(round(d['nhan'], 2))} {d['don_vi']}, tính dư {_tien(d['tien'])}" for d in doi),
            f"💵 Cần nhà cung cấp trừ lại {_tien(sum(d['tien'] for d in doi))}."]


def _cau_gia(d):
    """Giá tăng bao nhiêu, và một cái bánh tốn thêm bao nhiêu. Nhân viên chỉ thấy phần giá trên phiếu."""
    cau = f"• {d['ten_nl']}: lúc đặt {_tien(d['gia_dat'])}, hóa đơn ghi {_tien(d['gia_moi'])}, tăng {_so(round((d['gia_moi'] / d['gia_dat'] - 1) * 100, 1))}%"
    them = tu_van.ton_them(d["ma_nl"], d["gia_moi"] - d["gia_dat"]) if thong_bao.NGUOI.get() == "chu" else []
    return cau + (f". Mỗi cái {them[0][0].lower()} tốn thêm khoảng {_tien(round(them[0][1]))}" if them and them[0][1] >= 1 else "")


def _cau_so_don(lech):
    """Kết quả so hóa đơn với đơn đã đặt → các dòng cho chủ quán đọc."""
    if not lech:
        return [], []
    ten = _ten_ncc().get(lech["ma_ncc"], "Nhà cung cấp")
    luong = lambda x, dv: f"{_so(round(x, 2))} {dv}"
    cau = []
    for d in lech["lech"]:
        if d["loai"] == "thieu":
            cau.append(f"• {d['ten_nl']}: đặt {luong(d['dat'], d['don_vi'])}, giao {luong(d['nhan'], d['don_vi'])}, thiếu {luong(d['dat'] - d['nhan'], d['don_vi'])}")
        elif d["loai"] == "du":
            cau.append(f"• {d['ten_nl']}: đặt {luong(d['dat'], d['don_vi'])}, giao tới {luong(d['nhan'], d['don_vi'])}")
        else:
            cau.append(_cau_gia(d))
    vang = [f"{d['ten_nl']}: {luong(d['dat'], d['don_vi'])}" for d in lech["vang"]]
    if vang:
        cau += ["", *_ke("Chưa thấy trên hóa đơn", vang)]
    if lech["ngoai"]:
        cau += ["", *_ke("Không có trong đơn", [f"{d['ten_nl']}: {luong(d['so_luong'], d['don_vi'])}" for d in lech["ngoai"]])]
    if lech["doi"]:
        cau += ["", *_cau_doi(lech["doi"])]
    nhe = ["", "ℹ️ Giá tăng nhẹ so với lúc đặt:", *(_cau_gia(d) for d in lech["gia_nhe"])] if lech["gia_nhe"] else []
    if not cau:
        return ["", f"👍 {ten} giao đúng như đơn đã đặt.", *nhe], []
    return ["", f"⚠️ {ten} giao khác đơn đã đặt:", *cau, *nhe], vang


def _khong_giao(ma_don, ma_ncc):
    try:
        mon = thu_kho.bao_khong_giao(ma_don, ma_ncc)
    except Exception as loi:
        _nhat_ky("khong_giao_LOI", loi)
        return _tin("⚠️ Em chưa sửa được kho.", "Chị thử lại giúp em nha.")
    if not mon:
        return _tin("Các món này đã xử lý rồi ạ.")
    return _tin("✅ Em đã trừ ra khỏi kho", *(f"• {m}" for m in mon), "", "Tối nay lập đơn em sẽ tính lại từ số hàng thật.")


def _con_don_cho():
    try:
        return bool((_doc_don()["trang_thai"] == "cho_duyet").any())
    except Exception:
        return False


# ---------- Ba đầu vào theo GIAO_KEO ----------
@_an_toan
def xu_ly_nut(ma: str) -> str:
    _CHO_NHAP_SO.clear()
    viec, *p = (ma or "").split(":")
    if len(p) == 1 and p[0]:
        if viec == "duyet":
            return _duyet(p[0])
        if viec == "bo":
            return _bo(p[0])
        if viec in ("suamon", "sua"):
            return _chon_mon(p[0])
        if viec in ("dung", "sai"):
            return _xac_nhan_hoa_don(p[0], viec == "dung")
        if viec == "suanhan":
            return _chon_mon_nhan(p[0])
        if viec == "baoncc":
            return _bao_loi_ncc(p[0])
    if viec == "chot" and len(p) == 2 and all(p):
        return _chot_lech(*p)
    if viec == "nhanmon" and len(p) == 2 and all(p):
        return _hoi_so_nhan(*p)
    if viec == "khonggiao" and len(p) == 2 and all(p):
        return _khong_giao(*p)
    if viec == "suamot" and len(p) == 2 and all(p):
        return _chon_mon(*p)
    if viec in ("doi_ncc", "giu") and len(p) == 3 and all(p):
        return _tra_loi_ncc(*p, doi=viec == "doi_ncc")
    return _tin("Em chưa hiểu nút này, chị xem lại đơn nha.")


def _tua_ngay(t):
    """'sang ngày mai' · 'tua tới 14/07'. Trả None nếu không phải lệnh tua."""
    from datetime import date
    m = re.fullmatch(r"tua (?:toi|den) (?:ngay )?(\d{1,2})[/ -](\d{1,2})(?:[/ -]\d{4})?", t)
    if t not in ("sang ngay mai", "sang ngay moi", "qua ngay mai") and not m:
        return None
    from mo_phong import dong_ho
    try:
        loi = dong_ho.tua_toi(date(cau_hinh.hom_nay().year, int(m[2]), int(m[1]))) if m else dong_ho.sang_ngay_moi()
    except ValueError:
        return _tin("Em chưa hiểu ngày này.", "Chị nhắn kiểu “tua tới 14/07” nha.")
    return _tin(loi) if loi else ""


def _chay_ngay(don_mau=False):
    # Bản vòng 21h cũ ghi đè đơn cùng ngày. Không để lệnh chạy lại mở đơn đã gửi.
    ma = f"D{cau_hinh.hom_nay():%Y%m%d}"
    don = _doc_don()
    cu = don[don["ma_don"].astype(str).str.split("-").str[0] == ma]
    if not cu.empty and (cu["trang_thai"].isin(_DA_DUYET).any() or _da_ghi_tin_di(ma)):
        return _xem_don()
    try:
        import vong_21h
        chay = getattr(vong_21h, "chay_vong", None)
        if not callable(chay):
            return _tin("Phần lập đơn chưa sẵn sàng.")
        chay(don_mau=True) if don_mau else chay()
        return ""
    except Exception as loi:
        _nhat_ky("chay_ngay_LOI", loi)
        return _tin("⚠️ Em chưa lập được đơn.", "Chị thử lại sau giúp em nha.")


@_an_toan
def xu_ly_chu(chu: str) -> str:
    chu = " ".join((chu or "").split())
    if _CHO_NHAP_SO:
        cho = _CHO_NHAP_SO.copy()
        _CHO_NHAP_SO.clear()
        so = _LUONG.fullmatch(chu)
        if so and "hoa_don" in cho:
            return _ghi_so_nhan(cho["hoa_don"], cho["dong"], so)
        if so:
            return _ap_dung_sua(cho["ma_don"], cho["ma_nl"], so)
    t = _khoa(chu)
    if t == "chay ngay" or chu.lower() == "/chay":
        return _chay_ngay()
    if t in ("thu don loi", "thu don sai"):
        from mo_phong import ton_kho
        if ton_kho.dang_ban_ngay(cau_hinh.hom_nay()):
            return _tin("Đang ca ngày nên đội soạn đơn chưa vào làm.", "Chị bấm “Tới 21h” trước rồi thử đơn sai nha.")
        return _chay_ngay(don_mau=True)
    tua = _tua_ngay(_bo_dau(chu).lower())
    if tua is not None:
        return tua
    if t in ("don toi nay", "don", "xem don"):
        return _xem_don()
    if re.search(r"\b(nen lam gi|loi khuyen|tu van|khuyen gi|loi bao nhieu|loi nhuan)\b", t):
        return _tin(*tu_van.tin_nhan(tu_van.tu_van(cau_hinh.hom_nay())))
    if t == "gui hoa don":
        return _tin("Chị chụp thẳng tờ hóa đơn, đủ sáng, rồi gửi ảnh vào đây nha.")
    if t in ("giup", "help", "huong dan", "menu"):
        return _tin("Em có thể giúp chị", "• Sáng: gửi ảnh phiếu giao, bấm Đúng để ghi kho, chốt phần giao sai.",
                    "• Tối: nhắn “chạy ngay” để chốt ngày và lập đơn.",
                    "• Xem Đơn tối nay, rồi chọn Duyệt, Sửa món hoặc Bỏ.",
                    "• Hỏi tiền tuần này, mai giao gì, tuần này nên làm gì hoặc sao đặt nhiều bột.",
                    )
    if chu.lower().startswith("ncc "):
        return _tin_ncc(chu)
    if _bo_dau(chu).startswith("sua ") and not chu.lower().startswith("sữa "):
        return _sua_don(chu.split(" ", 1)[1])
    if "tuan" in t.split() and re.search(r"\b(tien|tieu|bao nhieu|chi phi|da chi|ngan sach)\b", t):
        return _chi_tuan()
    if "giao" in t.split() and re.search(r"\b(mai|ncc|nha cung cap)\b", t):
        return _giao_ngay_mai()
    if re.search(r"\b(sao|ly do)\b", t) and re.search(r"\b(dat|mua)\b", t):
        return _giai_thich(chu)
    return _tin("Em chưa hiểu câu này ạ.",
                "Chị bấm các nút bên dưới hoặc hỏi: tiền tuần này / mai giao gì / sao đặt nhiều bột.")


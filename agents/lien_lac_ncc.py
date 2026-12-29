"""Agent Liên lạc NCC (agents/lien_lac_ncc.py).

Làm 3 việc:
  1. soan_tin(ma_ncc, cac_dong)            -> soạn tin đặt hàng gửi NCC (mẫu câu cố định, không AI)
  2. phan_loai(tin_nhan)                   -> hiểu tin NCC nhắn lại thuộc loại nào (8 loại)
  3. xu_ly_tra_loi(ma_don, ma_ncc, tin)    -> phân loại + ghi sổ + báo chủ quán (kèm nút nếu cần)

Luật: chỉ gửi tin cho CHỦ QUÁN (thong_bao.gui). Không gửi NCC, không đổi trạng thái đơn,
không xử lý nút bấm. Số liệu (giá, % chênh, NCC thay thế) do Python tính.
"""
import html
import json
import math
import re
import unicodedata

import pandas as pd

import cau_hinh
import goi_ai
import luu_tru
import thong_bao

LOAI_HOP_LE = ("xac_nhan", "giao_thieu", "het_hang", "tang_gia",
               "doi_ngay_giao", "hoi_lai", "tu_choi", "khac")
LOAI = LOAI_HOP_LE   # test_giao_keo.py của Mẫn dùng tên này

_CHI_TIET_TRONG = {"mat_hang": None, "so_luong_con": None, "gia_moi": None, "ngay_giao_moi": None}


# ====================================================================== tiện ích nhỏ
def _s(v) -> str:
    """Giá trị bất kỳ -> chuỗi sạch ('' nếu None/NaN)."""
    if v is None:
        return ""
    if isinstance(v, float) and math.isnan(v):
        return ""
    return str(v).strip()


def _e(v) -> str:
    """Chuỗi an toàn để chèn vào tin Telegram kiểu HTML."""
    return html.escape(_s(v), quote=False)


def _bo_dau(chu) -> str:
    chu = _s(chu).replace("đ", "d").replace("Đ", "D")
    chu = unicodedata.normalize("NFD", chu)
    chu = "".join(c for c in chu if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", chu.lower()).strip()


_CHU_SO = {"mot": 1, "hai": 2, "ba": 3, "bon": 4, "tu": 4, "nam": 5, "sau": 6,
           "bay": 7, "tam": 8, "chin": 9, "muoi": 10}


def _thanh_so(v):
    """'34k' -> 34000.0 · '0,5' -> 0.5 · '34.000' -> 34000.0 · 'hai' -> 2.0 · không hiểu -> None."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return None if (isinstance(v, float) and math.isnan(v)) else float(v)
    s = _bo_dau(v)
    if not s:
        return None
    m = re.search(r"(\d+(?:[.,]\d+)*)\s*(k|nghin|ngan)?\b", s)
    if m:
        so, hau_to = m.group(1), m.group(2)
        if re.fullmatch(r"\d{1,3}([.,]\d{3})+", so):      # 34.000 / 1,200,000 = dấu ngăn nghìn
            n = float(re.sub(r"[.,]", "", so))
        else:
            n = float(so.replace(",", "."))
        return n * 1000 if hau_to else n
    for tu, gia_tri in _CHU_SO.items():
        if re.search(rf"\b{tu}\b", s):
            return float(gia_tri)
    return None


def _gia_tu(v):
    """Giá tiền (đồng). Số < 1000 coi như đơn vị 'k' (34 -> 34000)."""
    n = _thanh_so(v)
    if not n or n <= 0:
        return None
    if n < 1000:
        n *= 1000
    return int(round(n))


def _chuan_ngay(v):
    """Về dạng 'dd/mm' hoặc None."""
    s = _s(v)
    m = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", s)
    if m:
        return f"{int(m.group(3)):02d}/{int(m.group(2)):02d}"
    m = re.search(r"(\d{1,2})\s*[/-]\s*(\d{1,2})", s)
    if m:
        return f"{int(m.group(1)):02d}/{int(m.group(2)):02d}"
    return None


def _ngay_ngan(v) -> str:
    """'2022-07-04' -> 'sáng 04/07' ('' nếu không đọc được)."""
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", _s(v))
    return f"sáng {m.group(3)}/{m.group(2)}" if m else ""


def _so(x) -> str:
    """Số kiểu Việt: 5 · 0,5."""
    n = _thanh_so(x)
    if n is None:
        return "?"
    if n == int(n):
        return str(int(n))
    return f"{n:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def _tien(x) -> str:
    return f"{int(round(float(x))):,}".replace(",", ".") + "đ"


def _lam_tron(x: float) -> int:
    """Làm tròn nửa lên (7,14 -> 7 · 2,5 -> 3 · -2,5 -> -3)."""
    return int(math.floor(abs(x) + 0.5)) * (1 if x >= 0 else -1)


def _phan_tram(moi, cu) -> int:
    return _lam_tron((moi / cu - 1) * 100)


def _rut_gon(chu: str, toi_da: int) -> str:
    chu = re.sub(r"\s+", " ", _s(chu))
    return chu if len(chu) <= toi_da else chu[:toi_da - 3].rstrip() + "..."


def _records(x) -> list:
    if isinstance(x, pd.DataFrame):
        return x.to_dict("records")
    if isinstance(x, (list, tuple)):
        return [dict(r) for r in x]
    return []


def _log(viec: str, chi_tiet=""):
    try:
        luu_tru.ghi_nhat_ky("lien_lac_ncc", viec, chi_tiet)
    except Exception:
        pass


def _doc(ten: str) -> list:
    """Đọc 1 bảng qua luu_tru -> list dict. Lỗi thì trả [] (không làm sập)."""
    try:
        return _records(luu_tru.doc_bang(ten))
    except Exception as loi:
        _log(f"doc_{ten}_LOI", loi)
        return []


# ====================================================================== tên NCC
_TIEN_TO_LOAI_HINH = (("bo", "sua"), ("tong", "hop"), ("moi", "cho"))   # đã bỏ dấu


def _bang_ten() -> dict:
    """{ma_ncc: tên đầy đủ, đã bỏ đuôi '(tên giả)'}."""
    kq = {}
    for r in _doc("NhaCungCap"):
        ten = re.sub(r"\s*\([^)]*\)\s*$", "", _s(r.get("ten_ncc"))).strip()
        kq[_s(r.get("ma_ncc"))] = ten
    return kq


def _ten_rut(ten: str) -> str:
    tu = ten.split()
    for tien_to in _TIEN_TO_LOAI_HINH:
        k = len(tien_to)
        if len(tu) > k and tuple(_bo_dau(w) for w in tu[:k]) == tien_to:
            return " ".join(tu[k:])
    return ten


def _ten_ngan(ma_ncc, bang_ten: dict) -> str:
    """Tên ngắn nếu vẫn hiểu được (không trùng NCC khác), không thì tên đầy đủ. Không biết -> ''."""
    ma = _s(ma_ncc)
    day_du = bang_ten.get(ma, "")
    if not day_du:
        return ""
    ngan = _ten_rut(day_du)
    if ngan == day_du:
        return day_du
    trung = any(_ten_rut(t) == ngan for m, t in bang_ten.items() if m != ma)
    return day_du if trung else ngan


def _ten_hien(ma_ncc, bang_ten) -> str:
    return _ten_ngan(ma_ncc, bang_ten) or "Nhà cung cấp"


# ====================================================================== 1. SOẠN TIN
def soan_tin(ma_ncc: str, cac_dong: list, hang_bu: list = ()) -> str:
    """Tin đặt hàng gửi NCC. Mẫu câu cố định, không gọi AI. hang_bu: phần đã hẹn giao bù cùng buổi, nhắc lại để họ soạn chung một chuyến."""
    dong = _records(cac_dong)
    ten = _ten_ngan(ma_ncc, _bang_ten())
    chao = f"Chào {ten}," if ten else "Chào anh/chị,"
    sang = _ngay_ngan(dong[0].get("ngay_giao")) if dong else ""
    dau = f"{chao} {cau_hinh.TEN_QUAN} đặt hàng giao {sang}:" if sang else f"{chao} {cau_hinh.TEN_QUAN} đặt hàng:"
    muc = [f"- {_s(d.get('ten_nl'))}: {_so(d.get('so_luong'))} {_s(d.get('don_vi'))}".rstrip() for d in dong]
    if hang_bu:
        muc += ["Giao chung chuyến với phần bù đã hẹn:", *(f"- {_s(d.get('ten_nl'))}: {_so(d.get('so_luong'))} {_s(d.get('don_vi'))} (bù)" for d in hang_bu)]
    return "\n".join([dau] + muc + ["Anh/chị xác nhận giúp em nha. Cảm ơn!"])


def soan_bao_loi(lech: dict, ngay_giao="") -> str:
    """Tin báo nhà cung cấp phiếu giao không khớp đơn. lech lấy từ thu_kho.so_voi_don. Mẫu câu cố định, không gọi AI."""
    ten, ngay = _ten_ngan(lech["ma_ncc"], _bang_ten()), _ngay_ngan(ngay_giao)
    luong = lambda x, d: f"{_so(round(x, 2))} {d['don_vi']}"
    muc, loai = [], set()
    for d in lech["lech"]:
        loai.add(d["loai"])
        if d["loai"] == "gia":
            muc.append(f"- {d['ten_nl']}: lúc đặt {_tien(d['gia_dat'])}, phiếu ghi {_tien(d['gia_moi'])}")
        else:
            muc.append(f"- {d['ten_nl']}: đặt {luong(d['dat'], d)}, nhận {luong(d['nhan'], d)}, "
                       f"{'thiếu' if d['loai'] == 'thieu' else 'dư'} {luong(abs(d['dat'] - d['nhan']), d)}")
    muc += [f"- {d['ten_nl']}: đặt {luong(d['dat'], d)}, chưa nhận được" for d in lech["vang"]]
    muc += [f"- {d['ten_nl']}: nhận {luong(d['so_luong'], d)}, bên em không đặt" for d in lech["ngoai"]]
    muc += [f"- {d['ten_nl']}: phiếu tính tiền {luong(d['phieu'], d)}, nhận {luong(d['nhan'], d)}, tính dư {_tien(d['tien'])}" for d in lech.get("doi", [])]
    cuoi = []
    if lech.get("doi"):
        cuoi.append(f"Anh/chị trừ lại {_tien(sum(d['tien'] for d in lech['doi']))} giúp em nha.")
    chot = lech.get("chot", {})
    if "thieu" in loai or lech["vang"]:
        cuoi.append(f"Phần thiếu anh/chị giao bù giúp em {_ngay_ngan(lech['ngay_bu'])} nha." if chot.get("thieu") == "bu" else
                    "Phần thiếu anh/chị khỏi giao bù, cần thêm em sẽ đặt ở đơn sau. Em chỉ tính tiền hàng đã nhận.")
    if "du" in loai or lech["ngoai"]:
        cuoi.append({"giu": "Phần dư em giữ lại và trả tiền theo giá đã báo.", "tra": "Phần dư em gửi trả, anh/chị cho người qua lấy và trừ tiền phần đó giúp em."}
                    .get(chot.get("du"), "Lần sau anh/chị giao đúng số đặt giúp em nha."))
    if "gia" in loai:
        cuoi.append("Anh/chị xem lại giá giúp em nha.")
    dau = f"Chào {ten or 'anh/chị'}, hàng giao{' ' + ngay if ngay else ''} cho {cau_hinh.TEN_QUAN} chưa khớp đơn đặt:"
    return "\n".join([dau, *muc, *cuoi, "Cảm ơn!"])


def _vua_bao_loi(ma_ncc: str) -> bool:
    """Tin gần nhất mình gửi bên này là tin báo lỗi giao hàng (không phải đơn đặt)?"""
    di = [r for r in _doc("TinNhanNCC") if _s(r.get("ma_ncc")) == ma_ncc and r.get("chieu") == "di"]
    return bool(di) and _s(di[-1].get("loai")) == "bao_loi"


# ====================================================================== 2. PHÂN LOẠI
def _mon_het(t: str):
    """Nguyên liệu DUY NHẤT được nhắc trong tin (đã bỏ dấu). Không rõ → None, để AI đọc."""
    tu = t.split()
    ten = [_s(r.get("ten_nl")) for r in _doc("NguyenLieu")]
    khop = [x for x in ten if x and _bo_dau(x).split()[0] in tu]
    return khop[0] if len(khop) == 1 else None


def _tu_khoa(tin: str):
    """Bước 1: từ khóa nhanh cho tin rõ ràng. Không chắc -> None (sang AI)."""
    t = _bo_dau(tin)
    if re.search(r"\b(het hang|het roi|khong con)\b", t):
        return {"loai": "het_hang", "chi_tiet": dict(_CHI_TIET_TRONG)}
    if re.search(r"\bhet\b", t) and not re.search(r"\d|\?|\b(giao|chua|khong|ko|k|sap|gan)\b", t):
        mon = _mon_het(t)                             # "hết bơ lạt rồi", "bơ hết rồi chị"
        if mon:
            return {"loai": "het_hang", "chi_tiet": {**_CHI_TIET_TRONG, "mat_hang": mon}}
    if re.search(r"\b(tang gia|len gia)\b", t) or re.search(r"\blen\s*\d+(?:[.,]\d+)?\s*k\b", t):
        m = re.search(r"(\d+(?:[.,]\d+)?)\s*k\b", t)
        gia = _gia_tu(m.group(0)) if m else None
        if gia:                                   # có giá mới rõ ràng mới tin từ khóa
            return {"loai": "tang_gia", "chi_tiet": {**_CHI_TIET_TRONG, "gia_moi": gia}}
        return None
    # Câu đồng ý ngắn ("ok chị", "xác nhận", "dạ em xác nhận đơn nha") → khỏi chờ AI.
    # Có bất kỳ từ lạ nào ("không", "mốt", "20kg"...) thì để AI đọc.
    tu = re.findall(r"[a-z0-9]+", t)
    dong_y = {"ok", "oke", "oki", "okie", "dc", "duoc", "da", "vang"}
    dem = {"a", "nha", "nhe", "chi", "c", "em", "e", "anh", "ban", "xac", "nhan", "don", "roi", "giao", "mai", "sang", "ben"}
    if 1 <= len(tu) <= 8 and set(tu) <= dong_y | dem and (set(tu) & dong_y or "xac nhan" in t):
        return {"loai": "xac_nhan", "chi_tiet": dict(_CHI_TIET_TRONG)}
    return None


def _cau_lenh(tin: str) -> str:
    hom_nay = cau_hinh.hom_nay().strftime("%d/%m/%Y")
    return (
        "Bạn là trợ lý của tiệm bánh. Nhà cung cấp (NCC) vừa nhắn Zalo trả lời đơn đặt nguyên liệu. "
        "Tin có thể viết tắt, không dấu, sai chính tả.\n"
        "Phân loại vào ĐÚNG 1 trong 8 loại:\n"
        '- xac_nhan: đồng ý giao đúng đơn. Ví dụ: "ok mai e giao"\n'
        '- giao_thieu: chỉ giao được một phần. Ví dụ: "bot mi chi con 20kg thoi c"\n'
        '- het_hang: hết hàng, chưa có hàng. Ví dụ: "bo het r chi oi"\n'
        '- tang_gia: báo giá mới cao hơn. Ví dụ: "sua len 34k nha c"\n'
        '- doi_ngay_giao: giao ngày/giờ khác. Ví dụ: "mai e ban, t5 giao nha c"\n'
        '- hoi_lai: hỏi lại, cần chủ quán trả lời. Ví dụ: "c lay bo 5kg hay 1kg v"\n'
        '- tu_choi: không nhận đơn. Ví dụ: "don nho qua e ko giao dc"\n'
        '- khac: còn lại (khuyến mãi, chào hỏi...). Ví dụ: "co khuyen mai tet nha c"\n'
        "Trả về DUY NHẤT một JSON dạng:\n"
        '{"loai": "<1 trong 8 loại>", "chi_tiet": {"mat_hang": <tên món NCC nhắc tới hoặc null>, '
        '"so_luong_con": <số lượng NCC còn/giao được hoặc null>, '
        '"gia_moi": <giá mới, số đồng, 34k = 34000, hoặc null>, '
        '"ngay_giao_moi": <"dd/mm" hoặc null>}}\n'
        f"Hôm nay là {hom_nay}; nếu NCC nói 'mai', 'mốt'... hãy tính ra dd/mm. "
        "Thông tin tin nhắn không nói thì để null.\n"
        f"Tin nhắn của NCC: {json.dumps(tin, ensure_ascii=False)}"
    )


def _chuan_hoa(kq) -> dict:
    """Python chuẩn hóa kết quả (từ khóa hoặc AI) về đúng dạng giao kèo."""
    if not isinstance(kq, dict):
        return {"loai": "khac", "chi_tiet": {}}
    loai = _s(kq.get("loai")).lower()
    if loai not in LOAI_HOP_LE:
        loai = "khac"
    ct = kq.get("chi_tiet") if isinstance(kq.get("chi_tiet"), dict) else {}
    mat_hang = _s(ct.get("mat_hang"))
    sl = _thanh_so(ct.get("so_luong_con"))
    return {"loai": loai, "chi_tiet": {
        "mat_hang": mat_hang or None,
        "so_luong_con": sl,
        "gia_moi": _gia_tu(ct.get("gia_moi")),
        "ngay_giao_moi": _chuan_ngay(ct.get("ngay_giao_moi")),
    }}


def phan_loai(tin_nhan: str) -> dict:
    """Hiểu tin NCC -> {"loai": ..., "chi_tiet": {...}}. Không bao giờ làm sập."""
    tin = _s(tin_nhan)
    if not tin:
        return {"loai": "khac", "chi_tiet": {}}
    kq = _tu_khoa(tin)
    if kq is None:
        try:
            kq = goi_ai.hoi(_cau_lenh(tin), mau_gia={"loai": "khac", "chi_tiet": {}}, ai_goi="lien_lac_ncc")
        except Exception as loi:                      # gồm cả goi_ai.LoiAI
            _log("phan_loai_LOI", loi)
            return {"loai": "khac", "chi_tiet": {}}
    return _chuan_hoa(kq)


# ====================================================================== 3. XỬ LÝ TRẢ LỜI
def _don_gan_nhat(dong_all: list, ma_ncc: str):
    ma = [_s(r.get("ma_don")) for r in dong_all
          if _s(r.get("ma_ncc")) == ma_ncc and _s(r.get("trang_thai")) == "da_gui" and _s(r.get("ma_don"))]
    return max(ma) if ma else None


def _chon_mon(dong_don: list, mat_hang, tin: str) -> list:
    """Món bị ảnh hưởng. Không khớp được thì coi là tất cả dòng của NCC đó."""
    mh = _bo_dau(mat_hang)
    if mh:
        kq = [d for d in dong_don
              if _bo_dau(d.get("ten_nl")) and (mh in _bo_dau(d.get("ten_nl")) or _bo_dau(d.get("ten_nl")) in mh)]
    else:                                              # AI/từ khóa không nêu món: dò tên món trong tin
        t = _bo_dau(tin)
        kq = [d for d in dong_don if _bo_dau(d.get("ten_nl")) and _bo_dau(d.get("ten_nl")) in t]
    return kq or list(dong_don)


def _gia_hien_tai(bang_gia: list, ma_nl: str, ma_ncc: str, dong: dict):
    for r in bang_gia:
        if _s(r.get("ma_nl")) == ma_nl and _s(r.get("ma_ncc")) == ma_ncc:
            g = _thanh_so(r.get("don_gia_vnd"))
            if g:
                return g
    return _thanh_so(dong.get("don_gia")) or None


def _tim_thay_the(bang_gia: list, ma_nl: str, ma_ncc_cu: str, gia_toi_da=None):
    """NCC khác bán cùng món, giá thấp nhất. Nếu có gia_toi_da: chỉ nhận NCC RẺ HƠN mức đó."""
    tot = None
    for r in bang_gia:
        if _s(r.get("ma_nl")) != ma_nl or _s(r.get("ma_ncc")) == ma_ncc_cu:
            continue
        g = _thanh_so(r.get("don_gia_vnd"))
        if not g or g <= 0:
            continue
        if tot is None or g < tot["gia"]:
            tot = {"ma_ncc": _s(r.get("ma_ncc")), "gia": g, "don_vi": _s(r.get("don_vi_mua"))}
    if tot and gia_toi_da is not None and tot["gia"] >= gia_toi_da:
        return None
    return tot


def _mo_ta_chenh(pt: int, thap: str = "thấp hơn") -> str:
    if pt > 0:
        return f"cao hơn {pt}%"
    if pt < 0:
        return f"{thap} {abs(pt)}%"
    return "ngang giá"


def _ds_ten(mon: list) -> str:
    ten = [_s(d.get("ten_nl")).lower() for d in mon]
    return ", ".join(ten) if len(ten) <= 3 else f"{len(ten)} món"


def _bao_het(loai, ma_don, mon, ncc, bang_gia, bang_ten, ct, tin_nhan):
    """het_hang / tu_choi / giao_thieu."""
    nhieu = len(mon) > 1
    if loai == "het_hang":
        dau = f"📦 {_e(ncc)} báo HẾT {_e(_ds_ten(mon))}."
    elif loai == "giao_thieu":
        sl = ct.get("so_luong_con")
        if not nhieu and sl is not None:
            dau = f"📦 {_e(ncc)} chỉ giao được {_so(sl)} {_e(mon[0].get('don_vi'))} {_e(_ds_ten(mon))}."
        else:
            dau = f"📦 {_e(ncc)} chỉ giao thiếu {_e(_ds_ten(mon))}."
    else:
        dau = f"📦 {_e(ncc)} không nhận đơn: {_e(_rut_gon(tin_nhan, 60).rstrip('.!?'))}."
    dong_chu, nut = [], []
    for d in mon:
        ma_nl, ma_cu = _s(d.get("ma_nl")), _s(d.get("ma_ncc"))
        ten = _s(d.get("ten_nl")).lower()
        hau = f" ({ten})" if nhieu else ""
        gia_cu = _gia_hien_tai(bang_gia, ma_nl, ma_cu, d)
        tt = _tim_thay_the(bang_gia, ma_nl, ma_cu)
        hang = []
        if tt:
            ten_moi = _ten_hien(tt["ma_ncc"], bang_ten)
            cau = f"{_e(ten_moi)} có {_e(ten)}, {_tien(tt['gia'])}/{_e(tt['don_vi'])}"
            if gia_cu:
                cau += f" ({_mo_ta_chenh(_phan_tram(tt['gia'], gia_cu))})"
            dong_chu.append(cau + ".")
            hang.append((f"🔄 Đặt {ten_moi}{hau}", f"doi_ncc:{ma_don}:{ma_nl}:{tt['ma_ncc']}"))
        else:
            dong_chu.append(f"Chưa có nhà cung cấp khác bán {_e(ten)}, chị liên hệ thêm giúp em nha.")
        hang.append((f"Thôi{hau}", f"giu:{ma_don}:{ma_nl}:{loai}"))
        nut.append(hang)
    return "<b>" + dau + "</b>\n" + "\n".join(dong_chu), nut


def _bao_tang_gia(ma_don, mon, ncc, bang_gia, bang_ten, ct):
    nhieu = len(mon) > 1
    gia_moi = ct.get("gia_moi")
    dong_chu, nut = [], []
    dau = f"💸 {_e(ncc)} báo tăng giá {_e(_ds_ten(mon))}"
    if not nhieu and gia_moi:
        gia_cu0 = _gia_hien_tai(bang_gia, _s(mon[0].get("ma_nl")), _s(mon[0].get("ma_ncc")), mon[0])
        dau += f": {_tien(gia_moi)}"
        if gia_cu0:
            dau += f" ({_phan_tram(gia_moi, gia_cu0):+d}%)"
    dau += "."
    for d in mon:
        ma_nl, ma_cu = _s(d.get("ma_nl")), _s(d.get("ma_ncc"))
        ten = _s(d.get("ten_nl")).lower()
        hau = f" ({ten})" if nhieu else ""
        moc = gia_moi or _gia_hien_tai(bang_gia, ma_nl, ma_cu, d)   # so với GIÁ MỚI (hoặc giá cũ nếu NCC không nêu)
        tt = _tim_thay_the(bang_gia, ma_nl, ma_cu, gia_toi_da=moc) if moc else None
        hang = []
        if tt:
            ten_moi = _ten_hien(tt["ma_ncc"], bang_ten)
            dong_chu.append(f"{_e(ten_moi)} có {_e(ten)}, {_tien(tt['gia'])}/{_e(tt['don_vi'])} "
                            f"({_mo_ta_chenh(_phan_tram(tt['gia'], moc), 'rẻ hơn')}).")
            hang.append((f"🔄 Đặt {ten_moi}{hau}", f"doi_ncc:{ma_don}:{ma_nl}:{tt['ma_ncc']}"))
        hang.append((f"Vẫn đặt {ncc}{hau}", f"giu:{ma_don}:{ma_nl}:tang_gia"))
        nut.append(hang)
    tin = "<b>" + dau + "</b>"
    if dong_chu:
        tin += "\n" + "\n".join(dong_chu)
    return tin, nut


def _bao_ngan(ncc, tin_nhan):
    return f"<b>💬 {_e(ncc)} nhắn:</b> {_e(_rut_gon(tin_nhan, 120))}", []


def xu_ly_tra_loi(ma_don, ma_ncc: str, tin_nhan: str) -> dict:
    """NCC vừa nhắn -> phân loại, ghi sổ, báo chủ quán. Không gửi NCC, không đổi trạng thái đơn."""
    ma_ncc = _s(ma_ncc)
    bang_ten = _bang_ten()
    ncc = _ten_hien(ma_ncc, bang_ten)

    # 1) tìm đơn
    dong_all = _doc("DonDeXuat")
    ma_don = _s(ma_don) or _don_gan_nhat(dong_all, ma_ncc)
    dong_don = [r for r in dong_all if ma_don and _s(r.get("ma_don")) == ma_don and _s(r.get("ma_ncc")) == ma_ncc]

    # 2) phân loại + ghi sổ
    kq = phan_loai(tin_nhan)
    loai, ct = kq["loai"], kq["chi_tiet"]
    try:
        luu_tru.them_dong("TinNhanNCC", {
            "luc": cau_hinh.bay_gio().isoformat(), "ma_don": ma_don or "", "ma_ncc": ma_ncc,
            "chieu": "den", "noi_dung": tin_nhan, "loai": loai,
            "chi_tiet": json.dumps(ct, ensure_ascii=False)})
    except Exception as loi:
        _log("ghi_TinNhanNCC_LOI", loi)

    # 3) món bị ảnh hưởng + 4) NCC thay thế + 5) soạn tin báo chủ quán
    if not dong_don:
        mon, (tin, nut) = [], _bao_ngan(ncc, tin_nhan)
    else:
        mon = _chon_mon(dong_don, ct.get("mat_hang"), tin_nhan)
        bang_gia = _doc("BangGia")
        if loai in ("het_hang", "tu_choi", "giao_thieu"):
            tin, nut = _bao_het(loai, ma_don, mon, ncc, bang_gia, bang_ten, ct, tin_nhan)
        elif loai == "tang_gia":
            tin, nut = _bao_tang_gia(ma_don, mon, ncc, bang_gia, bang_ten, ct)
        elif loai == "xac_nhan" and _vua_bao_loi(ma_ncc):
            tin, nut = f"<b>✅ {_e(ncc)} đã nhận tin báo lỗi giao hàng.</b>", []
        elif loai == "xac_nhan":
            sang = _ngay_ngan(dong_don[0].get("ngay_giao"))
            tin, nut = f"<b>✅ {_e(ncc)} xác nhận giao {sang}.</b>" if sang else f"<b>✅ {_e(ncc)} xác nhận đơn.</b>", []
        elif loai == "doi_ngay_giao":
            moi = ct.get("ngay_giao_moi")
            tin, nut = (f"<b>🕒 {_e(ncc)} đổi ngày giao sang {moi}.</b>" if moi
                        else f"<b>🕒 {_e(ncc)} báo đổi ngày giao.</b>"), []
        else:
            tin, nut = _bao_ngan(ncc, tin_nhan)

    da_bao = False
    try:
        if nut:
            thong_bao.gui(tin, nut=nut)
        else:
            thong_bao.gui(tin)
        da_bao = True
    except Exception as loi:
        _log("gui_LOI", loi)

    ma_nl_anh_huong = []
    for d in mon:
        if _s(d.get("ma_nl")) not in ma_nl_anh_huong:
            ma_nl_anh_huong.append(_s(d.get("ma_nl")))
    return {"loai": loai, "chi_tiet": ct, "ma_don": ma_don, "mon_anh_huong": ma_nl_anh_huong,
            "da_bao_chu_quan": da_bao}

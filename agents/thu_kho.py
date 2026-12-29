"""AGENT THỦ KHO – bạn Thủ kho phụ trách.

Giao kèo (KHÔNG đổi tên hàm / tên trường; muốn đổi phải báo Mẫn):
    doc_anh(anh: bytes) -> dict
        {
          "ma_ncc": "NCC02" | None,
          "ngay": "2026-12-05",
          "dong": [{"ma_nl": "NL02"|None, "ten_tren_anh": "Bơ lạt", "so_luong": 1.0,
                    "don_vi": "kg", "don_gia": 210000, "thanh_tien": 210000}],
          "tong_tien": 1544000,
          "do_tin_cay": 0.0..1.0,       # < 0.7 → bot nhờ chủ quán chụp lại
          "ghi_chu": "Tổng tiền lệch 2.000đ so với cộng dòng"
        }
    nhap_kho(ket_qua: dict, ten_anh: str) -> dict   # ghi bảng NhapKho, cộng vào tồn

Cách chia việc: AI chỉ CHÉP chữ trên ảnh. Đổi số, dò mã, cộng tiền, chấm độ tin cậy
đều do Python làm.
"""
import re
import unicodedata
from datetime import timedelta, date
from difflib import SequenceMatcher

import pandas as pd

import cau_hinh
import don_vi
import luu_tru
from goi_ai import HetLuot, LoiAI
from goi_ai import doc_anh as ai_doc_anh

CAU_LENH = """Bạn đọc ảnh hóa đơn/phiếu giao hàng nguyên liệu làm bánh.
Nhiệm vụ duy nhất là CHÉP LẠI chữ và số đúng như in/viết trên ảnh.
- Không tự tính, không cộng, không làm tròn, không đổi đơn vị, không đoán.
- Số chép thành chuỗi, giữ nguyên dấu chấm, dấu phẩy. Ví dụ "1.544.000", "1,5".
- Ô nào trống hoặc không đọc được thì để "".
- Mỗi mặt hàng là 1 phần tử trong "dong", đủ từ trên xuống dưới.
  Không đưa dòng tiêu đề hay dòng tổng cộng vào "dong".
- "ten_ncc" là tên bên BÁN. "ngay" viết lại dạng YYYY-MM-DD (ngày in trên hóa đơn
  Việt Nam theo thứ tự ngày/tháng/năm).
- "doc_ro" là false nếu ảnh mờ, lóa, bị cắt mất phần nào, hoặc có chữ/số không chắc.
Chỉ trả JSON:
{"ten_ncc": "", "ngay": "", "dong": [{"ten_tren_anh": "", "so_luong": "",
"don_vi": "", "don_gia": "", "thanh_tien": ""}], "tong_tien": "", "doc_ro": true}"""

# Chỉ dùng khi không có khóa AI (AI_GIA)
_MAU_GIA = {
    "ten_ncc": "Bơ Sữa Minh Anh", "ngay": "2026-12-05",
    "dong": [{"ten_tren_anh": "Bơ lạt", "so_luong": "1", "don_vi": "kg",
              "don_gia": "210.000", "thanh_tien": "210.000"}],
    "tong_tien": "210.000", "doc_ro": True,
}

NGUONG_KHOP = 0.8      # tên giống nhau dưới mức này thì coi như không khớp


# ------------------------------------------------------------------ Đổi chữ → số
def _doc_tien(chu):
    """'1.544.000đ' → 1544000, '210k' → 210000. Không đọc được → None."""
    if isinstance(chu, (int, float)):
        return int(round(chu))
    s = str(chu or "").lower().replace(" ", "")
    s = re.sub(r"(vnđ|vnd|đồng|đ|d)$", "", s)
    nghin = s.endswith("k")
    if nghin:
        s = s[:-1]
        if re.fullmatch(r"\d{1,3}([.,]\d{3})+", s):      # '1.050k' = 1.050 nghìn = 1.050.000, không phải 1.050 đồng
            return int(re.sub(r"[.,]", "", s)) * 1000
        s = s.replace(",", ".")
        try:
            return int(round(float(s) * 1000))
        except ValueError:
            return None
    s = re.sub(r"[.,]\d{1,2}$", "", s)          # bỏ phần lẻ kiểu ',00'
    so = re.sub(r"\D", "", s)
    return int(so) if so else None


def _doc_so_luong(chu, don_gia=None, thanh_tien=None):
    """'1,5' → 1.5. Kiểu '1.000' hiểu được 2 cách → chọn cách khớp với tiền trên dòng."""
    if isinstance(chu, (int, float)):
        return float(chu)
    m = re.search(r"\d+(?:[.,]\d+)*", str(chu or ""))
    if not m:
        return None
    s = m.group(0)
    cach_doc = []
    if re.fullmatch(r"\d{1,3}([.,]\d{3})+", s):          # có thể là hàng nghìn
        cach_doc.append(float(re.sub(r"[.,]", "", s)))
    if s.count(".") + s.count(",") <= 1:                 # có thể là số lẻ
        cach_doc.append(float(s.replace(",", ".")))
    if not cach_doc:
        return None
    if don_gia and thanh_tien:
        return min(cach_doc, key=lambda x: abs(x * don_gia - thanh_tien))
    return cach_doc[-1]


# ------------------------------------------------------------------ So khớp tên
def _chuan_hoa(chu):
    """Chữ thường, bỏ dấu, bỏ quy cách gói (25kg, 1l) và ký tự lạ."""
    s = unicodedata.normalize("NFD", str(chu or "").lower().replace("đ", "d"))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = re.sub(r"\d+(?:[.,]\d+)?\s*(kg|gr|g|ml|lit|l)\b", " ", s)
    return " ".join(re.findall(r"[a-z0-9]+", s))


def _diem_giong(ten_anh, ten_bang):
    a, b = _chuan_hoa(ten_anh), _chuan_hoa(ten_bang)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    # 'Bột mì số 8' không được khớp với 'Bột mì số 11'
    if not set(re.findall(r"\d+", b)) <= set(re.findall(r"\d+", a)):
        return 0.0
    if f" {b} " in f" {a} ":                  # trên ảnh ghi thêm hãng, loại...
        return 0.9 + 0.09 * len(b) / len(a)   # tên trong bảng càng dài càng được ưu tiên
    return SequenceMatcher(None, a, b).ratio()


def _tim_ma(ten, bang, cot_ma, cot_ten):
    """Trả mã giống nhất. Không đủ giống, hoặc 2 mã ngang nhau → None."""
    if bang.empty:
        return None
    diem = {}
    for ma, ten_bang in zip(bang[cot_ma], bang[cot_ten]):
        if pd.isna(ma) or pd.isna(ten_bang):
            continue
        # thử cả tên đầy đủ lẫn tên bỏ phần trong ngoặc
        ngan = re.sub(r"\(.*?\)", " ", str(ten_bang))
        d = max(_diem_giong(ten, ten_bang), _diem_giong(ten, ngan))
        ma = str(ma).strip()
        diem[ma] = max(d, diem.get(ma, 0))
    xep = sorted(diem.items(), key=lambda x: x[1], reverse=True)
    if not xep or xep[0][1] < NGUONG_KHOP:
        return None
    if len(xep) > 1 and xep[0][1] - xep[1][1] < 0.02:
        return None
    return xep[0][0]


# ------------------------------------------------------------------ Hàm chính
def _ket_qua_loi(ghi_chu):
    return {"ma_ncc": None, "ngay": "", "dong": [], "tong_tien": 0,
            "do_tin_cay": 0.0, "ghi_chu": ghi_chu}


def _tien_vn(so):
    return f"{so:,}".replace(",", ".") + "đ"


def doc_anh(anh: bytes) -> dict:
    mime = "image/png" if anh[:4] == b"\x89PNG" else "image/jpeg"
    try:
        tho = ai_doc_anh(anh, CAU_LENH, mime=mime, mau_gia=_MAU_GIA, ai_goi="thu_kho")
    except HetLuot as loi:
        return {**_ket_qua_loi(str(loi)), "loi_ai": True}
    except LoiAI:
        return {**_ket_qua_loi("AI đang bận hoặc lỗi, gửi lại ảnh sau ít phút"), "loi_ai": True}
    if not isinstance(tho, dict):
        return _ket_qua_loi("AI trả sai định dạng, chụp lại giúp mình")

    nguyen_lieu = luu_tru.doc_bang("NguyenLieu")
    nha_cung_cap = luu_tru.doc_bang("NhaCungCap")

    ghi_chu = []
    dong = []
    thieu = 0          # số dòng đọc không đủ
    lech_dong = 0      # số dòng mà số lượng × đơn giá ≠ thành tiền
    for d in tho.get("dong") or []:
        if not isinstance(d, dict):
            thieu += 1
            continue
        if not any(str(d.get(k) or "").strip() for k in ("ten_tren_anh", "so_luong", "don_gia", "thanh_tien")):
            continue       # dòng kẻ sẵn để trống trên phiếu, AI chép lại thành dòng rỗng. Sót hàng thật thì tổng tiền sẽ lệch
        ten = str(d.get("ten_tren_anh") or "").strip()
        don_gia = _doc_tien(d.get("don_gia"))
        thanh_tien = _doc_tien(d.get("thanh_tien"))
        so_luong = _doc_so_luong(d.get("so_luong"), don_gia, thanh_tien)
        if not ten or not so_luong or thanh_tien is None:
            thieu += 1
        if so_luong and don_gia and thanh_tien is not None:
            if abs(so_luong * don_gia - thanh_tien) > 1000:
                lech_dong += 1
                ghi_chu.append(f"Dòng '{ten}': số lượng × đơn giá không bằng thành tiền")
        dong.append({
            "ma_nl": _tim_ma(ten, nguyen_lieu, "ma_nl", "ten_nl"),
            "ten_tren_anh": ten,
            "so_luong": so_luong or 0.0,
            "don_vi": str(d.get("don_vi") or "").strip(),
            "don_gia": don_gia or 0,
            "thanh_tien": thanh_tien or 0,
        })

    ma_ncc = _tim_ma(tho.get("ten_ncc"), nha_cung_cap, "ma_ncc", "ten_ncc")

    ngay = str(tho.get("ngay") or "").strip()
    try:
        ngay = date.fromisoformat(ngay).isoformat()
    except ValueError:
        ngay = ""

    tong_cong = sum(d["thanh_tien"] for d in dong)
    tong_tien = _doc_tien(tho.get("tong_tien"))

    # --- Chấm độ tin cậy: trừ nhẹ cho lỗi nhỏ, chặn trần cho lỗi nặng ---
    do_tin_cay = 1.0
    tran = 1.0

    if ma_ncc is None:
        do_tin_cay -= 0.05
        ghi_chu.append("Chưa nhận ra nhà cung cấp")
    chua_khop = [d["ten_tren_anh"] for d in dong if d["ma_nl"] is None]
    if chua_khop:
        do_tin_cay -= 0.05
        ghi_chu.append("Chưa có mã nguyên liệu: " + ", ".join(chua_khop))
    if not ngay:
        do_tin_cay -= 0.1
        ghi_chu.append("Không đọc được ngày")
    if lech_dong:
        do_tin_cay -= 0.15

    if tong_tien is None:
        tran = min(tran, 0.6)
        ghi_chu.append("Không đọc được tổng tiền")
    elif tong_tien != tong_cong:
        lech = abs(tong_tien - tong_cong)
        ghi_chu.append(f"Tổng tiền lệch {_tien_vn(lech)} so với cộng dòng")
        if lech <= 0.01 * tong_tien:
            do_tin_cay -= 0.15
        else:                                   # lệch nhiều: có thể sót dòng
            tran = min(tran, 0.6)
    if thieu:
        tran = min(tran, 0.6)
        ghi_chu.append(f"{thieu} dòng đọc không đủ")
    if tho.get("doc_ro") not in (True, "true"):
        tran = min(tran, 0.5)
        ghi_chu.append("Ảnh mờ hoặc bị cắt")
    if not dong:
        tran = 0.0
        ghi_chu.append("Không đọc được dòng hàng nào")
    if cau_hinh.AI_GIA:
        ghi_chu.append("AI GIẢ: đây là hóa đơn mẫu, không phải ảnh thật")

    return {
        "ma_ncc": ma_ncc,
        "ngay": ngay,
        "dong": dong,
        "tong_tien": tong_tien or 0,
        "do_tin_cay": round(max(0.0, min(do_tin_cay, tran)), 2),
        "ghi_chu": "; ".join(ghi_chu),
    }


def _cong_kho(d, nl):
    """Đổi số lượng trên hóa đơn sang đơn vị của kho. None = không đổi chắc chắn được, không cộng bừa."""
    ma = d.get("ma_nl")
    if not ma or ma not in nl.index:
        return None
    try:
        q = float(d.get("so_luong") or 0)
    except (TypeError, ValueError):
        return None
    if q <= 0:
        return None
    kho = _chuan_hoa(nl.at[ma, "don_vi_mua"])
    dv = _chuan_hoa(d.get("don_vi")) or kho
    if dv == kho:
        return q
    if kho == "kg":
        if dv in ("g", "gr", "gram"):
            return q / 1000
        if dv in ("kilogram", "kilogam", "ky", "ki", "can"):
            return q
        bao = re.search(r"(\d+(?:[.,]\d+)?)\s*kg", f"{d.get('don_vi')} {d.get('ten_tren_anh')}".lower())
        if bao:                                       # "bao 25kg"
            return q * float(bao.group(1).replace(",", "."))
    if kho == "qua" and dv in ("trung", "cai"):
        return q
    if kho == "hop" and dv in ("l", "lit"):          # hộp 1 lít
        return q
    return None


def _nhan_va_phieu(d, nl):
    """(lượng NHẬN THẬT, lượng phiếu tính tiền), theo đơn vị của kho. Chủ quán không sửa thì hai số bằng nhau. (None, None) = không đổi được."""
    phieu = _cong_kho(d, nl)
    if phieu is None or d.get("nhan") is None:
        return phieu, phieu
    return phieu * float(d["nhan"]) / float(d["so_luong"]), phieu


def tinh_du(ket_qua: dict) -> list:
    """Món phiếu tính tiền NHIỀU hơn số nhận thật → khoản cần nhà cung cấp trừ lại. [{ten_nl, don_vi, phieu, nhan, tien}]"""
    nl = luu_tru.doc_bang("NguyenLieu").set_index("ma_nl")
    ra = []
    for d in ket_qua.get("dong", []):
        nhan, phieu = _nhan_va_phieu(d, nl)
        if phieu and phieu - nhan > 0.005:
            ra.append({"ma_nl": d["ma_nl"], "ten_nl": nl.at[d["ma_nl"], "ten_nl"], "don_vi": nl.at[d["ma_nl"], "don_vi_mua"], "phieu": phieu, "nhan": nhan,
                       "tien": round(float(d.get("thanh_tien") or 0) * (phieu - nhan) / phieu)})
    return ra


def da_nhap(ket_qua: dict):
    """Hóa đơn y hệt (cùng NCC, ngày, các dòng) đã ghi rồi → trả lúc ghi. Tránh gửi 2 lần thành cộng 2 lần."""
    cu = luu_tru.doc_bang("NhapKho")
    if cu.empty or not ket_qua.get("ma_ncc") or not ket_qua.get("ngay"):
        return None
    def goi(ds):
        return sorted((str(m or ""), round(float(q or 0), 3), round(float(t or 0))) for m, q, t in ds)
    moi = goi((d.get("ma_nl"), d.get("so_luong"), d.get("thanh_tien")) for d in ket_qua.get("dong", []))
    cu = cu[(cu["ma_ncc"] == ket_qua["ma_ncc"]) & (cu["ngay_hoa_don"].astype(str).str[:10] == ket_qua["ngay"])]
    for luc, g in cu.fillna("").groupby("luc"):
        if goi(zip(g["ma_nl"], g["so_luong"], g["thanh_tien"])) == moi:
            return str(luc)
    return None


def so_voi_don(ket_qua: dict) -> dict:
    """So hóa đơn vừa đọc với đơn đã đặt của cùng NCC, giao trong 2 ngày gần đây. Gọi TRƯỚC nhap_kho.

    Trả {"ma_don": ..., "lech": [{"loai": "thieu"|"du"|"gia", ...}], "vang": [món có trong đơn mà hóa đơn không có],
         "ngoai": [món không có trong đơn], "khop": số món đúng, "gia_nhe": [món tăng giá dưới 5%],
         "doi": khoản phiếu tính dư, xem tinh_du}. Không có đơn nào để so → {}.
    """
    from mo_phong import ton_kho
    don, ngay, ma_ncc = luu_tru.doc_bang("DonDeXuat"), cau_hinh.hom_nay(), ket_qua.get("ma_ncc")
    if don.empty or not ma_ncc:
        return {}
    giao = pd.to_datetime(don["ngay_giao"], errors="coerce").dt.date
    don = don[(don["ma_ncc"] == ma_ncc) & don["trang_thai"].isin(["da_duyet", "da_gui"])
              & (giao <= ngay) & (giao >= ngay - timedelta(days=2))]
    if don.empty:
        return {}
    # Hàng giao bù về cùng buổi với đơn mới thì chung một phiếu: gộp mọi đơn giao cùng ngày của bên này
    don = don[don["ngay_giao"].astype(str).str[:10] == str(don["ngay_giao"].iloc[-1])[:10]]
    if pd.Timestamp(don["ngay_giao"].iloc[0]).date() < ngay and not set(don["ma_nl"]) & {d.get("ma_nl") for d in ket_qua.get("dong", [])}:
        return {}                              # chuyến của hôm trước mà không trùng món nào: đây là hàng khác, đừng bắt lỗi thiếu chuyến cũ
    ma_don = max(don["ma_don"].astype(str), key=lambda m: (not ton_kho.la_giao_bu(m), m))
    don = don.groupby("ma_nl", sort=False).agg({"ten_nl": "last", "don_vi": "last", "so_luong": "sum", "thanh_tien": "sum", "ngay_giao": "last"})
    nl = luu_tru.doc_bang("NguyenLieu").set_index("ma_nl")
    nhan, gia, ngoai = {}, {}, []
    for d in ket_qua.get("dong", []):
        q, phieu = _nhan_va_phieu(d, nl)
        if q is None:
            continue
        if d["ma_nl"] not in don.index:
            ngoai.append({"ma_nl": d["ma_nl"], "ten_nl": nl.at[d["ma_nl"], "ten_nl"], "so_luong": q, "don_vi": nl.at[d["ma_nl"], "don_vi_mua"]})
            continue
        nhan[d["ma_nl"]] = nhan.get(d["ma_nl"], 0) + q
        gia[d["ma_nl"]] = float(d.get("thanh_tien") or 0) / phieu
    # NCC giao làm nhiều chuyến, mỗi chuyến một hóa đơn: cộng cả phần đã nhập trước đó
    cu = luu_tru.doc_bang("NhapKho")
    if len(cu) and "cong_kho" in cu.columns:
        n = pd.to_datetime(cu["ngay_kho"], errors="coerce").dt.date
        cu = cu[(cu["ma_ncc"] == ma_ncc) & (n >= pd.Timestamp(don["ngay_giao"].iloc[0]).date())]
        truoc = pd.to_numeric(cu["cong_kho"], errors="coerce").fillna(0).groupby(cu["ma_nl"]).sum().to_dict()
    else:
        truoc = {}
    lech, vang, nhe, khop = [], [], [], 0
    for ma, o in don.iterrows():
        dat = float(o["so_luong"])
        co = nhan.get(ma, 0) + truoc.get(ma, 0)
        goc = {"ma_nl": ma, "ten_nl": o["ten_nl"], "don_vi": o["don_vi"], "dat": dat, "nhan": co}
        if ma not in nhan:
            if ma not in truoc:
                vang.append(goc)
            continue
        dung = True
        if abs(co - dat) > 0.01 * dat:
            lech.append({**goc, "loai": "thieu" if co < dat else "du"})
            dung = False
        gia_dat = float(o["thanh_tien"]) / dat
        if gia[ma] > gia_dat * 1.05:
            lech.append({**goc, "loai": "gia", "gia_dat": round(gia_dat), "gia_moi": round(gia[ma])})
            dung = False
        elif gia[ma] > gia_dat * 1.005:                   # tăng ít: không coi là lỗi, nhưng chủ quán phải biết
            nhe.append({**goc, "gia_dat": round(gia_dat), "gia_moi": round(gia[ma])})
        khop += dung
    return {"ma_don": ma_don, "ma_ncc": ma_ncc, "lech": lech, "vang": vang, "ngoai": ngoai, "khop": khop,
            "gia_nhe": nhe, "doi": tinh_du(ket_qua)}


def bao_khong_giao(ma_don: str, ma_ncc: str) -> list:
    """Chủ quán xác nhận NCC không giao các món chưa thấy trên hóa đơn → không tính vào kho nữa. Trả tên các món."""
    don, cu, ngay = luu_tru.doc_bang("DonDeXuat"), luu_tru.doc_bang("NhapKho"), cau_hinh.hom_nay()
    don = don[(don["ma_ncc"] == ma_ncc) & don["trang_thai"].isin(["da_duyet", "da_gui"])]
    goc = don[don["ma_don"] == ma_don]
    if goc.empty:
        return []
    giao = pd.Timestamp(goc["ngay_giao"].iloc[0]).date()
    don = don[don["ngay_giao"].astype(str).str[:10] == str(giao)].drop_duplicates("ma_nl")      # gồm cả hàng giao bù về cùng buổi
    co = set()
    if len(cu):
        co = set(cu[(cu["ma_ncc"] == ma_ncc) & (pd.to_datetime(cu["ngay_kho"], errors="coerce").dt.date >= giao)]["ma_nl"].dropna())
    vang = don[~don["ma_nl"].isin(co)]
    if vang.empty:
        return []
    luc = cau_hinh.bay_gio().strftime("%Y-%m-%d %H:%M:%S")
    luu_tru.them_dong("NhapKho", [{"luc": luc, "anh": "", "ma_ncc": ma_ncc, "ma_nl": r.ma_nl, "ten_tren_anh": r.ten_nl, "so_luong": 0,
                                   "don_vi": r.don_vi, "thanh_tien": 0, "trang_thai": "khong_giao", "ngay_kho": f"{ngay:%Y-%m-%d}",
                                   "cong_kho": 0} for r in vang.itertuples()])
    from mo_phong.ton_kho import cap_nhat_ton_kho
    cap_nhat_ton_kho(ngay)
    luu_tru.ghi_nhat_ky("thu_kho", "khong_giao", f"{ma_don} {ma_ncc}: {len(vang)} món")
    return vang["ten_nl"].tolist()


DU_LAU, DU_TIEN = 14, 200_000          # phần dư đủ dùng hơn 14 ngày VÀ từ 200.000đ trở lên thì giữ là chôn tiền


def _bot_lo(lo, bot: float, cu_truoc: bool):
    """Bớt `bot` khỏi cột lo của sổ kho. cu_truoc=True: đem dùng (lô gần hết hạn trước). False: hàng vừa về chưa có thật (lô mới nhất)."""
    if not isinstance(lo, str) or not lo:
        return lo
    con = sorted([a, float(q)] for a, q in (x.split(":") for x in lo.split(";")))
    for l in con if cu_truoc else reversed(con):
        lay = min(l[1], bot)
        l[1], bot = l[1] - lay, bot - lay
    return ";".join(f"{a}:{q:.6g}" for a, q in con if q > 1e-9)


def khuyen_chot(lech: dict) -> dict:
    """Phần giao sai nên chốt sao với nhà cung cấp. {"thieu": ("bu"|"khoi", vì sao), "du": ("giu"|"tra", vì sao)}, chỉ có mục nào đang lệch.

    Thiếu: thử soạn đơn tối nay như thể không có hàng bù. Món thiếu mà tối nay BUỘC phải đặt lại thì xin bù (khỏi đặt lại, khỏi lo mức
    tối thiểu), chưa tới lúc đặt thì khỏi bù. Dư: phần dư làm hàng hết hạn, quán không dùng, hoặc chôn tiền lâu thì trả, còn lại thì giữ.
    """
    import so_sach
    from agents import du_bao, mua_hang
    from mo_phong import ton_kho
    thieu, du = phan_lech(lech)
    if not thieu and not du:
        return {}
    nay = cau_hinh.hom_nay()
    db, ton = du_bao.du_bao(ton_kho.ngay_chot(nay) + timedelta(days=1)), ton_kho.doc_ton_kho(nay)
    can = mua_hang._nhu_cau_theo_nl(db, luu_tru.doc_bang("DinhLuong"), luu_tru.doc_bang("NguyenLieu").set_index("ma_nl"))
    so = lambda x: f"{x:.1f}".removesuffix(".0").replace(".", ",")
    ten = lambda d: d["ten_nl"].split(" (")[0].lower()
    tien_chu = lambda t: so(t / 1e6) + " triệu" if t >= 1e6 else f"{round(t / 1000)}.000đ"

    def bot(bang, theo, cu_truoc):
        return bang.assign(ton_hien_tai=[max(0.0, float(r.ton_hien_tai) - theo.get(r.ma_nl, 0)) for r in bang.itertuples()],
                           lo=[_bot_lo(r.lo, theo.get(r.ma_nl, 0), cu_truoc) for r in bang.itertuples()])
    ra = {}
    if thieu:
        vang = {d["ma_nl"]: d["dat"] for d in lech["vang"]}      # chưa thấy trên phiếu thì sổ còn đang tạm tính là đã về
        that = bot(ton, vang, False)
        ngay = mua_hang.du_dung_may_ngay(db, that)
        toi = bot(that, {m: v[nay][0] for m, v in can.items() if nay in v}, True)      # đang ca ngày: trừ phần sẽ bán hôm nay
        mai = db[pd.to_datetime(db["ngay"]).dt.date > nay]
        buoc = {d["ma_nl"] for d in mua_hang.lap_don(mai, toi, nay) if "chưa gấp" not in str(d["ly_do"])}
        gap = min(thieu, key=lambda d: (d["ma_nl"] not in buoc, ngay.get(d["ma_nl"], 99)))
        n = ngay.get(gap["ma_nl"])
        if gap["ma_nl"] in buoc:
            ra["thieu"] = ("bu", f"{ten(gap)} chỉ còn đủ dùng {so(n)} ngày, không bù thì tối nay cũng phải đặt lại")
        elif n is None:
            ra["thieu"] = ("khoi", f"mấy ngày tới quán chưa dùng tới {ten(gap)}")
        else:
            ra["thieu"] = ("khoi", f"{ten(gap)} còn đủ dùng {so(n)} ngày, chưa tới lúc phải đặt lại")
    if du:
        ngay, gia = mua_hang.du_dung_may_ngay(db, ton), so_sach.gia_mua()
        hu, hu_goc = mua_hang.sap_hu(db, ton), mua_hang.sap_hu(db, bot(ton, {d["ma_nl"]: d["chenh"] for d in du}, False))
        tra, giu = [], []
        for d in du:
            m = d["ma_nl"]
            them, tien, n = hu.get(m, 0) - hu_goc.get(m, 0), d["chenh"] * float(gia.get(m, 0)), ngay.get(m)
            if n is None:
                tra.append((tien, f"mấy ngày tới quán chưa dùng tới {ten(d)}"))
            elif them >= max(0.05, 0.1 * d["chenh"]):
                tra.append((tien, f"khoảng {don_vi.luong(them, d['don_vi'], d['ten_nl'])} {ten(d)} sẽ hết hạn trước khi dùng kịp"))
            elif n > DU_LAU and tien >= DU_TIEN:
                tra.append((tien, f"{ten(d)} đã đủ dùng {so(n)} ngày, giữ thêm là nằm {tien_chu(tien)} trong kho"))
            else:
                giu.append((n, f"{ten(d)} dùng hết trong khoảng {so(n)} ngày, vẫn còn hạn"))
        ra["du"] = ("tra", max(tra)[1]) if tra else ("giu", max(giu)[1])
    return ra


def phan_lech(lech: dict) -> tuple:
    """(các món thiếu, các món dư) trong kết quả so_voi_don. Mỗi món: ma_nl, ten_nl, don_vi, chenh."""
    mon = lambda d, chenh: {"ma_nl": d["ma_nl"], "ten_nl": d["ten_nl"], "don_vi": d["don_vi"], "chenh": chenh}
    return ([mon(d, d["dat"] - d["nhan"]) for d in lech["lech"] if d["loai"] == "thieu"] + [mon(d, d["dat"]) for d in lech["vang"]],
            [mon(d, d["nhan"] - d["dat"]) for d in lech["lech"] if d["loai"] == "du"] + [mon(d, d["so_luong"]) for d in lech["ngoai"]])


def ngay_giao_bu(ma_ncc: str) -> date:
    """Hẹn giao bù chuyến gần nhất nhà cung cấp chạy được."""
    from agents import mua_hang
    return mua_hang._ngay_ve(cau_hinh.hom_nay(), mua_hang._doc_ncc()[ma_ncc])


def hen_giao_bu(lech: dict) -> date:
    """Ghi phần thiếu thành một chuyến "đang về" riêng. Kho chưa cộng, agent Mua hàng thấy đang về nên không đặt lại món đó."""
    from mo_phong import ton_kho
    don, giao, ma_ncc = luu_tru.doc_bang("DonDeXuat"), ngay_giao_bu(lech["ma_ncc"]), lech["ma_ncc"]
    ma = lech["ma_don"].removesuffix(ton_kho.DUOI_BU) + ton_kho.DUOI_BU
    if ((don["ma_don"] == ma) & (don["ma_ncc"] == ma_ncc)).any():                # bù mà vẫn thiếu thì mở chuyến bù nữa
        ma = f"{lech['ma_don'].split('-')[0]}-{cau_hinh.hom_nay():%d%m}{ton_kho.DUOI_BU}"
    cu = don[(don["ma_ncc"] == ma_ncc)].drop_duplicates("ma_nl", keep="last").set_index("ma_nl")
    dong = []
    for d in phan_lech(lech)[0]:
        gia = float(cu.at[d["ma_nl"], "don_gia"])
        dong.append({"ma_don": ma, "ngay_lap": f"{cau_hinh.hom_nay()}", "ma_nl": d["ma_nl"], "ten_nl": d["ten_nl"], "ma_ncc": ma_ncc, "so_luong": round(d["chenh"], 3),
                     "don_vi": d["don_vi"], "don_gia": gia, "thanh_tien": round(gia * d["chenh"]), "ngay_giao": str(giao), "ly_do": "Giao bù phần thiếu của chuyến trước",
                     "muc": "on", "ly_do_soat": "", "trang_thai": "da_gui"})
    luu_tru.them_dong("DonDeXuat", dong)
    from mo_phong.ton_kho import cap_nhat_ton_kho
    cap_nhat_ton_kho(cau_hinh.hom_nay())
    luu_tru.ghi_nhat_ky("thu_kho", "hen_giao_bu", f"{ma} {ma_ncc}: {len(dong)} món, giao {giao}")
    return giao


def tra_lai_du(lech: dict) -> None:
    """Trả phần dư: kho chỉ giữ đúng số đặt. Phiếu đã tính tiền phần này nên nó tự thành khoản chờ nhà cung cấp trừ lại."""
    nhap = luu_tru.doc_bang("NhapKho")
    cong = pd.to_numeric(nhap["cong_kho"], errors="coerce").fillna(0).astype(float)
    if "cong_phieu" not in nhap:
        nhap["cong_phieu"] = cong
    for d in phan_lech(lech)[1]:
        con = d["chenh"]
        for i in reversed(nhap.index[(nhap["ma_ncc"] == lech["ma_ncc"]) & (nhap["ma_nl"] == d["ma_nl"])]):
            bot = min(con, cong[i])
            cong[i] -= bot
            con -= bot
            if cong[i] <= 0.0005:
                cong[i] = 0.0
                nhap.loc[i, "trang_thai"] = "khong_giao"
            if con <= 0.0005:
                break
    nhap["cong_kho"] = cong
    luu_tru.ghi_bang("NhapKho", nhap)
    from mo_phong.ton_kho import cap_nhat_ton_kho
    cap_nhat_ton_kho(cau_hinh.hom_nay())
    luu_tru.ghi_nhat_ky("thu_kho", "tra_lai_du", f"{lech['ma_don']} {lech['ma_ncc']}")


def nhap_kho(ket_qua: dict, ten_anh: str = "") -> dict:
    """Ghi bảng NhapKho rồi tính lại tồn. Trả {"cong": [...], "chua_cong": [tên], "da_tinh_ton": bool}."""
    luc = cau_hinh.bay_gio().strftime("%Y-%m-%d %H:%M:%S")
    ngay = cau_hinh.hom_nay()
    nl = luu_tru.doc_bang("NguyenLieu").set_index("ma_nl")
    dong, cong, chua = [], [], []
    for d in ket_qua.get("dong", []):
        q, phieu = _nhan_va_phieu(d, nl)
        if q is None:
            chua.append(d.get("ten_tren_anh") or "món chưa rõ tên")
        else:
            cong.append({"ma_nl": d["ma_nl"], "ten_nl": nl.at[d["ma_nl"], "ten_nl"], "so_luong": q,
                         "don_vi": nl.at[d["ma_nl"], "don_vi_mua"]})
        dong.append({
            "luc": luc, "anh": ten_anh, "ma_ncc": ket_qua.get("ma_ncc"),
            "ngay_hoa_don": ket_qua.get("ngay"), "ma_nl": d.get("ma_nl"),
            "ten_tren_anh": d.get("ten_tren_anh"), "so_luong": d.get("so_luong"),
            "don_vi": d.get("don_vi"), "don_gia": d.get("don_gia"),
            "thanh_tien": d.get("thanh_tien"), "do_tin_cay": ket_qua.get("do_tin_cay"),
            "trang_thai": "khong_giao" if q == 0 else "da_xac_nhan", "ngay_kho": f"{ngay:%Y-%m-%d}", "cong_kho": q or 0, "cong_phieu": phieu or 0, "doi": ""})
    luu_tru.them_dong("NhapKho", dong)
    da_tinh = False
    if cong:
        try:
            from mo_phong.ton_kho import cap_nhat_ton_kho
            ton = cap_nhat_ton_kho(ngay).set_index("ma_nl")["ton_hien_tai"]
            for c in cong:
                c["ton"] = float(ton[c["ma_nl"]])
            da_tinh = True
        except Exception as loi:                      # đã ghi sổ rồi, chỉ là chưa tính lại được tồn
            luu_tru.ghi_nhat_ky("thu_kho", "tinh_ton_LOI", loi)
    luu_tru.ghi_nhat_ky("thu_kho", "nhap_kho", f"{ten_anh}: {len(dong)} dòng, cộng kho {len(cong)}")
    return {"cong": cong, "chua_cong": chua, "da_tinh_ton": da_tinh}

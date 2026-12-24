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
import luu_tru
from goi_ai import LoiAI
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
        s = s[:-1].replace(",", ".")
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
    except LoiAI:
        return _ket_qua_loi("AI đang bận hoặc lỗi, gửi lại ảnh sau ít phút")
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
         "ngoai": [món không có trong đơn], "khop": số món đúng}. Không có đơn nào để so → {}.
    """
    don, ngay, ma_ncc = luu_tru.doc_bang("DonDeXuat"), cau_hinh.hom_nay(), ket_qua.get("ma_ncc")
    if don.empty or not ma_ncc:
        return {}
    giao = pd.to_datetime(don["ngay_giao"], errors="coerce").dt.date
    don = don[(don["ma_ncc"] == ma_ncc) & don["trang_thai"].isin(["da_duyet", "da_gui"])
              & (giao <= ngay) & (giao >= ngay - timedelta(days=2))]
    if don.empty:
        return {}
    don = don[don["ma_don"] == don["ma_don"].iloc[-1]].drop_duplicates("ma_nl", keep="last").set_index("ma_nl")
    nl = luu_tru.doc_bang("NguyenLieu").set_index("ma_nl")
    nhan, gia, ngoai = {}, {}, []
    for d in ket_qua.get("dong", []):
        q = _cong_kho(d, nl)
        if q is None:
            continue
        if d["ma_nl"] not in don.index:
            ngoai.append({"ten_nl": nl.at[d["ma_nl"], "ten_nl"], "so_luong": q, "don_vi": nl.at[d["ma_nl"], "don_vi_mua"]})
            continue
        nhan[d["ma_nl"]] = nhan.get(d["ma_nl"], 0) + q
        gia[d["ma_nl"]] = float(d.get("thanh_tien") or 0) / q
    # NCC giao làm nhiều chuyến, mỗi chuyến một hóa đơn: cộng cả phần đã nhập trước đó
    cu = luu_tru.doc_bang("NhapKho")
    if len(cu) and "cong_kho" in cu.columns:
        n = pd.to_datetime(cu["ngay_kho"], errors="coerce").dt.date
        cu = cu[(cu["ma_ncc"] == ma_ncc) & (n >= pd.Timestamp(don["ngay_giao"].iloc[0]).date())]
        truoc = pd.to_numeric(cu["cong_kho"], errors="coerce").fillna(0).groupby(cu["ma_nl"]).sum().to_dict()
    else:
        truoc = {}
    lech, vang, khop = [], [], 0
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
        khop += dung
    return {"ma_don": str(don["ma_don"].iloc[0]), "ma_ncc": ma_ncc, "lech": lech, "vang": vang, "ngoai": ngoai, "khop": khop}


def bao_khong_giao(ma_don: str, ma_ncc: str) -> list:
    """Chủ quán xác nhận NCC không giao các món chưa thấy trên hóa đơn → không tính vào kho nữa. Trả tên các món."""
    don, cu, ngay = luu_tru.doc_bang("DonDeXuat"), luu_tru.doc_bang("NhapKho"), cau_hinh.hom_nay()
    don = don[(don["ma_don"] == ma_don) & (don["ma_ncc"] == ma_ncc) & don["trang_thai"].isin(["da_duyet", "da_gui"])]
    if don.empty:
        return []
    giao = pd.Timestamp(don["ngay_giao"].iloc[0]).date()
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


def nhap_kho(ket_qua: dict, ten_anh: str = "") -> dict:
    """Ghi bảng NhapKho rồi tính lại tồn. Trả {"cong": [...], "chua_cong": [tên], "da_tinh_ton": bool}."""
    luc = cau_hinh.bay_gio().strftime("%Y-%m-%d %H:%M:%S")
    ngay = cau_hinh.hom_nay()
    nl = luu_tru.doc_bang("NguyenLieu").set_index("ma_nl")
    dong, cong, chua = [], [], []
    for d in ket_qua.get("dong", []):
        q = _cong_kho(d, nl)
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
            "trang_thai": "da_xac_nhan", "ngay_kho": f"{ngay:%Y-%m-%d}", "cong_kho": q or 0})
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

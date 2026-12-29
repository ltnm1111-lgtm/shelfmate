"""Cách ĐỌC một số lượng cho người trong bếp hiểu. Sổ kho vẫn giữ số lẻ để trừ cho đúng, ở đây chỉ đổi cách hiện.

  trứng  8,70 quả  → 9 quả             (công thức dùng 0,1 quả mỗi bánh nên sổ có số lẻ, còn người thì đếm quả)
  men    10,93 gói → 10 gói 460 g      (gói đang mở thì cân phần còn lại)
  sữa    2,32 hộp  → 2 hộp 320 ml
  bột    256,66 kg → 256,7 kg          (từ 10 trở lên chỉ cần một số lẻ; phiếu và đơn thì giữ hai số)
"""
import re

import luu_tru

NGUYEN = {"quả"}                       # đếm từng cái, không có nửa
LE_BUOC = 10                           # phần lẻ của gói, hộp làm tròn tới 10 g hoặc 10 ml


def _gon(x, le=2) -> str:
    s = f"{float(x):.{le}f}"
    s = s.rstrip("0").rstrip(".") if "." in s else s
    return ("0" if s in ("", "-0") else s).replace(".", ",")


def quy_doi(don_vi: str, ten: str = "") -> tuple:
    """(một gói bằng bao nhiêu, đơn vị nhỏ) của gói, hộp. Hàng tính theo kg, quả thì (0, "")."""
    if don_vi == "kg" or don_vi in NGUYEN:
        return 0, ""
    nl = luu_tru.doc_bang("NguyenLieu")
    nl = nl[nl["don_vi_mua"] == don_vi]
    dung = nl[nl["ten_nl"] == ten]
    nl = dung if len(dung) else nl
    # nhiều món cùng gọi là "gói" mà cỡ khác nhau, lại không biết đang nói món nào, thì thôi không đổi
    if nl[["quy_doi_1_don_vi_mua", "don_vi_dinh_luong"]].drop_duplicates().shape[0] != 1 or float(nl["quy_doi_1_don_vi_mua"].iloc[0]) <= 1:
        return 0, ""
    return float(nl["quy_doi_1_don_vi_mua"].iloc[0]), str(nl["don_vi_dinh_luong"].iloc[0])


def tach(x, don_vi: str, ten: str = "") -> tuple:
    """10,93 gói → (10, 470, "g"). Hàng không chia được gói và phần lẻ thì (x, 0, "")."""
    co, nho = quy_doi(don_vi, ten)
    if not co:
        return float(x), 0, ""
    tong = round(float(x) * co / LE_BUOC) * LE_BUOC
    return int(tong // co), int(round(tong % co)), nho


def luong(x, don_vi: str, ten: str = "", kho: bool = False) -> str:
    """Số lượng kèm đơn vị. kho=True: số tồn, số dùng (ước chừng); False: số trên đơn, trên phiếu (giữ hai số lẻ)."""
    x, don_vi = float(x), str(don_vi or "").strip()
    if x < 0:
        return "-" + luong(-x, don_vi, ten, kho)
    if don_vi in NGUYEN:
        return f"dưới 1 {don_vi}" if 0.005 <= x < 0.5 else f"{int(x + 0.5)} {don_vi}"
    if abs(x - round(x)) > 0.005:
        nguyen, le, nho = tach(x, don_vi, ten)
        if nho:
            return " ".join(p for p in (f"{nguyen} {don_vi}" if nguyen or not le else "", f"{le} {nho}" if le else "") if p)
    return f"{_gon(x, 1 if kho and x >= 10 else 2)} {don_vi}".strip()


def trong_cau(cau: str) -> str:
    """Sửa các số lẻ của quả, gói, hộp nằm sẵn trong một câu: "Tồn 8.7 quả" → "Tồn 9 quả"."""
    return re.sub(r"(?<![\d.,])(\d+[.,]\d+) (quả|gói|hộp)(?!\w)", lambda m: luong(m[1].replace(",", "."), m[2], kho=True), str(cau))

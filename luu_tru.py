"""Ổ cắm 2/4 – LƯU TRỮ. Agent nào cần đọc/ghi dữ liệu đều đi qua đây.

    from luu_tru import doc_bang, ghi_bang, them_dong
    df = doc_bang("BangGia")
    them_dong("NhatKy", {"luc": "...", "viec": "..."})

Chạy local: đọc/ghi file Excel trong du_lieu/.
Chạy server: đổi LUU_TRU=sheet trong .env → đọc/ghi Google Sheet (Mẫn làm 19/12).
Tên bảng = tên sheet. Agent KHÔNG được tự mở Excel.
"""
from threading import Lock

import pandas as pd

import cau_hinh

# Bảng mới mà hệ thống ghi vào, kèm danh sách cột (giao kèo)
BANG_MOI = {
    "NhapKho": ["luc", "anh", "ma_ncc", "ngay_hoa_don", "ma_nl", "ten_tren_anh",
                "so_luong", "don_vi", "don_gia", "thanh_tien", "do_tin_cay", "trang_thai"],
    "DonDeXuat": ["ma_don", "ngay_lap", "ma_nl", "ten_nl", "ma_ncc", "so_luong", "don_vi",
                  "don_gia", "thanh_tien", "ngay_giao", "ly_do", "muc", "ly_do_soat", "trang_thai"],
    "TinNhanNCC": ["luc", "ma_don", "ma_ncc", "chieu", "noi_dung", "loai", "chi_tiet"],
    "NhatKy": ["luc", "ai", "viec", "chi_tiet"],
}

_khoa = Lock()


# ------------------------------------------------------------------ Excel
def _excel_doc(ten):
    try:
        return pd.read_excel(cau_hinh.FILE_EXCEL, sheet_name=ten)
    except ValueError:
        if ten in BANG_MOI:
            return pd.DataFrame(columns=BANG_MOI[ten])
        raise KeyError(f"Không có bảng '{ten}' trong {cau_hinh.FILE_EXCEL.name}")


def _excel_ghi(ten, df):
    with pd.ExcelWriter(cau_hinh.FILE_EXCEL, engine="openpyxl", mode="a",
                        if_sheet_exists="replace") as w:
        df.to_excel(w, sheet_name=ten, index=False)


# ------------------------------------------------------------------ Google Sheet
def _sheet():
    """Mẫn làm 19/12: pip install gspread, tạo service account, share Sheet cho nó."""
    import gspread  # noqa: chỉ cần khi chạy server
    gc = gspread.service_account(filename=cau_hinh.GOOGLE_SERVICE_ACCOUNT_JSON)
    return gc.open_by_key(cau_hinh.GOOGLE_SHEET_ID)


def _sheet_doc(ten):
    try:
        ws = _sheet().worksheet(ten)
    except Exception:
        if ten in BANG_MOI:
            return pd.DataFrame(columns=BANG_MOI[ten])
        raise
    return pd.DataFrame(ws.get_all_records())


def _sheet_ghi(ten, df):
    sh = _sheet()
    try:
        ws = sh.worksheet(ten)
        ws.clear()
    except Exception:
        ws = sh.add_worksheet(ten, rows=max(len(df) + 10, 100), cols=max(len(df.columns), 10))
    du_lieu = df.astype(object).where(df.notna(), "").astype(str)
    ws.update([list(df.columns)] + du_lieu.values.tolist())


# ------------------------------------------------------------------ Hàm dùng chung
def doc_bang(ten: str) -> pd.DataFrame:
    """Đọc 1 bảng, trả DataFrame."""
    with _khoa:
        df = _sheet_doc(ten) if cau_hinh.LUU_TRU == "sheet" else _excel_doc(ten)
    for cot in df.columns:            # cột chữ đang trống → để "" thay vì NaN số
        if df[cot].isna().all():
            df[cot] = df[cot].astype(object).fillna("")
    return df


def ghi_bang(ten: str, df: pd.DataFrame) -> None:
    """Ghi đè cả bảng."""
    with _khoa:
        if cau_hinh.LUU_TRU == "sheet":
            _sheet_ghi(ten, df)
        else:
            _excel_ghi(ten, df)


def them_dong(ten: str, dong) -> None:
    """Thêm 1 dòng (dict) hoặc nhiều dòng (list[dict]) vào cuối bảng."""
    dong = [dong] if isinstance(dong, dict) else list(dong)
    if not dong:
        return
    cu = doc_bang(ten)
    moi = pd.DataFrame(dong)
    df = moi if cu.empty else pd.concat([cu, moi], ignore_index=True)
    ghi_bang(ten, df)


def ghi_nhat_ky(ai: str, viec: str, chi_tiet: str = "") -> None:
    them_dong("NhatKy", {"luc": cau_hinh.bay_gio().strftime("%Y-%m-%d %H:%M:%S"),
                         "ai": ai, "viec": viec, "chi_tiet": str(chi_tiet)[:500]})

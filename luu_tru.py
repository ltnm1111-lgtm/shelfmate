"""Ổ cắm 2/4 – LƯU TRỮ. Agent nào cần đọc/ghi dữ liệu đều đi qua đây.

    from luu_tru import doc_bang, ghi_bang, them_dong
    df = doc_bang("BangGia")
    them_dong("NhatKy", {"luc": "...", "viec": "..."})

Chạy local: đọc/ghi file Excel trong du_lieu/.
Chạy server: đổi LUU_TRU=sheet trong .env → đọc/ghi Google Sheet (Mẫn làm 19/12).
Tên bảng = tên sheet. Agent KHÔNG được tự mở Excel.
"""
import atexit
import os
import shutil
import time
from io import BytesIO
from contextlib import contextmanager
from threading import Event, Lock, Thread, local

import pandas as pd

import cau_hinh

# Bảng mới mà hệ thống ghi vào, kèm danh sách cột (giao kèo)
BANG_MOI = {
    "NhapKho": ["luc", "anh", "ma_ncc", "ngay_hoa_don", "ma_nl", "ten_tren_anh",
                "so_luong", "don_vi", "don_gia", "thanh_tien", "do_tin_cay", "trang_thai",
                "ngay_kho", "cong_kho",        # ngày của quán lúc nhập, lượng NHẬN THẬT cộng vào tồn (đơn vị mua)
                "cong_phieu", "doi"],          # lượng phiếu tính tiền (đơn vị mua); doi = "xong" khi khoản tính dư đã được trừ hoặc trả lại
    "DonDeXuat": ["ma_don", "ngay_lap", "ma_nl", "ten_nl", "ma_ncc", "so_luong", "don_vi",
                  "don_gia", "thanh_tien", "ngay_giao", "ly_do", "muc", "ly_do_soat", "trang_thai"],
    "TinNhanNCC": ["luc", "ma_don", "ma_ncc", "chieu", "noi_dung", "loai", "chi_tiet"],
    "NhatKy": ["luc", "ai", "viec", "chi_tiet"],
    "KiemKho": ["luc", "ngay", "ma_nl", "so_sach", "so_dem", "ly_do", "nguoi"],      # chủ quán đếm lại kho cuối ngày
    "ChinhDuBao": ["luc", "ngay", "ma_mon", "them", "ly_do"],                        # chủ quán thêm bớt số bánh của một ngày, dòng sau cùng thắng
    "ThanhToanNCC": ["luc", "ngay", "ma_ncc", "so_tien", "ghi_chu", "quy"],               # quy = tien_mat | ngan_hang
    "SoQuy": ["luc", "ngay", "loai", "quy", "so_tien", "ghi_chu"],                   # khoản thu chi chủ quán ghi tay, xem dong_tien.LOAI
    "CaiDat": ["khoa", "gia_tri"],                                                   # chi phí cố định, thông tin in trên phiếu
}

_khoa = Lock()


# ------------------------------------------------------------------ Excel
# Mỗi lần ghi Excel mất hơn 1 giây. Khi bot chạy (bat_ghi_nen), bảng được nhớ trong RAM và
# một luồng nền ghi xuống Excel sau → bot trả lời ngay. Script thường vẫn ghi thẳng như cũ.
_GHI_NEN = False
_nho = {}               # (đường dẫn, tên bảng) -> DataFrame
_cho_ghi = {}           # đường dẫn -> {tên bảng: DataFrame} chưa xuống đĩa
_mtime = {}             # đường dẫn -> lần sửa file mà ta biết
_dang_ghi = False
_khoa_dia = Lock()
_co_viec = Event()


def _ghi_dia(duong_dan, bang: dict):
    """Ghi ra file nháp rồi mới tráo vào, để tắt máy giữa chừng cũng không hỏng file Excel."""
    nhap = duong_dan.with_name(f"~nhap_{os.getpid()}_{duong_dan.name}")
    try:
        shutil.copyfile(duong_dan, nhap)
        with pd.ExcelWriter(nhap, engine="openpyxl", mode="a", if_sheet_exists="replace") as w:
            for ten, df in bang.items():
                df.to_excel(w, sheet_name=ten, index=False)
        os.replace(nhap, duong_dan)
    finally:
        nhap.unlink(missing_ok=True)


def _nhu_doc_tu_excel(df):
    """Cho qua Excel trong RAM để kiểu dữ liệu y hệt lúc đọc file thật."""
    b = BytesIO()
    df.to_excel(b, index=False, engine="openpyxl")
    b.seek(0)
    return pd.read_excel(b)


def _excel_doc(ten):
    p = cau_hinh.FILE_EXCEL
    if _GHI_NEN:
        if not _dang_ghi and not _cho_ghi.get(p) and p in _mtime and p.stat().st_mtime_ns != _mtime[p]:
            for k in [k for k in _nho if k[0] == p]:      # ai đó vừa sửa file → đọc lại
                del _nho[k]
            del _mtime[p]
        if (p, ten) in _nho:
            return _nho[p, ten].copy()
    try:
        with _khoa_dia:
            if _GHI_NEN:
                _mtime[p] = p.stat().st_mtime_ns
            df = pd.read_excel(p, sheet_name=ten)
    except ValueError:
        if ten not in BANG_MOI:
            raise KeyError(f"Không có bảng '{ten}' trong {p.name}")
        df = pd.DataFrame(columns=BANG_MOI[ten])
    if _GHI_NEN:
        _nho[p, ten] = df.copy()
    return df


def _excel_ghi(ten, df):
    p = cau_hinh.FILE_EXCEL
    if not _GHI_NEN:
        _ghi_dia(p, {ten: df})
        return
    _nho[p, ten] = _nhu_doc_tu_excel(df)
    _cho_ghi.setdefault(p, {})[ten] = df.copy()
    _co_viec.set()


def ghi_het() -> bool:
    """Đẩy hết bảng đang chờ xuống Excel. False = chưa ghi được (file đang mở), sẽ thử lại."""
    global _dang_ghi
    with _khoa:
        viec = {p: dict(b) for p, b in _cho_ghi.items() if b}
        _cho_ghi.clear()
        _dang_ghi = bool(viec)
    on = True
    for p, bang in viec.items():
        try:
            with _khoa_dia:
                _ghi_dia(p, bang)
                _mtime[p] = p.stat().st_mtime_ns
        except Exception as loi:
            on = False
            print(f"⚠️ Chưa ghi được {p.name}: {loi}. Nếu đang mở bằng Excel thì đóng lại nha.")
            with _khoa:
                _cho_ghi[p] = {**bang, **_cho_ghi.get(p, {})}
    with _khoa:
        _dang_ghi = False
    return on


def quen(cho) -> None:
    """Bỏ khỏi RAM cuốn sổ này, hoặc mọi sổ trong thư mục này (bản web dọn chỗ của khách đã về)."""
    trong = lambda p: p == cho or cho in p.parents
    with _khoa:
        for kho in (_cho_ghi, _mtime):
            for p in [p for p in kho if trong(p)]:
                del kho[p]
        for k in [k for k in _nho if trong(k[0])]:
            del _nho[k]


def bat_ghi_nen() -> None:
    """Gọi 1 lần khi bật bot."""
    global _GHI_NEN
    if _GHI_NEN or cau_hinh.LUU_TRU == "sheet":
        return
    _GHI_NEN = True

    def chay():
        while True:
            _co_viec.wait()
            time.sleep(0.5)                 # gom nhiều lần ghi sát nhau thành 1
            _co_viec.clear()
            if not ghi_het():
                time.sleep(3)
                _co_viec.set()
    Thread(target=chay, daemon=True).start()
    atexit.register(ghi_het)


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


# ------------------------------------------------------------------ Gom nhiều lần ghi
_rieng = local()


@contextmanager
def gom_ghi():
    """Trong khối này, luồng hiện tại đọc/ghi bảng trong RAM; ra khỏi khối mới ghi thật một lần. Dùng khi tua nhiều ngày."""
    _rieng.bang, _rieng.sua = {}, set()
    try:
        yield
        bang, sua = _rieng.bang, _rieng.sua
        _rieng.bang = None
        for ten in sua:
            ghi_bang(ten, bang[ten])
    finally:
        _rieng.bang = None


# ------------------------------------------------------------------ Hàm dùng chung
def doc_bang(ten: str) -> pd.DataFrame:
    """Đọc 1 bảng, trả DataFrame."""
    tam = getattr(_rieng, "bang", None)
    if tam is not None:
        if ten not in tam:
            _rieng.bang = None
            try:
                tam[ten] = doc_bang(ten)
            finally:
                _rieng.bang = tam
        return tam[ten].copy()
    with _khoa:
        df = _sheet_doc(ten) if cau_hinh.LUU_TRU == "sheet" else _excel_doc(ten)
    for cot in df.columns:            # cột chữ đang trống → để "" thay vì NaN số
        if df[cot].isna().all():
            df[cot] = df[cot].astype(object).fillna("")
    return df


def ghi_bang(ten: str, df: pd.DataFrame) -> None:
    """Ghi đè cả bảng."""
    tam = getattr(_rieng, "bang", None)
    if tam is not None:
        tam[ten] = df.copy()
        _rieng.sua.add(ten)
        return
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

"""PHÒNG RIÊNG cho bản web công khai (web_thay.py): mỗi trình duyệt có một sổ, một khung chat, một ngày riêng.

Chạy trên máy của quán (chay_web.py) thì không có phòng nào, mọi thứ y như cũ.
Cách làm: những thứ trước đây cả chương trình dùng chung (đường dẫn sổ, ngày của quán, tin chat, phiếu đang chờ...)
nay hỏi xem ai đang gọi rồi mới lấy đúng của người đó. Luồng chạy nền thì phải bọc bằng mang_theo().
"""
import os
import re
import secrets
import shutil
import tempfile
import time
from collections.abc import MutableMapping, MutableSequence
from contextvars import ContextVar
from pathlib import Path
from threading import RLock
from types import ModuleType

NHIEU_NGUOI = os.getenv("SHELFMATE_NHIEU_NGUOI") == "1"
TOI_DA_PHONG = int(os.getenv("TOI_DA_PHONG", "25"))          # mỗi phòng giữ sổ trong RAM, máy chủ miễn phí thì không nhiều
NGHI_LAU = 3 * 3600                                         # không ai đụng tới 3 giờ thì dọn được khi cần chỗ
_MA = re.compile(r"[0-9a-f]{32}")

_dang = ContextVar("phong", default=None)
_phong, _phien = {}, {}                                     # mã phòng -> Phong; phiên Streamlit -> mã phòng
_khoa = RLock()


class Phong:
    def __init__(self, ma):
        self.ma, self.luc, self.do, self.khoa = ma, time.time(), {}, RLock()
        self.thu_muc = Path(tempfile.mkdtemp(prefix="phong_"))


def hien_tai():
    """Phòng của người đang gọi, None = chạy một người như trên máy quán."""
    if not NHIEU_NGUOI:
        return None
    p = _dang.get()
    if p is None:
        from streamlit.runtime.scriptrunner import get_script_run_ctx
        ctx = get_script_run_ctx(suppress_warning=True)
        p = _phong.get(_phien.get(ctx.session_id)) if ctx else None
    return p


def thu_muc():
    p = hien_tai()
    return p.thu_muc if p else None


def ma() -> str:
    p = hien_tai()
    return p.ma if p else ""


def mang_theo(ham):
    """Bọc hàm sắp chạy ở luồng khác để nó vẫn thấy đúng phòng."""
    p = hien_tai()

    def chay(*a, **k):
        the = _dang.set(p)
        try:
            return ham(*a, **k)
        finally:
            _dang.reset(the)
    return chay


class trong:
    """with phong.trong(p): làm việc thay cho phòng p (tin Zalo tới từ luồng nghe, không thuộc trang nào)."""
    def __init__(self, p):
        self.p = p

    def __enter__(self):
        self.the = _dang.set(self.p)

    def __exit__(self, *loi):
        _dang.reset(self.the)


def tat_ca() -> list:
    """Mọi phòng đang mở. Trên máy quán thì chỉ có một, là None."""
    return list(_phong.values()) if NHIEU_NGUOI else [None]


def _don_bot():
    """Đầy phòng thì dọn phòng lâu nhất không ai dùng. Phòng vừa dùng trong 10 phút không bao giờ bị dọn."""
    import luu_tru
    cu = sorted(_phong.values(), key=lambda p: p.luc)
    nay = time.time()
    for p in cu:
        if nay - p.luc < (600 if len(_phong) >= TOI_DA_PHONG else NGHI_LAU) or p.do.get("viec_nen", {}).get("chay"):
            continue
        _phong.pop(p.ma, None)
        for s in [s for s, m in _phien.items() if m == p.ma]:
            del _phien[s]
        luu_tru.quen(p.thu_muc)
        shutil.rmtree(p.thu_muc, ignore_errors=True)


def vao(ma_cu: str) -> str:
    """app gọi mỗi lần vẽ trang. Trả mã phòng, "" nếu web đang quá đông."""
    import cau_hinh
    from streamlit.runtime.scriptrunner import get_script_run_ctx
    phien = get_script_run_ctx().session_id
    with _khoa:
        m = _phien.get(phien) or (ma_cu if _MA.fullmatch(ma_cu or "") else secrets.token_hex(16))
        p = _phong.get(m)
        if p is None:
            _don_bot()
            if len(_phong) >= TOI_DA_PHONG:
                return ""
            p = Phong(m)
            so = p.thu_muc / cau_hinh.FILE_EXCEL_GOC.name
            shutil.copyfile(cau_hinh.FILE_EXCEL_GOC, so)
            p.do.update(FILE_EXCEL=so, NGAY_GIA_LAP="2022-07-03", DANG_DEMO=True)
            _phong[m] = p
        p.luc = time.time()
        _phien[phien] = m
    return m


# ------------------------------------------------------------------ lượt AI
LUOT_MOI_KHACH, LUOT_MOI_NGAY = int(os.getenv("LUOT_AI_MOI_KHACH", "40")), int(os.getenv("LUOT_AI_MOI_NGAY", "200"))
_luot = {"ngay": "", "so": 0}


def xin_luot_ai() -> bool:
    """Một lần gọi AI thật = một lượt. Khóa AI là của chủ web, nên có trần cho từng khách và cho cả web mỗi ngày."""
    if not NHIEU_NGUOI:
        return True
    p, nay = hien_tai(), time.strftime("%Y-%m-%d")
    with _khoa:
        if _luot["ngay"] != nay:
            _luot.update(ngay=nay, so=0)
        cua_khach = p.do.setdefault("luot_ai", {}) if p else {}
        if _luot["so"] >= LUOT_MOI_NGAY or cua_khach.get(nay, 0) >= LUOT_MOI_KHACH:
            return False
        _luot["so"] += 1
        cua_khach[nay] = cua_khach.get(nay, 0) + 1
    return True


# ------------------------------------------------------------------ đồ dùng riêng từng phòng
class _Rieng:
    def __init__(self, ten, tao, co_san=()):
        self._ten, self._tao, self._chung = ten, tao, tao(co_san)

    def _o(self):
        p = hien_tai()
        return self._chung if p is None else p.do.setdefault(self._ten, self._tao())

    def __getitem__(self, k):
        return self._o()[k]

    def __setitem__(self, k, v):
        self._o()[k] = v

    def __delitem__(self, k):
        del self._o()[k]

    def __len__(self):
        return len(self._o())

    def __iter__(self):
        return iter(self._o())

    def __eq__(self, khac):
        return self._o() == (khac._o() if isinstance(khac, _Rieng) else khac)

    def __repr__(self):
        return repr(self._o())

    def copy(self):
        return self._o().copy()


class TuDien(_Rieng, MutableMapping):
    __hash__ = None

    def __init__(self, ten, co_san=None):
        goc = dict(co_san or {})
        super().__init__(ten, lambda _=None: dict(goc))


class DanhSach(_Rieng, MutableSequence):
    __hash__ = None

    def __init__(self, ten):
        super().__init__(ten, lambda _=None: [])

    def insert(self, i, v):
        self._o().insert(i, v)

    def append(self, v):
        self._o().append(v)


class Khoa:
    """Khóa riêng từng phòng: người này chờ AI đọc phiếu không bắt người khác chờ theo."""
    def __init__(self):
        self._chung = RLock()

    def _o(self):
        p = hien_tai()
        return p.khoa if p else self._chung

    def __enter__(self):
        return self._o().__enter__()

    def __exit__(self, *loi):
        return self._o().__exit__(*loi)


def mo_dun_rieng(*ten_rieng):
    """Kiểu mô-đun mà các biến này mỗi phòng một giá trị.
    Phải chặn ở __getattribute__: dùng property thì chạy vài lần là Python đọc tắt thẳng biến gốc, khách sẽ ghi nhầm vào sổ chung."""
    class MoDun(ModuleType):
        def __getattribute__(self, ten):
            if ten in ten_rieng:
                p = hien_tai()
                if p and ten in p.do:
                    return p.do[ten]
            return super().__getattribute__(ten)

        def __setattr__(self, ten, v):
            p = hien_tai() if ten in ten_rieng else None
            if p:
                p.do[ten] = v
            else:
                super().__setattr__(ten, v)
    return MoDun

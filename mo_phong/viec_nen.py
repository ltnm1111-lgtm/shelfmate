"""Việc dài của buổi demo (Demo ngày bất kì, Tua) chạy ở luồng riêng.

Streamlit cắt ngang trang đang chạy mỗi khi có người bấm. Dựng sổ mà bị cắt giữa chừng thì ngày đã đổi mà đơn chưa ghi, sổ hỏng.
Ở đây việc luôn chạy tới cùng, làm trên bản sao: xong hẳn thì dùng, lỗi thì quán đứng yên ở sổ và ngày cũ.
"""
import shutil
import tempfile
import traceback
from pathlib import Path
from threading import Lock, Thread

import cau_hinh
import luu_tru
import phong

_khoa = Lock()
_v = phong.TuDien("viec_nen", {"chay": False, "phan": 0.0, "chu": "", "kq": None})


def dang_chay() -> bool:
    return _v["chay"]


def tien_do() -> tuple:
    return min(_v["phan"], 1.0), _v["chu"]


def lay_ket_qua():
    """Câu báo lỗi hoặc "" của việc vừa xong. Mỗi việc lấy được một lần, không có gì thì None."""
    with _khoa:
        kq, _v["kq"] = (None if _v["chay"] else _v["kq"]), (_v["kq"] if _v["chay"] else None)
    return kq


def bat_dau(ham, chu: str = "Đang dựng sổ, chờ tối đa khoảng 1 phút...") -> bool:
    """ham(bao) -> câu báo lỗi hoặc "". Trả False nếu đang có việc khác chạy: bấm hai lần cũng chỉ chạy một."""
    with _khoa:
        if _v["chay"]:
            return False
        _v.update(chay=True, phan=0.0, chu=chu, kq=None)
    Thread(target=phong.mang_theo(_lam), args=(ham,), daemon=True).start()
    return True


def _lam(ham) -> None:
    import thong_bao
    cu, tin, loi = (cau_hinh.FILE_EXCEL, cau_hinh.NGAY_GIA_LAP), list(thong_bao.HOP_THU), "Em chưa chạy được, sổ vẫn giữ nguyên như trước. Chị thử lại giúp em nha."
    try:
        if not luu_tru.ghi_het():
            loi = "Em chưa lưu được sổ hiện tại nên chưa chạy. Chị đóng file Excel đang mở rồi bấm lại giúp em nha."
            return
        sao = Path(tempfile.mkdtemp(dir=phong.thu_muc())) / Path(cu[0]).name
        shutil.copyfile(cu[0], sao)
        cau_hinh.FILE_EXCEL = sao
        loi = ham(lambda p, n: _v.update(phan=p, chu=f"Đang chạy tối {n:%d/%m}"))
    except Exception:
        traceback.print_exc()
    finally:
        if loi:
            cau_hinh.FILE_EXCEL, cau_hinh.NGAY_GIA_LAP = cu
            thong_bao.HOP_THU[:] = tin
        elif phong.hien_tai():
            luu_tru.quen(cu[0])
        with _khoa:
            _v.update(chay=False, kq=loi)

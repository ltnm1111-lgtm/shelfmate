"""Demo ngày bất kì và Tua: bấm lung tung hay gặp lỗi giữa chừng thì sổ không được dở."""
import time
from datetime import date, timedelta

import cau_hinh
import luu_tru
import thong_bao
from mo_phong import dong_ho, ngay_bat_ki as nb, viec_nen
from test_ngay_bat_ki import quan  # noqa: F401


def _cho():
    for _ in range(1200):
        if not viec_nen.dang_chay():
            return viec_nen.lay_ket_qua()
        time.sleep(.1)
    raise AssertionError("chạy quá lâu")


def test_loi_giua_chung_thi_ve_so_cu(quan, monkeypatch):
    """Đúng lỗi đã gặp: ngày đã nhảy tới 2/8 mà đơn chưa ghi. Giờ phải về nguyên sổ, ngày và tin cũ."""
    cu = cau_hinh.FILE_EXCEL, cau_hinh.NGAY_GIA_LAP, len(luu_tru.doc_bang("NhatKy")), list(thong_bao.HOP_THU)
    that, dem = dong_ho._chot_ngay, []

    def hong(d):
        dem.append(d)
        if len(dem) == 3:
            raise RuntimeError("giả vờ hỏng")
        return that(d)
    monkeypatch.setattr(dong_ho, "_chot_ngay", hong)
    assert viec_nen.bat_dau(lambda bao: nb.dung_toi(nb.NGAY_DAU + timedelta(days=9), bao))
    assert "giữ nguyên" in _cho() and len(dem) == 3
    assert (cau_hinh.FILE_EXCEL, cau_hinh.NGAY_GIA_LAP, len(luu_tru.doc_bang("NhatKy")), list(thong_bao.HOP_THU)) == cu
    assert viec_nen.lay_ket_qua() is None


def test_bam_hai_lan_chi_chay_mot_va_chay_toi_cung(quan):
    d = nb.NGAY_DAU + timedelta(days=3)
    assert viec_nen.bat_dau(lambda bao: nb.dung_toi(d, bao))
    assert not viec_nen.bat_dau(lambda bao: 1 / 0)
    assert _cho() == "" and cau_hinh.hom_nay() == d - timedelta(days=1)
    don = luu_tru.doc_bang("DonDeXuat")
    # Đơn các đêm tự dựng là đã gửi, không sót "da_duyet" (sổ sẽ hiện "Chưa gửi được")
    assert (don["trang_thai"] == "da_gui").any() and not (don["trang_thai"] == "da_duyet").any() and len(luu_tru.doc_bang("NhatKy")) > 5

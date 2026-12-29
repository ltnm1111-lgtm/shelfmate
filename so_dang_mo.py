"""Giữ sổ demo đang mở, để máy tắt đột ngột vẫn mở tiếp được đúng ngày, đúng ca.

Vài giây một lần, sổ vừa đổi thì chép sang so_da_luu/dang_mo.xlsx, ngày của quán ghi ở dang_mo.json.
`py chay_web.py --tiep` (hoặc bấm đúp MO_TIEP.bat) mở lại từ đó. Tin trong khung chat không được giữ.
"""
import json
import os
import shutil
import tempfile
import time
from datetime import date, datetime
from pathlib import Path
from threading import Thread

import cau_hinh

CHO = cau_hinh.THU_MUC_GOC / "so_da_luu"
NGHI = 2                                       # giây giữa hai lần xem


def _file():
    return CHO / "dang_mo.xlsx", CHO / "dang_mo.json"


def _dau():
    """Đang dựng sổ dở thì None. Sổ đổi hay ngày đổi thì dấu đổi."""
    from mo_phong import viec_nen
    if viec_nen.dang_chay():
        return None
    f = Path(cau_hinh.FILE_EXCEL)
    return f, f.stat().st_mtime_ns, cau_hinh.NGAY_GIA_LAP


def luu(dau) -> None:
    so, ngay = _file()
    CHO.mkdir(exist_ok=True)
    nhap = so.with_name("~nhap_dang_mo.xlsx")
    shutil.copyfile(dau[0], nhap)
    os.replace(nhap, so)
    ngay.write_text(json.dumps({"ngay": dau[2]}), encoding="utf-8")


def _canh():
    truoc = da_luu = None
    while True:
        try:
            nay = _dau()
            if nay and nay == truoc and nay != da_luu:       # đứng yên qua hai lần xem mới chép, khỏi dính lúc đang ghi
                luu(nay)
                da_luu = nay
            truoc = nay
        except OSError as loi:
            print("⚠️ Chưa giữ được sổ đang mở, lát thử lại:", loi)
        time.sleep(NGHI)


def bat_canh() -> None:
    Thread(target=_canh, daemon=True).start()


def cat_so_cu() -> None:
    """Sắp mở sổ mới tinh: sổ đang dở lần trước đổi tên cất riêng, không bị đè."""
    so, ngay = _file()
    if so.exists() and ngay.exists():
        d = date.fromisoformat(json.loads(ngay.read_text(encoding="utf-8"))["ngay"])
        os.replace(so, CHO / f"so_ngay_{d:%d-%m}_dang_do_{datetime.now():%Y%m%d_%H%M%S}.xlsx")
        ngay.unlink()


def mo_tiep() -> bool:
    """Đưa quán về đúng sổ đang dở. False = không có sổ nào để mở tiếp."""
    so, ngay = _file()
    if not (so.exists() and ngay.exists()):
        return False
    d = date.fromisoformat(json.loads(ngay.read_text(encoding="utf-8"))["ngay"])
    sao = Path(tempfile.mkdtemp()) / cau_hinh.FILE_EXCEL_GOC.name
    shutil.copyfile(so, sao)
    cau_hinh.FILE_EXCEL, cau_hinh.DANG_DEMO, cau_hinh.NGAY_GIA_LAP = sao, True, str(d)
    return True

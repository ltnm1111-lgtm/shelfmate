"""Máy tắt đột ngột: mở lại phải đúng sổ, đúng ngày. Mở sổ mới thì sổ dở được cất, không bị đè."""
import shutil
import time

import cau_hinh
import so_dang_mo


def test_giu_so_roi_mo_tiep(tmp_path, monkeypatch):
    song = tmp_path / "song.xlsx"
    shutil.copyfile(cau_hinh.FILE_EXCEL_GOC, song)
    for k, v in {"FILE_EXCEL": song, "NGAY_GIA_LAP": "2022-07-04", "DANG_DEMO": True}.items():
        monkeypatch.setattr(cau_hinh, k, v)
    monkeypatch.setattr(so_dang_mo, "CHO", tmp_path / "cat")
    monkeypatch.setattr(so_dang_mo, "NGHI", .05)
    assert not so_dang_mo.mo_tiep()                             # chưa có gì thì báo không có
    so_dang_mo.bat_canh()
    het = time.time() + 10
    while not (tmp_path / "cat" / "dang_mo.json").exists() and time.time() < het:
        time.sleep(.05)
    monkeypatch.setattr(so_dang_mo, "NGHI", 9999)
    goc = song.read_bytes()
    cau_hinh.FILE_EXCEL, cau_hinh.NGAY_GIA_LAP = cau_hinh.FILE_EXCEL_GOC, "2022-07-03"
    assert so_dang_mo.mo_tiep()
    assert cau_hinh.NGAY_GIA_LAP == "2022-07-04" and cau_hinh.FILE_EXCEL.read_bytes() == goc and cau_hinh.FILE_EXCEL != song
    so_dang_mo.cat_so_cu()
    assert not so_dang_mo.mo_tiep() and [f.read_bytes() for f in (tmp_path / "cat").glob("so_ngay_04-07_dang_do_*")] == [goc]

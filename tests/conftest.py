"""Chạy test trên BẢN SAO Excel, để không để lại rác trong du_lieu/."""
import shutil

import pytest

import cau_hinh


@pytest.fixture(scope="session", autouse=True)
def excel_ban_sao(tmp_path_factory):
    goc = cau_hinh.FILE_EXCEL
    sao = tmp_path_factory.mktemp("du_lieu") / goc.name
    shutil.copyfile(goc, sao)
    cau_hinh.FILE_EXCEL = sao
    yield
    cau_hinh.FILE_EXCEL = goc

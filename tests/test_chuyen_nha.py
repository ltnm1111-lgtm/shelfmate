"""Dọn sang Claude Code: đồ riêng sang đủ, không đè, không mất phần đang sửa."""
import json
import shutil
import subprocess

import pytest

import cap_nhat
import chuyen_nha
from cau_hinh import THU_MUC_GOC

pytestmark = pytest.mark.skipif(not shutil.which("git"), reason="máy không có Git")
_git = lambda *a, cwd: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd, check=True, capture_output=True)


@pytest.fixture
def kho(tmp_path):
    k = tmp_path / "kho"
    k.mkdir()
    (k / "a.py").write_text("1")
    _git("init", "-q", cwd=k)
    _git("add", ".", cwd=k)
    _git("commit", "-qm", "1", cwd=k)
    return k


def test_don_nha(tmp_path, kho, monkeypatch):
    cu, moi = tmp_path / "cu", tmp_path / "nhà mới"             # đường dẫn có dấu và khoảng trắng
    (cu / ".bo_nho_ai").mkdir(parents=True)
    (cu / ".env").write_text("A=1")
    (cu / ".bo_nho_ai" / "x.json").write_text("{}")
    monkeypatch.setattr(chuyen_nha, "GOC", cu)
    assert chuyen_nha.main(str(kho), moi, cai=False) == 0
    assert (moi / "a.py").exists() and (moi / ".env").read_text() == "A=1" and (moi / ".bo_nho_ai" / "x.json").exists()
    (moi / ".env").write_text("B=2")
    assert chuyen_nha.main(str(kho), moi, cai=False) == 0 and (moi / ".env").read_text() == "B=2"
    assert (cu / ".env").read_text() == "A=1"


def test_cap_nhat_khong_de_len_thu_muc_git(tmp_path, kho, monkeypatch):
    moi = tmp_path / "moi"
    _git("clone", "-q", str(kho), str(moi), cwd=tmp_path)
    (kho / "a.py").write_text("2")
    _git("commit", "-qam", "2", cwd=kho)
    monkeypatch.setattr(cap_nhat, "GOC", moi)
    monkeypatch.setattr(cap_nhat, "_tai", lambda *a: pytest.fail("không được tải zip"))
    monkeypatch.setattr("sys.argv", ["cap_nhat.py"])
    (moi / "a.py").write_text("đang sửa", encoding="utf-8")
    cap_nhat.main()
    assert (moi / "a.py").read_text(encoding="utf-8") == "đang sửa"
    _git("checkout", "a.py", cwd=moi)
    cap_nhat.main()
    assert (moi / "a.py").read_text() == "2"


def test_khoa_bi_mat_bi_chan():
    cam = json.loads((THU_MUC_GOC / ".claude" / "settings.json").read_text(encoding="utf-8"))["permissions"]["deny"]
    assert "Read(./.env)" in cam
    assert ".env" in (THU_MUC_GOC / ".gitignore").read_text(encoding="utf-8").splitlines()

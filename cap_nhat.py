"""Lấy bản mới nhất từ GitHub về đè lên thư mục này, khỏi tải zip và giải nén.

    py cap_nhat.py          # cập nhật
    py cap_nhat.py --lui    # quay lại bản ngay trước đó

Không cần cài Git. Không đụng tới .env, zalo_ncc.json. File Excel bạn đã sửa thì giữ nguyên.
File nào bị thay đều được cất vào _ban_cu/ trước.
"""
import hashlib
import io
import json
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

KHO = "ltnm1111-lgtm/shelfmate"
GOC = Path(__file__).resolve().parent
SO = GOC / ".ban_hien_tai.json"          # {"ma": commit, "file": {đường dẫn: dấu vân tay}}
BAN_CU = GOC / "_ban_cu"
CAM = {".env", "zalo_ncc.json", SO.name}


def _tai(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "ShelfMate"}), timeout=60) as r:
        return r.read()


def _dau(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _doc_so() -> dict:
    try:
        return json.loads(SO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"ma": "", "file": {}}


def _cat(duong, cho):
    dich = cho / duong
    dich.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(GOC / duong, dich)


def cai(du_lieu_zip: bytes, ma: str) -> dict:
    """Chép các file khác với bản đang có. Trả danh sách đã đổi và file Excel được giữ lại."""
    cu = _doc_so()["file"]
    cho = BAN_CU / time.strftime("%Y%m%d_%H%M%S")
    moi, doi, giu = {}, [], []
    with zipfile.ZipFile(io.BytesIO(du_lieu_zip)) as z:
        for m in z.infolist():
            duong = m.filename.partition("/")[2]          # bỏ thư mục shelfmate-<mã>/ ở đầu
            if m.is_dir() or not duong or duong in CAM:
                continue
            dich = (GOC / duong).resolve()
            if GOC not in dich.parents:
                raise ValueError(f"Đường dẫn lạ trong gói tải về: {duong}")
            b = z.read(m)
            moi[duong] = _dau(b)
            if dich.exists():
                dang_co = _dau(dich.read_bytes())
                if dang_co == moi[duong]:
                    continue
                if duong.endswith(".xlsx") and dang_co != cu.get(duong):
                    giu.append(duong)                     # quán đã ghi dữ liệu vào đây
                    continue
                _cat(duong, cho)
            dich.parent.mkdir(parents=True, exist_ok=True)
            dich.write_bytes(b)
            doi.append(duong)
    for duong in set(cu) - set(moi):                      # nhóm đã xóa file này trên GitHub
        p = GOC / duong
        if p.exists() and _dau(p.read_bytes()) == cu[duong]:
            _cat(duong, cho)
            p.unlink()
            doi.append(duong + " (đã bỏ)")
    SO.write_text(json.dumps({"ma": ma, "file": moi}), encoding="utf-8")
    return {"doi": sorted(doi), "giu": giu}


def lui():
    ban = sorted(p for p in BAN_CU.glob("*") if p.is_dir()) if BAN_CU.exists() else []
    if not ban:
        print("Chưa có bản cũ nào để quay lại.")
        return
    n = 0
    for p in ban[-1].rglob("*"):
        if p.is_file():
            dich = GOC / p.relative_to(ban[-1])
            dich.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dich)
            n += 1
    shutil.rmtree(ban[-1])
    so = _doc_so()
    so["ma"] = ""                                         # để lần sau cập nhật lại được
    SO.write_text(json.dumps(so), encoding="utf-8")
    print(f"✅ Đã quay lại bản trước ({n} file).")


def main():
    if "--lui" in sys.argv:
        return lui()
    if (GOC / ".git").exists():                           # thư mục đang làm việc bằng Git / Claude Code: không bao giờ chép đè
        print("Thư mục này dùng Git, đang lấy bản mới bằng git pull...")
        try:
            hong = subprocess.run(["git", "pull", "--ff-only"], cwd=GOC, timeout=60).returncode
        except (OSError, subprocess.TimeoutExpired):
            hong = True
        if hong:
            print("⚠️ Chưa lấy được bản mới, vẫn dùng bản đang có. Phần bạn đang sửa không bị đụng tới.")
        return
    print("Đang hỏi GitHub có bản mới không...")
    try:
        tt = json.loads(_tai(f"https://api.github.com/repos/{KHO}/commits/main"))
        ma, loi_nhan = tt["sha"], tt["commit"]["message"].splitlines()[0]
        if ma == _doc_so()["ma"]:
            print("✅ Đang là bản mới nhất rồi.")
            return
        kq = cai(_tai(f"https://codeload.github.com/{KHO}/zip/{ma}"), ma)
    except Exception as loi:
        print(f"⚠️ Chưa cập nhật được: {loi}\n   Vẫn dùng bản đang có trên máy.")
        return
    print(f"✅ Đã lên bản mới: {loi_nhan}\n   {len(kq['doi'])} file thay đổi.")
    for f in kq["giu"]:
        print(f"   Giữ nguyên {f} vì trên máy bạn khác bản GitHub.")
    if "requirements.txt" in kq["doi"]:
        print("   Có thư viện mới, đang cài...")
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r", str(GOC / "requirements.txt")])


if __name__ == "__main__":
    main()

"""Dọn ShelfMate sang một thư mục mới có Git để làm tiếp bằng Claude Code.

    py chuyen_nha.py

Tải code từ GitHub vào thư mục shelfmate-claude nằm cạnh thư mục này, chép .env, danh bạ Zalo và bộ nhớ AI sang, cài thư viện.
Thư mục cũ giữ nguyên, để làm bản dự phòng cho ngày demo.
"""
import shutil
import subprocess
import sys
from pathlib import Path

KHO = "https://github.com/ltnm1111-lgtm/shelfmate.git"
GOC = Path(__file__).resolve().parent
RIENG = (".env", "zalo_ncc.json", ".bo_nho_ai")          # thứ chỉ có trên máy này, không có trên GitHub


def chep_rieng(tu: Path, den: Path) -> list:
    """Chép đồ riêng sang. Bên mới đã có thì không đè."""
    xong = []
    for ten in RIENG:
        a, b = tu / ten, den / ten
        if a.exists() and not b.exists():
            shutil.copytree(a, b) if a.is_dir() else shutil.copy2(a, b)
            xong.append(ten)
    return xong


def main(kho: str = KHO, den: Path = None, cai: bool = True) -> int:
    den = den or GOC.parent / "shelfmate-claude"
    if (GOC / ".git").exists():
        print("Thư mục này có Git rồi, mở Claude Code ở đây luôn, khỏi dọn.")
        return 0
    if not shutil.which("git"):
        print("⚠️ Máy chưa có Git. Mở PowerShell, chạy dòng dưới, xong mở lại file này:\n\n    winget install --id Git.Git -e\n")
        return 1
    if (den / ".git").exists():
        print(f"Đã có sẵn {den}, chỉ chép thêm đồ còn thiếu.")
    elif den.exists() and any(den.iterdir()):
        print(f"⚠️ {den} đã có đồ khác bên trong. Đổi tên thư mục đó rồi chạy lại.")
        return 1
    else:
        print("Đang tải code từ GitHub...")
        if subprocess.run(["git", "clone", kho, str(den)]).returncode:
            print("⚠️ Chưa tải được. Kiểm tra mạng rồi chạy lại.")
            return 1
    xong = chep_rieng(GOC, den)
    print("Đã chép sang: " + (", ".join(xong) or "không có gì mới"))
    if not (den / ".env").exists():
        print("⚠️ Không thấy file .env. Chép .env.example thành .env trong thư mục mới rồi tự dán khóa vào.")
    if cai:
        print("Đang cài thư viện, chờ một chút...")
        if subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r", str(den / "requirements.txt")]).returncode:
            print("⚠️ Cài thư viện chưa xong. Vào thư mục mới, chạy: py -m pip install -r requirements.txt")
    print(f"\n✅ Xong. Mở Claude Code trong thư mục:\n\n    {den}\n\nThư mục cũ giữ nguyên làm dự phòng, đừng sửa code ở đó nữa.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

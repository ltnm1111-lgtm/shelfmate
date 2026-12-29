"""Bản web nhiều người: hai khách không thấy và không sửa được sổ, ngày, tin chat của nhau."""
import os
import subprocess
import sys
from pathlib import Path

GOC = Path(__file__).resolve().parents[1]
KICH_BAN = r'''
import os, sys, threading, time
sys.path[:0] = [".", "dashboard"]
os.environ.update(SHELFMATE_NHIEU_NGUOI="1", SHELFMATE_CHAT="1", CHE_DO="server", ZALO_BOT_TOKEN="", TELEGRAM_TOKEN="", TELEGRAM_NCC_CHAT_IDS="", TOI_DA_PHONG="2", LUOT_AI_MOI_KHACH="2")
import phong, cau_hinh, luu_tru, thong_bao, ncc_man_hinh
from bot import xu_ly
from mo_phong import dong_ho, viec_nen
goc = cau_hinh.FILE_EXCEL_GOC.read_bytes()
thong_bao.CHU_TREN_WEB, thong_bao.gui_ncc = True, ncc_man_hinh.gui
luu_tru.bat_ghi_nen()

class Ctx:
    def __init__(self, s): self.session_id = s
ai = threading.local()
import streamlit.runtime.scriptrunner as sr
sr.get_script_run_ctx = lambda suppress_warning=False: getattr(ai, "ctx", None)
def la(s): ai.ctx = Ctx(s)

for _ in range(500): cau_hinh.FILE_EXCEL, cau_hinh.NGAY_GIA_LAP      # cho Python quen tay đọc tắt, lỗi cũ chỉ lộ sau vài chục lần đọc
la("A"); a = phong.vao("")
la("B"); b = phong.vao("")
assert a != b and phong.ma() == b
la("A")
dong_ho.vong_21h.chay_vong(cau_hinh.hom_nay())
don = luu_tru.doc_bang("DonDeXuat")
assert len(don) and len(thong_bao.HOP_THU)
la("B")
assert luu_tru.doc_bang("DonDeXuat").empty and len(thong_bao.HOP_THU) == 0
la("A")
tra = xu_ly.xu_ly_nut(f"duyet:{don['ma_don'].iloc[0]}")
assert "Đã duyệt" in tra, tra
may = [t for t in thong_bao.HOP_THU if t["ai"] == "ncc"]
assert len(may) == don["ma_ncc"].nunique() and "không gửi Zalo thật" in may[0]["tin"]
ncc_man_hinh.bam(may[0]["nut"][0][0][1])
assert may[0]["nut"] is None
assert dong_ho.sang_ngay_moi() == "" and str(cau_hinh.hom_nay()) == "2022-07-04"
la("B")
assert str(cau_hinh.hom_nay()) == "2022-07-03" and luu_tru.doc_bang("TinNhanNCC").empty
# việc chạy nền của B chỉ đổi sổ của B
assert viec_nen.bat_dau(lambda bao: dong_ho.tua_toi(__import__("datetime").date(2022, 7, 6), bao))
la("A"); assert not viec_nen.dang_chay()
la("B")
han = time.time() + 90
while viec_nen.dang_chay() and time.time() < han: time.sleep(.2)
assert viec_nen.lay_ket_qua() == "" and str(cau_hinh.hom_nay()) == "2022-07-06"
la("A"); assert str(cau_hinh.hom_nay()) == "2022-07-04"
# Zalo thật, bot giả: mã của A chỉ mở sổ A, tin trả lời về đúng A, một Zalo sang sổ B thì rời sổ A
import zalo
cau_hinh.ZALO_BOT_TOKEN, ra = "9:thu", []
zalo._goi = lambda ham, d, cho=20: ra.append((d["chat_id"], d["text"])) or {"ok": True, "result": {}}
n = iter(range(99))
nhan = lambda chu, ai="z1": zalo.nhan({"message": {"message_id": f"m{next(n)}", "chat": {"id": ai}, "from": {"display_name": "Thầy"}, "text": chu}})
la("A"); ma_a, tin_a = zalo.ma_moi("NCC01"), len(thong_bao.HOP_THU)
la("B"); ma_b, tin_b = zalo.ma_moi("NCC01"), len(thong_bao.HOP_THU)
assert ma_a != ma_b
ai.ctx = None                                  # luồng nghe Zalo không thuộc trang nào
nhan("chào"); assert "mã 6 số" in ra[-1][1]
nhan(ma_a); assert "Đã kết nối Phú Hưng" in ra[-1][1]
la("B"); assert not zalo.danh_ba() and len(thong_bao.HOP_THU) == tin_b
la("A"); assert zalo.danh_ba()["NCC01"]["chat_id"] == "z1" and "đã kết nối Zalo" in thong_bao.HOP_THU[-1]["tin"]
assert ncc_man_hinh.gui("NCC01", "đặt hàng thử") and ra[-1] == ("z1", "đặt hàng thử")
so = len(ra); assert ncc_man_hinh.gui("NCC02", "đặt hàng thử") and len(ra) == so      # vai chưa nối thì chỉ hiện trên màn hình
ai.ctx = None; nhan("ok chị")
la("A"); assert "Phú Hưng xác nhận" in thong_bao.HOP_THU[-1]["tin"], thong_bao.HOP_THU[-1]
la("B"); assert len(thong_bao.HOP_THU) == tin_b
ai.ctx = None; nhan(ma_b)
la("A"); assert not zalo.danh_ba()
la("B"); assert "NCC01" in zalo.danh_ba()
assert not (cau_hinh.THU_MUC_GOC / "zalo_ncc.json").exists()
# tải lại trang: mã cũ vẫn vào đúng sổ
la("A2"); assert phong.vao(a) == a and str(cau_hinh.hom_nay()) == "2022-07-04"
# làm lại từ đầu chỉ ảnh hưởng mình, không cất gì vào so_da_luu
truoc = set(cau_hinh.THU_MUC_GOC.glob("so_da_luu/*"))
assert dong_ho.chay_lai() == "" and str(cau_hinh.hom_nay()) == "2022-07-03" and luu_tru.doc_bang("DonDeXuat").empty
assert set(cau_hinh.THU_MUC_GOC.glob("so_da_luu/*")) == truoc
la("B"); assert str(cau_hinh.hom_nay()) == "2022-07-06"
# lượt AI có trần theo từng khách
assert [phong.xin_luot_ai() for _ in range(3)] == [True, True, False]
la("A"); assert phong.xin_luot_ai()
# đầy phòng: khách đang dùng không bị đuổi, để lâu thì nhường chỗ
la("C"); assert phong.vao("") == ""
phong._phong[a].luc -= 700
assert phong.vao("../../x") and a not in phong._phong and b in phong._phong
luu_tru.ghi_het()
assert cau_hinh.FILE_EXCEL_GOC.read_bytes() == goc
print("XONG")
'''


def test_hai_khach_hai_so():
    r = subprocess.run([sys.executable, "-c", KICH_BAN], cwd=GOC, capture_output=True, text=True, encoding="utf-8",
                       env={**os.environ, "PYTHONUTF8": "1"}, timeout=240)
    assert "XONG" in r.stdout, r.stdout[-1500:] + r.stderr[-3000:]


def test_loi_ai_noi_ro_vi_sao(monkeypatch):
    """Khóa sai thì màn hình phải nói khóa sai, không nói "AI đang bận"; và không lộ nguyên văn lỗi."""
    import goi_ai
    assert goi_ai.vi_sao("ClientError 400 INVALID_ARGUMENT API key not valid. key=bi-mat") == "khóa AI không đúng"
    assert "chặn dự án" in goi_ai.vi_sao("403 PERMISSION_DENIED Your project has been denied access")
    assert goi_ai.vi_sao("lạ hoắc bi-mat") == "AI đang lỗi"

"""KÊNH ZALO cho nhà cung cấp (Zalo Bot Platform, không cần Zalo OA).

Làm quen 1 lần: chủ quán bấm "Mời nhà cung cấp" → gửi lời mời (có mã riêng) qua Zalo của mình →
nhà cung cấp mở bot, nhắn mã → bot nhớ. Từ đó bot tự nhắn đơn, nhà cung cấp trả lời như nhắn người thường.

Ai kết nối rồi được nhớ trong zalo_ncc.json (nằm trên máy, không lên GitHub).
"""
import hashlib
import hmac
import html
import json
import re
import threading
import time

import requests
from urllib3.exceptions import ConnectTimeoutError, NewConnectionError

import cau_hinh
import luu_tru
import phong

_API = "https://bot-api.zaloplatforms.com/bot{token}/{ham}"
_TEP = cau_hinh.THU_MUC_GOC / "zalo_ncc.json"
_SAI = {}              # chat_id -> số lần nhắn sai mã (chống dò mã)
_DA_NHAN = []          # message_id đã xử lý, phòng Zalo đưa lại
_khoa = threading.Lock()


def bat() -> bool:
    return bool(cau_hinh.ZALO_BOT_TOKEN)


def _chua_noi_duoc(loi) -> bool:
    """Chưa bắt tay được với máy chủ, tức tin chắc chắn CHƯA đi, thử lại không sợ gửi trùng."""
    ly_do = getattr(loi.args[0], "reason", None) if loi.args else None
    return isinstance(loi, requests.ConnectTimeout) or isinstance(ly_do, (NewConnectionError, ConnectTimeoutError))


def _goi(ham: str, du_lieu: dict, cho: int = 20) -> dict:
    """Gọi Zalo. Lỗi mạng → ConnectionError KHÔNG kèm địa chỉ (địa chỉ có token). Mạng chập chờn lúc nối thì thử lại 2 lần."""
    for con in (2, 1, 0):
        try:
            return requests.post(_API.format(token=cau_hinh.ZALO_BOT_TOKEN, ham=ham), json=du_lieu, timeout=cho).json()
        except (requests.RequestException, ValueError) as loi:
            if not (con and _chua_noi_duoc(loi)):
                raise ConnectionError(type(loi).__name__) from None
        time.sleep(1.5)


# ------------------------------------------------------------------ Danh bạ
def danh_ba() -> dict:
    """{ma_ncc: {"chat_id", "ten_zalo"}}. Bản web: mỗi khách một danh bạ, chỉ nằm trong RAM."""
    p = phong.hien_tai()
    if p:
        return dict(p.do.get("danh_ba", {}))
    try:
        return json.loads(_TEP.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _ket_noi(ma_ncc: str, chat_id: str, ten_zalo: str) -> None:
    with _khoa:
        so = danh_ba()
        so[ma_ncc] = {"chat_id": chat_id, "ten_zalo": ten_zalo}
        p = phong.hien_tai()
        if p:
            for q in phong.tat_ca():              # một Zalo chỉ chơi ở một sổ: vào sổ mới thì rời sổ cũ
                if q is not p:
                    q.do["danh_ba"] = {m: v for m, v in q.do.get("danh_ba", {}).items() if v["chat_id"] != chat_id}
            p.do["danh_ba"] = so
            return
        _TEP.write_text(json.dumps(so, ensure_ascii=False, indent=1), encoding="utf-8")


def _ten_ncc() -> dict:
    ncc = luu_tru.doc_bang("NhaCungCap")
    return {r["ma_ncc"]: re.sub(r"\s*\(.*?\)", "", str(r["ten_ncc"])) for r in ncc.to_dict("records")}


def ma_moi(ma_ncc: str) -> str:
    """Mã 6 số riêng của từng NCC, sinh từ token nên người ngoài không đoán được."""
    so = hmac.new(cau_hinh.ZALO_BOT_TOKEN.encode(), (phong.ma() + ma_ncc).encode(), hashlib.sha256).hexdigest()
    return f"{int(so[:12], 16) % 1_000_000:06d}"


def loi_moi() -> list:
    """[(tên NCC, lời mời để chủ quán chép gửi)] cho những NCC chưa kết nối."""
    co = danh_ba()
    cho_nao = f"mở link {cau_hinh.ZALO_BOT_LINK}" if cau_hinh.ZALO_BOT_LINK else "quét mã QR em gửi kèm"
    return [(ten, f"Chào {ten}, {cau_hinh.TEN_QUAN} từ nay đặt hàng qua trợ lý trên Zalo cho nhanh. "
                  f"Anh/chị {cho_nao}, rồi nhắn đúng mã {ma_moi(ma)} là xong, chỉ làm 1 lần. "
                  "Sau đó có đơn trợ lý sẽ nhắn, anh/chị trả lời như bình thường nha.")
            for ma, ten in _ten_ncc().items() if ma not in co]


# ------------------------------------------------------------------ Gửi / nhận
def gui(chat_id: str, tin: str):
    """None = đã gửi; ngược lại trả lý do viết cho người đọc."""
    try:
        kq = _goi("sendMessage", {"chat_id": chat_id, "text": tin[:2000]})
    except ConnectionError:
        return "mạng tới Zalo bị ngắt, tin có thể đã đi hoặc chưa"
    if kq.get("ok"):
        return None
    if str(kq.get("error_code")) == "429":
        return "bot Zalo đã hết lượt nhắn tin của tháng này"
    if str(kq.get("error_code")) in ("401", "404"):
        return "token Zalo trong file .env không đúng"
    return "Zalo từ chối: " + str(kq.get("description", "không rõ lý do"))[:100]


def _phong_cua(chat_id):
    """Zalo này đang đóng nhà cung cấp ở sổ nào. False = chưa quen, None = sổ của máy quán."""
    for p in phong.tat_ca():
        with phong.trong(p):
            if any(v["chat_id"] == chat_id for v in danh_ba().values()):
                return p
    return False


def nhan(su_kien: dict) -> None:
    """Xử lý 1 sự kiện Zalo đưa tới."""
    import thong_bao
    tn = su_kien.get("message") or {}
    chat, ma_tin = tn.get("chat") or {}, tn.get("message_id")
    chat_id = str(chat.get("id") or "")
    if not chat_id or chat.get("chat_type") == "GROUP" or (ma_tin and ma_tin in _DA_NHAN):
        return
    _DA_NHAN.append(ma_tin)
    del _DA_NHAN[:-200]
    chu = str(tn.get("text") or "").strip()
    ten_zalo = str((tn.get("from") or {}).get("display_name") or "")

    ma = re.fullmatch(r"(?:mã|ma)?\s*:?\s*(\d{6})", chu.lower())
    if ma and _SAI.get(chat_id, 0) < 5:
        for p in phong.tat_ca():
            with phong.trong(p):
                for ma_ncc, ten in _ten_ncc().items():
                    if hmac.compare_digest(ma.group(1), ma_moi(ma_ncc)):
                        _ket_noi(ma_ncc, chat_id, ten_zalo)
                        gui(chat_id, f"Đã kết nối {ten} với {cau_hinh.TEN_QUAN}. Có đơn em sẽ nhắn ở đây, "
                                     "anh/chị trả lời như bình thường nha.")
                        thong_bao.gui(f"🤝 <b>{html.escape(ten)} đã kết nối Zalo.</b>\nTên Zalo: {html.escape(ten_zalo) or 'không rõ'}")
                        return
        _SAI[chat_id] = _SAI.get(chat_id, 0) + 1
        gui(chat_id, "Mã chưa đúng, anh/chị xem lại lời mời giúp em nha.")
        return
    cua = _phong_cua(chat_id)
    if cua is False:
        if _SAI.get(chat_id, 0) < 5:                 # người lạ nhắn nhiều cũng không tốn lượt của bot
            _SAI[chat_id] = _SAI.get(chat_id, 0) + 1
            gui(chat_id, f"Chào anh/chị, em là trợ lý đặt hàng của {cau_hinh.TEN_QUAN}. "
                         "Anh/chị nhắn mã 6 số trong lời mời để kết nối nha.")
        return
    if not chu:
        gui(chat_id, "Em mới đọc được tin chữ, anh/chị nhắn chữ giúp em nha.")
        return
    with phong.trong(cua):
        thong_bao.nhan_tin_ncc("zalo:" + chat_id, chu)


def _nghe() -> None:
    nghi = 3
    while True:
        try:
            kq = _goi("getUpdates", {"timeout": 30}, cho=45)
            nghi = 3
            if kq.get("ok"):
                r = kq.get("result") or []
                for sk in (r if isinstance(r, list) else [r]):
                    try:
                        nhan(sk)
                    except Exception as loi:
                        print("⚠️ Tin Zalo xử lý lỗi:", type(loi).__name__, loi)
            elif str(kq.get("error_code")) in ("401", "404"):
                print("⚠️ Zalo không nhận token. Kiểm tra ZALO_BOT_TOKEN trong .env rồi bật lại.")
                return
            else:
                time.sleep(1)                        # 408 = chưa có tin mới
        except ConnectionError:
            time.sleep(nghi)
            nghi = min(nghi * 2, 60)


def bat_nghe() -> None:
    """Gọi khi bật chương trình. Không có token thì thôi."""
    if not bat():
        return
    try:
        me = _goi("getMe", {}).get("result") or {}
        print("Zalo:", me.get("account_name") or me.get("display_name") or "CHƯA nhận token, kiểm tra ZALO_BOT_TOKEN",
              "| đã kết nối:", ", ".join(sorted(danh_ba())) or "chưa có nhà cung cấp nào")
    except ConnectionError as loi:
        print("⚠️ Chưa vào được Zalo:", loi)
    threading.Thread(target=_nghe, daemon=True).start()


if __name__ == "__main__":
    if not bat():
        print("Chưa có ZALO_BOT_TOKEN trong .env")
    else:
        kq = _goi("getMe", {})
        print("TOKEN ZALO OK:" if kq.get("ok") else "TOKEN ZALO SAI:", kq.get("result") or kq.get("description"))

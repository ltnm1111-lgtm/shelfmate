"""Ổ cắm 3/4 – GỌI AI. Chỉ file này được nói chuyện với Gemini / Groq.

    from goi_ai import hoi, doc_anh
    kq = hoi("Phân loại tin nhắn sau ... Trả JSON {loai, chi_tiet}", mau_gia={"loai": "xac_nhan"})
    kq = doc_anh(anh_bytes, "Đọc hóa đơn, trả JSON ...", mau_gia={...})

- Gemini chạy chính; bận thì thử lại, rồi chuyển model dự phòng, rồi Groq (nếu có khóa).
- Tất cả đều lỗi → ném LoiAI. Chỗ gọi phải bắt lỗi này để hệ thống không sập.
- Không có khóa nào (hoặc AI_GIA=1) → trả `mau_gia` để khung vẫn chạy được.
- Mỗi lần gọi ghi 1 dòng vào bảng NhatKy (bạn Số liệu đếm số lần gọi AI).
- Nhớ luật: số do Python tính. AI chỉ đọc ảnh, hiểu tin nhắn, diễn đạt.
"""
import base64
import hashlib
import json
import re
import time

import cau_hinh
import luu_tru
import phong


class LoiAI(Exception):
    pass


class HetLuot(LoiAI):
    """Bản web: hết lượt, chưa có khóa hoặc khóa bị từ chối. Câu lỗi viết sẵn cho người đọc."""


def _tach_json(van_ban: str):
    van_ban = van_ban.strip()
    van_ban = re.sub(r"^```(?:json)?\s*|\s*```$", "", van_ban)
    try:
        return json.loads(van_ban)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}|\[.*\]", van_ban, re.S)
        if m:
            return json.loads(m.group(0))
        raise LoiAI(f"AI không trả JSON hợp lệ: {van_ban[:200]}")


# ------------------------------------------------------------------ Gemini
HAN_CHU, HAN_ANH = 20, 75      # giây tối đa cho 1 câu hỏi chữ / 1 ảnh; quá thì thôi, không bắt chủ quán chờ


def _gemini(cau_lenh, anh=None, mime="image/jpeg", tra_json=True, model=None):
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=cau_hinh.GEMINI_API_KEY, http_options=types.HttpOptions(
        timeout=(12 if anh is None else 18) * 1000))       # đọc phiếu thường mất 3-8 giây, quá 18 giây là nghẽn
    noi_dung = [cau_lenh]
    if anh is not None:
        noi_dung.insert(0, types.Part.from_bytes(data=anh, mime_type=mime))
    cfg = types.GenerateContentConfig(
        temperature=0,
        response_mime_type="application/json" if tra_json else "text/plain")
    r = client.models.generate_content(model=model or cau_hinh.GEMINI_MODEL, contents=noi_dung, config=cfg)
    return r.text


# ------------------------------------------------------------------ Groq (dự phòng)
def _groq(cau_lenh, anh=None, mime="image/jpeg", tra_json=True):
    from groq import Groq
    client = Groq(api_key=cau_hinh.GROQ_API_KEY)
    if anh is None:
        content, model = cau_lenh, cau_hinh.GROQ_MODEL
    else:
        b64 = base64.b64encode(anh).decode()
        content = [{"type": "text", "text": cau_lenh},
                   {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}]
        model = cau_hinh.GROQ_MODEL_ANH
    kw = {"response_format": {"type": "json_object"}} if tra_json else {}
    r = client.chat.completions.create(model=model, temperature=0,
                                       messages=[{"role": "user", "content": content}], **kw)
    return r.choices[0].message.content


# ------------------------------------------------------------------ Mistral, OpenRouter (dự phòng thêm)
def _kieu_openai(url, khoa, model, model_anh, cau_lenh, anh, mime, tra_json):
    """Mistral và OpenRouter nói chung 'ngôn ngữ' OpenAI → gọi thẳng bằng requests."""
    import requests
    if anh is None:
        content, mdl = cau_lenh, model
    else:
        b64 = base64.b64encode(anh).decode()
        content = [{"type": "text", "text": cau_lenh},
                   {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}]
        mdl = model_anh
    body = {"model": mdl, "temperature": 0, "messages": [{"role": "user", "content": content}]}
    if tra_json:
        body["response_format"] = {"type": "json_object"}
    r = requests.post(url, json=body, timeout=60,
                      headers={"Authorization": f"Bearer {khoa}"})
    if r.status_code >= 400:
        raise RuntimeError(f"{r.status_code} {r.text[:200]}")
    return r.json()["choices"][0]["message"]["content"]


def _mistral(cau_lenh, anh=None, mime="image/jpeg", tra_json=True):
    return _kieu_openai("https://api.mistral.ai/v1/chat/completions", cau_hinh.MISTRAL_API_KEY,
                        cau_hinh.MISTRAL_MODEL, cau_hinh.MISTRAL_MODEL, cau_lenh, anh, mime, tra_json)


def _openrouter(cau_lenh, anh=None, mime="image/jpeg", tra_json=True):
    return _kieu_openai("https://openrouter.ai/api/v1/chat/completions", cau_hinh.OPENROUTER_API_KEY,
                        cau_hinh.OPENROUTER_MODEL, cau_hinh.OPENROUTER_MODEL, cau_lenh, anh, mime, tra_json)


# ------------------------------------------------------------------ Bộ nhớ câu trả lời
def _khoa_nho(cau_lenh, anh, tra_json):
    h = hashlib.sha256()
    h.update(cau_lenh.encode("utf-8"))
    h.update(anh or b"")
    h.update(b"json" if tra_json else b"text")
    return cau_hinh.THU_MUC_NHO_AI / (h.hexdigest()[:32] + ".json")


def _doc_nho(duong_dan):
    try:
        return json.loads(duong_dan.read_text(encoding="utf-8"))["kq"]
    except Exception:
        return None


def _ghi_nho(duong_dan, kq):
    try:
        duong_dan.parent.mkdir(exist_ok=True)
        duong_dan.write_text(json.dumps({"kq": kq}, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass  # không lưu được cũng không sao


def _loi_tam_thoi(e):
    chu = str(e)
    return any(x in chu for x in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED",
                                    "504", "DEADLINE_EXCEEDED", "overloaded", "high demand", "timeout", "Timeout", "timed out"))


def vi_sao(chu: str) -> str:
    """Lỗi AI nói bằng tiếng người, để khỏi phải mở nhật ký máy chủ. Không bao giờ chép nguyên văn lỗi ra màn hình."""
    for dau, cau in (("API_KEY_INVALID", "khóa AI không đúng"), ("API key not valid", "khóa AI không đúng"), ("401", "Google không nhận loại khóa AI này"),
                     ("denied access", "Google chặn dự án của khóa AI này"), ("403", "khóa AI này không được phép dùng"), ("404", "không có mô hình AI này"),
                     ("429", "khóa AI hết lượt miễn phí"), ("location is not supported", "Google không cho dùng ở nơi đặt máy chủ"),
                     ("503", "máy AI đang quá tải"), ("imed out", "AI trả lời quá lâu"), ("imeout", "AI trả lời quá lâu")):
        if dau in chu:
            return cau
    return "AI đang lỗi"


_NGHI = {}                     # model vừa nghẽn → nghỉ tới lúc nào, để phiếu sau khỏi chờ lại từ đầu


# ------------------------------------------------------------------ Hàm dùng chung
def _goi(cau_lenh, anh, mime, tra_json, mau_gia, ai_goi):
    bat_dau = time.time()
    if cau_hinh.AI_GIA and phong.NHIEU_NGUOI:            # web công khai mà không có khóa thì nói thật, không trả kết quả mẫu
        raise HetLuot("Bản web chưa gắn khóa AI nên em chưa đọc được")
    if cau_hinh.AI_GIA:
        luu_tru.ghi_nhat_ky(ai_goi, "goi_ai_GIA", cau_lenh[:80])
        if mau_gia is None:
            return {} if tra_json else "(AI giả: chưa có khóa API)"
        return mau_gia

    duong_dan = _khoa_nho(cau_lenh, anh, tra_json) if cau_hinh.AI_NHO else None
    if duong_dan is not None and duong_dan.exists():
        kq = _doc_nho(duong_dan)
        if kq is not None:
            luu_tru.ghi_nhat_ky(ai_goi, "goi_ai_NHO", cau_lenh[:80])
            return kq

    if not phong.xin_luot_ai():
        raise HetLuot("Bản web hết lượt AI của hôm nay rồi, mai có lại")

    # Thang dự phòng, thử lần lượt: Gemini (các model) → Mistral → Groq → OpenRouter.
    # Ai không có khóa của tầng nào thì tầng đó tự bỏ qua.
    cach_goi = []
    if cau_hinh.GEMINI_API_KEY:
        cach_goi += [(f"gemini:{m}", lambda m=m: _gemini(cau_lenh, anh, mime, tra_json, m))
                     for m in sorted(cau_hinh.GEMINI_MODELS,     # chữ: model nhẹ trước cho nhanh
                                 key=lambda m: anh is None and "lite" not in m)]
    if cau_hinh.MISTRAL_API_KEY:
        cach_goi.append(("mistral", lambda: _mistral(cau_lenh, anh, mime, tra_json)))
    if cau_hinh.GROQ_API_KEY:
        cach_goi.append(("groq", lambda: _groq(cau_lenh, anh, mime, tra_json)))
    if cau_hinh.OPENROUTER_API_KEY:
        cach_goi.append(("openrouter", lambda: _openrouter(cau_lenh, anh, mime, tra_json)))

    loi = []
    cach_goi.sort(key=lambda c: _NGHI.get(c[0], 0) > bat_dau)      # model đang nghỉ thì xếp cuối
    for thu_tu, (ten, ham) in enumerate(cach_goi):
        for lan in range(3):                      # bận thì chờ 2s, 4s rồi thử lại
            if loi and time.time() - bat_dau > (HAN_CHU if anh is None else HAN_ANH):
                break
            try:
                van_ban = ham()
                kq = _tach_json(van_ban) if tra_json else van_ban.strip()
                luu_tru.ghi_nhat_ky(ai_goi, f"goi_ai_{ten}",
                                    f"{time.time() - bat_dau:.1f}s | {cau_lenh[:80]}")
                print(f"[AI] {ten}: {time.time() - bat_dau:.1f} giây")
                _NGHI.pop(ten, None)
                if duong_dan is not None:
                    _ghi_nho(duong_dan, kq)
                return kq
            except Exception as e:
                print(f"[AI] {ten} chưa được sau {time.time() - bat_dau:.1f} giây: {str(e)[:80]}")
                loi.append(f"{ten} lần {lan + 1}: {str(e)[:150]}")
                if _loi_tam_thoi(e):
                    _NGHI[ten] = time.time() + 600
                    if thu_tu + 1 < len(cach_goi):
                        break                     # còn model khác thì đổi ngay, không ngồi chờ
                if _loi_tam_thoi(e) and lan < 2:
                    time.sleep(2 * (lan + 1))
                    continue
                break                             # lỗi khác (sai khóa, JSON hỏng) → đổi cách gọi
    luu_tru.ghi_nhat_ky(ai_goi, "goi_ai_LOI", " | ".join(loi)[:500])
    if phong.NHIEU_NGUOI:
        ma = re.search(r"\b[45]\d\d\b", loi[-1]) if loi else None
        raise HetLuot(f"Chưa gọi được AI: {vi_sao(loi[-1]) if loi else 'chưa có mô hình nào'}" + (f" (mã {ma.group()})" if ma else ""))
    raise LoiAI("AI đang bận hoặc lỗi, thử lại sau ít phút. Chi tiết: " + " | ".join(loi[-2:]))


def hoi(cau_lenh: str, tra_json: bool = True, mau_gia=None, ai_goi: str = "?"):
    """Hỏi AI bằng chữ. tra_json=True → trả dict/list; False → trả chuỗi."""
    return _goi(cau_lenh, None, None, tra_json, mau_gia, ai_goi)


def doc_anh(anh: bytes, cau_lenh: str, mime: str = "image/jpeg", mau_gia=None, ai_goi: str = "?"):
    """Đưa AI 1 ảnh + câu lệnh, trả JSON (dict)."""
    return _goi(cau_lenh, anh, mime, True, mau_gia, ai_goi)

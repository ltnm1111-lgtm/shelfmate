"""Ổ cắm 3/4 – GỌI AI. Chỉ file này được nói chuyện với Gemini / Groq.

    from goi_ai import hoi, doc_anh
    kq = hoi("Phân loại tin nhắn sau ... Trả JSON {loai, chi_tiet}", mau_gia={"loai": "xac_nhan"})
    kq = doc_anh(anh_bytes, "Đọc hóa đơn, trả JSON ...", mau_gia={...})

- Gemini chạy chính; lỗi / hết lượt free → tự chuyển sang Groq.
- Không có khóa nào (hoặc AI_GIA=1) → trả `mau_gia` để khung vẫn chạy được.
- Mỗi lần gọi ghi 1 dòng vào bảng NhatKy (bạn Số liệu đếm số lần gọi AI).
- Nhớ luật: số do Python tính. AI chỉ đọc ảnh, hiểu tin nhắn, diễn đạt.
"""
import base64
import json
import re
import time

import cau_hinh
import luu_tru


class LoiAI(Exception):
    pass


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
def _gemini(cau_lenh, anh=None, mime="image/jpeg", tra_json=True):
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=cau_hinh.GEMINI_API_KEY)
    noi_dung = [cau_lenh]
    if anh is not None:
        noi_dung.insert(0, types.Part.from_bytes(data=anh, mime_type=mime))
    cfg = types.GenerateContentConfig(
        temperature=0,
        response_mime_type="application/json" if tra_json else "text/plain")
    r = client.models.generate_content(model=cau_hinh.GEMINI_MODEL, contents=noi_dung, config=cfg)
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


# ------------------------------------------------------------------ Hàm dùng chung
def _goi(cau_lenh, anh, mime, tra_json, mau_gia, ai_goi):
    bat_dau = time.time()
    if cau_hinh.AI_GIA:
        luu_tru.ghi_nhat_ky(ai_goi, "goi_ai_GIA", cau_lenh[:80])
        if mau_gia is None:
            return {} if tra_json else "(AI giả: chưa có khóa API)"
        return mau_gia

    loi = []
    for ten, ham, co_khoa in (("gemini", _gemini, cau_hinh.GEMINI_API_KEY),
                              ("groq", _groq, cau_hinh.GROQ_API_KEY)):
        if not co_khoa:
            continue
        try:
            van_ban = ham(cau_lenh, anh, mime, tra_json)
            kq = _tach_json(van_ban) if tra_json else van_ban.strip()
            luu_tru.ghi_nhat_ky(ai_goi, f"goi_ai_{ten}",
                                f"{time.time() - bat_dau:.1f}s | {cau_lenh[:80]}")
            return kq
        except Exception as e:  # hết lượt, mạng lỗi, JSON hỏng → thử bên kia
            loi.append(f"{ten}: {e}")
    luu_tru.ghi_nhat_ky(ai_goi, "goi_ai_LOI", " | ".join(loi))
    raise LoiAI("Cả Gemini và Groq đều lỗi: " + " | ".join(loi))


def hoi(cau_lenh: str, tra_json: bool = True, mau_gia=None, ai_goi: str = "?"):
    """Hỏi AI bằng chữ. tra_json=True → trả dict/list; False → trả chuỗi."""
    return _goi(cau_lenh, None, None, tra_json, mau_gia, ai_goi)


def doc_anh(anh: bytes, cau_lenh: str, mime: str = "image/jpeg", mau_gia=None, ai_goi: str = "?"):
    """Đưa AI 1 ảnh + câu lệnh, trả JSON (dict)."""
    return _goi(cau_lenh, anh, mime, True, mau_gia, ai_goi)

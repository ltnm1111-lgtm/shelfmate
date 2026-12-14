"""AGENT LIÊN LẠC NHÀ CUNG CẤP – bạn Liên lạc NCC phụ trách.

Giao kèo:
    soan_tin(ma_ncc: str, cac_dong: list[dict]) -> str
        Điền vào mẫu câu cố định. KHÔNG gọi AI.
    phan_loai(tin_nhan: str) -> dict
        {"loai": 1 trong LOAI, "chi_tiet": {...}}   (gọi goi_ai.hoi)
    LOAI = xac_nhan · giao_thieu · het_hang · tang_gia · doi_ngay_giao
           · hoi_lai · tu_choi · khac
    Luật: không bao giờ gửi đơn chưa được chủ quán duyệt.

Bản hiện tại: soan_tin đã dùng được; phan_loai là BẢN GIẢ (dò từ khóa).
"""
import luu_tru
from goi_ai import LoiAI, hoi

LOAI = ["xac_nhan", "giao_thieu", "het_hang", "tang_gia",
        "doi_ngay_giao", "hoi_lai", "tu_choi", "khac"]


def soan_tin(ma_ncc: str, cac_dong: list) -> str:
    ncc = luu_tru.doc_bang("NhaCungCap").set_index("ma_ncc").loc[ma_ncc]
    ten = str(ncc["ten_ncc"]).replace(" (tên giả)", "")
    hang = "\n".join(f"- {d['ten_nl']}: {d['so_luong']:g} {d['don_vi']}" for d in cac_dong)
    ngay = cac_dong[0]["ngay_giao"]
    return (f"Chào {ten}, Tiệm bánh Mây đặt hàng giao ngày {ngay}:\n{hang}\n"
            "Anh/chị xác nhận giúp em nha. Cảm ơn!")


def phan_loai(tin_nhan: str) -> dict:
    # TODO bạn Liên lạc NCC: viết câu lệnh tử tế + 10 tin "lạ" để thử
    cau_lenh = (f"Phân loại tin nhắn của nhà cung cấp vào 1 trong: {', '.join(LOAI)}.\n"
                f"Tin: \"{tin_nhan}\"\nTrả JSON {{\"loai\": str, \"chi_tiet\": object}}")
    tu_khoa = "het_hang" if "hết" in tin_nhan.lower() else "xac_nhan"
    try:
        kq = hoi(cau_lenh, mau_gia={"loai": tu_khoa, "chi_tiet": {}}, ai_goi="lien_lac_ncc")
    except LoiAI:
        return {"loai": "khac", "chi_tiet": {"ghi_chu": "AI bận, chuyển chủ quán đọc tay"}}
    if kq.get("loai") not in LOAI:
        kq["loai"] = "khac"
    return kq

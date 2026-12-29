"""Vẽ bộ ảnh hóa đơn thử: mỗi nhà cung cấp một mẫu phiếu và logo riêng, chụp như ảnh điện thoại.

    py tham_khao/build_hoa_don.py            # vẽ cả bộ vào du_lieu/hoa_don_moi
    py tham_khao/build_hoa_don.py 0407_co_ba # chỉ vẽ phiếu có tên bắt đầu như vậy

Số lượng lấy theo đơn thật của bản demo (duyệt tối 3/7 thì 4/7 có phiếu). Bốn nhà cung cấp đều là tên giả,
logo tự vẽ, số điện thoại là số không có thật. Cần Chrome hoặc Edge để vẽ, Pillow và numpy để làm ảnh chụp.
"""
import os
import random
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

GOC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(GOC))
from phieu import bang_chu  # noqa: E402

RA = GOC / "du_lieu" / "hoa_don_moi"
CHROME = [Path(p) for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                            "/usr/bin/chromium", "/usr/bin/chromium-browser", "/usr/bin/google-chrome")]
MAY_CHU = os.name != "nt"          # máy chủ Linux: không có chữ Segoe Script, và Chrome phải tắt sandbox

BOT, BO_LAT, MEN = "Bột mì số 11 (bao 25kg)", "Bơ lạt", "Men nở khô (gói 500g)"
DUONG, MUOI, HAT = "Đường cát trắng", "Muối", "Hạt ngũ cốc trộn"
TRUNG, SUA, SOCOLA = "Trứng gà", "Sữa tươi không đường (hộp 1L)", "Sô-cô-la thanh"
CHA, TRAI = "Chả lụa", "Trái cây tươi (dâu, kiwi)"

# tên file: (mẫu, ngày, số phiếu, kiểu chụp, [(tên, số lượng, đơn vị, đơn giá)])
PHIEU = {
    "0407_phu_hung_dung_don": ("phu_hung", date(2022, 7, 4), "PH-0704/018", "go", [
        (BOT, 275, "kg", 19950), (MEN, 10, "gói", 71250), (DUONG, 10, "kg", 20900), (MUOI, 5, "kg", 7600), (HAT, 3, "kg", 80750)]),
    "0407_phu_hung_giao_thieu": ("phu_hung", date(2022, 7, 4), "PH-0704/019", "inox", [
        (BOT, 250, "kg", 19950), (MEN, 10, "gói", 71250), (MUOI, 5, "kg", 7600), (HAT, 3, "kg", 80750)]),
    "0407_minh_anh_dung_don": ("minh_anh", date(2022, 7, 4), "0002417", "da", [
        (BO_LAT, 6, "kg", 210000), (TRUNG, 30, "quả", 3200), (SUA, 12, "hộp", 32000), (SOCOLA, 4, "kg", 190000)]),
    "0407_minh_anh_giao_thieu": ("minh_anh", date(2022, 7, 4), "0002418", "go", [
        (BO_LAT, 5, "kg", 210000), (TRUNG, 30, "quả", 3200), (SUA, 12, "hộp", 32000), (SOCOLA, 1, "kg", 190000)]),
    "0407_co_ba_giao_du": ("co_ba", date(2022, 7, 4), "", "inox", [
        (CHA, 1, "kg", 220000), (TRAI, 1.5, "kg", 120000)]),
    # sáng 5/7: khớp đơn tối 4/7 khi Minh Anh còn nợ 12 hộp sữa, 2 kg sô-cô-la từ chuyến 4/7 và giao gộp một phiếu
    "0507_phu_hung_dung_don": ("phu_hung", date(2022, 7, 5), "PH-0705/011", "go", [
        (BOT, 75, "kg", 19950), (MEN, 1, "gói", 71250), (DUONG, 10, "kg", 20900), (MUOI, 1, "kg", 7600)]),
    "0507_minh_anh_giao_gop": ("minh_anh", date(2022, 7, 5), "0002431", "inox", [
        (BO_LAT, 1, "kg", 210000), (TRUNG, 30, "quả", 3200), (SUA, 12, "hộp", 32000), (SOCOLA, 2, "kg", 190000)]),
    "0507_minh_anh_giao_gop_van_thieu": ("minh_anh", date(2022, 7, 5), "0002432", "da", [
        (BO_LAT, 1, "kg", 210000), (TRUNG, 30, "quả", 3200), (SUA, 6, "hộp", 32000), (SOCOLA, 2, "kg", 190000)]),
    "0507_co_ba_dung_don": ("co_ba", date(2022, 7, 5), "", "da", [
        (CHA, 1, "kg", 220000)]),
    "0507_dai_phat_mua_bu": ("dai_phat", date(2022, 7, 5), "BL220705-0043", "da", [
        (BO_LAT, 1, "kg", 225000), (SOCOLA, 3, "kg", 205000)]),
    "0807_minh_anh_giao_du": ("minh_anh", date(2022, 7, 8), "0002466", "inox", [
        (BO_LAT, 12, "kg", 210000), (TRUNG, 90, "quả", 3200), (SOCOLA, 2, "kg", 190000)]),
    "0907_phu_hung_tang_gia": ("phu_hung", date(2022, 7, 9), "PH-0709/007", "da", [
        (BOT, 250, "kg", 21500), (MEN, 9, "gói", 71250), (DUONG, 5, "kg", 20900), (MUOI, 5, "kg", 7600), (HAT, 2, "kg", 80750)]),
}


def tien(n):
    return f"{round(n):,}".replace(",", ".")


def luong(x):
    return f"{x:g}".replace(".", ",")


CHU_WEB = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Patrick+Hand&display=block">'


# ------------------------------------------------------------------ Logo tự vẽ
def _bong_lua(x, y, goc, cao=5, mau="#c98a1b"):
    hat = "".join(f'<ellipse cx="{s * 6}" cy="{-i * 11}" rx="4" ry="8" transform="rotate({s * 28} {s * 6} {-i * 11})"/>'
                  for i in range(cao) for s in (-1, 1))
    return (f'<g transform="translate({x} {y}) rotate({goc})" fill="{mau}"><path d="M0 22V-{cao * 11}" stroke="{mau}" stroke-width="2.5"/>'
            f'{hat}<ellipse cy="-{cao * 11 + 3}" rx="4" ry="9"/></g>')


LOGO = {
    "phu_hung": f"""<svg viewBox="0 0 200 200"><circle cx="100" cy="100" r="94" fill="#fff" stroke="#17502f" stroke-width="7"/>
      <circle cx="100" cy="100" r="83" fill="none" stroke="#c98a1b" stroke-width="2.5"/>
      {_bong_lua(47, 122, -20)}{_bong_lua(153, 122, 20)}
      <path d="M73 62q27 10 54 0l-5 14q14 30 8 66q-30 9-60 0q-6-36 8-66z" fill="#17502f"/><path d="M78 76q22 7 44 0" stroke="#fff" stroke-width="3" fill="none"/>
      <text x="100" y="124" text-anchor="middle" font="" style="font:bold 34px Georgia" fill="#fff">PH</text>
      <path d="M52 158q48 24 96 0" stroke="#c98a1b" stroke-width="4" fill="none"/></svg>""",
    "minh_anh": """<svg viewBox="0 0 200 200"><path d="M100 10C140 62 172 92 172 128a72 62 0 0 1-144 0C28 92 60 62 100 10z" fill="#1d5fa8"/>
      <path d="M100 34C132 76 156 100 156 129a56 48 0 0 1-112 0C44 100 68 76 100 34z" fill="#fff"/>
      <path d="M58 122l58-16 28 14-58 17z" fill="#ffe08a"/><path d="M58 122l28 15v24l-28-15z" fill="#f2b632"/><path d="M86 137l58-17v24l-58 17z" fill="#f8cb55"/>
      <path d="M104 132v24" stroke="#1d5fa8" stroke-width="3"/><path d="M82 92q18-22 36 0" stroke="#1d5fa8" stroke-width="5" fill="none" stroke-linecap="round"/></svg>""",
    "co_ba": """<svg viewBox="0 0 200 200"><path d="M100 18L186 88q-86 26-172 0z" fill="none" stroke="#a5222a" stroke-width="7" stroke-linejoin="round"/>
      <path d="M100 18L62 97M100 18l38 79M100 18v83" stroke="#a5222a" stroke-width="3"/><path d="M60 100q2 46 40 50q38-4 40-50" fill="none" stroke="#a5222a" stroke-width="7"/>
      <path d="M82 124q18 16 36 0" stroke="#a5222a" stroke-width="5" fill="none" stroke-linecap="round"/><path d="M34 182q14-34 66-32q52-2 66 32" fill="none" stroke="#a5222a" stroke-width="7"/></svg>""",
    "dai_phat": """<svg viewBox="0 0 200 120"><path d="M20 58l42-18 42 18v44l-42 16-42-16z" fill="#111"/><path d="M20 58l42 16 42-16M62 74v44" stroke="#fff" stroke-width="4" fill="none"/>
      <path d="M96 58l42-18 42 18v44l-42 16-42-16z" fill="#111" stroke="#fff" stroke-width="4"/><path d="M96 58l42 16 42-16M138 74v44" stroke="#fff" stroke-width="4" fill="none"/>
      <path d="M62 20l38-16 38 16v28l-38 14-38-14z" fill="#111" stroke="#fff" stroke-width="4"/><path d="M62 20l38 14 38-14M100 34v28" stroke="#fff" stroke-width="4" fill="none"/></svg>""",
}


# ------------------------------------------------------------------ Chữ viết tay: chữ cái của máy + dấu tự vẽ
CHU_TAY = r"""<script>
// Phông viết tay của Windows thiếu dấu tiếng Việt nên từng dấu được vẽ bằng nét bút.
const H=[...document.querySelectorAll('[data-tay]')];let s=+document.body.dataset.hat||7;
const r=()=>(s=(s*16807)%2147483647)/2147483647-.5;
const NET={'\u0301':'M44 26L62 6','\u0300':'M38 6L56 26','\u0309':'M42 8q14-8 14 3q0 6-8 7l0 7','\u0303':'M30 20q9-13 19-5t19-6',
 '\u0302':'M32 26L49 9L66 26','\u0306':'M33 10q16 20 33 0','\u031b':'M72 48q18-2 13-19'};
for(const e of H){const t=e.dataset.tay.normalize('NFD');let ra='';
 for(let i=0;i<t.length;i++){let c=t[i],d='';while(i+1<t.length&&/[\u0300-\u036f]/.test(t[i+1]))d+=t[++i];
  if(c==' '){ra+='<i style="display:inline-block;width:.34em"></i>';continue}
  const dac=c=='đ'||c=='Đ',hoa=/[A-ZĐ]/.test(c),mu=/[\u0302\u0306]/.test(d);let g='';
  if(dac)c=c=='đ'?'d':'D';
  for(const k of d){if(k=='\u0323'){g+=`<circle cx="50" cy="118" r="4.6" fill="currentColor" stroke="none"/>`;continue}
   const y=(hoa?-14:k=='\u031b'?14:20)+(mu&&!/[\u0302\u0306\u031b]/.test(k)?-20:0),x=mu&&!/[\u0302\u0306\u031b]/.test(k)?14:0;
   g+=`<path transform="translate(${x} ${y})" d="${NET[k]||''}"/>`}
  if(dac)g+=hoa?'<path d="M10 62h36"/>':'<path d="M46 46h42"/>';
  if(c=='i'&&/[\u0300\u0301\u0303\u0309]/.test(d))c='ı';
  ra+=`<span style="display:inline-block;position:relative;transform:translateY(${(r()*.07).toFixed(3)}em) rotate(${(r()*5).toFixed(1)}deg)">${c}`+
   (g?`<svg viewBox="0 0 100 130" style="position:absolute;left:50%;margin-left:-.42em;top:-.04em;width:.84em;height:1.09em;overflow:visible;fill:none;stroke:currentColor;stroke-width:7;stroke-linecap:round">${g}</svg>`:'')+'</span>'}
 e.innerHTML=ra}
</script>"""


def tay(chu, kieu=""):
    return f'<span class="tay" data-tay="{chu}" style="{kieu}"></span>'


def chu_ky(hat, mau="#1b3a93", rong=150):
    """Nét ký ngoáy, mỗi người một kiểu."""
    r = random.Random(hat)
    x, d = 26, f"M10 {r.randint(44, 60)}C{r.randint(14, 34)} {r.randint(-30, -8)} {r.randint(44, 66)} {r.randint(-22, 4)} 34 {r.randint(56, 70)}"
    for i in range(r.randint(3, 6)):
        cao = r.randint(8, 52) if i % 2 else r.randint(6, 22)
        x += r.randint(16, 30)
        d += f"S{x - r.randint(2, 14)} {48 - cao} {x + 8} {50 + r.randint(-6, 10)}"
    d += f"q{r.randint(20, 50)} {r.randint(-40, -8)} {r.randint(50, 80)} {r.randint(-22, 6)}"
    if r.random() < .6:
        d += f"M{r.randint(0, 30)} {r.randint(66, 74)}q70 {r.randint(-26, -8)} {rong - 20} {r.randint(-20, -6)}"
    return f'<svg width="{rong}" height="70" viewBox="0 0 200 80" style="overflow:visible"><path d="{d}" fill="none" stroke="{mau}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg>'


def tick(mau="#1b3a93"):
    return f'<svg width="22" height="18" viewBox="0 0 22 18" style="position:absolute;right:-24px;top:8px;overflow:visible"><path d="M2 9l6 7L22 -2" fill="none" stroke="{mau}" stroke-width="2.4" stroke-linecap="round"/></svg>'


GIA = "Phiếu thử nghiệm của dự án ShelfMate, nhà cung cấp giả định"


# ------------------------------------------------------------------ Bốn mẫu phiếu
def phu_hung(ngay, so, dong, hat, dat, bu):
    tong = sum(q * g for _, q, _, g in dong)
    hang = "".join(f'<tr><td class="g">{i}</td><td>{t}{tick() if i % 2 else ""}</td><td class="g">{dv}</td><td class="p">{luong(q)}</td><td class="p">{tien(g)}</td><td class="p">{tien(q * g)}</td></tr>'
                   for i, (t, q, dv, g) in enumerate(dong, 1))
    hang += '<tr class="trong"><td>&nbsp;</td><td></td><td></td><td></td><td></td><td></td></tr>' * (7 - len(dong))
    ky = "".join(f'<div><b>{a}</b><small>(Ký, ghi rõ họ tên)</small><div class="o">{k}</div>{t}</div>' for a, k, t in (
        ("Người lập phiếu", chu_ky(3, "#222"), "Lê Thị Hạnh"), ("Người giao hàng", chu_ky(hat, "#1b3a93"), "Trần Văn Tài"),
        ("Người nhận hàng", chu_ky(41, "#1b3a93"), tay("Mây", "font-size:22px;color:#1b3a93"))))
    return 1000, 1085, f"""<style>body{{font:17px Arial;color:#1c1c1c;padding:46px 50px;background:#fdfdfb}}
     .dau{{display:flex;gap:20px;align-items:center;border-bottom:4px double #17502f;padding-bottom:16px}}.dau svg{{width:122px}}
     .ten{{font:bold 34px Georgia;color:#17502f;letter-spacing:1px}}.dau p{{margin:3px 0;font-size:15.5px}}
     h1{{text-align:center;font-size:33px;margin:24px 0 2px;letter-spacing:1px}}.so{{text-align:center;font-style:italic;margin-bottom:16px}}
     .kh{{line-height:1.65}}.kh b{{font-size:18px}}table{{width:100%;border-collapse:collapse;margin-top:14px}}
     th{{background:#dfeadf;border:1.4px solid #333;padding:9px 5px;font-size:16px}}td{{border:1.4px solid #333;padding:9px 10px;position:relative}}td svg{{right:8px!important}}
     .g{{text-align:center}}.p{{text-align:right}}.cong td{{font-weight:bold;font-size:20px}}.ky{{display:flex;justify-content:space-between;text-align:center;margin-top:26px}}
     .ky>div{{width:31%}}.ky small{{display:block;font-style:italic}}.o{{height:84px;padding-top:8px}}
     .dau_go{{position:absolute;left:560px;bottom:62px;border:4px solid #c4242b;color:#c4242b;font:bold 25px Arial;padding:7px 15px;transform:rotate(-11deg);opacity:.72;border-radius:6px;text-align:center}}
     .dau_go small{{display:block;font-size:16px}}</style>
     <div class="dau">{LOGO['phu_hung']}<div><div class="ten">PHÚ HƯNG</div><p><b>Kho sỉ bột mì, đường, nguyên liệu làm bánh</b></p>
     <p>Kho số 12, đường Bến Lúa, khu chợ đầu mối</p><p>ĐT: (028) 0000 0101 &nbsp;·&nbsp; Giao hàng thứ 2 đến thứ 7</p></div></div>
     <h1>PHIẾU GIAO HÀNG</h1><div class="so">Số: <b>{so}</b> &nbsp;&nbsp; Ngày {ngay:%d} tháng {ngay:%m} năm {ngay:%Y}</div>
     <div class="kh">Khách hàng: <b>Tiệm bánh Mây</b><br>{"Kèm hàng bù chuyến trước" if bu else f"Theo đơn đặt ngày: {dat:%d/%m/%Y}" if dat else "Theo đơn đã đặt"} &nbsp;&nbsp;&nbsp;&nbsp; Thanh toán: Công nợ</div>
     <table><tr><th style="width:44px">STT</th><th>Tên hàng</th><th style="width:62px">ĐVT</th><th style="width:88px">Số lượng</th><th style="width:112px">Đơn giá</th><th style="width:140px">Thành tiền</th></tr>
     {hang}<tr class="cong"><td colspan="5" class="p">TỔNG CỘNG</td><td class="p">{tien(tong)}</td></tr></table>
     <p style="margin:12px 0 4px"><i>Bằng chữ: {bang_chu(tong)}</i></p><p style="margin:4px 0"><i>Đơn giá đã trừ chiết khấu 5% cho khách quen.</i></p>
     <div class="ky">{ky}</div><div class="dau_go">ĐÃ GIAO HÀNG<small>{ngay:%d/%m/%Y}</small></div>"""


def minh_anh(ngay, so, dong, hat, dat, bu):
    ghi = "Kèm hàng bù chuyến trước" if bu else f'Đơn đặt ngày: &nbsp;<span class="m">{dat:%d/%m/%Y}</span>' if dat else "Theo đơn đã đặt"
    tong = sum(q * g for _, q, _, g in dong)
    hang = "".join(f'<tr><td class="g">{i}</td><td class="m">{t}</td><td class="g m">{dv}</td><td class="g m">{luong(q)}</td><td class="p m">{tien(g)}</td><td class="p m">{tien(q * g)}</td></tr>'
                   for i, (t, q, dv, g) in enumerate(dong, 1))
    hang += "".join(f'<tr><td class="g">{i}</td><td></td><td></td><td></td><td></td><td></td></tr>' for i in range(len(dong) + 1, 8))
    return 1000, 1010, f"""<style>body{{font:17px 'Segoe UI';color:#1d4f8f;padding:42px 46px;background:#fbe9ec}}
     .dau{{display:flex;align-items:center;gap:16px}}.dau svg{{width:112px}}.ten{{font:bold 32px 'Segoe UI'}}.dau p{{margin:1px 0;font-size:15.5px}}
     .lien{{margin-left:auto;text-align:right;font-size:15px;line-height:1.6}}.lien b{{color:#c8262d;font:bold 25px 'Courier New'}}
     h1{{text-align:center;font-size:35px;margin:20px 0 8px;letter-spacing:2px}}.d{{border-bottom:1.6px dotted #1d4f8f;display:flex;margin:7px 0;gap:10px}}
     .m{{font-family:'Courier New';font-weight:bold;color:#23232b;font-size:18.5px}}table{{width:100%;border-collapse:collapse;border:2.6px solid #1d4f8f;margin-top:16px}}
     th{{background:#1d5fa8;color:#fff;padding:9px 4px;font-weight:600}}td{{border:1.2px solid #1d4f8f;padding:8px 9px;height:25px}}.g{{text-align:center}}.p{{text-align:right}}
     .cong td{{font-weight:bold;border-top:2.6px solid #1d4f8f;font-size:20px}}.ky{{display:flex;justify-content:space-around;text-align:center;margin-top:22px}}.ky small{{display:block}}</style>
     <div class="dau">{LOGO['minh_anh']}<div><div class="ten">BƠ SỮA MINH ANH</div><p>Bơ · Sữa · Trứng · Sô-cô-la cho tiệm bánh</p><p>Số 45 đường Đồng Cỏ, phường 3 &nbsp; ĐT: (028) 0000 0202</p></div>
     <div class="lien">Liên 2: Giao khách hàng<br>Số: <b>{so}</b></div></div>
     <h1>PHIẾU GIAO HÀNG</h1>
     <div class="d">Khách hàng: <span class="m">Tiệm bánh Mây</span></div><div class="d">Ngày giao: <span class="m">{ngay:%d/%m/%Y}</span><span style="margin-left:auto">{ghi}</span></div>
     <table><tr><th style="width:44px">STT</th><th>TÊN HÀNG</th><th style="width:66px">ĐVT</th><th style="width:66px">SL</th><th style="width:118px">ĐƠN GIÁ</th><th style="width:140px">THÀNH TIỀN</th></tr>
     {hang}<tr class="cong"><td colspan="5" class="p">TỔNG CỘNG</td><td class="p m" style="font-size:20px">{tien(tong)}</td></tr></table>
     <div class="d" style="margin-top:14px">Bằng chữ: <span class="m" style="font-size:17px">{bang_chu(tong)}</span></div>
     <p style="font-size:15px;margin:8px 0"><i>Hàng lạnh, quý khách kiểm tra ngay khi nhận.</i></p>
     <div class="ky"><div><b>Người giao</b><small>(Ký tên)</small>{chu_ky(hat, "#2a2f7a")}</div><div><b>Người nhận</b><small>(Ký tên)</small>{chu_ky(41, "#2a2f7a")}</div></div>"""


def co_ba(ngay, so, dong, hat, *_):
    tong = sum(q * g for _, q, _, g in dong)
    o = lambda x, k="": f"<td {k}>{tay(x)}</td>"
    hang = "".join(f'<tr>{o(t)}{o(dv, "class=g")}{o(luong(q), "class=g")}{o(tien(g), "class=p")}{o(tien(q * g), "class=p")}</tr>' for t, q, dv, g in dong)
    hang += "<tr><td>&nbsp;</td><td></td><td></td><td></td><td></td></tr>" * (7 - len(dong))
    return 860, 1010, f"""<style>body{{font:18px 'Times New Roman';color:#a5222a;padding:52px 42px 36px;background:#fffdf4}}
     body:before{{content:'';position:absolute;left:0;right:0;top:20px;border-top:3px dotted #b9b09a}}
     .tay{{font-family:'Segoe Script','Patrick Hand',cursive;color:#1a35a0;font-size:25px;line-height:1.1;white-space:nowrap}}.dau{{display:flex;gap:18px;align-items:center}}.dau svg{{width:104px}}
     .ten{{font:bold 34px 'Times New Roman'}}.dau p{{margin:2px 0}}h1{{text-align:center;font-size:36px;margin:18px 0 10px}}.d{{border-bottom:1.6px dotted #a5222a;margin:9px 0;display:flex;gap:12px;align-items:baseline}}
     table{{width:100%;border-collapse:collapse;margin-top:16px;border:2.4px solid #a5222a;table-layout:fixed}}th{{border:1.4px solid #a5222a;padding:8px 2px}}td{{border:1.4px solid #a5222a;border-top:1px dotted #a5222a;border-bottom:0;height:47px;padding:0 7px}}
     .g{{text-align:center}}.p{{text-align:right}}.ky{{display:flex;justify-content:space-between;padding:0 50px;text-align:center;margin-top:20px}}</style>
     <div class="dau">{LOGO['co_ba']}<div><div class="ten">MỐI CHỢ CÔ BA</div><p>Chả lụa nhà làm · Trái cây tươi mỗi sáng</p><p>Sạp 27, chợ Bến Lúa &nbsp;·&nbsp; ĐT: (028) 0000 0404</p></div></div>
     <h1>HÓA ĐƠN BÁN LẺ</h1><div class="d">Tên khách hàng: {tay("Tiệm bánh Mây")}</div>
     <table><tr><th style="width:43%">TÊN HÀNG</th><th style="width:9%">ĐVT</th><th style="width:9%">SL</th><th>ĐƠN GIÁ</th><th>THÀNH TIỀN</th></tr>{hang}
     <tr><td colspan="4" class="p" style="border-top:2px solid"><b>CỘNG</b></td><td class="p" style="border-top:2px solid">{tay(tien(tong))}</td></tr></table>
     <div class="d">Thành tiền (viết bằng chữ): {tay(bang_chu(tong), "font-size:21px")}</div>
     <div style="text-align:right;margin-top:16px"><i>Ngày {tay(f"{ngay:%d}")} tháng {tay(f"{ngay:%m}")} năm {tay(f"{ngay:%Y}")}</i></div>
     <div class="ky"><div><b>KHÁCH HÀNG</b><br>{chu_ky(41, "#1a35a0")}</div><div><b>NGƯỜI BÁN HÀNG</b><br>{tay("Ba", "font-size:44px")}</div></div>"""


def dai_phat(ngay, so, dong, hat, *_):
    tong = sum(q * g for _, q, _, g in dong)
    hang = "".join(f'<tr><td colspan="4" class="t">{t}</td></tr><tr class="s"><td>{luong(q)}</td><td>{dv}</td><td class="p">{tien(g)}</td><td class="p">{tien(q * g)}</td></tr>' for t, q, dv, g in dong)
    vach = "".join(f'<i style="width:{random.Random(i + hat).choice((2, 2, 3, 5))}px;margin-right:{random.Random(i * 7 + hat).choice((2, 3, 4))}px"></i>' for i in range(62))
    return 580, 985 + 66 * max(0, len(dong) - 2), f"""<style>body{{font:21px Consolas;color:#26262b;padding:34px 30px;background:#fcfcfc}}.c{{text-align:center}}.dau svg{{width:150px}}.ten{{font:bold 31px Arial}}
     hr{{border:0;border-top:2.5px dashed #333;margin:14px 0}}h1{{font:bold 29px Arial;margin:10px 0}}table{{width:100%;border-collapse:collapse}}td,th{{padding:4px 0;text-align:left}}.p{{text-align:right!important}}
     .t{{font-weight:bold;padding-top:11px}}.tong{{display:flex;justify-content:space-between;font:bold 29px Consolas}}.k{{display:flex;justify-content:space-between;margin:5px 0}}.v{{display:flex;justify-content:center;height:62px;margin-top:16px}}.v i{{background:#26262b;height:62px}}</style>
     <div class="c dau">{LOGO['dai_phat']}<div class="ten">TỔNG HỢP ĐẠI PHÁT</div>Nguyên liệu bánh · bán sỉ và lẻ<br>88 đường Kho Mới<br>ĐT: (028) 0000 0303</div><hr>
     <h1 class="c">HÓA ĐƠN BÁN LẺ</h1><div class="k"><span>Số: {so}</span><span>Quầy 2</span></div><div class="k"><span>Ngày: {ngay:%d/%m/%Y}</span><span>08:42</span></div><div>Khách hàng: Tiệm bánh Mây</div><hr>
     <table><tr><th>SL</th><th>ĐVT</th><th class="p">Đơn giá</th><th class="p">T.Tiền</th></tr>{hang}</table><hr>
     <div class="tong"><span>TỔNG CỘNG</span><span>{tien(tong)}</span></div><div class="k"><span>Thanh toán</span><span>Tiền mặt</span></div><hr>
     <div class="c">Đổi trả trong ngày, còn nguyên bao bì<br>Cảm ơn quý khách!</div><div class="v">{vach}</div>"""


MAU = {"phu_hung": phu_hung, "minh_anh": minh_anh, "co_ba": co_ba, "dai_phat": dai_phat}


# ------------------------------------------------------------------ Vẽ phiếu rồi "chụp" bằng điện thoại
def ve_phieu(ten, tam: Path) -> Image.Image:
    mau, ngay, so, _, dong = PHIEU[ten]
    return ve(mau, ngay, so, dong, sum(map(ord, ten)), tam, ten, date.fromordinal(ngay.toordinal() - 1), "giao_gop" in ten)


def ve(mau, ngay, so, dong, hat, tam: Path, ten, dat, bu=False) -> Image.Image:
    """Vẽ một phiếu bất kì. dat = ngày đặt đơn (None thì không in, AI hay đọc nhầm nó thành ngày giao), bu = chuyến này có kèm hàng giao bù."""
    w, h, than = MAU[mau](ngay, so, dong, hat, dat, bu)
    html = tam / f"{ten}.html"
    html.write_text(f"""<!doctype html><meta charset="utf-8">{CHU_WEB if MAY_CHU else ""}<style>*{{box-sizing:border-box}}body{{margin:0;width:{w}px;height:{h}px;position:relative;overflow:hidden}}
      .tay{{font-family:'Segoe Script','Patrick Hand',cursive;white-space:nowrap}}.gia{{position:absolute;left:0;right:0;bottom:9px;text-align:center;font:11.5px Arial;color:#8a8a8a}}</style>
      <body data-hat="{hat}">{than}<div class="gia">{GIA}</div>{CHU_TAY}""", encoding="utf-8")
    trinh = next((p for p in CHROME if p.exists()), None)
    if not trinh:
        raise RuntimeError("Cần Chrome hoặc Edge để vẽ phiếu.")
    png = tam / f"{ten}.png"
    subprocess.run([str(trinh), "--headless=new", *(["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu", "--virtual-time-budget=6000"] if MAY_CHU else []), "--hide-scrollbars", f"--user-data-dir={tam / ('cr_' + ten)}", "--force-device-scale-factor=2",
                    f"--window-size={w},{h}", f"--screenshot={png}", html.as_uri()], check=True, capture_output=True, timeout=60)
    return Image.open(png).convert("RGB")


def _nhieu(rng, w, h, o_x, o_y):
    """Nhiễu mịn: vẽ ở cỡ nhỏ rồi phóng to. Trả mảng -1..1."""
    a = rng.uniform(0, 255, (max(2, h // o_y + 2), max(2, w // o_x + 2))).astype("uint8")
    return np.asarray(Image.fromarray(a).resize((w, h), Image.BICUBIC), "float32") / 127.5 - 1


def mat_ban(kieu, w, h, rng):
    if kieu == "go":
        van = _nhieu(rng, w, h, 420, 9) * .5 + _nhieu(rng, w, h, 700, 38) * .8 + _nhieu(rng, w, h, 160, 3) * .25
        nen = np.array([139, 98, 62], "float32") + van[..., None] * np.array([24, 20, 15])
        for y in range(rng.integers(120, 300), h, 430):
            nen[y:y + 5] *= .45
    elif kieu == "inox":
        van = _nhieu(rng, w, h, 900, 2) * .5 + _nhieu(rng, w, h, 700, 500) * 1.6
        nen = np.array([150, 154, 158], "float32") + van[..., None] * 13
    else:
        van = _nhieu(rng, w, h, 11, 9) * .3 + _nhieu(rng, w, h, 90, 60) * .5 + _nhieu(rng, w, h, 400, 300) * .5
        nen = np.array([92, 95, 99], "float32") + van[..., None] * 20
        nen += (rng.random((h, w, 1)) > .992) * 60
    return nen


def chup(giay: Image.Image, kieu, hat) -> Image.Image:
    rng = np.random.default_rng(hat)
    W, H = 1500, 2000
    # giấy: nếp gấp, hơi nhăn
    w, h = giay.size
    bong = 1 + _nhieu(rng, w, h, 500, 420) * .022 + _nhieu(rng, w, h, 130, 170) * .008
    for truc, dai in ((0, h), (1, w)):
        if truc == 0 or rng.random() < .5:
            vi = int(dai * rng.uniform(.47, .53))
            t = (np.arange(dai) - vi) / 9
            nep = np.where(t < 0, -np.exp(-t * t), np.exp(-t * t)) * .06 + np.where(np.arange(dai) > vi, -.018, .008)
            bong *= 1 + (nep[:, None] if truc == 0 else nep[None, :])
    p = np.asarray(giay, "float32") * bong[..., None]
    giay = Image.fromarray(p.clip(0, 255).astype("uint8"))
    # đặt lên bàn, chụp hơi nghiêng
    ty = min(W * .90 / w, H * .92 / h)
    gw, gh = w * ty, h * ty
    x0, y0 = (W - gw) / 2, (H - gh) / 2
    goc = np.radians(rng.uniform(1.0, 3.2) * rng.choice((-1, 1)))
    dich = [(x0, y0), (x0 + gw, y0), (x0 + gw, y0 + gh), (x0, y0 + gh)]
    xoay = []
    for i, (x, y) in enumerate(dich):
        x, y = x - W / 2, y - H / 2
        x *= .97 if i < 2 else 1.0                       # đầu phiếu xa máy hơn nên nhỏ hơn
        x, y = x * np.cos(goc) - y * np.sin(goc), x * np.sin(goc) + y * np.cos(goc)
        xoay.append((x * .97 + W / 2 + rng.uniform(-7, 7), y * .97 + H / 2 + rng.uniform(-7, 7)))
    nguon = [(0, 0), (w, 0), (w, h), (0, h)]
    A, b = [], []
    for (x, y), (u, v) in zip(xoay, nguon):
        A += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        b += [u, v]
    he = np.linalg.solve(np.array(A), np.array(b))
    lop = giay.transform((W, H), Image.PERSPECTIVE, he, Image.BICUBIC)
    mat = Image.new("L", (W * 2, H * 2))
    ImageDraw.Draw(mat).polygon([(x * 2, y * 2) for x, y in xoay], fill=255)
    mat = mat.resize((W, H), Image.LANCZOS)
    do = np.zeros((H, W), "float32")
    for lech, mo, dam in ((16, 22, .42), (4, 5, .35)):
        b_ = Image.new("L", (W, H))
        b_.paste(mat, (lech, lech))
        do = np.maximum(do, np.asarray(b_.filter(ImageFilter.GaussianBlur(mo)), "float32") / 255 * dam)
    nen = mat_ban(kieu, W, H, rng) * (1 - do[..., None])
    m = np.asarray(mat, "float32")[..., None] / 255
    anh = nen * (1 - m) + np.asarray(lop, "float32") * m
    # đèn bếp: sáng một góc, ngả vàng nhẹ
    yy, xx = np.mgrid[0:H, 0:W].astype("float32")
    cx, cy = W * rng.uniform(.15, .85), H * rng.uniform(.05, .35)
    sang = 1.04 - .24 * np.hypot((xx - cx) / W, (yy - cy) / H) ** 1.5
    anh = anh * sang[..., None] * np.array([1.0, .985, .945], "float32")
    anh += rng.normal(0, 2.6, (H, W, 1)) + rng.normal(0, 1.2, (H, W, 3))
    return Image.fromarray(anh.clip(0, 255).astype("uint8")).filter(ImageFilter.GaussianBlur(.55))


def main():
    loc = sys.argv[1] if len(sys.argv) > 1 else ""
    RA.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        def lam(ten):
            chup(ve_phieu(ten, Path(t)), PHIEU[ten][3], sum(map(ord, ten))).save(RA / f"{ten}.jpg", quality=88)
            return ten
        with ThreadPoolExecutor(3) as tho:
            for ten in tho.map(lam, [k for k in PHIEU if k.startswith(loc)]):
                print("đã vẽ", ten, flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

// TIỆM BÁNH MÂY 3D – diễn lại đúng nhật ký của một đêm. Mọi con số do Python gửi sang (canh_3d.py), file này chỉ vẽ.
// Bấm vào ai (hay góc nào) trong tiệm thì gửi tên mục về cho Python, Python mở trang Chủ quán đúng mục đó.
// Cách diễn: thời gian = (bước, t từ 0 tới 1). Vị trí của mọi vật là hàm của hai số đó, nên nhảy bước nào cũng đúng cảnh.
import * as T from './three.min.js';

const $ = (id) => document.getElementById(id);
const M = { socola: '#4A2C21', caramel: '#D98A3D', kem: '#FFF1DF', bot: '#F6DCC4', hong: '#F0B7AE', hatde: '#B9C98C', trang: '#FFFDF9', go: '#B9773F', goDam: '#8F5629', goSang: '#D9A066', la: '#6F9A58', laDam: '#4E7A46', do: '#C8434B', da: '#FFD9BD' };
const kep = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const em = (x) => { x = kep(x); return x * x * (3 - 2 * x); };
const doan = (t, a, b) => kep((t - a) / (b - a));
let hat = 7; const ngau = (a = 0, b = 1) => { hat = (hat * 16807) % 2147483647; return a + (b - a) * (hat / 2147483647); };

// ------------------------------------------------------------ gom hình: hàng trăm món đồ tĩnh thành MỘT lưới, máy yếu vẫn mượt
class Gom {
  constructor() { this.ds = []; }
  them(geo, mau, x = 0, y = 0, z = 0, o = {}) {
    const m = new T.Matrix4().compose(new T.Vector3(x, y, z), new T.Quaternion().setFromEuler(new T.Euler(o.rx || 0, o.ry || 0, o.rz || 0)),
      new T.Vector3(o.sx || o.s || 1, o.sy || o.s || 1, o.sz || o.s || 1));
    this.ds.push([geo, new T.Color(mau), o.cha ? o.cha.clone().multiply(m) : m]); return this;
  }
  hinh() {
    let n = 0, k = 0;
    for (const [g] of this.ds) { n += g.attributes.position.count; k += g.index ? g.index.count : g.attributes.position.count; }
    const p = new Float32Array(n * 3), q = new Float32Array(n * 3), c = new Float32Array(n * 3), ix = new Uint32Array(k);
    let a = 0, b = 0; const v = new T.Vector3(), nm = new T.Matrix4();
    for (const [g, mau, m] of this.ds) {
      const P = g.attributes.position, N = g.attributes.normal; nm.copy(m).invert().transpose();
      for (let i = 0; i < P.count; i++) {
        v.fromBufferAttribute(P, i).applyMatrix4(m); p.set([v.x, v.y, v.z], (a + i) * 3);
        v.fromBufferAttribute(N, i).transformDirection(nm); q.set([v.x, v.y, v.z], (a + i) * 3); c.set([mau.r, mau.g, mau.b], (a + i) * 3);
      }
      if (g.index) for (let i = 0; i < g.index.count; i++) ix[b++] = g.index.getX(i) + a; else for (let i = 0; i < P.count; i++) ix[b++] = a + i;
      a += P.count;
    }
    const h = new T.BufferGeometry(); h.setAttribute('position', new T.BufferAttribute(p, 3)); h.setAttribute('normal', new T.BufferAttribute(q, 3));
    h.setAttribute('color', new T.BufferAttribute(c, 3)); h.setIndex(new T.BufferAttribute(ix, 1)); return h;
  }
  luoi(vl = CHUNG) { const m = new T.Mesh(this.hinh(), vl); m.castShadow = m.receiveShadow = true; return m; }
}
const bac = new T.DataTexture(new Uint8Array([150, 196, 232, 255]), 4, 1, T.RedFormat); bac.minFilter = bac.magFilter = T.NearestFilter; bac.needsUpdate = true;
const CHUNG = new T.MeshToonMaterial({ vertexColors: true, gradientMap: bac });
const hop = (w, h, d, r = 0.05) => new T.RoundedBoxGeometry(w, h, d, 2, Math.min(r, w / 2.01, h / 2.01, d / 2.01));
const tru = (r1, r2, h, n = 18) => new T.CylinderGeometry(r1, r2, h, n);
const cau = (r, n = 14) => new T.SphereGeometry(r, n, Math.max(8, n * 0.7 | 0));
const nhong = (r, l) => new T.CapsuleGeometry(r, l, 5, 12);

// ------------------------------------------------------------ tranh vẽ bằng canvas (sàn gỗ, tường, bảng, phiếu)
function tranh(w, h, ve) {
  const c = document.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext('2d'); ve(g, w, h);
  const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 4; t.ve = (f) => { g.clearRect(0, 0, w, h); f(g, w, h); t.needsUpdate = true; }; return t;
}
const CHU = "'Be Vietnam Pro','Segoe UI',system-ui,sans-serif", CO_CHAN = "'Playfair Display',Georgia,'Times New Roman',serif";
function loang(g, w, h, mau, n, r) {          // vệt loang như màu nước
  for (let i = 0; i < n; i++) { const x = ngau(0, w), y = ngau(0, h), R = ngau(r * .4, r), k = g.createRadialGradient(x, y, 0, x, y, R); k.addColorStop(0, mau); k.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = k; g.fillRect(x - R, y - R, 2 * R, 2 * R); }
}
const sanGo = tranh(1024, 640, (g, w, h) => {
  const mau = ['#D6A066', '#CE955A', '#DDAA72', '#C98E54', '#D49C60'];
  for (let i = 0; i < 16; i++) { const y = i * h / 16; let x = -ngau(0, 200); while (x < w) { const l = ngau(170, 330); g.fillStyle = mau[ngau(0, 5) | 0]; g.fillRect(x, y, l, h / 16);
    g.strokeStyle = 'rgba(110,62,28,.10)'; for (let k = 0; k < 4; k++) { const yy = y + ngau(5, h / 16 - 5); g.beginPath(); g.moveTo(x, yy); g.bezierCurveTo(x + l * .3, yy + ngau(-4, 4), x + l * .6, yy + ngau(-4, 4), x + l, yy); g.stroke(); }
    g.fillStyle = 'rgba(96,52,24,.38)'; g.fillRect(x + l - 2, y, 2, h / 16); x += l; } g.fillStyle = 'rgba(96,52,24,.38)'; g.fillRect(0, y, w, 2); }
  loang(g, w, h, 'rgba(255,226,180,.16)', 26, 180);
});
const tuong = tranh(1024, 320, (g, w, h) => { g.fillStyle = '#FBEBD2'; g.fillRect(0, 0, w, h); loang(g, w, h, 'rgba(244,205,160,.20)', 34, 170); loang(g, w, h, 'rgba(255,252,244,.55)', 24, 150); });
function troi(g, w, h, dem) {
  const k = g.createLinearGradient(0, 0, 0, h); (dem ? ['#2F3E66', '#5A628C', '#A07F92'] : ['#A9DBEE', '#D9F0F0', '#FFF2D2']).forEach((c, i) => k.addColorStop(i / 2, c)); g.fillStyle = k; g.fillRect(0, 0, w, h);
  if (dem) { g.fillStyle = '#FFF6D8'; g.beginPath(); g.arc(w * .77, h * .22, 24, 0, 7); g.fill(); for (let i = 0; i < 26; i++) { g.globalAlpha = ngau(.3, .9); g.fillRect(ngau(0, w), ngau(0, h * .55), 2.4, 2.4); } g.globalAlpha = 1; }
  else { g.fillStyle = 'rgba(255,255,255,.85)'; for (const [x, y] of [[90, 60], [330, 95]]) for (let i = 0; i < 5; i++) { g.beginPath(); g.ellipse(x + i * 20, y + (i % 2) * 8, 24, 15, 0, 0, 7); g.fill(); } }
  const nha = dem ? ['#3B4266', '#4A4C70', '#333A5C'] : ['#F1C9A5', '#E9B7A0', '#F3DDB3'];
  for (let i = 0; i < 6; i++) { const x = i * w / 6 - 6, hh = 86 + (i * 53) % 60; g.fillStyle = nha[i % 3]; g.fillRect(x, h - hh, w / 6 + 4, hh); g.fillStyle = dem ? '#FFD98A' : '#FFF9EA'; for (let a = 0; a < 2; a++) for (let b = 0; b < 3; b++) if (!dem || (a + b + i) % 3) g.fillRect(x + 16 + a * 34, h - hh + 16 + b * 34, 14, 19); }
  g.fillStyle = dem ? '#2F4A45' : '#8DB673'; for (let i = 0; i < 12; i++) { g.beginPath(); g.arc(i * 50 + 6, h + 6, 38, 0, 7); g.fill(); }
}
const troiDem = tranh(512, 320, (g, w, h) => troi(g, w, h, true)), troiSang = tranh(512, 320, (g, w, h) => troi(g, w, h, false));
const bang = tranh(512, 360, () => {}), phieuTr = tranh(180, 240, () => {}), phieuDuyet = tranh(180, 240, () => {});
const veBang = (d, daBan) => bang.ve((g, w, h) => {
  g.fillStyle = '#35503F'; g.fillRect(0, 0, w, h); loang(g, w, h, 'rgba(255,255,255,.06)', 14, 120); g.textAlign = 'center';
  g.fillStyle = '#F6E7C9'; g.font = `600 44px ${CHU}`; g.fillText(`${d.ca === 'ngay' ? 'Hôm nay' : 'Ngày mai'} ${d.mai}`, w / 2, 56);
  const cu = d.lich_su || [], cao = Math.max(d.so_du_bao, d.so_ban, ...cu, 1), n = cu.length, o = n ? 300 / n : 0;
  cu.forEach((v, i) => { const H = 170 * v / cao; g.fillStyle = 'rgba(246,231,201,.55)'; g.fillRect(24 + i * o, 300 - H, o - 9, H); });
  if (n) { g.fillStyle = '#F6E7C9'; g.font = `600 27px ${CHU}`; g.fillText(`${n} ngày vừa bán`, 24 + 150, 338); }
  const cot = (x, w, v, chu, mau, ten) => { const H = 170 * v / cao; g.fillStyle = mau; g.fillRect(x - w / 2, 300 - H, w, H); g.fillStyle = '#FFFDF9'; g.font = `700 ${w > 80 ? 48 : 34}px ${CHU}`; g.fillText(chu, x, 290 - H); g.font = `600 27px ${CHU}`; g.fillStyle = '#F6E7C9'; g.fillText(ten, x, 338); };
  if (daBan && d.ban_that) { cot(378, 74, d.so_du_bao, d.du_bao, '#E7A65C', 'Đoán'); cot(462, 74, d.so_ban, d.ban_that, '#B9D08B', 'Bán'); } else cot(n ? 415 : 256, 120, d.so_du_bao, d.du_bao, '#E7A65C', 'Em đoán');
});
const LUAT = ['Số lượng', 'Ngân sách', 'Hạn dùng', 'Giá'], MAU_LUAT = { cho: '#8C9A8E', on: '#9CCB6B', y: '#F2B84B', do: '#F0657A' }, bangLuat = tranh(480, 220, () => {});
const veLuat = (tt) => bangLuat.ve((g, w, h) => {          // bốn điều Kiểm soát soi, đúng bốn luật trong agents/kiem_soat.py
  g.fillStyle = '#35503F'; g.fillRect(0, 0, w, h); g.textAlign = 'left'; g.textBaseline = 'middle';
  LUAT.forEach((ten, i) => { const x = 34 + (i % 2) * 226, y = 62 + (i >> 1) * 96, m = tt[i]; g.fillStyle = MAU_LUAT[m]; g.beginPath(); g.arc(x, y, 17, 0, 7); g.fill(); g.fillStyle = '#26382C'; g.font = `700 26px ${CHU}`; g.textAlign = 'center'; g.fillText({ cho: '', on: '✓', y: '!', do: '✕' }[m], x, y + 2); g.textAlign = 'left'; g.fillStyle = m === 'cho' ? '#C9D2C4' : '#FFFDF9'; g.font = `600 34px ${CHU}`; g.fillText(ten, x + 28, y + 2); });
  g.textBaseline = 'alphabetic';
});
const vePhieu = (tex, dong, dau, duyet, xau) => tex.ve((g, w, h) => {
  g.fillStyle = '#FFFDF6'; g.fillRect(0, 0, w, h); g.strokeStyle = xau ? M.do : M.caramel; g.lineWidth = 7; g.strokeRect(4, 4, w - 8, h - 8);
  g.fillStyle = M.socola; g.textAlign = 'center'; g.font = `700 25px ${CO_CHAN}`; g.fillText(dau, w / 2, 40); g.textAlign = 'left'; g.font = `600 16px ${CHU}`;
  dong.slice(0, 7).forEach((c, i) => g.fillText(c.length > 17 ? c.slice(0, 16) + '…' : c, 16, 72 + i * 22));
  if (duyet) { g.save(); g.translate(118, 194); g.rotate(-.25); g.strokeStyle = g.fillStyle = '#B8324F'; g.lineWidth = 5; g.strokeRect(-52, -21, 104, 42); g.font = `700 25px ${CHU}`; g.textAlign = 'center'; g.fillText('DUYỆT', 0, 9); g.restore(); }
});
const bien = (chu, w, h, nen, mau, co, font = CO_CHAN) => tranh(w, h, (g) => { g.fillStyle = nen; g.fillRect(0, 0, w, h); g.fillStyle = mau; g.textAlign = 'center'; g.textBaseline = 'middle'; g.font = `700 ${co}px ${font}`; g.fillText(chu, w / 2, h / 2 + 3); });

// ------------------------------------------------------------ bánh, cây, đồ đạc
const nuong = ['#D9924A', '#C97F3A', '#E0A25C'];
function croissant(b, x, y, z, s = 1, ry = 0) { const m = new T.Matrix4().makeRotationY(ry).setPosition(x, y, z); for (let i = -3; i <= 3; i++) { const a = i * .42, r = .17 * (1 - Math.abs(i) * .2); b.them(cau(1, 9), nuong[(i + 3) % 3], Math.sin(a) * .26 * s, r * s * .85, -Math.cos(a) * .2 * s + .16 * s, { sx: r * .72 * s, sy: r * s, sz: r * 1.15 * s, ry: -a, cha: m }); } }
function oBanh(b, x, y, z, s = 1, ry = 0) { const m = new T.Matrix4().makeRotationY(ry).setPosition(x, y, z); b.them(nhong(.13 * s, .26 * s), '#CF8A45', 0, .11 * s, 0, { rz: Math.PI / 2, sy: 1, cha: m }); for (const i of [-1, 0, 1]) b.them(hop(.03 * s, .02 * s, .17 * s, .01), '#F4D3A2', i * .12 * s, .24 * s, 0, { ry: .5, cha: m }); }
function baguette(b, x, y, z, rz = 0, rx = 0) { b.them(nhong(.07, .75), '#CB8541', x, y, z, { rz, rx }); }
function cupcake(b, x, y, z, kem = '#F3B8BC', s = 1) { b.them(tru(.13 * s, .09 * s, .15 * s, 12), '#A8643A', x, y + .075 * s, z); b.them(cau(.145 * s, 11), kem, x, y + .18 * s, z, { sy: .62 }); b.them(cau(.1 * s, 10), kem, x, y + .27 * s, z, { sy: .7 }); b.them(cau(.045 * s, 8), M.do, x, y + .36 * s, z); }
function banhKem(b, x, y, z, r = .34, kem = '#FFF4E4', nhan = '#E9A7A0') {
  b.them(tru(r + .1, r + .1, .03, 24), '#FFFFFF', x, y + .12, z); b.them(tru(.05, .12, .12, 12), '#FFFFFF', x, y + .06, z); y += .13;
  b.them(tru(r, r, .12, 24), '#E2AE6C', x, y + .06, z); b.them(tru(r * 1.01, r * 1.01, .05, 24), nhan, x, y + .145, z); b.them(tru(r, r, .1, 24), '#E2AE6C', x, y + .22, z); b.them(tru(r * 1.04, r * 1.04, .07, 24), kem, x, y + .3, z);
  for (let i = 0; i < 9; i++) { const a = i / 9 * 6.283; b.them(cau(.058, 8), i % 3 ? M.do : '#5A4C86', x + Math.cos(a) * r * .76, y + .37, z + Math.sin(a) * r * .76); } b.them(cau(.07, 8), M.do, x, y + .38, z);
}
function la(b, x, y, z, r, n = 9, mau = [M.la, M.laDam, '#8DB06C']) { for (let i = 0; i < n; i++) { const a = i / n * 6.283 + ngau(0, .5), k = ngau(.5, 1); b.them(cau(1, 7), mau[i % mau.length], x + Math.cos(a) * r * .55 * k, y + r * ngau(.35, 1.15), z + Math.sin(a) * r * .55 * k, { sx: r * .2, sy: r * .52, sz: r * .09, ry: -a + 1.57, rz: 0, rx: .7 * k }); } }
function chau(b, x, y, z, r, mau = '#C97B55', n = 11) { b.them(tru(r * .62, r * .44, r * .72, 14), mau, x, y + r * .36, z); b.them(tru(r * .68, r * .68, r * .13, 14), mau, x, y + r * .72, z); la(b, x, y + r * .62, z, r * 1.15, n); }
function dayLeo(b, x, y, z, dai, n = 1) { for (let k = 0; k < n; k++) { const xx = x + k * .16, L = dai * ngau(.65, 1); for (let i = 0; i < L / .13; i++) b.them(cau(1, 6), i % 2 ? M.la : M.laDam, xx + Math.sin(i * 1.3 + k) * .07, y - i * .13, z + .05 + Math.cos(i) * .03, { sx: .085, sy: .06, sz: .035, rz: i % 2 ? .7 : -.7 }); } }
function binhHoa(b, x, y, z, mau) { b.them(tru(.07, .1, .24, 12), '#E9F1EC', x, y + .12, z); for (let i = 0; i < 6; i++) { const a = i * 1.05; b.them(tru(.01, .01, .28, 5), M.laDam, x + Math.cos(a) * .05, y + .34, z + Math.sin(a) * .05, { rz: -Math.cos(a) * .3, rx: Math.sin(a) * .3 }); b.them(cau(.065, 8), i % 2 ? mau : '#FFF7EC', x + Math.cos(a) * .12, y + .48 + (i % 3) * .04, z + Math.sin(a) * .12); } }
function ban(b, x, z, w, d, h = .92, mau = M.go) { b.them(hop(w, .1, d), M.goSang, x, h, z); b.them(hop(w - .14, h - .1, d - .16), mau, x, (h - .1) / 2 + .02, z); const n = Math.max(2, Math.round(w / .75)); for (let i = 0; i < n; i++) b.them(hop(w / n - .18, h - .36, .03, .012), M.goSang, x - w / 2 + (i + .5) * w / n, h / 2, z + d / 2 - .06); }

const canh = new T.Scene(), goc = new T.Group(); canh.add(goc);
function dungTiem() {
  const b = new Gom();
  // nền nhà nổi như một mô hình thủ công
  b.them(hop(18.7, .5, 10.4, .12), '#A5683A', 0, -.31, -.1); b.them(hop(16, .36, 11, .12), '#D8CDBB', -16.9, -.4, 3.4); b.them(hop(16, .04, 2.3, .02), '#8F8A86', -16.9, -.21, 3.3);
  for (let i = 0; i < 10; i++) b.them(hop(.7, .02, .1, .005), '#FFF6E2', -22.3 + i * 1.35, -.185, 4.2);
  b.them(hop(1.5, .1, 2.2, .04), '#C99B6C', -9.35, -.12, 3.2);
  // chân tường ốp gỗ, nẹp trần
  for (let i = 0; i < 24; i++) b.them(hop(.7, 1.15, .06, .02), i % 2 ? '#C98C52' : '#C4854B', -8.62 + i * .75, .6, -4.93); b.them(hop(18, .1, .14, .03), M.goDam, 0, 1.2, -4.92); b.them(hop(18.3, .24, .3, .05), M.goDam, 0, 4.72, -4.98);
  for (let i = 0; i < 8; i++) b.them(hop(.06, 1.15, .7, .02), i % 2 ? '#C98C52' : '#C4854B', -8.93, .6, -4.6 + i * .75); b.them(hop(.14, .1, 6, .03), M.goDam, -8.92, 1.2, -2); b.them(hop(.3, .24, 6.2, .05), M.goDam, -8.98, 4.72, -2); b.them(hop(.3, 4.8, .3, .06), M.goDam, -8.98, 2.35, 1.05);
  // cửa sổ lớn giữa tường, bậu cửa đầy cây
  const cs = 1.15; b.them(hop(4.5, .16, .2), M.goDam, cs, 4.32, -4.86); b.them(hop(4.7, .16, .5), M.goDam, cs, 1.62, -4.74); for (const x of [-2.17, -.72, .72, 2.17]) b.them(hop(.13, 2.7, .16), M.goDam, cs + x, 2.96, -4.86); b.them(hop(4.4, .08, .12), M.goDam, cs, 3.5, -4.86);
  chau(b, cs - 1.75, 1.7, -4.62, .34, '#D7A184'); chau(b, cs - 1.0, 1.7, -4.62, .26, '#EFE3D0', 8); chau(b, cs + .95, 1.7, -4.62, .28, '#A9BBA0', 8); chau(b, cs + 1.75, 1.7, -4.62, .36, '#C97B55'); dayLeo(b, cs - 2.2, 4.4, -4.72, 1.5, 3); dayLeo(b, cs + 1.85, 4.4, -4.72, 1.2, 3); dayLeo(b, cs - .5, 4.4, -4.72, .45, 5);
  // khung bảng dự báo
  b.them(hop(2.72, 1.98, .12), M.goDam, -3.1, 3.3, -4.9); b.them(hop(2.4, .07, .18), M.goSang, -3.1, 2.29, -4.8); b.them(hop(1.5, .34, .16), M.goDam, -3.1, 4.42, -4.84);
  // bàn Dự báo, bàn Mua hàng
  ban(b, -3.1, -2.95, 2.3, .95); b.them(hop(.66, .44, .05), '#5B4A45', -3.55, 1.22, -3.05, { rx: -.16 }); b.them(hop(.3, .03, .2, .01), '#5B4A45', -3.55, .98, -3.0); for (let i = 0; i < 4; i++) b.them(hop(.42, .06, .3, .015), [M.do, M.hatde, M.caramel, '#7C93A8'][i], -2.35, 1.0 + i * .062, -3, { ry: i * .16 }); binhHoa(b, -4.05, .97, -2.85, '#F0B7AE');
  ban(b, .75, -2.95, 2.3, .95); b.them(tru(.32, .24, .26, 16), '#C99555', 1.42, 1.1, -2.95); b.them(new T.TorusGeometry(.29, .03, 6, 18, Math.PI), '#A8743C', 1.42, 1.2, -2.95); for (const [x, z] of [[1.33, -2.98], [1.5, -2.9], [1.43, -3.08]]) b.them(cau(.1, 9), nuong[1], x, 1.25, z); b.them(hop(.5, .02, .36, .008), '#FFFDF6', .25, .98, -2.86, { ry: .2 }); b.them(hop(.5, .02, .36, .008), '#FFF1DF', .3, 1.0, -2.9, { ry: -.1 }); b.them(tru(.09, .08, .17, 12), '#8FA9A0', -.15, 1.06, -3.05); for (let i = 0; i < 3; i++) b.them(tru(.014, .014, .27, 5), [M.do, M.caramel, M.socola][i], -.17 + i * .025, 1.22, -3.05, { rz: .2 - i * .2 });
  // cổng Kiểm soát
  const kx = 3.75, kz = -2.85; for (const x of [-.95, .95]) { b.them(hop(.22, 2.75, .26), M.goDam, kx + x, 1.37, kz); b.them(hop(.36, .16, .4), M.goSang, kx + x, .08, kz); if (x > 0) chau(b, kx + 1.42, 0, kz + .25, .36, '#D7A184', 9); } b.them(hop(2.3, .5, .3), M.goDam, kx, 2.82, kz); dayLeo(b, kx - .85, 2.62, kz + .1, .75, 2); dayLeo(b, kx + .72, 2.62, kz + .1, .6, 2);
  // kệ bánh tường phải
  for (const [y, n] of [[1.62, 0], [2.42, 1], [3.22, 2]]) { b.them(hop(2.9, .09, .62), M.goSang, 7.35, y, -4.62); for (let i = 0; i < 5; i++) { const x = 6.25 + i * .55; if (n === 0) oBanh(b, x, y + .05, -4.55, 1.12, .3); else if (n === 1) croissant(b, x, y + .06, -4.58, 1.0, ngau(-.3, .3)); else i % 2 ? cupcake(b, x, y + .05, -4.55, i === 1 ? '#F3B8BC' : '#F8E7C5', 1.1) : oBanh(b, x, y + .05, -4.55, 1.05, 1.2); } } for (const x of [5.95, 8.75]) b.them(hop(.1, 2.3, .6), M.goDam, x, 2.42, -4.62); b.them(hop(3, .12, .66), M.goDam, 7.35, 3.95, -4.62); chau(b, 6.5, 4.0, -4.6, .22, '#EFE3D0', 8); dayLeo(b, 7.7, 4.0, -4.36, 1.0, 5);
  b.them(tru(.36, .28, .62, 16), '#B98547', 8.25, .32, -3.95); for (let i = 0; i < 7; i++) baguette(b, 8.25 + Math.cos(i) * .16, .82, -3.95 + Math.sin(i) * .16, Math.cos(i) * .22, -Math.sin(i) * .2);
  // tranh cây cỏ nhỏ trên tường
  for (const [x, y, s] of [[-1.35, 3.7, .8], [-1.35, 2.75, .8]]) { b.them(hop(.72 * s, .86 * s, .06), M.goSang, x, y, -4.92); b.them(hop(.58 * s, .72 * s, .03, .01), '#FFFBF0', x, y, -4.88); b.them(tru(.012, .012, .42 * s, 5), M.laDam, x, y - .04, -4.85); for (let i = 0; i < 5; i++) b.them(cau(1, 7), i % 2 ? M.la : '#97B47A', x + (i % 2 ? .1 : -.1) * s, y - .16 * s + i * .08 * s, -4.85, { sx: .1 * s, sy: .04 * s, sz: .012, rz: i % 2 ? .6 : -.6 }); }
  // kệ kho
  const x0 = -8.45, x1 = -4.95; for (const x of [x0, x1]) b.them(hop(.14, 3.5, .95), M.goDam, x, 1.76, -4.35); for (const y of [.14, 1.2, 2.2, 3.18]) b.them(hop(3.5, .1, .95), M.goSang, (x0 + x1) / 2, y, -4.35); b.them(hop(3.7, .13, 1.02), M.goDam, (x0 + x1) / 2, 3.55, -4.35); chau(b, -8, 3.6, -4.3, .24, '#EFE3D0', 8); dayLeo(b, -5.4, 3.6, -3.9, .8, 3);
  // quầy của chủ quán và tủ kính
  ban(b, 6.05, 1.55, 4.7, 1.12, 1.08); b.them(hop(4.9, .1, 1.3), M.goSang, 6.05, 1.1, 1.55);
  for (const x of [3.45, 8.75]) b.them(hop(.13, 3.9, .13), M.goDam, x, 1.95, 1.0); b.them(hop(5.6, .16, .18), M.goDam, 6.1, 3.9, 1.0); dayLeo(b, 3.5, 3.88, 1.06, .7, 2); dayLeo(b, 8.3, 3.88, 1.06, .8, 3);
  b.them(hop(.46, .34, .36), '#8A5A3B', 4.55, 1.32, 1.42); b.them(hop(.4, .22, .05), '#F3E2C6', 4.55, 1.62, 1.35, { rx: -.3 }); for (let i = 0; i < 6; i++) b.them(cau(.03, 6), '#FFF1DF', 4.44 + (i % 3) * .11, 1.36 + (i > 2 ? .08 : 0), 1.61); binhHoa(b, 3.95, 1.15, 1.6, '#F2C14E');
  const tx = 7.15; b.them(hop(2.5, .07, .95, .02), M.goDam, tx, 1.19, 1.55); b.them(hop(2.5, .07, .95, .02), M.goDam, tx, 2.13, 1.55); for (const a of [-1.21, 1.21]) for (const c of [-.44, .44]) b.them(hop(.06, .95, .06, .02), M.goDam, tx + a, 1.66, 1.55 + c); b.them(hop(2.36, .03, .62, .01), '#E9D3B2', tx, 1.68, 1.4);
  for (let i = 0; i < 6; i++) cupcake(b, tx - .98 + i * .39, 1.23, 1.76, ['#F3B8BC', '#F8E7C5', '#C9A189'][i % 3], .95); for (let i = 0; i < 5; i++) croissant(b, tx - .9 + i * .45, 1.71, 1.5, .85, .2);
  banhKem(b, tx - .72, 2.17, 1.5, .33); banhKem(b, tx + .3, 2.17, 1.5, .27, '#F6C9C4', '#FFF4E4'); chau(b, tx + 1, 2.17, 1.5, .2, '#EFE3D0', 8);
  // bàn Liên lạc nhà cung cấp: điện thoại bàn, hòm thư
  ban(b, -.9, 1.75, 2.1, .95); b.them(hop(.46, .16, .34), '#C4574B', -1.35, 1.05, 1.72); b.them(nhong(.055, .38), '#C4574B', -1.35, 1.23, 1.72, { rz: Math.PI / 2 }); for (const x of [-.2, .2]) b.them(cau(.085, 9), '#C4574B', -1.35 + x, 1.2, 1.72); b.them(tru(.09, .09, .03, 14), '#FFF1DF', -1.35, 1.14, 1.86, { rx: .8 }); for (let i = 0; i < 3; i++) b.them(hop(.36, .02, .24, .006), i % 2 ? '#FFFDF6' : '#F6DCC4', -.45, .98 + i * .022, 1.8, { ry: i * .25 }); cupcake(b, -.08, .97, 1.7, '#F8E7C5', 1);
  // bàn trà cho khách, thảm
  b.them(tru(2.0, 2.0, .03, 40), '#E9B9A6', -5.2, 0, 1.55); b.them(tru(1.75, 1.75, .035, 40), '#F6DCC4', -5.2, 0, 1.55); b.them(tru(.72, .72, .07, 28), M.goSang, -5.2, .86, 1.45); b.them(tru(.07, .1, .84, 10), M.goDam, -5.2, .42, 1.45); b.them(tru(.36, .4, .06, 18), M.goDam, -5.2, .04, 1.45); banhKem(b, -5.2, .89, 1.4, .25); b.them(tru(.09, .07, .11, 12), '#FFFFFF', -4.78, .95, 1.72); b.them(tru(.09, .07, .11, 12), '#FFFFFF', -5.62, .95, 1.72);
  for (const s of [-1, 1]) { const x = -5.2 + s * 1.12; b.them(tru(.32, .3, .08, 18), '#E3A58F', x, .55, 1.5); for (let i = 0; i < 4; i++) b.them(tru(.03, .03, .54, 6), M.goDam, x + (i % 2 ? .2 : -.2), .27, 1.5 + (i > 1 ? .2 : -.2)); b.them(hop(.08, .62, .52, .04), M.goSang, x + s * .3, .92, 1.5); }
  chau(b, -8.35, 0, .3, .55, '#C97B55', 14); chau(b, 8.45, 0, -.55, .62, '#D7A184', 15); chau(b, 2.35, 0, 3.9, .34, '#EFE3D0', 10);
  // mái hiên, đèn lồng cửa
  for (let i = 0; i < 7; i++) b.them(hop(1.15, .06, .46, .02), i % 2 ? '#F7DDBE' : '#D8846E', -9.45, 3.62, 1.5 + i * .46, { rz: .42 }); for (const z of [1.3, 4.5]) b.them(hop(.13, 3.5, .13), M.goDam, -9.0, 1.7, z); b.them(hop(.16, .16, 3.5), M.goDam, -9.0, 3.9, 2.9);
  goc.add(b.luoi());

  const tam = (w, h, map, x, y, z, ry = 0, vl = T.MeshLambertMaterial, o = {}) => { const m = new T.Mesh(new T.PlaneGeometry(w, h), new vl({ map, ...o })); m.position.set(x, y, z); m.rotation.y = ry; m.receiveShadow = vl !== T.MeshBasicMaterial; goc.add(m); return m; };
  const san = tam(18.2, 9.9, sanGo, 0, 0, -.1); san.rotation.x = -Math.PI / 2; san.position.y = -.05; san.renderOrder = -1;
  tam(18, 4.8, tuong, 0, 2.35, -5); tam(6, 4.8, tuong, -9, 2.35, -2, Math.PI / 2);
  const gx = new Gom().them(hop(18.4, 4.9, .18, .03), '#E8C9A0', 0, 2.35, -5.12).them(hop(.18, 4.9, 6.2, .03), '#E8C9A0', -9.12, 2.35, -2.02).luoi(); goc.add(gx);
  A.troiD = tam(4.3, 2.6, troiDem, cs, 2.95, -4.95, 0, T.MeshBasicMaterial, { transparent: true }); A.troiS = tam(4.3, 2.6, troiSang, cs, 2.95, -4.94, 0, T.MeshBasicMaterial, { transparent: true });
  tam(2.5, 1.76, bang, -3.1, 3.3, -4.82, 0, T.MeshBasicMaterial); tam(1.4, .28, bien('DỰ BÁO', 400, 80, '#8F5629', '#FFF1DF', 54), -3.1, 4.42, -4.75, 0, T.MeshBasicMaterial);
  tam(2.0, .38, bien('KIỂM SOÁT', 512, 96, '#8F5629', '#FFF1DF', 58), kx, 2.82, kz + .16, 0, T.MeshBasicMaterial);
  tam(3.3, .42, bien('KHO NGUYÊN LIỆU', 768, 96, '#8F5629', '#FFF1DF', 56), (x0 + x1) / 2, 3.86, -4.6, 0, T.MeshBasicMaterial);
  const logo = tam(1.9, .5, bien('Tiệm bánh Mây', 512, 128, '#FFF6E8', M.socola, 62), 5.0, .58, 2.12, 0, T.MeshBasicMaterial); logo.renderOrder = 1;
  // kính tủ bánh
  const kinh = new T.Mesh(new T.PlaneGeometry(2.4, .9), new T.MeshBasicMaterial({ color: '#EAF7F6', transparent: true, opacity: .16, depthWrite: false })); kinh.position.set(tx, 1.66, 2.0); goc.add(kinh);
  // ba đèn nâu trên quầy, hai đèn trên hai bàn làm việc
  const d = new Gom(), bong = new Gom(); for (const [x, y, z] of [[5.75, 3.3, 1.0], [6.95, 3.3, 1.0], [8.1, 3.3, 1.0]]) { d.them(tru(.014, .014, .5, 5), M.socola, x, y + .4, z); d.them(new T.CylinderGeometry(.1, .44, .34, 22, 1, true), '#8A5232', x, y + .05, z); d.them(tru(.1, .1, .08, 12), '#8A5232', x, y + .25, z); bong.them(cau(.13, 12), '#FFE9B0', x, y - .04, z); }
  const den = d.luoi(new T.MeshToonMaterial({ vertexColors: true, gradientMap: bac, side: T.DoubleSide })); goc.add(den); A.bong = new T.Mesh(bong.hinh(), new T.MeshBasicMaterial({ vertexColors: true })); goc.add(A.bong);
  // thanh chắn và đèn báo của Kiểm soát
  A.chan = new T.Group(); A.chan.position.set(kx - .82, .98, kz + .2); const tc = new Gom(); for (let i = 0; i < 6; i++) tc.them(hop(.29, .11, .08, .03), i % 2 ? '#FFFDF6' : '#D66A5B', .14 + i * .28, 0, 0); A.chan.add(tc.luoi()); goc.add(A.chan);
  goc.add(new Gom().them(hop(2.46, 1.2, .1), M.goDam, kx, 3.72, kz).them(hop(.09, .2, .09), M.goDam, kx - .8, 3.1, kz).them(hop(.09, .2, .09), M.goDam, kx + .8, 3.1, kz).luoi()); tam(2.3, 1.05, bangLuat, kx, 3.72, kz + .06, 0, T.MeshBasicMaterial);
  // con mèo ngủ trên thảm
  const me = new Gom().them(cau(.36, 18), '#FFF3E0', 0, .22, 0, { sx: 1.3, sy: .7, sz: .95 }).them(cau(.2, 12), '#E09A55', -.2, .33, -.04, { sx: 1.2, sy: .75 }).them(cau(.25, 18), '#FFF3E0', .36, .3, .16, { sy: .88 }).them(cau(.15, 12), '#E09A55', .27, .42, .12, { sy: .7 });
  for (const x of [-.13, .13]) me.them(new T.ConeGeometry(.085, .17, 4), x < 0 ? '#E09A55' : '#FFF3E0', .36 + x, .53, .14, { rz: -x * 1.6 }).them(new T.TorusGeometry(.04, .011, 5, 8, Math.PI), '#4A2C21', .36 + x * .72, .3, .395, { rz: Math.PI }); me.them(cau(.026, 8), '#E58A86', .36, .25, .41);
  A.meo = new T.Group(); A.meo.add(me.luoi()); A.meo.position.set(-3.75, .03, 2.75); A.meo.rotation.y = -.15; A.duoi = new T.Group(); A.duoi.position.set(-.4, .12, .05); A.duoi.add(new Gom().them(nhong(.05, .42), '#E09A55', -.05, 0, .26, { rx: Math.PI / 2 }).luoi()); A.meo.add(A.duoi); goc.add(A.meo);
}

// ------------------------------------------------------------ nhân vật: đầu to thân nhỏ, mỗi vai một màu áo và một món đồ
function nguoi(o) {
  const n = new T.Group(), than = new T.Group(); n.add(than); const b = new Gom(), s = o.cao || 1.17;
  b.them(new T.LatheGeometry([[0, .5], [.3, .5], [.31, .62], [.27, .9], [.2, 1.1], [.1, 1.17], [0, 1.18]].map(([x, y]) => new T.Vector2(x, y)), 20), o.ao, 0, 0, 0);
  b.them(new T.CylinderGeometry(.262, .322, .46, 16, 1, true, -1.05, 2.1), o.tap, 0, .74, .012, { s: 1.03 }); b.them(hop(.3, .2, .03, .012), o.tap, 0, 1.0, .235, { rx: -.22 }); b.them(hop(.2, .11, .03, .012), '#FFFDF6', 0, .76, .325, { rx: -.1 });
  const dy = 1.52; b.them(cau(.38, 24), M.da, 0, dy, 0, { sy: .95 }); for (const x of [-1, 1]) { b.them(cau(.05, 12), '#3A231A', x * .135, dy - .015, .352, { sy: 1.35, sz: .5 }); b.them(cau(.017, 8), '#FFFFFF', x * .135 + .016, dy + .018, .381); b.them(cau(.062, 10), '#F5A99B', x * .225, dy - .105, .312, { sy: .6, sz: .35 }); b.them(cau(.07, 10), M.da, x * .375, dy - .02, 0); }
  b.them(new T.TorusGeometry(.05, .012, 6, 10, Math.PI), '#A14E3F', 0, dy - .1, .362, { rz: Math.PI });
  b.them(new T.SphereGeometry(.405, 24, 14, 0, 6.2832, 0, 1.75), o.toc, 0, dy + .015, -.035, { rx: -.5 }); for (let i = -2; i <= 2; i++) b.them(cau(.13, 10), o.toc, i * .13, dy + .26 - Math.abs(i) * .035, .25 - Math.abs(i) * .035, { sy: .62, sz: .55, rz: -i * .25 });
  if (o.kieu === 'bui') { b.them(cau(.17, 14), o.toc, 0, dy + .2, -.42); } else if (o.kieu === 'duoi') { b.them(nhong(.1, .3), o.toc, 0, dy - .12, -.43, { rx: .3 }); b.them(cau(.06, 8), o.tap, 0, dy + .08, -.42); } else if (o.kieu === 'dai') { b.them(hop(.6, .5, .24, .1), o.toc, 0, dy - .16, -.24); }
  if (o.non === 'bep') { b.them(tru(.3, .29, .17, 20), '#FFFDF6', 0, dy + .39, -.05); for (let i = 0; i < 6; i++) b.them(cau(.17, 12), '#FFFDF6', Math.cos(i * 1.047) * .17, dy + .55, Math.sin(i * 1.047) * .17 - .05); b.them(cau(.2, 12), '#FFFDF6', 0, dy + .62, -.05); b.them(tru(.305, .3, .05, 20), o.ao, 0, dy + .33, -.05); }
  else if (o.non === 'noi') { b.them(cau(.33, 18), o.ao, .03, dy + .33, -.05, { sy: .42, rz: -.12 }); b.them(cau(.04, 8), o.ao, .05, dy + .48, -.05); } else if (o.non === 'ket') { b.them(new T.SphereGeometry(.4, 20, 10, 0, 6.2832, 0, 1.4), o.ao, 0, dy + .07, -.02); b.them(tru(.25, .25, .035, 18), o.ao, 0, dy + .17, .3, { sz: .9 }); }
  else if (o.non === 'khan') { b.them(new T.TorusGeometry(.385, .055, 8, 26), o.ao, 0, dy + .19, -.02, { rx: 1.35 }); for (const x of [-1, 1]) b.them(cau(.09, 8), o.ao, x * .09, dy + .36, .18, { sx: 1.2, sy: .7, sz: .5, rz: x * .6 }); }
  if (o.kinh) for (const x of [-1, 1]) b.them(new T.TorusGeometry(.085, .013, 6, 18), M.socola, x * .135, dy - .01, .372);
  than.add(b.luoi());
  const chi = (g, x, y, z) => { const p = new T.Group(); p.position.set(x, y, z); p.add(g.luoi()); than.add(p); return p; };
  const tay = (x) => chi(new Gom().them(nhong(.075, .2), o.ao, 0, -.14, 0).them(cau(.082, 10), M.da, 0, -.34, 0), x, 1.03, 0), chan = (x) => { const p = new T.Group(); p.position.set(x, .52, 0); p.add(new Gom().them(nhong(.085, .2), '#6E4B3A', 0, -.2, 0).them(cau(.11, 10), M.socola, 0, -.44, .035, { sy: .62, sz: 1.35 }).luoi()); n.add(p); return p; };
  n.tay = [tay(-.3), tay(.3)]; n.tay[0].rotation.z = -.16; n.tay[1].rotation.z = .16; n.chan = [chan(-.12), chan(.12)]; n.than = than; n.scale.setScalar(s); n.cao = 2.35 * s; goc.add(n);
  if (o.do) { const d = o.do(new Gom()).luoi(); n.tay[1].add(d); n.doTay = d; }
  return n;
}
// ------------------------------------------------------------ đường việc đi trên sàn: chấm sáng dần theo từng bước, đi hết là khép một vòng
const DUONG = { du_bao: [[-3.1, -2.2], [-1.5, -2.1], [.2, -2.1]], mua: [[.75, -2.1], [2.2, -2.1], [3.3, -1.9]], soat: [[3.75, -1.8], [4.3, -.9], [4.9, -.1]], chu: [[4.6, 2.75], [2.6, 2.75], [.6, 2.75]], lien: [[-.4, 2.75], [-2.4, 3.3], [-8.4, 3.45]], kho: [[-7.7, 2.7], [-7.6, -.9], [-6.9, -2.2]], kq: [[-6.3, -2.3], [-5.2, -2.1], [-3.7, -2.1]] };
function dungDuong() {
  const ds = []; for (const k in DUONG) { const d = duongDi(DUONG[k].map(([x, z]) => P(x, z))), n = Math.round(d(1).s / .36); for (let i = 0; i <= n; i++) ds.push([k, i / n, d(i / n).p]); }
  const g = new Gom(), hinh = tru(.085, .085, .02, 12); for (const [, , p] of ds) g.them(hinh, '#FFF', p.x, .045, p.z); A.cham = new T.Mesh(g.hinh(), new T.MeshBasicMaterial({ vertexColors: true })); A.chamDs = ds; A.chamDinh = hinh.attributes.position.count; goc.add(A.cham);
  const vong = (mau, o) => { const m = new T.Mesh(new T.TorusGeometry(.6, .05, 5, 40), new T.MeshBasicMaterial({ color: mau, transparent: true, opacity: o })); m.rotation.x = -Math.PI / 2; goc.add(m); return m; }; A.vong = vong('#D98A3D', .9); A.vong2 = vong('#4A2C21', .75); A.vong2.visible = false;
  const manh = new T.PlaneGeometry(.15, .1), son = ['#D98A3D', '#F0B7AE', '#8DB06C', '#C8434B', '#FFFDF6'].map((c) => new T.MeshBasicMaterial({ color: c, side: T.DoubleSide })); A.giay = Array.from({ length: 24 }, (_, i) => { const m = new T.Mesh(manh, son[i % 5]); m.visible = false; goc.add(m); return m; });
}
const MAU_CHAM = [new T.Color('#F7E6CB'), new T.Color('#7A2E1E'), new T.Color('#FFFFFF')];
function sangDuong(t) {
  const thu = BUOC.map((b) => b.vai); let doi = false;
  A.chamDs.forEach(([k, u], i) => { const j = thu.indexOf(k), m = j < 0 || j > buoc || saiDang ? 0 : j < buoc ? 1 : BUOC[buoc].cho || BUOC[buoc].chan ? 0 : u <= t ? 1 : 0, dau = j === buoc && m && t < 1 && t - u < .12 ? 2 : m; if (A.chamCu[i] !== dau) { A.chamCu[i] = dau; const c = MAU_CHAM[dau], mau = A.cham.geometry.attributes.color; for (let v = i * A.chamDinh; v < (i + 1) * A.chamDinh; v++) mau.setXYZ(v, c.r, c.g, c.b); doi = true; } }); if (doi) A.cham.geometry.attributes.color.needsUpdate = true;
}
function tungGiay(k, x, y, z) { const hien = k > 0 && k < 1; A.giay.forEach((m, i) => { m.visible = hien; if (!hien) return; const a = i * 2.4, r = (.5 + (i % 7) * .22) * Math.sqrt(k) * 1.5; m.position.set(x + Math.cos(a) * r, Math.max(.05, y + Math.sin(k * Math.PI) * (1 + (i % 5) * .22) - k * k * 1.6), z + Math.sin(a) * r); m.rotation.set(k * 9 + i, i, k * 7); m.scale.setScalar(k > .8 ? (1 - k) * 5 : 1); }); }
// vị trí: nhà = đứng làm việc, ra = điểm đi vòng khỏi bàn
const A = { ng: {} }, NHA = { du_bao: [-3.1, -3.85], mua: [.75, -3.85], soat: [3.75, -3.35], chu: [5.35, .5], lien: [-.9, .85], kho: [-6.7, -2.75] };
function dungNguoi() {
  const n = A.ng; n.du_bao = nguoi({ ao: '#7C93A8', tap: M.kem, toc: '#5B3A29', kieu: 'duoi', non: 'noi', kinh: true });
  n.mua = nguoi({ ao: '#D98A3D', tap: '#FFF6E8', toc: '#3B2A25', kieu: 'bui', non: 'khan' }); n.soat = nguoi({ ao: '#5E8047', tap: '#EEF2DC', toc: '#2F2522', non: 'ket', do: (g) => g.them(new T.TorusGeometry(.13, .025, 8, 20), M.socola, 0, -.42, .2).them(tru(.022, .022, .22, 8), M.socola, 0, -.36, .02, { rx: 1.4 }) });
  n.chu = nguoi({ ao: '#FFFDF6', tap: '#EFA9A4', toc: '#6B3F2A', kieu: 'dai', non: 'bep', cao: 1.3 }); n.lien = nguoi({ ao: '#C4574B', tap: '#FCE3D6', toc: '#8A5A3B', kieu: 'dai', non: 'noi' });
  n.kho = nguoi({ ao: '#8A6A4F', tap: '#DCE5C0', toc: '#2F2522', non: 'ket' }); A.khach = [['#A9BBA0', '#F3E2C6', 'bui'], ['#E3A58F', '#FFFDF6', 'dai'], ['#8E9CC0', '#F6DCC4', '']].map(([ao, tap, kieu], i) => nguoi({ ao, tap, toc: ['#3B2A25', '#A0673D', '#2F2522'][i], kieu, cao: 1.12 }));
  const ph = new T.Mesh(new T.PlaneGeometry(.62, .82), new T.MeshBasicMaterial({ map: phieuTr, side: T.DoubleSide })); goc.add(ph); A.phieu = ph;
  A.thung = new Gom().them(hop(.72, .46, .52), '#C99555', 0, 0, 0).them(hop(.74, .05, .1, .02), '#F3E2C6', 0, .22, 0).them(cau(.1, 8), M.do, -.18, .27, .1).them(cau(.1, 8), '#FFF1DF', .02, .28, -.05).them(cau(.1, 8), '#8DB06C', .2, .27, .08).luoi(); goc.add(A.thung);
  A.thu = [0, 1, 2, 3].map(() => { const m = new Gom().them(hop(.36, .24, .03, .01), '#FFFDF6', 0, 0, 0).them(new T.ConeGeometry(.17, .13, 3), '#F0B7AE', 0, .05, .012, { rx: 0, rz: Math.PI, sz: .15 }).luoi(); goc.add(m); return m; });
  // xe giao hàng
  const x = new Gom(); x.them(hop(2.5, 1.65, 1.6, .12), '#FFF3DF', .35, 1.2, 0).them(hop(2.52, .28, 1.62, .06), '#D8846E', .35, .74, 0).them(hop(1.15, 1.25, 1.5, .18), '#D8846E', -1.45, .98, 0).them(hop(.5, .5, 1.3, .06), '#BFE0E6', -1.82, 1.3, 0).them(hop(.16, .2, 1.5, .05), M.goSang, -2.05, .5, 0).them(hop(.05, 1.3, 1.3, .02), '#C99555', 1.6, 1.15, 0);
  for (const a of [-1.35, 1.0]) for (const z of [-.74, .74]) x.them(tru(.33, .33, .2, 18), '#4B4543', a, .33, z, { rx: Math.PI / 2 }).them(tru(.14, .14, .22, 12), '#EDE4D6', a, .33, z, { rx: Math.PI / 2 }); croissant(x, .35, 1.12, .82, 1.6, 0); A.xe = new T.Group(); A.xe.add(x.luoi()); goc.add(A.xe);
}

// ------------------------------------------------------------ kệ kho: đầy vơi theo tồn thật
const O_KHO = [[-7.85, .19], [-6.7, .19], [-5.55, .19], [-8, 1.25], [-7.12, 1.25], [-6.24, 1.25], [-5.38, 1.25], [-8, 2.25], [-7.12, 2.25], [-6.24, 2.25], [-5.38, 2.25]];
const VE_KHO = {
  'Bột': (g, x, y, i) => g.them(hop(.42, .3, .5, .13), '#F3E6D0', x + (i % 2 ? .22 : -.22), y + .15 + (i >> 1) * .27, -4.3).them(hop(.2, .1, .02, .01), M.caramel, x + (i % 2 ? .22 : -.22), y + .16 + (i >> 1) * .27, -4.045),
  'Bơ': (g, x, y, i) => g.them(hop(.4, .15, .3, .03), i % 2 ? '#FBE08E' : '#F6D272', x + (i % 2 ? .2 : -.2), y + .08 + (i >> 1) * .16, -4.2), 'Đường': (g, x, y, i) => g.them(hop(.32, .28, .3, .08), '#FFFFFF', x + (i % 2 ? .18 : -.18), y + .14 + (i >> 1) * .26, -4.2).them(hop(.18, .08, .02, .01), '#8E9CC0', x + (i % 2 ? .18 : -.18), y + .15 + (i >> 1) * .26, -4.04),
  'Trứng': (g, x, y, i) => { g.them(hop(.62, .06, .36, .02), '#C9A98A', x, y + .04 + i * .13, -4.2); for (let k = 0; k < 5; k++) g.them(cau(.062, 8), '#F7E3CC', x - .24 + k * .12, y + .1 + i * .13, -4.1, { sy: 1.2 }); }, 'Sữa': (g, x, y, i) => g.them(hop(.17, .42, .17, .02), '#FFFFFF', x - .3 + (i % 5) * .15, y + .21, -4.15).them(hop(.175, .13, .175, .02), '#8FB7D8', x - .3 + (i % 5) * .15, y + .19, -4.15),
  'Sô': (g, x, y, i) => g.them(hop(.52, .07, .3, .015), i % 2 ? '#5B3323' : '#70412C', x, y + .04 + i * .08, -4.2), 'Hạt': (g, x, y, i) => g.them(tru(.13, .13, .26, 12), '#D7B37B', x + (i % 2 ? .16 : -.16), y + .13 + (i >> 1) * .27, -4.15).them(tru(.135, .135, .05, 12), M.goDam, x + (i % 2 ? .16 : -.16), y + .26 + (i >> 1) * .27, -4.15),
  'Chả': (g, x, y, i) => g.them(tru(.09, .09, .52, 12), i % 2 ? '#7E9B62' : '#6F8D55', x, y + .09 + (i >> 1) * .16, -4.25 + (i % 2) * .19, { rz: Math.PI / 2 }), 'Trái': (g, x, y, i) => { g.them(hop(.3, .1, .3, .02), M.goSang, x + (i % 2 ? .17 : -.17), y + .05 + (i >> 1) * .2, -4.2); for (let k = 0; k < 4; k++) g.them(cau(.062, 8), k % 3 ? M.do : '#8DB06C', x + (i % 2 ? .17 : -.17) - .07 + (k % 2) * .14, y + .13 + (i >> 1) * .2, -4.27 + (k >> 1) * .14); },
  'Men': (g, x, y, i) => g.them(hop(.22, .26, .1, .02), '#E8B04C', x - .28 + (i % 5) * .14, y + .13, -4.15), 'Muối': (g, x, y, i) => g.them(tru(.11, .11, .3, 12), '#CFE0E8', x + (i % 2 ? .15 : -.15), y + .15 + (i >> 1) * .3, -4.15).them(tru(.115, .115, .05, 12), '#7C93A8', x + (i % 2 ? .15 : -.15), y + .29 + (i >> 1) * .3, -4.15),
};
const rong = (g, x, y) => { const cha = new T.Matrix4().makeTranslation(x, y, -4.2).scale(new T.Vector3(1.28, 1.28, 1.1)).multiply(new T.Matrix4().makeTranslation(-x, -y, 4.2)), r = { them(geo, mau, X, Y, Z, o = {}) { g.them(geo, mau, X, Y, Z, { ...o, cha }); return r; } }; return r; };
function veKho(d) {
  for (const k of ['kho0', 'kho1', 'khoNhan']) if (A[k]) { goc.remove(A[k]); A[k].geometry.dispose(); }
  const lam = (khoa) => { const g = new Gom(); d.kho.forEach((m, i) => { const [x, y] = O_KHO[i], ve = VE_KHO[Object.keys(VE_KHO).find((k) => m.ten.startsWith(k))] || VE_KHO['Hạt'], n = m[khoa] <= 0 ? 0 : Math.max(1, Math.round(m[khoa] * 5)); for (let k = 0; k < n; k++) ve(rong(g, x, y), x, y, k); }); const l = g.ds.length ? g.luoi() : new T.Group(); if (!l.geometry) l.geometry = { dispose() {} }; goc.add(l); return l; };
  A.kho0 = lam('truoc'); A.kho1 = lam('sau');
  const dai = 3.3, t = tranh(1056, 1024, (g, w, h) => { g.font = `700 40px ${CHU}`; g.textAlign = 'center'; d.kho.forEach((m, i) => { const [x, y] = O_KHO[i], px = (x + 8.35) / dai * w; g.fillStyle = 'rgba(255,253,246,.95)'; const c = m.gon, W = g.measureText(c).width + 20; g.fillRect(px - W / 2, h - y / 3.2 * h + 1, W, 46); g.fillStyle = M.socola; g.fillText(c, px, h - y / 3.2 * h + 38); }); });
  A.khoNhan = new T.Mesh(new T.PlaneGeometry(dai, 3.2), new T.MeshBasicMaterial({ map: t, transparent: true })); A.khoNhan.position.set(-8.35 + dai / 2, 1.6, -3.85); goc.add(A.khoNhan);
}

// ------------------------------------------------------------ kịch bản
let D = null, BUOC = [], buoc = 0, t = 0, chay = false, saiDang = false;
const liet = (ds, n = 4) => ds.length > n ? ds.slice(0, n).join(', ') + ` và ${ds.length - n} thứ nữa` : ds.join(', ');
function soanNgay(d) {          // ca ngày: chỉ Thủ kho, chủ quán và Liên lạc làm. d.dung: kho = chờ phiếu, chot = giao sai chưa chốt, xong
  const x = [], cho21 = { vai: 'kho', dung: 1, ten: 'Chờ 21h', giay: 5, sang: 1, noi: 'Kho xong rồi', cau: 'Ca ngày xong, kho đã đúng số thật', phu: 'Đội ca đêm đang nghỉ. Tới 21h mới chốt số bán và soạn đơn mới.' };
  if (!d.don.length) return [{ ...cho21, noi: 'Nay không có hàng', cau: 'Hôm nay không có chuyến hàng nào' }];
  if (d.dung === 'kho') return [{ vai: 'kho', ten: 'Thủ kho', giay: 9, sang: 1, cho: 1, noi: 'Cho em xin phiếu giao', cau: `Hàng về rồi, Thủ kho chờ ${d.cho_phieu.length} phiếu giao`, phu: liet(d.cho_phieu) + '. Chụp phiếu gửi vào khung chat, em so với đơn rồi sửa kho.' }];
  x.push({ vai: 'kho', ten: 'Thủ kho', giay: 8.5, sang: 1, noi: d.lech.length ? `Lệch ${d.lech.length} món!` : 'Đủ hàng!', cau: d.lech.length ? `Thủ kho so phiếu với đơn: lệch ${d.lech.length} món` : 'Thủ kho so phiếu với đơn: đủ hết', phu: d.lech.length ? liet(d.lech, 3) + '. Kho ghi đúng số nhận thật.' : 'Đã cộng vào kho.' });
  if (d.dung === 'chot') { x.push({ vai: 'chu', ten: 'Chủ quán', giay: 9, sang: 1, cho: 1, chot: 1, noi: 'Chốt sao đây?', cau: `Chủ quán chốt phần giao sai của ${liet(d.chua_chot)}`, phu: 'Thiếu thì giao bù hoặc khỏi bù. Dư thì giữ hoặc trả lại.' }); return x; }
  if (d.da_chot.length) { const c = d.da_chot.map((m) => `${m.ten}${m.cach ? ': ' + m.cach.charAt(0).toLowerCase() + m.cach.slice(1) : ''}`).join('. ') + '.';
    x.push({ vai: 'chu', ten: 'Chủ quán', giay: 5.5, sang: 1, noi: 'Chốt vậy nha!', cau: 'Chủ quán chốt phần giao sai', phu: c }); x.push({ vai: 'lien', ten: 'Liên lạc', giay: 6.5, sang: 1, noi: 'Em báo rồi ạ', cau: `Liên lạc nhắn ${liet(d.da_chot.map((m) => m.ten))}`, phu: 'Một tin duy nhất: sai món nào, chốt ra sao.' }); }
  x.push(cho21); return x;
}
function soan(d) {          // d.dung = việc thật của tiệm đang dừng ở bước nào thì cảnh dừng đúng ở đó: mua | soat | chu | lien. Không có = đêm đã đi hết vòng
  if (d.ca === 'ngay') return soanNgay(d);
  const co = d.don.length > 0, x = [], het = (vai) => d.dung === vai;
  x.push({ vai: 'du_bao', ten: 'Dự báo', giay: 6, noi: `${d.du_bao} cái!`, cau: `Dự báo: mai bán khoảng ${d.du_bao} cái`, phu: 'Nhìn số bán mấy tuần qua, thứ trong tuần và ngày lễ để đoán.' });
  x.push({ vai: 'mua', ten: 'Mua hàng', giay: 6.5, noi: co ? `${d.don.length} món, ${d.tong}` : 'Kho còn đủ', cau: co ? `Mua hàng: soạn đơn ${d.don.length} món, ${d.tong}` : 'Mua hàng: kho còn đủ, tối nay không đặt', phu: co ? d.vi_du || liet(d.don.map((m) => `${m.ten} ${m.sl}`), 3) : 'Không mua khi chưa cần thì đỡ tồn, đỡ hư.' });
  if (het('mua')) return x;
  if (co) {
    if (het('soat')) { x.push({ vai: 'soat', ten: 'Kiểm soát', giay: 7, chan: 1, noi: 'Khoan duyệt!', cau: `Kiểm soát chặn ${d.bi_chan} món`, phu: 'Sửa đơn xong mới duyệt được. Chưa có tin nào gửi đi.' }); return x; }
    x.push({ vai: 'soat', ten: 'Kiểm soát', giay: 7, noi: d.luu_y.length ? `Lưu ý ${d.luu_y.length} món` : 'Đơn ổn!', cau: d.luu_y.length ? `Kiểm soát: cho qua, nhắc chủ quán ${d.luu_y.length} món` : 'Kiểm soát: soi đủ 4 luật, cho qua', phu: d.luu_y.length ? liet(d.luu_y) + ' cần xem kỹ.' : 'Số lượng, ngân sách tuần, hạn dùng và giá. Sai thì chặn lại.' });
    if (het('chu')) { x.push({ vai: 'chu', ten: 'Chủ quán', giay: 9, cho: 1, noi: 'Đơn đang chờ duyệt', cau: 'Tới lượt chủ quán: đơn đang chờ duyệt', phu: 'Chưa bấm Duyệt thì chưa có tin nào gửi cho nhà cung cấp.' }); return x; }
    x.push({ vai: 'chu', ten: 'Chủ quán', giay: 6, noi: 'Duyệt!', cau: 'Chủ quán bấm Duyệt', phu: 'Bước duy nhất cần người thật quyết. Chưa duyệt thì không đơn nào được gửi.' });
    x.push({ vai: 'lien', ten: 'Liên lạc', giay: 6.5, loi: d.chua_gui, noi: d.chua_gui ? 'Tin chưa đi được' : 'Gửi đơn rồi ạ', cau: d.chua_gui ? 'Liên lạc: có tin chưa tới nhà cung cấp' : `Liên lạc: nhắn ${d.ncc.length} nhà cung cấp`, phu: liet(d.ncc) + (het('lien') && !d.chua_gui ? `. Hàng giao sáng ${d.mai}.` : '') });
    if (het('lien')) return x;
    x.push({ vai: 'kho', ten: 'Thủ kho', giay: 8.5, sang: 1, noi: d.lech?.length ? `Lệch ${d.lech.length} món!` : `Đủ ${d.nhan} món`, cau: d.lech?.length ? `Thủ kho so hóa đơn với đơn: lệch ${d.lech.length} món` : `Sáng hôm sau, Thủ kho nhận ${d.nhan} món`, phu: d.lech?.length ? liet(d.lech, 3) + '.' : 'So hóa đơn với đơn, cộng kho. Kệ đầy vơi đúng theo tồn kho hôm đó.' });
  }
  x.push(d.ban_that ? { vai: 'kq', ten: 'Bán hàng', giay: 7, sang: 1, noi: d.thieu.length ? 'Hụt mất rồi' : 'Đủ hàng bán!', cau: `Bán thật ${d.ban_that} cái, ${d.thieu.length ? 'hụt ' + liet(d.thieu) : 'không hụt món nào'}`, phu: 'Số bán thật quay về cho Dự báo, tối nay lại một vòng mới.' }
    : { vai: 'kq', ten: 'Bán hàng', giay: 5, sang: 1, noi: 'Hôm nay nghỉ', cau: 'Hôm sau tiệm nghỉ, không bán', phu: 'Đội agent biết trước nên không đặt dư.' });
  return x;
}
const soanSai = (s) => [{ vai: 'mua', ten: 'Đơn sai', giay: 5.5, noi: s.noi, cau: `Thử nhét một đơn vô lý: ${s.mon}`, phu: 'Ví dụ để xem hàng rào có chặn không, không phải đơn thật của đêm này.', sai: 1 },
  { vai: 'soat', ten: 'Bị chặn', giay: 7, noi: 'Không được qua!', cau: 'Kiểm soát chặn lại, đơn không tới được bước Duyệt', phu: s.ly_do, sai: 2 }];

const P = (x, z) => new T.Vector3(x, 0, z);
function duongDi(diem) { const c = [0]; for (let i = 1; i < diem.length; i++) c.push(c[i - 1] + diem[i].distanceTo(diem[i - 1])); return (k) => { const s = kep(k) * c[c.length - 1]; let i = 1; while (i < c.length - 1 && c[i] < s) i++; const u = c[i] > c[i - 1] ? (s - c[i - 1]) / (c[i] - c[i - 1]) : 1; return { p: diem[i - 1].clone().lerp(diem[i], u), h: diem[i].clone().sub(diem[i - 1]), s }; }; }
const LOI = {          // đường đi giao việc: vòng qua bàn, không xuyên đồ đạc
  du_bao: [[-3.1, -3.85], [-1.72, -3.75], [-1.5, -2.2], [-.1, -2.05]], mua: [[.75, -3.85], [2.12, -3.75], [2.25, -2.1], [3.2, -1.9]], soat: [[3.75, -3.35], [3.75, -1.7], [4.5, -.15]],
  lien: [[-.9, .85], [.6, .8], [1.6, 2.5], [4.6, 2.8]], ra: [[-6.7, -2.75], [-7.6, -1], [-7.7, 2.6], [-9.1, 3.2]], ve: [[-9.1, 3.2], [-7.7, 2.6], [-7.6, -1], [-6.7, -3.0]], bao: [[-6.7, -2.75], [-5.2, -1.9], [-4.1, -1.95]],
};
const di = {}; for (const k in LOI) di[k] = duongDi(LOI[k].map(([x, z]) => P(x, z)));
function dat(n, x, z, huong, dt) { n.position.x = x; n.position.z = z; n.huong = huong; if (dt === 0) n.rotation.y = huong; else { let g = huong - n.rotation.y; g = Math.atan2(Math.sin(g), Math.cos(g)); n.rotation.y += g * Math.min(1, dt * 9); } }
function dangDi(n, s) { const a = Math.sin(s * 5.2); n.chan[0].rotation.x = a * .75; n.chan[1].rotation.x = -a * .75; n.tay[0].rotation.x = -a * .6; n.tay[1].rotation.x = a * .6; n.position.y = Math.abs(Math.cos(s * 5.2)) * .07; }
function theoDuong(n, ten, k, dt, nguoc = false) { const r = di[ten](nguoc ? 1 - k : k), h = nguoc ? r.h.clone().negate() : r.h; dat(n, r.p.x, r.p.z, Math.atan2(h.x, h.z), dt); if (k > 0 && k < 1) dangDi(n, r.s); }
const cam2 = (n, k = 1) => { n.tay[0].rotation.x = n.tay[1].rotation.x = -1.25 * k; };
const viec = (i) => BUOC.findIndex((b) => b.vai === i);

function dien(dt, dong, t) {          // đặt mọi thứ đúng chỗ cho (buoc, t)
  const b = BUOC[buoc], n = A.ng, v = b.vai, dm = saiDang ? -1 : buoc, sau = (x) => dm === viec(x) + 1 && viec(x) >= 0, nhip = dong, chan = saiDang || b.chan; if (b.cho && v === 'kho') t = Math.min(t, .385); if (b.dung) t = 1; const ngay = D.ca === 'ngay' && !saiDang;
  for (const k in NHA) { const m = n[k]; m.chan[0].rotation.x = m.chan[1].rotation.x = 0; m.tay[0].rotation.x = m.tay[1].rotation.x = 0; m.position.y = 0; m.than.rotation.x = 0; m.than.position.y = Math.sin(nhip * 2 + NHA[k][0]) * .012; dat(m, ...NHA[k], 0, dt); if (ngay && CA[k] === '🌙') { m.than.rotation.x = .2 + Math.sin(nhip * 1.1 + NHA[k][0]) * .03; } }
  A.phieu.visible = false; A.thung.visible = false; for (const e of A.thu) e.visible = false; for (const k of A.khach) k.visible = false;
  const co = D.don.length > 0, giu = (m, k = 1) => { cam2(m, k); A.phieu.visible = true; A.phieu.position.set(m.position.x + Math.sin(m.rotation.y) * .5, 1.12 + m.position.y, m.position.z + Math.cos(m.rotation.y) * .5); A.phieu.rotation.set(-.35, m.rotation.y, 0, 'YXZ'); };
  A.phieu.material.map = saiDang ? A.tepSai : (viec('chu') >= 0 && (buoc > viec('chu') || (v === 'chu' && t > .42 && !b.cho)) && !ngay) ? phieuDuyet : phieuTr; A.phieu.scale.setScalar(1);
  const sang = b.sang ? em(b.vai === 'kho' && !ngay ? doan(t, 0, .14) : 1) : 0; let gat = 0;

  if (v === 'du_bao') { const m = n.du_bao; if (t < .55) { m.tay[1].rotation.x = -2.5 + Math.sin(nhip * 6) * .12; m.tay[1].rotation.z = .3; dat(m, ...NHA.du_bao, -.35, dt); } else { m.tay[1].rotation.z = .16; theoDuong(m, 'du_bao', em(doan(t, .55, .92)), dt); if (t > .92) { dat(m, -.1, -2.05, 2.4, dt); m.tay[1].rotation.x = -1.4; } } }
  if (sau('du_bao')) theoDuong(n.du_bao, 'du_bao', em(doan(t, 0, .4)), dt, true);
  if (v === 'mua') { const m = n.mua; if (t < .5) { m.tay[0].rotation.x = -1.1 + Math.sin(nhip * 9) * .16; m.tay[1].rotation.x = -1.1 - Math.sin(nhip * 9) * .16; m.than.rotation.x = .1; if ((co || saiDang) && t > .2) { A.phieu.visible = true; A.phieu.position.set(.75, 1.1 + em(doan(t, .2, .4)) * .55, -2.75); A.phieu.rotation.set(-.35, 0, 0); } }
    else if (co || saiDang) { theoDuong(m, 'mua', em(doan(t, .5, .93)), dt); if (t > .93) dat(m, 3.2, -1.9, Math.PI * .8, dt); giu(m); if (saiDang) A.phieu.scale.setScalar(1.5); } else m.tay[1].rotation.x = -2.6 + Math.sin(nhip * 7) * .25; }
  if (sau('mua') && co) theoDuong(n.mua, 'mua', em(doan(t, .08, .5)), dt, true);
  if (v === 'soat' && !chan) { const m = n.soat; if (t < .5) { m.than.rotation.x = .12; m.tay[1].rotation.x = -1.5 + Math.sin(nhip * 4) * .12; A.phieu.visible = true; const k = em(doan(t, 0, .1)); A.phieu.position.set(3.55 + .2 * k, 1.45, -2.3 - .1 * k); A.phieu.rotation.set(-.2, 0, 0); } else { gat = em(doan(t, .48, .58)); theoDuong(m, 'soat', em(doan(t, .58, .93)), dt); giu(m); } }
  if (sau('soat')) { theoDuong(n.soat, 'soat', em(doan(t, .05, .42)), dt, true); gat = 1 - em(doan(t, .4, .5)); }
  if (v === 'soat' && chan) { const m = n.soat, u = n.mua; m.tay[0].rotation.x = m.tay[1].rotation.x = -1.5; m.tay[0].rotation.z = -.5; m.tay[1].rotation.z = .5; A.phieu.scale.setScalar(1.5); if (t < .55) { dat(u, 3.2, -1.9 + Math.max(0, Math.sin(t * 34)) * .16, Math.PI * .85, dt); giu(u); } else { theoDuong(u, 'mua', em(doan(t, .55, .95)), dt, true); giu(u); } } else { n.soat.tay[0].rotation.z = -.16; n.soat.tay[1].rotation.z = .16; }
  if (v === 'chu' && b.cho) { const m = n.chu; A.phieu.visible = true; A.phieu.position.set(4.95, 1.62 + Math.sin(nhip * 3) * .05, 1.5); A.phieu.rotation.set(-.35, Math.sin(nhip * 1.3) * .18, 0); A.phieu.scale.setScalar(1.35); m.tay[0].rotation.x = m.tay[1].rotation.x = -1; m.than.rotation.x = Math.sin(nhip * 1.6) * .04; }
  else if (v === 'chu') { const m = n.chu; A.phieu.visible = true; A.phieu.position.set(5.35, 1.3, 1.4); A.phieu.rotation.set(-1.35, 0, 0); A.phieu.scale.setScalar(1.15); if (t < .3) { m.than.rotation.x = .14; dat(m, ...NHA.chu, 0, dt); } else if (t < .55) { const k = doan(t, .3, .42); m.tay[1].rotation.x = k < .6 ? -2.4 * k / .6 : -2.4 + 1.5 * (k - .6) / .4; m.than.rotation.x = .12; } else m.tay[1].rotation.x = -2.7 + Math.sin(nhip * 8) * .25; theoDuong(n.lien, 'lien', em(doan(t, .5, .93)), dt); if (t > .93) dat(n.lien, 4.6, 2.8, 2.6, dt); }
  if (v === 'lien') { const m = n.lien; if (t < .4) { theoDuong(m, 'lien', em(doan(t, 0, .38)), dt, true); giu(m); } else { dat(m, ...NHA.lien, 0, dt); m.tay[0].rotation.x = -2.5; m.tay[0].rotation.z = -.35; m.than.rotation.x = .06; const s = D.ncc.length; for (let i = 0; i < Math.min(4, s); i++) { const k = doan(t, .45 + i * .09, .72 + i * .09), e = A.thu[i]; e.visible = k > 0 && k < 1; const q = em(k); e.position.set(-.6 - q * 11.5, 1.35 + Math.sin(q * Math.PI) * 2.1, 1.8 + q * 2.4); e.rotation.set(0, Math.sin(k * 9) * .4, .15); e.scale.setScalar(1.35); } } } else n.lien.tay[0].rotation.z = -.16;
  if (v === 'kho' && b.dung) n.kho.tay[1].rotation.x = -1.2 + Math.sin(nhip * 3) * .2; else if (v === 'kho') { const m = n.kho; if (t < .32) theoDuong(m, 'ra', em(doan(t, .08, .32)), dt); else if (t < .4) dat(m, -9.1, 3.2, -Math.PI / 2, dt); else { theoDuong(m, 've', em(doan(t, .4, .74)), dt); if (t > .74) dat(m, -6.7, -3.0, Math.PI, dt); } if (t > .34 && t < .86) { cam2(m); A.thung.visible = true; A.thung.position.set(m.position.x + Math.sin(m.rotation.y) * .55, 1.02 + m.position.y + em(doan(t, .75, .84)) * .7, m.position.z + Math.cos(m.rotation.y) * .55); A.thung.rotation.y = m.rotation.y; } tungGiay(0); if (t >= .86) { dat(m, ...NHA.kho, 0, dt); m.tay[0].rotation.x = m.tay[1].rotation.x = -2.6; } }
  if (v === 'kq') { if (D.ban_that) { A.khach.forEach((k, i) => { k.visible = true; const c = P(4.5 + i * 1.4, 3.15 + (i % 2) * .25), u = duongDi([P(-7.9, 3.7), P(-3, 3.9 - i * .1), P(1.2 + i, 3.7), c])(em(doan(t, i * .06, .45 + i * .06))); k.chan[0].rotation.x = k.chan[1].rotation.x = k.tay[0].rotation.x = k.tay[1].rotation.x = 0; k.position.y = 0; const xong = t > .45 + i * .06; dat(k, u.p.x, u.p.z, xong ? Math.PI : Math.atan2(u.h.x, u.h.z), dt); if (!xong) dangDi(k, u.s); else { k.tay[1].rotation.x = -1.3; k.position.y = Math.max(0, Math.sin(nhip * 6 + i * 2)) * .06; } }); if (t > .45) { n.chu.tay[0].rotation.x = -1.2; n.chu.tay[1].rotation.x = -1.2 + Math.sin(nhip * 7) * .3; } } theoDuong(n.kho, 'bao', em(doan(t, .35, .62)), dt); if (t > .62) { dat(n.kho, -4.1, -1.95, 2.3, dt); n.kho.tay[1].rotation.x = -1.4; } }
  // cổng, kệ, xe, ánh sáng
  A.chan.rotation.z = gat * 1.35; const xep = viec('kho') >= 0 && buoc > viec('kho') || v === 'kho' && t > .84; A.kho0.visible = !xep; A.kho1.visible = xep;
  const xe = v === 'kho' && !b.dung ? em(doan(t, .02, .26)) : sau('kho') ? 1 - em(doan(t, 0, .22)) : 0; A.xe.visible = xe > 0; A.xe.position.set(-11.75 - (1 - xe) * 9, -.19 + (xe < 1 ? Math.sin(nhip * 22) * .02 : 0), 3.25); if (xe < .35) A.xe.scale.setScalar(Math.max(.001, xe / .35)); else A.xe.scale.setScalar(1);
  if (A.bangSau !== (v === 'kq' && t > .5)) { A.bangSau = v === 'kq' && t > .5; veBang(D, A.bangSau); }
  A.troiS.material.opacity = sang; A.sun.intensity = 1.5 + sang * .85; A.sun.color.setRGB(1, .87 + sang * .08, .7 + sang * .2); A.vom.intensity = 1.5 + sang * .3; A.vom.color.setRGB(1, .92 + sang * .06, .82 + sang * .13); for (const p of A.den) p.intensity = 8 * (1 - sang * .8); A.bong.material.color.setScalar(1 - sang * .12);
  const kq4 = saiDang ? ['do', 'do', 'on', 'on'] : D.luat, qua = viec('soat') >= 0 && buoc > viec('soat'), lt = LUAT.map((_, i) => v === 'soat' && !(t > .06 + i * .1) || v !== 'soat' && !qua ? 'cho' : kq4[i]), khoaL = lt.join(); if (A.luatCu !== khoaL) { A.luatCu = khoaL; veLuat(lt); }
  tungGiay(v === 'chu' && !b.cho ? doan(t, .4, .85) : v === 'kq' && D.ban_that && !D.thieu.length ? doan(t, .5, .95) : 0, v === 'chu' ? 5.35 : 5.9, 1.5, 1.9); sangDuong(t);
  A.duoi.rotation.y = Math.sin(nhip * 1.7) * .35; A.meo.scale.y = 1 + Math.sin(nhip * 1.4) * .025;
  // bóng thoại
  const ai = v === 'kq' ? (D.ban_that ? n.chu : n.du_bao) : n[v]; A.noiAi = ai; A.noiHien = v === 'du_bao' ? false : v === 'kho' ? t > (b.cho ? .33 : .84) : v === 'chu' ? t > (b.cho ? .05 : .4) : v === 'soat' && !chan ? t > .46 : v === 'lien' ? t > .42 : v === 'kq' ? t > .5 : t > .1; A.tam = ai; A.vong.position.set(ai.position.x, .05, ai.position.z); A.vong.scale.setScalar(1 + Math.sin(nhip * 3.4) * .05);
  A.vong2.visible = !!nham && !!n[nham]; if (A.vong2.visible) A.vong2.position.set(n[nham].position.x, .055, n[nham].position.z);
}

// ------------------------------------------------------------ máy ảnh, khung chữ
let ve, may, W = 0, H = 0, xoay = 0, xoayDich = 0, nhinX = 0, nhinZ = 0, thap = false, rongNay = 30, nham = '';
function datMay(dt) {
  const ty = W / H, gan = ty < 1.25, k = dt === 0 ? 1 : Math.min(1, dt * 2.4), a = A.tam ? A.tam.position : P(0, 0);
  const sat = !gan && chay && !(buoc === 0 && t < .12) && !(buoc === BUOC.length - 1 && t > .8);          // đang diễn thì lại gần người đang làm, dừng thì lùi ra thấy cả tiệm
  const dx = gan ? kep(a.x + 0, -7.2, 6.2) : sat ? kep(a.x * .72, -5.6, 3.6) : -1.55 + a.x * .06, dz = gan ? a.z * .55 : sat ? a.z * .25 : -.6; nhinX += (dx - nhinX) * k; nhinZ += (dz - nhinZ) * k; xoay += (xoayDich - xoay) * Math.min(1, (dt || 1) * 8);
  rongNay += ((gan ? 8.6 : sat ? 15.6 : 23.4) - rongNay) * (dt === 0 ? 1 : Math.min(1, dt * 1.5)); const rong = rongNay, xa = Math.max(rong / ty, gan ? 9 : sat ? rong * .62 : rong * .453) / (2 * Math.tan(may.fov * Math.PI / 360)), g = .52, y = gan ? 1.05 : sat ? 1.2 : 1.0;
  may.position.set(nhinX + Math.sin(xoay) * xa * Math.cos(g), y + xa * Math.sin(g), nhinZ + Math.cos(xoay) * xa * Math.cos(g)); may.lookAt(nhinX, y, nhinZ);
}
const v3 = new T.Vector3(); const chieu = (n, them = .12) => { v3.set(n.position.x, n.position.y + n.cao + them, n.position.z).project(may); return [(v3.x * .5 + .5) * W, (-v3.y * .5 + .5) * H]; };
const TEN = { du_bao: 'Dự báo', mua: 'Mua hàng', soat: 'Kiểm soát', chu: 'Chủ quán (người thật)', lien: 'Liên lạc', kho: 'Thủ kho' };
const CA = { du_bao: '🌙', mua: '🌙', soat: '🌙', chu: '', lien: '🌙☀️', kho: '☀️' }, CHU_CA = { '🌙': 'ca đêm', '☀️': 'ca ngày', '🌙☀️': 'cả hai ca' };          // ai làm ca nào
const tenThe = (k) => { const nghi = D && !saiDang && (D.ca === 'ngay' ? CA[k] === '🌙' : D.dung && CA[k] === '☀️'); return `${TEN[k]}${CA[k] ? `<i>${CA[k]} ${CHU_CA[CA[k]]}${nghi ? ', đang nghỉ' : ''}</i>` : ''}`; };
const TOI = { du_bao: ['ngay-mai', 'Ngày mai làm bánh gì'], mua: ['don', 'Xem đơn đặt hàng'], soat: ['toi-nay', 'Quyết định tối nay'], chu: ['toi-nay', 'Quyết định tối nay'], lien: ['don', 'Đơn đang tới đâu'], kho: ['kho', 'Xem kho'], kq: ['toi-nay', 'Vào trang Chủ quán'], '': ['toi-nay', 'Vào trang Chủ quán'] };
const chuToi = (k) => D && D.ca === 'ngay' ? { du_bao: 'Hôm nay làm bánh gì', soat: 'Việc ban ngày', chu: 'Việc ban ngày' }[k] || TOI[k][1] : TOI[k][1];
const di3 = (k) => { chay = false; if (document.fullscreenElement) document.exitFullscreen(); gui('streamlit:setComponentValue', { value: { toi: TOI[k][0], lan: Date.now() }, dataType: 'json' }); };
function datChu() {
  const b = BUOC[buoc], cho = {}; for (const k of ['lien', ...Object.keys(TEN).filter((v) => v !== 'lien')]) { const e = A.the[k], m = A.ng[k], noi = A.noiHien && A.noiAi === m, co = (k === 'du_bao' || k === 'soat') && Math.hypot(m.position.x - NHA[k][0], m.position.z - NHA[k][1]) < .8, [x0, y] = chieu(m, co ? -m.cao * .95 : .12); let x = x0; const an = noi;
    cho[k] = [x, y]; if (k === 'du_bao' && Math.abs(y - cho.lien[1]) < e.offsetHeight) x = Math.min(x, cho.lien[0] - (e.offsetWidth + A.the.lien.offsetWidth) / 2 - 4);          // hai thẻ tên không đè nhau
    e.style.opacity = an ? 0 : 1; e.style.pointerEvents = an ? 'none' : 'auto'; e.style.transform = `translate(${x}px,${y}px) translate(-50%,-100%)`; }
  const o = $('noi'); o.style.opacity = A.noiHien ? 1 : 0; const [x, y] = chieu(A.noiAi, .2), r = o.offsetWidth / 2 + 8, ben = BUOC[buoc].vai === 'soat'; o.classList.toggle('ben', ben);          // Kiểm soát nói sang bên phải để không che bảng 4 luật
  if (ben) { const [cx] = chieu(A.noiAi); o.style.transform = `translate(${kep(cx + H * .075, 0, W - 2 * r)}px,${y + H * .11}px) translate(0,-50%)`; } else o.style.transform = `translate(${kep(x, r, W - r)}px,${Math.max(y, o.offsetHeight + 14)}px) translate(-50%,-100%)`;
}
function datBuoc(i, tt = 0) {
  buoc = i; t = tt; const b = BUOC[i]; $('cau').textContent = b.cau; $('phu').textContent = b.phu; $('noi').textContent = b.noi; $('noi').className = b.sai ? 'do' : ''; $('vao').textContent = (b.chot ? 'Vào chốt với nhà cung cấp' : b.cho && b.vai === 'chu' ? 'Vào duyệt đơn' : chuToi(b.vai)) + ' ›'; $('vao').className = b.cho || b.chan ? 'goi' : ''; $('gio').textContent = b.sang ? `☀️ Ca ngày · ${D.mai}` : `🌙 Ca đêm · 21h${innerWidth < 640 ? '' : ` ${D.ngay}`}`; $('gio').className = b.sang ? 'ngay' : '';
  for (const k in TEN) A.the[k].classList.toggle('dang', k === b.vai); [...$('cham').children].forEach((e, k) => { e.className = (k === i ? 'dang' : k < i ? 'qua' : '') + (BUOC[k].sang ? ' ngay' : ''); e.setAttribute('aria-current', k === i ? 'step' : 'false'); });
}
function datChay(c) { chay = c; $('choi').textContent = c ? (innerWidth < 640 ? 'Dừng' : 'Tạm dừng') : buoc === BUOC.length - 1 && t >= 1 ? 'Xem lại' : 'Chạy'; if (c) khoiDong(); else capNhat(); }
function kichBan(sai) {
  saiDang = sai; BUOC = sai ? soanSai(D.don_sai) : soan(D); const c = $('cham'); c.innerHTML = ''; BUOC.forEach((b, i) => { const e = document.createElement('button'); e.textContent = i + 1; e.title = b.ten; e.setAttribute('aria-label', `Bước ${i + 1}: ${b.ten}`); e.onclick = () => { datBuoc(i); datChay(true); }; c.append(e); });
  for (const k in TEN) A.the[k].innerHTML = tenThe(k); $('sai').hidden = D.ca === 'ngay'; $('sai').textContent = sai ? 'Về đêm thật' : innerWidth < 640 ? 'Đơn sai' : 'Thử đơn sai 900 kg'; datBuoc(0);
}

// ------------------------------------------------------------ bấm vào tiệm: người trước, rồi tới bàn, kệ, quầy; bấm chỗ khác thì vào đầu trang Chủ quán
const HOP = [['kho', -8.7, 0, -5, -4.7, 4, -3.7], ['kho', -14, 0, 2, -9.8, 2.4, 4.6], ['du_bao', -4.5, 0, -5, -1.8, 4.6, -2.4], ['mua', -.5, 0, -3.5, 2, 1.7, -2.4], ['soat', 2.5, 0, -3.4, 5, 4.4, -2.4], ['chu', 3.5, 0, .9, 8.8, 2.8, 2.3], ['lien', -2, 0, 1.2, .2, 1.6, 2.3]];
const huong = new T.Vector3();
function cat(h) {          // tia từ mắt máy ảnh cắt cái hộp [x0,y0,z0,x1,y1,z1] ở xa bao nhiêu, không cắt thì vô cực
  const g = may.position.toArray(), d = huong.toArray(); let vao = 0, ra = 1e9; for (let i = 0; i < 3; i++) { const a = (h[i] - g[i]) / d[i], b = (h[i + 3] - g[i]) / d[i]; vao = Math.max(vao, Math.min(a, b)); ra = Math.min(ra, Math.max(a, b)); } return vao <= ra ? vao : 1e9;
}
function trung(e) {
  const o = $('khung').getBoundingClientRect(); huong.set((e.clientX - o.left) / W * 2 - 1, 1 - (e.clientY - o.top) / H * 2, .5).unproject(may).sub(may.position).normalize(); let gan = 1e9, ai = '';
  const thu = (k, h) => { const x = cat(h); if (x < gan) { gan = x; ai = k; } };
  for (const k in TEN) { const p = A.ng[k].position; thu(k, [p.x - .5, 0, p.z - .5, p.x + .5, A.ng[k].cao, p.z + .5]); } if (ai) return ai; for (const [k, ...h] of HOP) thu(k, h); return ai;
}
function ngam(k) { if (k === nham) return; nham = k; for (const x in TEN) { A.the[x].classList.toggle('nham', x === k); if (x === k) A.the[x].textContent = chuToi(x) + ' ›'; else A.the[x].innerHTML = tenThe(x); } if (!chay) capNhat(); }

// ------------------------------------------------------------ vòng vẽ: chỉ chạy khi đang diễn và khung hình đang ở trên màn hình
let truoc = 0, dong = 0, hen = 0, thay = true, dem = 0, tongMs = 0, keo = null;
function mot(dt) { dong += dt; dien(dt, dong, t); datMay(dt); ve.render(canh, may); datChu(); }
const capNhat = () => { if (!hen && D) mot(0); };
function khoiDong() { if (!hen && thay && D) { truoc = performance.now(); hen = requestAnimationFrame(vong); } }
function vong(luc) {
  hen = 0; const that = (luc - truoc) / 1000, dt = kep(that, .001, .2); truoc = luc;
  if (chay) { t += dt / BUOC[buoc].giay; if (t >= 1) { if (buoc < BUOC.length - 1) datBuoc(buoc + 1); else { t = 1; datChay(false); } } }
  mot(dt); doMuot(that); if ((chay || keo || Math.abs(xoay - xoayDich) > .002) && thay) hen = requestAnimationFrame(vong);
}
function doMuot(s) {          // máy yếu: hạ hình trước, vẫn chậm quá thì nhường cho năm thẻ chữ
  if (s > 1 || document.hidden || window.THU_NGHIEM) return; dem++; if (dem > 8) tongMs += s * 1000; if (dem < 48) return; const tb = tongMs / 40; dem = 0; tongMs = 0;
  if (tb > 38 && !thap) { thap = true; ve.setPixelRatio(1); ve.shadowMap.enabled = false; A.sun.castShadow = false; canh.traverse((m) => { if (m.material) m.material.needsUpdate = true; }); } else if (tb > 160 && thap) { chay = false; thay = false; baoHong('cham'); }
}
const caoKhung = () => { let h = 800; try { h = window.parent.innerHeight; } catch { /* trang nhúng ở nơi khác */ } return innerWidth < 640 ? kep(h - 270, 440, 540) : kep(h - 222, 400, 700); };          // vừa một màn hình, không phải cuộn mới thấy hết tiệm
function kichThuoc() { const k = $('khung').getBoundingClientRect(); if (!k.width) return; W = k.width; H = k.height; ve.setSize(W, H, false); may.aspect = W / H; may.updateProjectionMatrix(); capNhat(); }

// ------------------------------------------------------------ nối với Streamlit
const gui = (loai, them) => window.parent.postMessage({ isStreamlitMessage: true, type: loai, ...them }, '*');
const baoHong = (ly_do) => gui('streamlit:setComponentValue', { value: { hong: ly_do }, dataType: 'json' });
function nhanDuLieu(d) {
  const moi = JSON.stringify(d); if (moi === A.cu) return; A.cu = moi; D = d; const dong2 = d.don.map((m) => `${m.ten} ${m.sl}`); vePhieu(phieuTr, dong2, d.ca === 'ngay' ? 'PHIẾU' : 'ĐƠN', false); vePhieu(phieuDuyet, dong2, 'ĐƠN', true); vePhieu(A.tepSai, [d.don_sai.mon], 'ĐƠN', false, true); A.bangSau = A.luatCu = null; A.chamCu = []; veKho(d);
  $('tai').hidden = true; $('tai').style.display = 'none'; for (const k of ['gio', 'phai', 'duoi']) $(k).hidden = false; kichBan(false); kichThuoc(); mot(0); datChay(!matchMedia('(prefers-reduced-motion: reduce)').matches);
}
// mượn đúng font mà trang chính đã nạp cho khớp chữ. Không có, mất mạng hoặc quá 1,5 giây thì vẽ luôn bằng Segoe UI
await Promise.race([new Promise((xong) => setTimeout(xong, 1500)), new Promise((xong) => {
  try {
    const nap = [...window.parent.document.styleSheets].flatMap((b) => { try { return [...b.cssRules]; } catch { return []; } }).find((r) => r.type === CSSRule.IMPORT_RULE && r.href.includes('Playfair')); if (!nap) return xong();
    const l = document.createElement('link'); l.rel = 'stylesheet'; l.href = nap.href; l.onerror = xong; document.head.append(l);
    l.onload = () => Promise.all(["400 20px 'Be Vietnam Pro'", "600 20px 'Be Vietnam Pro'", "700 20px 'Playfair Display'"].map((f) => document.fonts.load(f, 'Kiểm soát ượẵ'))).then(xong, xong);
  } catch { xong(); }
})]);
try {
  const cv = document.createElement('canvas'); ve = new T.WebGLRenderer({ canvas: cv, antialias: true, alpha: true, powerPreference: 'high-performance', preserveDrawingBuffer: !!window.THU_NGHIEM }); $('khung').prepend(cv);
  ve.setPixelRatio(Math.min(devicePixelRatio, 1.5)); ve.shadowMap.enabled = true; ve.shadowMap.type = T.PCFSoftShadowMap; may = new T.PerspectiveCamera(27, 2, 1, 90); A.tepSai = tranh(180, 240, () => {});
  A.vom = new T.HemisphereLight('#FFFFFF', '#E0B184', 1.6); canh.add(A.vom); A.sun = new T.DirectionalLight('#FFFFFF', 2); A.sun.position.set(-7, 14, 11); A.sun.target.position.set(-1, 0, 0); A.sun.castShadow = true; A.sun.shadow.mapSize.set(2048, 2048); A.sun.shadow.radius = 5; A.sun.shadow.bias = -.0006; A.sun.shadow.normalBias = .03; Object.assign(A.sun.shadow.camera, { left: -17, right: 13, top: 11, bottom: -11, near: 1, far: 40 }); canh.add(A.sun, A.sun.target);
  A.den = [[6.2, 3.0, 2.4], [-1.2, 3.4, -1.9]].map(([x, y, z]) => { const p = new T.PointLight('#FFC477', 15, 9, 1.7); p.position.set(x, y, z); canh.add(p); return p; });
  dungTiem(); dungNguoi(); dungDuong(); A.the = {}; for (const k in TEN) { const e = document.createElement('button'); e.className = 'the-ten'; e.innerHTML = tenThe(k); e.onclick = () => di3(k); e.onpointerenter = () => ngam(k); e.onpointerleave = () => ngam(''); $('ten').append(e); A.the[k] = e; }
  $('choi').onclick = () => { if (!chay && buoc === BUOC.length - 1 && t >= 1) datBuoc(0); datChay(!chay); }; $('vao').onclick = () => di3(BUOC[buoc].vai); $('sai').onclick = () => { kichBan(!saiDang); datChay(true); };
  $('to').onclick = () => { if (document.fullscreenElement) document.exitFullscreen(); else if ($('khung').requestFullscreen) $('khung').requestFullscreen().catch(() => { $('to').hidden = true; }); }; if (!document.fullscreenEnabled) $('to').hidden = true; document.addEventListener('fullscreenchange', () => { $('to').title = document.fullscreenElement ? 'Thu nhỏ' : 'Phóng to toàn màn hình'; $('to').setAttribute('aria-label', $('to').title); });
  cv.addEventListener('pointerdown', (e) => { keo = { x: e.clientX, y: e.clientY, g: xoayDich, xa: 0 }; cv.setPointerCapture(e.pointerId); khoiDong(); }); cv.addEventListener('pointermove', (e) => { if (!D) return; if (keo) { keo.xa = Math.max(keo.xa, Math.hypot(e.clientX - keo.x, e.clientY - keo.y)); if (keo.xa > 6) xoayDich = kep(keo.g - (e.clientX - keo.x) * .004, -.62, .62); } else if (e.pointerType === 'mouse') ngam(trung(e)); }); cv.addEventListener('pointerleave', () => ngam('')); cv.addEventListener('pointerup', (e) => { if (D && keo && keo.xa <= 6) di3(trung(e)); }); for (const s of ['pointerup', 'pointercancel']) cv.addEventListener(s, () => { keo = null; });
  cv.addEventListener('webglcontextlost', () => { chay = false; thay = false; baoHong('mat_hinh'); }); new ResizeObserver(kichThuoc).observe($('khung')); new IntersectionObserver((e) => { thay = e[0].isIntersecting; if (thay && chay) khoiDong(); }).observe($('khung')); document.addEventListener('visibilitychange', () => { if (!document.hidden && chay) khoiDong(); });
  window.addEventListener('message', (e) => { if (e.data && e.data.type === 'streamlit:render') { document.documentElement.style.height = document.body.style.height = '100%'; gui('streamlit:setFrameHeight', { height: caoKhung() }); nhanDuLieu(e.data.args.du_lieu); } });
  window.tiem = { toi(i, tt, sai, gan) { if (!!sai !== saiDang) kichBan(!!sai); chay = !!gan; datBuoc(i, tt); dong = 3; mot(0); chay = false; }, so: () => BUOC.length, ve, nap: nhanDuLieu };
  gui('streamlit:componentReady', { apiVersion: 1 });
} catch (loi) { console.error(loi); gui('streamlit:componentReady', { apiVersion: 1 }); gui('streamlit:setFrameHeight', { height: 0 }); baoHong('khong_co_webgl'); }

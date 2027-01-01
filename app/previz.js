/* 灰模：照真實尺寸、身高、焦段算出構圖。不是 AI 生成，也不是 Blender 成品，只用來看位置和比例。
   自己做的小型繪圖器（三角形＋深度），瀏覽器和 Node 都能跑，所以示範影片也用它算。 */
(() => {
  const SD = (window.SD = window.SD || {});
  const PV = (SD.PV = {});
  const D = Math.PI / 180;
  const add = (a, b, k = 1) => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k];
  const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const len = (a) => Math.hypot(a[0], a[1], a[2]);
  const unit = (a) => { const l = len(a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
  const mix = (a, b, t) => a + (b - a) * t;
  const mix3 = (a, b, t) => [mix(a[0], b[0], t), mix(a[1], b[1], t), mix(a[2], b[2], t)];

  /* 兩圈之間的一圈。v 是離胸口多高（身高的幾倍），有的圈才有 */
  const between = (a, b, t) => ({ c: mix3(a.c, b.c, t), x: mix3(a.x, b.x, t), y: mix3(a.y, b.y, t), v: mix(a.v || 0, b.v || 0, t) });

  /* ---------- 形狀：每個頂點 [x,y,z,nx,ny,nz]，三個一組，附一個深淺 ---------- */
  class Mesh {
    constructor() { this.v = []; this.tone = []; this.flat = []; this.zone = []; this.own = []; this.things = []; this.z = 0; this.o = 0; }   // z：現在畫的東西在哪一間，0 是棚，1 是更衣室，打的燈不一樣。o：0 是棚本來就有的，1、2、3 是第幾個人，255 是人帶來的椅子
    tri(a, b, c, tone, flat = 0) { this.v.push(a, b, c); this.tone.push(tone); this.flat.push(flat); this.zone.push(this.z); this.own.push(this.o); }
    quad(a, b, c, d, tone, flat) { this.tri(a, b, c, tone, flat); this.tri(a, c, d, tone, flat); }
    /* 一圈一圈接起來的管子；rings: [{c 中心, x 橫向量, y 縱向量}]，向量長度就是半徑。
       push(圈, 橫的位置 -1 到 1)：正面這一點再往前推多少公尺 */
    loft(rings, tone, n = 14, sq = 2, cap = true, push = null) {
      const pts = rings.map((r) => {
        const out = [];
        for (let i = 0; i < n; i++) {
          const a = (i / n) * Math.PI * 2, c = Math.cos(a), s = Math.sin(a);
          const px = Math.sign(c) * Math.pow(Math.abs(c), 2 / sq), py = Math.sign(s) * Math.pow(Math.abs(s), 2 / sq);
          const lx = len(r.x) || 1e-6, ly = len(r.y) || 1e-6;
          const nn = unit(add(add([0, 0, 0], r.x, c / (lx * lx) * lx), r.y, s / (ly * ly) * ly));
          out.push([...add(add(add(r.c, r.x, px), r.y, py), r.y, push && s > 0 ? push(r, px) / ly : 0), ...nn]);
        }
        return out;
      });
      if (push) for (let k = 1; k + 1 < pts.length; k++) {        // 推過的面，光影要照新的形狀重算
        const at = (q, i) => pts[q][(i + n) % n].slice(0, 3), now = pts[k].map((p, i) => { const u = unit(cross(sub(at(k, i + 1), at(k, i - 1)), sub(at(k + 1, i), at(k - 1, i)))), old = p.slice(3); return dot(u, old) < 0 ? u.map((v) => -v) : u; });
        pts[k].forEach((p, i) => { if (push(rings[k], 0.45) > 1e-4) p.splice(3, 3, ...now[i]); });
      }
      for (let k = 0; k + 1 < pts.length; k++)
        for (let i = 0; i < n; i++) { const j = (i + 1) % n; this.quad(pts[k][i], pts[k][j], pts[k + 1][j], pts[k + 1][i], tone); }
      if (cap) for (const [k, sgn] of [[0, -1], [pts.length - 1, 1]]) {
        const o = pts[Math.min(pts.length - 1, Math.max(0, k + (k ? -1 : 1)))], r = rings[k];
        const dir = unit(sub(r.c, rings[k + (k ? -1 : 1)].c));
        const m = [...r.c, ...dir];
        void o; void sgn;
        for (let i = 0; i < n; i++) this.tri(m, pts[k][i], pts[k][(i + 1) % n], tone);
      }
    }
    /* 貼在管子表面的一片（外套領口露出來的襯衫）。from/to 是第幾圈，wide(t) 是左右各開幾度 */
    decal(rings, from, to, wide, tone, sq = 2, out = 0.004, push = null) {
      const rows = push ? 18 : 7, cols = push ? 10 : 6, at = (L) => { const k = Math.min(rings.length - 2, Math.floor(L)); return between(rings[k], rings[k + 1], L - k); };
      const P = [];
      for (let i = 0; i <= rows; i++) {
        const r = at(mix(from, to, i / rows)), w = wide(i / rows) * D, row = [];
        for (let j = 0; j <= cols; j++) {
          const a = Math.PI / 2 + mix(-w, w, j / cols), c = Math.cos(a), q = Math.sin(a), px = Math.sign(c) * Math.pow(Math.abs(c), 2 / sq), py = Math.pow(Math.abs(q), 2 / sq);
          const nn = unit(add(add([0, 0, 0], unit(r.x), c), unit(r.y), q));
          row.push([...add(add(add(add(r.c, r.x, px), r.y, py), r.y, push ? push(r, px) / (len(r.y) || 1e-6) : 0), nn, out), ...nn]);
        }
        P.push(row);
      }
      for (let i = 0; i < rows; i++) for (let j = 0; j < cols; j++) this.quad(P[i][j], P[i][j + 1], P[i + 1][j + 1], P[i + 1][j], tone);
    }
    /* 兩端圓頭、可以一粗一細的管子：手臂、腿、脖子 */
    limb(a, ra, b, rb, tone, n = 10) {
      const d = unit(sub(b, a)), t = Math.abs(d[2]) < 0.9 ? [0, 0, 1] : [1, 0, 0];
      const x = unit(cross(d, t)), y = cross(d, x);
      const ring = (c, r) => ({ c, x: [x[0] * r, x[1] * r, x[2] * r], y: [y[0] * r, y[1] * r, y[2] * r] });
      const R = [];
      for (const k of [-1, -0.8, -0.4, 0]) R.push(ring(add(a, d, ra * k), Math.max(1e-4, ra * Math.sqrt(1 - k * k))));
      for (const k of [0, 0.4, 0.8, 1]) R.push(ring(add(b, d, rb * k), Math.max(1e-4, rb * Math.sqrt(1 - k * k))));
      this.loft(R, tone, n, 2, false);
    }
    ball(c, x, y, z, tone, n = 14, keep = null) {
      const rows = 9, P = [];
      for (let i = 0; i <= rows; i++) {
        const p = -Math.PI / 2 + (i / rows) * Math.PI, row = [];
        for (let j = 0; j < n; j++) {
          const q = (j / n) * Math.PI * 2, u = [Math.cos(p) * Math.cos(q), Math.cos(p) * Math.sin(q), Math.sin(p)];
          const o = add(add(add([0, 0, 0], x, u[0]), y, u[1]), z, u[2]);
          const nn = unit(add(add(add([0, 0, 0], x, u[0] / dot(x, x)), y, u[1] / dot(y, y)), z, u[2] / dot(z, z)));
          row.push([...add(c, o), ...nn, u]);
        }
        P.push(row);
      }
      for (let i = 0; i < rows; i++) for (let j = 0; j < n; j++) {
        const k = (j + 1) % n, a = P[i][j], b = P[i][k], e = P[i + 1][k], f = P[i + 1][j];
        if (keep && !(keep(a[6]) && keep(b[6]) && keep(e[6]) && keep(f[6]))) continue;
        this.quad(a, b, e, f, tone);
      }
    }
    box(at, size, tone, turn = 0, flat = 0) {
      if (!this.o) this.things.push({ at, size, tall: size[2], turn });
      const c = Math.cos(turn * D), s = Math.sin(turn * D), [w, d, h] = size.map((n) => n / 2);
      const p = (x, y, z) => [at[0] + x * c - y * s, at[1] + x * s + y * c, at[2] + z];
      const F = [[[-w, -d, -h], [w, -d, -h], [w, -d, h], [-w, -d, h], [0, -1, 0]], [[w, d, -h], [-w, d, -h], [-w, d, h], [w, d, h], [0, 1, 0]],
        [[-w, d, -h], [-w, -d, -h], [-w, -d, h], [-w, d, h], [-1, 0, 0]], [[w, -d, -h], [w, d, -h], [w, d, h], [w, -d, h], [1, 0, 0]],
        [[-w, -d, h], [w, -d, h], [w, d, h], [-w, d, h], [0, 0, 1]], [[-w, d, -h], [w, d, -h], [w, -d, -h], [-w, -d, -h], [0, 0, -1]]];
      for (const [a, b, e, f, n] of F) {
        const nn = [n[0] * c - n[1] * s, n[0] * s + n[1] * c, n[2]];
        const q = [a, b, e, f].map((v) => [...p(...v), ...nn]);
        this.quad(q[0], q[1], q[2], q[3], tone, flat);
      }
    }
    /* neck：瓶子才有，[從多高開始收, 收到剩幾成寬]。不收的話，人站在瓶子後面會多一塊方方的缺口 */
    can(at, size, tone, neck) {
      if (!this.o) for (const [lo, hi, k] of neck ? [[0, mix(neck[0], 1, 0.35), 1], [mix(neck[0], 1, 0.35), 1, mix(neck[1], 1, 0.25)]] : [[0, 1, 1]]) this.things.push({ at: [at[0], at[1], at[2] + size[2] * ((lo + hi) / 2 - 0.5)], size: [size[0] * k, size[1] * k, size[2] * (hi - lo)], tall: size[2], turn: 0, round: true });
      const [w, , h] = size, up = (t, k = 1) => ({ c: [at[0], at[1], at[2] + h * (t - 0.5)], x: [(w / 2) * k, 0, 0], y: [0, (w / 2) * k, 0] });
      this.loft(neck ? [up(0), up(neck[0]), up(mix(neck[0], 1, 0.6), neck[1]), up(1, neck[1])] : [up(0), up(1)], tone, 14);
    }
  }

  /* ---------- 姿勢：全部是數字，兩個姿勢之間可以平滑過去。左右一律是「主鏡頭看過去的畫面左右」 ---------- */
  /* 手的位置：[離身體中線多遠, 往前多遠, 高度]。高度 <1 是身高的比例；桌上的用 desk 標記 */
  const P0 = { sit: 0, lean: 2, side: 0, twist: 0, hy: 0, hp: 0, lh: [0.118, 0.04, 0.47], rh: [0.118, 0.04, 0.47], step: 0, lift: 0, desk: 0, top: 1, mouth: 0 };
  const POSE = (PV.POSE = {
    sit_read: { label: "坐著播報", at: ["seat", "seat2", "vanity"], sit: 1, lean: 6, lh: [0.13, 0.36, 0], rh: [0.11, 0.37, 0], desk: 1 },
    sit_down: { label: "低頭看稿", at: ["seat", "seat2", "vanity"], sit: 1, lean: 14, hp: 32, lh: [0.12, 0.35, 0], rh: [0.07, 0.4, 0], desk: 1 },
    sit_left: { label: "轉向畫面左邊", at: ["seat", "seat2"], sit: 1, lean: 6, hy: -42, twist: -8, lh: [0.13, 0.36, 0], rh: [0.11, 0.37, 0], desk: 1 },
    sit_right: { label: "轉向畫面右邊", at: ["seat", "seat2"], sit: 1, lean: 6, hy: 42, twist: 8, lh: [0.13, 0.36, 0], rh: [0.11, 0.37, 0], desk: 1 },
    sit_sip: { label: "喝水", at: ["seat", "seat2", "vanity"], sit: 1, lean: 4, hp: -10, lh: [0.13, 0.36, 0], rh: [0.03, 0.13, 0.72], desk: 0.5 },
    sit_back: { label: "靠著椅背", sit: 1, lean: -14, hp: -4, lh: [0.12, 0.16, 0.36], rh: [0.12, 0.16, 0.36] },
    sit_collar: { label: "低頭拆麥克風", sit: 1, lean: 5, hp: 26, lh: [0.045, 0.12, 0.5], rh: [0.04, 0.13, 0.53] },
    sit_roll: { label: "坐著捲袖子", sit: 1, lean: 8, hp: 28, lh: [0.05, 0.2, 0.5], rh: [0.04, 0.22, 0.53] },
    stand: { label: "站著" },
    stand_desk: { label: "站著，手撐桌子", at: ["seat", "seat2", "deskL", "deskR", "vanity"], lean: 20, hp: 4, lh: [0.16, 0.34, 0], rh: [0.16, 0.34, 0], desk: 1 },
    stand_paper: { label: "站著收稿子", lean: 8, hp: 24, lh: [0.09, 0.2, 0.6], rh: [0.09, 0.2, 0.6] },
    stand_talk: { label: "站著講話", lean: 2, hy: 6, lh: [0.13, 0.05, 0.46], rh: [0.16, 0.2, 0.66] },
    look_l: { label: "站著，頭轉向自己的左邊", hy: 50, twist: 10 },
    look_r: { label: "站著，頭轉向自己的右邊", hy: -50, twist: -10 },
    stand_down: { label: "站著低頭", lean: 4, hp: 32 },
    lean_in: { label: "彎腰湊到耳邊", near: 1, lean: 45, lh: [0.11, 0.24, 0.36], rh: [0.11, 0.24, 0.36] },
    wave: { label: "招手示意", lean: 3, lh: [0.13, 0.05, 0.46], rh: [0.2, 0.18, 0.86] },
    walk: { label: "走路", lean: 5, step: 1, lh: [0.13, 0.14, 0.5], rh: [0.13, -0.05, 0.5] },
    jacket_a: { label: "脫外套（剛開始）", lean: 2, hp: 10, lh: [0.09, 0.1, 0.76], rh: [0.09, 0.1, 0.76] },
    jacket_b: { label: "脫外套（脫一半）", lean: 6, twist: 16, hy: -14, lh: [0.2, -0.12, 0.6], rh: [0.15, -0.12, 0.56] },
    roll: { label: "捲袖子", lean: 5, hp: 24, lh: [0.03, 0.19, 0.6], rh: [0.02, 0.2, 0.62] },
    carry: { label: "提著便當", lean: 2, lh: [0.14, 0.03, 0.45], rh: [0.15, 0.12, 0.44] },
    sit: { label: "坐著", sit: 1, lean: 4, lh: [0.1, 0.2, 0.35], rh: [0.1, 0.2, 0.35] },
    sit_look_l: { label: "坐著，頭轉向自己的左邊", at: ["vanity", "shoes"], sit: 1, lean: 4, hy: 42, twist: 8, lh: [0.1, 0.2, 0.35], rh: [0.1, 0.2, 0.35] },
    sit_look_r: { label: "坐著，頭轉向自己的右邊", at: ["vanity", "shoes"], sit: 1, lean: 4, hy: -42, twist: -8, lh: [0.1, 0.2, 0.35], rh: [0.1, 0.2, 0.35] },
    sit_phone: { label: "坐著滑手機", sit: 1, lean: 10, hp: 30, lh: [0.04, 0.2, 0.46], rh: [0.03, 0.21, 0.47] },
    sit_eat: { label: "坐著吃東西", sit: 1, lean: 10, hp: 8, lh: [0.1, 0.22, 0.38], rh: [0.03, 0.17, 0.59] },
    stand_phone: { label: "站著滑手機", lean: 3, hp: 28, lh: [0.13, 0.05, 0.46], rh: [0.05, 0.18, 0.66] },
    sit_makeup: { label: "對著鏡子補妝", at: ["vanity"], sit: 1, lean: 9, hp: -3, lh: [0.12, 0.38, 0], rh: [0.05, 0.115, 0.64], desk: 0.5 },
    sit_shoes: { label: "彎腰穿鞋", sit: 1, lean: 62, hp: 14, lh: [0.02, 0.27, 0.09], rh: [0.07, 0.24, 0.1], lift: 0.075 },
    stand_rail: { label: "從衣桿拿衣服", at: ["rail"], lean: 5, hp: 2, lh: [0.09, 0.25, 0.86], rh: [0.07, 0.27, 0.9] },
    /* 哪裡都做得出來的，站著、坐著各一種 */
    reach: { label: "伸手（遞、接、拍肩、指）", lean: 7, hp: 3, rh: [0.07, 0.31, 0.71] },
    sit_reach: { label: "坐著伸手（遞、接、拍、指）", sit: 1, lean: 12, hp: 2, lh: [0.1, 0.19, 0.335], rh: [0.07, 0.34, 0.5] },
    hold: { label: "兩手拿著紙或資料", lean: 2, hp: 5, lh: [0.07, 0.19, 0.61], rh: [0.06, 0.2, 0.63] },
    sit_hold: { label: "坐著，兩手拿著紙或資料", sit: 1, lean: 6, hp: 8, lh: [0.07, 0.23, 0.46], rh: [0.06, 0.24, 0.47] },
    phone_up: { label: "手機拿在手上，頭抬起來", lean: 2, rh: [0.05, 0.145, 0.575] },
    sit_phone_up: { label: "坐著，手機拿在手上，頭抬起來", sit: 1, lean: 5, hp: 2, lh: [0.1, 0.2, 0.35], rh: [0.05, 0.22, 0.44] },
    cover: { label: "兩手摀著臉", lean: 9, hp: 22, lh: [0.04, 0.125, 0.815], rh: [0.03, 0.13, 0.815] },
    sit_cover: { label: "坐著，臉埋在兩手裡", sit: 1, lean: 24, hp: 28, lh: [0.045, 0.2, 0.605], rh: [0.03, 0.205, 0.605] },
    wipe: { label: "一手擦眼睛、扶額頭", lean: 4, hp: 13, rh: [0.03, 0.115, 0.87] },
    sit_wipe: { label: "坐著，一手擦眼睛、扶額頭", sit: 1, lean: 9, hp: 14, lh: [0.1, 0.2, 0.34], rh: [0.03, 0.13, 0.63] },
    mic: { label: "拿著麥克風", lean: 2, rh: [0.03, 0.135, 0.8] },
    sit_mic: { label: "坐著拿麥克風", sit: 1, lean: 5, lh: [0.1, 0.2, 0.34], rh: [0.03, 0.145, 0.585] },
    belly: { label: "兩手按著肚子", lean: 15, hp: 10, lh: [0.0, 0.105, 0.58], rh: [0.03, 0.11, 0.56] },
    sit_belly: { label: "坐著，兩手按著肚子", sit: 1, lean: 17, hp: 10, lh: [0.0, 0.115, 0.385], rh: [0.03, 0.12, 0.365] },
    sit_wave: { label: "坐著，一手比劃、招手", sit: 1, lean: 5, lh: [0.1, 0.2, 0.34], rh: [0.2, 0.25, 0.5] },
    arms: { label: "雙手抱胸", lean: -1, lh: [-0.075, 0.125, 0.675], rh: [-0.075, 0.15, 0.7], el: [1, 0.5] },
    phone_ear: { label: "講電話", lean: 1, hp: 4, hy: -6, rh: [0.102, -0.005, 0.868] },
    drink: { label: "站著喝東西", lean: -1, hp: -6, rh: [0.04, 0.11, 0.86] },
    eat: { label: "站著吃東西", lean: 3, hp: 8, lh: [0.07, 0.2, 0.64], rh: [0.03, 0.15, 0.83] },
    sit_drink: { label: "坐著喝東西", sit: 1, lean: 2, hp: -8, lh: [0.1, 0.2, 0.35], rh: [0.03, 0.13, 0.72] },
    sit_write: { label: "低頭寫字", sit: 1, lean: 14, hp: 30, lh: [0.12, 0.35, 0], rh: [0.07, 0.38, 0], desk: 1, at: ["seat", "seat2", "vanity"] },
    sit_chin: { label: "托著下巴", sit: 1, lean: 12, hp: 4, hy: -10, lh: [0.1, 0.36, 0], rh: [0.03, 0.17, 0.6], desk: 0.5, at: ["seat", "seat2", "vanity"] },
    sit_call: { label: "坐著講電話", sit: 1, lean: 5, hp: 4, lh: [0.12, 0.36, 0], rh: [0.102, 0.0, 0.625], desk: 0.5, at: ["seat", "seat2", "vanity"] },
    bow: { label: "低頭道歉", lean: 26, hp: 24, lh: [0.09, 0.14, 0.44], rh: [0.09, 0.14, 0.44] },
    hands_up: { label: "雙手舉高", lean: 0, lh: [0.19, 0.04, 1.02], rh: [0.19, 0.04, 1.02] },
    sit_arms: { label: "坐著，雙手抱胸", sit: 1, lean: -2, lh: [-0.075, 0.13, 0.395], rh: [-0.075, 0.155, 0.42], el: [1, 0.5] },
    fwd: { label: "身體往前傾", lean: 17, hp: -5, lh: [0.12, 0.12, 0.46], rh: [0.12, 0.12, 0.46] },
    sit_fwd: { label: "坐著，身體往前傾", sit: 1, lean: 22, hp: -8, lh: [0.09, 0.24, 0.33], rh: [0.09, 0.24, 0.33] },
    slam: { label: "站著，一手拍在桌上", lean: 15, hp: -3, lh: [0.15, 0.06, 0.47], rh: [0.06, 0.34, 0.53] },
    slap: { label: "站著，一巴掌打過去", lean: 9, hp: 2, lh: [0.15, 0.02, 0.48], rh: [-0.03, 0.33, 0.84] }
  });
  /* 哪裡都做得出來的姿勢，給自己拍的場景用。其他的要有主播台 */
  PV.ANY = ["stand", "stand_talk", "stand_phone", "phone_up", "walk", "wave", "carry", "reach", "hold", "cover", "wipe", "mic", "belly", "fwd", "slam", "slap", "sit", "sit_phone", "sit_phone_up", "sit_eat", "sit_reach", "sit_hold", "sit_cover", "sit_wipe", "sit_mic", "sit_belly", "sit_fwd", "sit_wave", "sit_drink", "sit_arms", "arms", "phone_ear", "drink", "eat", "bow", "hands_up", "jacket_a", "jacket_b", "roll"];
  for (const k in POSE) POSE[k] = { ...P0, ...POSE[k], key: k };
  /* 手上有事、又要看旁邊的人：同一個姿勢，頭多轉過去。代號後面加 _l（自己的左邊）或 _r（自己的右邊），of 是原本那個 */
  PV.both = (list, keys) => { for (const k of keys) for (const [e, s, w] of [["_l", 1, "左"], ["_r", -1, "右"]]) list[k + e] = { ...list[k], key: k + e, of: k, label: list[k].label + "，頭轉向自己的" + w + "邊", hy: (list[k].sit ? 42 : 50) * s, twist: (list[k].sit ? 8 : 10) * s }; };
  PV.both(POSE, ["wave", "sit_wave", "stand_desk", "reach", "sit_reach", "hold", "sit_hold", "phone_up", "sit_phone_up", "mic", "sit_mic", "belly", "sit_belly", "fwd", "sit_fwd", "slam", "slap"]);
  /* 這個位置做得出來的姿勢：要有椅子才能坐，要有桌子手才有地方放 */
  PV.posesAt = (m) => Object.values(POSE).filter((p) => (m.sit || !p.sit) && (!p.at || p.at.includes(m.id)));
  /* 同一間的位置。在更衣室拍的機位，人只能在更衣室 */
  PV.marksOf = (set, cam) => { const r = ((typeof cam === "string" ? set.cams.find((c) => c.id === cam) : cam) || {}).room || ""; return set.marks.filter((m) => (m.room || "") === r); };
  /* 這個機位拍不拍得到站在那裡的人：頭、胸口有一個在畫面裡就算；坐著的，桌上的手也算。
     head 只問頭：拍得到身體、頭在畫面外的，表情和嘴巴看不到，要跟副導講。tall 是站著的人多高，坐的位置有人站起來才要給 */
  PV.sees = (set, cam, id, ratio, only, tall) => {
    const c = typeof cam === "string" ? set.cams.find((x) => x.id === cam) : cam, m = set.marks.find((x) => x.id === id);
    if (!c || !m || (c.room || "") !== (m.room || "")) return false;
    const [w, h] = ratio === "16:9" ? [864, 480] : [480, 864], a = (m.yaw * Math.PI) / 180, on = (z, out = 0) => { const p = PV.project(c, w, h, [m.at[0] - Math.sin(a) * out, m.at[1] + Math.cos(a) * out, z]); return p.z > 0.35 && p.x >= 0 && p.x <= w && p.y >= 0 && p.y <= h; };
    if (only === "head") return on(tall ? tall * 0.0092 : m.sit ? 1.22 : 1.52);
    return m.sit ? on(1.22) || on(0.95) || on(0.78, 0.36) : on(1.52) || on(1.2);
  };
  PV.head = (set, cam, id, ratio, tall) => PV.sees(set, cam, id, ratio, "head", tall);
  /* 站在那裡的人在畫面的哪一邊：負的左邊，正的右邊。在鏡頭後面的也算得出來 */
  PV.side = (set, cam, id) => { const c = set.cams.find((x) => x.id === cam) || set.cams[0], m = set.marks.find((x) => x.id === id), b = PV.basis(c); return m ? (m.at[0] - c.pos[0]) * b.r[0] + (m.at[1] - c.pos[1]) * b.r[1] : 0; };
  PV.blend = (a, b, t) => {
    const o = {}, k = t * t * (3 - 2 * t);
    for (const n in P0) o[n] = Array.isArray(P0[n]) ? mix3(a[n], b[n], k) : mix(a[n], b[n], k);
    return o;
  };

  /* ---------- 身體尺寸：身高＋體型（-2 到 2）---------- */
  PV.body = (p) => {
    const H = (p.height || 165) / 100, m = p.sex === "M", b = p.build || {}, g = (k) => Math.max(-2, Math.min(2, b[k] || 0));
    const fr = g("frame"), k = 1 + 0.02 * fr;
    return {
      H, m,
      hip: H * (0.505 + 0.011 * g("legs")),
      sho: H * (m ? 0.117 : 0.104) * (1 + 0.06 * g("shoulder")) * k,
      chest: H * (m ? 0.1 : 0.088) * (1 + 0.035 * g("shoulder") + 0.05 * fr), waist: H * (m ? 0.086 : 0.073) * (1 + 0.12 * g("waist") + 0.02 * fr),
      hips: H * (m ? 0.096 : 0.101) * (1 + 0.075 * g("hip") + 0.03 * g("waist")) * k,
      dep: H * 0.062 * (1 + 0.1 * g("waist") + 0.06 * fr), belly: H * 0.057 * (1 + 0.2 * g("waist")), gut: H * 0.0105 * Math.pow(Math.max(0, g("waist")), 2),       // gut：肚子往前凸多少，照核准的側面照量的
      arm: H * 0.0255 * (1 + 0.12 * fr + 0.05 * g("waist")), leg: H * 0.047 * (1 + 0.08 * fr + 0.06 * g("hip") + 0.05 * g("waist")),
      neck: H * (m ? 0.035 : 0.029) * (1 + 0.06 * fr), head: 0.1 + 0.074 * H, stoop: Math.max(0, g("stoop")),
      bust: m ? 0 : H * (0.022 + 0.0095 * g("bust")), perk: g("bust_shape")       /* bust：女生胸口往前多少。perk：負的自然垂，正的圓挺 */
    };
  };
  /* 坐下時椅子調多高：小腿長決定，超出椅子範圍就停在上下限 */
  PV.seat = (set, p) => { const h = (p.height || 165) / 100, s = (set || {}).seat || { min: 0.42, max: 0.54 }; return Math.min(s.max, Math.max(s.min, h * 0.247 + 0.055)); };

  const bend = (a, c, l1, l2, pole) => {                    // 兩節關節：知道頭尾，算中間那個彎在哪裡
    let v = sub(c, a), d = len(v);
    const max = (l1 + l2) * 0.999;
    if (d > max) { c = add(a, unit(v), max); v = sub(c, a); d = max; }
    const u = unit(v), x = (l1 * l1 - l2 * l2 + d * d) / (2 * d), h = Math.sqrt(Math.max(0, l1 * l1 - x * x));
    let q = sub(pole, [u[0] * dot(pole, u), u[1] * dot(pole, u), u[2] * dot(pole, u)]);
    q = unit(q);
    return [add(add(a, u, x), q, h), c];
  };

  /* 把一個人加進場景。who: {height, sex, build, hair, tone, top}；at: [x,y]；yaw: 面向（0 = 往裡面） */
  PV.figure = (M, who, pose, at, yaw, set) => {
    const b0 = PV.body(who);
    let k = 1, top = 0; const spot = { head: null, hands: [] };
    const make = (mesh) => {
      const b = { ...b0 }; for (const n of ["H", "hip", "sho", "chest", "waist", "hips", "dep", "belly", "arm", "leg", "neck", "bust", "gut"]) b[n] = b0[n] * k;
      const H = b.H, seatZ = PV.seat(set, who), y0 = yaw * D;
      const fw = [-Math.sin(y0), Math.cos(y0), 0], rt = [Math.cos(y0), Math.sin(y0), 0];
      const W = (x, y, z) => [at[0] + rt[0] * x + fw[0] * y, at[1] + rt[1] * x + fw[1] * y, z];
      const sit = pose.sit, pel = W(0, mix(0, -0.02, sit), mix(b.hip - (pose.dip || 0), seatZ + 0.052 * H, sit));
      const st = b.stoop * 9, lo = (pose.lean * 0.5 + st * 0.2) * D, hi = (pose.lean + st) * D;
      const dirOf = (a) => add([0, 0, Math.cos(a)], fw, Math.sin(a));
      const waist = add(pel, dirOf(lo), 0.095 * H), chest = add(waist, dirOf(mix(lo, hi, 0.6)), 0.105 * H), neck = add(chest, dirOf(hi), 0.115 * H);
      const tw = pose.twist * D, rs = add([rt[0] * Math.cos(tw), rt[1] * Math.cos(tw), 0], fw, Math.sin(tw));
      const nod = pose.hp * D, turn = y0 + (pose.hy + pose.twist) * D;
      const hf = [-Math.sin(turn) * Math.cos(nod), Math.cos(turn) * Math.cos(nod), -Math.sin(nod)], hr = [Math.cos(turn), Math.sin(turn), 0], hu = cross(hr, hf);
      const h = b.head, chin = add(neck, dirOf(hi + st * 0.5 * D), 0.016 * H), hc = add(add(chin, hu, h * 0.5), hf, h * 0.09);
      top = add(hc, hu, h * 0.5)[2]; spot.head = hc; spot.chest = chest; spot.big = h;
      if (!mesh) return;

      const skin = 0.8, cloth = who.tone === undefined ? 0.44 : who.tone, dark = Math.max(0.16, cloth - 0.18), shirt = 0.88;
      const jacket = pose.top > 0.5, body = who.top === "shirt" || who.top === "rolled" || !jacket ? shirt : cloth;
      const sv = (v, s) => [v[0] * s, v[1] * s, v[2] * s];
      const fwd = (a) => { const u = dirOf(a); return sub(fw, sv(u, dot(fw, u))); };
      const ring = (c, w, d, x, a) => ({ c, x: sv(x, w), y: sv(unit(fwd(a)), d) });
      const midX = unit(add(rt, rs)), slack = body === shirt ? 1 : 1.06;
      if (body === shirt) mesh.loft([ring(add(pel, dirOf(lo), -0.055 * H), b.hips * 0.92, b.dep, rt, lo), ring(pel, b.hips, b.dep * 1.1, rt, lo), ring(add(pel, dirOf(lo), 0.03 * H), b.hips * 0.95, b.dep * 1.05, rt, lo)], dark, 16, 2.3);
      const torso = [
        ring(add(pel, dirOf(lo), body === shirt ? 0.02 * H : -0.06 * H), b.hips * (body === shirt ? 0.955 : 1.03), b.dep * (body === shirt ? 1.06 : 1.12), rt, lo),
        ring(add(pel, dirOf(lo), 0.025 * H), b.hips * (body === shirt ? 0.95 : 1.0), b.dep * 1.1, rt, lo),
        ring(add(waist, dirOf(lo), -0.01 * H), b.waist * slack * 1.02, b.belly * slack * 1.03, midX, lo), ring(add(waist, dirOf(lo), 0.035 * H), b.waist * 1.05 * slack, b.belly * slack, midX, lo),
        ring(chest, b.chest * slack, b.dep * 1.08 * slack, rs, hi), ring(add(chest, dirOf(hi), 0.05 * H), b.sho * 0.9, b.dep * 0.98, rs, hi),
        ring(add(chest, dirOf(hi), 0.083 * H), b.sho * 0.77, b.dep * 0.8, rs, hi), ring(add(chest, dirOf(hi), 0.104 * H), b.sho * 0.5, b.dep * 0.62, rs, hi),
        ring(add(neck, dirOf(hi), 0.004 * H), b.neck * 1.12, b.neck * 1.12, rs, hi)];
      /* 胸部是隔著衣服的輪廓：大小看往前多少，形狀看最高點的高低、上面飽不飽 */
      for (const r of torso) r.v = dot(sub(r.c, chest), dirOf(hi)) / H;
      const hill = (t) => (t >= 1 ? 0 : 0.5 + 0.5 * Math.cos(Math.PI * t)), top0 = 0.004 + 0.0055 * b.perk, up = 0.066 - 0.005 * b.perk, low = 0.046 + 0.004 * b.perk;
      const front = b.bust > 0 ? (r, x) => { const a = Math.abs(x), d = r.v - top0; return b.bust * Math.pow(hill(d > 0 ? d / up : -d / low), 1 - 0.16 * b.perk) * (a < 0.46 ? mix(0.7, 1, 0.5 - 0.5 * Math.cos((Math.PI * a) / 0.46)) : hill((a - 0.46) / 0.54)); } : null;
      const round = (r, x) => b.gut * Math.max(0, 1 - Math.pow((r.v + 0.15) / 0.2, 2)) * (1 - Math.pow(Math.abs(x), 3));      // 只推前面，背和兩邊不動
      const push = b.gut > 0 ? (r, x) => (front ? front(r, x) : 0) + round(r, x) : front;
      const fine = push ? torso.flatMap((r, i) => { const q = torso[i + 1], m = q && i >= 3 && i <= 6 ? 7 : q && b.gut > 0 && i < 3 ? 3 : 1; return Array.from({ length: m }, (_, j) => (j ? between(r, q, j / m) : r)); }) : torso;
      mesh.loft(fine, body, push ? 28 : 20, 2.2, true, push);
      if (body !== shirt && who.hair !== "mask") mesh.decal(torso, 4.05, 8, (t) => 4 + 52 * Math.pow(t, 1.5), shirt, 2.2, (push ? 0.0045 : 0.003) * H, push);
      mesh.limb(add(neck, dirOf(hi), -0.02 * H), b.neck, add(hc, hu, -h * 0.25), b.neck * 0.94, skin);

      /* 頭：上寬下窄，加鼻子和耳朵就看得出往哪邊看。平常不畫五官，免得被當成角色長相；示範片（eyes）才畫眼睛眉毛，自動檢查要認得出是臉 */
      const hw = h * 0.365, hd = h * 0.43, face = who.hair === "mask" ? 0.2 : skin;
      const egg = [[-0.5, 0.3, 0.34, 0.12], [-0.46, 0.5, 0.52, 0.11], [-0.36, 0.72, 0.74, 0.07], [-0.2, 0.9, 0.92, 0.02], [0, 0.99, 1, 0], [0.16, 1, 1, 0], [0.32, 0.9, 0.92, 0], [0.43, 0.66, 0.7, 0], [0.49, 0.32, 0.36, 0], [0.5, 0.04, 0.04, 0]];
      mesh.loft(egg.map(([z, x, y, f]) => ({ c: add(add(hc, hu, h * z), hf, h * f), x: sv(hr, hw * x), y: sv(hf, hd * y) })), face, 16, 2, false);
      mesh.ball(add(add(hc, hf, hd * 1.0), hu, -h * 0.09), sv(hr, h * 0.045), sv(hf, h * 0.06), sv(hu, h * 0.08), face - 0.03, 8);
      if (who.hair === "mask") mesh.ball(add(add(hc, hf, hd * 0.86), hu, h * 0.03), sv(hr, hw * 0.66), sv(hf, h * 0.09), sv(hu, h * 0.055), skin, 10);   // 頭套露出眼睛，才看得出臉朝哪邊
      if (who.eyes) for (const s of [-1, 1]) for (const [up, w, t, tone] of [[0.02, 0.062, 0.024, 0.12], [0.1, 0.085, 0.011, 0.26]]) mesh.ball(add(add(add(hc, hf, hd * 0.9), hr, s * hw * 0.41), hu, h * up), sv(hr, h * w), sv(hf, h * 0.018), sv(hu, h * t), tone, 8);
      if (pose.mouth > 0.03) mesh.ball(add(add(hc, hf, hd * 0.86), hu, -h * 0.275), sv(hr, h * 0.075), sv(hf, h * 0.05), sv(hu, h * (0.008 + 0.05 * pose.mouth)), 0.16, 8);
      for (const s of [-1, 1]) {
        if (who.hair !== "mask") mesh.ball(add(add(hc, hr, s * hw * 1.0), hu, -h * 0.03), sv(hr, h * 0.03), sv(hf, h * 0.055), sv(hu, h * 0.09), skin - 0.06, 8);
      }
      const hair = who.hairTone === undefined ? 0.17 : who.hairTone, big = [sv(hr, hw * 1.2), sv(hf, hd * 1.16), sv(hu, h * 0.6)];
      if (who.hair === "thin") mesh.ball(add(add(hc, hu, h * 0.0), hf, -h * 0.03), ...big, hair + 0.22, 18, (u) => u[1] < 0.35 && u[2] > -0.6 && u[2] < (u[1] < -0.3 ? 0.6 : 0.3));      // 頭頂沒有，兩邊和後面剩一點
      if (who.hair === "tail") mesh.limb(add(add(hc, hf, -hd * 1.12), hu, -h * 0.22), h * 0.12, add(add(hc, hf, -hd * 1.3), hu, -h * 0.95), h * 0.05, hair, 10);
      if (who.hair === "tails") for (const s of [-1, 1]) mesh.limb(add(add(add(hc, hr, s * hw * 0.98), hf, -h * 0.2), hu, -h * 0.3), h * 0.1, add(add(add(hc, hr, s * hw * 1.28), hf, -h * 0.16), hu, -h * 0.68), h * 0.05, hair, 10);
      if (who.hair === "braid") {                             // 一條麻花辮：從右耳後面繞過肩膀，垂到胸口。一節一節左右交錯，遠遠看也知道是辮子
        const on = (up, x, d) => add(add(add(chest, dirOf(hi), up * H), rs, b.sho * x), fwd(hi), d), way = [add(add(add(hc, hr, hw * 0.74), hf, -hd * 0.7), hu, -h * 0.28), on(0.112, 0.56, b.dep * 0.35), on(0.07, 0.6, b.dep * 1.0 + b.bust * 0.3), on(-0.03, 0.56, b.dep * 1.08 + b.bust * 0.95)];
        const legs = [0, 1, 2].map((i) => sub(way[i + 1], way[i])), far = legs.map(len), all = far[0] + far[1] + far[2], n = Math.round(all / (h * 0.1));
        for (let i = 0; i <= n; i++) {
          let d = (all * i) / n, j = 0; while (j < 2 && d > far[j]) d -= far[j++];
          const r = h * mix(0.105, 0.075, i / n); mesh.ball(add(add(way[j], unit(legs[j]), d), hr, (i % 2 ? 1 : -1) * r * 0.4), sv(hr, r * 0.86), sv(hf, r * 0.86), [0, 0, r], hair, 8);
        }
        mesh.limb(way[3], h * 0.045, add(way[3], [0, 0, -1], h * 0.2), h * 0.065, hair, 8);      // 髮圈以下散開的那一小撮
      }
      if (who.hair !== "bald" && who.hair !== "mask" && who.hair !== "thin")
        mesh.ball(add(add(hc, hu, h * 0.02), hf, -h * 0.035), ...big, hair, 18, (u) => u[2] > 0.62 || (u[1] < 0.5 && u[2] > 0.1) || (u[1] < 0.18 && u[2] > -0.3) || (u[1] < -0.2 && u[2] > -0.7));
      if (who.hair === "long") mesh.loft([[0.15, 1.08, 0.72], [-0.3, 1.2, 0.66], [-0.7, 1.14, 0.46], [-0.95, 0.85, 0.24]].map(([z, x, y]) => ({ c: add(add(hc, hf, -h * 0.26), [0, 0, 1], h * z), x: sv(hr, hw * x), y: sv(hf, hd * y) })), hair, 14, 2.4);
      if (who.hair === "bob") mesh.loft([[0.2, 1.12, 0.74], [-0.05, 1.24, 0.74], [-0.3, 1.24, 0.66], [-0.42, 1.12, 0.5]].map(([z, x, y]) => ({ c: add(add(hc, hf, -h * 0.17), hu, h * z), x: sv(hr, hw * x), y: sv(hf, hd * y) })), hair, 14, 2.4);
      if (who.hair === "mid") mesh.loft([[0.2, 1.12, 0.74], [-0.1, 1.24, 0.74], [-0.45, 1.24, 0.6], [-0.68, 1.05, 0.38]].map(([z, x, y]) => ({ c: add(add(hc, hf, -h * 0.2), hu, h * z), x: sv(hr, hw * x), y: sv(hf, hd * y) })), hair, 14, 2.4);
      if (who.hair === "bun") mesh.ball(add(add(hc, hf, -hd * 1.12), hu, h * 0.12), sv(hr, h * 0.16), sv(hf, h * 0.15), sv(hu, h * 0.16), hair, 10);
      if (who.hair === "cap") mesh.ball(add(add(hc, hu, h * 0.3), hf, hd * 0.75), sv(hr, hw * 0.95), sv(hf, h * 0.24), sv(hu, h * 0.025), hair, 12);

      /* 關節在哪，照骨架圖通用的 18 點順序：鼻子、脖子、右肩肘腕、左肩肘腕、右髖膝踝、左髖膝踝、右眼、左眼、右耳、左耳。會自己改照片的靜圖模型看這個擺姿勢，不看灰色假人（home/room.py 的 figure） */
      const J = (spot.bones = [add(add(hc, hf, hd * 1.05), hu, -h * 0.09), neck]), joint = (at, l) => l.forEach((q, k) => { J[at + k] = q; });
      joint(14, [...[1, -1].map((s) => add(add(add(hc, hf, hd * 0.9), hr, s * hw * 0.41), hu, h * 0.03)), ...[1, -1].map((s) => add(add(hc, hr, s * hw), hu, -h * 0.03))]);
      /* 手 */
      const deskZ = ((set || {}).desk || { top: 0.74 }).top + 0.03;
      for (const s of [-1, 1]) {
        const t = s < 0 ? pose.lh : pose.rh;
        const S = add(add(chest, dirOf(hi), 0.054 * H), rs, s * (b.sho - b.arm * 0.95));
        const z = t[2] < 0.05 ? deskZ : (sit > 0.5 ? pel[2] + (t[2] - 0.28) * H : t[2] * H);
        const T = W(s * t[0] * (t[2] < 0.05 ? 1.6 : H), t[1] * (t[2] < 0.05 ? 1 : H), Math.max(z, 0.02));
        const [E, hand] = bend(S, T, 0.168 * H, 0.152 * H, add(add([0, 0, -1], rt, s * (pose.el ? pose.el[0] : mix(0.22, 0.6, Math.max(sit, pose.desk)))), fw, pose.el ? pose.el[1] : -0.6));      // el：手肘往旁邊、往前面彎多少，抱胸才用得到
        mesh.limb(S, b.arm * 1.16, E, b.arm * 0.96, body);
        mesh.limb(E, b.arm * 0.94, hand, b.arm * 0.68, who.top === "rolled" ? skin : body);
        joint(s > 0 ? 2 : 5, [S, E, hand]);
        const dv = unit(sub(hand, E));
        spot.hands.push(add(hand, dv, 0.03 * H));
        mesh.limb(add(hand, dv, 0.004 * H), b.arm * 0.6, add(hand, dv, 0.045 * H), b.arm * 0.5, skin, 8);
      }
      /* 腿和鞋。坐著的時候男生腳打開到骨盆寬，女生膝蓋併攏、兩腳往畫面右邊收一點。lift 是把右腳抬起來 */
      for (const s of [-1, 1]) {
        const A = add(add(pel, rt, s * b.hips * 0.52), [0, 0, -1], 0.012 * H), st2 = pose.step * (s < 0 ? 1 : -1), up = s > 0 ? pose.lift : 0;
        const F = W(mix(s * b.hips * 0.55, b.m ? s * b.hips * 0.75 : s * 0.03 * H + 0.035 * H, sit), mix(0.17 * st2 * H, 0.225 * H, sit), 0.045 * H + Math.max(0, -st2) * 0.03 * H + up * H);
        const ll = ((b.hip - 0.057 * H) / 2) * 1.004, [K, foot] = bend(A, F, ll, ll, add(fw, [0, 0, 1], 0.3));
        joint(s > 0 ? 8 : 11, [A, K, foot]);
        mesh.limb(A, b.leg, K, b.leg * 0.7, dark); mesh.limb(add(K, sub(foot, K), 0.02), b.leg * 0.665, foot, b.leg * 0.44, dark);
        const toe = add([foot[0], foot[1], (0.022 + up) * H], fw, 0.105 * H);
        mesh.limb([foot[0], foot[1], (0.024 + up) * H], 0.024 * H, toe, 0.018 * H, 0.14, 8);
      }
    };
    /* 駝背、低頭都不改「設定身高」的意思：站直量出來要等於身高，所以先量再縮放 */
    const straight = { ...P0, lean: 0 };
    const real = pose; pose = straight; make(null);
    k = ((who.height || 165) / 100) / top; make(null);
    k *= ((who.height || 165) / 100) / top;
    pose = real; make(M);
    return { top, yaw, look: yaw + pose.hy + pose.twist, ...spot };
  };

  PV.chair = (M, set, p, at, yaw) => {
    const z = PV.seat(set, p), y0 = yaw * D, f = [-Math.sin(y0), Math.cos(y0)], P = (n, h) => [at[0] + f[0] * n, at[1] + f[1] * n, h];
    M.box(P(-0.02, z - 0.035), [0.48, 0.46, 0.07], 0.27, yaw); M.box(P(-0.27, z + 0.36), [0.44, 0.05, 0.52], 0.27, yaw);
    M.limb(P(0, z - 0.06), 0.03, P(0, 0.1), 0.03, 0.3, 8);
    for (let i = 0; i < 5; i++) {                            // 桌子底下是空的，五爪和輪子看得到
      const a = y0 + (i * 72 + 36) * D, e = [at[0] - Math.sin(a) * 0.28, at[1] + Math.cos(a) * 0.28];
      M.limb([at[0], at[1], 0.105], 0.026, [e[0], e[1], 0.075], 0.018, 0.24, 6); M.ball([e[0], e[1], 0.03], [0.026, 0, 0], [0, 0.026, 0], [0, 0, 0.03], 0.16, 6);
    }
  };

  /* 空景圖裡主播那張椅子是固定的：照 165 公分調的高度，轉開一點。站起來的時候椅子要往後滑，空景圖裡的不會滑，那種只能看灰模。
     有人坐著、另一個站在他旁邊，椅子沒動，空景圖還是能用 */
  const EMPTY = { height: 165, turn: -24 };
  PV.fitsPlate = (set, people) => { const l = people.filter((q) => (set.marks.find((x) => x.id === q.mark) || set.marks[0]).id === "seat"); return !l.length || l.some((q) => (POSE[q.pose] || POSE.stand).sit > 0.5); };
  /* 坐著的先擺：同一個位置還有人站著的話，讓開的是站著的那個，椅子也算坐著的那個的 */
  PV.order = (people, sits, near) => people.map((q, i) => i).sort((a, b) => sits(people[b]) - sits(people[a]) || near(people[a]) - near(people[b]) || a - b);
  /* 彎腰湊到旁邊那個人的耳邊：站在他正側邊（從正面拍才看得到兩個人的臉），嘴巴對到耳朵的高度，離一個拳頭。
     高的人彎得多，腳就站得比較開；彎到底還太高，膝蓋再彎一點（dip）。near 是已經畫好的人 {head, yaw}，free 問那裡站不站得下。旁邊沒有人就原地彎著 */
  PV.toEar = (who, pose, at, yaw, set, near, free) => {
    const far = ({ head: h }) => Math.hypot(at[0] - h[0], at[1] - h[1]), by = near.filter((x) => far(x) < 1.4).sort((a, b) => far(a) - far(b))[0];
    if (!by) return { pose, at, yaw };
    const h = by.head, turn = by.yaw * D; let best = null;
    for (let lean = 10; lean <= 65; lean += 5) { const p = { ...pose, lean }, head = PV.figure(null, who, p, [0, 0], 0, set).head, over = head[2] - h[2] - 0.08; if (!best || Math.abs(over) < best.miss) best = { miss: Math.abs(over), pose: { ...p, dip: Math.min(0.25, Math.max(0, over)) }, reach: head[1] + 0.25 }; }
    const side = (at[0] - h[0]) * Math.cos(turn) + (at[1] - h[1]) * Math.sin(turn) < 0 ? 180 : 0, spots = [0, 20, -20, 45, -45, 180, 200, 160].map((t) => turn + (side + t) * D).map((a) => ({ a, at: [h[0] + Math.cos(a) * best.reach, h[1] + Math.sin(a) * best.reach] })), to = spots.find((x) => free(x.at)) || spots[0];
    return { pose: best.pose, at: to.at, yaw: to.a / D + 90 };
  };
  /* 那一點有沒有東西擋著（桌子、椅子、機器），站不下。floor 是那裡的地板多高 */
  PV.hits = (parts, floor) => (x, y) => parts.some((b) => {
    const a = -(b.turn || 0) * D, dx = x - b.at[0], dy = y - b.at[1], c = Math.cos(a), s = Math.sin(a);
    return b.at[2] - b.size[2] / 2 < floor + 1.5 && b.at[2] + b.size[2] / 2 > floor + 0.25 && Math.max(Math.abs(dx * c - dy * s) - b.size[0] / 2, Math.abs(dx * s + dy * c) - b.size[1] / 2) < 0.17;
  });
  /* 兩個站著的人派到同一個位置會疊成一團：後面那個讓開半步。撞到東西的不要；在這個機位不擋到別人最重要，再來是整個人都在畫面裡。
     一樣好的看其他機位哪一邊好拍，換機位才不會跳到另一邊。way 是劇本有說從哪一邊來（棚裡的方向，幾度），看得到臉就站那一邊。done 是已經站好的人 [x, y, 頭頂多高]，cams 是這個場景全部的機位，parts 是家具和牆，inside(x, y) 是還在不在房間裡 */
  PV.aside = (at, yaw, done, cam, cams, parts, inside, floor = 0, way) => {
    const gap = (p, q) => Math.hypot(q[0] - p[0], q[1] - p[1]), hit = PV.hits(parts, floor);
    if (!done.some((q) => gap(at, q) < 0.4)) return at;
    /* 在一個機位看起來好不好：跟最近的人在畫面上隔幾公尺、離畫面邊幾公尺 */
    const rate = (c, p) => {
      const on = (q, z = floor + 1.3) => PV.project(c, 480, 864, [q[0], q[1], z]), s = on(p), m = PV.scale(c, 480, 864) / s.z, neck = on(p, floor + 1.4).y;
      if (s.z < 0.3) return 0;
      /* 隔一段距離、坐在前面的人，頭頂比他的脖子低：只擋到身體，臉還看得到，不用讓。（真的跑過：第一排學生的後腦勺讓老師不肯站左邊，被擠到畫面外面只剩半個人） */
      const apart = Math.min(0.3, ...done.filter((q) => gap(p, q) < 1.2 || !(on(q, q[2]).y > neck)).map((q) => Math.abs(on(q).x - s.x) / m)), edge = Math.min(s.x, 480 - s.x) / m;
      return (apart === 0.3 ? 20 : apart * 10) + 10 * Math.min(1, Math.max(0, (edge + 0.12) / 0.32));
    }, others = cams.filter((c) => { const s = PV.project(c, 480, 864, [at[0], at[1], floor + 1.3]); return s.z > 0.35 && s.x > 0 && s.x < 480 && s.y > 0 && s.y < 864; });
    let best = at, most = -1;
    for (const d of [0.55, 0.75]) for (const a of [0, 180, -45, 225, 45, 135, -90, 90]) {
      const p = [at[0] + Math.cos((yaw + a) * D) * d, at[1] + Math.sin((yaw + a) * D) * d];
      if (!inside(p[0], p[1]) || hit(p[0], p[1]) || done.some((q) => gap(p, q) < 0.4)) continue;
      const score = (cam ? rate(cam, p) * 1000 : 0) + others.reduce((n, c) => n + rate(c, p), 0) + (way === undefined || way === null ? 0 : 4000 * Math.cos(Math.atan2(p[1] - at[1], p[0] - at[0]) - way * D));
      if (score > most) { most = score; best = p; }
    }
    return best;
  };
  /* 場景：棚、旁邊的更衣室、人。people: [{who, mark, pose, yaw, at}]。light 是哪一種燈光，更衣室的門開不開、哪盞燈亮跟著它。
     real：人要貼到空景圖上，主播的椅子照圖裡那張擺，只拿來擋人 */
  PV.scene = (set, people = [], cam = null, light = "L1", real = false) => {
    const M = new Mesh(), hole = set.side && set.gap, v = (x, y, z, n) => [x, y, z, ...n], grid = 0.9;
    M.spots = [];
    /* 一間房：地板切小塊，近的地方才不會算歪。open 是門洞開在左牆（0）還是右牆（1） */
    const room = ({ x: rx, y: ry, h }, open) => {
      const flat = [0, 0, 1], wall = 0.6;
      for (let x = rx[0]; x < rx[1] - 1e-6; x += grid) for (let y = ry[0]; y < ry[1] - 1e-6; y += grid) {
        const X = Math.min(x + grid, rx[1]), Y = Math.min(y + grid, ry[1]);
        M.quad(v(x, y, 0, flat), v(X, y, 0, flat), v(X, Y, 0, flat), v(x, Y, 0, flat), 0.4);
      }
      for (const [y, n] of [[ry[1], -1], [ry[0], 1]]) M.quad(v(rx[0], y, 0, [0, n, 0]), v(rx[1], y, 0, [0, n, 0]), v(rx[1], y, h, [0, n, 0]), v(rx[0], y, h, [0, n, 0]), wall);
      [0, 1].forEach((k) => {
        const x = rx[k], n = [k ? -1 : 1, 0, 0], q = (a, b, lo, hi) => M.quad(v(x, a, lo, n), v(x, b, lo, n), v(x, b, hi, n), v(x, a, hi, n), wall);
        if (!hole || k !== open) return q(ry[0], ry[1], 0, h);
        q(ry[0], hole.y[0], 0, h); q(hole.y[1], ry[1], 0, h); q(hole.y[0], hole.y[1], hole.h, h);
      });
      M.quad(v(rx[0], ry[1], h, [0, 0, -1]), v(rx[1], ry[1], h, [0, 0, -1]), v(rx[1], ry[0], h, [0, 0, -1]), v(rx[0], ry[0], h, [0, 0, -1]), 0.36);
    };
    room(set.room, 0);
    if (hole) {
      const a = set.side.x[1], b = set.room.x[0], [y0, y1] = hole.y, t = hole.h;      // 牆的厚度，在門洞裡看得到
      M.z = 1; room(set.side, 1);
      M.quad(v(a, y0, 0, [0, 1, 0]), v(b, y0, 0, [0, 1, 0]), v(b, y0, t, [0, 1, 0]), v(a, y0, t, [0, 1, 0]), 0.56); M.quad(v(a, y1, 0, [0, -1, 0]), v(b, y1, 0, [0, -1, 0]), v(b, y1, t, [0, -1, 0]), v(a, y1, t, [0, -1, 0]), 0.56);
      M.quad(v(a, y0, t, [0, 0, -1]), v(b, y0, t, [0, 0, -1]), v(b, y1, t, [0, 0, -1]), v(a, y1, t, [0, 0, -1]), 0.5); M.quad(v(a, y0, 0, [0, 0, 1]), v(b, y0, 0, [0, 0, 1]), v(b, y1, 0, [0, 0, 1]), v(a, y1, 0, [0, 0, 1]), 0.36);
    }
    for (const p of set.parts) {
      if (p.extra || (cam && p.hide && p.hide.includes(cam.id)) || (p.only && !p.only.includes(light))) continue;
      M.z = hole && p.at[0] < set.side.x[1] ? 1 : 0;
      if (p.round) M.can(p.at, p.size, p.tone, p.neck); else M.box(p.at, p.size, p.tone, p.turn || 0, p.light === true || (p.light || []).includes(light) ? 1 : 0);
    }
    const seated = new Set(real ? ["seat"] : []), main = set.marks.find((x) => x.id === "seat");
    M.z = 0;
    if (main && real) PV.chair(M, set, EMPTY, main.at, main.yaw + EMPTY.turn);
    const done = [], solid = set.parts.filter((x) => !x.extra), hit = PV.hits(solid, 0), roomy = (x, y) => [set.room, set.side].some((r) => r && x > r.x[0] + 0.2 && x < r.x[1] - 0.2 && y > r.y[0] + 0.2 && y < r.y[1] - 0.2);
    const poseOf = (q) => (q.as ? q.as.pose : typeof q.pose === "string" ? POSE[q.pose] : q.pose) || POSE.stand;
    for (const i of PV.order(people, (q) => !q.at && poseOf(q).sit > 0.5, (q) => !!poseOf(q).near)) {
      const q = people[i], m = q.at ? { at: q.at, yaw: 0, sit: false } : set.marks.find((x) => x.id === q.mark) || set.marks[0], pose = poseOf(q);
      const yaw = q.yaw === undefined || q.yaw === null ? m.yaw : q.yaw;
      /* 更衣室是固定高度的圓凳和化妝台，不是會升降的辦公椅和主播桌 */
      const here = m.seat ? { ...set, seat: { min: m.seat, max: m.seat }, desk: { ...set.desk, top: m.top || set.desk.top } } : set;
      M.z = m.room || (hole && m.at[0] < set.side.x[1]) ? 1 : 0;
      const up = m.sit ? 1 - pose.sit : 0, k = up * 0.42, to = m.up || [m.at[0], m.at[1] + 0.1];      // 站起來的時候人往後讓一點，椅子往後滑
      M.o = 255;
      if (m.sit && !m.seat && !seated.has(m.id)) { PV.chair(M, set, q.who, [m.at[0] + Math.sin(m.yaw * D) * k, m.at[1] - Math.cos(m.yaw * D) * k], m.yaw); seated.add(m.id); }
      const spot = [mix(m.at[0], to[0], up), mix(m.at[1], to[1], up)], p = q.as || q.at || pose.sit > 0.5 ? spot : PV.aside(spot, m.yaw, done, cam, set.cams.filter((c) => (c.room || "") === (m.room || "")), solid, roomy, 0, q.way);
      const as = q.as || (pose.near ? PV.toEar(q.who, pose, p, yaw, here, M.spots.filter(Boolean), (x) => roomy(...x) && !hit(...x) && !done.some((d) => Math.hypot(d[0] - x[0], d[1] - x[1]) < 0.4)) : { pose, at: p, yaw: q.yaw === undefined || q.yaw === null ? m.yaw : yaw });
      M.o = i + 1;
      M.spots[i] = { ...PV.figure(M, q.top ? { ...q.who, top: q.top } : q.who, as.pose, as.at, q.yaw === undefined || q.yaw === null ? as.yaw : yaw, here), as: { ...as, z: 0 } };
      done.push([as.at[0], as.at[1], M.spots[i].top]);
    }
    M.z = 0; M.o = 0;
    if (main && !seated.has("seat")) PV.chair(M, set, EMPTY, main.at, main.yaw + EMPTY.turn);
    return M;
  };

  PV.basis = (cam, shake) => {
    let pos = cam.pos, look = cam.look, roll = 0;
    if (shake) { pos = add(pos, shake.pos || [0, 0, 0]); look = add(look, shake.look || [0, 0, 0]); roll = (shake.roll || 0) * D; }
    const f = unit(sub(look, pos)); let r = unit(cross(f, [0, 0, 1])), u = cross(r, f);
    if (roll) { const c = Math.cos(roll), s = Math.sin(roll), r2 = add([r[0] * c, r[1] * c, r[2] * c], u, s); u = cross(r2, f); r = r2; }
    return { pos, f, r, u };
  };
  /* 焦段用「長邊 36mm」換算，直式畫面的長邊就是高度 */
  PV.scale = (cam, w, h) => (cam.mm / 36) * Math.max(w, h);
  PV.project = (cam, w, h, p) => {
    const B = PV.basis(cam), q = sub(p, B.pos), z = dot(q, B.f), F = PV.scale(cam, w, h);
    return { x: w / 2 + (dot(q, B.r) / z) * F, y: h / 2 - (dot(q, B.u) / z) * F, z };
  };

  /* ---------- 畫出來。回傳灰階畫面和深度。only：只留人，被棚裡東西擋住的地方也是透明的，拿去貼在空景圖上 ----------
     同一個機位連著畫很多張（看分鏡的走位）：先用 empty 畫一次只有房間的，再把它放進 base，之後每張只畫人、只補人旁邊那一圈，
     比整張重畫快三倍，畫出來一模一樣（tests/stage.js 有比） */
  PV.render = (M, cam, w, h, opt = {}) => {
    const base = opt.base || null; let px0 = Infinity, py0 = Infinity, px1 = -1, py1 = -1;      /* 人佔到的範圍 */
    const ss = opt.ss || 2, W = w * ss, Hh = h * ss, F = PV.scale(cam, W, Hh), B = PV.basis(cam, opt.shake);
    const zb = base ? base.zb.slice() : new Float32Array(W * Hh), lum = base ? base.lum.slice() : new Float32Array(W * Hh).fill(0.3), own = opt.only || opt.ids ? new Uint8Array(W * Hh) : null, near = 0.06;
    const L1 = unit([-0.62, -0.62, 0.62]), L2 = unit([0.7, -0.6, 0.35]), L3 = unit([0.1, 0.85, 0.5]);
    const lit = opt.light === "L3" ? [0.12, 0.3, 0.1, 0.32] : opt.light === "L2" ? [0.34, 0.26, 0.14, 0.44] : [0.56, 0.2, 0.18, 0.36];
    /* 更衣室：頭上一片平板燈，鏡子旁一排燈泡。不跟著棚燈變，只有收工的時候燈泡關掉 */
    const N1 = unit([-0.8, -0.1, 0.25]), N2 = unit([0.2, -0.3, 0.9]), N3 = unit([0.6, -0.7, 0.25]), glow = opt.light === "L3" ? 0.06 : 0.34;
    const shade = (n, t, flat, zone) => {
      if (flat) return Math.min(1, t);
      const d = zone ? Math.max(0, dot(n, N1)) * glow + Math.max(0, dot(n, N2)) * 0.34 + Math.max(0, dot(n, N3)) * 0.16 + 0.44 + 0.08 * n[2]
        : Math.max(0, dot(n, L1)) * lit[0] + Math.max(0, dot(n, L2)) * lit[1] + Math.max(0, dot(n, L3)) * lit[2] + (lit[3] + 0.16 * n[2]);
      return Math.min(0.97, t * (0.16 + d * 1.04));
    };
    const vv = M.v, cam3 = (p) => { const q = [p[0] - B.pos[0], p[1] - B.pos[1], p[2] - B.pos[2]]; return [dot(q, B.r), dot(q, B.u), dot(q, B.f)]; };
    const draw = (a, b, c, mine) => {
      const ax = W / 2 + (a[0] / a[2]) * F, ay = Hh / 2 - (a[1] / a[2]) * F, bx = W / 2 + (b[0] / b[2]) * F, by = Hh / 2 - (b[1] / b[2]) * F, cx = W / 2 + (c[0] / c[2]) * F, cy = Hh / 2 - (c[1] / c[2]) * F;
      const area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);
      if (Math.abs(area) < 1e-6) return;
      const x0 = Math.max(0, Math.floor(Math.min(ax, bx, cx))), x1 = Math.min(W - 1, Math.ceil(Math.max(ax, bx, cx))), y0 = Math.max(0, Math.floor(Math.min(ay, by, cy))), y1 = Math.min(Hh - 1, Math.ceil(Math.max(ay, by, cy)));
      if (x0 > x1 || y0 > y1) return;
      if (base) { if (x0 < px0) px0 = x0; if (x1 > px1) px1 = x1; if (y0 < py0) py0 = y0; if (y1 > py1) py1 = y1; }
      const ia = 1 / a[2], ib = 1 / b[2], ic = 1 / c[2], inv = 1 / area;
      for (let y = y0; y <= y1; y++) {
        const py = y + 0.5;
        for (let x = x0; x <= x1; x++) {
          const px = x + 0.5;
          const wb = ((px - ax) * (cy - ay) - (py - ay) * (cx - ax)) * inv, wc = ((bx - ax) * (py - ay) - (by - ay) * (px - ax)) * inv, wa = 1 - wb - wc;
          if (wa < 0 || wb < 0 || wc < 0) continue;
          const iz = wa * ia + wb * ib + wc * ic, i = y * W + x;
          if (iz <= zb[i]) continue;
          zb[i] = iz; lum[i] = (wa * ia * a[3] + wb * ib * b[3] + wc * ic * c[3]) / iz;
          if (own) own[i] = mine;
        }
      }
    };
    for (let i = 0, t = 0; i < vv.length; i += 3, t++) {
      if (base ? !M.own[t] : opt.empty && M.own[t]) continue;
      const tone = M.tone[t], flat = M.flat[t], P = [];
      let out = 0;
      for (let j = 0; j < 3; j++) {
        const p = vv[i + j], q = cam3(p);
        let n = [p[3], p[4], p[5]];
        if (n[0] * (p[0] - B.pos[0]) + n[1] * (p[1] - B.pos[1]) + n[2] * (p[2] - B.pos[2]) > 0 && flat) n = [-n[0], -n[1], -n[2]];
        q.push(shade(n, tone, flat, M.zone[t])); if (q[2] < near) out++; P.push(q);
      }
      if (out === 3) continue;
      if (!out) { draw(P[0], P[1], P[2], M.own[t]); continue; }
      const C = [];
      for (let j = 0; j < 3; j++) {
        const a = P[j], b = P[(j + 1) % 3];
        if (a[2] >= near) C.push(a);
        if (a[2] >= near !== b[2] >= near) { const k = (near - a[2]) / (b[2] - a[2]); C.push(a.map((v2, n) => mix(v2, b[n], k))); }
      }
      for (let j = 1; j + 1 < C.length; j++) draw(C[0], C[j], C[j + 1], M.own[t]);
    }
    if (opt.ids) return { w: W, h: Hh, own, zb };
    /* 縫隙變暗（看得出東西有貼在一起），邊緣加細線（縮圖也看得清楚） */
    const out = base ? new Uint8ClampedArray(base.data) : new Uint8ClampedArray(w * h * 4), depth = opt.depth ? new Float32Array(w * h) : null, ao = base ? base.ao.slice() : new Float32Array(w * h);
    const part = (m) => (!base ? [0, 0, w, h] : px1 < 0 ? [0, 0, 0, 0] : [Math.max(0, Math.floor(px0 / ss) - m), Math.max(0, Math.floor(py0 / ss) - m), Math.min(w, Math.ceil((px1 + 1) / ss) + m), Math.min(h, Math.ceil((py1 + 1) / ss) + m)]), [ax0, ay0, ax1, ay1] = part(28), [ox0, oy0, ox1, oy1] = part(31);      /* 變暗最遠看到 26 點以外 */
    for (let y = ay0; y < ay1; y++) for (let x = ax0; x < ax1; x++) {
      const cx = x * ss + (ss >> 1), cy = y * ss + (ss >> 1), zi = zb[cy * W + cx];
      if (!zi) continue;
      const z = 1 / zi, spin = (((x & 3) * 4 + (y & 3) * 7) % 16) / 16;      // 每格轉一點角度，再抹平，才不會有一圈一圈的假影
      let occ = 0, seen = 0;
      /* 平面的「1/距離」在畫面上是直線，先算出斜率，平的桌面和地板才不會自己變暗 */
      const I = cy * W + cx, small = (a, b) => (Math.abs(a) < Math.abs(b) ? a : b);
      const gx = small(cx + 1 < W ? zb[I + 1] - zi : 9, cx ? zi - zb[I - 1] : 9), gy = small(cy + 1 < Hh ? zb[I + W] - zi : 9, cy ? zi - zb[I - W] : 9);
      for (let k = 0; k < 10; k++) {
        const a = (k + spin) * 0.6283, r = Math.max(1.2, Math.min(26 * ss, ((0.02 + 0.011 * ((k * 3 + ((x + y) & 1)) % 10)) * F) / z));
        const X = Math.round(cx + Math.cos(a) * r), Y = Math.round(cy + Math.sin(a) * r);
        if (X < 0 || Y < 0 || X >= W || Y >= Hh) continue;
        seen++;
        const zz = zb[Y * W + X]; if (!zz) continue;
        const want = zi + gx * (X - cx) + gy * (Y - cy), d = (want > 0.02 ? 1 / want : z) - 1 / zz; if (d > 0.012 && d < 0.4) occ += 1 - d / 0.4;
      }
      ao[y * w + x] = seen ? (occ * 10) / seen : 0;
    }
    for (let y = oy0; y < oy1; y++) for (let x = ox0; x < ox1; x++) {
      let s = 0, zi = 0, hit = 0, o = 0, m = 0;
      for (let j = 0; j < ss; j++) for (let i = 0; i < ss; i++) { const k = (y * ss + j) * W + x * ss + i; if (zb[k] && (!own || own[k])) { s += lum[k]; hit++; } zi += zb[k]; }
      s = hit ? s / hit : 0; zi /= ss * ss;
      if (depth) depth[y * w + x] = zi ? 1 / zi : 99;
      for (let j = -2; j < 2; j++) for (let i = -2; i < 2; i++) { const X = x + i, Y = y + j; if (X >= 0 && Y >= 0 && X < w && Y < h) { o += ao[Y * w + X]; m++; } }
      const z = zi ? 1 / zi : 99, c = y * ss * W + x * ss, g = (dx, dy) => { const X = Math.min(W - 1, Math.max(0, x * ss + dx * ss)), Y = Math.min(Hh - 1, Math.max(0, y * ss + dy * ss)); return zb[Y * W + X]; };
      const e = (Math.abs(g(-1, 0) + g(1, 0) - 2 * zb[c]) + Math.abs(g(0, -1) + g(0, 1) - 2 * zb[c])) * z;
      const line = Math.min(0.38, Math.max(0, e - 0.022) * 5);
      const q = Math.pow(Math.max(0, s * (1 - Math.min(0.5, (o / m) * 0.115)) * (1 - line)), 0.92) * 255, i4 = (y * w + x) * 4;
      out[i4] = q; out[i4 + 1] = q; out[i4 + 2] = q * 1.004; out[i4 + 3] = opt.clear || own ? (255 * hit) / (ss * ss) : 255;
    }
    return { w, h, data: out, depth, ...(opt.empty ? { zb, lum, ao } : {}) };
  };
  /* 攝影棚同一個機位連著畫很多張：回傳 (cast) => 圖。主播的椅子跟著坐的人，有人坐、沒人坐，房間各畫一張。其他場景是 sets.js 的 kit.film */
  PV.film = (set, cam, light, w, h, ss) => {
    const rooms = new Map();
    return (cast) => {
      const M = PV.scene(set, cast, cam, light), key = cast.some((q) => q.mark === "seat"); if (!rooms.has(key)) rooms.set(key, PV.render(M, cam, w, h, { ss, light, empty: true }));
      const img = PV.render(M, cam, w, h, { ss, light, base: rooms.get(key) }); img.spots = M.spots; return img;
    };
  };
  /* 站位圖裡每個人在畫面的哪裡。跟著圖一起交給機器，它才不用猜左邊那個灰模是誰。一個人一列，順序跟 people 一樣，整個人都拍不到的是 null：
     x、y 頭在哪裡（0 到 1；頭沒入鏡，就是看得到的那一塊的中間），far 離鏡頭幾公尺，m 他那裡一公尺佔畫面高的幾成（要把他從圖裡裁出來用），size 佔畫面幾成，head 頭看得到幾成（在畫面外、被東西或別人擋住都會變少），out 頭是不是在畫面外，torso 看不看得到胸口，
     body、look 身體和臉朝哪邊：0 正對鏡頭，90 正側面朝畫面右邊，-90 朝左邊，180 背對 */
  const two = (v) => Math.round(v * 100) / 100, three = (v) => Math.round(v * 1000) / 1000;
  /* own 是每一點是誰（0 是沒有人，1 是第一個人）。head、chest 是畫面上的點，tall 是頭在畫面上多高 */
  const find = (own, W, H, i, head, chest, tall) => {
    const mine = (x, y) => x >= 0 && y >= 0 && x < W && y < H && own[Math.floor(y) * W + Math.floor(x)] === i + 1, dots = [];
    let n = 0, X = 0, Y = 0;
    for (let j = 0; j < own.length; j++) if (own[j] === i + 1) { n++; X += j % W; Y += Math.floor(j / W); }
    if (n < own.length * 0.001) return null;
    if (head) for (let a = -0.9; a < 1; a += 0.225) for (let b = -0.9; b < 1; b += 0.225) if (a * a + b * b <= 0.81) dots.push(mine(head.x + a * tall * 0.38, head.y + b * tall * 0.5));
    const seen = dots.length ? dots.filter(Boolean).length / dots.length : 0, on = seen >= 0.25, out = !head || head.x < 0 || head.y < 0 || head.x >= W || head.y >= H;
    return { x: two(on ? head.x / W : (X / n + 0.5) / W), y: two(on ? head.y / H : (Y / n + 0.5) / H), size: three(n / own.length), head: two(seen), ...(out ? { out } : {}), torso: !!chest && mine(chest.x, chest.y), on };
  };
  const fit = (w, h) => { const k = 320 / Math.max(w, h); return [Math.round(w * k), Math.round(h * k)]; };
  /* 關節在畫面的哪裡（0 到 1），看不到的是 null，跟真的從照片抓出來的骨架一樣。pts 是 18 個 { x, y, z }，z 愈大愈遠。
     被桌子擋住一截的手腳，末端看得到就整條留著，線才接得起來；超出畫面的，接著它的那個關節看得到就留著，線才會一路畫到邊（數字會小於 0 或大於 1）；
     背對鏡頭的不留臉上的點，側面的不留遠的那隻耳朵 */
  const CHAINS = [[2, 3, 4], [5, 6, 7], [8, 9, 10], [11, 12, 13]], NEXT = [[1], [0, 2, 5, 8, 11], [1, 3], [2, 4], [3], [1, 6], [5, 7], [6], [1, 9], [8, 10], [9], [1, 12], [11, 13], [12], [0], [0], [14], [15]];
  const lines = (pts, own, W, H, i) => {
    const mine = (q) => q.z > 0.1 && [-1, 0, 1].some((a) => [-1, 0, 1].some((b) => { const x = Math.floor(q.x) + a, y = Math.floor(q.y) + b; return x >= 0 && y >= 0 && x < W && y < H && own[y * W + x] === i + 1; }));
    const ok = pts.map(mine), [n, r, l] = [pts[0].z, pts[16].z, pts[17].z];
    for (const c of CHAINS) c.forEach((j, k) => { if (c.slice(k).some((e) => ok[e])) ok[j] = true; });
    const off = pts.map((q, j) => q.z > 0.1 && (q.x < 0 || q.y < 0 || q.x >= W || q.y >= H) && Math.abs(q.x / W - 0.5) < 2.5 && Math.abs(q.y / H - 0.5) < 2.5 && NEXT[j].some((k) => ok[k]));
    off.forEach((v, j) => { if (v) ok[j] = true; });
    if (n > (r + l) / 2) ok[0] = ok[14] = ok[15] = false; else { if (r > l + 0.06) ok[16] = false; if (l > r + 0.06) ok[17] = false; }
    return pts.map((q, j) => (ok[j] ? [three(q.x / W), three(q.y / H)] : null));
  };
  /* 擺在這個人前面的小東西（杯子、瓶子、桌腳、螢幕架）在畫面的哪一塊：[左, 上, 右, 下]，0 到 1。家裡畫人的時候那幾塊不准動，不然杯子會被多畫一個（home/room.py）。
     平放的紙和手機不算，手會壓在上面；桌面、牆、櫃子太大，也不算。zb 是每一點離鏡頭多遠的倒數 */
  const ahead = (M, cam, W, H, own, zb, i) => {
    const near = H * 0.05, cap = (v) => three(Math.min(1, Math.max(0, v))), out = [];
    for (const { at, size, tall, turn, round } of M.things) {
      if (tall < 0.05 || Math.min(size[0], size[1]) > 0.1 || Math.max(size[0], size[1]) > 0.7) continue;
      const c = Math.cos(turn * D) / 2, s = Math.sin(turn * D) / 2, z = PV.project(cam, W, H, at).z, foot = round ? [0, 1, 2, 3, 4, 5, 6, 7].map((k) => [Math.cos(k * 45 * D), Math.sin(k * 45 * D)]) : [[-1, -1], [1, -1], [1, 1], [-1, 1]];
      const l = foot.flatMap(([a, b]) => [-0.5, 0.5].map((e) => PV.project(cam, W, H, [at[0] + a * size[0] * c - b * size[1] * s, at[1] + a * size[0] * s + b * size[1] * c, at[2] + e * size[2]])));
      if (l.some((q) => q.z < 0.1)) continue;
      const [x0, x1, y0, y1] = [Math.min(...l.map((q) => q.x)), Math.max(...l.map((q) => q.x)), Math.min(...l.map((q) => q.y)), Math.max(...l.map((q) => q.y))];
      let n = 0, back = 0;
      for (let y = Math.max(0, Math.floor(y0 - near)); y < Math.min(H, y1 + near); y++) for (let x = Math.max(0, Math.floor(x0 - near)); x < Math.min(W, x1 + near); x++) if (own[y * W + x] === i + 1) { n++; if (1 / zb[y * W + x] > z + 0.03) back++; }
      if (n > 3 && back > n * 0.6) out.push([x0 / W, y0 / H, x1 / W, y1 / H].map(cap));
    }
    const big = (b) => (b[2] - b[0]) * (b[3] - b[1]);
    return out.filter((b) => big(b) > 0).sort((a, b) => big(b) - big(a)).slice(0, 8);
  };
  PV.seen = (M, cam, w, h) => {
    const [W, H] = fit(w, h), { own, zb } = PV.render(M, cam, W, H, { ss: 1, ids: true }), B = PV.basis(cam), F = PV.scale(cam, W, H), front = (q) => q.z > 0.1 && q;
    return M.spots.map((s, i) => {
      const at = PV.project(cam, W, H, s.head), got = find(own, W, H, i, front(at), front(PV.project(cam, W, H, s.chest)), (s.big * F) / Math.max(at.z, 0.05));
      if (!got) return null;
      const { on, ...q } = got, far = dot(sub(on ? s.head : s.chest, B.pos), B.f); return { ...q, far: two(far), m: three(F / far / H), body: PV.toward(cam, s.chest, s.yaw), look: PV.toward(cam, s.head, s.look), bones: lines(s.bones.map((p) => PV.project(cam, W, H, p)), own, W, H, i), front: ahead(M, cam, W, H, own, zb, i) };
    });
  };
  /* 自己拍的照片：人是照你拖的位置和大小貼上去的，大的（比較近的）在前面，跟 app/data.js 的 compose 一樣。people 一人一個 { who, pose, yaw, x, y, m } */
  PV.seenOn = (people, w, h) => {
    const [W, H] = fit(w, h), own = new Uint8Array(W * H), l = people.map((p, i) => ({ p, i, s: PV.solo(p.who, p, W, H) })), px = (q) => ({ x: q.x * W, y: q.y * H }), turn = (a) => ((((a - 180) % 360) + 540) % 360) - 180;
    for (const { i, s } of [...l].sort((a, b) => a.p.m - b.p.m)) { const { data } = s.draw(1); for (let j = 0; j < own.length; j++) if (data[j * 4 + 3] > 127) own[j] = i + 1; }
    return l.map(({ p, i, s }) => { const got = find(own, W, H, i, px(s.head), px(s.chest), s.big * p.m * H); if (!got) return null; const { on, ...q } = got; return { ...q, far: two(1 / p.m), m: three(p.m), body: turn(p.yaw), look: turn(s.look), bones: lines(s.bones.map((b) => ({ ...px(b), z: b.z })), own, W, H, i) }; });
  };
  /* 站在 at、朝 yaw 的人，從這個機位看是朝哪邊（說明見上面的 body、look）。home/prompt.py 的 toward 要一樣 */
  PV.toward = (cam, at, yaw) => {
    const vx = at[0] - cam.pos[0], vy = at[1] - cam.pos[1], fx = -Math.sin(yaw * D), fy = Math.cos(yaw * D);
    return Math.round(Math.atan2(fx * vy - fy * vx, -(fx * vx + fy * vy)) / D);
  };
  /* 這些人在這個機位裡，臉看不看得清楚。cast 是 [{ who, mark, pose }]，回傳一人一個：out 頭在畫面外、或被畫面邊邊切掉一塊，back 背對，small 臉太小，"" 看得清楚。
     small 是臉寬不到 32 點（480 寬的片子）：自動檢查要 43 點才看得出嘴型，26 點以下連是誰都認不出來。別人擋到的不算。
     只算人，不搭房間，一次兩三毫秒；算過的記著，寫劇本的時候每打一個字都會問。攝影棚和照尺寸蓋的場景都能用 */
  const told = new Map();
  PV.faces = (set, cast, cam, ratio) => {
    const key = [set.id, set.ver, cam.id, ratio === "16:9", JSON.stringify(cast)].join("|"); if (told.has(key)) return told.get(key);
    const [w, h] = ratio === "16:9" ? [864, 480] : [480, 864];
    const out = (set.rooms ? SD.ST.scene(set, cast, cam, "L1", true) : PV.scene({ ...set, rooms: [], walls: [], parts: [] }, cast, cam, "L1")).spots.map((s) => {
      const p = PV.project(cam, w, h, s.head), f = p.z > 0.2 ? (0.654 * s.big * PV.scale(cam, w, h)) / p.z : 0;
      return !f || p.x < f * 0.35 || p.x > w - f * 0.35 || p.y < f * 0.6 || p.y > h - f * 0.6 ? "out" : Math.abs(PV.toward(cam, s.head, s.look)) > 95 ? "back" : f < 32 ? "small" : "";
    });
    if (told.size > 3000) told.clear();
    told.set(key, out); return out;
  };
  /* 深度圖：近白遠黑 */
  PV.depthImage = (img, a = 0.6, b = 6) => {
    const o = new Uint8ClampedArray(img.w * img.h * 4);
    img.depth.forEach((z, i) => { const v = 255 * Math.pow(1 - Math.min(1, Math.max(0, (z - a) / (b - a))), 1.1); o[i * 4] = o[i * 4 + 1] = o[i * 4 + 2] = v; o[i * 4 + 3] = 255; });
    return { w: img.w, h: img.h, data: o };
  };
  /* 選角板的身高線：正面、不變形 */
  PV.lineup = (people, w, h, opt = {}) => {
    const M = new Mesh(), n = people.length, step = opt.step || 0.62, tall = opt.tall || 2.0;
    people.forEach((p, i) => PV.figure(M, p, POSE.stand, [(i - (n - 1) / 2) * step, 0], opt.yaw === undefined ? 180 : opt.yaw, null));
    const cam = { pos: [0, -60, tall / 2], look: [0, 0, tall / 2], mm: (36 * 60) / (Math.max(w, h) * (tall / h)) };
    return PV.render(M, cam, w, h, { ss: 2, light: "L1", clear: true });
  };
  /* 一個人單獨畫，背景透明，貼到你自己拍的空景上。q：腳踩在畫面的 (x, y)，一公尺佔畫面高的 m 倍，朝 yaw。
     head、chest、hands、bones 是臉、胸口、手、每個關節的位置，也換算成畫面的 0 到 1；big 是頭有幾公尺高，look 是臉朝哪邊 */
  PV.solo = (who, q, w, h) => {
    const M = new Mesh(), X = ((0.5 - q.x) * w) / (h * q.m), Z = (q.y - 0.5) / q.m, cam = { pos: [X, -60, Z], look: [X, 0, Z], mm: (36 * 60 * h * q.m) / Math.max(w, h) };
    const s = PV.figure(M, who, POSE[q.pose] || POSE.stand, [0, 0], q.yaw, null), at = (p) => ({ x: q.x + (p[0] * q.m * h) / w, y: q.y - p[2] * q.m });
    return { head: at(s.head), chest: at(s.chest), big: s.big, look: s.look, hands: s.hands.map(at), bones: s.bones.map((p) => ({ ...at(p), z: 60 + p[1] })), draw: (ss = 1) => PV.render(M, cam, w, h, { ss, light: "L1", clear: true }) };
  };
  PV.Mesh = Mesh;
})();

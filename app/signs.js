/* 畫面上的字：電視、招牌、公告、黑板。影片模型寫不好中文，所以那幾塊出圖、拍片都留白，拍好之後主機才把這裡準備的圖貼上去，墊在人的後面。
   前半段算每個機位拍得到哪幾塊、四個角在畫面哪裡，跟 home/signs.py 同一套算法，test_same.py 會比。後半段是分鏡頁那個小視窗。 */
(() => {
  const SD = window.SD, h = SD.h, A = SD.app, D = Math.PI / 180, SG = (SD.SG = {});
  const NINE = [-0.8, 0, 0.8].flatMap((u) => [-0.8, 0, 0.8].map((v) => [u, v]));
  const list = (x) => (Array.isArray(x) ? x : x ? [x] : []);

  /* ---------- 把尺寸表攤開成一塊一塊。擺得歪一點的算法跟 sets.js 的 off 一樣 ---------- */
  const off = (k, j) => ((k * k * 379 + k * 1187 + j * 761 + 113) % 1999) / 999.5 - 1;
  const open = (S) => {
    const kinds = { ...window.SD_SETS.kinds, ...(S.kinds || {}) }, out = [];
    S.parts.forEach((p, i) => {
      if (p.extra) return;
      const [nx, dx, ny, dy] = p.grid || [1, 0, 1, 0], [sx, sa] = p.loose || [0, 0];
      const many = p.kind ? kinds[p.kind].map((b) => (Array.isArray(b) ? { at: b.slice(0, 3), size: b.slice(3, 6), ...(b[7] || {}) } : b)) : [{ at: [0, 0, 0], size: p.size }];
      for (let k = 0; k < nx * ny; k++) {
        if (list(p.skip).includes(k) || (p.keep && !p.keep.includes(k))) continue;
        const turn = (p.turn || 0) + off(k, 3) * sa, c = Math.cos(turn * D), s = Math.sin(turn * D), at = [p.at[0] + (k % nx) * dx + off(k, 1) * sx, p.at[1] + Math.floor(k / nx) * dy + off(k, 2) * sx, p.at[2] || 0];
        many.forEach((b, n) => out.push({ part: p, of: i + "/" + k, n, many: many.length, lamp: !!b.lamp, main: !!b.main, at: [at[0] + b.at[0] * c - b.at[1] * s, at[1] + b.at[0] * s + b.at[1] * c, at[2] + b.at[2]], size: b.size, turn: turn + (b.turn || 0), hide: p.hide, thin: !!p.see, when: [p.only, b.only].filter(Boolean) }));
      }
    });
    return out;
  };
  /* 牆照洞切開。窗戶、開得開的門看得過去；關著的門、霧面玻璃看不過去 */
  const walls = (S) => {
    const all = S.side ? [{ x: (S.side.x[1] + S.room.x[0]) / 2, y: S.room.y, t: S.room.x[0] - S.side.x[1], h: S.room.h, holes: [{ span: S.gap.y, z: [0, S.gap.h] }] }] : S.walls || [], out = [];
    for (const w of all) {
      const flat = Array.isArray(w.x), [a, b] = flat ? w.x : w.y, line = flat ? w.y : w.x, base = w.z || 0, top = base + w.h;
      const holes = list(w.holes).filter((o) => o.fill === undefined && !list(o.leaf).some((l) => !l.glass && !l.open));
      const slab = (u0, u1, z0, z1) => { if (u1 - u0 > 1e-3 && z1 - z0 > 1e-3) { const u = (u0 + u1) / 2, z = (z0 + z1) / 2; out.push({ at: flat ? [u, line, z] : [line, u, z], size: flat ? [u1 - u0, w.t, z1 - z0] : [w.t, u1 - u0, z1 - z0], turn: 0, hide: w.hide, when: [w.only].filter(Boolean) }); } };
      const cut = [...new Set([a, b, ...holes.flatMap((o) => o.span)])].filter((u) => u >= a - 1e-6 && u <= b + 1e-6).sort((p, q) => p - q);
      for (let i = 0; i + 1 < cut.length; i++) {
        let z = base;
        for (const [lo, hi] of holes.filter((o) => o.span[0] <= cut[i] + 1e-6 && o.span[1] >= cut[i + 1] - 1e-6).map((o) => o.z).sort((p, q) => p[0] - q[0])) { slab(cut[i], cut[i + 1], z, lo); z = Math.max(z, hi); }
        slab(cut[i], cut[i + 1], z, top);
      }
    }
    return out;
  };
  /* 從機位到那一點，中間有沒有穿過這一塊 */
  const hits = (o, to, b) => {
    const c = Math.cos(-b.turn * D), s = Math.sin(-b.turn * D), x = o[0] - b.at[0], y = o[1] - b.at[1], d = [to[0] - o[0], to[1] - o[1], to[2] - o[2]];
    const p = [x * c - y * s, x * s + y * c, o[2] - b.at[2]], q = [d[0] * c - d[1] * s, d[0] * s + d[1] * c, d[2]];
    let lo = 0, hi = 0.985;
    for (let i = 0; i < 3; i++) {
      const e = b.size[i] / 2;
      if (Math.abs(q[i]) < 1e-9) { if (Math.abs(p[i]) > e) return false; continue; }
      const u = (-e - p[i]) / q[i], v = (e - p[i]) / q[i];
      lo = Math.max(lo, Math.min(u, v)); hi = Math.min(hi, Math.max(u, v));
      if (lo > hi) return false;
    }
    return true;
  };
  /* 這種燈光的時候在不在：打烊的鐵捲門、白天才擺出來的立牌 */
  const here = (b, light) => b.when.every((l) => l.includes(light));
  const bare = (n) => n.replace(/（[^）]*）/g, "").trim();
  /* 每一塊留白有自己的名字，同名的加號碼。設定照這個名字存，場景裡多一張椅子也不會跑掉 */
  const cache = new Map();
  const blanks = (S) => {
    if (!cache.has(S.id)) {
      const all = open(S), by = new Map(), count = {};
      for (const b of all) {
        if (!b.part.blank || (b.part.kind && !b.lamp && (b.main || b.many > 2))) continue;
        if (b.part.kind && !b.lamp && all.some((x) => x.of === b.of && x.lamp)) continue;
        const body = b.lamp && all.find((x) => x.of === b.of && x.main);         /* 螢幕只有一面會亮，從後面看到的是外殼 */
        if (body && Math.hypot(b.at[0] - body.at[0], b.at[1] - body.at[1]) > 1e-3) b.face = [b.at[0] - body.at[0], b.at[1] - body.at[1]];
        if (!by.has(b.of)) by.set(b.of, []);
        by.get(b.of).push(b);
      }
      const name = (l) => bare(l[0].part.name || l[0].part.kind);
      for (const l of by.values()) count[name(l)] = (count[name(l)] || 0) + 1;
      const n = {}, out = [];
      for (const [of, l] of by) { const k = name(l); n[k] = (n[k] || 0) + 1; out.push({ key: count[k] > 1 ? k + " " + n[k] : k, of, faces: l, part: l[0].part }); }
      cache.set(S.id, { out, solid: [...walls(S), ...all].filter((b) => !b.thin) });
    }
    return cache.get(S.id);
  };
  /* 朝鏡頭那一面的四個角，從左上角順時針。太斜、在鏡頭後面的回 null */
  const front = (b, cam) => {
    const [w, d, tall] = b.size, a = b.turn * D, slim = w < d, wide = slim ? d : w, thick = slim ? w : d, p = cam.pos;
    if (tall < thick || (b.face && (p[0] - b.at[0]) * b.face[0] + (p[1] - b.at[1]) * b.face[1] <= 0)) return null;
    let n = slim ? [Math.cos(a), Math.sin(a)] : [-Math.sin(a), Math.cos(a)], s = (p[0] - b.at[0]) * n[0] + (p[1] - b.at[1]) * n[1];
    if (s < 0) { n = [-n[0], -n[1]]; s = -s; }
    if ((s - thick / 2) / Math.hypot(p[0] - b.at[0], p[1] - b.at[1], p[2] - b.at[2]) < 0.12) return null;
    const c = [b.at[0] + (n[0] * thick) / 2, b.at[1] + (n[1] * thick) / 2, b.at[2]], r = [-n[1], n[0]];
    return { near: s, wide, tall, on: (u, v) => [c[0] + (r[0] * wide * u) / 2, c[1] + (r[1] * wide * u) / 2, c[2] + (tall * v) / 2] };
  };
  /* 這個機位、這種燈光拍得到哪幾塊：[{key, quad 四個角 0～1, ratio 寬比高, screen 會發光的螢幕, lit 這時候開著, art 開著的時候本來就有畫面, tone 底色深淺}] */
  const lit = (p, light) => (p.on ? p.on.includes(light) : p.glow && typeof p.glow === "object" ? (p.glow[light] || 0) > 0.35 : light !== "L3");
  SG.seen = (S, id, ratio, light = "L1") => {
    const cam = S.cams.find((c) => c.id === id), [w, tall] = ratio === "16:9" ? [864, 480] : [480, 864], out = [];
    if (!cam) return out;
    const { out: all, solid } = blanks(S);
    for (const x of all) {
      if (list(x.part.hide).includes(cam.id)) continue;
      const f = x.faces.filter((b) => here(b, light)).map((b) => front(b, cam)).filter(Boolean).sort((a, b) => a.near - b.near)[0];
      if (!f) continue;
      const q = [[-1, 1], [1, 1], [1, -1], [-1, -1]].map(([u, v]) => SD.PV.project(cam, w, tall, f.on(u, v)));
      if (q.some((p) => p.z < 0.1)) continue;
      const xs = q.map((p) => p.x / w), ys = q.map((p) => p.y / tall), cl = (v) => Math.min(1, Math.max(0, v));
      if (cl(Math.max(...xs)) - cl(Math.min(...xs)) < 0.03 || cl(Math.max(...ys)) - cl(Math.min(...ys)) < 0.01) continue;
      const pts = NINE.map(([u, v]) => f.on(u, v)).filter((p) => { const s = SD.PV.project(cam, w, tall, p); return s.x >= 0 && s.x <= w && s.y >= 0 && s.y <= tall; });
      const free = pts.filter((p) => !solid.some((b) => b.of !== x.of && here(b, light) && !list(b.hide).includes(cam.id) && hits(cam.pos, p, b)));
      if (!pts.length || free.length * 3 < pts.length) continue;
      const art = x.faces.some((b) => b.lamp), screen = art || /螢幕|電視/.test(x.key);
      out.push({ key: x.key, quad: q.map((p) => [p.x / w, p.y / tall]), ratio: f.wide / f.tall, screen, lit: !screen || lit(x.part, light), art, tone: typeof x.part.tone === "number" ? x.part.tone : 0.9 });
    }
    return out;
  };
  SG.on = (s, cam) => { const pl = SD.placeOf(s); return pl.cams ? [] : SG.seen(SD.kit(pl).S, cam, A.film.ratio, s.light || "L1"); };

  /* ---------- 這一場上面寫什麼：自己有設過照自己的，沒有就跟前面最近一場同一個地方的一樣 ---------- */
  SG.of = (film, s, key, before) => {                                             /* before：不看自己這場，只看前面的 */
    for (let i = film.scenes.indexOf(s) - (before ? 1 : 0); i >= 0; i--) {
      const x = film.scenes[i], v = x.place === s.place && (x.signs || {})[key];
      if (v) return v.pic ? { ...v, from: x === s ? "" : x.id } : null;            /* 寫明不要貼的，後面的場也不貼 */
    }
    return null;
  };

  /* ---------- 把字畫成一張圖 ---------- */
  const GROUND = [["", "照原本的底"], ["navy", "深藍底", "#16325c"], ["red", "紅底", "#a3201f"], ["green", "綠底", "#1f5c3c"], ["black", "黑底", "#141414"], ["white", "白底", "#f4f3ee"]];
  const PRINT = '"Noto Sans TC","PingFang TC","Microsoft JhengHei",sans-serif', HAND = '"Kaiti TC","BiauKai","DFKai-SB","標楷體","Noto Serif TC",serif';
  const clock = (g, w, t) => {                                                     /* 時鐘：打 8:45，指針就指 8:45 */
    const m = /(\d{1,2})\s*[:：點]\s*(\d{1,2})?/.exec(t), r = w / 2, hh = m ? +m[1] : 10, mm = m ? +(m[2] || 0) : 10, hand = (deg, len, thick) => { const a = (deg - 90) * D; g.lineWidth = thick * r; g.beginPath(); g.moveTo(r - Math.cos(a) * r * 0.12, r - Math.sin(a) * r * 0.12); g.lineTo(r + Math.cos(a) * r * len, r + Math.sin(a) * r * len); g.stroke(); };
    g.strokeStyle = "#1b1b1b"; g.lineCap = "butt";
    for (let i = 0; i < 12; i++) { const a = i * 30 * D, k = i % 3 ? 0.8 : 0.74; g.lineWidth = (i % 3 ? 0.03 : 0.05) * r; g.beginPath(); g.moveTo(r + Math.cos(a) * r * k, r + Math.sin(a) * r * k); g.lineTo(r + Math.cos(a) * r * 0.88, r + Math.sin(a) * r * 0.88); g.stroke(); }
    g.lineCap = "round"; hand((hh % 12) * 30 + mm / 2, 0.46, 0.075); hand(mm * 6, 0.7, 0.05);
  };
  /* 關著的螢幕、本來就有畫面的螢幕，貼上去是整塊換掉，不是印在原本的底上 */
  const glows = (b) => b.screen && (b.art || !b.lit);
  /* b 是哪一塊，v 是 {text, bg, image}。回傳畫布，沒有底色的地方是透明的 */
  SG.draw = (b, v) => {
    const c = document.createElement("canvas"), g = c.getContext("2d"), big = 1200;
    c.width = Math.round(b.ratio >= 1 ? big : big * b.ratio); c.height = Math.round(b.ratio >= 1 ? big / b.ratio : big);
    const w = c.width, tall = c.height, ground = (GROUND.find((x) => x[0] === (v.bg || "")) || [])[2];
    if (v.image) { const k = Math.max(w / v.image.naturalWidth, tall / v.image.naturalHeight), iw = v.image.naturalWidth * k, ih = v.image.naturalHeight * k; g.drawImage(v.image, (w - iw) / 2, (tall - ih) / 2, iw, ih); return c; }
    if (ground || glows(b)) { g.fillStyle = ground || "#f4f3ee"; g.fillRect(0, 0, w, tall); }
    if (/時鐘/.test(b.key)) { clock(g, w, v.text || ""); return c; }
    const lines = (v.text || "").split("\n").map((x) => x.trim()).filter((x, i, l) => x || (i && i < l.length - 1)), hand = /黑板|白板/.test(b.key) && !ground, dark = ground ? v.bg !== "white" : b.tone < 0.42;
    if (!lines.some(Boolean)) return c;
    const font = (px) => `${hand ? "" : "700 "}${px}px ${hand ? HAND : PRINT}`, left = lines.length > 2, gap = 1.32;
    g.font = font(100); const wide = Math.max(...lines.map((x) => g.measureText(x).width)) / 100, px = Math.min((w * 0.86) / wide, (tall * 0.8) / (gap * (lines.length - 1) + 1), tall * 0.62);
    g.font = font(px); g.textBaseline = "middle"; g.textAlign = left ? "left" : "center"; g.fillStyle = dark ? "#f6f4ec" : hand ? "#1d3a8a" : "#1c1c1c";
    lines.forEach((x, i) => g.fillText(x, left ? (w - wide * px) / 2 : w / 2, tall / 2 + (i - (lines.length - 1) / 2) * px * gap));
    return c;
  };

  /* ---------- 在空景上先看一眼：把圖照四個角壓上去。真正貼的時候主機算得更細（光、模糊、人擋在前面） ---------- */
  const solve = (q, w, tall) => {                                                 /* 長方形 → 四個角的透視，回傳 (u, v) → [x, y] */
    const [a, b, c, d] = q, sx = a[0] - b[0] + c[0] - d[0], sy = a[1] - b[1] + c[1] - d[1], x1 = b[0] - c[0], x2 = d[0] - c[0], y1 = b[1] - c[1], y2 = d[1] - c[1], k = x1 * y2 - x2 * y1, G = (sx * y2 - x2 * sy) / k, H = (x1 * sy - sx * y1) / k;
    return (u, v) => { const z = G * u + H * v + 1; return [((b[0] - a[0] + G * b[0]) * u + (d[0] - a[0] + H * d[0]) * v + a[0]) / z * w, ((b[1] - a[1] + G * b[1]) * u + (d[1] - a[1] + H * d[1]) * v + a[1]) / z * tall]; };
  };
  SG.lay = (g, pic, quad, w, tall) => {
    const at = solve(quad, w, tall), N = 12, pw = pic.width || pic.naturalWidth, ph = pic.height || pic.naturalHeight;
    for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) for (const up of [0, 1]) {
      const p = (up ? [[i + 1, j], [i + 1, j + 1], [i, j + 1]] : [[i, j], [i + 1, j], [i, j + 1]]).map(([x, y]) => [x / N, y / N]), s = p.map(([u, v]) => [u * pw, v * ph]), t = p.map(([u, v]) => at(u, v));
      const k = (s[1][0] - s[0][0]) * (s[2][1] - s[0][1]) - (s[2][0] - s[0][0]) * (s[1][1] - s[0][1]), m = [0, 1].map((n) => { const e = t[1][n] - t[0][n], f = t[2][n] - t[0][n], a = (e * (s[2][1] - s[0][1]) - f * (s[1][1] - s[0][1])) / k, b = (f * (s[1][0] - s[0][0]) - e * (s[2][0] - s[0][0])) / k; return [a, b, t[0][n] - a * s[0][0] - b * s[0][1]]; });
      const cx = (t[0][0] + t[1][0] + t[2][0]) / 3, cy = (t[0][1] + t[1][1] + t[2][1]) / 3, grow = (q) => { const l = Math.hypot(q[0] - cx, q[1] - cy) || 1; return [q[0] + ((q[0] - cx) / l) * 0.7, q[1] + ((q[1] - cy) / l) * 0.7]; };
      g.save(); g.beginPath(); t.map(grow).forEach((q, n) => (n ? g.lineTo(...q) : g.moveTo(...q))); g.closePath(); g.clip(); g.setTransform(m[0][0], m[1][0], m[0][1], m[1][1], m[0][2], m[1][2]); g.drawImage(pic, 0, 0); g.restore();
    }
  };

  /* ---------- 分鏡頁：這個機位拍得到的那幾塊，各寫什麼 ---------- */
  const says = (v) => (v.text ? `「${v.text.replace(/\s*\n\s*/g, "，")}」` : "你給的圖"), area = (b) => { const l = [0, 1].map((k) => b.quad.map((p) => Math.min(1, Math.max(0, p[k])))); return l.reduce((a, x) => a * (Math.max(...x) - Math.min(...x)), 1); };
  const set = (sid, key, v) => SD.edit("改背景上的字", (film) => { const x = film.scenes.find((q) => q.id === sid); x.signs = { ...(x.signs || {}), [key]: v }; if (!v) delete x.signs[key]; if (!Object.keys(x.signs).length) delete x.signs; });
  SG.pick = (s, c) => {
    const all = SG.on(s, c.cam || "A").map((b) => ({ ...b, v: SG.of(A.film, s, b.key) })).sort((a, b) => !!b.v - !!a.v || area(b) - area(a)), few = A.ui.signs ? all : all.filter((b, i) => i < 2 || b.v);
    return all.length > 0 && h("div", { class: "field wears", key: "signs" }, h("span", null, "背景上的字（整場）"), few.map((b) => h("div", { key: b.key, class: "row" },
      h("div", { class: "grow" }, h("div", null, b.key), h("div", { class: "sm " + (b.v ? "" : "dim") }, b.v ? (b.v.from ? `跟 ${b.v.from} 一樣，${says(b.v)}` : says(b.v)) : b.lit ? "留白" : "留白，這時候是關著的")),
      SD.btn(b.v ? "改" : "放字", () => SG.open(s, c, b.key), { title: "寫字，或放一張圖" }))),
    all.length > few.length && h("div", null, SD.btn(`還有 ${all.length - few.length} 塊`, () => SD.go({ signs: true }), { txt: true })),
    h("small", null, "拍好之後主機才貼上去，墊在人的後面。首尾幀上看不到，留白是正常的。"));
  };

  /* 小視窗：打字或給一張圖，底下是空景，先看擺在哪、多大 */
  let form = null;
  const show = () => requestAnimationFrame(() => {                                /* 排在 SD.draw 後面，同一格就畫好，不會閃 */
    const el = document.querySelector("dialog .signs canvas"), w = el && el.clientWidth * 2, tall = el && el.clientHeight * 2;
    if (w) { el.width = w; el.height = tall; SG.lay(el.getContext("2d"), SG.draw(form.b, form), form.b.quad, w, tall); }
  });
  const touch = (v) => { Object.assign(form, v); SD.draw(); show(); };
  const load = (blob) => new Promise((ok, no) => { const i = new Image(), u = URL.createObjectURL(blob); i.onload = () => { ok(i); setTimeout(() => URL.revokeObjectURL(u), 500); }; i.onerror = () => no(new Error("這張圖打不開，換一張")); i.src = u; });
  SG.open = (s, c, key) => {
    const b = SG.on(s, c.cam || "A").find((x) => x.key === key), was = SG.of(A.film, s, key) || {}, own = ((s.signs || {})[key] || {}).pic, before = SG.of(A.film, s, key, true), wide = A.film.ratio === "16:9";
    if (!b) return;
    form = { text: was.text || "", bg: was.text === undefined && b.screen ? "navy" : was.bg || "", image: null, b };
    if (was.pic && !was.text) SD.blob(was.pic).then(load).then((image) => touch({ image }), () => {});
    const save = async () => {
      if (!form.image && !form.text.trim()) return SD.say("還沒打字，也還沒選圖。要留白就按「留白」。");
      const pic = await new Promise((ok) => SG.draw(b, form).toBlob(ok, "image/png")), id = await SD.addPicture(SD.full(A.film.id, s.id), pic, { kind: "sign", name: key });
      set(s.id, key, form.image ? { pic: id } : { text: form.text.trim(), ...(form.bg ? { bg: form.bg } : {}), pic: id }); SD.shut();
    };
    SD.ask(() => [h("h2", null, key + "放什麼"), h("div", { class: "signs" + (wide ? " wide" : "") },
      h("div", { class: "stage" }, SD.pic(SD.gray({ ...SD.block(A.film, s, s.cuts.indexOf(c), "first"), people: [] }, 540), { alt: SD.camName(c, s) }), h("canvas", { "aria-label": key + "擺上去的樣子" })),
      h("div", { class: "col" }, form.image ? h("p", null, "用你給的圖，會裁成這一塊的形狀。") : [SD.field("字", SD.text(form.text, (text) => touch({ text }), { area: 3, place: /時鐘/.test(key) ? "例：8:45，指針就指那裡" : b.screen ? "例：晚間新聞" : "例：請抽號碼牌" }), "可以換行，字的大小自己會配。"),
        !/時鐘/.test(key) && SD.field("底色", SD.pickOne(form.bg, GROUND.slice(1).map(([k, label]) => ({ key: k, label })), (bg) => touch({ bg }), { none: glows(b) ? "亮著的白" : GROUND[0][1] }))],
        h("div", { class: "row wrap" }, SD.btn(form.image ? "換一張圖" : "改放一張圖", () => SD.file("image/*", false, ([f]) => SD.guard(load(f).then((image) => touch({ image })))), { icon: "upload" }), form.image && SD.btn("改成打字", () => touch({ image: null }), { txt: true })),
        !b.lit && h("p", { class: "sm" }, "這場的燈光下它是關著的。放了東西，它就會亮起來。"),
        h("p", { class: "sm dim" }, `這場的每個機位都會貼。後面同一個地方的場，沒另外設就跟這場一樣。`))),
    h("div", { class: "acts" }, (own || before) && SD.btn("留白", () => { set(s.id, key, before ? { pic: "" } : null); SD.shut(); }), SD.btn("不要", SD.shut), SD.btn("好", () => SD.guard(save()), { pri: true }))]);
    show();
  };
})();

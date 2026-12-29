#!/usr/bin/env node
/* 量介面：對齊、間距、圓角、字級、重複的字、框框。只量不改，量出來的每一條都附位置和建議。
   用法：node measure.js <網址或資料夾> [--size 1440x860,390x780] [--view "名稱::要先執行的 JS"]... [--root "選擇器"] [--dark] [--json]
   例：node measure.js . --view "佇列::document.querySelector('.nav button[title=佇列]').click()"
   需要 playwright。資料夾會自己開一個只給本機看的小網站。 */
const { chromium } = require("playwright");
const http = require("http"), fs = require("fs"), path = require("path");
const args = process.argv.slice(2), opt = { sizes: ["1440x860", "390x780"], views: [], root: "body", dark: false, json: false, scale: [0, 1, 2, 3, 4, 6, 8, 12, 16, 20, 24, 32, 40, 48] };
let target = null;
for (let i = 0; i < args.length; i++) {
  const a = args[i];
  if (a === "--size") opt.sizes = args[++i].split(","); else if (a === "--view") { const [n, ...js] = args[++i].split("::"); opt.views.push([n, js.join("::")]); }
  else if (a === "--root") opt.root = args[++i]; else if (a === "--dark") opt.dark = true; else if (a === "--json") opt.json = true; else target = a;
}
if (!target) { console.log(fs.readFileSync(__filename, "utf8").split("*/")[0].replace(/^[\s\S]*?\/\*/, "").trim()); process.exit(2); }
if (!opt.views.length) opt.views = [["畫面", ""]];

const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".mp4": "video/mp4", ".mp3": "audio/mpeg", ".json": "application/json" };
const serve = (dir) => new Promise((ok) => {
  const s = http.createServer((q, r) => {
    const f = path.join(dir, path.normalize(decodeURIComponent(q.url.split("?")[0])).replace(/\/$/, "/index.html"));
    if (!f.startsWith(dir)) { r.writeHead(403); return r.end(); }
    fs.readFile(f, (e, b) => { if (e) { r.writeHead(404); return r.end(); } r.writeHead(200, { "Content-Type": TYPES[path.extname(f)] || "application/octet-stream" }); r.end(b); });
  }).listen(0, "127.0.0.1", () => ok(s));
});

/* ---------- 在網頁裡面量 ---------- */
const probe = ({ rootSel, scale }) => {
  const root = document.querySelector(rootSel) || document.body, H = innerHeight, W = innerWidth, near = (a, b) => Math.abs(a - b);
  const shown = (el) => { for (let e = el; e && e !== document.documentElement; e = e.parentElement) { const s = getComputedStyle(e); if (s.display === "none" || s.visibility === "hidden" || +s.opacity < 0.05) return false; } const r = el.getBoundingClientRect(); return r.width > 0.5 && r.height > 0.5 && r.bottom > 0 && r.top < H && r.right > 0 && r.left < W; };
  const r1 = (n) => Math.round(n * 10) / 10;
  const say = (el) => { const t = (el.textContent || "").trim().replace(/\s+/g, " ").slice(0, 16); return (el.tagName || "").toLowerCase() + (el.className && typeof el.className === "string" ? "." + el.className.trim().split(/\s+/)[0] : "") + (t ? `「${t}」` : ""); };
  const hit = (el, r) => { const x = Math.min(W - 1, Math.max(0, r.left + 1)), y = Math.min(H - 1, Math.max(0, r.top + r.height / 2)), e = document.elementFromPoint(x, y); return !e || el.contains(e) || e.contains(el); };

  const texts = [];
  const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  while (walk.nextNode()) {
    const n = walk.currentNode, el = n.parentElement;
    if (!n.data.trim() || !el || el.closest("option,script,style,textarea,svg") || !shown(el)) continue;
    const g = document.createRange(); g.selectNodeContents(n); const r = [...g.getClientRects()].find((x) => x.width > 0.5); if (!r || r.top > H || r.left > W || !hit(el, r)) continue;
    const s = getComputedStyle(el), fs = parseFloat(s.fontSize);
    texts.push({ el, r, fs, w: +s.fontWeight, c: s.color, t: n.data.trim(), mid: r.top + r.height / 2, base: r.top + r.height / 2 + fs * 0.35 });
  }
  /* 是不是一行的開頭：左邊沒有別的字；照資料擺位置的（時間軸、圖表）不算對齊線 */
  const starts = (t) => {
    if (["center", "right", "end"].includes(getComputedStyle(t.el).textAlign)) return false;
    for (let e = t.el; e && e !== root; e = e.parentElement) {
      const s = getComputedStyle(e), p = e.parentElement; if (s.position === "absolute" || s.position === "fixed" || e.closest("svg")) return false;
      if (!p) return true; const ps = getComputedStyle(p), before = [...p.childNodes].slice(0, [...p.childNodes].indexOf(e)).filter((n) => (n.nodeType === 3 ? n.data.trim() : n.nodeType === 1 && shown(n)));
      if (ps.display.includes("flex") && !ps.flexDirection.startsWith("column") && before.length && before.some((n) => n.nodeType === 1 && n.getBoundingClientRect().bottom > t.r.top + 2 && n.getBoundingClientRect().right <= t.r.left + 1)) return false;
      if (s.display.startsWith("inline") && !ps.display.includes("grid") && !ps.display.includes("flex")) { const g = document.createRange(); for (const n of before) { g.selectNode(n); if ([...g.getClientRects()].some((r) => r.width > 0 && r.right <= t.r.left + 1 && r.bottom > t.r.top + 2 && r.top < t.r.bottom - 2)) return false; } }
      if (["TD", "TH", "LI", "TR"].includes(e.tagName) || e.closest("button") === e) return true;
    }
    return true;
  };
  const regionOf = (el) => el.closest("nav,aside,header,footer,dialog,[role=dialog],main,[data-region]") || root;
  const out = { edges: [], rows: [], heads: [], gaps: {}, radius: [], type: {}, same: [], small: [], box: {} };

  /* 1 左邊線：差一點點沒對齊 */
  const byRegion = new Map();
  for (const t of texts) { const k = regionOf(t.el); if (!byRegion.has(k)) byRegion.set(k, []); byRegion.get(k).push(t); }
  for (const [reg, list] of byRegion) {
    const lines = new Map();
    for (const t of list) { if (t.el.closest("button,[role=tab]") && !t.el.closest("nav") || !starts(t)) continue; const x = Math.round(t.r.left * 2) / 2; if (!lines.has(x)) lines.set(x, []); lines.get(x).push(t); }
    const xs = [...lines.keys()].sort((a, b) => a - b); out.lines = (out.lines || 0) + xs.length;
    for (let i = 0; i + 1 < xs.length; i++) { const d = xs[i + 1] - xs[i]; if (d >= 0.75 && d <= 3.5) out.edges.push({ where: say(reg).split("「")[0], d: r1(d), a: say(lines.get(xs[i])[0].el), b: say(lines.get(xs[i + 1])[0].el), x: xs[i] }); }
  }
  /* 2 同一列：字的高低差一點點 */
  const rowsSeen = new Set();
  const rowBoxes = [...root.querySelectorAll("tr,li,div,header,label,h1,h2,h3,p,figcaption")].filter((e) => { const s = getComputedStyle(e); return (e.tagName === "TR" || (s.display.includes("flex") && !s.flexDirection.startsWith("column"))) && shown(e); });
  for (const row of rowBoxes) {
    const cells = [...row.children].filter(shown).map((c) => texts.find((t) => c.contains(t.el) || c === t.el)).filter(Boolean);
    for (let i = 1; i < cells.length; i++) {
      const a = cells[0], b = cells[i], dm = near(a.mid, b.mid), db = near(a.base, b.base);
      if (dm > 0.9 && db > 0.9 && Math.min(dm, db) < 5) { const key = say(row).split("「")[0] + "|" + r1(b.mid - a.mid) + "|" + i; if (rowsSeen.has(key)) continue; rowsSeen.add(key); out.rows.push({ d: r1(b.mid - a.mid), a: say(a.el), b: say(b.el) }); }
    }
  }
  /* 只用來隔開的空盒子（沒有字、沒有線、沒有底色）不算內容，跳過去 */
  const blank = (e) => { const s = getComputedStyle(e); return !e.textContent.trim() && !e.querySelector("img,svg,video,input,canvas") && !["IMG", "INPUT", "VIDEO", "CANVAS"].includes(e.tagName) && parseFloat(s.borderTopWidth) + parseFloat(s.borderBottomWidth) === 0 && /, 0\)$|transparent/.test(s.backgroundColor); };
  const above = (e) => { let u = e.previousElementSibling; while (u && blank(u)) u = u.previousElementSibling; return u; };
  /* 3 小標題要貼近自己的內容，離上一組遠一點 */
  for (const h of root.querySelectorAll("h1,h2,h3,h4,legend,.field > span")) {
    if (!shown(h) || h.closest("table")) continue;
    let box = h; while (box.parentElement && box.parentElement !== root && box.parentElement.firstElementChild === box && box.parentElement.getBoundingClientRect().height < H * 0.5) box = box.parentElement;
    const g = document.createRange(); g.selectNodeContents([...h.childNodes].find((n) => n.nodeType === 3) || h);
    const r = g.getBoundingClientRect(), up = above(box), dn = h.nextElementSibling || (h.parentElement && h.parentElement.nextElementSibling);
    if (!up || !dn || !shown(up) || !shown(dn)) continue;
    const before = r.top - up.getBoundingClientRect().bottom, after = dn.getBoundingClientRect().top - r.bottom;
    if (before >= 0 && after >= 0 && dn.getBoundingClientRect().left < r.right + 40 && before < Math.max(after * 1.6, after + 3)) out.heads.push({ h: say(h), before: r1(before), after: r1(after) });
  }
  /* 4 直向間距有哪幾種 */
  for (const e of root.querySelectorAll("*")) {
    const s = getComputedStyle(e); if (!(s.display.includes("grid") || (s.display.includes("flex") && s.flexDirection === "column") || s.display === "block") || e.closest("svg,table,select")) continue;
    const kids = [...e.children].filter((k) => shown(k) && !["absolute", "fixed"].includes(getComputedStyle(k).position)); if (kids.length < 2) continue;
    for (let i = 1; i < kids.length; i++) { const a = kids[i - 1].getBoundingClientRect(), b = kids[i].getBoundingClientRect(), g = r1(b.top - a.bottom); if (g < 0 || g > 60 || b.left > a.right) continue; const k = String(Math.round(g)); (out.gaps[k] = out.gaps[k] || { n: 0, eg: say(kids[i]) }).n++; }
  }
  /* 5 圓角：裡層 = 外層 − 中間的距離 */
  for (const e of root.querySelectorAll("*")) {
    if (!shown(e)) continue; const s = getComputedStyle(e), r = parseFloat(s.borderTopLeftRadius); if (!r || s.borderTopLeftRadius.includes("%")) continue;
    for (let p = e.parentElement; p && p !== root; p = p.parentElement) { const q = parseFloat(getComputedStyle(p).borderTopLeftRadius); if (!q) continue; const a = e.getBoundingClientRect(), b = p.getBoundingClientRect(), d = Math.min(a.left - b.left, a.top - b.top); if (d >= 0 && d < q && r > q - d + 1) out.radius.push({ in: say(e), r, out: say(p), q, d: r1(d) }); break; }
  }
  /* 6 字級、粗細、深淺各用了幾種 */
  const tally = (f) => { const m = {}; for (const t of texts) { const k = f(t); m[k] = (m[k] || 0) + t.t.length; } return Object.fromEntries(Object.entries(m).sort((a, b) => b[1] - a[1])); };
  out.type = { size: tally((t) => t.fs), weight: tally((t) => t.w), color: tally((t) => t.c) };
  /* 7 表格或清單裡，每一列都一樣的字 */
  for (const tb of root.querySelectorAll("tbody,ul,ol")) {
    const rows = [...tb.children].filter(shown); if (rows.length < 3) continue; const count = {};
    for (const r of rows) for (const t of new Set(texts.filter((t) => r.contains(t.el)).map((t) => t.t))) count[t] = (count[t] || 0) + 1;
    for (const [t, n] of Object.entries(count)) if (n === rows.length && t.length > 1) out.same.push({ t: t.slice(0, 20), n, where: say(tb).split("「")[0] });
  }
  /* 8 框框：有三邊以上框線的東西有幾個、最深包幾層 */
  let boxes = 0, deep = 0;
  const lined = (e) => { const s = getComputedStyle(e); return ["Top", "Right", "Bottom", "Left"].filter((k) => parseFloat(s["border" + k + "Width"]) > 0 && s["border" + k + "Style"] !== "none" && !/, 0\)$|transparent/.test(s["border" + k + "Color"])).length >= 3; };
  for (const e of root.querySelectorAll("*")) { if (!shown(e) || !lined(e) || e.closest("svg")) continue; boxes++; let d = 1; for (let p = e.parentElement; p && p !== root; p = p.parentElement) if (lined(p)) d++; deep = Math.max(deep, d); }
  out.box = { n: boxes, deep };
  /* 9 手指點不準的：觸控裝置上，高和寬都算進點得到的範圍 */
  if (navigator.maxTouchPoints > 0) for (const e of root.querySelectorAll("button,select,input,a[href],[role=button]")) { if (!shown(e) || e.type === "range") continue; const b = (e.closest("label") || e).getBoundingClientRect(); if (Math.min(b.width, b.height) < 36) out.small.push({ w: Math.round(b.width), h: Math.round(b.height), t: say(e) + (e.title ? `［${e.title}］` : "") }); }
  out.offScale = Object.keys(out.gaps).filter((g) => !scale.includes(+g)).map((g) => ({ g: +g, ...out.gaps[g] }));
  out.wide = document.documentElement.scrollWidth - W;
  return out;
};

(async () => {
  let site = null, url = target;
  if (!/^https?:/.test(target)) { site = await serve(path.resolve(target)); url = `http://127.0.0.1:${site.address().port}/`; }
  const b = await chromium.launch(), all = [];
  await Promise.all(opt.sizes.map(async (size) => {
    const [w, h] = size.split("x").map(Number), phone = w < 720;
    const c = await b.newContext({ viewport: { width: w, height: h }, hasTouch: phone, isMobile: phone, colorScheme: opt.dark ? "dark" : "light", locale: "zh-TW" }), p = await c.newPage();
    await p.goto(url); await p.waitForLoadState("load"); await p.waitForTimeout(900);
    for (const [name, js] of opt.views) { if (js) await p.evaluate(js); await p.waitForTimeout(700); all.push({ size, name, ...(await p.evaluate(probe, { rootSel: opt.root, scale: opt.scale })) }); }
    await c.close();
  }));
  await b.close(); if (site) site.close();
  if (opt.json) { console.log(JSON.stringify(all)); return; }
  let total = 0;
  for (const v of all) {
    const bad = v.edges.length + v.rows.length + v.heads.length + v.radius.length + v.same.length + v.offScale.length + (v.small.length ? 1 : 0); total += bad;
    console.log(`\n== ${v.name}　${v.size}　${bad ? bad + " 條要看" : "沒有問題"}${v.wide > 0 ? `　整頁超寬 ${v.wide}px` : ""}`);
    for (const x of v.edges.slice(0, 6)) console.log(`  左邊差 ${x.d}px：${x.a} 和 ${x.b}（${x.where}，x=${x.x}）`);
    for (const x of v.rows.slice(0, 6)) console.log(`  同一列高低差 ${x.d}px：${x.a} 和 ${x.b}`);
    for (const x of v.heads.slice(0, 6)) console.log(`  小標題離上面 ${x.before}、離自己的內容 ${x.after}：${x.h}　上面要至少是下面的 1.6 倍`);
    for (const x of v.radius.slice(0, 4)) console.log(`  圓角包錯：${x.in} 圓角 ${x.r}，外層 ${x.out} 圓角 ${x.q}、隔 ${x.d}`);
    for (const x of v.same.slice(0, 6)) console.log(`  ${x.n} 列都寫「${x.t}」，拿掉或移到表頭（${x.where}）`);
    if (v.offScale.length) console.log("  不在尺度上的間距：" + v.offScale.map((x) => `${x.g}px×${x.n}（${x.eg}）`).slice(0, 7).join("、"));
    if (v.small.length) console.log(`  手指不好點的 ${v.small.length} 個：` + v.small.slice(0, 5).map((x) => `${x.t} ${x.w}×${x.h}`).join("、"));
    const n = (o) => Object.keys(o).length;
    console.log(`  左邊線 ${v.lines} 條　字級 ${n(v.type.size)} 種（${Object.keys(v.type.size).join("、")}）　粗細 ${n(v.type.weight)} 種　顏色 ${n(v.type.color)} 種　有框的東西 ${v.box.n} 個，最深 ${v.box.deep} 層`);
  }
  console.log(`\n合計 ${total} 條。尺度：${opt.scale.join("、")}`);
})().catch((e) => { console.error(e); process.exit(1); });

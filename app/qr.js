/* 把一段網址變成手機掃得到的方塊碼。自己算，不找外面的服務幫忙：網址裡有鑰匙，不能送出去。
   照 QR Code 標準：位元組模式、M 級容錯、版本 1～9（最多 180 個字）。tests/qr.js 會用別人的讀碼程式讀回來對。 */
(() => {
  const SD = window.SD = window.SD || {};
  /* 每個版本：[每塊的修正碼長度, 各塊的資料長度…]、對齊點的位置 */
  const SIZE = [null, [10, 16], [16, 28], [26, 44], [18, 32, 32], [24, 43, 43], [16, 27, 27, 27, 27], [18, 31, 31, 31, 31], [22, 38, 38, 39, 39], [22, 36, 36, 36, 37, 37]];
  const SPOT = [null, [], [6, 18], [6, 22], [6, 26], [6, 30], [6, 34], [6, 22, 38], [6, 24, 42], [6, 26, 46]];
  const EXP = [], LOG = []; for (let i = 0, x = 1; i < 255; i++) { EXP[i] = x; LOG[x] = i; x = x << 1 ^ (x > 127 ? 0x11d : 0); }
  const mul = (a, b) => a && b ? EXP[(LOG[a] + LOG[b]) % 255] : 0;
  /* 修正碼：資料被遮住一部分也讀得回來 */
  const fix = (data, n) => {
    let g = [1]; for (let i = 0; i < n; i++) { const h = g.concat(0); g.forEach((c, k) => { h[k + 1] ^= mul(c, EXP[i]); }); g = h; }
    const r = data.concat(Array(n).fill(0)); for (let i = 0; i < data.length; i++) { const c = r[i]; if (c) g.forEach((v, k) => { r[i + k] ^= mul(v, c); }); }
    return r.slice(data.length);
  };
  const code = (v, poly, n) => { let r = v << n; const top = 32 - Math.clz32(poly); while (32 - Math.clz32(r) >= top) r ^= poly << (32 - Math.clz32(r) - top); return v << n | r; };
  const MASK = [(y, x) => (y + x) % 2, (y) => y % 2, (y, x) => x % 3, (y, x) => (y + x) % 3, (y, x) => ((y >> 1) + (x / 3 | 0)) % 2, (y, x) => y * x % 2 + y * x % 3, (y, x) => (y * x % 2 + y * x % 3) % 2, (y, x) => ((y + x) % 2 + y * x % 3) % 2];

  SD.qr = (text) => {
    const bytes = [...new TextEncoder().encode(text)], v = SIZE.findIndex((s, i) => i && s.slice(1).reduce((a, b) => a + b, 0) >= bytes.length + 2);
    if (v < 1) throw new Error("網址太長，做不成方塊碼");
    const [ecc, ...blocks] = SIZE[v], room = blocks.reduce((a, b) => a + b, 0), n = 17 + 4 * v;
    /* 0100 是位元組模式，接著長度、內容、結尾，再用固定的兩個數補滿 */
    let bits = "0100" + bytes.length.toString(2).padStart(8, "0") + bytes.map((b) => b.toString(2).padStart(8, "0")).join("") + "0000"; bits = bits.slice(0, room * 8);
    const data = bits.match(/.{1,8}/g).map((b) => parseInt(b.padEnd(8, "0"), 2)); for (let p = 236; data.length < room; p ^= 253) data.push(p);
    let at = 0; const parts = blocks.map((s) => data.slice(at, at += s)), extra = parts.map((d) => fix(d, ecc)), all = [];
    for (let i = 0; i < Math.max(...blocks); i++) for (const d of parts) if (i < d.length) all.push(d[i]);
    for (let i = 0; i < ecc; i++) for (const d of extra) all.push(d[i]);

    const grid = Array.from({ length: n }, () => Array(n).fill(null)), put = (y, x, b) => { if (y >= 0 && x >= 0 && y < n && x < n) grid[y][x] = b ? 1 : 0; };
    for (const [y, x] of [[3, 3], [3, n - 4], [n - 4, 3]]) for (let a = -4; a <= 4; a++) for (let b = -4; b <= 4; b++) { const d = Math.max(Math.abs(a), Math.abs(b)); put(y + a, x + b, d !== 2 && d !== 4); }
    for (let i = 8; i < n - 8; i++) { put(6, i, i % 2 === 0); put(i, 6, i % 2 === 0); }
    for (const y of SPOT[v]) for (const x of SPOT[v]) if (grid[y][x] === null || y === 6 !== (x === 6)) { if (y === 6 && (x === 6 || x === n - 7) || x === 6 && y === n - 7) continue; for (let a = -2; a <= 2; a++) for (let b = -2; b <= 2; b++) put(y + a, x + b, Math.max(Math.abs(a), Math.abs(b)) !== 1); }
    put(n - 8, 8, 1);
    const note = (m) => { const f = code(m, 0x537, 10) ^ 0x5412, on = (i) => f >> i & 1; /* M 級的代號是 00，所以只剩遮罩編號 */
      for (let i = 0; i < 6; i++) put(i, 8, on(i));
      put(7, 8, on(6)); put(8, 8, on(7)); put(8, 7, on(8)); for (let i = 9; i < 15; i++) put(8, 14 - i, on(i));
      for (let i = 0; i < 8; i++) put(8, n - 1 - i, on(i)); for (let i = 8; i < 15; i++) put(n - 15 + i, 8, on(i)); };
    note(0);
    if (v > 6) { const f = code(v, 0x1f25, 12); for (let i = 0; i < 18; i++) { put(i / 3 | 0, n - 11 + i % 3, f >> i & 1); put(n - 11 + i % 3, i / 3 | 0, f >> i & 1); } }
    const free = grid.map((r) => r.map((c) => c === null)), flow = all.flatMap((b) => [7, 6, 5, 4, 3, 2, 1, 0].map((i) => b >> i & 1)); let k = 0;
    for (let x = n - 1, up = true; x > 0; x -= 2, up = !up) { if (x === 6) x--; for (let i = 0; i < n; i++) for (const c of [x, x - 1]) { const y = up ? n - 1 - i : i; if (free[y][c]) grid[y][c] = flow[k++] || 0; } }
    /* 八種遮罩各試一次，挑黑白最均勻的，相機比較好讀 */
    const cost = (g) => { let s = 0, dark = 0; const T = g[0].map((_, x) => g.map((r) => r[x]));
      for (const m of [g, T]) for (const r of m) { const t = r.join(""); for (const w of t.match(/0{5,}|1{5,}/g) || []) s += w.length - 2; s += 40 * ((t.match(/(?=10111010000)/g) || []).length + (t.match(/(?=00001011101)/g) || []).length); }
      for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { dark += g[y][x]; if (y && x && g[y][x] === g[y - 1][x] && g[y][x] === g[y][x - 1] && g[y][x] === g[y - 1][x - 1]) s += 3; }
      return s + 10 * Math.floor(Math.abs(dark * 100 / n / n - 50) / 5); };
    let best = null; const raw = grid.map((r) => [...r]);
    MASK.forEach((f, m) => { raw.forEach((r, y) => r.forEach((c, x) => { grid[y][x] = free[y][x] ? c ^ (f(y, x) ? 0 : 1) : c; })); note(m); const s = cost(grid); if (!best || s < best.s) best = { s, g: grid.map((r) => [...r]) }; });
    return best.g;
  };
  /* 畫出來。四邊要留白，而且一定是白底黑格，深色畫面也一樣，不然相機讀不到 */
  SD.qrArt = (text, unit) => { const g = SD.qr(text), n = g.length + 8, size = n * unit, d = g.flatMap((r, y) => r.map((c, x) => c ? `M${x + 4} ${y + 4}h1v1h-1z` : "")).join(""); return SD.h("svg", { viewBox: `0 0 ${n} ${n}`, width: size, height: size, role: "img", "aria-label": "用手機相機掃的方塊碼", "shape-rendering": "crispEdges" }, SD.h("rect", { width: n, height: n, fill: "#fff" }), SD.h("path", { d, fill: "#000" })); };
})();

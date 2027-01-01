/* 很多間房連在一起的場景：把 specs/sets.js 的尺寸表展開成一塊一塊的灰模。
   人形和畫圖的核心用 previz.js 的，這裡只管房間、牆、門窗、重複的家具，還有機位看不看得到人。
   攝影棚（specs/studio.js）照舊走 previz.js，不經過這裡。 */
(() => {
  const SD = window.SD, PV = SD.PV, D = Math.PI / 180;
  const ST = (SD.ST = {});
  const both = (v, light) => (v && typeof v === "object" && !Array.isArray(v) ? v[light] : v);
  ST.LIGHTS = ["L1", "L2", "L3"];
  ST.all = () => window.SD_SETS.sets;
  ST.find = (id) => ST.all().find((s) => s.id === id);

  /* ---------- 姿勢：previz.js 沒有的，這幾個場景才用得到 ---------- */
  const P0 = { sit: 0, lean: 2, side: 0, twist: 0, hy: 0, hp: 0, lh: [0.118, 0.04, 0.47], rh: [0.118, 0.04, 0.47], step: 0, lift: 0, desk: 0, top: 1, mouth: 0 };
  ST.POSE = {
    write_board: { label: "寫黑板", lean: 1, hp: -4, rh: [0.09, 0.25, 0.98] },
    lean_rail: { label: "手靠著欄杆往外看", lean: 12, hp: 4, lh: [0.13, 0.2, 0.71], rh: [0.13, 0.2, 0.71] },
    rail_look: { label: "靠著欄杆，轉頭看旁邊的人", lean: 9, hp: 2, hy: 48, twist: 12, lh: [0.13, 0.19, 0.71], rh: [0.13, 0.19, 0.71] },
    back_rail: { label: "背靠著欄杆", lean: -5, lh: [0.19, -0.1, 0.65], rh: [0.19, -0.1, 0.65] },
    wash: { label: "洗手", lean: 20, hp: 22, lh: [0.05, 0.27, 0.53], rh: [0.04, 0.28, 0.54] },
    press: { label: "按機器", lean: 5, hp: 16, lh: [0.13, 0.05, 0.46], rh: [0.05, 0.27, 0.64] },
    counter: { label: "手放在櫃檯上", lean: 6, hp: 3, lh: [0.12, 0.23, 0.655], rh: [0.1, 0.24, 0.655] },
    hold_box: { label: "搬箱子", lean: -3, lh: [0.12, 0.22, 0.57], rh: [0.12, 0.22, 0.57] },
    reach_up: { label: "拿高處的東西", lean: 0, hp: -22, lh: [0.09, 0.2, 1.06], rh: [0.1, 0.22, 1.08] },
    scan: { label: "刷條碼", lean: 7, hp: 18, lh: [0.1, 0.21, 0.61], rh: [0.07, 0.2, 0.7] },
    pour: { label: "倒牛奶、拉花", lean: 8, hp: 24, lh: [0.05, 0.2, 0.63], rh: [0.07, 0.19, 0.7] },
    db_hang: { label: "兩手提著啞鈴", lh: [0.17, 0.03, 0.44], rh: [0.17, 0.03, 0.44] },
    db_curl: { label: "舉啞鈴（彎手臂）", lean: 1, lh: [0.16, 0.03, 0.45], rh: [0.15, 0.15, 0.72] },
    bar_back: { label: "把槓鈴扛在肩上", lean: 5, lh: [0.26, -0.03, 0.83], rh: [0.26, -0.03, 0.83] },
    bar_grip: { label: "兩手握著架上的槓", lean: 9, hp: 12, lh: [0.21, 0.24, 0.79], rh: [0.21, 0.24, 0.79] },
    sit_type: { label: "用電腦", sit: 1, lean: 4, hp: 6, lh: [0.08, 0.38, 0], rh: [0.08, 0.38, 0], desk: 1 },
    sit_hands: { label: "坐著，手放桌上", sit: 1, lean: 6, lh: [0.13, 0.36, 0], rh: [0.11, 0.37, 0], desk: 1 },
    sit_desk_l: { label: "坐著，手放桌上，頭轉向自己的左邊", sit: 1, lean: 6, hy: 42, twist: 8, lh: [0.13, 0.36, 0], rh: [0.11, 0.37, 0], desk: 1 },
    sit_desk_r: { label: "坐著，手放桌上，頭轉向自己的右邊", sit: 1, lean: 6, hy: -42, twist: -8, lh: [0.13, 0.36, 0], rh: [0.11, 0.37, 0], desk: 1 },
    sit_nap: { label: "趴在桌上", sit: 1, lean: 46, hp: 30, lh: [0.1, 0.42, 0], rh: [0.1, 0.42, 0], desk: 1 },
    sit_cup: { label: "兩手捧著杯子", sit: 1, lean: 7, lh: [0.04, 0.3, 0.05], rh: [0.045, 0.3, 0.05], desk: 1 },
    sit_press: { label: "坐著往上推啞鈴", sit: 1, lean: -3, lh: [0.21, 0.03, 0.8], rh: [0.21, 0.03, 0.8] },
    sit_curl: { label: "坐著舉啞鈴（彎手臂）", sit: 1, lean: 8, hp: 8, lh: [0.16, 0.06, 0.24], rh: [0.13, 0.17, 0.5] },
    sit_rest: { label: "坐著喘氣，手撐膝蓋", sit: 1, lean: 24, hp: 8, lh: [0.11, 0.21, 0.29], rh: [0.11, 0.21, 0.29] },
    sit_head: { label: "坐著低頭", sit: 1, lean: 14, hp: 32, lh: [0.1, 0.2, 0.35], rh: [0.1, 0.2, 0.35] },
    sit_turn: { label: "坐著轉頭往後講話", sit: 1, lean: 4, twist: 26, hy: 40, lh: [0.1, 0.2, 0.35], rh: [0.1, 0.2, 0.35] }
  };
  for (const k in ST.POSE) ST.POSE[k] = { ...P0, ...ST.POSE[k], key: k };
  PV.both(ST.POSE, ["counter"]);
  ST.poseOf = (key) => ST.POSE[key] || PV.POSE[key] || PV.POSE.stand;
  /* 這個站位做得出來的姿勢。有桌面才有「手放桌上」那幾種，站在櫃檯、欄杆、機器前面才有那幾種 */
  const FREE = ["stand", "stand_talk", "lean_in", "look_l", "look_r", "stand_phone", "phone_up", "walk", "arms", "phone_ear", "bow", "hands_up", "hold_box", "reach_up", "drink", "wave", "carry", "stand_paper", "stand_down", "eat", "reach", "hold", "cover", "wipe", "mic", "belly", "fwd", "slam", "slap"];
  const SIT = ["sit", "sit_phone", "sit_phone_up", "sit_back", "sit_turn", "sit_rest", "sit_look_l", "sit_look_r", "sit_head", "sit_eat", "sit_drink", "sit_reach", "sit_hold", "sit_cover", "sit_wipe", "sit_mic", "sit_belly", "sit_fwd", "sit_wave", "sit_arms"], DESK = ["sit_hands", "sit_write", "sit_type", "sit_cup", "sit_chin", "sit_call", "sit_nap", "sit_desk_l", "sit_desk_r", "sit_down", "sit_sip"];
  ST.posesAt = (m) => [...(m.does || []), ...(m.sit ? [...(m.top ? DESK : []), ...SIT] : []), ...FREE].flatMap((k, i, l) => (l.indexOf(k) === i ? [k] : [])).flatMap((k, i, l) => (i < l.length - 1 ? [k] : [k, ...l.flatMap((x) => [x + "_l", x + "_r"]).filter((x) => (ST.POSE[x] || PV.POSE[x] || {}).of)])).map(ST.poseOf);

  /* ---------- 把表展開 ---------- */
  /* 擺得歪一點：照號碼算，不是真的亂數，網頁和 Blender 才會歪得一樣 */
  const off = (k, j) => ((k * k * 379 + k * 1187 + j * 761 + 113) % 1999) / 999.5 - 1;
  const place = (b, at, turn, more) => {
    const c = Math.cos(turn * D), s = Math.sin(turn * D), [x, y, z] = b.at;
    return { ...b, ...more, at: [at[0] + x * c - y * s, at[1] + x * s + y * c, (at[2] || 0) + z], turn: (b.turn || 0) + turn };
  };
  /* 牆：先照洞切成一段一段，剩下實心的才是牆。再把窗框、門板裝上去 */
  const wall = (w, id) => {
    const flat = Array.isArray(w.x), [a, b] = flat ? w.x : w.y, line = flat ? w.y : w.x, base = w.z || 0, top = base + w.h, out = [], holes = w.holes || [];
    const more = { name: w.name, of: id, wall: true, ...(w.hide ? { hide: w.hide } : {}), ...(w.only ? { only: w.only } : {}) };
    const slab = (u0, u1, z0, z1, t, tone, extra, shift = 0) => {
      if (u1 - u0 < 1e-3 || z1 - z0 < 1e-3) return;
      const u = (u0 + u1) / 2, z = (z0 + z1) / 2;
      out.push({ ...more, at: flat ? [u, line + shift, z] : [line + shift, u, z], size: flat ? [u1 - u0, t, z1 - z0] : [t, u1 - u0, z1 - z0], tone, ...extra });
    };
    const cut = [...new Set([a, b, ...holes.flatMap((h) => h.span)])].filter((u) => u >= a - 1e-6 && u <= b + 1e-6).sort((p, q) => p - q);
    for (let i = 0; i + 1 < cut.length; i++) {
      let z = base;
      for (const [lo, hi] of holes.filter((h) => h.span[0] <= cut[i] + 1e-6 && h.span[1] >= cut[i + 1] - 1e-6).map((h) => h.z).sort((p, q) => p[0] - q[0])) { slab(cut[i], cut[i + 1], z, lo, w.t, w.tone); z = Math.max(z, hi); }
      slab(cut[i], cut[i + 1], z, top, w.t, w.tone);
    }
    holes.forEach((h, n) => {
      const [u0, u1] = h.span, [z0, z1] = h.z, f = h.frame === undefined ? 0.045 : h.frame, tone = h.tone === undefined ? 0.8 : h.tone, part = { name: h.name || (h.leaf ? "門框" : "窗框"), of: id + "h" + n, wall: false, trim: true };
      if (z0 < 0.02) slab(u0, u1, base - 0.03, base + 0.003, w.t + 0.02, 0.4, { ...part, name: "門檻" });
      if (f) { slab(u0, u0 + f, z0, z1, w.t + 0.02, tone, part); slab(u1 - f, u1, z0, z1, w.t + 0.02, tone, part); slab(u0, u1, z1 - f, z1, w.t + 0.02, tone, part); if (z0 > 0.02) slab(u0, u1, z0, z0 + f, w.t + 0.02, tone, part); }
      for (let i = 1; i < (h.panes || 1); i++) { const u = u0 + ((u1 - u0) * i) / h.panes; slab(u - 0.022, u + 0.022, z0, z1, 0.05, tone, part); }
      for (const z of h.bars || []) slab(u0, u1, z - 0.022, z + 0.022, 0.05, tone, part);
      if (h.glass && !h.leaf && !h.clean) for (const z of [1.02, 1.12]) if (z > z0 && z < z1) slab(u0, u1, z - 0.012, z + 0.012, 0.014, 0.9, { ...part, name: "玻璃上的防撞條", see: true });
      if (h.fill !== undefined) for (const l of ST.LIGHTS) slab(u0, u1, z0, z1, 0.02, both(h.fill, l), { ...part, name: h.fillname || "霧面玻璃", light: true, only: [l] });
      for (const s of [h.leaf || []].flat()) for (const l of ST.LIGHTS) {
        const wide = (u1 - u0 - 2 * f) * (s.half ? 0.5 : 1) - 0.01, hi = s.hinge === "hi", open = (both(s.open, l) || 0) * D, dir = hi ? -1 : 1, u = hi ? u1 - f : u0 + f, sd = s.side || 1;
        const along = Math.cos(open) * dir, away = Math.sin(open) * sd, cu = u + (along * wide) / 2, cn = (away * wide) / 2 + (open ? (sd * w.t) / 2 : 0), tall = z1 - z0 - f - 0.01;
        const turn = flat ? Math.atan2(away, along) / D : Math.atan2(along, away) / D, at = flat ? [cu, line + cn] : [line + cn, cu], leaf = { ...more, wall: false, trim: true, name: s.name || "門", of: id + "h" + n, only: [l], turn };
        if (s.glass) { const st = s.tone === undefined ? 0.3 : s.tone, q = 0.05; for (const [x, z, sw, sh] of [[-wide / 2 + q / 2, tall / 2, q, tall], [wide / 2 - q / 2, tall / 2, q, tall], [0, tall - q / 2, wide, q], [0, q / 2, wide, q], [0, 1.02, wide, 0.024], [0, 1.12, wide, 0.024]]) out.push(place({ ...leaf, at: [x, 0, z0 + z + 0.005], size: [sw, 0.04, sh], tone: st, turn: 0 }, at, turn, { see: true })); }
        else out.push({ ...leaf, at: [...at, z0 + tall / 2 + 0.005], size: [wide, 0.04, tall], tone: s.tone === undefined ? 0.6 : s.tone });
        if (!s.plain) out.push(place({ ...leaf, name: "門把", at: [wide / 2 - 0.09, 0, z0 + 1.0], size: [0.12, 0.13, 0.025], tone: 0.25, turn: 0 }, at, turn, {}));
      }
    });
    return out;
  };
  /* 家具裡的一塊可以寫短的：[x, y, z, 寬, 深, 高, 深淺, {round, ball, main, lamp, only}] */
  const block = (b) => (Array.isArray(b) ? { at: b.slice(0, 3), size: b.slice(3, 6), tone: b[6], ...(b[7] || {}) } : b);
  const cache = new WeakMap();
  /* 回傳 [{name, at, size, turn, tone, round, ball, light, only, hide, of}]。of 是「同一件東西」的編號，檢查有沒有撞在一起要用 */
  ST.open = (set) => {
    if (cache.has(set)) return cache.get(set);
    const kinds = { ...window.SD_SETS.kinds, ...(set.kinds || {}) }, out = [];
    (set.walls || []).forEach((w, i) => out.push(...wall(w, "w" + i)));
    (set.parts || []).forEach((p, i) => {
      const [nx, dx, ny, dy] = p.grid || [1, 0, 1, 0], [sx, sa] = p.loose || [0, 0], list = p.kind ? kinds[p.kind] : [{ ...p, at: [0, 0, 0], turn: 0 }];
      if (!list) throw new Error(set.id + " 沒有這種家具：" + p.kind);
      const more = { name: p.name || p.kind }; for (const k of ["only", "hide", "extra", "blank", "see", "move", "soft"]) if (p[k] !== undefined) more[k] = p[k];
      for (let iy = 0, k = 0; iy < ny; iy++) for (let ix = 0; ix < nx; ix++, k++) {
        if ((p.skip || []).includes(k) || (p.keep && !p.keep.includes(k))) continue;
        const at = [p.at[0] + ix * dx + off(k, 1) * sx, p.at[1] + iy * dy + off(k, 2) * sx, p.at[2] || 0], turn = (p.turn || 0) + off(k, 3) * sa;
        for (const b of list.map(block)) out.push(place(b, at, turn, { ...more, of: "p" + i + "_" + k, ...(b.only ? { only: b.only } : {}), ...(b.lamp ? { light: p.on || [] } : {}), ...(p.tone !== undefined && b.main ? { tone: p.tone } : {}) }));
      }
    });
    cache.set(set, out);
    return out;
  };
  ST.shown = (b, cam, light) => !(b.extra || (cam && b.hide && b.hide.includes(cam.id)) || (b.only && !b.only.includes(light)));

  /* ---------- 疊成可以畫的三角形 ---------- */
  const lift = (M, from, z) => { if (z) for (const v of new Set(M.v.slice(from))) v[2] += z; };
  /* bare：只要人站在哪、頭在哪，不用畫房間。家具和牆照樣算進去，同一個位置站兩個人會閃到一樣的地方 */
  ST.scene = (set, people = [], cam = null, light = "L1", bare = false) => {
    const M = new PV.Mesh(), v = (x, y, z, n) => [x, y, z, 0, 0, n];
    M.spots = [];
    for (const r of bare ? [] : set.rooms) {
      if (r.hide && cam && r.hide.includes(cam.id)) continue;
      const [x0, x1] = r.x, [y0, y1] = r.y, z = r.z || 0;
      M.quad(v(x0, y0, z, 1), v(x1, y0, z, 1), v(x1, y1, z, 1), v(x0, y1, z, 1), r.floor === undefined ? 0.42 : r.floor);
      if (r.h) M.quad(v(x0, y1, r.h, -1), v(x1, y1, r.h, -1), v(x1, y0, r.h, -1), v(x0, y0, r.h, -1), r.ceil === undefined ? 0.7 : r.ceil);
      const lines = (step, h, up, tone) => { for (let x = Math.ceil(x0 / step + 0.01) * step; x < x1 - 0.02; x += step) M.box([x, (y0 + y1) / 2, h], [up ? 0.028 : 0.008, y1 - y0, 0.004], tone); for (let y = Math.ceil(y0 / step + 0.01) * step; y < y1 - 0.02; y += step) M.box([(x0 + x1) / 2, y, h], [x1 - x0, up ? 0.028 : 0.008, 0.004], tone); };
      if (r.tile) lines(r.tile, z + 0.001, false, (r.floor === undefined ? 0.42 : r.floor) * 0.72);
      if (r.grid) lines(r.grid, r.h - 0.003, true, 0.86);
    }
    for (const b of bare ? [] : ST.open(set)) {
      if (!ST.shown(b, cam, light)) continue;
      const own = b.glow !== undefined, tone = both(own ? b.glow : b.tone, light);
      if (b.ball) M.ball(b.at, [b.size[0] / 2, 0, 0], [0, b.size[1] / 2, 0], [0, 0, b.size[2] / 2], tone, 12);
      else if (b.round) M.can(b.at, b.size, tone);
      else M.box(b.at, b.size, tone, b.turn || 0, own || b.light === true || (b.light || []).includes(light) ? 1 : 0);
    }
    const done = [], solid = ST.open(set).filter((b) => !b.only), roomy = (x, y) => set.rooms.some((r) => x > r.x[0] + 0.15 && x < r.x[1] - 0.15 && y > r.y[0] + 0.15 && y < r.y[1] - 0.15);
    const pick = (q) => (q.as ? q.as.pose : typeof q.pose === "string" ? ST.poseOf(q.pose) : q.pose || PV.POSE.stand);
    for (const i of PV.order(people, (q) => !q.at && pick(q).sit > 0.5, (q) => !!pick(q).near)) {
      const q = people[i], m = q.at ? { at: q.at, yaw: 0 } : set.marks.find((x) => x.id === q.mark) || set.marks[0], pose = pick(q);
      const here = { seat: { min: m.seat || 0.45, max: m.seat || 0.45 }, desk: { top: m.top || 0.74 } }, spot = m.sit && !pose.sit ? m.up || [m.at[0], m.at[1]] : m.at, up = q.as || q.at || pose.sit ? spot : PV.aside(spot, m.yaw, done, cam, set.cams, solid, roomy, m.z || 0, q.way), from = M.v.length;
      const as = q.as || (pose.near ? PV.toEar(q.who, pose, up, m.yaw, here, M.spots.filter(Boolean).map((s) => ({ yaw: s.yaw, head: [s.head[0], s.head[1], s.head[2] - (m.z || 0)] })), (x) => roomy(...x) && !PV.hits(solid, m.z || 0)(...x) && !done.some((d) => Math.hypot(d[0] - x[0], d[1] - x[1]) < 0.4)) : { pose, at: up, yaw: q.yaw === undefined || q.yaw === null ? m.yaw : q.yaw }), z = q.as ? q.as.z : m.z || 0;      /* as：已經算好站哪裡、擺什麼姿勢（看分鏡的中間格，reel.js） */
      M.o = i + 1;                                           // 第幾個人。貼到空景圖上的時候只留人
      const s = PV.figure(M, q.top ? { ...q.who, top: q.top } : q.who, as.pose, as.at, q.yaw === undefined || q.yaw === null ? as.yaw : q.yaw, here);
      lift(M, from, z);
      if (z) { s.top += z; for (const k of ["head", "chest"]) s[k] = [s[k][0], s[k][1], s[k][2] + z]; s.hands = s.hands.map((h) => [h[0], h[1], h[2] + z]); }
      M.spots[i] = { ...s, foot: [as.at[0], as.at[1], z], mark: m.id, as: { ...as, z } }; done.push([as.at[0], as.at[1], s.top]);
    }
    M.o = 0;
    return M;
  };
  /* 三種燈光在灰模裡的樣子：[previz.js 的哪一套打光, 用它的哪一種, 整體提亮或壓暗]。只求看得出白天、傍晚、晚上，不是真的光 */
  const GRAY = { L1: [1, "L1", 1.6], L2: [0, "L1", 0.95], L3: [1, "L3", 0.8] };
  /* 窗外和沒有東西的地方補上天色。opt.only：只要人，其他地方留透明，拿去貼在空景圖上 */
  ST.render = (set, people, cam, light, w, h, opt = {}) => {
    const [zone, as, lift] = GRAY[light] || GRAY.L1, M = ST.scene(set, people, cam, light, !!opt.base);
    M.zone.fill(zone);
    const img = PV.render(M, cam, w, h, { ss: 2, light: as, ...opt, clear: true }); if (opt.empty) return img;
    const sky = 255 * (both(set.sky, light) || 0.1), d = img.data;
    const curve = Array.from({ length: 256 }, (_, v) => 255 * (lift >= 1 ? 1 - Math.pow(1 - v / 255, lift) : Math.pow(v / 255, 1 / lift)));
    for (let i = 0; i < d.length; i += 4) { const a = opt.only ? 1 : d[i + 3] / 255; for (let j = 0; j < 3; j++) d[i + j] = curve[d[i + j]] * a + sky * (1 - a); if (!opt.only) d[i + 3] = 255; }
    img.spots = M.spots;
    return img;
  };

  /* ---------- 看得到嗎：從機位拉一條線到那一點，中間有沒有被擋住 ---------- */
  const cross = (o, d, b) => {
    const c = Math.cos(-(b.turn || 0) * D), s = Math.sin(-(b.turn || 0) * D), x = o[0] - b.at[0], y = o[1] - b.at[1];
    const p = [x * c - y * s, x * s + y * c, o[2] - b.at[2]], q = [d[0] * c - d[1] * s, d[0] * s + d[1] * c, d[2]];
    let lo = 0, hi = 1;
    for (let i = 0; i < 3; i++) {
      const h = b.size[i] / 2;
      if (Math.abs(q[i]) < 1e-9) { if (Math.abs(p[i]) > h) return null; continue; }
      const a = (-h - p[i]) / q[i], e = (h - p[i]) / q[i];
      lo = Math.max(lo, Math.min(a, e)); hi = Math.min(hi, Math.max(a, e));
      if (lo > hi) return null;
    }
    return lo;
  };
  ST.blocked = (set, cam, light, to) => {
    const o = cam.pos, d = [to[0] - o[0], to[1] - o[1], to[2] - o[2]];
    for (const b of ST.open(set)) { if (!ST.shown(b, cam, light) || b.see) continue; const t = cross(o, d, b); if (t !== null && t < 0.985) return b; }
    return null;
  };
  /* 臉朝哪邊：1 正對鏡頭，0 正側面，-1 背對。講話的機位要 0 以上，嘴巴才看得到 */
  ST.facing = (set, cam, q) => {
    const m = set.marks.find((x) => x.id === q.mark), p = ST.poseOf(q.pose), at = m.sit && !p.sit ? m.up || m.at : m.at, a = ((q.yaw === undefined || q.yaw === null ? m.yaw : q.yaw) + p.hy + p.twist) * D, x = cam.pos[0] - at[0], y = cam.pos[1] - at[1];
    return (Math.cos(a) * y - Math.sin(a) * x) / (Math.hypot(x, y) || 1);
  };
  /* 一個人在這個機位裡是什麼樣子：頭有沒有進畫面、有沒有被擋、臉在 480×864 裡有幾點寬、腳看不看得到。
     臉寬＝頭高的 0.654，用攝影棚主鏡頭量過的 68 點回推；自動檢查的下限是 43 點（home/qa.py 的 small） */
  ST.look = (set, cam, light, q, w = 480, h = 864) => {
    const s = ST.scene({ rooms: [], walls: [], parts: [], marks: set.marks }, [q], cam, light).spots[0], at = (p) => PV.project(cam, w, h, p), head = at(s.head), top = at([s.head[0], s.head[1], s.top]), foot = at(s.foot), tall = PV.body(q.who).head;
    const inside = (p) => p.z > 0.2 && p.x > w * 0.01 && p.x < w * 0.99 && p.y > 0 && p.y < h;
    return { head, top, foot, face: head.z > 0.2 ? (0.654 * tall * PV.scale(cam, w, h)) / head.z : 0, in: inside(head), cut: head.z > 0.2 && top.y < 0, legs: inside(foot), by: head.z > 0.2 ? ST.blocked(set, cam, light, s.head) : null, far: head.z };
  };
  /* 這個機位拍得到臉的站位，示範的排前面。中等身高的人站上去（坐下去），三種燈光只要有一種看得到就算。
     近的機位常常只有一個，再加人會疊在一起，所以不到三個就把最近的也列進來，out 是「站那裡拍不到」 */
  const MID = { height: 165, sex: "F", build: {} }, near = new Map();
  ST.marksOf = (set, id) => {
    const cam = set.cams.find((c) => c.id === id) || set.cams[0], key = set.id + cam.id;
    if (!near.has(key)) {
      const show = [...new Set((cam.show || []).map((q) => q[1]))], at = (k) => set.marks.find((m) => m.id === k), sees = (m) => { for (const l of ST.LIGHTS) { const s = ST.look(set, cam, l, { who: MID, mark: m.id, pose: m.sit ? "sit" : "stand" }); if (!s.in) return false; if (!s.by) return true; } return false; };
      const list = [...show.map(at).filter(Boolean), ...set.marks.filter((m) => !show.includes(m.id) && sees(m))], far = (m) => Math.hypot(m.at[0] - list[0].at[0], m.at[1] - list[0].at[1]);
      near.set(key, [...list, ...set.marks.filter((m) => !list.includes(m)).sort((a, b) => far(a) - far(b)).slice(0, Math.max(0, 3 - list.length)).map((m) => ({ ...m, out: true }))]);
    }
    return near.get(key);
  };
  /* 給網頁其他地方用的樣子，跟 data.js 的攝影棚同一套，別的地方不用管是哪一種場景 */
  const kits = new Map(), heads = new Map();                    /* heads：頭拍不拍得到，算過的記著 */
  ST.kit = (id) => {
    const set = window.SD_SETS && ST.find(id); if (!set) return null;
    if (!kits.has(id)) kits.set(id, {
      S: set, states: set.lights, pose: ST.poseOf, poses: ST.posesAt, marks: (cam) => ST.marksOf(set, cam), fits: () => true,
      sees: (cam, id) => ST.marksOf(set, cam).some((m) => m.id === id && !m.out), head: (cam, id, tall) => { const key = [set.id, cam, id, tall || 0].join("|"); if (heads.has(key)) return heads.get(key); const c = set.cams.find((x) => x.id === cam), m = set.marks.find((x) => x.id === id), ok = !!c && !!m && ST.look(set, c, "L1", { who: tall ? { ...MID, height: tall } : MID, mark: id, pose: m.sit && !tall ? "sit" : "stand" }).in; heads.set(key, ok); return ok; }, side: (cam, id) => PV.side(set, cam, id),
      spare: (cam) => { const c = set.cams.find((x) => x.id === cam) || set.cams[0], show = c.show || []; return [...show.map((q) => [q[1], q[2]]), ...ST.marksOf(set, cam).filter((m) => !show.some((q) => q[1] === m.id)).map((m) => [m.id])]; },
      scene: (cast, cam, light, bare) => ST.scene(set, cast, cam, light, bare),      /* bare：只要人站哪裡，不搭房間 */
      render: (cast, cam, light, w, h, ss) => ST.render(set, cast, cam, light, w, h, { ss }),
      over: (cast, cam, light, w, h, ss) => ST.render(set, cast, cam, light, w, h, { ss, only: true }),
      film: (cam, light, w, h, ss) => { const base = ST.render(set, [], cam, light, w, h, { ss, empty: true }); return (cast) => ST.render(set, cast, cam, light, w, h, { ss, base }); }
    });
    return kits.get(id);
  };
  /* a 有沒有擋住 b 的臉：a 比較近，而且 b 的頭落在 a 的頭或上半身後面 */
  ST.hides = (set, cam, a, b) => {
    const p = ST.look(set, cam, "L1", a), q = ST.look(set, cam, "L1", b); if (p.far < 0.2 || q.far < 0.2 || p.far >= q.far) return false;
    const x = Math.abs(p.head.x - q.head.x), y = q.head.y - p.head.y, w = (p.face + q.face) / 2;
    return Math.hypot(x / w, y / (w * 1.35)) < 0.85 || (y > 0 && y < p.face * 5 && x < p.face * 1.2);
  };
})();

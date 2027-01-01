/* 看分鏡：還沒出圖、沒拍片之前，用灰模把一場戲從頭看到尾，聲音、字幕、走位、誰在講話都有。
   人照劇本寫的時間動（data.js 的 SD.beatsOf），首幀和尾幀中間的走路、換姿勢自己補；挑好首尾幀的 cut 就看那兩張圖。
   圖在背景畫（gray.js），還沒畫好的先看最近的一張，不會等。存成影片：這裡把畫面一格一格畫好，家裡的電腦配上同一份聲音（home/night.py 的 do_join） */
(() => {
  const SD = window.SD, h = SD.h, A = SD.app, PV = SD.PV, T = SD.sound;
  const PACE = 10, TALL = 640;                               /* 走動的時候一秒畫幾張；圖多高 */
  const clip = (v, a, b) => Math.min(b, Math.max(a, v)), mix = (a, b, t) => a + (b - a) * t, soft = (t) => t * t * (3 - 2 * t), turn = (a, b, t) => a + (((((b - a) % 360) + 540) % 360) - 180) * t;

  /* ---------- 一個人在一個 cut 裡怎麼動 ----------
     a、b 是開始和結束的樣子 { k 代號, mark, as }。沒有 a 是從外面進來，沒有 b 是走出去，那一頭的位置叫 gate。
     go 是走路的那一段 [幾秒, 幾秒]，there 是剛走到的樣子。pre、post 是走之前、走之後照順序做的事 [{ t: [幾秒, 幾秒], to: 變成什麼樣子 }]，沒有走路的都在 post。
     「把單子遞給她，再開口」這種做完就收手的，頭尾兩張都看不到，就是靠中間這幾個樣子演出來 */
  const stride = (far) => { const s = Math.sin((far * Math.PI * 2) / 1.4); return { ...PV.POSE.walk, step: s, lh: [0.13, 0.045 - 0.1 * s, 0.5], rh: [0.13, 0.045 + 0.1 * s, 0.5] }; };
  /* 同一個地方、臉朝同一邊，換一個姿勢 */
  const like = (x, key) => ({ mark: x.mark, as: { ...x.as, pose: { ...PV.POSE.stand, ...SD.ST.poseOf(key), hy: x.as.pose.hy, twist: x.as.pose.twist, top: x.as.pose.top } } }), idle = (x) => like(x, x.as.pose.sit > 0.5 ? "sit" : "stand");
  /* 拍桌、打巴掌：先把手舉起來，停一下，再很快落下去。慢慢放下去的話，看不出來是在打 */
  const WIND = { slam: { lean: -3, hp: -3, rh: [0.17, 0.16, 0.97] }, slap: { lean: -2, rh: [0.31, 0.05, 0.93] } }, hits = (key) => (/^(slam|slap)/.exec(key || "") || [""])[0];
  const turned = (a, b, k) => {
    const how = hits(b.key); if (!how || hits(a.key) === how) return PV.blend(a, b, k);
    const up = { ...PV.POSE.stand, ...WIND[how], hy: b.hy, twist: b.twist, top: b.top };
    return k < 0.5 ? PV.blend(a, up, k / 0.5) : k < 0.7 ? up : PV.blend(up, b, (k - 0.7) / 0.3);
  };
  /* 沒在走路：從 x 開始，照 l 一個一個換 */
  const acting = (x, l, t) => {
    const i = l.filter((s) => s.t[0] < t).length - 1; if (i < 0) return x;
    const s = l[i].to, k = (t - l[i].t[0]) / (l[i].t[1] - l[i].t[0]), e = soft(k), was = i ? l[i - 1].to : x; if (k >= 1) return s;
    return { k: `${s.k}_${Math.round(k * 1000)}`, mark: e < 0.5 ? was.mark : s.mark, as: { at: [0, 1].map((n) => mix(was.as.at[n], s.as.at[n], e)), z: mix(was.as.z, s.as.z, e), yaw: turn(was.as.yaw, s.as.yaw, e), pose: turned(was.as.pose, s.as.pose, k) } };
  };
  const during = (p, t) => {
    const { a, b, go, pre, post } = p;
    if (!go) return acting(a, post, t);
    if (t <= go[0]) return a && acting(a, pre, t);
    if (t >= go[1]) return b && acting(p.there, post, t);
    const s = a ? (pre.length ? pre[pre.length - 1].to : a) : p.gate, end = b ? p.there : p.gate, k = (t - go[0]) / (go[1] - go[0]), e = mix(k, soft(k), 0.5), dx = end.as.at[0] - s.as.at[0], dy = end.as.at[1] - s.as.at[1], way = (Math.atan2(-dx, dy) * 180) / Math.PI, walk = stride(e * Math.hypot(dx, dy));
    return { k: "g" + Math.round(k * 1000), mark: k < 0.5 ? s.mark : end.mark, as: { at: [mix(s.as.at[0], end.as.at[0], e), mix(s.as.at[1], end.as.at[1], e)], z: mix(s.as.z, end.as.z, e), yaw: k < 0.2 && a ? turn(s.as.yaw, way, k / 0.2) : k > 0.8 && b ? turn(way, end.as.yaw, (k - 0.8) / 0.2) : way, pose: k < 0.25 && a ? PV.blend(s.as.pose, walk, k / 0.25) : k > 0.75 && b ? PV.blend(walk, end.as.pose, (k - 0.75) / 0.25) : walk } };
  };
  /* 從哪裡進來、往哪裡走出去：劇本寫了門口就是門口，不然是畫面邊邊外面一步。時間不夠走完整段，就從近一點的地方開始走 */
  const gateOf = (S, C, w, h, x, side, from, reach) => {
    const m = from && S.marks.find((q) => q.id === from), p = x.as; let at, z = p.z;
    if (m && from !== x.mark) { at = m.at; z = m.z || 0; }
    else { const B = PV.basis(C), q = [p.at[0] - B.pos[0], p.at[1] - B.pos[1], p.z + 1 - B.pos[2]], far = q[0] * B.f[0] + q[1] * B.f[1] + q[2] * B.f[2], lie = q[0] * B.r[0] + q[1] * B.r[1], move = (side === "l" || (side !== "r" && lie < 0) ? -1 : 1) * ((w / 2 / PV.scale(C, w, h)) * far + 0.45) - lie; at = [p.at[0] + B.r[0] * move, p.at[1] + B.r[1] * move]; }
    const far = Math.hypot(at[0] - p.at[0], at[1] - p.at[1]), k = Math.min(1, reach / (far || 1));
    return { mark: x.mark, as: { at: [mix(p.at[0], at[0], k), mix(p.at[1], at[1], k)], z: mix(p.z, z, k), yaw: 0, pose: PV.POSE.walk } };
  };
  /* 什麼時候動：劇本的動作寫在第幾秒就是第幾秒。沒寫動作、只是講話換了樣子，就在他開口（或別人開口）的時候 */
  const timing = (s, c, p, log) => {
    if (p.a) p.a = { k: "a", ...p.a }; if (p.b) p.b = { k: "b", ...p.b }; p.pre = []; p.post = [];
    const mine = log.filter((m) => m.cut === c.id && m.who === p.id), walk = mine.find((m) => m.go), last = mine.filter((m) => m.does).pop() || mine[mine.length - 1], lo = c.in + 0.05, hi = c.out - 0.05;
    const said = SD.linesIn(s.lines, c.in, c.out).filter((l) => l.kind === "say"), own = said.filter((l) => l.who === p.id && !l.face.startsWith("off"));
    const from = p.a && p.a.as, to = p.b && p.b.as, far = from && to ? Math.hypot(from.at[0] - to.at[0], from.at[1] - to.at[1]) : 9, speed = walk && walk.fast ? 2.8 : 1.3;
    const bare = (key) => (key || "").replace(/_[lr]$/, ""), is = (x, m) => !!x && bare(x.as.pose.key) === bare(m.pose), long = (m) => (hits(m.pose) ? 0.8 : 0.5), when = (m) => m.t0 + Math.min(0.3, m.sec * 0.2);
    const does = mine.filter((m) => m.pose && !SD.ST.poseOf(m.pose).near);      /* 湊到耳邊的站位另外算，中間演不出來 */
    const put = (l, t, sec, x, k) => { t = clip(Math.max(t, l.length ? l[l.length - 1].t[1] : lo), lo, hi); if (hi - t > 0.08) l.push({ t: [t, Math.min(hi, t + sec)], to: { ...x, k } }); };
    /* 開場那張已經擺好的小動作（遞東西）：從平常的樣子開始，到了那一刻才做 */
    if (p.a && does[0] && does[0].once && is(p.a, does[0]) && does[0].t0 > c.in + 0.2) p.a = { k: "a", ...idle(p.a) };
    if (!from || !to || far > 0.25) {
      /* 「走到講台上，一掌拍在桌上」寫在同一句：走完要留時間給那一下，不然人到了就直接開口。來不及就走快一點。「把單子收好，走出去」是先做完（lead 秒）再走 */
      const at = clip(walk ? walk.t0 : mine.length ? mine[0].t0 : mix(c.in, c.out, 0.15), lo, hi - 0.5), on = does.includes(walk) && walk, early = on && (!to || walk.early), lead = from && walk ? Math.max(walk.lead, early ? long(on) : 0) : 0, t0 = clip(at + lead, lo, hi - 0.5);
      const then = on && to && !early && (hits(on.pose) || !is(p.b, on)) ? long(on) : 0, stop = then ? Math.max(t0 + 0.3, clip(at + walk.sec - then, t0 + 0.6, hi - then)) : hi;
      if (!from || !to) p.gate = gateOf(p.S, p.C, p.w, p.h, p.a || p.b, walk && walk.side, walk && (to ? walk.from : walk.to), Math.min((stop - t0) * (then ? Math.max(speed, 2.8) : speed), 4.5));
      const g = p.gate && p.gate.as, q = from || to, way = g ? Math.max(0.5, Math.hypot(g.at[0] - q.at[0], g.at[1] - q.at[1]) / speed) : Math.max(0.6, far / speed);
      p.go = [t0, clip(t0 + way, t0 + 0.3, stop)];
      does.forEach((m, i) => {
        if (from && (m === walk ? early : m.t0 < t0 - 0.05)) { const x = Math.min(when(m), t0 - 0.2); if (x > lo) put(p.pre, x, Math.min(long(m), t0 - x), like(p.a, m.pose), "s" + i); }
        else if (to && (m !== walk || then)) put(p.post, Math.max(p.go[1], m === walk ? 0 : when(m)), long(m), is(p.b, m) && m === does[does.length - 1] ? p.b : like(p.b, m.pose), is(p.b, m) && m === does[does.length - 1] ? "b" : "s" + i);
      });
      /* 「把單子收好，走出去」收東西沒有樣子可以擺：至少先把上一個動作（手還撐在桌上）收回來，站好再走 */
      if (from && lead > 0.2 && t0 - at > 0.2 && !p.pre.length) put(p.pre, at, Math.min(0.5, t0 - at), idle(p.a), "m");
      if (to && !does.length && last && last !== walk && last.t0 > p.go[1] - 0.05) put(p.post, when(last), 0.5, p.b, "b");
    } else {
      does.forEach((m, i) => { const end = is(p.b, m) && m === does[does.length - 1]; put(p.post, when(m), long(m), end ? p.b : like(p.b, m.pose), end ? "b" : "s" + i); });
      if (!does.length && JSON.stringify(from) !== JSON.stringify(to)) put(p.post, last ? when(last) : own.length ? own[0].at - 0.25 : said.length > 1 ? said[said.length - 1].at : mix(c.in, c.out, 0.4), 0.5, p.b, "b");
    }
    /* 做完就收手：他接著要開口，就在開口的時候收；不然停一下再收 */
    const end = p.post[p.post.length - 1]; if (end && end.to.k !== "b") { const l = own.find((x) => x.at > end.t[0]); put(p.post, l ? Math.max(end.t[1] + 0.1, l.at - 0.1) : end.t[1] + 0.7, 0.5, p.b, "b"); }
    if (p.b) p.there = p.post.length ? { k: "n", ...idle(p.b) } : p.b;
    return p;
  };

  /* 走出去的人，第幾秒開始整個人都不在畫面裡了 */
  const gone = (p) => {
    const B = PV.basis(p.C), seen = (q) => [-0.3, 0.3].some((d) => { const o = PV.project(p.C, p.w, p.h, [q.as.at[0] + B.r[0] * d, q.as.at[1] + B.r[1] * d, q.as.z + 1.1]); return o.z > 0.2 && o.x > 0 && o.x < p.w; });
    let t = p.go[1]; while (t > p.go[0]) { const q = during(p, t - 0.05); if (q && seen(q)) break; t -= 0.05; } return Math.max(t, p.go[0]);
  };
  /* 人都走光的 cut：最後一個走出畫面就切，不要留一段空畫面給人看。走了之後還有人（在畫面外）開口的，照劇本的時間走，不能等他講完才走 */
  const cleared = (s, c, l) => {
    if (!l.length || l.some((p) => p.b)) return l;
    const go = Math.min(...l.map((p) => p.go[0])), late = c.out - 0.05 - Math.max(...l.map(gone));
    return late < 0.1 || s.lines.some((x) => x.at > go && x.at < c.out) ? l : l.map((p) => ({ ...p, go: p.go.map((t) => t + late) }));
  };

  /* ---------- 一場戲的每個 cut ---------- */
  const size = () => (A.film.ratio === "16:9" ? [TALL, Math.round((TALL * 9) / 16)] : [Math.round((TALL * 9) / 16), TALL]);
  let plan = { key: "", list: [], acts: [] };
  const planOf = (s) => {
    const key = [A.film.id, A.film.ratio, A.rev, A.takeRev, s.id].join("/"); if (plan.key === key) return plan;
    const { acts, log } = SD.beatsOf(s), [w, h] = size();
    const list = s.cuts.map((c, i) => {
      const looks = ["first", "last"].map((k) => { const x = SD.lookAt(s, i, k), m = x.id && A.media.get(x.id); return m && m.gray ? { spec: m.gray } : x; }), x = { c, i, frames: new Map() };
      if (looks.some((q) => q.id || q.spec.photo || SD.realOf(q.spec))) return { ...x, pics: looks.map((q) => () => (q.id ? SD.url(q.id, 720) : SD.gray(q.spec, 720))) };      /* 有真的圖：前半看首幀，後半看尾幀 */
      const spec = looks[0].spec, K = SD.kit(SD.placeOf(spec)), C = K.S.cams.find((q) => q.id === spec.cam) || K.S.cams[0], light = spec.light || "L1", people = new Map();
      looks.forEach(({ spec: q }, k) => {
        const cast = SD.castOf(q), spots = K.scene(cast, C, light, true).spots;
        cast.forEach((p, j) => { const one = people.get(p.id) || { id: p.id, who: p.who, top: p.top, S: K.S, C, w, h }; one[k ? "b" : "a"] = { mark: p.mark, as: spots[j].as }; people.set(p.id, one); });
      });
      const at = (q) => { const p = q && PV.project(C, w, h, [q.as.at[0], q.as.at[1], q.as.z + 1.4]); return p && p.z > 0.2 ? [clip(p.x / w, 0, 1), clip(p.y / h, 0, 1)] : null; };
      return { ...x, cam: C, people: cleared(s, c, [...people.values()].map((p) => timing(s, c, p, log))).map((p) => ({ ...p, eye: [at(p.a || p.gate), at(p.b || p.gate)] })), job: { set: K.S.rooms ? K.S.id : "", cam: C.id, light, w, h } };
    });
    return (plan = { key, list, acts });
  };
  /* 這一刻誰在講話：在畫面裡、嘴巴會動的那一個。open 是嘴巴現在開著（照聲音大小），還沒有聲音的照節拍開合 */
  const talker = (s, t) => s.lines.filter((l) => l.kind === "say" && l.who && !l.face.startsWith("off") && t >= l.at && t < l.at + l.dur).pop();
  const open = (l, t) => { const p = l.audio && T.peaks(l.audio); return p ? (p[Math.floor((t - l.at) * 50)] || 0) > 0.22 : Math.sin((t - l.at) * 22) > 0; };
  /* 第 t 秒要看哪一張。mouth 是誰的嘴巴開著 */
  const still = (x, t, mouth) => {
    const all = x.people.map((p) => [p, during(p, t)]).filter((q) => q[1]), says = all.some(([p, q]) => p.id === mouth && /^([abmn]|s\d+)$/.test(q.k)) ? mouth : "", name = all.map(([p, q]) => p.id + q.k).join() + "|" + says;
    if (!x.frames.has(name)) {
      const cast = all.map(([p, q]) => ({ who: p.who, mark: q.mark, ...(p.top ? { top: p.top } : {}), as: p.id === says ? { ...q.as, pose: { ...q.as.pose, mouth: 0.8 } } : q.as }));
      x.frames.set(name, { id: SD.hash(JSON.stringify([x.job, cast])), cast, who: all.map(([p]) => p.id) });
    }
    return x.frames.get(name);
  };
  const grid = (x, t) => x.c.in + Math.floor((t - x.c.in) * PACE + 1e-6) / PACE;
  /* 這個 cut 全部要畫哪幾張 */
  const wants = (s, x) => {
    if (x.all) return x.all;
    const l = new Map(); for (let n = 0; n <= (x.c.out - x.c.in) * PACE; n++) { const t = x.c.in + n / PACE, said = talker(s, t + 0.5 / PACE) || talker(s, t); for (const m of said ? ["", said.who] : [""]) { const f = still(x, t, m); l.set(f.id, f); } }
    return (x.all = [...l.values()]);
  };

  /* ---------- 在背景畫。畫過的留著，只留最近用到的幾百張（一張 0.2 MB） ---------- */
  let ROOM = 400; const made = new Map(), asked = new Set(); let crew = [], slow = false, R = null;
  const keep = (f) => { asked.delete(f.id); made.set(f.id, f); while (made.size > ROOM) made.delete(made.keys().next().value); };
  /* 從現在看到的那個 cut 往後（存成影片的時候是畫到的那個），先顧哪幾個 cut。五分鐘的戲要五百到一千多張，全部留著放不下：
     放得下幾張就顧幾張，後面的播到再畫。不這樣的話，畫了新的就丟掉舊的，丟掉的又去重畫，永遠停不下來 */
  const ahead = (s) => {
    const l = planOf(s).list, from = Math.max(0, now(l, R.spot === null ? T.at : R.spot)), out = []; let n = 0;
    for (let k = 0; k < l.length; k++) { const x = l[(from + k) % l.length]; if (x.pics) continue; const f = wants(s, x).length; if (n && n + f > ROOM * 0.85) break; n += f; out.push(x); }
    return out;
  };
  const src = (document.querySelector('script[src*="app/gray.js"]') || {}).src;
  /* 下一批：從現在播到的那個 cut 開始往後找，一批最多 16 張 */
  const batch = () => {
    const s = R && scene(); if (!s) return null;
    const l = ahead(s); for (const x of l) for (const { id } of wants(s, x)) { const m = made.get(id); if (m) { made.delete(id); made.set(id, m); } }      /* 還要用的排到最後面，放不下的時候先丟別的 */
    for (const x of l) { const f = wants(s, x).filter((q) => !made.has(q.id) && !asked.has(q.id)).slice(0, 16); if (f.length) return { ...x.job, frames: f.map(({ id, cast }) => ({ id, cast })) }; }
    return null;
  };
  const feed = () => {
    if (!R) return;
    if (!crew.length && !slow) try {
      crew = Array.from({ length: clip((navigator.hardwareConcurrency || 2) - 1, 1, 3) }, () => {
        const w = { idle: true, hand: new Worker(src) };
        w.hand.onmessage = (e) => { if (e.data.done) { w.idle = true; feed(); } else keep(e.data); };
        w.hand.onerror = () => { slow = true; dismiss(); feed(); };
        return w;
      });
    } catch (e) { slow = true; }
    for (const w of crew) { if (!w.idle) continue; const j = batch(); if (!j) return; w.idle = false; for (const f of j.frames) asked.add(f.id); w.hand.postMessage(j); }
    if (slow) alone();
  };
  const dismiss = () => { for (const w of crew) w.hand.terminate(); crew = []; asked.clear(); };
  /* 背景開不起來：網頁自己畫，一次一張，中間讓畫面喘口氣 */
  let busy = false;
  const alone = () => {
    if (busy) return; const j = batch(); if (!j) return;
    busy = true; const it = SD.drawGray(j), one = () => { const x = R && it.next(); if (!x || x.done) { busy = false; if (R) alone(); return; } keep(x.value); setTimeout(one, T.playing ? 60 : 4); };
    setTimeout(one, 4);
  };

  /* ---------- 畫一格：圖、名牌、動作、字幕。看的和存成影片的是同一個 ---------- */
  const now = (l, t) => l.reduce((n, x, i) => (x.c.in <= t + 0.001 ? i : n), 0);
  const pad = document.createElement("canvas"), pics = new Map();
  const picture = (x, t, s) => {                             /* 這一刻的圖。回傳 { im, heads, who }，都還沒好就是 null */
    if (x.pics) {
      const u = x.pics[t < (x.c.in + x.c.out) / 2 ? 0 : 1]() || x.pics[0](); if (!u) return null;
      if (!pics.has(u)) { const im = new Image(); im.crossOrigin = "anonymous"; im.src = u; pics.set(u, im); if (pics.size > 40) pics.delete(pics.keys().next().value); }
      const im = pics.get(u); return im.complete && im.naturalWidth ? { im, w: im.naturalWidth, h: im.naturalHeight, id: u, heads: [], who: [] } : null;
    }
    const said = talker(s, t), want = still(x, grid(x, t), said && open(said, t) ? said.who : ""), ok = (f) => f && made.has(f.id) && f;
    const f = ok(want) || ok(still(x, grid(x, t), "")) || wants(s, x).map((q) => ok(q)).filter(Boolean)[0]; if (!f) return null;
    const m = made.get(f.id), { w, h: tall } = x.job;
    if (pad.id !== f.id) { pad.width = w; pad.height = tall; const d = new ImageData(w, tall); for (let i = 0, j = 0; i < m.gray.length; i++, j += 4) { d.data[j] = d.data[j + 1] = d.data[j + 2] = m.gray[i]; d.data[j + 3] = 255; } pad.getContext("2d").putImageData(d, 0, 0); pad.id = f.id; }
    return { im: pad, w, h: tall, id: f.id, heads: m.heads, who: f.who };
  };
  /* 運鏡用推近和平移代替：{ k 放大幾倍, x, y 看圖的哪裡, r 歪幾度 } */
  const lens = (x, t) => {
    const k = clip((t - x.c.in) / (x.c.out - x.c.in), 0, 1), main = (x.people || []).find((p) => p.id === (x.c.who || [])[0]) || (x.people || [])[0], [a, b] = (main && main.eye) || [null, null], f = b || a || [0.5, 0.45];
    if (x.c.move === "in") { const z = 1 + 0.14 * soft(k); return { k: z, x: mix(0.5, f[0], (z - 1) * 4), y: mix(0.5, f[1], (z - 1) * 4), r: 0 }; }
    const shake = { x: 0.006 * Math.sin(t * 2.3) + 0.004 * Math.sin(t * 4.1 + 1), y: 0.005 * Math.sin(t * 1.9 + 2) + 0.003 * Math.sin(t * 4.7), r: 0.25 * Math.sin(t * 1.3) };
    if (x.c.move === "hand") return { k: 1.04, x: 0.5 + shake.x, y: 0.5 + shake.y, r: shake.r };
    if (x.c.move === "follow") { const g = main && main.go, e = g ? soft(clip((t - g[0]) / (g[1] - g[0]), 0, 1)) : k, p = a && b ? mix(a[0], b[0], e) : f[0]; return { k: 1.16, x: mix(0.5, p, 0.5) + shake.x, y: 0.5 + shake.y, r: shake.r }; }
    return { k: 1, x: 0.5, y: 0.5, r: 0 };
  };
  const NOT = "，。！？、；：）」』…—,.!?;:)";                /* 不能放在一行開頭的字 */
  const wrap = (g, text, max) => { const out = []; let l = ""; for (const c of text) { if (l && g.measureText(l + c).width > max && !NOT.includes(c)) { out.push(l); l = ""; } l += c; } return l ? [...out, l] : out; };
  const font = (g, px, bold) => { g.font = `${bold ? 600 : 400} ${Math.round(px)}px -apple-system, "PingFang TC", "Microsoft JhengHei", "Noto Sans TC", sans-serif`; };
  /* 一塊字：box 是 { x 中間或左邊, y 上緣或下緣 }，回傳佔了多高 */
  const block = (g, rows, px, { x, y, left, up, ink = "#fff", back = "rgba(0,0,0,.62)", bold }) => {
    font(g, px, bold); const wide = Math.max(...rows.map((r) => g.measureText(r).width)), step = px * 1.38, hi = rows.length * step + px * 0.5, x0 = left ? x : x - wide / 2 - px * 0.5, y0 = up ? y - hi : y;
    g.fillStyle = back; g.beginPath(); if (g.roundRect) g.roundRect(x0, y0, wide + px, hi, px * 0.18); else g.rect(x0, y0, wide + px, hi); g.fill();
    g.fillStyle = ink; g.textAlign = "left"; g.textBaseline = "middle"; rows.forEach((r, i) => g.fillText(r, left ? x0 + px * 0.5 : x - g.measureText(r).width / 2, y0 + px * 0.25 + step * (i + 0.5)));
    return { x: x0, y: y0, w: wide + px, h: hi };
  };
  const nameOf = (l) => l.name || (l.who ? SD.nameOf(l.who) : ""), WAY = { offl: "（畫面外）", offr: "（畫面外）" };
  /* 現在的字幕：一句話太短，字至少留 0.9 秒，下一句來了就換 */
  const subs = (s, t) => { const l = s.lines.filter((x) => x.kind !== "room").sort((a, b) => a.at - b.at); return l.filter((x, i) => { const next = l.slice(i + 1).find((y) => y.at >= x.at + x.dur - 0.01); return t >= x.at - 0.03 && t < Math.max(x.at + x.dur, Math.min(x.at + 0.9, next ? next.at : Infinity)); }).slice(-2); };
  const said = (l) => (l.kind === "fx" ? `〔${nameOf(l) || "音效"}：${l.text}〕` : l.kind === "breath" ? `${nameOf(l)}（${l.text}）` : `${nameOf(l)}${l.face === "offm" && l.who ? "（心裡）" : WAY[l.face] || ""}：${l.text}`);
  const doing = (acts, c, t) => { const l = acts.filter((a) => a.at < c.out && a.at + a.dur > c.in), k = l.reduce((n, a, i) => (a.at <= t + 0.03 ? i : n), -1), a = l[k]; return a && t < Math.max(a.at + a.dur, a.at + 1.8) ? a.text.replace(/^[△▲]\s*/, "") : ""; };
  /* was 是上一格：完全一樣就不重畫，回傳同一個。存成影片的時候，不動的畫面才不用一直重壓 */
  const paint = (g, W, H, s, t, text, was) => {
    const P = planOf(s), x = P.list[now(P.list, t)]; if (!x) return "";
    const pic = picture(x, t, s), v = lens(x, t), talk = talker(s, t), low = text ? subs(s, t) : [], act = text ? doing(P.acts, x.c, t) : "", sign = JSON.stringify([pic && pic.id, v, text && talk && talk.who, low.map((l) => l.id), act, x.c.id, W, H]);
    if (sign === was) return sign;
    g.setTransform(1, 0, 0, 1, 0, 0); g.fillStyle = "#232322"; g.fillRect(0, 0, W, H);
    const u = Math.min(W, H) / 100, half = 0.5 / v.k, cx = clip(v.x, half, 1 - half), cy = clip(v.y, half, 1 - half), a = (v.r * Math.PI) / 180;
    const at = (p) => { const X = (p[0] - cx) * W * v.k, Y = (p[1] - cy) * H * v.k; return [W / 2 + X * Math.cos(a) - Y * Math.sin(a), H / 2 + X * Math.sin(a) + Y * Math.cos(a)]; };
    if (pic) {
      const fit = Math.max(W / pic.w, H / pic.h) * v.k * (v.r ? 1.012 : 1), w = pic.w * fit, hi = pic.h * fit;
      g.save(); g.translate(W / 2, H / 2); g.rotate(a); g.imageSmoothingQuality = "high"; g.drawImage(pic.im, -cx * W * v.k - (w - W * v.k) / 2, -cy * H * v.k - (hi - H * v.k) / 2, w, hi); g.restore();
    }
    if (!text) return sign;
    /* 名牌：灰模沒有臉，要寫誰是誰。在講話的那個反白 */
    const tags = [];
    if (pic) pic.heads.map((p, i) => [p && at(p), pic.who[i]]).filter(([p]) => p && p[0] > 0 && p[0] < W && p[1] > -u * 4 && p[1] < H * 0.92).sort((m, n) => n[0][1] - m[0][1]).forEach(([p, id]) => {
      const on = !!talk && talk.who === id, name = SD.nameOf(id), px = u * 3.5; font(g, px, on); const w = g.measureText(name).width + px; let y = Math.max(u * 13, p[1] - u * 1.5), X = clip(p[0], w / 2 + u, W - w / 2 - u);
      for (const q of tags) if (Math.abs(q.x + q.w / 2 - X) < (q.w + w) / 2 && y > q.y - u * 0.5 && y - px * 1.9 < q.y + q.h) y = q.y - u * 0.5;
      tags.push(block(g, [name], px, { x: X, y, up: true, bold: on, ink: on ? "#1b1b1a" : "#fff", back: on ? "rgba(255,255,255,.94)" : "rgba(0,0,0,.5)" }));
    });
    const move = x.c.move && x.c.move !== "still" && SD.R.moves.find((m) => m.key === x.c.move), cam = SD.camsOf(s).find((c) => c.id === x.c.cam);
    const top = block(g, [[x.c.id, cam && cam.name, move && move.label].filter(Boolean).join("　")], u * 3.3, { x: u * 2.5, y: u * 2.5, left: true });
    if (act) { font(g, u * 3.9); block(g, wrap(g, act, W - u * 13), u * 3.9, { x: u * 2.5, y: top.y + top.h + u * 1.2, left: true, back: "rgba(0,0,0,.5)" }); }
    let y = H - Math.max(u * 6, H * 0.06);
    for (const l of [...low].reverse()) { font(g, u * 5.1, true); y = block(g, wrap(g, said(l), W - u * 16), u * 5.1, { x: W / 2, y, up: true, bold: true }).y - u; }
    return sign;
  };

  /* ---------- 畫面 ---------- */
  const scene = () => A.film.scenes.find((x) => x.id === R.scene), end = (s) => SD.sceneEnd(s), ready = (s, x) => x.pics || wants(s, x).every((f) => made.has(f.id));
  const play = (t) => { const s = scene(), e = end(s); R.wait = false; SD.guard(T.play(s, t >= e - 0.05 ? 0 : t, e)); };
  const toggle = () => { if (R.wait) { R.wait = false; SD.draw(); } else if (T.playing) T.stop(); else play(T.at); };
  const seek = (t) => { const was = T.seek(clip(t, 0, end(scene()))); R.wait = false; if (was) play(T.at); else SD.draw(); feed(); };
  const jump = (d) => { const l = planOf(scene()).list, i = now(l, T.at), x = l[clip(d < 0 && T.at - l[i].c.in > 0.8 ? i : i + d, 0, l.length - 1)]; seek(x.c.in); };
  /* 每一格：畫面跟著聲音走。換片、按關掉就停 */
  const loop = () => {
    if (!R) return; if (A.dialog !== view || !scene()) return close();
    const s = scene(), c = R.el, box = c && c.parentElement.getBoundingClientRect();
    if (box && box.width) {
      const [rw, rh] = SD.R.sizes[A.film.ratio] || SD.R.sizes["9:16"], k = Math.min(box.width / rw, box.height / rh), dpr = Math.min(window.devicePixelRatio || 1, 2), W = Math.round(rw * k * dpr), H = Math.round(rh * k * dpr);
      if (c.width !== W || c.height !== H) { c.width = W; c.height = H; c.style.width = W / dpr + "px"; c.style.height = H / dpr + "px"; R.sign = ""; }
      R.sign = paint(c.getContext("2d"), W, H, s, Math.min(T.at, end(s) - 0.01), R.text, R.sign);
      if (R.bar && document.activeElement !== R.bar) R.bar.value = T.at; else if (R.bar && T.playing) R.bar.value = T.at;
    }
    /* 看到一半聲音到了、照聲音重切了：從同一個地方接著播，才聽得到新的 */
    const has = s.lines.map((x) => [x.id, x.at, x.dur, x.audio].join()).join("/"); if (R.has && R.has !== has && T.playing) play(T.at); R.has = has;
    const l = planOf(s).list, left = ahead(s).reduce((n, x) => n + wants(s, x).filter((f) => !made.has(f.id)).length, 0);
    if (left !== R.left) { const was = R.left; R.left = left; if (!left || !was || Math.floor(left / 10) !== Math.floor(was / 10)) SD.draw(); if (left) feed(); }
    if (R.wait && l[now(l, T.at)] && ready(s, l[now(l, T.at)])) play(T.at);
    requestAnimationFrame(loop);
  };
  const keys = (e) => {
    if (!R || e.ctrlKey || e.metaKey || e.altKey) return; const f = { " ": toggle, ArrowLeft: () => jump(-1), ArrowRight: () => jump(1), Home: () => seek(0) }[e.key]; if (!f || (e.key === " " && e.target.tagName === "BUTTON")) return;
    e.preventDefault(); e.stopPropagation(); f();
  };
  const close = () => { if (!R) return; R = null; window.removeEventListener("keydown", keys, true); T.stop(); dismiss(); SD.draw(); };

  /* ---------- 存成影片 ---------- */
  const films = (s) => SD.mediaOf(SD.full(A.film.id, s.id), "film").filter((m) => m.board), job = (s) => A.jobs.filter((j) => j.kind === "join" && j.scene === s.id && j.ref).sort((a, b) => b.made - a.made)[0];
  const FPS = 12, BOARD = "分鏡的畫面", rest = () => new Promise((f) => setTimeout(f, 0));
  const shoot = async () => {
    const mine = R, s = scene(), l = planOf(s).list, [W, H] = SD.R.sizes[A.film.ratio] || SD.R.sizes["9:16"], t0 = s.cuts[0].in, n = Math.ceil((s.cuts[s.cuts.length - 1].out - t0) * FPS), c = document.createElement("canvas"), g = c.getContext("2d"), parts = []; c.width = W; c.height = H;
    T.stop(); mine.shot = 0; SD.draw();
    try {
      await Promise.all(s.lines.filter((x) => x.audio).map((x) => T.load(x.audio).catch(() => null))); for (const x of s.lines) if (x.audio) T.peaks(x.audio);
      for (let k = 0, sign = "", jpg = null; k < n; k++) {
        const t = t0 + (k + 0.5) / FPS, x = l[now(l, t)]; mine.spot = t;
        while (R === mine && !(ready(s, x) && picture(x, t, s))) { feed(); await new Promise((f) => setTimeout(f, 120)); }
        if (R !== mine) return;
        const next = paint(g, W, H, s, t, mine.text, sign); if (next !== sign || !jpg) jpg = await new Promise((f) => c.toBlob(f, "image/jpeg", 0.86)); sign = next; parts.push(jpg);
        if (k % 6 === 0) { mine.shot = k / n; SD.draw(); await rest(); }
      }
      const ref = await SD.putMedia({ id: SD.fresh(SD.full(A.film.id, s.id) + "_B"), kind: "ref", dur: SD.r2(n / FPS), name: BOARD }, new Blob(parts, { type: "video/x-motion-jpeg" }));
      SD.addJob("join", { scene: s.id, ref }); mine.asked = Date.now();
    } finally { mine.shot = mine.spot = null; SD.draw(); }
  };
  /* 畫好的那一串只是暫放，一分鐘的戲就有二、三十 MB。電腦收到、接完（或沒接成）就用不到了，這台的也丟掉 */
  const tidy = () => {
    if (!A.ready || !SD.home || !SD.home.on() || (R && R.shot !== null)) return;
    for (const m of [...A.media.values()]) if (m.kind === "ref" && m.name === BOARD && m.sent && Date.now() - m.made > 20000 && !A.jobs.some((j) => j.ref === m.id && (j.state === "queued" || j.state === "running"))) SD.forget(m.id).catch(() => {});
  };
  setInterval(tidy, 15000);
  const saving = (s) => {
    const j = job(s), m = films(s).pop();
    if (R.shot !== null) return h("span", { class: "sm" }, `正在畫影片 ${Math.floor(R.shot * 100)}%`);
    if (j && j.state === "failed") return [h("span", { class: "sm warn" }, "影片沒接成：" + (j.say || "原因不明")), SD.btn("再試一次", () => { SD.dropJob(j.id); SD.guard(shoot()); })];
    if (j && (j.state === "queued" || j.state === "running")) return h("span", { class: "sm" }, SD.home.on() ? "電腦正在配上聲音" : "等電腦接上，配上聲音就好了");
    if (m && m.made >= (R.asked || Infinity)) return SD.btn("影片好了，打開", () => { close(); SD.watchFilm(m); }, { icon: "film", pri: true });
    return SD.btn(SD.small() ? "" : "存成影片", () => SD.guard(shoot()), { icon: "save", off: A.film.demo, title: A.film.demo ? "示範片不能輸出" : "存成一支有聲音的影片，可以傳給別人看" });
  };

  const view = () => {
    const s = R && scene(); if (!s) return [];
    const len = end(s), l = planOf(s).list, small = SD.small();
    return h("div", { class: "show" },
      h("div", { class: "show-pic" }, h("canvas", { key: "pic", role: "img", "aria-label": `${s.id} ${s.title || ""}的分鏡`, ref: (el) => { R.el = el; }, onclick: toggle })),
      h("div", { class: "show-bar" },
        h("div", { class: "show-line" }, l.slice(1).map((x) => h("i", { key: x.c.id, style: `left:${(x.c.in / len) * 100}%` })), h("input", { type: "range", min: 0, max: len, step: 0.01, "aria-label": "看到哪裡", ref: (el) => { R.bar = el; el.value = T.at; }, oninput: (e) => { const t = +e.target.value; if (T.playing) T.stop(); R.wait = false; T.seek(t); SD.draw(); }, onpointerdown: () => { R.ran = T.playing; }, onchange: () => { if (R.ran) { R.ran = false; play(T.at); } feed(); } })),
        h("div", { class: "row" },
          SD.btn("", () => jump(-1), { icon: "prev", bare: true, title: "上一個 cut（←）" }), SD.btn("", toggle, { icon: T.playing || R.wait ? "pause" : "play", pri: true, title: "播放、暫停（空白鍵）" }), SD.btn("", () => jump(1), { icon: "next", bare: true, title: "下一個 cut（→）" }),
          h("span", { class: "sm nw" }, h("span", { "data-now": true }, SD.tc(T.at)), h("span", { class: "dim" }, " / " + SD.tc(len))),
          h("span", { class: "grow sm dim cut1" }, R.left > 0 ? (R.wait ? "準備畫面，馬上開始" : small ? `還有 ${R.left} 張` : `走位還有 ${R.left} 張在畫，可以先看`) : ""),
          SD.btn("字", () => { R.text = !R.text; SD.draw(); }, { on: R.text, title: "名牌、動作、字幕要不要顯示" }), saving(s), SD.btn(small ? "" : "關掉", () => SD.shut(), { icon: "x", bare: small, title: "關掉" }))));
  };
  SD.reel = (s) => {
    if (!s || !s.cuts.length) return SD.say("還沒有分鏡可以看。先到「寫戲」排時間");
    const from = T.scene === s.id && T.at < end(s) - 0.5 ? T.at : 0;
    const was = R || {};                                     /* 已經開著又按一次（配好音的提示）：畫布還是那一塊，不會再給一次 */
    T.stop(); T.wake(); T.scene = s.id; T.at = from; R = { scene: s.id, text: true, wait: true, left: 0, shot: null, spot: null, asked: 0, el: was.el || null, bar: was.bar || null, sign: "" };
    for (const l of s.lines) if (l.audio) T.peaks(l.audio);
    window.addEventListener("keydown", keys, true); SD.ask(view, false, "show-box"); feed(); if (!was.scene) requestAnimationFrame(loop);
  };
  SD.reel.test = { gone, during, timing, planOf, wants, paint, made, tidy, room: (n) => { ROOM = n; } };      /* 給 tests/ui.js 看裡面 */
})();

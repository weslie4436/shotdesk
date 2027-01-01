/* 挑片：同一個 cut 的 take 並排、同步播放，標通過或失敗原因；也可以接起來看前後順不順。 */
(() => {
  const SD = window.SD, h = SD.h, A = SD.app, R = SD.R, FPS = R.limits.fps;
  const P = { on: false, t: 0, len: 0, rate: 1, loop: true, sound: true };
  const tab = () => (A.ui.tab3 === "score" && !A.film.ladder ? "cmp" : A.ui.tab3 || "cmp");
  const vids = () => [...document.querySelectorAll(".takes video")];
  const ready = (s, c) => SD.takesOf(A.takes, s, c).filter((t) => t.state === "done");
  const cutOf = (t) => SD.cutOf(t) || {}, qa = (t) => (t && SD.qaOf(t, cutOf(t))) || [];
  /* 主機修過的就放修過的，你切回原本的就放原本的 */
  const src = (t) => { const id = SD.clipId(t, cutOf(t)); return t.url ? (id !== t.id && t.fix.url) || t.url : SD.home && SD.home.on() ? SD.home.media(id) : ""; };
  const used = (t, c) => Math.min(t.frames, Math.round((c.out - c.in) * FPS));      /* 片子裡用到幾格 */
  /* 先看哪一支：你點的、還沒判裡面機器挑出毛病最少的、已經通過的 */
  const cost = (t) => qa(t).reduce((n, q) => n + (q.level === "bad" ? 10 : q.level === "warn" ? 1 : 0), 0);
  const sel = (list) => list.find((t) => t.id === A.ui.take) || list.filter((t) => !t.verdict).sort((a, b) => cost(a) - cost(b))[0] || list.find((t) => t.verdict === "pass") || list[0];

  /* ---------- 同步播放：第一支是準的，其他跟著它 ---------- */
  let raf = 0;
  const paint = () => { const f = Math.floor(P.t * FPS + 0.01), r = document.querySelector("[data-scrub]"), o = document.querySelector("[data-tc]"), say = `${P.t.toFixed(2)} 秒　第 ${f + 1} 格`; if (r && (P.on || document.activeElement !== r)) r.value = f; if (o && o.textContent !== say) o.textContent = say; };
  const step = () => {
    const v = vids();
    if (!P.on || !v.length) { P.on = false; return; }
    const m = v[0];
    P.t = m.currentTime; paint();
    for (const x of v.slice(1)) if (Math.abs(x.currentTime - m.currentTime) > 0.06 && !x.seeking) x.currentTime = m.currentTime;
    if (m.ended || (m.duration && m.currentTime >= m.duration - 0.02)) { if (P.loop) { for (const x of v) x.currentTime = 0; for (const x of v) x.play().catch(() => {}); } else { stop(); return; } }
    raf = requestAnimationFrame(step);
  };
  const play = () => { const v = vids(); if (!v.length) return; P.on = true; for (const x of v) { x.playbackRate = P.rate; if (x.ended) x.currentTime = 0; x.play().catch(() => {}); } cancelAnimationFrame(raf); raf = requestAnimationFrame(step); SD.draw(); };
  const stop = () => { P.on = false; cancelAnimationFrame(raf); for (const x of vids()) x.pause(); SD.draw(); };
  const seek = (t) => { P.t = Math.max(0, Math.min(P.len || 99, t)); for (const x of vids()) x.currentTime = P.t; paint(); };
  const nudge = (n) => { if (P.on) stop(); seek((Math.round(P.t * FPS) + n + 0.02) / FPS); };
  const toggle = () => { if (tab() === "join") return J.on ? J.stop() : J.play(); return P.on ? stop() : play(); };

  /* ---------- 接起來看：兩個播放器輪流，下一段先載好，接點才不會卡 ---------- */
  const where = () => A.film.id + SD.scene().id;
  const J = {
    on: false, at: "", raf: 0, k: 0, segs: [], live: 0,
    list: () => { const s = SD.scene(), c = s.cuts[SD.cutAt()], now = sel(ready(s, c)); return s.cuts.map((x) => { const t = x === c && now ? now : SD.passed(A.takes, s, x); return t ? { cut: x.id, id: t.id, src: src(t), end: used(t, x) < t.frames ? used(t, x) / FPS : 0 } : { cut: x.id, id: "" }; }); },
    els: () => [...document.querySelectorAll(".joined video")],
    from: (k) => { const e = J.els(); J.k = k; J.live = 0; const a = J.segs[k], b = J.nextOf(k); if (!a || !e.length) return; e[0].src = a.src; if (b >= 0) e[1].src = J.segs[b].src; e[0].style.opacity = 1; e[1].style.opacity = 0; },
    nextOf: (k) => { for (let i = k + 1; i < J.segs.length; i++) if (J.segs[i].id) return i; return -1; },
    play: () => { const e = J.els(); J.segs = J.list(); const first = J.segs.findIndex((x) => x.id); if (first < 0 || !e.length) return; const c = SD.scene().cuts[SD.cutAt()], here = J.segs.findIndex((x) => x.cut === c.id); let k = here; for (let i = here - 1; i >= 0; i--) if (J.segs[i].id) { k = i; break; } if (!J.segs[k].id) k = first; J.from(k); J.go(); },
    /* iPhone 只准「手指按下去那一刻」碰過的播放器出聲，第二個要趁現在先載一次，不然播到下一段就停住 */
    go: () => { const e = J.els(); J.on = true; J.at = where(); e[1].load(); e[0].play().catch(() => {}); cancelAnimationFrame(J.raf); J.raf = requestAnimationFrame(J.watch); SD.draw(); },
    /* 後來剪短的，播到剪掉的地方就換下一段。走到別的板、別場戲就停，不然回來時按鈕寫著「停」，其實沒在播 */
    watch: () => { if (!J.on) return; const e = J.els(); if (!e.length || J.at !== where()) return J.stop(); const v = e.find((x) => x.style.opacity === "1"), q = J.segs[J.k]; if (v && q && q.end && v.currentTime >= q.end - 0.02) { v.pause(); J.ended(v); } J.raf = requestAnimationFrame(J.watch); },
    stop: () => { J.on = false; for (const x of J.els()) x.pause(); SD.draw(); },
    ended: (el) => { if (!J.on) return; const e = J.els(), other = el === e[0] ? e[1] : e[0], k = J.nextOf(J.k); if (k < 0) { J.on = false; SD.draw(); return; } J.k = k; other.style.opacity = 1; el.style.opacity = 0; other.play().catch(() => {}); const n = J.nextOf(k); if (n >= 0) { el.src = J.segs[n].src; el.load(); } SD.draw(); }
  };

  /* ---------- 判定 ---------- */
  const todo = () => A.film.scenes.flatMap((s) => s.cuts.map((c, i) => ({ s, c, i }))).filter((x) => SD.stateOf(x.s, x.i).key === "review");
  const go = (d) => { const all = A.film.scenes.flatMap((s) => s.cuts.filter((c) => ready(s, c).length).map((c) => ({ s, c }))), s = SD.scene(), k = all.findIndex((x) => x.s === s && x.c.id === A.ui.cut), n = all[(k + d + all.length) % all.length]; if (n) { stop(); P.t = 0; SD.go({ scene: n.s.id, cut: n.c.id, take: "" }); } };
  const left = () => { const s = SD.scene(); return ready(s, s.cuts[SD.cutAt()]).filter((x) => !x.verdict).length; };
  const back = (was) => ({ label: "復原", run: () => SD.unjudge(was) });
  const pass = (t) => {
    A.ui.take = t.id;
    if (t.verdict === "pass") { SD.judge(t.id, null); SD.draw(); return; }
    const was = SD.judge(t.id, "pass"), more = todo().length, s = SD.scene(), c = s.cuts[SD.cutAt()], n = c.all && ready(s, c).find((x) => !x.verdict);
    if (n) { A.ui.take = n.id; SD.draw(); return; }                    /* 驗證用的每一支都要判，判完自動跳下一支 */
    SD.say(`${SD.takeName(t.id)}通過，` + (more ? `還有 ${more} 個 cut 等你` : "都看完了"), back(was));
  };
  const keep = (t) => {
    const s = SD.scene(), i = SD.cutAt(), c = s.cuts[i], f = Math.floor(P.t * FPS + 0.01) + 1;
    if (P.on) stop();
    if (f < FPS) { SD.say("先把畫面停在要剪的地方。前面至少留 1 秒"); return; }
    if (used(t, c) - f < FPS) { SD.say("後面剩不到 1 秒，拍不成一支。往前一點再按，或整支用"); return; }
    const was = SD.judge(t.id, "pass"), n = SD.edit("只留前段", (film) => SD.keepTo(film, film.scenes.find((x) => x.id === s.id), i, f / FPS, SD.usedCuts(s)));
    SD.say(`${c.id} 留前 ${(f / FPS).toFixed(1)} 秒，後面變成 ${n.id}，會從這一格接著拍`, { label: "復原", run: () => { SD.undo(); SD.unjudge(was); } });
  };
  /* 標完留在這一支：才看得到怎麼修，也能再勾第二個原因 */
  const mark = (t, k) => {
    A.ui.take = t.id;
    const why = new Set(t.verdict === "fail" ? t.why : []), before = left();
    if (why.has(k)) why.delete(k); else why.add(k);
    const was = SD.judge(t.id, why.size ? "fail" : null, [...why]), st = SD.stateOf(SD.scene(), SD.cutAt()).key;
    if (before && !left() && st !== "pass") SD.say(st === "stuck" ? "這個 cut 的都不行，而且同樣設定已經跑滿次數，要先改東西" : "這個 cut 的都不行，下一晚會自動再跑", back(was));
    SD.draw();
  };

  const QA = { ok: ["pass", "good"], warn: ["review", "warn"], bad: ["fail", "bad"], none: ["short", "dim3"] };
  const odd = (t) => qa(t).filter((q) => q.level === "warn" || q.level === "bad");
  const jump = (q) => { if (P.on) stop(); if (tab() === "join") { J.stop(); A.ui.tab3 = "cmp"; SD.draw(); } requestAnimationFrame(() => { seek((Math.round(q.at * FPS) + 0.02) / FPS); const v = SD.small() && document.querySelector(".takebox"); if (v) v.scrollIntoView({ block: "start" }); }); };
  const big = (id) => { const src = SD.url(id); if (src) SD.ask(() => [h("img", { src, alt: "臉和手的放大圖", style: "width:100%;display:block;border-radius:2px" }), h("div", { class: "acts" }, SD.btn("關閉", SD.shut))]); };
  const check = (q, i) => {
    const [icon, tone] = QA[q.level] || QA.none, src = q.pic && SD.url(q.pic);
    return h("li", { key: q.key + i, class: tone }, SD.glyph(icon), h("div", null,
      q.at === undefined ? h("span", { style: tone === "good" || tone === "dim3" ? "color:var(--ink2)" : null }, q.text) : SD.btn(q.text, () => jump(q), { txt: true, title: "跳到這一格" }),
      src && h("figure", null, h("img", { src, alt: q.pair.join("、") + "的比較", loading: "lazy" }), h("figcaption", null, q.pair.map((x, k) => h("span", { key: k }, x))))));
  };
  /* 要看的先講，看不出來的收起來 */
  const checks = (t) => {
    const list = qa(t);
    if (!list.length) return h("p", { class: "sm dim" }, "還沒跑自動檢查。");
    const blind = list.filter((q) => q.level === "none" && q.key !== "hand"), rest = list.filter((q) => q.level !== "none"), src = t.sheet && SD.url(t.sheet);
    return h("div", { class: "col" },
      rest.length > 0 && h("ul", { class: "qa sm" }, rest.map(check)),
      blind.length > 0 && h("details", { class: "sm" }, h("summary", null, `還有 ${blind.length} 項機器看不出來`), h("ul", { class: "qa" }, blind.map(check))),
      src && h("figure", { class: "sheet" }, h("figcaption", { class: "sm dim" }, "臉和手放大，數字是第幾秒。手好不好機器不判，要你看"), h("button", { type: "button", onclick: () => big(t.sheet), title: "看大張的" }, h("img", { src, alt: "臉和手的放大圖", loading: "lazy" }))));
  };
  /* 主機修了什麼。修好的另外存一支，原來那支還在：切過去停在同一格，看得出差別。畫面上是哪一支，片子裡就用哪一支 */
  const swap = (t, on) => { if (P.on) stop(); J.on = false; SD.edit(on ? "用修過的" : "用原本的", (film) => { const x = film.scenes.find((s) => s.id === t.scene).cuts.find((k) => k.id === t.cut), raw = (x.raw || []).filter((id) => id !== t.id); if (!on) raw.push(t.id); if (raw.length) x.raw = raw; else delete x.raw; }); };
  const patched = (t, c) => {
    const f = t.fix || {}, did = f.did || [], not = f.not || [], on = SD.mended(t, c);
    if (!f.id && !not.length) return null;
    return h("div", { class: "col sec" }, h("div", { class: "row wrap" }, h("h3", { class: "grow" }, f.id ? "主機修過" : "主機沒修"), f.id && SD.seg(on, [{ key: true, label: "修過的" }, { key: false, label: "原本的" }], (v) => swap(t, v), { label: "用修過的還是原本的" })),
      did.length > 0 && h("ul", { class: "qa sm" + (on ? "" : " off") }, did.map((q, i) => check({ ...q, level: "ok" }, i))),
      not.length > 0 && h("ul", { class: "qa sm" }, not.map((q, i) => check({ ...q, level: "none" }, i))));
  };
  const panel = (t) => {
    if (!t) return h("div", { class: "insp" });
    const tip = t.verdict === "fail" ? t.why.map((k) => SD.FAIL[k]) : [], c = cutOf(t), n = used(t, c);
    return h("div", { class: "insp", key: t.id }, h("div", { class: "row" }, h("h2", null, SD.takeName(t.id)), t.verdict ? SD.st(t.verdict) : SD.st("review", "還沒看"), h("span", { class: "end dim" }, (t.frames / FPS).toFixed(1) + " 秒")),
      SD.btn(t.verdict === "pass" ? "已通過，按一下收回" : c.all ? "能用" : "就用這支", () => pass(t), { pri: t.verdict !== "pass", icon: "check" }),
      !c.all && SD.btn("只留到現在這一格", () => keep(t), { title: "前半段好、後半段壞的時候用：前面留下，後面變成新的 cut，晚上接著拍" }),
      n < t.frames - 1 && h("p", { class: "sm dim" }, `片子裡只用這支的前 ${(n / FPS).toFixed(1)} 秒`),
      t.fast && h("p", { class: "sm dim" }, "這支是快速預覽版拍的，畫質差一點，講話的嘴型也可能對不上。先看構圖和動作，後面幾輪是正常版。"),
      patched(t, c),
      h("div", { class: "col sec" }, h("h3", null, "不行，因為"), h("div", { class: "why" }, R.fails.map((f, i) => h("label", { key: f.key, class: "tick" }, h("input", { type: "checkbox", checked: t.verdict === "fail" && t.why.includes(f.key), onchange: (e) => { if (!e.target.matches(":focus-visible")) e.target.blur(); mark(t, f.key); } }), h("span", null, f.label), !SD.slim() && i < 10 && h("kbd", { title: "鍵盤按這個數字也可以" }, (i + 1) % 10))))),
      tip.length > 0 && h("div", { class: "col g4" }, tip.map((f) => h("p", { key: f.key, class: "sm" }, h("b", null, f.label + "："), f.fix))),
      SD.field("備註", SD.text(t.note, (v) => SD.noteTake(t.id, v), { area: 2, place: "例：第 40 格開始右手糊掉" })),
      h("hr"), h("h3", null, "自動檢查"), checks(t), h("p", { class: "sm dim3" }, "檢查只是提醒，好不好看還是你說了算。頭髮變長、鈕扣、年齡感這些它看不出來。"));
  };

  const compare = (s, c, list, t) => {
    if (P.key !== s.id + c.id) { P.key = s.id + c.id; P.t = 0; P.on = false; }
    P.len = Math.max(0, ...list.map((x) => x.frames / FPS));
    requestAnimationFrame(paint);
    const n = Math.round(P.len * FPS);
    return [
      h("div", { key: "takes", class: "takebox" }, h("div", { class: "takes" + (A.film.ratio === "16:9" ? " wide" : ""), style: { "--n": list.length } }, list.map((x) => h("div", { key: x.id, class: "take" + (x === t ? " on" : "") }, h("div", { class: "vid", onclick: () => { if (x === t) toggle(); else SD.go({ take: x.id }); } }, h("video", { src: src(x), playsinline: true, preload: "auto", muted: !(P.sound && x === t), ref: (el) => { el.muted = true; el.addEventListener("loadeddata", () => { if (P.t) el.currentTime = P.t; }); } }), h("span", { class: "lab" }, SD.takeName(x.id) + (x.fast ? "，預覽" : "") + (SD.mended(x, c) ? "，修過" : ""))), x.verdict ? SD.st(x.verdict, x.verdict === "fail" ? x.why.map((k) => SD.FAIL[k].label).join("、") : undefined) : SD.st("review", !qa(x).length ? "還沒看" : odd(x).length ? odd(x).length + " 處要看" : "沒發現問題"))))),
      h("div", { key: "scrub", class: "scrub" }, SD.btn("", toggle, { icon: P.on ? "pause" : "play", title: "播放（空白鍵）" }), SD.btn("", () => nudge(-1), { icon: "prev", bare: true, title: "前一格（←）" }), SD.btn("", () => nudge(1), { icon: "next", bare: true, title: "後一格（→）" }),
        h("span", { class: "track" }, h("input", { type: "range", min: 0, max: Math.max(1, n - 1), step: 1, "data-scrub": "", "aria-label": "時間", ref: (el) => { el.value = 0; }, oninput: (e) => { if (P.on) stop(); seek((+e.target.value + 0.02) / FPS); } }), odd(t).filter((q) => q.at !== undefined).map((q, k) => h("i", { key: t.id + k, style: { "--at": Math.min(1, (q.at * FPS) / Math.max(1, n - 1)) } }))), !SD.small() && h("span", { "data-tc": "", raw: true, class: "dim nw", style: "min-width:128px" }),
        h("span", { class: "row g4" }, SD.pickOne(String(P.rate), [["0.25", "¼ 速"], ["0.5", "半速"], ["1", "正常"]].map(([key, label]) => ({ key, label })), (v) => { P.rate = +v; for (const x of vids()) x.playbackRate = P.rate; SD.draw(); }, { label: "速度" }), !SD.small() && SD.btn("", () => { P.loop = !P.loop; SD.draw(); }, { icon: "loop", on: P.loop, title: "重複播放" }), SD.btn("", () => { P.sound = !P.sound; SD.draw(); }, { icon: "sound", on: P.sound, title: "選到的那支有聲音" })))
    ];
  };
  const joined = (s) => {
    J.segs = J.list();
    const miss = J.segs.filter((x) => !x.id).map((x) => x.cut);
    return [
      h("div", { key: "joined", class: "takebox" }, h("div", { class: "takes" + (A.film.ratio === "16:9" ? " wide" : ""), style: { "--n": 1 } }, h("div", { class: "take" }, h("div", { class: "vid joined", onclick: toggle }, [0, 1].map((i) => h("video", { key: "j" + i, playsinline: true, preload: "auto", style: "position:absolute;inset:0", onended: (e) => J.ended(e.currentTarget), ref: (el) => { if (i === 0) queueMicrotask(() => { if (!el.src) J.from(Math.max(0, J.segs.findIndex((x) => x.id))); }); } }))), h("span", { class: "dim nw" }, J.on ? "正在播 " + J.segs[J.k].cut : "通過的，照順序接起來")))),
      h("div", { key: "strip", class: "scrub wrap" }, SD.btn(J.on ? "停" : "從前一個 cut 開始播", toggle, { icon: J.on ? "stop" : "play", pri: !J.on }), J.segs.map((x, k) => SD.btn(x.cut + (x.id ? "" : " 沒有"), () => { J.from(k); J.go(); }, { key: x.cut, on: J.on && J.k === k, off: !x.id })), miss.length > 0 && h("span", { class: "sm dim" }, `${miss.join("、")} 還沒有通過的，會跳過去`))
    ];
  };

  /* ---------- 輸出：家裡的電腦照順序接成一支，還沒通過的 cut 用靜圖頂著 ---------- */
  const filmName = (m) => `${A.film.title || "還沒取名"}${/_SC\d{2}_/.test(m.id) ? " " + m.id.split("_")[1] : ""}${m.board ? " 分鏡" : ""} ${m.id.split("_").pop()}`;      /* board：灰模的分鏡，不是拍好的片 */
  const flaws = (m) => [m.hole && m.hole.length > 0 && `${m.hole.length} 個 cut 還沒通過，先用靜圖頂著：${m.hole.slice(0, 6).join("、")}${m.hole.length > 6 ? "…" : ""}`, m.bare && m.bare.length > 0 && `${m.bare.join("、")} 自己錄的底聲還沒傳到家裡，那幾場先沒有鋪，等一下再接一次`, m.nc > 0 && `有 ${m.nc} 句用了「只准非商用」的聲音，要拿去賺錢的話先換掉`].filter(Boolean);
  /* iPhone、iPad：先整支拿到手上，再交給「分享」。關掉視窗就不拿了 */
  let got = "";
  const grab = async (m, src) => {
    if (got) return;
    const mine = A.dialog; got = "正在拿"; SD.draw();
    try {
      const r = await fetch(src), all = +r.headers.get("content-length"), parts = []; if (!r.ok) throw new Error("拿不到，等一下再試");
      for (let n = 0, rd = r.body.getReader(); ; ) { const x = await rd.read(); if (x.done) break; if (A.dialog !== mine) { rd.cancel(); return; } parts.push(x.value); n += x.value.length; got = all ? `拿了 ${Math.floor((n / all) * 100)}%` : "正在拿"; SD.draw(); }
      SD.save(new Blob(parts, { type: "video/mp4" }), filmName(m) + ".mp4");
    } finally { got = ""; SD.draw(); }
  };
  const watch = SD.watchFilm = (m) => SD.ask(() => { const src = SD.home.on() ? SD.home.media(m.id) : ""; return [h("h2", null, filmName(m)), src ? h("video", { src, controls: true, playsinline: true, style: "max-width:100%;max-height:66dvh;margin:0 auto;background:#000" }) : h("p", { class: "dim" }, "片子放在家裡的電腦，連上才看得到。"), flaws(m).map((t) => h("p", { key: t, class: "sm warn" }, t)), h("p", { class: "sm dim" }, "放上網的時候要標明是 AI 生成的。"), h("div", { class: "acts" }, src && (SD.apple ? SD.btn(got || "存到這台裝置", () => SD.guard(grab(m, src)), { off: !!got }) : h("a", { class: "btn", href: src + "&save=" + encodeURIComponent(filmName(m) + ".mp4") }, "存到這台裝置")), SD.btn("關掉", SD.shut, { pri: true }))]; });
  const output = (s) => {
    const done = SD.mediaOf(A.film.id, "film").reverse(), jobs = A.jobs.filter((j) => j.kind === "join" && (j.state === "queued" || j.state === "running")), ask = (scene) => { SD.addJob("join", scene ? { scene } : {}); SD.say(SD.home && SD.home.on() ? "開始接了，好了會出現在這裡" : "記下來了，電腦接上後會接"); };
    return h("div", { class: "out", key: "out" }, h("div", { class: "row wrap" }, h("h3", { class: "grow" }, "輸出"), jobs.length > 0 && h("span", { class: "dim" }, jobs.some((j) => j.state === "running") ? "正在接" : "排進去了"), SD.btn("接這一場", () => ask(s.id), { off: A.film.demo || jobs.some((j) => j.scene === s.id) }), SD.btn("接整支片", () => ask(""), { off: A.film.demo || jobs.some((j) => !j.scene) })),
      A.film.demo ? h("p", { class: "sm dim" }, "示範片不能輸出，換成自己的片就可以。") : done.length > 0 && h("table", null, h("tbody", null, done.slice(0, 8).map((m) => h("tr", { key: m.id, class: "pickable", onclick: () => watch(m) }, h("td", { class: "nw" }, filmName(m)), h("td", { class: "sm dim", style: "width:100%" }, flaws(m)[0] || ""), h("td", { class: "r nw dim" }, SD.tc(m.dur || 0)), h("td", { class: "r nw dim" }, new Date(m.made).toLocaleString("zh-TW", { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit", hour12: false })))))));
  };

  const view = () => {
    const s = SD.scene(), i = SD.cutAt(), c = s && s.cuts[i], list = c ? ready(s, c) : [], t = sel(list), wait = todo().length, any = A.film.scenes.some((x) => x.cuts.some((y) => ready(x, y).length)), at = tab(), slim = SD.slim();
    if (!any && !A.film.ladder) return h("div", { class: "empty" }, h("h2", null, "還沒有 take 可以挑"), h("p", { class: "dim" }, "晚上跑完之後，隔天早上會在這裡。先把 cut 的料備齊。"), SD.btn("去佇列看今晚跑什麼", () => SD.go({ board: "queue" }), { pri: true }));
    const tabs = SD.seg(at, [{ key: "cmp", label: "並排比" }, { key: "join", label: slim ? "接起來" : "接起來看" }, ...(A.film.ladder ? [{ key: "score", label: "成績" }] : [])], (v) => { stop(); J.on = false; SD.go({ tab3: v }); });
    const head = h("div", { class: "head", key: "head" }, at === "score" ? h("h2", null, "驗證成績") : [SD.btn("", () => go(-1), { icon: "prev", bare: true, title: "上一個 cut（K）" }), h("h2", { class: "nw" }, s.id + " " + (c ? c.id : "")), SD.btn("", () => go(1), { icon: "next", bare: true, title: "下一個 cut（J）" }), !slim && c && h("span", { class: "dim cut1", style: "min-width:0" }, c.act)], h("span", { class: "end row" }, wait > 0 && !slim && h("span", { class: "nw" }, SD.st("review", wait + " 個等你看")), tabs));
    if (at === "score") return [head, SD.ladder.view()];
    if (!list.length && at !== "join") return [head, h("div", { class: "empty", key: "none" }, h("h2", null, c ? `${c.id} 還沒有 take` : "沒有 cut"), c && h("p", { class: "dim" }, SD.STATE[SD.stateOf(s, i).key].label + "。" + SD.whyOf(SD.stateOf(s, i), c)), wait > 0 && SD.btn("去下一個要看的", () => { const n = todo()[0]; SD.go({ scene: n.s.id, cut: n.c.id, take: "" }); }, { pri: true }))];
    const main = at === "join" ? joined(s) : compare(s, c, list, t), more = at === "join" ? output(s) : null;
    return SD.small() ? [head, h("div", { class: "body", key: "b" }, h("div", { style: "display:flex;flex-direction:column;height:min(58dvh,460px)" }, main), more || panel(t))] : [head, main, more];
  };
  const side = () => { const s = SD.scene(), c = s && s.cuts[SD.cutAt()]; return tab() === "score" ? null : panel(c && sel(ready(s, c))); };

  const keys = (e) => {
    const s = SD.scene(), c = s.cuts[SD.cutAt()], list = c ? ready(s, c) : [], t = sel(list), k = e.key.toLowerCase();
    if (k === " ") { toggle(); return true; } if (k === "arrowleft") { nudge(e.shiftKey ? -12 : -1); return true; } if (k === "arrowright") { nudge(e.shiftKey ? 12 : 1); return true; }
    if (k === "j") { go(1); return true; } if (k === "k") { go(-1); return true; } if (!t) return false;
    if (k === "tab") { const n = list[(list.indexOf(t) + (e.shiftKey ? list.length - 1 : 1)) % list.length]; SD.go({ take: n.id }); return true; }
    if (k === "enter") { pass(t); return true; }
    if (/^\d$/.test(k)) { const f = R.fails[(+k + 9) % 10]; if (f) mark(t, f.key); return true; }
    return false;
  };
  SD.boards.push({ key: "pick", label: "挑片", icon: "pick", view, side, keys, leave: stop, count: () => todo().length, inline: true });
})();

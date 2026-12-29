/* 挑片：同一個 cut 的 take 並排、同步播放，標通過或失敗原因；也可以接起來看前後順不順。 */
(() => {
  const SD = window.SD, h = SD.h, A = SD.app, R = SD.R, FPS = R.limits.fps;
  const P = { on: false, t: 0, len: 0, rate: 1, loop: true, sound: true };
  const vids = () => [...document.querySelectorAll(".takes video")];
  const ready = (s, c) => SD.takesOf(A.takes, s, c).filter((t) => t.state === "done");
  const src = (t) => t.url || (SD.home && SD.home.on() ? SD.home.media(t.id) : "");
  const sel = (list) => list.find((t) => t.id === A.ui.take) || list.find((t) => !t.verdict) || list.find((t) => t.verdict === "pass") || list[0];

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
  const toggle = () => { if (A.ui.join) return J.on ? J.stop() : J.play(); return P.on ? stop() : play(); };

  /* ---------- 接起來看：兩個播放器輪流，下一段先載好，接點才不會卡 ---------- */
  const J = {
    on: false, k: 0, segs: [], live: 0,
    list: () => { const s = SD.scene(), c = s.cuts[SD.cutAt()], now = sel(ready(s, c)); return s.cuts.map((x) => { const t = x === c && now ? now : SD.passed(A.takes, s, x); return t ? { cut: x.id, id: t.id, src: src(t), dur: t.frames / FPS } : { cut: x.id, id: "" }; }); },
    els: () => [...document.querySelectorAll(".joined video")],
    from: (k) => { const e = J.els(); J.k = k; J.live = 0; const a = J.segs[k], b = J.nextOf(k); if (!a || !e.length) return; e[0].src = a.src; if (b >= 0) e[1].src = J.segs[b].src; e[0].style.opacity = 1; e[1].style.opacity = 0; },
    nextOf: (k) => { for (let i = k + 1; i < J.segs.length; i++) if (J.segs[i].id) return i; return -1; },
    play: () => { const e = J.els(); J.segs = J.list(); const first = J.segs.findIndex((x) => x.id); if (first < 0 || !e.length) return; const c = SD.scene().cuts[SD.cutAt()], here = J.segs.findIndex((x) => x.cut === c.id); let k = here; for (let i = here - 1; i >= 0; i--) if (J.segs[i].id) { k = i; break; } if (!J.segs[k].id) k = first; J.from(k); J.on = true; e[0].play().catch(() => {}); SD.draw(); },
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
    if (t.verdict === "pass") { SD.judge(t.id, null, [], t.note || ""); SD.draw(); return; }
    const was = SD.judge(t.id, "pass", [], t.note || ""), more = todo().length;
    SD.say(`${SD.takeName(t.id)}通過，` + (more ? `還有 ${more} 個 cut 等你` : "都看完了"), back(was));
  };
  /* 標完留在這一支：才看得到怎麼修，也能再勾第二個原因 */
  const mark = (t, k) => {
    A.ui.take = t.id;
    const why = new Set(t.verdict === "fail" ? t.why : []), before = left();
    if (why.has(k)) why.delete(k); else why.add(k);
    const was = SD.judge(t.id, why.size ? "fail" : null, [...why], t.note || ""), st = SD.stateOf(SD.scene(), SD.cutAt()).key;
    if (before && !left() && st !== "pass") SD.say(st === "stuck" ? "這個 cut 的都不行，而且同樣設定已經跑滿次數，要先改東西" : "這個 cut 的都不行，下一晚會自動再跑", back(was));
    SD.draw();
  };

  const QA = { ok: ["pass", "good"], warn: ["review", "warn"], bad: ["fail", "bad"], none: ["short", "dim3"] };
  const odd = (t) => ((t && t.qa) || []).filter((q) => q.level === "warn" || q.level === "bad");
  const jump = (q) => { if (P.on) stop(); if (A.ui.join) { J.stop(); A.ui.join = false; SD.draw(); } requestAnimationFrame(() => { seek((Math.round(q.at * FPS) + 0.02) / FPS); const v = SD.small() && document.querySelector(".takebox"); if (v) v.scrollIntoView({ block: "start" }); }); };
  const big = (id) => { const src = SD.url(id); if (src) SD.ask(() => [h("img", { src, alt: "臉和手的放大圖", style: "width:100%;display:block;border-radius:2px" }), h("div", { class: "acts" }, SD.btn("關閉", SD.shut))]); };
  const check = (q, i) => {
    const [icon, tone] = QA[q.level] || QA.none, src = q.pic && SD.url(q.pic);
    return h("li", { key: q.key + i, class: tone }, SD.glyph(icon), h("div", null,
      q.at === undefined ? h("span", { style: tone === "good" || tone === "dim3" ? "color:var(--ink2)" : null }, q.text) : SD.btn(q.text, () => jump(q), { txt: true, title: "跳到這一格" }),
      src && h("figure", null, h("img", { src, alt: q.pair.join("、") + "的比較", loading: "lazy" }), h("figcaption", null, q.pair.map((x, k) => h("span", { key: k }, x))))));
  };
  /* 要看的先講，看不出來的收起來 */
  const checks = (t) => {
    if (!t.qa || !t.qa.length) return h("p", { class: "sm dim" }, "還沒跑自動檢查。");
    const blind = t.qa.filter((q) => q.level === "none" && q.key !== "hand"), rest = t.qa.filter((q) => q.level !== "none"), src = t.sheet && SD.url(t.sheet);
    return h("div", { class: "col" },
      rest.length > 0 && h("ul", { class: "qa sm" }, rest.map(check)),
      blind.length > 0 && h("details", { class: "sm" }, h("summary", null, `還有 ${blind.length} 項機器看不出來`), h("ul", { class: "qa" }, blind.map(check))),
      src && h("figure", { class: "sheet" }, h("figcaption", { class: "sm dim" }, "臉和手放大，數字是第幾秒。手好不好機器不判，要你看"), h("button", { type: "button", onclick: () => big(t.sheet), title: "看大張的" }, h("img", { src, alt: "臉和手的放大圖", loading: "lazy" }))));
  };
  const panel = (t) => {
    if (!t) return h("div", { class: "insp" });
    const tip = t.verdict === "fail" ? t.why.map((k) => SD.FAIL[k]) : [];
    return h("div", { class: "insp", key: t.id }, h("div", { class: "row" }, h("h2", null, SD.takeName(t.id)), t.verdict ? SD.st(t.verdict) : SD.st("review", "還沒看"), h("span", { class: "end dim" }, (t.frames / FPS).toFixed(1) + " 秒")),
      SD.btn(t.verdict === "pass" ? "已通過，按一下收回" : "就用這支", () => pass(t), { pri: t.verdict !== "pass", icon: "check" }),
      h("div", { class: "col sec" }, h("h3", null, "不行，因為"), h("div", { class: "why" }, R.fails.map((f, i) => h("label", { key: f.key, class: "tick" }, h("input", { type: "checkbox", checked: t.verdict === "fail" && t.why.includes(f.key), onchange: (e) => { if (!e.target.matches(":focus-visible")) e.target.blur(); mark(t, f.key); } }), h("span", null, f.label), !SD.slim() && h("kbd", { title: "鍵盤按這個數字也可以" }, (i + 1) % 10))))),
      tip.length > 0 && h("div", { class: "col g4" }, tip.map((f) => h("p", { key: f.key, class: "sm" }, h("b", null, f.label + "："), f.fix))),
      SD.field("備註", SD.text(t.note, (v) => { t.note = v; SD.draw(); }, { area: 2, place: "例：第 40 格開始右手糊掉", more: { onchange: () => SD.judge(t.id, t.verdict, t.why, t.note) } })),
      h("hr"), h("h3", null, "自動檢查"), checks(t), h("p", { class: "sm dim3" }, "檢查只是提醒，好不好看還是你說了算。頭髮變長、鈕扣、年齡感這些它看不出來。"));
  };

  const compare = (s, c, list, t) => {
    if (P.key !== s.id + c.id) { P.key = s.id + c.id; P.t = 0; P.on = false; }
    P.len = Math.max(0, ...list.map((x) => x.frames / FPS));
    requestAnimationFrame(paint);
    const n = Math.round(P.len * FPS);
    return [
      h("div", { key: "takes", class: "takebox" }, h("div", { class: "takes" + (A.film.ratio === "16:9" ? " wide" : ""), style: { "--n": list.length } }, list.map((x) => h("div", { key: x.id, class: "take" + (x === t ? " on" : "") }, h("div", { class: "vid", onclick: () => { if (x === t) toggle(); else SD.go({ take: x.id }); } }, h("video", { src: src(x), playsinline: true, preload: "auto", muted: !(P.sound && x === t), ref: (el) => { el.muted = true; el.addEventListener("loadeddata", () => { if (P.t) el.currentTime = P.t; }); } }), h("span", { class: "lab" }, SD.takeName(x.id))), x.verdict ? SD.st(x.verdict, x.verdict === "fail" ? x.why.map((k) => SD.FAIL[k].label).join("、") : undefined) : SD.st("review", "還沒看"))))),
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
      h("div", { key: "strip", class: "scrub wrap" }, SD.btn(J.on ? "停" : "從前一個 cut 開始播", toggle, { icon: J.on ? "stop" : "play", pri: !J.on }), J.segs.map((x, k) => SD.btn(x.cut + (x.id ? "" : " 沒有"), () => { J.from(k); J.on = true; const e = J.els(); e[0].play().catch(() => {}); SD.draw(); }, { key: x.cut, on: J.on && J.k === k, off: !x.id })), miss.length > 0 && h("span", { class: "sm dim" }, `${miss.join("、")} 還沒有通過的，會跳過去`))
    ];
  };

  const view = () => {
    const s = SD.scene(), i = SD.cutAt(), c = s.cuts[i], list = c ? ready(s, c) : [], t = sel(list), wait = todo().length, any = A.film.scenes.some((x) => x.cuts.some((y) => ready(x, y).length));
    if (!any) return h("div", { class: "empty" }, h("h2", null, "還沒有 take 可以挑"), h("p", { class: "dim" }, "晚上跑完之後，隔天早上會在這裡。先把 cut 的料備齊。"), SD.btn("去佇列看今晚跑什麼", () => SD.go({ board: "queue" }), { pri: true }));
    const head = h("div", { class: "head", key: "head" }, SD.btn("", () => go(-1), { icon: "prev", bare: true, title: "上一個 cut（K）" }), h("h2", { class: "nw" }, s.id + " " + (c ? c.id : "")), SD.btn("", () => go(1), { icon: "next", bare: true, title: "下一個 cut（J）" }), !SD.slim() && c && h("span", { class: "dim cut1", style: "min-width:0" }, c.act), h("span", { class: "end row" }, wait > 0 && !SD.slim() && h("span", { class: "nw" }, SD.st("review", wait + " 個等你看")), SD.seg(A.ui.join ? "join" : "cmp", [{ key: "cmp", label: "並排比" }, { key: "join", label: "接起來看" }], (v) => { stop(); J.on = false; SD.go({ join: v === "join" }); })));
    if (!list.length && !A.ui.join) return [head, h("div", { class: "empty", key: "none" }, h("h2", null, c ? `${c.id} 還沒有 take` : "沒有 cut"), c && h("p", { class: "dim" }, SD.STATE[SD.stateOf(s, i).key].label + "。" + SD.whyOf(SD.stateOf(s, i), c)), wait > 0 && SD.btn("去下一個要看的", () => { const n = todo()[0]; SD.go({ scene: n.s.id, cut: n.c.id, take: "" }); }, { pri: true }))];
    const main = A.ui.join ? joined(s) : compare(s, c, list, t);
    return SD.small() ? [head, h("div", { class: "body", key: "b" }, h("div", { style: "display:flex;flex-direction:column;height:min(58dvh,460px)" }, main), !A.ui.join && panel(t))] : [head, main];
  };
  const side = () => { const s = SD.scene(), c = s.cuts[SD.cutAt()]; return panel(c && sel(ready(s, c))); };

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

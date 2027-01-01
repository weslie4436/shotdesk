/* 聽聲音：台詞清單和時間軸。聲音決定節奏，切點跟著聲音走。 */
(() => {
  const SD = window.SD, h = SD.h, A = SD.app, R = SD.R;
  const KIND = Object.fromEntries(R.kinds.map((k) => [k.key, k.label]));
  const SRC = { est: "估計", rec: "你錄的", up: "你傳的", tts: "機器唸的" };
  const pps = () => A.ui.pps || (SD.small() ? 46 : 64);
  const line = () => { const s = SD.scene(); return s && s.lines.find((l) => l.id === A.ui.line); };
  const edit = SD.editScene;
  const setLine = (id, label, v, key) => edit(label, (s) => Object.assign(s.lines.find((l) => l.id === id), v), key ? key + id : "");
  const full = (s, l) => SD.full(A.film.id, s.id, l.id);
  SD.now = (t) => { const s = SD.scene(); if (!s) return ""; const l = s.lines.filter((x) => t >= x.at && t < x.at + x.dur).map((x) => x.id), c = s.cuts.find((x) => t >= x.in && t < x.out); return l.join() + "/" + (c ? c.id : ""); };
  const hot = (id) => SD.sound.playing && (SD.sound.now || "").split("/")[0].split(",").includes(id);

  /* 放進聲音：list 是 [{ id 哪一句, dur, audio, src }]。排好之後沒動過的，照真的長度重切一次（SD.recut），cut 才會在 3 到 5 秒；動過的只把後面整串推開 */
  const give = SD.giveSounds = (s, list, label) => SD.edit(label, (f) => {
    const sc = f.scenes.find((x) => x.id === s.id), of = (g) => sc.lines.find((y) => y.id === g.id), all = list.filter(of);
    if (!SD.recut(sc, all, A.lib.people, SD.usedCuts(sc), SD.hallOf(sc), SD.follow)) for (const g of all) { const x = of(g); x.audio = g.audio; x.src = g.src; if (Math.abs(g.dur - x.dur) > 0.01) SD.setDur(sc, g.id, g.dur); }
    for (const g of all) SD.ladder.sameVoice(A.film, of(g));
  });
  /* 換掉一句的聲音：長度跟著真的聲音走，後面整串一起推 */
  const useSound = (s, l, id, dur, src) => {
    const now = (A.film.scenes.find((x) => x.id === s.id) || s).lines.find((x) => x.id === l.id), d = dur - (now || l).dur;
    if (!now) return SD.say("錄好了，但那一句已經刪掉，就沒有放進去");
    give(s, [{ id: l.id, dur, audio: id, src }], "換聲音");
    if (Math.abs(d) > 0.05) SD.say(`這句${d > 0 ? "變長" : "變短"} ${Math.abs(d).toFixed(1)} 秒，後面的台詞和切點一起跟著移了`);
  };
  SD.useSound = useSound;
  const tagOf = (s, l) => `sound/${l.id}/${s.id}`;
  const record = (s, l) => SD.sound.record(tagOf(s, l), async (b) => { const r = await SD.addSound(full(s, l), b); useSound(s, l, r.id, r.dur, "rec"); });

  /* ---------- 時間軸 ---------- */
  const timeline = (s) => {
    const len = Math.max(SD.sceneEnd(s), 6), T = SD.sound, k = pps(), ci = SD.cutAt(), cut = s.cuts[ci];
    const step = k > 90 ? 1 : k > 34 ? 2 : 5, marks = [];
    requestAnimationFrame(T.head);
    for (let t = 0; t <= len; t += step) marks.push(t);
    const lanes = [["say", "對白", (l) => l.kind === "say" && !l.face.startsWith("off")], ["off", "畫面外", (l) => l.kind === "say" && /^off[lr]/.test(l.face)], ["mind", "旁白", (l) => l.kind === "say" && l.face === "offm"], ["breath", "呼吸", (l) => l.kind === "breath"], ["fx", "音效", (l) => l.kind === "fx"], ["room", "環境", (l) => l.kind === "room"]]
      .filter(([key, , f]) => key === "say" || key === "breath" || s.lines.some(f));
    const seek = (e) => {
      const box = e.currentTarget.closest(".tl-in").getBoundingClientRect(), lab = SD.small() ? 44 : 58;
      const t = Math.min(len, Math.max(0, (e.clientX - box.left - lab) / k)); T.seek(t); SD.draw();
    };
    const clip = (l) => {
      const pk = l.audio && T.peaks(l.audio), est = !l.audio;
      return h("div", {
        key: l.id, class: "at clip" + (est ? " est" : "") + (l.face.startsWith("off") ? " off" : "") + (A.ui.line === l.id ? " on" : ""), style: { "--a": l.at, "--d": l.dur }, title: (l.name || SD.nameOf(l.who) || "") + " " + SD.saidText(l),
        onpointerdown: (e) => { SD.go({ line: l.id }); const from = l.at; SD.drag(e, (dx) => { const t = Math.max(0, Math.round((from + dx / k) * 24) / 24); setLine(l.id, "移動台詞", { at: SD.r2(t) }, "drag"); }, (moved) => { if (!moved && SD.small()) SD.go({ line: l.id, sheet: true }); }); }
      }, pk && h("svg", { viewBox: `0 0 ${pk.length} 2`, preserveAspectRatio: "none" }, h("path", { fill: "currentColor", d: "M0 1" + pk.map((v, i) => `L${i} ${(1 - v * 0.9).toFixed(2)}`).join("") + `L${pk.length} 1` + pk.map((v, i) => `L${pk.length - 1 - i} ${(1 + pk[pk.length - 1 - i] * 0.9).toFixed(2)}`).join("") + "Z" })),
      h("span", null, SD.saidText(l) || (l.kind === "say" ? "" : KIND[l.kind])),
      est && h("div", { class: "grip", onpointerdown: (e) => { SD.go({ line: l.id }); const from = l.dur; SD.drag(e, (dx) => { const d = Math.max(0.3, SD.r2(from + dx / k)); edit("改長度", (sc) => SD.setDur(sc, l.id, d), "dur" + l.id); }); } }));
    };
    return h("div", { class: "tl", "data-head": "", style: { "--pps": k, "--len": len, "--t": T.at } },
      h("div", { class: "tl-bar" },
        SD.btn("", () => { const c = [...s.cuts].reverse().find((x) => x.in < T.at - 0.3); T.seek(c ? c.in : 0); SD.draw(); }, { icon: "prev", bare: true, title: "回到前一個切點" }),
        SD.btn("", () => (T.playing ? T.stop() : SD.guard(T.play(s, T.at >= len - 0.05 ? 0 : T.at, len))), { icon: T.playing ? "pause" : "play", title: "播放整場（空白鍵）" }),
        SD.btn("", () => { const c = s.cuts.find((x) => x.in > T.at + 0.05); if (c) { T.seek(c.in); SD.draw(); } }, { icon: "next", bare: true, title: "到下一個切點" }),
        h("span", { class: "time" }, h("span", { "data-now": "", raw: true, ref: () => requestAnimationFrame(T.head) }), !SD.small() && h("span", { class: "dim3" }, " / " + SD.tc(len))),
        SD.btn(SD.slim() ? "" : "在這裡切開", () => { const i = s.cuts.findIndex((c) => T.at > c.in && T.at < c.out); const c = s.cuts[i]; if (!c || T.at - c.in < 1 || c.out - T.at < 1) return SD.say("播放頭離前後切點至少要 1 秒，才切得開"); edit("切開 " + c.id, (sc) => { const n = SD.splitCut(sc, i, SD.snap(sc, T.at), SD.usedCuts(sc)); if (n) A.ui.cut = n.id; }); }, { icon: "split", title: "在播放頭的位置多切一刀" }),
        SD.btn(SD.slim() ? "" : "跟下一個合併", () => { const a = s.cuts[ci], b = s.cuts[ci + 1]; edit(`合併 ${a.id} 和 ${b.id}`, (sc) => SD.mergeCut(sc, ci)); }, { icon: "merge", title: "把選到的 cut 和下一個併成一個", off: !cut || ci >= s.cuts.length - 1 }),
        h("span", { class: "end row g4" }, SD.btn("", () => SD.go({ pps: Math.max(20, k * 0.75) }), { icon: "minus", bare: true, title: "縮小" }), SD.btn("", () => SD.go({ pps: Math.min(220, k * 1.33) }), { icon: "plus", bare: true, title: "放大" }))),
      h("div", { class: "tl-scroll" }, h("div", { class: "tl-in" },
        h("div", { class: "tl-row ruler", onpointerdown: (e) => { seek(e); const el = e.currentTarget; SD.drag(e, (dx, dy, v) => seek({ currentTarget: el, clientX: v.clientX })); } }, h("i", null, "秒"), marks.map((t) => h("b", { key: "m" + t, style: { "--a": t } }, t))),
        h("div", { class: "tl-row cuts" }, h("i", null, "cut"),
          s.cuts.map((c, i) => { const d = c.out - c.in, odd = SD.offLength(c); return h("div", { key: c.id, class: "at tcut" + (c.id === A.ui.cut ? " on" : ""), style: { "--a": c.in, "--d": d }, onclick: () => { SD.go({ cut: c.id, line: "" }); if (!T.playing) { T.seek(c.in); SD.draw(); } } }, SD.pic(SD.frameOf(s, i, "first", 120).src), h("span", { class: "sm" }, h("b", null, c.id), h("br"), h("span", { class: odd ? "warn" : "dim" }, d.toFixed(1) + " 秒"), h("br"), h("span", { class: "dim cut1" }, c.act))); }),
          s.cuts.slice(0, -1).map((c, i) => h("div", { key: "k" + c.id, class: "knife", style: { "--a": c.out }, title: "拖曳改切點", role: "slider", "aria-label": `${c.id} 和下一個 cut 的切點`, "aria-valuenow": c.out, tabindex: 0,
            onkeydown: (e) => { const d = { ArrowLeft: -1 / 24, ArrowRight: 1 / 24 }[e.key]; if (d) { e.preventDefault(); e.stopPropagation(); edit("移動切點", (sc) => SD.moveEdge(sc, i, sc.cuts[i].out + d * (e.shiftKey ? 12 : 1)), "knife" + c.id); } },
            onpointerdown: (e) => { const from = c.out; SD.drag(e, (dx) => edit("移動切點", (sc) => SD.moveEdge(sc, i, SD.snap(sc, from + dx / k, 6 / k)), "knife" + c.id)); } }))),
        lanes.map(([key, label, f]) => h("div", { key, class: "tl-row " + key }, h("i", null, label), s.lines.filter(f).map(clip))),
        s.cuts.slice(0, -1).map((c) => h("div", { key: "g" + c.id, class: "guide", style: { "--a": c.out } })),
        h("div", { class: "tl-head" }))));
  };

  /* ---------- 機器唸的聲音：唸好了問一聲再放，改過詞的不算數 ---------- */
  const VOICED = ["say", "breath"], going = (j) => j.state === "queued" || j.state === "running";
  /* 詞改過、語氣改過，機器唸的那段就是舊的。你自己錄的、照你演的換聲音，語氣是你演的，不算 */
  const aged = (l, id) => { const m = A.media.get(id); return !m || m.text === undefined ? "" : m.text !== SD.saidText(l) ? "舊的詞" : m.how && l.kind === "say" && m.by !== "alike" && SD.tellOf(m) !== SD.tellOf(l) ? "舊的語氣" : ""; };
  const same = (l, id) => !aged(l, id);
  const tell = (l) => [l.how !== "chat" || !l.mood ? (SD.HOW[l.how] || SD.HOW.chat).label : "", l.mood].filter(Boolean).join("，");
  /* 往哪邊講。平常兩個人互相看不用寫；劇本指定了「（對小安）」就寫出來 */
  const toWho = (l) => (!l.to || l.to === l.who ? "" : SD.who(l.to) ? SD.nameOf(l.to) : l.to), way = (l) => (l.kind !== "say" ? "" : l.face !== "mate" ? SD.FACE[l.face].label : toWho(l) && "對" + toWho(l));
  const stale = (l) => !!l.audio && !same(l, l.audio);
  const readFor = SD.readsOf = (s, l) => SD.mediaOf(full(s, l), "voice").filter((m) => /_V\d+$/.test(m.id) && same(l, m.id));
  /* 好幾個版本先用哪一個：機器聽過一遍，沒標「可能唸錯」的先用，都有標就用標最少的，一樣多用先唸的。其他版本都留著，點那一句可以換 */
  const best = SD.bestRead = (list) => { const n = (m) => [...(m.off || "")].length; return list.reduce((a, m) => (a && n(a) <= n(m) ? a : m), null); };
  /* 還沒有聲音、或詞改過的那幾句 */
  const unsaid = SD.unsaid = (s) => s.lines.filter((l) => VOICED.includes(l.kind) && (!l.audio || stale(l)) && (l.text || "").trim());
  const putVoices = (s, list) => {
    give(s, list.map(({ l, m }) => ({ id: l.id, dur: m.dur, audio: m.id, src: "tts" })), "放進機器唸的聲音");
    SD.say(`放進 ${list.length} 句，切點跟著聲音移了`, { label: "復原", run: SD.undo });
  };
  const voices = (s) => {
    if (SD.auto.busy(s)) return null;                       /* 自動接下去的時候，上面那一行在講 */
    const need = s.lines.filter((l) => VOICED.includes(l.kind) && (!l.audio || stale(l))), jobs = A.jobs.filter((j) => j.kind === "voice" && j.scene === s.id && going(j));
    const ready = need.map((l) => ({ l, m: best(readFor(s, l)) })).filter((x) => x.m), rest = need.filter((l) => !readFor(s, l).length && !jobs.some((j) => j.line === l.id) && (l.text || "").trim()), old = rest.filter(stale).length;
    if (!ready.length && !jobs.length && !rest.length) return null;
    const words = [ready.length && `機器唸好 ${ready.length} 句，還沒放進去`, jobs.length && (SD.home && SD.home.on() ? (jobs.every((j) => j.away) ? `${jobs.length} 句${jobs.every((j) => j.sent) ? "交給雲端錄了，錄好會出現在這裡" : "等交給雲端錄（這台沒有聲音引擎）"}` : `還在唸 ${jobs.length} 句`) : `${jobs.length} 句等電腦接上再唸`), rest.length && `${rest.length} 句還沒有聲音${old ? `（${old} 句是詞改過了）` : ""}`].filter(Boolean).join("，");
    return h("div", { class: "row wrap bar", key: "voices" }, h("span", { class: "grow sm" }, words), ready.length > 0 && SD.btn("放進去", () => putVoices(s, ready), { pri: true }), rest.length > 0 && SD.btn(`請機器唸 ${rest.length} 句`, () => { for (const l of rest) SD.addJob("voice", { scene: s.id, line: l.id }); SD.say(SD.home && SD.home.on() ? "排進去了，唸好會在這裡問你" : "記下來了，電腦接上後會唸"); }));
  };

  /* ---------- 台詞清單 ---------- */
  const list = (s) => {
    const small = SD.small(), slim = SD.slim();
    if (!s.lines.length) return h("div", { class: "lines" }, h("div", { class: "empty" }, h("h2", null, "還沒有台詞"), h("p", { class: "dim" }, "先到「寫戲」把劇本寫好，按「照劇本排時間」，每句會先用語速估一個長度，切點也會先切好。等聲音真的錄好或機器唸好，長度會自動換成真的。"), SD.btn("去寫戲", () => SD.go({ board: "write" }), { pri: true })));
    return h("div", { class: "lines" }, voices(s), h("table", null,
      !slim && h("thead", null, h("tr", null, h("th", null, "時間"), h("th", null, "誰"), h("th", null, "台詞"), h("th", null, "怎麼講"), h("th", null, "方向"), h("th", { class: "r" }, "秒"), h("th", null, A.film.demo ? "聲音（示範）" : "聲音"))),
      h("tbody", null, [...s.lines].sort((a, b) => a.at - b.at).map((l) => {
        const who = l.name || (l.who ? SD.nameOf(l.who) : ""), kind = l.kind === "say" ? null : KIND[l.kind];
        const play = SD.btn("", (e) => { e.stopPropagation(); if (SD.sound.solo === l.id) SD.sound.stop(); else SD.guard(SD.sound.one(l)); }, { icon: "play", bare: true, title: "只聽這句" });
        const sound = l.audio ? h("span", { class: "row g4" }, play, !A.film.demo && h("span", { class: "sm nw " + (stale(l) || (A.media.get(l.audio) || {}).off ? "warn" : "dim") }, aged(l, l.audio) || ((A.media.get(l.audio) || {}).off ? "可能唸錯" : SRC[l.src]) || "")) : h("span", { class: "dim3 sm nw" }, l.kind === "say" ? "還沒有" : "可不放");
        const pick = { class: "pickable" + (hot(l.id) ? " now" : ""), "aria-selected": String(A.ui.line === l.id), key: l.id, onclick: () => { SD.go({ line: l.id, sheet: small }); if (!SD.sound.playing) { SD.sound.seek(l.at); SD.draw(); } } };
        if (slim) return h("tr", pick, h("td", { class: "dim sm nw" }, SD.tc(l.at)), h("td", { style: "width:100%" }, h("span", { class: "dim sm" }, [kind || who, l.kind === "say" && (l.how !== "chat" || l.mood) && tell(l), way(l)].filter(Boolean).join("，")), h("br"), SD.saidText(l)), h("td", null, l.audio ? play : h("span", { class: "dim3 sm nw" }, l.dur.toFixed(1) + " 秒")));
        return h("tr", pick, h("td", { class: "dim nw" }, SD.tc(l.at)), h("td", { class: "nw" }, kind ? h("span", { class: "dim" }, kind) : who), h("td", { style: "width:100%" }, SD.saidText(l)), h("td", { class: "dim" }, h("div", { class: "tell" }, l.kind === "say" ? tell(l) : "")), h("td", { class: "nw dim" }, way(l)), h("td", { class: "r nw" + (l.audio ? "" : " dim3") }, l.audio ? "" : "約 ", l.dur.toFixed(1)), h("td", null, sound));
      }))));
  };
  const view = () => {
    const s = SD.scene(), small = SD.small(), notes = SD.notices(s);
    const add = SD.btn(small ? "" : "加一句", () => { const at = SD.r2(SD.sound.at); edit("加一句", (sc) => { const id = SD.nextId(sc.lines, "L", 3, 10); sc.lines.push({ id, kind: "say", who: sc.cuts[0] && sc.cuts[0].who[0] || "", name: "", text: "", how: "chat", face: "mate", at, dur: 1, src: "est", audio: null }); A.ui.line = id; A.ui.sheet = small; }); }, { icon: "plus", title: "在播放頭的位置加一句" });
    return [
      h("div", { class: "head" }, SD.sceneName(s),
        !small && s.cuts.length > 0 && h("span", { class: "dim" }, `${s.cuts.length} 個 cut，${SD.sceneEnd(s).toFixed(1)} 秒`), notes.length > 0 && SD.btn(notes.length + " 個提醒", () => SD.ask(() => [h("h2", null, "提醒"), h("ul", { class: "col" }, notes.map((n) => h("li", null, n.text))), h("p", { class: "dim" }, "都只是提醒，不會擋你。"), h("div", { class: "acts" }, SD.btn("知道了", SD.shut, { pri: true }))]), { icon: "warn", bare: true }),
        h("span", { class: "end row" }, s.cuts.length > 0 && SD.btn(small ? "" : "看分鏡", () => SD.reel(s), { icon: "film", title: "大畫面看這一場：灰模跟著聲音走" }), add)), SD.auto.bar(s),
      h("div", { class: "sound" }, list(s), timeline(s))
    ];
  };

  /* 從上往下看的小圖：人在中間、鏡頭在下面，點一個方向就是往那邊講。「對方」是跟他講話的那個人，站在哪裡都看過去 */
  const facePad = (l) => {
    const pos = { mate: [40, 30], cam: [118, 92], left: [58, 74], right: [178, 74], down: [118, 60], away: [118, 14], offl: [22, 104], offr: [214, 104], offm: [196, 14] };
    return h("svg", { class: "face", viewBox: "0 0 236 128", role: "group", "aria-label": "往哪個方向講" },
      h("path", { d: "M40 124 L118 36 L196 124", fill: "none", stroke: "var(--line2)" }), h("circle", { cx: 118, cy: 38, r: 11, fill: "var(--clip)", stroke: "var(--ink2)" }), h("rect", { x: 108, y: 112, width: 20, height: 13, rx: 2, fill: "var(--ink2)" }),
      R.face.map((f) => { const [x, y] = pos[f.key], on = l.face === f.key, t = { mate: "對方", cam: "鏡頭", left: "左", right: "右", down: "低頭", away: "背對", offl: "外左", offr: "外右", offm: "旁白" }[f.key], w = t.length * 13 + 12; return h("g", { key: f.key, onclick: () => setLine(l.id, "改方向", { face: f.key }), style: "cursor:default" }, h("rect", { x: x - w / 2, y: y - 10, width: w, height: 20, rx: 3, fill: on ? "var(--ink)" : "var(--in)", stroke: "var(--line2)" }), h("text", { x, y: y + 4, "text-anchor": "middle", "font-size": 12, fill: on ? "var(--inv)" : "var(--ink)" }, t)); }));
  };

  const side = () => {
    const s = SD.scene(), l = line();
    if (!l) return h("div", { class: "insp" }, h("p", { class: "dim" }, "點一句台詞來改內容、語氣、方向，或錄你自己演的版本。"), h("p", { class: "dim" }, "時間軸上可以拖台詞，也可以拖切點。切點靠近一句的頭尾會自己吸過去。"));
    const vers = SD.mediaOf(full(s, l), "voice"), say = l.kind === "say", p = SD.who(l.who), how = SD.HOW[l.how] || SD.HOW.chat, ref = p && p.voice && (p.voice[l.how] || p.voice[how.base] || p.voice.anchor || p.voice.chat);
    const rec = SD.sound.recording === tagOf(s, l), whose = l.name || SD.nameOf(l.who) || "路人", busy = A.jobs.some((j) => j.kind === "voice" && j.scene === s.id && j.line === l.id && going(j));
    const mine = vers.filter((m) => /_R/.test(m.id)), like = mine.find((m) => m.id === l.audio) || mine[mine.length - 1];
    return h("div", { class: "insp", key: l.id },
      h("div", { class: "row" }, h("h2", { class: "grow cut1", title: l.id }, say ? (l.name || SD.nameOf(l.who) || "路人") + "的台詞" : KIND[l.kind]), SD.btn("", () => { edit("刪掉 " + l.id, (sc) => { sc.lines = sc.lines.filter((x) => x.id !== l.id); }); SD.go({ line: "", sheet: false }); SD.say("刪掉了一句", { label: "復原", run: SD.undo }); }, { icon: "trash", bare: true, title: "刪掉這句" })),
      SD.seg(l.kind, R.kinds, (v) => setLine(l.id, "改種類", { kind: v })),
      SD.field(say ? "台詞" : "說明", SD.text(l.text, (v) => edit("改台詞", (sc) => { const x = sc.lines.find((y) => y.id === l.id); x.text = v; if (!x.audio) SD.setDur(sc, l.id, SD.lineSec(x)); }, "text" + l.id), { area: 3 })),
      say && h("div", { class: "pair" }, SD.field("誰講的", SD.pickOne(l.who, A.lib.people.map((x) => ({ key: x.id, label: SD.tagOf(x) })), (v) => setLine(l.id, "改誰講的", { who: v, name: "" }), { none: l.name || "路人" })), SD.field("怎麼講", SD.pickOne(l.how, R.how, (v) => edit("改語氣", (sc) => { const x = sc.lines.find((y) => y.id === l.id); x.how = v; if (!x.audio) SD.setDur(sc, l.id, SD.lineSec(x)); })))),
      say && SD.field("語氣再補一句", SD.text(l.mood || "", (v) => edit("補語氣", (sc) => { const x = sc.lines.find((y) => y.id === l.id); if (v.trim()) x.mood = v; else delete x.mood; }, "mood" + l.id), { place: "例：快哭出來、壓著火", more: { maxlength: 40, onchange: (e) => { const v = e.target.value.trim(); if (v !== (l.mood || "")) edit("補語氣", (sc) => { const x = sc.lines.find((y) => y.id === l.id); if (v) x.mood = v; else delete x.mood; }, "mood" + l.id); } } }), "上面選不到的，用白話寫。配音和臉上的表情都照這個演。"),
      say && h("div", null, SD.tick(!!l.lead, (v) => edit(v ? "開口前先嘆氣" : "不嘆氣了", (sc) => { const x = sc.lines.find((y) => y.id === l.id); if (v) x.lead = "嘆氣"; else delete x.lead; if (!x.audio) SD.setDur(sc, l.id, SD.lineSec(x)); }), "開口前先嘆一口氣")),
      say && how.hint && h("p", { class: "sm dim" }, how.hint),
      l.kind === "breath" && SD.field("誰的呼吸", SD.pickOne(l.who, A.lib.people.map((x) => ({ key: x.id, label: SD.tagOf(x) })), (v) => setLine(l.id, "改誰的呼吸", { who: v, name: "" }), { none: l.name || "跟旁邊那句同一個人" })),
      say && SD.field("往哪邊講", facePad(l), `「對方」是看著跟他講話的人${toWho(l) ? `，這句是對${toWho(l)}` : new Set(s.lines.filter((x) => x.kind === "say" && x.who).map((x) => x.who)).size > 2 ? "，要指定是誰就在劇本寫「（對小安）」" : ""}。左右是畫面的左右，聲音會跟著偏一邊、變悶、退後。「旁白」也用在心裡的話：人在畫面裡，嘴巴不動。`),
      h("div", { class: "pair" }, SD.field("從第幾秒", SD.num(l.at, (v) => setLine(l.id, "移動台詞", { at: SD.r2(v) }), { min: 0, step: 0.1 })), SD.field("幾秒", SD.num(l.dur, (v) => edit("改長度", (sc) => SD.setDur(sc, l.id, v)), { min: 0.2, step: 0.1 }), l.audio ? "" : "照語速估的")),
      h("hr"),
      h("h3", null, "聲音"),
      vers.length > 0 && h("ul", { class: "col g4" }, vers.map((m, i) => h("li", { key: m.id, class: "row" }, h("label", { class: "tick grow" }, h("input", { type: "radio", name: "ver", checked: l.audio === m.id, onchange: () => useSound(s, l, m.id, m.dur, /_R/.test(m.id) ? "rec" : "tts") }), h("span", null, m.name || `${/_R/.test(m.id) ? "你錄的" : m.by === "alike" ? "照你演的" : m.by === "acting" ? "表演聲音" : m.by === "basic" ? "基本聲音" : "機器唸的"} ${i + 1}`, h("span", { class: "dim3" }, " " + m.dur.toFixed(1) + " 秒"), m.off && h("span", { class: "warn sm" }, ` 「${[...m.off].join("、")}」可能唸錯`), !same(l, m.id) && h("span", { class: "warn sm" }, " " + aged(l, m.id)))), SD.btn("", () => SD.guard(SD.sound.one({ ...l, audio: m.id, id: m.id })), { icon: "play", bare: true, title: "聽" })))),
      h("div", { class: "tri" }, SD.btn(rec ? `停止 ${SD.sound.recSec().toFixed(1)}` : "自己演一次", () => SD.guard(record(s, l)), { icon: rec ? "stop" : "mic", pri: rec }), SD.btn("傳檔案", () => SD.file("audio/*", false, ([f]) => SD.guard(SD.addSound(full(s, l), f, { name: f.name }).then((r) => useSound(s, l, r.id, r.dur, "up")))), { icon: "upload" }), (say || l.kind === "breath") && SD.btn("請機器唸", () => { SD.addJob("voice", { scene: s.id, line: l.id }); SD.say(SD.home && SD.home.on() ? "排進去了，唸好會放在上面讓你選" : "記下來了，電腦接上後會唸"); }, { off: !(l.text || "").trim() || busy })),
      say && like && SD.btn(`把你演的換成「${whose}」的聲音`, () => { SD.addJob("voice", { scene: s.id, line: l.id, like: like.id }); SD.say(SD.home && SD.home.on() ? "排進去了，換好會放在上面讓你選" : "記下來了，電腦接上後會換"); }, { off: busy }),
      say && h("p", { class: "sm dim" }, like ? "停頓、快慢、大小聲照你演的，聲音換成角色的。語調是機器重新長的，有時候會變平。它會換好幾次，挑字最準的拼給你；不滿意就再按一次。" : `先請機器多唸幾個版本來挑。都不像，再自己演一次，換成「${whose}」的聲音。`),
      vers.some((m) => m.off != null) && h("p", { class: "sm dim3" }, "機器先聽過一遍，可能唸錯的字會標出來，不一定準。演得自不自然它聽不出來，要你聽。"),
      vers.some((m) => m.nc) && h("p", { class: "sm dim3" }, "「表演聲音」只准非商用，要拿來賺錢的片子不要用它的版本。"),
      (say || l.kind === "breath") && h("p", { class: "sm dim" }, !say ? (/嘆/.test(l.text) ? "單獨一聲嘆氣，機器做的你聽過說不像。後面有話要講的話，刪掉這條，改在那句台詞勾「開口前先嘆一口氣」，它會連著演；不然就自己演一次。" : "機器會把呼吸跟旁邊那句話一起唸，再切出呼吸那段，聽起來才像同一個人。") : ref ? `聲音照${/_M\d+$/.test(ref) ? `你幫「${p.name}」挑的那個` : `「${p.name}」的錄音`}，語氣照上面寫的。` : p ? `「${p.name}」還沒挑聲音，機器會照性別和年齡編一個，之後每句都用它。想先聽再決定，到選角板請它編幾個來挑，或自己錄一段。` : "路人的聲音是機器編的，同一個路人每句都一樣。"),
      say && SD.field("破音字怎麼唸", SD.text(l.spell || "", (v) => setLine(l.id, "改唸法", { spell: v }, "spell"), { place: "例：長[:ㄓㄤ3]官好" }), "只給機器看。在字後面加 [:注音聲調]，字幕不受影響。標了會多唸一個「基本聲音」的版本，只有它看得懂注音。"),
      l.audio && SD.btn("拿掉聲音，改回估計", () => edit("拿掉聲音", (sc) => { const x = sc.lines.find((y) => y.id === l.id); x.audio = null; x.src = "est"; }), { txt: true }));
  };
  /* 機器唸好、還沒放進去的有幾句 */
  const waiting = () => {
    const read = new Map();
    for (const m of A.media.values()) if (m.kind === "voice" && /_V\d+$/.test(m.id)) { const k = m.id.replace(/_V\d+$/, ""); read.set(k, [...(read.get(k) || []), m.id]); }
    return read.size ? A.film.scenes.filter((s) => !SD.auto.busy(s)).reduce((n, s) => n + s.lines.filter((l) => VOICED.includes(l.kind) && (!l.audio || stale(l)) && (read.get(full(s, l)) || []).some((id) => same(l, id))).length, 0) : 0;
  };
  SD.boards.push({ key: "sound", label: "聽聲音", icon: "sound", view, side, count: waiting });
})();

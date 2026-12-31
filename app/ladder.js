/* 驗證片：照 specs/ladder.js 一層一層開場、開 cut，再把你判的結果算成一張表。
   一種拍法一場（接片段的每一串自己一場），這樣每種拍法的時間軸各走各的，不會互相影響。 */
(() => {
  const SD = window.SD, A = SD.app, h = SD.h, R = SD.R, L = window.SD_LADDER;
  const T = (SD.ladder = {}), G = L.rule.good, O = L.rule.ok;
  const layerOf = (id) => L.layers.find((y) => y.id === id), nth = (y) => (y.n ? `第 ${y.n} 層` : "試跑");
  const FL = Object.fromEntries(R.fails.map((f) => [f.key, f.label]));

  /* ---------- 開場、開 cut ---------- */
  /* 贏的是「只看參考圖」的話，第三層起會改成連首尾幀一起釘：走位、換衣服、接片段都要靠那兩張圖 */
  const routeOf = (y, w, win) => (w.route !== "win" ? w.route : win === "ref" && y.n >= 3 ? "both" : win || "fl");
  const place = (list, cast) => (list || []).map(([who, mark, pose, top]) => ({ who: cast[who] || "", mark, pose, ...(top ? { top } : {}) }));
  T.scenes = (film, id, lib, scout) => {
    const y = layerOf(id), { cast, win } = film.ladder, used = new Set(film.scenes.map((s) => s.id)), out = [];
    /* 棚建好了，走位的深度影片還沒接，那種拍法之後再開 */
    for (const w of scout ? y.ways.slice(0, 1) : y.ways.filter((x) => !x.depth)) for (let r = 1; r <= (y.chain ? w.takes : 1); r++) {
      let k = y.n * 10 + (scout ? 9 : 0);
      while (used.has("SC" + String(k).padStart(2, "0"))) k++;
      const s = { id: "SC" + String(k).padStart(2, "0"), title: scout ? `探第 ${y.n} 層的路` : [nth(y), y.ways.length > 1 ? `${w.key} ${w.label}` : "", y.chain ? `第 ${r} 串` : ""].filter(Boolean).join(" "), place: "SET01", light: y.n > 2 ? "L2" : "L1", script: "", lines: [], cuts: [], ladder: { layer: y.id, way: w.key, n: r, ...(scout ? { scout: true } : {}) } };
      used.add(s.id);
      let t = 0;
      for (const x of y.shots) {
        const a = place(x.first, cast), b = place(x.last, cast), m = place(x.mid, cast);
        const parts = w.split && !scout ? [[0, x.cut, a, a, x.acts[0]], [x.cut, x.sec, m, b, x.acts[1]]] : [[0, x.sec, a, b, x.act]];
        parts.forEach(([from, to, first, last, act]) => {
          const i = s.cuts.length, link = (y.chain && i && w.link) || "none";
          s.cuts.push(SD.newCut("C" + String((i + 1) * 10).padStart(3, "0"), t + from, t + to, {
            act, cam: x.cam, move: x.move, who: [...new Set([...first, ...last].map((p) => p.who).filter(Boolean))], block: { first, last }, shot: x.key,
            route: scout ? "fl" : routeOf(y, w, win), link, auto: link === "take" || link === "motion", takes: scout ? y.scout : y.chain ? 1 : w.takes, all: y.score, ...(w.hear ? { hear: true } : {})
          }));
        });
        for (const l of x.lines) s.lines.push({ id: "L" + String((s.lines.length + 1) * 10).padStart(3, "0"), kind: l.kind || "say", who: cast[l.who] || "", name: cast[l.who] ? "" : (L.cast.find((c) => c.key === l.who) || {}).label || "", text: l.text, how: l.how || "chat", face: l.face || "cam", at: SD.r2(t + l.at), dur: SD.lineSec({ kind: "say", ...l }), src: "est", audio: null, ...(l.lead ? { lead: l.lead } : {}), ...(l.spell ? { spell: l.spell } : {}) });
        t += x.sec;
      }
      for (const c of s.cuts) for (const q of R.refs) c.refs[q.key] = T.guess(s, c, q.key, lib);
      reuse(film, s); film.scenes.push(s); out.push(s);
    }
    return out;
  };

  /* 比拍法要公平：同機位、同燈光、同站位的地方一律用同一張圖；同一個人用同樣語氣講同一句話，一律用同一段聲音 */
  const slot = (s, c, which) => [c.cam, s.light, JSON.stringify((c.block || {})[which] || [])].join("|"), words = (l) => [l.kind, l.who, l.name || "", SD.tellOf(l), SD.saidText(l), l.spell || ""].join("|");
  const ends = (s) => s.cuts.flatMap((c) => [["first", c], ["last", c]]).filter(([w, c]) => w === "last" || c.link === "none");
  T.samePic = (film, s, c, which) => {
    if (!film.ladder) return 0;
    const key = slot(s, c, which);
    let n = 0;
    for (const x of film.scenes) for (const [w, q] of ends(x)) if (!(q === c && w === which) && slot(x, q, w) === key && q[w] !== c[which]) { q[w] = c[which]; n++; }
    return n;
  };
  T.sameVoice = (film, l) => {
    if (!film.ladder) return;
    for (const s of film.scenes) for (const x of s.lines) if (x !== l && words(x) === words(l) && x.audio !== l.audio) { x.audio = l.audio; x.src = l.src; if (Math.abs(x.dur - l.dur) > 0.01) SD.setDur(s, x.id, l.dur); }
  };
  /* 新開的場：前面選過的圖、放過的聲音直接帶過來 */
  const reuse = (film, s) => {
    for (const [w, c] of ends(s)) for (const x of film.scenes) { const hit = ends(x).find(([v, q]) => q[v] && slot(x, q, v) === slot(s, c, w)); if (hit) { c[w] = hit[1][hit[0]]; break; } }
    for (const l of s.lines) { const o = film.scenes.flatMap((x) => x.lines).find((x) => x.audio && words(x) === words(l)); if (o) { l.audio = o.audio; l.src = o.src; SD.setDur(s, l.id, o.dur); } }
  };
  /* 參考圖先照角色帶入。沒有就空著，到「挑首尾幀」再選 */
  T.guess = (s, c, key, lib) => {
    const p = lib.people.find((x) => x.id === c.who[0]), pl = lib.places.find((x) => x.id === s.place) || lib.places[0];
    if (key === "plate" && pl && pl.cams) return (pl.cams.find((x) => x.id === c.cam) || pl.cams[0] || {}).pic || null;
    if (key === "plate") return (pl && SD.plateOf(pl, c.cam || "A", s.light, (c.block || {}).first)) || null;
    /* 臉先用頭部錨點：最大張，也沒拍到身體。身材還沒定案的人，全身照是雲端的，不自動帶。這場另外挑了衣服、也有穿著那套的定裝照，全身就用那張 */
    const suit = p && (s.wear || {})[p.id], fit = suit && (p.outfits || []).find((o) => o.wear === suit);
    return (p && { face: p.img.anchor_head || p.img.anchor_face || p.img.face_front, body: fit ? fit.id : p.local && p.img.view_front, expr: p.img.expr_1 }[key]) || null;
  };

  /* ---------- 算成績：只算「現在這套設定」拍的。改過東西就是新的一輪 ---------- */
  const tally = (film, takes, s, c) => {
    const fp = SD.print(film, s, s.cuts.indexOf(c)), all = SD.takesOf(takes, s, c).filter((t) => t.state === "done"), now = all.filter((t) => t.fp === fp);
    return { now, good: now.filter((t) => t.verdict === "pass").length, seen: now.filter((t) => t.verdict).length, shot: now.length, want: c.takes || 1, round: new Set(all.map((t) => t.fp)).add(fp).size };
  };
  /* 一組可以是一支、剪開的前後兩支、或接成一串的三支：整組都能用才算能用 */
  const group = (list, s, cut) => {
    const least = (k) => Math.min(...list.map((x) => x[k]));
    return { want: least("want"), shot: least("shot"), seen: least("seen"), good: least("good"), round: Math.max(...list.map((x) => x.round)), takes: list.flatMap((x) => x.now), scene: s.id, cut };
  };
  const sum = (w, groups) => {
    const add = (k) => groups.reduce((n, x) => n + x[k], 0), takes = groups.flatMap((x) => x.takes), why = {}, took = takes.filter((t) => t.took > 0).map((t) => t.took / 60);
    for (const t of takes) if (t.verdict === "fail") for (const k of t.why || []) why[k] = (why[k] || 0) + 1;
    const r = { way: w, want: add("want"), shot: add("shot"), seen: add("seen"), good: add("good"), round: Math.max(1, ...groups.map((x) => x.round)), groups, minutes: took.length ? took.reduce((a, b) => a + b, 0) / took.length : 0, why: Object.keys(why).sort((a, b) => why[b] - why[a]).map((k) => ({ key: k, n: why[k] })) };
    const need = Math.ceil(r.want * G);
    r.state = !r.want || !r.shot ? "none" : r.good >= need ? "pass" : r.seen < r.want ? "wait" : r.good >= Math.ceil(r.want * O) ? "weak" : "fail";
    return r;
  };
  T.score = (film, takes) => (film.ladder ? film.ladder.open : []).map((id) => {
    const y = layerOf(id), mine = film.scenes.filter((s) => s.ladder && s.ladder.layer === id);
    const groups = (scenes, shot) => scenes.flatMap((s) => (y.chain ? [group(s.cuts.map((c) => tally(film, takes, s, c)), s, s.cuts[0].id)] : [...new Set(s.cuts.map((c) => c.shot))].filter((k) => !shot || k === shot).map((k) => { const l = s.cuts.filter((c) => c.shot === k); return group(l.map((c) => tally(film, takes, s, c)), s, l[0].id); })));
    const way = (w, shot) => sum(w, groups(mine.filter((s) => s.ladder.way === w.key && !s.ladder.scout), shot)), scouts = mine.filter((s) => s.ladder.scout);
    const out = { layer: y, ways: y.ways.map((w) => way(w)).filter((r) => r.want), later: y.ways.filter((w) => !mine.some((s) => s.ladder.way === w.key && !s.ladder.scout)) };
    if (y.each) out.shots = y.shots.map((x) => { const r = y.ways.map((w) => way(w, x.key)), pre = scouts.length ? sum(y.ways[0], groups(scouts, x.key)) : null, ok = r.find((q) => q.state === "pass"); return { shot: x, ways: r, pre, say: !r.some((q) => q.want) ? "" : ok ? (ok.way.split ? "要用剪接" : "可以直接拍") : r.some((q) => q.state === "wait" || q.state === "none") ? "" : "不要拍" }; });
    if (!y.score) for (const r of out.ways) r.state = r.shot < r.want ? "none" : r.minutes <= L.rule.max_minutes ? "pass" : "fail";
    const best = [...out.ways].sort((a, b) => b.good / b.want - a.good / a.want)[0];
    out.best = best && best.good ? best.way : null; out.round = Math.max(1, ...out.ways.map((r) => r.round));
    out.state = y.each ? (out.shots.every((x) => x.say) ? "pass" : "wait") : out.ways.some((r) => r.state === "pass") ? "pass" : !out.ways.length || out.ways.some((r) => r.state === "wait" || r.state === "none") ? "wait" : out.ways.some((r) => r.state === "weak") ? "weak" : "fail";
    if (y.each && !out.ways.length) out.state = "scout";
    out.shot = [...out.ways, ...(out.shots || []).flatMap((q) => [...q.ways, q.pre])].reduce((n, r) => n + ((r && r.shot) || 0), 0);
    return out;
  });
  /* 機器跟你看法不同的地方，用來調標準：多報是機器說怪、你說能用；漏掉是你說不行、機器沒報 */
  T.differ = (takes) => ["face", "lips", "body", "scene", "motion", "cloth", "text"].map((k) => {
    const qa = (t) => SD.qaOf(t, SD.cutOf(t) || {}) || [], seen = takes.filter((t) => t.verdict && qa(t).some((q) => q.key === k && q.level !== "none")), odd = (t) => qa(t).some((q) => q.key === k && (q.level === "warn" || q.level === "bad"));
    return { key: k, seen: seen.length, more: seen.filter((t) => t.verdict === "pass" && odd(t)).length, less: seen.filter((t) => t.verdict === "fail" && (t.why || []).includes(k) && !odd(t)).length };
  }).filter((x) => x.more || x.less);

  /* ---------- 開一支驗證片 ---------- */
  T.start = async () => {
    const have = (await SD.box.all("doc")).find((d) => d.doc && d.doc.ladder);
    if (have) { SD.shut(); await SD.open(have.id); SD.go({ board: "pick", tab3: "score" }); return; }
    const lib = ((await SD.box.get("doc", "library")) || {}).doc || { people: [], places: [] }, ps = lib.people, lead = ps.find((p) => p.sex !== "M") || ps[0], tall = [...ps].sort((a, b) => (b.height || 0) - (a.height || 0)).find((p) => p !== lead && p.height >= 178);
    const cast = { lead: (lead || {}).id || "", tall: (tall || {}).id || "", off: "" }, list = ps.map((p) => ({ key: p.id, label: `${p.name} ${p.height || ""}` }));
    SD.ask(() => [h("h2", null, "開驗證片"), h("p", null, "五層，一層一層試，看哪種拍法能用。先開試跑和第一層，順便探第四層的路。後面的等前一層過了再開。"),
      ps.length ? L.cast.map((c) => SD.field(c.label, SD.pickOne(cast[c.key], list, (v) => { cast[c.key] = v; SD.draw(); }, { none: { lead: "先用頂替的，163 公分", tall: "先用頂替的，185 公分", off: "用頂替的聲音" }[c.key] }), c.hint)) : h("p", { class: "dim" }, "選角板還沒有人，先用兩個頂替的：女主播 163 公分、高的人 185 公分。種子庫匯入之後，再開一支新的就好。"),
      h("div", { class: "acts" }, SD.btn("不要", SD.shut), SD.btn("開始", () => { if (cast.lead && cast.lead === cast.tall) return SD.say("主播和高的人要選不同的人"); SD.shut(); SD.guard(T.make(cast)); }, { pri: true }))]);
  };
  T.make = async (picked) => {
    let cast = picked;
    const lib = await SD.changeLib((l) => {
      cast = { ...picked };
      if (cast.lead && cast.tall) return;
      const P = (id, name, sex, age, height, hair, build) => ({ id, name, sex, age, height, hair, build, marks: "", note: "頂替用，種子庫匯入後可以刪", img: {}, outfits: [], voice: {}, local: false });
      const spare = { lead: P("ACT98", "頂替主播", "F", 31, 163, "bob", {}), tall: P("ACT99", "頂替高個子", "M", 34, 185, "short", { shoulder: 1.5, frame: 1 }) };
      for (const k of ["lead", "tall"]) if (!cast[k]) { cast[k] = spare[k].id; if (!l.people.some((p) => p.id === spare[k].id)) l.people.push(spare[k]); }
    });
    const film = { ladder: { cast, win: "", open: ["SC00", "SC01"] }, scenes: [] }, scout = L.layers.find((y) => y.scout);
    for (const id of film.ladder.open) T.scenes(film, id, lib);
    if (scout) T.scenes(film, scout.id, lib, true);
    await SD.newFilm("驗證片", "9:16", { ...film, look: { note: "手機側拍的感覺，不置中，有雜物，棚燈混日光燈。" } });
    SD.go({ board: "sound", scene: "SC10", cut: "" }); SD.say("開好了。先在這裡放聲音，再到首尾幀挑圖，今晚就會拍");
  };
  T.next = (id, win) => {
    SD.edit("開" + nth(layerOf(id)), (film) => { film.ladder.win = win || film.ladder.win; if (!film.ladder.open.includes(id)) film.ladder.open.push(id); A.ui.scene = T.scenes(film, id, A.lib)[0].id; A.ui.cut = ""; });
    const s = SD.scene(), quiet = s.lines.every((l) => l.audio || l.kind !== "say");
    SD.go({ board: quiet ? "frames" : "sound" }); SD.say(`開好了。${quiet ? "先挑首尾幀" : "先放聲音，再挑首尾幀"}，今晚就會拍`, { label: "復原", run: SD.undo });
  };

  /* ---------- 成績表 ---------- */
  const SAY = { pass: ["pass", "過了"], weak: ["review", "勉強，先修一輪"], fail: ["fail", "不行"], wait: ["review", ""], none: ["short", "還沒拍"], scout: ["short", "只探過路"] };
  const goTo = (g) => { const s = A.film.scenes.find((x) => x.id === g.scene), c = s.cuts.find((x) => SD.takesOf(A.takes, s, x).some((t) => t.state === "done" && !t.verdict)) || s.cuts.find((x) => x.id === g.cut); SD.go({ scene: s.id, cut: c.id, take: "", tab3: "cmp" }); };
  /* 一格一組：能用、不行、還沒看、還沒拍 */
  const cells = (r) => h("div", { class: "marks", role: "img", "aria-label": `${r.good} 支能用，${r.seen - r.good} 支不行，${r.shot - r.seen} 支還沒看` }, r.groups.map((g, k) => h("button", { type: "button", key: k, onclick: () => goTo(g), title: `去看 ${g.scene} ${g.cut}` }, Array.from({ length: g.want }, (_, i) => h("i", { key: i, class: i < g.good ? "good" : i < g.seen ? "bad" : i < g.shot ? "wait" : null })))));
  const rate = (r, one) => (r.shot ? `${r.good} / ${r.want}` + (one ? " " + one : "") : "");
  const mark = (state, r) => { const [icon, text] = SAY[state]; return SD.st(icon, state === "wait" && r ? (r.shot < r.want ? `還有 ${r.want - r.shot} 沒拍` : `還有 ${r.want - r.seen} 沒看`) : text || "還沒看完"); };
  const reasons = (r) => r.why.slice(0, 2).map((x) => `${FL[x.key]} ${x.n}`).join("、");
  const table = (y, x) => {
    const small = SD.slim(), unit = y.chain ? "串" : y.ways.some((w) => w.split) ? "組" : "支";
    return h("table", { class: "score" + (small ? "" : " cols") }, !small && h("thead", null, h("tr", null, h("th", null, "拍法"), h("th", null, `一格一${unit}`), h("th", { class: "r" }, y.score ? "能用" : "拍好"), h("th", null, ""), h("th", null, y.score ? "主要敗在" : ""), h("th", { class: "r" }, "一支多久"))),
      h("tbody", null, x.ways.map((r) => h("tr", { key: r.way.key }, h("td", null, h("b", { class: "way" }, r.way.key), r.way.label, small && h("div", null, cells(r))), !small && h("td", null, cells(r)), h("td", { class: "r nw" }, y.score ? rate(r, small ? unit : "") : `${r.shot} / ${r.want}`), h("td", null, r.state !== "none" && mark(r.state, r), small && h("div", { class: "sm dim" }, reasons(r))), !small && h("td", { class: "dim" }, reasons(r)), !small && h("td", { class: "r nw dim" }, r.minutes ? SD.mins(r.minutes) : "")))));
  };
  const list = (x) => h("table", { class: "score" }, h("tbody", null, x.shots.map((q) => h("tr", { key: q.shot.key }, h("td", { class: "nw" }, q.shot.label), h("td", { style: "width:100%" }, h("div", { class: "row wrap g12" }, q.pre && !x.ways.length && [h("span", { class: "dim sm" }, "探路"), cells(q.pre)], q.ways.filter((r) => r.want).map((r) => [h("span", { class: "dim sm", key: r.way.key }, r.way.split ? "剪開拍" : "一個 cut"), cells(r)]))), h("td", { class: "nw" }, x.ways.length ? (q.say ? h("b", null, q.say) : h("span", { class: "dim" }, "還沒看完")) : h("span", { class: "dim" }, "不計分"))))));
  T.view = () => {
    const f = A.film.ladder, all = T.score(A.film, A.takes), last = all[all.length - 1], next = L.layers.find((y) => !f.open.includes(y.id)), one = all.find((x) => x.layer.id === "SC01"), pick = A.ui.win || f.win || (one && one.best && one.best.route) || "fl";
    const gap = T.differ(A.takes), block = (x) => {
      const y = x.layer, over = x.state === "fail" || x.state === "weak";
      return h("section", { key: y.id, class: "col layer" }, h("div", { class: "row wrap" }, h("h2", { class: "grow" }, nth(y) + (y.n ? "　" + y.title : "")), x.round > 1 && h("span", { class: "dim" }, `第 ${x.round} 輪`), mark(x.state === "wait" && !x.shot ? "none" : x.state)), h("p", { class: "dim" }, y.ask),
        x.ways.length > 0 && !y.each && table(y, x), y.each && list(x),
        x.ways.length > 0 && x.later.length > 0 && h("p", { class: "sm dim" }, x.later.map((w) => w.label).join("、") + "還沒接好，之後才能試。"),
        over && [h("h3", null, x.round >= L.rule.rounds ? `修了 ${x.round} 輪還不過，改這樣做` : "照順序修"), x.round >= L.rule.rounds ? h("p", null, y.quit) : h("ol", null, y.fix.map((t) => h("li", { key: t }, t)))]);
    };
    const step = next && h("section", { class: "col layer", key: "next" }, h("h2", null, "下一步"), h("p", null, last.state === "pass" ? `${nth(last.layer)}過了，可以開${nth(next)}：${next.title}。` : `${nth(last.layer)}還沒過。先把上面看完、修好，再往上疊。`),
      next.ways.some((w) => w.route === "win") && h("div", { class: "row wrap" }, SD.field("之後用哪種拍法", SD.pickOne(pick, R.routes, (v) => SD.go({ win: v })), pick === "ref" ? "第三層起會連首尾幀一起給，走位和接片段要靠那兩張圖。" : "")),
      h("div", { class: "row" }, SD.btn(last.state === "pass" ? "開" + nth(next) : "沒過也先開" + nth(next), () => T.next(next.id, pick), { pri: last.state === "pass" })));
    return h("div", { class: "body", key: "score" }, h("div", { class: "pad col", style: "gap:32px" }, last && last.state === "pass" && step, [...all].reverse().map(block),
      gap.length > 0 && h("section", { class: "col layer", key: "gap" }, h("h2", null, "機器跟你看法不同的"), h("p", { class: "dim" }, "以你為準。多報太多就把標準放寬，漏掉太多就收緊，累積幾十支再調。"), h("table", { class: "score" }, h("tbody", null, gap.map((g) => h("tr", { key: g.key }, h("td", { style: "width:100%" }, FL[g.key]), h("td", { class: "nw" }, g.more ? `多報 ${g.more}` : ""), h("td", { class: "nw" }, g.less ? `漏掉 ${g.less}` : ""), h("td", { class: "r nw dim" }, `看過 ${g.seen} 支`)))))),
      !(last && last.state === "pass") && step));
  };
})();

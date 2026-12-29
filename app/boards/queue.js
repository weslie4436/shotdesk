/* 佇列：今晚拍哪些、什麼順序、天亮前拍不拍得完。
   順序是每個 cut 先都有第 1 支，再輪第 2 支，中途斷掉也不會只有前幾場有東西看。
   上面那排小格子一格就是一支片：拍好的填滿、正在拍的從下面往上長、空的是今晚還排得下的位置。 */
(() => {
  const SD = window.SD, h = SD.h, A = SD.app, R = SD.R;
  const KIND = { voice: "唸台詞", still: "出靜圖", write: "寫劇本", join: "接片", video: "拍影片" };
  const WAIT = ["queued", "wait"];
  const text = (j) => (j.kind === "video" ? `${j.scene} ${j.cut}` : j.kind === "join" ? (j.scene ? j.scene + " 這一場" : "整支片") : j.kind === "voice" ? (j.person ? `${SD.nameOf(j.person)}，編 ${j.count || 3} 個聲音` : `${j.scene} ${j.line}`) : j.kind === "still" && j.person ? `${SD.nameOf(j.person)}，選角 ${j.count || 4} 張` : j.kind === "still" ? `${j.scene} ${j.cut} ${j.which === "last" ? "尾幀" : "首幀"}，${j.count || 4} 張` : j.kind === "write" ? `${j.scene}：${(j.idea || "").slice(0, 24)}` : j.scene || "");
  const plan = () => {
    const run = A.home.run, live = A.jobs.find((j) => j.kind === "video" && j.state === "running"), per = SD.minutesPer(A.takes, A.home.pace);
    /* 開跑之後照主機手上的工作單，還沒開跑才用推算的 */
    const known = (j) => A.film.scenes.some((s) => s.id === j.scene && s.cuts.some((c) => c.id === j.cut));
    const list = run ? SD.order(A.jobs.filter((j) => j.kind === "video" && WAIT.includes(j.state) && known(j))).map((j) => ({ scene: j.scene, cut: j.cut, lap: j.lap || 0, frames: j.frames, job: j.id, hold: j.state === "wait" ? j.say || "等圖傳回家" : "" })) : SD.tonight(A.film, A.takes, A.jobs);
    const small = A.jobs.filter((j) => j.kind !== "video" && j.state !== "done" && j.state !== "failed").map((j) => ({ j, m: { voice: R.guess_minutes.voice * (j.person ? j.count || 3 : 1), still: R.guess_minutes.still * (j.count || 4), write: 1, join: 0.5 }[j.kind] || 1 }));
    /* 已經在跑，就從現在往後算；還沒開始，就從設定的時間往後算 */
    const now = new Date(), clock = String(now.getHours()).padStart(2, "0") + ":" + String(now.getMinutes()).padStart(2, "0"), from = run ? clock : A.night.start, len = SD.nightLength(from, A.night.end);
    let t = live ? live.left || 0 : 0;
    for (const x of small) t += x.m;
    const items = list.map((x) => { const m = per.min * (x.frames / R.limits.min_frames), at = t; t += m; return { ...x, m, at, end: t }; });
    const made = run && run.since ? A.takes.filter((x) => x.made >= run.since && (x.state === "done" || x.state === "error")).sort((a, b) => a.made - b.made) : [];
    return { broke: A.jobs.filter((j) => j.state === "failed"), items, small, per, len, from, live, made, on: !!run, total: t, fit: items.filter((x) => x.end <= len).length, room: Math.max(0, Math.floor((len - t) / per.min)) };
  };

  const cell = (key, cls, title, inner) => h("i", { key, class: cls, title }, inner);
  const reel = (p) => {
    const name = (x) => `${x.scene} ${x.cut}`, fit = p.items.filter((x) => x.end <= p.len), late = p.items.filter((x) => x.end > p.len), laps = [...new Set(fit.map((x) => x.lap))], room = p.room > 72 ? 0 : p.room; /* 排得下太多就不畫，免得格數跟字對不上 */
    const lots = [
      { key: "made", label: "拍好 " + p.made.filter((x) => x.state !== "error").length, cells: p.made.map((x) => cell(x.id, x.state === "error" ? "broke" : "done", `${name(x)} ${x.state === "error" ? "機器出錯" : "拍好了"}`)) },
      { key: "live", label: "正在拍", cells: p.live ? [cell("live", "run", name(p.live), h("b", { style: `height:${Math.round((p.live.progress || 0) * 100)}%` }))] : [] },
      ...laps.map((l) => ({ key: "lap" + l, label: `第 ${l + 1} 輪`, cells: fit.filter((x) => x.lap === l).map((x) => cell(x.scene + x.cut, "", `${name(x)}，${SD.clock(p.from, x.end)} 拍完`)) })),
      { key: "late", label: "排到明晚", cells: late.map((x) => cell(x.scene + x.cut + x.lap, "late", name(x))) },
      { key: "free", label: `還排得下 ${p.room} 支`, cells: late.length ? [] : Array.from({ length: room }, (_, k) => cell("f" + k, "free")) }
    ];
    return h("div", { class: "reel" + (A.film.ratio === "16:9" ? " wide" : ""), role: "img", "aria-label": lots.filter((x) => x.cells.length).map((x) => x.label).join("，") }, lots.filter((x) => x.cells.length).map((x) => h("div", { key: x.key, class: "lot" + (x.key === "free" ? " free" : "") }, h("div", { class: "cells" }, x.cells), h("span", null, x.label))));
  };
  const hero = (p) => {
    const n = p.items.length, over = n - p.fit, done = p.made.filter((x) => x.state !== "error").length, all = p.made.length + n + (p.live ? 1 : 0);
    const facts = p.on ? [`還要 ${SD.mins(p.total)}`, over ? `${over} 支排到明晚` : `${SD.clock(p.from, p.total)} 拍完`] : A.night.on === false ? ["今晚先不跑"] : over ? [`到 ${A.night.end} 拍得完 ${p.fit} 支`, `其他 ${over} 支排到明晚`] : [`${A.night.start} 開始，${SD.clock(p.from, p.total)} 拍完`, `大約 ${SD.mins(p.total)}`];
    return h("div", { class: "hero" }, h("p", { class: "num" }, SD.digits(p.on ? done : n), h("small", null, p.on ? `／ ${all} 支拍好了` : "支今晚要拍")), h("p", { class: "facts" }, facts[0], facts[1] && h("br"), facts[1]));
  };
  const again = (j) => { const { id, state, made, say, again: _, waits, after, result, done, film, kind, ...more } = j; SD.dropJob(id); SD.addJob(kind, more); SD.say("重新排進去了"); };
  const skip = (x) => { if (x.job) { SD.dropJob(x.job); SD.say(x.cut + " 這支今晚不拍了"); return; } SD.edit("今晚不跑 " + x.cut, (film) => { const c = film.scenes.find((q) => q.id === x.scene).cuts.find((q) => q.id === x.cut); if (x.lap) c.takes = x.lap; else c.on = false; }); SD.say(x.lap ? "這支拿掉了" : x.cut + " 今晚不跑", { label: "復原", run: SD.undo }); };
  const table = (p) => {
    const small = SD.small(), slim = SD.slim(), laps = [...new Set(p.items.map((x) => x.lap))], span = slim ? 4 : 5;
    const row = (x) => {
      const s = A.film.scenes.find((k) => k.id === x.scene), i = s.cuts.findIndex((c) => c.id === x.cut), c = s.cuts[i], st = SD.stateOf(s, i), late = x.end > p.len;
      const max = SD.limit(c);
      return h("tr", { key: x.job || x.scene + x.cut + x.lap, class: "pickable" + (late ? " late" : ""), onclick: () => SD.go({ board: "board", scene: x.scene, cut: x.cut }) },
        h("td", { style: slim ? "width:100%;max-width:0" : null }, h("div", { class: "row" }, SD.pic(SD.frameOf(s, i, "first", 160).src), h("div", { class: "grow" }, h("b", { class: "nw" }, x.scene + " " + x.cut), slim && h("div", { class: "dim sm cut1" }, c.act)))),
        !slim && h("td", { class: "dim", style: "width:100%" }, x.hold ? h("span", { class: "warn" }, x.hold) : c.act), h("td", { class: "nw" }, x.hold ? "先等著" : late ? "明晚" : SD.clock(p.from, x.end)),
        h("td", null, h("span", { class: "tries", title: `同樣設定試過 ${st.tries} 次，最多 ${max} 次` }, Array.from({ length: max }, (_, q) => h("i", { key: q, class: q < st.tries ? "used" : "" })))),
        h("td", null, SD.btn("", (e) => { e.stopPropagation(); skip(x); }, { icon: "x", bare: true, title: "今晚不跑這支" })));
    };
    return h("table", { class: "queue" + (A.film.ratio === "16:9" ? " wide" : "") }, h("thead", null, h("tr", null, h("th", null, "cut"), !slim && h("th", null, "內容"), h("th", null, "拍完"), h("th", null, small ? "試過" : "同樣設定試過"), h("th", null, ""))),
      h("tbody", null, laps.flatMap((l) => [h("tr", { key: "g" + l, class: "grp" }, h("td", { colspan: span }, h("b", null, `第 ${l + 1} 輪`), l === 0 && h("span", { class: "dim" }, "　每個 cut 先拍一支，半夜斷掉也都有東西看"))), ...p.items.filter((x) => x.lap === l).map(row)])));
  };

  const view = () => {
    const p = plan(), n = A.night, on = SD.home && SD.home.on(), small = SD.small(), stuck = SD.countOf("stuck"), short = SD.countOf("short"), any = p.items.length + p.made.length + (p.live ? 1 : 0) > 0, info = on && A.home.info;
    return [
      h("div", { class: "head" }, h("h2", null, "今晚"), h("span", { class: "end row" }, SD.btn(n.on === false ? "恢復" : "先不要跑", () => SD.setNight({ on: n.on === false }), { icon: n.on === false ? "play" : "pause", title: n.on === false ? "照設定的時間開始跑" : "今晚整晚不跑，明天會自己恢復" }), on && !p.on && SD.btn("現在就跑", () => SD.home.now(), { pri: true }), small && SD.btn("", () => SD.go({ sheet: true }), { icon: "clock", title: "幾點跑、規則" }))),
      h("div", { class: "body" },
        any && [hero(p), reel(p)],
        info && !p.live && h("p", { class: "under", style: "padding-bottom:16px" }, info),
        p.live && h("div", { class: "row g12 under", style: "padding-bottom:16px" }, SD.st("running", `${p.live.scene} ${p.live.cut || ""}`), h("span", { class: "dim" }, p.live.left ? "約剩 " + SD.mins(p.live.left) : "剛開始")),
        p.broke.length > 0 && h("div", { style: "padding:0 0 16px" }, h("h3", { class: "under" }, "沒做成的"), h("table", { class: "queue" }, h("tbody", null, p.broke.map((j) => h("tr", { key: j.id }, h("td", { class: "nw" }, KIND[j.kind]), h("td", { style: "width:100%" }, text(j), h("div", { class: "sm bad" }, j.say || "沒說原因")), h("td", { class: "nw" }, j.kind !== "video" && SD.btn("再試一次", () => again(j), { txt: true })), h("td", null, SD.btn("", () => SD.dropJob(j.id), { icon: "x", bare: true, title: "知道了，拿掉" }))))))),
        p.small.length > 0 && h("div", { style: "padding:0 0 16px" }, h("h3", { class: "under" }, "先做的小工作"), h("table", { class: "queue" }, h("tbody", null, p.small.map(({ j, m }) => h("tr", { key: j.id }, h("td", { class: "nw" }, KIND[j.kind]), h("td", { style: "width:100%" }, text(j), j.say && j.state !== "running" && h("div", { class: "sm dim" }, j.say)), h("td", { class: "nw dim" }, j.state === "running" ? "正在做" : "約 " + SD.mins(m)), h("td", null, SD.btn("", () => SD.dropJob(j.id), { icon: "x", bare: true, title: "不要了" }))))))),
        p.items.length > 0 ? table(p) : !any && p.on ? h("p", { class: "under dim" }, "這支片今晚的都排完了，主機可能在拍別支片。") : !any && h("div", { class: "empty" }, h("h2", null, "沒有料齊的 cut"), h("p", { class: "dim" }, "一個 cut 要有聲音、動作、首幀和尾幀才會排進來。"), SD.btn("去分鏡看缺什麼", () => SD.go({ board: "board" }), { pri: true })),
        (stuck > 0 || short > 0) && h("div", { class: "pad col", style: "padding-top:24px" }, h("h3", null, "沒排進來的"), short > 0 && h("p", { class: "row wrap" }, SD.st("short", `${short} 個 cut 還缺料`)), stuck > 0 && h("p", { class: "row wrap" }, SD.st("stuck", `${stuck} 個 cut 卡關`), h("span", { class: "dim" }, `同樣設定跑滿 ${R.limits.max_tries} 次都不行，要先改東西`))))
    ];
  };

  /* 最近那一次開拍：從最新的往回數，中間隔超過 3 小時就是上一次了 */
  const recent = () => {
    const l = A.film.demo ? [] : A.takes.filter((t) => t.state === "done" || t.state === "error").sort((a, b) => b.made - a.made), k = l.findIndex((t, i) => i && l[i - 1].made - t.made > 3 * 3600000);
    return !l.length || Date.now() - l[0].made > 36 * 3600000 ? [] : k < 0 ? l : l.slice(0, k);
  };
  /* 快速預覽有兩種，家裡抓了哪種就用哪種；兩種都有才需要選 */
  const QUICK = [{ key: "flash", label: "HyperFlow", hint: "整顆換成另一個小模型" }, { key: "turbo", label: "加速外掛", hint: "還是主模型，裝上外掛少走幾步" }];
  const quick = (n) => {
    const on = SD.home && SD.home.on(), have = on ? QUICK.filter((q) => (A.home.fast || []).includes(q.key)) : [], none = n.fast && on && !have.length;
    return [n.fast && have.length > 1 && SD.seg(have.some((q) => q.key === n.by) ? n.by : have[0].key, have, (by) => SD.setNight({ by }), { label: "用哪一種預覽" }),
      h("small", none ? { class: "warn" } : null, none ? "快速預覽要的檔案還沒抓，今晚會照正常的拍。在電腦上點「3 下載模型」，打 flash 或 turbo 就會抓。" : (n.fast && have.length === 1 ? (have[0].key === "flash" ? "會用 HyperFlow。" : "會用加速外掛。") : "") + "畫質和動作差一點，但很快看得出這個 cut 行不行。16G 跑不跑得動，要等電腦回來測。")];
  };
  const side = () => {
    const n = A.night, p = SD.minutesPer(A.takes, A.home.pace), last = recent(), bad = last.filter((t) => t.state === "error"), why = {};
    for (const t of A.takes) if (t.verdict === "fail") for (const w of t.why || []) why[w] = (why[w] || 0) + 1;
    const top = Object.keys(why).sort((a, b) => why[b] - why[a]), max = Math.max(1, ...Object.values(why));
    return h("div", { class: "insp" }, h("h2", null, "幾點跑"),
      h("div", { class: "pair" }, SD.field("從", h("input", { type: "time", style: "width:100%", value: n.start, onchange: (e) => SD.setNight({ start: e.target.value || "00:30" }) })), SD.field("到", h("input", { type: "time", style: "width:100%", value: n.end, onchange: (e) => SD.setNight({ end: e.target.value || "07:30" }) }))),
      h("label", { class: "tick" }, "你離開電腦", SD.num(n.idle, (v) => SD.setNight({ idle: v }), { min: 0, max: 180, label: "離開幾分鐘" }), "分鐘後才開始"),
      h("p", { class: "sm dim" }, p.real ? `一支約 ${Math.max(0.1, p.min).toFixed(1)} 分鐘，照你電腦的紀錄算。` : `一支先抓 ${p.min} 分鐘。拍滿 3 支後，改用你電腦的實際時間算。`),
      h("div", { class: "field" }, SD.tick(!!n.fast, (v) => SD.setNight({ fast: v }), "第 1 輪先用快速預覽版"), quick(n)),
      last.length > 0 && !A.home.run && [h("hr"), h("h3", null, "最近一次開拍"), h("p", null, `拍了 ${last.length - bad.length} 支，機器出錯 ${bad.length} 支`), bad.length > 0 && h("ul", { class: "col g4 sm dim" }, bad.map((t) => h("li", { key: t.id }, `${t.scene} ${t.cut}：${t.say || "沒說原因"}`)))],
      top.length > 0 && [h("hr"), h("h3", null, "到目前為止為什麼失敗"), h("ul", { class: "tally" }, top.map((k) => h("li", { key: k }, SD.FAIL[k].label, h("div", { class: "bar2" }, h("i", { style: `width:${(why[k] / max) * 100}%` })), h("span", { class: "n" }, why[k]))))],
      h("hr"), h("h3", null, "它會自己守的規則"), h("ul", { class: "col dim" }, ["你在用電腦，或顯示卡在忙，就不開跑。", "時間到就停，拍到一半的那支會拍完。", "機器當掉會自動再試 2 次，不算在你的次數裡。", `你判不行的，隔天晚上再拍。同樣設定滿 ${R.limits.max_tries} 次就停，等你改。`].map((x) => h("li", { key: x }, x))));
  };
  SD.boards.push({ key: "queue", label: "佇列", icon: "queue", view, side, count: () => (A.home.run ? A.jobs.filter((j) => j.kind === "video" && (WAIT.includes(j.state) || j.state === "running")).length : SD.tonight(A.film, A.takes, A.jobs).length) });
})();

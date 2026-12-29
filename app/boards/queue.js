/* 佇列：今晚跑哪些、什麼順序、跑得完嗎。順序是每個 cut 先都有第 1 支，再輪第 2 支，中途斷掉也不會只有前幾場有東西看。 */
(() => {
  const SD = window.SD, h = SD.h, A = SD.app, R = SD.R;
  const plan = () => {
    const list = SD.tonight(A.film, A.takes, A.jobs), per = SD.minutesPer(A.takes), len = SD.nightLength(A.night.start, A.night.end);
    let t = 0;
    const small = A.jobs.filter((j) => j.kind !== "video" && j.state !== "done" && j.state !== "failed").map((j) => ({ j, m: { voice: R.guess_minutes.voice, still: R.guess_minutes.still * (j.count || 4), write: 1, join: 0.5 }[j.kind] || 1 }));
    for (const x of small) t += x.m;
    const items = list.map((x) => { const m = per.min * (x.frames / R.limits.min_frames), at = t; t += m; return { ...x, m, at, end: t }; });
    return { items, small, per, len, total: t, fit: items.filter((x) => x.end <= len).length };
  };
  const KIND = { voice: "唸台詞", still: "出靜圖", write: "寫劇本", join: "接片", video: "拍影片" };
  const text = (j) => (j.kind === "voice" ? `${j.scene} ${j.line}` : j.kind === "still" ? `${j.scene} ${j.cut} ${j.which === "last" ? "尾幀" : "首幀"}，${j.count || 4} 張` : j.kind === "write" ? `${j.scene}：${(j.idea || "").slice(0, 24)}` : j.scene || "");

  const view = () => {
    const p = plan(), n = A.night, on = SD.home && SD.home.on(), run = A.jobs.find((j) => j.state === "running"), small = SD.small(), slim = SD.slim(), over = p.items.length - p.fit;
    const found = (x) => { const s = A.film.scenes.find((k) => k.id === x.scene), i = s.cuts.findIndex((c) => c.id === x.cut); return { s, i, c: s.cuts[i], st: SD.stateOf(s, i) }; };
    const stuck = SD.countOf("stuck"), short = SD.countOf("short");
    return [
      h("div", { class: "head" }, h("h2", { class: small ? "cut1" : "" }, p.items.length ? `今晚 ${p.items.length} 支` : "今晚沒有要拍的"), !small && p.items.length > 0 && h("span", { class: "dim" }, over > 0 ? `跑得完 ${p.fit} 支，剩 ${over} 支排到明晚` : `大約 ${SD.clock(n.start, p.total)} 跑完`),
        h("span", { class: "end row" }, SD.btn(n.on === false ? "暫停中，按一下恢復" : "今晚先不要跑", () => SD.setNight({ on: n.on === false }), { icon: n.on === false ? "play" : "pause" }), on && SD.btn("現在就跑", () => SD.home.now(), { pri: true }))),
      h("div", { class: "body" },
        run && h("div", { class: "pad row g12" }, SD.st("running", `${run.scene} ${run.cut || ""} ${KIND[run.kind]}`), h("div", { class: "bar2 grow" }, h("i", { style: `width:${Math.round((run.progress || 0) * 100)}%` })), h("span", { class: "dim nw" }, run.left ? "約剩 " + SD.mins(run.left) : "")),
        h("div", { class: "row wrap g12", style: "padding:12px 14px 6px" }, h("label", { class: "tick" }, "從", h("input", { type: "time", value: n.start, onchange: (e) => SD.setNight({ start: e.target.value || "00:30" }) })), h("label", { class: "tick" }, "到", h("input", { type: "time", value: n.end, onchange: (e) => SD.setNight({ end: e.target.value || "07:30" }) })), h("label", { class: "tick" }, "你離開電腦", SD.num(n.idle, (v) => SD.setNight({ idle: v }), { min: 0, max: 180, label: "離開幾分鐘" }), "分鐘後才開始"), h("span", { class: "sm dim" }, p.per.real ? `一支約 ${p.per.min.toFixed(1)} 分鐘，照你電腦的紀錄` : `一支先抓 ${p.per.min} 分鐘，粗估。拍滿 3 支後改用你電腦的實際時間`)),
        p.items.length > 0 && [h("div", { class: "night", role: "img", "aria-label": `今晚 ${SD.mins(p.len)}，排了 ${SD.mins(p.total)}` }, p.items.map((x, k) => h("i", { key: k, class: x.end > p.len ? "over" : x.lap ? "lap1" : "", style: `left:${(x.at / Math.max(p.len, p.total)) * 100}%;width:${(x.m / Math.max(p.len, p.total)) * 100}%`, title: `${x.scene} ${x.cut} 第 ${x.lap + 1} 支` }))), h("div", { class: "scale" }, h("span", null, n.start), h("span", null, p.total > p.len ? `${n.end} 之後排不下（斜線）` : `深色是每個 cut 的第 1 支，淺色是第 2 支之後`), h("span", null, p.total > p.len ? "" : n.end))],
        p.small.length > 0 && h("div", { style: "padding:4px 0 10px" }, h("h3", { style: "padding:4px 14px" }, "先做的小工作"), h("table", null, h("tbody", null, p.small.map(({ j, m }) => h("tr", { key: j.id }, h("td", { class: "nw" }, KIND[j.kind]), h("td", { style: "width:100%" }, text(j)), h("td", { class: "nw dim" }, j.state === "running" ? "正在做" : "約 " + SD.mins(m)), h("td", null, SD.btn("", () => SD.dropJob(j.id), { icon: "x", bare: true, title: "不要了" }))))))),
        p.items.length > 0 ? h("table", null, h("thead", null, h("tr", null, h("th", null, "順序"), h("th", null, "cut"), !slim && h("th", null, "內容"), h("th", null, "第幾支"), h("th", null, "預計"), h("th", null, small ? "試過" : "同樣設定試過"), h("th", null, ""))),
          h("tbody", null, p.items.map((x, k) => { const f = found(x), late = x.end > p.len; return h("tr", { key: x.scene + x.cut + x.lap, class: "pickable", onclick: () => SD.go({ board: "board", scene: x.scene, cut: x.cut }), style: late ? { opacity: 0.55 } : null }, h("td", { class: "dim" }, k + 1), h("td", { class: "nw" }, h("div", { class: "row" }, !small && SD.pic(SD.frameOf(f.s, f.i, "first", 160).src, { style: "width:26px;height:46px" }), h("span", null, h("b", null, x.scene + " " + x.cut), h("br"), h("span", { class: "dim sm" }, `${(f.c.out - f.c.in).toFixed(1)} 秒`)))), !slim && h("td", { style: "width:100%" }, h("span", { class: "dim" }, f.c.act)), h("td", { class: "nw" }, x.lap + 1), h("td", { class: "nw" }, late ? "明晚" : SD.clock(n.start, x.end)), h("td", null, h("span", { class: "tries", title: `試過 ${f.st.tries} 次，最多 ${R.limits.max_tries} 次` }, Array.from({ length: R.limits.max_tries }, (_, q) => h("i", { key: q, class: q < f.st.tries ? "used" : "" })))), h("td", null, SD.btn("", (e) => { e.stopPropagation(); SD.edit("今晚不跑 " + x.cut, (film) => { const c = film.scenes.find((q) => q.id === x.scene).cuts.find((q) => q.id === x.cut); if (x.lap) c.takes = x.lap; else c.on = false; }); SD.say(x.lap ? "這支拿掉了" : x.cut + " 今晚不跑", { label: "復原", run: SD.undo }); }, { icon: "x", bare: true, title: "今晚不跑這支" }))); })))
          : h("div", { class: "empty" }, h("h2", null, "沒有料齊的 cut"), h("p", { class: "dim" }, "一個 cut 要有聲音、動作、首幀和尾幀才會排進來。"), SD.btn("去分鏡看缺什麼", () => SD.go({ board: "board" }), { pri: true })),
        (stuck > 0 || short > 0) && h("div", { class: "pad col g4" }, h("h3", null, "沒排進來的"), short > 0 && h("p", null, SD.st("short", `${short} 個 cut 還缺料`)), stuck > 0 && h("p", null, SD.st("stuck", `${stuck} 個 cut 卡關`), h("span", { class: "dim" }, `　同樣設定跑滿 ${R.limits.max_tries} 次都不行，要先改東西`))))
    ];
  };
  const side = () => {
    const last = A.takes.filter((t) => t.made > Date.now() - 86400000 * 1.5 && t.state !== "queued" && !A.film.demo), bad = last.filter((t) => t.state === "error"), why = {};
    for (const t of A.takes) if (t.verdict === "fail") for (const w of t.why || []) why[w] = (why[w] || 0) + 1;
    const top = Object.keys(why).sort((a, b) => why[b] - why[a]), max = Math.max(1, ...Object.values(why));
    return h("div", { class: "insp" }, h("h2", null, "規則"), h("ul", { class: "col" }, [`你在用電腦的時候不會開跑。離開 ${A.night.idle} 分鐘、顯示卡也閒著才開始。`, "天亮時間到就停，拍到一半的那支會先拍完。", "機器自己出錯（當掉、記憶體不夠）會自動再試，最多 2 次，不算在你的次數裡。", `你判「不行」的 cut，下一晚自動再跑。同樣設定最多 ${R.limits.max_tries} 次，滿了就停下來等你改。`].map((x) => h("li", { key: x }, x))),
      h("hr"), SD.tick(!!A.night.fast, (v) => SD.setNight({ fast: v }), "先用快速預覽版拍第 1 支"), h("p", { class: "sm dim", style: "margin-top:-6px" }, "用加速過的模型，畫質和動作會差一點，但很快就看得出這個 cut 行不行。要等電腦回來測過才知道 16G 跑不跑得動。"),
      last.length > 0 && [h("hr"), h("h3", null, "昨晚"), h("p", null, `拍了 ${last.length - bad.length} 支，機器出錯 ${bad.length} 支`)],
      top.length > 0 && [h("hr"), h("h3", null, "到目前為止為什麼失敗"), h("ul", { class: "col g4" }, top.map((k) => h("li", { key: k, style: "display:grid;grid-template-columns:7.5em 1fr 1.6em;gap:8px;align-items:center" }, SD.FAIL[k].label, h("div", { class: "bar2", style: "height:8px;border-radius:1px" }, h("i", { style: `width:${(why[k] / max) * 100}%;background:var(--ink3)` })), h("span", { class: "dim", style: "text-align:right" }, why[k]))))]);
  };
  SD.boards.push({ key: "queue", label: "佇列", icon: "queue", view, side, count: () => SD.tonight(A.film, A.takes, A.jobs).length });
})();

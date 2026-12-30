/* 寫戲：講一個想法，副導寫成劇本；你改，右邊隨時看得到會拍成幾個 cut。改好按「照劇本排時間」，就去聽聲音。 */
(() => {
  const SD = window.SD, h = SD.h, A = SD.app, edit = SD.editScene;

  /* 劇本排過沒有。none 還沒有劇本、new 還沒排過、same 排過而且沒再改、changed 排過之後劇本又改了 */
  const stage = (s) => (!s.script.trim() ? "none" : !s.lines.length && !s.cuts.length ? "new" : s.built && s.built !== SD.hash(s.script) ? "changed" : "same");

  /* ---------- 會拍成幾個 cut：拿一份抄本先排一次，不動到真的 ---------- */
  let memo = { key: "", out: null };
  const tryOut = (s, text) => {
    const key = [A.film.id, s.id, A.lib.people.map((p) => p.id + p.name).join(), text].join("\u0001");
    if (memo.key !== key) memo = { key, out: SD.buildScene({ ...SD.copy(s), script: text }, A.lib.people, SD.usedCuts(s)) };
    return memo.out;
  };
  const plan = (sc, go) => h("ol", { class: "plan" }, sc.cuts.map((c) => h("li", { key: c.id, class: go ? "go" : null, onclick: go ? () => go(c) : null },
    h("div", { class: "row" }, h("b", null, c.id), h("span", { class: SD.offLength(c) ? "warn" : "dim" }, (c.out - c.in).toFixed(1) + " 秒")),
    c.act && h("p", { class: "dim" }, c.act),
    SD.linesOf(sc, c).map((l) => { const who = l.kind === "say" && (l.name || SD.nameOf(l.who)); return h("p", { key: l.id }, who && h("span", { class: "dim" }, who + "："), l.at < c.in - 0.05 ? h("span", { class: "dim" }, "（接著把上一句講完）") : l.kind === "say" ? SD.saidText(l) : `（${l.text || "呼吸"}）`); }))));
  const seen = (s) => {
    const j = draft(s), ready = j && j.state === "done", now = stage(s), real = !ready && (now === "same" || (now === "none" && s.cuts.length > 0)), text = ready ? j.result : s.script;
    if (!text.trim() && !real) return h("div", { class: "seen", key: "seen" }, h("div", { class: "empty" }, h("h2", null, "這裡會先看到拍成幾個 cut"), h("p", { class: "dim" }, "左邊一有劇本，這裡就照語速估每句多長，切成 3 到 5 秒一個 cut。還沒按「照劇本排時間」之前都只是先看看。")));
    const sc = real ? s : tryOut(s, text), len = SD.sceneEnd(sc);
    return h("div", { class: "seen", key: "seen" }, h("div", { class: "row wrap" }, h("h3", null, ready ? "副導這份會拍成" : real ? "排好了" : "會拍成"), h("span", { class: "dim" }, `${sc.cuts.length} 個 cut，${real ? "" : "約 "}${len.toFixed(1)} 秒`)), plan(sc, real && ((c) => SD.go({ board: "sound", cut: c.id, line: "" }))));
  };

  /* ---------- 照劇本排時間 ---------- */
  const rebuild = (s) => {
    const used = A.takes.filter((t) => t.scene === s.id).length, set = s.cuts.filter((c) => c.first || c.last).length, own = s.lines.filter((l) => l.audio).length;
    const go = () => { edit("照劇本重排", (sc) => SD.buildScene(sc, A.lib.people, SD.usedCuts(sc))); SD.shut(); SD.sound.at = 0; SD.go({ board: "sound", cut: "", line: "" }); SD.say("排好了，切點先照聲音切在 3 到 5 秒之間", { label: "復原", run: SD.undo }); };
    if (!used && !set && !own) return go();
    SD.ask(() => [h("h2", null, "照劇本重新排時間？"), h("p", null, `這場的台詞和 cut 會整個重來。${[own && `${own} 句已經有聲音`, set && `${set} 個 cut 已經選好首尾幀`, used && `已經拍了 ${used} 支 take`].filter(Boolean).join("、")}，重排之後會對不起來。`), h("p", { class: "dim" }, "只想改一兩句的話，到「聽聲音」直接在台詞上改就好，不用重排。重排後可以按復原。"), h("div", { class: "acts" }, SD.btn("不要", SD.shut), SD.btn("重排", go, { pri: true }))]);
  };
  const foot = (s) => {
    const now = stage(s), ready = (draft(s) || {}).state === "done", hint = { new: "看過右邊沒問題再按。", changed: "劇本改過，時間還是照舊的。", same: "", none: "" }[now];
    return h("div", { class: "foot row wrap", key: "foot" }, now === "same" && SD.btn("去聽聲音", () => SD.go({ board: "sound" }), { pri: !ready }), SD.btn(now === "new" || now === "none" ? "照劇本排時間" : "照劇本重排", () => rebuild(s), { pri: now !== "same" && !ready, off: now === "none" }), hint && h("span", { class: (now === "changed" ? "warn" : "dim3") + " sm" }, hint));
  };

  /* ---------- 副導：寫好的先放在旁邊給你看，不會自己蓋掉 ---------- */
  const draft = (s) => A.jobs.filter((j) => j.kind === "write" && j.scene === s.id).sort((a, b) => b.made - a.made)[0];
  const on = () => SD.home && SD.home.on();
  const ask = (s) => {
    const idea = (s.idea || "").trim();
    if (!idea) return SD.say("先寫一句這場發生什麼事");
    for (const j of A.jobs.filter((x) => x.kind === "write" && x.scene === s.id)) SD.dropJob(j.id);
    SD.addJob("write", { scene: s.id, idea }); SD.say(on() ? "副導開始寫了" : "記下來了，電腦接上後副導會先做這件");
  };
  const idea = (s) => {
    const j = draft(s), busy = j && (j.state === "queued" || j.state === "running" || j.state === "wait");
    return h("div", { class: "idea", key: "idea" }, SD.text(s.idea, (v) => edit("改想法", (sc) => { sc.idea = v; }, "idea" + s.id), { area: 2, label: "一句想法", place: "一句想法就好。例：主播播到一半，發現稿子拿反了，她硬撐著笑，導播在旁邊一直比手勢。" }),
      h("div", { class: "row wrap" }, busy ? [h("span", { class: "sm grow" }, j.state === "running" ? "副導正在寫，寫好會出現在這裡" : on() ? "排給副導了" : "等電腦接上，副導會先寫這場"), j.state !== "running" && SD.btn("不要了", () => SD.dropJob(j.id), { txt: true })]
        : [SD.btn("交給副導", () => ask(s), { title: "用你電腦裡的本地模型，把想法寫成下面這種格式" }), j && j.state === "failed" ? h("span", { class: "sm bad grow" }, "副導沒寫成：" + (j.say || "沒說原因")) : h("span", { class: "sm dim3" }, "寫好先給你看，不會蓋掉你寫的。")]));
  };
  const written = (s) => {
    const j = draft(s), had = s.script.trim();
    if (!j || j.state !== "done") return null;
    const use = (text) => { edit("用副導寫的劇本", (sc) => { sc.script = text; }); SD.dropJob(j.id); SD.say("放進劇本了，在這裡改", { label: "復原", run: SD.undo }); };
    return h("div", { class: "draft", key: "draft" }, h("h3", null, "副導寫好了，先看一下"), h("pre", null, j.result), h("div", { class: "row wrap" }, SD.btn(had ? "換掉原本的" : "放進劇本", () => use(j.result), { pri: true }), had && SD.btn("接在後面", () => use(s.script.replace(/\s+$/, "") + "\n" + j.result)), SD.btn("不要", () => SD.dropJob(j.id))));
  };

  const view = () => {
    const s = SD.scene();
    return [h("div", { class: "head" }, SD.sceneName(s), h("span", { class: "end dim3 sm" }, SD.small() ? "" : "△ 開頭是動作，括號寫語氣和方向")),
      h("div", { class: "write" }, h("div", { class: "pen" }, idea(s), written(s),
        SD.text(s.script, (v) => edit("改劇本", (sc) => { sc.script = v; }, "script" + s.id), { area: 1, label: "劇本", place: "劇本寫在這裡，或上面寫一句想法交給副導。\n\n△ 女主播把稿子對齊，抬頭看鏡頭。\n女主播（播報）：各位觀眾晚安。\n導播（畫面外左邊，急）：稿子反了。\n（吸一口氣）\n（停 1 秒）" })), seen(s)),
      foot(s)];
  };
  SD.boards.push({ key: "write", label: "寫戲", icon: "script", view, count: () => A.jobs.filter((j) => j.kind === "write" && j.state === "done").length });
})();

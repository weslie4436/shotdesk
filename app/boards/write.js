/* 寫戲：講一個想法，副導把畫面、機位、走位、台詞節奏補齊，寫成劇本；你改，右邊隨時看得到會拍成怎樣。改好按「照劇本排時間」，就去聽聲音。 */
(() => {
  const SD = window.SD, h = SD.h, A = SD.app, edit = SD.editScene;

  /* 劇本排過沒有。none 還沒有劇本、new 還沒排過、same 排過而且沒再改、changed 排過之後劇本又改了 */
  const stage = (s) => (!s.script.trim() ? "none" : !s.lines.length && !s.cuts.length ? "new" : s.built && s.built !== SD.hash(s.script) ? "changed" : "same");
  const kit = (s) => { const pl = SD.placeOf(s); return pl.cams ? null : SD.kit(pl); }, camName = (s, id) => (SD.camsOf(s).find((x) => x.id === id) || {}).name || "";
  const spot = (m) => m.name.split(/[，,]/)[0], spots = (s) => { const K = kit(s); return K ? K.S.marks.filter((m, i, l) => l.findIndex((x) => spot(x) === spot(m)) === i) : []; };

  /* ---------- 會拍成怎樣：拿一份抄本先排一次，不動到真的。odd 是排不出來、要你決定的 ---------- */
  let memo = { key: "", out: null, odd: [] };
  const tryOut = (s, text) => {
    const pl = SD.placeOf(s), key = [A.film.id, A.film.ratio, s.id, pl.id, s.light, (pl.cams || []).map((c) => c.id + c.name).join(), A.lib.people.map((p) => p.id + p.name + (p.alias || "") + p.sex).join(), text].join("\u0001");
    if (memo.key !== key) { const hall = SD.hallOf(s); memo = { key, out: SD.buildScene({ ...SD.copy(s), script: text }, A.lib.people, SD.usedCuts(s), hall), odd: hall.odd }; }
    return memo;
  };
  const plan = (sc, go) => h("ol", { class: "plan" + (A.film.ratio === "16:9" ? " wide" : "") }, sc.cuts.map((c, i) => {
    const was = sc.cuts[i - 1] || {}, fresh = c.cam !== was.cam || c.move !== was.move || c.note !== was.note, how = [camName(sc, c.cam), c.move !== "still" && (SD.R.moves.find((m) => m.key === c.move) || {}).label].filter(Boolean).join("，");      /* 跟前一個一樣的機位不重複寫 */
    const pics = !!(c.cam || c.first || c.last);
    return h("li", { key: c.id, class: [go && "go", pics && "pics"].filter(Boolean).join(" ") || null, onclick: go ? () => go(c) : null },
      pics && h("div", { class: "two" }, ["first", "last"].map((k) => SD.pic(SD.frameOf(sc, i, k, 160).src, { key: k, alt: k === "first" ? "開始" : "結束" }))),
      h("div", null, h("div", { class: "row" }, h("b", null, c.id), h("span", { class: SD.offLength(c) ? "warn" : "dim" }, (c.out - c.in).toFixed(1) + " 秒"), fresh && how && h("span", { class: "end" }, how)),
        fresh && c.note && h("p", { class: "dim" }, c.note),
        c.act && h("p", { class: "dim" }, "△ " + c.act),
        SD.linesOf(sc, c).map((l) => { const who = l.kind === "say" && (l.name || SD.nameOf(l.who)); return h("p", { key: l.id }, who && h("span", { class: "dim" }, who + "："), l.at < c.in - 0.05 ? h("span", { class: "dim" }, "（接著把上一句講完）") : l.kind === "say" ? SD.saidText(l) : `（${l.text || "呼吸"}）`); })));
  }));
  const oddly = (s, odd) => {
    const at = (id) => { const n = spot(kit(s).S.marks.find((m) => m.id === id)); return /(員|客人|的人|另一位)$/.test(n) ? n + "的位置" : n; };      /* 「二號窗口的客人」是位置的名字，不加這幾個字會看成要走到別人那裡 */
    /* 「兩個窗口」拍過去，F019 的臉太小、F001 背對鏡頭，整場講話看不到表情。想看清楚：F019 講話用「櫃檯正面」，F001 講話用「從櫃檯裡看客人」。 */
    const dim = (x) => {
      const cam = (id) => `「${camName(s, id)}」`, can = x.faint.filter((p) => p.try.length).map((p) => `${SD.nameOf(p.who)}講話用${cam(p.try[0])}`).join("，"), how = x.all ? `整場用${cam(x.all.cam)}${x.all.who ? `，${SD.nameOf(x.all.who)}改站${at(x.all.mark)}` : ""}` : can;
      return `${cam(x.cam)}拍過去，${x.faint.map((p) => SD.nameOf(p.who) + (p.why === "small" ? "的臉太小" : "背對鏡頭")).join("、")}，整場講話看不到表情。${how ? `想看清楚：${how}。` : ""}`;
    };
    /* 還有別的機位拍得到他，就講是哪幾個 */
    const tip = (x) => (x.try && x.try.length ? `要拍到的話，在這之前換成${x.try.slice(0, 2).map((id) => `「${camName(s, id)}」`).join("或")}。` : "");
    const say = (x) => {
      if (x.faint) return dim(x);
      if (x.bad) return `這個場景沒有「${x.bad}」這個機位，先空著。`;
      const who = SD.nameOf(x.who), cam = `「${camName(s, x.cam)}」`, spot = at(x.mark);
      if (x.chair) return `${spot}沒有椅子，${who}先擺成站著。要坐的話，換一個有椅子的位置。`;
      if (x.unseen) return `${who}在${spot}，${cam}拍不到，這個動作不會出現在畫面裡。${tip(x)}`;
      if (x.none) return `${who}在${spot}講話，${cam}拍不到那裡，也沒有別人，畫面會是空的。${tip(x)}`;
      if (x.moved) return `${who}本來在${spot}，${cam}拍不到那裡，先移到${at(x.moved)}。要在別的地方，就在動作裡寫位置。`;
      if (x.half) return `${who}講話的時候看不到臉，${cam}拍${spot}只拍得到身體。`;
      return `${who}${x.go ? "要走到" : "在"}${spot}，${cam}拍不到那裡，畫面裡看不到人。${tip(x)}`;
    };
    return odd.length > 0 && h("ul", { class: "odd sm" }, odd.map((x, i) => h("li", { key: i, class: "warn" }, `${x.cut}：` + say(x))));
  };
  /* 劇本寫到制服、女僕裝，或在有專用制服的地方拍，可是還沒有人穿那一類：講一聲，直接從這裡挑 */
  const wearHint = (s, sc, text) => {
    const own = SD.groupAt(SD.placeOf(s)), said = SD.groupIn(text) || {}, all = [...new Set(sc.cuts.flatMap((c) => c.who))].map(SD.who).filter(Boolean);
    const fit = (g) => all.filter((p) => (A.lib.wardrobe || []).some((w) => w.group === g && (!w.sex || w.sex === p.sex))), g = [said.n > 3 && said.g, own, said.g].find((x) => x && fit(x).length && !all.some((p) => (SD.suit(SD.wornBy(s, p.id)) || {}).group === x));
    return g ? h("div", { class: "row wrap sm dim wearhint", key: "wear" }, h("span", null, g === said.g ? `劇本寫到${said.word}，還沒挑是哪一套。` : `這個場景有「${g}」可以挑。`), fit(g).slice(0, 3).map((p) => SD.btn("幫" + p.name + "挑", () => SD.dressIn(p, g), { txt: true, key: p.id }))) : null;
  };
  const seen = (s) => {
    const j = draft(s), ready = j && j.state === "done", now = stage(s), real = !ready && (now === "same" || (now === "none" && s.cuts.length > 0)), text = ready ? j.result : s.script;
    if (!text.trim() && !real) return h("div", { class: "seen", key: "seen" }, h("div", { class: "empty" }, h("h2", null, "這裡會先看到拍成怎樣"), h("p", { class: "dim" }, "一有劇本，這裡就照語速估每句多長，切成 3 到 5 秒一個 cut，照劇本寫的機位和位置把人擺好。還沒按「照劇本排時間」之前都只是先看看。")));
    const t = real ? { out: s, odd: [] } : tryOut(s, text), sc = t.out, len = SD.sceneEnd(sc);
    return h("div", { class: "seen", key: "seen" }, h("div", { class: "row wrap" }, h("h3", null, ready ? "副導這份會拍成" : real ? "排好了" : "會拍成"), h("span", { class: "dim" }, `${sc.cuts.length} 個 cut，${real ? "" : "約 "}${len.toFixed(1)} 秒`)), oddly(s, t.odd), wearHint(s, sc, text), plan(sc, real && ((c) => SD.go({ board: "sound", cut: c.id, line: "" }))));
  };

  /* ---------- 照劇本排時間 ---------- */
  const rebuild = (s) => {
    const used = A.takes.filter((t) => t.scene === s.id).length, set = s.cuts.filter((c) => c.first || c.last).length, own = s.lines.filter((l) => l.audio).length;
    const go = () => { edit("照劇本重排", (sc) => { SD.buildScene(sc, A.lib.people, SD.usedCuts(sc), SD.hallOf(sc)); for (const c of sc.cuts) SD.follow(sc, c); }); SD.shut(); SD.sound.at = 0; SD.go({ board: "sound", cut: "", line: "" }); SD.say("排好了，切點先照聲音切在 3 到 5 秒之間", { label: "復原", run: SD.undo }); };
    if (!used && !set && !own) return go();
    SD.ask(() => [h("h2", null, "照劇本重新排時間？"), h("p", null, `這場的台詞、cut 和站位會整個重來。${[own && `${own} 句已經有聲音`, set && `${set} 個 cut 已經選好首尾幀`, used && `已經拍了 ${used} 支 take`].filter(Boolean).join("、")}，重排之後會對不起來。`), h("p", { class: "dim" }, "只想改一兩句的話，到「聽聲音」直接在台詞上改就好，不用重排。重排後可以按復原。"), h("div", { class: "acts" }, SD.btn("不要", SD.shut), SD.btn("重排", go, { pri: true }))]);
  };
  const foot = (s) => {
    const now = stage(s), ready = (draft(s) || {}).state === "done", hint = { new: "看過排法沒問題再按。", changed: "劇本改過，時間還是照舊的。", same: "", none: "" }[now];
    return h("div", { class: "foot row wrap", key: "foot" }, now === "same" && SD.btn("去聽聲音", () => SD.go({ board: "sound" }), { pri: !ready }), SD.btn(now === "new" || now === "none" ? "照劇本排時間" : "照劇本重排", () => rebuild(s), { pri: now !== "same" && !ready, off: now === "none" }), hint && h("span", { class: (now === "changed" ? "warn" : "dim3") + " sm" }, hint));
  };

  /* ---------- 在哪裡拍。想法講到別的地方就問一聲，不自己換 ---------- */
  const HINT = { SET01: /攝影棚|主播|播報|播新聞|更衣室|導播/, SET11: /教室|黑板|講台|上課|走廊|班上/, SET12: /廁所|洗手台|小便斗/, SET13: /教職員|導師室|教務處|老師辦公室/, SET21: /銀行|提款機|存摺|匯款|號碼牌/, SET31: /公司|電梯|主管室|茶水|辦公室|加班/, SET41: /店到店|取貨|包裹|寄件|超取/, SET51: /咖啡|拿鐵|拉花|吧台|員工休息室/, SET61: /健身|重訓|啞鈴|槓鈴|臥推|深蹲|教練/ };
  const where = (s) => {
    const pl = SD.placeOf(s), idea = s.idea || "", other = HINT[pl.id] && !HINT[pl.id].test(idea) && A.lib.places.find((x) => HINT[x.id] && HINT[x.id].test(idea));
    return h("div", { class: "row wrap", key: "where" }, h("span", { class: "dim" }, "場景"), SD.placeSel(s), SD.lightSel(s), other && h("span", { class: "sm warn" }, `想法講到的地方比較像「${other.name}」。`, SD.btn("換過去", () => { SD.setPlace(other.id); SD.say("場景換成" + other.name, { label: "復原", run: SD.undo }); }, { txt: true })), SD.placeLate(s));
  };

  /* ---------- 副導：寫好的先放在旁邊給你看，不會自己蓋掉 ---------- */
  const draft = (s) => A.jobs.filter((j) => j.kind === "write" && j.scene === s.id).sort((a, b) => b.made - a.made)[0];
  const on = () => SD.home && SD.home.on();
  /* text：把這份補齊。沒給就是照想法寫新的 */
  const ask = (s, text) => {
    const idea = (s.idea || "").trim();
    if (!idea && !text) return SD.say("先寫一句這場發生什麼事");
    if (idea.length > 2000 || (text || "").length > 4000) return SD.say("太長了，副導一次讀不完。先分成兩場再交給它");
    for (const j of A.jobs.filter((x) => x.kind === "write" && x.scene === s.id)) SD.dropJob(j.id);
    const named = (x) => SD.callNames(x, A.lib.people);      /* 副導只認得名單上的名字：f1、別名先換好 */
    SD.addJob("write", { scene: s.id, idea: named(idea), ...SD.seesOf(s), ...(text ? { text: named(text) } : {}) }); SD.say(on() ? "副導開始寫了" : "記下來了，電腦接上後副導會先做這件");
  };
  const idea = (s) => {
    const j = draft(s), busy = j && (j.state === "queued" || j.state === "running" || j.state === "wait"), had = !!s.script.trim();
    return h("div", { class: "idea", key: "idea" }, where(s), SD.text(s.idea, (v) => edit("改想法", (sc) => { sc.idea = v; }, "idea" + s.id), { area: SD.small() ? 3 : 2, label: "一句想法", place: "一句想法就好，其他的副導補。例：主播播到一半，發現稿子拿反了，她硬撐著笑，助理衝進來要換稿子。" }),
      h("div", { class: "row wrap" }, busy ? [h("span", { class: "sm grow" }, j.state === "running" ? "副導正在寫，寫好會出現在這裡" : on() ? "排給副導了" : "等電腦接上，副導會先寫這場"), j.state !== "running" && SD.btn("不要了", () => SD.dropJob(j.id), { txt: true })]
        : [SD.btn(had ? "照想法寫一份新的" : "交給副導", () => ask(s), { title: "用你電腦裡的本地模型，把想法補成一整場：鏡頭、走位、動作、台詞" }), had && SD.btn("把下面這份補齊", () => ask(s, s.script), { title: "你寫好的台詞照抄，缺的鏡頭、走位、動作、停頓幫你補" }),
          j && j.state === "failed" ? h("span", { class: "sm bad grow" }, "副導沒寫成：" + (j.say || "沒說原因")) : h("span", { class: "sm dim3" }, "它照", SD.btn("你的規則", () => SD.go({ board: "setup" }), { txt: true, title: "固定鏡位、有人衝進來、擋鏡頭這些，在進階設定改" }), "補，寫好先給你看，不會蓋掉你寫的。")]));
  };
  /* 補齊的時候台詞該照抄。模型偶爾會動到，動了哪幾句要講 */
  const bare = (x) => x.replace(/[^\u3400-\u9fffA-Za-z0-9]/g, ""), says = (s, text) => SD.parseScript(text, A.lib.people, SD.camsOf(s)).filter((x) => x.type === "line" && x.kind === "say" && bare(x.text)).map((x) => ({ text: x.text, key: (x.who || x.name || "") + "：" + bare(x.text) }));
  const written = (s) => {
    const j = draft(s), had = s.script.trim();
    if (!j || j.state !== "done") return null;
    const use = (text) => { edit("用副導寫的劇本", (sc) => { sc.script = text; }); SD.dropJob(j.id); SD.say("放進劇本了，在這裡改", { label: "復原", run: SD.undo }); };
    const now = j.text ? says(s, j.result).map((x) => x.key) : [], lost = j.text ? says(s, j.text).filter((x) => !now.includes(x.key)) : [];
    return h("div", { class: "draft", key: "draft" }, h("h3", null, j.text ? "副導補齊了，先看一下" : "副導寫好了，先看一下"),
      lost.length > 0 && h("p", { class: "sm warn" }, `你原本的台詞有 ${lost.length} 句被改掉、漏掉或換了人講：${lost.map((x) => `「${x.text}」`).join("")}`), j.text && had && j.text.trim() !== SD.callNames(had, A.lib.people).trim() && h("p", { class: "sm warn" }, "交出去之後你又改過劇本，那些改動不在這份裡。"),
      h("pre", null, j.result), h("div", { class: "row wrap" }, SD.btn(had ? "換掉原本的" : "放進劇本", () => use(j.result), { pri: true }), had && !j.text && SD.btn("接在後面", () => use(s.script.replace(/\s+$/, "") + "\n" + j.result)), SD.btn("不要", () => SD.dropJob(j.id))));
  };

  /* ---------- 不用背機位和位置的名字：挑了就加進劇本 ---------- */
  let caret = -1;                                          /* 剛剛改到劇本的哪裡 */
  const add = (s, text, row) => {
    const box = document.querySelector(".pen > textarea"); if (box && document.activeElement === box) caret = box.selectionStart;
    const old = s.script, at = caret < 0 || caret > old.length ? old.length : caret, end = row ? (old.indexOf("\n", at) < 0 ? old.length : old.indexOf("\n", at)) : at, blank = !old.slice(old.lastIndexOf("\n", end - 1) + 1, end).trim(), put = row ? (blank ? "" : "\n") + text : text;
    edit("加進劇本", (sc) => { sc.script = old.slice(0, end) + put + old.slice(end); }); caret = end + put.length;
    if (!SD.small()) requestAnimationFrame(() => { const t = document.querySelector(".pen > textarea"); if (t) { t.focus(); t.setSelectionRange(caret, caret); } });
  };
  const tools = (s) => {
    const l = SD.camsOf(s), K = kit(s), first = (x) => (x.use || "").split("。")[0];
    return h("div", { class: "row wrap tools", key: "tools" }, h("h3", { class: "grow" }, "劇本"),
      l.length > 0 && SD.pickOne("", l.map((c) => ({ key: c.id, label: c.name + (first(c) ? "：" + first(c) : "") })), (id) => { add(s, `鏡頭：${camName(s, id)}，不動。`, true); SD.draw(); }, { none: "加鏡頭…", label: "加一行鏡頭", title: "挑一個機位，加一行到劇本" }),
      K && SD.pickOne("", spots(s).map((m) => { const l = K.S.cams.filter((c) => K.sees(c.id, m.id)), n = (face) => l.filter((c) => K.head(c.id, m.id) === face).map((c) => c.name).join("、"); return { key: m.id, label: `${spot(m)}（${[n(true) ? n(true) + "拍得到" : l.length ? "" : "沒有機位拍得到", n(false) && n(false) + "看不到臉"].filter(Boolean).join("；")}）` }; }), (id) => { add(s, spot(K.S.marks.find((m) => m.id === id))); SD.draw(); }, { none: "加位置…", label: "加一個位置", title: "寫走位用的名字，例：助理從門口衝到桌子前面" }));
  };

  const view = () => {
    const s = SD.scene(), l = SD.camsOf(s), m = spots(s), at = m.length > 1 ? [`△ 女主播在${spot(m[0])}，把稿子對齊。`, `△ 助理衝到${spot(m[1])}，停住。`] : ["△ 女主播把稿子對齊，抬頭看鏡頭。", "△ 助理衝進來，停住。"];
    return [h("div", { class: "head" }, SD.sceneName(s), h("span", { class: "end dim3 sm" }, SD.small() ? "" : "「鏡頭：」寫機位，△ 寫動作和走位，括號寫語氣和方向")),
      h("div", { class: "write" }, h("div", { class: "pen" }, idea(s), written(s), tools(s),
        SD.text(s.script, (v) => edit("改劇本", (sc) => { sc.script = v; }, "script" + s.id), { area: 1, label: "劇本", place: ["劇本寫在這裡，或上面寫一句想法交給副導。", "", ...(l.length ? [`鏡頭：${l[0].name}，不動。`] : []), at[0], "女主播（播報）：各位觀眾晚安。", "導播（畫面外左邊，急）：稿子反了。", at[1], "（停 1 秒）"].join("\n"), more: { onblur: (e) => { caret = e.target.selectionStart; } } })), seen(s)),
      foot(s)];
  };
  SD.boards.push({ key: "write", label: "寫戲", icon: "script", view, count: () => A.jobs.filter((j) => j.kind === "write" && j.state === "done").length });
})();

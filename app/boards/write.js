/* 寫戲：講一個想法，副導把畫面、機位、走位、台詞節奏補齊，寫成劇本；你改，右邊隨時看得到會拍成怎樣。改好按「照劇本排時間」，就去聽聲音。 */
(() => {
  const SD = window.SD, h = SD.h, A = SD.app, edit = SD.editScene;

  /* 劇本排過沒有。none 還沒有劇本、new 還沒排過、same 排過而且沒再改、changed 排過之後劇本又改了 */
  const stage = (s) => (!s.script.trim() ? "none" : !s.lines.length && !s.cuts.length ? "new" : s.built && s.built !== SD.hash(s.script) ? "changed" : "same");
  const kit = (s) => { const pl = SD.placeOf(s); return pl.cams ? null : SD.kit(pl); }, camName = (s, id) => (SD.camsOf(s).find((x) => x.id === id) || {}).name || "";
  const spot = (m) => m.name.split(/[，,]/)[0], spots = (s) => { const K = kit(s); return K ? K.S.marks.filter((m, i, l) => l.findIndex((x) => spot(x) === spot(m)) === i) : []; };

  /* 整理過的劇本：別人的寫法換成這裡的，不拍不唸的另外列出來，寫了好幾場的一場一場分開（app/core.js 的 SD.tidy） */
  const tidy = (s, text = s.script) => SD.tidy(text, A.lib.people, SD.camsOf(s));

  /* ---------- 會拍成怎樣：拿一份抄本先排一次，不動到真的。odd 是排不出來、要你決定的 ---------- */
  let memo = { key: "", out: null, odd: [] };
  const tryOut = (s, text) => {
    const pl = SD.placeOf(s), key = [A.film.id, A.film.ratio, s.id, pl.id, s.light, (pl.cams || []).map((c) => c.id + c.name).join(), A.lib.people.map((p) => p.id + p.name + (p.alias || "") + p.sex).join(), text].join("\u0001");
    if (memo.key !== key) { const hall = SD.hallOf(s); memo = { key, out: SD.buildScene({ ...SD.copy(s), script: text }, A.lib.people, SD.usedCuts(s), hall), odd: hall.odd }; }
    return memo;
  };
  /* 排好之後還是要看得到哪裡排不出來。他動過時間軸或站位就不算了（core.js 的 SD.oddOf），算過的記著 */
  let odds = { key: "", list: null };
  const oddsOf = SD.oddsOf = (s) => {
    const key = [A.film.id, A.rev, A.takeRev, s.id].join("/"); if (odds.key !== key) odds = { key, list: s.cuts.length ? SD.oddOf(s, A.lib.people, SD.usedCuts(s), SD.hallOf(s), SD.follow) : null };
    return odds.list;
  };
  const plan = (sc, go) => h("ol", { class: "plan" + (A.film.ratio === "16:9" ? " wide" : "") }, sc.cuts.map((c, i) => {
    const was = sc.cuts[i - 1] || {}, fresh = c.cam !== was.cam || c.move !== was.move || c.note !== was.note, how = [camName(sc, c.cam), c.move !== "still" && (SD.R.moves.find((m) => m.key === c.move) || {}).label].filter(Boolean).join("，");      /* 跟前一個一樣的機位不重複寫 */
    const pics = !!(c.cam || c.first || c.last);
    return h("li", { key: c.id, class: [go && "go", pics && "pics"].filter(Boolean).join(" ") || null, onclick: go ? () => go(c) : null },
      pics && h("div", { class: "two" }, ["first", "last"].map((k) => SD.pic(SD.frameOf(sc, i, k, 160).src, { key: k, alt: k === "first" ? "開始" : "結束" }))),
      h("div", null, h("div", { class: "row" }, h("b", null, c.id), h("span", { class: SD.offLength(c) ? "warn" : "dim" }, (c.out - c.in).toFixed(1) + " 秒"), fresh && how && h("span", { class: "end" }, how)),
        fresh && c.note && h("p", { class: "dim" }, c.note),
        c.act && h("p", { class: "dim" }, "△ " + c.act),
        SD.linesOf(sc, c).map((l) => { const who = l.kind === "say" && (l.name || SD.nameOf(l.who)) + (l.face === "offm" && !/^(?:旁白|口白|畫外音)$/.test(l.name) ? "（心裡）" : ""); return h("p", { key: l.id }, who && h("span", { class: "dim" }, who + "："), l.at < c.in - 0.05 ? h("span", { class: "dim" }, "（接著把上一句講完）") : l.kind === "say" ? SD.saidText(l) : `（${l.kind === "fx" ? "音效：" : ""}${l.text || "呼吸"}）`); })));
  }));
  const lenses = (s) => SD.camsOf(s).map((c) => { const use = (c.use || "").split("。")[0]; return { key: c.id, label: c.name + (use ? "：" + use : "") }; });
  const oddly = (s, odd, own) => {                         /* own：是你自己的劇本，不是副導剛寫好還沒收的那份 */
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
    const all = []; for (const x of odd) { const text = say(x), was = all.find((y) => y.text === text); if (was) was.cuts.push(x.cut); else all.push({ text, cuts: [x.cut], bad: x.bad }); }      /* 同一件事好幾個 cut 都有，講一次就好 */
    return all.length > 0 && h("ul", { class: "odd sm" }, all.map((x) => h("li", { key: x.text, class: "warn" }, `${x.cuts.slice(0, 4).join("、")}${x.cuts.length > 4 ? ` 等 ${x.cuts.length} 個` : ""}：${x.text}`, x.bad && s.script.trim() && own && [" ", SD.pickOne("", lenses(s), (id) => { const name = camName(s, id); edit("改用" + name, (sc) => { sc.script = SD.lensAs(sc.script, x.bad, name, A.lib.people, SD.camsOf(sc)); }); }, { none: "改用…", label: `「${x.bad}」改用哪個機位` })])));
  };

  /* ---------- 貼進來的劇本 ---------- */
  /* 選角板上沒有的人：只聽得到聲音，站位圖上不會有他。找人來演，整支片裡叫這個名字的都換。
     本來就寫在畫面外的（導播在耳機裡講話）、旁白、一群人一起喊的，不用找 */
  const CROWD = /^(?:眾人|大家|所有人|全體|全部|[兩三]人|群眾|觀眾|.{1,4}們)$/;
  const strangers = (sc) => {
    const by = new Map();
    for (const l of sc.lines) if (l.kind === "say" && !l.who && l.name && !CROWD.test(l.name)) { const x = by.get(l.name) || { name: l.name, n: 0, off: 0 }; x.n++; if (l.face.startsWith("off")) x.off++; by.set(l.name, x); }
    return [...by.values()].filter((x) => x.off < x.n);
  };
  const castHint = (sc) => {
    const l = strangers(sc); if (!l.length) return null;
    const play = (name, id) => {
      const p = SD.who(id); let n = 0;
      SD.edit("找人演" + name, (f) => { for (const x of f.scenes) { const t = SD.castAs(x.script, name, p.name, l.map((y) => y.name)); if (t !== x.script) { x.script = t; n++; } } });
      SD.say(`${name}由 ${p.name} 演${n > 1 ? `，${n} 場的劇本都換了` : ""}`, { label: "復原", run: SD.undo });
    };
    return h("div", { class: "hint", key: "cast" }, h("p", { class: "sm warn" }, `${l.length > 1 ? "這幾個人" : "這個人"}不在選角板上，現在只會有聲音，畫面裡看不到。`), h("div", { class: "row wrap" }, l.map((x) => h("span", { key: x.name }, SD.pickOne("", SD.likely(x.name, A.lib.people).map((p) => ({ key: p.id, label: SD.tagOf(p) })), (id) => play(x.name, id), { none: `${x.name}（${x.n} 句）找人演…`, label: "找人演" + x.name })))));
  };
  /* 不拍也不唸的。沒寫是誰講的那幾句另外講：漏了名字，補上就會唸 */
  const NOTE = /^(?:標題|說明|介紹)$/, LOST = "沒寫是誰講的";
  const asideHint = (s, text) => {
    const l = tidy(s, text).aside, lost = l.filter((x) => x.kind === LOST), rest = l.filter((x) => x.kind !== LOST), by = new Map(), some = (x) => (x.length > 16 ? x.slice(0, 15) + "…" : x);
    for (const x of rest) { const k = NOTE.test(x.kind) ? "標題和說明" : x.kind; by.set(k, (by.get(k) || 0) + 1); }
    return [lost.length > 0 && h("p", { class: "sm warn lost", key: "lost" }, `有 ${lost.length} 句沒寫是誰講的，不會唸：${lost.slice(0, 3).map((x) => `「${some(x.text)}」`).join("")}${lost.length > 3 ? "……" : ""}。前面加上「名字：」就會唸。`),
      rest.length > 0 && h("details", { class: "sm asides", key: "aside" }, h("summary", null, `有 ${rest.length} 行不拍也不唸：${[...by].map(([k, n]) => `${k} ${n}`).join("、")}`), h("ul", null, rest.map((x, i) => h("li", { key: i }, NOTE.test(x.kind) ? x.text : `${x.kind}：${x.text}`))), by.size > (by.has("標題和說明") ? 1 : 0) && h("p", { class: "dim" }, "字幕、配樂這些，等片子輸出之後再加。"))];
  };
  /* 一份寫了好幾場：一場只能在一個地方拍。拆開之後每一場的地方和時段照抬頭先選好，猜不到的跟前一場一樣 */
  const split = (s) => {
    const t = tidy(s), n = t.parts.length, name = t.scenes.map((x) => spotOf(x).slice(0, 14)); let pl = SD.placeOf(s);
    SD.edit(`拆成 ${n} 場`, (f) => {
      const at = f.scenes.findIndex((x) => x.id === s.id);
      t.parts.forEach((text, i) => {
        if (!i) { const x = f.scenes[at]; x.script = text; if (!(x.title || "").trim()) x.title = name[0]; return; }
        const x = SD.newScene(f.scenes); pl = placeFor(t.scenes[i]) || pl;
        f.scenes.splice(at + i, 0, { ...x, title: name[i], place: pl.id, light: lightFor(pl, t.scenes[i]) || x.light, script: text });
      });
    });
    SD.say(`拆成 ${n} 場了，現在這場是第 1 場`, { label: "復原", run: SD.undo });
  };
  const manyHint = (s) => {
    const t = tidy(s), n = t.parts.length, l = t.scenes.map((x) => spotOf(x) || "沒寫地點"); if (n < 2) return null;
    return h("p", { class: "sm warn lost", key: "many" }, `這份寫了 ${n} 場${t.scenes.some(spotOf) ? `：${l.slice(0, 5).join("、")}${l.length > 5 ? "……" : ""}` : ""}。一場只能在一個地方拍，先拆開再排。`);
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
    const t = real ? { out: s, odd: oddsOf(s) || [] } : tryOut(s, text), sc = t.out, len = SD.sceneEnd(sc);
    return h("div", { class: "seen", key: "seen" }, h("div", { class: "row wrap" }, h("h3", null, ready ? "副導這份會拍成" : real ? "排好了" : "會拍成"), h("span", { class: "dim" }, `${sc.cuts.length} 個 cut，${real ? "" : "約 "}${len.toFixed(1)} 秒`)), !ready && !real && castHint(sc), !ready && !real && manyHint(s), (ready || real || tidy(s).parts.length < 2) && [oddly(s, t.odd, !ready), wearHint(s, sc, text)], !real && asideHint(s, text), plan(sc, real && ((c) => SD.go({ board: "sound", cut: c.id, line: "" }))));
  };

  /* ---------- 照劇本排時間 ---------- */
  const build = (sc, heard) => { SD.buildScene(sc, A.lib.people, SD.usedCuts(sc), SD.hallOf(sc), heard); for (const c of sc.cuts) SD.follow(sc, c); SD.seal(sc); };
  /* 有聲音檔、或正在唸的那幾句的號碼 */
  const voiced = (s) => { const own = SD.full(A.film.id, s.id) + "_"; return [...new Set([...[...A.media.keys()].filter((id) => id.startsWith(own + "L")).map((id) => id.slice(own.length).split("_")[0]), ...A.jobs.filter((j) => j.kind === "voice" && j.scene === s.id && j.line).map((j) => j.line)])]; };
  const rebuild = SD.rebuild = (s) => {
    const used = A.takes.filter((t) => t.scene === s.id).length, set = s.cuts.filter((c) => c.first || c.last).length, had = s.lines.filter((l) => l.audio), heard = () => SD.keepSaid(s.lines, voiced(s));      /* 每排一次要一份新的：它記得哪一句已經配掉了 */
    const now = SD.layout(SD.parseScript(s.script, A.lib.people, SD.camsOf(s)), heard()).lines, kept = now.filter((l) => l.audio).length, own = had.filter((l) => l.src !== "tts" && !now.some((x) => x.audio === l.audio)).length;
    const go = () => {
      edit("照劇本重排", (sc) => build(sc, heard())); SD.shut(); SD.sound.at = 0; SD.go({ board: "sound", cut: "", line: "" });
      const more = SD.unsaid(s).length, auto = SD.auto.on() && more > 0; if (auto) SD.auto.start(s, "voice"); else SD.auto.clear(s);
      SD.say(`排好了，${[kept && `${kept} 句的聲音留著`, auto ? `${more} 句${kept ? "重新" : "開始"}配音` : "切點先照聲音切在 3 到 5 秒之間"].filter(Boolean).join("，")}`, { label: "復原", run: SD.undo });
    };
    if (!used && !set && !own) return go();
    SD.ask(() => [h("h2", null, "照劇本重新排時間？"), h("p", null, `這場的台詞、cut 和站位會整個重來。${[own && `${own} 句是你自己錄的，詞改過了`, set && `${set} 個 cut 已經選好首尾幀`, used && `已經拍了 ${used} 支 take`].filter(Boolean).join("、")}，重排之後會對不起來。`), h("p", { class: "dim" }, "只想改一兩句的話，到「聽聲音」直接在台詞上改就好，不用重排。重排後可以按復原。"), h("div", { class: "acts" }, SD.btn("不要", SD.shut), SD.btn("重排", go, { pri: true }))]);
  };
  const foot = (s) => {
    const now = stage(s), ready = (draft(s) || {}).state === "done", n = now === "same" || ready ? 1 : tidy(s).parts.length, auto = SD.auto.on(), hint = n > 1 ? "一場一場排比較好。" : { new: auto ? "排好會接著配音，做到看得到分鏡。" : "看過排法沒問題再按。", changed: auto ? "劇本改過。沒改到的句子，聲音會留著。" : "劇本改過，時間還是照舊的。", same: "", none: "" }[now];
    return h("div", { class: "foot row wrap", key: "foot" }, now === "same" && [SD.btn("看分鏡", () => SD.reel(s), { icon: "play", pri: !ready }), SD.btn("去聽聲音", () => SD.go({ board: "sound" }))], n > 1 && SD.btn(`拆成 ${n} 場`, () => split(s), { pri: true }), SD.btn(now === "new" || now === "none" ? "照劇本排時間" : "照劇本重排", () => rebuild(s), { pri: now !== "same" && !ready && n < 2, off: now === "none" }), hint && h("span", { class: (now === "changed" && n < 2 ? "warn" : "dim3") + " sm" }, hint));
  };

  /* ---------- 在哪裡拍。想法或劇本的抬頭講到別的地方就問一聲，不自己換 ---------- */
  const HINT = { SET01: /攝影棚|主播|播報|播新聞|更衣室|導播/, SET11: /教室|黑板|講台|上課|走廊|班上/, SET12: /廁|洗手台|小便斗/, SET13: /教職員|導師室|教務處|老師辦公室/, SET21: /銀行|提款機|存摺|匯款|號碼牌/, SET31: /公司|電梯|主管室|茶水|辦公室|加班/, SET41: /店到店|取貨|包裹|寄件|超取/, SET51: /咖啡|拿鐵|拉花|吧台|員工休息室/, SET61: /健身|重訓|啞鈴|槓鈴|臥推|深蹲|教練/, SET71: /小吃|麵攤|麵店|乾麵|切仔麵|陽春麵|黑白切|滷味|路邊攤|攤車/ };
  /* 抬頭「第二場：更衣室／夜／內」拿掉第幾場和時間，剩下「更衣室」 */
  const TIME = /^(?:第.{1,4}[場幕景]戲?|場次?.{0,3}|[日夜晨昏晚內外][日夜內外]?景?|INT\.?|EXT\.?|I\/E\.?|DAY|NIGHT|MORNING|EVENING|LATER|CONTINUOUS|清晨|早晨|早上|上午|中午|下午|傍晚|黃昏|晚上|深夜|半夜|凌晨|白天|稍後|同時|連續|同(?:上|場|一?個?場景)|隔[天日].{0,3}|當[天晚]|翌日|.{1,3}[天日週月年鐘時]後|\d{1,2}|)$/i;
  const spotOf = (say) => say.split(/[\s／/|｜\-–—、，,。：:（）()]+/).filter((x) => !TIME.test(x)).join(" ");
  /* 講到兩個地方（銀行的廁所）：看哪一間對得上的詞多，它自己的機位也算（銀行有廁所那個機位），一樣多照順序。人和事只算一半：主播也會去銀行，在咖啡店也會加班 */
  const WEAK = /^(?:主播|教練|播報|播新聞|走廊|上課|加班)$/, near = (x) => {
    const words = [...new Set(Object.values(HINT).flatMap((re) => x.match(new RegExp(re.source, "g")) || []))], cams = (p) => ((SD.ST.all().find((y) => y.id === p.id) || {}).cams || []).map((c) => c.name).join("｜");
    const of = (p) => { const own = HINT[p.id] && HINT[p.id].test(x) ? cams(p) : null; return own === null ? 0 : words.reduce((n, w) => n + (HINT[p.id].test(w) || own.includes(w) ? (WEAK.test(w) ? 0.5 : 1) : 0), 0); };
    return { of, best: A.lib.places.reduce((a, p) => (of(p) > (a ? of(a) : 0) ? p : a), null) };
  };
  const placeFor = (say) => { const x = spotOf(say), l = A.lib.places; return (x && (l.find((p) => x.includes(p.name)) || near(x).best || (x.length > 1 && l.find((p) => p.name.includes(x))))) || null; };
  /* 時段照抬頭選。每個場景的叫法不一樣：晚上在公司是「加班」、在銀行是「半夜」 */
  const NIGHT = /晚|夜|加班/, WHEN = [[/深夜|半夜|凌晨|打烊|收工|收攤|關門/, /半夜|深夜|打烊|走了|收工|收攤/, NIGHT], [/傍晚|黃昏/, /傍晚|三點半/, NIGHT], [/晚|夜|NIGHT/i, NIGHT], [/日|白天|早|上午|中午|下午|DAY/i, /白天|營業|中午/]];
  const lightFor = (pl, say) => { const l = pl.cams ? [] : SD.kit(pl).states, x = WHEN.find(([re]) => re.test(say)), hit = x && x.slice(1).map((re) => l.find((y) => re.test(y.name))).find(Boolean); return hit ? hit.id : ""; };
  /* 想法或抬頭講到的地方，跟現在選的不一樣：said 是劇本抬頭寫的，other 是比較像的那個場景 */
  const better = (s) => {
    const pl = SD.placeOf(s), said = spotOf(tidy(s).scenes[0] || ""), idea = said || s.idea || "", to = near(idea), mine = to.of(pl), most = to.best ? to.of(to.best) : 0;
    const fits = HINT[pl.id] ? idea.includes(pl.name) || (mine && (mine >= most || (!said && mine >= 1))) : !said || pl.name.includes(said) || said.includes(pl.name);
    return { pl, said, fits, other: !fits && (said ? placeFor(said) : to.best) };
  };
  /* 剛開的一場都是攝影棚。還沒挑過場景的，照想法講到的地方先選好；他自己挑過的不動 */
  const settle = (s) => { const { other } = better(s); if (!SD.auto.on() || s.placed || SD.placeOf(s).id !== "SET01" || !other) return ""; SD.setPlace(other.id, true); return other.name; };
  const where = (s) => {
    const { pl, said, fits, other } = better(s);
    return h("div", { class: "row wrap", key: "where" }, h("span", { class: "dim" }, "場景"), SD.placeSel(s), SD.lightSel(s), said && !fits && !other && h("span", { class: "sm warn" }, `劇本寫的「${said}」這裡還沒有，先用這個拍。`), other && h("span", { class: "sm warn" }, said ? (other.name.includes(said) || said.includes(other.name) ? `劇本寫的是「${other.name}」，現在選的是「${pl.name}」。` : `劇本寫「${said}」，比較像「${other.name}」。`) : `想法講到的地方比較像「${other.name}」。`, SD.btn("換過去", () => { SD.setPlace(other.id); SD.say("場景換成" + other.name, { label: "復原", run: SD.undo }); }, { txt: true })), SD.placeLate(s));
  };

  /* ---------- 副導：寫好的先放在旁邊給你看，不會自己蓋掉 ---------- */
  const draft = SD.draftOf = (s) => A.jobs.filter((j) => j.kind === "write" && j.scene === s.id).sort((a, b) => b.made - a.made)[0];
  const blank = SD.blankScene = (s) => !s.script.trim() && !s.lines.length && !s.cuts.length;
  /* 自動接下去的時候用：副導寫好了，放進劇本、排好時間，算一步，按一次復原就回到還沒寫 */
  SD.takeDraft = (s, j) => { SD.edit("放進副導寫的劇本，排好時間", (f) => { const sc = f.scenes.find((x) => x.id === s.id); sc.script = j.result; build(sc); }); SD.dropJob(j.id); };
  const on = () => SD.home && SD.home.on();
  /* text：把這份補齊。沒給就是照想法寫新的 */
  const ask = (s, text) => {
    const idea = (s.idea || "").trim();
    if (!idea && !text) return SD.say("先寫一句這場發生什麼事");
    const named = (x) => SD.callNames(x, A.lib.people);      /* 副導只認得名單上的名字：f1、別名先換好 */
    const t = text && tidy(s, text), n = t ? t.parts.length : 1, all = t ? named(t.parts.join("\n")) : "", give = all.length > 4000 ? named(t.text) : all;      /* 備註、字幕那些也給它參考，它不會抄進劇本 */
    if (n > 1) return SD.say(`副導一次補一場，這份寫了 ${n} 場`, { label: `拆成 ${n} 場`, run: () => split(s) });
    if (idea.length > 2000 || give.length > 4000) return SD.say("太長了，副導一次讀不完。先分成兩場再交給它");
    for (const j of A.jobs.filter((x) => x.kind === "write" && x.scene === s.id)) SD.dropJob(j.id);
    const auto = !t && blank(s) && SD.auto.on(), to = auto ? settle(s) : "";
    SD.addJob("write", { scene: s.id, idea: named(idea), ...SD.seesOf(s), ...(t ? { text: give } : {}) }); if (auto) SD.auto.start(s, "write"); else SD.auto.clear(s);
    SD.say((to ? `場景照想法選了「${to}」。` : "") + (on() ? "副導開始寫了" : "記下來了，電腦接上後副導會先做這件"));
  };
  /* 補齊的時候台詞該照抄。模型偶爾會動到，動了哪幾句要講 */
  const bare = (x) => x.replace(/[^\u3400-\u9fffA-Za-z0-9]/g, ""), says = (s, text) => SD.parseScript(text, A.lib.people, SD.camsOf(s)).filter((x) => x.type === "line" && x.kind === "say" && bare(x.text)).map((x) => ({ text: x.text, key: (x.who || x.name || "") + "：" + bare(x.text) }));
  /* 整份劇本貼到「想法」那格：副導會當成想法重寫，台詞就不是他寫的了。有鏡頭、名單上的人講了兩句、或同一個人講了兩次，才算劇本；「開頭：…結尾：…」是大綱 */
  const whole = (s) => {
    const x = s.idea || ""; if ((x.match(/\n/g) || []).length < 2) return false;
    const l = SD.parseScript(x, A.lib.people, SD.camsOf(s)), say = l.filter((r) => r.type === "line" && r.kind === "say"), by = say.map((r) => r.who || r.name).filter(Boolean);
    return say.length > 1 && (l.some((r) => r.type === "cam") || say.filter((r) => r.who).length > 1 || new Set(by).size < by.length);
  };
  /* ---------- 給副導看一段影片：整支，或第幾秒到第幾秒。看完寫成一張參考卡存在家裡，想法裡講到它的名字，就照它的節奏拍 ---------- */
  const clip = (s) => A.jobs.filter((j) => j.kind === "watch" && j.scene === s.id).sort((a, b) => b.made - a.made)[0];
  const putAway = (j) => { SD.dropJob(j.id); SD.box.del("blob", j.ref).catch(() => {}); };      /* 影片家裡有一份，這台的可以拿掉 */
  const headOf = (text) => ((/^# (.+)$/m.exec(text || "") || [])[1] || "").trim();
  const like = (s, name) => { if (!(s.idea || "").includes(name)) edit("照參考片段拍", (sc) => { sc.idea = `${(sc.idea || "").trim()}${/[。！？]$/.test((sc.idea || "").trim()) || !(sc.idea || "").trim() ? "" : "。"}照「${name}」的感覺。`; }); SD.say("寫進想法了，再按「交給副導」"); };
  const choose = (s) => SD.file("video/*", false, ([f]) => {
    const x = { url: URL.createObjectURL(f), name: f.name.replace(/\.[^.]*$/, "").slice(0, 24), from: null, to: null, want: "", el: null }, mb = Math.round(f.size / 1e6), far = on() && /^https:/.test(SD.home.base());
    const bad = !SD.R.files[(f.type || "").toLowerCase()] ? "這種影片檔家裡不收，先存成 MP4 再傳" : mb > 400 || (far && mb > 95) ? `這支 ${mb} MB，太大了傳不回家。先在手機上剪出要的那一段` : "";
    const sec = (k, label) => h("div", { class: "row", key: k }, h("span", { class: "dim" }, label), SD.num(x[k], (v) => { x[k] = Number.isFinite(v) ? v : null; SD.draw(); }, { min: 0, step: 0.1, label: label + "第幾秒" }), h("span", { class: "dim" }, "秒"), SD.btn("用現在這一格", () => { x[k] = Math.round((x.el ? x.el.currentTime : 0) * 10) / 10; SD.draw(); }, { txt: true }));
    const go = async () => {
      if (x.to !== null && x.to <= (x.from || 0)) return SD.say("「到」要在「從」的後面");
      const old = clip(s); if (old) putAway(old);
      const ref = await SD.putMedia({ id: `${A.film.id}_V${Math.random().toString(36).slice(2, 8)}`, kind: "ref", name: x.name }, f);
      SD.addJob("watch", { scene: s.id, ref, name: x.name.trim(), want: x.want.trim(), ...(x.from ? { from: x.from } : {}), ...(x.to ? { to: x.to } : {}) }); SD.shut(); URL.revokeObjectURL(x.url);
      SD.say(on() ? "影片傳回家之後，副導就開始看" : "記下來了，電腦接上後副導會看");
    };
    SD.ask(() => [h("h2", null, "給副導看一段影片"), h("video", { key: "v", src: x.url, controls: true, playsinline: true, style: "max-width:100%;max-height:38dvh;margin:0 auto", ref: (el) => { x.el = el; } }),
      bad ? h("p", { class: "warn" }, bad) : h("p", { class: "sm dim" }, "只看一小段：播到那裡，按「用現在這一格」。都不填就是看整支。"), sec("from", "從"), sec("to", "到"),
      SD.field("要學它的什麼", SD.text(x.want, (v) => { x.want = v; }, { area: 2, label: "要學它的什麼", place: "例：打之前先停一下，打到的瞬間聲音整個不見" })), SD.field("叫它什麼", SD.text(x.name, (v) => { x.name = v; }, { label: "叫它什麼", more: { maxlength: 24 } }), "之後在想法裡講到這個名字，副導就照它拍"),
      h("div", { class: "row acts" }, h("span", { class: "grow" }), SD.btn("不要", SD.shut), SD.btn("給副導看", () => SD.guard(go()), { pri: true, off: !!bad }))]);
  });
  /* 整張卡打開來改。進階設定的清單也用這個 */
  SD.cardBox = (was, text, done) => {
    const x = { text }, send = async (t) => { const r = await SD.home.call("PUT", "/api/cards", { was, text: t }, { wait: 20000 }); A.cards = { ...r, at: Date.now() }; SD.shut(); if (done) done(t); };
    SD.ask(() => [h("h2", null, was), h("p", { class: "sm dim" }, "秒數是量出來的；誰在做什麼是它看的，會看錯，直接改。「用在」那行多寫幾個字（例：打架、下雨），想法裡講到就會自己拿出來用。"), SD.text(x.text, (v) => { x.text = v; }, { area: 16, label: "參考卡" }),
      h("div", { class: "row acts" }, SD.btn("刪掉", () => SD.guard(send("").then(() => SD.say(`「${was}」刪掉了`, { label: "復原", run: () => SD.guard(SD.home.call("PUT", "/api/cards", { text: x.text }).then((r) => { A.cards = { ...r, at: Date.now() }; SD.draw(); })) }))), { txt: true, off: !on() }), h("span", { class: "grow sm warn" }, on() ? "" : "電腦接上後才能改"), SD.btn("不改", SD.shut), SD.btn("存起來", () => SD.guard(send(x.text).then(() => SD.say("存好了"))), { pri: true, off: !on() }))]);
  };
  const watched = (s) => {
    const j = clip(s); if (!j) return null;
    if (j.state !== "done") return h("div", { class: "row wrap", key: "clip" }, h("span", { class: "sm grow" + (j.state === "failed" ? " bad" : "") }, j.state === "failed" ? `「${j.name}」沒看成：${j.say || "沒說原因"}` : j.state === "running" ? `副導正在看「${j.name}」` : on() ? `等影片傳回家，副導就看「${j.name}」` : `等電腦接上，副導會看「${j.name}」`), j.state !== "running" && SD.btn(j.state === "failed" ? "知道了" : "不要了", () => putAway(j), { txt: true }));
    const name = headOf(j.result) || j.name, rows = j.result.split("\n").filter((x) => /^(?:這段在演|畫面|為什麼有感覺)：/.test(x));
    return h("div", { class: "watched", key: "clip" }, h("p", null, h("b", null, `副導看完「${name}」了`)), rows.map((x, i) => h("p", { class: "sm", key: i }, x)),
      h("div", { class: "row wrap" }, SD.btn("這場照它拍", () => { like(s, name); putAway(j); }), SD.btn("打開來改", () => SD.cardBox(name, j.result, () => putAway(j)), { txt: true }), SD.btn("先收著", () => { putAway(j); SD.say(`「${name}」存在家裡了。想法裡講到這個名字就會用`); }, { txt: true })));
  };
  /* ---------- 這部戲的世界觀：寫一次，這支片每一場副導都先讀（home/writer.py 的 setting）。存在片子裡，跟著匯出匯入走。每個人自己的事寫在選角的「背景和個性」 ---------- */
  SD.worldBox = () => {
    const x = { text: A.film.world || "" }, long = (t) => t.trim().length > 800;
    const save = () => { const t = x.text.trim(); SD.edit("改世界觀", (f) => { if (t) f.world = t; else delete f.world; }); SD.shut(); SD.say(t ? "世界觀存好了，副導從下一場開始照它寫" : "世界觀清掉了", { label: "復原", run: SD.undo }); };
    SD.ask(() => [h("h2", null, "這部戲的世界觀"), h("p", { class: "sm dim" }, "這部戲發生在什麼樣的世界：什麼年代、什麼地方、跟現實哪裡不一樣、大家都知道的規矩。寫一次，這支片每一場副導都會先讀。每個人自己的事寫在選角的「背景和個性」。"),
      SD.text(x.text, (v) => { const was = long(x.text); x.text = v; if (was !== long(v)) SD.draw(); }, { area: 12, label: "這部戲的世界觀", place: "例：2030 年的台北。電視台還在，可是大家只看直播。每個人頭上都看得到別人給的分數，分數太低進不了店。" }),
      x.text.trim().length > 800 && h("p", { class: "sm warn", key: "long" }, "有點長。副導一次讀前 800 個字，重要的寫前面。"),
      h("div", { class: "row acts" }, h("span", { class: "grow" }), SD.btn("不改", SD.shut), SD.btn("存起來", save, { pri: true }))]);
  };
  const world = () => { const w = (A.film.world || "").trim().replace(/\s+/g, " "); return SD.btn(w ? "世界觀：" + (w.length > 16 ? w.slice(0, 16) + "…" : w) : "寫這部戲的世界觀", SD.worldBox, { txt: true, title: "這部戲發生在什麼樣的世界。寫一次，這支片每一場副導都會先讀" }); };
  const down = (s) => { edit("搬到劇本", (sc) => { sc.script = (sc.script.trim() ? sc.script.replace(/\s+$/, "") + "\n\n" : "") + sc.idea.trim(); sc.idea = ""; }); SD.say("搬到下面的劇本了", { label: "復原", run: SD.undo }); };
  const idea = (s) => {
    const j = draft(s), busy = j && (j.state === "queued" || j.state === "running" || j.state === "wait"), had = !!s.script.trim();
    return h("div", { class: "idea", key: "idea" }, where(s), SD.text(s.idea, (v) => edit("改想法", (sc) => { sc.idea = v; }, "idea" + s.id), { area: SD.small() ? 3 : 2, label: "一句想法", place: "一句想法就好，其他的副導補。例：主播播到一半，發現稿子拿反了，她硬撐著笑，助理衝進來要換稿子。" }),
      whole(s) && h("p", { class: "sm warn whole", key: "whole" }, "這看起來是整份劇本。留在這格，副導會重寫，台詞會變。", SD.btn(had ? "接到下面的劇本後面" : "搬到下面的劇本", () => down(s), { txt: true })),
      h("div", { class: "row wrap" }, busy ? [h("span", { class: "sm grow" }, (j.state === "running" ? "副導正在寫" : on() ? "排給副導了" : "等電腦接上，副導會先寫這場") + (SD.auto.busy(s) ? "。寫好會自己排時間、配音，照聲音切好" : "，寫好會出現在這裡")), j.state !== "running" && SD.btn("不要了", () => SD.dropJob(j.id), { txt: true })]
        : [SD.btn(had ? "照想法寫一份新的" : "交給副導", () => ask(s), { title: "把想法補成一整場：鏡頭、走位、動作、台詞。平常是你電腦裡的本地模型寫；沒有顯示卡的電腦借用 Claude，進階設定的模型那一塊會寫" }), had && SD.btn("把下面這份補齊", () => ask(s, s.script), { title: "你寫好的台詞照抄，缺的鏡頭、走位、動作、停頓幫你補" }),
          j && j.state === "failed" ? h("span", { class: "sm bad grow" }, "副導沒寫成：" + (j.say || "沒說原因")) : h("span", { class: "sm dim3" }, "它照", SD.btn("你的規則", () => SD.go({ board: "setup" }), { txt: true, title: "固定鏡位、有人衝進來、擋鏡頭這些，在進階設定改" }), blank(s) && SD.auto.on() ? "補，寫完自己接著排時間、配音，做到看得到分鏡。" : "補，寫好先給你看，不會蓋掉你寫的。")]),
      watched(s) ? [watched(s), h("div", { class: "row", key: "world" }, world())]
        : h("div", { class: "row wrap", key: "clip" }, SD.btn("給副導看一段影片", () => choose(s), { txt: true, title: "整支，或第幾秒到第幾秒。它看完會記下節奏和拍法，這場可以照著拍" }), world()));
  };
  const written = (s) => {
    const j = draft(s), had = s.script.trim();
    if (!j || j.state !== "done") return null;
    const use = (text) => { edit("用副導寫的劇本", (sc) => { sc.script = text; }); SD.dropJob(j.id); if (SD.auto.on()) return rebuild(s); SD.say("放進劇本了，在這裡改", { label: "復原", run: SD.undo }); };
    const now = j.text ? says(s, j.result).map((x) => x.key) : [], lost = j.text ? says(s, j.text).filter((x) => !now.includes(x.key)) : [], mine = tidy(s), text = j.text ? SD.keepNotes(mine.parts.join("\n"), j.result) : j.result;      /* 備註、字幕那些它不會抄，照原本的位置放回來 */
    return h("div", { class: "draft", key: "draft" }, h("h3", null, j.text ? "副導補齊了，先看一下" : "副導寫好了，先看一下"),
      lost.length > 0 && h("p", { class: "sm warn" }, `你原本的台詞有 ${lost.length} 句被改掉、漏掉或換了人講：${lost.map((x) => `「${x.text}」`).join("")}`), j.text && had && ![mine.parts.join("\n"), mine.text].some((x) => SD.callNames(x, A.lib.people).trim() === j.text.trim()) && h("p", { class: "sm warn" }, "交出去之後你又改過劇本，那些改動不在這份裡。"),
      h("pre", null, text), h("div", { class: "row wrap" }, SD.btn(had ? "換掉原本的" : "放進劇本", () => use(text), { pri: true }), had && !j.text && SD.btn("接在後面", () => use(s.script.replace(/\s+$/, "") + "\n" + j.result)), SD.btn("不要", () => SD.dropJob(j.id))));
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
    const l = SD.camsOf(s), K = kit(s);
    return h("div", { class: "row wrap tools", key: "tools" }, h("h3", { class: "grow" }, "劇本"),
      l.length > 0 && SD.pickOne("", lenses(s), (id) => { add(s, `鏡頭：${camName(s, id)}，不動。`, true); SD.draw(); }, { none: "加鏡頭…", label: "加一行鏡頭", title: "挑一個機位，加一行到劇本" }),
      K && SD.pickOne("", spots(s).map((m) => { const l = K.S.cams.filter((c) => K.sees(c.id, m.id)), n = (face) => l.filter((c) => K.head(c.id, m.id) === face).map((c) => c.name).join("、"); return { key: m.id, label: `${spot(m)}（${[n(true) ? n(true) + "拍得到" : l.length ? "" : "沒有機位拍得到", n(false) && n(false) + "看不到臉"].filter(Boolean).join("；")}）` }; }), (id) => { add(s, spot(K.S.marks.find((m) => m.id === id))); SD.draw(); }, { none: "加位置…", label: "加一個位置", title: "寫走位用的名字，例：助理從門口衝到桌子前面" }));
  };

  const view = () => {
    const s = SD.scene(), l = SD.camsOf(s), m = spots(s), at = m.length > 1 ? [`△ 女主播在${spot(m[0])}，把稿子對齊。`, `△ 助理衝到${spot(m[1])}，停住。`] : ["△ 女主播把稿子對齊，抬頭看鏡頭。", "△ 助理衝進來，停住。"];
    return [h("div", { class: "head" }, SD.sceneName(s), h("span", { class: "end dim3 sm" }, SD.small() ? "" : "「鏡頭：」寫機位，△ 寫動作和走位，括號寫語氣和方向")), SD.auto.bar(s),
      h("div", { class: "write" }, h("div", { class: "pen" }, idea(s), written(s), tools(s),
        SD.text(s.script, (v) => edit("改劇本", (sc) => { sc.script = v; }, "script" + s.id), { area: 1, label: "劇本", place: ["劇本寫在這裡，別的地方寫好的也可以整份貼進來。或是上面寫一句想法交給副導。", "", ...(l.length ? [`鏡頭：${l[0].name}，不動。`] : []), at[0], "女主播（播報）：各位觀眾晚安。", "導播（畫面外左邊，急）：稿子反了。", at[1], "（停 1 秒）"].join("\n"), more: { onblur: (e) => { caret = e.target.selectionStart; } } })), seen(s)),
      foot(s)];
  };
  SD.boards.push({ key: "write", label: "寫戲", icon: "script", view, count: () => A.jobs.filter((j) => j.kind === "write" && j.state === "done").length });
})();

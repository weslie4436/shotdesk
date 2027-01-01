/* 進階設定：一個 cut 拍幾支、要不要自動補拍、加速、用哪幾顆模型。平常鎖著，日常四件事不用進來。
   鎖著的時候每一項都是字，解鎖才變成可以改的，位置不動。 */
(() => {
  const SD = window.SD, h = SD.h, A = SD.app, R = SD.R;
  const open = () => !!A.ui.adv, on = () => SD.home && SD.home.on(), getting = () => !!(A.models && A.models.get && A.models.get.on);
  const GB = (n) => (n >= 100 ? Math.round(n) : Math.round(n * 10) / 10) + " GB";

  /* 一列：名字、現在是什麼（解鎖後換成可以改的）、下面一行小字說明 */
  const row = (o) => h("div", { key: o.key, class: "opt" + (open() ? " open" : "") }, h("span", { class: "k" }, o.name), h("div", { class: "v" }, open() ? o.edit : h("span", null, o.say), o.was && h("span", { class: "dim3 sm" }, "原本：" + o.was)), (open() || o.always) && o.hint && h("p", { class: "sm dim" }, o.hint), o.more);
  const title = (text, back) => h("div", { class: "row sec" }, h("h3", { class: "grow" }, text), open() && back);

  /* ---------- 拍片 ---------- */
  const SHOOT = ["takes", "tries", "again", "mend", "cache", "steps"], MEND = { all: "都修", text: "只貼字", off: "不修" }, same = (k) => A.night[k] === R.tune[k];
  const own = () => A.film.scenes.flatMap((s) => s.cuts).filter((c) => c.takes && !c.all);
  const shoot = () => {
    const n = A.night, tries = Math.max(n.tries, n.takes), quick = n.fast ? n.by || "flash" : "", mine = own();
    const was = (k, f) => (same(k) ? "" : f(R.tune[k])), num = (list, unit) => list.map((x) => ({ key: x, label: x + unit }));
    const lack = quick && on() && !(A.home.fast || []).includes(quick), size = ((A.models || {}).later || []).find((x) => x.v === quick);
    return [
      title("拍片", (!SHOOT.every(same) || n.fast) && SD.btn("恢復原本的", () => { const was2 = Object.fromEntries([...SHOOT, "fast", "by"].map((k) => [k, A.night[k]])); SD.setNight({ ...Object.fromEntries(SHOOT.map((k) => [k, R.tune[k]])), fast: false }); SD.say("拍片這一組恢復原本的了", { label: "復原", run: () => SD.setNight(was2) }); }, { txt: true })),
      row({ key: "takes", name: "每個 cut 一晚拍幾支", say: n.takes + " 支", was: was("takes", (v) => `${v} 支`), edit: SD.seg(n.takes, num([1, 2, 3, 4], ""), (v) => SD.setNight({ takes: v }), { label: "每個 cut 一晚拍幾支" }), hint: "隔天並排挑一支。多拍一支，整晚就少拍一個別的 cut。",
        more: mine.length > 0 && h("p", { class: "sm" }, `這支片有 ${mine.length} 個 cut 自己設了支數，照它自己的。`, open() && SD.btn("全部照這裡", () => { SD.edit("支數都照進階設定", (f) => { for (const s of f.scenes) for (const c of s.cuts) if (!c.all) delete c.takes; }); SD.say("都照這裡了", { label: "復原", run: SD.undo }); }, { txt: true })) }),
      row({ key: "tries", name: "同樣的設定最多拍幾支", say: tries + " 支，滿了就停下來等你改", was: was("tries", (v) => `${v} 支`), edit: SD.seg(tries, num([1, 2, 3, 4, 5, 6].filter((x) => x >= n.takes), ""), (v) => SD.setNight({ tries: v }), { label: "同樣的設定最多拍幾支" }), hint: "都不行就停，等你改了首尾幀、動作或台詞再重新算。" }),
      row({ key: "again", name: "檢查說明顯壞掉的", say: n.again ? "當晚補拍一支" : "不補，留到隔天你看", was: was("again", (v) => (v ? "當晚補拍" : "不補")), edit: SD.seg(n.again, [{ key: true, label: "當晚補拍" }, { key: false, label: "不補" }], (v) => SD.setNight({ again: v }), { label: "檢查說明顯壞掉的" }), hint: "整個人換了一張臉、畫面突然整個換掉、背景大半不對這種。補的也算在上面的支數裡。" }),
      row({ key: "mend", name: "拍完自動修補", say: MEND[n.mend], was: was("mend", (v) => MEND[v]), edit: SD.seg(n.mend, Object.entries(MEND).map(([key, label]) => ({ key, label })), (v) => SD.setNight({ mend: v }), { label: "拍完自動修補" }), hint: "把你選的字貼到電視和招牌上，背景自己多出來的東西蓋掉，顏色越跑越偏的拉回來。另外存一支，挑片的時候可以換回原本的。" }),
      row({ key: "fast", name: "第 1 輪先用快速預覽", say: { "": "不用", flash: "用 HyperFlow", turbo: "用加速外掛" }[quick], was: n.fast ? "不用" : "", edit: SD.seg(quick, [{ key: "", label: "不用" }, { key: "flash", label: "HyperFlow", hint: "整顆換成另一個小模型" }, { key: "turbo", label: "加速外掛", hint: "還是主模型，裝上外掛少走幾步" }], (v) => SD.setNight(v ? { fast: true, by: v } : { fast: false }), { label: "第 1 輪先用快速預覽" }), hint: "畫質和動作差一點，但很快看得出這個 cut 行不行。16GB 跑不跑得動，要等電腦回來測。",
        more: lack && h("p", { class: "sm warn" }, `檔案還沒抓${size ? "，" + GB(size.lack) : ""}。沒抓好之前照正常的拍。`, open() && !getting() && SD.btn("現在抓", () => fetchNow([quick]), { txt: true })) }),
      row({ key: "cache", name: "省步驟加速", say: n.cache ? "開" : "關", was: was("cache", (v) => (v ? "開" : "關")), edit: SD.seg(n.cache, [{ key: true, label: "開" }, { key: false, label: "關" }], (v) => SD.setNight({ cache: v }), { label: "省步驟加速" }), hint: "前後兩步差不多就不重算。比較快，可能會糊一點細節，差多少要等電腦回來並排看。" }),
      row({ key: "steps", name: "每支走幾步", say: n.steps + " 步", was: was("steps", (v) => `${v} 步`), edit: SD.num(n.steps, (v) => SD.setNight({ steps: Math.round(v) }), { min: 8, max: 40, label: "每支走幾步" }), hint: "步數多就比較慢。8 到 40 都可以。快速預覽有自己的步數，不照這個。" })
    ];
  };

  /* ---------- 寫戲到分鏡：交給副導之後要不要一路做到底（app/auto.js） ---------- */
  const chain = () => {
    const yes = A.night.auto !== false, was = R.tune.auto === yes ? "" : "一路做到分鏡";
    return [title("寫戲到分鏡"), row({ key: "auto", name: "交給副導之後", say: yes ? "一路做到有聲音的分鏡" : "每一步都等我按", was, edit: SD.seg(yes, [{ key: true, label: "一路做到分鏡" }, { key: false, label: "每一步都等我按" }], (v) => SD.setNight({ auto: v }), { label: "交給副導之後" }),
      hint: "副導寫好就自己排時間、配音，照真的聲音切好，做完講一聲。你自己寫的劇本，按「照劇本排時間」也會接著配音。已經有劇本的那一場，副導新寫的還是先給你看。" })];
  };

  /* ---------- 副導的規則：你的品味寫一次，每一場都照這些補。存在選角庫裡，手機和電腦看到的是同一份 ---------- */
  const rules = () => {
    const now = SD.taste(A.lib), was = R.taste.join("\n"), list = now.split("\n").filter((x) => x.trim()), same = list.join("\n") === was;
    const put = (v, key) => SD.editLib("改副導的規則", (l) => { if (v === null) delete l.taste; else l.taste = v; }, key);
    return [title("副導的規則", !same && SD.btn("恢復原本的", () => { put(null); SD.say("規則恢復原本的了", { label: "復原", run: SD.undo }); }, { txt: true })),
      row({ key: "taste", name: "每一場都照這些補", say: list.length ? h("ul", { class: "rules" }, list.map((x, i) => h("li", { key: i }, x))) : "沒有規則，副導自己決定",
        edit: SD.text(now, (v) => put(v, "taste"), { area: Math.max(7, list.length + 1), label: "副導的規則，一行一條", place: "一行一條。空白就是不給規則，副導自己決定。" }), hint: "一行一條，手機和電腦看到的是同一份。你在想法裡另外講的優先。" })];
  };

  /* ---------- 副導看過的影片：卡片存在家裡，這裡只有清單 ---------- */
  let looking = false;
  const cards = () => {
    const c = A.cards;
    if (on() && !looking && (!c || Date.now() - c.at > 20000)) { looking = true; SD.home.call("GET", "/api/cards").then((r) => { A.cards = { ...r, at: Date.now() }; }, () => { A.cards = { cards: [], ...A.cards, at: Date.now() }; }).finally(() => { looking = false; if (A.ui.board === "setup") SD.draw(); }); }
    if (!on() || !c || !c.cards.length) return null;
    return [title("副導看過的影片"), row({ key: "cards", name: "想法裡講到名字就會用", say: c.cards.map((x) => x.name).join("、"), edit: h("div", { class: "row wrap" }, c.cards.map((x) => SD.btn(x.name, () => SD.cardBox(x.name, x.text), { key: x.name }))), hint: "在寫戲那頁按「給副導看一段影片」就會多一張。" })];
  };

  /* ---------- 模型：連得到家裡就問家裡，連不到只看得到清單 ---------- */
  let asking = "", tick = 0, typed = {};
  const load = async () => {
    const home = !!on(), me = home ? "home" : "list";
    if (asking === me) return;                                       /* 問到一半斷線或剛連上，就改問另一邊，前一個問的不等了 */
    asking = me;
    let got;
    try { got = home ? await SD.home.call("GET", "/api/models", null, { wait: 20000 }) : await fromList(); }
    catch (e) { got = { ...(A.models && !!A.models.home === home ? A.models : {}), bad: e.message || "問不到" }; }
    if (asking !== me) return;
    asking = ""; A.models = { ...got, at: Date.now(), home };
    if (A.ui.board === "setup") SD.draw();
  };
  const get = async (url) => { const r = await fetch(url); if (!r.ok) throw new Error("讀不到模型清單"); return r.json(); };
  /* 清單在 GitHub 上那份，沒連到家裡的時候用：看得到有哪些、多大、授權怎麼寫，看不到抓了沒 */
  const fromList = async () => {
    const [t, c] = await Promise.all([get("setup/models.json"), get("home/config.default.json")]), pages = (f) => [...new Set(f.map((x) => x.repo || x.ollama).filter(Boolean))];
    const one = (s, f) => { const gb = f.reduce((n, x) => n + x.gb, 0); return { v: s.key, name: s.name, why: s.why, gb, lack: gb, have: false, login: f.some((x) => x.login), by: [...new Set(f.map((x) => x.by).filter(Boolean))], pages: pages(f), lic: [...new Set(f.map((x) => x.lic).filter(Boolean))].map((k) => `${t.licenses[k].name}：${t.licenses[k].say}`) }; };
    const of = (s, key) => t.files.filter((f) => f.set === s.key && (!["fl", "ref"].includes(f.as) || !key || f.as === key));
    return { roles: t.roles.map((r) => ({ key: r.key, name: r.name, why: r.why, own: r.own, to: "", now: c.models[r.key], say: "", note: "", list: t.sets.filter((s) => (s.for || []).includes(r.key)).map((s) => one(s, of(s, r.key))) })), later: t.sets.filter((s) => s.when === "later").map((s) => one(s, of(s))), free: 0, get: { on: false } };
  };
  const swap = async (r, v) => {
    if (!on()) { r.now = v; SD.draw(); return; }                     /* 只有預覽頁走到這裡：換給你看，不會存 */
    A.models = { ...(await SD.home.call("PUT", "/api/models", { role: r.key, value: v }, { wait: 45000 })), at: Date.now(), home: true };
    delete typed[r.key]; SD.draw();
  };
  const fetchNow = (sets) => SD.guard((async () => { const x = await SD.home.call("POST", "/api/fetch", sets ? { sets } : {}); if (A.models) A.models.get = x.get; SD.say("開始抓了，網頁關掉也會繼續"); load(); })());
  /* 來源頁：Hugging Face 的專案，或 Ollama 上那顆的頁面（gemma4:12b 這種官方的在 library 底下） */
  const where = (r, x) => x.pages.map((p) => { const q = p.split(":")[0]; return r.own !== "ollama" ? { text: p, url: "https://huggingface.co/" + p } : q.startsWith("hf.co/") ? { text: q.slice(6), url: "https://huggingface.co/" + q.slice(6) } : { text: p, url: "https://ollama.com/" + (q.includes("/") ? "" : "library/") + q }; });
  const state = (x) => (!A.models.home ? h("span", { class: "dim" }, GB(x.gb)) : x.have ? h("span", { class: "good" }, "抓好了") : x.lack > 0 ? h("span", { class: "warn" }, x.lack < x.gb ? `還差 ${GB(x.lack)}` : `還沒抓，${GB(x.lack)}`) : x.own ? h("span", { class: "warn" }, "還沒抓") : null);
  const seat = (r, said) => {
    const x = r.list.find((y) => y.v === r.now) || { v: r.now, name: r.now || "還沒選", gb: 0, lack: 0, have: false, by: [], pages: [], lic: [], own: true }, t = typed[r.key], can = on() || SD.preview;
    const lic = x.lic.filter((l) => !said.has(l)), again = x.lic.filter((l) => said.has(l)).map((l) => l.split("：")[0]);
    lic.forEach((l) => said.add(l));
    const put = () => { t.busy = true; t.bad = ""; SD.draw(); swap(r, t.text).catch((e) => { if (typed[r.key]) typed[r.key] = { ...t, busy: false, bad: e.message }; SD.draw(); }); };
    return row({ key: r.key, name: r.name, say: [x.name, "　", state(x)],
      edit: [SD.pickOne(t ? "+" : r.now, [...r.list.map((y) => ({ key: y.v, label: `${y.name}${y.gb ? "，" + GB(y.gb) : ""}${y.own && y.why ? `（${y.why}）` : ""}` })), ...(r.list.some((y) => y.v === r.now) ? [] : [{ key: r.now, label: x.name }]), ...(on() ? [{ key: "+", label: "別的，我自己填…" }] : [])], (v) => { if (v === "+") { typed[r.key] = { text: "", bad: "" }; SD.draw(); } else { delete typed[r.key]; SD.guard(swap(r, v)); } }, { label: r.name, off: !can, title: can ? null : "電腦接上後才能換" }), A.models.home && !t && state(x)],
      hint: [r.why, x.why && !x.own && !t ? x.why : ""],
      more: [
        t && h("div", { class: "col g4 mine" }, h("div", { class: "row" }, SD.text(t.text, (v) => { t.text = v; }, { label: "要用哪一顆", place: r.own === "ollama" ? "gemma4:12b 這種名字" : "https://huggingface.co/… 或檔名", more: { onkeydown: (e) => { if (e.key === "Enter" && !e.isComposing) put(); } } }), SD.btn(t.busy ? "看一下…" : "用這個", put, { off: t.busy }), SD.btn("不要", () => { delete typed[r.key]; SD.draw(); }, { txt: true })),
          h("p", { class: "sm " + (t.bad ? "bad" : "dim") }, t.bad || (r.own === "ollama" ? "照 Ollama 網站上的名字寫，還沒抓過的下面按「現在抓」會一起抓。" : `貼 Hugging Face 上那個 .safetensors 檔的網址；或自己把檔案放進 ${r.to}，再填檔名。`))),
        r.say && !/還沒抓齊/.test(r.say) && h("p", { class: "sm warn" }, r.say), r.note && h("p", { class: "sm warn" }, r.note),
        open() && !t && (where(r, x).length > 0 || lic.length > 0 || again.length > 0) && h("p", { class: "sm dim3" }, where(r, x).map((u, i) => [i ? "、" : "來源 ", h("a", { key: u.url, href: u.url, target: "_blank", rel: "noopener" }, u.text)]), x.login ? "（要先登入 Hugging Face 按同意才抓得到）" : "", where(r, x).length > 0 && "。", [...lic, ...again.map((l) => l + "，同上。")].join("")) ] });
  };
  const models = () => {
    const m = A.models, late = m && (m.home || m.bad) && Date.now() - m.at > (m.get && m.get.on ? 1800 : 20000);
    if (!m || late || !!m.home !== !!on()) load();
    clearTimeout(tick); if (m && m.get && m.get.on) tick = setTimeout(() => { if (A.ui.board === "setup") SD.draw(); }, 2000);
    if (!m || !m.roles) return [title("模型"), h("p", { class: "dim", key: "wait" }, m && m.bad ? m.bad + (on() ? "" : "。連上家裡的電腦才看得到。") : "載入中")];
    const miss = m.roles.map((r) => r.list.find((x) => x.v === r.now)).filter((x) => x && !x.have), lack = miss.reduce((n, x) => n + x.lack, 0), g = m.get, said = new Set();
    return [title("模型"),
      m.bad && h("p", { class: "sm warn", key: "bad" }, "剛剛沒問到：" + m.bad),
      !m.home && h("p", { class: "sm dim", key: "off" }, SD.preview ? "預覽頁可以換給你看，不會存。電腦接上後才是真的。" : "電腦接上後才能換，也才看得到抓好了沒。下面是還沒改過的那組。"),
      m.roles.map((r) => seat(r, said)),
      m.home && g.on && h("div", { class: "col g4 last", key: "get" }, h("p", null, g.name ? `正在抓 ${g.name}，${GB(g.got / 1e9)}／${GB(g.bytes / 1e9)}${g.speed ? `，每秒 ${Math.round(g.speed / 1e6)} MB` : ""}` : "正在準備要抓的檔"), g.bytes > 0 && h("div", { class: "bar2" }, h("i", { style: `width:${Math.min(100, (g.got / g.bytes) * 100)}%` }))),
      m.home && !g.on && (miss.length > 0 || g.say) && h("div", { class: "row wrap last", key: "ask" }, miss.length > 0 && SD.btn(lack > 0 ? `現在抓，還差 ${GB(lack)}` : "現在抓", () => fetchNow()), h("span", { class: "sm " + (g.say && g.say !== "都抓好了" ? "warn" : "dim") }, [g.say, miss.length > 0 && `放模型的硬碟還有 ${m.free} GB${m.free < lack + 5 ? "，不夠" : ""}`].filter(Boolean).join("。")))];
  };

  const view = () => [
    h("div", { class: "head" }, h("h2", null, "進階設定"), h("span", { class: "end" }, SD.btn(open() ? "鎖起來" : "解鎖來改", () => { typed = {}; SD.go({ adv: !open() }); }, { icon: open() ? "lock" : "unlock" }))),
    h("div", { class: "body" }, h("div", { class: "opts" }, h("p", { class: "dim" }, open() ? "改了從下一支開始算。解鎖的時候，分鏡每個 cut 也會多出拍法、支數、聲音要不要鎖。" : "這裡是調好的一組，平常不用動。"), chain(), shoot(), rules(), cards(), models()))
  ];
  SD.boards.push({ key: "setup", label: "進階設定", icon: "gear", view, count: () => 0 });
})();

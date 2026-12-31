/* 不碰畫面、不碰網路的規則：命名、斷句、排時間、切鏡頭、判斷狀態。
   home/core.py 有同一套（只取主機需要的），改這裡要一起改，tests/test_same.py 會比對兩邊結果。 */
(() => {
  const SD = (window.SD = window.SD || {});
  const R = (SD.R = window.SD_RULES);
  const L = R.limits;
  const by = (list) => Object.fromEntries(list.map((x) => [x.key, x]));
  const HOW = by(R.how), FACE = by(R.face), LINK = by(R.links), ROUTE = by(R.routes), STATE = by(R.states), FAIL = by(R.fails);
  Object.assign(SD, { HOW, FACE, LINK, ROUTE, STATE, FAIL });
  const r2 = (n) => Math.round(n * 100) / 100;
  SD.r2 = r2;
  /* 這個場景平常的聲音（底聲）：他選的（bed）；沒選過就照場景配，都沒有就是冷氣。none 是不要，own 是他自己錄的那段（tape）。回傳 { key, id, db } */
  SD.bedOf = (pl) => { const p = pl || {}, k = p.bed || R.bed_at[p.id] || "ac", odd = k === "none" || k === "own"; return { key: odd ? "" : R.beds.some((b) => b.key === k) ? k : "ac", id: k === "own" ? p.tape || "" : "", db: R.bed_db + (p.loud || 0) }; };
  /* 這個人有哪幾條體型。有的欄位只有女生有 */
  SD.buildOf = (p) => R.build.filter((b) => !b.sex || b.sex === ((p || {}).sex || "F"));
  /* 這段特徵裡寫到衣服的那幾句。出圖的時候不帶進去，不然換穿別套會兩件打架。頭套、項鍊、蝴蝶結是認人用的，算特徵，不算衣服 */
  const GARB = new RegExp(R.garb.is, "i"), WORN = new RegExp(R.garb.not, "i");
  SD.garb = (text) => (text || "").split(/[；;，,、。.\n]/).map((x) => x.trim()).filter((x) => GARB.test(x) && !WORN.test(x));
  /* 兩個人的體型差多少：每條滑桿的差，加上身高差（3 公分算一格） */
  const apart = (a, b) => Math.sqrt(R.build.reduce((s, x) => s + Math.pow(((a.build || {})[x.key] || 0) - ((b.build || {})[x.key] || 0), 2), Math.pow(((a.height || 165) - (b.height || 165)) / 3, 2)));
  SD.plain = (p) => !p.local && SD.buildOf(p).every((b) => !(p.build || {})[b.key]);
  /* 體型一條都還沒調的人，幫他們各配一種身材類型，身高差不多的盡量配不一樣的。特徵裡寫了的照特徵。
     這只是建議，畫給他看、他點了才用。回傳 { 角色編號: 類型 } */
  SD.spread = (people) => {
    const out = {};
    for (const sex of ["F", "M"]) {
      const types = R.bodies.filter((t) => t.sex === sex), all = people.filter((p) => (p.sex || "F") === sex), got = all.filter((p) => !SD.plain(p)), used = {};
      const give = (p, t) => { out[p.id] = t; used[t.key] = (used[t.key] || 0) + 1; got.push({ height: p.height, build: t.build }); };
      const said = (p) => types.find((t) => t.words && new RegExp(t.words).test(p.marks || "")), rest = all.filter(SD.plain).sort((a, b) => (b.height || 0) - (a.height || 0) || (a.id < b.id ? -1 : 1));
      for (const p of rest) if (said(p)) give(p, said(p));
      for (const p of rest) if (!said(p)) {
        const cm = p.height || 165, score = (t) => Math.min(9, ...got.map((q) => apart(q, { height: cm, build: t.build }))) - (used[t.key] || 0) * 1.2 - (t.tall && (cm < t.tall[0] || cm > t.tall[1]) ? 3 : 0);
        give(p, types.map((t) => [score(t), t]).reduce((a, b) => (b[0] > a[0] + 1e-9 ? b : a))[1]);
      }
    }
    return out;
  };

  /* ---------- 命名：F001_SC01_C010_T03 ----------
     F 片、SC 場、C 鏡頭、L 台詞；最後一段：T 影片、S 機器出的靜圖、V 機器出的聲音、X 接好的片、U 你傳的圖、R 你錄的聲音 */
  const num = (id) => parseInt((/(\d+)[A-Z]?$/.exec(id || "") || [0, 0])[1], 10);
  /* 片子的號碼只是座位，born 才是身分：每支片開的時候發一個，一輩子不變。救回備份之後號碼會重新發，同一個 F004 可能是兩支片 */
  SD.other = (a, b) => !!(a && b && a.born && b.born && a.born !== b.born);
  /* 只看同一種號碼：拿掉的清單裡人、場景、衣服混在一起，拿掉 W41 不能讓下一位演員變成 ACT42。
     演員的 98、99 號留給驗證片頂替用的兩個人，不算進去，不然下一位會跳到 100 */
  SD.nextId = (list, prefix, width = 2, step = 1) => {
    const top = list.reduce((m, x) => { const id = String(x.id || x), n = num(id); return !new RegExp("^" + prefix + "\\d").test(id) || (prefix === "ACT" && n > 97) ? m : Math.max(m, n); }, 0);
    return prefix + String((Math.floor(top / step) + 1) * step).padStart(width, "0");
  };
  /* 演員的流水號：女生 F001 起、男生 M001 起。f1、F01、全形的 Ｆ００１ 都認得，回傳寫正的；不是流水號就回空的。
     接下一號要看拿掉過的，不然以前劇本裡的 F003 會變成別人 */
  SD.codeOf = (s) => { const m = /^\s*([FM])\s?(\d{1,5})\s*$/i.exec(String(s || "").normalize("NFKC")); return m && +m[2] && +m[2] < 1000 ? m[1].toUpperCase() + String(+m[2]).padStart(3, "0") : ""; };
  SD.nextCode = (lib, sex) => SD.nextId([...lib.people.map((p) => p.name || ""), ...(lib.gone || [])], sex === "M" ? "M" : "F", 3);
  /* 插在中間時取中間的號碼（C010 和 C020 之間是 C015），擠不下才往後排。順序看清單位置，不看號碼。
     gone 是用過又拿掉的號碼：不能再發，不然新的 cut 會接收舊 cut 拍過的片和判定。 */
  SD.idBetween = (list, i, prefix, gone = []) => {
    const a = num(list[i] && list[i].id), next = list[i + 1], b = next ? num(next.id) : 0, mid = Math.floor((a + b) / 2);
    const used = new Set([...list.map((x) => num(x.id)), ...gone.map(num)]);
    if (next) for (let d = 0; mid - d > a || mid + d < b; d++) for (const n of [mid - d, mid + d]) if (n > a && n < b && !used.has(n)) return prefix + String(n).padStart(3, "0");
    return SD.nextId([...list, ...gone], prefix, 3, 10);
  };
  SD.full = (...ids) => ids.map((x) => (typeof x === "string" ? x : x.id)).join("_");
  SD.parseName = (s) => {
    const m = /^(F\d{3})(?:_(SC\d{2}))?(?:_([CL]\d{3}))?(?:_([TVSX]\d{2}|[UR][0-9a-z]{4}))?$/.exec(s || "");
    return m ? { film: m[1], scene: m[2] || "", item: m[3] || "", version: m[4] || "" } : null;
  };

  /* ---------- 說話要幾秒（還沒有聲音檔時先估） ---------- */
  const count = (text) => {
    const cjk = (text.match(/[\u3400-\u9fff]/g) || []).length;
    const word = (text.match(/[A-Za-z]+/g) || []).length;
    const digit = (text.match(/\d/g) || []).length;
    return cjk + word * 1.6 + digit;
  };
  SD.speakSec = (text, how = "chat", kind = "say") => {
    text = String(text || "");
    if (kind === "breath") return /嘆/.test(text) ? 1.2 : /喘/.test(text) ? 1.6 : /咳|喉嚨/.test(text) ? 0.9 : 0.7;
    if (kind === "fx") return 1;
    if (kind === "room") return 5;
    const rate = (HOW[how] || HOW.chat).rate;
    const soft = (text.match(/[，、；：,;:]/g) || []).length * 0.2;
    const hard = (text.replace(/[。！？!?.…]+\s*$/, "").match(/[。！？!?]|…+|——/g) || []).length * 0.42;
    return r2(Math.max(0.5, count(text) / rate + soft + hard));
  };
  /* 嘆氣跟台詞一口氣演完，不另外接（切開再接，導演聽過說不像）。lead 記在台詞上：開口前先嘆一口氣 */
  const lead = (l) => (l.kind === "say" && l.lead) || "";
  SD.lineSec = (l) => r2(SD.speakSec(l.text, l.how, l.kind) + (lead(l) ? SD.speakSec(lead(l), "", "breath") : 0));
  SD.saidText = (l) => (lead(l) ? `（${lead(l)}）` : "") + (l.text || "");

  /* ---------- 劇本 → 動作和台詞 ---------- */
  const BREATH = /吸(一口)?氣|喘|嘆|呼(一口|出)|深呼吸|清.{0,2}喉嚨|咳|吞口水|吐(一口)?氣/;
  const HEAD = /^(場景|時間|地點|人物|備註|場次|日|夜|內|外)$/;
  const NUMS = { 半: 0.5, 一: 1, 兩: 2, 二: 2, 三: 3, 四: 4, 五: 5 };
  const pauseOf = (s) => {
    const m = /停(?:頓|了|個)?\s*(\d+(?:\.\d+)?|[半一兩二三四五])\s*秒/.exec(s || "");
    return m ? (NUMS[m[1]] || parseFloat(m[1])) : 0;
  };
  const OVER = /搶話|搶著|打斷|插嘴|插話/;               /* 對方還沒講完就開口 */
  /* 情境先比：「小聲威脅」是威脅，不是普通的氣音 */
  const howOf = (hint, dflt) => { const hit = (h) => h.words.some((w) => hint.includes(w)); return (R.how.find((h) => h.scene && hit(h)) || R.how.find(hit) || { key: dflt }).key; };
  const faceOf = (hint) => {
    const right = /右/.test(hint);
    if (/(畫面|鏡頭)外|畫外|旁白|\bOS\b|\bO\.S|\bVO\b|\bV\.O/i.test(hint)) return right ? "offr" : "offl";
    if (/背對/.test(hint)) return "away";
    if (/低頭|低著頭/.test(hint)) return "down";
    if (/轉頭|旁邊|側過|[往向朝看][左右]|看[著向了][左右]/.test(hint)) return right ? "right" : "left";
    return /鏡頭|觀眾/.test(hint) ? "cam" : "";
  };
  /* 括號裡寫的動作：「走進畫面」「站在桌子右邊」「拍桌」。不是語氣也不是方向，拿出來當一行動作。STEP 是人換地方、換姿勢，HAND 是手上和臉上的動作 */
  const STEP = /[衝跑走闖追逃溜鑽][進出到過回向近上開入離來掉]|往.{1,8}[衝跑走]|[站坐蹲跪趴躺]([起下在著到回進]|了)|起身|離開|轉身|進來|出去|過[來去]|(湊|靠|退|繞|擠|撲)(到|近|過|後|開|回|向|在)/;
  const HAND = new RegExp("^(一邊|邊|又|再|突然|忽然|猛地|慢慢|緩緩|立刻|馬上|用力|輕輕|大力|雙手|單手|兩手|伸手|用手|手|把|將)*(拿|抓|放(?![軟輕低慢柔鬆])|丟|推(?!託|卸|辭)|拉|指(?!責)|遞|伸|揮|拍(?!馬)|敲|擦|摸|抱(?!怨|歉)|握|翻|打開|打字|關上|關掉|按|踢|踹|搥|捶|撐|捏|摀|捂|遮|擋|咬(?!牙)|喝(?!斥|令|止|叱)|吃(?!驚|力|醋|虧)|嚼|掀|撿|撥|收(?!斂)|整理|寫|簽|戴|脫|穿|綁|扯|甩|摔|砸|撞|攤|聳|皺|瞪|盯|瞄|愣|點頭|搖頭|抬頭|抬起頭|回頭|閉|睜|瞇|眨|鞠躬|彎腰|比(了|出|個|著)|看.{0,3}(手機|稿|錶|螢幕|文件|窗)|(看|望|盯|瞄)(著|向)(?![她他你妳對鏡觀左右旁]))|(講|打|接|聽|拿|滑|看|對).{0,3}(電話|手機|對講機)");
  const bits = (hint) => hint.split(/[，,、；;]|\s+/).map((x) => x.trim()).filter(Boolean), deed = (x) => STEP.test(x) || (HAND.test(x) && !/^低頭$/.test(x));
  /* 他自己形容的語氣（快哭出來、壓著火、像在背書），清單上沒有的，原字留著交給配音和影片，不能默默丟掉。
     「很生氣」「壓低聲音」拿掉語氣的字和虛字就沒剩什麼，不用再記一次；「氣到講不出話」還有別的意思，整句留 */
  const FILL = /非常|有點|有些|一點|稍微|微微|故意|刻意|突然|聲音|語氣|口氣|語調|樣子|[很好更最太超的地得著了些說講話在用以帶]/g;
  const moodOf = (hint, how) => bits(hint.replace(/停(頓|了|個)?\s*[\d.半一兩二三四五]+\s*秒/g, "，")).filter((x) => {
    const own = [how, "chat"].flatMap((k) => HOW[k] ? [HOW[k].label, ...HOW[k].words] : []).filter((w) => x.includes(w)), cut = (s) => own.reduce((y, w) => y.replace(w, ""), s);
    return !deed(x) && !faceOf(x) && !OVER.test(x) && !BREATH.test(x) && !/^(看|望|對|朝|面對|轉)[著向了]?[她他你妳對]/.test(x) && (own.length ? Math.min(cut(x).replace(FILL, "").length, cut(x.replace(FILL, "")).length) > 1 : /\p{L}/u.test(x));
  }).join("，").slice(0, 40);
  SD.tellOf = (l) => (l.how || "") + (l.mood ? "｜" + l.mood : "");      /* 這句要怎麼講。語氣改了，聲音和片子都算舊的 */
  /* 台詞只有「……」：沒有字可以唸，就是這個人沒有說話，算一個動作。括號裡寫的樣子（愣住、看鏡頭）留著，語氣和搶話用不到。人在畫面外就只是停一下 */
  const MUTE = /^[^\p{L}\p{N}]+$/u, mute = (name, hint) => /^off/.test(faceOf(hint)) ? { type: "wait", sec: 1 }
    : { type: "act", text: name + [...bits(hint).filter((x) => deed(x) || (!howOf(x, "") && !OVER.test(x) && !pauseOf(x))), "沒有說話"].join("，") };
  /* 沒寫方向的：播報、跟觀眾打招呼是對鏡頭，其他都是看著對方講。
     剛剛在播報的人接著往下講（中間沒有別人插嘴、沒有動作），或硬撐著講下去、講的是新聞的話，還是對鏡頭；叫了「你」、在問人、壓低聲音的，是跟旁邊的人講 */
  const GREET = /^[^你妳]*(各位(觀眾|聽眾|網友|鄉親)|觀眾(朋友|們)?(大家|[，,、！!晚早午好您])|收[看聽](?!率|人)|歡迎(回|繼續))/, NEWS = /新聞|報導|記者|連線|氣象|天氣|下一則|接下來|以上|帶您|為您|稍後|廣告|消息|畫面/, ASK = /[你妳]|誰|^[欸誒喂嘿蛤]|[？?]$/, QUIET = new Set(["whisper", "threat", "jolt", "tired"]);
  const aimAt = (out) => {
    const aired = new Set(); let live = "";
    for (const x of out) {
      if (x.type === "act" && !(x.by && x.by === live)) live = "";
      if (x.type !== "line") continue;
      const id = x.who || x.name, how = HOW[x.how] || {}, on = live && (!id || id === live);
      if (!x.face) x.face = (x.kind === "breath" ? on : x.how === "anchor" || how.base === "anchor" || GREET.test(x.text) || (aired.has(id) && !ASK.test(x.text) && !QUIET.has(x.how) && (on || x.how === "forced" || NEWS.test(x.text)))) ? "cam" : "mate";
      if (x.kind === "say") { live = x.face === "cam" ? id : ""; if (live) aired.add(id); }
    }
    return out;
  };
  /* 「鏡頭：正面半身，手持。她偏左邊，螢幕擋到右下角。」→ 哪個機位、怎麼動、怎麼框。cams 是這個場景的機位 [{ id, name }]。
     機位的名字對不上，bad 會記下來（寫戲那頁會講），整句留在怎麼框裡，不會不見 */
  const lensOf = (body, cams) => {
    const [, head, tail] = /^([^。]*)。?\s*(.*)$/.exec(body), it = { type: "cam", cam: "", move: "", note: "", bad: "" }, rest = [], has = (x) => { const s = x.replace(/^(鏡頭|機器|運鏡|慢慢|輕輕|稍微|微微|一直)+/, ""); return R.moves.find((m) => (m.words || []).some((w) => s.startsWith(w))); };
    head.split(/[，,、；;]/).map((x) => x.trim()).filter(Boolean).forEach((x, i) => {
      const id = (/^(?:機位|鏡位)?\s*([A-Za-z]\d?)\s*(?:機位|鏡位|機)?$/.exec(x) || [])[1], fit = (f, up) => cams.filter(f).sort((a, b) => (a.name.length - b.name.length) * up)[0];
      const c = !it.cam && i < 2 && (cams.find((k) => k.name === x || (id && k.id === id.toUpperCase())) || fit((k) => k.name && x.includes(k.name), -1) || fit((k) => x.length > 1 && k.name.includes(x), 1));
      if (c) { it.cam = c.id; x = x.length > c.name.length ? x.replace(c.name, "").trim() : ""; if (!x) return; }
      const m = !it.move && x.length < 9 && has(x);
      if (m) it.move = m.key; else if (!c) rest.push(x);
    });
    if (!it.cam && cams.length) { it.bad = head.split(/[，,、；;]/)[0].trim(); if (it.bad.length < 9 && rest[0] === it.bad && !/^只?(看|拍|擋|露)|擋[到住]|偏[左右]|[看拍]得?到/.test(it.bad)) rest.shift(); }      /* 找不到的機位名字不混進「怎麼框」 */
    it.note = [rest.join("，"), tail.trim()].filter(Boolean).join("。").replace(/。$/, "");
    return it;
  };
  /* 動作裡叫演員的各種寫法，都換成他的名字：f1、F01、F0001、全形的流水號，還有別名（「值班店長」）。台詞一個字都不動。
     「電視在播 F1」「F1 賽車」「M1 筆電」不是演員，「走進院長室」也不是在講院長。別名跟別人的名字撞到（別名主播、另一位叫林主播）就不換 */
  const CODE = /(?<![A-Za-z0-9０-９]|播\s*)[FMＦＭ]\s?[0-9０-９]{1,5}(?![A-Za-z0-9０-９]|\s*(?:賽車|比賽|轉播|賽事|車隊|筆電|晶片|電腦|手機))/gi;
  const callsIn = (people) => {
    const by = new Map(people.filter((p) => SD.codeOf(p.name)).map((p) => [SD.codeOf(p.name), p.name]));
    const also = people.filter((p) => p.name && (p.alias || "").length > 1 && !people.some((q) => q.name && q.name.includes(p.alias))).sort((a, b) => b.alias.length - a.alias.length)
      .map((p) => [new RegExp(p.alias.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "(?!室|辦公|椅|桌|車|家|台|的位子)", "g"), p.name]);
    return (s) => also.reduce((t, [re, name]) => t.replace(re, () => name), String(s || "").replace(CODE, (x) => by.get(SD.codeOf(x)) || x));
  };
  /* whole：整個就是他的名字才算（交給副導的那份，多出來的字不能掉）；沒給的話，寫一半、多幾個字也認 */
  const whoIs = (name, people, whole) => {
    const code = SD.codeOf(name), one = (f) => people.find(f), some = (String(name || "").match(CODE) || []).map(SD.codeOf);
    return one((x) => x.name === name || x.id === name) || (code && one((x) => SD.codeOf(x.name) === code)) || one((x) => x.alias && x.alias === name)
      || (name && !whole && (one((x) => (SD.codeOf(x.name) ? some.includes(SD.codeOf(x.name)) : x.name && (name.includes(x.name) || x.name.includes(name)))) || one((x) => x.alias && (x.alias.includes(name) || name.includes(x.alias))))) || null;
  };
  /* 用流水號的人，不管劇本怎麼叫他，出來都寫號碼 */
  const nameFor = (p, said) => (p && SD.codeOf(p.name) ? p.name : said);
  const TALK = /^([^：:（(]{1,12}?)(\s*(?:[（(][^）)]*[）)])?\s*[：:]\s*.*)$/;
  /* 整份劇本（或一句想法）裡的叫法換好，交給副導之前用。它只認得名單上的名字 */
  SD.callNames = (text, people = []) => {
    const mend = callsIn(people);
    return String(text || "").split(/\r?\n/).map((raw) => { const m = !/^\s*([△▲]|(鏡頭|機位|鏡位)\s*[：:])/.test(raw) && TALK.exec(raw.trim()), p = m && whoIs(m[1].trim(), people, true); return p ? nameFor(p, m[1].trim()) + m[2] : m && !HEAD.test(m[1].trim()) ? mend(m[1]) + m[2] : mend(raw); }).join("\n");
  };

  /* 流水號換過之後，劇本裡寫的跟著換。to：{F001: "F026"}。台詞不動 */
  SD.recode = (text, to) => {
    const swap = (s) => s.replace(CODE, (x) => to[SD.codeOf(x)] || x);
    return String(text || "").split(/\r?\n/).map((raw) => { const m = !/^\s*([△▲]|(鏡頭|機位|鏡位)\s*[：:])/.test(raw) && TALK.exec(raw.trim()); return m && !HEAD.test(m[1].trim()) ? swap(m[1]) + m[2] : swap(raw); }).join("\n");
  };
  /* 整支片：劇本、想法、每個 cut 的動作和提醒、台詞是誰講的 */
  SD.recodeFilm = (film, to) => {
    for (const s of film.scenes || []) {
      for (const k of ["script", "idea"]) if (s[k]) s[k] = SD.recode(s[k], to);
      for (const c of s.cuts || []) for (const k of ["act", "note"]) if (c[k]) c[k] = SD.recode(c[k], to);
      for (const l of s.lines || []) if (l.name && to[SD.codeOf(l.name)]) l.name = to[SD.codeOf(l.name)];
    }
    return film;
  };

  SD.parseScript = (text, people = [], cams = []) => {
    const out = [], rows = String(text || "").split(/\r?\n/).map((x) => x.trim()).filter(Boolean), mend = callsIn(people);
    for (const s of rows) {
      const lens = /^[△▲]?\s*(?:鏡頭|機位|鏡位)\s*[：:]\s*(.+)$/.exec(s);
      if (lens) { const it = lensOf(lens[1], cams); out.push({ ...it, note: mend(it.note) }); continue; }
      if (/^[△▲]/.test(s)) { out.push({ type: "act", text: mend(s.replace(/^[△▲]\s*/, "")) }); continue; }
      const only = /^[（(]([^（）()]*)[）)][。.]?$/.exec(s);
      if (only) {
        const wait = pauseOf(only[1]);
        if (wait) out.push({ type: "wait", sec: wait });
        if (BREATH.test(only[1])) out.push({ type: "line", kind: "breath", who: "", name: "", how: "chat", face: "", text: only[1] });
        else if (!wait) out.push({ type: "act", text: mend(only[1]) });
        continue;
      }
      const m = /^([^：:（(]{1,12}?)\s*(?:[（(]([^）)]*)[）)])?\s*[：:]\s*(.*)$/.exec(s);
      if (m && !HEAD.test(m[1].trim()) && !/^\d+$/.test(m[1].trim())) {
        const p = whoIs(m[1].trim(), people), who = p ? p.id : "", name = nameFor(p, m[1].trim()), hint = m[2] || "";
        const say = (body, inner, first) => {
          /* 走動的那幾個字不拿來看方向：「走到她旁邊」不是轉頭看旁邊 */
          const all = hint + inner, mine = first ? all : inner, b = mine.match(BREATH), face = faceOf(bits(all).filter((x) => !STEP.test(x)).join("，")), away = /^off/.test(face), does = MUTE.test(body) && !away ? [] : bits(mine).filter((x) => (away ? STEP : { test: deed }).test(x) && !pauseOf(x));
          const act = does.length > 0 && { type: "act", text: mend(name + does.join("，")), by: who || name };
          if (act && !away) out.push(act);
          if (b) out.push({ type: "line", kind: "breath", who, name, how: "chat", face, text: { 嘆: "嘆氣", 咳: "咳嗽" }[b[0]] || b[0] });
          if (MUTE.test(body)) { if (!b) out.push(mute(name, all)); }
          else if (body) { const how = howOf(all, "chat"), mood = moodOf(all, how); out.push({ type: "line", kind: "say", who, name, how, ...(mood ? { mood } : {}), face, text: body, ...(first && OVER.test(all) ? { over: true } : {}) }); }
          if (act && away) out.push(act);                /* 「畫面外左邊，走進畫面」：先聽到聲音，人才進來 */
        };
        /* 括號裡的不唸。台詞中間寫了（停 1 秒）就真的停在那裡，前後變成同一個人的兩句 */
        let body = "", inner = "", first = true;
        if (pauseOf(hint)) out.push({ type: "wait", sec: pauseOf(hint) });
        for (const x of m[3].split(/([（(][^）)]*[）)])/)) {
          const note = /^[（(]([^）)]*)[）)]$/.exec(x), wait = note && pauseOf(note[1]);
          if (wait) { say(body.trim(), inner, first); out.push({ type: "wait", sec: wait }); body = ""; inner = " " + note[1]; first = false; }
          else if (note) inner += " " + note[1];
          else body += x;
        }
        say(body.trim(), inner, first);
        continue;
      }
      if (m) continue;                                   // 場景、時間這種抬頭，不進時間軸
      const last = out[out.length - 1];
      if (last && last.type === "line" && last.kind === "say") last.text += s;
      else out.push({ type: "act", text: mend(s) });
    }
    /* 後面緊接著同一個人的台詞，就併進那句 */
    return aimAt(out).filter((x, i) => {
      const b = x.kind === "breath" && R.breaths.find((q) => q.words.some((w) => x.text.includes(w))), y = out[i + 1];
      if (!b || !b.join || !y || y.kind !== "say" || (x.name && x.name !== y.name)) return true;
      y.lead = b.join;
      return false;
    });
  };

  /* 一個動作演多久，一小句一小句看。擺著的樣子（在主播位、手裡拿著稿子、還在翻）不花時間；走一段路一秒半；小動作 0.8 秒，
     同一句後面跟著的幾乎是一起做的。talk：後面馬上有人講話，邊做邊講。照字數算會讓「林主播在主播位，雙手撐著桌子」空等三秒 */
  const WALK = /[衝跑走闖追逃][進出到過回向近上開入離來掉]|往.{1,8}[衝跑走]|[站坐]起[來身]|坐下|離開|進來|出去/, HOLD = /著|正[在要準]|[還仍]在|繼續|一直|手[^，]{0,3}在|有(?!人)|擋[住到掉]/;
  const actSec = (text, talk) => {
    let t = 0;
    for (const c of text.split(/[，,；;。、]/)) if (c.trim()) t += WALK.test(c) ? (t ? 1.2 : 1.6) : HOLD.test(c) || (/在/.test(c) && !/把|將|停在/.test(c)) ? 0 : t ? 0.4 : 0.8;
    return r2(talk ? Math.min(3.2, Math.max(0.5, t)) : Math.min(4.5, Math.max(1.2, t)));
  };

  /* 照劇本順序排時間。回傳 { lines, acts, cams, total }。cams 是從第幾秒開始換成哪個機位 */
  SD.layout = (items) => {
    const lines = [], acts = [], cams = [], said = [];     /* said：每一句在劇本裡寫的是誰的名字 */
    let t = 0.5, end = 0;                                /* end：前一件事做完的時間。換機位剪在中間的空檔 */
    items.forEach((it, i) => {
      if (it.type === "cam") { cams.push({ at: i ? r2((end + t) / 2) : 0, cam: it.cam, move: it.move, note: it.note, bad: it.bad }); return; }
      if (it.type === "wait") { t += it.sec; end = t; return; }
      if (it.type === "act") {
        const next = items[i + 1], sec = actSec(it.text, next && next.type === "line");
        acts.push({ at: r2(t), dur: sec, text: it.text });
        t += sec; end = t;
        return;
      }
      const dur = SD.lineSec(it), prev = items[i - 1] && items[i - 1].type === "line" && lines[lines.length - 1];
      if (it.over && prev) t = Math.max(prev.at + 0.4, prev.at + prev.dur - 0.35);      /* 搶話：前一句的尾巴還沒講完 */
      said.push(it.name);
      lines.push({ id: "L" + String((lines.length + 1) * 10).padStart(3, "0"), kind: it.kind, who: it.who, name: it.who ? "" : it.name, text: it.text, how: it.how, ...(it.mood ? { mood: it.mood } : {}), face: it.face, at: r2(t), dur, src: "est", audio: null, ...(it.lead ? { lead: it.lead } : {}) });
      end = t + dur;
      t = end + (it.kind === "breath" ? 0.1 : /[。！？!?]$/.test(it.text) ? 0.4 : 0.25);
    });
    return { lines, acts, cams, said, total: r2(t + 0.4) };
  };

  /* ---------- 照聲音切鏡頭 ----------
     先列出所有「可以剪」的地方：兩句中間最好，句子裡的句號次之，逗號再次之；
     再挑一組切點，讓每個 cut 盡量落在 3–5 秒、又少切在話中間。must 是一定要切的（劇本寫了換機位）。 */
  SD.autoCuts = (lines, acts, total, must = []) => {
    const pts = new Map([[0, 0], [r2(total), 0]]), hard = must.map(r2).filter((t) => t > 0.8 && t < total - 0.8);
    const put = (t, cost) => { t = r2(t); if (t > 0.8 && t < total - 0.8) pts.set(t, Math.min(cost, pts.has(t) ? pts.get(t) : 99)); };
    const say = lines.filter((l) => l.kind === "say" || l.kind === "breath").sort((a, b) => a.at - b.at);
    say.forEach((l, i) => {
      const end = l.at + l.dur, next = say[i + 1];
      if (next && next.at >= end - 0.01) put((end + next.at) / 2, l.kind === "breath" ? 0.8 : 0);
      if (!next) put(end + 0.2, 0);
      if (l.kind !== "say") return;
      const all = Math.max(1, count(l.text)), from = lead(l) ? Math.min(0.5, SD.speakSec(l.lead, "", "breath") / SD.lineSec(l)) : 0;      /* 前面那口氣佔幾成 */
      for (const m of l.text.matchAll(/[。！？!?，、；,;]/g)) {
        if (m.index >= l.text.length - 1) continue;
        put(l.at + l.dur * (from + (1 - from) * (count(l.text.slice(0, m.index)) / all)), /[。！？!?]/.test(m[0]) ? 0.5 : 1.3);
      }
    });
    for (const a of acts) { put(a.at, 0.2); put(a.at + a.dur, 0.2); }
    for (let t = 4; t < total - 1; t += 1) put(t, say.some((l) => t > l.at && t < l.at + l.dur) ? 7 : 1.5);
    for (const t of hard) { for (const k of pts.keys()) if (k > 0 && k < r2(total) && Math.abs(k - t) < 0.5) pts.delete(k); pts.set(t, 0); }
    const xs = [...pts.keys()].sort((a, b) => a - b);
    const want = (d) => (d < 2 ? 25 + (2 - d) * 20 : d < L.cut_min ? (L.cut_min - d) * 5 : d <= L.cut_max ? Math.abs(d - 4) * 0.4 : 1 + (d - L.cut_max) * 6);
    const best = xs.map(() => ({ c: Infinity, from: -1 }));
    best[0] = { c: 0, from: -1 };
    for (let j = 1; j < xs.length; j++)
      for (let i = 0; i < j; i++) {
        if (hard.some((t) => t > xs[i] && t < xs[j])) continue;
        const c = best[i].c + want(xs[j] - xs[i]) + pts.get(xs[j]);
        if (c < best[j].c) best[j] = { c, from: i };
      }
    const cut = [];
    for (let j = xs.length - 1; j > 0; j = best[j].from) cut.unshift([xs[best[j].from], xs[j]]);
    return cut;
  };

  SD.newCut = (id, a, b, more = {}) => ({
    id, in: r2(a), out: r2(b), act: "", cam: "", move: "still", who: [], link: "none",
    first: null, last: null, refs: { face: null, body: null, expr: null, plate: null },
    route: "fl", lock: true, on: true, note: "", ...more,
  });

  /* 劇本一次變成台詞的時間軸＋分鏡。已經有的場次會整個換掉，所以只在使用者按下去時才做。
     可能拍過的 cut（挑過尾幀或臉）和 used 裡的號碼不再發，新的分鏡跳過它們。
     hall 是這個場景（SD.hallOf）：劇本寫了「鏡頭」的，機位、運鏡、怎麼框、站位一起排好；沒寫的照舊，機位留著給你選。
     排不出來的不會自己換成別的，記在 hall.odd：bad 是找不到的機位，mark 是走到這個機位拍不到的地方。 */
  SD.buildScene = (scene, people, used = [], hall = null) => {
    const plan = SD.layout(SD.parseScript(scene.script, people, (hall || {}).cams));
    /* 剛換過來不到 1.2 秒又換走的，中間那顆不拍 */
    const shots = plan.cams.filter((x, i, l) => (i + 1 < l.length ? l[i + 1].at : plan.total) - x.at > 1.2), at = (t) => shots.filter((x) => x.at <= t + 0.05).pop();
    if (shots.length && plan.cams[0].at === 0) shots[0] = { ...shots[0], at: 0 };
    const spans = SD.autoCuts(plan.lines, plan.acts, plan.total, shots.map((x) => x.at));
    const gone = [...new Set([...(scene.gone || []), ...used, ...(scene.cuts || []).filter((c) => c.last || (c.refs || {}).face).map((c) => c.id)])];
    let n = 0;
    const id = () => { do n += 10; while (gone.some((x) => num(x) === n)); return "C" + String(n).padStart(3, "0"); };
    if (gone.length) scene.gone = gone;
    scene.lines = plan.lines;
    scene.built = SD.hash(scene.script);                  /* 記下是照哪一版劇本排的，之後劇本又改過才看得出來 */
    scene.cuts = spans.map(([a, b], i) => {
      const act = plan.acts.filter((x) => { const m = x.at + x.dur / 2; return m >= a && m < b; }).map((x) => x.text).join(" ");
      const who = [...new Set(SD.linesIn(plan.lines, a, b).filter((l) => l.who && !l.face.startsWith("off")).map((l) => l.who))], v = at(a), was = i && at(spans[i - 1][0]);
      return SD.newCut(id(), a, b, { act, who, link: i && (v || {}).cam === (was || {}).cam ? "still" : "none", ...(v ? { cam: v.cam, move: v.move || "still", note: v.note } : {}) });
    });
    if (hall) {
      hall.odd = shots.filter((x) => x.bad).map((x) => ({ cut: (scene.cuts.find((c) => c.out > x.at + 0.1) || {}).id, bad: x.bad }));
      const nth = (x) => scene.cuts.findIndex((c) => c.id === x.cut);
      if (shots.length) hall.odd.push(...hall.stage(scene, plan.acts, plan.lines.reduce((o, l, i) => (l.who && plan.said[i] ? { ...o, [plan.said[i]]: l.who } : o), {})));
      hall.odd.sort((a, b) => nth(a) - nth(b));
    }
    return scene;
  };

  SD.linesIn = (lines, a, b) => (lines || []).filter((l) => l.at < b - 0.05 && l.at + l.dur > a + 0.05).sort((x, y) => x.at - y.at);
  SD.sceneEnd = (sc) => Math.max(0, ...(sc.cuts || []).map((c) => c.out), ...(sc.lines || []).map((l) => l.at + l.dur));

  /* 一句話變長或變短：後面的台詞和切點一起往後推，句子中間的切點照比例移。 */
  SD.setDur = (scene, lineId, dur) => {
    const l = scene.lines.find((x) => x.id === lineId);
    if (!l || dur <= 0) return;
    const a = l.at, old = l.dur, end = a + old, d = dur - old;
    const f = (t) => (t <= a ? t : t >= end ? t + d : a + ((t - a) * dur) / old);
    for (const x of scene.lines) if (x !== l && x.kind !== "room") x.at = r2(f(x.at));
    for (const c of scene.cuts) { c.in = r2(f(c.in)); c.out = r2(f(c.out)); }
    l.dur = r2(dur);
  };
  /* 從某個時間點開始，全部往後（或往前）挪。 */
  SD.shift = (scene, from, d) => {
    const f = (t) => (t < from ? t : Math.max(from, t + d));
    for (const x of scene.lines) if (x.at >= from) x.at = r2(f(x.at));
    for (const c of scene.cuts) { c.in = r2(f(c.in)); c.out = r2(f(c.out)); }
  };
  SD.moveEdge = (scene, i, t) => {                        // 第 i 個 cut 和下一個之間的切點
    const a = scene.cuts[i], b = scene.cuts[i + 1];
    if (!a) return;
    const hi = b ? b.out - 1 : 1e9;
    t = r2(Math.min(hi, Math.max(a.in + 1, t)));
    a.out = t;
    if (b) b.in = t;
  };
  SD.snap = (scene, t, reach = 0.15) => {
    let best = null;
    for (const l of scene.lines) for (const e of [l.at, l.at + l.dur]) if (Math.abs(e - t) < reach && (best === null || Math.abs(e - t) < Math.abs(best - t))) best = e;
    return best === null ? Math.round(t * L.fps) / L.fps : best;
  };
  /* used：這場拍過片的 cut 號碼，新切出來的不能撞到 */
  SD.splitCut = (scene, i, t, used = []) => {
    const c = scene.cuts[i];
    if (!c || t - c.in < 1 || c.out - t < 1) return null;
    const n = SD.newCut(SD.idBetween(scene.cuts, i, "C", [...(scene.gone || []), ...used]), t, c.out, { act: "", cam: c.cam, move: c.move, who: [...c.who], link: "still", last: c.last, refs: { ...c.refs }, route: c.route, block: c.block ? { first: c.block.last, last: c.block.last } : undefined });
    c.out = r2(t); c.last = null;
    scene.cuts.splice(i + 1, 0, n);
    return n;
  };
  /* 前半段好、後半段壞：這個 cut 只留前 sec 秒，後面變成新的 cut，從留下來的最後一格接著拍 */
  SD.keepTo = (film, scene, i, sec, used = []) => {
    const c = scene.cuts[i], n = SD.splitCut(scene, i, c.in + sec, used);
    if (!n) return null;
    for (const k of ["act", "note", "lock", "hear", "takes"]) if (c[k] !== undefined) n[k] = c[k];
    if (c.route !== "ref") n.link = "take";
    c.ok = SD.print(film, scene, i);
    return n;
  };
  /* 這支在片子裡的最後一格。cut 後來剪短了，就是剪短後的那一格 */
  SD.tailId = (t, c) => { const n = Math.round((c.out - c.in) * L.fps), own = SD.mended(t, c) && t.fix.own, id = own || t.id; return n > 0 && n < t.frames ? `${id}_tail${n}` : own ? id + "_tail" : t.tail; };
  /* 主機把拍好的修過一版（t.fix）：貼字、背景蓋回去、顏色拉回來。預設用修過的，你說要用原本的就記在 cut 的 raw。
     own 是背景或顏色有動到、還沒貼字的那份，下一個 cut 接它；只有貼字的沒有 own，下一個 cut 接原來那支。貼上去的字不能給模型看到，它會自己亂改 */
  SD.mended = (t, c) => !!(t.fix && t.fix.id) && !(c.raw || []).includes(t.id);
  SD.clipId = (t, c) => (SD.mended(t, c) ? t.fix.id : t.id);
  SD.qaOf = (t, c) => (SD.mended(t, c) && t.fix.qa) || t.qa;
  SD.mergeCut = (scene, i) => {
    const a = scene.cuts[i], b = scene.cuts[i + 1];
    if (!a || !b) return;
    a.out = b.out; a.last = b.last;
    a.act = [a.act, b.act].filter(Boolean).join(" ");
    a.who = [...new Set([...a.who, ...b.who])];
    if (a.block && b.block) a.block.last = b.block.last;
    scene.gone = [...(scene.gone || []), b.id];
    scene.cuts.splice(i + 1, 1);
  };

  /* ---------- 模型的長度規矩：一次最少 124 格，而且要是 17k+5 ---------- */
  SD.frames = (sec) => {
    let n = Math.max(L.min_frames, Math.min(L.max_frames, Math.round(sec * L.fps)));
    while (n % 17 !== 5) n++;
    return Math.min(n, L.max_frames);
  };
  SD.keepFrames = (cut) => Math.max(1, Math.round((cut.out - cut.in) * L.fps));

  /* ---------- 首尾幀從哪裡來 ---------- */
  SD.firstOf = (scene, i) => {
    const c = scene.cuts[i], p = scene.cuts[i - 1];
    if (!c) return { id: null };
    if (c.link === "none" || !p) return { id: c.first, from: "own" };
    if (c.link === "still") return { id: p.last, from: "still", prev: p };
    return { id: null, from: c.link, prev: p };
  };

  /* 這個 cut 還缺什麼。順序就是該先補的順序。 */
  SD.missing = (scene, i, takes) => {
    const c = scene.cuts[i], out = [];
    if (!c) return out;
    const said = SD.linesIn(scene.lines, c.in, c.out).filter((l) => l.kind === "say" || l.kind === "breath");
    if (said.some((l) => l.kind === "say" && !l.audio)) out.push("聲音");
    if (!c.act.trim() && !said.length) out.push("動作");      /* 有人在講話就拍得成，不用另外寫動作 */
    if (c.route !== "ref") {
      const f = SD.firstOf(scene, i);
      if (f.from === "take" || f.from === "motion") {
        if (!SD.source(takes, scene, c, f.prev)) out.push(c.auto ? "前一個 cut 還沒拍好" : "前一個 cut 還沒通過");
      } else if (!f.id) out.push(f.from === "still" ? "前一個 cut 的尾幀" : "首幀");
      if (!c.last) out.push("尾幀");
    }
    if (c.route !== "fl" && c.who.length && !c.refs.face) out.push("臉部參考");
    return out;
  };
  SD.takesOf = (takes, scene, cut) => (takes || []).filter((t) => t.scene === scene.id && t.cut === cut.id).sort((a, b) => a.n - b.n);
  SD.passed = (takes, scene, cut) => SD.takesOf(takes, scene, cut).find((t) => t.verdict === "pass") || null;

  /* 接前一支影片時用哪一支：通過的優先。勾了「不等我挑」就先拿最新拍好、你沒判不行的那支。 */
  SD.source = (takes, scene, cut, prev) => SD.passed(takes, scene, prev) || (cut.auto && SD.takesOf(takes, scene, prev).filter((t) => t.state === "done" && t.verdict !== "fail").pop()) || null;

  /* ---------- 內容指紋：東西沒變，指紋就不變；重跑次數照指紋算 ---------- */
  SD.hash = (s) => {
    const bytes = new TextEncoder().encode(s);
    let a = 0x811c9dc5, b = 0x01000193;
    for (const x of bytes) { a = Math.imul(a ^ x, 16777619) >>> 0; b = Math.imul(b ^ x, 2246822519) >>> 0; }
    return a.toString(16).padStart(8, "0") + b.toString(16).padStart(8, "0");
  };
  /* 只看首尾幀的拍法，站位已經在圖裡了；看參考圖的拍法才會把站位寫進提示詞 */
  const blockText = (c) => (c.route === "fl" ? "" : ["first", "last"].map((w) => ((c.block || {})[w] || []).map((p) => [p.who || "", p.mark || "", p.pose || "", p.top || "", ...(p.turn ? [p.turn] : []), ...(p.way === undefined || p.way === null ? [] : ["w" + p.way])].join(",")).join(";")).join("|"));
  const where = (s) => (s.place && s.place !== "SET01" ? s.place + " " : "") + (s.light || "L1");
  /* 看參考圖的拍法，衣服寫在提示詞裡，這場換了一套就是新的一輪。首尾幀拍法只看圖，圖換了才算 */
  const suits = (s, c) => (c.route === "fl" ? "" : c.who.filter((w) => (s.wear || {})[w]).map((w) => ` ${w}=${s.wear[w]}`).join(""));
  SD.print = (film, scene, i) => {
    const c = scene.cuts[i], f = SD.firstOf(scene, i), fr = (t) => String(Math.round(t * L.fps));
    const bag = [film.ratio, (film.look || {}).note || "", c.route, c.lock === false ? "free" : c.hear ? "hear" : "lock", c.cam, c.move, c.act, c.note, c.link, f.id || "", c.last || "",
      ...R.refs.map((r) => (c.refs || {})[r.key] || ""), ...c.who, fr(c.out - c.in), where(scene) + suits(scene, c), blockText(c)];
    for (const l of SD.linesIn(scene.lines, c.in, c.out)) bag.push(l.kind, l.who || "", SD.saidText(l), SD.tellOf(l), l.face, l.audio || "", fr(l.at - c.in), fr(l.dur));
    return SD.hash(bag.join("\u0001"));
  };

  /* 進階設定的值：一晚拍幾支、同樣設定最多幾支。沒改過就是 rules.js 那一組，改過的由 data.js 放進來 */
  SD.tune = R.tune;
  /* 一個晚上拍幾支：這個 cut 自己有寫就照它，沒寫照進階設定 */
  SD.takesPer = (cut) => cut.takes || SD.tune.takes;
  /* 同樣的設定最多跑幾次。驗證用的 cut（all）要每一支都判才算得出比例，所以寫幾支就剛好拍幾支。 */
  SD.limit = (cut) => (cut.all ? SD.takesPer(cut) : Math.max(SD.tune.tries, SD.takesPer(cut)));

  /* ---------- 這個 cut 現在是什麼狀態（不存檔，永遠從資料推算） ---------- */
  SD.cutState = (film, scene, i, takes, jobs = []) => {
    const c = scene.cuts[i], mine = SD.takesOf(takes, scene, c), fp = SD.print(film, scene, i);
    const busy = jobs.filter((j) => j.kind === "video" && j.scene === scene.id && j.cut === c.id && j.state === "running");
    const done = mine.filter((t) => t.state === "done");
    const same = done.filter((t) => t.fp === fp);
    const tries = same.length, left = Math.max(0, SD.limit(c) - tries);
    const missing = SD.missing(scene, i, takes);
    const why = {};
    for (const t of done) if (t.verdict === "fail") for (const w of t.why || []) why[w] = (why[w] || 0) + 1;
    const top = Object.keys(why).sort((a, b) => why[b] - why[a]);
    let key;
    if (c.all) key = busy.length ? "running" : done.some((t) => !t.verdict) ? "review" : missing.length ? "short" : left ? "ready" : same.some((t) => t.verdict === "pass") ? "pass" : "stuck";
    else if (mine.some((t) => t.verdict === "pass")) key = "pass";
    else if (busy.length) key = "running";
    else if (done.some((t) => !t.verdict)) key = "review";
    else if (missing.length) key = "short";
    else if (tries && !left) key = "stuck";
    else if (same.some((t) => t.verdict === "fail")) key = "fail";
    else key = "ready";
    return { key, missing, tries, left, why: top, fp, takes: mine, changed: key === "pass" && c.ok !== fp && mine.find((t) => t.verdict === "pass").fp !== fp };
  };

  /* ---------- 今晚的順序：每個 cut 先都有第 1 支，再輪第 2 支 ---------- */
  SD.tonight = (film, takes, jobs, opt = {}) => {
    const list = [];
    for (const sc of film.scenes) {
      if (opt.scene && sc.id !== opt.scene) continue;
      sc.cuts.forEach((c, i) => {
        if (c.on === false) return;
        const s = SD.cutState(film, sc, i, takes, jobs);
        if (c.all ? !s.left || s.missing.length : s.key !== "ready" && s.key !== "fail") return;
        const want = Math.min(s.left, SD.takesPer(c));
        for (let k = 0; k < want; k++) list.push({ scene: sc.id, cut: c.id, lap: k, frames: SD.frames(c.out - c.in) });
      });
    }
    return list.map((x, i) => ({ ...x, i })).sort((a, b) => a.lap - b.lap || a.i - b.i);
  };
  /* 主機排好的工作單，照它真的會拍的順序 */
  SD.order = (jobs) => { const by = (a, b, k, no) => { const x = a[k] || no, y = b[k] || no; return x < y ? -1 : x > y ? 1 : 0; }; return [...jobs].sort((a, b) => by(b, a, "urgent", 0) || by(a, b, "lap", 0) || by(a, b, "model", "") || by(a, b, "made", 0) || by(a, b, "n", 0)); };
  /* 最短的一支（124 格）大約幾分鐘：這支片有 3 支以上的紀錄就用中位數；沒有就用主機給的（別支片、或試跑量到的）；都沒有才用粗估。
     照總共生幾格算：3 秒的 cut 一樣要生滿 5.17 秒，多的剪掉。 */
  SD.minutesPer = (takes, pace) => {
    const own = (takes || []).filter((t) => t.took > 0 && t.frames > 0).map((t) => (t.took / 60) * (L.min_frames / (t.gen || Math.max(t.frames, L.min_frames)))).sort((a, b) => a - b);
    return own.length >= 3 ? { min: own[own.length >> 1], real: true } : pace > 0 ? { min: pace, real: true } : { min: R.guess_minutes.video, real: false };
  };
  const mm = (s) => { const [h, m] = String(s).split(":"); return +h * 60 + +m; };
  SD.nightLength = (start, end) => ((mm(end) - mm(start) + 1440) % 1440) || 1440;

  /* cut 太長或太短。模型一次最少生 5.17 秒，所以到 5.17 都不算超過；驗證用的長度是故意的，不提醒 */
  SD.offLength = (c) => { const d = c.out - c.in; return c.all ? "" : d > Math.max(L.cut_max, L.min_frames / L.fps) + 0.05 ? "long" : d < L.cut_min - 0.05 ? "brief" : ""; };
  /* 整場戲的小提醒：不擋人，只講出來 */
  SD.notices = (scene) => {
    const out = [], seen = {};
    for (const l of scene.lines) if (l.kind === "breath" && l.audio) (seen[l.audio] = seen[l.audio] || []).push(l.id);
    for (const ids of Object.values(seen)) if (ids.length > 1) out.push({ key: "breath", text: `同一段呼吸用了 ${ids.length} 次（${ids.join("、")}），聽得出來是重複的，換一段。` });
    scene.cuts.forEach((c) => {
      const d = c.out - c.in;
      if (SD.offLength(c) === "long") out.push({ key: "long", cut: c.id, text: `${c.id} 有 ${d.toFixed(1)} 秒，超過 5 秒。` });
      if (SD.offLength(c) === "brief") out.push({ key: "brief", cut: c.id, text: `${c.id} 只有 ${d.toFixed(1)} 秒，短於 3 秒。` });
    });
    return out;
  };
  SD.tc = (t) => { t = Math.max(0, t); const m = Math.floor(t / 60); return m + ":" + (t - m * 60).toFixed(1).padStart(4, "0"); };
})();

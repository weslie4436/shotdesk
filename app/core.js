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
  const NUMS = { 半: 0.5, 一: 1, 兩: 2, 二: 2, 三: 3, 四: 4, 五: 5, 六: 6, 七: 7, 八: 8, 九: 9, 十: 10 };
  const pauseOf = (s) => {
    const m = /停(?:頓|了|個)?\s*(\d+(?:\.\d+)?|[半一兩二三四五六七八九十])\s*秒/.exec(s || "");
    return m ? (NUMS[m[1]] || parseFloat(m[1])) : 0;
  };
  const OVER = /搶話|搶著|打斷|插嘴|插話/;               /* 對方還沒講完就開口 */
  /* 情境先比：「小聲威脅」是威脅，不是普通的氣音 */
  const howOf = (hint, dflt) => { const hit = (h) => h.words.some((w) => hint.includes(w)); return (R.how.find((h) => h.scene && hit(h)) || R.how.find(hit) || { key: dflt }).key; };
  /* 人不在這裡、只聽得到聲音：耳機裡、電話那頭、門外、隔壁。「看向窗外」不是 */
  const FAR = /(?:^|，)(?:從|在|隔著)?(?:(?:耳機|電話|手機|話筒|對講機|廣播|喇叭|電視)(?:裡面?|那頭|那端|另一頭|傳來|傳出)|對講機|廣播|(?:門|窗|牆|房間?|浴室|廁所)外面?|隔(?:壁|著門|著牆|著窗)|遠處|樓[上下])(?:傳來|大?喊|說|叫)?(?=，|$)/;
  const faceOf = (hint) => {
    const right = /右/.test(hint);
    if (/(畫面|鏡頭)外|畫外(?!音)|\bO\.S/i.test(hint)) return right ? "offr" : "offl";
    if (FAR.test(hint)) return "offl";
    if (/旁白|畫外音|內心|心聲|心裡|心想|暗想|暗道|獨白|(?:^|，)(?:默默|暗自|暗暗)?想(?:著|到|道)?(?=，|$)|(?<![A-Za-z])(OS|VO)(?![A-Za-z])|\bV\.O/i.test(hint)) return "offm";
    if (/背對/.test(hint)) return "away";
    if (/[低垂][下著了]?頭/.test(hint)) return "down";
    if (/(?:看|望|對|面|朝|轉)[著向了回到對]*鏡頭(?![外左右旁])/.test(hint)) return "cam";
    if (/轉頭|旁邊|側過|[往向朝看][左右]|看[著向了][左右]|鏡頭的?[左右]/.test(hint)) return right ? "right" : "left";
    return /鏡頭|觀眾/.test(hint) ? "cam" : "";
  };
  /* 括號裡寫的動作：「走進畫面」「點點頭」「把門關上」。不是語氣也不是方向，拿出來當一行動作。字的表在 rules.js 的 deeds，主機讀同一份：
     move 換地方、換姿勢；hand 手上的事，要寫在最前面（「慢慢」「一邊」不算）；body 整個人、頭和臉、開門關燈，寫在哪都算（「緊張地後退」）；not 是在講聲音（「換了個語氣」）。
     笑、哭、嘆氣、打哈欠聽得出來，留給語氣 */
  const STEP = new RegExp(R.deeds.move), HAND = new RegExp(R.deeds.hand), BODY = new RegExp(R.deeds.body, "i"), SOUNDS = new RegExp(R.deeds.not);
  /* 中文和英數字中間空一格只是排版（「走到 F019 旁邊」「拿 iPad」），不是兩件事，收起來。OS、VO 是記號，後面接的是語氣（「看 LINE 生氣」），這兩種照樣分開 */
  const MARK = /(?:^|[^A-Za-z])(?:O\.?S\.?|V\.?O\.?)$/i, FEEL = /^(?:快要?[哭笑崩吐睡暈氣瘋]|好?像|很|非常|有點|有些|一[副臉]|帶著|故作|裝|忍|強|壓[著低抑])/;
  const bits = (hint) => hint.replace(/([\u4e00-\u9fff]) +(?=([A-Za-z0-9.]+))/g, (all, a, b) => (MARK.test(b) ? all : a))
    .replace(/([A-Za-z0-9]) +(?=([\u4e00-\u9fff][^，,、；;\s]*))/g, (all, a, b, at, str) => (MARK.test(str.slice(0, at + 1)) || FEEL.test(b) || (howOf(b, "") && !deed(b)) ? all : a)).split(/[，,、；;]|\s+/).map((x) => x.trim()).filter(Boolean);
  /* 動作那一行也一樣。前面那件事已經做完的（「坐下 F019 走進來」）才是換人，補一個逗號。每個 cut 的動作用空格接成一串，所以裡面不能再有這種空格 */
  const DONE = /(?:[坐蹲躺跪趴]下來?|[起進過出回]來|[出過回進]去|[低點搖抬轉回]頭|[起轉]身|離開|[揮舉洗]手|嘆氣|[笑哭]|說話|講話|電話|手機|稿子?|位|口|旁邊|子|睡著|[坐站]好|愣住|停住|不動|沉默)$/, OWNED = /^(?:的|一[眼下把]|旁|身[邊旁上]|面前|[前後]面|耳|肩|[那這]邊)/;
  const snug = (s) => String(s || "").replace(/([\u4e00-\u9fff]) +(?=([A-Za-z0-9]+) *(.{0,2}))/g, (all, a, b, c, at, str) => (SD.codeOf(b) && DONE.test(str.slice(0, at + 1)) && !OWNED.test(c) ? a + "，" : a)).replace(/([A-Za-z0-9]) +(?=[\u4e00-\u9fff，。、；！？])/g, "$1");
  const chain = (l) => l.filter(Boolean).reduce((s, x) => s + (!s ? "" : /[A-Za-z0-9]$/.test(s) ? "。" : " ") + x, "");
  const hand = (x) => HAND.test(x) && !/^低頭$/.test(x);
  const deed = (x) => !SOUNDS.test(x) && !/^[低垂][下著了]?頭$/.test(x) && (STEP.test(x) || BODY.test(x) || hand(x) || hand(x.replace(/^[^，]{1,4}?[著地]/, ""))); SD.deed = deed;
  /* 他自己形容的語氣（快哭出來、壓著火、像在背書），清單上沒有的，原字留著交給配音和影片，不能默默丟掉。
     「很生氣」「壓低聲音」拿掉語氣的字和虛字就沒剩什麼，不用再記一次；「氣到講不出話」還有別的意思，整句留 */
  const FILL = /非常|有點|有些|一點|稍微|微微|故意|刻意|突然|聲音|語氣|口氣|語調|樣子|[很好更最太超的地得著了些說講話在用以帶]/g;
  const SAID = /^(?:接著|繼續|又|再|才|先|這才|開口)?(?:說|講|問|回|答|回答|回話|接話|回應|回覆|說道|問道|答道|補充|補一句|補了一句|開口|繼續|接著)$/;
  const moodOf = (hint, how) => bits(hint.replace(/停(頓|了|個)?\s*[\d.半一兩二三四五六七八九十]+\s*秒/g, "，")).filter((x) => {
    const own = [how, "chat"].flatMap((k) => HOW[k] ? [HOW[k].label, ...HOW[k].words] : []).filter((w) => x.includes(w)), cut = (s) => own.reduce((y, w) => y.replace(w, ""), s);
    return !deed(x) && !faceOf(x) && !SAID.test(x) && !OVER.test(x) && !BREATH.test(x) && !/^(看|望|對|朝|面對|轉)[著向了]?[她他你妳對]/.test(x) && (own.length ? Math.min(cut(x).replace(FILL, "").length, cut(x.replace(FILL, "")).length) > 1 : /\p{L}/u.test(x));
  }).join("，").slice(0, 40);
  SD.tellOf = (l) => (l.how || "") + (l.mood ? "｜" + l.mood : "");      /* 這句要怎麼講。語氣改了，聲音和片子都算舊的 */
  /* 台詞只有「……」：沒有字可以唸，就是這個人沒有說話，算一個動作。括號裡寫的樣子（愣住、看鏡頭）留著，語氣和搶話用不到。人在畫面外就只是停一下 */
  const MUTE = /^[^\p{L}\p{N}]+$/u, mute = (name, hint) => /^off/.test(faceOf(hint)) ? { type: "wait", sec: 1 }
    : { type: "act", text: name + [...bits(hint).filter((x) => deed(x) || (!howOf(x, "") && !OVER.test(x) && !pauseOf(x))), "沒有說話"].join("，") };
  /* 「對小安」「轉向阿德」「看著 F019 小聲說」：講給誰聽。回傳 [那個人, 後面剩什麼]。people 的名字要先統一過（callsIn） */
  const TOWARD = /^(?:(?:轉頭|轉身|轉過[頭身]來?去?|抬頭|抬起頭來?|回頭|一?邊)[，,\s]*)?(?:轉?[對向跟朝]|轉[頭身]?[看對向]|看|望|瞪|盯|面[對向]|告訴|問)(?:[著了到往]|向)?\s*/;
  const TOWARD2 = /^([^，]{1,8}?)(?<!不[敢想肯願要再會能]?|沒有?|別|懶得|避免|背|面)(?:轉?[對向跟朝]|轉[頭身]?[看對向]|看|瞪|盯|面[對向]|告訴|問)(?:[著了到往]|向)?\s*/;
  const NICK = /^(?:[A-Za-z](?![A-Za-z\d])|[FM]\d{1,4}(?!\d)|[\d一二三四五六七八九十]{1,3}\s*號|[男女]\s*[\d一二三四五六]|[甲乙丙丁戊己庚辛](?=$|[說講問喊]|小聲|的(?!方)))/i;
  const toward = (x, people, me) => {
    const y = TOWARD.test(x) ? null : TOWARD2.exec(x), z = y && toward("對" + x.slice(y[0].length), people, me); if (y) return z && [z[0], [y[1].replace(/[著地]$/, ""), z[1]].filter(Boolean).join("，"), z[2]];
    const m = TOWARD.exec(x), rest = m ? x.slice(m[0].length) : "", near = rest.replace(/^[^，]{1,5}的(?=(.+))/, (all, name) => (people.some((q) => q.name && q.id !== me && name.startsWith(q.name)) ? "" : all)), who = (x) => people.filter((q) => q.id !== me && q.name && x.startsWith(q.name) && !/^[\d０-９]|^\s*的(?!方向|那邊|臉|眼睛)/.test(x.slice(q.name.length))).sort((a, b) => b.name.length - a.name.length)[0], p = m && who(near), more = (x) => { const y = /^\s*(?:和|跟|與|及|、|還有)\s*/.exec(x), q = y && who(x.slice(y[0].length)); return q ? more(x.slice(y[0].length + q.name.length)) : x; };
    if (!p && m && !/^(?:cam|off)/.test(faceOf(x))) { const c = NICK.exec(rest), q = c && whoIs(c[0], people, true); if (c && !/^(?:窗|櫃|機|門|車|線|桌|出口|月台|包廂)/.test(rest.slice(c[0].length))) return [q && q.id !== me ? q : null, rest.slice(c[0].length).trim(), c[0]]; }
    if (!p && m && !/^(?:cam|off)/.test(faceOf(x))) for (let n = Math.min(10, rest.length); n > 1; n--) { const name = rest.slice(0, n), q = PERSON.test(name) && whoIs(name, people); if (q !== false) return [q && q.id !== me ? q : null, rest.slice(n).trim(), /大家|眾人|所有人|民眾/.test(name) ? "" : name]; }
    return p ? [p, more(near.slice(p.name.length)).replace(/^\s*(?:的(?:方向|臉|眼睛)|的?[那這]邊|一眼|一下)/, "").trim()] : null;
  };
  /* 「走到小安旁邊」「拍拍小安的肩膀」「把手機遞給小安」：對他做這件事，話多半也是跟他講。指著誰不算，常常是在跟別人講他 */
  const atWhom = (x, people, me) => { const l = !/指|走過|經過|離開|推開|甩開|不[敢想肯願要看]|沒有?看|背對|避開|不理|沒理|躲/.test(x) && deed(x) ? people.filter((q) => q.id !== me && q.name && x.includes(q.name) && !/^[\d０-９]/.test(x.slice(x.indexOf(q.name) + q.name.length))) : []; return l.length === 1 ? l[0] : null; };
  /* 台詞講到一半多了一個括號，是不是從這裡換了樣子：換語氣、換人看、咳一聲。要在一句的後面；一句話中間寫的，只有跟前面的語氣不一樣才分開。
     只是多一個動作（指著稿子），逗號後面的不分，邊講邊做 */
  const turns = (note, body, now, to) => {
    const how = howOf(note, ""), l = bits(note), soft = how || to || BREATH.test(note) || faceOf(l.filter((x) => !STEP.test(x)).join("，")) || moodOf(note, "chat");
    return /[。！？!?…]["”」』]*\s*$/.test(body) ? !!soft || l.some(deed) : /[，,、；;—~～]\s*$/.test(body) ? !!soft : !!how && !!now && how !== now;
  };
  /* 前面寫的語氣、看哪裡，到這裡還算不算數。新的語氣蓋掉舊的，新的方向也是；轉過去看別人，剛剛那句悄悄話就講完了。做過的動作不再做一次 */
  const carry = (was, note, to) => {
    const how = howOf(note, ""), aim = to || faceOf(bits(note).filter((x) => !STEP.test(x)).join("，")), new_ = how || moodOf(note, "chat"), air = (HOW[how] || {}).key === "anchor" || (HOW[how] || {}).base === "anchor";
    return bits(was).filter((x) => !deed(x) && !BREATH.test(x) && !pauseOf(x) && !OVER.test(x)).filter((x) => {
      const h = howOf(x, ""), f = faceOf(x);
      if (/^off/.test(f)) return !aim;                                 /* 人在畫面外、心裡的話：沒說進來就還是 */
      if (f || TOWARD.test(x)) return !aim && !air && !(f === "cam" && QUIET.has(how));
      return !new_ && !(aim && QUIET.has(h));
    }).join("，");
  };
  const COMES = /[衝跑走闖溜鑽]進|進[來門]|過來|入鏡|出現|湊|靠近/;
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
  /* 平常怎麼講鏡頭：「特寫她的手」「F001的臉部特寫」「從她後面拍」「同上」，換成拍片的人講的大小。表在 rules.js 的 lens，主機（writer.py 的 cam）讀同一份 */
  const LENS = R.lens.map((x) => ({ ...x, say: new RegExp(x.say) })), plain = (x) => LENS.find((l) => l.say.test(x)) || {};
  const lensOf = (body, cams) => {
    const [, head, tail] = /^([^。]*)。?\s*(.*)$/.exec(body), it = { type: "cam", cam: "", move: "", note: "", bad: "" }, rest = [], has = (x) => { const s = x.replace(/^(鏡頭|機器|運鏡|慢慢|緩緩|輕輕|稍微|微微|一直)+/, "").replace(/^推[到向往]/, "推近"); return R.moves.find((m) => (m.words || []).some((w) => s.startsWith(w))); };
    head.split(/[，,、；;]/).map((x) => x.trim()).filter(Boolean).forEach((x, i) => {
      const id = (/^(?:機位|鏡位)?\s*([A-Za-z]\d?)\s*(?:機位|鏡位|機)?$/.exec(x) || [])[1], fit = (f, up) => cams.filter(f).sort((a, b) => (a.name.length - b.name.length) * up)[0];
      const c = !it.cam && i < 2 && (cams.find((k) => k.name === x || (id && k.id === id.toUpperCase())) || fit((k) => k.name && x.includes(k.name), -1) || fit((k) => x.length > 1 && k.name.includes(x), 1)), from = (/^(從.{2,}?)(?:往.{1,3})?[拍看照](?:過去|過來|進來|進去|出去)?$/.exec(x) || [])[1], as = plain(x), like = !c && !it.cam && i < 2 && ((from && fit((k) => k.name.includes(from), 1)) || (as.as && fit((k) => k.name.includes(as.as), 1)));
      if (like) { it.cam = like.id; if (as.keep) rest.push(x); return; }
      if (c) { it.cam = c.id; x = x.length > c.name.length ? x.replace(c.name, "").trim() : ""; if (!x) return; }
      const m = !it.move && x.length < 9 && has(x);
      if (m) it.move = m.key; else if (!c) rest.push(x);
    });
    const size = (x) => sized(plain(x).as || x, cams), wide = it.cam ? -1 : rest.slice(0, 2).findIndex(size); if (wide >= 0) it.cam = size(rest.splice(wide, 1)[0]).id;      /* 「近景」「全景」：這裡沒有叫這個名字的機位，找拍起來最像的 */
    const again = it.cam ? -1 : rest.slice(0, 2).findIndex((x) => plain(x).as === "同上"); if (again >= 0) { rest.splice(again, 1); it.keep = true; }      /* 「同上」「跟剛剛一樣」：機位照舊 */
    else if (!it.cam && !it.move && rest.length && has(rest[0])) it.move = has(rest[0]).key, it.keep = true;      /* 「慢慢推近F001的臉」「跟著F001走到更衣室」：機位照舊，整句留著當怎麼框 */
    else if (!it.cam && it.move && !rest.length && has(head.trim())) it.keep = true;      /* 「鏡頭：慢慢靠近。」：機位照舊 */
    else if (!it.cam && cams.length) { it.bad = head.split(/[，,、；;]/)[0].trim(); if (it.bad.length < 9 && rest[0] === it.bad && !/^只?(看|拍|擋|露)|擋[到住]|偏[左右]|[看拍]得?到/.test(it.bad)) rest.shift(); }      /* 找不到的機位名字不混進「怎麼框」 */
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
    const code = SD.codeOf(name), one = (f) => people.find(f), his = (x) => name.slice(name.indexOf(x) + x.length).trim()[0] === "的", some = (String(name || "").match(CODE) || []).filter((x) => !his(x)).map(SD.codeOf);      /* 「F001的媽媽」是另一個人 */
    return one((x) => x.name === name || x.id === name) || (code && one((x) => SD.codeOf(x.name) === code)) || one((x) => x.alias && x.alias === name)
      || (name && !whole && (one((x) => (SD.codeOf(x.name) ? some.includes(SD.codeOf(x.name)) : x.name && ((name.includes(x.name) && !his(x.name)) || x.name.includes(name)))) || one((x) => x.alias && (x.alias.includes(name) || (name.includes(x.alias) && !his(x.alias)))))) || null;
  };
  /* 用流水號的人，不管劇本怎麼叫他，出來都寫號碼 */
  const nameFor = (p, said) => (p && SD.codeOf(p.name) ? p.name : said);
  const numeral = (x) => { const s = x.normalize("NFKC"), m = /^([一二三四五六七八九])?(十)?([一二三四五六七八九])?$/.exec(s), n = (y) => (y ? "一二三四五六七八九".indexOf(y) + 1 : 0); return /^\d+$/.test(s) ? +s : !m || (!m[2] && m[3]) ? 0 : m[2] ? (n(m[1]) || 1) * 10 + n(m[3]) : n(m[1]); };
  /* 手機聽寫、打字習慣不同，編號會變成「F 001」「F-001」「F零零一」「F001號」：讀之前先換成 F001 */
  const ZERO = "零〇○一二三四五六七八九", ten = (x) => [...x.normalize("NFKC")].map((c) => (ZERO.includes(c) ? Math.max(0, ZERO.indexOf(c) - 2) : c)).join(""), NOTONE = "(?![機線碼門出棚])";
  const PLAIN = new RegExp(`(?<![A-Za-z0-9])([FMＦＭ])[ \\u3000\\-－–—_.．]*([0-9０-９]{3}|[零〇○][${ZERO}]{1,2})(?![0-9０-９${ZERO}十])(?: *號${NOTONE})?`, "gi"), PLAIN2 = new RegExp(`(?<![A-Za-z0-9])([FMＦＭ]) ?([0-9０-９]{1,2}|[一二三四五六七八九十]{1,3}) *號${NOTONE}`, "gi");
  /* 台詞一個字都不動：冒號後面、引號裡面的「M3號螺絲」不是 M003。括號裡的、後面接著冒號的，才是在叫人 */
  const plainCode = (text) => String(text || "").split("\n").map((row) => {
    if (!/[FMＦＭ]/i.test(row)) return row;
    const count = (x, re) => (x.match(re) || []).length;
    for (const [re, code] of [[PLAIN, (n) => (/^0+$/.test(ten(n)) ? "" : ten(n))], [PLAIN2, (n) => numeral(n) || ""]]) {
      const sep = row.search(/(?<!\d)[：:]|[：:](?!\d)/), label = row.slice(0, Math.max(0, sep)).replace(/[（(][^）)]*[）)]/g, "").replace(/^[\s△▲*#>【[]+|[\s*】\]]+$/g, "");
      const words = sep < 0 || /^\s*[△▲]/.test(row) || kindOf(label) || HEAD.test(label) || /^(?:鏡頭|機位|鏡位)\d*$/.test(label) ? row.length : sep;
      row = row.replace(re, (all, a, n, at, whole) => {
        const was = whole.slice(0, at), call = /^\s*(?:[（(][^）)]*[）)])?\s*(?:[\u4e00-\u9fff ]{0,8}[說問喊叫答道回講])?\s*[：:]/.test(whole.slice(at + all.length));
        const said = count(was, /[「『“]/g) > count(was, /[」』”]/g) || count(was, /"/g) % 2 > 0, inside = count(was, /[（(]/g) > count(was, /[）)]/g);
        return code(n) && (inside || (!said && (at < words || call))) ? a.normalize("NFKC").toUpperCase() + String(code(n)).padStart(3, "0") : all;
      });
    }
    return row;
  }).join("\n");
  const TALK = /^([^：:（(]{1,12}?)(\s*(?:[（(][^）)]*[）)])?\s*[：:]\s*.*)$/;
  /* 整份劇本（或一句想法）裡的叫法換好，交給副導之前用。它只認得名單上的名字 */
  SD.callNames = (text, people = []) => {
    const mend = callsIn(people);
    return plainCode(text).split(/\r?\n/).map((raw) => { const m = !/^\s*([△▲]|(鏡頭|機位|鏡位)\s*[：:])/.test(raw) && TALK.exec(raw.trim()), p = m && whoIs(m[1].trim(), people, true); return p ? nameFor(p, m[1].trim()) + m[2] : m && !HEAD.test(m[1].trim()) ? mend(m[1]) + m[2] : mend(raw); }).join("\n");
  };

  /* 流水號換過之後，劇本裡寫的跟著換。to：{F001: "F026"}。台詞不動 */
  SD.recode = (text, to) => {
    const swap = (s) => plainCode(s).replace(CODE, (x) => to[SD.codeOf(x)] || x);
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

  /* ---------- 別人的寫法 → 這裡的寫法 ----------
     貼進來的劇本（聊天機器人、分鏡表、編劇軟體、小說）先換成這裡的標準寫法再讀。本來就照這裡寫的，一個字都不動。
     回傳 text：拿來拍、拿來唸的。aside：不拍也不唸的（字幕、配樂、轉場），寫戲那頁會列出來，不會偷偷不見。
     scenes：一份裡寫了好幾場，每一場的抬頭寫什麼。parts：換好的整份，一場一段，編號、時間碼、粗體拿掉，不拍不唸的收成備註，內容一句都不會少 */
  const COUNT = "[\\d０-９一二三四五六七八九十百]+", only = (s) => new RegExp(`^(?:${s})$`, "i");
  /* 冒號前面不是人名的那些字，各自怎麼辦 */
  const LOST = "沒寫是誰講的", LABEL = Object.entries({
    /* 抬頭和註記，跟「備註」一樣跳過去 */
    note: "註|注|附註|備註|說明|提示|注意|提醒|P\\.?S\\.?|(?:故事|劇情)?(?:大綱|簡介|摘要|梗概)|一句話|片名|劇名|標題|主題|類型|風格|調性|氛圍|基調|(?:總|預估|預計)?(?:時長|片長|長度)|秒數|(?:畫面)?比例|尺寸|平台|版本|日期|作者|編劇|(?:登場|出場|主要)?(?:人物|角色)(?:表|介紹|設定)?|登場|出場|演員表?|卡司|目的|重點|(?:拍攝|製作|剪輯|導演)(?:重點|建議|手法|提示|筆記|備註|說明|注意事項)|第.{1,3}集|季節|天氣|人|物|(?:參考)?(?:資料|來源|出處|連結)|資料來源|https?",
    /* 不拍也不唸，但要講一聲 */
    aside: "(?:片頭|片尾|畫面|螢幕|中文|英文|下方|底部)?(?:字幕|字卡|字板|文字|疊字)|標題卡|跑馬燈|圖卡|標語|鏡面|下標|新聞標題|SUPER|CG|(?:背景)?音樂|配樂|BGM|(?:主題|片頭|片尾)曲|歌曲|環境[音聲]|背景音|氛圍音|轉場|剪接|剪輯|後製|特效|服裝|造型|妝髮|妝容|道具|燈光|打光|光線|色調|美術|佈景|布景|陳設",
    fx: "音效|聲效|特殊音效|聲音效果|SFX|S\\.?E\\.?|FX|聲音",
    /* 後面寫的是畫面 */
    act: "(?:畫面|動作|劇情|鏡頭)(?:描述|內容|說明)?|描述|表演|走位|開場|開頭|結尾|結局|收尾|情節|內容|場面|行動|表情|反應|事件",
    /* 後面寫的是台詞，誰講的看前後文 */
    line: "台詞|臺詞|對白|對話|口播稿?|播報稿?|(?:主播|新聞)稿|稿頭|講稿|HOOK|CTA|鉤子|開場白|結語|行動呼籲",
    told: "旁白|口白|畫外音|過音稿?|配音|NARRAT(?:OR|ION)",
    /* 剛剛那個人心裡的話 */
    mind: "(?:旁白|內心|心裡)?\\s*(?:OS|O\\.S\\.|VO|V\\.O\\.)|(?:內心)?獨白|內心話?|心聲|心裡的?話",
    /* 拍多大、怎麼拍。lens 是後面才寫 */
    size: "(?:臉部|手部|面部|局部|桌面)?大?特寫|中?近景|中景|中遠景|大?全景|大?遠景|半身|胸上|全身|過肩(?:鏡頭)?|反打|俯拍|俯視|仰拍|主觀(?:鏡頭)?|空鏡(?:頭)?|建立鏡頭|側拍|手持|跟拍|推近|推進|拉近|定鏡|固定(?:鏡頭|鏡位|機位)?|E?CU|MCU|MS|MLS|LS|WS|ELS|OTS|POV|CLOSE[- ]?UP",
    lens: "景別|鏡別|運鏡|鏡頭(?:運動|角度|語言|設計)|角度|拍法|拍攝(?:角度|方式)|攝影機?",
  }).map(([k, s]) => [k, only(s)]);
  const kindOf = (s) => (LABEL.find(([, re]) => re.test(s.replace(/\s*[\d０-９]+$/, ""))) || [""])[0];
  const NONE = /^(?:無|沒有|N\/?A|none|[-–—\s.。]*)$/i;
  /* 人物介紹、聊天機器人的開場白和客套話 */
  const CAST = /^(?:(?:登場|出場|主要)?(?:人物|角色)(?:表|介紹|設定)?|演員表?|卡司)$/, BIO = /歲|公分|cm|個性|性格|身高|飾|扮演|年約|外型|外表|身材|職業|擔任|主角|配角|女主|男主/i;
  const CHAT = /^(?:好的?[，,！!]|當然(?:可以|沒問題|好)?[，,！!]|沒問題[，,！!]|以下(?:是|為)|這(?:是|裡是|份)(?:一[份個]|為|根據|劇本)|希望(?:這|你|您|能)|如果(?:你|您)?(?:需要|想要?|希望|還|有)|如需|需要我|要不要我|(?:你|您)(?:可以|也可以)(?:再|告訴|依|根據|自行)|祝(?:你|您))/;
  /* 第一場、場景一、S1、INT.：後面沒接標點或空白的不算（「第一場比賽輸了」是台詞）。攝影棚／夜：地方加時間，也是抬頭 */
  const SCENE = new RegExp(`^(?:第\\s*${COUNT}\\s*(?:場戲?|幕|景)|場景\\s*${COUNT}|場次?\\s*${COUNT}|S(?:C(?:ENE)?)?\\.?\\s*-?\\d{1,3}|(?=[內外]景)|(?=(?:INT|EXT|I\\/E)\\b))(?=$|[\\s：:，,。.、／/｜|\\-–—【（(內外IE])[\\s：:，,。.、／/｜|\\-–—]*(.*)$`, "i");
  const WHEN = "(?:[日夜晨昏晚內外]|[日夜][內外景]|清晨|早晨|早上|上午|中午|下午|傍晚|黃昏|晚上|深夜|半夜|凌晨|白天)", PLACE = new RegExp(`^[^，。：:！？!?「（(]{1,14}?(?:\\s*[／/|｜\\-–—、]\\s*|\\s+)${WHEN}(?:[\\s／/|｜\\-–—、]+${WHEN})*$`);
  const SHOT = new RegExp(`^(?:鏡頭?|分鏡|鏡次|鏡號|畫面|SHOT|C(?:UT)?|卡)\\s*#?\\s*${COUNT}[A-Za-z]?(?=$|[\\s：:，,。.、／/｜|\\-–—【（(])\\s*(.*)$`, "i"), PART = new RegExp(`^(?:第\\s*${COUNT}\\s*(?:段|部分|節|拍)|段落\\s*${COUNT}|片段\\s*${COUNT}|PART\\s*\\.?\\s*${COUNT})(?=$|[\\s：:，,。.、／/｜|\\-–—（(])[\\s：:，,。.、／/｜|\\-–—]*(.*)$`, "i");
  const TURN = /^(?:轉場|(?:畫面|鏡頭)?(?:逐漸|漸漸|慢慢|緩緩|漸)?(?:淡入淡出|淡出淡入|淡入|淡出|轉黑|變黑|全黑|暗下來?|黑掉)|溶接|疊化|切黑|黑畫面|黑屏|黑幕|定格|跳接|硬切|切換|切[至到入出]?|跳至|CUT TO|FADE (?:IN|OUT)|FADE TO BLACK|DISSOLVE(?: TO)?|(?:SMASH|MATCH) CUT(?: TO)?|全?劇終|全文完|本集完|第.{1,3}[集場]完|完|THE END|END|FIN|未完待續|待續)\s*[：:。.…]*$/i;
  /* 聽得到、不是這個人發出來的：手機震動聲、電話鈴響、後面傳來笑聲。小聲、哼一聲、啜泣聲是人自己的 */
  const NOISE = /(?:鈴響|響起?|震動|[^小大低輕高柔悄失出吭噤齊哭笑叫喊無厲哼嗓息吸一兩幾連應同作做泣嘆咳嗽鼾呼嗝尖吼罵嬌顫沙]聲)$|傳[來出]/;
  const SOUND = /^(?:遠[處方]|外面|門外|窗外|屋外|後[面方]|背景|隔壁|樓[上下]|走廊|這時|突然|忽然|手機|電話|門鈴|鈴聲|鬧鐘|警報|廣播|電視).{0,12}(?:聲音?|響起?|鈴響)$|^[^，。]{0,10}(?:傳[來出].{0,10}(?:聲音?|響)|聲響起|響起.{1,8}聲音?)$/;
  /* 整句就是在停：停頓、沉默三秒、停了幾秒、空一拍。回傳幾秒，不是就 0。「停下腳步」「等一下」「安靜地」不是 */
  const restOf = (s) => {
    const x = String(s || "").replace(/[\s。…]+|\.(?!\d)/g, "");
    if (/^(?:許久|良久|久久)$/.test(x)) return 3;
    if (/^(?:片刻|半晌|a?beat|pause)$/i.test(x)) return 1;
    const m = /^(先|又|再|稍作?|略作?|稍微|略微|小小?的?|短暫的?|一陣|一片|長長的|長時間的?|長)?(停頓|停|頓|沉默|靜默|安靜|空|等|隔|過)[了個]?(.*)$/.exec(x), left = m ? m[3] : "";
    if (!m) return 0;
    const n = /^(?:大約|約|差不多)?(\d+(?:\.\d+)?|[半一兩二三四五六七八九十])(?:秒鐘?|拍)(半)?$/.exec(left);
    if (n) return (NUMS[n[1]] || parseFloat(n[1])) + (n[2] ? 0.5 : 0);
    if (/^(?:好?幾|數|兩三)(?:秒鐘?|拍)$/.test(left)) return 3;
    if (/[空等隔過]/.test(m[2]) || (m[2] === "安靜" && !left && !m[1])) return 0;
    if (/^長/.test(m[1] || "") || /^(?:很久|好久|許久|良久|好一會兒?|好一陣子?)$/.test(left)) return 3;
    return /^(?:一下子?|一會兒?|片刻|半晌|頓|停)?$/.test(left) ? (/[默靜]/.test(m[2]) ? 2 : 1) : 0;
  };
  const later = (x) => { const r = restOf(x); return r && r !== pauseOf(x) ? r : 0; };      /* 要換成「停 N 秒」的才回秒數，本來就這樣寫的不動 */
  const CLOCK = "\\d{1,2}[:：]\\d{2}(?:[:：]\\d{2})?(?:\\.\\d+)?", TILL = "\\s*[-–—~～至到]\\s*";
  const STAMP = new RegExp(`^[（(\\[【]?\\s*(?:${CLOCK}(?:${TILL}${CLOCK})?|\\d+(?:\\.\\d+)?\\s*(?:秒|s)?${TILL}\\d+(?:\\.\\d+)?\\s*(?:秒|s)(?![後前鐘內]))\\s*[）)\\]】]?\\s*[|｜:：，、]?\\s*`, "i"), LASTS = /^[（(]?\s*(?:約|大約|時長|長度)?\s*[：:]?\s*\d+(?:\.\d+)?\s*(?:秒鐘?|s|sec)\s*[）)]?\s*[，,：:]?\s*/i;
  const BULLET = /^(?:[-–—+•●○◎◆◇■□▪▫▸▹►→➤➔➢‣✦★☆·‧✓✔]|\*(?=\s)|\d{1,3}\s*[.．、)）]|[（(]\d{1,3}[）)]|[①-⑳])\s*(?=[^\s\-–—\d.])/, EMOJI = /\d\ufe0f?\u20e3|[\p{Extended_Pictographic}\u{1F3FB}-\u{1F3FF}\ufe0f]/gu;
  const BOX = /[【\[〔［](?![:：])([^】\]〕］]*)[】\]〕］]/g, QUOTE = { "「": "」", "『": "』", "“": "”", "\"": "\"" };
  /* 「小聲地說」「接著問」：後面那個「說」「問」不用演。喊、吼、罵有語氣，留著 */
  const SAYS = /(?:接著|繼續|然後|開口|突然|忽然|又|再|便|就)*(?:說道?|道|問道?|回?答道?|回應道?|回道?|開口|表示|補充道?|解釋道?|(?:說|問|回|答|應)了?[一兩幾][聲句])$/, SHOUT = /(?:大喊|大叫|尖叫|哭喊|喊道?|吼道?|叫道?|罵道?|笑道|嘀咕|嘟囔|喃喃自語|自言自語|低語|耳語|哀求|(?:喊|叫|吼|罵|嗆)了?[一兩幾][聲句])$/;
  /* 「心想」「在心裡說」：是心裡的話，嘴巴不動。「想了想」是先想一下再講 */
  const THINK = /(?:心想|暗想|心裡想|暗自想|暗道|(?:在|的)?(?:心裡|內心)(?:默默地?|暗暗地?|偷偷地?)?[說想罵喊問道]|(?<![了一])想)(?:著|到|道)?$/;
  /* 人不在這裡、只聽得到聲音：「手機傳來F019的聲音」「耳機裡的導播」「電話那頭」「店內廣播」 */
  const SPOT = "(?:耳機|電話|手機|話筒|對講機|無線電|廣播|喇叭|電視|電腦|平板|收音機|門|窗|牆|隔壁|樓上|樓下|走廊|遠處|畫面|鏡頭|螢幕)", INSIDE = "(?:裡面?|那頭|那端|那邊|另一頭|另一端|外面?|上)";
  const AWAY = [new RegExp(`^從?(?:${SPOT}|房間|廁所|浴室|廚房|更衣室|倉庫|[辦會][公議]室|教室|後台|控制室|副控|店|車)(?:${INSIDE}|裡頭|內)?傳[來出]了?(.{1,10}?)的?(?:聲音|叫聲|喊聲|語音|話)$`), new RegExp(`^${SPOT}${INSIDE}的(.{1,8}?)(?:的聲音)?$`)], VOICE = new RegExp(`^(?:${SPOT}${INSIDE}|[\\u4e00-\\u9fff]{0,4}(?:廣播|電視|收音機|導航|語音(?:信箱)?|答錄機|系統音?|喇叭|對講機|提款機|叫號機)(?:語音|廣播|提示音?|聲音?|[男女]聲)?)$`);
  const WHERE = /[內外]景|白天|[早晚]上|[上下]午|清晨|傍晚|黃昏|深夜|半夜|凌晨|稍後|同時|連續|\b(?:INT|EXT|DAY|NIGHT)\b|[內外日夜晨昏\s：:，,。.、／/｜|\-–—]/gi, CROWD = /^(?:眾人|大家|所有人|全[體班場部]|[兩三四五六七八九十幾]個?人|.{1,6}們)$/;
  const BOTH = /^(?:同時|一起|異口同聲地?|齊聲)(?:說|講|開口)?$/, SIGN = /(?:寫[著道到]?|顯示|出現|跳出|印著|貼著|標示著?|如下|包括|例如|像是|內容是|標題是|上面是|畫面上)$/;
  const VERB = new RegExp(`${STEP.source}|低[著下]?頭|抬[著起]?頭|仰[著起]頭|歪[著了]頭|探頭|探出頭|轉[頭身過開]|回頭|點頭|點了?點頭|搖頭|搖了?搖頭|皺[起著了]?眉|聳了?聳?肩|揮了?揮手|湊[過近上]|頭[也都]?[不沒][抬回]|微笑|笑了|苦笑|嘆|鬆了?一?口氣|愣|沉默|看[著了向]|望[著向]|盯|瞪|瞄|拿(?![大鐵破坡])|放[下回在到進了]|伸手|[站坐走跑蹲躺趴跪]|推[開門了]|拉[開上著了]|打開|打[了著]|關[上掉]|按[下著了]|遞|揮|擦|摀|抓|握|抱[住著起了]|拍[了著拍打]|敲|翻|穿[上著好]|脫[下掉了]|戴[上著]|收[拾好起到]|喝|吃|咬|接[起過]|掛[上斷掉著]|滑[著手]|靠[近在著]|端|提[著起]|背[著起]|摔|跌|震動|亮起|響起|停[下住]|對看|^把|出現|消失|離開`);
  /* 「阿強搖頭說」的阿強是名字，「又轉頭說」「低聲說」的不是 */
  const NAMELESS = /^(?:又|再|才|就|便|卻|還|並|而|但|也|都|邊|一邊|一面|一臉|然後|接著|隨[後即]|最後|後來|過了|停了|頓了|想了|愣了|等了|立刻|馬上|連忙|趕緊|趕快|突然|忽然|於是|終於|只好|慢慢|輕輕|小聲|大聲|低聲|輕聲|語氣|聲音|嘴|眼|手|臉|心|第|這|那|對(?!方)|把|被|從|在|用|朝|往|向)/;
  /* 沒打冒號、沒用引號，可是真的是在講話：「F001說欸你今天怎麼沒來」「F001大喊救命」。「F001說他喝太多」是轉述，「F001說你好的時候」是在講時間，「說什麼都不肯」是不肯，都不算。回傳 [怎麼講, 講什麼] */
  const HELLO = "各位|大家[好早晚]|早安|午安|晚安|哈囉|嗨|不好意思|對不起|抱歉|謝謝|多謝|拜託|沒關係|沒事|沒有啊|哪有|才沒|才不|不要|不行|不用|不是|等一下|等等|救命|走吧|快[走點來跑]|好(?=[啊喔吧的了呀，,。！!]|$)|是[啊喔]|對[啊喔]|真的[嗎假]?|什麼(?![也都])|怎麼|為什麼|再見|掰掰|拜拜|加油|閉嘴|滾|小心|開始|停(?=[！!]|$)|卡(?=[！!]|$)";
  const TELL = new RegExp(`^([^，,。！？!?：:「『“]{0,12}?)(?:(?:說|問|回(?=[，,\\s])|回答|回說)[，,\\s]*((?:[我你妳您咱]|欸|誒|喂|嘿|蛤|哇|唉|${HELLO}).*)|([大尖]?[喊叫吼])[，,\\s]*((?:${HELLO}).*))$`);
  /* 「沒說我要去」沒講；「聽F019說我要走了」講的是F019。「拍拍F019說你還好嗎」是他自己講的 */
  const NOTSAY = /(?:沒有?|不|別|想|敢|肯|差點|來不及|要|會|能|可以|應該|可能|聽|據說?|如果|只是|是|的|誰)$|(?:聽[到見]?|等(?![了一])|叫(?!住)|讓|要|請|看[到見])[^，,]{1,8}$|^(?:他|她|[FMＦＭ]\s?[\d０-９]+)$/i;
  /* 「說」「問」後面不是「你、我、欸」開頭的也算在講話：「F001說便當到了」。這些不算：「說話」「說完」「說他喝太多」「說要去倒水」「說走就走」「一邊說一邊走」「看小說」 */
  const REPORT = /^(?:[他她它要會想能該話說完到了著過得的起出錯謊笑服教法客唱媒嘴破穿死誰個又也辭詞候卷題案診世罪答邊問]|(.)就\1|自己|故事|一?[邊面]|[一兩幾][聲句個下遍次]|不[出定下上清通完過得準停]|明(?![天早晚年])|開(?![始播會飯門心])|好(?:[今明後下要]|一起)|路(?!人)|[中英日台國客]語|[中英日]文|相聲|悄悄|重點|[壞夢大髒好真實謊]話|[什甚]麼[都也]|再也|來話長|白了|時遲)/, NOTELL = /[小傳據解演胡假照雖難話學遊俗按訪詢疑盤質審拷反追東西有邊]$|比方$/;
  const STAGE = /^\s*(?:拿起|放下|走[出進向到]|掛[掉上斷]|關[上掉]|打開|推開|站起身|離開|伸手|笑了|嘆了|[點搖拍]了|拍拍|[點搖][點搖]?頭|轉[身頭](?:就|走|看|離)|低頭(?=[滑看吃寫繼])|繼續(?=[滑看吃寫收]))/;      /* 「F001說好，拿起筷子」：後面是動作，不用唸 */
  const TOLD = /^([^，,。！？!?：:「『“]{0,12}?)(?:講說|說|問)[，,\s]*(.{2,})$/;
  const telling = (x) => {
    const mind = /^([^。！？!?：:「『“]{0,16}?(?:心想|心裡想|暗想|暗自想))(?!事成|著|到)[，,\s]*(.{2,})$/.exec(x); if (mind) return [mind[1], mind[2]];
    const late = /的時候|之後|以後|之前/.test(x) || /^\s*的/.test(x), free = !late && TOLD.exec(x), m = (!late && TELL.exec(x)) || (free && !REPORT.test(free[2]) && !NOTELL.test(free[1]) && !/[他她]/.test(free[2]) ? free : null); if (!m || NOTSAY.test(m[1].trim())) return null;
    const how = (m[1] + (m[3] || "")).trim().replace(/[地得著]$/, ""), w = TONES.find((y) => y.length > 1 && how.length > y.length + 1 && how.endsWith(y));      /* 「愣住小聲說」：動作和語氣中間沒有逗號 */
    return [w ? `${how.slice(0, -w.length)}，${w}` : how, m[2] || m[4]];
  };
  /* 選角板上沒有的人：後面直接接動作、語氣的，要看得出名字到哪裡。NOUN 裡的「站」「吃」「指揮」不是動作 */
  const NOUN = /快遞|指揮|翻譯|小吃|吃[貨店]|加油站|車站|捷運站|站[長務員]|跑[者腿堂]|[路慢夜]跑|坐[墊台]|[極高]端|急[診救]/g, VERBS = new RegExp(VERB.source, "g"), TONES = R.how.flatMap((x) => x.words).concat("笑", "哭", "急", "嘀咕", "嘟囔", "喃喃", "自言", "低語", "耳語");
  const PERSON = /^(?:[阿小老大](?![聲心步手腳時的力口半家概約叫喊笑哭吼事段片塊圈小大字圖街門樓雨風是早晚少多都])[\u4e00-\u9fff]|[\u4e00-\u9fffA-Za-z]{0,8}(?:先生|小姐|太太|女士|老師|醫師|醫生|護士|護理師|店員|店長|老闆娘?|經理|主任|主管|課長|組長|部長|總監|處長|校長|教練|學員|學生|同學|同事|記者|攝影師|導播|導演|助理|助播|製作人|製片|化妝師|造型師|場務|場記|燈光師|音控|成音|收音|主播|主持人|來賓|觀眾|警衛|保全|警察|司機|客人|顧客|行員|櫃員|專員|業務|房東|鄰居|路人|民眾|阿[伯姨嬤公嬸]|大[哥姐姊叔嬸伯]|小[弟妹]|媽媽?|爸爸?|爺爺?|奶奶?|姑姑|舅舅|叔叔|伯伯|哥哥?|姐姐?|姊姊?|弟弟?|妹妹?|老[公婆]|[男女]友|[男女]朋友|[男女][子人生]|經紀人|歌手|演員|藝人|模特兒?|直播主|實況主|網紅|粉絲|評審|選手|房客|律師|法官|檢察官|牧師|工讀生|服務生|快遞員?|外送員?|清潔工|志工|老人|小孩|女孩|男孩|員工|工作人員|眾人|大家|所有人|的人|有人))[甲乙丙丁ABC\d]?$/;
  /* 小說裡的名字：台灣常見的姓開頭，後面一兩個字。NOBODY 是長得像名字、其實不是人的 */
  const SURNAME = /^[陳林黃張李王吳劉蔡楊許鄭謝洪郭邱曾廖賴徐周葉蘇莊呂江何蕭羅高潘簡朱鍾游彭詹胡施沈余盧梁趙顏柯翁魏孫戴范方宋鄧杜傅侯曹薛丁卓阮馬董溫唐藍石蔣古紀姚連馮歐程湯田康姜白汪鄒尤巫鐘黎涂龔嚴韓袁金童陸夏柳邵錢倪駱熊聶]/;
  /* 名字第三個字如果是這些，多半是動作或副詞的開頭：「王導沒有抬頭」「林安走進來」 */
  const MOVES = /[沒不把對在停想看走說笑背站坐跑蹲跪低抬仰歪點搖皺嘆愣沉望盯瞪瞄拿放伸轉回推拉開打關按遞揮擦摀捂抓握抱拍敲翻穿脫戴收喝吃咬接掛滑靠端提摔跌離忍突忽終慢輕默偷悄隨已仍繼頭先用指攤舉搔撥掏塞扶摸踢踩吐吸哭喊叫罵問答又也都就才便卻還再只一很更最急趕試聳湊探壓咳喘閉睜眨瞇搓朝往被讓使給的了著過和跟與小大輕有連嘟嘀喃尖悶冷微氣哈哼呆驚苦猛狠死用力、，。]/;
  const ADVERB = /(?:很|更|最|非常|有[點些]|一[邊面臉]|又|也|都|就|才|便|卻|還|再|只[好是能]?|連忙|趕[緊快]|急忙|突然|忽然|終於|忍不住|忍住|不禁|慢慢|輕輕|默默|偷偷|悄悄|立刻|馬上|隨即|已經|仍然?|依然|繼續|接著|然後|頭也|沒有?|不|緩緩|用力|直接|故意|假裝|試著|開始|勉強)+[地的]?$/;
  const NOBODY = /^(?:[他她它我你妳您咱]|車|電梯|捷運|列車|火車|咖啡|雨[水聲]|風聲|太陽|月亮|陽光|[貓狗鳥]|大家|兩人|兩個|三個|眾人|所有|全[場部班]|有人|對方|彼此|自己|雙方|其他|旁人|高[興大跟處中聲]|白[天色板粥飯眼]|方[向才便法]|金[屬色錢]|石[頭階]|馬[上路桶]|湯[匙碗]|葉[子片]|夏天|溫[度水柔和]|藍[色天]|黃[色昏]|洪水|程[式度]|歐洲|許[多久]|曾經|連[忙續]|何時|張[開貼大]|江[邊湖]|周末|周[一二三四五六日]|童話|夏[日季]|田野|高鐵|白[紙開]|唐裝|石膏|何[必況處人]|嚴[肅重格]|顏色|老[舊化]|施工|童年|孫子|簡[單訊直]|古[代早]|紀[錄念]|董事|唐突|周[圍遭]|歐式|沈[默重]|莊重|康復|林[子中]|王子|李子|丁字|杜絕|柳樹)/;
  const ALIVE = /^(?:又|也|就|才|便|再|只|還|正|連忙|趕緊|突然|忽然|終於|慢慢|輕輕|默默|一邊)*(?:低|抬|仰|歪|點了?點?頭|搖|皺|笑|微笑|苦笑|嘆|愣|沉默|看|望|盯|瞪|瞄|拿|伸手|站|坐|走|跑|蹲|跪|(?:打|推|拉)開(?!了?$)|轉[頭身]|回頭|聳|揮|湊|鬆了|咬|喝|吃|說|問|喊|頭|把|對著)/;
  const KIN = /[媽爸爺奶哥姐姊弟妹姨嬸叔伯他她]/, GADGET = /^(?:手機|電話|螢幕)$/, THING = /^(?:手機|電話|螢幕|電視|門|燈|音樂|廣播|鬧鐘|警報|鈴聲|窗|外面|後面|旁邊|桌上|地上|牆上)/;
  const LEAD = /^(?:(?:這時候?|此時|這個時候|突然間?|忽然間?|然後|接著|隨後|隨即|最後|後來|於是|而|但)[，,\s]*)+/, ONCE = /了?[一兩幾][聲句]$/, LEADS = /(?:這時候?|突然|忽然|然後|接著|隨後|隨即|結果|於是|而且?|[，,、\s])+$/, SILENT = /(?:無聲|沒出聲|不出聲|沒有聲音|嘴型|唇語|口型|默[念唸])[^，。]{0,6}$/;
  /* 引號前面是這些字，裡面就不是話：寫著、螢幕上的、那句、名叫 */
  const LABELED = /(?:的|上|裡|中|叫做?|名為|所謂|[這那]句|字樣?|標題|歌|寫[著道到了]?|顯示|印著|貼著|標示著?)$/;
  /* 拍片的人講的大小，這裡沒有叫這個名字的機位，就找拍起來最像的。真的沒有就空著，寫戲那頁會講 */
  const SIZES = [[/特寫|近景|半身|胸上|CU$|CLOSE/i, /半身/], [/全景|遠景|全身|空鏡|建立|LS$|WS$/i, /全景|整間/], [/過肩|反打|OTS/i, /反打|肩後/], [/側/, /側/], [/俯/, /往下看/]];
  const sized = (x, cams) => {
    if (kindOf(x) !== "size") return null;
    if (/^(?:中景|MS|MLS|中遠景)$/i.test(x)) return cams[0];
    const hit = SIZES.find(([re]) => re.test(x)); return (hit && cams.find((c) => hit[1].test(c.name || ""))) || null;
  };

  const tidy = (text, people, cams) => {
    const out = [], from = [], aside = [], scenes = [], flat = [], side = [], raw = String(text || "").split(/\r?\n/), whom = (s) => whoIs(s, people, true), called = (p) => [p.name, p.alias].filter((x) => x && x.length > 1);
    /* spoke：寫出去的上一行是台詞。said：讀進來的上一行也是（中間沒有換場、字幕），再來一行沒有抬頭的就是接著講。last：剛剛是誰在講。fresh：抬頭後面還沒有內容。open：上一行是這裡拼出來的鏡頭，還可以接。top：這一行是標題。at：讀到第幾行 */
    let spoke = false, said = false, spelt = true, last = "", fresh = true, open = false, top = false, at = 0;
    const add = (s, row = (flat[at] || {}).row) => { out.push(s); from.push(row); };      /* from：這一行是原本第幾行來的，-1 是好幾行併的 */
    const put = (s, talk = false) => { add(s); spoke = said = talk; fresh = open = false; };
    const keep = (s) => side.push([out.length, s]);      /* 不進 text，可是要留在 parts 裡的 */
    const skip = (kind, body) => { if (NONE.test(body)) return; aside.push({ kind, text: body.replace(/[。.]$/, "") }); keep(kind === LOST ? `「${body}」` : `備註：${/^(?:標題|說明|介紹)$/.test(kind) ? "" : kind + "："}${body}`); };
    const hush = (s) => keep(/^備註\s*[：:]/.test(s) ? s : "備註：" + s.replace(/^(?:註|注|附註|※|P\.?S\.?)\s*[：:.]?\s*/i, ""));
    const act = (x) => put(/^[△▲]/.test(x) ? x : "△ " + x);

    /* ----- 誰 ----- */
    /* 開頭就是某個演員的名字、編號或別名：[這個人, 劇本怎麼叫他, 後面剩什麼] */
    const opens = (s) => {
      const code = /^[FMＦＭ]\s?[0-9０-９]{1,5}(?![A-Za-z0-9０-９])/i.exec(s), by = code && people.find((p) => SD.codeOf(p.name) && SD.codeOf(p.name) === SD.codeOf(code[0]));
      const hit = by ? [by, code[0]] : people.flatMap((p) => called(p).filter((x) => s.startsWith(x) && !/^(?:室|辦公|椅|桌|車|家|台|的位子)/.test(s.slice(x.length)) && !/[0-9０-９]{2}/.test(x.slice(-1) + s[x.length])).map((x) => [p, x])).sort((a, b) => b[1].length - a[1].length)[0];
      return hit ? [...hit, s.slice(hit[1].length)] : null;
    };
    /* 「他」「她」是最近提到的那一位 */
    const lately = (sex, near = "", but = null) => {
      for (const x of [near, ...out.slice().reverse()]) {
        const l = people.filter((p) => (p.sex || "F") === sex && p !== but).map((p) => [p, Math.max(-1, ...called(p).map((n) => x.lastIndexOf(n)))]).filter((x) => x[1] >= 0).sort((a, b) => b[1] - a[1]);
        if (l.length) return l[0][0];
      }
      return null;
    };
    const subject = (s, near) => { const o = opens(s), g = /^([他她])(?!們)(.*)$/.exec(s), p = !o && g && lately(g[1] === "她" ? "F" : "M", near); return o ? (/^\s*的/.test(o[2]) ? null : o) : p ? [p, p.name, g[2]] : null; };
    /* 沒寫是誰的台詞：剛剛在畫面裡做事的，不然就是剛剛在講話的，不然整份只有一個人 */
    const whose = () => {
      for (let i = out.length - 1; i >= 0 && !/^鏡頭/.test(out[i]); i--) if (/^△/.test(out[i])) { const o = opens(out[i].replace(/^△\s*/, "")); if (o && !/^\s*的/.test(o[2])) return o[1]; } else if (last) break;
      const all = people.filter((p) => raw.some((x) => called(p).some((n) => x.includes(n)))); return last || (all.length === 1 ? all[0].name : "");
    };

    /* ----- 鏡頭 ----- */
    /* 這一段是在講機位、大小或運鏡 */
    const lensy = (x) => !!x && x.length < 12 && (kindOf(x) === "size" || move(x) || cams.some((c) => c.name && (x.includes(c.name) || (x.length > 1 && c.name.includes(x)))));
    /* 特寫的是臉還是手：看這一格寫了什麼。沒寫到手和東西的就是臉 */
    const zoom = (x, what) => {
      if (!/^(?:大?特寫|E?CU|CLOSE[- ]?UP)$/i.test(x)) return x;
      what = what.replace(/手持|對手(?![機上裡])|[歌助選新高水兇殺幫]手(?![機上裡])|分手|住手|手忙腳亂|手足無措|指[導責示望揮]|桌[前邊旁]|包[圍容括含]/g, "");      /* 有「手」「桌」，可是不是在拍手和東西 */
      const hand = what.search(/手|指|稿|紙|桌|筆|杯|鍵盤|螢幕|信封|錢|證件|袋|盒|包/), face = what.search(/臉|表情|眼|嘴|淚|眉|笑|哭|抬頭|低頭|看|盯|瞪|愣|[：:]/);
      return hand >= 0 && (face < 0 || hand < face) ? x : "臉部特寫";
    };
    const ahead = () => { const l = []; for (const r of flat.slice(at + 1, at + 4)) { if (!r.s || r.lens || SHOT.test(r.s) || SCENE.test(r.s) || /^(?:鏡頭|機位|鏡位)\s*[：:]/.test(r.s) || /^(?:size|lens)$/.test(kindOf(r.s.split(/[：:]/)[0]))) break; l.push(r.s.replace(/^[^：:]{1,4}[：:]/, (x) => (kindOf(x.slice(0, -1)) ? "" : x))); } return l.join(" "); };
    /* 景別、機位、運鏡分開寫的，併成同一行；寫得出機位名字的放前面 */
    const lens = (l, more) => {
      const was = open && more ? (from.pop(), out.pop()).replace(/^鏡頭：|。$/g, "").split("，") : [], all = [...was, ...l], cam = all.findIndex((x) => cams.some((c) => c.name && (x.includes(c.name) || (x.length > 1 && c.name.includes(x)))));
      if (cam > 0) all.unshift(...all.splice(cam, 1));
      put(`鏡頭：${all.join("，")}。`); open = true; if (was.length) from[from.length - 1] = -1;
    };
    /* 「側面，手持，F001坐在主播台」：前面是機位和運鏡，後面是動作。all：整段都在講怎麼拍 */
    const move = (x) => R.moves.some((m) => (m.words || []).some((w) => x.replace(/^(?:鏡頭|機器|慢慢|緩緩|輕輕)+/, "").startsWith(w)));
    const shot = (body, all) => {
      said = false;
      const bare = (x) => x.replace(/[，,。；;、：:\s]+$/, "").trim(), got = [];
      const l = body.replace(STAMP, "").replace(LASTS, "").replace(/^[（(]([^）)]*)[）)]\s*[：:]?\s*/, "$1，").replace(/^(?:[^，,。：:「（(\s]{1,12}(?:\s*[/／|｜]\s*|\s+[-–—]\s+))+/, (x) => x.replace(/\s*[/／|｜]\s*|\s+[-–—]\s+/g, "，")).replace(/^([^\s，,。：:]{2,8})\s+/, (x, a) => (lensy(a) ? a + "，" : x)).split(/(?<=[，,。；;、：:])/);
      while (l.length && (!bare(l[0]) || lensy(bare(l[0])))) { const x = bare(l.shift()); if (x) got.push(x); }
      let rest = l.join("").trim();
      if (got.length && rest && (all || (!VERB.test(rest) && !/[：:「『“"（(]/.test(rest)))) { got.push(bare(rest)); rest = ""; }      /* 「特寫：F001的手」：在講拍哪裡，不是動作 */
      if (got.length) lens(got.map((x) => zoom(x, got.slice(1).join() + (rest || " " + ahead()))), all || got.every(move));
      else if (rest && (all || (top && !VERB.test(rest) && !/[。！？!?：:「]/.test(rest)))) { skip(all ? "運鏡" : "標題", rest); rest = ""; }
      if (rest) one(rest, true);
    };

    /* ----- 台詞 ----- */
    /* 台詞裡的括號：停頓換成「停 N 秒」；別人的動作、音效、字幕不是這個人的語氣，拿出來自己一行 */
    const inner = (x, p) => {
      const r = later(x), m = /^([^：:]{1,8}?)\s*[：:]\s*(.+)$/.exec(x), kind = m && kindOf(m[1].trim()), who = opens(x) || others.filter((n) => x.startsWith(n)).map((n) => ["", n, x.slice(n.length)])[0];
      if (r) return { keep: `（停 ${r} 秒）` };
      if ((m && !kind && !SIGN.test(m[1]) && (whom(m[1].trim()) || others.includes(m[1].trim()) || PERSON.test(m[1].trim()))) || (/[「『“]/.test(x) && tellers(segs(x)).some((y) => y.who))) return { row: () => one(x) };
      if (kind === "aside") return { row: () => skip(m[1].trim(), m[2]) };
      if (kind === "fx" || (NOISE.test(x) && !BREATH.test(x) && !opens(x))) return { row: () => put("音效：" + (kind === "fx" ? m[2] : x)) };
      return !who || !VERB.test(who[2]) ? { keep: `（${x}）` } : who[0] && who[0] === p ? { keep: `（${who[2].trim()}）` } : { row: () => act(x) };
    };
    /* 整句用引號包起來的，引號拿掉。句子裡引用別人的話不動 */
    const unquote = (b) => {
      const q = b[0], end = QUOTE[q]; if (!end) return b;
      const left = b.split(new RegExp(`${q}[^${end}]*${end}`)).join("").replace(/[（(][^）)]*[）)]|[\s。，,.]/g, "");
      return left ? b : b.split(q).join("").split(end).join("").trim();
    };
    /* 一句台詞。call 是劇本怎麼叫他，p 是哪一位（選角板上沒有就空著）。row 有給、又沒有要改的，就照抄 */
    const speak = (call, p, hint, body, row) => {
      const both = said && row ? "搶話" : "";              /* 「同時」：一個人的是跟上一句疊在一起，好幾個人的不用再記 */
      const bio = /\d\s*歲/.test(hint), h0 = bio ? "" : hint.trim(), h1 = MUTE.test(body) ? h0 : h0.split(/[，,、；;]/).map((x) => { const r = later(x), y = x.trim(); return r ? `停 ${r} 秒` : BOTH.test(y) ? (CROWD.test(call) ? y : both) : /^(?:CONT['’]?D?\.?|CONTINUED|續|[男女]性?)$/i.test(y) ? "" : y; }).filter(Boolean).join("，"), words = unquote(body.replace(BOX, "（$1）").trim());
      const parts = words.split(/([（(][^）)]*[）)])/).filter((x) => x).map((x) => { const n = /^[（(]([^）)]*)[）)]$/.exec(x); return { was: x, ...(!n ? { keep: x } : BOTH.test(n[1].trim()) ? { keep: CROWD.test(call) ? x : both && `（${both}）` } : inner(n[1].trim(), p)) }; });
      last = call; spelt = true; if (bio) hush(`${call}，${hint.trim()}`);
      if (row && h1.replace(/\s/g, "") === hint.trim().replace(/[；;、,]/g, "，").replace(/\s/g, "") && words === body.trim() && parts.every((x) => x.keep === x.was || x.keep === x.was.replace("(", "（").replace(")", "）"))) return put(row, true);
      const early = [], tone = () => bits([h1, ...early].join("，")).filter((x) => !deed(x) && !OVER.test(x) && !pauseOf(x)).join("，"); let buf = "", how = h1;      /* 話講到一半插進別的事，後半句的語氣照前半句 */
      for (const x of parts) { if (/^[（(]/.test(x.was) && x.keep) early.push(x.was.slice(1, -1)); else break; }
      const flush = () => { if (buf.trim()) { put(`${call}${how ? `（${how}）` : ""}：${buf.trim()}`, true); how = tone(); } buf = ""; };
      for (const x of parts) { if (x.row) { flush(); x.row(); } else buf += x.keep; }
      flush(); said = true;
    };
    /* ----- 誰在做事、誰在講話 ----- */
    /* 選角板上沒有的人，名字到哪裡為止：「阿強搖頭」「小美很小聲地」回傳動作、語氣從第幾個字開始。「捷運站長」「隔壁坐的人」整個是名字，回傳 -1 */
    const upto = (x, spoke) => {
      if (/的.{0,6}$/.test(x)) return -1;
      const y = x.replace(NOUN, (w) => "＿".repeat(w.length)), z = y.replace(/[地得]$/, ""), l = [...y.matchAll(VERBS)].map((m) => m.index);
      if (spoke) for (const m of y.matchAll(/把|對著|朝著?|往|從|在|向|將/g)) if (m.index > 1) l.push(m.index);      /* 「男人把水放下，問」的是男人 */
      for (const w of TONES) { const n = spoke ? y.indexOf(w) : w.length > 1 && z.endsWith(w) ? z.length - w.length : -1; if (n >= 0) l.push(n); }
      return l.length ? Math.min(...l) : -1;
    };
    const bare = (x) => (x || "").trim().replace(/[，,：:。.\s]+$/, ""), tag = (x) => SAYS.test(bare(x)) || SHOUT.test(bare(x)) || THINK.test(bare(x)), plainly = (x) => { const y = x.replace(ADVERB, "").trim(); return y.length > 1 ? y : x.replace(/[很更最非常有點]+$/, "").trim(); };
    /* 一小句的開頭是誰 [哪一位, 劇本怎麼叫他, 後面剩什麼]。選角板上沒有的，要在別的地方講過話，或本來就是人的叫法（阿強、助理、客人乙） */
    const stranger = (y) => {
      const n = opens(y) ? "" : others.filter((x) => !GADGET.test(x) && y.startsWith(x)).sort((a, b) => b.length - a.length)[0]; if (n) return [null, n, y.slice(n.length)];
      const x = y.replace(SAYS, ""), k = upto(x, x !== y || SHOUT.test(y)), name = plainly(k < 0 ? x : x.slice(0, k));
      return (k > 0 || x !== y) && !opens(y) && PERSON.test(name) ? [null, name, y.slice(name.length)] : null;
    };
    const doer = (y, near) => subject(y, near) || stranger(y);
    const clauses = (t) => [...t.matchAll(/[^。！？!?，,、；;：:]+[。！？!?，,、；;：:]*/g)].map((m) => { const lead = LEAD.exec(m[0]); return [m.index + (lead ? lead[0].length : 0), m[0].slice(lead ? lead[0].length : 0).replace(/[。！？!?，,、；;：:\s]+$/, "").trim()]; });
    /* 一段敘述裡依序是誰在做事 [從第幾個字開始, 哪一位]。「F001抬頭，她說」的她就是F001。near：這一段前面還寫了什麼 */
    const doers = (t, near = "") => {
      const l = [];
      for (const [i, y] of clauses(t)) {
        const o = doer(y, near + t.slice(0, i)), was = l.length && l[l.length - 1][1];
        if (o && !(was && /^[他她](?!們)/.test(y) && (!was[0] || (was[0].sex || "F") === (y[0] === "她" ? "F" : "M")))) l.push([i, o]);
      }
      return l;
    };
    const actor = (t, back, near) => {
      const l = doers(t, near); if (l.length) return l[back ? l.length - 1 : 0][1];
      if (!tag(t) && !/[：:]\s*$/.test(t)) return null;
      const x = ((clauses(t).filter((y) => y[1]).pop() || [])[1] || "").replace(SAYS, ""), k = upto(x, tag(t)), n = plainly((k < 0 ? x : x.slice(0, k)).replace(/[地得]$/, ""));
      return n.length > 1 && n.length < 7 && !NAMELESS.test(n) && !SIGN.test(n) && !kindOf(n) && !HEAD.test(n) && !/[\s（(]/.test(n) ? [null, n, x.slice(n.length)] : null;
    };
    /* 「F001走進來，F019站起來說」：前面那段是別人在做事，或是門開了、電話響了，自己一行。回傳 [前面, 講話的那個人那段] */
    const halves = (t, near) => { const l = doers(t, near), at = l.length ? l[l.length - 1][0] : 0; return at ? [bare(t.slice(0, at)).replace(LEAD, "").replace(/(?:這時候?|突然|忽然|然後|接著)$/, "").replace(/[，,、\s]+$/, ""), t.slice(at)] : ["", t]; };
    const scenic = (x) => { if (!x) return; if (only(WHEN).test(x)) hush(x); else if ((SOUND.test(bare(x)) || NOISE.test(bare(x))) && !opens(x) && !BREATH.test(x)) put("音效：" + bare(x)); else act(x); };

    /* 冒號前面那段是誰、怎麼講：「F001小聲地說」「F001 OS」「F001、M010」。不是人就回 null，是在講話可是看不出是誰就回 [] */
    const crowd = (label) => { const x = label.replace(SAYS, ""), y = x.replace(/(?:同時|一起|異口同聲地?|齊聲|都)+$/, ""); if (x !== label && x === y && /跟/.test(x)) return null;      /* 「F001跟F019說」是對他說 */
      const l = y.split(/\s*(?:[、，,&＆＋+／/]|和|跟|與|及)\s*/).filter(Boolean); return l.length > 1 && l.every(whom) ? l : null; };
    /* 剛講完話的是 was（劇本寫了名字），接著的「她說」多半是另一個人在回：「F019問她：「你在幹嘛？」她說：「沒有啊。」」。「她又說」「她頓了一下，說」是同一個人接著講。
       找不到另一個人就先叫「她」，讓他挑誰來演，不要算到別人頭上 */
    const asked = (x) => /(?:[？?]|[嗎呢]|(?:幹嘛|什麼|怎麼|誰|哪裡?|幾[點個歲次]|多少|[好是有要會能行]不[好是有要會能行]|沒)[^。！!，,]{0,5})[」』”"]?\s*$/.test(x || "");
    const answer = (o, t, was, quiz, near = "") => {
      const g = /^([他她])(?!們)(.*)$/.exec(t.replace(/^[，,、\s]+/, "").replace(LEAD, "")); if (!g || !o || !was || !same(o, was) || /^(?:又|接著|繼續|再|還|也?補|隨[後即])/.test(g[2]) || (!quiz && /[，,]/.test(g[2]))) return o;
      const p = lately(g[1] === "她" ? "F" : "M", near, o[0]); return p ? [p, p.name, g[2]] : quiz ? [null, g[1], g[2]] : o;
    };
    const voices = (label, quoted, near) => {
      if (!label || SIGN.test(label)) return null;
      const many = crowd(label);
      if (many) return many.map((x, i) => [x, whom(x), i ? "搶著" : ""]);
      if (whom(label)) return [[label, whom(label), ""]];
      const say = label.replace(SAYS, "").trim(), afar = VOICE.test(say) ? say : AWAY.map((re) => re.exec(say)).filter(Boolean).map((m) => m[1].trim())[0]; if (afar) return [[(opens(afar) || [])[1] || afar, whom(afar) || (opens(afar) || [])[0] || null, "畫面外"]];
      const o = answer(subject(label, near), label, !near && said && spelt && last ? [whom(last), last] : null, asked(out[out.length - 1]));
      if (o) {
        const rest = o[2].replace(/([，,、]\s*)[他她](?!們)/g, "$1").trim(), her = (x) => { const g = /^([他她])$/.exec(x.trim()), p = g && lately(g[1] === "她" ? "F" : "M", near, o[0]); return p ? `，對${p.name}` : ""; }, toward = (x, to) => (opens(to) ? `，對${opens(to)[1]}` : /鏡頭|觀眾/.test(to) || !/^[他她]|大家|對方|旁邊/.test(to) ? x : her(to)), ask = (x, to) => { const n = opens(to); return n ? (n[2].trim() ? x : `，對${n[1]}`) : /^[他她]$/.test(to) ? her(to) : x; };
        return [[o[1], o[0], rest.replace(/^[\s，,、]+/, "").replace(SAYS, "").replace(/(?:問|回答?|告訴|提醒|安慰|叫住)\s*([^，,]{1,8})$/, ask).replace(/(?:轉頭|轉身|轉)?(?:對著?|跟|向|朝|朝著)\s*([^，,]{1,8})$/, toward).replace(ONCE, "").replace(/^[，,\s]+|[，,\s]+$/g, "").replace(/[地得]$/, "")]];
      }
      if (opens(label)) return label.length < 13 ? [[label, null, ""]] : null;      /* 「F001的媽媽」是另一個人 */
      const os = /^(.{1,8}?)\s*((?:旁白|內心|心裡)?\s*(?:OS|O\.S\.?|VO|V\.O\.?)|內心|心聲)$/i.exec(label);
      if (os) return [[os[1].trim(), null, os[2].trim()]];
      const spoke = tag(label), way = label.replace(SAYS, "").trim(), known = others.filter((n) => way.startsWith(n)).sort((a, b) => b.length - a.length)[0], k = known ? known.length : upto(way, spoke), name = plainly(k < 0 ? way : way.slice(0, k)), rest = k < 0 ? "" : way.slice(k).replace(ONCE, "").replace(/^[，,、\s]+|[，,、\s]+$/g, "").replace(/[地得]$/, "");
      /* 「笑著說：」「拿起手機：「喂？」」沒寫名字的，是剛剛那個人 */
      if ((spoke || quoted) && (!name || NAMELESS.test(name))) { const w = whose(); return w ? [[w, whom(w), way.replace(/[地得]$/, "")]] : spoke ? [] : null; }
      if (rest && (spoke || (rest.length > 1 && (name.length > 1 || KIN.test(name)))) && name.length < 13) return [[name, null, rest]];
      return (spoke ? way : label).length < 13 ? [[spoke ? way : label, null, ""]] : null;
    };
    const talk = (label, hint, body, row) => {
      const [before, mine] = crowd(label) ? ["", label] : halves(label), l = voices(before ? mine : label, !!QUOTE[body[0]], before); if (!l) return false;
      if (!l.length) { skip(LOST, unquote(body)); return true; }
      scenic(before);
      for (const [call, p, way] of l) speak(call, p, [way, hint].filter(Boolean).join("，"), body, l.length === 1 && !way && call === label ? row : "");
      spelt = !/^[他她](?!們)/.test(before ? mine : label); return true;
    };
    /* 小說那樣寫的：「又是他？」M010拉了張椅子坐下。F001抬起頭，說：「好。」引號裡是話，外面是動作或怎麼講。
       先切成一段一段 { q: 是不是話, t }。裡面有標點收尾，或外面寫了「說」「問」的才是話。「寫著「停播」的紙條」不是，只動嘴巴沒出聲的也不是 */
    const segs = (s) => {
      const l = s.replace(/"([^"]*)"/g, "「$1」").split(/([「『“][^」』”]*[」』”])/).filter((x) => x.trim()), quoted = (x) => !!x && !!QUOTE[x[0]] && x.length > 2, seg = [];
      const talks = l.map((x, i) => quoted(x) && !SIGN.test(bare(l[i - 1])) && !SILENT.test(l[i - 1] || "") && ((/[。！？!?…，,～~—]$/.test(x.slice(1, -1)) && !LABELED.test(l[i - 1] || "")) || (/[：:]\s*$/.test(l[i - 1] || "") && /^$|^[，,。（(\s]/.test(l[i + 1] || "")) || tag(l[i - 1]) || tag(l[i + 1])));
      l.forEach((x, i) => { const p = seg[seg.length - 1]; if (!talks[i] && p && !p.q) p.t += x; else seg.push({ q: talks[i], t: x }); });
      return seg;
    };
    /* 每一句是誰講的：前面寫「F019說：」；不然後面寫「F019問。」；不然是前面最後在做事的那個人；都沒有就是同一個人接著講。
       引號接著引號、中間沒有字，是換人講：看後面接著是誰在動，不然就是剛剛跟他講話的那一位。a：從前面那段看出來的 */
    const talker = () => last, tellers = (seg) => {
      const past = talker();
      const used = new Set(), l = [], colon = /[：:]\s*$/; let last = null, mate = null, near = "", clear = false;
      seg.forEach((x, i) => {
        if (!x.q) { near += x.t; return; }
        const a = seg[i - 1] && !seg[i - 1].q ? seg[i - 1].t : "", b = seg[i + 1] && !seg[i + 1].q ? seg[i + 1].t : "", next = (/^[^。！？!?]*[。！？!?]?/.exec(b.replace(/^[，,。、\s]+/, "")) || [""])[0], up = near.slice(0, near.length - a.length);
        const led = a && (colon.test(a) || (!used.has(i - 1) && (/[，,]\s*$/.test(a) || (tag(a) && !/[。！？!?]\s*$/.test(a))))), closed = led && !colon.test(a) && !tag(a) && tag(next) && !/[，,：:]\s*$/.test(next) ? actor(next, false, near) : null;      /* 「F001看著窗外，「……」F019說。」：後面寫明是誰說的，聽後面的 */
        const first = led && !closed ? actor(a, true, up) : null, plain = first && /^[，,、\s]*(?:這時候?|然後|接著|於是)?[他她](?!們)/.test(a), prev = i > 1 && seg[i - 2].q ? clear && last : i === 1 && !last && said && spelt && past ? [whom(past), past] : null;
        const front = plain && prev && (tag(a) || colon.test(a)) ? answer(first, bare(a), prev, i > 1 ? asked(seg[i - 2].t) : asked(out[out.length - 1]), near) : first, teller = (x) => { const y = actor(x, false, near), g = y && /^[，,、\s]*([他她])(?!們)/.exec(x), l = g ? doers(near).map((d) => d[1]).filter((d) => d[0] && (d[0].sex || "F") === (g[1] === "她" ? "F" : "M")) : []; return l.length ? l[l.length - 1] : y; };
        const back = closed || (!front && !colon.test(a) && !colon.test(next) && tag(next) ? teller(next) : null);
        if (back) used.add(i + 1);
        const beat = !front && !back && a ? actor(a, true, up) : null, turn = !a && i > 0 && !!last, then = !front && !back && !beat && b && (turn || !last) && !a && (!colon.test(next) || doers(next, near).length > 1) ? actor(next, false, near) : null;
        const who = front || back || beat || (then && !(turn && same(then, last)) ? then : null) || (turn && mate) || last;
        l.push({ i, who, a: !!(front || beat) }); if (who && last && !same(who, last)) mate = last; last = who; clear = !!front && !plain && (tag(a) || colon.test(a));
      });
      return l;
    };
    const same = (a, b) => a[1] === b[1] || (!!a[0] && a[0] === b[0]);
    /* 「坐在主播台前面，說各位觀眾晚安」：前面是動作，從「說」開始是話。回傳 [前面的動作, 怎麼講, 講什麼] */
    const asks = (x) => { const m = /^([^，,。！？!?：:「『“]{0,12}?)問(?=.{3})(.*)$/.exec(x), o = m && !NOTSAY.test(m[1].trim()) && !NOTELL.test(m[1]) && (opens(m[2]) || (/^([他她])(?!們)(.*)$/.exec(m[2]) || /^([一-鿿]{0,3}?(?:店員|老闆娘?|客人|路人|警衛|保全|司機|醫生|護士|老師|同學|同事|主任|經理|導演|導播|助理|攝影師|房東|鄰居|媽媽?|爸爸?|姐姐?|妹妹?|弟弟?|哥哥?|老公|老婆|[男女]朋?友|阿姨|阿伯|大家|對方|旁邊的人))(.*)$/.exec(m[2]) || []).map((y, i) => (i ? y : null))), y = o && o.length && o[2].replace(/^[，,\s]+/, ""); return y && y.length > 1 && !REPORT.test(y.replace(/^[要會想能該]/, "")) && !/[他她]/.test(y) && !/^\s*的/.test(o[2]) ? [`${m[1]}問${o[1]}`, y] : null; };
    const uttered = (x) => {
      const t = asks(x) || telling(x); if (t) return ["", ...t];
      for (const [i, y] of clauses(x).slice(1)) { if (doer(y)) return null; const m = asks(x.slice(i)) || telling(x.slice(i)); if (m) return [x.slice(0, i).replace(LEADS, "").replace(/[，,、\s]+$/, ""), ...m]; }
      return null;
    };
    const named = new Set(people.flatMap(called).map((x) => x[0]));
    /* 沒有冒號也沒有引號、一長串講下來的：每換一個人做事就切開。看著誰、對著誰的那個「誰」不算 */
    const runs = (s) => {
      const at = [];
      for (let i = 2; i < s.length; i++) {
        /* 「F019問F001吃飽沒，她說還沒」：剛剛有問誰、對誰說，接著的「她說」是那個人在回。沒有對誰說的不切：「我昨天跟他吵架，他說分手」是她在講自己的事 */
        if (/[他她]/.test(s[i]) && s[i + 1] !== "們" && /[，,。！？!?；;]\s*$/.test(s.slice(0, i)) && (telling(s.slice(i + 1)) || VERB.test(s.slice(i + 1, i + 9))) && /(?:問|[對跟向][^，,。！？!?；;]{1,8}[說問])[^，,。！？!?；;]*[，,。！？!?；;]\s*$/.test(s.slice(0, i))) { at.push(i); continue; }
        if (!/[FMＦＭfm]/.test(s[i]) && !named.has(s[i])) continue;      /* 不是誰的名字的第一個字就不用看 */
        const o = opens(s.slice(i)), was = s.slice(0, i); if (!o || /^\s*的/.test(o[2])) continue;
        if (/[，,。！？!?；;]\s*$/.test(was) || (!/(?:[對跟向給看叫把被和與到找問等的拉推抱拍幫讓像是在著往朝比陪帶扶牽打罵喊有請瞪盯聽]|[看瞪瞄打抱拍推拉踢親罵叫問]了)\s*$/.test(was) && (VERB.test(o[2].slice(0, 8)) || telling(o[2])))) at.push(i);
      }
      const cut = [0, ...new Set(at)].sort((a, b) => a - b), l = cut.map((x, k) => s.slice(x, cut[k + 1]).replace(LEADS, "").replace(/[，,、\s]+$/, "").trim()).filter(Boolean);
      /* 「她搖搖頭」的她是剛剛被問的那位，寫清楚 */
      const clear = l.map((x, k) => { const m = k && /^[他她](?!們)/.test(x) && /(?:問|[對跟向])([^，,。！？!?；;]+)$/.exec(l[k - 1].replace(/[說問](?!.*[說問]).*$/, (y, i, all) => (/[對跟向]/.test(all.slice(0, i)) ? "" : y))), o = m && opens(m[1]); return o && (o[0].sex || "F") === (x[0] === "她" ? "F" : "M") ? o[1] + x.slice(1) : x; });
      return l.length > 1 && l.some((x) => { const o = opens(x); return o && uttered(o[2]); }) ? clear : [s];
    };
    /* 同一行好幾個人講話：一個人一行，不然後面那個人的話會變成前面那個人講的 */
    /* 「F019 小聲對 F001 說：」裡面的空格收起來，不然只剩最後那個「說」像名字。前面要是一句話的結尾，「他聽到 F019 說：」是在轉述 */
    const byName = people.flatMap((p) => [p.name, p.alias]).filter((x) => (x || "").length > 1).map((x) => x.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).sort((a, b) => b.length - a.length).concat("[FfMm]\\d{1,4}").join("|"), SPOKE = new RegExp(`(?<=^|[。！？!?…~～／/｜|；;）)」』”]) *(?:${byName})[^。！？!?…：:「『“"（(]{0,18}?(?:[說問喊答講回叫吼罵嗆道]|[聲句])(?=[：:])`, "g");
    const apart = (raw) => { const s = raw.replace(SPOKE, (x) => x.replace(/(\S) +/g, "$1")), l = apart1(s); return l.length > 1 ? l : [raw]; };
    /* 「F019（小聲）說：你也好。」括號後面又接「說」的，換成「F019（小聲）：你也好。」；後面有引號的、寫「她」的，只把括號拿掉，照小說的讀法。「。（小聲）說：」前面沒有名字，是同一個人換語氣 */
    const NOTED = /(^[△▲]?\s*|[。！？!?…~～／/｜|；;」』”]\s*)([^：:（(，,、。！？!?…「『“」』”\s／/｜|；;△▲]{0,12}?)\s*[（(]([^（）()]*)[）)]\s*([^：:，,。！？!?…「『“（(\s]{0,8}?)(?:說道?|問道?|喊道?|回答道?|答道?|講|回道?|[大尖]?叫道?|吼道?|罵道?|嗆)\s*([：:，,])\s*/g;
    const unbox = (s, others) => s.replace(NOTED, (all, lead, name, hint, x, colon, at, str) => {
      const rest = str.slice(at + all.length), start = !at, word = all.slice(all.indexOf(hint) + hint.length + 1).trim();
      if (!rest || !hint.trim()) return all;
      if (!name) return start || !/[：:]/.test(colon) ? all : `${lead}（${[hint, x].filter(Boolean).join("，")}）`;
      if (kindOf(name) || HEAD.test(name) || !(start || whom(name) || others.includes(name) || PERSON.test(name))) return all;
      return /[△▲]/.test(lead) || /^[「『“"]/.test(rest) || /^[她他]/.test(name) || !/[：:]/.test(colon) ? `${lead}${name}${hint}${word}` : `${lead}${name}（${[hint, x].filter(Boolean).join("，")}）：`;
    });
    const apart1 = (s) => {
      const box = /^[（(]([^（）()]*)[）)][。.]?$/.exec(s); if (box && /[「『“].*[「『“]/.test(box[1])) { const l = apart(box[1]); return l.length > 1 ? l : [s]; }
      const lab = /^([^：:（(「『“"]{1,30}?)\s*(?:[（(][^）)]*[）)])?\s*[：:]\s*(.*)$/.exec(s), quotes = (s.match(/[「『“]|"[^"]*"/g) || []).length, clock = lab && /\d$/.test(lab[1]) && /^\d{2}(?!\d)/.test(lab[2]);
      if (quotes > 1 && (!lab || clock || /^[「『“"]/.test(lab[2]))) {
        const seg = segs(s.replace(/^[△▲]\s*/, "")), l = tellers(seg), rows = [""], start = new Map();
        l.forEach((x, k) => {
          const was = k && l[k - 1].who, now = x.who; if (!was || !now || same(was, now)) return;
          /* 中間那段，從後面這個人開始做事的那一小句切開。「F019走進來，F001抬頭：」先進來的那句留給前面 */
          const mid = seg[x.i - 1].q ? "" : seg[x.i - 1].t, hit = x.a ? doers(mid).filter((c) => same(c[1], now)).pop() : null;
          start.set(mid ? x.i - 1 : x.i, [mid ? (hit ? hit[0] : x.a ? 0 : mid.length) : 0, now]);
        });
        if (!start.size) return [s];
        seg.forEach((x, k) => { const [at, now] = start.get(k) || []; if (at === undefined) rows[rows.length - 1] += x.t; else { rows[rows.length - 1] += x.t.slice(0, at); rows.push(x.q || !now[0] ? x.t.slice(at) : x.t.slice(at).replace(/^([，,、\s]*)[他她](?!們)/, (y, z) => z + now[1])); } });      /* 「她說：」拆成自己一行，要寫清楚是誰 */
        return rows.map((x) => x.replace(/^[，,、\s]+|[，,、\s]+$/g, "")).filter(Boolean);
      }
      if (quotes || /^[△▲（(]/.test(s)) return [s];
      /* 「F001 你好。F019 你也好。」名字空一格就接話，後面又一個名字空一格 */
      if (!lab && opens(s)) { const l = [...s.matchAll(new RegExp(`(?<=[。！？!?…~～])\\s*(${byName})\\s+(?=\\S)`, "g"))].filter((m) => whom(m[1])).map((m) => m.index); if (l.length) return [0, ...l].map((x, k, all) => s.slice(x, all[k + 1]).trim()); }
      if (!lab || clock) return runs(s);
      const cut = [0];
      if (!clock && !kindOf(lab[1].trim()) && !HEAD.test(lab[1].trim())) {
        const l = [...s.matchAll(/(?<=[。！？!?…~～\s／/｜|；;）)])([^\s。！？!?…~～：:（）()，,、／/｜|；;]{1,12})\s*(?:[（(][^）)]*[）)])?\s*[：:]/g)].filter((m) => m.index > s.search(/[：:]/) && !kindOf(m[1]) && !HEAD.test(m[1]) && !/^第|^\d+$/.test(m[1]) && !(/\d$/.test(m[1]) && /^\d{2}(?!\d)/.test(s.slice(m.index + m[0].length)))), names = [lab[1].trim(), ...l.map((m) => m[1])], round = names.some((x, i) => names.indexOf(x) < i);      /* 有人講了兩次，整行就是一來一往的對話 */
        for (const m of l) { const y = /([^\s。！？!?…~～：:（()）／/｜|；;]{1,12})\s+$/.exec(s.slice(0, m.index)), own = y && whom(y[1]) && /[。！？!?…~～／/｜|；;）)]\s*$/.test(s.slice(0, y.index)); if (own || whom(m[1]) || others.includes(m[1]) || PERSON.test(m[1]) || (tag(m[1]) && doer(m[1], s.slice(0, m.index))) || (round && m[1].length < 7)) cut.push(y && whom(y[1]) ? y.index : m.index); }      /* 「F001 主播：」是同一個人的名字，不要從中間切開 */
      }
      return cut.length < 2 ? [s] : cut.map((x, k) => s.slice(x, cut[k + 1]).replace(/[，,、；;／/｜|\s]+$/, "").trim()).filter(Boolean);
    };
    const tale = (s) => {
      const seg = segs(s); if (!seg.some((x) => x.q)) return false;
      const who = (tellers(seg).find((x) => x.who) || {}).who; if (!who) return false;
      let buf = "", how = [], near = "";
      const flush = () => { if (buf) { speak(who[1], who[0], how.filter(Boolean).join("，"), buf, ""); how = []; } buf = ""; };
      /* 「F001抬起頭，小聲地說」去掉名字和「說」，剩下怎麼講 */
      const manner = (x) => { const c = x.split(/(?<=[，,、])/).map((y) => y.trim().replace(LEAD, "")), n = c.findIndex((y) => doer(y, near) || y.startsWith(who[1])); if (n >= 0) c.splice(0, n + 1, (doer(c[n], near) || ["", "", c[n].slice(who[1].length)])[2]); return c.join("").replace(/[（(]([^）)]*)[）)]/g, "，$1，").replace(SAYS, "").replace(ONCE, "").replace(/^[，,、\s]+|[，,、\s]+$/g, "").replace(/[，,]{2,}/g, "，").replace(/[地得]$/, ""); };
      seg.forEach((x, k) => {
        if (x.q) { buf += x.t.slice(1, -1); return; }
        const c = x.t.replace(/^[，,。、\s]+/, "").split(/(?<=[。！？!?])/).map((y) => y.trim()).filter(Boolean);
        c.forEach((y, n) => {
          const o = subject(y, near), left = o && o[2].replace(/[（(][^）)]*[）)]/g, "").trim();
          if (o && !left) { how.push(o[2].replace(/[（）()]/g, "").trim()); return; }      /* 「F001（小聲）「便當到了沒？」」：只有名字和語氣 */
          const led = n === c.length - 1 && !!seg[k + 1] && (/[，,：:]$/.test(y) || tag(y)), late = !n && k > 0 && tag(y);
          const other = led && !tag(y) && !/[：:]$/.test(y) && actor(y, true, near);
          if (other && !same(other, who)) { flush(); near += y; scenic(bare(y)); return; }      /* 「F001看著窗外，「……」F019說。」：看窗外的不是講話的那位 */
          if (led && !tag(y) && !/[：:]$/.test(y) && !actor(y, true, near) && upto(y.replace(LEAD, ""), true) < 0) { flush(); near += y; scenic(bare(y)); return; }      /* 「白天的攝影棚很安靜，「早。」F001說。」：講的是地方，不是她怎麼講 */
          if (led || late) {
            const [before, mine] = halves(y, near), h = manner(bare(mine)); near += y;
            if (late && !(led && /[：:]$/.test(y))) { how.push(h); if (before) { flush(); scenic(before); } return; }      /* 「……」F001小聲地說，「……」：前後兩句都是這樣講 */
            if (before || h) flush();                        /* 講到一半去關門，再小聲講下一句：前面那句不是小聲的 */
            scenic(before); how.push(h); return;
          }
          flush(); const z = y.replace(LEAD, ""), they = actor(y, false, near); near += y; scenic(they && /^[他她](?!們)/.test(z) ? they[1] + z.slice(1) : they || THING.test(z) || !VERB.test(z) ? z : who[1] + z);
        });
      });
      flush(); return true;
    };

    /* ----- 一行 ----- */
    const HOP = /^(?:鏡頭|畫面)?(?:切換?|跳|換|轉|拉|帶)[到至回]\s*(.+?)[。.]?$/;
    const one = (s, gap) => {
      /* 本來就照這裡寫的 */
      if (/^[△▲]/.test(s)) {
        const x = s.replace(/^[△▲]\s*/, "").replace(/^[（(](.*)[）)]$/, "$1"), r = restOf(x), to = HOP.exec(x);
        const told = /^([^：:「『“"]{1,30}?)\s*[：:]\s*\S/.exec(x);
        if (/[「『“]/.test(x) && tale(x)) return;                  /* 「△ F001拿起手機說：「喂？」」：話要唸出來，剩下的才是動作 */
        if (told && tag(told[1]) && !SIGN.test(told[1]) && !SILENT.test(told[1])) return one(x, gap);
        return r ? put(`（停 ${r} 秒）`) : to && lensy(to[1]) ? lens([to[1]]) : put(s);
      }
      const cam = /^(?:鏡頭|機位|鏡位)\s*[：:]\s*(.*)$/.exec(s), doer = cam && opens(cam[1]);
      if (cam) {
        if (doer && VERB.test(doer[2]) && !/^\s*的/.test(doer[2])) return act(cam[1]);      /* 「鏡頭：F001坐在主播台前」寫的是畫面 */
        const big = /^(?:大?特寫|E?CU|CLOSE[- ]?UP)(?=$|[，,。\s])/i.exec(cam[1]); return put(big ? s.replace(big[0], zoom(big[0], cam[1].slice(big[0].length) + ahead())) : s);      /* 「特寫」多半是臉，不要拿去對「桌面特寫」「手部特寫」 */
      }
      const box = /^[【\[〔［](?![:：])([^】\]〕］]+)[】\]〕］]\s*[：:]?\s*(.*)$/.exec(s);
      if (box) {
        const x = box[1].trim(), rest = box[2];
        if (/^(?:鏡頭|機位|鏡位)$/.test(x)) return rest && shot(rest);
        if (rest) return one(kindOf(x) || HEAD.test(x) || whom(x) ? `${x}：${rest}` : `（${x}）${rest}`, gap);
        return x.length > 15 || /[。！？!?，,：:]/.test(x) || opens(x) || VERB.test(x) || restOf(x) || NOISE.test(x) || TURN.test(x) || SHOT.test(x) || lensy(x) ? one(x, gap) : skip("標題", x);
      }
      if (!/^備註\s*[：:]/.test(s)) s = s.replace(BOX, "（$1）");
      if (/^(?:※|P\.?S\.?[\s.：:]|https?:)/i.test(s)) return hush(s);
      const nth = SHOT.exec(s), part = PART.exec(s), bare = s.replace(/^[（(](.*)[）)]$/, "$1").replace(/^[\s\-–—~～*=]+|[\s\-–—~～*=]+$/g, "");
      if (nth) open = false;
      if (nth) return shot(nth[1].replace(/^[：:，,。.、／/｜|\-–—\s]+/, ""));
      if (part) { said = false; const x = part[1].replace(STAMP, "").trim(); return !x ? undefined : /[。！？!?：:「]/.test(x) || VERB.test(x) ? one(x, true) : skip("標題", x); }
      if (TURN.test(bare)) { said = false; return skip("轉場", bare.replace(/[：:。.\s]+$/, "")); }
      if (/^(?:act|line|note|told)$/.test(kindOf(s))) { said = false; return; }      /* 只有「台詞」「畫面」兩個字，內容在下一行 */
      const alone = /^[（(]([^（）()]*)[）)][。.]?$/.exec(s);
      if (alone) {
        const x = alone[1].trim(), r = later(x), m = /^([^：:]{1,8}?)\s*[：:]\s*(.+)$/.exec(x);
        if (r || x === "安靜") return put(`（停 ${r || 2} 秒）`);
        if (kindOf(x) === "size") return lens([zoom(x, ahead())]);
        if ((m && kindOf(m[1])) || (/[「『“]/.test(x) && tale(x))) return m && kindOf(m[1]) ? one(x, gap) : undefined;
        return (NOISE.test(x) || /[笑哭叫喊泣]聲$/.test(x)) && !BREATH.test(x) && !opens(x) ? put("音效：" + x) : put(s);
      }
      /* 「（近景）F001看著稿子」「（OS）他怎麼還不回我」「（F001）各位觀眾」 */
      const front = /^[（(]([^（）()]{1,10})[）)]\s*[：:]?\s*(.+)$/.exec(s), fx = front && front[1].trim(), fk = front && kindOf(fx);
      if (fk === "size") return shot(fx + "，" + front[2]);
      if (fk === "mind" || fk === "told") { const w = fk === "mind" && whose(); return speak(w || "旁白", w ? whom(w) : null, w ? "OS" : "", front[2], ""); }
      if (front && whom(fx)) return talk(fx, "", front[2], "");
      s = s.replace(/^(?:BITE|SB|SOT)[\s：:]+(?=\S+[：:])/i, "");
      const m = /^([^：:（(「『“]{1,30}?)\s*(?:[（(]([^）)]*)[）)])?\s*[：:]\s*(.*)$/.exec(s), clock = m && /\d$/.test(m[1]) && /^\d{2}(?!\d)/.test(m[3]);
      if (/[「『“"]/.test(s) && !clock && !(m && kindOf(m[1].trim())) && !/^[^：:「『“"]{1,30}[：:]\s*[「『“"][^」』”"]*[」』”"]$/.test(s) && (!m || /^[「『“"]/.test(m[3])) && tale(s)) return;
      if (clock) return act(s);                             /* 「晚上 10:30，攝影棚裡只剩F001」 */
      if (m) {
        const [, a, hint = "", body] = m, label = a.trim(), kind = whom(label) ? "" : kindOf(label), w = /^(?:mind|line)$/.test(kind) ? whose() : "", from = /^(?:told|mind)$/.test(kind) && whom(hint.trim());
        if (HEAD.test(label)) return void add(s);
        if (kind === "note" || (kind && NONE.test(body))) { said = kind === "note" && said; if (!NONE.test(body)) hush(s); return; }
        if (kind === "aside") { said = false; return skip(label, body); }
        if (kind === "fx") return put("音效：" + (hint ? hint + "，" : "") + body);
        if (kind === "size") return shot([label, hint].filter(Boolean).join("，") + "，" + body);
        if (kind === "lens") return shot(body, true);
        if (from) return speak(hint.trim(), from, "OS", body, "");
        if (kind === "told") return speak("旁白", null, hint, body, label === "旁白" ? s : "");
        if (kind === "mind") return speak(w || "旁白", w ? whom(w) : null, [w && "OS", hint].filter(Boolean).join("，"), body, "");
        if (kind === "act") return one(/^[△▲（(]/.test(body) || (/^[^：:]{1,16}[：:]/.test(body) && opens(body)) ? body : "△ " + body, gap);
        if (kind === "line") return /^[^：:「」『』“”"，。]{1,16}[：:]/.test(body) ? one(body, gap) : w ? speak(w, whom(w), hint, body, "") : skip(LOST, unquote(body));
        if (SIGN.test(label) || SILENT.test(label)) return act(s);
        if (body && talk(label, hint, body, s)) return;
        if (label.length < 13) return put(s, !!body);
      }
      const to = HOP.exec(s), size = /^([^\s，,。]{2,8})\s*[，,\s]\s*(.+)$/.exec(s), word = s.replace(/[。.]$/, ""), rest = restOf(word), who = opens(s), bar = who && /^(?:\s*[|｜]|\s+[-–—]+\s)\s*(.+)$/.exec(who[2]), chat = who && /^\s+(\S.*)$/.exec(who[2]);
      if (rest) return put(`（停 ${rest} 秒）`);
      if (SOUND.test(word) && !opens(word) && !/[你妳我您咱他她]/.test(word)) return put("音效：" + word);
      if (to && lensy(to[1])) return lens([to[1]]);
      if (/^(?:鏡頭|機器)(?!前|外|旁|裡|後|上|的|都|沒)/.test(s) && s.length < 24) { const x = word.replace(/^(?:鏡頭|機器)\s*/, ""); said = false; const l = x.split(/[，,。]/).map((y) => y.trim()).filter(Boolean); return lensy(l[0].slice(0, 11)) ? lens(l, move(l[0])) : skip("運鏡", word); }
      if (kindOf(word) === "size") return lens([zoom(word, ahead())]);
      if (size && kindOf(size[1]) === "size") return shot(s);
      if (size && /^(?:aside|fx)$/.test(kindOf(size[1])) && /^\s/.test(s.slice(size[1].length))) return one(`${size[1]}：${size[2]}`, gap);
      const she = /^[他她](?!們)/.test(s) && uttered(s.slice(1)) && answer(subject(s), s, said && spelt && last ? [whom(last), last] : null, asked(out[out.length - 1]));
      const by = who || she || stranger(s) || (/^([^，,。！？!?]{2,8}?)(?=說|問|回答|回說|[大尖]?[喊叫吼])/.exec(s) || []).filter((x) => PERSON.test(x)).map((x) => [null, x, s.slice(x.length)])[0], tell = by && uttered(by[2]);
      if (tell) {      /* 「F001說謝謝，然後走了」：走了不用唸 */
        if (tell[0]) act(by[1] + tell[0]);
        const l = tell[2].split(/(?<=[，,。！？!?])/), n = l.findIndex((x, i) => i > 0 && ((/^\s*(?:然後|接著|隨後|隨即|就|便|又|再|並且?|說完|轉身|起身|一?邊)/.test(x) && VERB.test(x)) || (STAGE.test(x) && !/[你妳您我咱請快把先幫]/.test(l.slice(0, i + 1).join("")) && !/[吧啊嗎呢喔啦欸！!？?]\s*$/.test(x)))), rest = n > 0 ? l.slice(n).join("").replace(LEAD, "").replace(/^(?:就|便|又|再|並且?)/, "") : "";
        const ok = talk(`${by[1]}${tell[1]}說`, "", (n > 0 ? l.slice(0, n) : l).join("").replace(/[，,]$/, ""), ""); if (rest) act(by[1] + rest); return ok;
      }
      if (bar || (chat && speechy(chat[1]))) return talk(who[1], "", (bar || chat)[1], "");
      if (/^[「『“]/.test(s) && unquote(s) !== s) { said = false; return skip(LOST, unquote(s)); }
      const left = /[「『“]/.test(s) ? segs(s) : [];
      if (left.some((x) => x.q)) { for (const x of left) { if (x.q) skip(LOST, unquote(x.t)); else scenic(x.t.replace(/^[，,、。\s]+|[，,：:。.\s]+$/g, "")); } said = false; return; }      /* 「她走到門口，「吃飯了。」」：看不出她是誰，話列出來問，不要不見 */
      /* 台詞下面、開頭是某個人在做什麼的：是動作，不要接在台詞後面唸出來。整份沒用 △ 的，空一行才寫的也是動作 */
      const doing = said && !/[你妳我您咱][們]?|[？?]|[嗎吧呢啊喔啦]/.test(s) && (() => { const x = who ? who[2] : (others.filter((n) => s.startsWith(n)).map((n) => s.slice(n.length))[0] || (/^(?:兩人|兩個人|眾人|所有人|鏡頭|畫面)(.*)$/.exec(s) || [])[1]); return !!x && !/^[，,、。！!]/.test(x) && (/^的/.test(x) ? /響|震|亮|掉|倒|[開關]了/ : VERB).test(x.slice(0, 14)); })();
      return spoke && (!said || doing || (gap && !marked)) ? act(s) : put(s, said);
    };

    /* ----- 先把每一行前面的雜物拿掉：項目符號、編號、時間碼、粗體、表情符號 ----- */
    const marked = raw.some((x) => /^\s*[△▲]/.test(x)), times = raw.filter((x) => STAMP.test(x.trim())).length, rows = []; let gap = true;
    raw.forEach((x, row) => {
      let s = x.replace(/[\u200b-\u200f\u2060\ufeff]/g, "").replace(EMOJI, "").replace(/[︰﹕∶]/g, "：").trim(), head = false, dot = false;
      if (!s) { gap = true; return; }
      const strip = () => {
        if (!/[*#>`_＃＊]|[=＝~～]{2}|[-–—]{2}/.test(s)) return;
        s = s.replace(/^(?:>\s*)+/, "").replace(/^[#＃]{1,6}\s*/, () => { head = true; return ""; }).replace(/^＊\s+/, "").replace(/^([=＝*~～_]{2,}|[-–—]{2,})\s*([^=＝~～_].*?)\s*(?:[=＝*~～_]{2,}|[-–—]{2,})$/, (y, a, z) => (/[*]/.test(a) || (/[-–—]/.test(a) && !SCENE.test(z) && !SHOT.test(z)) ? y : ((head = true), z))).replace(/^\*\*([^*]+)\*\*$/, (y, z) => { head = head || /^[^：:]*$|[：:]$/.test(z) ? head || "bold" : head; return z; }).replace(/\*{2,3}|`+/g, "").replace(/^\*([^*]+)\*$|^_+([^_]+)_+$/, (y, a, b) => (/[：:（(「『“【\[]/.test(a || b) ? a || b : `（${a || b}）`));      /* 整行斜體是動作或聲音，不是台詞 */
        s = s.replace(/\*([^*\s][^*]{0,30}?)\*/g, (y, z, i, all) => (/[\p{L}\p{N}]$/u.test(all.slice(0, i)) && /^[\p{L}\p{N}]/u.test(all.slice(i + y.length)) ? z : `（${z}）`)).trim();      /* *嘆氣* 是動作，「今天*真的*好累」是加重 */
      };
      const rule = () => { if (!/^(?:\d{1,3}\s*[.．、)）]\s*)?[-–—=＝_*＊~～\s]{3,}$/.test(s)) return false; gap = true; rows.push({ s: "", gap, row, rule: true }); return true; };
      if (rule()) return; strip(); if (rule()) return;
      for (let k = 0; k < 2; k++) {
        s = s.replace(BULLET, () => { dot = true; return ""; }).replace(/^\[[ xX✓]?\]\s*/, "");
        const t = STAMP.exec(s), rest = t && s.slice(t[0].length);
        if (t && (times > 1 || /[-–—~～至到]/.test(t[0]) || /^[（(\[【]/.test(s) || /^[△▲]/.test(rest) || opens(rest))) s = rest;
        if (!k && /^[>#＃*]/.test(s)) strip();                      /* 「- ### 第二場」「> - **某某**：…」：剝掉一層，裡面還有一層 */
      }
      if (rule()) return;
      if (s) rows.push({ s, gap, row, head, dot });
      gap = false;
    });

    /* 「1：近景，F001坐著」「2：……」一路往下數、後面寫的是鏡頭或動作：是編號，拿掉。不然就是有人這樣叫角色，「找人演」那裡會問 */
    const nums = rows.map((r) => [r, /^(\d{1,3})\s*[：:]\s*(?!\d{2}(?!\d))(\S.*)$/.exec(r.s)]).filter((x) => x[1]);
    if (nums.every(([, m], i) => !i || +m[1] > +nums[i - 1][1][1]) && nums.some(([, m]) => { const o = opens(m[2]); return (o && VERB.test(o[2])) || /^[△▲]|^[^：:「]{1,12}[：:]/.test(m[2]) || lensy(m[2].split(/[，,。：:\s]/)[0]); })) nums.forEach(([r, m]) => { r.s = m[2]; });

    /* ----- 表格（分鏡表）：第一列寫每一欄是什麼，照欄位拆成一行一行 ----- */
    const cellsOf = (s) => (/^\|.*\|?$/.test(s) ? s.replace(/^\||\|$/g, "").split("|") : s.split("\t").length > 2 ? s.split("\t") : null);
    const COLS = [["", /^(?:#|no\.?|編號|序號?|鏡號|鏡頭號|鏡次|cut|shot|分鏡|鏡|時間碼?|秒數?|時長|長度|場次?|場景|地點)$/i], ["act", /描述|內容/], ["lens", /景別|機位|鏡位|鏡頭|運鏡|角度|拍法/], ["who", /^(?:角色|人物|誰|說話者|講者|演員)$/], ["how", /語氣|情緒|怎麼講/], ["say", /台詞|臺詞|對白|旁白|口白|對話/], ["fx", /音效|聲音/], ["aside", /字幕|字卡|文字|音樂|配樂|BGM|轉場|特效|道具|服裝|燈光/i], ["act", /畫面|動作|場面|表演|走位|劇情/]];
    let cols = null;
    for (const r of rows) {
      const c = !r.rule && cellsOf(r.s), l = c && c.map((x) => x.replace(/<br\s*\/?>/gi, "\n").trim());
      if (!l) { cols = null; flat.push(r); continue; }
      if (l.every((x) => /^[:\-–—\s]*$/.test(x))) continue;
      const names = l.map((x) => (COLS.find(([, re]) => re.test(x)) || ["?"])[0]), cell = (s) => s.split("\n").map((x) => x.trim()).filter(Boolean).forEach((x) => flat.push({ s: x, gap: true, row: r.row }));
      if (!cols && names.filter((x) => x !== "?").length >= Math.max(2, l.length / 2)) { cols = names.map((k, i) => [k, l[i]]); continue; }
      if (!cols) { const w = l.findIndex((x) => whom(x)); if (w >= 0 && l[w + 1]) cell(`${l[w]}：${l[w + 1]}`); l.forEach((x, i) => { if (!(w >= 0 && (i === w || i === w + 1)) && !NONE.test(x) && !/^[\d.:：\s\-–—秒s]+$/i.test(x)) cell(x); }); continue; }
      const got = (k) => l.filter((x, i) => (cols[i] || [])[0] === k && !NONE.test(x)), look = got("lens").join("，"), who = got("who")[0] || "", how = got("how").join("，"), acts = got("act");
      if (look) flat.push({ s: look, gap: true, row: r.row, lens: true });
      acts.forEach((x) => cell(x.split("\n").map((y) => (/^[△▲]|[：:]/.test(y) ? y : "△ " + y)).join("\n"))); got("fx").forEach((x) => cell("音效：" + x));
      l.forEach((x, i) => { const [k, name] = cols[i] || ["?", ""]; if (/^(?:aside|\?)$/.test(k) && !NONE.test(x)) cell(k === "?" ? `備註：${name && kindOf(name) !== "note" ? name + "：" : ""}${x.replace(/\n/g, " ")}` : `${name}：${x}`); });
      const own = who || (acts.map((y) => opens(y.replace(/^[△▲]\s*/, ""))).find(Boolean) || [])[1], told = cols.some((y) => /旁白|口白/.test(y[1])) && !cols.some((y) => /台詞|臺詞|對白|對話/.test(y[1]));
      for (const x of got("say").flatMap((y) => y.split("\n"))) cell(/^[^：:「」，。]{1,16}[：:]/.test(x) ? x : own && !told ? `${own}${how ? `（${how}）` : ""}：${x}` : `${told ? "旁白" : "台詞"}：${x}`);
    }

    /* ----- 一行一行讀 ----- */
    /* 劇本裡別的地方講過話、選角板上沒有的人（助理、導播）：看到「助理衝進來」就知道是在講他 */
    for (const r of flat) if (r.s) r.s = unbox(r.s, []);
    /* 小說的寫法名字後面沒有冒號：有引號的那幾行，哪一小句的開頭是「名字＋動作」「名字＋說」就記下來是個人。姓氏開頭的、英文名字一次就算，其他的要看到兩次 */
    const folk = new Map(), story = flat.map((r) => r.s || "").join("\n"), told = (x) => story.split(x).length - 1;
    /* 一小句的開頭是不是人名：英文名字、「許經理」「阿哲」這種叫法、常見的姓加一兩個字（第三個字像動作的，要整份都這樣寫才算名字） */
    const nameAt = (y) => {
      const en = /^[A-Z][A-Za-z]{1,11}(?![A-Za-z])/.exec(y); if (en) return en[0];
      if (NOBODY.test(y)) return "";
      for (let n = 2; n < (SURNAME.test(y[0]) ? 6 : 9) && n <= y.length; n++) if (PERSON.test(y.slice(0, n)) && upto(y.slice(0, n)) < 1) { while (n < y.length && PERSON.test(y.slice(0, n + 1))) n++; return upto(y.slice(0, n)) === 0 ? "" : y.slice(0, n); }
      const a = y.slice(0, 2), b = y.slice(0, 3); return !SURNAME.test(y[0]) || !/^[\u4e00-\u9fff]{2}/.test(y) ? "" : /^[\u4e00-\u9fff]{3}$/.test(b) && (!MOVES.test(b[2]) || (told(b) > 1 && told(b) === told(a))) ? b : MOVES.test(a[1]) && told(a) < 2 ? "" : a;
    };
    if (/[「『“]/.test(story)) for (const r of flat) if (r.s && (/^[^：:「『“]{1,12}(?:說|[，,][^：:「『“]*)[：:]/.test(r.s) || !/^[^：:「『“]{1,12}[：:]/.test(r.s))) for (const [, y] of clauses(r.s.replace(/[「『“][^」』”]*[」』”]?/g, "。"))) {
      const x = (y || "").replace(SAYS, ""), spoke = x !== y || SHOUT.test(x); if (!x || opens(x)) continue;
      const sure = nameAt(x), k = sure ? sure.length : upto(x.replace(/[和跟與](?=.)/g, "把"), true), n = sure || plainly(k < 0 ? (spoke ? x : "") : x.slice(0, k));
      if (!sure && (!/^[\u4e00-\u9fff]{2,4}$/.test(n) || /的|[地得]$/.test(n) || NOBODY.test(n))) continue;
      if (NAMELESS.test(n) || SIGN.test(n) || THING.test(n) || kindOf(n) || HEAD.test(n)) continue;
      folk.set(n, (folk.get(n) || 0) + (sure || (ALIVE.test(x.slice(n.length) || y.slice(n.length)) && told(n) > 1) ? 2 : 1));
    }
    const others = [...new Set(flat.map((r) => { const z = (/^([^：:（(「，。\s]{2,10})\s*(?:[（(][^）)]*[）)])?\s*[：:]\s*\S/.exec(r.s) || [])[1] || "", x = z.replace(SAYS, ""), sure = /[「『“]/.test(r.s) && x && !opens(x) ? nameAt(x) : "", k = sure && MOVES.test(x[sure.length] || "") ? sure.length : upto(x, tag(z)); return k < 0 ? x : plainly(x.slice(0, k)); }).filter((x) => x.length > 1 && !kindOf(x) && !HEAD.test(x) && !opens(x) && !NAMELESS.test(x) && !/^\d+$/.test(x)).concat([...folk].filter(([, v]) => v > 1).map(([n]) => n), "有人", "工作人員", "助理", "導播", "攝影師", "手機", "電話", "螢幕"))].filter((x, i, l) => !l.some((n) => n !== x && x.startsWith(n) && MOVES.test(x[n.length])));
    const wrapped = (r) => /^[（(][^（）()]*[）)]$/.test(r.s), plain = (r) => r && r.s && !r.gap && !r.head && !/^[△▲【\[]/.test(r.s) && !wrapped(r) && !whom(r.s) && !/^[^：:「」，。]{1,16}[：:]/.test(r.s);
    /* 「22:31 F019 你在哪」：名字空一格就接話的那種。整份都這樣寫才算，不然「F001 坐在主播台」是動作 */
    const bold = (x) => /^[你妳我您欸誒喂嘿蛤]|[？?！!]$|[嗎吧呢啊喔啦欸耶]$|什麼|怎麼/.test(x), after = flat.map((r) => (/[：:]/.test(r.s) ? null : /^\s+(\S.*)$/.exec((opens(r.s) || [])[2] || ""))).filter(Boolean).map((x) => x[1]), chatty = after.length > 2 && after.filter(bold).length * 2 >= after.length;
    const speechy = (x) => /^[你妳我您欸誒喂嘿蛤]/.test(x) || (!VERB.test(x.slice(0, 6)) && (chatty || bold(x)));
    const tail = [], polite = (r, last) => { if (r && !r.done && CHAT.test(r.s)) { r.done = true; if (last) tail.unshift(r.s); else skip("說明", r.s); } }, solid = flat.filter((r) => r.s);
    for (let k = 0; k < solid.length && k < 3 && (CHAT.test(solid[k].s) || solid[k].head); k++) polite(solid[k]);
    for (let k = solid.length - 1; k > 0 && solid[k].gap && CHAT.test(solid[k].s); k--) polite(solid[k], true);
    /* 編劇軟體：名字自己一行、下面才是台詞。整份這樣寫過，選角板上沒有的名字也認 */
    const column = flat.some((r, k) => r.s && r.gap && r.s.length < 9 && whom(r.s.replace(/\s*[（(].*$/, "")) && flat[k + 1] && !flat[k + 1].gap && flat[k + 1].s);
    const nth = (x) => { const m = SCENE.exec(x); return m ? x.slice(0, x.length - m[1].length).replace(/[\s：:，,。.、／/｜|\-–—]/g, "") : ""; };
    let block = "", notes = 0;                              /* 「登場人物：」下面一條一條的介紹，不是台詞 */
    for (at = 0; at < flat.length; at++) {
      if (flat[at].s && !flat[at].one) flat[at].s = unbox(flat[at].s, others);
      const l = flat[at].s && !flat[at].one ? apart(flat[at].s) : []; if (l.length > 1) flat.splice(at, 1, ...l.map((s, i) => ({ ...flat[at], s, gap: flat[at].gap || i > 0, one: true })));
      const r = flat[at], s = r.s; top = !!r.head;
      if (r.done) continue;
      if (r.rule) { block = ""; continue; }
      const inside = s.replace(/^[【\[〔［]([^】\]〕］]+)[】\]〕］]\s*[：:]?\s*/, "$1 ").trim(), title = !/^[（(]/.test(s) && (SCENE.exec(inside) || (PLACE.test(inside) && !opens(inside) && !VERB.test(inside) && [inside, inside]));
      if (title) {
        const rest = title[1].replace(STAMP, "").trim(), body = opens(rest) || (/。$/.test(rest) && VERB.test(rest));
        scenes.push({ say: body ? "" : rest, head: body ? inside.slice(0, inside.length - title[1].length).replace(/[\s：:，,。.、／/｜|\-–—]+$/, "") : inside, no: nth(inside) }); keep(scenes[scenes.length - 1]); block = ""; fresh = true; said = open = false; if (body) one(rest, true); continue;
      }
      const spot = /^(?:[【\[]\s*(?=(?:場景|地點|時間|場次)\s*[】\]]))?(場景|地點|景|時間|時|場次|日|夜|內|外)\s*(?:[】\]]\s*[：:]?|[：:])\s*(.*)$/.exec(s);
      if (spot) {
        block = ""; said = open = false; const now = scenes[scenes.length - 1];
        if (fresh && now && !(now.no && nth(spot[2]) && nth(spot[2]) !== now.no)) { if (!now.say.includes(spot[2])) { now.say = [now.say, spot[2]].filter(Boolean).join(" "); now.head = [now.head, spot[2]].filter(Boolean).join(" "); } } else if (/場景|地點|^景/.test(spot[1])) { scenes.push({ say: spot[2], head: spot[2], no: nth(spot[2]) }); keep(scenes[scenes.length - 1]); fresh = true; } else keep(s);
        continue;
      }
      const word = s.replace(/\s*[：:]$/, ""), kind = kindOf(word);
      const plate = r.head && !kind && !whom(s) && !SHOT.test(s) && !PART.test(s) && !/[：:].|[。！？!?]$/.test(s) && (r.head !== "bold" || !(wrapped(r) || TURN.test(s) || NOISE.test(s) || VERB.test(s) || lensy(s) || opens(s)));
      if (plate) { block = ""; if (!/^.{0,4}(?:劇本|分鏡|正文|腳本).{0,3}$/.test(s)) skip("標題", s); continue; }
      if (kind === "note" && (r.head || word !== s || CAST.test(word))) { block = r.head ? "head" : "list"; notes = 0; keep("備註：" + word); continue; }
      if (block) {
        const end = /^[△▲]|^(?:鏡頭|機位|鏡位)\s*[：:]/.test(s) || SHOT.test(s) || (!r.dot && !BIO.test(s) && ((r.gap && notes) || (block === "list" && /[。！？!?」…]$/.test(s))));
        if (!end) { notes++; skip("介紹", s); continue; }
        block = "";
      }
      if (!out.length && /^[^：:]{1,12}[：:]/.test(s) && opens(s) && BIO.test(s) && !/[。！？!?…」]$|[我你妳您]/.test(s)) { skip("介紹", s); continue; }
      if (r.lens) { shot(s); continue; }
      const solo = /^([^：:（(，。！？!?「]{1,16}?)\s*(?:[（(]([^）)]*)[）)])?\s*[：:]?$/.exec(s), mind = solo && opens(solo[1]);
      if (solo && (whom(solo[1]) || (mind && /^\s*(?:OS|O\.S\.?|VO|V\.O\.?)$/i.test(mind[2])) || (column && r.gap && solo[1].length < 7 && !kindOf(solo[1]) && !VERB.test(solo[1]) && !TURN.test(s) && !restOf(s)))) {
        let n = at + 1, hint = solo[2] || "", body = "";
        if (flat[n] && !flat[n].gap && wrapped(flat[n])) hint = [hint, flat[n++].s.slice(1, -1)].filter(Boolean).join("，");
        while (plain(flat[n]) || (body && flat[n] && !flat[n].gap && wrapped(flat[n]) && plain(flat[n + 1]))) body += flat[n++].s;
        if (body) { one(`${solo[1].trim()}${hint ? `（${hint}）` : ""}：${body}`, true); at = n - 1; continue; }
      }
      one(s, r.gap);
    }
    tail.forEach((x) => skip("說明", x));
    const trim = (x) => x.replace(/^[\s：:，,／/\-–—|｜]+|[\s：:，,／/\-–—|｜]+$/g, "");
    /* 標題底下什麼都沒有，就不算一場：同一場寫了兩行標題的併起來，最前面列的大綱收成備註 */
    const heads = side.filter((x) => typeof x[1] !== "string"), full = heads.map((x, k) => out.slice(x[0], heads[k + 1] ? heads[k + 1][0] : out.length).some((y) => y && !/^(?:場景|時間|地點|人物|備註|場次)：/.test(y))), core = (x) => x.replace(WHERE, "");
    const spoken = (x) => /^(?!(?:鏡頭|音效|備註|場景|旁白|口白|畫外音)[：（])[^：:△（「]{1,24}(?:（[^）]*）)?：./.test(x), ahead1 = heads.length > 0 && out.slice(0, heads[0][0]).some(spoken);      /* 第一個標題前面就有人講話了 */
    if (ahead1 || full.some(Boolean)) heads.forEach((x, k) => {
      if (full[k]) return;
      const a = x[1], b = heads[k + 1] && heads[k + 1][1], join = (p, q) => (q.includes(p) ? q : p.includes(q) ? p : `${p} ${q}`), near = b && (core(b.say).includes(core(a.say)) || core(a.say).includes(core(b.say)));
      scenes.splice(scenes.indexOf(a), 1);
      if (b && ((a.no && !b.no) || (near && (!a.no || a.no === b.no)))) { b.say = join(trim(a.say), trim(b.say)); b.head = join(trim(a.head), trim(b.head)); b.no = b.no || a.no; x[1] = ""; } else { x[1] = `備註：${trim(a.head)}`; aside.push({ kind: "標題", text: trim(a.head) }); }
    });
    /* 那是沒寫標題的一場：先寫了一場，後面才接「第二場：更衣室」。只有旁白、說明的不算 */
    if (ahead1 && scenes.length) scenes.unshift({ say: "", head: "", no: "" });
    const parts = [[]];
    for (let k = 0, i = 0; k <= out.length; k++) {
      for (; i < side.length && side[i][0] <= k; i++) { const x = side[i][1]; if (typeof x === "string") { if (x) parts[parts.length - 1].push(x); } else { if (x !== scenes[0]) parts.push([]); parts[parts.length - 1].push(`場景：${trim(x.head)}`); } }      /* 第一場抬頭前面的說明，跟第一場放在一起 */
      if (k < out.length) parts[parts.length - 1].push(out[k], ...(/^[^：:△]{1,24}：$/.test(out[k]) || whom(out[k]) ? [""] : []));      /* 只有名字、還沒寫台詞的，後面空一行，不要把下一段當成他講的 */
    }
    return { text: out.join("\n"), from, aside, scenes: scenes.map((x) => trim(x.say)), parts: parts.map((l) => l.join("\n")) };
  };
  /* 寫戲那頁打一個字，同一份要問好幾次：算過的先記著 */
  const kept = new Map();
  /* 引號裡還有引號（「這就是你說的「專業」？」）：讀的時候裡面那層先收起來，不要從中間切開，讀完放回去 */
  const nest = (text) => String(text).replace(/^.*「[^」\n]*[「『].*$/gm, (s) => { let d = 0, bad = false; const x = [...s].map((c) => (/[「『]/.test(c) ? (d++ ? (c === "「" ? "\ue000" : "\ue002") : c) : /[」』]/.test(c) ? (--d > 0 ? (c === "」" ? "\ue001" : "\ue003") : ((bad = bad || d < 0), c)) : c)).join(""); return d || bad ? s : x; });
  const back = (x) => (typeof x === "string" ? x.replace(/[\ue000-\ue003]/g, (c) => "「」『』"[c.charCodeAt(0) - 0xe000]) : Array.isArray(x) ? x.map(back) : x && typeof x === "object" ? Object.fromEntries(Object.entries(x).map(([k, v]) => [k, back(v)])) : x);
  const unnest = (x) => (/[\ue000-\ue003]/.test(x.text + JSON.stringify([x.aside, x.parts])) ? back(x) : x);
  SD.tidy = (text, people = [], cams = []) => {
    const key = [text || "", ...people.map((p) => [p.id, p.name, p.alias, p.sex].join()), "", ...cams.map((c) => c.id + c.name)].join("\u0001");
    if (!kept.has(key)) { if (kept.size > 7) kept.clear(); kept.set(key, unnest(tidy(nest(plainCode(text)), people, cams))); }
    return kept.get(key);
  };

  /* 找人演的清單：「1號」「十九號」「女一」「3」同號的排最前面，少滑一點。選誰還是他選 */
  SD.likely = (name, people) => {
    const m = /^([男女])?(?:主?角)?([\d０-９]{1,3}|[一二三四五六七八九十]{1,3})號?([男女])?生?$/.exec(name), n = m ? numeral(m[2]) : 0, sex = m && { 男: "M", 女: "F" }[m[1] || m[3]];
    const hit = (p) => n > 0 && +SD.codeOf(p.name).slice(1) === n && (!sex || (p.sex || "F") === sex);
    return [...people.filter(hit), ...people.filter((p) => !hit(p))];
  };
  /* 「小美」找 F001 來演：冒號前面、動作、括號裡的名字換掉。講出口的話不動，別人還是叫她小美。
     others 是劇本裡別的名字：換「助理」的時候，「助理導播」不要跟著變 */
  const squeeze = (x) => x.replace(/\s+/g, "");
  SD.castAs = (text, name, to, others = []) => {
    const esc = (x) => x.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), front = /^[\d０-９]/.test(name) ? "(?<![\\d０-９])" : "", back = /號$/.test(name) ? "(?!窗|櫃|月台|出口|線|車|房|機|桌|門|樓|店|棚|球|倉|電梯|床|包廂|隧道)" : "", re = new RegExp([...others.filter((x) => x !== name && x.includes(name)).map(esc), front + (NICK.test(name) && !name.replace(NICK, "") ? [...name.replace(/\s+/g, "")].map(esc).join("\\s*") : esc(name)) + back].join("|"), "g");
    if (/^[\d０-９]+$/.test(name)) return String(text || "").replace(new RegExp(`^([\\s*#>•·\\-]*)${name}(?=\\s*(?:[（(][^）)]*[）)])?[\\s*]*[：:](?!\\d{2}(?!\\d)))`, "gm"), (x, a) => a + to);
    const swap = (s) => s.split(/([「『“][^」』”]*[」』”])/).map((x, i) => (i % 2 ? x : x.replace(re, (y) => (squeeze(y) === squeeze(name) ? to : y)))).join("");
    const long = name.length > 1, row = (s) => {      /* 只有一個字的（媽、爸）只換冒號前面，不然「媽媽」會變成怪字 */
      const m = /^([^：:「『“]{0,40}[^\d\s：:「『“]\s*[：:])(.*)$/.exec(s); if (!m) return long ? swap(s) : s;
      const label = m[1].replace(/[（(].*$|[\s*#>•·\-【】[\]：:]/g, ""), kind = kindOf(label), shown = /^[△▲]/.test(label) || /^(?:鏡頭|機位|鏡位)$/.test(label) || label === "人物" || /^(?:act|size|lens|fx|note)$/.test(kind) || (kind === "line" && /^[^：:「『“]{1,20}[：:]/.test(m[2]));
      return (long || !shown ? swap(m[1]) : m[1]) + (shown ? row(m[2]) : m[2].split(/([（(][^）)]*[）)])/).map((x, i) => (i % 2 && long ? swap(x) : x)).join(""));
    };
    return String(text || "").split("\n").map(row).join("\n");
  };
  /* 副導補過的那份裡沒有備註和場景抬頭：照原本的位置放回去，接在原本前面那一句的後面。沒寫是誰講的那句，它有補上名字就不用放回去 */
  SD.keepNotes = (old, now) => {
    const rows = String(now || "").split("\n"), key = (x) => x.replace(/^[^：:（(△▲]{1,12}?\s*(?:[（(][^）)]*[）)])?\s*[：:]|[（(][^）)]*[）)]/g, "").replace(/[^\u3400-\u9fffA-Za-z0-9]/g, "");
    let at = 0;
    for (const x of String(old || "").split("\n")) {
      if (/^\s*(?:備註|場景)\s*[：:]/.test(x) || (/^\s*[「『][^「」『』]+[」』]\s*$/.test(x) && !rows.some((y) => key(y) === key(x)))) { if (!rows.includes(x)) rows.splice(at, 0, x); at = rows.indexOf(x) + 1; continue; }
      const k = key(x), i = k ? rows.findIndex((y, n) => n >= at && key(y) === k) : -1; if (i >= 0) at = i + 1;
    }
    return rows.join("\n");
  };
  /* 劇本寫的機位這個場景沒有（特寫、鳥瞰），改用 name 那個：只動講鏡頭的那一行。那一行還寫了別的（鏡頭 1（近景）：F001坐在…），就換成整理過的那份再改 */
  SD.lensAs = (text, bad, name, people = [], cams = []) => {
    const old = String(text || ""), t = SD.tidy(old, people, cams), rows = old.split(/\r?\n/), swap = (x) => { const m = /^鏡頭：(.+)$/.exec(x); return m && lensOf(m[1].trim(), cams).bad === bad ? "鏡頭：" + m[1].replace(bad, () => name) : x; };
    const hit = t.text.split("\n").map((x, i) => [swap(x), x, t.from[i]]).filter(([now, was]) => now !== was);
    if (!hit.every(([, , i]) => i >= 0 && t.from.filter((x) => x === i).length === 1)) return t.parts.join("\n\n").split("\n").map(swap).join("\n");
    for (const [now, , i] of hit) rows[i] = now;
    return rows.join("\n");
  };

  SD.parseScript = (text, people = [], cams = []) => {
    const out = [], rows = SD.tidy(text, people, cams).text.split("\n").map((x) => x.trim()).filter(Boolean), call = callsIn(people), mend = (x) => snug(call(x));
    for (const s of rows) {
      const lens = /^[△▲]?\s*(?:鏡頭|機位|鏡位)\s*[：:]\s*(.+)$/.exec(s), noise = /^音效\s*[：:]\s*(.+)$/.exec(s);
      if (lens) { const { keep, ...it } = lensOf(lens[1], cams); out.push({ ...it, ...(keep ? { cam: (out.filter((x) => x.type === "cam").pop() || {}).cam || "" } : {}), note: call(it.note) }); continue; }
      if (noise) { out.push({ type: "line", kind: "fx", who: "", name: "", how: "chat", face: "", text: noise[1].replace(/[。.]$/, "") }); continue; }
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
      if (m && !HEAD.test(m[1].trim())) {
        const p = whoIs(m[1].trim(), people), who = p ? p.id : "", name = nameFor(p, NICK.test(m[1].trim()) && !m[1].trim().replace(NICK, "") ? squeeze(m[1]) : m[1].trim()), hint = [!p && /^(?:旁白|口白|畫外音)$/.test(m[1].trim()) && "旁白", m[2]].filter(Boolean).join("，");
        const to = (x) => toward(mend(x), people, who), act1 = (x) => deed(x) || (!!to(x) && deed(to(x)[1]));
        const say = (body, inner, first, late = []) => {
          /* 走動的那幾個字不拿來看方向：「走到她旁邊」不是轉頭看旁邊 */
          const all = told + inner, mine = first ? all : inner, b = mine.match(BREATH), l = bits(all), them = l.map(to).filter(Boolean).pop(), who2 = them ? (them[0] ? them[0].id : them[2]) : (!people.some((q) => q.id !== who && q.name && body.includes(q.name)) && bits(mine).map((x) => atWhom(mend(x), people, who)).filter(Boolean).map((q) => q.id).pop()) || "", face = faceOf(l.filter((x) => !STEP.test(x) && !to(x)).join("，")) || (them ? "mate" : ""), away = /^off[lr]/.test(face), does = MUTE.test(body) && !away ? [] : bits(mine).filter((x) => (away ? STEP : { test: act1 }).test(x) && !pauseOf(x));
          const act = does.length > 0 && { type: "act", text: mend(name + does.join("，")), by: who || name };
          if (act && !away) out.push(act);
          if (b) out.push({ type: "line", kind: "breath", who, name, how: "chat", face, text: { 嘆: "嘆氣", 咳: "咳嗽" }[b[0]] || b[0] });
          if (MUTE.test(body)) { if (!b) out.push(mute(name, all)); }
          else if (body) {
            const plain = bits(all.replace(/停(頓|了|個)?\s*[\d.半一兩二三四五六七八九十]+\s*秒/g, "，")).map((x) => (to(x) && !deed(x) ? (deed(to(x)[1]) || !to(x)[1].replace(FILL, "") ? "" : to(x)[1]) : whoIs(call(x), people, true) || PERSON.test(x) || NICK.test(x) && !x.replace(NICK, "") ? "" : x)).filter(Boolean).join("，"), near = howOf(inner, ""), over = howOf(plain, "chat"), how = over === "anchor" && near ? near : over, mood = moodOf(plain, how);      /* 前面寫播報、這裡寫小聲：聽最近的 */
            out.push({ type: "line", kind: "say", who, name, how, ...(mood ? { mood } : {}), face, ...(who2 && (!face || face === "mate") ? { to: who2 } : {}), text: body, ...(first && OVER.test(all) ? { over: true } : {}) });
          }
          else if (first && !act && !b) { const l = bits(inner).filter((x) => !pauseOf(x) && (!howOf(x, "") || /笑|哭|淚|臉紅|發抖|顫抖/.test(x))); if (l.length) out.push({ type: "act", text: mend(name + l.join("，")), by: who || name }); }      /* 「F001：（笑）」：沒講話，就是笑一下 */
          if (act && away) out.push(act);                /* 「畫面外左邊，走進畫面」：先聽到聲音，人才進來 */
          if (late.length) out.push({ type: "act", text: mend(name + late.join("，")), by: who || name });
        };
        /* 括號裡的不唸。台詞中間寫了（停 1 秒）就真的停在那裡，前後變成同一個人的兩句；講到一半換語氣也是：「北部有雨。（小聲）等一下，那是什麼？（播報）抱歉」 */
        let body = "", inner = "", first = true, told = hint;
        const bit = m[3].split(/([（(][^）)]*[）)])/), voiced = (x) => /[\p{L}\p{N}]/u.test(x), late = [];
        const next = (note) => { say(body.trim(), inner, first); told = carry([told, inner].filter((x) => x.trim()).join("，"), note, bits(note).some(to)); body = ""; inner = " " + note; first = false; };
        if (pauseOf(hint)) out.push({ type: "wait", sec: pauseOf(hint) });
        bit.forEach((x, i) => {
          const note = (/^[（(]([^）)]*)[）)]$/.exec(x) || [])[1], more = bit.slice(i + 1).some((y) => !/^[（(]/.test(y) && voiced(y));
          if (note === undefined) { body += x; return; }
          if (pauseOf(note)) { next(note); out.push({ type: "wait", sec: pauseOf(note) }); return; }
          if (more && voiced(body) && turns(note, body, howOf(told + inner, ""), bits(note).some(to))) { next(note); return; }
          /* 「我先走了。（轉身離開）」：講完才走。「（衝進來）」要先進來才講得到話，「（指著稿子）」是邊講邊指 */
          const done = more || !voiced(body) ? [] : bits(note).filter((y) => act1(y) && !COMES.test(y) && !/著|^一?邊/.test(y)); late.push(...done);
          inner += " " + bits(note).filter((y) => !done.includes(y)).join("，");
        });
        say(body.trim(), inner, first, late);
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
     同一句後面跟著的幾乎是一起做的。拍桌、打巴掌、摔東西（HIT）常常是整場最重的一下，接在後面也要完整的 0.8 秒；「拍在桌上」有個「在」，不是擺著的樣子。talk：後面馬上有人講話，邊做邊講。照字數算會讓「林主播在主播位，雙手撐著桌子」空等三秒 */
  const WALK = /[衝跑走闖追逃][進出到過回向近上開入離來掉]|往.{1,8}[衝跑走]|[站坐]起[來身]|坐下|離開|進來|出去/, HOLD = /著|正[在要準]|[還仍]在|繼續|一直|手[^，]{0,3}在|有(?!人)|擋[住到掉]/;
  const HIT = /(?<![光燈影線雨風浪][^，,]{0,4})(拍|打|捶|搥|摔|砸|丟|扔|甩|撞|踢|踹|潑)在|巴掌|耳光|(拍|捶|搥|踢|踹)(了|一下|向)?[^，,]{0,2}(桌|門|牆)/;
  const secOf = SD.secOf = (text) => {
    let t = 0;
    for (const c of text.split(/[，,；;。、]/)) if (c.trim()) t += WALK.test(c) ? (t ? 1.2 : 1.6) : HIT.test(c) ? 0.8 : HOLD.test(c) || (/在/.test(c) && !/把|將|停在/.test(c)) ? 0 : t ? 0.4 : 0.8;
    return r2(t);
  };
  const actSec = (text, talk) => {
    const t = secOf(text);
    return r2(talk ? Math.min(3.2, Math.max(0.5, t)) : Math.min(4.5, Math.max(1.2, t)));
  };

  /* 照劇本順序排時間。回傳 { lines, acts, cams, total }。cams 是從第幾秒開始換成哪個機位。
     heard(這一句, 第幾句)：聲音已經有了，回傳 { dur, audio, src }，就照真的長度排；沒有的照語速估。號碼 id 也可以一起給 */
  SD.layout = (items, heard = () => null) => {
    const lines = [], acts = [], cams = [], said = [];     /* said：每一句在劇本裡寫的是誰的名字 */
    let t = 0.5, end = 0;                                /* end：前一件事做完的時間。換機位剪在中間的空檔 */
    items.forEach((it, i) => {
      if (it.type === "cam") { cams.push({ at: i ? r2((end + t) / 2) : 0, cam: it.cam, move: it.move, note: it.note, bad: it.bad }); return; }
      if (it.type === "wait") { t += it.sec; end = t; return; }
      if (it.type === "act") {
        const next = items.slice(i + 1).find((x) => x.kind !== "fx"), sec = actSec(it.text, next && next.type === "line");
        acts.push({ at: r2(t), dur: sec, text: it.text });
        t += sec; end = t;
        return;
      }
      const was = items.slice(0, i).filter((x) => x.kind !== "fx").pop(), prev = was && was.type === "line" && lines.filter((l) => l.kind !== "fx").pop();
      if (it.over && prev) t = Math.max(prev.at + 0.4, prev.at + prev.dur - 0.35);      /* 搶話：前一句的尾巴還沒講完 */
      said.push(it.name);
      const l = { id: "L" + String((lines.length + 1) * 10).padStart(3, "0"), kind: it.kind, who: it.who, name: it.who ? "" : it.name, text: it.text, how: it.how, ...(it.mood ? { mood: it.mood } : {}), face: it.face, ...(it.to && it.face === "mate" ? { to: it.to } : {}), at: r2(t), dur: SD.lineSec(it), src: "est", audio: null, ...(it.lead ? { lead: it.lead } : {}) };
      lines.push(Object.assign(l, heard(l, lines.length)));
      if (it.kind === "fx") return;                      /* 音效跟後面那件事一起響，不另外佔時間。位置在「聽聲音」拖 */
      end = t + l.dur;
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
     排不出來的不會自己換成別的，記在 hall.odd：bad 是找不到的機位，mark 是走到這個機位拍不到的地方。
     heard：配好音之後再排一次，照真的聲音切（跟 SD.layout 同一個）。 */
  SD.buildScene = (scene, people, used = [], hall = null, heard) => {
    const plan = SD.layout(SD.parseScript(scene.script, people, (hall || {}).cams), heard);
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
      const act = chain(plan.acts.filter((x) => { const m = x.at + x.dur / 2; return m >= a && m < b; }).map((x) => x.text));
      const who = [...new Set(SD.linesIn(plan.lines, a, b).filter((l) => l.who && !/^off[lr]/.test(l.face)).map((l) => l.who))], v = at(a), was = i && at(spans[i - 1][0]);
      return SD.newCut(id(), a, b, { act, who, link: i && (v || {}).cam === (was || {}).cam ? "still" : "none", ...(v ? { cam: v.cam, move: v.move || "still", note: v.note } : {}) });
    });
    if (hall) {
      hall.odd = shots.filter((x) => x.bad).map((x) => ({ cut: (scene.cuts.find((c) => c.out > x.at + 0.1) || {}).id, bad: x.bad }));
      const nth = (x) => scene.cuts.findIndex((c) => c.id === x.cut);
      if (shots.length) hall.odd.push(...hall.stage(scene, plan.acts, plan.lines.reduce((o, l, i) => (l.who && plan.said[i] ? { ...o, [plan.said[i]]: l.who } : o), {})).filter((x) => (scene.cuts[nth(x)] || {}).cam !== ""));      /* 機位還空著的，拍不拍得到等你挑好再說 */
      hall.odd.sort((a, b) => nth(a) - nth(b));
    }
    return scene;
  };

  /* 改過劇本再排一次：沒改到的句子，配好的聲音、標的破音字都留著。聲音檔是照號碼找的，所以號碼也不換；
     改過的、新加的拿沒用過的號碼（taken 是已經有聲音檔、或正在唸的），才不會認到別句的聲音。給 SD.buildScene 的 heard 用。
     同一句話出現兩次，照先後一個一個配。整場都還沒有聲音就不用留，重新編號 */
  const sameLine = (l) => JSON.stringify([l.kind, l.who || "", l.name || "", l.text, l.how, l.mood || "", l.lead || ""]);
  SD.keepSaid = (lines, taken = []) => {
    if (!lines.some((l) => l.audio || taken.includes(l.id))) return () => null;
    const left = new Map(), used = new Set([...taken, ...lines.map((l) => l.id)]); let top = Math.max(0, ...[...used].map(num));
    for (const l of lines) left.set(sameLine(l), [...(left.get(sameLine(l)) || []), l]);
    return (l) => {
      const was = (left.get(sameLine(l)) || []).shift();
      if (was) return { id: was.id, dur: was.audio ? was.dur : l.dur, audio: was.audio, src: was.audio ? was.src : "est", ...(was.spell ? { spell: was.spell } : {}) };
      top = (Math.floor(top / 10) + 1) * 10;
      return { id: "L" + String(top).padStart(3, "0") };
    };
  };

  /* 配好音之後照真的聲音重切：got 是 [{ id, dur, audio, src }]。先用估的長度切、再把每句拉長縮短，cut 會跑出 3 到 5 秒；
     重排一次，切點才真的照聲音走。他動過時間軸、改過哪一句、挑過首尾幀的，就不重排（回 false），照舊一句一句推，不能把他弄好的洗掉。
     怎麼知道他動過：排好的時候記下那時的樣子（SD.seal），現在還一模一樣就是沒動過。不能用現在的程式再排一次來比：中間程式更新過，排出來會不一樣，
     就會以為是他動的（真的發生過）。只有以前排的沒有記號，才用再排一次的來比 */
  const plainCut = (c) => JSON.stringify([c.id, c.in, c.out, c.act, c.cam, c.move, c.who, c.link, c.first, c.last, c.refs, c.route, c.lock, c.on, c.note, c.takes || 0, c.block || null]), plainLine = (l) => JSON.stringify([l.id, l.kind, l.who, l.name, l.text, l.how, l.mood || "", l.face, l.to || "", l.lead || "", l.at, l.dur]);
  const shape = (sc) => SD.hash([sc.place || "", ...sc.cuts.map(plainCut), ...sc.lines.map(plainLine)].join());
  SD.seal = (scene) => { scene.laid = shape(scene); return scene; };
  /* f 裡改的不算他動過分鏡（換燈光，空景參考圖自己跟著換）：本來沒動過的，改完還是沒動過 */
  SD.still = (scene, f) => { const was = scene.laid && scene.laid === shape(scene); f(); if (was) SD.seal(scene); };
  const asBuilt = (scene, people, used, hall, tidy) => {
    if (!scene.built || scene.built !== SD.hash(scene.script) || !(scene.cuts || []).length) return null;
    const again = (lines) => { const sc = SD.buildScene(JSON.parse(JSON.stringify(scene)), people, used, hall, (l, i) => { const x = lines[i]; return x && { id: x.id, dur: x.dur, audio: x.audio, src: x.src }; }); sc.cuts.forEach((c) => tidy(sc, c)); return sc; };
    if (scene.laid) return scene.laid === shape(scene) ? again : null;
    const same = again(scene.lines), all = (l, f) => l.map(f).join();
    return all(same.lines, plainLine) === all(scene.lines, plainLine) && all(same.cuts, plainCut) === all(scene.cuts, plainCut) ? again : null;
  };
  SD.recut = (scene, got, people, used, hall, tidy = () => {}) => {
    const again = asBuilt(scene, people, used, hall, tidy); if (!again) return false;
    const by = new Map(got.map((x) => [x.id, x])), own = new Map(scene.lines.map((l) => [l.id, l])), sc = again(scene.lines.map((l) => ({ ...l, ...by.get(l.id) })));
    sc.lines = sc.lines.map((l) => ({ ...own.get(l.id), ...l }));      /* 他標的破音字這些還在 */
    Object.assign(scene, { lines: sc.lines, cuts: sc.cuts }, sc.gone ? { gone: sc.gone } : {}); SD.seal(scene);
    return true;
  };
  /* 這場是照劇本排的、他還沒動過：哪幾個地方排不出來。動過就不算了，回 null */
  SD.oddOf = (scene, people, used, hall, tidy = () => {}) => {
    const again = asBuilt(scene, people, used, hall, tidy); if (!again) return null;
    if (!hall.odd) again(scene.lines);
    return hall.odd || [];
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
    a.act = chain([a.act, b.act]);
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
    for (const l of SD.linesIn(scene.lines, c.in, c.out)) bag.push(l.kind, l.who || "", SD.saidText(l), SD.tellOf(l), l.face + (l.to ? ">" + l.to : ""), l.audio || "", fr(l.at - c.in), fr(l.dur));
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

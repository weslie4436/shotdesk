/* 檢查「讀劇本、照劇本排機位和站位」（app/core.js 讀劇本、切 cut，app/stage.js 擺人）。別的地方寫好、貼進來的劇本也在這裡測。
   node tests/stage.js        有不對的才列出來
   node tests/stage.js -v     把每一場排出來的樣子印出來
   node tests/stage.js 看分鏡   只跑名字對得上的那幾題 */
const assert = require("assert").strict, path = require("path"), R = path.join(__dirname, ".."), loud = process.argv.includes("-v"), only = new RegExp(process.argv.slice(2).find((x) => x !== "-v") || "");
global.window = global;
for (const f of ["app/rules.js", "specs/studio.js", "specs/sets.js", "app/core.js", "app/previz.js", "app/sets.js", "app/stage.js"]) require(path.join(R, f));
const { PV, ST } = SD, S = SD_STUDIO;

/* 跟 app/data.js 的攝影棚同一套用法，這裡沒有網頁可以借，自己包一份 */
const hall = { S, pose: (k) => PV.POSE[k], poses: (m) => PV.posesAt(m), marks: (c) => PV.marksOf(S, c), sees: (c, id) => PV.sees(S, c, id), head: (c, id, tall) => PV.head(S, c, id, "", tall), side: (c, id) => PV.side(S, c, id), spare: (c) => (PV.marksOf(S, c)[0].room ? ["vanity", "rail", "shoes"] : ["seat", "seat2", "deskR"]).map((m) => [m]), scene: (cast, cam, light) => PV.scene(S, cast, cam, light) };
const P = [{ id: "ACT01", name: "林主播", sex: "F" }, { id: "ACT02", name: "小安", sex: "F" }, { id: "ACT03", name: "阿德", sex: "M" }, { id: "ACT04", name: "蒙面男", sex: "M" }];
const name = (id) => (P.find((p) => p.id === id) || {}).name || id;

/* 排一場。set 是場景編號，沒給就是攝影棚；photo 是自己拍的空景（只有機位，沒有位置） */
const run = (text, set, photo) => {
  const K = photo ? null : set ? ST.kit(set) : hall, cams = photo || K.S.cams, own = { cams, stage: (s, acts, alias) => SD.stage(s, acts, P, K, alias) };
  const sc = SD.buildScene({ script: text, cuts: [], gone: [] }, P, [], own), spot = (id) => K.S.marks.find((m) => m.id === id).name, put = (l) => (l || []).map((p) => `${name(p.who)}@${spot(p.mark)}:${K.pose(p.pose).label}`);
  sc.odd = own.odd; sc.cam = (c) => (cams.find((x) => x.id === c.cam) || {}).name || "";
  sc.at = (i, which) => put((sc.cuts[i].block || {})[which]);
  if (loud) for (const [i, c] of sc.cuts.entries()) console.log(`${c.id} ${c.in}-${c.out} [${sc.cam(c)}／${c.move}／${c.link}] ${c.note}\n   ${c.act}\n   開始 ${K && c.block ? sc.at(i, "first").join("、") || "（沒人）" : "沒擺"}\n   結束 ${K && c.block ? sc.at(i, "last").join("、") || "（沒人）" : "沒擺"}\n   ${SD.linesIn(sc.lines, c.in, c.out).map((l) => `${name(l.who) || l.name}（${l.how}，${l.face}）${l.text}`).join("\n   ")}`);
  /* 不管哪一場都要對的：站位真的在這個機位拍得到、姿勢那個位置做得出來、同一格兩個人不會疊在一起 */
  if (K) for (const c of sc.cuts) for (const k of ["first", "last"]) { const l = (c.block || {})[k] || [];
    for (const p of l) { const m = K.S.marks.find((x) => x.id === p.mark); assert(K.sees(c.cam || cams[0].id, p.mark), `${c.id} ${sc.cam(c)} 拍不到 ${m.name}`); assert(K.poses(m).some((x) => x.key === p.pose), `${m.name} 擺不出 ${p.pose}`); assert(c.who.includes(p.who)); }
    const cam = K.S.cams.find((x) => x.id === (c.cam || cams[0].id)), h = l.length > 1 ? (K === hall ? PV : ST).scene(K.S, l.map((p) => ({ ...p, who: { height: 165, sex: "F" } })), cam, "L1").spots.map((x) => x.head) : [];
    h.forEach((a, i) => h.slice(0, i).forEach((b) => assert(Math.hypot(a[0] - b[0], a[1] - b[1]) > (l.some((p) => p.pose === "lean_in") ? 0.2 : 0.3), `${c.id} 有兩個人疊在一起`))); }
  return sc;
};
const tests = {
  "衝進來的人，首幀沒有他、尾幀才有": () => {
    const s = run("鏡頭：正面主鏡，固定。林主播偏左邊，右下角被螢幕擋到一點。\n△ 林主播坐在主播位，低頭對稿子，右手轉著筆。\n林主播（播報）：各位觀眾晚安，歡迎收看晚間新聞。\n林主播（播報）：今天北部……\n△ 小安從門口衝到桌子前面，手上抓著一疊紙。\n小安（急，打斷）：主播，稿子反了！");
    const k = s.cuts.findIndex((c) => c.act.includes("衝到"));
    assert.deepEqual([s.cuts[0].cam, s.cuts[0].move, s.cuts[0].note], ["A", "still", "林主播偏左邊，右下角被螢幕擋到一點"]);
    assert.deepEqual([s.at(k, "first").map((x) => x.split(":")[0]), s.at(k, "last").map((x) => x.split(":")[0]).sort()], [["林主播@主播位"], ["小安@桌子前面", "林主播@主播位"].sort()]);
    assert(s.cuts[k].who.includes("ACT02") && s.cuts[k].who.includes("ACT01"));
    assert.deepEqual(s.odd.map((x) => [x.who, x.mark, x.cam, x.half]), [["ACT02", "front", "A", true]], "正面主鏡只拍得到桌子前面那個人的身體，她在講話，要講一聲");
    assert(s.cuts.slice(0, k).every((c) => !c.who.includes("ACT02")), "還沒進來，前面的 cut 不該有她");
  },
  "換機位剪在句子中間的空檔，機位跟著劇本": () => {
    const s = run("鏡頭：正面主鏡，固定。\n林主播（播報）：各位觀眾晚安，歡迎收看晚間新聞。\n林主播（播報）：今天北部有短暫陣雨。\n鏡頭：C 側面，手持。從旁邊的人後面拍過去。\n△ 林主播低頭看了一眼稿子，嘴角僵住。\n林主播（強裝鎮定）：呃，我們先來看今天的天氣。");
    const k = s.cuts.findIndex((c) => c.cam === "C"), cut = s.cuts[k];
    assert(k > 0 && s.cuts.slice(k).every((c) => c.cam === "C") && s.cuts.slice(0, k).every((c) => c.cam === "A"));
    assert.deepEqual([cut.move, cut.note, cut.link], ["hand", "從旁邊的人後面拍過去", "none"]);
    assert(!s.lines.some((l) => l.at < cut.in - 0.01 && l.at + l.dur > cut.in + 0.01), "切在話中間了");
    assert(s.cuts.slice(1, k).every((c) => c.link === "still"), "同一個機位接著拍，首幀要接前一個尾幀");
  },
  "東西在動，不是人在動": () => {
    const s = run("鏡頭：正面全景，固定。\n△ 林主播在主播位，把稿子翻過來。\n△ 小安在桌子右邊，把水杯拿走。\n林主播：剛剛那則先跳過。");
    assert.deepEqual(s.at(0, "first").map((x) => x.split(":")[0]).sort(), ["小安@桌子右邊", "林主播@主播位"].sort());
  },
  "同一個機位接著拍，人不會憑空冒出來": () => {
    const s = run("鏡頭：正面全景，手持。\n林主播（播報）：各位觀眾晚安，歡迎收看晚間新聞。\n林主播（播報）：今天北部有短暫陣雨，請您出門記得帶傘。\n△ 小安在桌子右邊，把水杯放下。\n小安：主播，那是昨天的稿子。\n△ 阿德從門口走到桌子左邊。\n阿德：你們在吵什麼？");
    const who = (l) => (l || []).map((p) => p.who + "@" + p.mark).sort().join();
    for (let i = 1; i < s.cuts.length; i++) { assert.equal(s.cuts[i].link, "still"); assert.equal(who(s.cuts[i].block.first), who(s.cuts[i - 1].block.last), `${s.cuts[i].id} 開頭跟前一個結尾不是同一批人`); }
    assert.equal(who(s.cuts[0].block.first), "ACT01@seat,ACT02@deskR"); assert(!s.cuts.slice(0, -1).some((c) => c.act.includes("阿德") ? false : who(c.block.last).includes("ACT03")), "阿德還沒進來");
  },
  "兩個人被派到同一個位置，後面那個站旁邊": () => {
    const s = run("鏡頭：大廳全景，固定。\n△ 小安站在三號窗口的客人的位子，低頭看手機。\n△ 阿德也站在三號窗口的客人的位子，抱著胸。\n阿德：小姐，後面有人在排隊。", "SET21"), l = s.cuts[s.cuts.length - 1].block.last;
    assert.equal(l.length, 2); assert.equal(l.find((p) => p.who === "ACT02").mark, "cust2");
  },
  "坐在前面的人只擋到別人的身體：後來的人站他那一邊，不會被擠到畫面外面只剩半個人，兩個人還要對看": () => {
    const s = run("鏡頭：從座位看講台，固定。\n△ 林主播站在講台上，小安坐在第一排的座位。\n△ 阿德從前門口走到講台上。\n阿德：考卷呢？\n林主播：還沒改完。", "SET11"), K = ST.kit("SET11"), A = K.S.cams.find((c) => c.id === "A"), l = s.cuts[s.cuts.length - 1].block.last;
    assert.deepEqual(l.map((p) => name(p.who) + "@" + p.mark).sort(), ["林主播@teach", "小安@front", "阿德@teach"].sort());
    const at = Object.fromEntries(K.scene(l.map((p) => ({ ...p, who: { height: 168, sex: "F" } })), A, "L1").spots.map((q, i) => [l[i].who, PV.project(A, 480, 864, q.head).x / 480]));
    for (const id of ["ACT01", "ACT03"]) assert(at[id] > 0.12 && at[id] < 0.88, `${name(id)} 被切在畫面邊邊：${at[id].toFixed(2)}`);
    const look = (id) => l.find((p) => p.who === id).pose, left = at.ACT01 < at.ACT03 ? "ACT01" : "ACT03", right = left === "ACT01" ? "ACT03" : "ACT01";
    assert.match(look(left), /_l$/, "站在畫面左邊的要往畫面右邊看（自己的左邊）：" + look(left)); assert.match(look(right), /_r$/, look(right));
  },
  "一個畫面最多放三個人：第四個才開口的，要拍得到他": () => {
    const s = run("鏡頭：從講台看全班，固定。\n△ 林主播坐在第一排的座位。\n△ 小安坐在中間的座位。\n△ 阿德坐在隔壁排的座位。\n△ 蒙面男坐在最後一排的座位。\n蒙面男：老師，這題我不會。\n蒙面男：上禮拜就不會了。", "SET11"), K = ST.kit("SET11");
    for (const c of s.cuts) { assert(c.who.length <= 3 && c.block.last.length <= 3); for (const x of SD.linesIn(s.lines, c.in, c.out)) assert(c.who.includes(x.who) && c.block.last.some((p) => p.who === x.who), `${c.id} 拍不到正在講話的 ${name(x.who)}`); }
    assert(K.sees("D", "last"));
  },
  "看分鏡：房間只畫一次、人一張一張疊上去，跟整張重畫的一模一樣；背景和網頁自己畫的是同一份": () => {
    require(path.join(R, "app/gray.js")); const who = { height: 165, sex: "F", hair: "long", build: {} }, man = { height: 178, sex: "M", hair: "short", build: {} }, W = 90, H = 160; let n = 0;
    for (const [set, cam, l] of [["", "A", [[who, "seat", "sit_read"], [man, "deskR", "stand_talk"]]], ["", "C", [[man, "deskL", "stand"]]], ["SET11", "A", [[who, "teach", "stand_talk"], [man, "front", "sit"]]], ["SET21", "A", [[who, "teller", "sit"], [man, "cust", "reach"]]], ["SET11", "D", []]]) {
      const K = set ? ST.kit(set) : hall, C = K.S.cams.find((c) => c.id === cam), cast = l.map(([who, mark, pose]) => ({ who, mark, pose })), whole = set ? K.render(cast, C, "L1", W, H, 2) : PV.render(PV.scene(S, cast, C, "L1"), C, W, H, { ss: 2, light: "L1" }), spots = (set ? K.scene(cast, C, "L1", true) : PV.scene(S, cast, C, "L1")).spots;
      const got = [...SD.drawGray({ set, cam, light: "L1", w: W, h: H, frames: [{ id: "空的", cast: [] }, { id: "有人", cast: cast.map((p, i) => ({ who: p.who, mark: p.mark, as: spots[i].as })) }] })]; assert.deepEqual(got.map((x) => x.id), ["空的", "有人"]);
      for (let i = 0; i < W * H; i++) if (got[1].gray[i] !== whole.data[i * 4]) { assert.fail(`${set || "攝影棚"} ${cam} 第 ${i} 點不一樣：${got[1].gray[i]} 和 ${whole.data[i * 4]}`); } else n++;
      assert.equal(got[1].heads.length, cast.length); got[1].heads.forEach((p) => assert(p && p.every(Number.isFinite)));
      if (l.length) assert(got[0].gray.some((v, i) => v !== got[1].gray[i]), `${set} ${cam}：有人沒人畫出來一樣`);
    }
    assert(n > 50000);
  },
  "配好音，照真的長度重切：切點重算、詞和號碼不變；他動過一個切點就不重切，東西原封不動": () => {
    const text = "鏡頭：正面主鏡，固定。\n△ 林主播坐在主播位，低頭看稿。\n林主播：這張稿子是誰寫的？\n小安（畫面外右邊）：我寫的。\n林主播：第三行少一個字。\n鏡頭：正面全景，固定。\n△ 小安站在桌子右邊，抱著胸。\n小安：那我等一下改。\n林主播：現在改。";
    const own = (stage) => ({ cams: S.cams, stage: stage || ((s, acts, alias) => SD.stage(s, acts, P, hall, alias)) }), make = (heard) => SD.seal(SD.buildScene({ script: text, cuts: [], gone: [] }, P, [], own(), heard)), copy = (x) => JSON.parse(JSON.stringify(x));
    const was = make(), got = was.lines.map((l, i) => ({ id: l.id, dur: SD.r2(l.dur * (i % 2 ? 2.2 : 1.7)), audio: "聲音" + l.id, src: "tts" })), s = copy(was);
    assert.equal(SD.recut(s, got, P, [], own()), true); assert.deepEqual(s.lines.map((l) => [l.id, l.text, l.dur, l.audio, l.src]), was.lines.map((l, i) => [l.id, l.text, got[i].dur, got[i].audio, "tts"]));
    assert(s.cuts.every((c) => c.out - c.in <= 5.3), "還是照估的長度切：" + s.cuts.map((c) => (c.out - c.in).toFixed(1))); assert(s.cuts.length > was.cuts.length); assert(s.cuts.every((c, i) => !i || c.in === s.cuts[i - 1].out)); assert.equal(s.cuts.filter((c) => c.cam === "B" || c.cam === "A2").length > 0, was.cuts.filter((c) => c.cam === "B" || c.cam === "A2").length > 0);
    const again = copy(s); assert.equal(SD.recut(again, [{ ...got[0], dur: 1.1, audio: "換一句" }], P, [], own()), true, "放過一次聲音之後，再換一句還是會重切"); assert.deepEqual([again.lines[0].audio, again.lines[1].audio], ["換一句", got[1].audio], "別句的聲音要留著");
    const moved = copy(was); SD.moveEdge(moved, 0, moved.cuts[0].out - 0.4); const before = JSON.stringify(moved); assert.equal(SD.recut(moved, got, P, [], own()), false); assert.equal(JSON.stringify(moved), before); assert.equal(SD.oddOf(moved, P, [], own()), null);
    const pic = copy(was); pic.cuts[1].last = "圖"; assert.equal(SD.recut(pic, got, P, [], own()), false, "挑過首尾幀的不能洗掉"); const other = copy(was); other.place = "SET21"; assert.equal(SD.recut(other, got, P, [], own()), false, "換了場景");
    /* 排好之後程式更新過，排出來會不一樣：那不是他動的，照樣重切。以前排的沒有記號，只能再排一次來比 */
    const newer = own((s, acts, alias) => { const odd = SD.stage(s, acts, P, hall, alias); for (const c of s.cuts) c.block.first = []; return odd; }), up = copy(was); assert.equal(SD.recut(up, got, P, [], newer), true); const old = copy(was); delete old.laid; assert.equal(SD.recut(copy(old), got, P, [], own()), true); assert.equal(SD.recut(old, got, P, [], newer), false);
    const lit = copy(was); SD.still(lit, () => { lit.light = "L2"; for (const c of lit.cuts) c.refs.plate = "另一張空景"; }); assert.equal(SD.recut(lit, got, P, [], own()), true, "換燈光不算他動過"); SD.still(moved, () => { moved.light = "L2"; }); assert.equal(SD.recut(moved, got, P, [], own()), false);
  },
  "改過劇本再排一次：沒改到的句子，聲音和號碼都留著；改過的、新加的拿新號碼；一樣的話照先後配": () => {
    const l = (id, text, more = {}) => ({ id, kind: "say", who: "ACT01", name: "", text, how: "norm", dur: 2, audio: null, src: "est", ...more }), now = (text, more) => ({ ...l("L999", text), dur: 1.5, ...more });
    const was = [l("L010", "好。", { audio: "a1", dur: 0.9, src: "tts" }), l("L020", "你先坐。", { audio: "a2", dur: 1.2, src: "rec", spell: { 坐: "作" } }), l("L030", "好。", { audio: "a3", dur: 1.1, src: "tts" }), l("L040", "等一下。")], f = SD.keepSaid(was, ["L010", "L050"]);
    assert.deepEqual(f(now("好。")), { id: "L010", dur: 0.9, audio: "a1", src: "tts" }); assert.deepEqual(f(now("你先坐下。")), { id: "L060" }, "改過一個字就是新的一句，不能拿到 L050，那一號正在唸"); assert.deepEqual(f(now("好。")), { id: "L030", dur: 1.1, audio: "a3", src: "tts" });
    assert.deepEqual(f(now("等一下。")), { id: "L040", dur: 1.5, audio: null, src: "est" }, "還沒有聲音的，號碼留著、長度照現在估的"); assert.deepEqual(f(now("好。")), { id: "L070" }, "第三個「好」是新的");
    const g = SD.keepSaid(was, []); assert.deepEqual(g(now("你先坐。")).spell, { 坐: "作" }); assert.deepEqual(g(now("好。", { how: "loud" })), { id: "L050" }, "講法不一樣就要重唸"); assert.equal(SD.keepSaid([l("L010", "好。")], [])(now("好。")), null, "整場都還沒有聲音，就照順序重新編號");
  },
  "這個機位只拍得到一個空位：插隊的人站在他旁邊，不會疊成一團": () => {
    const s = run("鏡頭：櫃檯正面，固定。\n△ 小安坐在二號窗口的行員的位子。\n△ 阿德站在二號窗口的客人的位子，把一個大提包放在桌上。\n阿德：我要換存摺。\n△ 蒙面男從大門口走到二號窗口的客人的位子，擋在阿德旁邊。\n小安（尷尬客套）：不好意思，請先排隊。", "SET21"), l = s.cuts[s.cuts.length - 1].block.last;
    assert.deepEqual(l.map((p) => name(p.who) + "@" + p.mark).sort(), ["小安@teller", "蒙面男@cust", "阿德@cust"].sort()); assert(!s.cuts.some((c) => c.block.last.some((p) => p.pose === "carry")), "大提包是東西，不是提著");
    /* 位子上有人坐：後來的站在旁邊，不會坐到他腿上 */
    const t = run("鏡頭：正面主鏡，固定。\n△ 林主播坐在主播位，低頭看稿。\n△ 小安從門口衝到主播位。\n林主播：怎麼了？"), z = t.cuts[t.cuts.length - 1].block.last.filter((p) => p.mark === "seat");
    assert.deepEqual(z.map((p) => /^sit/.test(p.pose)).sort(), [false, true]);
  },
  "有人站在坐著的人旁邊：誰先寫都一樣，椅子只有一張，空景圖照用": () => {
    const seat = { who: { height: 168, sex: "F" }, mark: "seat", pose: "sit_read" }, by = { who: { height: 158, sex: "F" }, mark: "seat", pose: "stand_talk" }, cam = S.cams[0];
    const a = PV.scene(S, [seat, by], cam, "L1"), b = PV.scene(S, [by, seat], cam, "L1"), one = PV.scene(S, [seat], cam, "L1"), alone = PV.scene(S, [{ ...by, at: [2, 2] }], cam, "L1"), none = PV.scene(S, [], cam, "L1");
    assert.deepEqual([b.spots[1].head, b.spots[0].head], [a.spots[0].head, a.spots[1].head]); assert.equal(a.v.length, b.v.length); assert.equal(a.v.length - one.v.length, alone.v.length - none.v.length, "多了一張椅子");
    assert.deepEqual([PV.fitsPlate(S, [seat, by]), PV.fitsPlate(S, [by]), PV.fitsPlate(S, [seat]), PV.fitsPlate(S, [])], [true, false, true, true]);
  },
  "衝到某個人旁邊：一步以內有空位就站那裡，沒有就站在他旁邊半步，看得到臉": () => {
    for (const [cam, spot] of [["正面主鏡", "seat"], ["正面半身", "seat"], ["側面", "deskL"]]) {
      const s = run(`鏡頭：${cam}，固定。\n△ 林主播在主播位，雙手平放在桌面上。\n林主播（播報）：各位觀眾晚安，歡迎收看晚間新聞。\n△ 小安從門口衝到林主播旁邊，手上抓著稿子。\n小安（急）：稿子反了！`), l = s.cuts[s.cuts.length - 1].block.last;
      assert.deepEqual(l.map((p) => `${name(p.who)}@${p.mark}:${/^sit/.test(p.pose) ? "坐" : "站"}`), ["林主播@seat:坐", `小安@${spot}:站`], cam); assert.deepEqual(s.cuts[0].block.first.map((p) => name(p.who)), ["林主播"]); assert.deepEqual(s.odd, []);
    }
    const t = run("鏡頭：正面主鏡，固定。\n△ 林主播站在主播位，手撐著桌子。\n△ 小安在林主播旁邊翻稿子。\n林主播：等一下。").cuts[0].block.first; assert.deepEqual([t[0].pose, t.map((p) => p.mark)], ["stand_desk_l", ["seat", "seat"]]);      // 手撐著桌子，頭轉向旁邊的小安
  },
  "寫了「在畫面外」就不擺進去；還沒進來、已經走掉的人講話，是畫面外的聲音": () => {
    const all = (s) => new Set(s.cuts.flatMap((c) => c.who)), face = (s, text) => s.lines.find((l) => l.text.includes(text)).face, open = "鏡頭：正面主鏡，固定。\n△ 林主播在主播位，低頭看稿。\n";
    for (const [x, side] of [["小安在畫面外左邊，手在揮動。", "offl"], ["畫面外右邊，小安在敲門。", "offr"], ["林主播看著在畫面外右邊的小安。", "offr"], ["小安站在鏡頭外面喊人。", "offl"]]) {
      const s = run(open + "△ " + x + "\n小安（急）：快讀這段。\n林主播（播報）：各位觀眾晚安，歡迎收看晚間新聞。");
      assert.deepEqual([[...all(s)], face(s, "快讀")], [["ACT01"], side], x);
    }
    const desk = run("鏡頭：座位，不動。\n△ 林主播在靠走道的座位，低頭吃泡麵。\n△ 小安在畫面外左邊，正在用手機滑動。\n小安（疲累）：這案子真的要把人搞死。", "SET31");
    assert.deepEqual([[...all(desk)], face(desk, "案子")], [["ACT01"], "offl"]);
    const s = run(open + "小安（急）：等一下！\n△ 小安從畫面外左邊衝進來，手拿著一份紙。\n小安（急）：稿子反了！\n林主播（播報）：各位觀眾晚安，歡迎收看晚間新聞。\n△ 小安退到畫面外，林主播低頭看稿。\n小安（氣音）：第二頁，第二頁。");
    assert.deepEqual(["等一下", "反了", "第二頁"].map((x) => face(s, x)), ["offl", "mate", "offl"]);
    assert.deepEqual(s.at(s.cuts.length - 1, "last").map((x) => x.split("@")[0]), ["林主播"]);
    /* 「看向畫面外」「聽到」的人自己還在畫面裡 */
    assert.deepEqual([...all(run(open + "△ 林主播看向畫面外左邊的小安。\n林主播：你剛剛說什麼？\n△ 林主播聽到小安在畫面外喊了一聲。"))], ["ACT01"]);
    const photo = run("鏡頭：正面，不動。\n△ 林主播坐在沙發上滑手機。\n△ 小安在畫面外右邊敲門。\n小安：有人在嗎？\n林主播：來了。", "", [{ id: "A", name: "正面" }]);
    assert.deepEqual([[...all(photo)], face(photo, "有人"), photo.cuts[0].block.first[0].x], [["ACT01"], "offr", 0.42]);
  },
  "一句話裡換了一個人：各做各的，不會把別人的動作算到前面那個人身上": () => {
    const s = run("鏡頭：側面，手持。\n△ 林主播在主播位，身體往左邊傾，小安站在她旁邊，臉湊得很近。\n小安（急）：第二頁，第二頁，快點換過來。\n△ 小安退到畫面外，林主播低頭看稿。\n林主播（播報）：各位觀眾晚安，歡迎收看晚間新聞。");
    const on = (l) => Object.fromEntries(l.map((p) => [name(p.who), p.pose])), z = s.cuts.length - 1;
    assert(/^sit/.test(on(s.cuts[0].block.first)["林主播"]) && /^stand/.test(on(s.cuts[0].block.first)["小安"]), JSON.stringify(s.cuts[0].block.first));
    assert.deepEqual(Object.keys(on(s.cuts[z].block.last)), ["林主播"]);
    /* 畫面外那個不是演員：不要把他做的事算到後面提到的人身上 */
    const b = run("鏡頭：正面主鏡，固定。\n△ 林主播在主播位，低頭看稿。\n△ 畫面外左邊的導播拍著桌子，眼睛看著林主播。\n林主播（播報）：各位觀眾晚安。\n△ 畫面外有人敲門，林主播抬頭。\n林主播：誰啊？");
    assert(b.cuts.every((c) => c.block.first.length === 1 && c.block.last.length === 1 && /^sit/.test(c.block.last[0].pose)), "主播一直在位子上");
  },
  "從畫面哪一邊來，就站在別人的哪一邊，換了機位也還是同一個地方": () => {
    const T = (x) => `鏡頭：正面半身，固定。\n△ 林主播坐在主播位，低頭看稿。\n△ 小安從${x}衝到林主播旁邊。\n小安（急）：稿子反了！\n林主播：什麼？\n鏡頭：側面，手持。\n△ 小安指著稿子。\n小安（急）：第二頁。`;
    const at = (s, c) => { const cam = S.cams.find((x) => x.id === c.cam), l = c.block.last, h = PV.scene(S, l.map((p) => ({ ...p, who: { height: 165, sex: "F" } })), cam, "L1").spots.map((q) => q.head), k = l.findIndex((p) => p.who === "ACT02"); return [PV.project(cam, 480, 864, h[k]).x - PV.project(cam, 480, 864, h[1 - k]).x, h[k]]; };
    const [l, r] = ["畫面外左邊", "畫面右邊"].map((x) => { const s = run(T(x)), on = s.cuts.filter((c) => c.block.last.length > 1); return { x: at(s, on[0])[0], first: at(s, on[0])[1], next: at(s, on.find((c) => c.cam === "C"))[1] }; });
    assert(l.x < -20 && r.x > 20, `左 ${l.x}、右 ${r.x}`);
    for (const q of [l, r]) assert(Math.hypot(q.first[0] - q.next[0], q.first[1] - q.next[1]) < 0.45, "換到側面，人不能換邊");
    assert(!run(T("門口")).cuts.some((c) => c.block.last.some((p) => p.way !== undefined)), "沒說哪一邊的，照原本那樣挑");
  },
  "走到拍不到的地方，就是走出畫面；從外面走到拍不到的地方，才要提醒": () => {
    const s = run("鏡頭：正面主鏡，固定。\n△ 小安站在桌子前面，拿著稿子。\n小安：我先出去。\n△ 小安轉身走回門口。\n林主播：好。"), k = s.cuts.length - 1;
    assert.deepEqual(s.odd.filter((x) => !x.half), []); assert(s.at(0, "first").some((x) => x.startsWith("小安"))); assert(!s.at(k, "last").some((x) => x.startsWith("小安")));
  },
  "沒有這個機位、機位拍不到：講出來，不自己換": () => {
    const s = run("鏡頭：空拍機，固定。\n林主播：各位觀眾晚安，歡迎收看晚間新聞。\n鏡頭：正面主鏡，固定。\n△ 小安從門口衝到桌子右邊。\n小安：稿子反了！");
    assert.deepEqual(s.odd.map((x) => x.bad || [name(x.who), x.mark, x.cam]), ["空拍機", ["小安", "deskR", "A"]]);
    assert.equal(s.cuts[0].cam, ""); assert.equal(s.cuts[0].note, "");
    const k = s.cuts.findIndex((c) => c.act.includes("衝到")); assert(!s.at(k, "last").some((x) => x.startsWith("小安")));
    assert(/^off/.test(s.lines.find((l) => l.who === "ACT02").face), "拍不到的人講話，是畫面外的聲音");
  },
  "走出畫面的人，尾幀就沒有他": () => {
    const s = run("鏡頭：正面全景，固定。\n△ 小安站在桌子右邊，抱著胸。\n林主播：妳先下去吧，這邊我來處理就好。\n△ 小安嘆了一口氣，跑出畫面。"), k = s.cuts.length - 1;
    assert(s.at(0, "first").some((x) => x.startsWith("小安@桌子右邊"))); assert(!s.at(k, "last").some((x) => x.startsWith("小安")));
  },
  "站在講台上、收好東西、從門口走出去：是走出去，不是從門口走進來；看著別人走的人不會跟著不見": () => {
    const at = (act, tail = "") => { const s = run("鏡頭：從座位看講台，固定。\n△ 小安坐在第一排的座位。\n" + act + tail, "SET11"), on = (i, k) => s.at(i, k).map((x) => x.split(":")[0]).filter((x) => x.startsWith("阿德")).join(); return [on(0, "first"), on(s.cuts.length - 1, "last")]; };
    for (const act of ["△ 阿德站在講台上，把考卷收好，從前門口走出去。", "△ 阿德站在講台上。\n阿德：下課。\n△ 阿德站在講台上，收好考卷，從前門口離開。", "△ 阿德站在講台上，收起考卷，走出教室。", "△ 阿德站在講台上，瞪了小安一眼離開。", "△ 阿德站在講台上。\n阿德：下課。\n△ 阿德不等小安回答就走出去。"]) assert.deepEqual(at(act, "\n小安：老師再見。"), ["阿德@講台上", ""], act);
    for (const act of ["△ 阿德站在講台上，看著小安離開。", "△ 阿德站在講台上，叫小安走出去。", "△ 阿德站在講台上，叫小安過來。", "△ 阿德站在講台上。\n阿德：下課。\n△ 阿德看著小安走出去。"]) assert.deepEqual(at(act, "\n阿德：走那麼快。"), ["阿德@講台上", "阿德@講台上"], act);
    assert.deepEqual(at("△ 阿德從前門口走進來，站在講台上。", "\n阿德：上課。"), ["", "阿德@講台上"]);
    assert(at("△ 阿德站在講台上。\n阿德：下課。\n△ 阿德離開講台，走到小安旁邊。", "\n阿德：站起來。")[1], "離開講台是要走到她旁邊，人還在");
  },
  "拍桌、打巴掌：一開場是還沒打的樣子，打完才是手放在桌上；這一下有完整的 0.8 秒": () => {
    const at = (act) => { const s = run("鏡頭：從座位看講台，固定。\n△ 小安坐在第一排的座位。\n" + act, "SET11"), on = (k) => s.cuts[0].block[k].filter((p) => p.who === "ACT03").map((p) => p.pose.replace(/_[lr]$/, ""))[0]; return [on("first"), on("last")]; };
    assert.deepEqual([at("△ 阿德站在講台上，一掌拍在講桌上。"), at("△ 阿德站在講台上，甩了她一巴掌。")].map(([a, b]) => [/^stand|^look/.test(a), b]), [[true, "slam"], [true, "slap"]]);
    assert(!/^slap/.test(at("△ 阿德站在講台上，被她打了一巴掌。")[1]), "被打的人不是動手的那個");
    assert.deepEqual(["一掌拍在講桌上", "走到講台上，一掌拍在講桌上", "把考卷摔在桌上", "甩了她一巴掌", "陽光打在臉上", "在主播位，雙手撐著桌子", "把單子收好，走出畫面"].map(SD.secOf), [0.8, 2.4, 0.8, 0.8, 0, 0, 2]);
  },
  "「二號窗口的行員」是位置也像在講人": () => {
    const s = run("鏡頭：櫃檯正面，手持。前面客人的肩膀擋一角。\n△ 林主播坐在二號窗口的行員的位子，低頭數鈔票。\n△ 阿德站在二號窗口的客人的位子，手撐著櫃檯。\n阿德：我要領錢。\n△ 警衛走過來看了一眼。\n林主播（強裝鎮定）：先生，請您先抽號碼牌。", "SET21");
    for (const c of s.cuts.keys()) for (const x of [...s.at(c, "first"), ...s.at(c, "last")]) assert(/林主播@二號窗口的行員|阿德@二號窗口的客人/.test(x), x);
    assert.deepEqual(s.odd.map((x) => [x.who, x.half]), [["ACT03", true]], "櫃檯正面只拍得到客人的肩膀，他講話要講一聲；講兩次也只提醒一次");
  },
  "空的門口：開始沒人，結束有人": () => {
    const s = run("鏡頭：大門口，固定。\n△ 蒙面男推開門走到大門口，站著不動。\n（停 2 秒）\n蒙面男（輕聲威脅）：我等很久了。", "SET21");
    assert.deepEqual([s.cuts[0].block.first, s.at(0, "last").map((x) => x.split(":")[0])], [[], ["蒙面男@大門口"]]);
  },
  "更衣室和攝影棚是兩間，人不會留在隔壁": () => {
    const s = run("鏡頭：更衣室化妝台，手持。\n△ 林主播坐在化妝台前補妝，手機夾在肩膀上。\n林主播（低頭）：我知道，我等一下就上去了。\n鏡頭：正面主鏡，固定。\n林主播（播報）：各位觀眾晚安，歡迎收看晚間新聞。"), k = s.cuts.findIndex((c) => c.cam === "A");
    assert.deepEqual([s.at(0, "first"), s.at(k, "first").map((x) => x.split(":")[0])], [["林主播@化妝台前:對著鏡子補妝"], ["林主播@主播位"]]);
  },
  "自己拍的空景：沒有位置表，也知道誰一開始就在、誰走進來、誰走掉": () => {
    const cams = [{ id: "P1", name: "從門口看進去" }, { id: "P2", name: "窗邊" }];
    const s = run("鏡頭：窗邊，手持。前面被椅背擋一角。\n△ 小安坐在地上吃泡麵。\n小安：又沒電了喔，這個月第三次了，我真的受不了。\n△ 阿德推門走進來。\n阿德：我去看一下總開關，妳先不要亂動那個插座。\n△ 阿德跑出畫面。\n小安：你手電筒沒有拿啦，等一下摔倒怎麼辦啊。\n鏡頭：從門口看進去，不動。\n△ 小安站起來走到門口。\n小安：喂？", null, cams);
    assert.deepEqual([s.cuts[0].cam, s.cuts[0].move, s.cuts[0].note], ["P2", "hand", "前面被椅背擋一角"]); const at = (l) => l.map((p) => `${name(p.who)}:${p.pose}:${p.x}`), k = s.cuts.findIndex((c) => c.act.includes("推門")), out = s.cuts.findIndex((c) => c.act.includes("跑出")), z = s.cuts.findIndex((c) => c.cam === "P1");
    assert.deepEqual([at(s.cuts[0].block.first), k > 0 && at(s.cuts[k].block.first).length], [["小安:sit_eat:0.3"], 1]); assert.deepEqual(s.cuts[k].block.last.map((p) => name(p.who)).sort(), ["小安", "阿德"].sort());
    assert.deepEqual([at(s.cuts[out].block.last), at(s.cuts[z].block.first), at(s.cuts[z].block.last)], [["小安:sit:0.3"], ["小安:stand:0.42"], ["小安:stand_talk:0.42"]].map((l, i) => (i === 1 ? at(s.cuts[z].block.first) : l)));
    for (let i = 1; i < z; i++) assert.deepEqual(s.cuts[i].block.first.map((p) => [p.who, p.x]), s.cuts[i - 1].block.last.map((p) => [p.who, p.x]), "同一張照片接著拍，人不會跳位");
  },
  "站起來走過去的人，本來就在畫面裡": () => {
    const s = run("鏡頭：正面全景，固定。\n△ 小安站起來走到桌子右邊。\n小安：我去看一下。"); assert(s.at(0, "first").some((x) => x.startsWith("小安")) && !s.at(0, "first").includes("小安@桌子右邊"), s.at(0, "first").join()); assert(s.at(s.cuts.length - 1, "last").some((x) => x.startsWith("小安@桌子右邊")));
  },
  "湊到耳邊：高的人彎下腰，頭跟她一樣高、貼在旁邊，臉不會跑到畫面外": () => {
    const was = P[3].height, dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
    try {
      for (const tall of [160, 170, 178, 185]) for (const act of ["蒙面男從門口走進來，湊到林主播耳邊。", "蒙面男走到林主播旁邊，彎腰在她耳邊說。", "蒙面男貼在林主播耳邊。"]) {
        P[3].height = tall; const s = run(`鏡頭：正面主鏡，不動。\n△ 林主播坐在主播位，看著鏡頭。\n林主播（播報）：各位觀眾晚安，歡迎收看。\n△ ${act}\n蒙面男（輕聲威脅）：繼續播。\n林主播（強裝鎮定）：接下來看天氣。`), end = s.cuts[s.cuts.length - 1].block.last, him = end.find((p) => p.who === "ACT04");
        assert.deepEqual([s.odd, him && him.pose, him && him.mark], [[], "lean_in", "seat"], `${tall} ${act}`);
        const cam = S.cams.find((c) => c.id === "A"), M = PV.scene(S, end.map((p) => ({ ...p, who: { height: p.who === "ACT04" ? tall : 168, sex: p.who === "ACT04" ? "M" : "F" } })), cam, "L1"), [a, b] = [him, end.find((p) => p.who === "ACT01")].map((p) => M.spots[end.indexOf(p)].head), on = PV.project(cam, 480, 864, a);
        assert(dist(a, b) < 0.32 && a[2] - b[2] > -0.02 && a[2] - b[2] < 0.15, `${tall}：離 ${dist(a, b).toFixed(2)}，高低差 ${(a[2] - b[2]).toFixed(2)}`); assert(on.x > 40 && on.x < 440 && on.y > 60, `${tall}：頭在畫面 ${on.x.toFixed(0)}, ${on.y.toFixed(0)}`);
      }
    } finally { P[3].height = was; if (was === undefined) delete P[3].height; }
    /* 湊近鏡頭不是湊到誰的耳邊；之後退開就站直 */
    const s = run("鏡頭：正面全景，不動。\n△ 林主播坐在主播位，湊近鏡頭看。\n林主播：有在錄嗎？\n△ 蒙面男湊到林主播耳邊。\n蒙面男（氣音）：錄了。\n△ 蒙面男退到桌子右邊。\n林主播：好。"), last = s.cuts[s.cuts.length - 1].block.last;
    assert(!s.at(0, "first").some((x) => /彎腰/.test(x))); assert.deepEqual(last.filter((p) => p.who === "ACT04").map((p) => [p.mark, /^stand/.test(p.pose)]), [["deskR", true]]);
  },
  "台詞中間寫的（停 1 秒）真的會停，括號裡的不會唸出來": () => {
    const s = run("林主播（播報）：主要是……（停 1 秒，吸一口氣）三萬戶。\n小安（急，打斷）：等一下！（停半秒）稿子反了。（停兩秒）\n林主播：好。"), l = s.lines.filter((x) => x.kind === "say"), gap = (i) => l[i].at - l[i - 1].at - l[i - 1].dur;
    assert.deepEqual(l.map((x) => `${name(x.who)}/${x.how}/${x.text}`), ["林主播/anchor/主要是……", "林主播/anchor/三萬戶。", "小安/rush/等一下！", "小安/rush/稿子反了。", "林主播/chat/好。"]);
    assert(gap(1) > 1.8 && gap(3) > 0.7 && gap(4) > 2.2, "該停的有停：" + [1, 3, 4].map((i) => gap(i).toFixed(2))); assert(gap(2) < 0, "搶話只算第一句：" + gap(2).toFixed(2));
    assert(s.lines.some((x) => x.kind === "breath" && x.at > l[0].at + l[0].dur && x.at < l[1].at), "吸氣在停頓後面、下一句前面");
  },
  "台詞括號裡寫的動作：真的走進來、站到那裡；語氣和方向照舊": () => {
    const s = run("鏡頭：側面，不動。\n△ 林主播在主播位，低頭看稿。\n阿德（疲累，畫面外左邊）：今天的數據……真的慘。\n阿德（疲累，走進畫面，走到主播位旁邊）：我們那個時段，收視率直接掉到墊底。"), k = s.cuts.findIndex((c) => c.act.includes("走進畫面"));
    assert.deepEqual([s.cuts.slice(0, k).some((c) => c.who.includes("ACT03")), s.at(k, "first").length, s.at(k, "last").map((x) => x.split(":")[0]).sort()], [false, 1, ["林主播@主播位", "阿德@桌子左邊"].sort()], "他先在左邊的畫面外出聲，就從左邊走進來");
    assert.deepEqual(s.lines.map((l) => [l.how, l.face]), [["tired", "offl"], ["tired", "mate"]], "「走到她旁邊」不是轉頭看旁邊");
    const acts = (t) => SD.parseScript(t, P).map((x) => (x.type === "act" ? x.text : [x.how, x.face]));
    assert.deepEqual(acts("小安（急，衝進來）：主播，稿子反了！"), ["小安衝進來", ["rush", "mate"]]);
    assert.deepEqual(acts("林主播（播報，翻稿子）：接下來看氣象。"), ["林主播翻稿子", ["anchor", "cam"]]);
    assert.deepEqual(acts("小安（拍桌，站起來）：你到底要怎樣！"), ["小安拍桌，站起來", ["chat", "mate"]]);
    assert.deepEqual(acts("小安（畫面外左邊，跑進來）：等一下！"), [["chat", "offl"], "小安跑進來"], "先聽到聲音，人才進來");
    for (const t of ["小聲", "轉頭向左", "低頭", "對鏡頭", "抱怨", "指責", "放輕", "推託", "咬牙切齒", "吃驚", "看著她", "打斷"]) assert.equal(acts(`小安（${t}）：你不要這樣。`).length, 1, `「${t}」不是動作`);
    assert.deepEqual(acts("林主播（播報）：北部地區請注意。\n林主播（翻稿子）：記得帶傘。").map((x) => x[1]), ["cam", "主", "cam"], "自己翻個稿子，還是在播報");
  },
  "語氣自己寫：清單上沒有的原字留著；動作、方向、停頓不算語氣": () => {
    const at = (h) => { const l = SD.parseScript(`小安（${h}）：你不要這樣。`, P).find((x) => x.type === "line" && x.kind === "say"); return [l.how, l.mood || ""]; };
    for (const h of ["小聲", "很小聲", "壓低聲音", "急", "平常", "疲累，走進畫面", "轉頭向左，小聲", "看著她", "看著窗外", "停 1 秒，急", "打斷，急", "畫面外左邊", "對鏡頭，播報", "翻稿子", "一邊打字一邊說", "尷尬地笑"]) assert.equal(at(h)[1], "", h);
    assert.deepEqual(["像在背書", "壓著一口火", "急，像在背書", "像在背書，走進畫面，轉頭向右", "小聲，像在背書"].map(at), [["chat", "像在背書"], ["chat", "壓著一口火"], ["rush", "像在背書"], ["chat", "像在背書"], ["whisper", "像在背書"]]);
    const s = run("鏡頭：正面主鏡，不動。\n△ 林主播在主播位。\n林主播（像在背書）：各位觀眾晚安。\n林主播：今天北部有雨。");
    assert.deepEqual(s.lines.map((l) => [l.mood, "mood" in l]), [["像在背書", true], [undefined, false]], "沒寫的不要多一欄，以前拍好的才不會被當成改過");
    assert.deepEqual([SD.tellOf({ how: "rush" }), SD.tellOf({ how: "rush", mood: "像在背書" })], ["rush", "rush｜像在背書"]);
  },
  "手機：抓著、在螢幕上滑都是在用；放下、被拿走就沒有了；搶回來換人拿": () => {
    const phone = (t, set) => { const s = run("鏡頭：正面全景，不動。\n△ 林主播坐在主播位。\n△ 小安站在桌子右邊滑手機。\n" + t, set); return s.at(s.cuts.length - 1, "last").filter((x) => /手機/.test(x)).map((x) => x.split("@")[0]); };
    assert.deepEqual(phone("△ 小安的手指在螢幕上快速敲擊。"), ["小安"]);
    assert.deepEqual(phone("△ 小安愣住。"), ["小安"], "沒說放下，就還拿著");
    assert.deepEqual(phone("△ 小安把手機放回桌上。"), []);
    assert.deepEqual(phone("△ 小安放下手機。\n△ 小安伸手抓向桌上的手機。"), [], "還沒抓到");
    assert.deepEqual(phone("△ 林主播拿過小安手上的手機，看了一眼。"), ["林主播"]);
    assert.deepEqual(phone("△ 林主播拿過小安手上的手機，看了一眼。\n△ 小安把手機搶回來。"), ["小安"]);
    assert.deepEqual(phone("△ 小安放下手機。\n△ 小安的手機在桌上震動。"), [], "是手機在動，不是她在滑");
    /* 手指停住還在看手機；抬頭、轉頭、走開，手機都還在手上，只是不看它；又低頭就看回去 */
    const pose = (t, who = "ACT02") => { const s = run("鏡頭：正面全景，不動。\n△ 林主播坐在主播位。\n△ 小安站在桌子左邊滑手機。\n" + t); return s.cuts[s.cuts.length - 1].block.last.find((p) => p.who === who).pose; };
    assert.equal(pose("△ 小安點開聊天視窗，手指在螢幕上停住。"), "stand_phone"); assert.equal(pose("△ 小安抬起頭。"), "phone_up"); assert.match(pose("△ 小安轉頭看林主播。"), /^phone_up/, "身體本來就朝著她，頭不用再轉"); assert.match(pose("△ 小安轉頭向左，眼睛瞪大。"), /^phone_up_[lr]$/);
    assert.match(pose("△ 小安走到桌子右邊。"), /^phone_up/); assert.equal(pose("△ 小安抬起頭。\n△ 小安又低頭。"), "stand_phone"); assert.equal(pose("△ 小安抬起頭，把手機收起來。"), "stand"); assert.match(pose("△ 小安走到副位坐下。"), /^sit_phone_up/);
    assert.equal(pose("△ 林主播拿著手機，抬起頭。", "ACT01"), "sit_phone_up"); assert.match(pose("△ 林主播拿著手機，轉頭看小安。", "ACT01"), /^sit_phone_up_[lr]$/); assert.equal(pose("△ 林主播低頭看著桌上的手機。", "ACT01"), "sit_down", "手機在桌上，不是在手上");
    /* 低頭看著手機講一句，下一句還在跟人講就抬起頭；說了頭也不抬、旁邊沒有人的，照樣低著 */
    const talks = (how, more = "小安：真的嗎？\n") => pose(`△ 林主播${how}。\n林主播：我知道，等一下就好了。\n${more}林主播：真的，我等一下就過去找你了。`, "ACT01");
    assert.match(talks("低頭滑手機"), /^sit_phone_up/); assert.equal(talks("頭也不抬，一直滑手機"), "sit_phone"); assert.equal(pose("△ 林主播低頭滑手機。\n林主播：我知道，等一下就好了。", "ACT01"), "sit_phone", "第一句還低著頭講");
    assert.equal(run("鏡頭：正面主鏡，不動。\n△ 林主播坐在主播位，低頭滑手機。\n林主播：等一下。\n△ 林主播在畫面外左邊，手在揮動。\n林主播：好了沒？").lines[1].face, "offl", "拿著手機的人跑到畫面外，不能當掉");
    assert.equal(pose("△ 林主播低頭滑手機。\n林主播：我知道，等一下就好了。\n小安：真的嗎？\n△ 林主播又滑了幾下手機。\n林主播：真的，我等一下就過去找你了。", "ACT01"), "sit_phone", "又低頭去滑，就重算");
    const alone = run("鏡頭：正面主鏡，不動。\n△ 林主播坐在主播位，低頭滑手機。\n林主播：怎麼還沒回，不是說好了嗎。\n林主播：我都已經傳了三則訊息過去了。").cuts; assert.equal(alone[alone.length - 1].block.last[0].pose, "sit_phone", "自言自語");
    /* 紙和麥克風也一樣：抬頭、轉頭都還拿著；看完旁邊又轉回鏡頭，就是看鏡頭 */
    assert.equal(pose("△ 林主播拿著稿子。\n△ 林主播抬起頭。", "ACT01"), "sit_hold"); assert.match(pose("△ 林主播拿著稿子。\n△ 林主播轉頭向左。", "ACT01"), /^sit_hold_[lr]$/); assert.equal(pose("△ 林主播拿著稿子。\n△ 林主播把稿子放回桌上。", "ACT01"), "sit_read");
    assert.equal(pose("△ 林主播拿著麥克風。\n△ 林主播轉頭看向小安，又轉回鏡頭。", "ACT01"), "sit_mic"); assert.equal(pose("△ 林主播拿著麥克風，轉頭看著小安。\n△ 小安點點頭，沒有出聲，站在那裡等她。\n林主播（播報）：各位觀眾晚安，歡迎收看今天的晚間新聞。\n林主播（播報）：首先帶您關心今天的天氣。", "ACT01"), "sit_mic", "播報的時候看鏡頭");
  },
  "伸手、摀臉、擦眼淚、拿麥克風、按肚子、拿著紙、身體往前：看得懂，坐著站著各一種；沒在做的不算": () => {
    const last = (t, who) => { const c = run("鏡頭：正面全景，固定。\n" + t).cuts, p = c[c.length - 1].block.last.find((x) => x.who === who); return p.pose.replace(/_[lr]$/, ""); };
    const sat = (w) => last(`△ 林主播在主播位，小安在桌子左邊。\n△ 林主播${w}。`, "ACT01"), up = (w) => last(`△ 小安站在桌子左邊，林主播在主播位。\n△ 小安${w.replace(/小安/g, "林主播")}。`, "ACT02");
    for (const [pose, words] of Object.entries({
      reach: ["把稿子遞給小安", "把一疊紙塞給小安", "伸手接住那張紙", "接過小安手上的紙", "拍了拍小安的肩膀", "指著大螢幕", "推開小安", "伸手抓向桌上的手機", "手指著螢幕上的字"],
      cover: ["把臉埋進手掌", "雙手摀著臉", "把手機按在臉上", "抱著頭"], wipe: ["摀住嘴巴", "擦掉眼角的眼淚", "揉了揉太陽穴", "扶著額頭", "擦了擦額頭上的汗"], mic: ["拿著麥克風", "對著麥克風唱歌"],
      belly: ["雙手按著肚子", "抓著肚子"], hold: ["手裡抓著幾張紙", "拿著一疊文件", "捧著稿子", "看著手上的稿子"], fwd: ["身體往前傾", "整個人往前湊"], wave: ["雙手比劃", "手在半空中揮動", "揮手"], phone: ["抓起手機", "手指在螢幕上滑", "放下稿子，拿起手機"], arms: ["雙手抱胸", "手叉在胸前"] }))
      for (const w of words) assert.deepEqual([sat(w), up(w)], ["sit_" + pose, pose === "phone" ? "stand_phone" : pose], w);
    for (const w of ["伸了個懶腰", "擦桌子", "麥克風在桌上", "手上沒有稿子", "把手機放在桌上", "把稿子往桌上一放", "快速按幾下手機，然後把手機重重放在桌上", "拿起杯子喝了一口，放回桌上"]) assert.deepEqual([sat(w), up(w)], ["sit_read", "stand"], w);
    assert.equal(sat("拆掉領口的麥克風"), "sit_collar"); assert.doesNotMatch(sat("撐住桌子，臉孔扭曲"), /chin/); assert.doesNotMatch(sat("身體一僵，眼睛盯著小安手上的紙"), /hold/, "紙在小安手上"); assert.deepEqual(["把手機放到耳邊", "托著下巴", "拿筆在紙上劃線", "拿著稿子，把手機放下"].map(sat), ["sit_call", "sit_chin", "sit_write", "sit_hold"], "攝影棚也有這幾種"); assert.deepEqual([up("接電話"), up("低頭道歉")], ["phone_ear", "bow"]); assert.equal(up("手撐著桌子"), "stand_desk"); assert.deepEqual([sat("手指在報表上劃過"), up("翻找桌上的文件")], ["sit_down", "stand_paper"]);
  },
  "手上拿著東西的人，頭一樣轉過去看對方；放下手、換地方、坐下來都跟著變": () => {
    const s = run("鏡頭：正面主鏡，固定。\n△ 林主播在主播位，右手拿著麥克風。\n林主播（播報）：各位觀眾晚安，歡迎收看晚間新聞。\n△ 小安從門口衝到林主播旁邊，手上抓著稿子。\n小安（急）：稿子反了！\n林主播（小聲）：你怎麼不早講？\n△ 小安拍了拍林主播的肩膀。\n林主播（播報）：接下來看一則地方消息，請看記者的報導。");
    const by = (c, who, k = "last") => (c.block[k].find((p) => p.who === who) || {}).pose || "", talk = (t) => s.cuts.find((c) => SD.linesIn(s.lines, c.in, c.out).some((l) => (l.text || "").includes(t)));
    assert.equal(by(s.cuts[0], "ACT01"), "sit_mic"); assert.match(by(talk("稿子反了"), "ACT02"), /^hold(_[lr])?$/); assert.match(by(talk("早講"), "ACT01"), /^sit_mic_[lr]$/, "拿著麥克風，頭要轉向旁邊的人");
    const end = s.cuts[s.cuts.length - 1]; assert.equal(by(end, "ACT01"), "sit_mic", "播報的時候看鏡頭，麥克風還拿著");
    /* 轉的方向：頭轉過去之後，臉離對方比身體的方向近 */
    const c = talk("早講"), cam = S.cams.find((x) => x.id === c.cam), spots = PV.scene(S, c.block.last.map((p) => ({ ...p, who: { height: 165, sex: "F" } })), cam, "L1").spots, [a, b] = ["ACT01", "ACT02"].map((id) => spots[c.block.last.findIndex((p) => p.who === id)]);
    const gap = (yaw) => { const to = (Math.atan2(a.head[0] - b.head[0], b.head[1] - a.head[1]) * 180) / Math.PI; return Math.abs((((to - yaw + 540) % 360) + 360) % 360 - 180); }; assert(gap(a.look) + 15 < gap(a.yaw), `看著 ${a.look}，身體 ${a.yaw}`);
    /* 走到別的地方還拿著，坐下來就換成坐著的；臉埋進手裡只撐那一個 cut */
    const w = run("鏡頭：座位\n△ 小安坐在靠走道的座位，手裡拿著文件。\n△ 小安站起來，走到主管室門口。\n小安：這份要簽名，你有空的時候看一下。\n△ 小安走回靠走道的座位坐下。\n△ 小安把臉埋進手掌。\n小安：我今天真的好累，一點力氣都沒有了。\n小安：算了，明天再說，先把這份印出來。", "SET31"), all = w.cuts.flatMap((x) => [by(x, "ACT02", "first"), by(x, "ACT02")]);
    assert(all.includes("sit_hold") && all.includes("hold") && all.includes("sit_cover"), all.join("、")); assert(all.lastIndexOf("hold") < all.lastIndexOf("sit_hold"), "坐下來還是站著拿：" + all.join("、")); assert.notEqual(all[all.length - 1], "sit_cover", "臉一直埋著");
  },
  "轉頭看誰就看著誰；先低頭、後來才看人，最後是看著人；還沒進來的人不看": () => {
    const end = (t, who = "ACT01") => { const c = run("鏡頭：正面全景，固定。\n△ 林主播在主播位，小安在桌子左邊。\n" + t).cuts; return c[c.length - 1].block.last.find((x) => x.who === who).pose; };
    for (const w of ["林主播轉頭看小安。", "林主播的手指停在紙上，眼睛轉向小安。", "小安走近一步。\n△ 林主播抬頭看她。"]) assert.equal(end("△ " + w), "sit_left", w);
    assert.equal(end("△ 林主播低頭看著小安手上的紙。"), "sit_down"); assert.equal(end("△ 林主播把紙遞給小安。"), "sit_reach_r");
    /* 自言自語：下一個開口的人還沒走進來，不要看著空的走道 */
    const s = run("鏡頭：座位\n△ 小安坐在靠走道的座位。\n小安（小聲）：怎麼還沒回……明明剛剛還在線上。\n△ 阿德從辦公區走道走過來，走到靠走道的座位旁邊。\n阿德：怎麼了？一直盯著手機？\n小安：他都不回我訊息。", "SET31"), first = s.cuts[0].block;
    assert(!/_[lr]$/.test(first.first[0].pose) && !/_[lr]$/.test(first.last.find((p) => p.who === "ACT02").pose), "自言自語看著空的地方：" + JSON.stringify(first)); const last = s.cuts[s.cuts.length - 1].block.last; assert.match(last.find((p) => p.who === "ACT02").pose, /_[lr]$/, "他來了就看著他");
    assert(!/^sit/.test(last.find((p) => p.who === "ACT03").pose), "走到座位旁邊，不是坐下去");
  },
  "打字的手停住、低頭又抬起頭、轉過去又轉回鏡頭：看最後的樣子": () => {
    const end = (t, set, who = "ACT01") => { const s = run(t, set), c = s.cuts[s.cuts.length - 1]; return c.block.last.find((p) => p.who === who).pose; };
    assert.equal(end("鏡頭：正面主鏡，不動。\n△ 林主播在主播位，低頭看稿，又抬起頭。"), "sit_read");
    assert.equal(end("鏡頭：正面主鏡，不動。\n△ 林主播在主播位，轉頭向左，又轉回鏡頭。"), "sit_read");
    assert.equal(end("鏡頭：正面主鏡，不動。\n△ 林主播在主播位，抬頭看了一眼，又低頭看稿。"), "sit_down");
    assert.equal(end("鏡頭：兩個窗口，不動。\n△ 林主播在二號窗口的行員的位子，低頭打字。\n△ 林主播打字的手突然停住，頭慢慢抬起來。", "SET21"), "sit_hands");
    assert.equal(end("鏡頭：兩個窗口，不動。\n△ 林主播在二號窗口的行員的位子，低頭打字。\n△ 林主播皺了一下眉頭。", "SET21"), "sit_type", "沒說停，就還在打字");
    assert.equal(end("鏡頭：正面全景，不動。\n△ 小安站在桌子左邊，轉頭向左。", "", "ACT02"), "look_r", "站著的人也會轉頭，左是畫面的左邊");
    /* 存摺、證件這種小東西，寫到的那個 cut 拿著就好；一路拿著的話，後面的「低頭看螢幕」就擺不出來。站直就是站起來 */
    const clerk = "鏡頭：櫃檯正面，不動。\n△ 林主播在二號窗口的行員的位子，手上抓著阿德的證件。";
    assert.equal(end(clerk, "SET21"), "sit_hold"); assert.equal(end(clerk + "\n（停 3 秒）\n△ 林主播低頭看著螢幕，手微微發抖。", "SET21"), "sit_down"); assert.equal(end(clerk.replace("證件", "文件") + "\n（停 3 秒）\n△ 林主播低頭看著螢幕。", "SET21"), "sit_hold", "一疊文件還是一路拿著");
    assert.equal(end("鏡頭：櫃檯正面，不動。\n△ 林主播在二號窗口的行員的位子，低頭打字。\n△ 林主播突然站直。", "SET21"), "stand");
  },
  "從門口走到他旁邊，就不會還站在門口；坐在沒有椅子的地方，講一聲": () => {
    const s = run("鏡頭：從櫃檯裡看訪客，不動。\n△ 小安坐在櫃檯前的訪客的位子，抓著手機。\n△ 林主播從玻璃門口走進來，走到小安旁邊。\n林主播：還在等嗎？", "SET31"), k = s.cuts.length - 1;
    assert.deepEqual(s.at(k, "last").map((x) => x.split(":")[0]), ["小安@櫃檯前的訪客", "林主播@櫃檯前的訪客"]);
    assert.deepEqual(s.odd.map((x) => [x.who, x.mark, !!x.chair]), [["ACT02", "visitor", true]]);
    assert.deepEqual(run("鏡頭：正面全景，不動。\n△ 林主播坐在主播位。\n△ 小安坐在副位。").odd, []);
  },
  "路人、有人、門、電話在動：不會算到前面那個演員頭上": () => {
    const s = run("鏡頭：正面全景，不動。\n△ 林主播坐在主播位，低頭看稿。\n△ 路人衝到桌子右邊。\n路人：借過。\n△ 導播走到桌子左邊揮手。\n△ 有人從門口衝到桌子前面，撞到她。\n△ 門打開。");
    for (const c of s.cuts) assert.deepEqual([c.who, c.block.last.map((p) => p.mark)], [["ACT01"], ["seat"]], c.act);
    const t = run("鏡頭：正面全景，不動。\n△ 林主播坐在主播位。\n△ 有人敲門，林主播抬頭。\n△ 小安站在桌子右邊。低頭滑手機。"), k = t.cuts.length - 1;
    assert.deepEqual(t.at(k, "last"), ["林主播@主播位:坐著播報", "小安@桌子右邊:站著滑手機"]);
  },
  "台詞只有「……」：就是沒有說話，不會拿去唸，人還是在畫面裡": () => {
    const s = run("鏡頭：正面主鏡，不動。\n△ 林主播坐在主播位。\n林主播（氣音）：……\n林主播（愣住，看鏡頭）：…？！\n導播（畫面外左邊，急）：……\n林主播（喘）：……\n林主播：我……沒事。"), said = s.lines.filter((x) => x.kind === "say");
    assert.deepEqual(said.map((x) => x.text), ["我……沒事。"]); assert.deepEqual(s.lines.filter((x) => x.kind === "breath").map((x) => name(x.who) + x.text), ["林主播喘"]);
    const acts = SD.layout(SD.parseScript("林主播（氣音）：……\n林主播（愣住，看鏡頭）：…？！\n導播（畫面外左邊，急）：……\n林主播：我……（停 1 秒）沒事。", P)).acts.map((x) => x.text); assert.deepEqual(acts, ["林主播沒有說話", "林主播愣住，看鏡頭，沒有說話"]);
    assert(s.cuts.some((c) => /沒有說話/.test(c.act)), "看得到在分鏡上：" + s.cuts.map((c) => c.act).join("｜"));
  },
  "擺著的樣子不空等，走一段路才花時間": () => {
    const at = (act) => run(`△ ${act}\n林主播：各位觀眾晚安，歡迎收看晚間新聞。`).lines[0].at, held = at("林主播在主播位，雙手撐著桌子，眼睛盯著前方，桌上放著一杯喝到一半的咖啡。"), small = at("林主播身體僵住，眼睛轉向右邊，嘴巴微開。"), walk = at("小安從門口走進來，走到桌子右邊，把一疊厚厚的稿子放在桌上。");
    assert(held <= 1.1, "開場空等 " + held); assert(small > 1.5 && small < 2.6, "小動作 " + small); assert(walk > 3.2 && walk < 4.5, "走過來 " + walk);
    assert(at("小安把稿子放在桌上。") > at("稿子放在桌上，旁邊還有一杯咖啡。"), "「把稿子放在桌上」是動作，「稿子放在桌上」是擺著");
  },
  "沒寫鏡頭的劇本，跟以前一樣排": () => {
    const s = run("△ 林主播把稿子對齊。\n林主播（播報）：各位觀眾晚安，歡迎收看晚間新聞。\n導播（畫面外左邊，急）：稿子反了。");
    assert(s.cuts.every((c) => !c.cam && !c.block)); assert.deepEqual(s.odd, []);
  },
  "店裡才有的動作：刷條碼、拉花、捧著杯子、舉啞鈴、扛槓鈴": () => {
    for (const [set, cam, mark, act, pose] of [
      ["SET41", "取貨櫃檯", "櫃檯人員", "拿起包裹刷條碼", "scan"], ["SET41", "走道裡找包裹", "左邊走道，面向架子", "抱著一個紙箱", "hold_box"],
      ["SET51", "咖啡機後的店員", "咖啡機後的店員", "低頭做一杯拿鐵拉花", "pour"], ["SET51", "靠牆的位子", "靠牆的皮長椅", "兩手捧著咖啡，沒有喝", "sit_cup"], ["SET51", "取餐區", "取餐區", "喝了一口咖啡", "drink"], ["SET51", "員工休息室", "休息室的圓凳", "扒了兩口飯", "sit_eat"],
      ["SET61", "啞鈴椅", "啞鈴椅", "舉著啞鈴，臉很紅", "sit_curl"], ["SET61", "啞鈴椅", "啞鈴椅", "把啞鈴往上推，推啞鈴推到手抖", "sit_press"], ["SET61", "啞鈴架前", "啞鈴架前", "拿起一對啞鈴", "db_hang"], ["SET61", "深蹲架", "深蹲架前", "把槓鈴扛在肩上", "bar_back"], ["SET61", "深蹲架", "深蹲架前", "握著架上的槓", "bar_grip"], ["SET61", "坐在跳箱上休息", "跳箱上", "撐著膝蓋喘氣", "sit_rest"]]) {
      const short = mark.split(/[，,]/)[0], s = run(`鏡頭：${cam}，不動。\n△ 小安在${short}，${act}。\n小安：你怎麼在這裡？`, set), l = s.cuts[0].block.first;
      assert.deepEqual(l.map((p) => p.pose), [pose], `${set} ${mark}：${act}`);
    }
  },
  "每個場景：每個機位、每個位置都走一次": () => {
    let n = 0;
    for (const set of [null, ...ST.all().map((x) => x.id)]) {
      const K = set ? ST.kit(set) : hall, short = (m) => m.name.split(/[，,]/)[0];
      for (const c of K.S.cams) for (const m of K.marks(c.id)) { const s = run(`鏡頭：${c.name}，不動。\n△ 阿德衝到${short(m)}，停住。\n阿德：你怎麼在這裡？我找你找很久了。`, set), k = s.cuts.length - 1; n++;
        assert.equal(s.cuts[0].cam, c.id, c.name);
        const same = K.S.marks.find((x) => short(x) === short(m));                 /* 兩個位置前面的名字一樣，就是前一個 */
        if (K.sees(c.id, same.id)) assert.deepEqual(run(`鏡頭：${c.name}，不動。\n△ 阿德${same.sit ? "坐" : "站"}在${short(m)}，低頭滑手機。\n阿德：你怎麼在這裡？`, set).cuts[0].block.first.map((p) => p.mark), [same.id], `${c.name} ${m.name}：本來就在那裡的人，一開始就要在`);
        const half = !K.head(c.id, same.id) && K.marks(c.id).some((x) => K.head(c.id, x.id));      /* 他在那裡講話，看不到臉要講一聲。整個機位只拍手的不用 */
        if (K.sees(c.id, same.id)) { assert.deepEqual([s.odd.map((x) => !!x.half), s.cuts[k].block.last.map((p) => p.mark)], [half ? [true] : [], [same.id]], `${c.name} ${m.name}`); assert.deepEqual(s.cuts[0].block.first, [], `${c.name} ${m.name}`); } else assert.equal(s.odd.length, 1, `${c.name} ${m.name}`); }
    }
    if (loud) console.log(n + " 種都走過");
  },
  "平常怎麼叫那個位子都認得：「第一張桌」「攤子後面」「沙發」；同一桌先坐空的，坐她對面就真的在對面": () => {
    let n = 0;
    for (const set of ["SET01", ...ST.all().map((x) => x.id)]) {
      const K = set === "SET01" ? hall : ST.kit(set), calls = ST.calls(set), mark = (id) => K.S.marks.find((m) => m.id === id); assert(calls.length > 5, set);
      assert.equal(new Set(calls.map((x) => x.name)).size, calls.length, set + " 同一個叫法寫了兩次");
      for (const { name, any } of calls) {
        assert(any.every(mark), `${set} 的「${name}」指到不存在的位置 ${any}`);
        for (const c of K.S.cams) for (const sit of [true, false]) {
          const fit = any.filter((id) => !!mark(id).sit === sit), to = (fit.length ? fit : any).filter((id) => K.sees(c.id, id)); if (!to.length || (sit && !fit.length) || (!sit && K.S.marks.some((m) => m.name.split(/[，,]/)[0] === name))) continue; n++;      /* 全名本來就是這樣的（會客沙發）：站著的照原本的算，上一條測過了 */
          const b = run(`鏡頭：${c.name}，不動。\n△ 阿德${sit ? "坐" : "站"}在${name}，低頭滑手機。\n阿德：你怎麼在這裡？`, set === "SET01" ? null : set).cuts[0].block.first;
          assert.deepEqual(b.map((p) => [p.mark, /^sit/.test(p.pose)]), [[to[0], sit]], `${set} ${c.name}：${sit ? "坐" : "站"}在${name}`);
        }
      }
    }
    if (loud) console.log(n + " 種都走過");
    const at = (t, set, cam, w = "last") => { const s = run(`鏡頭：${cam}，不動。\n` + t + "\n林主播：好。", set), c = s.cuts[s.cuts.length - 1]; return Object.fromEntries((c.block[w] || []).map((p) => [{ ACT01: "主", ACT02: "安", ACT03: "德" }[p.who] || p.who, p.mark + (/^sit/.test(p.pose) ? "" : " 站")])); }, shop = ["SET71", "從騎樓看整間店"], hallway = ["SET13", "會客沙發"];
    for (const [t, want, where = shop] of [
      ["△ 林主播和小安坐在第一張桌吃麵。", { 主: "near", 安: "near2" }], ["△ 林主播、小安面對面坐在門口那桌。", { 主: "near", 安: "near2" }], ["△ 林主播坐在第一張桌，低頭滑手機。\n△ 小安走進來，坐到第一張桌。", { 主: "near", 安: "near2" }],
      ["△ 林主播坐在第一張桌。\n△ 小安走進來，在她對面坐下。", { 主: "near", 安: "near2" }], ["△ 林主播坐在第二張桌。小安坐到林主播旁邊。", { 主: "eat", 安: "eat2" }], ["△ 林主播坐在第一張桌，小安坐在靠牆那桌。", { 主: "near", 安: "eat" }],
      ["△ 林主播坐在第一張桌。\n△ 小安把麵端到第一張桌。", { 主: "near", 安: "gate 站" }], ["△ 林主播坐在第一張桌。\n△ 小安走到第一張桌，把麵放下。", { 主: "near", 安: "gate 站" }], ["△ 林主播坐在第一張桌，把包包丟在第二張桌。", { 主: "near" }],
      ["△ 林主播和小安坐在會客沙發上聊天。", { 主: "guest", 安: "guest2" }, hallway], ["△ 林主播窩在沙發裡。小安一屁股坐在她旁邊。", { 主: "guest", 安: "guest2" }, hallway], ["△ 林主播坐在沙發上。\n△ 小安站在沙發旁邊。", { 主: "guest", 安: "guest 站" }, hallway]
    ]) assert.deepEqual(at(t, where[0], where[1]), want, t);
    assert.deepEqual(at("△ 林主播坐在那邊發呆。", ...shop), { 主: "eat" }, "坐著的人一定給椅子，不會站到老闆的位子");
    assert.deepEqual(at("△ 林主播坐在主播位，伸手在桌子邊比劃。", null, "正面主鏡"), { 主: "seat" }, "手伸過去，人沒有過去"); assert.deepEqual(at("△ 林主播坐在主播位。小安跟林主播要手機。", null, "正面主鏡"), { 主: "seat" }, "「跟」不一定是一起");
    const odd = run("鏡頭：辦公室全景，不動。\n△ 林主播坐在沙發上，低頭看手機。\n林主播：好。", "SET13").odd; assert.deepEqual(odd.map((x) => [x.mark, x.try]), [["guest", ["C"]]], "拍不到沙發要講，也要講得出哪個機位拍得到坐著的人");
    /* 站的地方前面沒有桌子，拍桌也要看得到，只撐那一個 cut。坐著的手放桌上 */
    const slap = run("鏡頭：從座位看講台，固定。\n△ 阿德站在講台上，一掌拍在講桌上，筆筒倒了。\n阿德：通通不准講話！\n（停 2 秒）\n△ 阿德把單子收好。\n阿德：我走了。", "SET11").cuts; assert.deepEqual([slap[0].block.last[0].pose, slap[slap.length - 1].block.last[0].pose.startsWith("slam")], ["slam", false]); assert.doesNotMatch(run("鏡頭：從座位看講台，固定。\n△ 阿德站在講台上，兩手放在桌上。\n阿德：好。", "SET11").cuts[0].block.first[0].pose, /slam/); assert.match(run("鏡頭：從講台看學生，不動。\n△ 小安坐在第一排的座位，一掌拍在桌上。\n小安：你說什麼！", "SET11").cuts[0].block.last[0].pose, /^sit_hands/);
    const boss = run("鏡頭：攤頭的老闆，不動。\n△ 阿德站在攤子後面煮麵。\n阿德：等一下。", "SET71").cuts[0].block.first[0]; assert.deepEqual([boss.mark, boss.pose], ["boss", "counter"]);
    assert.equal(run("鏡頭：洗碗的地方，不動。\n△ 阿德在水槽前洗碗。\n阿德：等一下。", "SET71").cuts[0].block.first[0].pose, "wash");
  },
  "平常講話是看著對方；播報、打招呼、接著往下播的才對鏡頭": () => {
    const s = run("鏡頭：正面全景，不動。\n△ 林主播坐在主播位。小安在副位。\n林主播（播報）：各位觀眾晚安。\n（吸一口氣）\n林主播：接下來看天氣。\n小安：主播，稿子反了。\n林主播：你剛剛怎麼不講？\n林主播（強裝鎮定）：先進一段廣告。\n小安（看鏡頭）：那我先走了。\n林主播（看右邊）：欸。");
    assert.deepEqual(s.lines.map((l) => l.face), ["cam", "cam", "cam", "mate", "mate", "cam", "cam", "right"]);
    assert.deepEqual(run("林主播（轉頭向左）：欸。\n林主播（看著右邊）：欸。\n林主播（站在桌子右邊，急）：欸。\n林主播（低頭）：欸。").lines.map((l) => l.face), ["left", "right", "mate", "down"]);
    const face = (x) => run("△ 林主播坐在主播位。小安在副位。\n小安：" + x).lines[0].face;
    for (const x of ["各位觀眾晚安。", "觀眾朋友大家好。", "謝謝大家的收看。", "歡迎回到現場。"]) assert.equal(face(x), "cam", x);
    for (const x of ["溫馨？你播到哪裡，觀眾就看到哪裡。", "觀眾們都說今天的收視率很慘。", "你有在收看嗎？", "現場的觀眾都走光了。"]) assert.equal(face(x), "mate", x + "：講到觀眾，不是在跟觀眾講");
    const k = s.cuts.findIndex((c) => SD.linesIn(s.lines, c.in, c.out).some((l) => l.text.includes("稿子反了")));
    assert.deepEqual([s.at(k, "last"), s.at(0, "last")].map((l) => l.map((x) => x.split(":")[1])), [["轉向畫面右邊", "轉向畫面左邊"], ["坐著播報", "坐著播報"]], "講話的看對方、聽的也看他；播報的時候不轉");
  },
  "講完話、在旁邊聽的人，不會一直擺著講話的手勢": () => {
    const s = run("鏡頭：正面全景，不動。\n△ 林主播坐在主播位。小安站在桌子右邊。\n小安：主播，你的稿子呢？我找了整個早上，連更衣室都翻過了。\n林主播：在你手上，你自己看一下，不要每次都來問我這種問題，好不好？"), pose = (i, w) => s.at(i, w).find((x) => x.startsWith("小安")).split(":")[1];
    assert(s.cuts.length > 1); assert.equal(pose(0, "first"), "站著講話"); assert.equal(pose(s.cuts.length - 1, "last"), "站著");
  },
  "換到拍不到他的機位：站著的人移到看得到的空位，還是站著，而且講一聲": () => {
    const s = run("鏡頭：正面全景，不動。\n△ 林主播坐在主播位。\n△ 蒙面男從門口走進來，走到桌子右邊停下。\n蒙面男：繼續播。\n鏡頭：手機側拍，手持。\n△ 蒙面男把一張紙放在桌上。\n蒙面男（輕聲威脅）：照著唸。"), k = s.cuts.length - 1, him = s.cuts[k].block.last.find((p) => p.who === "ACT04");
    assert.deepEqual([him.mark, /^sit/.test(him.pose)], ["seat2", false], "不會變成坐在副位上"); assert.deepEqual(s.odd.map((x) => [x.who, x.mark, x.moved]), [["ACT04", "deskR", "seat2"]]);
  },
  "拍不到的人不塞進畫面；整個 cut 都拍不到人就是空景": () => {
    const s = run("鏡頭：正面主鏡，不動。\n△ 林主播坐在主播位。\n林主播（播報）：各位觀眾晚安。\n△ 蒙面男從門口走進來，走到桌子右邊停下。\n林主播（播報）：接下來看天氣。");
    assert(s.cuts.every((c) => !c.who.includes("ACT04"))); assert.deepEqual(s.odd.map((x) => [x.who, x.mark, x.cam]), [["ACT04", "deskR", "A"]]);
    const t = run("鏡頭：大廳全景，不動。\n△ 大廳空空的，號碼機的燈一閃一閃。", "SET21"); assert.deepEqual([t.cuts[0].who, t.cuts[0].block, t.odd], [[], { first: [], last: [] }, []]);
    const u = run("鏡頭：櫃檯正面，不動。\n△ 小安坐在二號窗口的行員的位子。\n小安：下一位。\n鏡頭：大廳全景，不動。\n小安（大聲）：下一位！", "SET21"), k = u.cuts.length - 1;
    assert.deepEqual([u.cuts[k].who, u.cuts[k].block.last, u.lines[1].face, u.odd.map((x) => [x.who, x.mark, x.none])], [[], [], "offl", [["ACT02", "teller", true]]], "她在講話、鏡頭拍不到她：變成畫面外的聲音，要講一聲");
  },
  "整場講話都看不到表情的人（臉太小、一直背對）：講一聲是誰、換哪個機位": () => {
    const odd = (s) => s.odd.filter((x) => x.faint).map((x) => [x.cam, x.all && [x.all.cam, x.all.who || "", x.all.mark || ""], x.faint.map((p) => [p.who, p.mark, p.why, p.try])]);
    const bank = (cam, more = "") => run(`鏡頭：${cam}，固定。\n△ 小安坐在二號窗口的行員的位子，低頭打字。\n△ 阿德從大門口走到二號窗口的客人的位子，拿著存摺。\n阿德：我要領錢。\n小安：好，請稍等一下。\n${more}阿德：我有點趕時間。\n小安：這邊要再簽一個名。`, "SET21");
    assert.deepEqual(odd(bank("兩個窗口")), [["A3", null, [["ACT02", "teller", "small", ["A"]], ["ACT03", "cust", "back", ["B2"]]]]], "沒有一個機位兩個人的臉都看得到，就一人一個");
    assert.deepEqual(odd(bank("兩個窗口", "鏡頭：從櫃檯裡看客人，固定。\n")), [], "開場用遠的，後面有換到看得清楚的，就不用講");
    const desk = (cam, to, ...said) => run([`鏡頭：${cam}，固定。`, "△ 林主播坐在主播位，低頭看稿子。", `△ 阿德走到${to}。`, ...said].join("\n")), four = ["阿德：今天收視率很差。", "林主播：哪一段最差？", "阿德：下午那段。", "林主播：好，我知道了。"];
    assert.deepEqual(odd(desk("正面全景", "桌子右邊", ...four)).map((x) => x.slice(0, 2)), [["A2", ["C", "ACT03", "deskL"]]], "整場換一個機位就都看得到，最多請一個站著的人換位置");
    assert.deepEqual(odd(desk("側面", "桌子左邊", ...four)), [], "看得清楚的不用講");
    assert.deepEqual(odd(desk("正面全景", "桌子右邊", ...four.slice(0, 2))), [], "一人只講一句：開場用全景很平常");
    assert.deepEqual(PV.faces(S, ["seat", "deskR", "seat2", "deskL"].map((m) => ({ who: { height: 165, sex: "F", build: {} }, mark: m, pose: /^seat/.test(m) ? "sit" : "stand" })), S.cams.find((c) => c.id === "C")), ["", "back", "out", ""], "側面：副位的臉被畫面邊邊切掉一半，不算看得到");
  },
  "站在拍不到的地方做的動作不會畫出來：講一聲，再講哪個機位拍得到": () => {
    const desk = (...rest) => run(["鏡頭：側面，固定。", "△ 林主播坐在主播位。", "△ 阿德從更衣室門口走到桌子右邊，手裡拿著報表。", "阿德：今天收視率很差。", "鏡頭：正面半身，固定。", "林主播：是喔。", ...rest].join("\n")), odd = (s) => s.odd.filter((x) => x.unseen).map((x) => [s.cuts.find((c) => c.id === x.cut).act, x.who, x.mark, x.cam, x.try]);
    const s = desk("△ 阿德把報表丟在桌上，拍了一下桌子。", "阿德：下次再這樣就換人。", "△ 阿德抓了抓頭。", "林主播：好，我知道了。");
    assert.deepEqual(odd(s), [["阿德把報表丟在桌上，拍了一下桌子。", "ACT03", "deskR", "A3", ["A2", "C"]]], "同一個人在同一個地方只講一次"); assert(s.cuts.filter((c) => c.cam === "A3").every((c) => !c.who.includes("ACT03")));
    assert.deepEqual([odd(desk("△ 林主播低頭看稿子。")), odd(desk("△ 阿德在畫面外敲桌子。")), odd(desk("△ 阿德走出去。"))], [[], [], []], "拍得到的、劇本自己寫畫面外的、走掉的，都不用講");
  },
  "換到拍不到他的機位：只跟同一種位置互換，行員不會跑去客人那邊，客人不會坐到行員的椅子上": () => {
    const all = (s) => s.cuts.flatMap((c) => c.block.first.concat(c.block.last)).map((p) => p.who + "@" + p.mark), moved = (s) => s.odd.filter((x) => x.moved).map((x) => [x.who, x.mark, x.moved]);
    const desk = run("鏡頭：從櫃檯裡看訪客，固定。\n△ 小安坐在櫃檯人員的位子，低頭打字。\n△ 阿德從玻璃門口走到櫃檯前的訪客的位子。\n阿德：不好意思，我找陳經理。\n△ 小安沒停手，繼續打字。\n小安：他在開會。", "SET31");
    assert(all(desk).every((x) => x.startsWith("ACT03"))); assert.deepEqual([moved(desk), desk.odd.map((x) => [x.who, x.mark, x.go, x.try]), desk.lines[1].face], [[], [["ACT02", "recep", false, ["A", "A2"]]], "offl"], "她在鏡頭這一側的櫃檯裡：只聽得到聲音，講一聲哪個機位拍得到她");
    const wait = run("鏡頭：大廳全景，固定。\n△ 小安坐在二號窗口的行員的位子。\n△ 阿德坐在等候椅，低頭看手機。\n小安：下一位。\n△ 阿德站起來，舉手。", "SET21"); assert(!all(wait).some((x) => x.startsWith("ACT03@teller"))); assert.deepEqual(moved(wait), []);
    const eat = run("鏡頭：座位，固定。\n△ 小安坐在靠窗的座位吃泡麵。\n小安：這碗也太燙了吧，我等一下還要開會，根本來不及吃完。\n△ 小安低頭喝湯。\n小安：算了，先不管了。", "SET31"); assert.deepEqual(moved(eat), [["ACT02", "desk3", "desk1"]], "座位換座位可以，換了要講");
  },
  "要站在那個東西前面才做得到的事，人會走過去": () => {
    const s = run("鏡頭：從座位看講台，不動。\n△ 阿德在講台上，低頭整理講義。\n△ 阿德轉身擦黑板。\n阿德：明天要考試。", "SET11");
    assert.deepEqual([s.at(0, "first"), s.at(0, "last")], [["阿德@講台上:站著收稿子"], ["阿德@黑板前:寫黑板"]]);
  },
  "喝水、踮腳、蓋章、數錢、吃便當都看得懂；「沒喝」「吃驚」不算": () => {
    for (const [set, cam, act, pose] of [["SET61", "坐在跳箱上休息", "坐在跳箱上，拿水壺喝水", "sit_drink"], ["SET41", "走道裡找包裹", "在左邊走道，踮腳找包裹", "reach_up"], ["SET21", "櫃檯正面", "坐在二號窗口的行員的位子，低頭蓋章", "sit_write"], ["SET21", "櫃檯正面", "坐在二號窗口的行員的位子，低頭數鈔票", "sit_down"],
      ["SET51", "員工休息室", "坐在休息室的圓凳，低頭吃便當", "sit_eat"], ["SET51", "員工休息室", "坐在休息室的圓凳，吃驚地看著手機", "sit_phone"], ["SET51", "員工休息室", "坐在休息室的圓凳，沒喝咖啡，盯著牆", "sit_hands"]])
      assert.deepEqual(run(`鏡頭：${cam}，不動。\n△ 小安${act}。`, set).cuts[0].block.last.map((p) => p.pose), [pose], act);
  },
  "只有台詞、沒寫動作的 cut 也拍得成；什麼都沒有的才說缺動作": () => {
    const s = run("鏡頭：正面主鏡，不動。\n△ 林主播坐在主播位。\n林主播（播報）：市場旁邊的老水管又破了，附近兩百多戶從下午三點開始沒有水，水公司說最快要到半夜才修得好。"), lack = (i) => SD.missing(s, i, []).filter((x) => /動作|聲音/.test(x));
    assert(s.cuts.length > 1 && s.cuts.some((c) => !c.act)); s.lines.forEach((l) => (l.audio = "V1"));
    assert.deepEqual(s.cuts.map((c, i) => lack(i)), s.cuts.map(() => [])); s.lines = []; assert.deepEqual(s.cuts.map((c, i) => lack(i)), s.cuts.map((c) => (c.act ? [] : ["動作"])));
  },
  "照這裡的寫法寫的：一個字都不會動；零點幾秒也讀對": () => {
    const t = "鏡頭：正面主鏡，固定。右下角被螢幕擋到一點。\n△ 林主播坐在主播位，低頭對稿子。\n林主播（播報）：各位觀眾晚安。\n（停 0.5 秒）\n△ 小安從門口衝到桌子前面。\n小安（急，打斷）：稿子反了！\n（吸一口氣）\n林主播（強裝鎮定）：我們先看下一則。", g = SD.tidy(t, P, S.cams);
    assert.deepEqual([g.text, g.parts, g.aside, g.scenes], [t, [t], [], []]); assert.deepEqual(SD.parseScript(t, P, S.cams).filter((x) => x.type === "wait").map((x) => x.sec), [0.5]);
    for (const [w, sec] of [["（停頓）", 1], ["（停一下）", 1], ["【停頓】", 1], ["（沉默）", 2], ["（沉默三秒）", 3], ["（停頓 2 秒）", 2], ["（靜默五秒）", 5], ["△ 停頓兩秒。", 2]]) assert.deepEqual(SD.parseScript(`林主播：好。\n${w}\n小安：嗯。`, P, S.cams).slice(1, -1), [{ type: "wait", sec }], w);
    assert.deepEqual(SD.parseScript("林主播：我……（沉默三秒）沒事。", P, S.cams).map((x) => x.sec || x.text), ["我……", 3, "沒事。"], "寫在一句話中間也是停，不唸出來");
  },
  "聊天機器人寫的整份貼進來：標題、開場白、字幕不拍也不唸，都列得出來；分得出幾場": () => {
    const t = "好的！以下是根據您的想法寫的短劇劇本：\n\n# 《下播之後》\n\n**類型：** 職場\n\n## 登場人物\n- **林主播**：電視台主播，30 歲\n- **阿德**：導演，講話直接\n\n---\n\n### 第一場：攝影棚／夜／內\n\n（燈光漸暗，林主播還坐在主播台前。）\n\n**阿德**（拿著平板走過來）：今天的收視率出來了。\n\n**林主播**（抬頭，微笑）：怎麼樣？\n\n（沉默三秒）\n\n**阿德**：（嘆氣）零點三。\n\n*遠處傳來關燈聲*\n\n**林主播**（OS）：又是零點三。\n\n字幕：每個人都有自己的戰場\n\n### 第二場：咖啡店／日／內\n\n**旁白**：隔天早上，她一個人坐在角落。\n\n**林主播**：一杯熱美式，謝謝。\n\n---\n\n希望這個劇本符合您的需求！如果需要調整，請告訴我。";
    const g = SD.tidy(t, P, S.cams), read = (x) => SD.parseScript(x, P, S.cams), say = (x) => (x.type === "line" ? `${x.kind}:${x.name}:${x.face}:${x.text}` : x.sec || x.text);
    assert.deepEqual(read(t).map(say), ["燈光漸暗，林主播還坐在主播台前。", "阿德拿著平板走過來", "say:阿德:mate:今天的收視率出來了。", "林主播抬頭", "say:林主播:mate:怎麼樣？", 3, "say:阿德:mate:零點三。", "fx::mate:遠處傳來關燈聲", "say:林主播:offm:又是零點三。", "say:旁白:offm:隔天早上，她一個人坐在角落。", "say:林主播:mate:一杯熱美式，謝謝。"]);
    assert.equal(read(t).find((x) => x.text === "零點三。").lead, "嘆氣"); assert.deepEqual(g.scenes, ["攝影棚／夜／內", "咖啡店／日／內"]);
    assert.deepEqual([g.aside.map((x) => x.kind), g.aside.find((x) => x.kind === "字幕").text], [["說明", "標題", "介紹", "介紹", "字幕", "說明"], "每個人都有自己的戰場"]);
    assert.equal(g.parts.length, 2); assert.deepEqual(g.parts.flatMap(read), read(t), "拆開之後讀起來要一樣"); assert.deepEqual(SD.tidy(g.parts.join("\n\n"), P, S.cams).parts, g.parts, "整理過的再整理一次不會變");
    for (const x of ["類型： 職場", "登場人物", "字幕：每個人都有自己的戰場", "希望這個劇本"]) assert(g.parts.join("\n").includes("備註：" + x), "整份裡留著，寫成備註：" + x);
  },
  "分場的標題：外面包幾層符號都認得；底下沒內容的不算一場；第一場沒寫標題也算": () => {
    const g = (t) => SD.tidy(t, P, S.cams), head = (t) => { const x = g("小安：嗯。\n" + t + "\n小安：走吧。"); return x.parts.length === 2 ? x.parts[1].split("\n")[0] : x.parts.join("／"); };
    for (const t of ["### 第二場：更衣室／夜", "- ### 第二場：更衣室／夜", "> **第二場：更衣室／夜**", "1. ## 第二場：更衣室／夜", "**### 第二場：更衣室／夜**", "＃＃ 第二場：更衣室／夜", "=== 第二場：更衣室／夜 ===", "—— 第二場：更衣室／夜 ——"]) assert.equal(head(t), "場景：第二場：更衣室／夜", t);
    assert.equal(head("【第二場】更衣室／夜"), "場景：第二場 更衣室／夜");
    for (const t of ["> ---", "1. ---", "＊　＊　＊", "=====", "- - -"]) assert.deepEqual(g("小安：嗯。\n" + t + "\n小安：走吧。").parts, ["小安：嗯。\n小安：走吧。"], t + " 只是分隔線");
    const list = g("第一場：攝影棚\n第二場：更衣室\n\n第一場：攝影棚\n小安：晚安。\n第二場：更衣室\n內景 更衣室 - 夜\n小安：好累。");      /* 最前面列了大綱；同一場寫了兩行標題 */
    assert.deepEqual(list.scenes, ["攝影棚", "內景 更衣室 - 夜"]); assert.deepEqual(list.aside.map((x) => x.text), ["第一場：攝影棚", "第二場：更衣室"], "大綱不算一場，可是列得出來");
    assert.deepEqual(list.parts, ["備註：第一場：攝影棚\n備註：第二場：更衣室\n場景：第一場：攝影棚\n小安：晚安。", "場景：第二場：更衣室 內景 更衣室 - 夜\n小安：好累。"]);
    assert.deepEqual(g("鏡頭：正面主鏡。\n小安：晚安。\n\n第二場 更衣室\n小安：好累。").scenes, ["", "更衣室"], "先寫了一場，後面才接第二場");
    assert.deepEqual(g("旁白：那一年。\n第一場：攝影棚\n小安：晚安。").scenes, ["攝影棚"], "開場的旁白不是一場");
    assert.deepEqual(g("第一場：攝影棚\n小安：晚安。\n第二場：更衣室").scenes, ["攝影棚"], "剛打完標題，底下還沒寫");
  },
  "名字自己一行、下一行才是台詞；只有名字還沒寫台詞的，不要把下一段當成他講的；眾人齊聲不是搶話": () => {
    const read = (t) => SD.parseScript(t, P, S.cams).map((x) => (x.type === "line" ? `${x.name}${x.over ? "（搶）" : ""}：${x.text}` : "△ " + x.text)), again = (t) => assert.deepEqual(read(SD.tidy(t, P, S.cams).parts.join("\n\n")), read(t), "整理完讀起來要一樣：" + t);
    const two = "林主播：\n「又是他？」小安拉了張椅子坐下。", none = "林主播：\n\n他每次都這樣講。\n小安：\n\n△ 林主播走進來。";
    assert.deepEqual(read(two), ["林主播：又是他？", "△ 小安拉了張椅子坐下。"]); again(two);
    assert.deepEqual(read(none), ["△ 他每次都這樣講。", "△ 林主播走進來。"]); again(none);
    assert.deepEqual(read("小安：嗯。\n眾人（齊聲）：好！\n林主播（同時）：等一下！"), ["小安：嗯。", "眾人：好！", "林主播（搶）：等一下！"]);
    const cam = (t) => SD.parseScript(t, P, S.cams).filter((x) => x.type === "cam").map((x) => x.cam).join();
    assert.equal(cam("鏡頭：特寫。"), cam("鏡頭：特寫。\n小安：好。"), "只寫特寫，後面還沒寫：先當成臉"); assert.notEqual(cam("鏡頭：特寫。"), cam("鏡頭：特寫。\n△ 小安的手翻著稿子。"), "寫到手就是手部特寫");
  },
  "分鏡表、編劇軟體的寫法也讀得懂；沒寫是誰講的講出來，不自己猜": () => {
    const say = (x) => (x.type === "cam" ? "@" + x.cam : x.type === "line" ? `${x.kind}:${x.name}:${x.how}:${x.text}` : x.text), read = (t) => SD.parseScript(t, P, S.cams).map(say);
    assert.deepEqual(read("| 鏡號 | 景別 | 畫面 | 台詞 | 音效 |\n|---|---|---|---|---|\n| 1 | 全景 | 林主播坐在主播位，低頭看稿 | | 空調聲 |\n| 2 | 近景 | 小安從門口衝到桌子前面 | 小安：稿子反了！ | |\n| 3 | 近景 | 林主播抬頭，愣住 | 林主播：（小聲）什麼？ | |"),
      ["@A2", "林主播坐在主播位，低頭看稿", "fx::chat:空調聲", "@A3", "小安從門口衝到桌子前面", "say:小安:chat:稿子反了！", "@A3", "林主播抬頭，愣住", "say:林主播:whisper:什麼？"]);
    assert.deepEqual(read("內景　攝影棚　夜\n\n林主播坐在主播台前，低頭對稿子。\n\n          小安\n     （喘著氣）\n稿子反了！\n\n          林主播\n什麼？\n\n                    淡出"), ["林主播坐在主播台前，低頭對稿子。", "breath:小安:chat:喘", "say:小安:pant:稿子反了！", "say:林主播:chat:什麼？"]);
    const g = SD.tidy("△ 林主播看著窗外。\n「明天會更好的。」\n林主播：嗯。", P, S.cams); assert.deepEqual(g.aside, [{ kind: "沒寫是誰講的", text: "明天會更好的" }]); assert(!read("△ 林主播看著窗外。\n「明天會更好的。」\n林主播：嗯。").some((x) => x.includes("更好")));
  },
  "心裡的話、旁白：人在畫面裡，嘴巴不動，也不會多一個人；音效不佔時間": () => {
    const s = run("鏡頭：正面主鏡，固定。\n△ 林主播坐在主播位，低頭看手機。\n林主播（OS）：他怎麼還不回我，明明已經讀了三個小時了。\n旁白：那一年，她每天都在等同一個人的訊息，一天看手機一百多次。\n音效：手機震動聲\n林主播：喂？");
    const at = (t) => s.lines.find((l) => l.text.includes(t)), cut = (l) => s.cuts.find((c) => l.at >= c.in - 0.01 && l.at < c.out);
    assert.deepEqual(["怎麼還", "那一年", "喂"].map((t) => at(t).face), ["offm", "offm", "mate"]); assert(s.cuts.every((c) => c.who.join() === "ACT01"), "旁白不是一個人");
    for (const t of ["怎麼還", "那一年"]) for (const k of ["first", "last"]) assert(!/talk/.test(cut(at(t)).block[k].map((p) => p.pose).join()), t + "：嘴巴不動");
    const fx = at("震動"), next = at("喂"); assert.deepEqual([fx.kind, fx.dur > 0, next.at - fx.at < 0.6], ["fx", true, true], "音效跟下一句同時"); assert.deepEqual(s.odd, []);
    const one = run("鏡頭：正面主鏡，固定。\n旁白：那一年，她每天都在等同一個人的訊息。\n△ 林主播坐在主播位，低頭看手機。"); assert.deepEqual([...new Set(one.cuts.flatMap((c) => c.who))], ["ACT01"]);
  },
  "同一行好幾個人講話：一個人一行，動作各歸各的，不會唸成同一個人": () => {
    const read = (t) => SD.parseScript(t, P, S.cams).map((x) => (x.type === "line" ? `${x.name}${x.how === "chat" ? "" : "/" + x.how}：${x.text}` : "△" + (x.text || x.sec))), all = (l) => { for (const [t, ...want] of l) assert.deepEqual(read(t), want, t); };
    all([
      ["林主播說：「欸你今天怎麼沒來？」小安說：「我昨天喝太多。」", "林主播：欸你今天怎麼沒來？", "小安：我昨天喝太多。"],
      ["林主播轉頭問：「你吃了沒？」小安搖頭說：「還沒。」", "林主播：你吃了沒？", "△小安搖頭", "小安：還沒。"],
      ["林主播：你吃了沒？小安：還沒。", "林主播：你吃了沒？", "小安：還沒。"], ["林主播：好；小安：不好", "林主播：好", "小安：不好"], ["林主播：你吃了沒／小安：還沒", "林主播：你吃了沒", "小安：還沒"],
      ["「你吃了沒？」林主播問。「還沒。」小安說。", "林主播：你吃了沒？", "小安：還沒。"], ["林主播（冷笑）：「是喔。」小安（小聲）：「對啦。」", "林主播/sneer：是喔。", "小安/whisper：對啦。"],
      ["小美問：「你先坐。」阿強搖頭：「不用。」", "小美：你先坐。", "△阿強搖頭", "阿強：不用。"], ["林主播：各位觀眾晚安。（導播：麥克風！）林主播：抱歉。", "林主播：各位觀眾晚安。", "導播：麥克風！", "林主播：抱歉。"],
      /* 前面做事的跟後面講話的不是同一個人 */
      ["林主播走進來，小安站起來說：「早。」", "△林主播走進來", "△小安站起來", "小安：早。"], ["林主播把稿子遞過去，小安接過來，皺著眉說：「這誰寫的？」", "△林主播把稿子遞過去", "△小安接過來，皺著眉", "小安：這誰寫的？"],
      ["林主播抬頭，她小聲說：「等一下。」", "△林主播抬頭", "林主播/whisper：等一下。"], ["林主播說：「你先坐。」然後走過去把門關上，低聲說：「等我五分鐘。」", "林主播：你先坐。", "△林主播走過去把門關上", "林主播/whisper：等我五分鐘。"],
      /* 寫在 △ 後面、括號裡的也要唸 */
      ["△ 林主播拿起手機，小聲說：「喂？我在忙。」然後掛掉。", "△林主播拿起手機", "林主播/whisper：喂？我在忙。", "△林主播掛掉。"], ["（林主播拿起手機說：「喂？」）", "△林主播拿起手機", "林主播：喂？"]]);
    /* 拆不得的：台詞裡面引用別人講的話、講到冒號、講到時間；不是在講話的引號 */
    for (const t of ["林主播：聽好了。第一：不要動。第二：不要講話。", "林主播：我跟你說，小安：不要動，是她自己說的。", "林主播：她剛剛說：「不要動。」你有聽到嗎？", "林主播：晚上 10:30 開會。", "△ 牆上寫著「停播」。", "△ 林主播在紙上寫「救我」，舉起來。", "△ 手機螢幕顯示：「你在哪？」"]) assert.equal(read(t).length, 1, t + "：一行就是一行");
  },
  "整段小說、口述一長串、對話紀錄貼進來：誰講的分得出來": () => {
    const read = (t) => SD.tidy(t, P, S.cams).text.split("\n").filter(Boolean), end = (l, ...want) => assert.deepEqual(l, want);
    end(read("攝影棚裡只剩林主播一個人。她把稿子收好，低聲說：「今天又是最後一名。」阿德從門口走進來，把便當放在桌上，「先吃吧。」他拉開椅子坐下。林主播沒抬頭，「我不餓。」「妳每次都這樣說。」阿德嘆了口氣，「又不是妳的錯。」林主播終於笑了一下：「那是誰的錯？」「我的。」他說。"),
      "△ 攝影棚裡只剩林主播一個人", "林主播（把稿子收好，低聲）：今天又是最後一名。", "阿德（從門口走進來，把便當放在桌上）：先吃吧。", "△ 阿德拉開椅子坐下。", "林主播（沒抬頭）：我不餓。", "阿德：妳每次都這樣說。", "阿德（嘆了口氣）：又不是妳的錯。", "林主播（終於笑了一下）：那是誰的錯？", "阿德：我的。");
    end(read("林主播坐在主播台前面說各位觀眾晚安歡迎收看晚間新聞然後小安突然衝進來說你的麥克風沒開林主播愣住小聲說真的嗎小安點頭"),
      "林主播（坐在主播台前面）：各位觀眾晚安歡迎收看晚間新聞", "小安（突然衝進來）：你的麥克風沒開", "林主播（愣住，小聲）：真的嗎", "△ 小安點頭");
    end(read("22:31 小安 你在哪\n22:35 小安 為什麼不回我\n22:40 阿德 我在上班"), "小安：你在哪", "小安：為什麼不回我", "阿德：我在上班");
    /* 沒打冒號也沒用引號，可是真的在講話；只是講到「說」的不算 */
    for (const [t, w] of [["林主播說欸你今天怎麼沒來", "林主播：欸你今天怎麼沒來"], ["林主播說謝謝，然後走了。", "林主播：謝謝\n△ 林主播走了。"], ["小安大喊救命", "小安（大喊）：救命"], ["林主播說不要。小安說為什麼？", "林主播：不要。\n小安：為什麼？"]]) assert.equal(read(t).join("\n"), w, t);
    for (const t of ["林主播說完就走了", "林主播說話很快", "林主播說他昨天喝太多", "林主播說什麼都不肯", "林主播沒說我要去", "林主播聽小安說我要走了", "林主播說你好的時候，小安轉頭。", "林主播看著小安，小安看著林主播"]) assert.deepEqual(read(t), [t], t + "：是在講發生什麼事，不是台詞");
  },
  "小說裡沒看過的名字：每一句都有人唸、不會算到別人頭上": () => {
    /* 名字 × 動作 × 台詞組出來的五百多句 */
    const N = ["林主播", "小安", "林芷安", "許經理", "阿哲", "子維", "Amy", "店員", "王導", "陳媽媽", "一個客人"], Q = ["你怎麼現在才來？", "我先走了。", "好，等我五分鐘。", "今天真的好累……", "欸，便當到了沒？"];
    const FRONT = "走進來，|看著窗外，|把杯子放下，|沒有抬頭，|停了一下，|想了想，|壓低聲音，|拿起手機，|嘆了口氣，|一邊滑手機一邊說：|對著鏡頭說：|說：|小聲說：|愣了一下才說：|按掉手機，說：|低著頭，小聲地說：|忍不住笑出來：|連忙站起來，|接過便當，|翻了個白眼，|有點不好意思，|指著螢幕，|背對著門，|頭也不回，|舉起手，".split("|"), BACK = "說。|小聲地說。|看著窗外。|問。|頭也不抬。|把手機收起來。|忍不住笑出來。|嘟囔著。|在門口喊。|一臉疑惑。".split("|");
    const who = (s, q) => { const l = SD.parseScript(s, P, S.cams).filter((x) => x.type === "line" && x.text.replace(/（[^）]*）/g, "").includes(q.replace(/……$/, ""))); return l.length === 1 ? l[0].name : "沒人唸"; };
    for (const n of N) for (const [l, make] of [[FRONT, (x, q) => `${n}${x}「${q}」`], [BACK, (x, q) => `「${q}」${n}${x}`]]) l.forEach((x, i) => { const q = Q[i % Q.length], s = make(x, q) + (n === "子維" ? "\n子維站在旁邊。" : ""); assert.equal(who(s, q), n, s); });
    const read = (t) => SD.tidy(t, P, S.cams).text.split("\n").filter(Boolean), aside = (t) => SD.tidy(t, P, S.cams).aside.map((x) => x.text);
    /* 後面寫明是誰說的，聽後面的；形容地方的不是語氣；看不出是誰的，動作照拍、話列出來 */
    assert.deepEqual(read("林主播看著窗外，「稿子呢？」小安說。"), ["△ 林主播看著窗外", "小安：稿子呢？"]);
    assert.deepEqual(read("攝影棚裡很安靜，「早。」林主播說。"), ["△ 攝影棚裡很安靜", "林主播：早。"]);
    assert.deepEqual([read("她走到門口敲門，「吃飯了。」"), aside("她走到門口敲門，「吃飯了。」")], [["△ 她走到門口敲門"], ["吃飯了"]]);
    /* 引號裡還有引號，不要從中間切開；招牌、螢幕上的字不是台詞 */
    assert.deepEqual(read("林主播笑著說：「這就是你說的「專業」？」小安說：「她說「快一點」。」"), ["林主播（笑著）：這就是你說的「專業」？", "小安：她說「快一點」。"]);
    for (const t of ["門口貼著「今日公休」的紙條。", "螢幕上寫著「直播中」三個字。", "林主播看著提詞機上的「各位觀眾晚安」，沒有出聲。", "桌上放著一本「新聞學概論」，許經理翻開來看。"]) assert.deepEqual([read(t), aside(t)], [[t], []]);
  },
  "一句話講到一半換語氣、換人看、咳一聲：從那裡分開演，沒換的還是一句": () => {
    const read = (t) => SD.parseScript(t, P, S.cams).map((x) => (x.type === "line" ? `${x.kind === "breath" ? "~" : ""}${x.how === "chat" ? "" : x.how}${x.mood ? "〔" + x.mood + "〕" : ""}${x.face === "mate" ? "" : "@" + x.face}${x.to ? "→" + name(x.to) : ""}${x.lead ? "!" : ""}：${x.text}` : "△" + (x.text || "停" + x.sec)));
    for (const [t, ...want] of [
      /* 播報到一半轉頭小聲問，再接回播報 */
      ["林主播（播報）：北部明天有雨。（小聲）等一下，那是什麼？（播報）抱歉，我們繼續。", "anchor@cam：北部明天有雨。", "whisper：等一下，那是什麼？", "anchor@cam：抱歉，我們繼續。"],
      ["林主播：（播報）北部有雨。（對小安小聲）水。（播報）中部多雲。", "anchor@cam：北部有雨。", "whisper→小安：水。", "anchor@cam：中部多雲。"],
      ["林主播：（對小安）你先走。（轉向鏡頭）各位觀眾，我們先進一段廣告。", "→小安：你先走。", "@cam：各位觀眾，我們先進一段廣告。"],
      ["林主播：（哭）你走。（生氣）你給我走！", "sob：你走。", "angry：你給我走！"], ["林主播：各位觀眾晚安。（咳嗽）不好意思。", "@cam：各位觀眾晚安。", "~@cam：咳嗽", "@cam：不好意思。"], ["林主播：我沒事。（嘆氣）真的沒事。", "：我沒事。", "!：真的沒事。"],
      ["林主播（旁白）：那年我三十歲。（哽咽）我什麼都沒有。", "@offm：那年我三十歲。", "sob@offm：我什麼都沒有。"],
      /* 停一下再講，悄悄話還是悄悄話；做過的動作不再做一次 */
      ["林主播：（小聲）你先走。（停 1 秒）我等一下。", "whisper：你先走。", "△停1", "whisper：我等一下。"], ["林主播：（站起來，小聲）你先走。（停 1 秒）我等一下。", "△林主播站起來", "whisper：你先走。", "△停1", "whisper：我等一下。"],
      /* 話講到一半只是多一個動作，或本來就只有一種語氣，不分 */
      ["林主播：這個是（指著稿子）誰寫的？", "△林主播指著稿子", "：這個是誰寫的？"], ["林主播：我（哽咽）我沒有。", "sob：我我沒有。"], ["林主播：好，（把稿子放下）我們走。", "△林主播把稿子放下", "：好，我們走。"]]) assert.deepEqual(read(t), want, t);
  },
  "括號裡是動作還是語氣分得開；寫在句尾的動作，講完才做": () => {
    const read = (h) => { const l = SD.parseScript(`林主播（${h}）：你不要這樣。`, P, S.cams), x = l.find((y) => y.kind === "say"); return [l.filter((y) => y.type === "act").map((y) => y.text).join(), x.how, x.mood || ""]; };
    for (const h of ["後退", "退了一步", "緊張地往後退", "點點頭", "搖搖頭", "別過頭", "照鏡子", "補妝", "摘下眼鏡", "開門", "關燈", "鎖門", "舉起手機", "把手機遞給小安", "搶過手機", "蹲在地上", "倒在椅子上", "跺腳", "揉眼睛", "托著下巴", "張大嘴", "掉眼淚", "愣在原地", "一動也不動", "來回踱步", "扶著小安", "看了一眼時間", "拖地", "倒垃圾", "打開冰箱", "使眼色"]) assert.deepEqual([read(h)[0], read(h)[2]], ["林主播" + h, ""], h + " 是動作，不能當成語氣唸");
    for (const h of ["打哈欠", "憋笑", "冷哼一聲", "語氣放軟", "放慢語速", "壓低嗓子", "咬字很重", "若無其事", "喝醉了", "脫口而出", "換了個語氣", "聲音發抖", "看開了", "放空", "撐著", "越說越小聲", "收斂", "吃驚", "嘴裡塞滿食物", "接不下去", "像在背稿"]) assert.equal(read(h)[0], "", h + " 是語氣，不是動作");
    const order = (t) => SD.parseScript(t, P, S.cams).map((x) => (x.type === "act" ? "△" + x.text : x.text));
    for (const [t, ...want] of [["林主播：我先走了。（轉身離開）", "我先走了。", "△林主播轉身離開"], ["林主播：好累。（坐下）", "好累。", "△林主播坐下"], ["林主播：我不知道。（搖頭）", "我不知道。", "△林主播搖頭"],
      ["小安：主播，稿子反了！（衝進來）", "△小安衝進來", "主播，稿子反了！"], ["林主播：你看。（指著稿子）", "△林主播指著稿子", "你看。"], ["林主播：你先走。（小聲）", "你先走。"]]) assert.deepEqual(order(t), want, t);
    const s = run("鏡頭：正面全景，固定。\n△ 小安站在桌子左邊。\n小安：好啦，那就這樣，我先走了，你自己慢慢弄。（轉身離開）\n林主播：慢走。"), k = s.cuts.findIndex((c) => c.act.includes("離開"));
    assert(s.cuts.slice(0, k + 1).some((c, i) => (s.at(i, "first") || []).some((x) => x.startsWith("小安"))), "講話的時候人還在"); assert(!s.at(s.cuts.length - 1, "last").some((x) => x.startsWith("小安")), "講完就走了");
  },
  "寫了對誰講：頭轉向他，記在那一句上；語氣寫在前面、後面都認得": () => {
    const read = (h) => { const l = SD.parseScript(`林主播（${h}）：你不要這樣。`, P, S.cams), x = l.find((y) => y.kind === "say"); return [x.how, x.mood || "", x.face, x.to || ""]; };
    for (const [h, ...want] of [["對小安", "chat", "", "mate", "ACT02"], ["對小安小聲說", "whisper", "", "mate", "ACT02"], ["小聲對小安說", "whisper", "", "mate", "ACT02"], ["轉向阿德，生氣", "angry", "", "mate", "ACT03"], ["轉頭問阿德", "chat", "", "mate", "ACT03"], ["看著旁邊的小安", "chat", "", "mate", "ACT02"], ["走到小安旁邊", "chat", "", "mate", "ACT02"], ["拍拍阿德的肩膀", "chat", "", "mate", "ACT03"],
      ["對助理說", "chat", "", "mate", "助理"], ["對大家說", "chat", "", "mate", ""], ["對觀眾", "chat", "", "cam", ""], ["轉頭看向鏡頭", "chat", "", "cam", ""], ["背對著小安", "chat", "", "away", ""], ["不敢看小安", "chat", "", "mate", ""], ["回答", "chat", "", "mate", ""]]) assert.deepEqual(read(h), want, h);
    const to = (h) => { const s = run(`鏡頭：正面全景，固定。\n△ 小安站在桌子左邊，阿德站在桌子右邊。\n阿德：我們要不要先開會啊，大家都到了。\n林主播${h && `（${h}）`}：你先走，我等一下就過去找你。`); return s.at(s.cuts.length - 1, "last").find((x) => x.startsWith("林主播")).split(":")[1]; };
    assert.deepEqual(["", "對小安", "對阿德", "對助理"].map(to), ["轉向畫面右邊", "轉向畫面左邊", "轉向畫面右邊", "坐著播報"], "沒寫就看上一個講話的人；寫了就看他；不在畫面裡的人，不要看成別人");
  },
  "名字是 F001 這種：前後有沒有空一格都一樣；括號後面又寫「說」也唸得到": () => {
    const Q = [["ACT01", "F001", "F"], ["ACT22", "F019", "F"], ["ACT32", "M010", "M"]].map(([id, name, sex]) => ({ id, name, sex }));
    const read = (t) => SD.parseScript(t, Q, S.cams).map((x) => (x.type === "line" ? `${x.name}|${x.how}|${x.mood || ""}|${x.to || ""}|${x.text}` : x.text)), tight = (t) => t.replace(/ /g, "");
    for (const t of ["△ F001 走到 F019 旁邊。", "△ F001 把手機遞給 F019 ，F019 看了 F001 一眼。", "F001（對 F019 小聲說）：便當到了沒？", "F001（看著 F019）：你還好嗎？", "M010（走到 F001 旁邊）：收視率出來了。", "△ F001 坐下。F019 走進來。"]) assert.deepEqual(read(t), read(tight(t)), t);
    assert.deepEqual(read("F001（對 F019，小聲）：便當到了沒？"), ["F001|whisper||ACT22|便當到了沒？"]);
    for (const [t, ...want] of [["F019（小聲）說：你也好。", "F019|whisper|||你也好。"], ["F019（小聲）說：「你也好。」F001（笑）說：「好。」", "F019|whisper|||你也好。", "F001|chat|笑||好。"], ["F001：你好。F019（小聲）說：你也好。", "F001|chat|||你好。", "F019|whisper|||你也好。"], ["店員（不耐煩）問：要什麼？", "店員|fed|||要什麼？"],
      ["F001（播報）：北部有雨。（小聲）說：那是什麼？", "F001|anchor|||北部有雨。", "F001|whisper|||那是什麼？"], ["F001：你聽他（指著 M010）說：不要動。", "F001指著M010", "F001|chat|||你聽他說：不要動。"], ["F001 主播：你好。F019 歌手：嗨。", "F001|chat|||你好。", "F019|chat|||嗨。"], ["F001 你好。F019 你也好。", "F001|chat|||你好。", "F019|chat|||你也好。"]]) assert.deepEqual(read(t), want, t);
    /* 手機聽寫、每個人的打字習慣：都是 F001、F019 */
    for (const [a, b] of [["F 001", "F 019"], ["F-001", "F-019"], ["F零零一", "F零一九"], ["f〇〇一", "Ｆ０１９"], ["F001號", "F019 號"], ["F一號", "F十九號"], ["f1號", "f19號"]]) assert.deepEqual([read(`${a}：你好。${b}：你也好。`), SD.callNames(`△ ${a}看著${b}。\n${a}：你好。`, Q)], [["F001|chat|||你好。", "F019|chat|||你也好。"], "△ F001看著F019。\nF001：你好。"], a);
    for (const t of ["F001：我在看 F1 賽車。", "F001：給我那個M3號螺絲。", "F001：「機台F-001壞了。」", "F001：FM 101 有點吵。", "F001：我要去 F2 號出口。", "△ F001走到 M8 號門。"]) assert.equal(SD.callNames(t, Q), t);
    assert.deepEqual(read("1 號：你好。\nF001（對 1 號）：嗨。"), ["1號|chat|||你好。", "F001|chat||1號|嗨。"]);
    assert.equal(SD.castAs("1 號：你好。\nF001（對1號）：嗨。\n△ 1 號走到 1 號窗口。", "1號", "F019", ["1號"]), "F019：你好。\nF001（對F019）：嗨。\n△ F019走到 1 號窗口。");
    const at = (t) => { const g = SD.stage && run(t.replace(/F001/g, "林主播").replace(/F019/g, "小安")); return g.at(g.cuts.length - 1, "last"); };
    assert.deepEqual(at("鏡頭：正面全景，固定。\n△ F019 走到 F001 旁邊。\nF019：好了。"), at("鏡頭：正面全景，固定。\n△ F019走到F001旁邊。\nF019：好了。"));
  },
  "口述的對話：「F019問F001吃飽沒，她說還沒」是兩個人講的；「看小說」「在講電話」不會被唸出來": () => {
    const Q = [["ACT01", "F001", "F"], ["ACT22", "F019", "F"], ["ACT32", "M010", "M"]].map(([id, name, sex]) => ({ id, name, sex })), nick = (id) => (Q.find((p) => p.id === id) || {}).name || id;
    const read = (t) => SD.parseScript(t, Q, S.cams).map((x) => (x.type === "line" ? `${x.name}${x.to ? "→" + nick(x.to) : ""}：${x.text}` : x.type === "wait" ? "停" + x.sec : "△" + x.text.replace(/。$/, "")));
    for (const [t, ...want] of [
      /* 剛問完話的人，接著的「她說」是被問的那位 */
      ["F001走進來。F019問她：「你在幹嘛？」她說：「沒有啊。」", "△F001走進來", "F019→F001：你在幹嘛？", "F001：沒有啊。"], ["F001坐在主播台前，F019走過來問：「你在幹嘛？」她說：「沒有啊。」", "△F001坐在主播台前", "△F019走過來", "F019：你在幹嘛？", "F001：沒有啊。"],
      ["F001說：「你在幹嘛？」F019說：「沒有啊。」她說：「真的嗎？」", "F001：你在幹嘛？", "F019：沒有啊。", "F001：真的嗎？"], ["M010對F001說：「準備好了嗎？」她說：「好了。」他說：「開始。」", "M010→F001：準備好了嗎？", "F001：好了。", "M010：開始。"],
      ["F001：你在幹嘛？\nF019：沒有啊。\n她：真的嗎？", "F001：你在幹嘛？", "F019：沒有啊。", "F001：真的嗎？"], ["F019問F001：你在幹嘛？她說：沒有啊。", "F019→F001：你在幹嘛？", "F001：沒有啊。"],
      /* 沒有別的女生：問句留著「她」讓他挑誰來演，不是問句就是同一個人接著講 */
      ["F019：你在幹嘛？\n她：沒有啊。", "F019：你在幹嘛？", "她：沒有啊。"], ["F019：我先走了。\n她：明天見。", "F019：我先走了。", "F019：明天見。"], ["F019說：「我先走了。」她又說：「明天見。」", "F019：我先走了。明天見。"], ["F019說：「我先走了。」她拿起包包，「明天見。」", "F019：我先走了。", "△F019拿起包包", "F019：明天見。"],
      ["F001看著F019。「好累。」她說。", "△F001看著F019", "F001：好累。"], ["「你在幹嘛？」F019問。F001抬頭。「沒有啊。」她說。", "F019：你在幹嘛？", "△F001抬頭", "F001：沒有啊。"],
      /* 一口氣講下來，沒有冒號也沒有引號 */
      ["F019問F001吃飽沒，F001說還沒", "F019→F001：吃飽沒", "F001：還沒"], ["F019問F001你在幹嘛，她說沒有啊。", "F019→F001：你在幹嘛", "F001：沒有啊。"], ["F001坐在沙發上滑手機，F019走進來問她在看什麼，她說沒有啊", "△F001坐在沙發上滑手機", "△F019走進來", "F019→F001：在看什麼", "F001：沒有啊"],
      ["F019問M010今天幾點收工，他說不知道", "F019→M010：今天幾點收工", "M010：不知道"], ["F019問F001吃飽沒，她搖搖頭", "F019→F001：吃飽沒", "△F001搖搖頭"], ["F001說便當到了，F019說我不餓", "F001：便當到了", "F019：我不餓"], ["F001坐在主播台前面說各位觀眾晚安，F019衝進來小聲說麥克風沒關", "△F001坐在主播台前面", "F001：各位觀眾晚安", "△F019衝進來", "F019：麥克風沒關"],
      ["F001問店員有沒有熱的", "F001→店員：有沒有熱的"], ["F001說好，拿起筷子", "F001：好", "△F001拿起筷子"], ["F001說好，走吧", "F001：好，走吧"], ["F001說不要動，看著鏡頭", "F001：不要動，看著鏡頭"],
      /* 「跟誰說」是對他說，一起說才是兩個人 */
      ["F001跟F019說你先走，F019說好", "F001→F019：你先走", "F019：好"], ["F001跟F019說：「你先走。」她說：「好。」", "F001→F019：你先走。", "F019：好。"], ["F001跟F019一起說：「不要！」", "F001：不要！", "F019：不要！"], ["F001和F019同時說：「不要！」", "F001：不要！", "F019：不要！"],
      ["F001說我昨天跟M010吵架，他說要分手", "F001：我昨天跟M010吵架，他說要分手"]]) assert.deepEqual(read(t), want, t);
    for (const t of ["F001看小說看到睡著", "F001站在講台上講課", "F001在講電話，F019走過去", "F001一邊說一邊走", "F001有說有笑地走進來", "F001說走就走", "F001說個不停", "F001說話很小聲", "F001說完走出去", "F001說著說著就哭了", "F001說他喝太多", "F001說要去倒水", "F001說自己很累", "F001說故事給F019聽", "F001跟F019說好明天一起去", "F001想說便當怎麼還沒到", "F001聽說便當到了",
      "F001照說明書組椅子", "F001緊張到說不出話", "F001訪問F019", "F001問完就走了", "F001問問題", "F001聽到F019說我要走了", "F019問F001為什麼不回她訊息", "F019傳訊息問他到家了沒", "F001叫F019過來"]) assert.deepEqual(read(t), ["△" + t], t + "：這是動作，不是台詞");
  },
  "平常的鏡頭講法：「特寫她的手」「從她後面拍」「跟剛剛一樣」，這裡有這個機位就用，沒有就讓他挑": () => {
    const cam = (t, set = "SET01") => { const K = set === "SET01" ? S : ST.kit(set).S, l = SD.parseScript(`鏡頭：${K.cams[0].name}，固定。\n△ 小安看著旁邊。\n鏡頭：${t}。\n△ 小安低頭。`, P, K.cams).filter((x) => x.type === "cam")[1]; return [l.cam || "", l.move || "", l.bad || ""]; };
    for (const t of ["手的特寫", "特寫她的手", "只拍她的手", "鏡頭對著小安的手"]) assert.deepEqual([cam(t)[0], cam(t)[2]], ["E", ""], t);
    for (const t of ["特寫她的臉", "小安的臉部特寫", "拍她的臉"]) assert.deepEqual([cam(t)[0], cam(t)[2]], ["A3", ""], t);
    for (const t of ["同上", "跟剛剛一樣", "機位不變", "跟上一個鏡頭一樣"]) assert.deepEqual([cam(t)[0], cam(t)[2]], ["A", ""], t + "：照上一個鏡頭的機位");
    assert.deepEqual([cam("從她後面拍")[0], cam("手持，特寫她的手").slice(0, 2)], ["D", ["E", "hand"]]);
    assert.deepEqual([["特寫她的手", "SET71"], ["從老闆後面拍", "SET71"], ["從騎樓拍過去", "SET71"], ["從櫃檯裡往外拍", "SET21"], ["從上面往下拍", "SET21"]].map((x) => cam(...x)[0]), ["E", "A3", "A2", "B2", "E2"]);
    assert.deepEqual([cam("特寫她的臉", "SET71")[0], cam("特寫她的臉", "SET71")[2]], ["", "特寫她的臉"], "小吃店沒有拍臉的近的機位：不替他換，講出來讓他挑");
  },
  "心裡的話、耳機裡、電話那頭、店內廣播：嘴巴不動、人不用在場": () => {
    const read = (t) => SD.parseScript(t, P, S.cams).filter((x) => x.type === "line").map((x) => `${x.name}@${x.face}：${x.text}`);
    for (const [t, ...want] of [["「他該不會忘了吧？」林主播心想。", "林主播@offm：他該不會忘了吧？"], ["林主播心想，完了，稿子不見了。", "林主播@offm：完了，稿子不見了。"], ["林主播想：算了。", "林主播@offm：算了。"], ["林主播心裡想著：「他到底在幹嘛？」", "林主播@offm：他到底在幹嘛？"],
      ["耳機裡傳來導播的聲音：「麥克風！」", "導播@offl：麥克風！"], ["手機傳來小安的聲音：「喂？」", "小安@offl：喂？"], ["電視裡的主播說：「各位觀眾晚安。」", "主播@offl：各位觀眾晚安。"], ["廣播：「本店即將打烊。」", "廣播@offl：本店即將打烊。"], ["林主播想了想：「好吧。」", "林主播@mate：好吧。"]]) assert.deepEqual(read(t), want, t);
  },
  "不在選角板上的人挑誰來演：名字、動作一起換，台詞裡講到他的不動": () => {
    const t = "**小美**：（累）終於下班了。\n△ 小美把包包放下，看著小美麗的海報。\n旁白（小美）：那天我沒有接。\n小安：小美，妳要去哪？\n場景：小美家／夜\n字幕：小美的房間", g = SD.castAs(t, "小美", "林主播", ["小美", "小美麗"]);
    assert.equal(g, t.replace("**小美**", "**林主播**").replace("△ 小美把", "△ 林主播把").replace("旁白（小美）", "旁白（林主播）"));
    assert.deepEqual(SD.parseScript(g, P, S.cams).filter((x) => x.type === "line").map((x) => x.name + ":" + x.face), ["林主播:mate", "林主播:offm", "小安:mate"]);
  },
  "這裡沒有「近景」這個機位，換一個：只動那一行；副導補過的那份，備註和場景放回原本的位置": () => {
    const cams = ST.kit("SET51").S.cams, t = "鏡頭：近景，手持。左邊有杯子。\n△ 小安看著窗外。\n小安：要不要換一杯？\n鏡頭：近景。\n林主播：不用了。", bad = (x) => SD.parseScript(x, P, cams).filter((i) => i.type === "cam").map((i) => i.bad);
    assert.deepEqual(bad(t), ["近景", "近景"]); const g = SD.lensAs(t, "近景", "靠牆的位子", P, cams); assert.equal(g, t.replace(/近景/g, "靠牆的位子")); assert.deepEqual(bad(g), ["", ""]);
    const odd = run(t, "SET51").odd; assert.deepEqual(odd.map((x) => x.bad), ["近景", "近景"], "機位還沒選，不要先講誰拍不到");
    assert.equal(SD.keepNotes("備註：《下播之後》\n場景：第一場：攝影棚／夜\n△ 小安低頭整理稿子。\n小安（抬頭）：怎麼樣？\n備註：字幕：零點三\n林主播：（嘆氣）零點三。\n備註：轉場：淡出", "鏡頭：正面主鏡，固定。\n△ 小安低頭，把稿子對齊。\n小安：怎麼樣？\n（停 1 秒）\n林主播（嘆氣）：零點三。"),
      "備註：《下播之後》\n場景：第一場：攝影棚／夜\n鏡頭：正面主鏡，固定。\n△ 小安低頭，把稿子對齊。\n小安：怎麼樣？\n備註：字幕：零點三\n（停 1 秒）\n林主播（嘆氣）：零點三。\n備註：轉場：淡出");
  },
  "肚子：矮胖、發福的側面看得出來，背不動；瘦的和一般身材不受影響": () => {
    const side = (waist, more = {}) => { const H = 1.6, M = PV.scene(S, [{ at: [0, 0], yaw: 0, pose: "stand", who: { height: H * 100, sex: "M", hair: "thin", build: { waist, ...more } } }], S.cams[0], "L1");
      const y = M.v.filter((p, i) => M.own[Math.floor(i / 3)] && Math.abs(p[0]) < 0.04 && p[2] > 0.5 * H && p[2] < 0.62 * H).map((p) => p[1] / H); return [Math.max(...y), -Math.min(...y)].map((x) => Math.round(x * 1000) / 1000); };
    const [f0, b0] = side(0), [f2, b2] = side(2, { frame: 0.8 }), [f1] = side(1.3);
    assert(f2 + b2 > 0.2 && f2 + b2 < 0.235, `矮胖的肚子厚 ${(f2 + b2).toFixed(3)}，核准的側面照量到身高的 0.21 到 0.22`);
    assert(f2 - f0 > 0.04 && b2 - b0 < 0.02, `要往前凸，不是往後：前面多 ${(f2 - f0).toFixed(3)}，後面多 ${(b2 - b0).toFixed(3)}`);
    assert(f1 > f0 + 0.015 && f1 < f2, "發福的介在中間");
    assert.equal(PV.body({ height: 160, sex: "M", build: { waist: -1 } }).gut + PV.body({ height: 160, sex: "F", build: {} }).gut, 0, "沒有肚子的人不能多出來");
  },
  "骨架線：18 個關節在畫面的哪裡，左右不能顛倒；背對鏡頭的沒有臉上的點，側面的只留近的那隻耳朵，被擋住的不畫，超出畫面的線要畫到邊": () => {
    const who = { height: 165, sex: "F", hair: "long", build: {} }, see = (cam, mark, pose) => { const c = S.cams.find((x) => x.id === cam), r = PV.seen(PV.scene(S, [{ who, mark, pose }], c, "L1"), c, 480, 864)[0]; return r && r.bones; }, has = (b) => b.map((q, i) => (q ? i : "")).filter((x) => x !== "").join(" ");
    const front = see("A", "seat", "sit"), back = see("D", "seat", "sit"), walk = see("C", "deskL", "stand"), near = see("A", "front", "stand");
    assert.equal(front.length, 18); assert(front[1][1] < front[8][1] && front[8][1] < front[10][1], "由上到下是脖子、屁股、腳");
    for (const [r, l] of [[2, 5], [14, 15], [16, 17]]) assert(front[r][0] < front[l][0], "面對鏡頭的人，他的右邊在畫面左邊");
    assert(front[9] && front[10], "坐在桌子後面，腳在桌子底下看得到，整條腿都要留著"); assert.deepEqual([front[4], front[7]], [null, null], "手放在腿上，被桌面擋住");
    assert(back[2][0] > back[5][0], "背對的反過來"); assert.deepEqual([0, 14, 15].map((i) => back[i]), [null, null, null], "背對鏡頭看不到臉"); assert(back[1] && back[16] && back[17]);
    assert.deepEqual([see("C", "seat", "sit"), see("A2", "deskL", "stand")].map((b) => [!!b[16], !!b[17]]), [[false, true], [true, false]], "側面只有近的那隻耳朵");
    assert(walk[8] && walk[11]); assert.deepEqual([9, 10, 12, 13].map((i) => walk[i]), [null, null, null, null], "站在桌子後面，腳看不到就不畫");
    assert(near[1] && near[1][1] < 0 && near[8] && !near[0], `站太近、頭在畫面外：脖子要留著，身體的線才會畫到邊。${has(near)}`);
    let n = 0; for (const c of S.cams) for (const m of PV.marksOf(S, c.id)) for (const p of PV.posesAt(m)) { const b = see(c.id, m.id, p.key); if (b) { n++; assert(b.length === 18 && b.every((q) => !q || (q.length === 2 && q.every((v) => Number.isFinite(v) && Math.abs(v) < 9))), `${c.id} ${m.id} ${p.key} ${has(b)}`); } }
    assert(n > 200, `只看了 ${n} 種`);
  },
  "擺在人前面的小東西（杯子、瓶子）在畫面的哪一塊：站在人後面的、平放的紙、桌面和牆不算": () => {
    const who = { height: 165, sex: "F", hair: "long", build: {} }, look = (cam, mark, pose) => { const c = S.cams.find((x) => x.id === cam); return [PV.seen(PV.scene(S, [{ who, mark, pose }], c, "L1"), c, 480, 864)[0].front, (n) => { const q = PV.project(c, 480, 864, S.parts.find((p) => p.name === n).at); return [q.x / 480, q.y / 864]; }]; };
    const on = (l, [x, y]) => l.filter((b) => b[0] < x && x < b[2] && b[1] < y && y < b[3]).length, [l, at] = look("C", "deskL", "stand");
    assert.deepEqual([on(l, at("馬克杯")), on(l, at("水瓶"))], [1, 1], JSON.stringify(l)); assert.deepEqual([on(l, at("稿紙")), on(l, at("手機"))], [0, 0], "手會壓在上面的不算");
    assert(l.every((b) => b.length === 4 && b.every((v) => v >= 0 && v <= 1) && (b[2] - b[0]) * (b[3] - b[1]) < 0.02), `桌子、牆太大不算：${JSON.stringify(l)}`);
    const [r, by] = look("C", "deskR", "stand"); assert.equal(on(r, by("水瓶")), 0, "人站在瓶子前面，瓶子不能蓋住他");
    assert.deepEqual(look("A", "seat", "sit_read")[0], [], "離他遠的不用管");
  }
};
let bad = 0;
for (const [t, f] of Object.entries(tests).filter(([t]) => only.test(t))) { if (loud) console.log("\n== " + t); try { f(); if (!loud) console.log("✓ " + t); } catch (e) { bad++; console.log("✗ " + t + "\n  " + String(e.message).split("\n").slice(0, 14).join("\n  ") + "\n  " + (e.stack || "").split("\n").find((x) => x.includes("stage.js:"))); } }
console.log(bad ? `${bad} 項沒過` : "全部通過"); process.exit(bad ? 1 : 0);

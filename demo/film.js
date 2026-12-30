/* 示範片：就是驗證階梯的五關。裡面的人是示範資料，身高和體型是編的，不是你的種子角色。
   匯入自己的種子庫後，這整份可以從「示範」選單拿掉。 */
(() => {
  const P = (id, name, sex, age, height, hair, build = {}, marks = "") => ({ id, name, sex, age, height, hair, build, marks, note: "", img: {}, outfits: [], voice: {}, local: false });
  const people = [
    P("ACT01", "女主播", "F", 31, 163, "bob", { shoulder: 0, waist: -0.5 }, "左眉尾有一顆小痣"),
    P("ACT02", "示範 02", "F", 28, 158, "long", { shoulder: -1, frame: -1, hip: 0.5 }),
    P("ACT03", "示範 03", "F", 35, 171, "bun", { shoulder: 1.2, legs: 1, hip: -0.5 }),
    P("ACT04", "示範 04", "F", 26, 156, "bob", { frame: 0.5, waist: 1, hip: 1 }),
    P("ACT05", "示範 05", "F", 42, 165, "short", { shoulder: 0.8, waist: 0.6 }),
    P("ACT06", "示範 06", "F", 30, 168, "long", { hip: 1.4, waist: -0.3 }),
    P("ACT07", "示範 07", "F", 24, 160, "bun", { shoulder: -0.6, frame: -0.8 }),
    P("ACT08", "示範 08", "F", 38, 173, "bob", { shoulder: 1.5, frame: 1, legs: 0.5 }),
    P("ACT09", "示範 09", "F", 33, 162, "long", { waist: 1.3, hip: 1.2, frame: 0.4 }),
    P("ACT10", "示範 10", "F", 29, 166, "short", { legs: 1.4, hip: -0.8 }),
    P("ACT11", "示範 11", "F", 45, 159, "bob", { waist: 1.6, shoulder: 0.4, hip: 0.8 }),
    P("ACT12", "示範 12", "F", 27, 170, "long", { shoulder: -0.4, legs: 0.8, frame: -0.6 }),
    P("ACT13", "示範 13", "F", 36, 164, "bun", { shoulder: 0.6, hip: 1.8, waist: 0.4 }),
    P("ACT14", "示範 14", "F", 31, 157, "short", { frame: 1, shoulder: 0.8 }),
    P("ACT15", "示範 15", "F", 40, 167, "long", { waist: 0.8, legs: -0.8 }),
    P("ACT16", "示範 16", "F", 25, 175, "bun", { legs: 1.6, shoulder: 0.5, frame: -0.4 }),
    P("ACT17", "示範 17", "F", 34, 161, "bob", { shoulder: -1.2, hip: 1, waist: -0.2 }),
    P("ACT18", "示範 18", "F", 52, 160, "short", { waist: 1.2, frame: 0.6, stoop: 0.4 }),
    P("ACT19", "高大蒙面男", "M", 34, 185, "mask", { shoulder: 1.8, frame: 1.2 }),
    P("ACT20", "矮胖男", "M", 41, 160, "short", { waist: 2, frame: 0.8, hip: 1 }),
    P("ACT21", "老清潔工", "M", 67, 158, "cap", { stoop: 2, frame: -0.6, waist: 0.4 })
  ];
  /* 每場：劇本，還有切點。cut 寫法：[結束秒數, 機位, 運鏡, 動作, 首幀站位, 尾幀站位, 接法] */
  const A = "ACT01", G = "ACT21";
  const seat = (pose) => [[A, "seat", pose]];
  const scenes = [
    { id: "SC01", title: "單獨播報", light: "L1", script: `△ 女主播把稿子對齊，抬頭看鏡頭。
女主播（播報）：各位觀眾晚安，歡迎收看晚間新聞。
女主播（播報）：今天下午，市場旁邊的老水管又破了，附近兩百多戶從三點開始沒有水。
（吸一口氣）
女主播（播報）：水公司說，最快要到半夜才修得好。`, cuts: [
      [5.0, "A2", "still", "女主播低頭把稿子對齊，抬頭看鏡頭，開始播報。", seat("sit_down"), seat("sit_read"), "none"],
      [8.3, "A3", "still", "看著鏡頭播報，手指壓著稿子，頭輕輕點一下。", seat("sit_read"), seat("sit_read"), "none"],
      [11.3, "A3", "still", "繼續播報，眼睛往稿子掃一眼又抬起來。", seat("sit_read"), seat("sit_read"), "still"],
      [15.6, "A3", "still", "吸一口氣，把最後一句播完，低頭收稿子。", seat("sit_read"), seat("sit_down"), "still"]
    ] },
    { id: "SC02", title: "播到一半被干擾", light: "L1", script: `女主播（播報）：接下來看到天氣，北部明天下午有短暫陣雨。
導播（畫面外左邊，急）：稿子反了，第二張。
△ 女主播眼睛往旁邊瞄一下，嘴角還掛著笑。
女主播（強裝鎮定）：呃，出門的朋友，記得帶把傘。
（清喉嚨）
女主播（播報）：我們先休息一下，馬上回來。`, cuts: [
      [4.9, "A", "still", "看著鏡頭播報天氣，語氣平穩。", seat("sit_read"), seat("sit_read"), "none"],
      [8.0, "B", "hand", "聽到導播的聲音，眼睛先往旁邊瞄，頭才跟著轉一點。", seat("sit_read"), seat("sit_left"), "none"],
      [12.6, "A3", "still", "轉回鏡頭，笑容僵在臉上，硬把句子接下去。", seat("sit_left"), seat("sit_read"), "none"],
      [16.9, "A3", "still", "清喉嚨，坐直，恢復播報的樣子。", seat("sit_read"), seat("sit_down"), "still"]
    ] },
    { id: "SC03", title: "收工走人", light: "L2", script: `△ 燈暗下來，女主播鬆一口氣，靠到椅背上。
（停 1 秒）
場務：辛苦了，明天提早半小時喔。
女主播（累）：半小時是半小時，不要又變一小時。
△ 女主播把桌上的稿子收一收。
△ 女主播走到桌子旁邊，拿起水瓶。`, cuts: [
      [3.5, "B", "hand", "燈暗下來，女主播鬆一口氣，靠到椅背上。", seat("sit_read"), seat("sit_back"), "none"],
      [6.7, "D", "hand", "從她背後看過去，場務在門口探頭講話，她轉頭看。", [[A, "seat", "sit_back"], [G, "door", "stand"]], [[A, "seat", "sit_right"], [G, "door", "wave"]], "none"],
      [11.5, "C", "hand", "她撐著桌子站起來，邊站邊講。", seat("sit_back"), seat("stand_desk"), "none"],
      [15.9, "A2", "follow", "把稿子收一收，走到桌子旁邊拿水瓶。", seat("stand_paper"), [[A, "deskR", "stand_talk"]], "none"]
    ] },
    { id: "SC04", title: "拆麥克風、脫外套", light: "L2", script: `△ 女主播低頭摸領口，找麥克風夾子。
女主播（低著頭，小聲）：這支麥克風，又夾到頭髮。
△ 夾子拆下來，放在桌上。
（停 1 秒）
△ 女主播把西裝外套從肩膀往下脫。
（停 2 秒）
△ 外套掛到椅背上。
女主播（累）：熱死了，冷氣到底有沒有開？
△ 女主播坐下來，把襯衫袖子往上捲兩折。
（停 1 秒）`, cuts: [
      [4.7, "E", "hand", "低頭摸領口，找麥克風夾子，夾子勾到頭髮。", seat("sit_down"), seat("sit_collar"), "none"],
      [7.7, "B", "hand", "夾子拆下來，放在桌上。", seat("sit_collar"), seat("sit_down"), "none"],
      [11.4, "C", "hand", "西裝外套從肩膀往下脫，脫到一半。", seat("jacket_a"), seat("jacket_b"), "none"],
      [15.1, "C", "hand", "外套已經掛在椅背，她站著講話。", [[A, "seat", "stand", "shirt"]], [[A, "seat", "stand_talk", "shirt"]], "none"],
      [18.6, "E", "hand", "坐下來，襯衫袖子往上捲兩折。", [[A, "seat", "sit_roll", "shirt"]], [[A, "seat", "sit_roll", "rolled"]], "none"]
    ] },
    { id: "SC05", title: "連續三段接成一段", light: "L2", script: `△ 女主播把耳機線繞成一圈。
女主播（轉頭向右）：欸，便當到了沒？
場務（畫面外右邊）：到了，放在化妝間。
△ 女主播轉回來，嘆一口氣。
女主播（累）：好，等我五分鐘。
△ 女主播低頭把剩下的稿子疊好。
（停 1 秒）`, cuts: [
      [3.0, "B", "hand", "把耳機線繞成一圈，抬頭往右邊問。", seat("sit_down"), seat("sit_right"), "none"],
      [6.2, "B", "hand", "聽完回答，轉回來，嘆一口氣。", seat("sit_right"), seat("sit_read"), "still"],
      [11.1, "B", "hand", "說完，低頭把剩下的稿子疊好。", seat("sit_read"), seat("sit_down"), "still"]
    ] }
  ];

  /* 示範 take：灰模動畫，有幾支故意弄壞，讓你練習挑片。bad 是故意弄壞的地方 */
  const shots = [
    ["SC01", "C010", 1, "fail", ["scene"], "水瓶自己滑走", "scene"], ["SC01", "C010", 2, "pass"],
    ["SC01", "C020", 1], ["SC01", "C020", 2, null, [], "", "lips"],
    ["SC01", "C030", 1, null, [], "", "hand"], ["SC01", "C030", 2],
    ["SC01", "C040", 1, "fail", ["hand"], "右手穿過桌子", "hand"],
    ["SC02", "C010", 1, "pass"],
    ["SC02", "C020", 1, null, [], "", "motion"], ["SC02", "C020", 2], ["SC02", "C020", 3, null, [], "", "scene"],
    ["SC02", "C030", 1, "fail", ["body"], "越播越矮", "body"], ["SC02", "C030", 2, "fail", ["lips"], "嘴慢半拍", "lips"], ["SC02", "C030", 3, "fail", ["body"], "", "body"],
    ["SC05", "C010", 1, "pass"], ["SC05", "C020", 1, "pass"], ["SC05", "C030", 1], ["SC05", "C030", 2, null, [], "", "face"]
  ];
  const DATA = window.SD_DEMO_DATA || { voice: {}, qa: {} };
  const place = (l) => l.map(([who, mark, pose, top]) => (top ? { who, mark, pose, top } : { who, mark, pose }));
  const day = Date.UTC(2026, 11, 28);
  const SD = window.SD;

  const film = () => {
    const f = { v: 1, id: "F000", title: "驗證階梯（示範）", ratio: "9:16", demo: true, stamp: "1", look: { note: "手機側拍的感覺，不置中，有雜物，棚燈混日光燈。" }, scenes: [] };
    for (const s of scenes) {
      const plan = SD.layout(SD.parseScript(s.script, [{ id: A, name: "女主播" }, { id: "ACT20", name: "導播" }, { id: G, name: "場務" }]));
      const sc = { id: s.id, title: s.title, place: "SET01", light: s.light, script: s.script, lines: plan.lines, cuts: [] };
      for (const l of sc.lines) { const d = DATA.voice[s.id + "_" + l.id]; if (d) { SD.setDur(sc, l.id, d); l.src = "tts"; l.audio = "F000_" + s.id + "_" + l.id + "_V01"; } }
      let t = 0;
      s.cuts.forEach(([out, cam, move, act, first, last, link], i) => {
        const id = "C" + String((i + 1) * 10).padStart(3, "0"), full = "F000_" + s.id + "_" + id;
        const c = SD.newCut(id, t, out, { act, cam, move, link, who: [...new Set([...first, ...last].map((x) => x[0]))], block: { first: place(first), last: place(last) } });
        const has = s.id === "SC01" || s.id === "SC02" || s.id === "SC05";
        if (has || (s.id === "SC04" && i === 0)) { if (link === "none") c.first = full + "_S01"; if (has) c.last = full + "_S02"; }
        if (s.id === "SC02" && i === 1) c.takes = 3;
        sc.cuts.push(c); t = out;
      });
      f.scenes.push(sc);
    }
    return f;
  };
  const media = () => {
    const out = [], f = film();
    for (const s of f.scenes) {
      for (const l of s.lines) if (l.audio) out.push({ id: l.audio, kind: "voice", demo: true, made: day, dur: l.dur, url: "demo/voice/" + s.id + "_" + l.id + ".mp3", name: "示範音，不是台灣腔" });
      s.cuts.forEach((c) => {
        const full = "F000_" + s.id + "_" + c.id, g = (which) => ({ cam: c.cam, light: s.light, ratio: "9:16", people: c.block[which] });
        if (s.id === "SC03") return;
        out.push({ id: full + "_S01", kind: "still", demo: true, made: day, gray: g("first"), place: s.place || "SET01", name: "灰模示範" });
        out.push({ id: full + "_S02", kind: "still", demo: true, made: day + 1, gray: g("last"), place: s.place || "SET01", name: "灰模示範" });
      });
    }
    /* 自動檢查的放大圖和並排圖：拿示範片段真的跑出來的 */
    for (const [id, rows] of Object.entries(DATA.qa)) for (const x of [id + "_sheet", ...rows.map((r) => r.pic).filter(Boolean)]) out.push({ id: x, kind: "sheet", demo: true, made: day, url: "demo/checks/" + x + ".jpg" });
    return out;
  };
  const takes = () => {
    const f = film();
    return shots.map(([scene, cut, n, verdict = null, why = [], note = "", bad = ""]) => {
      const s = f.scenes.find((x) => x.id === scene), i = s.cuts.findIndex((c) => c.id === cut), id = ["F000", scene, cut, "T" + String(n).padStart(2, "0")].join("_");
      return { id, film: "F000", scene, cut, n, state: "done", verdict, why, note, bad, frames: SD.keepFrames(s.cuts[i]), made: day + n * 1000, fp: SD.print(f, s, i), url: "demo/clips/" + id + ".mp4", qa: DATA.qa[id] || null, sheet: id + "_sheet" };
    });
  };
  window.SD_DEMO = { stamp: "1", film, media, takes, library: () => ({ v: 1, people: JSON.parse(JSON.stringify(people)), places: [{ id: "SET01", name: "小新聞棚", studio: "SET01", note: "", img: {} }] }) };
})();

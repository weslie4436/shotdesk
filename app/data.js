/* 資料都放在這台裝置的瀏覽器裡（IndexedDB）。家裡電腦連得上時再同步過去，連不上照樣能寫劇本、排分鏡。
   片子存檔 → 改動先記在這裡 → 有連線就送回家。瀏覽器不給存（無痕、預覽頁）時改放記憶體，並且講出來。 */
(() => {
  const SD = window.SD, R = SD.R;
  const A = (SD.app = {
    ready: false, film: null, lib: { v: 1, people: [], places: [] }, films: [], takes: [], jobs: [], media: new Map(), out: [],
    night: { start: "00:30", end: "07:30", idle: 15, fast: false, on: true }, nightNew: false, home: { state: "none", say: "" }, keep: true,
    ui: { board: "board", scene: "", cut: "", line: "", person: "", which: "first", tab: "people" }
  });

  /* ---------- 存放的地方 ---------- */
  const STORES = ["doc", "blob", "take", "job", "media", "kv", "out"];
  let db = null;
  const mem = Object.fromEntries(STORES.map((s) => [s, new Map()]));
  const openDb = () => new Promise((ok) => {
    let done = false;
    const end = (v) => { if (!done) { done = true; ok(v); } };
    try {
      const q = indexedDB.open("shotdesk", 1);
      q.onupgradeneeded = () => { for (const s of STORES) q.result.createObjectStore(s); };
      q.onsuccess = () => end(q.result);
      q.onerror = q.onblocked = () => end(null);
      setTimeout(() => end(null), 3000);
    } catch (e) { end(null); }
  });
  const ask = (store, mode, f) => new Promise((ok, no) => {
    const t = db.transaction(store, mode), q = f(t.objectStore(store));
    t.oncomplete = () => ok(q && q.result); t.onerror = t.onabort = () => no(t.error || new Error("存檔失敗"));
    if (mode === "readwrite" && q && t.commit) t.commit();        /* 不等回音直接寫進去，關頁面那一刻才來得及 */
  });
  /* 先讀再改再寫，中間不讓別人插進來 */
  const change = (store, key, f) => new Promise((ok, no) => {
    const t = db.transaction(store, "readwrite"), o = t.objectStore(store), q = o.get(key);
    let v; q.onsuccess = () => { v = f(q.result); if (v) o.put(v, key); };
    t.oncomplete = () => ok(v); t.onerror = t.onabort = () => no(t.error || new Error("存檔失敗"));
  });
  /* 每份資料的版本號記一份在手上：關頁面那一刻只來得及寫一次，來不及先讀再寫 */
  const revs = {}, note = (s, v) => { if (s === "doc" && v) revs[v.id] = v.rev || 0; return v; };
  const box = {
    get: (s, k) => (db ? ask(s, "readonly", (o) => o.get(k)) : Promise.resolve(mem[s].get(k))).then((v) => note(s, v)),
    put: (s, k, v) => { note(s, v); return db ? ask(s, "readwrite", (o) => o.put(v, k)) : Promise.resolve(void mem[s].set(k, v)); },
    change: async (s, k, f) => { if (db) return note(s, await change(s, k, f)); const v = f(mem[s].get(k)); if (v) mem[s].set(k, v); return note(s, v); },
    del: (s, k) => (db ? ask(s, "readwrite", (o) => o.delete(k)) : Promise.resolve(void mem[s].delete(k))),
    all: (s) => (db ? ask(s, "readonly", (o) => o.getAll()) : Promise.resolve([...mem[s].values()]))
  };
  SD.box = box;
  const copy = (x) => JSON.parse(JSON.stringify(x));
  SD.copy = copy;

  /* ---------- 小訊息：畫面下方一行，會自己消失，可以帶一個動作 ---------- */
  let sayT = 0;
  SD.say = (text, act) => { A.toast = { text, act }; clearTimeout(sayT); sayT = setTimeout(() => { A.toast = null; SD.draw(); }, act ? 7000 : 4000); SD.draw(); };

  /* ---------- 片子和選角：改 → 記下復原 → 自動存 ---------- */
  const undo = [], redo = [];
  let last = { key: "", at: 0 };
  SD.canUndo = () => undo.length > 0;
  SD.canRedo = () => redo.length > 0;
  const libKey = () => (A.film && A.film.demo ? "library-demo" : "library");
  const snap = (what) => ({ what, film: A.film.id, doc: JSON.stringify(what === "lib" ? A.lib : A.film) });
  /* 打字、拖曳是停手 0.35 秒才存，其他的馬上存。要送回家、要關頁面的時候，用 flush 把還在等的先存好，順序才不會亂 */
  const saving = {}, waiting = {};
  const run = (key) => { const f = waiting[key]; delete waiting[key]; clearTimeout(saving[key]); return f && f(); };
  const later = (key, f, wait = 350) => { clearTimeout(saving[key]); waiting[key] = f; saving[key] = setTimeout(() => run(key), wait); };
  SD.flush = () => Promise.all(Object.keys(waiting).map(run));
  const store = (what, wait) => {
    const doc = what === "lib" ? A.lib : A.film, key = what === "lib" ? libKey() : A.film.id, demo = A.film.demo;
    later(key, async () => {
      try {
        await box.put("doc", key, { id: key, rev: revs[key] || 0, dirty: !demo, updated: Date.now(), doc: copy(doc) });
        if (!demo && SD.home) SD.home.push();
      } catch (e) { SD.say("這台裝置存不進去：" + (e && e.message ? e.message : "空間可能滿了") + "。先用「匯出」把片子留下來。"); }
    }, wait);
  };
  /* key 一樣而且 1.2 秒內連著改（打字、拖曳），算同一步 */
  SD.edit = (label, fn, key = "", what = "film") => {
    const now = Date.now();
    if (!(key && key === last.key && now - last.at < 1200)) { undo.push({ label, ...snap(what) }); if (undo.length > 120) undo.shift(); }
    last = { key, at: now }; redo.length = 0;
    const out = fn(what === "lib" ? A.lib : A.film);
    A.rev = (A.rev || 0) + 1;
    store(what, key ? 350 : 0); SD.draw();
    return out;
  };
  SD.editLib = (label, fn, key) => SD.edit(label, fn, key, "lib");
  const swap = (from, to) => {
    const s = from.pop();
    if (!s) return;
    if (s.film !== A.film.id) { from.length = 0; SD.draw(); return; }
    to.push({ label: s.label, ...snap(s.what) });
    if (s.what === "lib") A.lib = JSON.parse(s.doc); else A.film = JSON.parse(s.doc);
    last = { key: "", at: 0 }; A.rev = (A.rev || 0) + 1; store(s.what); fixUi(); SD.draw();
  };
  SD.undo = () => { const l = undo.length && undo[undo.length - 1].label; swap(undo, redo); if (l) SD.say("已復原：" + l); };
  SD.redo = () => swap(redo, undo);

  /* ---------- 現在選到哪裡 ---------- */
  SD.scene = () => A.film.scenes.find((s) => s.id === A.ui.scene) || A.film.scenes[0] || null;
  SD.cutAt = () => { const s = SD.scene(); if (!s) return -1; const i = s.cuts.findIndex((c) => c.id === A.ui.cut); return i < 0 ? (s.cuts.length ? 0 : -1) : i; };
  const fixUi = () => {
    const s = SD.scene();
    A.ui.scene = s ? s.id : "";
    if (s && !s.cuts.some((c) => c.id === A.ui.cut)) A.ui.cut = s.cuts[0] ? s.cuts[0].id : "";
    if (s && !s.lines.some((l) => l.id === A.ui.line)) A.ui.line = "";
    if (!A.lib.people.some((p) => p.id === A.ui.person)) A.ui.person = A.lib.people[0] ? A.lib.people[0].id : "";
  };
  SD.go = (ui) => { Object.assign(A.ui, ui); fixUi(); later("ui", () => box.put("kv", "ui", { film: A.film.id, ...A.ui }).catch(() => {})); SD.draw(); };
  SD.setNight = (n) => { Object.assign(A.night, n); box.put("kv", "night", A.night).catch(() => {}); if (SD.home && (!A.film.demo || SD.home.on())) SD.home.night(); SD.draw(); };

  /* ---------- 每個 cut 的狀態：資料有動才重算 ---------- */
  let memo = { tag: "", map: new Map() };
  SD.stateOf = (scene, i) => {
    const tag = [A.film.id, A.rev, A.takeRev, A.jobRev].join("/");
    if (memo.tag !== tag) memo = { tag, map: new Map() };
    const k = scene.id + "/" + i;
    if (!memo.map.has(k)) memo.map.set(k, SD.cutState(A.film, scene, i, A.takes, A.jobs));
    return memo.map.get(k);
  };
  SD.countOf = (key) => A.film.scenes.reduce((n, s) => n + s.cuts.filter((c, i) => SD.stateOf(s, i).key === key).length, 0);
  SD.who = (id) => A.lib.people.find((p) => p.id === id) || null;
  SD.nameOf = (id) => { const p = SD.who(id); return p ? p.name : id; };

  /* ---------- 圖、聲音、影片 ---------- */
  const urls = new Map(), asked = new Set();
  const rand = () => Math.random().toString(36).slice(2, 6).padEnd(4, "0");
  SD.putMedia = async (rec, blob) => {
    rec.made = rec.made || Date.now();
    if (A.film.demo) rec.demo = true;
    if (blob) { rec.type = blob.type; rec.size = blob.size; await box.put("blob", rec.id, blob); urls.set(rec.id, URL.createObjectURL(blob)); }
    A.media.set(rec.id, rec); await box.put("media", rec.id, rec);
    if (blob && !A.film.demo && SD.home) SD.home.upload(rec.id);
    SD.draw();
    return rec.id;
  };
  SD.addPicture = async (owner, file, more = {}) => {
    const url = URL.createObjectURL(file);
    const im = await new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => no(new Error("這個檔案不是圖片，或瀏覽器打不開")); i.src = url; }).finally(() => setTimeout(() => URL.revokeObjectURL(url), 500));
    return SD.putMedia({ id: owner + "_U" + rand(), kind: "still", w: im.naturalWidth, h: im.naturalHeight, name: file.name || "", ...more }, file);
  };
  SD.addSound = async (owner, blob, more = {}) => {
    const buf = await SD.sound.decode(await blob.arrayBuffer());
    return { id: await SD.putMedia({ id: owner + "_R" + rand(), kind: "voice", dur: SD.r2(buf.duration), ...more }, blob), dur: SD.r2(buf.duration) };
  };
  /* 拿得到就回網址，拿不到先回空的，載好會自己重畫 */
  SD.url = (id, size = 0) => {
    if (!id) return "";
    const m = A.media.get(id);
    if (!m) return "";
    if (m.gray) return SD.gray(m.gray, size || 200);
    if (m.url) return m.url;
    if (urls.has(id)) return urls.get(id);
    if (!asked.has(id)) {
      asked.add(id);
      box.get("blob", id).then((b) => { if (b) { urls.set(id, URL.createObjectURL(b)); SD.draw(); } else if (SD.home && SD.home.on()) { urls.set(id, SD.home.media(id)); SD.draw(); } }).catch(() => {});
    }
    return SD.home && SD.home.on() ? SD.home.media(id) : "";
  };
  SD.mediaOf = (owner, kind) => [...A.media.values()].filter((m) => m.id.startsWith(owner + "_") && (!kind || m.kind === kind)).sort((a, b) => a.made - b.made || (a.id < b.id ? -1 : 1));

  /* ---------- 灰模圖：排隊慢慢畫，畫過的留著 ---------- */
  const grays = new Map(), todo = [];
  let drawing = false;
  const pump = () => {
    if (drawing || !todo.length) return;
    drawing = true;
    const run = () => {
      const t0 = performance.now();
      while (todo.length && performance.now() - t0 < 24) { const j = todo.shift(); try { j(); } catch (e) { console.error(e); } }
      drawing = false; SD.draw(); if (todo.length) pump();
    };
    (window.requestIdleCallback || ((f) => setTimeout(f, 16)))(run, { timeout: 200 });
  };
  const paint = (img) => { const c = document.createElement("canvas"); c.width = img.w; c.height = img.h; c.getContext("2d").putImageData(new ImageData(img.data, img.w, img.h), 0, 0); return c; };
  const later2 = (key, make, first) => {
    if (grays.has(key)) return grays.get(key);
    grays.set(key, "");
    const job = () => { const c = paint(make()); c.toBlob((b) => { grays.set(key, URL.createObjectURL(b)); SD.draw(); }, "image/png"); };
    if (first) todo.unshift(job); else todo.push(job);
    pump();
    return "";
  };
  const studio = () => window.SD_STUDIO;
  /* spec: {cam, light, ratio, people:[{who, mark, pose}]}；who 用角色編號，身高體型從選角資料拿 */
  SD.gray = (spec, size) => {
    const S = studio(), cam = S.cams.find((c) => c.id === spec.cam) || S.cams[0], wide = spec.ratio === "16:9";
    const h = wide ? Math.round((size * 9) / 16 / 8) * 8 : Math.round(size / 8) * 8, w = wide ? Math.round(size / 8) * 8 : Math.round((size * 9) / 16 / 8) * 8;
    const cast = (spec.people || []).map((p) => ({ ...p, who: body(p.who) }));
    const key = SD.hash(JSON.stringify([cam, spec.light || "L1", cast, w, h]));
    return later2(key, () => SD.PV.render(SD.PV.scene(S, cast, cam), cam, w, h, { ss: size > 500 ? 1 : 2, light: spec.light || "L1" }), size < 260);
  };
  /* 站位灰模圖跟著工作單一起回家，出圖的模型照它擺位置。同一個站位只存一次 */
  SD.grayPicture = async (owner, spec) => {
    const S = studio(), cam = S.cams.find((c) => c.id === spec.cam) || S.cams[0], [w, h] = R.sizes[spec.ratio] || R.sizes["9:16"], cast = (spec.people || []).map((p) => ({ ...p, who: body(p.who) }));
    const id = owner + "_G" + SD.hash(JSON.stringify([cam, spec.light || "L1", cast, w, h])).slice(0, 8);
    if (A.media.has(id)) return id;
    const blob = await new Promise((ok) => paint(SD.PV.render(SD.PV.scene(S, cast, cam), cam, w, h, { ss: 1, light: spec.light || "L1" })).toBlob(ok, "image/png"));
    return SD.putMedia({ id, kind: "layout", w, h }, blob);
  };
  const body = (id) => { const p = SD.who(id) || {}; return { height: p.height || 165, sex: p.sex || "F", hair: p.hair || "long", build: p.build || {}, tone: toneOf(id) }; };
  /* 臉和手大概在畫面哪裡（0 到 1），放大檢查的時候一按就到 */
  SD.spotOf = (scene, i, which, what) => {
    const b = SD.block(A.film, scene, i, which), S = studio(), cam = S.cams.find((c) => c.id === b.cam) || S.cams[0], M = SD.PV.scene(S, b.people.map((p) => ({ ...p, who: body(p.who) })), cam), sp = M.spots[0];
    if (!sp) return { x: 0.5, y: 0.4 };
    const [w, h] = A.film.ratio === "16:9" ? [864, 480] : [480, 864], q = what === "face" ? SD.PV.project(cam, w, h, sp.head) : (() => { const a = SD.PV.project(cam, w, h, sp.hands[0]), c = SD.PV.project(cam, w, h, sp.hands[1]); return { x: (a.x + c.x) / 2, y: (a.y + c.y) / 2 }; })();
    return { x: Math.min(0.95, Math.max(0.05, q.x / w)), y: Math.min(0.95, Math.max(0.05, q.y / h)) };
  };
  const toneOf = (id) => 0.3 + (((parseInt((/\d+/.exec(id || "") || ["0"])[0], 10) * 7) % 10) / 10) * 0.24;
  SD.toneOf = toneOf;
  SD.mannequin = (p, h, tall = 2.0, yaw = 180) => {
    const who = { height: p.height || 165, sex: p.sex, hair: p.hair, build: p.build || {}, tone: toneOf(p.id) };
    return later2(SD.hash(JSON.stringify([who, h, tall, yaw])), () => SD.PV.lineup([who], Math.round(h * 0.42), h, { tall, yaw }), true);
  };
  /* 這個 cut 的站位 → 灰模。沒設定站位就用「主角坐在主播位」頂著 */
  SD.block = (film, scene, i, which) => {
    const c = scene.cuts[i], b = (c.block || {})[which];
    const people = b || (c.who.length ? c.who : []).slice(0, 2).map((who, k) => ({ who, mark: k ? "seat2" : "seat", pose: "sit_read" }));
    return { cam: c.cam || "A", light: scene.light || "L1", ratio: film.ratio, people };
  };
  /* 首幀或尾幀要顯示哪張：有選好的圖就用圖，沒有就用灰模（回傳會註明是哪一種） */
  SD.frameOf = (scene, i, which, size) => {
    const c = scene.cuts[i];
    let id = which === "last" ? c.last : SD.firstOf(scene, i).id;
    if (!id && which === "first") {
      const f = SD.firstOf(scene, i);
      if (f.from === "take" || f.from === "motion") { const t = SD.source(A.takes, scene, c, f.prev), k = t && SD.tailId(t, f.prev); if (t) id = A.media.get(k) ? k : t.tail || ""; }
    }
    const m = id && A.media.get(id);
    if (m) return { id, src: SD.url(id, size), gray: !!m.gray, set: true };
    const f = SD.firstOf(scene, i);
    const from = which === "first" && f.prev ? SD.block(A.film, scene, i - 1, "last") : SD.block(A.film, scene, i, which);
    if (which === "first" && f.prev) from.cam = scene.cuts[i].cam || from.cam;
    return { id: "", src: SD.gray(from, size), gray: true, set: false };
  };

  /* ---------- 判定和工作單：先在這台記下，再送回家 ---------- */
  const putOut = async (op, always) => {
    if (A.film.demo && !always) return;
    op.key = Date.now().toString(36) + rand();
    A.out.push(op); await box.put("out", op.key, op);
    if (SD.home) SD.home.push();
  };
  SD.cutOf = (t) => { const s = A.film.scenes.find((x) => x.id === t.scene); return s && s.cuts.find((x) => x.id === t.cut); };
  SD.judge = (id, verdict, why = [], note = "") => {
    const t = A.takes.find((x) => x.id === id);
    if (!t) return;
    const before = A.takes.filter((x) => x.scene === t.scene && x.cut === t.cut).map((x) => ({ id: x.id, verdict: x.verdict, why: x.why, note: x.note }));
    const set = (x, v) => { Object.assign(x, v); box.put("take", x.id, x).catch(() => {}); };
    const cut = SD.cutOf(t);
    if (verdict === "pass" && !(cut && cut.all)) for (const x of A.takes) if (x !== t && x.scene === t.scene && x.cut === t.cut && x.verdict === "pass") set(x, { verdict: null, why: [] });
    set(t, { verdict, why: verdict === "fail" ? why : [], note });
    A.takeRev = (A.takeRev || 0) + 1;
    putOut({ op: "judge", take: id, verdict, why, note });
    return before;
  };
  SD.unjudge = (before) => { for (const b of before) { const t = A.takes.find((x) => x.id === b.id); if (t && (t.verdict !== b.verdict || t.note !== b.note)) SD.judge(b.id, b.verdict, b.why || [], b.note || ""); } SD.draw(); };
  SD.addJob = (kind, more) => {
    const j = { id: "w" + Date.now().toString(36) + rand(), film: A.film.id, kind, state: "queued", made: Date.now(), ...more };
    A.jobs.push(j); A.jobRev = (A.jobRev || 0) + 1; box.put("job", j.id, j).catch(() => {});
    putOut({ op: "job", job: j }); SD.draw();
    return j;
  };
  SD.dropJob = (id) => {
    A.jobs = A.jobs.filter((j) => j.id !== id); A.jobRev = (A.jobRev || 0) + 1; box.del("job", id).catch(() => {});
    putOut({ op: "drop", job: id }); SD.draw();
  };

  /* ---------- 開片、換片、新片、刪片 ---------- */
  const listFilms = SD.listFilms = async () => {
    const all = (await box.all("doc")).filter((d) => /^F\d{3}$/.test(d.id));
    A.films = all.map((d) => ({ id: d.id, title: d.doc.title, updated: d.updated, demo: !!d.doc.demo, ladder: !!d.doc.ladder })).filter((f) => !f.demo).sort((a, b) => b.updated - a.updated);
    A.kept = SD.home ? await SD.home.kept() : [];
  };
  SD.open = async (id) => {
    if (SD.sound && SD.sound.recording) await SD.sound.finish();
    let film = null, lib = null, takes = [], jobs = [], media = [];
    if (id === "F000") {
      const saved = await box.get("doc", "F000"), demo = window.SD_DEMO;
      if (saved && saved.doc.stamp === demo.stamp) { film = saved.doc; lib = ((await box.get("doc", "library-demo")) || {}).doc; }
      film = film || demo.film(); lib = lib || demo.library(); takes = demo.takes(); media = demo.media(); jobs = [];
      const mine = new Map((await box.all("take")).filter((t) => t.film === "F000").map((t) => [t.id, t]));
      takes = takes.map((t) => (mine.has(t.id) ? { ...t, verdict: mine.get(t.id).verdict, why: mine.get(t.id).why, note: mine.get(t.id).note } : t));
      jobs = (await box.all("job")).filter((j) => j.film === "F000");
      media = [...media, ...(await box.all("media")).filter((m) => m.id.startsWith("F000_") || m.demo)];
    } else {
      const d = await box.get("doc", id);
      if (!d) return SD.open("F000");
      film = d.doc; lib = ((await box.get("doc", "library")) || {}).doc || { v: 1, people: [], places: [] };
      takes = (await box.all("take")).filter((t) => t.film === id); jobs = (await box.all("job")).filter((j) => j.film === id);
      media = (await box.all("media")).filter((m) => !m.demo && !m.id.startsWith("F000_"));
    }
    if (!lib.places.length) lib.places = [{ id: "SET01", name: "小新聞棚", studio: "SET01", note: "", img: {} }];
    Object.assign(A, { film, lib, takes, jobs, media: new Map(media.map((m) => [m.id, m])) });
    A.rev = (A.rev || 0) + 1; A.takeRev = (A.takeRev || 0) + 1; A.jobRev = (A.jobRev || 0) + 1;
    undo.length = redo.length = 0; fixUi(); await listFilms(); SD.go({}); if (SD.home && !film.demo) SD.home.pull();
  };
  SD.newFilm = async (title, ratio, more = {}) => {
    const all = await box.all("doc"), id = SD.nextId(all.filter((d) => /^F\d{3}$/.test(d.id)), "F", 3);
    const film = { v: 1, id, title: title || "還沒取名", ratio: ratio || "9:16", look: { note: "" }, scenes: [SD.newScene([])], ...more };
    await box.put("doc", id, { id, rev: 0, dirty: true, updated: Date.now(), doc: film });
    await SD.open(id); SD.go({ board: "sound", tab2: "script" }); if (SD.home) SD.home.push();
  };
  SD.newScene = (list) => ({ id: SD.nextId(list, "SC"), title: "", place: "SET01", light: "L1", script: "", lines: [], cuts: [] });
  /* 別台刪了這支片，可是你在這台還有沒送回家的改動：片子留著，圖和聲音重送一次；拍好的影片已經進垃圾桶，清單跟著清掉 */
  SD.keepFilm = async (id) => {
    for (const s of ["take", "job"]) for (const x of await box.all(s)) if (x.film === id) await box.del(s, x.id);
    for (const m of await box.all("media")) if (m.id.startsWith(id + "_") && m.sent) { if (await box.get("blob", m.id)) await box.put("media", m.id, { ...m, sent: false }); else await box.del("media", m.id); }
    if (A.film.id === id) await SD.open(id);
  };
  /* 這台裝置上跟這支片有關的全部拿掉。told 是家裡已經知道了（別台刪的），就不用再講一次 */
  SD.dropFilm = async (id, told) => {
    const d = await box.get("doc", id);
    await box.del("doc", id);
    for (const s of ["take", "job"]) for (const x of await box.all(s)) if (x.film === id) await box.del(s, x.id);
    for (const m of await box.all("media")) if (m.id.startsWith(id + "_")) { await box.del("blob", m.id); await box.del("media", m.id); }
    for (const op of [...A.out]) if ((op.job && op.job.film === id) || String(op.take || "").startsWith(id + "_")) { A.out = A.out.filter((x) => x !== op); await box.del("out", op.key); }
    if (d && d.rev && !told) await putOut({ op: "dropfilm", film: id }, true);
    await listFilms(); if (A.film.id === id || !told) await SD.open(A.films[0] ? A.films[0].id : "F000"); else SD.draw();
  };

  /* ---------- 還沒接上家裡就先寫的東西，接上那一刻編號可能跟家裡的撞在一起。不是同一份就換新號碼，兩邊都留著 ---------- */
  const swapId = (x, was, to) => JSON.parse(JSON.stringify(x).split(`"${was}"`).join(`"${to}"`).split(`"${was}_`).join(`"${to}_`));
  const isFilm = (d) => /^F\d{3}$/.test(d.id) && d.id !== "F000";
  const moveMedia = async (was, to) => {
    for (const m of await box.all("media")) if (m.id.startsWith(was + "_")) {
      const n = { ...swapId(m, was, to), sent: false }, b = await box.get("blob", m.id);
      if (b) { await box.put("blob", n.id, b); await box.del("blob", m.id); }
      await box.put("media", n.id, n); await box.del("media", m.id);
    }
  };
  SD.moveFilm = async (was) => {
    const to = SD.nextId((await box.all("doc")).filter(isFilm), "F", 3), d = await box.get("doc", was);
    await moveMedia(was, to);
    for (const s of ["take", "job"]) for (const x of await box.all(s)) if (x.film === was) { const n = swapId(x, was, to); await box.del(s, x.id); await box.put(s, n.id, n); }
    A.out = A.out.map((op) => swapId(op, was, to)); for (const op of A.out) await box.put("out", op.key, op);
    await box.put("doc", to, { ...swapId(d, was, to), rev: 0, dirty: true }); await box.del("doc", was);
    return to;
  };
  /* 選角：同一個編號同一個名字當成同一個人，家裡有的為準、缺的補上；名字不同就是兩個人，這台的換新號碼 */
  SD.mergeLib = async (home) => {
    const mine = (await box.get("doc", "library")).doc, out = copy(home);
    for (const kind of ["people", "places"]) for (const p of mine[kind] || []) {
      out[kind] = out[kind] || [];
      const h = out[kind].find((x) => x.id === p.id);
      if (!h) { out[kind].push(p); continue; }
      if (h.name === p.name && p.name !== "還沒取名") { for (const k of ["img", "voice", "said"]) if (p[k]) h[k] = { ...p[k], ...(h[k] || {}) }; continue; }
      const to = SD.nextId([...out[kind], ...mine[kind]], p.id.slice(0, 3));
      await moveMedia(p.id, to);
      for (const d of (await box.all("doc")).filter(isFilm)) if (!d.rev) await box.put("doc", d.id, { ...swapId(d, p.id, to), dirty: true });
      out[kind].push(swapId(p, p.id, to));
    }
    return out;
  };
  SD.resetDemo = async () => {
    for (const s of ["take", "job"]) for (const x of await box.all(s)) if (x && x.film === "F000") await box.del(s, x.id);
    for (const m of await box.all("media")) if (m.demo || m.id.startsWith("F000_")) { await box.del("blob", m.id); await box.del("media", m.id); }
    await box.del("doc", "F000"); await box.del("doc", "library-demo"); await SD.open("F000"); SD.say("示範片已經恢復原狀");
  };

  /* ---------- 匯出、匯入：一個檔案帶走整支片（圖和聲音也在裡面） ---------- */
  const b64 = (blob) => new Promise((ok) => { const r = new FileReader(); r.onload = () => ok(r.result); r.readAsDataURL(blob); });
  SD.exportFilm = async () => {
    const used = new Set(JSON.stringify([A.film, A.lib]).match(/"[A-Z]+\d+(?:_[A-Za-z0-9]+)+"/g) || []), media = [];
    for (const m of A.media.values()) { if (!used.has('"' + m.id + '"') && !m.id.startsWith(A.film.id + "_")) continue; if (m.kind === "video") continue; const b = await box.get("blob", m.id); media.push({ ...m, data: b ? await b64(b) : undefined }); }
    const text = JSON.stringify({ kind: "shotdesk", v: 1, film: A.film, library: A.lib, takes: A.takes, media });
    return new Blob([text], { type: "application/json" });
  };
  SD.importFilm = async (file) => {
    const j = JSON.parse(await file.text());
    if (j.kind !== "shotdesk" || !j.film) throw new Error("這不是從這裡匯出的檔案");
    const all = await box.all("doc"), film = j.film, was = film.id;
    delete film.demo; delete film.stamp;
    if (was === "F000" || all.some((d) => d.id === was)) film.id = SD.nextId(all.filter((d) => /^F\d{3}$/.test(d.id)), "F", 3);
    const re = (s) => JSON.parse(JSON.stringify(s).split(was + "_").join(film.id + "_"));
    await box.put("doc", film.id, { id: film.id, rev: 0, dirty: true, updated: Date.now(), doc: re(film) });
    const lib = ((await box.get("doc", "library")) || { rev: 0, doc: { v: 1, people: [], places: [] } });
    for (const p of j.library.people || []) if (!lib.doc.people.some((x) => x.id === p.id)) lib.doc.people.push(p);
    await box.put("doc", "library", { ...lib, id: "library", dirty: true, updated: Date.now() });
    for (const m of re(j.media || [])) { const { data, sent: _, ...rec } = m; if (data) await box.put("blob", rec.id, await (await fetch(data)).blob()); await box.put("media", rec.id, rec); }
    for (const t of re(j.takes || [])) await box.put("take", t.id, { ...t, film: film.id });
    await SD.open(film.id);
  };

  /* was：預覽頁換版時留下來的東西，正式網址用不到 */
  SD.boot = async (was = {}) => {
    db = await openDb(); A.keep = !!db;
    if (!db && was.film && was.lib) for (const [id, doc] of [[was.film.id, was.film], [was.film.demo ? "library-demo" : "library", was.lib]]) await box.put("doc", id, { id, rev: 0, dirty: false, updated: Date.now(), doc });
    A.night = { ...A.night, ...((await box.get("kv", "night")) || {}) };
    A.nightNew = !!(await box.get("kv", "nightNew")); A.out = await box.all("out");
    const { film, ...rest } = { ...((await box.get("kv", "ui")) || {}), ...(was.ui || {}) };
    Object.assign(A.ui, rest);
    await SD.open(film || "F000");
    A.ready = true;
    if (navigator.storage && navigator.storage.persist && A.keep) navigator.storage.persist().catch(() => {});
    void R;
  };
})();

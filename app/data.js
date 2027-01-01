/* 資料都放在這台裝置的瀏覽器裡（IndexedDB）。家裡電腦連得上時再同步過去，連不上照樣能寫劇本、排分鏡。
   片子存檔 → 改動先記在這裡 → 有連線就送回家。瀏覽器不給存（無痕、預覽頁）時改放記憶體，並且講出來。 */
(() => {
  const SD = window.SD, R = SD.R;
  const A = (SD.app = {
    ready: false, film: null, lib: { v: 1, people: [], places: [] }, films: [], takes: [], jobs: [], media: new Map(), out: [],
    night: { start: "00:30", end: "07:30", idle: 15, fast: false, on: true, ...SD.R.tune }, nightNew: false, home: { state: "none", say: "" }, keep: true,
    ui: { board: "write", scene: "", cut: "", line: "", person: "", which: "first", tab: "people" }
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
  /* 每份資料的版本號記一份在手上：關頁面那一刻只來得及寫一次，來不及先讀再寫。
     手上的內容真的換成那一版，才改這個號碼。光是讀到不算，不然舊內容會頂著新號碼存回去，把別台改的蓋掉 */
  const revs = {};
  SD.base = (id, rev) => { revs[id] = rev || 0; };
  /* 手上這份、它的號碼、這台存的那份，三樣要一起換。所以開片、收別台的新版本、送回家之後換號碼，一件做完才輪下一件。
     插隊的話，舊內容會配到新號碼，把別台改的蓋掉；或新內容配到舊號碼，變成自己跟自己打架。
     裡面不能再排一次隊（SD.open 自己會排），不然會互相等到天荒地老 */
  let line = Promise.resolve();
  SD.alone = (f) => { const p = line.then(f); line = p.catch(() => {}); return p; };
  /* 同一台裝置開了兩個分頁：一頁存了就喊一聲，另一頁重讀 */
  let wire = null;
  try { wire = new BroadcastChannel("shotdesk"); } catch (e) { /* 舊瀏覽器沒有，換回那一頁的時候會自己重讀 */ }
  const tell = (s, k) => (v) => { if (wire && s === "doc") wire.postMessage(k); return v; };
  const box = {
    get: (s, k) => (db ? ask(s, "readonly", (o) => o.get(k)) : Promise.resolve(mem[s].get(k))),
    put: (s, k, v) => (db ? ask(s, "readwrite", (o) => o.put(v, k)) : Promise.resolve(void mem[s].set(k, v))).then(tell(s, k)),
    change: async (s, k, f) => { if (db) return change(s, k, f).then(tell(s, k)); const v = f(mem[s].get(k)); if (v) mem[s].set(k, v); return v; },
    del: (s, k) => (db ? ask(s, "readwrite", (o) => o.delete(k)) : Promise.resolve(void mem[s].delete(k))).then(tell(s, k)),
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
  SD.pending = (id) => !!waiting[id];
  /* 每份資料你改過幾次。要換掉手上那份之前看一下，數字變了就是你剛好又改了一筆 */
  const touched = {};
  SD.touched = (id) => touched[id] || 0;
  const store = (what, wait) => {
    const film = A.film, demo = film.demo, doc = what === "lib" ? A.lib : film, key = what === "lib" ? libKey() : film.id;
    touched[key] = SD.touched(key) + 1;
    later(key, async () => {
      try {
        await box.put("doc", key, { id: key, rev: revs[key] || 0, dirty: !demo, updated: Date.now(), doc: copy(doc) });
        /* 示範片只改了選角的話，片子也要存一份。打開的時候是看片子才知道這份選角是哪一版示範的 */
        if (demo && what === "lib") await box.change("doc", film.id, (x) => (x && x.doc.stamp === film.stamp ? null : { id: film.id, rev: 0, dirty: false, updated: Date.now(), doc: copy(film) }));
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
  /* 副導每一場都要照做的規則，一行一條。沒改過就是規則表上那幾條，清空就是不給 */
  SD.taste = (lib) => (typeof (lib || {}).taste === "string" ? lib.taste : R.taste.join("\n"));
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
  /* 照尺寸蓋好的場景本來就在清單裡：攝影棚，還有 specs/sets.js 那幾個 */
  const withPlace = (lib) => { const l = (lib.places = lib.places || []), own = (id, name) => ({ id, name, studio: id, note: "", img: {} }); if (!l.some((p) => p.id === "SET01")) l.unshift(own("SET01", "小新聞棚")); for (const s of SD.ST ? SD.ST.all() : []) if (!l.some((p) => p.id === s.id)) l.push(own(s.id, s.name)); return lib; };
  /* 換成別台或別頁存的版本。之前的復原對不上了要清掉，不然按下去會把人家改的洗掉 */
  SD.adopt = (d) => {
    const lib = d.id !== A.film.id;
    if (lib) A.lib = withPlace(copy(d.doc)); else A.film = copy(d.doc);
    SD.base(d.id, d.rev);
    for (const l of [undo, redo]) for (let i = l.length; i--;) if (l[i].what === (lib ? "lib" : "film")) l.splice(i, 1);
    last = { key: "", at: 0 }; A.rev = (A.rev || 0) + 1;
  };
  /* 別的分頁存過了，把手上這份換成新的 */
  const reread = async (id) => {
    if (!A.ready) return;
    const mine = () => id === A.film.id || id === libKey();
    if (!mine()) { if (/^F\d{3}$/.test(id)) { await listFilms(); SD.draw(); } return; }
    const lost = await SD.alone(async () => {
      while (mine() && !waiting[id]) {                       /* 這頁正在打字就不管，等一下會自己存 */
        const n = A.rev, d = await box.get("doc", id);
        if (A.rev !== n || waiting[id]) continue;            /* 讀的時候你又改了一筆 */
        if (!d || (id === A.film.id && SD.other(d.doc, A.film))) {      /* 拿掉了，或別頁幫它換了號碼：跟著自己這支走，不要變成別支 */
          if (id !== A.film.id || A.film.demo) return "";
          const to = (await box.all("doc")).find((x) => x.id !== id && A.film.born && x.doc.born === A.film.born);
          return to ? to.id : id;
        }
        if (JSON.stringify(d.doc) === JSON.stringify(id === A.film.id ? A.film : A.lib)) SD.base(id, d.rev); else { SD.adopt(d); fixUi(); SD.draw(); }
        return "";
      }
    });
    if (lost) await SD.open(lost);
  };
  if (wire) wire.onmessage = (e) => { reread(e.data).catch(() => {}); };
  const back = async () => {
    if (!A.ready || document.visibilityState !== "visible") return;
    await reread(A.film.id); await reread(libKey());
    if (!A.keep || A.film.demo) return;
    const id = A.film.id, list = A.out, size = list.length, n = A.takeRev, out = await box.all("out"), takes = (await box.all("take")).filter((t) => t.film === id);
    if (A.out === list && list.length === size) A.out = out;                 /* 讀的時候你又做了什麼，就以手上的為準 */
    if (A.film.id === id && A.takeRev === n) { A.takes = takes; A.takeRev++; }
    SD.draw();
  };
  for (const [who, ev] of [[document, "visibilitychange"], [window, "focus"], [window, "pageshow"]]) who.addEventListener(ev, () => { back().catch(() => {}); });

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
  /* 幾點跑、怎麼拍（進階設定那幾個值）。只送改過的那幾項回家，別台改的別項不會被洗掉 */
  SD.setNight = (n) => { Object.assign(A.night, n); box.put("kv", "night", A.night).catch(() => {}); if (SD.home && (!A.film.demo || SD.home.on())) SD.home.night(Object.keys(n)); SD.draw(); };
  Object.defineProperty(SD, "tune", { get: () => A.night });

  /* ---------- 每個 cut 的狀態：資料有動才重算 ---------- */
  let memo = { tag: "", map: new Map() };
  SD.stateOf = (scene, i) => {
    const tag = [A.film.id, A.rev, A.takeRev, A.jobRev, A.night.takes, A.night.tries].join("/");
    if (memo.tag !== tag) memo = { tag, map: new Map() };
    const k = scene.id + "/" + i;
    if (!memo.map.has(k)) memo.map.set(k, SD.cutState(A.film, scene, i, A.takes, A.jobs));
    return memo.map.get(k);
  };
  /* 這場戲裡拍過、或正在排隊的 cut 號碼。重排、切開的時候新 cut 不能拿這些去用，不然會認到別人的 take */
  SD.usedCuts = (s) => [...new Set([...A.takes, ...A.jobs].filter((x) => x.scene === s.id && x.cut).map((x) => x.cut))];
  SD.countOf = (key) => A.film.scenes.reduce((n, s) => n + s.cuts.filter((c, i) => SD.stateOf(s, i).key === key).length, 0);
  SD.who = (id) => A.lib.people.find((p) => p.id === id) || null;
  SD.nameOf = (id) => { const p = SD.who(id); return p ? p.name : id; };
  SD.tagOf = (p) => p.name + (p.alias ? " " + p.alias : "");      /* 清單上要認人的地方：流水號後面跟著別名 */

  /* ---------- 圖、聲音、影片 ---------- */
  const urls = new Map(), asked = new Set(), away = new Set();      /* away：這台沒有存、只有家裡有的。網址每次現算，通道換了才跟得上 */
  const rand = () => Math.random().toString(36).slice(2, 6).padEnd(4, "0");
  const fresh = SD.fresh = (head) => { let id = head + rand(); while (A.media.has(id)) id += "0"; return id; };      /* 撞到用過的號碼，舊的那張會被蓋掉 */
  SD.putMedia = async (rec, blob) => {
    rec.made = rec.made || Date.now();
    if (A.film.demo) rec.demo = true;
    if (blob) { rec.type = blob.type; rec.size = blob.size; await box.put("blob", rec.id, blob); urls.set(rec.id, URL.createObjectURL(blob)); }
    A.media.set(rec.id, rec); await box.put("media", rec.id, rec);
    if (blob && !A.film.demo && SD.home) SD.home.upload(rec.id);
    SD.draw();
    return rec.id;
  };
  const accepts = (type) => !!R.files[String(type || "").split(";")[0].trim().toLowerCase()];      /* 家裡收不收這種檔，兩邊看同一份表 */
  /* 手機的 HEIC、GIF 這些家裡不收，先在這裡轉成 JPG，打得開就轉得了 */
  const toJpg = (im) => new Promise((ok, no) => {
    const k = Math.min(1, 4096 / Math.max(im.naturalWidth, im.naturalHeight)), c = document.createElement("canvas"), g = c.getContext("2d");
    c.width = Math.round(im.naturalWidth * k); c.height = Math.round(im.naturalHeight * k);
    g.fillStyle = "#fff"; g.fillRect(0, 0, c.width, c.height); g.drawImage(im, 0, 0, c.width, c.height);
    c.toBlob((b) => (b ? ok(b) : no(new Error("這張圖轉不過來，先存成 JPG 再傳"))), "image/jpeg", 0.95);
  });
  SD.addPicture = async (owner, file, more = {}) => {
    const url = URL.createObjectURL(file);
    const im = await new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => no(new Error("這個檔案不是圖片，或瀏覽器打不開")); i.src = url; }).finally(() => setTimeout(() => URL.revokeObjectURL(url), 500));
    return SD.putMedia({ id: fresh(owner + "_U"), kind: "still", w: im.naturalWidth, h: im.naturalHeight, name: file.name || "", ...more }, accepts(file.type) ? file : await toJpg(im));
  };
  SD.addSound = async (owner, blob, more = {}) => {
    const buf = await SD.sound.decode(await blob.arrayBuffer());
    if (!accepts(blob.type) || !/^audio/.test(blob.type)) blob = SD.sound.wav(buf);       /* 家裡不收的格式，聽得到就轉成 wav */
    return { id: await SD.putMedia({ id: fresh(owner + "_R"), kind: "voice", dur: SD.r2(buf.duration), ...more }, blob), dur: SD.r2(buf.duration) };
  };
  /* 拿得到就回網址，拿不到先回空的，載好會自己重畫 */
  SD.url = (id, size = 0) => {
    if (!id) return "";
    const m = A.media.get(id);
    if (!m) return "";
    if (m.gray) return SD.gray(m.gray, size || 200);
    if (m.url) return m.url;
    if (urls.has(id)) return urls.get(id);
    if (away.has(id)) return SD.home.base() ? SD.home.media(id) : "";
    if (!asked.has(id)) {
      asked.add(id);
      box.get("blob", id).then((b) => { if (b) { urls.set(id, URL.createObjectURL(b)); SD.draw(); } else if (SD.home) { away.add(id); SD.draw(); } }).catch(() => {});
    }
    return SD.home && SD.home.on() ? SD.home.media(id) : "";
  };
  /* 拿檔案本身。這台沒有就跟家裡要，都沒有就報錯 */
  SD.blob = async (id) => {
    const at = (A.media.get(id) || {}).url || (SD.home && SD.home.on() ? SD.home.media(id) : "");
    const b = (await box.get("blob", id)) || (at && (await fetch(at).then((r) => (r.ok ? r.blob() : null)).catch(() => null)));
    if (!b || !b.size) throw new Error("這張圖還沒載到這台，連上家裡再試一次");
    return b;
  };
  /* 用完就丟的檔案（存成影片時暫放的畫面），這台的拿掉 */
  SD.forget = async (id) => { A.media.delete(id); const u = urls.get(id); if (u) URL.revokeObjectURL(u); urls.delete(id); await box.del("blob", id); await box.del("media", id); };
  /* 家裡重新匯入過，同一個檔名換了內容：手上的舊圖丟掉，下次重拿 */
  SD.renew = async (m) => { A.media.set(m.id, m); urls.delete(m.id); asked.delete(m.id); await box.del("blob", m.id); await box.put("media", m.id, m); };
  SD.mediaOf = (owner, kind) => [...A.media.values()].filter((m) => m.id.startsWith(owner + "_") && (!kind || m.kind === kind)).sort((a, b) => a.made - b.made || (a.id < b.id ? -1 : 1));

  /* ---------- 灰模圖：排隊慢慢畫，畫過的留著 ---------- */
  const grays = new Map(), todo = [], small = [];            /* small 是縮圖，一整排都等著看，所以先畫，從左邊開始 */
  let drawing = false;
  const pump = () => {
    if (drawing || !(small.length + todo.length)) return;
    drawing = true;
    const run = () => {
      const t0 = performance.now();
      while (small.length + todo.length && performance.now() - t0 < 24) { const j = (small.length ? small : todo).shift(); try { j(); } catch (e) { console.error(e); } }
      drawing = false; SD.draw(); if (small.length + todo.length) pump();
    };
    (window.requestIdleCallback || ((f) => setTimeout(f, 16)))(run, { timeout: 200 });
  };
  const paint = (img) => { const c = document.createElement("canvas"); c.width = img.w; c.height = img.h; c.getContext("2d").putImageData(new ImageData(img.data, img.w, img.h), 0, 0); return c; };
  const later2 = (key, make, first) => {
    if (grays.has(key)) return grays.get(key);
    grays.set(key, "");
    const job = () => { const c = paint(make()); c.toBlob((b) => { grays.set(key, URL.createObjectURL(b)); SD.draw(); }, "image/png"); };
    (first ? small : todo).push(job);
    pump();
    return "";
  };
  /* 場景有三種：攝影棚、學校銀行辦公室那幾個照尺寸蓋好的、自己拍的空景（有 cams，一張照片就是一個機位 [{ id, name, pic }]）。
     前兩種包成同一種用法，別的地方不用管是哪一種。S 是規格；marks 這個機位站得到的位置；spare 沒指定的人先站哪裡 [[位置, 姿勢]]；
     render 整張灰模；over 只有人，貼到空景圖上用，機位跟灰模是同一組數字，桌子、螢幕擋到的地方自己會擋 */
  const studio = () => window.SD_STUDIO, hall = {
    get S() { return studio(); }, get states() { return studio().states; }, pose: (k) => SD.PV.POSE[k], poses: (m) => SD.PV.posesAt(m), marks: (cam) => SD.PV.marksOf(studio(), cam), fits: (people) => SD.PV.fitsPlate(studio(), people),
    sees: (cam, id) => SD.PV.sees(studio(), cam, id, A.film && A.film.ratio), head: (cam, id, tall) => SD.PV.head(studio(), cam, id, A.film && A.film.ratio, tall), side: (cam, id) => SD.PV.side(studio(), cam, id),
    spare: (cam) => (SD.PV.marksOf(studio(), cam)[0].room ? ["vanity", "rail", "shoes"] : ["seat", "seat2", "deskR"]).map((m) => [m]),
    scene: (cast, cam, light) => SD.PV.scene(studio(), cast, cam, light),
    render: (cast, cam, light, w, h, ss) => SD.PV.render(SD.PV.scene(studio(), cast, cam, light), cam, w, h, { ss, light }),
    over: (cast, cam, light, w, h, ss) => SD.PV.render(SD.PV.scene(studio(), cast, cam, light, true), cam, w, h, { ss, light, only: true })
  };
  SD.kit = (pl) => (SD.ST && pl && SD.ST.kit(pl.studio)) || hall;
  SD.placeOf = (scene) => A.lib.places.find((p) => p.id === (scene || {}).place) || A.lib.places[0] || {};
  SD.camsOf = (scene) => SD.placeOf(scene).cams || SD.kit(SD.placeOf(scene)).S.cams;
  /* 照劇本排分鏡的時候用：這個場景有哪些機位，還有照劇本把人擺好的方法 */
  SD.hallOf = (scene) => { const pl = SD.placeOf(scene); return { cams: SD.camsOf(scene), stage: (sc, acts, alias) => SD.stage(sc, acts, A.lib.people, pl.cams ? null : SD.kit(pl), alias, A.film && A.film.ratio) }; };
  /* 劇本裡的動作各在第幾秒（acts），誰在什麼時候動、從哪裡來（log）。看分鏡的時候，人才會在對的時間走過去（reel.js）。
     只讀，不改這一場。台詞被拖過的，動作跟著它前面那一句一起移 */
  SD.beatsOf = (scene) => {
    const pl = SD.placeOf(scene), is = (x, l) => !!x && x.text === l.text && (x.who || "") === (l.who || ""), plan = SD.layout(SD.parseScript(scene.script, A.lib.people, SD.camsOf(scene)), (l, i) => (is(scene.lines[i], l) ? { dur: scene.lines[i].dur } : null));
    const late = (t) => { const k = plan.lines.reduce((n, l, i) => (l.at <= t + 0.01 ? i : n), -1), x = scene.lines[k]; return k >= 0 && is(x, plan.lines[k]) ? x.at - plan.lines[k].at : 0; }, log = [];
    const acts = plan.acts.map((a) => ({ ...a, at: SD.r2(a.at + late(a.at)) })), alias = Object.fromEntries(plan.lines.flatMap((l, i) => (l.who && plan.said[i] ? [[plan.said[i], l.who]] : [])));
    if (scene.cuts.length) SD.stage(JSON.parse(JSON.stringify(scene)), acts, A.lib.people, pl.cams ? null : SD.kit(pl), alias, A.film && A.film.ratio, true, log);
    return { acts, log };
  };
  /* 每個機位拍得到哪些位置 { 機位: [位置的代號] }。副導要看這張表，才不會把人派到拍不到的地方。
     half 是裡面看不到臉的：只拍得到身體或手，頭在畫面外。tiny 是臉太小、back 是背對鏡頭的：拍得到人，看不到表情 */
  const looks = new Map();                                    /* 人要一個一個擺進去量，一個場景量一次就記著：手機上按下去才不會頓 */
  SD.seesOf = (scene) => {
    const pl = SD.placeOf(scene), K = !pl.cams && SD.kit(pl), ratio = (A.film || {}).ratio; if (!K) return { sees: {} };
    const key = K.S.id + "|" + K.S.ver + "|" + ratio;
    if (!looks.has(key)) looks.set(key, K.S.cams.map((c) => {
      const l = K.marks(c.id).filter((m) => K.sees(c.id, m.id)), f = SD.PV.faces(K.S, l.map((m) => ({ who: { height: 165, sex: "F", build: {} }, mark: m.id, pose: m.sit ? "sit" : "stand" })), c, ratio);
      return [c.id, l.map((m, i) => [m.id, K.head(c.id, m.id) ? f[i] : "out"])];
    }));
    const list = (ok) => looks.get(key).map(([id, l]) => [id, l.filter((x) => ok(x[1])).map((x) => x[0])]), some = (why) => Object.fromEntries(list((x) => x === why).filter(([, l]) => l.length));
    return { sees: Object.fromEntries(list(() => true)), half: some("out"), tiny: some("small"), back: some("back") };
  };
  /* 換到另一間、另一個場景的機位，原本的人跟著換位置，不會兩個人站同一個地方。cam 是機位編號 */
  SD.fitPeople = (cam, people, pl) => {
    const K = SD.kit(pl), all = K.marks(cam), here = (p) => all.some((m) => m.id === p.mark), used = people.filter(here).map((p) => p.mark), spare = K.spare(cam);
    return people.map((p, k) => {
      if (here(p)) return p;
      const [id, pose] = [spare[k], ...spare].find((x) => x && !used.includes(x[0])) || spare[0], m = all.find((x) => x.id === id), ok = K.poses(m).some((x) => x.key === p.pose);
      used.push(id);
      return { who: p.who, mark: id, pose: ok ? p.pose : pose || (m.sit ? "sit" : "stand"), ...(p.top ? { top: p.top } : {}) };
    });
  };
  const eye = (scene, cam) => { const l = SD.placeOf(scene).cams; if (!l) return { cam: cam || "A" }; const k = l.find((x) => x.id === cam) || l[0] || {}; return { cam: k.id || "", photo: true, pic: k.pic || "" }; };
  /* 攝影棚的空景圖，名字是「機位_燈光」。更衣室的播出中和開播前是同一張（燈泡都亮著），上鏡外套還掛在衣桿上的另外一張，尾巴是 _x。
     people 是這一刻在場的人：有人脫了外套，外套就在衣桿上 */
  SD.plateOf = (pl, cam, light, people) => {
    const img = (pl || {}).img || {}, side = ((SD.kit(pl).S.cams.find((c) => c.id === cam) || {}).room || "") !== "", off = side && (people || []).some((p) => p.top);
    for (const l of side && light === "L1" ? ["L1", "L2"] : [light || "L1"]) { const k = cam + "_" + l, id = (off && img[k + "_x"]) || img[k]; if (id) return id; }
    return "";
  };
  /* 這個場景全部要有哪幾張空景：一種燈光一張；更衣室燈泡亮和不亮各一張，外套還掛著的再各一張 */
  SD.plateList = (pl) => SD.kit(pl).S.cams.flatMap((c) => (c.room ? ["L2", "L2_x", "L3", "L3_x"] : ["L1", "L2", "L3"]).map((k) => c.id + "_" + k));
  SD.plateName = (key, pl) => { const [cam, light, x] = key.split("_"), K = SD.kit(pl), c = K.S.cams.find((q) => q.id === cam) || {}, l = K.states.find((q) => q.id === light) || {}; return `${c.name || cam}，${c.room ? (light === "L3" ? "燈泡關" : "燈泡亮") : l.name || light}${x ? "，外套還掛著" : ""}`; };
  /* 整包空景一次放：檔名是 A_L1.jpg、F_L2_x.960.png 這種，自己認得出是哪個機位、哪種燈光。前面有寫場景編號的（SET21_A_L1.jpg），放錯場景就不收 */
  SD.plateKey = (name, pl) => { const m = /^(?:(SET\d\d)_)?([A-Z]\d?)_(L\d)(_x)?(?:\.\d+)?\.(?:png|jpe?g|webp)$/i.exec(name || ""), k = m && m[2].toUpperCase() + "_" + m[3].toUpperCase() + (m[4] ? "_x" : ""); return k && (!m[1] || m[1].toUpperCase() === SD.kit(pl).S.id) && SD.plateList(pl).includes(k) ? k : ""; };
  /* 這個站位能不能直接貼在空景圖上。空景圖是直的；主播站起來椅子要往後滑，圖裡的不會滑，那種還是看灰模 */
  SD.realOf = (spec) => { const pl = SD.placeOf(spec), id = !spec.photo && spec.ratio !== "16:9" && SD.kit(pl).fits(spec.people || []) && SD.plateOf(pl, spec.cam, spec.light, spec.people); return id && A.media.has(id) && !(lost.get(id) > Date.now()) ? id : ""; };
  const lost = new Map();                                    /* 這台現在拿不到的空景圖：先看灰模，過一陣子再試 */
  const yawOf = (p) => (R.turns.find((t) => t.key === p.turn) || R.turns[0]).yaw;
  /* 還沒擺過的先給個位置，一個人也不放正中間 */
  const onPhoto = (p, k, n) => ({ who: p.who, pose: [p.pose, (SD.ST.poseOf(p.pose) || {}).of].find((k) => SD.PV.ANY.includes(k)) || "stand", turn: p.turn || "front", x: p.x === undefined ? (SD.SPREAD[n - 1] || [])[k] || 0.5 : p.x, y: p.y === undefined ? 0.94 : p.y, m: p.m || 0.4 });
  /* 照片縮小留最後三張，手機才不會吃光記憶體 */
  const plates = new Map(), plate = (id) => {
    const p = plates.get(id) || (async () => {
      const u = URL.createObjectURL(await SD.blob(id)), im = await new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => no(new Error("這張照片打不開，換一張")); i.src = u; }).finally(() => setTimeout(() => URL.revokeObjectURL(u), 500));
      const k = Math.min(1, 1440 / Math.max(im.naturalWidth, im.naturalHeight)), c = document.createElement("canvas"); c.width = Math.round(im.naturalWidth * k); c.height = Math.round(im.naturalHeight * k); c.getContext("2d").drawImage(im, 0, 0, c.width, c.height);
      return c;
    })();
    plates.delete(id); plates.set(id, p); p.catch(() => plates.delete(id));
    if (plates.size > 3) plates.delete(plates.keys().next().value);
    return p;
  };
  /* 空景圖上要貼的人。一樣排隊畫，畫面才不會卡 */
  const standIns = (set, cast, w, h) => new Promise((ok, no) => {
    (h < 260 ? small : todo).push(() => { try { ok(paint(set.kit.over(cast, set.cam, set.light, w, h, w > 300 ? 1 : 2))); } catch (e) { no(e); } });
    pump();
  });
  /* 你拍的空景當底，灰模照你擺的位置和大小貼上去，大的（比較近的）在前面 */
  const compose = async (pic, cast, w, h, set) => {
    const c = document.createElement("canvas"), g = c.getContext("2d"); c.width = w; c.height = h; g.fillStyle = "#8c8c8c"; g.fillRect(0, 0, w, h);
    if (pic) { const im = await plate(pic), k = Math.max(w / im.width, h / im.height); g.drawImage(im, (w - im.width * k) / 2, (h - im.height * k) / 2, im.width * k, im.height * k); }
    if (set) { if (cast.length) g.drawImage(await standIns(set, cast, w, h), 0, 0); return c; }
    for (const p of [...cast].sort((a, b) => a.m - b.m)) g.drawImage(paint(SD.PV.solo(p.who, { ...p, yaw: yawOf(p) }, w, h).draw(w > 300 ? 1 : 2)), 0, 0);
    return c;
  };
  const toFile = (c, type) => new Promise((ok) => c.toBlob(ok, type, 0.9));
  /* 站位表上的人，換成畫灰模要的樣子：身高體型從選角拿。id 是角色編號 */
  SD.castOf = (spec) => (spec.people || []).map((p) => ({ ...p, id: p.who, who: body(p.who) }));
  /* 站位板上可以拖的那個人：高 2.2 公尺的框，腳離下緣 0.1 公尺 */
  SD.figure = (p, h = 420) => { const who = body(p.who), yaw = yawOf(p), w = Math.round(h * 0.8); return later2(SD.hash(JSON.stringify(["solo", who, p.pose, yaw, h])), () => SD.PV.solo(who, { pose: p.pose, yaw, x: 0.5, y: 2.1 / 2.2, m: 1 / 2.2 }, w, h).draw(1), true); };
  /* spec: {cam, light, ratio, people:[{who, mark, pose}]}；who 用角色編號，身高體型從選角資料拿 */
  SD.gray = (spec, size) => {
    const K = SD.kit(SD.placeOf(spec)), S = K.S, cam = S.cams.find((c) => c.id === spec.cam) || S.cams[0], light = spec.light || "L1", wide = spec.ratio === "16:9";
    const h = wide ? Math.round((size * 9) / 16 / 8) * 8 : Math.round(size / 8) * 8, w = wide ? Math.round(size / 8) * 8 : Math.round((size * 9) / 16 / 8) * 8;
    const cast = (spec.people || []).map((p) => ({ ...p, who: body(p.who) }));
    const real = SD.realOf(spec);
    if (spec.photo || real) {
      const pic = real || spec.pic, set = real && { cam, light, kit: K }, key = SD.hash(JSON.stringify([pic, real && { cam, light }, cast, w, h]));
      if (grays.has(key)) return grays.get(key);
      grays.set(key, "");                                     /* 照片還沒載到就先空著，過幾秒再試。攝影棚有灰模可以頂，就先看灰模 */
      compose(pic, cast, w, h, set).then((c) => toFile(c, "image/jpeg")).then((b) => { grays.set(key, URL.createObjectURL(b)); SD.draw(); }).catch(() => { if (real) { lost.set(real, Date.now() + 60000); grays.delete(key); SD.draw(); } else setTimeout(() => { grays.delete(key); SD.draw(); }, 5000); });
      return "";
    }
    const key = SD.hash(JSON.stringify([S.id, S.ver, cam, light, cast, w, h]));
    return later2(key, () => K.render(cast, cam, light, w, h, size > 500 ? 1 : 2), size < 260);
  };
  /* 站位灰模圖跟著工作單一起回家，出圖的模型照它擺位置。同一個站位只存一次 */
  SD.grayPicture = async (owner, spec) => {
    const K = SD.kit(SD.placeOf(spec)), S = K.S, cam = S.cams.find((c) => c.id === spec.cam) || S.cams[0], [w, h] = R.sizes[spec.ratio] || R.sizes["9:16"], cast = (spec.people || []).map((p) => ({ ...p, who: body(p.who) }));
    const real = SD.realOf(spec), light = spec.light || "L1", set = real && { cam, light, kit: K }, pic = real || spec.pic;
    if (real) try { await plate(real); } catch (e) { lost.set(real, Date.now() + 60000); return SD.grayPicture(owner, spec); }      /* 空景圖拿不到，就送灰模 */
    const id = owner + "_G" + SD.hash(JSON.stringify([4, ...(set || spec.photo ? [pic, real && { cam, light }, cast, w, h] : [S.ver, cam, light, cast, w, h])])).slice(0, 8);      /* 4：這張有帶 seen，裡面有 m 和 bones（關節在哪）。以前存的沒有，要重做一張 */
    if (A.media.has(id)) return id;
    const blob = await (set || spec.photo ? compose(pic, cast, w, h, set).then((c) => toFile(c, "image/jpeg")) : toFile(paint(K.render(cast, cam, light, w, h, 1)), "image/png"));
    return SD.putMedia({ id, kind: "layout", w, h, seen: whereAll(K, spec, cast, cam, light, w, h), ...(set ? { real: true } : {}) }, blob);
  };
  /* 這張站位圖上誰在哪裡、頭有沒有入鏡、臉朝哪邊。跟著圖一起回家，寫給機器看的句子照這份寫，不用它自己猜（home/prompt.py 的 view） */
  const whereAll = (K, spec, cast, cam, light, w, h) => {
    const l = spec.photo ? SD.PV.seenOn(cast.map((p) => ({ ...p, yaw: yawOf(p) })), w, h) : SD.PV.seen(K.scene(cast, cam, light), cam, w, h);
    return (spec.people || []).map((p, i) => ({ who: p.who, pose: p.pose, ...(p.mark ? { mark: p.mark } : {}), ...(p.turn ? { turn: p.turn } : {}), ...(l[i] || { size: 0 }) }));      /* size 0：整個人都拍不到 */
  };
  /* 選角在本地重新出全身的時候，體型照這張灰模，不讓模型往同一個身材靠。AT 是人在圖上哪裡：腳踩在 y，一公尺佔畫面高的 m 倍 */
  const AT = { x: 0.5, y: 0.965, m: 0.47 };
  SD.bodyPicture = async (p, view) => {
    const yaw = { view_front: 180, view_side: 270, view_back: 0 }[view], who = body(p.id), w = 440, h = 592, id = p.id + "_G" + SD.hash(JSON.stringify([who, yaw, w, h])).slice(0, 8);
    if (A.media.has(id)) return id;
    const c = document.createElement("canvas"), g = c.getContext("2d"); c.width = w; c.height = h; g.fillStyle = "#d6d6d6"; g.fillRect(0, 0, w, h);
    g.drawImage(paint(SD.PV.solo(who, { pose: "stand", yaw, ...AT }, w, h).draw(2)), 0, 0);
    return SD.putMedia({ id, kind: "layout", w, h }, await toFile(c, "image/png"));
  };
  /* 他的全身照上，一公尺佔照片高的幾成（m）、頭頂在哪（top）。本地出的照上面那張灰模擺；核准的種子圖是從頭裁到腳的，33 張量過，人佔 0.92 到 1 */
  SD.bodyAt = (p, id) => { const tall = (p.height || 165) / 100, m = A.media.get(id) || {}; return m.model ? { m: AT.m, top: AT.y - AT.m * tall } : { m: 0.957 / tall, top: 0.04 }; };
  const body = (id) => { const p = SD.who(id) || {}; return { height: p.height || 165, sex: p.sex || "F", hair: p.hair || "long", build: p.build || {}, tone: toneOf(id) }; };
  /* 臉和手大概在畫面哪裡（0 到 1），放大檢查的時候一按就到 */
  SD.spotOf = (scene, i, which, what) => {
    const b = SD.block(A.film, scene, i, which);
    const near = (q) => ({ x: Math.min(0.95, Math.max(0.05, q.x)), y: Math.min(0.95, Math.max(0.05, q.y)) }), one = b.people[0];
    if (b.photo) { if (!one) return { x: 0.5, y: 0.4 }; const s = SD.PV.solo(body(one.who), { ...one, yaw: yawOf(one) }, 480, A.film.ratio === "16:9" ? 270 : 864); return near(what === "face" ? s.head : { x: (s.hands[0].x + s.hands[1].x) / 2, y: (s.hands[0].y + s.hands[1].y) / 2 }); }
    const K = SD.kit(SD.placeOf(b)), cam = K.S.cams.find((c) => c.id === b.cam) || K.S.cams[0], sp = K.scene(b.people.map((p) => ({ ...p, who: body(p.who) })), cam, b.light).spots[0];
    if (!sp) return { x: 0.5, y: 0.4 };
    const [w, h] = A.film.ratio === "16:9" ? [864, 480] : [480, 864], q = what === "face" ? SD.PV.project(cam, w, h, sp.head) : (() => { const a = SD.PV.project(cam, w, h, sp.hands[0]), c = SD.PV.project(cam, w, h, sp.hands[1]); return { x: (a.x + c.x) / 2, y: (a.y + c.y) / 2 }; })();
    return near({ x: q.x / w, y: q.y / h });
  };
  const toneOf = (id) => 0.3 + (((parseInt((/\d+/.exec(id || "") || ["0"])[0], 10) * 7) % 10) / 10) * 0.24;
  SD.toneOf = toneOf;
  SD.mannequin = (p, h, tall = 2.0, yaw = 180) => {
    const who = { height: p.height || 165, sex: p.sex, hair: p.hair, build: p.build || {}, tone: toneOf(p.id) };
    return later2(SD.hash(JSON.stringify([who, h, tall, yaw])), () => SD.PV.lineup([who], Math.round(h * 0.42), h, { tall, yaw }), true);
  };
  /* 這個 cut 的站位 → 灰模。沒設定站位就用「主角坐在主播位」頂著，在更衣室就坐在化妝台前，其他場景照那個機位的示範站 */
  SD.block = (film, scene, i, which) => {
    const c = scene.cuts[i], at = eye(scene, c.cam), people = (c.block || {})[which] || c.who.slice(0, 2).map((who) => ({ who, pose: "sit_read" }));
    return { ...at, place: SD.placeOf(scene).id, light: scene.light || "L1", ratio: film.ratio, people: at.photo ? people.map((p, k) => onPhoto(p, k, people.length)) : SD.fitPeople(at.cam, people, SD.placeOf(scene)) };
  };
  /* 首幀或尾幀是什麼：選好的圖（id），還沒選的就是站位（spec） */
  SD.lookAt = (scene, i, which) => {
    const c = scene.cuts[i], f = SD.firstOf(scene, i), first = which === "first";
    let id = first ? f.id : c.last;
    if (!id && first && (f.from === "take" || f.from === "motion")) { const t = SD.source(A.takes, scene, c, f.prev), k = t && SD.tailId(t, f.prev); if (t) id = A.media.get(k) ? k : t.tail || ""; }
    if (id && A.media.get(id)) return { id };
    const spec = first && f.prev ? SD.block(A.film, scene, i - 1, "last") : SD.block(A.film, scene, i, which);
    if (first && f.prev && c.cam) Object.assign(spec, eye(scene, c.cam));
    return { id: "", spec };
  };
  /* 首幀或尾幀要顯示哪張：有選好的圖就用圖，沒有就用灰模（回傳會註明是哪一種） */
  SD.frameOf = (scene, i, which, size) => {
    const { id, spec } = SD.lookAt(scene, i, which);
    return id ? { id, src: SD.url(id, size), gray: !!A.media.get(id).gray, set: true } : { id: "", src: SD.gray(spec, size), gray: true, real: !!SD.realOf(spec), set: false };
  };

  /* ---------- 判定和工作單：先在這台記下，再送回家 ---------- */
  let then = 0, nth = 0;      /* 一口氣編很多個（整場出圖），同一毫秒也不能撞號：撞到的話後面那張會不見 */
  const mark = SD.mark = () => { const t = Date.now(); nth = t === then ? nth + 1 : 0; then = t; return t.toString(36) + rand() + (nth ? nth.toString(36) : ""); };
  SD.queue = async (op) => { op.key = mark(); A.out.push(op); await box.put("out", op.key, op); };
  const putOut = async (op, always) => {
    if (A.film.demo && !always) return;
    await SD.queue(op);
    if (SD.home) SD.home.push();
  };
  SD.cutOf = (t) => { const s = A.film.scenes.find((x) => x.id === t.scene); return s && s.cuts.find((x) => x.id === t.cut); };
  /* 判定和備註分開送：一次送兩樣的話，這台還沒看到的那一樣會被舊的蓋掉 */
  const set = (x, v) => { Object.assign(x, v); A.takeRev = (A.takeRev || 0) + 1; box.put("take", x.id, x).catch(() => {}); };
  SD.judge = (id, verdict, why = []) => {
    const t = A.takes.find((x) => x.id === id);
    if (!t) return;
    const old = A.takes.filter((x) => x.scene === t.scene && x.cut === t.cut).map((x) => ({ id: x.id, verdict: x.verdict, why: x.why }));
    const cut = SD.cutOf(t), at = Date.now();
    if (verdict === "pass" && !(cut && cut.all)) for (const x of A.takes) if (x !== t && x.scene === t.scene && x.cut === t.cut && x.verdict === "pass") set(x, { verdict: null, why: [] });
    set(t, { verdict, why: verdict === "fail" ? why : [], judged: at });
    putOut({ op: "judge", take: id, made: t.made, verdict, why, at });
    return old;
  };
  /* 備註邊打邊存，不等你點別的地方：檢查結果剛好送回來、或直接關掉頁面都不會不見。
     seen 是動筆的時候看過哪幾台寫的（每台記最後一次的時間），家裡才分得出你是改掉那句，還是兩台各寫各的、兩句都要留 */
  const before = {};
  SD.noting = (id) => id in before;                         /* 正在打，還沒送 */
  SD.noteTake = (id, text) => {
    const t = A.takes.find((x) => x.id === id);
    if (!t) return;
    if (!(id in before)) before[id] = { was: t.note || "", saw: t.seen || {} };
    t.note = text; SD.draw();
    later("note/" + id, () => {
      const x = A.takes.find((y) => y.id === id), { was, saw } = before[id], at = Math.max(Date.now(), (saw[A.me] || 0) + 1), seen = { ...saw, [A.me]: at };
      delete before[id];
      if (x) { set(x, { note: text, seen }); return putOut({ op: "note", take: id, made: x.made, note: text, was, seen, at }); }
    }, 600);
  };
  SD.unjudge = (old) => { const both = (x) => JSON.stringify([x.verdict || null, x.why || []]); for (const b of old) { const t = A.takes.find((x) => x.id === b.id); if (t && both(t) !== both(b)) SD.judge(b.id, b.verdict, b.why || []); } SD.draw(); };
  SD.addJob = (kind, more) => {
    const j = { id: "w" + mark(), film: more.person && !A.film.demo ? "" : A.film.id, kind, state: "queued", made: Date.now(), ...more };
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
  const load = async (id) => {
    let film = null, lib = null, takes = [], jobs = [], media = [], base = null;
    if (id === "F000") {
      const saved = await box.get("doc", "F000"), demo = window.SD_DEMO;
      if (saved && saved.doc.stamp === demo.stamp) { film = saved.doc; lib = ((await box.get("doc", "library-demo")) || {}).doc; }
      film = film || demo.film(); lib = lib || demo.library(); takes = demo.takes(); media = demo.media(); jobs = [];
      const mine = new Map((await box.all("take")).filter((t) => t.film === "F000").map((t) => [t.id, t]));
      takes = takes.map((t) => (mine.has(t.id) ? { ...t, verdict: mine.get(t.id).verdict, why: mine.get(t.id).why, note: mine.get(t.id).note } : t));
      jobs = (await box.all("job")).filter((j) => j.film === "F000");
      media = [...media, ...(await box.all("media")).filter((m) => m.id.startsWith("F000_") || m.demo)];
    } else {
      const d = await box.get("doc", id), l = await box.get("doc", "library");
      if (!d) return null;
      film = d.doc; lib = (l || {}).doc || { v: 1, people: [], places: [] }; base = { [id]: d.rev, library: l && l.rev };
      takes = (await box.all("take")).filter((t) => t.film === id); jobs = (await box.all("job")).filter((j) => j.film === id || j.film === "");
      media = (await box.all("media")).filter((m) => !m.demo && !m.id.startsWith("F000_"));
    }
    return { base, now: { film, lib: withPlace(lib), takes, jobs, media: new Map(media.map((m) => [m.id, m])) } };
  };
  SD.open = async (id) => {
    if (SD.sound && SD.sound.recording) await SD.sound.finish();
    const ok = await SD.alone(async () => {
      for (const tag = () => [A.rev, A.takeRev, A.jobRev].join(); ;) {
        await SD.flush();
        const n = tag(), x = await load(id);
        if (!x) return false;
        if (tag() !== n) continue;                           /* 讀的時候你又改了一筆：先存好，再讀一次 */
        Object.assign(A, x.now); for (const k in x.base) SD.base(k, x.base[k]);
        A.rev = (A.rev || 0) + 1; A.takeRev = (A.takeRev || 0) + 1; A.jobRev = (A.jobRev || 0) + 1;
        undo.length = redo.length = 0; fixUi(); return true;
      }
    });
    if (!ok) return SD.open("F000");
    await listFilms(); SD.go({}); if (SD.home && !A.film.demo) SD.home.pull();
  };
  /* 片子號碼用過就不再發：別台裝置上可能還留著舊片的 take，會掛到新片頭上 */
  const isFilm = (d) => /^F\d{3}$/.test(d.id) && d.id !== "F000", numOf = (id) => +String(id).slice(1);
  SD.usedFilm = async (...ids) => { const top = (await box.get("kv", "filmtop")) || 0, n = Math.max(top, ...ids.map(numOf)); if (n > top) await box.put("kv", "filmtop", n); return n; };
  const nextFilm = async () => { const id = SD.nextId([...(await box.all("doc")).filter(isFilm), "F" + (await SD.usedFilm())], "F", 3); await SD.usedFilm(id); return id; };
  SD.newFilm = async (title, ratio, more = {}) => {
    const id = await nextFilm();
    const film = { v: 1, id, born: mark(), title: title || "還沒取名", ratio: ratio || "9:16", look: { note: "" }, scenes: [SD.newScene([])], ...more };
    await box.put("doc", id, { id, rev: 0, dirty: true, updated: Date.now(), doc: film });
    await SD.open(id); SD.go({ board: "write" }); if (SD.home) SD.home.push();
  };
  SD.newScene = (list) => ({ id: SD.nextId(list, "SC"), title: "", place: "SET01", light: "L1", script: "", lines: [], cuts: [] });
  /* 別台刪了這支片，可是你在這台還有沒送回家的改動：片子留著，圖和聲音重送一次。拍好的影片先當作沒有，送回家的時候家裡會從垃圾桶一起放回來 */
  SD.keepFilm = async (id) => {
    for (const s of ["take", "job"]) for (const x of await box.all(s)) if (x.film === id) await box.del(s, x.id);
    for (const m of await box.all("media")) if (m.id.startsWith(id + "_") && m.sent) { if (await box.get("blob", m.id)) await box.put("media", m.id, { ...m, sent: false }); else await box.del("media", m.id); }
    if (A.film.id === id) await SD.open(id);
    return true;
  };
  /* 這台裝置上跟這支片有關的全部拿掉。told 是家裡已經知道了（別台刪的），就不用再講一次。
     拿到一半、還沒講完的這段時間叫 leaving：家裡的回音剛好這時候到，不要又把它存回來 */
  const leaving = new Set();
  SD.leaving = (id) => leaving.has(id) || A.out.some((o) => o.op === "dropfilm" && o.film === id);
  SD.dropFilm = async (id, told) => {
    const edited = async () => { await SD.flush(); const d = await box.get("doc", id); return !!(told && d && d.dirty); };
    if (await edited()) return SD.keepFilm(id);              /* 剛存進去的那幾個字還沒送回家：不刪，留著 */
    leaving.add(id);
    try {
      if (A.film.id === id) {                                /* 先換到別支再拿掉，你正在打的字才不會又把它存回來 */
        const next = A.films.find((f) => f.id !== id); await SD.open(next ? next.id : "F000");
        if (await edited()) return SD.keepFilm(id);
      }
      const d = await box.get("doc", id);
      await SD.usedFilm(id); await box.del("doc", id);
      for (const s of ["take", "job"]) for (const x of await box.all(s)) if (x.film === id) await box.del(s, x.id);
      for (const m of await box.all("media")) if (m.id.startsWith(id + "_")) { await box.del("blob", m.id); await box.del("media", m.id); }
      for (const op of [...A.out]) if ((op.job && op.job.film === id) || String(op.take || "").startsWith(id + "_")) { A.out = A.out.filter((x) => x !== op); await box.del("out", op.key); }
      if (d && d.rev && !told) await putOut({ op: "dropfilm", film: id, rev: d.rev, born: d.doc.born, era: await box.get("kv", "era"), at: Date.now() }, true);
    } finally { leaving.delete(id); }
    await listFilms(); SD.draw();
  };

  /* ---------- 還沒接上家裡就先寫的東西，接上那一刻編號可能跟家裡的撞在一起。不是同一份就換新號碼，兩邊都留著 ---------- */
  const swapId = (x, was, to) => JSON.parse(JSON.stringify(x).split(`"${was}"`).join(`"${to}"`).split(`"${was}_`).join(`"${to}_`));
  const moveMedia = async (was, to) => {
    for (const m of await box.all("media")) if (m.id.startsWith(was + "_")) {
      const n = { ...swapId(m, was, to), sent: false }, b = await box.get("blob", m.id);
      if (b) { await box.put("blob", n.id, b); await box.del("blob", m.id); }
      await box.put("media", n.id, n); await box.del("media", m.id);
    }
  };
  SD.moveFilm = async (was) => {
    const to = await nextFilm(), d = await box.get("doc", was);
    await moveMedia(was, to);
    for (const s of ["take", "job"]) for (const x of await box.all(s)) if (x.film === was) { const n = swapId(x, was, to); await box.del(s, x.id); await box.put(s, n.id, n); }
    /* 等著送的「刪掉舊的那支」不能跟著改號碼，不然會刪到剛換號碼的這支 */
    A.out = A.out.map((op) => (op.op === "dropfilm" ? op : swapId(op, was, to))); for (const op of A.out) await box.put("out", op.key, op);
    await box.put("doc", to, { ...swapId(d, was, to), rev: 0, dirty: true }); await box.del("doc", was);
    return to;
  };
  /* 同一個編號，是不是同一個人：在網頁上加的看出生記號，匯入的看表格的代號，都沒有才看名字和別名。
     不能只看名字：兩台各加一位，都會自動叫 F001 */
  const twin = (a, b) => (a.born || b.born ? a.born === b.born : a.seed && b.seed ? a.seed === b.seed : [b.name, b.alias].includes(a.name) || (!!a.alias && a.alias === b.name));
  /* 選角：同一個人，家裡有的為準、缺的補上；不同人，這台的換新號碼 */
  SD.mergeLib = async (home) => {
    const mine = (await box.get("doc", "library")).doc, out = copy(home), films = (await box.all("doc")).filter((d) => isFilm(d) && !d.rev), map = {};
    const coded = {}, worn = await addPeople(out, mine, async (was, to) => {
      map[was] = to; await moveMedia(was, to);
      for (const d of (await box.all("doc")).filter(isFilm)) if (!d.rev) await box.put("doc", d.id, { ...swapId(d, was, to), dirty: true });
    }, coded);
    if (Object.keys(coded).length) for (const f of films) { const d = await box.get("doc", f.id); await box.put("doc", d.id, { ...d, doc: SD.recodeFilm(d.doc, coded), dirty: true }); }
    Object.assign(map, worn);
    for (const f of films) if ((f.doc.scenes || []).some((s) => s.wear)) { const d = await box.get("doc", f.id); f.doc.scenes.forEach((s, k) => { if (s.wear) d.doc.scenes[k].wear = rewear(s.wear, map); }); await box.put("doc", d.id, { ...d, dirty: true }); }
    for (const m of await box.all("media")) if (m.suit && films.some((f) => m.id.startsWith(f.id + "_"))) await box.put("media", m.id, { ...m, suit: rewear(m.suit, map) });
    if (mine.gone) out.gone = [...new Set([...(out.gone || []), ...mine.gone])];
    return { doc: out, differ: SD.unlike(out, mine, worn) };
  };
  /* 同一個人，兩邊的設定不一樣的地方，要拿去問他（SD.askUnlike），不自己決定。沒寫的不算：空的不等於要清掉。身材定案的人不比身體和衣服 */
  const SET = [["name", "名字"], ["alias", "別名"], ["height", "身高"], ["age", "年齡"], ["sex", "性別"], ["hair", "髮型"], ["build", "體型"], ["wear", "衣服"], ["dress", "衣服"], ["marks", "特徵"], ["keep", "不能變的"], ["story", "背景和個性"], ["note", "備註"]], BODY = ["height", "hair", "build", "wear", "dress"];
  const flat = (v) => (v && typeof v === "object" ? Object.keys(v).filter((k) => v[k]).sort().map((k) => k + v[k]).join() : String(v === undefined || v === null ? "" : v));
  SD.unlike = (lib, more, worn = {}) => (more.people || []).map((x) => {
    const a = lib.people.find((q) => q.id === x.id && twin(q, x)), b = { ...x, dress: worn[x.dress] || x.dress }, set = {};
    const just = (k) => k === "name" && (b.name === a.alias || SD.codeOf(a.name) || SD.codeOf(b.name));      /* 只是一邊改成流水號，不用問 */
    if (a) for (const [k] of SET) if (!just(k) && flat(b[k]) && flat(a[k]) !== flat(b[k]) && !(a.local && BODY.includes(k))) set[k] = b[k];
    return Object.keys(set).length ? { id: a.id, name: a.name, set, what: [...new Set(SET.filter(([k]) => k in set).map((s) => s[1]))] } : null;
  }).filter(Boolean);
  /* 把 more 裡的人和場景加進 out。moved(原本, 新號碼)：撞號的換了號碼，跟著他的東西也要改。
     coded：流水號跟別人撞到、改了的，{F001: "F026"}，劇本裡寫的要跟著改 */
  const addPeople = async (out, more, moved, coded = {}) => {
    const worn = {};                                         /* 衣服換了號碼，穿著它的人也要跟著改 */
    if (more.words) out.words = { ...more.words, ...(out.words || {}) };
    for (const w of more.wardrobe || []) {
      const all = (out.wardrobe = out.wardrobe || []), h = all.find((x) => x.id === w.id), same = all.find((x) => (w.seed ? x.seed === w.seed : x.id === w.id && x.name === w.name));
      if (same) { if (!same.img) same.img = w.img; if (same.id !== w.id) worn[w.id] = same.id; continue; }
      if (!h && !(out.gone || []).includes(w.id)) { all.push(w); continue; }
      const to = SD.nextWear(out, more.wardrobe);
      await moved(w.id, to); all.push(swapId(w, w.id, to)); worn[w.id] = to;
    }
    const re = (w) => worn[w] || w;
    for (const kind of ["people", "places"]) for (const p0 of more[kind] || []) {
      out[kind] = out[kind] || [];
      const p = { ...p0, ...(p0.dress ? { dress: re(p0.dress) } : {}), ...(p0.outfits ? { outfits: p0.outfits.map((o) => (o.wear ? { ...o, wear: re(o.wear) } : o)) } : {}) }, h = out[kind].find((x) => x.id === p.id), used = (out.gone || []).includes(p.id);
      const same = h && (kind === "people" ? p.name !== "還沒取名" && twin(h, p) : h.name === p.name && JSON.stringify(h.cams) === JSON.stringify(p.cams));
      if (kind === "people" && !same && SD.codeOf(p.name) === p.name && out.people.some((x) => x.name === p.name)) { const was = p.name; p.name = SD.nextCode({ people: [...out.people, ...more.people], gone: out.gone }, p.sex); coded[was] = p.name; }
      if (!h && !used) { out[kind].push(p); continue; }
      if (same && SD.codeOf(p.name) && h.name !== p.name) coded[p.name] = h.name;      /* 同一個人，兩邊編的號碼不一樣：照這裡的 */
      if (same) { for (const k of ["img", "voice", "said"]) if (p[k]) h[k] = { ...p[k], ...(h[k] || {}) }; if (p.bed && !h.bed) for (const k of ["bed", "tape", "loud"]) if (p[k]) h[k] = p[k]; continue; }
      const to = SD.nextId([...out[kind], ...more[kind], ...(out.gone || [])], p.id.slice(0, 3));
      await moved(p.id, to); out[kind].push(swapId(p, p.id, to));
    }
    return worn;
  };
  SD.nextWear = (lib, more = []) => SD.nextId([...(lib.wardrobe || []), ...more, ...(lib.gone || [])], "W");
  /* 人或衣服換了號碼，每一場挑好的、圖上記的「誰穿哪一套」跟著改。一律拿原本那份來換，才不會換兩次 */
  const rewear = (old, map) => Object.fromEntries(Object.entries(old).map(([who, w]) => [map[who] || who, map[w] || w]));
  /* ---------- 服裝庫。選角挑的是他平常穿的；分鏡挑的是這一場從頭到尾穿的，記在那一場（scene.wear），選角那邊的不動 ---------- */
  SD.suit = (id) => (A.lib.wardrobe || []).find((w) => w.id === id) || null;
  SD.groups = () => [...new Set((A.lib.wardrobe || []).map((w) => w.group).filter(Boolean))];
  /* 這個場景專用的那一類：名字裡有兩個中文字一樣就是，例如「小型銀行」和「銀行制服」。英文、數字要整個一樣 */
  const words = (t) => String(t || "").toLowerCase().match(/[a-z0-9][a-z0-9-]+|[\u4e00-\u9fff]{2,}/g) || [], bits = (t) => words(t).flatMap((w) => (/[a-z0-9]/.test(w) ? [w] : [...w].slice(1).map((c, k) => w[k] + c)));
  SD.groupAt = (pl) => { const at = bits((pl || {}).name); return SD.groups().find((g) => bits(g).some((b) => b !== "制服" && at.includes(b))) || ""; };
  /* 劇本寫到哪一類：寫了店名（三個字以上）就是那一家的；只寫「制服」是一般的制服，旁邊還寫到銀行就是銀行的。
     店名用空白隔開就是兩個叫法，寫到哪一個都算，兩個字的也算（「藍鳥 店到店制服」：寫藍鳥、寫店到店都認得） */
  SD.groupIn = (text) => {
    const t = String(text || "").toLowerCase(), has = (w) => w && t.includes(w.toLowerCase());
    return SD.groups().map((g) => { const names = /制服$/.test(g) ? g.replace(/\s*制服$/, "").split(/\s+/) : [], shop = names.find(has) || "", word = /制服$/.test(g) ? "制服" : g.length > 2 ? g.replace(/[裝服]$/, "") : g; return shop && (shop.length > 2 || names.length > 1) ? { g, word: shop, n: 4 } : { g, word, n: !has(word) ? 0 : shop ? 3 : g === word ? 2 : 1 }; }).filter((x) => x.n).sort((a, b) => b.n - a.n)[0] || null;
  };
  /* 他這場穿哪一套：這場挑的，沒挑就是選角那邊的 */
  SD.wornBy = (s, who) => { const w = (s.wear || {})[who]; return (SD.suit(w) && w) || (SD.who(who) || {}).dress || ""; };
  /* 這張圖出的時候穿的，跟這場現在要穿的不一樣的人。自己傳的圖不知道穿什麼，不算 */
  /* 這張圖拍的是別的場景：出圖、傳圖的時候記下當時在哪；直接拿空景當首尾幀的，看那張空景是哪裡的。沒記的不亂講 */
  SD.oldPlace = (s, id) => {
    const has = (p) => Object.values(p.img || {}).includes(id) || (p.cams || []).some((k) => k.pic === id), at = id && ((A.media.get(id) || {}).place || (A.lib.places.find(has) || {}).id);
    return at && at !== SD.placeOf(s).id ? (A.lib.places.find((p) => p.id === at) || { name: "別的場景" }).name : "";
  };
  SD.oldSuit = (s, id) => { const m = (id && A.media.get(id)) || {}; return Object.keys(m.suit || {}).filter((w) => SD.who(w) && (m.suit[w] || "") !== SD.wornBy(s, w)); };
  /* 這個 cut 選好的首尾幀過時在哪。排進今晚的也照拍，只是要講 */
  SD.oldPics = (s, i) => { const l = [SD.firstOf(s, i).id, s.cuts[i].last]; return [l.some((id) => SD.oldPlace(s, id)) && "原本的場景", l.some((id) => SD.oldSuit(s, id).length) && "之前那套衣服", l.some((id) => id && (A.media.get(id) || {}).rough) && "看構圖的圖"].filter(Boolean).join("、"); };
  /* 不是在選角板上改、是程式自己要加人進選角（匯入、開驗證片）。手上那份也一起換，不然你接著改一筆，剛加的人就不見了 */
  SD.changeLib = async (f) => {
    await SD.flush();
    return SD.alone(async () => {
      for (;;) {
        const n = SD.touched("library"), d = (await box.get("doc", "library")) || { rev: 0, doc: { v: 1, people: [], places: [] } }, was = JSON.stringify(d.doc);
        await f(d.doc);
        if (SD.touched("library") !== n) { await SD.flush(); continue; }      /* 加到一半你也改了選角：先存好你的，再從頭加一次。所以 f 要能重做 */
        if (JSON.stringify(d.doc) === was) return d.doc;
        const x = { ...d, id: "library", dirty: true, updated: Date.now() };
        if (A.film && !A.film.demo) SD.adopt(x);                               /* 手上先換、馬上存，中間沒有空隙 */
        await box.put("doc", "library", x);
        return copy(d.doc);
      }
    });
  };
  SD.resetDemo = async () => {
    await SD.flush();
    for (const s of ["take", "job"]) for (const x of await box.all(s)) if (x && x.film === "F000") await box.del(s, x.id);
    for (const m of await box.all("media")) if (m.demo || m.id.startsWith("F000_")) { await box.del("blob", m.id); await box.del("media", m.id); }
    await box.del("doc", "F000"); await box.del("doc", "library-demo"); await SD.open("F000"); SD.say("示範片已經恢復原狀");
  };

  /* ---------- 匯出、匯入：一個檔案帶走整支片（圖和聲音也在裡面） ---------- */
  const b64 = (blob) => new Promise((ok) => { const r = new FileReader(); r.onload = () => ok(r.result); r.readAsDataURL(blob); });
  SD.exportFilm = async () => {
    const used = new Set(JSON.stringify([A.film, A.lib]).match(/"[A-Z]+\d+(?:_[A-Za-z0-9]+)+"/g) || []), media = [];
    let lost = 0;
    for (const m of A.media.values()) {
      if ((!used.has('"' + m.id + '"') && !m.id.startsWith(A.film.id + "_")) || m.kind === "video" || m.kind === "ref") continue;      /* 拍好的片、給副導看的影片不帶，一支就幾百 MB */
      if (m.gray) { media.push(m); continue; }               /* 灰模不用帶圖，打開的時候會照站位重畫 */
      /* 別台裝置傳的、機器做的，這台沒有存，跟家裡要 */
      const b = await SD.blob(m.id).catch(() => null);
      if (b) media.push({ ...m, url: undefined, data: await b64(b) }); else { lost++; media.push(m); }
    }
    const text = JSON.stringify({ kind: "shotdesk", v: 1, film: A.film, library: A.lib, takes: A.takes, media });
    return { file: new Blob([text], { type: "application/json" }), lost };
  };
  SD.importFilm = async (file) => {
    /* iPhone 上什麼檔都選得到。先看開頭是不是我們的，才整個讀進來 */
    const j = (await file.slice(0, 20).text()).startsWith('{"kind":"shotdesk"') ? await file.text().then(JSON.parse).catch(() => null) : null;
    if (!j || !j.film) throw new Error("這不是從這裡匯出的檔案，或是檔案壞了");
    const was = j.film.id, taken = was === "F000" || (await box.get("doc", was)) || numOf(was) <= (await SD.usedFilm());
    const bytes = (j.media || []).map((m) => m.data);          /* 圖和聲音的內容很大，換號碼的時候不用跟著抄 */
    /* 選角的照片和聲音，這裡已經有同一個檔名的：內容一樣就用這裡的；不一樣的換一個新檔名，這裡的不動。
       檔案可能是很久以前匯出的，直接放下去，這裡和家裡比較新的那張就被舊的蓋掉了，而且不會有人發現 */
    const here = new Set(), other = {}, sizeOf = (d) => { const s = d.slice(d.indexOf(",") + 1); return (s.length * 3) / 4 - (s.endsWith("==") ? 2 : s.endsWith("=") ? 1 : 0); };
    for (const [k, m] of (j.media || []).entries()) {
      const h = m.id.startsWith(was + "_") ? null : await box.get("media", m.id), b = h && (await box.get("blob", m.id)); if ((!b && !(h && h.sent)) || h.demo) continue;      /* 只有名字、哪裡都沒有內容的，用檔案裡的補；示範片的圖不算 */
      if (!bytes[k] || (b ? b.size === sizeOf(bytes[k]) && (await b64(b)).split(",")[1] === bytes[k].split(",")[1] : !h.size || h.size === sizeOf(bytes[k]))) here.add(m.id); else other[m.id] = fresh(m.id.replace(/_[^_]*$/, m.kind === "voice" ? "_R" : "_U"));
    }
    const apart = (v) => JSON.parse(JSON.stringify(v).replace(/"([A-Z]+\d+(?:_[A-Za-z0-9]+)+)"/g, (s, q) => (other[q] ? `"${other[q]}"` : s))), library = apart(j.library || {});
    const first = apart({ film: j.film, media: (j.media || []).map(({ data: _, ...m }) => m), takes: j.takes || [] });
    delete first.film.demo; delete first.film.stamp; first.film.born = mark();      /* 匯進來的是另外一份，不是原本那支 */
    let x = first, map = {}, coded = {};
    /* 同一個號碼、名字不同，就是兩個人：匯進來的換號碼，片子裡寫到的一起改 */
    const lib = await SD.changeLib(async (lib) => { x = first; map = {}; coded = {}; Object.assign(map, await addPeople(lib, copy(library), async (a, b) => { map[a] = b; x = swapId(x, a, b); }, coded)); });
    if (Object.keys(coded).length) SD.recodeFilm((x = x === first ? copy(first) : x).film, coded);
    (first.film.scenes || []).forEach((s, k) => { if (s.wear) x.film.scenes[k].wear = rewear(s.wear, map); });
    first.media.forEach((m, k) => { if (m.suit) x.media[k].suit = rewear(m.suit, map); if (m.wear) x.media[k].wear = map[m.wear] || m.wear; });
    if (taken) x = swapId(x, was, await nextFilm()); else await SD.usedFilm(was);
    const id = x.film.id, text = JSON.stringify([x.film, lib]), moved = new Set(Object.values(other)); let lost = 0;
    for (const [k, m] of x.media.entries()) {
      if (here.has(m.id) || (moved.has(first.media[k].id) && !text.includes(`"${m.id}"`))) continue;      /* 換了檔名、但是這裡已經挑了別張的，不用放進來 */
      if (!bytes[k] && !m.url && !m.gray) lost++;
      const rec = { ...m }; for (const q of ["sent", "refused", "demo"]) delete rec[q]; if (bytes[k]) await box.put("blob", rec.id, await (await fetch(bytes[k])).blob()); await box.put("media", rec.id, rec);
    }
    for (const t of x.takes) await box.put("take", t.id, { ...t, film: id });
    await box.put("doc", id, { id, rev: 0, dirty: true, updated: Date.now(), doc: x.film });
    await SD.open(id); if (SD.home) SD.home.push();          /* 不講一聲的話，要等你再改一個字才會存進家裡 */
    return { lost, differ: SD.unlike(A.lib, j.library || {}, map) };
  };

  /* was：預覽頁換版時留下來的東西，正式網址用不到 */
  SD.boot = async (was = {}) => {
    db = await openDb(); A.keep = !!db;
    if (!db && was.film && was.lib) for (const [id, doc] of [[was.film.id, was.film], [was.film.demo ? "library-demo" : "library", was.lib]]) await box.put("doc", id, { id, rev: 0, dirty: false, updated: Date.now(), doc });
    A.night = { ...A.night, ...((await box.get("kv", "night")) || {}) };
    const owed = await box.get("kv", "nightNew"); A.nightNew = owed === true ? ["start", "end", "idle", "fast", "on"] : owed || false; A.out = await box.all("out");
    A.me = (await box.get("kv", "me")) || mark(); await box.put("kv", "me", A.me);      /* 這台裝置自己的代號，只用來分備註是誰寫的 */
    const { film, ...rest } = { ...((await box.get("kv", "ui")) || {}), ...(was.ui || {}) };
    Object.assign(A.ui, rest);
    await SD.open(film || "F000");
    A.ready = true;
    if (navigator.storage && navigator.storage.persist && A.keep) navigator.storage.persist().catch(() => {});
  };
})();

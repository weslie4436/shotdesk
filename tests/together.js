/* 網頁跟主機一起排演：真的開主機程式、真的開瀏覽器，照你平常的順序點一遍。
   網頁放在另一個網址（像 GitHub Pages），主機的網址寫在 config.js，中途還會換一次，跟真的一樣。
   跑法：node tests/together.js（PY=哪一個 python，要有 numpy、Pillow、ffmpeg）。替身在 home/tests/rehearse.py。 */
const { chromium, devices } = require("playwright");
const { spawn } = require("child_process");
const fs = require("fs"), os = require("os"), path = require("path"), http = require("http"), assert = require("assert");
const ROOT = path.join(__dirname, ".."), PY = process.env.PY || "python3", SHOT = process.env.SHOTS || "";
const dir = fs.mkdtempSync(path.join(os.tmpdir(), "shotdesk-")), tell = (x) => fs.writeFileSync(path.join(dir, "say.json"), JSON.stringify(x));
let host = null, url = "", door = "home-a.test";
const MIME = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".mp4": "video/mp4", ".mp3": "audio/mpeg", ".json": "application/json" };
const site = http.createServer((q, r) => {
  const name = q.url.split("?")[0], f = path.join(ROOT, decodeURIComponent(name).replace(/\/$/, "/index.html"));
  if (name === "/config.js") { r.writeHead(200, { "Content-Type": "text/javascript" }); return r.end(`window.VAULT_ORIGIN = "${door && `http://${door}:${new URL(url).port}`}";`); }
  fs.readFile(f, (e, b) => { r.writeHead(e ? 404 : 200, { "Content-Type": MIME[path.extname(f)] || "application/octet-stream" }); r.end(e ? "" : b); });
});
const start = async () => {
  host = spawn(PY, [path.join(ROOT, "home", "tests", "rehearse.py"), dir], { stdio: ["ignore", "pipe", "inherit"] });
  url = await new Promise((ok, no) => { let s = ""; host.stdout.on("data", (b) => { s += b; const i = s.indexOf("\n"); if (i > 0) ok(JSON.parse(s.slice(0, i)).url); }); host.on("exit", () => no(new Error("主機沒開起來"))); });
  for (let k = 0; ; k++) { try { await fetch(url); break; } catch (e) { if (k > 60) throw e; await new Promise((ok) => setTimeout(ok, 200)); } }
};
const api = async (method, p, body) => { const r = await fetch(new URL(p, url), { method, headers: { "X-Key": new URL(url).searchParams.get("k") }, body: body && JSON.stringify(body) }); return r.json(); };
const stop = async () => { const gone = new Promise((ok) => host.on("exit", ok)); await api("POST", "/api/quit", {}); assert.equal(await gone, 0, "主機要自己收乾淨"); };
const png = (w, h, v) => {
  const zlib = require("zlib"), chunk = (t, d) => { const b = Buffer.concat([Buffer.from(t), d]), o = Buffer.alloc(8 + b.length); o.writeUInt32BE(d.length, 0); b.copy(o, 4); o.writeUInt32BE(zlib.crc32(b), 4 + b.length); return o; };
  const head = Buffer.alloc(13); head.writeUInt32BE(w, 0); head.writeUInt32BE(h, 4); head[8] = 8;
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk("IHDR", head), chunk("IDAT", zlib.deflateSync(Buffer.concat(Array(h).fill(Buffer.concat([Buffer.alloc(1), Buffer.alloc(w, v)]))))), chunk("IEND", Buffer.alloc(0))]);
};

const steps = [], step = (name, f) => steps.push([name, f]);
const nav = (p, name) => p.click(`.nav button[title="${name}"]`);
const app = (p, f, a) => p.evaluate(f, a);
/* waitForFunction 碰到 async 的條件不會等答案，會直接當成過了，所以那種自己輪流問 */
const until = async (p, f, a, t = 30000) => {
  if (f.constructor.name !== "AsyncFunction") return p.waitForFunction(f, a, { timeout: t, polling: 100 });
  for (const end = Date.now() + t; ; await p.waitForTimeout(100)) { if (await p.evaluate(f, a)) return; if (Date.now() > end) throw new Error("等不到：" + String(f).slice(0, 300)); }
};
const sent = async (p, id = "F001") => { await app(p, () => SD.flush()); await until(p, async (x) => { const d = await SD.box.get("doc", x); return d && !d.dirty; }, id); };
const pull = (p) => app(p, () => SD.home.pull());
const cuts = (p) => app(p, () => SD.app.film.scenes[0].cuts.map((c, i) => c.id + ":" + SD.stateOf(SD.app.film.scenes[0], i).key).join(" "));
const shot = (p, name) => SHOT && p.screenshot({ path: path.join(SHOT, name + ".png") });

step("第一次打開：連得上，看到的是示範片；在家裡那台直接開也可以", async (p) => {
  const q = await p.context().newPage(); await q.goto(url); await until(q, () => SD.app.ready && SD.app.home.state === "on"); await q.close();
  await until(p, () => SD.app.home.state === "on"); assert.equal(await app(p, () => SD.app.film.id), "F000");
});
step("開新片、請副導寫劇本，寫好先給你看，不會自己蓋掉", async (p) => {
  await p.click('.topbar button[title="換片、開新片、匯出"]'); await p.fill('dialog input[aria-label="片名"]', "水管"); await p.click("dialog >> text=開始"); await until(p, () => SD.app.film.title === "水管");
  await app(p, () => { SD.editLib("加人", (l) => { l.people.push({ id: "ACT01", name: "女主播", sex: "F", age: 30, height: 163, hair: "long", build: {}, marks: "", note: "", img: {}, outfits: [], voice: {}, local: false }); }); });
  await p.click("text=請副導寫成劇本"); await p.fill('dialog textarea', "主播播到一半發現稿子拿反了"); await p.click("dialog >> text=交給副導");
  await until(p, () => /副導寫好了/.test(document.body.innerText)); assert.equal(await app(p, () => SD.app.film.scenes[0].script), ""); await shot(p, "1-副導寫好");
  await p.click("text=放進劇本"); await until(p, () => /女主播（播報）/.test(SD.app.film.scenes[0].script)); await p.click("text=照劇本排時間"); await until(p, () => SD.app.film.scenes[0].cuts.length > 1);
  assert.deepEqual(await app(p, () => SD.app.film.scenes[0].lines.map((l) => l.kind + (l.who || ""))), ["sayACT01", "breath", "say", "sayACT01"]);
});
step("請機器唸：唸好問一聲才放，切點跟著聲音走，放不下的舊詞會標出來", async (p) => {
  const was = await app(p, () => SD.sceneEnd(SD.app.film.scenes[0])); await p.click("text=/請機器唸 \\d 句/"); await until(p, () => /機器唸好 4 句/.test(document.body.innerText)); await shot(p, "2-聲音唸好");
  await p.click(`.bar button:text-is("放進去")`); await until(p, () => SD.app.film.scenes[0].lines.every((l) => l.audio));
  const x = await app(p, () => ({ len: SD.sceneEnd(SD.app.film.scenes[0]), lines: SD.app.film.scenes[0].lines.map((l) => [l.dur, SD.app.media.get(l.audio).dur, l.src]) }));
  assert.notEqual(x.len, was); for (const [a, b, src] of x.lines) { assert(Math.abs(a - b) < 0.02); assert.equal(src, "tts"); }
  await p.click('.lines tbody tr >> nth=0 >> button[title="只聽這句"]'); await until(p, () => !SD.sound.solo || SD.sound.solo);
  await app(p, () => SD.edit("改詞", (f) => { f.scenes[0].lines[0].text = "各位觀眾晚安。"; })); await until(p, () => /舊的詞/.test(document.body.innerText)); await p.keyboard.press("Control+z"); await until(p, () => !/舊的詞/.test(document.body.innerText));
});
step("出靜圖：機器出 4 張讓你挑，自己也能傳圖", async (p) => {
  await nav(p, "首尾幀"); await app(p, () => SD.go({ cut: "C010", which: "first" })); await p.locator("text=請機器出 4 張").first().click();
  await until(p, () => document.querySelectorAll(".tray button").length === 4); await shot(p, "3-靜圖出好"); await p.locator(".tray button").first().click(); await until(p, () => SD.app.film.scenes[0].cuts[0].first);
  assert(await app(p, () => [...SD.app.media.values()].some((m) => m.kind === "layout" && m.sent)), "灰模站位圖要跟著送回家");
  const [box] = await Promise.all([p.waitForEvent("filechooser"), p.locator('.duo > div >> nth=1 >> button[title="傳一張圖"]').click()]); await app(p, () => SD.go({ cut: "C020" })); await box.setFiles({ name: "last.png", mimeType: "image/png", buffer: png(480, 864, 150) });
  await until(p, () => SD.app.film.scenes[0].cuts[0].last); assert(!(await app(p, () => SD.app.film.scenes[0].cuts[1].last)), "中途換了 cut，圖還是要放回原本那個"); await app(p, () => SD.go({ cut: "C010" }));
  await app(p, () => SD.edit("其他都用同一張", (f) => { const c = f.scenes[0].cuts, a = c[0].first, b = c[0].last; for (const x of c) { x.first = a; x.last = b; x.act = x.act || "女主播看著鏡頭播報"; } }));
  await until(p, () => SD.tonight(SD.app.film, SD.app.takes, SD.app.jobs).length === SD.app.film.scenes[0].cuts.length * 2);
});
step("現在就跑：看得到正在拍哪支、還剩多少，拍完全部變待挑", async (p) => {
  await until(p, () => !SD.app.out.length && [...SD.app.media.values()].filter((m) => !m.demo && !m.id.startsWith("F000")).every((m) => m.sent));
  await nav(p, "佇列"); await p.click("text=現在就跑"); await until(p, () => document.querySelector(".cells .run") && document.querySelector(".cells .done")); await shot(p, "4-正在拍");
  const n = await app(p, () => SD.app.film.scenes[0].cuts.length); await until(p, () => !SD.app.home.run && /拍了/.test(SD.app.home.info || ""), null, 90000); await shot(p, "5-收工");
  assert.match(await app(p, () => SD.app.home.info), new RegExp(`拍了 ${n * 2} 支。備份好了`)); assert.match(await cuts(p), /^(C\d+:review ?)+$/); assert.equal(await app(p, () => SD.app.jobs.length), 0);
});
step("挑片：影片播得出來，通過／失敗回到家裡", async (p) => {
  await nav(p, "挑片"); await app(p, () => SD.go({ scene: "SC01", cut: "C010", take: "", tab3: "cmp" })); await until(p, () => { const v = [...document.querySelectorAll(".takes video")]; return v.length === 2 && v.every((x) => x.readyState >= 2); }); await shot(p, "6-挑片");
  await until(p, () => SD.app.takes.every((t) => t.qa)); const ids = await app(p, () => SD.app.takes.filter((t) => t.cut === "C010").map((t) => t.id));
  await app(p, (id) => SD.judge(id, "fail", ["lips"], "嘴巴慢半拍"), ids[0]); await app(p, (id) => SD.judge(id, "pass"), ids[1]); await until(p, () => !SD.app.out.length);
  const r = await api("GET", "/api/sync?film=F001"), t = Object.fromEntries(r.takes.map((x) => [x.id, x])); assert.deepEqual([t[ids[0]].verdict, t[ids[0]].why, t[ids[0]].note, t[ids[1]].verdict], ["fail", ["lips"], "嘴巴慢半拍", "pass"]);
});
step("輸出整支片：接好會出現在清單，點開能播、能存", async (p) => {
  await app(p, () => SD.go({ tab3: "join" })); await p.click("text=接整支片"); await until(p, () => document.querySelectorAll(".out tbody tr").length === 1); await shot(p, "7-接好");
  const n = await app(p, () => SD.app.film.scenes[0].cuts.length); assert.match(await p.innerText(".out tbody tr"), new RegExp(`${n - 1} 個 cut 還沒通過`)); await p.click(".out tbody tr"); await until(p, () => { const v = document.querySelector("dialog video"); return v && v.readyState >= 2 && v.duration > 3; }); await shot(p, "8-看成品");
  const [d] = await Promise.all([p.waitForEvent("download"), p.click("dialog >> text=存到這台裝置")]); assert.equal(d.suggestedFilename(), "水管 X01.mp4"); assert(fs.statSync(await d.path()).size > 2000); await p.click("dialog >> text=關掉");
});
step("另一台裝置：看得到同一支片，兩邊改的東西會互相更新", async (p, two) => {
  const q = await two(); await until(q, () => SD.app.home.state === "on"); await until(q, async () => (await SD.box.all("doc")).some((d) => d.id === "F001")); await q.click('.topbar button[title="換片、開新片、匯出"]'); await shot(q, "9-手機換片"); await q.click("dialog >> text=水管");
  await until(q, () => SD.app.film.id === "F001" && SD.app.takes.length > 2 && SD.app.lib.people.length === 1); await app(q, () => SD.edit("改片名", (f) => { f.title = "老水管"; })); await sent(q); await pull(p); await until(p, () => SD.app.film.title === "老水管");
});
step("別台剛改的，這台按復原不會把它洗掉", async (p, two) => {
  const q = await two(); await app(p, () => SD.open("F001")); await app(p, () => SD.edit("改片名", (f) => { f.title = "這台先改"; })); await sent(p); await pull(q); await until(q, () => SD.app.film.title === "這台先改");
  await app(q, () => SD.edit("改片名", (f) => { f.title = "那台後改"; })); await sent(q); await pull(p); await until(p, () => SD.app.film.title === "那台後改"); await p.keyboard.press("Control+z"); await p.waitForTimeout(500); await sent(p);
  assert.equal(await app(p, () => SD.app.film.title), "那台後改"); assert.equal((await api("GET", "/api/sync?film=F001")).docs.find((d) => d.id === "F001").doc.title, "那台後改");
});
step("兩台同時改：會問你留哪一份，另一份收起來", async (p, two) => {
  const q = await two(); await until(q, () => SD.app.film.id === "F001" && SD.app.home.state === "on"); await q.context().setOffline(true); await app(q, () => SD.edit("改片名", (f) => { f.title = "手機改的"; })); await app(q, () => SD.flush());
  await app(p, () => SD.edit("改片名", (f) => { f.title = "桌機改的"; })); await sent(p); await q.context().setOffline(false); await app(q, () => SD.home.push()); await until(q, () => /有兩個版本/.test(document.body.innerText)); await shot(q, "10-兩個版本");
  await q.click("dialog >> text=用家裡那份"); await until(q, () => SD.app.film.title === "桌機改的"); assert.equal(await app(q, async () => (await SD.box.all("kv")).filter((x) => x && x.doc && x.doc.title === "手機改的").length), 1);
});
step("家裡的電腦關掉：照樣能改、能判，開機後自己補送", async (p) => {
  await stop(); await pull(p); await until(p, () => SD.app.home.state === "off"); const id = await app(p, () => SD.app.takes.find((t) => t.cut === "C020").id);
  await app(p, (x) => { SD.judge(x, "pass"); SD.edit("改片名", (f) => { f.title = "斷線改的"; }); SD.addJob("voice", { scene: "SC01", line: SD.app.film.scenes[0].lines[0].id }); SD.setNight({ start: "01:15" }); }, id); await until(p, () => /件等著送/.test(SD.home.label()));
  await p.reload(); await until(p, () => SD.app.ready && SD.app.film.title === "斷線改的" && SD.app.out.length === 2); door = "home-b.test"; await start(); await until(p, () => /home-b/.test(SD.home.base()) || SD.home.pull()); await until(p, () => SD.app.home.state === "on" && !SD.app.out.length);
  await until(p, () => SD.app.jobs.length === 0); const r = await api("GET", "/api/sync?film=F001"); assert.equal(r.takes.find((t) => t.id === id).verdict, "pass"); assert.equal(r.docs.find((d) => d.id === "F001").doc.title, "斷線改的"); assert.equal(r.night.start, "01:15");
});
step("通道網址換過了，手機沒重開，家裡的圖和影片也還看得到", async (p, two) => {
  const q = await two(), id = await app(q, () => SD.app.film.scenes[0].cuts[0].first); assert.match(await app(q, (x) => SD.url(x), id), /home-a/); await q.context().route(/\/\/home-a\.test/, (r) => r.abort()); await pull(q);      /* 舊網址從這裡開始不通 */ await until(q, () => SD.app.home.state === "on" && /home-b/.test(SD.home.base()));
  const src = await app(q, (x) => SD.url(x), id); assert.match(src, /home-b/); assert.equal(await app(q, async (x) => new Promise((ok) => { const i = new Image(); i.onload = () => ok(i.naturalWidth); i.onerror = () => ok(0); i.src = x; }), src) > 0, true);
});
step("備註打到一半，檢查結果剛好送回來，字還在", async (p) => {
  const id = await app(p, () => SD.app.takes.find((t) => t.cut === "C010").id); await app(p, (x) => { SD.noteTake(x, "打到一"); SD.noteTake(x, "打到一半"); }, id);
  await api("POST", "/api/op", { key: "k" + Date.now(), op: "judge", take: id, verdict: "fail", why: ["hand"], note: "別台寫的", at: Date.now() - 5000 }); await app(p, () => { SD.home.seq = {}; }); await pull(p);
  assert.equal(await app(p, (x) => SD.app.takes.find((t) => t.id === x).note, id), "打到一半"); await until(p, () => !SD.app.out.length); assert.equal((await api("GET", "/api/sync?film=F001")).takes.find((t) => t.id === id).note, "打到一半");
});
step("家裡不收的檔案會講出來，後面的照送", async (p) => {
  const id = await app(p, async () => { await SD.putMedia({ id: "F001_SC01_C010_Ubad0", kind: "still", name: "怪檔.tiff" }, new Blob(["x"], { type: "image/tiff" })); return SD.putMedia({ id: "F001_SC01_C010_Ugood", kind: "still", name: "好檔.png" }, new Blob(["x"], { type: "image/png" })); });
  await until(p, (x) => SD.app.media.get(x).sent, id); assert(await app(p, () => { const m = SD.app.media.get("F001_SC01_C010_Ubad0"); return !m.sent && !!m.refused; }));
  await p.click('.topbar button[title="已連上"]'); await until(p, () => /有 1 個檔案家裡不收[^]*怪檔/.test((document.querySelector("dialog") || {}).innerText)); assert.match(await p.innerText("dialog"), /上次備份 \d+\/\d+/); await shot(p, "11-家裡的電腦"); await p.click("dialog >> text=關掉");
});
step("鑰匙不對：講清楚，不會把東西弄丟", async (p) => {
  const k = await app(p, () => { const a = localStorage.getItem("shotdesk.key"); localStorage.setItem("shotdesk.key", "wrong-key-000"); return a; }); await pull(p); await until(p, () => SD.app.home.state === "key"); assert.equal(await app(p, () => SD.app.film.title), "斷線改的");
  await app(p, (a) => localStorage.setItem("shotdesk.key", a), k); await pull(p); await until(p, () => SD.app.home.state === "on");
});
step("晚上自己開跑；機器出錯會講是哪支、為什麼", async (p) => {
  await app(p, () => { for (const t of SD.app.takes) if (["C010", "C020"].includes(t.cut)) SD.judge(t.id, "fail", ["hand"]); SD.edit("改一個動作", (f) => { const c = f.scenes[0].cuts; c[0].act = "會退件的動作"; c[1].act = "換一個動作"; }); }); await sent(p); await until(p, () => !SD.app.out.length);
  tell({ at: "02:00", away: 60, bad: "會退件" }); await until(p, () => !SD.app.home.run && /拍了/.test(SD.app.home.info || "") && SD.app.takes.some((t) => t.state === "error"), null, 90000); tell({ at: "14:00" });
  await nav(p, "佇列"); await until(p, () => /引擎不收/.test(document.body.innerText)); await shot(p, "11-出錯"); assert.match(await app(p, () => SD.app.home.info), /拍了 \d 支，1 支機器出錯/);
});
step("驗證片也走得完：開片、放聲音、放圖、拍、判、開下一層", async (p) => {
  await p.click('.topbar button[title="換片、開新片、匯出"]'); await p.click("dialog >> text=開驗證片"); await until(p, () => /五層，一層一層試/.test((document.querySelector("dialog") || {}).innerText)); await p.click("dialog >> text=開始"); await until(p, () => SD.app.film.ladder);
  await app(p, () => { const s = SD.app.film.scenes[1]; SD.go({ scene: s.id, board: "sound" }); }); await p.click("text=/請機器唸 \\d 句/"); await until(p, () => /機器唸好 3 句/.test(document.body.innerText)); await p.click(`.bar button:text-is("放進去")`); await until(p, () => SD.app.film.scenes.slice(1, 4).every((s) => s.lines.every((l) => l.audio)));
  const id = await app(p, async (b) => SD.addPicture("F002_SC10_C010", new File([Uint8Array.from(atob(b), (c) => c.charCodeAt(0))], "a.png", { type: "image/png" })), png(480, 864, 140).toString("base64"));
  await app(p, (x) => SD.edit("放圖", (f) => { for (const s of f.scenes) for (const c of s.cuts) { c.first = x; c.last = x; c.refs = { face: x, body: x, expr: x, plate: x }; if (s.id === "SC12" || s.id === "SC49") c.on = false; } }), id); await sent(p, "F002"); await until(p, () => SD.app.media.get(SD.app.film.scenes[0].cuts[0].first).sent);
  const want = await app(p, () => SD.tonight(SD.app.film, SD.app.takes, SD.app.jobs).length); assert.equal(want, 3 + 8 + 8); await nav(p, "佇列"); await p.click("text=現在就跑"); await until(p, () => SD.app.home.run); await until(p, () => !SD.app.home.run && /拍了/.test(SD.app.home.info || ""), null, 120000);
  assert.equal(await app(p, () => SD.app.takes.filter((t) => t.state === "done").length), 19); await app(p, () => { for (const t of SD.app.takes) SD.judge(t.id, t.scene === "SC10" && t.n > 1 ? "fail" : "pass", ["lips"]); }); await until(p, () => !SD.app.out.length);
  const r = await api("GET", "/api/sync?film=F002"); assert.equal(r.takes.filter((t) => t.verdict === "pass").length, 1 + 2 + 8, "試跑那個 cut 只留一支通過，要算比例的每支都算"); await nav(p, "挑片"); await app(p, () => SD.go({ tab3: "score" })); await until(p, () => /8 \/ 8/.test(document.body.innerText)); await shot(p, "12-成績");
});
step("電腦還沒接上就先寫的：接上那一刻兩邊合起來，編號撞到會換，誰都不會被蓋掉", async (p, two, more) => {
  const at = door; door = ""; const q = await more("iPad Mini"), picture = png(480, 864, 90).toString("base64"); await until(q, () => SD.app.home.state === "none");
  await q.click('.topbar button[title="換片、開新片、匯出"]'); await q.fill('dialog input[aria-label="片名"]', "平板先寫的"); await q.click("dialog >> text=開始"); await until(q, () => SD.app.film.title === "平板先寫的");
  await app(q, async (b) => {
    const pic = (n) => new File([Uint8Array.from(atob(b), (c) => c.charCodeAt(0))], n, { type: "image/png" }), one = (id, name, height) => ({ id, name, sex: "M", age: 45, height, hair: "short", build: {}, marks: "", note: "", img: {}, outfits: [], voice: {}, local: false });
    SD.editLib("加人", (l) => { l.people.push(one("ACT01", "老王", 170), one("ACT02", "阿明", 185)); }); const face = await SD.addPicture("ACT01", pic("face.png")); SD.editLib("放臉", (l) => { l.people[0].img.face_front = face; });
    SD.edit("寫劇本", (f) => { f.scenes[0].script = "△ 老王探頭進來。\n老王（小聲）：欸，便當到了沒？"; });
  }, picture);
  await nav(q, "聲音軌"); await q.click("text=照劇本排時間"); await until(q, () => SD.app.film.scenes[0].cuts.length === 1);
  await app(q, async (b) => { const x = await SD.addPicture("F001_SC01_C010", new File([Uint8Array.from(atob(b), (c) => c.charCodeAt(0))], "a.png", { type: "image/png" })); SD.edit("放圖", (f) => { f.scenes[0].cuts[0].first = x; }); SD.addJob("voice", { scene: "SC01", line: f1() }); function f1() { return SD.app.film.scenes[0].lines[0].id; } }, picture);
  await q.click('.topbar button[title="換片、開新片、匯出"]'); await q.click("dialog >> text=開驗證片"); await until(q, () => /五層，一層一層試/.test((document.querySelector("dialog") || {}).innerText)); await q.click("dialog >> text=開始"); await until(q, () => SD.app.film.ladder);
  assert.deepEqual(await app(q, () => [SD.app.film.id, SD.app.film.ladder.cast.lead, SD.app.film.ladder.cast.tall]), ["F002", "ACT01", "ACT02"]); await app(q, () => SD.open("F001"));
  door = at; await q.click('.topbar button[title="只存在這台"]'); await q.fill('dialog input[placeholder="https://…"]', `http://${door}:${new URL(url).port}`); await q.fill('dialog input[placeholder="安裝完電腦上會顯示一串"]', new URL(url).searchParams.get("k")); await shot(q, "13-第一次接上"); await q.click("dialog >> text=連線");
  await until(q, async () => { const d = (await SD.box.all("doc")).filter((x) => /^F\d|^library$/.test(x.id) && x.id !== "F000"); return SD.app.home.state === "on" && d.length === 5 && d.every((x) => !x.dirty && x.rev) && !SD.app.out.length && !SD.app.dialog; });
  const mine = await app(q, () => ({ id: SD.app.film.id, title: SD.app.film.title, who: SD.app.film.scenes[0].lines.map((l) => l.who), first: SD.app.film.scenes[0].cuts[0].first, people: SD.app.lib.people.map((x) => x.id + x.name).sort(), wang: SD.app.lib.people.find((x) => x.name === "老王").img.face_front }));
  assert.deepEqual([mine.id, mine.title, mine.who, mine.people], ["F003", "平板先寫的", ["ACT03"], ["ACT01女主播", "ACT02阿明", "ACT03老王", "ACT99頂替高個子"]]); assert.match(mine.first, /^F003_SC01_C010_U/); assert.match(mine.wang, /^ACT03_U/);
  await until(q, () => [...SD.app.media.values()].filter((m) => !m.demo && !m.id.startsWith("F000")).every((m) => m.sent)); for (const id of [mine.first, mine.wang]) { const r = await fetch(new URL(`/media/${id}${new URL(url).search}`, url)); assert.equal(r.status, 200); assert.equal((await r.arrayBuffer()).byteLength, png(480, 864, 90).length); }
  const all = await api("GET", "/api/sync?film="), doc = Object.fromEntries(all.docs.map((d) => [d.id, d.doc])); assert.deepEqual([doc.F001.title, doc.F002.title, doc.F003.title, doc.F004.ladder.cast.lead, doc.F004.ladder.cast.tall], ["斷線改的", "驗證片", "平板先寫的", "ACT03", "ACT02"]);
  await until(q, () => /機器唸好 1 句/.test(document.body.innerText)); await shot(q, "14-合起來了"); await until(p, () => SD.app.films.length === 4 && SD.app.lib.people.length === 4);
});
step("別台拿掉的片，這台也會不見；這台還有沒送回家的改動，就留著", async (p, two, more) => {
  const q = await more("iPad Mini"); await app(q, () => SD.open("F004")); await until(q, () => SD.app.film.id === "F004"); await q.context().setOffline(true); await app(q, () => SD.edit("改片名", (f) => { f.title = "平板的驗證片"; })); await app(q, () => SD.open("F003"));
  for (const name of ["平板先寫的", "驗證片"]) { await p.click('.topbar button[title="換片、開新片、匯出"]'); const row = name === "驗證片" ? "li:has-text('F004')" : "li:has-text('F003')"; await p.click(`dialog ${row} button[title="拿掉這支片"]`); await p.click("dialog >> text=/^拿掉$/"); }
  await until(p, () => SD.app.films.length === 2 && !SD.app.out.length); const gone = await api("GET", "/api/sync?film="); assert.deepEqual(gone.docs.map((d) => d.id).filter((x) => x !== "library").sort(), ["F001", "F002"]);
  await q.context().setOffline(false); await pull(q); await until(q, () => SD.app.home.state === "on" && !SD.app.films.some((f) => f.id === "F003")); await until(q, async () => { const d = await SD.box.get("doc", "F004"); return d && !d.dirty; });
  assert.equal(await app(q, async () => (await SD.box.all("media")).filter((m) => m.id.startsWith("F003_")).length), 0); await until(p, () => SD.app.films.some((f) => f.id === "F004" && f.title === "平板的驗證片"));
});
step("拿掉的片放得回來：劇本、圖都在，別台也看得到", async (p, two, more) => {
  await p.click('.topbar button[title="換片、開新片、匯出"]'); await until(p, () => /拿掉過的片子 \d 支/.test((document.querySelector("dialog") || {}).innerText)); await p.click("dialog .row:has-text('拿掉過的片子') >> text=看一下"); await until(p, () => /放回來/.test((document.querySelector("dialog") || {}).innerText)); await shot(p, "15-拿掉過的片子");
  await p.click("dialog li:has-text('平板先寫的') >> text=放回來"); await until(p, () => SD.app.films.some((f) => f.id === "F003" && f.title === "平板先寫的")); await app(p, () => SD.open("F003")); await until(p, () => SD.app.film.id === "F003" && SD.app.media.has(SD.app.film.scenes[0].cuts[0].first));
  const r = await app(p, () => { const s = SD.app.film.scenes[0]; return { script: s.script, id: s.cuts[0].first }; }); assert.match(r.script, /便當到了沒/); assert.equal((await fetch(new URL(`/media/${r.id}${new URL(url).search}`, url))).status, 200);
  const q = await more("iPad Mini"); await pull(q); await until(q, () => SD.app.films.some((f) => f.id === "F003" && f.title === "平板先寫的"));
});
step("斷線的時候刪片又開新片：刪的是舊的那支，新的不會被一起刪掉", async (p) => {
  const top = await app(p, () => Math.max(...SD.app.films.map((f) => +f.id.slice(1)))), id = "F00" + top; await p.context().setOffline(true); await app(p, (x) => SD.dropFilm(x), id); await app(p, () => SD.newFilm("斷線時開的")); assert.equal(await app(p, () => SD.app.film.id), "F00" + (top + 1));
  await app(p, () => SD.flush()); await p.context().setOffline(false); await pull(p); await until(p, () => SD.app.home.state === "on" && !SD.app.out.length); await sent(p, "F00" + (top + 1));
  const docs = (await api("GET", "/api/sync?film=")).docs, name = Object.fromEntries(docs.map((d) => [d.id, d.doc.title])); assert.equal(name["F00" + (top + 1)], "斷線時開的"); assert(!(id in name)); await app(p, () => SD.open("F001"));
});
step("沒選到的那個版本找得回來", async (p, two) => {
  const q = await two(); await until(q, () => SD.app.home.state === "on"); await q.click('.topbar button[title="換片、開新片、匯出"]'); await q.click("dialog >> text=看一下"); await shot(q, "15-收起來的版本"); await q.click("dialog >> text=換回這份"); await until(q, () => SD.app.film.id === "F001" && SD.app.film.title === "手機改的"); await sent(q);
  await until(p, async () => (await SD.box.get("doc", "F001")).doc.title === "手機改的"); assert.deepEqual(await app(q, async () => (await SD.home.kept()).map((k) => k.doc.title)), ["斷線改的"]);
});
step("自己錄一段當聲音參考：傳回家，機器照那段錄音和你改過的字去學；台詞也能自己演", async (p) => {
  await app(p, () => SD.open("F001")); await nav(p, "選角"); await app(p, () => SD.go({ person: "ACT01" })); const row = p.locator(".voices li", { hasText: "播報" }).first(); await row.scrollIntoViewIfNeeded();
  await row.locator('button[title="錄音"]').click(); await until(p, () => SD.sound.recording && SD.sound.recSec() > 3.2); await shot(p, "16-正在錄"); assert.equal(await p.locator(".topbar button", { hasText: "停止錄音" }).count(), 0);
  await app(p, () => SD.go({ person: "ACT02" })); await p.click(".topbar >> text=停止錄音"); await app(p, () => SD.go({ person: "ACT01" }));      /* 中途換了人，錄好的還是放回原本那個人 */
  await until(p, () => SD.app.lib.people.find((x) => x.id === "ACT01").voice.anchor); const id = await app(p, () => SD.app.lib.people.find((x) => x.id === "ACT01").voice.anchor), sec = await app(p, (x) => SD.app.media.get(x).dur, id);
  assert.equal(await app(p, () => Object.keys(SD.app.lib.people.find((x) => x.id === "ACT02").voice || {}).length), 0); assert.match(id, /^ACT01_anchor_R/); assert(sec > 3 && sec < 6, "錄了 " + sec); await row.locator("input").fill("嗶嗶嗶，這是錄音裡真的講的字。"); await sent(p, "library"); await until(p, (x) => SD.app.media.get(x).sent, id); await shot(p, "17-錄好了");
  await nav(p, "聲音軌"); await app(p, () => { const s = SD.app.film.scenes[0], l = s.lines.find((x) => x.kind === "say" && x.who === "ACT01"); SD.go({ scene: s.id, line: l.id }); }); await sent(p); await app(p, () => { const s = SD.scene(); SD.addJob("voice", { scene: s.id, line: s.lines.find((x) => x.kind === "say" && x.who === "ACT01").id }); });
  for (const end = Date.now() + 20000; !fs.existsSync(path.join(dir, "heard.json")); await p.waitForTimeout(100)) assert(Date.now() < end, "機器沒有用到錄音");
  await p.waitForTimeout(300); const heard = JSON.parse(fs.readFileSync(path.join(dir, "heard.json"), "utf8")); assert.deepEqual([heard.key, heard.text], [id, "嗶嗶嗶，這是錄音裡真的講的字。"]); assert(Math.abs(heard.sec - sec) < 0.3 && heard.peak > 0.05, JSON.stringify([heard, sec]));
  await p.click("text=自己演一次"); await until(p, () => SD.sound.recording && SD.sound.recSec() > 1.5); await p.locator("button", { hasText: "停止" }).first().click(); await until(p, () => SD.scene().lines.find((x) => x.id === SD.app.ui.line).src === "rec");
  const l = await app(p, () => { const x = SD.scene().lines.find((y) => y.id === SD.app.ui.line); return [x.audio, x.dur, SD.app.media.get(x.audio).dur]; }); assert.match(l[0], /_R/); assert(Math.abs(l[1] - l[2]) < 0.02); await sent(p); await shot(p, "18-自己演的");
});
step("前半段好、後半段壞：留下前面，後面從留下來的那一格接著拍", async (p) => {
  await app(p, () => SD.open("F001")); await nav(p, "挑片");
  const cut = await app(p, () => { const s = SD.app.film.scenes[0], c = s.cuts.find((x) => x.out - x.in > 2.6 && SD.takesOf(SD.app.takes, s, x).some((t) => t.state === "done" && t.verdict !== "fail")); SD.go({ scene: s.id, cut: c.id, take: "", tab3: "cmp" }); return c.id; });
  await until(p, () => { const v = document.querySelector(".takes video"); return v && v.readyState >= 2; });
  await p.locator("[data-scrub]").evaluate((e) => { e.value = 35; e.dispatchEvent(new Event("input", { bubbles: true })); }); await p.click("text=只留到現在這一格"); await until(p, () => /後面變成/.test(document.body.innerText)); await shot(p, "19-只留前段");
  const next = await app(p, (id) => { const s = SD.scene(), i = s.cuts.findIndex((c) => c.id === id); SD.edit("只拍這個", (f) => { for (const x of f.scenes) for (const c of x.cuts) if (c.id !== s.cuts[i + 1].id) c.on = false; }); return s.cuts[i + 1].id; }, cut); await sent(p);
  await until(p, (id) => { const s = SD.scene(); return /_T\d\d_tail36$/.test(SD.frameOf(s, s.cuts.findIndex((c) => c.id === id), "first").id); }, next);      /* 家裡先把那一格做好，還沒開拍就看得到從哪裡接 */
  const tail = await app(p, (id) => { const s = SD.scene(); return SD.frameOf(s, s.cuts.findIndex((c) => c.id === id), "first").id; }, next);
  await nav(p, "佇列"); await p.click("text=現在就跑"); await until(p, (id) => SD.app.takes.some((t) => t.cut === id && t.state === "done"), next, 60000);
  const t = (await api("GET", "/api/sync?film=F001")).takes.find((x) => x.cut === next && x.state === "done"); assert.deepEqual([t.first, t.src, t.head], [tail, tail.replace(/_tail36$/, ""), 1]);
});
step("家裡從備份救回舊的：手機上比較新的不會默默不見，會問你；沒備份到的片和圖自己補送", async (p, two) => {
  const q = await two(); await until(q, () => SD.app.home.state === "on"); await app(p, () => SD.open("F001")); await app(p, () => SD.edit("改片名", (f) => { f.title = "備份之後改的"; })); await sent(p); await pull(q);
  await app(p, () => SD.newFilm("備份之後開的")); const id = await app(p, () => SD.app.film.id), pic = await app(p, async ([b, own]) => { const x = await SD.addPicture(own, new File([Uint8Array.from(atob(b), (c) => c.charCodeAt(0))], "a.png", { type: "image/png" })); SD.edit("放臉", (f) => { f.look.pic = x; }); return x; }, [png(480, 864, 77).toString("base64"), id + "_SC01_C010"]);
  await sent(p, id); await until(p, (x) => SD.app.media.get(x).sent, pic); await until(q, async () => (await SD.box.get("doc", "F001")).doc.title === "備份之後改的"); await stop();
  const r = require("child_process").spawnSync(PY, [path.join(ROOT, "home", "tests", "rehearse.py"), dir, "--restore"], { encoding: "utf8" }); assert.match(r.stdout, /救回 \d{8} 的備份/); await start();
  const old = (await api("GET", "/api/sync?film=F001")).docs; assert.notEqual(old.find((d) => d.id === "F001").doc.title, "備份之後改的"); assert(!old.some((d) => d.id === id));
  await pull(p); await until(p, () => /有兩個版本[^]*從備份救回來過/.test((document.querySelector("dialog") || {}).innerText)); await shot(p, "20-救回來之後"); await p.click("dialog >> text=用這台的");
  await until(p, async (x) => { const d = await SD.box.all("doc"); return !SD.app.dialog && SD.app.home.state === "on" && d.filter((y) => /^F(?!000)|^library$/.test(y.id)).every((y) => !y.dirty && y.rev > 0) && (await SD.box.get("media", x)).sent; }, pic);
  const now = (await api("GET", "/api/sync?film=" + id)).docs, name = Object.fromEntries(now.map((d) => [d.id, d.doc.title])); assert.deepEqual([name.F001, name[id]], ["備份之後改的", "備份之後開的"]); assert.equal((await fetch(new URL(`/media/${pic}${new URL(url).search}`, url))).status, 200);
  await pull(q); await until(q, async () => { const d = await SD.box.get("doc", "F001"); return SD.app.home.state === "on" && !d.dirty && d.rev > 0 && d.doc.title === "備份之後改的"; }); assert.equal(await app(q, () => !!SD.app.dialog), false, "兩邊一樣的不用拿來問");
});

(async () => {
  fs.mkdirSync(path.join(dir, "home"), { recursive: true }); if (SHOT) fs.mkdirSync(SHOT, { recursive: true }); tell({ at: "14:00" }); await start();
  await new Promise((ok) => site.listen(0, "127.0.0.1", ok)); const pages = `http://pages.localhost:${site.address().port}/`, web = pages + new URL(url).search;
  const b = await chromium.launch({ args: ["--host-resolver-rules=MAP *.test 127.0.0.1", "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"], env: { ...process.env, LC_ALL: "C.UTF-8" } }), errs = [], watch = (p, who) => { p.on("pageerror", (e) => errs.push(who + " " + e)); p.on("console", (m) => m.type() === "error" && !/Failed to load resource|ERR_/.test(m.text()) && errs.push(who + " " + m.text())); };
  const c = await b.newContext({ viewport: { width: 1440, height: 900 }, acceptDownloads: true }), p = await c.newPage(); watch(p, "桌機"); await p.goto(web); await until(p, () => SD.app.ready);
  let phone = null; const two = async () => { if (!phone) { phone = await (await b.newContext({ ...devices["iPhone 13"] })).newPage(); watch(phone, "手機"); await phone.goto(web); await until(phone, () => SD.app.ready); } return phone; };
  const pads = {}, more = async (name) => { if (!pads[name]) { pads[name] = await (await b.newContext({ ...devices[name] })).newPage(); watch(pads[name], name); await pads[name].goto(pages); await until(pads[name], () => SD.app.ready); } return pads[name]; };
  let bad = 0; const only = process.argv[2] ? +process.argv[2] : 99;
  for (const [name, f] of steps.slice(0, only)) { const t = Date.now(); try { await f(p, two, more); console.log("過", ((Date.now() - t) / 1000).toFixed(1) + "s", name); } catch (e) { bad++; console.log("沒過", name, "\n   ", String(e.message || e).split("\n").slice(0, 40).join("\n    ")); for (const [q, n] of [[p, "沒過"], [phone, "沒過-手機"], [pads["iPad Mini"], "沒過-平板"]]) if (q) { await q.screenshot({ path: path.join(dir, n + ".png") }).catch(() => {}); console.log("    畫面在", path.join(dir, n + ".png"), await app(q, () => JSON.stringify({ film: SD.app.film.id + SD.app.film.title, home: SD.app.home, out: SD.app.out.length, toast: SD.app.toast && SD.app.toast.text })).catch(() => "")); } break; } }
  if (errs.length) { bad++; console.log("網頁有錯：", errs.slice(0, 5)); }
  await b.close(); site.close(); await stop().catch(() => host.kill());
  if (bad) { console.log(fs.readFileSync(path.join(dir, "home", "logs", "home.log"), "utf8").split("\n").slice(-30).join("\n")); process.exit(1); }
  fs.rmSync(dir, { recursive: true, force: true }); console.log("全部都過");
})().catch((e) => { console.error(e); if (host) host.kill(); process.exit(1); });

/* 網頁跟主機一起排演：真的開主機程式、真的開瀏覽器，照你平常的順序點一遍。
   網頁放在另一個網址（像 GitHub Pages），主機的網址寫在 config.js，中途還會換一次，跟真的一樣。
   跑法：node tests/together.js（PY=哪一個 python，要有 numpy、Pillow、ffmpeg）。後面加數字只跑前幾項，加「1,2,26」只跑那幾項。替身在 home/tests/rehearse.py。 */
const { chromium, devices } = require("playwright");
const { spawn, spawnSync } = require("child_process");
const fs = require("fs"), os = require("os"), path = require("path"), http = require("http"), assert = require("assert");
const ROOT = path.join(__dirname, ".."), PY = process.env.PY || "python3", SHOT = process.env.SHOTS || "";
const dir = fs.mkdtempSync(path.join(os.tmpdir(), "shotdesk-")), tell = (x) => fs.writeFileSync(path.join(dir, "say.json"), JSON.stringify(x));
let host = null, url = "", door = "home-a.test";
process.on("exit", () => host && host.exitCode === null && host.kill());      /* 測試自己中途死掉，也不要把假主機留在背景 */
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
const stop = async () => { const gone = new Promise((ok) => host.on("exit", ok)); await api("POST", "/api/quit", {}).catch(() => {}); assert.equal(await gone, 0, "主機要自己收乾淨"); };      /* 主機收工的時候，回話不一定來得及送完 */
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
  if (f.constructor.name !== "AsyncFunction") return p.waitForFunction(f, a, { timeout: t, polling: 100 }).catch((e) => { throw new Error(`等不到：${String(f).slice(0, 300)}（${JSON.stringify(a)}）\n${e.message}`); });
  for (const end = Date.now() + t; ; await p.waitForTimeout(100)) { if (await p.evaluate(f, a)) return; if (Date.now() > end) throw new Error("等不到：" + String(f).slice(0, 300)); }
};
const sent = async (p, id = "F001") => { await app(p, () => SD.flush()); await until(p, async (x) => { const d = await SD.box.get("doc", x); return d && !d.dirty; }, id); };
const pull = (p) => app(p, () => SD.home.pull());
const cuts = (p) => app(p, () => SD.app.film.scenes[0].cuts.map((c, i) => c.id + ":" + SD.stateOf(SD.app.film.scenes[0], i).key).join(" "));
const shot = (p, name) => SHOT && p.screenshot({ path: path.join(SHOT, name + ".png") });

step("第一次打開：連得上，看到的是示範片；在家裡那台直接開也可以", async (p) => {
  const q = await p.context().newPage(); await q.goto(url); await until(q, () => SD.app.ready && SD.app.home.state === "on");
  await p.context().grantPermissions(["clipboard-read", "clipboard-write"]); await q.click('.topbar button[title="示範片"]'); await q.click("dialog >> text=複製鑰匙"); await until(q, () => /複製好了/.test((document.querySelector(".toast") || {}).innerText)); assert.equal(await app(q, () => navigator.clipboard.readText()), new URL(url).searchParams.get("k")); await q.close();
  await until(p, () => SD.app.home.state === "on"); assert.equal(await app(p, () => SD.app.film.id), "F000");
});
step("開新片、請副導寫劇本，寫好先給你看，不會自己蓋掉", async (p) => {
  await p.click('.topbar button[title="換片、開新片、匯出"]'); await p.fill('dialog input[aria-label="片名"]', "水管"); await p.click("dialog >> text=開始"); await until(p, () => SD.app.film.title === "水管");
  await app(p, () => { SD.editLib("加人", (l) => { l.people.push({ id: "ACT01", name: "女主播", sex: "F", age: 30, height: 163, hair: "long", build: {}, marks: "", note: "", img: {}, outfits: [], voice: {}, local: false }); }); });
  await p.fill(".idea textarea", "主播播到一半發現稿子拿反了"); await p.click("text=交給副導");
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
  await nav(p, "挑首尾幀"); await app(p, () => SD.go({ cut: "C010", which: "first" })); await p.locator("text=出正式的").first().click();
  await until(p, () => document.querySelectorAll(".tray button").length === 4); await shot(p, "3-靜圖出好"); await p.locator(".tray button").first().click(); await until(p, () => SD.app.film.scenes[0].cuts[0].first);
  assert(await app(p, () => [...SD.app.media.values()].some((m) => m.kind === "layout" && m.sent)), "灰模站位圖要跟著送回家");
  assert.deepEqual(await app(p, () => { const l = [...SD.app.media.values()], g = l.find((m) => m.kind === "layout" && m.sent && /_C010_/.test(m.id)).seen; return l.filter((m) => /_C010_S\d+$/.test(m.id)).map((m) => g.some((r) => r.m > 0) && JSON.stringify(m.seen) === JSON.stringify(g)); }), [true, true, true, true], "誰站哪裡，從站位圖一路帶到機器出的靜圖");
  const [box] = await Promise.all([p.waitForEvent("filechooser"), p.locator('.duo > div >> nth=1 >> button[title="傳一張圖"]').click()]); await app(p, () => SD.go({ cut: "C020" })); await box.setFiles({ name: "last.png", mimeType: "image/png", buffer: png(480, 864, 150) });
  await until(p, () => SD.app.film.scenes[0].cuts[0].last); assert(!(await app(p, () => SD.app.film.scenes[0].cuts[1].last)), "中途換了 cut，圖還是要放回原本那個"); await app(p, () => SD.go({ cut: "C010" }));
  /* 只看構圖：同一張站位圖，走另一格選的那顆，回來標「構圖」、不比臉 */
  await app(p, () => SD.go({ cut: "C020", which: "last" })); await p.locator('.duo > div >> nth=1 >> button:text-is("看構圖")').click(); const four = () => [...SD.app.media.values()].filter((m) => m.rough && /_C020_S\d+$/.test(m.id)); await until(p, new Function("return (" + four + ")().length === 4"));
  assert.equal(await p.locator(".tray button >> text=構圖").count(), 4); assert.deepEqual(await app(p, new Function("return (" + four + ")().map((m) => [!!m.model, m.face || null])")), Array(4).fill([true, null])); await shot(p, "3-看構圖"); await app(p, () => SD.go({ cut: "C010" }));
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
  await app(p, (id) => { SD.judge(id, "fail", ["lips"]); SD.noteTake(id, "嘴巴慢半拍"); return SD.flush(); }, ids[0]); await app(p, (id) => SD.judge(id, "pass"), ids[1]); await until(p, () => !SD.app.out.length);
  const r = await api("GET", "/api/sync?film=F001"), t = Object.fromEntries(r.takes.map((x) => [x.id, x])); assert.deepEqual([t[ids[0]].verdict, t[ids[0]].why, t[ids[0]].note, t[ids[1]].verdict], ["fail", ["lips"], "嘴巴慢半拍", "pass"]);
});
step("輸出整支片：接好會出現在清單，點開能播、能存", async (p) => {
  await app(p, () => SD.go({ tab3: "join" })); await p.click("text=接整支片"); await until(p, () => document.querySelectorAll(".out tbody tr").length === 1); await shot(p, "7-接好");
  const n = await app(p, () => SD.app.film.scenes[0].cuts.length); assert.match(await p.innerText(".out tbody tr"), new RegExp(`${n - 1} 個 cut 還沒通過`)); await p.click(".out tbody tr"); await until(p, () => { const v = document.querySelector("dialog video"); return v && v.readyState >= 2 && v.duration > 3; }); await shot(p, "8-看成品");
  const [d] = await Promise.all([p.waitForEvent("download"), p.click("dialog >> text=存到這台裝置")]), size = fs.statSync(await d.path()).size; assert.equal(d.suggestedFilename(), "水管 X01.mp4"); assert(size > 2000); await p.click("dialog >> text=關掉");
  /* iPhone 不能用下載：整支拿到手上，再按一次交給「分享」 */
  const q = await p.context().browser().newContext({ ...devices["iPhone 13"] }).then((c) => c.newPage()); await q.addInitScript(() => { window.shared = []; Object.defineProperty(navigator, "canShare", { value: () => true }); Object.defineProperty(navigator, "share", { value: async (x) => { const f = x.files[0]; shared.push([f.name, f.type, f.size, navigator.userActivation.isActive]); } }); });
  await q.goto(p.url()); await until(q, () => SD.app.ready && SD.app.home.state === "on"); await until(q, async () => !!(await SD.box.get("doc", "F001"))); await app(q, () => SD.open("F001")); await nav(q, "挑片"); await until(q, () => SD.app.film.id === "F001" && SD.mediaOf("F001", "film").length === 1); await app(q, () => SD.go({ tab3: "join" }));
  await q.click(".out tbody tr"); await q.click("dialog >> text=存到這台裝置"); await until(q, () => /準備好了[^]*儲存影片/.test((document.querySelector("dialog") || {}).innerText)); await shot(q, "8-存到手機"); await q.click("dialog button >> text=存起來"); await until(q, () => !SD.app.dialog); assert.deepEqual(await app(q, () => shared), [["水管 X01.mp4", "video/mp4", size, true]]); await q.context().close();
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
step("連著改很快：存回家的那一瞬間又改了一筆，不會自己跟自己打架", async (p) => {
  await app(p, () => SD.open("F001")); await sent(p);
  await app(p, () => { const own = SD.box.change; let n = 0; SD.box.change = async (s, k, f) => { const v = await own(s, k, f); if (s === "doc" && k === "F001" && v && n < 3) { n++; SD.edit("搶在中間", (x) => { x.look.note = "手機夜拍 " + n; }); await SD.flush(); } if (n === 3) SD.box.change = own; return v; }; SD.edit("改一筆", (x) => { x.look.note = "開始"; }); });
  await until(p, async () => { const d = await SD.box.get("doc", "F001"); return !!SD.app.dialog || (!d.dirty && d.doc.look.note === "手機夜拍 3"); }); assert(!(await app(p, () => !!SD.app.dialog)), "明明只有這台在改，卻問要留哪一份");
  assert.equal((await api("GET", "/api/sync?film=F001")).docs.find((d) => d.id === "F001").doc.look.note, "手機夜拍 3");
});
step("正在送回家的時候換了場景、馬上交給副導：新的場景先到，工作單才到", async (p) => {
  await app(p, () => SD.open("F001")); await sent(p); const went = [], look = (r) => { const d = r.postDataJSON && r.method() !== "GET" ? r.postDataJSON() : null; if (!d) return; if (/\/api\/doc\/F001/.test(r.url())) went.push(d.doc.scenes[0].place); else if (/\/api\/op/.test(r.url()) && d.op === "job" && d.job.kind === "write") went.push("交給副導"); };
  p.on("request", look);
  /* 送到一半（已經讀好這台的舊版本，還沒送出去）才換場景、按下去 */
  await app(p, () => { const own = SD.box.all; SD.box.all = async (s) => { const v = await own(s); if (s === "doc") { SD.box.all = own; SD.edit("換場景", (f) => { f.scenes[0].place = "SET11"; }); SD.addJob("write", { scene: "SC01", idea: "老師在上課", ...SD.seesOf(SD.app.film.scenes[0]) }); await new Promise((ok) => setTimeout(ok, 300)); } return v; }; SD.edit("先改別的", (f) => { f.look.note = "先改別的"; }); });
  await until(p, () => SD.app.jobs.some((j) => j.kind === "write" && j.state === "done")); p.off("request", look); assert.deepEqual(went, ["SET01", "SET11", "交給副導"]);
  await app(p, () => { for (const j of SD.app.jobs.filter((x) => x.kind === "write")) SD.dropJob(j.id); SD.edit("收尾", (f) => { f.scenes[0].place = "SET01"; }); }); await sent(p);
});
/* 下面這項把「讀這台存的資料」故意放慢，讓別的事有機會插進來。平常只差幾毫秒，偶爾才會碰到，所以要逼它發生 */
const slow = (p, key, ms) => app(p, ([key, ms]) => { const own = SD.box.get; SD.box.get = async (s, k) => { const v = await own(s, k); if (s === "doc" && k === key) await new Promise((ok) => setTimeout(ok, ms)); return v; }; SD.fast = () => { SD.box.get = own; }; }, [key, ms]);
step("正在存回家、別台剛好送來新的，這時候重新打開片子：號碼不會配錯，別台改的不會被蓋掉", async (p, two) => {
  const q = await two(); await app(p, () => SD.open("F001")); await sent(p); await slow(p, "library", 700);
  /* 一、剛改完就重新打開 */
  await app(p, async () => { SD.edit("改一筆", (x) => { x.look.note = "剛改完"; }); await SD.flush(); await SD.open("F001"); SD.fast(); SD.edit("再改", (x) => { x.look.note = "重開之後"; }); });
  await until(p, async () => { const d = await SD.box.get("doc", "F001"); return !!SD.app.dialog || (!d.dirty && d.doc.look.note === "重開之後"); }); assert(!(await app(p, () => !!SD.app.dialog)), "只有這台在改，卻問要留哪一份");
  /* 二、重新打開到一半，別台的新版本進來了 */
  await pull(q); await until(q, async () => { const d = await SD.box.get("doc", "F001"); return !!d && d.doc.look.note === "重開之後"; }); await app(q, () => SD.open("F001")); await app(q, () => SD.edit("別台改", (x) => { x.scenes[0].title = "別台取的名字"; })); await sent(q);
  await slow(p, "library", 700); await app(p, async () => { const a = SD.open("F001"); await new Promise((ok) => setTimeout(ok, 100)); await Promise.all([a, SD.home.pull()]); SD.fast(); }); await until(p, () => SD.app.film.scenes[0].title === "別台取的名字"); await app(p, () => { SD.edit("這台改", (x) => { x.look.note = "這台後來改的"; }); });
  await until(p, async () => { const d = await SD.box.get("doc", "F001"); return !!SD.app.dialog || (!d.dirty && d.doc.look.note === "這台後來改的"); });
  const d = (await api("GET", "/api/sync?film=F001")).docs.find((x) => x.id === "F001").doc; assert.deepEqual([d.scenes[0].title, d.look.note, await app(p, () => !!SD.app.dialog)], ["別台取的名字", "這台後來改的", false]);
  /* 三、打字打到一半（還沒存）就重新打開同一支 */
  await app(p, async () => { SD.edit("打字", (x) => { x.look.note = "打到一半"; }, "note"); await SD.open("F001"); }); assert.equal(await app(p, () => SD.app.film.look.note), "打到一半");
  await app(p, () => SD.edit("收尾", (x) => { x.scenes[0].title = ""; })); await sent(p);
  /* 四、別台的新版本剛寫進這台，下一瞬間你連改兩筆：三筆都要在，也不用問 */
  const home = async () => { const x = (await api("GET", "/api/sync?film=F001")).docs.find((y) => y.id === "F001").doc; return [x.scenes[0].title, x.look.note, x.scenes[0].script.split("\n").pop()]; }, script = await app(p, () => SD.app.film.scenes[0].script), same = () => until(q, async () => { await SD.home.pull(); return SD.app.film.scenes[0].title === "" && !SD.app.dialog; });
  await same(); await app(p, () => { const own = SD.box.change; SD.box.change = async (s, k, f) => { const v = await own(s, k, f); if (s === "doc" && k === "F001" && v) { SD.box.change = own; SD.edit("第一筆", (x) => { x.scenes[0].script += "\n第一筆"; }); setTimeout(() => SD.edit("第二筆", (x) => { x.look.note = "第二筆"; }), 30); } return v; }; });
  await app(q, () => SD.edit("別台改", (x) => { x.scenes[0].title = "別台又取名"; })); await sent(q); await pull(p); await until(p, async () => { const x = await SD.box.get("doc", "F001"); return !!SD.app.dialog || (!x.dirty && x.doc.look.note === "第二筆"); });
  assert.deepEqual([...(await home()), await app(p, () => !!SD.app.dialog)], ["別台又取名", "第二筆", "第一筆", false]);
  /* 五、正要寫進去的那一瞬間你改了一筆：手上那筆不能被換掉，問你要留哪一份，另一份收著 */
  await app(p, (t) => SD.edit("收尾", (x) => { x.scenes[0].title = ""; x.scenes[0].script = t; }), script); await sent(p); await same(); await app(p, () => { const own = SD.box.change; SD.box.change = (s, k, f) => { const v = own(s, k, f); if (s === "doc" && k === "F001") { SD.box.change = own; SD.edit("搶先一步", (x) => { x.look.note = "搶先一步"; }); } return v; }; });
  await app(q, () => SD.edit("別台改", (x) => { x.scenes[0].title = "別台的"; })); await sent(q); await pull(p); await until(p, () => /有兩個版本/.test(document.body.innerText)); assert.equal(await app(p, () => SD.app.film.look.note), "搶先一步");
  await p.click("dialog >> text=用這台的"); await sent(p); assert.deepEqual((await home()).slice(0, 2), ["", "搶先一步"]); assert.equal(await app(p, async () => (await SD.box.all("kv")).filter((x) => x && x.doc && x.doc.scenes && x.doc.scenes[0].title === "別台的").length), 1); await same();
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
step("備註打到一半，別台寫的剛好送回來：兩邊的字都在；斷線那台寫的備註晚到，判定不會被洗掉", async (p, two) => {
  const id = await app(p, () => SD.app.takes.find((t) => t.cut === "C010").id); await app(p, (x) => { SD.noteTake(x, "打到一"); SD.noteTake(x, "打到一半"); }, id);
  await api("POST", "/api/op", { key: "k" + Date.now(), op: "note", take: id, note: "別台寫的", was: "" }); await app(p, () => { SD.home.seq = {}; }); await pull(p);
  const note = (x) => app(x, (y) => SD.app.takes.find((t) => t.id === y).note, id), home = async () => { const t = (await api("GET", "/api/sync?film=F001")).takes.find((y) => y.id === id); return [t.verdict, t.note]; }; assert.match(await note(p), /打到一半$/); await until(p, () => !SD.app.out.length); assert.equal((await home())[1], "打到一半\n別台寫的");      /* 原本那句是你改掉的，別台那句留著 */
  const q = await two(); await until(p, (x) => /\n別台寫的$/.test(SD.app.takes.find((t) => t.id === x).note), id); await app(q, () => SD.open("F001")); await until(q, (x) => /^打到一半/.test((SD.app.takes.find((t) => t.id === x) || {}).note), id);
  await q.context().setOffline(true); await app(q, (x) => { SD.noteTake(x, "手機斷線寫的"); return SD.flush(); }, id); await app(p, (x) => SD.judge(x, "pass"), id); await until(p, () => !SD.app.out.length);
  await q.context().setOffline(false); await until(q, async () => { await SD.home.pull(); return SD.app.home.state === "on" && !SD.app.out.length; }); assert.deepEqual(await home(), ["pass", "手機斷線寫的"]); await until(q, (x) => SD.app.takes.find((t) => t.id === x).verdict === "pass", id);
});
step("家裡不收的檔案會講出來，後面的照送", async (p) => {
  const id = await app(p, async () => { await SD.putMedia({ id: "F001_SC01_C010_Ubad0", kind: "still", name: "怪檔.tiff" }, new Blob(["x"], { type: "image/tiff" })); return SD.putMedia({ id: "F001_SC01_C010_Ugood", kind: "still", name: "好檔.png" }, new Blob(["x"], { type: "image/png" })); });
  await until(p, (x) => SD.app.media.get(x).sent, id); assert(await app(p, () => { const m = SD.app.media.get("F001_SC01_C010_Ubad0"); return !m.sent && !!m.refused; }));
  await p.click('.topbar button[title="已連上"]'); await until(p, () => /有 1 個檔案家裡不收[^]*怪檔/.test((document.querySelector("dialog") || {}).innerText)); assert.match(await p.innerText("dialog"), /上次備份 \d+\/\d+/); await shot(p, "11-家裡的電腦"); await p.click('dialog >> button:text-is("關掉")'); await until(p, () => !document.querySelector("dialog"));
});
step("鑰匙不對：講清楚，不會把東西弄丟", async (p) => {
  const k = await app(p, () => { const a = localStorage.getItem("shotdesk.key"); localStorage.setItem("shotdesk.key", "wrong-key-000"); return a; }); await pull(p); await until(p, () => SD.app.home.state === "key"); assert.equal(await app(p, () => SD.app.film.title), "斷線改的");
  await app(p, (a) => localStorage.setItem("shotdesk.key", a), k); await pull(p); await until(p, () => SD.app.home.state === "on");
});
step("晚上自己開跑：第 1 輪用快速預覽版；機器出錯會講是哪支、為什麼", async (p) => {
  const quick = async (name) => { await app(p, () => SD.go({ board: "setup", adv: true })); await p.locator(".opt", { has: p.locator('.k:text-is("第 1 輪先用快速預覽")') }).locator(`button:text-is("${name}")`).click(); };
  await until(p, () => SD.app.home.fast.includes("flash")); await quick("HyperFlow"); await nav(p, "佇列"); await until(p, () => /第 1 輪先用快速預覽（HyperFlow）/.test((document.querySelector(".side") || {}).innerText)); await until(p, () => !SD.app.nightNew); assert.equal((await api("GET", "/api/sync?film=F001")).night.fast, true);
  await app(p, () => { for (const t of SD.app.takes) if (["C010", "C020"].includes(t.cut)) SD.judge(t.id, "fail", ["hand"]); SD.edit("改一個動作", (f) => { const c = f.scenes[0].cuts; c[0].act = "會退件的動作"; c[1].act = "換一個動作"; }); }); await sent(p); await until(p, () => !SD.app.out.length);
  tell({ at: "02:00", away: 60, bad: "會退件" }); await until(p, () => !SD.app.home.run && /拍了/.test(SD.app.home.info || "") && SD.app.takes.some((t) => t.state === "error"), null, 90000); tell({ at: "14:00" });
  await nav(p, "佇列"); await until(p, () => /引擎不收/.test(document.body.innerText)); await shot(p, "11-出錯"); assert.match(await app(p, () => SD.app.home.info), /拍了 \d 支，1 支機器出錯/);
  /* 預覽那支認得出來，後面幾輪是正常版 */
  const mine = await app(p, () => SD.app.takes.filter((t) => t.cut === "C020" && t.state === "done").slice(-2).map((t) => [t.id, t.fast || ""])); assert.deepEqual(mine.map((x) => x[1]), ["flash", ""], JSON.stringify(mine));
  await app(p, () => SD.go({ board: "pick", scene: "SC01", cut: "C020", take: "", tab3: "cmp" })); await until(p, () => [...document.querySelectorAll(".takes .lab")].some((x) => /，預覽$/.test(x.textContent))); await shot(p, "11-預覽");
  await quick("不用"); await until(p, () => !SD.app.nightNew); assert.equal((await api("GET", "/api/sync?film=F001")).night.fast, false);
});
step("進階設定：兩台各改一項，兩項都留著；今晚先關掉，之後改支數不會又開回來；換模型寫進家裡的設定檔，抓的時候看得到", async (p, two) => {
  const q = await two(), night = async () => { const n = (await api("GET", "/api/sync?film=F001")).night; return [n.on, n.takes, n.steps]; }; await pull(q); await until(q, () => SD.app.home.state === "on"); await q.context().setOffline(true);
  await app(q, () => SD.setNight({ steps: 24 })); await app(p, () => SD.setNight({ on: false })); await until(p, () => !SD.app.nightNew); await app(p, () => SD.setNight({ takes: 3 })); await until(p, () => !SD.app.nightNew); assert.deepEqual(await night(), [false, 3, 20]);
  await q.context().setOffline(false); await pull(q); await until(q, () => !SD.app.nightNew && SD.app.night.takes === 3 && SD.app.night.on === false); assert.deepEqual(await night(), [false, 3, 24], "手機只送它改的那一項"); await pull(p); await until(p, () => SD.app.night.steps === 24);
  await app(p, () => SD.go({ board: "setup", adv: true })); await until(p, () => SD.app.models && SD.app.models.home); const row = p.locator(".opt", { has: p.locator('.k:text-is("影片的文字讀取器")') }); assert.match(await row.innerText(), /抓好了/); await shot(p, "11-進階設定");
  await row.locator("select").selectOption("enc8"); await until(p, () => /還沒抓，27\.1 GB/.test((document.querySelector(".opts") || {}).innerText)); assert.equal(JSON.parse(fs.readFileSync(path.join(dir, "config.json"), "utf8")).models.encoder, "enc8"); assert.equal(await p.locator('.opts button:has-text("現在抓，還差 27.1 GB")').count(), 1);
  await row.locator("select").selectOption("+"); await row.locator('input[aria-label="要用哪一顆"]').fill("沒有這個檔.safetensors"); await row.locator("text=用這個").click(); await until(p, () => /資料夾裡沒有 沒有這個檔\.safetensors/.test(document.querySelector(".opts").innerText)); await row.locator("text=/^不要$/").click(); await row.locator("select").selectOption("enc4"); await until(p, () => !/還沒抓，27/.test(document.querySelector(".opts").innerText));
  await p.click("text=恢復原本的"); await app(p, () => SD.setNight({ on: true })); await until(p, () => !SD.app.nightNew); assert.deepEqual(await night(), [true, 2, 20]); assert.equal(await app(p, () => SD.app.night.auto), false, "只恢復拍片這一組，「每一步都等我按」不能跟著被改掉"); await app(p, () => SD.go({ adv: false })); await pull(q); await until(q, () => SD.app.night.on && SD.app.night.takes === 2);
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
  await nav(q, "寫戲"); await q.click("text=照劇本排時間"); await until(q, () => SD.app.film.scenes[0].cuts.length === 1); await until(q, () => SD.app.jobs.filter((j) => j.kind === "voice").length === 1 && /還有 1 句，等電腦接上再配音/.test((document.querySelector(".bar") || {}).innerText || ""));      /* 這台還沒接過電腦，照預設一路做：單子先排著 */
  await app(q, async (b) => { const x = await SD.addPicture("F001_SC01_C010", new File([Uint8Array.from(atob(b), (c) => c.charCodeAt(0))], "a.png", { type: "image/png" })); SD.edit("放圖", (f) => { f.scenes[0].cuts[0].first = x; }); }, picture);
  await q.click('.topbar button[title="換片、開新片、匯出"]'); await q.click("dialog >> text=開驗證片"); await until(q, () => /五層，一層一層試/.test((document.querySelector("dialog") || {}).innerText)); await q.click("dialog >> text=開始"); await until(q, () => SD.app.film.ladder);
  assert.deepEqual(await app(q, () => [SD.app.film.id, SD.app.film.ladder.cast.lead, SD.app.film.ladder.cast.tall]), ["F002", "ACT01", "ACT02"]); await app(q, () => SD.open("F001"));
  /* 電腦裝好了，重開原本寫的那一頁：家裡的網址自己找到，只差鑰匙 */
  door = at; await q.reload(); await until(q, () => SD.app.ready && SD.app.film.title === "平板先寫的"); await q.click('.topbar button[title="只存在這台"]'); assert.match(await q.innerText("dialog"), /還差一把鑰匙/); assert.equal(await q.inputValue('dialog input[placeholder="https://…"]'), `http://${door}:${new URL(url).port}`); await q.fill('dialog input[placeholder="安裝完電腦上會顯示一串"]', new URL(url).searchParams.get("k")); await shot(q, "13-第一次接上"); await q.click("dialog button >> text=/^連線$/");
  await until(q, async () => { const d = (await SD.box.all("doc")).filter((x) => /^F\d|^library$/.test(x.id) && x.id !== "F000"); return SD.app.home.state === "on" && d.length === 5 && d.every((x) => !x.dirty && x.rev) && !SD.app.out.length && !SD.app.dialog; });
  const mine = await app(q, () => ({ id: SD.app.film.id, title: SD.app.film.title, who: SD.app.film.scenes[0].lines.map((l) => l.who), first: SD.app.film.scenes[0].cuts[0].first, people: SD.app.lib.people.map((x) => x.id + x.name).sort(), wang: SD.app.lib.people.find((x) => x.name === "老王").img.face_front }));
  assert.deepEqual([mine.id, mine.title, mine.who, mine.people], ["F003", "平板先寫的", ["ACT03"], ["ACT01女主播", "ACT02阿明", "ACT03老王", "ACT99頂替高個子"]]); assert.match(mine.first, /^F003_SC01_C010_U/); assert.match(mine.wang, /^ACT03_U/);
  await until(q, () => [...SD.app.media.values()].filter((m) => !m.demo && !m.id.startsWith("F000")).every((m) => m.sent)); for (const id of [mine.first, mine.wang]) { const r = await fetch(new URL(`/media/${id}${new URL(url).search}`, url)); assert.equal(r.status, 200); assert.equal((await r.arrayBuffer()).byteLength, png(480, 864, 90).length); }
  const all = await api("GET", "/api/sync?film="), doc = Object.fromEntries(all.docs.map((d) => [d.id, d.doc])); assert.deepEqual([doc.F001.title, doc.F002.title, doc.F003.title, doc.F004.ladder.cast.lead, doc.F004.ladder.cast.tall], ["斷線改的", "驗證片", "平板先寫的", "ACT03", "ACT02"]);
  await until(q, () => /做好了：1 個 cut/.test((document.querySelector(".bar") || {}).innerText || "")); await shot(q, "14-合起來了");      /* 重開過、片子也從 F001 換成 F003，一路做的那條還接得上：只請它唸一次，放的是這支片的聲音，挑好的圖還在 */
  assert.deepEqual(await app(q, () => { const s = SD.app.film.scenes[0]; return [/^F003_SC01_L010_V/.test(s.lines[0].audio), s.cuts[0].first, [...SD.app.media.values()].filter((m) => m.kind === "voice" && m.id.startsWith("F003_")).length, SD.app.jobs.filter((j) => j.kind === "voice").length]; }), [true, mine.first, 2, 0]);
  await until(p, async () => { const d = await SD.box.get("doc", "F003"); return d && d.doc.scenes[0].lines[0].audio; });      /* 下一題電腦這頁要拿掉它：先收到最新的，不然家裡會說「別台又改過，先留著」 */ await until(p, () => SD.app.films.length === 4 && SD.app.lib.people.length === 4);
});
step("別台拿掉的片，這台也會不見；這台還有沒送回家的改動，就留著", async (p, two, more) => {
  const q = await more("iPad Mini"); await app(q, () => SD.open("F004")); await until(q, () => SD.app.film.id === "F004"); await q.context().setOffline(true); await app(q, () => SD.edit("改片名", (f) => { f.title = "平板的驗證片"; })); await app(q, () => SD.open("F003"));
  for (const name of ["平板先寫的", "驗證片"]) { await p.click('.topbar button[title="換片、開新片、匯出"]'); const row = name === "驗證片" ? "li:has-text('第 4 支')" : "li:has-text('第 3 支')"; await p.click(`dialog ${row} button[title="拿掉這支片"]`); await p.click("dialog >> text=/^拿掉$/"); }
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
  await nav(p, "聽聲音"); await app(p, () => { const s = SD.app.film.scenes[0], l = s.lines.find((x) => x.kind === "say" && x.who === "ACT01"); SD.go({ scene: s.id, line: l.id }); }); await sent(p); await app(p, () => { const s = SD.scene(); SD.addJob("voice", { scene: s.id, line: s.lines.find((x) => x.kind === "say" && x.who === "ACT01").id }); });
  for (const end = Date.now() + 20000; !fs.existsSync(path.join(dir, "heard.json")); await p.waitForTimeout(100)) assert(Date.now() < end, "機器沒有用到錄音");
  await p.waitForTimeout(300); const heard = JSON.parse(fs.readFileSync(path.join(dir, "heard.json"), "utf8")); assert.deepEqual([heard.key, heard.text], [id, "嗶嗶嗶，這是錄音裡真的講的字。"]); assert(Math.abs(heard.sec - sec) < 0.3 && heard.peak > 0.05, JSON.stringify([heard, sec]));
  await p.click("text=自己演一次"); await until(p, () => SD.sound.recording && SD.sound.recSec() > 1.5); await p.locator("button", { hasText: "停止" }).first().click(); await until(p, () => SD.scene().lines.find((x) => x.id === SD.app.ui.line).src === "rec");
  const l = await app(p, () => { const x = SD.scene().lines.find((y) => y.id === SD.app.ui.line); return [x.audio, x.dur, SD.app.media.get(x.audio).dur]; }); assert.match(l[0], /_R/); assert(Math.abs(l[1] - l[2]) < 0.02); await sent(p); await shot(p, "18-自己演的");
  await p.locator("button", { hasText: "把你演的換成「女主播」的聲音" }).click(); const like = () => app(p, () => { const m = [...SD.app.media.values()].find((x) => x.by === "alike"); return m && [m.off, m.of, m.dur]; }); await until(p, () => [...SD.app.media.values()].some((m) => m.by === "alike"));
  const made = await like(); assert.deepEqual(made.slice(0, 2), ["觀安", l[0]]); assert(Math.abs(made[2] - l[2]) < 0.1, "換完長度要一樣：" + made); await until(p, () => /照你演的[^]*「觀、安」可能唸錯/.test(document.querySelector(".insp").innerText)); await shot(p, "18-換成她的聲音");
});
step("沒錄音的角色：請機器編 3 個聲音，先聽再挑；別台看得到，之後的台詞照挑的那個學", async (p, two) => {
  const q = await two(), who = (x) => app(x, () => SD.app.lib.people.find((y) => y.id === "ACT02").voice || {}), li = (n) => p.locator(".voices li", { hasText: `第 ${n} 個` }), age = (n) => app(p, (v) => SD.editLib("年齡", (l) => { l.people.find((x) => x.id === "ACT02").age = v; }), n);
  await app(p, () => SD.open("F001")); await nav(p, "選角"); await app(p, () => { if (!SD.app.lib.people.some((x) => x.id === "ACT02")) SD.editLib("加人", (l) => { l.people.push({ id: "ACT02", name: "阿明", sex: "M", age: 40, height: 185, build: {}, img: {}, outfits: [], voice: {} }); }); SD.go({ tab: "people", person: "ACT02" }); }); assert.deepEqual(await who(p), {});
  await age(0); await p.click("text=請機器編 3 個來聽"); await until(p, () => /先填年齡/.test((SD.app.toast || {}).text)); await age(62); await sent(p, "library"); await p.click("text=請機器編 3 個來聽"); await p.waitForSelector("button:has-text('編聲音中')");
  await until(p, () => SD.mediaOf("ACT02", "voice").filter((m) => /_M\d+$/.test(m.id)).length === 3); await p.waitForSelector("text=再編 3 個"); assert.match(await li(1).innerText(), /現在用這個/);
  assert.deepEqual((await p.locator(".voices .what span").allInnerTexts()).map((t) => t.split("、").pop()), ["穩", "咬字清楚", "軟"]); await p.locator("label.field", { hasText: "想要怎樣的聲音" }).locator("input").fill("低一點，有點沙啞"); await p.click("text=再編 3 個"); await until(p, () => SD.mediaOf("ACT02", "voice").filter((m) => /講法[12]$/.test(m.tone)).length === 3);      /* 副導把那一句拆成幾種，一個候選照一種 */ await li(2).scrollIntoViewIfNeeded(); await shot(p, "40-編的聲音");
  await li(2).locator('button[title="聽"]').click(); await until(p, () => SD.sound.solo === "ACT02_M02"); await app(p, () => SD.sound.stop()); await li(2).locator("text=用這個").click(); await until(p, () => SD.app.lib.people.find((y) => y.id === "ACT02").voice.chat === "ACT02_M02"); await li(2).locator("text=現在用這個").waitFor(); assert.equal(await p.locator(".voices li >> text=現在用這個").count(), 1); await sent(p, "library");
  await app(q, () => SD.open("F001")); await until(q, () => ((SD.app.lib.people.find((y) => y.id === "ACT02") || {}).voice || {}).chat === "ACT02_M02" && SD.app.media.has("ACT02_M02"));
  const was = await app(p, () => { const l = SD.app.film.scenes[0].lines.find((x) => x.kind === "say"); return [l.id, l.who, l.name]; }), speak = (w, how = "") => app(p, ([id, a, b, how]) => SD.edit("換人講", (f) => { const l = Object.assign(f.scenes[0].lines.find((x) => x.id === id), { who: a, name: b }); if (how) l.mood = how; else delete l.mood; }), [...w, how]); await speak([was[0], "ACT02", ""], "快哭出來");      /* 語氣也自己寫：主機要先翻好再交給配音 */ await sent(p); await app(p, (id) => { SD.addJob("voice", { scene: SD.app.film.scenes[0].id, line: id }); }, was[0]);
  const heard = () => { try { return JSON.parse(fs.readFileSync(path.join(dir, "heard.json"), "utf8")).key; } catch (e) { return ""; } }; for (const end = Date.now() + 20000; heard() !== "ACT02_M02"; await p.waitForTimeout(100)) assert(Date.now() < end, "沒有照挑的那個聲音學：" + heard());
  await p.waitForTimeout(300); assert.equal(JSON.parse(fs.readFileSync(path.join(dir, "heard.json"), "utf8")).mood, "EN(快哭出來)"); await until(p, () => [...SD.app.media.values()].some((m) => m.mood === "快哭出來" && /_V\d+$/.test(m.id)));      /* 唸好的那段記得是用什麼語氣唸的。這句他自己演過，機器唸的只當候選，不會蓋掉 */
  await until(p, () => !SD.app.jobs.some((j) => j.kind === "voice")); await speak(was); await sent(p);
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
  await until(p, () => SD.app.home.state === "on" && !SD.app.home.run);      /* 上一項那輪收工的時候會備份一次。不等它，備份裡就有下面改的片名 */
  const q = await two(); await until(q, () => SD.app.home.state === "on"); await app(p, () => SD.open("F001")); await app(p, () => SD.edit("改片名", (f) => { f.title = "備份之後改的"; })); await sent(p); await pull(q);
  await app(p, () => SD.newFilm("備份之後開的")); const id = await app(p, () => SD.app.film.id), pic = await app(p, async ([b, own]) => { const x = await SD.addPicture(own, new File([Uint8Array.from(atob(b), (c) => c.charCodeAt(0))], "a.png", { type: "image/png" })); SD.edit("放臉", (f) => { f.look.pic = x; }); return x; }, [png(480, 864, 77).toString("base64"), id + "_SC01_C010"]);
  await sent(p, id); await until(p, (x) => SD.app.media.get(x).sent, pic); await until(q, async () => (await SD.box.get("doc", "F001")).doc.title === "備份之後改的"); await until(q, async ([k, x]) => ((await SD.box.get("doc", k)) || { doc: { look: {} } }).doc.look.pic === x, [id, pic]);      /* 新開的那支也要拿到最後一版。只拿到前一版的話，救回之後兩邊真的不一樣，會問你，後面幾步就卡住 */
  await q.context().setOffline(true); await stop();      /* 手機先斷線：它自己每幾秒會問一次家裡，搶在這台回答之前問到舊的那份，也會跳出來問你 */
  const r = require("child_process").spawnSync(PY, [path.join(ROOT, "home", "tests", "rehearse.py"), dir, "--restore"], { encoding: "utf8" }); assert.match(r.stdout, /救回 \d{8} 的備份/); await start();
  const old = (await api("GET", "/api/sync?film=F001")).docs; assert.notEqual(old.find((d) => d.id === "F001").doc.title, "備份之後改的"); assert(!old.some((d) => d.id === id));
  await pull(p); await until(p, () => /有兩個版本[^]*家裡的資料換過一份/.test((document.querySelector("dialog") || {}).innerText)); await shot(p, "20-救回來之後"); await p.click("dialog >> text=用這台的");
  await until(p, async (x) => { const d = await SD.box.all("doc"); return !SD.app.dialog && SD.app.home.state === "on" && d.filter((y) => /^F(?!000)|^library$/.test(y.id)).every((y) => !y.dirty && y.rev > 0) && (await SD.box.get("media", x)).sent; }, pic);
  const now = (await api("GET", "/api/sync?film=" + id)).docs, name = Object.fromEntries(now.map((d) => [d.id, d.doc.title])); assert.deepEqual([name.F001, name[id]], ["備份之後改的", "備份之後開的"]); assert.equal((await fetch(new URL(`/media/${pic}${new URL(url).search}`, url))).status, 200);
  await q.context().setOffline(false); await pull(q); await until(q, async () => { const d = await SD.box.get("doc", "F001"); return SD.app.home.state === "on" && !d.dirty && d.rev > 0 && d.doc.title === "備份之後改的"; }); assert.equal(await app(q, () => !!SD.app.dialog), false, "兩邊一樣的不用拿來問");
});
step("選角：照頭部錨點和你調的體型在本地重新出，挑一張換上去；別台、別支片都看得到", async (p, two) => {
  const q = await two(); await sent(p); await until(q, async () => !!(await SD.box.get("doc", "F001"))); await app(q, () => SD.open("F001")); await app(p, () => SD.open("F001")); await nav(p, "選角"); await app(p, () => SD.go({ tab: "people", person: "ACT01", view: "" })); await app(q, () => SD.go({ board: "people", tab: "people", person: "ACT01" }));
  const slot = (name) => p.locator("figure", { has: p.locator("figcaption", { hasText: name }) }), who = (x) => app(x, () => { const a = SD.app.lib.people.find((y) => y.id === "ACT01"); return { front: a.img.view_front, side: a.img.view_side, local: !!a.local, wear: a.wear }; });
  await slot("頭部錨點").waitFor(); if (await slot("頭部錨點").locator(".none").count()) { const [f] = await Promise.all([p.waitForEvent("filechooser"), slot("頭部錨點").locator("button.none").click()]); await f.setFiles({ name: "head.png", mimeType: "image/png", buffer: png(600, 800, 170) }); }
  await until(p, () => SD.app.lib.people.find((x) => x.id === "ACT01").img.anchor_head); await slot("全身側面").locator("text=機器出").click(); await until(p, () => /先出全身正面/.test((SD.app.toast || {}).text)); assert.equal(await app(p, () => SD.app.jobs.filter((j) => j.person).length), 0, "還沒挑正面，不能先出側面");
  await app(p, () => SD.editLib("穿著", (l) => { l.people.find((x) => x.id === "ACT01").wear = "灰色帽T、牛仔褲"; })); await p.click("text=照現在的設定出全身"); await until(p, () => document.querySelectorAll(".views .slot").length === 4); await shot(p, "21-選角候選");
  await p.locator(".views .slot").nth(1).click(); await p.waitForSelector("dialog >> text=你設定的體型"); await p.click("dialog >> text=下一張"); await until(p, () => /3 \/ 4/.test(document.querySelector("dialog").innerText)); await shot(p, "22-選角並排"); await p.click("dialog >> text=用這張"); await sent(p, "library");
  const a = await who(p); assert.match(a.front, /^ACT01_S\d+$/); assert(a.local); await until(q, (id) => { const x = SD.app.lib.people.find((y) => y.id === "ACT01"); return x.img.view_front === id && x.local && SD.app.media.has(id); }, a.front);
  await slot("全身側面").locator("text=機器出").click(); await until(p, () => SD.mediaOf("ACT01", "still").filter((m) => m.view === "view_side").length === 4);      /* 側面照剛才挑的那張正面 */
  const m = (await api("GET", "/api/sync?film=F999&since=0")).media.filter((x) => /^ACT01_S/.test(x.id)); assert.deepEqual([m.length, m.filter((x) => x.view === "view_side").length], [8, 4]);
  await app(p, () => SD.open("F000")); assert.equal(await app(p, () => SD.app.jobs.filter((j) => j.person).length), 0); await app(p, () => SD.open("F001"));
});
step("服裝庫：手機加的衣服送得回家；身材定案的人換上去出 4 張，挑好就多一種衣服狀態，名字跟著那一套", async (p) => {
  await app(p, () => SD.go({ board: "people", tab: "wear" })); const [f] = await Promise.all([p.waitForEvent("filechooser"), p.click("text=加衣服")]); await f.setFiles({ name: "米白套裝.png", mimeType: "image/png", buffer: png(300, 720, 190) });
  await until(p, () => (SD.app.lib.wardrobe || []).length === 1); await sent(p, "library"); await until(p, () => SD.app.media.get(SD.app.lib.wardrobe[0].img).sent);
  await app(p, () => SD.go({ tab: "people", person: "ACT01", view: "" })); await p.click('button:text-is("從服裝庫挑")'); await p.locator("dialog .slot").first().click(); await until(p, () => SD.mediaOf("ACT01", "still").filter((m) => m.view === "outfit").length === 4);
  const m = (await api("GET", "/api/sync?film=F999&since=0")).media.filter((x) => x.view === "outfit"); assert.deepEqual([m.length, m[0].label], [4, "米白套裝"]); await until(p, () => document.querySelectorAll(".views .slot").length === 4); await p.locator(".views .slot").first().click(); await p.click("dialog >> text=加進衣服狀態");
  await until(p, () => (SD.app.lib.people.find((x) => x.id === "ACT01").outfits || []).some((o) => o.name === "米白套裝")); await shot(p, "22b-換衣服"); await sent(p, "library");
});
step("自己拍的房間：放空景照片、把灰模拖到照片上，出首尾幀拿那張照片當底", async (p) => {
  const photo = await app(p, async () => { const c = document.createElement("canvas"), g = c.getContext("2d"); c.width = 900; c.height = 1600; g.fillStyle = "#3c78b4"; g.fillRect(0, 0, 900, 1600); return [...new Uint8Array(await (await new Promise((ok) => c.toBlob(ok, "image/png"))).arrayBuffer())]; });
  await app(p, () => SD.newFilm("在房間")); const film = await app(p, () => SD.app.film.id); await nav(p, "選角"); await p.click(".head >> text=場景"); await p.click("text=加場景"); await p.fill('input[aria-label="場景名稱"]', "我的房間");
  const [f] = await Promise.all([p.waitForEvent("filechooser"), p.click("text=加空景照片")]); await f.setFiles({ name: "room.png", mimeType: "image/png", buffer: Buffer.from(photo) }); await until(p, () => (SD.app.lib.places.find((x) => x.name === "我的房間") || { cams: [] }).cams.length === 1); await shot(p, "23-自己的場景");
  await nav(p, "分鏡"); await app(p, () => { SD.edit("一個 cut", (x) => { const s = x.scenes[0]; s.cuts = [SD.newCut("C010", 0, 4, { act: "女主播站著滑手機", who: ["ACT01"] })]; }); SD.go({ cut: "C010", which: "first", sheet: false }); });
  await p.locator(".field", { hasText: "場景（整場）" }).locator("select").selectOption({ label: "我的房間" }); const c = await app(p, () => { const s = SD.scene(), pl = SD.app.lib.places.find((x) => x.name === "我的房間"); return { place: s.place === pl.id, cam: s.cuts[0].cam, plate: s.cuts[0].refs.plate === pl.cams[0].pic }; }); assert.deepEqual(c, { place: true, cam: "P1", plate: true });
  const man = p.locator(".stage .who"); await man.scrollIntoViewIfNeeded(); await until(p, () => { const i = document.querySelector(".stage .who"); return i && i.complete && i.naturalWidth > 10; }); const r = await man.boundingBox(), at = () => app(p, () => SD.block(SD.app.film, SD.scene(), 0, "first").people[0]), was = await at();
  await p.mouse.move(r.x + r.width / 2, r.y + r.height / 2); await p.mouse.down(); await p.mouse.move(r.x + r.width / 2 + 30, r.y + r.height / 2 + 12, { steps: 4 }); await p.mouse.up(); const now = await at(); assert(now.x > was.x + 0.1 && now.y > was.y, JSON.stringify([was, now])); await shot(p, "24-灰模拖到照片上");
  await p.locator(".slide input").evaluate((e) => { e.value = 0.8; e.dispatchEvent(new Event("input", { bubbles: true })); e.dispatchEvent(new Event("change", { bubbles: true })); }); const near = await at(); assert.equal(near.m, 0.8); assert(near.y > now.y + 0.3, "拉近的時候頭要留在原地");
  await nav(p, "挑首尾幀"); await p.locator("text=出正式的").first().click(); await until(p, () => document.querySelectorAll(".tray button").length === 4); await shot(p, "25-房間的首幀");
  const px = await app(p, async (id) => { const m = [...SD.app.media.values()].find((x) => x.kind === "layout" && x.id.startsWith(id)), b = await createImageBitmap(await SD.blob(m.id)), c = document.createElement("canvas"), g = c.getContext("2d"); c.width = b.width; c.height = b.height; g.drawImage(b, 0, 0); const at = (x, y) => [...g.getImageData(Math.round(x * b.width), Math.round(y * b.height), 1, 1).data].slice(0, 3); return { sent: m.sent, corner: at(0.02, 0.02), size: [b.width, b.height] }; }, film);
  assert(px.sent && Math.abs(px.corner[0] - 60) < 8 && Math.abs(px.corner[2] - 180) < 8, "站位圖的底要是你拍的那張：" + JSON.stringify(px)); await app(p, () => SD.open("F001"));
});

step("給副導看一段影片：播到那一格按一下就記秒數；看完的卡這場照它拍，進階設定改得到、刪得掉", async (p) => {
  const f = path.join(dir, "推一把.mp4"); spawnSync("ffmpeg", ["-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=160x120:r=24:d=3", "-f", "lavfi", "-i", "smptebars=s=160x120:r=24:d=3", "-f", "lavfi", "-i", "sine=f=300:d=6", "-filter_complex", "[0][1]concat=n=2:v=1[v]", "-map", "[v]", "-map", "2", "-pix_fmt", "yuv420p", f]);
  await nav(p, "寫戲"); const was = await app(p, () => SD.scene().idea || ""); const [box] = await Promise.all([p.waitForEvent("filechooser"), p.click("text=給副導看一段影片")]); await box.setFiles(f);
  await p.waitForSelector("dialog video"); await app(p, () => { document.querySelector("dialog video").currentTime = 1; }); await p.locator(`dialog button:text-is("用現在這一格")`).first().click(); await until(p, () => document.querySelector('dialog input[aria-label="從第幾秒"]').value !== "");
  await p.fill('dialog textarea[aria-label="要學它的什麼"]', "推之前先停一下"); await shot(p, "7-給副導看影片"); await p.click("dialog >> text=/^給副導看$/"); await until(p, () => /副導看完「推一把」了/.test(document.body.innerText)); await shot(p, "7-副導看完");
  assert.match(await p.innerText(".watched"), /這段在演：一個人推了另一個人。/); await p.click("text=這場照它拍"); await until(p, () => /照「推一把」的感覺。$/.test(SD.scene().idea)); await until(p, () => !document.querySelector(".watched"));
  await nav(p, "進階設定"); await p.click("text=解鎖來改"); await until(p, () => /副導看過的影片/.test(document.body.innerText)); await p.locator(".opt", { hasText: "想法裡講到名字就會用" }).locator("button", { hasText: "推一把" }).click();
  const t = p.locator('dialog textarea[aria-label="參考卡"]'); assert.match(await t.inputValue(), /3 個鏡頭|2 個鏡頭/); await t.fill((await t.inputValue()).replace("用在：推一把", "用在：推一把、吵架")); await p.click("dialog >> text=存起來"); await until(p, () => SD.app.cards.cards.some((c) => c.text.includes("用在：推一把、吵架")));
  await p.locator(".opt", { hasText: "想法裡講到名字就會用" }).locator("button", { hasText: "推一把" }).click(); await p.click("dialog >> text=刪掉"); await until(p, () => SD.app.cards.cards.length === 0); await p.click("text=鎖起來"); await app(p, (w) => SD.editScene("放回去", (s) => { s.idea = w; }), was); await sent(p);
});
step("一句想法補成整場：你改過的規則送得到副導；衝進來的人首幀沒有、尾幀才有；補齊的時候你的台詞照抄；別台看得到同一份規則", async (p, two) => {
  await app(p, async () => { await SD.newFilm("衝進來"); SD.editLib("加助理", (l) => { l.people.push({ ...SD.copy(l.people[0]), id: SD.nextId(l.people, "ACT"), name: "助理", height: 158, img: {}, outfits: [], voice: {}, local: false }); }); }); const open = async () => { await nav(p, "進階設定"); await until(p, () => document.querySelector(".opts")); if (await p.locator("text=解鎖來改").count()) await p.click("text=解鎖來改"); }; await open();
  const box = p.locator('textarea[aria-label="副導的規則，一行一條"]'); await box.press("Control+End"); await box.press("Enter"); await p.keyboard.type("旁邊一直有人路過。"); await p.click("text=鎖起來"); await sent(p, "library"); const lib = async () => (await docs()).library; assert.match((await lib()).taste, /固定鏡位[^]*旁邊一直有人路過。$/); const q = await two(); await pull(q); await until(q, () => SD.app.films.some((f) => f.title === "衝進來")); await app(q, () => SD.open(SD.app.films.find((f) => f.title === "衝進來").id)); await until(q, () => /路過。$/.test(SD.taste(SD.app.lib)));
  await nav(p, "寫戲"); await p.fill(".idea textarea", "播到一半，助理衝進來說稿子反了"); await p.click("text=交給副導"); await until(p, () => /副導寫好了/.test(document.body.innerText)); assert.match(await p.innerText(".draft pre"), /^鏡頭：正面主鏡，手持。旁邊一直有人路過。/); assert.match(await p.innerText(".seen"), /副導這份會拍成/); await shot(p, "25-副導補成整場");
  await p.click("text=放進劇本"); await p.click("text=照劇本排時間"); await until(p, () => SD.scene().cuts.length > 1); const at = await app(p, () => { const s = SD.scene(), n = s.cuts.findIndex((c) => /衝到/.test(c.act)), who = (k) => s.cuts[n].block[k].map((x) => SD.nameOf(x.who) + "@" + x.mark).sort(); return { cut: s.cuts[n].id, first: who("first"), last: who("last"), cams: [...new Set(s.cuts.map((c) => c.cam + c.move))], note: s.cuts[0].note }; });
  assert.deepEqual({ ...at, cut: "" }, { cut: "", first: ["女主播@seat"], last: ["助理@front", "女主播@seat"].sort(), cams: ["Ahand"], note: "旁邊一直有人路過" });
  await nav(p, "挑首尾幀"); await app(p, (c) => SD.go({ cut: c, which: "last" }), at.cut); await p.locator(".duo > div >> nth=1 >> text=出正式的").click(); await until(p, () => document.querySelectorAll(".tray button").length === 4); await shot(p, "25-衝進來的尾幀");
  await nav(p, "寫戲"); const was = await app(p, () => { SD.editScene("自己寫", (s) => { s.script = "女主播：今天北部下大雨。\n助理：稿子反了啦！"; }); return SD.scene().script; }); await p.click("text=把下面這份補齊"); await until(p, () => /副導補齊了/.test(document.body.innerText)); assert.equal(await p.innerText(".draft pre"), "鏡頭：正面主鏡，手持。\n" + was); assert(!/換了人講/.test(await p.innerText(".draft"))); await p.locator(".draft").getByText("不要", { exact: true }).click();
  await open(); await p.locator(".sec", { hasText: "副導的規則" }).getByText("恢復原本的").click(); await p.click("text=鎖起來"); await sent(p, "library"); assert(!("taste" in (await lib()))); await pull(q); await until(q, () => !/路過/.test(SD.taste(SD.app.lib))); await app(p, () => SD.open("F001"));
});

/* 家裡的資料整個換過一份。empty：換了一顆空的新硬碟；不然就是從備份救回來，沒說哪一份就拿最近的 */
const REH = path.join(ROOT, "home", "tests", "rehearse.py"), ask = (...a) => { const r = require("child_process").spawnSync(PY, [REH, dir, ...a], { encoding: "utf8" }); assert.equal(r.status, 0, r.stdout + r.stderr); return r.stdout; };
/* 家裡換過資料之後，等這台真的對過一次。剛好有一輪還沒問完的時候，pull 會直接跳過，不能當成對過了 */
const met = async (p) => { const { era } = await api("GET", "/api/sync"); await until(p, async (e) => { if ((await SD.box.get("kv", "era")) === e) return true; SD.home.pull(); return false; }, era); await settled(p); };
const other = async (how) => { await stop(); if (how === "empty") fs.renameSync(path.join(dir, "home", "data"), path.join(dir, "home", "old-" + Date.now())); else assert.match(ask("--restore", ...(how ? [how] : [])), /救回 \d{8}/); await start(); };
/* 家裡退回舊的，每一份不一樣的都會問一次。全部選同一邊，直到都送完 */
const answer = async (p, which) => {
  for (const end = Date.now() + 30000; Date.now() < end; await p.waitForTimeout(100)) {
    if (await app(p, () => /有兩個版本/.test((document.querySelector("dialog") || {}).innerText || ""))) await p.click("dialog >> text=" + which, { timeout: 2000 }).catch(() => {});
    else if (await app(p, async () => SD.app.home.state === "on" && !SD.app.dialog && !SD.app.out.length && (await SD.box.all("doc")).filter((d) => /^F(?!000)|^library$/.test(d.id)).every((d) => !d.dirty && d.rev > 0))) return;
  }
  throw new Error("一直問不完");
};
/* 家裡來的圖，畫面上沒有破掉的（這台自己的不算，前面故意放過兩個壞檔） */
const whole = (p) => until(p, () => { const l = [...document.querySelectorAll("img")].filter((i) => /\/media\//.test(i.getAttribute("src") || "")); return l.length > 0 && l.every((i) => i.complete && i.naturalWidth); });
const settled = (p) => until(p, async () => SD.app.home.state === "on" && !SD.app.dialog && !SD.app.out.length && (await SD.box.all("doc")).filter((d) => /^F(?!000)|^library$/.test(d.id)).every((d) => !d.dirty && d.rev > 0));
const docs = async () => Object.fromEntries((await api("GET", "/api/sync?film=")).docs.map((d) => [d.id, d.doc]));
step("換了一顆空的新硬碟：先連上的那台把東西補回去，另一台改過的選角會問你；看到提醒再救回備份，拍好的都回來", async (p, two) => {
  const q = await two(), who = (l) => l.people.find((x) => x.id === "ACT01").note; for (const x of [p, q]) { await app(x, () => SD.home.pull()); await until(x, () => SD.app.home.state === "on"); } await app(p, () => SD.open("F001")); await settled(p); await until(q, async () => !!(await SD.box.get("doc", "F001"))); await app(q, () => SD.open("F001")); await settled(q);
  await app(p, () => SD.editLib("改備註", (l) => { l.people.find((x) => x.id === "ACT01").note = "原本的"; })); await sent(p, "library"); await until(q, () => SD.app.lib.people.find((x) => x.id === "ACT01").note === "原本的"); const pic = await app(p, async () => { const c = document.createElement("canvas"); c.width = 48; c.height = 86; return SD.addPicture("F001_SC01_C010", new File([await new Promise((ok) => c.toBlob(ok))], "補送.png", { type: "image/png" })); }), n = await app(p, () => SD.app.takes.length); assert(n > 0); await until(p, async (x) => (await SD.box.get("media", x)).sent, pic);
  let every = 0; for (const f of Object.keys(await docs()).filter((k) => k !== "library")) every += (await api("GET", "/api/sync?film=" + f)).takes.length;
  /* 手機先看到家裡是空的，正要送就斷線；桌機接著連上、先補完。手機那份這時候才到 */
  const cut = /\/api\/doc\//; await q.context().route(cut, (r) => r.abort()); await p.context().setOffline(true); await app(q, () => SD.editLib("改備註", (l) => { l.people.find((x) => x.id === "ACT01").note = "手機改的"; })); await app(q, () => SD.flush()); await other("empty"); assert.deepEqual(await docs(), {});
  const era = (await api("GET", "/api/sync")).era; await app(q, () => SD.home.pull()); await until(q, async (e) => (await SD.box.get("kv", "era")) === e, era); assert.deepEqual(await docs(), {}); await p.context().setOffline(false); await pull(p); await settled(p); assert.equal(who((await docs()).library), "原本的"); assert.equal(await app(p, () => SD.app.takes.length), 0, "家裡已經沒有的 take 不要假裝還在"); await nav(p, "挑首尾幀"); await app(p, () => SD.go({ scene: "SC01", cut: "C010", which: "first" })); await shot(p, "26-空硬碟-首尾幀"); await until(p, async (x) => (await SD.box.get("media", x)).sent, pic); assert.equal((await fetch(new URL(`/media/${pic}${new URL(url).search}`, url))).status, 200, "這台傳過的圖要自己補送");
  await q.context().unroute(cut); await pull(q); await until(q, () => /選角資料有兩個版本/.test((document.querySelector("dialog") || {}).innerText)); await shot(q, "26-空硬碟之後"); await q.click("dialog >> text=用這台的"); await settled(q); assert.equal(who((await docs()).library), "手機改的"); await until(p, () => SD.app.lib.people.find((x) => x.id === "ACT01").note === "手機改的");
  assert.match(await app(p, () => SD.app.home.hint), /先點「救回備份」/); const day = JSON.parse(ask("--backups").trim().split("\n").pop()).days.find((d) => d.last); assert.equal(day.takes, every); await q.context().setOffline(true); await other(day.day); await pull(p);      /* 換掉之前的那一份還在，沒被今天的新備份蓋掉 */
  await until(p, () => /選角資料有兩個版本[^]*家裡的資料換過一份/.test((document.querySelector("dialog") || {}).innerText)); await answer(p, "用這台的"); await until(p, (k) => SD.app.takes.length === k, n); await whole(p); assert.deepEqual([who((await docs()).library), await app(p, () => SD.app.home.hint)], ["手機改的", ""]);
  await q.context().setOffline(false); await pull(q); await until(q, (k) => SD.app.home.state === "on" && SD.app.takes.length === k, n); await settled(q);
});
step("片子的檔正被打開、暫時拿不掉：會講，別的照送，放開之後自己拿掉", async (p) => {
  await app(p, () => { SD.home.pause = 500; }); await app(p, () => SD.newFilm("要拿掉的")); const id = await app(p, () => SD.app.film.id); await app(p, () => SD.edit("放一句", (f) => { f.scenes[0].script = "△ 空的。"; })); await sent(p, id);
  await api("PUT", `/api/doc/${id}`, {}).catch(() => {}); fs.mkdirSync(path.join(dir, "home", "data", "films", id), { recursive: true }); tell({ at: "14:00", locked: id }); await app(p, () => SD.open("F001"));
  /* 剛從這台拿掉、還沒跟家裡講，家裡的回音就到了：不能又存回來，更不能換成它開著，不然你接著打的字會寫進那支 */
  await app(p, () => { const own = SD.box.del; SD.box.del = async (s, k) => { const v = await own(s, k); if (s === "doc") { SD.box.del = own; while (SD.home.busy) await new Promise((ok) => setTimeout(ok, 20)); SD.home.seq = {}; await SD.home.pull(); } return v; }; }); await app(p, (x) => SD.dropFilm(x), id); assert.equal(await app(p, () => SD.app.film.id), "F001");
  await until(p, () => /還沒拿掉/.test((SD.app.toast || {}).text)); await app(p, () => SD.edit("改片名", (f) => { f.title = "後面的照送"; })); await until(p, async () => { const d = await SD.box.get("doc", "F001"); return !d.dirty; }); const now = await docs(); assert.deepEqual([now.F001.title, !!now[id]], ["後面的照送", true]);
  assert(await app(p, (x) => SD.app.out.some((o) => o.op === "dropfilm" && o.film === x) && !SD.app.films.some((f) => f.id === x), id)); tell({ at: "14:00" }); await until(p, () => !SD.app.out.length); assert(!(await docs())[id]); await app(p, () => { SD.home.pause = 30000; });
});
step("問你要留哪一份的時候，家裡又救回一次備份：選好的還是算數，之後照樣存得回去", async (p, two) => {
  const q = await two(), name = (t) => (f) => { f.title = t; }; await app(p, () => SD.open("F001")); await pull(q); await until(q, async () => !!(await SD.box.get("doc", "F001"))); await app(q, () => SD.open("F001")); await app(p, () => SD.edit("改片名", (f) => { f.title = "備份那天的"; })); await sent(p); await until(q, () => SD.app.film.title === "備份那天的"); ask("--backup");
  await p.context().setOffline(true); await app(p, () => SD.edit("改片名", (f) => { f.title = "桌機的"; })); await app(p, () => SD.flush()); await app(q, () => SD.edit("改片名", (f) => { f.title = "手機的"; })); await sent(q); await p.context().setOffline(false); await pull(p); await until(p, () => /有兩個版本/.test((document.querySelector("dialog") || {}).innerText));
  await other(); assert.equal((await docs()).F001.title, "備份那天的"); await pull(p); await until(p, async () => SD.app.home.state === "on" && (await SD.box.get("doc", "F001")).rev === -1);
  await app(p, async () => {        /* 換內容的時候拖慢一點，中間再按一次 */
    const { shut, open } = SD, press = () => { for (const b of document.querySelectorAll("dialog button")) if (/用家裡那份/.test(b.innerText)) b.click(); }, nap = (ms) => new Promise((ok) => setTimeout(ok, ms));
    SD.shut = () => { window.atShut = SD.app.film.title; SD.shut = shut; shut(); }; SD.open = async (id) => { SD.open = open; await nap(400); return open(id); }; press(); await nap(200); press(); });      /* 家裡那份是手機改的，現在家裡已經沒有了 */
  await until(p, () => /有兩個版本[^]*家裡的資料換過一份/.test((document.querySelector("dialog") || {}).innerText) && SD.app.film.title === "手機的"); assert.equal(await app(p, () => window.atShut), "手機的", "視窗關掉的那一刻，畫面上就要是選的那份"); assert.equal(await app(p, async () => (await SD.home.kept()).filter((k) => k.doc.title === "手機的").length), 0, "連按兩下只算一次，選中的那份不用再收一份起來"); await p.click("dialog >> text=用這台的"); await settled(p); assert.equal((await docs()).F001.title, "手機的");
  await app(p, () => SD.edit("改片名", (f) => { f.title = "再改一次"; })); await sent(p); assert.equal((await docs()).F001.title, "再改一次"); await pull(q); await until(q, () => SD.app.home.state === "on" && (SD.app.dialog || SD.app.film.title === "再改一次")); if (await app(q, () => !!SD.app.dialog)) await q.click("dialog >> text=用家裡那份"); await settled(q); assert.equal(await app(q, () => SD.app.film.title), "再改一次");
});
step("同一台開兩個分頁，家裡救回備份之後，兩頁都馬上變回那一天的樣子；備份之後判的、寫的自己補回去", async (p, two) => {
  const n = (x) => app(x, () => SD.app.takes.length), has = (x, k) => until(x, (k) => SD.app.takes.length === k, k); await app(p, () => SD.open("F001")); await settled(p); const t = await n(p), id = await app(p, () => { for (const x of SD.app.takes) if (x.cut === "C010" && x.verdict !== "fail") SD.judge(x.id, "fail", ["face"]); const y = SD.app.takes.find((x) => x.state === "done" && x.cut === "C030"); if (y.verdict) SD.judge(y.id, null); return y.id; }); await until(p, () => !SD.app.out.length); ask("--backup");
  /* 備份之後又拍了一支（那時候備份的硬碟沒插），舊的判了一支、寫了一句 */
  const disk = path.join(dir, "backup"); fs.renameSync(disk, disk + "-away"); await app(p, () => SD.edit("改一個動作", (f) => { f.scenes[0].cuts.forEach((c, k) => { c.on = !k; c.takes = 1; }); const c = f.scenes[0].cuts[0]; c.act = "換一個動作 " + Date.now(); c.last = c.last || c.first; })); await sent(p); await api("POST", "/api/now", {}); await until(p, (k) => SD.app.takes.length > k && !SD.app.home.run && SD.app.takes.every((x) => x.state !== "running"), t, 90000); const more = await n(p); assert.match(await app(p, () => SD.app.home.info), /備份的硬碟沒接上/); fs.renameSync(disk + "-away", disk);
  const b = await p.context().newPage(); await b.goto(p.url()); await until(b, () => SD.app.ready && SD.app.home.state === "on"); await app(b, () => SD.open("F001")); await has(b, more);
  await app(p, (x) => { SD.judge(x, "fail", ["hand"]); SD.noteTake(x, "右手糊掉"); return SD.flush(); }, id); await until(p, () => !SD.app.out.length); await until(b, (x) => { const y = SD.app.takes.find((z) => z.id === x); return y.verdict === "fail" && y.note === "右手糊掉"; }, id);
  /* 手機也開著，也有同一份新的。救回來之後它也會問，先不回答 */
  const q = await two(), film = (x) => app(x, () => JSON.stringify(SD.app.film)); await pull(q); await until(q, async () => !!(await SD.box.get("doc", "F001"))); await app(q, () => SD.open("F001")); await settled(q); await until(q, (f) => JSON.stringify(SD.app.film) === f, await film(p));
  await other(); assert.equal((await api("GET", "/api/sync?film=F001")).takes.find((x) => x.id === id).verdict, null); await pull(q); await until(q, () => /有兩個版本/.test((document.querySelector("dialog") || {}).innerText)); await pull(b); await until(b, () => SD.app.home.state === "on"); const t0 = Date.now(); await pull(p); await has(p, t); assert(Date.now() - t0 < 3000, "對完要馬上再問一次，不要等下一輪"); await has(b, t);
  let who = null; for (let k = 0; k < 200 && !who; k++) { for (const x of [p, b]) if (await app(x, () => /有兩個版本/.test((document.querySelector("dialog") || {}).innerText))) who = x; await p.waitForTimeout(100); }
  assert(who, "動作改過，跟備份那天的不一樣，要問"); await who.click("dialog >> text=用這台的"); await settled(who); for (const x of [b, p]) await app(x, () => window.dispatchEvent(new Event("focus"))); await settled(p);
  const y = (await api("GET", "/api/sync?film=F001")).takes.find((x) => x.id === id); assert.deepEqual([y.verdict, y.why, y.note], ["fail", ["hand"], "右手糊掉"]); for (const x of [p, b]) await until(x, (k) => { const z = SD.app.takes.find((w) => w.id === k); return z.verdict === "fail" && z.note === "右手糊掉"; }, id); await b.close();
  await app(p, () => SD.edit("改回來", (f) => { for (const c of f.scenes[0].cuts) { delete c.on; delete c.takes; } })); await sent(p);
  await answer(q, "用家裡那份"); assert.equal(await film(q), JSON.stringify((await docs()).F001), "手機那題問完之後家裡又存了新的：拿到的要是現在這份，不是備份那份"); assert.equal(await film(q), await film(p));
});
/* 兩個分頁同時把同一份送回家：先都擋著，兩邊都到了再一起放行。回傳的是「不用擋了」 */
const atOnce = async (p, b, id) => {
  const held = [], put = new RegExp("/api/doc/" + id); let go; const both = new Promise((ok) => { go = ok; setTimeout(ok, 9000); }); await p.context().route(put, async (r) => { if (r.request().method() === "PUT" && held.push(1) > 1) go(); await both; await r.continue().catch(() => {}); });
  await p.context().setOffline(false); await pull(p); await pull(b); await until(b, () => SD.app.home.state === "on"); for (let k = 0; k < 100 && !held.length; k++) await p.waitForTimeout(50); await app(b, () => SD.home.push()); for (let k = 0; k < 60 && held.length < 2; k++) await p.waitForTimeout(100); assert(held.length > 1, "兩頁要同時送到");
  return () => p.context().unroute(put);
};
step("救回備份之後，兩台各自開的新片撞到同一個號碼：兩支都留著，不多問；刪舊的那支不會刪到新的", async (p, two) => {
  const q = await two(), ready = async (x) => { await pull(x); await until(x, async () => SD.app.home.state === "on" && !!(await SD.box.get("doc", "F001"))); await app(x, () => SD.open("F001")); await settled(x); }; await ready(p); await ready(q); ask("--backup");
  const make = async (x, title) => { const r = await app(x, async (t) => { await SD.newFilm(t); const c = document.createElement("canvas"); c.width = 48; c.height = 86; c.getContext("2d").fillText(t, 4, 40); await SD.addPicture(SD.app.film.id + "_SC01_C010", new File([await new Promise((ok) => c.toBlob(ok))], t + ".png", { type: "image/png" })); return SD.app.film.id; }, title); return r; };
  const all = (x) => until(x, async () => (await SD.box.all("media")).every((m) => m.sent || m.refused || m.demo || m.gray || m.id.startsWith("F000_"))), up = async (x) => { await settled(x); await all(x); };
  await q.context().setOffline(true); const a = await make(p, "甲"), c = await make(p, "丙"); await up(p); const b = await p.context().newPage(); await b.goto(p.url()); await until(b, () => SD.app.ready && SD.app.home.state === "on"); await app(b, (x) => SD.open(x), c);
  await p.context().setOffline(true); await app(p, (x) => SD.dropFilm(x), a); await other(); await q.context().setOffline(false); await met(q); assert.deepEqual([await make(q, "乙"), await make(q, "丁")], [a, c], "家裡退回去，這兩個號碼又會發一次"); await up(q);
  /* 兩個分頁都送了「丙」，兩邊一起等到家裡說「這個號碼是別支」：只能搬一次，不能變成兩支。搬之前先等另一頁也走到這一步（最多兩秒），才不會看運氣 */
  const moving = () => Object.keys(localStorage).filter((k) => k.startsWith("test-moving"));
  for (const [x, name] of [[p, 1], [b, 2]]) await app(x, ([name, list]) => { const f = SD.moveFilm, n = eval(list); SD.moveFilm = async (id) => { localStorage.setItem("test-moving" + name, 1); for (let i = 0; i < 20 && n().length < 2; i++) await new Promise((ok) => setTimeout(ok, 100)); return f(id); }; SD.moveFilm.was = f; }, [name, String(moving)]);
  const free = await atOnce(p, b, c); await until(p, () => Object.keys(localStorage).some((k) => k.startsWith("test-moving"))); await free();
  for (const x of [p, b, q]) { await pull(x); await up(x); } const now = await docs(), at = Object.keys(now).filter((k) => now[k].title === "丙"); assert.deepEqual([now[a] && now[a].title, now[c].title, at.length, at[0] !== c, Object.values(now).filter((d) => /^[甲乙丙丁]$/.test(d.title)).map((d) => d.title).sort()], ["乙", "丁", 1, true, ["丁", "丙", "乙"].sort()], JSON.stringify(Object.entries(now).map(([k, d]) => k + d.title)));
  for (const x of [p, b, q]) await until(x, (l) => JSON.stringify(SD.app.films.map((f) => f.id).sort()) === l, JSON.stringify(Object.keys(now).filter((k) => k !== "library").sort())); const pic = (await api("GET", "/api/sync?film=" + at[0])).media.find((m) => m.name === "丙.png"); assert(pic && pic.id.startsWith(at[0] + "_")); assert.equal((await fetch(new URL(`/media/${pic.id}${new URL(url).search}`, url))).status, 200, "換了號碼，圖要跟著走");
  for (const x of [p, b]) await until(x, () => SD.app.film.title === "丙"); await p.waitForTimeout(400); assert.deepEqual([await app(p, () => SD.app.film.title), await app(b, () => SD.app.film.title)], ["丙", "丙"], "兩頁都開著它，換了號碼都要跟著走"); assert.equal((await app(p, moving)).length, 1, "只能有一頁去搬"); await b.close(); await app(p, async (l) => { SD.moveFilm = SD.moveFilm.was; for (const k of Object.keys(localStorage)) if (k.startsWith("test-moving")) localStorage.removeItem(k); for (const x of l) await SD.dropFilm(x); await SD.open("F001"); }, [a, c, at[0]]); await up(p); assert.deepEqual(Object.keys(await docs()).filter((k) => [a, c, at[0]].includes(k)), []);
});
step("救錯天、再救一次：備份之後判的、寫的第二次也補得回來；手機還沒發現就先開的新片，不會多問", async (p) => {
  await app(p, () => SD.open("F001")); await settled(p); await until(p, () => SD.app.takes.some((x) => x.state === "done" && x.cut === "C020")); const id = await app(p, () => { const t = SD.app.takes.find((x) => x.state === "done" && x.cut === "C020"); if (t.verdict) SD.judge(t.id, null); return t.id; }), at = async () => { const t = (await api("GET", "/api/sync?film=F001")).takes.find((x) => x.id === id); return [t.verdict || null, t.note || ""]; };
  await until(p, () => !SD.app.out.length); ask("--backup"); const was = await at(); await app(p, (x) => { SD.judge(x, "fail", ["lips"]); SD.noteTake(x, "嘴慢半拍"); return SD.flush(); }, id); await until(p, () => !SD.app.out.length); assert.deepEqual(await at(), ["fail", "嘴慢半拍"]);
  await app(p, () => SD.newFilm("別支")); await settled(p); for (let k = 0; k < 2; k++) { await other(); assert.deepEqual(await at(), was); await met(p); assert.deepEqual(await at(), ["fail", "嘴慢半拍"], `第 ${k + 1} 次`); }
  /* 家裡換過了，這頁還沒問過就先開一支新的、送出去；接著打的字還沒送到，才第一次問家裡 */
  await until(p, () => !SD.home.busy); await app(p, () => { SD.home.busy = true; }); await other(); const cut = /\/api\/doc\//, back = p.waitForResponse((r) => cut.test(r.url()) && r.request().method() === "PUT"); await app(p, async () => { await SD.newFilm("剛開的"); await SD.flush(); SD.home.push(); }); await back; await p.waitForTimeout(300); await p.context().route(cut, (r) => r.abort());
  await app(p, () => { SD.edit("寫一句", (f) => { f.scenes[0].script = "△ 門開了。"; }); return SD.flush(); }); await app(p, () => { SD.home.busy = false; }); await pull(p); await p.context().unroute(cut); await pull(p); await settled(p); const now = Object.values(await docs()); assert.deepEqual(["別支", "剛開的"].map((t) => now.filter((d) => d.title === t).map((d) => d.scenes[0].script)), [[""], ["△ 門開了。"]]);
  await app(p, async () => { for (const f of SD.app.films.filter((x) => ["別支", "剛開的"].includes(x.title))) await SD.dropFilm(f.id); await SD.open("F001"); }); await settled(p);
});
step("兩個分頁同時發現有兩個版本：只有一頁會問，另一頁說去哪裡回答；答完大家都一樣", async (p, two) => {
  const q = await two(); for (const x of [p, q]) { await pull(x); await until(x, async () => SD.app.home.state === "on" && !!(await SD.box.get("doc", "F001"))); await app(x, () => SD.open("F001")); await settled(x); } const was = await app(p, () => SD.app.film.title);
  const b = await p.context().newPage(); await b.goto(p.url()); await until(b, () => SD.app.ready && SD.app.home.state === "on"); await app(b, () => SD.open("F001")); await p.context().setOffline(true);
  await app(p, () => { SD.edit("改片名", (f) => { f.title = "桌機取的"; }); return SD.flush(); }); await app(q, () => SD.edit("改片名", (f) => { f.title = "手機取的"; })); await settled(q);
  const free = await atOnce(p, b, "F001"), asks = async () => { const l = []; for (const x of [p, b]) if (/有兩個版本/.test(await app(x, () => (document.querySelector("dialog") || {}).innerText || ""))) l.push(x); return l; }; let who = []; for (let k = 0; k < 100 && !who.length; k++) { await p.waitForTimeout(100); who = await asks(); }
  await until(who[0] === p ? b : p, () => /另一個分頁在問你/.test(document.body.innerText)); assert.equal((await asks()).length, 1, "同一題只問一次"); await free(); await who[0].click("dialog >> text=用這台的");
  for (const x of [p, b, q]) { await pull(x); await settled(x); await until(x, () => SD.app.film.title === "桌機取的"); } assert.equal((await asks()).length, 0); assert.equal((await docs()).F001.title, "桌機取的");
  await b.close(); await app(p, (t) => SD.edit("改片名", (f) => { f.title = t; }), was); await settled(p); await until(q, (t) => SD.app.film.title === t, was);
});
step("兩台各寫了一句備註，還沒看到對方的，家裡就救回備份：兩句都在；看過才改掉的那句不會跑回來", async (p, two) => {
  const q = await two(); for (const x of [p, q]) { await pull(x); await until(x, async () => SD.app.home.state === "on" && !!(await SD.box.get("doc", "F001"))); await app(x, () => SD.open("F001")); await settled(x); await until(x, () => SD.app.takes.length > 1); }
  const id = await app(p, () => SD.app.takes.filter((t) => t.state === "done").pop().id), home = async () => ((await api("GET", "/api/sync?film=F001")).takes.find((t) => t.id === id).note || "").split("\n").sort(), see = (x) => app(x, (k) => (SD.app.takes.find((t) => t.id === k).note || "").split("\n").sort(), id), write = async (x, text) => { await app(x, ([k, t]) => { SD.noteTake(k, t); return SD.flush(); }, [id, text]); };
  await write(p, "本來寫的"); await until(p, () => !SD.app.out.length); await pull(q); await until(q, (k) => SD.app.takes.find((t) => t.id === k).note === "本來寫的", id); ask("--backup");
  await write(p, "改掉了"); await until(p, () => !SD.app.out.length); await p.context().setOffline(true); await write(p, "桌機寫的"); await pull(q); await until(q, (k) => SD.app.takes.find((t) => t.id === k).note === "改掉了", id); await write(q, "手機寫的"); await until(q, () => !SD.app.out.length); assert.deepEqual(await home(), ["手機寫的"]);
  /* 桌機那句還排著隊的時候，手機那句已經傳到桌機了，可是畫面上看到的還是自己那句：不能當成看過了 */
  const cut = /\/api\/op/; await p.context().route(cut, (r) => r.abort()); await p.context().setOffline(false); await app(p, () => { SD.home.seq = {}; }); await pull(p); assert.deepEqual(await see(p), ["桌機寫的"]); await p.context().setOffline(true); await p.context().unroute(cut);
  for (let k = 0; k < 2; k++) {                             /* 救兩次：第二次兩台都只剩自己另外抄的那份 */
    await q.context().setOffline(true); await other(); assert.deepEqual(await home(), ["本來寫的"]); await p.context().setOffline(false); await met(p); assert.deepEqual(await home(), k ? ["手機寫的", "桌機寫的"] : ["桌機寫的"], "桌機先補回去"); await q.context().setOffline(false); await met(q); assert.deepEqual(await home(), ["手機寫的", "桌機寫的"], `第 ${k + 1} 次`);
    for (const x of [p, q]) { await pull(x); await pull(x); assert.deepEqual(await see(x), ["手機寫的", "桌機寫的"]); }
  }
  await write(p, ""); await until(p, () => !SD.app.out.length); assert.deepEqual(await home(), [""]); await pull(q); await until(q, (k) => !SD.app.takes.find((t) => t.id === k).note, id);
});
step("桌機拿掉的片，手機斷線時還在改、還在判：片子留著，拍好的影片也跟著放回來", async (p, two) => {
  const q = await two(), f001 = async () => { const r = await api("GET", "/api/sync?film=F001"); return { title: ((r.docs.find((d) => d.id === "F001") || {}).doc || {}).title, takes: r.takes }; }; for (const x of [p, q]) { await pull(x); await until(x, async () => SD.app.home.state === "on" && !!(await SD.box.get("doc", "F001"))); await app(x, () => SD.open("F001")); await settled(x); }
  const { takes } = await f001(), id = takes.find((t) => t.state === "done" && t.verdict !== "pass").id; assert(takes.length > 1); for (const x of [p, q]) await until(x, (k) => SD.app.takes.length === k, takes.length);
  for (const later of [false, true]) {                      /* 第二次：桌機先改過才拿掉，兩份內容不一樣，要問 */
    const mine = later ? "手機又改了" : "手機還在改", why = later ? "lips" : "hand"; await q.context().setOffline(true); await app(q, ([x, t, w]) => { SD.edit("改片名", (f) => { f.title = t; }); SD.judge(x, "fail", [w]); return SD.flush(); }, [id, mine, why]);
    if (later) { await app(p, () => SD.edit("改片名", (f) => { f.title = "桌機後來改的"; })); await sent(p); } await app(p, () => SD.dropFilm("F001")); await until(p, () => !SD.app.out.length); assert.deepEqual(await f001(), { title: undefined, takes: [] });
    await q.context().setOffline(false); await pull(q); if (later) { await until(q, () => /有兩個版本/.test((document.querySelector("dialog") || {}).innerText)); await q.click("dialog >> text=用這台的"); } await settled(q); const now = await f001(), t = now.takes.find((x) => x.id === id); assert.deepEqual([now.title, now.takes.length, t.verdict, t.why], [mine, takes.length, "fail", [why]]);
    assert.equal((await fetch(new URL(`/media/${id}${new URL(url).search}`, url))).status, 200); await pull(q); await until(q, (k) => SD.app.film.id === "F001" && SD.app.takes.length === k, takes.length); await until(p, () => SD.app.films.some((f) => f.id === "F001")); await app(p, () => SD.open("F001")); await until(p, (k) => SD.app.takes.length === k, takes.length);
  }
});
step("圖和影片剛好載到一半斷線：恢復之後自己補出來，不用重開", async (p, two, more) => {
  const q = await more("iPad Mini"), cut = /\/media\//; await app(q, (k) => localStorage.setItem("shotdesk.key", k), new URL(url).searchParams.get("k")); await pull(q); await until(q, async () => SD.app.home.state === "on" && !!(await SD.box.get("doc", "F001"))); await app(q, () => SD.open("F001")); await until(q, () => SD.app.takes.some((t) => t.state === "done"));
  await q.context().route(cut, (r) => r.abort()); await app(q, () => { const t = SD.app.takes.find((x) => x.state === "done"); SD.go({ board: "pick", scene: t.scene, cut: t.cut, take: "", tab3: "cmp" }); }); const all = (f) => until(q, f); await all(() => { const v = [...document.querySelectorAll(".takes video")]; return v.length && v.every((x) => x.error); }); await shot(q, "27-載到一半斷線");
  await q.context().unroute(cut); await all(() => { const v = [...document.querySelectorAll(".takes video")]; return v.length && v.every((x) => x.readyState >= 1 && !x.error); }); await shot(q, "28-自己補出來");
});
step("線上寫好、帶回來的片：匯入完什麼都不碰，家裡和手機就都有了", async (p, two) => {
  const q = await two(); await pull(p); await until(p, async () => SD.app.home.state === "on" && !!(await SD.box.get("doc", "F001"))); await app(p, () => SD.open("F001")); await app(p, () => SD.flush());
  const file = await app(p, async () => { const j = JSON.parse(await (await SD.exportFilm()).file.text()); j.film.title = "帶回來的"; j.media = []; j.takes = []; return JSON.stringify(j); });
  await p.click('.topbar button[title="換片、開新片、匯出"]'); const [box] = await Promise.all([p.waitForEvent("filechooser"), p.click("dialog >> text=匯入")]); await box.setFiles({ name: "帶回來的.json", mimeType: "application/json", buffer: Buffer.from(file) });
  await until(p, () => SD.app.film.title === "帶回來的"); const id = await app(p, () => SD.app.film.id);
  for (const end = Date.now() + 8000; !(await api("GET", "/api/sync?film=" + id)).docs.some((d) => d.id === id && d.doc.title === "帶回來的"); await p.waitForTimeout(100)) assert(Date.now() < end, "匯入的片沒有存進家裡");
  await pull(q); await until(q, (x) => SD.app.films.some((f) => f.id === x && f.title === "帶回來的"), id);
});
step("一句話做到底：按一次「交給副導」，主機寫完、唸完、照真的聲音切好，中間什麼都不用按；手機看得到同一份；分鏡存成影片，長度對，暫放的畫面兩邊都清掉", async (p, two) => {
  const mode = async (name) => { await nav(p, "進階設定"); await until(p, () => document.querySelector(".opts")); if (await p.locator("text=解鎖來改").count()) await p.click("text=解鎖來改"); await p.locator(".opts").getByText(name, { exact: true }).click(); await p.click("text=鎖起來"); await until(p, () => SD.app.home.state === "on" && !SD.app.nightNew); };
  await pull(p); await until(p, () => SD.app.home.state === "on"); await mode("一路做到分鏡"); const q = await two(); await pull(q); await until(q, () => SD.tune.auto === true);
  await app(p, () => SD.newFilm("一句話")); await nav(p, "寫戲"); await p.fill(".idea textarea", "主播播到一半發現稿子拿反了"); await p.click("text=交給副導"); await until(p, () => /做好了：\d+ 個 cut/.test((document.querySelector(".bar") || {}).innerText || ""), null, 60000); await shot(p, "29-一句話做到底");
  const s = await app(p, () => { const s = SD.scene(); return { film: SD.app.film.id, lines: s.lines.length, voiced: s.lines.filter((l) => l.audio && l.src === "tts" && Math.abs(l.dur - SD.app.media.get(l.audio).dur) < 0.02).length, cuts: s.cuts.length, end: SD.sceneEnd(s), left: SD.app.jobs.length }; }); assert.deepEqual([s.lines, s.voiced, s.left], [4, 4, 0]); assert(s.cuts > 1);
  await sent(p, s.film); await pull(q); await until(q, (id) => SD.app.films.some((f) => f.id === id), s.film); await app(q, (id) => SD.open(id), s.film); await until(q, () => SD.scene().lines.length === 4 && SD.scene().lines.every((l) => l.audio && SD.app.media.has(l.audio))); assert(!(await app(q, () => SD.auto.busy(SD.scene()))), "只有按的那一台接著做");
  await p.click(".bar >> text=看分鏡"); await until(p, () => SD.sound.playing, null, 60000); await p.click("text=存成影片"); await until(p, () => /影片好了/.test((document.querySelector(".show-bar") || {}).innerText || ""), null, 90000); await shot(p, "30-分鏡存成影片"); const dur = await app(p, () => SD.mediaOf(SD.app.film.id, "film").filter((m) => m.board).map((m) => m.dur)); assert.equal(dur.length, 1); assert(Math.abs(dur[0] - s.end) < 0.06, `分鏡 ${s.end} 秒，影片 ${dur[0]} 秒`);
  await p.click("text=影片好了，打開"); await until(p, (len) => { const v = document.querySelector("dialog video"); return v && v.readyState >= 2 && Math.abs(v.duration - len) < 0.1; }, s.end); await p.click("dialog >> text=關掉");
  const left = (at) => fs.readdirSync(at, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? left(path.join(at, e.name)) : e.name.endsWith(".mjpg") ? [e.name] : [])); assert.deepEqual(left(path.join(dir, "home", "data")), [], "家裡用完要清掉"); await app(p, () => { for (const m of SD.app.media.values()) if (m.name === "分鏡的畫面") m.made -= 60000; SD.reel.test.tidy(); }); await until(p, () => ![...SD.app.media.values()].some((m) => m.name === "分鏡的畫面"));
  await mode("每一步都等我按");
});
step("沒有聲音引擎的電腦（他那台 Mac）：一樣只按一次。單子交出去、別台錄好收回來，自己放進去、自己切好", async (p) => {
  const conf = path.join(dir, "config.json"), set = async (borrow) => { await stop(); const c = JSON.parse(fs.readFileSync(conf, "utf8")); if (borrow) c.voice = { borrow }; else delete c.voice; fs.writeFileSync(conf, JSON.stringify(c)); await start(); await pull(p); await until(p, () => SD.app.home.state === "on"); };
  await set("cloud"); await app(p, async () => { SD.setNight({ auto: true }); await SD.newFilm("交給別台錄"); }); await nav(p, "寫戲"); await p.fill(".idea textarea", "主播播到一半發現稿子拿反了"); await p.click("text=交給副導");
  await until(p, () => /4 句等交給雲端錄（這台沒有聲音引擎），錄好會自己放進去/.test((document.querySelector(".bar") || {}).innerText || ""), null, 60000); assert.deepEqual(JSON.parse(ask("--lend")), [4, 8, 0], "4 句、每句 2 個版本、沒有失敗");
  await until(p, () => /做好了：\d+ 個 cut/.test((document.querySelector(".bar") || {}).innerText || ""), null, 60000); assert(await app(p, () => SD.scene().lines.every((l) => l.audio && l.src === "tts" && Math.abs(l.dur - SD.app.media.get(l.audio).dur) < 0.02) && !SD.app.jobs.length)); await app(p, () => SD.setNight({ auto: false })); await sent(p, await app(p, () => SD.app.film.id)); await set("");
});

(async () => {
  fs.mkdirSync(path.join(dir, "home"), { recursive: true }); if (SHOT) fs.mkdirSync(SHOT, { recursive: true }); tell({ at: "14:00" }); await start(); await api("PUT", "/api/night", { auto: false });      /* 前面那些是一步一步按的；「一路做到分鏡」最後一項自己打開來考 */
  await new Promise((ok) => site.listen(0, "127.0.0.1", ok)); const pages = `http://pages.localhost:${site.address().port}/`, web = pages + new URL(url).search;
  const b = await chromium.launch({ args: ["--host-resolver-rules=MAP *.test 127.0.0.1", "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"], env: { ...process.env, LC_ALL: "C.UTF-8" } }), errs = [], watch = (p, who) => { p.on("pageerror", (e) => errs.push(who + " " + e)); p.on("console", (m) => m.type() === "error" && !/Failed to load resource|ERR_/.test(m.text()) && errs.push(who + " " + m.text())); };
  const c = await b.newContext({ viewport: { width: 1440, height: 900 }, acceptDownloads: true }), p = await c.newPage(); watch(p, "桌機"); await p.goto(web); await until(p, () => SD.app.ready);
  let phone = null; const two = async () => { if (!phone) { phone = await (await b.newContext({ ...devices["iPhone 13"] })).newPage(); watch(phone, "手機"); await phone.goto(web); await until(phone, () => SD.app.ready); } return phone; };
  const pads = {}, more = async (name) => { if (!pads[name]) { pads[name] = await (await b.newContext({ ...devices[name] })).newPage(); watch(pads[name], name); await pads[name].goto(pages); await until(pads[name], () => SD.app.ready); } return pads[name]; };
  let bad = 0; const only = process.argv[2] || "99", want = (k) => (/,/.test(only) ? only.split(",").includes(String(k + 1)) : k < +only);      /* 只跑前幾項，或挑幾項：1,2,26 */
  for (const [name, f] of steps.filter((x, k) => want(k))) { const t = Date.now(); try { await f(p, two, more); console.log("過", ((Date.now() - t) / 1000).toFixed(1) + "s", name); } catch (e) { bad++; console.log("沒過", name, "\n   ", String(e.message || e).split("\n").slice(0, 40).join("\n    ")); for (const [q, n] of [[p, "沒過"], [phone, "沒過-手機"], [pads["iPad Mini"], "沒過-平板"]]) if (q) { await q.screenshot({ path: path.join(dir, n + ".png") }).catch(() => {}); console.log("    畫面在", path.join(dir, n + ".png"), await app(q, async () => JSON.stringify({ film: SD.app.film.id + SD.app.film.title, left: (await SD.box.all("doc")).filter((d) => /^F(?!000)|^library$/.test(d.id) && (d.dirty || !d.rev)).map((d) => ({ id: d.id, rev: d.rev, dirty: d.dirty })), asks: ((document.querySelector("dialog") || {}).innerText || "").slice(0, 60), home: SD.app.home, out: SD.app.out.length, toast: SD.app.toast && SD.app.toast.text })).catch(() => "")); } break; } }
  if (errs.length) { bad++; console.log("網頁有錯：", errs.slice(0, 5)); }
  await b.close(); site.close(); await stop().catch(() => host.kill());
  if (bad) { console.log(fs.readFileSync(path.join(dir, "home", "logs", "home.log"), "utf8").split("\n").slice(-30).join("\n")); process.exit(1); }
  fs.rmSync(dir, { recursive: true, force: true }); console.log("全部都過");
})().catch((e) => { console.error(e); if (host) host.kill(); process.exit(1); });

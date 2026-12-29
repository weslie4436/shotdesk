/* 用真的瀏覽器走一遍主要流程。跑法：node tests/ui.js（需要 playwright）。
   檢查的是「使用者做一件事，結果對不對」，不檢查長相。 */
const { chromium } = require("playwright");
const http = require("http"), fs = require("fs"), path = require("path"), assert = require("assert");
const ROOT = path.join(__dirname, "..");
const MIME = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".mp4": "video/mp4", ".m4a": "audio/mp4", ".json": "application/json" };
const srv = http.createServer((q, r) => {
  const p = path.join(ROOT, decodeURIComponent(q.url.split("?")[0]).replace(/\/$/, "/index.html"));
  fs.readFile(p, (e, b) => {
    if (e) { r.writeHead(404); return r.end(); }
    const m = /bytes=(\d+)-(\d*)/.exec(q.headers.range || ""), h = { "Content-Type": MIME[path.extname(p)] || "application/octet-stream", "Accept-Ranges": "bytes" };
    if (m) { const a = +m[1], z = m[2] ? +m[2] : b.length - 1; r.writeHead(206, { ...h, "Content-Range": `bytes ${a}-${z}/${b.length}`, "Content-Length": z - a + 1 }); return r.end(b.subarray(a, z + 1)); }
    r.writeHead(200, h); r.end(b);
  });
});
/* 現做一張灰色的 PNG 當作上傳的圖 */
const makePng = (w, h) => {
  const zlib = require("zlib"), chunk = (t, d) => { const b = Buffer.concat([Buffer.from(t), d]), o = Buffer.alloc(8 + b.length); o.writeUInt32BE(d.length, 0); b.copy(o, 4); o.writeUInt32BE(zlib.crc32(b), 4 + b.length); return o; };
  const head = Buffer.alloc(13); head.writeUInt32BE(w, 0); head.writeUInt32BE(h, 4); head[8] = 8; head[9] = 0;
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk("IHDR", head), chunk("IDAT", zlib.deflateSync(Buffer.concat(Array(h).fill(Buffer.concat([Buffer.alloc(1), Buffer.alloc(w, 120)]))))), chunk("IEND", Buffer.alloc(0))]);
};
/* 現做一段靜音的 WAV */
const makeWav = (sec) => {
  const n = Math.round(sec * 16000) * 2, b = Buffer.alloc(44 + n);
  b.write("RIFF", 0); b.writeUInt32LE(36 + n, 4); b.write("WAVEfmt ", 8); b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22); b.writeUInt32LE(16000, 24); b.writeUInt32LE(32000, 28); b.writeUInt16LE(2, 32); b.writeUInt16LE(16, 34); b.write("data", 36); b.writeUInt32LE(n, 40);
  return b;
};
const steps = [];
const step = (name, f) => steps.push([name, f]);
const nav = (p, name) => p.click(`.nav button[title="${name}"]`);
const app = (p, f, a) => p.evaluate(f, a);
const waitDraw = (p) => p.evaluate(() => new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok))));

step("打開是示範片，六個板都點得開", async (p) => {
  for (const n of ["聲音軌", "選角", "首尾幀", "佇列", "挑片", "分鏡"]) { await nav(p, n); await waitDraw(p); assert(await p.isVisible(".main"), n); }
  assert.equal(await p.locator(".shots tbody tr").count(), 4);
});
step("選角：身高線畫在真的高度上", async (p) => {
  await nav(p, "選角"); await waitDraw(p);
  const r = await app(p, () => { const im = [...document.querySelectorAll(".lineup button img")].map((x) => x.getBoundingClientRect()), base = im[0].bottom, h = im[0].height; return [...document.querySelectorAll(".lineup .cm")].map((x, k) => [150 + k * 10, ((base - x.getBoundingClientRect().top) / h) * 200]); });
  for (const [cm, at] of r) assert(Math.abs(cm - at) < 1.2, `${cm} 公分的線畫在 ${at.toFixed(1)}`);
});
step("佇列：一格一支，拿掉一支格子就少一個；開跑後看得到進度", async (p) => {
  await nav(p, "佇列"); await waitDraw(p);
  const n = () => app(p, () => document.querySelectorAll(".cells i:not(.free)").length), want = await app(p, () => SD.tonight(SD.app.film, SD.app.takes, SD.app.jobs).length);
  assert.equal(await n(), want); assert.equal(await p.innerText(".hero .digits"), String(want));
  await p.locator('.queue button[title="今晚不跑這支"]').last().click(); await waitDraw(p); assert.equal(await n(), want - 1); await p.click(".toast button"); await waitDraw(p); assert.equal(await n(), want);
  await app(p, () => { const A = SD.app, s = A.film.scenes[0]; A.home.run = { since: Date.now() - 3600000 }; A.jobs.push({ id: "J1", kind: "video", state: "running", scene: s.id, cut: "C040", progress: 0.4, left: 5 }); A.takes.push({ id: "F000_SC03_C010_T01", scene: "SC03", cut: "C010", state: "done", made: Date.now() - 1000, frames: 124 }); A.jobRev++; A.takeRev++; SD.draw(); }); await waitDraw(p);
  assert.equal(await p.locator(".cells .done").count(), 1); assert.equal(await p.locator(".cells .run").count(), 1); assert.match(await p.innerText(".hero"), /1.*拍好了/s);
  if (process.env.SHOT_RUN) await p.screenshot({ path: process.env.SHOT_RUN });
  await app(p, () => { const A = SD.app; A.home.run = null; A.jobs = A.jobs.filter((j) => j.id !== "J1"); A.takes = A.takes.filter((t) => t.id !== "F000_SC03_C010_T01"); A.jobRev++; A.takeRev++; SD.draw(); });
});
step("挑片：播放會同步，按通過後那個 cut 變通過，可以復原", async (p) => {
  await nav(p, "挑片"); await app(p, () => SD.go({ scene: "SC01", cut: "C020", take: "" })); await waitDraw(p);
  await p.waitForFunction(() => [...document.querySelectorAll(".takes video")].length === 2 && [...document.querySelectorAll(".takes video")].every((v) => v.readyState >= 2));
  await p.keyboard.press("Space"); await p.waitForTimeout(900);
  const t = await app(p, () => [...document.querySelectorAll(".takes video")].map((v) => v.currentTime));
  assert(t[0] > 0.3 && Math.abs(t[0] - t[1]) < 0.12, "兩支沒有同步：" + t);
  await p.keyboard.press("Space"); await p.click("text=就用這支"); await waitDraw(p);
  assert.equal(await app(p, () => SD.stateOf(SD.app.film.scenes[0], 1).key), "pass");
  await p.click(".toast button"); await waitDraw(p);
  assert.equal(await app(p, () => SD.stateOf(SD.app.film.scenes[0], 1).key), "review");
});
step("挑片：機器說哪裡怪，點一下就跳到那一格，還有前後並排的圖", async (p) => {
  await app(p, () => SD.go({ scene: "SC01", cut: "C010", take: "F000_SC01_C010_T01" })); await waitDraw(p);
  await p.waitForFunction(() => [...document.querySelectorAll(".takes video")].length === 2 && [...document.querySelectorAll(".takes video")].every((v) => v.readyState >= 2));
  assert.equal(await p.locator(".qa li.warn").count(), 2); assert.equal(await p.locator(".scrub .track i").count(), 2);
  await p.click(".qa button.txt >> nth=1"); await p.waitForTimeout(250);
  assert(Math.abs(await app(p, () => document.querySelector(".takes video").currentTime) - 3) < 0.03);
  await p.waitForFunction(() => [...document.querySelectorAll(".qa figure img")].every((x) => x.complete && x.naturalWidth > 300));
  await p.click(".sheet button"); await waitDraw(p); assert(await p.isVisible("dialog img")); await p.click("dialog >> text=關閉"); await waitDraw(p); assert.equal(await p.locator("dialog").count(), 0);
  await app(p, () => SD.go({ scene: "SC01", cut: "C020", take: "" })); await waitDraw(p);
});
step("挑片：兩支都判不行，cut 變失敗，會出現修法", async (p) => {
  await p.click("text=臉漂移"); await waitDraw(p); assert(await p.isVisible("text=先換一張臉更清楚的首幀"));
  await app(p, () => SD.go({ take: "F000_SC01_C020_T02" })); await p.click("text=嘴型不同步"); await waitDraw(p);
  assert.equal(await app(p, () => SD.stateOf(SD.app.film.scenes[0], 1).key), "fail");
});
step("接起來看：三段會一段接一段播下去", async (p) => {
  await app(p, () => SD.go({ scene: "SC05", cut: "C020", take: "" })); await p.click("text=接起來看"); await waitDraw(p); await p.click("text=從前一個 cut 開始播");
  await p.waitForFunction(() => { const b = document.querySelector('.scrub button[aria-pressed="true"]'); return b && b.textContent.startsWith("C020"); }, null, { timeout: 9000 });
  await p.click("text=並排比");
});
step("前半段好、後半段壞：留下前面，後面變成新的 cut 接著拍；反悔就全部復原", async (p) => {
  await app(p, () => SD.go({ scene: "SC05", cut: "C010", take: "" })); await waitDraw(p);
  await p.waitForFunction(() => { const v = document.querySelector(".takes video"); return v && v.readyState >= 2; });
  const now = () => app(p, () => { const s = SD.scene(), i = s.cuts.findIndex((c) => c.id === "C010"), a = s.cuts[i], b = s.cuts[i + 1]; return { n: s.cuts.length, out: a.out, len: +(a.out - a.in).toFixed(2), state: SD.stateOf(s, i).key, changed: SD.stateOf(s, i).changed, next: { id: b.id, act: b.act === a.act, link: b.link, in: b.in }, missing: SD.missing(s, i + 1, SD.app.takes), who: SD.app.takes.map((t) => t.id + t.verdict).join() }; });
  const was = await now();
  await p.click("text=只留到現在這一格"); await waitDraw(p); assert(await p.isVisible("text=前面至少留 1 秒")); assert.deepEqual(await now(), was);
  const keep = async () => { await p.locator("[data-scrub]").evaluate((e) => { e.value = 47; e.dispatchEvent(new Event("input", { bubbles: true })); }); await waitDraw(p); await p.click("text=只留到現在這一格"); await waitDraw(p); };
  await keep();
  const got = await now(); assert.equal(got.n, was.n + 1); assert.equal(got.len, 2); assert.deepEqual([got.state, got.changed], ["pass", false]);
  assert.deepEqual([got.next.act, got.next.link, got.next.in], [true, "take", got.out]); assert(!got.missing.includes("動作") && !got.missing.some((x) => /前一個 cut/.test(x)), got.missing.join());
  assert(await p.isVisible("text=片子裡只用這支的前 2.0 秒"));
  await p.click("text=復原"); await waitDraw(p); assert.deepEqual(await now(), was);
  await keep(); await p.click("text=接起來看"); await waitDraw(p); await p.click(`.scrub >> text=C010`); const t0 = Date.now();      /* 播到剪掉的地方就換下一段，不會播完整支 */
  await p.waitForFunction(() => { const b = document.querySelector('.scrub button[aria-pressed="true"]'); return b && !b.textContent.startsWith("C010"); }, null, { timeout: 6000 }); assert(Date.now() - t0 < 3500, "播了 " + (Date.now() - t0));
  await p.click("text=並排比");
});
step("開新片：寫劇本，排時間，切成 3 到 5 秒", async (p) => {
  await p.click('.topbar button[title="換片、開新片、匯出"]'); await p.fill('dialog input[aria-label="片名"]', "測試片"); await p.click("dialog >> text=開始"); await waitDraw(p);
  await p.waitForFunction(() => SD.app.film.id === "F001");
  await p.fill('.script textarea', "△ 她把門推開，探頭看了一下。\n小美（小聲）：有人在嗎？我是來拿昨天忘記的外套。\n老闆（畫面外左邊）：在後面，自己進來拿就好。\n（嘆一口氣）\n小美（累）：好，謝謝，那我自己找喔。");
  await p.click("text=照劇本排時間"); await waitDraw(p);
  const s = await app(p, () => { const x = SD.scene(); return { lines: x.lines.length, cuts: x.cuts.map((c) => c.out - c.in), face: x.lines[1].face, how: x.lines[0].how }; });
  assert.equal(s.lines, 4); assert.equal(s.face, "offl"); assert.equal(s.how, "whisper");
  assert(s.cuts.every((d) => d >= 2 && d <= 5.3), "切點不對：" + s.cuts);
});
step("改台詞會重估秒數，後面的跟著移；復原回得來", async (p) => {
  const was = await app(p, () => SD.scene().lines.map((l) => l.at));
  await p.click(".lines tbody tr:nth-child(1)"); await p.fill(".insp textarea", "有人在嗎？我是來拿昨天忘記的外套，還有我的雨傘跟便當盒，應該都放在櫃台旁邊。"); await waitDraw(p);
  const now = await app(p, () => SD.scene().lines.map((l) => l.at));
  assert(now[1] > was[1] + 1, "後面的台詞沒有跟著移");
  await p.click('.topbar button[title^="復原"]'); await waitDraw(p);
  assert.deepEqual(await app(p, () => SD.scene().lines.map((l) => l.at)), was);
});
step("拖切點", async (p) => {
  const a = await app(p, () => SD.scene().cuts[0].out), b = await p.locator(".knife").first().boundingBox();
  await p.mouse.move(b.x + b.width / 2, b.y + 30); await p.mouse.down(); await p.mouse.move(b.x + b.width / 2 + 40, b.y + 30, { steps: 6 }); await p.mouse.up(); await waitDraw(p);
  const c = await app(p, () => [SD.scene().cuts[0].out, SD.scene().cuts[1].in]);
  assert(c[0] > a + 0.3, "切點沒動"); assert.equal(c[0], c[1]);
});
step("首尾幀：傳圖、接前一個 cut 的尾幀", async (p) => {
  await nav(p, "首尾幀"); await waitDraw(p);
  const png = makePng(90, 160);
  const [f] = await Promise.all([p.waitForEvent("filechooser"), p.locator('.duo button[title="傳一張圖"]').nth(1).click()]);
  await f.setFiles({ name: "尾幀.png", mimeType: "image/png", buffer: png });
  await p.waitForFunction(() => !!SD.scene().cuts[0].last);
  await app(p, () => SD.go({ cut: "C020" })); await waitDraw(p);
  const r = await app(p, () => ({ link: SD.scene().cuts[1].link, first: SD.firstOf(SD.scene(), 1).id, last: SD.scene().cuts[0].last }));
  assert.equal(r.link, "still"); assert.equal(r.first, r.last);
});
step("重新整理之後東西還在", async (p) => {
  await p.waitForTimeout(700); await p.reload(); await p.waitForFunction(() => window.SD && SD.app.ready && document.querySelector(".nav button"));
  const r = await app(p, () => ({ id: SD.app.film.id, title: SD.app.film.title, last: SD.scene().cuts[0].last }));
  assert.equal(r.id, "F001"); assert.equal(r.title, "測試片"); assert(r.last);
  await p.waitForFunction(() => { const i = document.querySelector(".rail img"); return i && i.src.startsWith("blob:"); });
});
step("匯出再匯入，變成另一支片，圖也在", async (p) => {
  const id = await app(p, async () => { const b = (await SD.exportFilm()).file; await SD.importFilm(new File([b], "x.shotdesk")); const m = SD.scene().cuts[0].last; return { id: SD.app.film.id, m, has: !!(await SD.box.get("blob", m)) }; });
  assert.equal(id.id, "F002"); assert(id.m.startsWith("F002_")); assert(id.has);
});
step("沒有電腦的時候，交代機器的事會先記著", async (p) => {
  await nav(p, "首尾幀"); await waitDraw(p); await p.locator("text=請機器出 4 張").first().click(); await nav(p, "佇列"); await waitDraw(p);
  assert(await p.isVisible("text=出靜圖")); assert.equal(await app(p, () => SD.app.out.length), 1);
});
step("拍過的 cut 號碼不再用：合併、切開、重排，都不會接到舊的片和判定", async (p) => {
  await nav(p, "分鏡"); const id = await app(p, () => { const s = SD.scene(), id = s.cuts[1].id, A = SD.app; A.takes.push({ id: `${A.film.id}_${s.id}_${id}_T01`, film: A.film.id, scene: s.id, cut: id, n: 1, state: "done", verdict: "pass", frames: 124, made: 1 }); A.takeRev++; SD.go({ cut: s.cuts[0].id }); return id; }); await waitDraw(p);
  await p.click("text=跟下一個合併"); await waitDraw(p); await p.click("text=從中間切開"); await waitDraw(p);
  const cuts = () => app(p, () => SD.scene().cuts.map((c, i) => [c.id, SD.stateOf(SD.scene(), i).key])); let now = await cuts(); assert(now.length > 1 && !now.some(([c, s]) => c === id || s === "pass"), "切開：" + now);
  await nav(p, "聲音軌"); await p.click(".tabs >> text=劇本").catch(() => {}); await p.click("text=照劇本排時間"); await p.click("dialog >> text=/^重排$/"); await waitDraw(p);
  now = await cuts(); assert(now.length > 1 && !now.some(([c, s]) => c === id || s === "pass"), "重排：" + now);
});
step("刪掉的片，號碼不會給下一支", async (p) => {
  const id = await app(p, async () => { const was = SD.app.film.id; await SD.dropFilm(was); await SD.newFilm("下一支"); return [was, SD.app.film.id]; }); assert.deepEqual(id, ["F002", "F003"]);
});
step("家裡不收的格式先轉好：GIF 變 JPG，沒看過的錄音變 WAV", async (p) => {
  const r = await app(p, async (wav) => {
    const bytes = (b) => Uint8Array.from(atob(b), (c) => c.charCodeAt(0)), kind = async (id) => [SD.app.media.get(id).type, (await SD.box.get("blob", id)).type];
    const pic = await SD.addPicture("F003_SC01_C010", new File([bytes("R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7")], "x.gif", { type: "image/gif" }));
    const own = await SD.addPicture("F003_SC01_C010", new File([bytes(wav.png)], "x.png", { type: "image/png" })), snd = await SD.addSound("F003_SC01_L010", new Blob([bytes(wav.wav)], { type: "audio/x-caf" }));
    return { pic: await kind(pic), own: await kind(own), snd: await kind(snd.id), dur: snd.dur };
  }, { png: makePng(60, 90).toString("base64"), wav: makeWav(1.5).toString("base64") });
  assert.deepEqual(r, { pic: ["image/jpeg", "image/jpeg"], own: ["image/png", "image/png"], snd: ["audio/wav", "audio/wav"], dur: 1.5 });
});
step("同一台開兩個分頁：一頁改了另一頁跟著變，按復原也不會把那邊改的洗掉", async (p) => {
  await app(p, () => SD.flush()); const q = await p.context().newPage(); await q.goto(p.url()); await q.waitForFunction(() => window.SD && SD.app.ready && SD.app.film.id === "F003");
  await app(q, () => SD.edit("改片名", (f) => { f.title = "右邊改的"; })); await p.waitForFunction(() => SD.app.film.title === "右邊改的");
  await app(p, () => SD.edit("寫劇本", (f) => { f.scenes[0].script = "左邊寫的"; })); await q.waitForFunction(() => SD.app.film.scenes[0].script === "左邊寫的" && SD.app.film.title === "右邊改的");
  await app(q, () => SD.undo()); await p.waitForTimeout(600); for (const x of [p, q]) assert.deepEqual(await app(x, () => [SD.app.film.title, SD.app.film.scenes[0].script]), ["右邊改的", "左邊寫的"]);
  const d = await app(p, async () => (await SD.box.get("doc", "F003")).doc); assert.deepEqual([d.title, d.scenes[0].script], ["右邊改的", "左邊寫的"]); await q.close();
});

(async () => {
  await new Promise((ok) => srv.listen(0, ok));
  const b = await chromium.launch({ args: ["--autoplay-policy=no-user-gesture-required"] }), c = await b.newContext({ viewport: { width: 1440, height: 860 }, locale: "zh-TW" }), p = await c.newPage(), bad = [];
  p.on("pageerror", (e) => bad.push(e.message)); p.on("console", (m) => m.type() === "error" && bad.push(m.text()));
  await p.goto(`http://localhost:${srv.address().port}/`); await p.waitForFunction(() => window.SD && SD.app.ready && document.querySelector(".nav button"));
  let fail = 0;
  for (const [name, f] of steps) { try { await f(p); console.log("過", name); } catch (e) { fail++; console.log("沒過", name, "\n   ", e.message.split("\n").slice(0, 4).join("\n    ")); if (process.env.SHOT) await p.screenshot({ path: process.env.SHOT }); } }
  if (bad.length) { fail++; console.log("網頁錯誤：\n" + bad.slice(0, 10).join("\n")); }
  await b.close(); srv.close(); console.log(fail ? `有 ${fail} 項沒過` : `${steps.length} 項都過`); process.exit(fail ? 1 : 0);
})();

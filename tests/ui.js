/* 用真的瀏覽器走一遍主要流程。跑法：node tests/ui.js（需要 playwright）。後面加幾個字只跑名字裡有那些字的，例如 node tests/ui.js "選角|服裝庫"。
   檢查的是「使用者做一件事，結果對不對」，不檢查長相。 */
const { chromium, devices } = require("playwright");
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
/* 網頁是下一格才重畫，所以要等它出現，不能當下就問 */
const see = (p, what) => p.waitForSelector(what, { timeout: 5000 });
const waitDraw = (p) => p.evaluate(() => new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok))));

step("打開是示範片，每一頁都點得開", async (p) => {
  /* 從點下去那一格開始看：圖還沒好的時候可以空著，不能閃破圖 */
  await app(p, () => { window.torn = new Set(); (function look() { for (const i of document.querySelectorAll("img")) if (i.complete && !i.naturalWidth && getComputedStyle(i).visibility !== "hidden") torn.add(SD.app.ui.board + "：" + (i.alt || i.className)); if (window.torn) requestAnimationFrame(look); })(); });
  for (const n of ["寫戲", "聽聲音", "選角", "挑首尾幀", "佇列", "挑片", "進階設定", "分鏡"]) { await nav(p, n); await waitDraw(p); await see(p, ".main"); await p.waitForTimeout(250); }
  assert.deepEqual(await app(p, () => { const l = [...window.torn]; window.torn = null; return l; }), []);
  assert.equal(await p.locator(".shots tbody tr").count(), 4);
});
step("示範片只改了選角、沒動片子，下次打開也還在", async (p) => {
  await app(p, () => SD.resetDemo()); const was = await app(p, () => SD.app.lib.people[0].note || ""); await app(p, () => SD.editLib("改備註", (l) => { l.people[0].note = "眉毛再淡一點"; }, "note"));
  await app(p, () => SD.flush()); await p.reload(); await p.waitForFunction(() => window.SD && SD.app && SD.app.ready); assert.equal(await app(p, () => SD.app.lib.people[0].note), "眉毛再淡一點");
  await app(p, () => SD.resetDemo()); assert.equal(await app(p, () => SD.app.lib.people[0].note || ""), was); await nav(p, "分鏡"); await waitDraw(p);
});
step("選角：身高線畫在真的高度上", async (p) => {
  await nav(p, "選角"); await waitDraw(p);
  const r = await app(p, () => { const im = [...document.querySelectorAll(".lineup button img")].map((x) => x.getBoundingClientRect()), base = im[0].bottom, h = im[0].height; return [...document.querySelectorAll(".lineup .cm")].map((x, k) => [150 + k * 10, ((base - x.getBoundingClientRect().top) / h) * 200]); });
  for (const [cm, at] of r) assert(Math.abs(cm - at) < 1.2, `${cm} 公分的線畫在 ${at.toFixed(1)}`);
});
step("選角：名字是流水號的，別名用小字跟在旁邊；沒寫別名的跟以前一樣", async (p) => {
  await app(p, () => { SD.editLib("流水號", (l) => l.people.slice(0, 3).forEach((x, k) => Object.assign(x, { name: "F00" + (k + 1), alias: ["綠色圍巾的圖書館員", "", "甲乙"][k] }))); SD.go({ board: "people", tab: "people", person: SD.app.lib.people[0].id }); }); await waitDraw(p);
  const r = await app(p, () => [...document.querySelectorAll(".lineup button")].filter((b) => b.title.startsWith("F00")).sort((a, b) => (a.title < b.title ? -1 : 1)).map((b) => { const low = document.querySelector(".lineup").getBoundingClientRect().bottom, id = b.querySelector(".id"); return [id.innerText.split("\n").filter((x) => x && !/^\d+$/.test(x)).join("|"), b.title.replace(/ [\d.]+ 公分$/, ""), id.getBoundingClientRect().bottom <= low + 1]; }));
  assert.deepEqual(r, [["F001|綠色圍巾的圖書館員", "F001 綠色圍巾的圖書館員", true], ["F002", "F002", true], ["F003|甲乙", "F003 甲乙", true]]); assert.match(await p.innerText(".body"), /F001\s*綠色圍巾的圖書館員/);
  await app(p, () => SD.undo()); await waitDraw(p); assert.equal(await app(p, () => SD.app.lib.people.some((x) => x.alias)), false);
});
step("選角：每個人的身高、哪一種體型、胸圍第幾級都寫在名字下面，跟著滑桿變", async (p) => {
  const line = async (body, more = {}) => { await app(p, ([body, more]) => { const SD = window.SD, t = SD.R.bodies.find((x) => x.key === body && x.sex === (more.sex || "F")); SD.editLib("試身材", (l) => Object.assign(l.people[0], { sex: "F", age: null, height: 165, local: false }, more, { build: { ...(t ? t.build : {}), ...more.build } })); SD.go({ board: "people", tab: "people", person: SD.app.lib.people[0].id }); }, [body, more]); await waitDraw(p); return p.innerText(".body h2 + p"); };
  assert.equal(await line("slim", { local: true }), "女，165 公分，很瘦、骨感，胸圍等級 1（小），身材定案"); assert.equal(await line("hour"), "女，165 公分，上下寬、腰細，胸圍等級 4（偏大）");
  assert.equal(await line("hour", { build: { bust: 1.5 } }), "女，165 公分，體型單獨調過，胸圍等級 5（大）"); assert.equal(await line(""), "女，165 公分，胸圍等級 3（中等）"); assert.equal(await line("old", { sex: "M" }), "男，165 公分，瘦小、駝背，胸圍等級 1（小）");
  for (let i = 0; i < 5; i++) await app(p, () => SD.undo()); await waitDraw(p);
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
step("進階設定：平常鎖著只有字，解鎖才改得到；分鏡裡那幾個開關也跟著收起來", async (p) => {
  const can = () => p.locator(".opts button:not(.txt), .opts input, .opts select").count(), row = (name) => p.locator(".opt", { has: p.locator(`.k:text-is("${name}")`) }), tonight = () => app(p, () => SD.tonight(SD.app.film, SD.app.takes, SD.app.jobs).length);
  await app(p, () => { const A = SD.app, H = SD.home; window.keep = { on: H.on, night: H.night, set: { ...A.night }, fast: A.home.fast, film: SD.copy(A.film) }; window.sent = []; H.night = (k) => sent.push(k); }); await nav(p, "進階設定"); await waitDraw(p);
  assert.equal(await can(), 0, "鎖著的時候不該有可以改的東西"); assert.match(await row("每個 cut 一晚拍幾支").innerText(), /2 支[^]*1 個 cut 自己設了支數/);
  await nav(p, "分鏡"); await app(p, () => SD.go({ scene: "SC02", cut: "C020" })); await waitDraw(p); assert.equal(await p.locator(".side .field", { hasText: "拍法" }).count(), 0); assert.match(await p.innerText(".side"), /另外設過：一晚 3 支/); const before = await tonight();
  await p.click('.side p >> text="改"'); await waitDraw(p); assert.equal(await p.locator(".side .field", { hasText: "拍法" }).count(), 1); assert.equal(await p.locator(".side .field", { hasText: "一晚拍幾支" }).locator("select").inputValue(), "3");
  await nav(p, "進階設定"); await waitDraw(p); assert(await can() > 10); await app(p, () => { SD.home.on = () => true; keep.call = SD.home.call; SD.home.call = async () => { throw new Error("問不到"); }; }); await row("每個 cut 一晚拍幾支").locator('button:text-is("3")').click(); await waitDraw(p);
  assert.deepEqual(await app(p, () => [SD.app.night.takes, sent]), [3, [["takes"]]], "只送改過的那一項"); assert(await tonight() > before); assert.match(await row("每個 cut 一晚拍幾支").innerText(), /原本：2 支/); assert.equal(await row("同樣的設定最多拍幾支").locator('button:text-is("2")').count(), 0, "上限不能比一晚的支數少");
  await p.click("text=全部照這裡"); await waitDraw(p); assert.equal(await app(p, () => SD.app.film.scenes.flatMap((x) => x.cuts).filter((c) => c.takes && !c.all).length), 0); await p.click(".toast button"); await waitDraw(p); assert.equal(await app(p, () => SD.app.film.scenes.flatMap((x) => x.cuts).filter((c) => c.takes && !c.all).length), 1);
  await row("檢查說明顯壞掉的").locator("text=不補").click(); await row("省步驟加速").locator('button:text-is("關")').click(); const box = row("每支走幾步").locator("input"); await box.fill("99"); await app(p, () => SD.draw()); await waitDraw(p); assert.equal(await box.inputValue(), "99", "打到一半，畫面更新不能把字蓋掉"); await p.keyboard.press("Tab"); await waitDraw(p); assert.deepEqual(await app(p, () => { const n = SD.app.night; return [n.again, n.cache, n.steps]; }), [false, false, 40]);
  const mend = row("拍完自動修補"); assert.match(await mend.innerText(), /都修[^]*只貼字[^]*不修/); await mend.locator('button:text-is("只貼字")').click(); await waitDraw(p); assert.deepEqual(await app(p, () => [SD.app.night.mend, sent[sent.length - 1]]), ["text", ["mend"]]); assert.match(await mend.innerText(), /原本：都修/);
  await p.click("text=恢復原本的"); await waitDraw(p); assert.deepEqual(await app(p, () => { const n = SD.app.night; return [n.takes, n.tries, n.again, n.cache, n.steps, n.mend]; }), [2, 3, true, true, 20, "all"]);
  await p.click("text=鎖起來"); await waitDraw(p); assert.equal(await can(), 0);
});
step("快速預覽：在進階設定選，佇列看得到今晚怎麼拍；檔案沒抓會講；挑片看得出哪支是預覽", async (p) => {
  const row = p.locator(".opt", { has: p.locator('.k:text-is("第 1 輪先用快速預覽")') }), side = () => p.innerText(".side"), at = async (have) => { await app(p, (k) => { SD.app.home.fast = k; SD.draw(); }, have); await waitDraw(p); };
  await app(p, () => SD.go({ board: "setup", adv: true })); await at(["flash", "turbo"]); await row.locator("text=加速外掛").click(); await waitDraw(p); assert.deepEqual(await app(p, () => [SD.app.night.fast, SD.app.night.by, sent.pop()]), [true, "turbo", ["fast", "by"]]); assert.doesNotMatch(await row.innerText(), /還沒抓/);
  await at(["flash"]); assert.match(await row.innerText(), /檔案還沒抓[^]*照正常的拍/); await nav(p, "佇列"); await waitDraw(p); assert.match(await side(), /每個 cut 一晚拍 2 支。[^]*加速外掛 還沒抓，今晚會照正常的拍/); await at(["turbo"]); assert.match(await side(), /一晚拍 2 支，第 1 輪先用快速預覽（加速外掛）/);
  await app(p, () => SD.go({ board: "setup" })); await waitDraw(p); await row.locator('button:text-is("不用")').click(); await waitDraw(p); assert.equal(await app(p, () => SD.app.night.fast), false);
  await app(p, () => { const A = SD.app; Object.assign(SD.home, { on: keep.on, night: keep.night, call: keep.call }); A.night = keep.set; A.home.fast = keep.fast; A.takes.find((t) => t.cut === "C020").fast = "flash"; SD.go({ adv: false, board: "pick", scene: "SC01", cut: "C020", take: "" }); }); await waitDraw(p);
  assert.deepEqual(await p.locator(".takes .lab").allInnerTexts(), ["第 1 支，預覽", "第 2 支"]); assert.match(await side(), /快速預覽版拍的/);
  await app(p, () => { delete SD.app.takes.find((t) => t.cut === "C020").fast; SD.draw(); });
});
step("進階設定：換模型。沒連家裡只看得到清單；連上就送出去換，填錯會講原因，抓的時候看得到進度", async (p) => {
  const row = (name) => p.locator(".opt", { has: p.locator(`.k:text-is("${name}")`) }), text = () => p.innerText(".opts");
  await app(p, () => SD.go({ board: "setup", adv: true })); await p.waitForFunction(() => SD.app.models && SD.app.models.roles && !SD.app.models.home); await waitDraw(p); assert.match(await text(), /電腦接上後才能換[^]*首尾幀影片[^]*H3 主線[^]*來源 Comfy-Org\/MiniMax-H3/); for (const k of ["看構圖的靜圖", "正式的靜圖"]) assert.equal(await row(k).locator("select").isDisabled(), true);
  await app(p, () => {
    const one = (v, name, gb, lack, more) => ({ v, name, why: "", own: false, gb, lack, have: !lack, login: false, by: [], pages: ["someone/" + v], lic: ["某授權：照原文"], ...more }), seat = (key, name, own, now, list) => ({ key, name, why: "做什麼用的", own, to: "F:\\shotdesk\\models\\" + key, now, say: "", note: "", list });
    window.back = { on: SD.home.on, call: SD.home.call }; window.asked = [];
    window.fake = { roles: [seat("fl", "首尾幀影片", "file", "main", [one("main", "H3 主線", 21, 0), one("small", "HyperFlow", 16, 16)]), seat("writer", "本地副導", "ollama", "gemma12", [one("gemma12", "Gemma 4 12B", 8, 0)])], later: [], free: 300, get: { on: false } };
    SD.home.on = () => true; SD.home.call = async (m, path, body) => {
      asked.push([m, path, body]); const f = window.fake;
      if (m === "PUT") { const r = f.roles.find((x) => x.key === body.role); if (/bad/.test(body.value)) throw new Error("這個網址不是 .safetensors 檔"); r.now = body.value; if (!r.list.some((x) => x.v === body.value)) r.list.push(one(body.value, body.value, 0, 0, { own: true, have: false, pages: [], lic: [] })); }
      if (path === "/api/fetch") f.get = { on: true, name: "HyperFlow", got: 4e9, bytes: 16e9, speed: 25e6 };
      return JSON.parse(JSON.stringify(path === "/api/fetch" ? { get: f.get } : f));
    }; SD.draw();
  });
  await p.waitForFunction(() => SD.app.models.home); await waitDraw(p); assert.match(await row("首尾幀影片").innerText(), /抓好了/); assert.equal(await p.locator('.opts button:has-text("現在抓")').count(), 0);
  await row("首尾幀影片").locator("select").selectOption("small"); await p.waitForFunction(() => /還沒抓，16 GB/.test(document.querySelector(".opts").innerText)); assert.deepEqual(await app(p, () => asked.filter((x) => x[0] === "PUT")), [["PUT", "/api/models", { role: "fl", value: "small" }]]);
  await p.click('.opts button:has-text("現在抓，還差 16 GB")'); await p.waitForFunction(() => /正在抓 HyperFlow，4 GB／16 GB，每秒 25 MB/.test(document.querySelector(".opts").innerText));
  await row("本地副導").locator("select").selectOption("+"); await waitDraw(p); const own = row("本地副導").locator('input[aria-label="要用哪一顆"]'); await own.fill("bad 一個"); await own.press("Enter"); await p.waitForFunction(() => /不是 \.safetensors 檔/.test(document.querySelector(".opts").innerText)); assert.equal(await own.inputValue(), "bad 一個", "打的字要留著讓他改");
  await own.fill("someone/other:12b"); await row("本地副導").locator("text=用這個").click(); await p.waitForFunction(() => !document.querySelector('input[aria-label="要用哪一顆"]')); assert.equal(await row("本地副導").locator("select").inputValue(), "someone/other:12b");
  await app(p, () => { Object.assign(SD.home, window.back); SD.app.models = null; SD.go({ adv: false, board: "board", scene: "SC01", cut: "" }); }); await waitDraw(p);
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
  await p.click(".sheet button"); await waitDraw(p); await see(p, "dialog img"); await p.click("dialog >> text=關閉"); await waitDraw(p); assert.equal(await p.locator("dialog").count(), 0);
  await app(p, () => SD.go({ scene: "SC01", cut: "C020", take: "" })); await waitDraw(p);
});
step("挑片：主機修過的先放修過的，切回原本的，片子裡就用原本的；檢查結果跟著換", async (p) => {
  const id = "F000_SC01_C010_T01", sec = p.locator(".side .sec", { hasText: "主機修過" }), src = () => app(p, () => document.querySelector(".take.on video").src.split("/").pop()), cut = () => app(p, () => SD.app.film.scenes[0].cuts[0].raw || null), labs = () => p.locator(".takes .lab").allInnerTexts();
  await app(p, (id) => { const A = SD.app, t = A.takes.find((x) => x.id === id), other = A.takes.find((x) => x.id === "F000_SC01_C010_T02"); window.keepFix = t.fix;
    t.fix = { id: id + "_fix01", own: id + "_fix01", key: "a.b", url: other.url, did: [{ key: "text", text: "背景螢幕貼上去了" }, { key: "scene", text: "2.0 秒起，左邊的背景自己變了，蓋回開頭的樣子", at: 2 }], not: [{ key: "scene", text: "右邊的杯子，機器分不出是不是戲，沒有動它" }], qa: [{ key: "scene", level: "ok", text: "背景沒有多東西" }] };
    A.takeRev++; SD.go({ scene: "SC01", cut: "C010", take: id }); }, id); await waitDraw(p);
  const [mine, theirs] = await app(p, (id) => { const t = SD.app.takes.find((x) => x.id === id); return [t.url, t.fix.url].map((u) => u.split("/").pop()); }, id); assert.notEqual(mine, theirs);
  assert.equal(await src(), theirs); assert.deepEqual(await labs(), ["第 1 支，修過", "第 2 支"]); assert.match(await sec.innerText(), /貼上去了[^]*蓋回開頭[^]*沒有動它/); assert.equal(await p.locator(".side .qa li.warn").count(), 0);
  await sec.locator("button.txt", { hasText: "蓋回開頭" }).click(); await p.waitForTimeout(250); assert(Math.abs(await app(p, () => document.querySelector(".take.on video").currentTime) - 2) < 0.05, "點那一句要跳到那一格");
  await sec.locator('button:text-is("原本的")').click(); await waitDraw(p); assert.equal(await src(), mine); assert.deepEqual([await cut(), await labs()], [[id], ["第 1 支", "第 2 支"]]); assert.equal(await p.locator(".side .qa li.warn").count(), 2, "要換回原本那支的檢查結果");
  await p.waitForFunction(() => { const v = document.querySelector(".take.on video"); return v.readyState >= 2 && Math.abs(v.currentTime - 2) < 0.05; }, null, { timeout: 4000 });      /* 換過去停在同一格，才看得出差別 */
  await sec.locator('button:text-is("修過的")').click(); await waitDraw(p); assert.deepEqual([await cut(), await src()], [null, theirs]); await app(p, () => SD.undo()); await waitDraw(p); assert.deepEqual([await cut(), await src()], [[id], mine], "復原也回得來"); await app(p, () => SD.undo()); await waitDraw(p);
  await app(p, (id) => { const t = SD.app.takes.find((x) => x.id === id); Object.assign(t.fix, { id: "", own: "", did: [] }); SD.app.takeRev++; SD.draw(); }, id); await waitDraw(p); assert.equal(await src(), mine); assert.match(await p.locator(".side .sec", { hasText: "主機沒修" }).innerText(), /沒有動它/); assert.equal(await p.locator('.side button:text-is("修過的")').count(), 0);
  await app(p, (id) => { const t = SD.app.takes.find((x) => x.id === id); if (window.keepFix) t.fix = window.keepFix; else delete t.fix; SD.app.takeRev++; SD.go({ scene: "SC01", cut: "C020", take: "" }); }, id); await waitDraw(p);
});
step("分鏡：背景螢幕要放的字，寫好存成一張圖；後面同一個地方的場跟著一樣，也可以單獨留白", async (p) => {
  const row = p.locator(".side .wears .row", { hasText: "背景螢幕" }), at = async (scene, cut) => { await app(p, (x) => SD.go({ board: "board", scene: x[0], cut: x[1] }), [scene, cut]); await waitDraw(p); }, signs = (k) => app(p, (k) => SD.app.film.scenes[k].signs || null, k);
  const ink = async () => { await waitDraw(p); await p.waitForTimeout(150); return app(p, () => { const c = document.querySelector("dialog .signs canvas"), d = c.getContext("2d").getImageData(0, 0, c.width, c.height).data; let blue = 0, white = 0; for (let i = 0; i < d.length; i += 4) if (d[i + 3] > 200) { if (d[i] < 60 && d[i + 2] > 70) blue++; else if (d[i] > 220) white++; } return [blue, white]; }); };
  await at("SC01", "C020"); assert.equal(await p.locator(".side .wears", { hasText: "背景上的字" }).count(), 0, "這個機位拍不到螢幕，就不要問");
  await at("SC01", "C010"); assert.match(await row.innerText(), /留白/); await row.locator('button:text-is("放字")').click(); await see(p, "dialog .signs canvas");
  await p.click('dialog button:text-is("好")'); await waitDraw(p); assert.equal(await p.locator("dialog").count(), 1, "還沒打字，不能當成放好了"); let [blue, white] = await ink(); assert(blue > 2000 && white < 20, "螢幕先看得到底色：" + [blue, white]);
  await p.fill("dialog textarea", "晚間新聞\n整點最新"); [blue, white] = await ink(); assert(white > 300, "打的字要馬上看得到：" + [blue, white]);
  await p.click('dialog button:text-is("好")'); await p.waitForFunction(() => !document.querySelector("dialog") && SD.app.film.scenes[0].signs); const v = (await signs(0))["背景螢幕"];
  assert.deepEqual([v.text, v.bg], ["晚間新聞\n整點最新", "navy"]); assert.match(v.pic, /^F000_SC01_U\w{4}$/); assert.match(await row.innerText(), /「晚間新聞，整點最新」/);
  assert.deepEqual(await app(p, async (id) => { const m = SD.app.media.get(id), b = await createImageBitmap(await SD.blob(id)); return [m.kind, Math.max(b.width, b.height), SD.mediaOf("F000_SC01", "still").some((x) => x.id === id)]; }, v.pic), ["sign", 1200, false], "存成一張大圖，不能混進首尾幀裡");
  await at("SC02", "C010"); assert.match(await row.innerText(), /跟 SC01 一樣，「晚間新聞/); assert.equal(await signs(1), null); await row.locator('button:text-is("改")').click(); await see(p, "dialog textarea"); assert.equal(await p.inputValue("dialog textarea"), "晚間新聞\n整點最新");
  await p.click('dialog button:text-is("留白")'); await waitDraw(p); assert.deepEqual(await signs(1), { "背景螢幕": { pic: "" } }); assert.match(await row.innerText(), /留白/); await at("SC03", "C010"); assert.match(await row.innerText(), /留白/, "寫明留白的，後面的場也不貼");
  await app(p, () => SD.undo()); await waitDraw(p); assert.equal(await signs(1), null); assert.match(await row.innerText(), /跟 SC01 一樣/); await app(p, () => SD.undo()); await waitDraw(p); assert.equal(await signs(0), null); await app(p, () => SD.go({ board: "pick", scene: "SC01", cut: "C020", take: "" })); await waitDraw(p);
});
step("分鏡：收工之後電視是關的，講清楚；放了字就是把它打開，沒選底色也不會是透明的", async (p) => {
  const row = p.locator(".side .wears .row", { hasText: "背景螢幕" }), undone = await app(p, () => SD.canUndo());
  await app(p, () => { SD.go({ board: "board", scene: "SC01", cut: "C010" }); SD.editScene("換燈光", (s) => { s.light = "L3"; }); }); await waitDraw(p);
  assert.match(await row.innerText(), /留白，這時候是關著的/); await row.locator('button:text-is("放字")').click(); await see(p, "dialog >> text=放了東西，它就會亮起來");
  await p.selectOption("dialog select", { label: "亮著的白" }); await waitDraw(p); await p.waitForTimeout(150);
  assert(await app(p, () => { const c = document.querySelector("dialog .signs canvas"), d = c.getContext("2d").getImageData(0, 0, c.width, c.height).data; let white = 0; for (let i = 0; i < d.length; i += 4) if (d[i + 3] > 200 && d[i] > 220) white++; return white; }) > 2000, "螢幕要是亮的");
  await p.click('dialog button:text-is("不要")'); await app(p, () => SD.undo()); await waitDraw(p); assert.doesNotMatch(await row.innerText(), /關著/); assert.equal(await app(p, () => SD.canUndo()), undone);
  await app(p, () => SD.go({ board: "pick", scene: "SC01", cut: "C020", take: "" })); await waitDraw(p);
});
step("挑片：兩支都判不行，cut 變失敗，會出現修法", async (p) => {
  await p.click("text=臉漂移"); await waitDraw(p); await see(p, "text=先換一張臉更清楚的首幀");
  await app(p, () => SD.go({ take: "F000_SC01_C020_T02" })); await p.click("text=嘴型不同步"); await waitDraw(p);
  assert.equal(await app(p, () => SD.stateOf(SD.app.film.scenes[0], 1).key), "fail");
});
step("接起來看：三段會一段接一段播下去", async (p) => {
  await nav(p, "挑片"); await app(p, () => SD.go({ scene: "SC05", cut: "C020", take: "" })); await p.click("text=接起來看"); await waitDraw(p); await p.click("text=從前一個 cut 開始播");
  /* 播到一半去別的板、換別場戲，回來時要是停的，按鈕也要這樣寫 */
  const rest = () => p.waitForFunction(() => { const v = [...document.querySelectorAll(".joined video")]; return v.length === 2 && v.every((x) => x.paused) && /從前一個 cut 開始播/.test(document.querySelector(".scrub.wrap").innerText); }), live = () => p.waitForFunction(() => [...document.querySelectorAll(".joined video")].some((v) => !v.paused));
  await live(); await nav(p, "分鏡"); await waitDraw(p); await nav(p, "挑片"); await rest(); await p.click("text=從前一個 cut 開始播"); await live(); await app(p, () => SD.go({ scene: "SC01", cut: "C010" })); await rest(); await app(p, () => SD.go({ scene: "SC05", cut: "C020" })); await waitDraw(p); await p.click("text=從前一個 cut 開始播");
  await p.waitForFunction(() => { const b = document.querySelector('.scrub button[aria-pressed="true"]'); return b && b.textContent.startsWith("C020"); }, null, { timeout: 9000 });
  await p.click("text=並排比");
});
step("前半段好、後半段壞：留下前面，後面變成新的 cut 接著拍；反悔就全部復原", async (p) => {
  await app(p, () => SD.go({ scene: "SC05", cut: "C010", take: "" })); await waitDraw(p);
  await p.waitForFunction(() => { const v = document.querySelector(".takes video"); return v && v.readyState >= 2; });
  const now = () => app(p, () => { const s = SD.scene(), i = s.cuts.findIndex((c) => c.id === "C010"), a = s.cuts[i], b = s.cuts[i + 1]; return { n: s.cuts.length, out: a.out, len: +(a.out - a.in).toFixed(2), state: SD.stateOf(s, i).key, changed: SD.stateOf(s, i).changed, next: { id: b.id, act: b.act === a.act, link: b.link, in: b.in }, missing: SD.missing(s, i + 1, SD.app.takes), who: SD.app.takes.map((t) => t.id + t.verdict).join() }; });
  const was = await now();
  await p.click("text=只留到現在這一格"); await waitDraw(p); await see(p, "text=前面至少留 1 秒"); assert.deepEqual(await now(), was);
  const keep = async () => { await p.locator("[data-scrub]").evaluate((e) => { e.value = 47; e.dispatchEvent(new Event("input", { bubbles: true })); }); await waitDraw(p); await p.click("text=只留到現在這一格"); await waitDraw(p); };
  await keep();
  const got = await now(); assert.equal(got.n, was.n + 1); assert.equal(got.len, 2); assert.deepEqual([got.state, got.changed], ["pass", false]);
  assert.deepEqual([got.next.act, got.next.link, got.next.in], [true, "take", got.out]); assert(!got.missing.includes("動作") && !got.missing.some((x) => /前一個 cut/.test(x)), got.missing.join());
  await see(p, "text=片子裡只用這支的前 2.0 秒");
  await p.click("text=復原"); await waitDraw(p); assert.deepEqual(await now(), was);
  await keep(); await p.click("text=接起來看"); await waitDraw(p); await p.click(`.scrub >> text=C010`); const t0 = Date.now();      /* 播到剪掉的地方就換下一段，不會播完整支 */
  await p.waitForFunction(() => { const b = document.querySelector('.scrub button[aria-pressed="true"]'); return b && !b.textContent.startsWith("C010"); }, null, { timeout: 6000 }); assert(Date.now() - t0 < 3500, "播了 " + (Date.now() - t0));
  await p.click("text=並排比");
});
step("開新片：寫劇本，排時間，切成 3 到 5 秒", async (p) => {
  await p.click('.topbar button[title="換片、開新片、匯出"]'); await p.fill('dialog input[aria-label="片名"]', "測試片"); await p.click("dialog >> text=開始"); await waitDraw(p);
  await p.waitForFunction(() => SD.app.film.id === "F001"); await app(p, () => SD.setNight({ auto: false }));      /* 這裡考的是一步一步自己按；一路自己做到底的在後面 */
  await p.fill('.pen > textarea', "△ 她把門推開，探頭看了一下。\n小美（小聲）：有人在嗎？我是來拿昨天忘記的外套。\n老闆（畫面外左邊）：在後面，自己進來拿就好。\n（嘆一口氣）\n小美（累）：好，謝謝，那我自己找喔。");
  await p.waitForFunction(() => /^會拍成/.test(document.querySelector(".seen").innerText)); const plan = await p.locator(".plan li").count(); assert.equal(await app(p, () => SD.scene().cuts.length), 0, "還沒按之前只是先看看"); await p.click("text=照劇本排時間"); await waitDraw(p); assert.equal(await app(p, () => SD.app.ui.board), "sound");
  const s = await app(p, () => { const x = SD.scene(); return { lines: x.lines.length, cuts: x.cuts.map((c) => c.out - c.in), face: x.lines[1].face, how: x.lines[0].how }; }); assert.equal(s.cuts.length, plan, "看到幾個就要排成幾個");
  assert.equal(s.lines, 3, "嘆氣要併進下一句"); assert.equal(s.face, "offl"); assert.equal(s.how, "whisper");
  assert(s.cuts.every((d) => d >= 2 && d <= 5.3), "切點不對：" + s.cuts);
});
step("嘆氣跟台詞是同一句：看得到、會多算時間，勾掉就沒有", async (p) => {
  const last = () => app(p, () => { const l = SD.scene().lines[2]; return [l.lead || "", SD.saidText(l), l.dur]; }), was = await last(); assert.deepEqual(was.slice(0, 2), ["嘆氣", "（嘆氣）好，謝謝，那我自己找喔。"]);
  await p.click(".lines tbody tr:nth-child(3)"); const box = p.locator(".insp label", { hasText: "開口前先嘆一口氣" }).locator("input"); assert(await box.isChecked()); await box.uncheck(); await waitDraw(p);
  const now = await last(); assert.equal(now[0], ""); assert(now[2] < was[2] - 0.4, "沒嘆氣，時間要變短"); await p.click('.topbar button[title^="復原"]'); await waitDraw(p); assert.deepEqual(await last(), was);
});
step("機器演得不自然：自己演一次，再換成角色的聲音", async (p) => {
  await app(p, () => SD.editLib("加人", (l) => { if (!l.people.some((x) => x.id === "ACT01")) l.people.push({ id: "ACT01", name: "小美", sex: "F", age: 30, height: 160, hair: "long", build: {}, img: {}, outfits: [], voice: {} }); })); await p.click(".lines tbody tr:nth-child(1)"); await waitDraw(p);
  assert.match(await p.innerText(".insp"), /都不像，再自己演一次，換成「小美」的聲音/); assert.equal(await p.locator("text=/把你演的換成/").count(), 0);
  const was = await app(p, () => SD.scene().lines[0].dur), [f] = await Promise.all([p.waitForEvent("filechooser"), p.click(".insp >> text=傳檔案")]); await f.setFiles({ name: "我演的.wav", mimeType: "audio/wav", buffer: makeWav(2.5) }); await p.waitForFunction(() => SD.scene().lines[0].audio);
  await p.click("text=把你演的換成「小美」的聲音"); await waitDraw(p);
  const j = await app(p, () => { const l = SD.scene().lines[0], x = SD.app.jobs.filter((y) => y.kind === "voice").pop(); return [x.line === l.id, x.like === l.audio, l.dur]; }); assert.deepEqual(j, [true, true, 2.5]); assert(await p.locator("button", { hasText: "把你演的換成" }).isDisabled(), "排著隊就不能再按");
  await app(p, () => { for (const x of SD.app.jobs.filter((y) => y.kind === "voice")) SD.dropJob(x.id); const l = SD.scene().lines[0]; SD.app.media.set(SD.full(SD.app.film.id, SD.scene().id, l.id) + "_V01", { id: SD.full(SD.app.film.id, SD.scene().id, l.id) + "_V01", kind: "voice", by: "alike", nc: true, off: "", dur: 2.4, text: l.text, made: Date.now() }); SD.draw(); }); await waitDraw(p); assert.match(await p.innerText(".insp"), /照你演的/);
  assert.doesNotMatch(await p.innerText(".insp"), /」可能唸錯/); assert.match(await p.innerText(".insp"), /機器先聽過一遍/);                     /* 字都對就不標，但是要說它聽過了；沒聽過的不能說聽過 */
  await app(p, () => { const m = [...SD.app.media.values()].find((x) => x.by === "alike"); m.off = "忘外"; SD.draw(); }); await waitDraw(p); assert.match(await p.innerText(".insp"), /照你演的 \d 2\.4 秒 「忘、外」可能唸錯/);
  await app(p, () => { delete [...SD.app.media.values()].find((x) => x.by === "alike").off; SD.draw(); }); await waitDraw(p); assert.doesNotMatch(await p.innerText(".insp"), /機器先聽過一遍|可能唸錯/);
  await app(p, () => { for (const k of [...SD.app.media.keys()].filter((x) => /_V01$/.test(x))) SD.app.media.delete(k); SD.edit("拿掉", (x) => { const l = x.scenes[0].lines[0]; l.audio = null; l.src = "est"; SD.setDur(x.scenes[0], l.id, SD.lineSec(l)); }); }); assert(Math.abs((await app(p, () => SD.scene().lines[0].dur)) - was) < 0.05);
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
step("寫戲：排好之後又改劇本，會講時間還是舊的；副導寫的先放旁邊，右邊看得到它會拍成怎樣，換掉還能復原", async (p) => {
  await nav(p, "寫戲"); await waitDraw(p); assert.match(await p.innerText(".seen"), /^排好了/); assert.match(await p.innerText(".foot"), /去聽聲音/); const was = await app(p, () => SD.scene().script), cuts = await app(p, () => SD.scene().cuts.length);
  await p.locator(".pen > textarea").press("End"); await p.fill(".pen > textarea", was + "\n老闆：慢慢找，不急。"); await p.waitForFunction(() => /時間還是照舊的/.test(document.querySelector(".foot").innerText) && /^會拍成/.test(document.querySelector(".seen").innerText)); assert.equal(await app(p, () => SD.scene().cuts.length), cuts); await p.fill(".pen > textarea", was); await p.waitForFunction(() => /^排好了/.test(document.querySelector(".seen").innerText));
  await app(p, () => { const A = SD.app; A.jobs.push({ id: "W1", kind: "write", film: A.film.id, scene: SD.scene().id, state: "done", made: 1, result: "△ 老闆從後面探頭。\n老闆：外套掛在門後面。" }); A.jobRev++; SD.draw(); }); await see(p, ".draft"); assert.equal(await p.innerText('.nav button[title="寫戲"] .n'), "1"); assert.match(await p.innerText(".seen"), /^副導這份會拍成[^]*外套掛在門後面/); assert.equal(await app(p, () => SD.scene().script), was);
  await p.click("text=換掉原本的"); await waitDraw(p); assert.match(await p.inputValue(".pen > textarea"), /探頭/); assert.equal(await p.locator(".draft").count(), 0); await p.click(".toast button"); await waitDraw(p); assert.equal(await app(p, () => SD.scene().script), was);
});
step("首尾幀：傳圖、接前一個 cut 的尾幀", async (p) => {
  await nav(p, "挑首尾幀"); await waitDraw(p);
  const png = makePng(90, 160);
  const [f] = await Promise.all([p.waitForEvent("filechooser"), p.locator('.duo button[title="傳一張圖"]').nth(1).click()]);
  await f.setFiles({ name: "尾幀.png", mimeType: "image/png", buffer: png });
  await p.waitForFunction(() => !!SD.scene().cuts[0].last);
  await app(p, () => SD.go({ cut: "C020" })); await waitDraw(p);
  const r = await app(p, () => ({ link: SD.scene().cuts[1].link, first: SD.firstOf(SD.scene(), 1).id, last: SD.scene().cuts[0].last }));
  assert.equal(r.link, "still"); assert.equal(r.first, r.last);
});
step("視窗開著的時候，下面的提示消失，視窗還在原位、後面還是按不到；正在播的影片也不會被搬走", async (p) => {
  const at = () => app(p, () => { const d = document.querySelector("dialog"); return d && [d.matches(":modal"), Math.round(d.getBoundingClientRect().top)]; });
  await app(p, () => { SD.say("先說一句"); SD.home.dialog(); }); await p.waitForFunction(() => document.querySelector("dialog:modal") && document.querySelector(".toast")); const was = await at();
  await p.waitForFunction(() => !document.querySelector(".toast"), null, { timeout: 15000 }); assert.deepEqual(await at(), was); await p.keyboard.press("Escape"); await p.waitForFunction(() => !document.querySelector("dialog"));
  const kept = await app(p, () => { const box = document.createElement("div"); document.body.append(box); const h = SD.h, v = h("video", { key: "v" }), moved = []; SD.mount(box, [h("p", { key: "a" }, "前面"), v, h("p", null, "後面")]); const el = box.querySelector("video"); new MutationObserver((l) => l.forEach((m) => moved.push(...m.removedNodes))).observe(box, { childList: true }); SD.mount(box, [v, h("p", null, "後面")]); return new Promise((ok) => setTimeout(() => { const r = [box.querySelector("video") === el, moved.includes(el), box.textContent]; box.remove(); ok(r); }, 0)); });
  assert.deepEqual(kept, [true, false, "後面"]);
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
step("給副導看的影片不跟著片子匯出去，一支就幾百 MB；佇列寫得出在看哪一支", async (p) => {
  const r = await app(p, async () => {
    const ref = await SD.putMedia({ id: SD.app.film.id + "_Vtry1", kind: "ref", name: "推一把" }, new Blob(["x".repeat(900)], { type: "video/mp4" }));
    SD.addJob("watch", { scene: SD.scene().id, ref, name: "推一把", want: "" }); return { ref, out: (await (await SD.exportFilm()).file.text()).includes(ref) };
  });
  assert.equal(r.out, false); await nav(p, "佇列"); await waitDraw(p); assert.match(await p.locator("tr", { hasText: "看影片" }).innerText(), /給副導看「推一把」/);
  await app(p, async (id) => { for (const j of SD.app.jobs.filter((x) => x.kind === "watch")) SD.dropJob(j.id); SD.app.media.delete(id); await SD.box.del("media", id); await SD.box.del("blob", id); SD.draw(); }, r.ref);
});
step("沒有電腦的時候，交代機器的事會先記著", async (p) => {
  const was = await app(p, () => SD.app.out.length); await nav(p, "挑首尾幀"); await waitDraw(p); await p.locator("text=出正式的").first().click(); await nav(p, "佇列"); await waitDraw(p);
  await see(p, "text=出靜圖"); assert.equal(await app(p, () => SD.app.out.length), was + 1);
  const row = p.locator("tr", { hasText: "出靜圖" }).first(); assert.match(await row.innerText(), /約 6 分鐘/); /* 沒出過圖，先粗估 */
  await app(p, () => { SD.app.home.still = 0.5; SD.draw(); }); await waitDraw(p); assert.match(await row.innerText(), /約 2 分鐘/); await app(p, () => { SD.app.home.still = 0; }); /* 出過就照這台電腦的紀錄 */
});
step("看構圖和出正式的是兩顆：各排各的、時間分開算；構圖那張標得出來，拿去拍會提醒，換成正式的就不講", async (p) => {
  await nav(p, "挑首尾幀"); await waitDraw(p); const rough = p.locator('button:text-is("看構圖")').first(), real = p.locator('button:text-is("出正式的")').first();
  assert.deepEqual([await rough.isDisabled(), await real.isDisabled()], [false, true], "正式的上一步排過了，看構圖還能按"); await rough.click(); await p.waitForFunction(() => SD.app.jobs.some((j) => j.rough)); await waitDraw(p); assert(await rough.isDisabled());
  const [one, two] = await app(p, () => SD.app.jobs.filter((j) => j.kind === "still").map((j) => [!!j.rough, j.cut, j.which, j.count, !!j.layout])); assert.deepEqual([one[0], two[0]], [false, true]); assert.deepEqual(two.slice(1), one.slice(1), "同一個 cut、同一張站位圖，只差用哪一顆");
  await nav(p, "佇列"); await waitDraw(p); const row = p.locator("tr", { hasText: "看構圖 4 張" }); assert.equal(await row.count(), 1); assert.match(await row.innerText(), /約 2 分鐘/);
  await app(p, () => { SD.app.home.rough = 0.25; SD.draw(); }); await waitDraw(p); assert.match(await row.innerText(), /約 1 分鐘/); await app(p, () => { SD.app.home.rough = 0; });
  const at = await app(p, async () => { const s = SD.scene(), c = s.cuts[0], was = c.last, blob = await SD.box.get("blob", was), id = `${SD.app.film.id}_${s.id}_${c.id}_S0901`; await SD.putMedia({ id, kind: "still", w: 800, h: 1440, model: "k.safetensors", rough: true, which: "last" }, blob); SD.editCut("測試", (sc, x) => { x.last = id; }, "", { scene: s.id, cut: c.id }); return { was, id, s: s.id, c: c.id }; });
  await nav(p, "挑首尾幀"); await app(p, (a) => SD.go({ cut: a.c, which: "last" }), at); await waitDraw(p); await see(p, "text=這張只看構圖，臉不算數"); assert.equal(await p.locator(`.tray button[title="${at.id}"] >> text=構圖`).count(), 1);
  assert.match(await app(p, () => SD.oldPics(SD.scene(), 0)), /看構圖的圖$/); await app(p, (a) => { SD.editCut("測試", (sc, x) => { x.last = a.was; }, "", { scene: a.s, cut: a.c }); }, at); await waitDraw(p);
  assert.equal(await app(p, () => SD.oldPics(SD.scene(), 0)), ""); assert.equal(await p.locator("text=這張只看構圖").count(), 0); await app(p, () => { for (const j of SD.app.jobs.filter((x) => x.kind === "still")) SD.dropJob(j.id); SD.go({ which: "first" }); });
});
step("整場出圖：只排還沒有圖的那幾格，有構圖的正式還是要出，排錯可以整批收回；首幀還沒挑就講一聲", async (p) => {
  await nav(p, "挑首尾幀"); const was = await app(p, () => ({ scene: SD.scene().id, cut: SD.scene().cuts[SD.cutAt()].id, jobs: SD.app.jobs.length })), open = async () => { await p.click('.rail button:text-is("整場出圖")'); await see(p, "dialog >> text=整場出圖"); }, row = (name) => p.locator(`dialog button[title="${name}"]`), rows = async () => { const l = []; for (const n of ["看構圖", "正式的首幀", "正式的尾幀"]) l.push(await row(n).innerText()); return l; };
  const cells = () => app(p, () => SD.app.jobs.filter((j) => j.kind === "still" && j.scene === "SC77" && j.state === "queued").map((j) => `${j.cut} ${j.which} ${j.rough ? "構圖" : "正式"} ${!!j.layout} ${j.count}`));
  /* 自己多開一場來試，前面的步驟留下什麼圖都不影響。第二個 cut 的首幀接前一個，就不用出 */
  const at = await app(p, async () => { const from = SD.app.film.scenes.find((x) => x.cuts.length > 2), id = SD.full(SD.app.film.id, "SC77", "C010") + "_S01", any = SD.full(SD.app.film.id, "SC77", "C990") + "_S01"; let n = 0;
    const blob = await new Promise((ok) => { const c = document.createElement("canvas"); c.width = 48; c.height = 86; c.toBlob(ok); }); await SD.putMedia({ id, kind: "still", w: 480, h: 864, rough: true, which: "first", model: "x" }, blob); await SD.putMedia({ id: any, kind: "still", w: 480, h: 864 }, blob);
    SD.edit("測試", (f) => { const s = JSON.parse(JSON.stringify(from)); s.id = "SC77"; n = s.cuts.length; s.cuts.forEach((c, i) => { c.id = `C0${i + 1}0`; c.on = true; c.route = "fl"; c.first = c.last = any; c.who = []; c.block = {}; c.link = i === 1 ? "still" : "none"; }); f.scenes.push(s); }); SD.go({ scene: "SC77", cut: "C010" }); return { n, id, any }; });
  const put = (which, id) => app(p, ([w, v]) => { SD.editCut("測試", (sc, x) => { x[w] = v; }, "", { scene: "SC77", cut: "C010" }); }, [which, id]), wipe = (rough) => app(p, (r) => { for (const j of SD.app.jobs.filter((x) => x.scene === "SC77" && x.kind === "still" && (r || !x.rough))) SD.dropJob(j.id); }, rough);
  await waitDraw(p); await open(); await see(p, "dialog >> text=這場還沒有人入鏡"); assert.equal(await p.locator("dialog button").count(), 1); await p.click('dialog button:text-is("關掉")');
  await app(p, () => { const who = SD.app.lib.people[0].id; SD.editScene("測試", (s) => { for (const c of s.cuts) c.who = [who]; }); }); await waitDraw(p); await open(); assert.deepEqual(await rows(), ["都有了", "都有了", "都有了"]); assert.equal(await row("看構圖").isDisabled(), true); await p.click('dialog button:text-is("關掉")');
  /* 沒圖的一場，第一格的首幀有一張構圖：看構圖不再出那格、正式的要出 */
  await app(p, () => { SD.editScene("測試", (s) => { for (const c of s.cuts) c.first = c.last = null; }); }); await waitDraw(p); await open(); assert.deepEqual(await rows(), [`排 ${at.n * 2 - 2} 格`, `排 ${at.n - 1} 格`, `排 ${at.n} 格`]); assert.match(await p.innerText("dialog"), new RegExp(`有 ${at.n} 格的首幀還沒挑`)); await row("看構圖").click(); await see(p, `.toast >> text=${at.n * 2 - 2} 格，每格 4 張`);
  const got = await cells(); assert.equal(got.length, at.n * 2 - 2); assert(got.every((x) => /構圖 true 4$/.test(x)), got.join("，")); assert(!got.some((x) => /^C010 first|^C020 first/.test(x)), got.join("，"));
  await open(); assert.equal(await row("看構圖").innerText(), "都有了", "排過的不再排一次"); await row("正式的首幀").click(); await see(p, `.toast >> text=${at.n - 1} 格，每格 4 張`); assert.deepEqual([...new Set((await cells()).filter((x) => /正式/.test(x)).map((x) => x.split(" ")[1]))], ["first"]);
  await p.click('.toast button:text-is("收回")'); await waitDraw(p); assert.deepEqual((await cells()).filter((x) => /正式/.test(x)), [], "收回只收這一批"); assert.equal((await cells()).length, at.n * 2 - 2);
  /* 首幀只有構圖那張，直接出尾幀：照排，講一聲。換成正式的就不講 */
  const last = p.locator('.duo > div >> nth=1 >> button:text-is("出正式的")'); await put("first", at.id); await waitDraw(p); await last.click(); await see(p, ".toast >> text=首幀還沒挑，這幾張尾幀沒辦法照著它畫");
  await wipe(false); await app(p, (id) => { delete SD.app.media.get(id).rough; SD.draw(); }, at.id); await waitDraw(p); await last.click(); await p.waitForFunction(() => SD.app.toast && /電腦接上後/.test(SD.app.toast.text)); assert(!/首幀還沒挑/.test(await app(p, () => SD.app.toast.text)));
  await wipe(true); await app(p, (o) => { SD.go({ scene: o.scene, cut: o.cut, which: "first" }); SD.edit("測試", (f) => { f.scenes = f.scenes.filter((x) => x.id !== "SC77"); }); SD.app.media.delete(o.id); SD.app.media.delete(o.any); }, { ...was, ...at }); await waitDraw(p); assert.deepEqual(await app(p, () => [SD.scene().id, SD.app.jobs.length]), [was.scene, was.jobs]);
});
step("一口氣排很多張、連放兩張圖：同一毫秒、亂數剛好一樣也不會撞號，後面那張不會不見", async (p) => {
  const got = await app(p, async () => {
    const t = Date.now(), was = [Date.now, Math.random], blob = await new Promise((ok) => { const c = document.createElement("canvas"); c.width = c.height = 32; c.toBlob(ok); }), ids = []; let marks;
    Date.now = () => t; Math.random = () => 0.5;
    try { marks = Array.from({ length: 300 }, () => SD.mark()); for (let i = 0; i < 3; i++) ids.push(await SD.addPicture("F000_SC01_C010", blob)); } finally { [Date.now, Math.random] = was; }
    const there = await Promise.all(ids.map((id) => SD.box.get("blob", id))); for (const id of ids) { SD.app.media.delete(id); await SD.box.del("media", id); await SD.box.del("blob", id); }
    return { marks: new Set(marks).size, ok: marks.every((x) => /^[a-z0-9]{6,30}$/.test(x)), ids, there: there.filter(Boolean).length };
  });
  assert.deepEqual([got.marks, got.ok, new Set(got.ids).size, got.there], [300, true, 3, 3], JSON.stringify(got));
});
step("拍過的 cut 號碼不再用：合併、切開、重排，都不會接到舊的片和判定", async (p) => {
  await nav(p, "分鏡"); const id = await app(p, () => { const s = SD.scene(), id = s.cuts[1].id, A = SD.app; A.takes.push({ id: `${A.film.id}_${s.id}_${id}_T01`, film: A.film.id, scene: s.id, cut: id, n: 1, state: "done", verdict: "pass", frames: 124, made: 1 }); A.takeRev++; SD.go({ cut: s.cuts[0].id }); return id; }); await waitDraw(p);
  await p.click("text=跟下一個合併"); await waitDraw(p); await p.click("text=從中間切開"); await waitDraw(p);
  const cuts = () => app(p, () => SD.scene().cuts.map((c, i) => [c.id, SD.stateOf(SD.scene(), i).key])); let now = await cuts(); assert(now.length > 1 && !now.some(([c, s]) => c === id || s === "pass"), "切開：" + now);
  await nav(p, "寫戲"); await p.click("text=照劇本重排"); await p.click("dialog >> text=/^重排$/"); await waitDraw(p);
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
step("選角：一覽看得到每個人的臉；沒有臉不給出，先正面才有側面", async (p) => {
  await app(p, async () => { await SD.newFilm("選角"); const L = window.SD_DEMO.library(); SD.editLib("匯入", (l) => { l.people = L.people.slice(0, 4); }); SD.go({ board: "people", tab: "people", person: L.people[0].id }); }); await p.waitForSelector(".lineup button");
  assert.equal(await p.locator(".lineup .id .pic").count(), 0, "都沒有臉的時候不用留空格");
  const say = async (text) => { await p.waitForFunction((t) => (SD.app.toast || {}).text && SD.app.toast.text.includes(t), text); assert.equal(await app(p, () => SD.app.jobs.filter((j) => j.person).length), 0); };
  const slot = (name) => p.locator("figure", { has: p.locator("figcaption", { hasText: name }) }).first(); await slot("全身正面").locator("text=機器出").click(); await say("先放頭部錨點");
  const put = async (name) => { const [f] = await Promise.all([p.waitForEvent("filechooser"), slot(name).locator("button.none").click()]); await f.setFiles({ name: "臉.png", mimeType: "image/png", buffer: makePng(300, 400) }); };
  await put("頭部錨點"); await p.waitForSelector(".lineup .id img"); assert.equal(await p.locator(".lineup .id .none").count(), 3); await slot("全身側面").locator("text=機器出").click(); await say("先出全身正面");
  /* 頭部錨點、名字、身高都在自己那個人的正下方，不會疊到旁邊 */
  const boxes = await app(p, () => [...document.querySelectorAll(".lineup button")].map((b) => { const r = b.getBoundingClientRect(), i = b.querySelector(".id").getBoundingClientRect(); return [i.left - r.left, r.right - i.right, i.top - r.bottom]; })); for (const [a, b, c] of boxes) assert(a > -1 && b > -1 && c >= 0 && c < 6, JSON.stringify(boxes));
  await p.click("text=照現在的設定出全身"); await p.waitForFunction(() => SD.app.jobs.some((j) => j.person)); const j = await app(p, () => { const j = SD.app.jobs.find((x) => x.person), m = SD.app.media.get(j.layout); return [j.film, j.view, j.count, m.kind, m.w, m.h]; }); assert.deepEqual(j, ["", "view_front", 4, "layout", 440, 592]);
  await see(p, "text=全身正面出圖中"); await app(p, () => SD.newFilm("別支片")); assert.equal(await app(p, () => SD.app.jobs.filter((x) => x.person).length), 1, "選角的單子不屬於哪支片");
  /* 認臉的那張太小要講，可以請機器照它出一張大的；換成大張的就不講了 */
  await app(p, () => SD.go({ board: "people", tab: "people", person: SD.app.lib.people[0].id })); await see(p, ".tiny"); assert.match(await p.innerText(".tiny"), /^認臉的那張只有 300×400，放大會糊。/); assert.equal(await slot("臉錨點").locator("text=機器出").count(), 0, "臉錨點只能自己放");
  await slot("頭部錨點").locator("text=機器出").click(); await p.waitForFunction(() => SD.app.jobs.some((x) => x.view === "anchor_head" && x.count === 4 && !x.layout)); await slot("頭部錨點").locator("text=出圖中").waitFor();
  const [f] = await Promise.all([p.waitForEvent("filechooser"), slot("頭部錨點").locator("text=換圖").click()]); await f.setFiles({ name: "大.png", mimeType: "image/png", buffer: makePng(600, 800) }); await p.waitForFunction(() => !document.querySelector(".tiny")); assert.equal(await slot("頭部錨點").locator("text=機器出").count(), 0); await app(p, () => SD.go({ board: "write" }));
});
step("選角：候選放大跟臉、體型並排，用這張才換上去，復原回得來", async (p) => {
  await app(p, async (b) => { const blob = new Blob([Uint8Array.from(atob(b), (c) => c.charCodeAt(0))], { type: "image/png" }), id = SD.app.lib.people[0].id; for (let k = 1; k < 4; k++) await SD.putMedia({ id: `${id}_S0${k}`, kind: "still", w: 88, h: 118, view: k < 3 ? "view_front" : "outfit", label: k < 3 ? "" : "外套脫一半" }, blob); SD.go({ board: "people", tab: "people", person: id, view: "view_front" }); }, makePng(88, 118).toString("base64"));
  await p.waitForSelector(".views .slot"); assert.equal(await p.locator(".views .slot").count(), 2); await p.locator(".views .slot").nth(1).click(); await p.waitForSelector("dialog .beside img"); assert.equal(await p.locator("dialog .beside img").count(), 3);
  /* 比對的臉要同一個角度：他有做臉正面就拿正面，沒有才拿頭部錨點 */
  const beside = () => p.locator("dialog .beside .sm").first().innerText(); assert.equal(await beside(), "頭部錨點"); await app(p, () => SD.editLib("放正面", (l) => { l.people[0].img.face_front = "ACT01_S03"; })); await waitDraw(p); assert.equal(await beside(), "臉正面");
  await p.click("dialog >> text=用這張"); const at = () => app(p, () => { const x = SD.app.lib.people[0]; return [x.img.view_front || null, !!x.local, (x.outfits || []).map((o) => o.name)]; }); assert.deepEqual(await at(), ["ACT01_S02", true, []]);
  await app(p, () => SD.undo()); assert.deepEqual(await at(), [null, false, []]); await app(p, () => SD.redo());
  await app(p, () => SD.go({ view: "outfit" })); await p.locator(".views .slot").first().click(); await p.click("dialog >> text=加進衣服狀態"); assert.deepEqual(await at(), ["ACT01_S02", true, ["外套脫一半"]]);
  /* 定案之後又拉滑桿：照片上還是原本的身材，記下來，也講出來；拉回去就不講了 */
  const old = "text=照片還是原本的身材", body = () => app(p, () => { const x = SD.app.lib.people[0], b = x.shots.ACT01_S02; return [Object.keys(x.shots).length, b.waist || 0, x.build.waist || 0]; }), [, was] = await body(), bar = p.locator(".slide", { hasText: "腰" }).locator("input").first();
  assert.equal(await p.locator(old).count(), 0); await bar.fill("1.7"); await bar.fill("1.8"); await see(p, old); assert.deepEqual(await body(), [2, was, 1.8]); await bar.fill(String(was)); await waitDraw(p); assert.equal(await p.locator(old).count(), 0);
});
step("選角：臉修過的那張標得出來，跟原本的對得起來；修不了的講原因", async (p) => {
  await app(p, async (b) => { const blob = new Blob([Uint8Array.from(atob(b), (c) => c.charCodeAt(0))], { type: "image/png" }), id = SD.app.lib.people[0].id, more = [{ like: { [id]: 0.58 } }, { like: { [id]: 0.55 }, why: { [id]: "沒有這個角度的核准照片" } }, { like: { [id]: 0.81 } }, { like: { [id]: 0.724 }, face: id + "_S11" }, {}, { like: { [id]: 0.5 } }, { like: { [id]: 0.66 }, face: id + "_S16", drawn: [id], moved: [id] }, { like: { [id]: 0.62 }, kept: "face", off: { [id]: 0.83 } }, { like: { [id]: 0.6 }, kept: "head" }]; for (const [k, x] of more.entries()) await SD.putMedia({ id: `${id}_S1${k + 1}`, kind: "still", w: 88, h: 118, view: "expr_2", ...x }, blob); SD.go({ board: "people", tab: "people", person: id, view: "expr_2" }); }, makePng(88, 118).toString("base64"));
  await waitDraw(p); assert.deepEqual(await app(p, () => [...document.querySelectorAll(".views .slot .pic")].map((x) => x.innerText)), ["臉不像", "臉不像", "", "臉換回本人", "", "臉不像", "頭重畫過", "頭畫壞了", ""]);
  const open = async (k) => { await p.locator(".views .slot").nth(k).click(); await p.waitForSelector("dialog .beside img"); return p.innerText("dialog"); }, shut = async () => { await p.click("dialog >> text=關掉"); await waitDraw(p); };
  assert.match(await open(0), /跟核准的臉比，58 分。/); await p.click("dialog >> text=看修過的"); await waitDraw(p); assert.match(await p.innerText("dialog"), /臉是從核准的照片貼回去的，身體、頭髮、衣服是機器畫的。跟核准的臉比，72 分（原本 58 分）。/); await p.click("dialog >> text=看原本的"); await waitDraw(p); assert.match(await p.innerText("dialog"), /1 \/ 9/); await shut();
  assert.match(await open(1), /的臉不像，修不了：沒有這個角度的核准照片。跟核准的臉比，55 分。/); assert.equal(await p.locator("dialog >> text=/看(原本|修過)/").count(), 0); await shut();
  assert.match(await open(6), /頭是照核准的照片放大重畫的，身體和衣服沒有動。眼神、嘴巴或頭的方向跟原本那張不一樣，看一下合不合。跟核准的臉比，66 分（原本 50 分）。/); await shut();
  /* 從他自己的照片開始畫的，不修臉；分數比那張照片少很多要講 */
  assert.match(await open(7), /頭髮、頭上戴的和衣服是畫的。可是分數比那張照片少 21 分，額頭、頭髮那邊可能畫壞了，放大看一下。跟核准的臉比，62 分（那張照片 83 分）。/); await shut();
  assert.match(await open(8), /只有衣服是畫的。跟核准的臉比，60 分。/); await shut();
  assert.doesNotMatch(await open(4), /核准的臉比/, "沒比過的不要寫"); await shut(); await app(p, () => SD.go({ view: "view_front" }));
});
step("選角：女角多胸部大小和形狀，男角沒有；身材類型一次帶好再細調；建議的身材按了才套用", async (p) => {
  await app(p, async () => { await SD.newFilm("身材"); SD.editLib("換一批", (l) => { const one = (id, name, sex, height, marks = "") => ({ id, name, sex, age: 30, height, hair: "long", build: {}, marks, note: "", img: {}, outfits: [], voice: {}, local: false }); l.people = [one("ACT01", "甲", "F", 160), one("ACT02", "乙", "F", 161), one("ACT03", "丙", "F", 160, "骨感非常瘦"), one("ACT04", "丁", "M", 160)]; }); SD.go({ board: "people", tab: "people", person: "ACT01" }); }); await waitDraw(p);
  const bars = () => app(p, () => [...document.querySelectorAll(".slide")].map((x) => x.firstChild.innerText)), of = (id) => app(p, (k) => SD.app.lib.people.find((x) => x.id === k).build, id);
  assert.deepEqual(await bars(), ["肩寬", "骨架", "胸部大小", "胸部形狀", "腰", "臀", "腿長", "駝背"]); const gray = () => app(p, () => document.querySelector('.lineup button[aria-pressed="true"] .fig').src), was = await gray();
  await app(p, () => { const i = [...document.querySelectorAll(".slide")][2].querySelector("input"); i.value = 1.5; i.dispatchEvent(new Event("input", { bubbles: true })); }); await p.waitForFunction((x) => document.querySelector('.lineup button[aria-pressed="true"] .fig').src !== x, was); assert.equal((await of("ACT01")).bust, 1.5); assert.match(await p.innerText(".body"), /胸部大/);
  /* 滑桿上面的三個灰模跟著變，中途不能閃成空白 */
  const drag = await app(p, async () => { const im = () => [...document.querySelectorAll(".turns img")].map((x) => x.getAttribute("src") || ""), i = [...document.querySelectorAll(".slide")][2].querySelector("input"), was = im(); let blank = 0; for (let k = 0; k <= 20; k++) { i.value = -1.8 + k * 0.05; i.dispatchEvent(new Event("input", { bubbles: true })); await new Promise((ok) => setTimeout(ok, 20)); blank += im().filter((x) => !x).length; } for (let k = 0; k < 40 && im()[1] === was[1]; k++) await new Promise((ok) => setTimeout(ok, 50)); const now = im(); i.value = 1.5; i.dispatchEvent(new Event("input", { bubbles: true })); return [was.length, blank, now[1] !== was[1]]; }); assert.deepEqual(drag, [3, 0, true]);
  await p.selectOption('select[aria-label="身材類型"]', { label: "梨形，下半身寬" }); await waitDraw(p); const pear = await of("ACT01"); assert(pear.hip > 1 && pear.bust < 0, JSON.stringify(pear)); await app(p, () => { SD.undo(); SD.undo(); }); assert.deepEqual(await of("ACT01"), {});
  await app(p, () => SD.go({ person: "ACT04" })); await waitDraw(p); assert.deepEqual(await bars(), ["肩寬", "骨架", "腰", "臀", "腿長", "駝背"]);
  /* 體型太像只提醒還沒定案的：甲跟乙、丙都一樣；甲定案了就不再講，換到乙還是會講 */
  const nag = async (id) => { await app(p, (k) => SD.go({ person: k }), id); await waitDraw(p); return /體型跟 .*太像/.test(await p.innerText(".body")); }; assert.equal(await nag("ACT01"), true); await app(p, () => SD.editLib("定案", (l) => { l.people[0].local = true; })); assert.deepEqual([await nag("ACT01"), await nag("ACT02")], [false, true]); await app(p, () => SD.undo()); assert.equal(await nag("ACT01"), true);
  await p.click("text=看建議的身材"); await see(p, "dialog .types .slot"); assert.deepEqual(await of("ACT01"), {}, "還沒按，什麼都不能改"); assert.match(await p.innerText("dialog .types"), /丙\s+160，很瘦、骨感/); await p.locator("dialog .types .slot", { hasText: "乙" }).click(); await waitDraw(p); await p.click("dialog >> text=套用這 3 位");
  const now = await app(p, () => SD.app.lib.people.map((x) => JSON.stringify(x.build))); assert.equal(now[1], "{}", "點掉的不能動"); assert.notEqual(now[0], now[2]); assert(now[0] !== "{}" && now[3] !== "{}"); await app(p, () => SD.undo()); assert(await app(p, () => SD.app.lib.people.every((x) => !Object.keys(x.build).length)));
  /* 還沒定案的一次都出：要多久，沒出過圖先粗估，出過就照這台電腦的紀錄 */
  await app(p, async (b) => { await SD.putMedia({ id: "ACT01_H1", kind: "still", w: 88, h: 118 }, new Blob([Uint8Array.from(atob(b), (c) => c.charCodeAt(0))], { type: "image/png" })); SD.editLib("頭", (l) => { for (const x of l.people) x.img = { anchor_head: "ACT01_H1" }; }); }, makePng(88, 118).toString("base64")); await waitDraw(p);
  const long = async () => (await p.locator(".note", { hasText: "身材沒定案" }).innerText()).match(/還有 (\d+) 位.*每位 4 張，全部大概 (\d+) 分鐘/).slice(1).map(Number), [n, rough] = await long(); assert(n > 1); assert.equal(rough, n * 4 * 1.5);
  await app(p, () => { SD.app.home.still = 0.5; SD.draw(); }); await waitDraw(p); assert.deepEqual(await long(), [n, n * 4 * 0.5]); await app(p, () => { SD.app.home.still = 0; });
});
step("選角：特徵裡寫了衣服會講清楚，那幾句出圖時不帶進去", async (p) => {
  const says = async (wear) => { await app(p, (w) => { SD.editLib("特徵", (l) => { Object.assign(l.people[0], { marks: "圓臉；深藍西裝", wear: w }); }); SD.go({ board: "people", tab: "people", person: SD.app.lib.people[0].id }); }, wear); await waitDraw(p); const t = await p.innerText(".insp"); await app(p, () => SD.undo()); return t; };
  assert.match(await says("灰色帽T"), /「深藍西裝」寫的是衣服，出圖的時候不會帶進去/); assert.match(await says(""), /「深藍西裝」寫的是衣服，請移到「穿什麼」/); await waitDraw(p); assert.doesNotMatch(await p.innerText(".insp"), /寫的是衣服/);
});
step("服裝庫：自己加、給誰穿；身材沒定案只是先穿上，定案了才開單子換；拿掉之後號碼不重發", async (p) => {
  await app(p, () => SD.go({ board: "people", tab: "wear" })); await waitDraw(p); const [f] = await Promise.all([p.waitForEvent("filechooser"), p.click("text=加衣服")]); const pic = (name) => ({ name, mimeType: "image/png", buffer: makePng(60, 144) });
  await f.setFiles([pic("灰帽T.png"), pic("西裝.png")]); await p.waitForFunction(() => (SD.app.lib.wardrobe || []).length === 2); await waitDraw(p); assert.deepEqual(await app(p, () => SD.app.lib.wardrobe.map((w) => [w.id, w.name, w.img.slice(0, 5)])), [["W01", "灰帽T", "W01_U"], ["W02", "西裝", "W02_U"]]);
  await p.locator(".views.tall .slot").first().click(); await waitDraw(p); await p.fill('.insp textarea', "灰色連帽上衣、深藍牛仔褲"); await p.locator(".insp select").first().selectOption({ label: "甲" }); await waitDraw(p);
  assert.deepEqual(await app(p, () => { const x = SD.app.lib.people[0]; return [x.dress, x.wear, SD.app.jobs.filter((j) => j.view === "outfit").length]; }), ["W01", "灰色連帽上衣、深藍牛仔褲", 0]); assert.match(await p.innerText(".insp"), /現在穿著的：甲/);
  const onPic = p.locator('.insp label:has-text("圖上那個人的身材") select'), built = () => app(p, () => SD.app.lib.wardrobe[0].build || null); assert.equal(await onPic.inputValue(), "-"); await onPic.selectOption({ label: "豐滿" }); await waitDraw(p); assert.deepEqual([await built(), await onPic.inputValue()], [await app(p, () => SD.R.bodies.find((t) => t.key === "full").build), "full"]);
  await app(p, () => SD.editLib("表格來的", (l) => { l.wardrobe[0].build = { waist: 1.2 }; })); await waitDraw(p); assert.equal(await onPic.locator("option:checked").innerText(), "照表格寫的"); await onPic.selectOption({ label: "一般身材" }); await waitDraw(p); assert.equal(await built(), null);
  await app(p, () => { SD.editLib("甲定案", (l) => { l.people[0].local = true; l.people[0].img.view_front = "ACT01_X"; }); SD.go({ tab: "people", person: "ACT01" }); }); await waitDraw(p); await p.click('button:text-is("從服裝庫挑")'); await see(p, "dialog .slot"); await p.locator("dialog .slot").nth(1).click(); await p.waitForFunction(() => SD.app.jobs.some((j) => j.view === "outfit"));
  assert.deepEqual(await app(p, () => { const j = SD.app.jobs.find((x) => x.view === "outfit"); return [j.person, j.wear, j.count, (SD.app.media.get(j.layout) || {}).kind, SD.app.lib.people[0].dress]; }), ["ACT01", "W02", 4, "layout", "W01"], "定案的人是開單子，身上那套不動；附灰模，才不會多畫一個人");
  await app(p, () => SD.go({ tab: "wear", wear: "W02" })); await waitDraw(p); await p.click('button[title="拿掉這一套"]'); await waitDraw(p); assert.deepEqual(await app(p, () => [SD.app.lib.wardrobe.map((w) => w.id), SD.nextWear(SD.app.lib)]), [["W01"], "W03"]);
});
step("匯入：同一個人兩邊寫得不一樣會問，按了才換；衣服撞號換號碼，穿的人跟著改；定案的身材不問", async (p) => {
  const r = await app(p, async () => {
    const lib = (f) => { const l = JSON.parse(JSON.stringify(SD.app.lib)); f(l); return l; }, file = (l) => new File([JSON.stringify({ kind: "shotdesk", v: 1, film: { ...SD.app.film, id: "F777", title: "別台的" }, library: l, takes: [], media: [] })], "x.shotdesk");
    const theirs = lib((l) => { l.people[0].height = 170; l.people[1].height = 165; l.people[1].build = { bust: 1.2 }; l.people[1].dress = "W01"; l.people[2].marks = ""; l.wardrobe = [{ id: "W01", name: "別人的洋裝", sex: "F", text: "", img: "" }]; l.words = { 珍珠項鍊: "a pearl necklace" }; });
    const x = await SD.importFilm(file(theirs)); SD.askUnlike(x.differ, "檔案裡的", "這裡的"); return { differ: x.differ.map((d) => [d.name, d.what.join()]), wear: SD.app.lib.wardrobe.map((w) => w.id + w.name), words: SD.app.lib.words, was: SD.app.lib.people[1].height };
  }); assert.deepEqual(r, { differ: [["乙", "身高,體型,衣服"]], wear: ["W01灰帽T", "W03別人的洋裝"], words: { 珍珠項鍊: "a pearl necklace" }, was: 161 });
  await see(p, "dialog"); assert.match(await p.innerText("dialog"), /乙：身高 165、體型、衣服/); await p.click('dialog button:text-is("換成檔案裡的")'); assert.deepEqual(await app(p, () => { const x = SD.app.lib.people[1]; return [x.height, x.build, x.dress]; }), [165, { bust: 1.2 }, "W03"]);
  await app(p, () => SD.undo()); assert.equal(await app(p, () => SD.app.lib.people[1].height), 161); await app(p, () => SD.editLib("收尾", (l) => { l.wardrobe = []; l.people = window.SD_DEMO.library().people.slice(0, 4); }));
});
step("匯入：衣服兩邊號碼不一樣，每場挑的、圖上記的、定裝照記的都跟著換，而且只換一次", async (p) => {
  const r = await app(p, async () => {
    const was = { id: SD.app.film.id, lib: SD.copy(SD.app.lib) }, w = (id, seed, name) => ({ id, seed, name, sex: "F", text: "", img: "" }); SD.editLib("自己的", (l) => { l.wardrobe = [w("W01", "suit", "套裝"), w("W02", "dress", "洋裝"), w("W03", "", "這裡才有的")]; }); await SD.flush();
    /* 那台的 W01 是洋裝、W02 是套裝，兩個號碼剛好對調；W03 是另一件，要換新號碼 */
    const one = { ...SD.copy(was.lib.people[1]), id: "ACT66", name: "新來的", dress: "W01", outfits: [{ id: "ACT66_X1", name: "定裝", wear: "W02" }] }, cut = SD.newCut("C010", 0, 4, { who: ["ACT66"], first: "F900_SC01_C010_S01" });
    const film = { ...SD.copy(SD.app.film), id: "F900", title: "換號碼", scenes: [{ id: "SC01", title: "", place: "SET01", light: "L1", script: "", lines: [], cuts: [cut], wear: { ACT66: "W01", ACT01: "W02", ACT02: "W03" } }, { id: "SC02", title: "", place: "SET01", light: "L1", script: "", lines: [], cuts: [] }] };
    await SD.importFilm(new File([JSON.stringify({ kind: "shotdesk", v: 1, film, library: { v: 1, people: [one], places: [], wardrobe: [w("W01", "dress", "洋裝"), w("W02", "suit", "套裝"), w("W03", "", "別的")] }, takes: [], media: [{ id: "F900_SC01_C010_S01", kind: "still", w: 9, h: 16, suit: { ACT66: "W01", ACT01: "W03" } }, { id: "ACT66_S01", kind: "still", w: 9, h: 16, view: "outfit", wear: "W02" }] })], "x.shotdesk"));
    const A = SD.app, name = (id) => (SD.suit(id) || {}).name, s = A.film.scenes[0], p = A.lib.people.find((x) => x.name === "新來的"), m = [...A.media.values()].find((x) => x.suit && x.id.endsWith("SC01_C010_S01")), out = [s.wear, m.suit].map((x) => Object.fromEntries(Object.entries(x).map(([k, v]) => [k, name(v)]))).concat([[name(p.dress), name(p.outfits[0].wear), name(A.media.get("ACT66_S01").wear)], "wear" in A.film.scenes[1]]);
    const gone = A.film.id; await SD.open(was.id); await SD.dropFilm(gone); SD.editLib("收尾", (l) => { l.wardrobe = was.lib.wardrobe; l.people = was.lib.people; }); return out;
  }); assert.deepEqual(r, [{ ACT66: "洋裝", ACT01: "套裝", ACT02: "別的" }, { ACT66: "洋裝", ACT01: "別的" }, ["洋裝", "套裝", "套裝"], false]);
});
step("選角：新角色接下一個流水號，拿掉的不重發；別名、背景和個性寫得進去；劇本打 f1、別名都認得，台詞不動", async (p) => {
  await app(p, async () => { await SD.newFilm("流水號"); SD.editLib("清空", (l) => { l.people = []; l.gone = []; }); SD.go({ board: "people", tab: "people", person: "" }); }); await waitDraw(p);
  const add = async () => { await p.locator("button", { hasText: "加角色" }).first().click(); await waitDraw(p); }, names = () => app(p, () => SD.app.lib.people.map((x) => x.name)), box = (name) => p.locator(".field", { has: p.locator("span", { hasText: new RegExp("^" + name + "$") }) }).locator("input, select, textarea").first();
  await add(); await add(); assert.deepEqual(await names(), ["F001", "F002"]); await box("性別").selectOption("M"); await waitDraw(p); assert.deepEqual(await names(), ["F001", "M001"]); await box("性別").selectOption("F"); await waitDraw(p); assert.deepEqual(await names(), ["F001", "F002"]); await box("性別").selectOption("M");
  await box("別名").pressSequentially(" Lin W "); await waitDraw(p); assert.equal(await box("別名").inputValue(), " Lin W ", "打到一半的空格不能吃掉"); await box("背景和個性").focus(); await waitDraw(p); assert.equal(await box("別名").inputValue(), "Lin W"); await box("別名").fill("值班店長"); await box("背景和個性").fill("基層做上來的。\n怕上面的人"); await waitDraw(p); assert.deepEqual(await app(p, () => { const x = SD.app.lib.people[1]; return [x.alias, x.story, !!x.born]; }), ["值班店長", "基層做上來的。\n怕上面的人", true]);
  assert.match(await p.innerText(".lineup"), /M001\s*值班店長/);
  assert.equal(await p.locator("text=有點長").count(), 0); await box("背景和個性").fill("怕上面的人。".repeat(101)); await waitDraw(p); await see(p, "text=有點長"); await box("背景和個性").fill("基層做上來的。\n怕上面的人"); await waitDraw(p); assert.match(await p.locator("h2", { hasText: "M001" }).locator("xpath=following-sibling::p[1]").innerText(), /^值班店長，男/); assert.match(await p.innerText(".body"), /背景和個性：基層做上來的。\n怕上面的人/);
  await add(); await app(p, () => SD.go({ person: SD.app.lib.people[2].id })); await waitDraw(p); await p.click('button[title="拿掉這個角色"]'); await waitDraw(p); await add(); assert.deepEqual(await names(), ["F001", "M001", "F003"], "F002 是拿掉的那位的，不給別人"); await app(p, () => SD.undo()); await app(p, () => SD.undo()); assert.deepEqual(await names(), ["F001", "M001", "F002"]);
  await app(p, () => { SD.setPlace("SET21"); SD.go({ board: "write" }); }); await waitDraw(p); await p.fill(".idea textarea", "f1在數鈔票，值班店長衝進來"); await p.fill(".pen > textarea", "鏡頭：櫃檯正面，不動。\n△ f1 坐在二號窗口的行員的位子，低頭數鈔票。\nf001：您稍等。電視在播 F1 喔。\n△ 值班店長衝到二號窗口的客人的位子。\n值班店長（急）：院長室在哪？");
  await p.click("text=照劇本排時間"); await waitDraw(p); const r = await app(p, () => { const s = SD.scene(), id = (n) => SD.app.lib.people.find((x) => x.name === n).id; return { who: s.lines.map((l) => [SD.nameOf(l.who), l.name, l.text]), acts: s.cuts.map((c) => c.act).join("|"), typed: s.script.includes("△ f1 坐在"), in: s.cuts.some((c) => ((c.block || {}).last || []).some((b) => b.who === id("M001"))) }; });
  assert.deepEqual(r.who, [["F001", "", "您稍等。電視在播 F1 喔。"], ["M001", "", "院長室在哪？"]]); assert(/F001坐在/.test(r.acts) && /M001衝到/.test(r.acts) && !/值班店長|f1/.test(r.acts) && r.typed && r.in, JSON.stringify(r));
  await nav(p, "寫戲"); await waitDraw(p); await p.locator(".idea button", { hasText: "把下面這份補齊" }).click(); await waitDraw(p); const j = await app(p, () => { const j = SD.app.jobs.find((x) => x.kind === "write"); return [j.idea, j.text]; }); assert.equal(j[0], "F001在數鈔票，M001衝進來"); assert.match(j[1], /△ F001 坐在[^]*\nF001：您稍等。電視在播 F1 喔。\n△ M001衝到[^]*\nM001（急）：院長室在哪？$/, "交給副導的寫號碼，台詞照抄"); await p.click("text=不要了"); await waitDraw(p);
});
step("匯入：這裡已經有的照片和聲音，不會被檔案裡的舊檔蓋掉；同一個檔名、內容不同又真的有用到的，換個檔名兩張都留；只有名字沒內容的才補", async (p) => {
  const r = await app(p, async () => {
    if (SD.app.film.demo) await SD.newFilm("搬回家"); if (!SD.app.lib.people.length) SD.editLib("加人", (l) => { l.people = window.SD_DEMO.library().people.slice(0, 4); }); await SD.flush();
    const A = SD.app, was = A.film.id, one = SD.copy(A.lib.people[0]), put = async (id, text, more) => { if (text) return SD.putMedia({ id, kind: "still", w: 9, h: 16 }, new Blob([text], { type: "image/png" })); const m = { id, kind: "still", w: 9, h: 16, made: 7, ...more }; A.media.set(id, m); await SD.box.put("media", id, m); };
    const read = async (id) => { const b = id && (await SD.box.get("blob", id)); return b ? b.text() : ""; }, N = (n) => `${one.id}_S${n}`, FAR = "F880_SC01_C010_S09", keys = Object.keys(one.img || {}), extra = () => [...A.media.keys()].filter((id) => id.startsWith(one.id + "_U")).length, before = extra();
    await put(N(71), "newer"); await put(N(72), "", { sent: true, size: 999 }); await put(N(73), ""); await put(N(75), "mine"); await put(N(76), "same"); await put(FAR, "my other film");      /* 72 的內容在家裡；73 哪裡都沒有內容；FAR 是我另一支片的圖 */
    const media = [71, 72, 73, 74, 75, 76].map((n) => [N(n), n === 76 ? "same" : "older" + n]).concat([["F901_SC01_C010_S01", "film"], [FAR, "their other film"]]).map(([id, text]) => ({ id, kind: "still", w: 9, h: 16, made: 1, data: "data:image/png;base64," + btoa(text) }));
    const film = { ...SD.copy(A.film), id: "F901", title: "搬回家的", scenes: [{ id: "SC01", title: "", place: "SET01", light: "L1", script: "", lines: [], cuts: [SD.newCut("C010", 0, 4, { who: [one.id], first: "F901_SC01_C010_S01", last: FAR })] }] };
    /* 檔案裡的那個人多選了兩張這裡沒選過的：75 同一個檔名、內容不同；76 一模一樣 */
    const x = await SD.importFilm(new File([JSON.stringify({ kind: "shotdesk", v: 1, film, library: { v: 1, people: [{ ...one, img: { ...one.img, extra: N(75), twin: N(76) } }], places: [], wardrobe: [] }, takes: [], media })], "x.shotdesk"));
    const c = A.film.scenes[0].cuts[0], now = A.lib.people.find((q) => q.id === one.id).img, out = { lost: x.lost, film: [await read(c.first), await read(c.last), c.last !== FAR, await read(FAR)], picks: [await read(now.extra), now.extra !== N(75), now.twin === N(76)], rest: keys.every((k) => now[k] === one.img[k]), had: [], more: extra() - before };
    for (const n of [71, 72, 73, 74, 75, 76]) { const m = await SD.box.get("media", N(n)); out.had.push([await read(m.id), !!m.sent]); }
    await SD.open(was); SD.editLib("收尾", (l) => { for (const k of ["extra", "twin"]) delete l.people.find((q) => q.id === one.id).img[k]; }); return out;
  });
  assert.deepEqual(r, { lost: 0, film: ["film", "their other film", true, "my other film"], picks: ["older75", true, true], rest: true, had: [["newer", false], ["", true], ["older73", false], ["older74", false], ["mine", false], ["same", false]], more: 1 });
});
step("匯入：兩邊各有一位 F001，不是同一個人就換號碼，劇本裡寫的一起換；是同一個人就對到他身上", async (p) => {
  const r = await app(p, async () => {
    const was = { id: SD.app.film.id, lib: SD.copy(SD.app.lib) }, one = (id, name, more) => ({ id, name, alias: "", story: "", sex: "F", age: 30, height: 160, hair: "long", build: {}, marks: "", note: "", img: {}, outfits: [], voice: {}, local: false, ...more });
    SD.editLib("這裡的", (l) => { l.people = [one("ACT01", "F001", { born: "a1" }), one("ACT02", "F002", { seed: "s-two", alias: "短髮妹", story: "愛計較" }), one("ACT03", "小安", { seed: "s-three" })]; l.gone = []; }); await SD.flush();
    /* 檔案裡：F001 是另一位；F003 就是這裡的 F002；F002 就是這裡改名叫小安的那位 */
    const theirs = [one("ACT01", "F001", { born: "b1" }), one("ACT02", "F003", { seed: "s-two", alias: "短髮妹", story: "愛計較，記仇" }), one("ACT03", "F002", { seed: "s-three" })];
    const cut = SD.newCut("C010", 0, 4, { who: ["ACT01", "ACT02"], act: "F001 站著，f3 看著她" }), film = { ...SD.copy(SD.app.film), id: "F901", title: "撞號", scenes: [{ id: "SC01", title: "", place: "SET01", light: "L1", idea: "F001和F003吵架", script: "△ F001 站著，f3 看著她。\nF003：F001 是誰？\nF002：我。", lines: [{ id: "L010", kind: "say", who: "ACT02", name: "F003", text: "F001 是誰？", how: "chat", face: "mate", at: 0, dur: 1 }], cuts: [cut] }] };
    const x = await SD.importFilm(new File([JSON.stringify({ kind: "shotdesk", v: 1, film, library: { v: 1, people: theirs, places: [], wardrobe: [] }, takes: [], media: [] })], "x.shotdesk")), s = SD.app.film.scenes[0];
    const out = { people: SD.app.lib.people.map((q) => [q.id, q.name, q.born || q.seed]), script: s.script, idea: s.idea, act: s.cuts[0].act, who: s.cuts[0].who, line: s.lines[0].name + "：" + s.lines[0].text, ask: x.differ.map((d) => [d.name, d.what.join()]), read: SD.parseScript(s.script, SD.app.lib.people).map((q) => q.who || q.text) };
    const gone = SD.app.film.id; await SD.open(was.id); await SD.dropFilm(gone); SD.editLib("收尾", (l) => { l.people = was.lib.people; l.gone = was.lib.gone || []; }); return out;
  });
  assert.deepEqual(r, { people: [["ACT01", "F001", "a1"], ["ACT02", "F002", "s-two"], ["ACT03", "小安", "s-three"], ["ACT04", "F004", "b1"]], script: "△ F004 站著，F002 看著她。\nF002：F001 是誰？\n小安：我。", idea: "F004和F002吵架", act: "F004 站著，F002 看著她", who: ["ACT04", "ACT02"], line: "F002：F001 是誰？", ask: [["F002", "背景和個性"]], read: ["F004站著，F002看著她。", "ACT02", "ACT03"] });
});
step("程式加人加到一半、你剛好也在改選角，兩邊都留著；別台刪片的時候你剛改完，片子留著", async (p) => {
  const r = await app(p, async () => {
    let runs = 0; const nap = (ms) => new Promise((ok) => setTimeout(ok, ms)), who = { id: "ACT77", name: "匯進來的", sex: "F", age: 30, height: 160, hair: "bob", build: {}, marks: "", note: "", img: {}, outfits: [], voice: {} };
    const job = SD.changeLib(async (l) => { runs++; await nap(150); l.people.push(who); }); await nap(50); SD.editLib("改特徵", (l) => { l.people[0].marks = "剛好在改"; }); await job; await SD.flush();
    const look = (l) => [l.people.some((x) => x.id === "ACT77"), l.people[0].marks], out = [runs, ...look((await SD.box.get("doc", "library")).doc), ...look(SD.app.lib)]; SD.editLib("收尾", (l) => { l.people = l.people.filter((x) => x.id !== "ACT77"); l.people[0].marks = ""; }); return out;
  }); assert.deepEqual(r, [2, true, "剛好在改", true, "剛好在改"]);
  const kept = await app(p, async () => { const now = SD.app.film.id, d = await SD.box.get("doc", now); await SD.box.put("doc", "F900", { ...d, id: "F900", rev: 3, dirty: true, doc: { ...d.doc, id: "F900" } }); await SD.dropFilm("F900", true); const a = !!(await SD.box.get("doc", "F900")); await SD.box.put("doc", "F900", { ...d, id: "F900", rev: 3, dirty: false, doc: { ...d.doc, id: "F900" } }); await SD.dropFilm("F900", true); return [a, !!(await SD.box.get("doc", "F900")), SD.app.film.id === now]; });
  assert.deepEqual(kept, [true, false, true]);
});
step("攝影棚：整包空景一次放，檔名認得出機位和燈光；站位圖換成空景加灰模，檔案不見就退回灰模", async (p) => {
  await app(p, () => SD.go({ board: "people", tab: "places" })); await waitDraw(p); const all = await app(p, () => SD.plateList()); assert.equal(all.length, 29); assert.match(await p.innerText(".body"), /空景圖還沒放進來/);
  const [f] = await Promise.all([p.waitForEvent("filechooser"), p.click("text=一次放進整包空景")]); const one = (name, w = 54) => ({ name, mimeType: "image/png", buffer: makePng(w, (w * 16) / 9) });
  await f.setFiles([...all.slice(0, 28).map((k) => one(k + ".480.png")), one("A_L1.960.png", 108), one("貓.png")]); await p.waitForFunction(() => /放好 28 張，1 張認不出來先跳過，還缺 1 張/.test((SD.app.toast || {}).text), null, { timeout: 15000 });
  const img = await app(p, () => { const x = SD.app.lib.places.find((y) => y.id === "SET01").img; return [Object.keys(x).length, SD.app.media.get(x.A_L1).w, x.G_L3_x || "", SD.plateOf(SD.app.lib.places[0], "F", "L1", []) === x.F_L2, SD.plateOf(SD.app.lib.places[0], "F", "L3", [{ top: "coat" }]) === x.F_L3_x]; }); assert.deepEqual(img, [28, 108, "", true, true], "大的蓋過小的；更衣室播出中跟開播前同一張；脫了外套，外套要在衣桿上");
  await app(p, () => SD.edit("一個 cut", (f) => { const s = f.scenes[0]; s.place = "SET01"; s.light = "L1"; s.cuts = [SD.newCut("C010", 0, 4, { cam: "A", act: "坐著", who: ["ACT01"] })]; })); const look = (k) => app(p, (n) => { const x = SD.frameOf(SD.scene(), 0, "first", 480); return n ? x.src : [!!x.real, x.gray]; }, k); assert.deepEqual(await look(), [true, true]);
  await p.waitForFunction(() => /^blob:/.test(SD.frameOf(SD.scene(), 0, "first", 480).src || ""), null, { timeout: 15000 }); const spot = (u) => app(p, async (src) => { const i = new Image(); i.src = src; await i.decode(); const c = document.createElement("canvas"); c.width = i.naturalWidth; c.height = i.naturalHeight; const g = c.getContext("2d"); g.drawImage(i, 0, 0); const at = (x, y) => g.getImageData(c.width * x, c.height * y, 1, 1).data[0]; return [at(0.05, 0.05), at(0.95, 0.5), at(0.5, 0.45)]; }, u);
  const a = await spot(await look(1)); assert(Math.abs(a[0] - 120) < 6 && Math.abs(a[1] - 120) < 6, "背景要是空景圖：" + a); assert(Math.abs(a[2] - 120) > 8, "中間要有人：" + a);
  const j = await app(p, async () => { const id = await SD.grayPicture("F003_SC01_C010", SD.block(SD.app.film, SD.scene(), 0, "first")); return SD.app.media.get(id).real; }); assert.equal(j, true, "送回家的站位圖要說明背景是真的");
  await app(p, () => SD.edit("站起來", (f) => { f.scenes[0].cuts[0].block = { first: [{ who: "ACT01", mark: "seat", pose: "stand" }] }; })); assert.deepEqual(await look(), [false, true], "站起來椅子會動，空景裡的不會，要退回灰模"); await app(p, () => SD.undo()); assert.deepEqual(await look(), [true, true]);
  await app(p, () => { SD.edit("還沒進來", (f) => { f.scenes[0].cuts[0].block = { first: [], last: [{ who: "ACT01", mark: "front", pose: "stand" }] }; }); SD.go({ board: "frames" }); }); await waitDraw(p); assert.equal(await p.locator(".duo >> text=直接用空景圖").count(), 1, "有人的那張不能這樣用"); await p.click(".duo >> text=直接用空景圖"); await waitDraw(p);
  assert.deepEqual(await app(p, () => { const c = SD.scene().cuts[0]; return [c.first === SD.app.lib.places.find((y) => y.id === "SET01").img.A_L1, c.last || ""]; }), [true, ""]); await app(p, () => { SD.undo(); SD.undo(); SD.go({ board: "people", tab: "places" }); }); assert.deepEqual(await look(), [true, true]);
  /* 記錄說有這張圖，但是手機和家裡都拿不到：先用灰模頂著，不能一片空白 */
  const g = await app(p, async () => { SD.app.media.set("SET01_A_L1", { id: "SET01_A_L1", kind: "still", type: "image/png", made: 1 }); SD.editLib("換一張", (l) => { l.places.find((y) => y.id === "SET01").img.A_L1 = "SET01_A_L1"; }); const id = await SD.grayPicture("F003_SC01_C010", SD.block(SD.app.film, SD.scene(), 0, "first")); return [!!SD.app.media.get(id).real, !!SD.frameOf(SD.scene(), 0, "first", 480).real]; }); assert.deepEqual(g, [false, false]);
  await app(p, () => { SD.app.media.delete("SET01_A_L1"); SD.editLib("收掉", (l) => { l.places.find((y) => y.id === "SET01").img = {}; }); });
});
step("學校、銀行、辦公室：選角板看得到，空景自己分到對的場景；分鏡換過去，機位、燈光、站位都跟著換；換回攝影棚也對", async (p) => {
  await app(p, () => { SD.edit("一個 cut", (f) => { const s = f.scenes[0]; s.place = "SET01"; s.light = "L1"; s.cuts = [SD.newCut("C010", 0, 4, { cam: "A", act: "站著", who: ["ACT01", "ACT02"], block: { first: [{ who: "ACT01", mark: "seat", pose: "sit_read" }, { who: "ACT02", mark: "seat2", pose: "sit" }], last: [{ who: "ACT01", mark: "seat", pose: "sit_read" }, { who: "ACT02", mark: "seat2", pose: "sit" }] } })]; }); SD.go({ board: "people", tab: "places" }); });
  const box = p.locator('.pick select[aria-label="場景"]'); assert.deepEqual((await box.locator("option").allInnerTexts()).slice(0, 9), ["小新聞棚", "高中教室（含走廊）", "男生廁所", "教職員辦公室", "小型銀行", "小型辦公室", "店到店取貨小店", "連鎖咖啡店和員工休息室", "健身房自由重量區"]); await box.selectOption({ label: "小型銀行" }); await waitDraw(p);
  /* 幾台機位照尺寸表算，場景組加機位的時候這裡不用改 */
  const [bank, office] = await app(p, () => ["SET21", "SET31"].map((id) => { const s = window.SD_SETS.sets.find((x) => x.id === id); return { cams: s.cams.length, all: s.cams.length * s.lights.length }; }));
  assert.equal(await p.locator(".body figure").count(), bank.cams); assert.match(await p.innerText(".body"), /營業中[^]*三點半以後[^]*半夜[^]*空景圖還沒放進來[^]*櫃檯正面/); assert.match(await p.innerText(".insp"), /營業廳 9\.5 × 13\.3 公尺[^]*二號窗口的行員/);
  await p.waitForFunction((n) => document.querySelectorAll('.body figure img[src^="blob:"]').length === n, bank.cams, { timeout: 60000 });
  const all = await app(p, () => SD.plateList(SD.app.lib.places.find((x) => x.id === "SET21"))), one = (name) => ({ name, mimeType: "image/png", buffer: makePng(54, 96) }); assert.equal(all.length, bank.all);
  const [f] = await Promise.all([p.waitForEvent("filechooser"), p.click("text=一次放進整包空景")]); await f.setFiles([...all.map((k) => one("SET21_" + k + ".480.png")), one("SET31_A_L1.960.png"), one("SET31_Z_L1.png")]);
  await p.waitForFunction((t) => ((SD.app.toast || {}).text || "").includes(t), `放好 ${bank.all + 1} 張，分到 2 個場景，1 張認不出來先跳過，還缺 小型辦公室 ${office.all - 1} 張`, { timeout: 30000 }); assert.deepEqual(await app(p, () => ["SET01", "SET21", "SET31"].map((id) => Object.keys(SD.app.lib.places.find((x) => x.id === id).img).length)), [0, bank.all, 1]);
  await nav(p, "分鏡"); await waitDraw(p); const field = (t) => p.locator(".field", { hasText: t }).locator("select").first(), man = () => app(p, () => SD.scene().cuts[0].block.first.map((x) => [x.mark, x.pose])), cut = () => app(p, () => { const x = SD.scene().cuts[0], b = SD.block(SD.app.film, SD.scene(), 0, "first"); return [x.cam, (SD.app.media.get(x.refs.plate) || {}).view, !!SD.realOf(b)]; });
  await field("場景（整場）").selectOption({ label: "小型銀行" }); await waitDraw(p); assert.deepEqual(await field("燈光（整場）").locator("option").allInnerTexts(), ["營業中", "三點半以後", "半夜"]); assert.equal(await field("機位").locator("option").count(), bank.cams + 1);
  assert.deepEqual(await man(), [["teller", "sit_hands"], ["cust", "counter"]], "攝影棚的位置換成這個機位的示範站位，存進去的也要換，家裡才看得懂"); assert.deepEqual(await cut(), ["A", "A_L1", true]);
  await field("燈光（整場）").selectOption({ label: "半夜" }); await field("機位").selectOption({ label: "E 提款機" }).catch(() => field("機位").selectOption("E")); await waitDraw(p); assert.deepEqual((await cut()).slice(0, 2), ["E", "E_L3"]); assert.deepEqual((await man()).map((x) => x[0]), ["atm", "atmq"]);
  /* 兩個人都貼在空景上，不是整張灰模；送回家的也註明背景是真的 */
  await p.waitForFunction(() => /^blob:/.test(SD.gray(SD.block(SD.app.film, SD.scene(), 0, "first"), 360) || ""), null, { timeout: 15000 }); const px = await app(p, async () => { const i = new Image(); i.src = SD.gray(SD.block(SD.app.film, SD.scene(), 0, "first"), 360); await i.decode(); const c = document.createElement("canvas"); c.width = i.naturalWidth; c.height = i.naturalHeight; const g = c.getContext("2d"); g.drawImage(i, 0, 0); const d = g.getImageData(0, 0, c.width, c.height).data; let n = 0; for (let k = 0; k < d.length; k += 4) if (Math.abs(d[k] - 120) > 14) n++; return n / (d.length / 4); }); assert(px > 0.03 && px < 0.7, "畫面裡人佔 " + px);
  assert.equal(await app(p, async () => SD.app.media.get(await SD.grayPicture("F003_SC01_C010", SD.block(SD.app.film, SD.scene(), 0, "first"))).real), true);
  await p.click("text=加一個人"); await waitDraw(p); assert.equal(new Set((await man()).map((x) => x[0])).size, 3, "第三個人不能跟別人站同一個地方"); await app(p, () => SD.undo());
  await field("場景（整場）").selectOption({ label: "小新聞棚" }); await waitDraw(p); assert.deepEqual((await man()).map((x) => x[0]), ["seat", "seat2"]); assert.equal((await cut())[2], false);
  await app(p, () => { SD.editLib("收掉", (l) => { for (const x of l.places) if (x.studio) x.img = {}; }); SD.go({ place: "" }); });
});
step("寫戲：換場景、挑機位和位置加進劇本；右邊看得到每個 cut 開始和結束站在哪，拍不到的會講", async (p) => {
  const pen = ".pen > textarea", script = () => app(p, () => SD.scene().script), marks = (k, i = 0) => app(p, ([k, i]) => SD.scene().cuts[i].block[k].map((x) => x.who + "@" + x.mark).sort(), [k, i]);
  await app(p, async () => { await SD.newFilm("插隊"); const one = (id, name, sex, height) => ({ id, name, sex, age: 30, height, hair: "long", build: {}, marks: "", note: "", img: {}, outfits: [], voice: {}, local: false }); SD.editLib("加人", (l) => { l.people = [one("ACT01", "林行員", "F", 163), one("ACT02", "阿德", "M", 172)]; }); SD.go({ board: "write" }); }); await waitDraw(p);
  /* 講到兩個地方：對得上的詞多的那間才是；主播是人不是地方，她也會去銀行 */
  const spot = (t) => p.waitForFunction((t) => (document.querySelector(".idea").innerText.match(/比較像「[^」]+」|現在選的是/) || ["沒講"])[0] === t, t);
  for (const [say, t] of [["主播去銀行匯款，行員認出她", "比較像「小型銀行」"], ["主播播到一半停電", "沒講"], ["林行員躲在銀行的廁所哭", "比較像「小型銀行」"], ["林行員躲在廁所哭", "比較像「男生廁所」"], ["林行員下班去吃乾麵", "比較像「小吃店和店裡的廁所」"], ["林行員躲在小吃店的男廁", "比較像「小吃店和店裡的廁所」"], ["公司加班的人叫滷味", "比較像「小型辦公室」"], ["", "沒講"]]) { await p.fill(".idea textarea", say); await spot(t); }
  for (const [say, t] of [["場景：小型銀行\n林行員：好。", "現在選的是"], ["場景：銀行的廁所\n林行員：好。", "比較像「小型銀行」"], ["", "沒講"]]) { await p.fill(pen, say); await spot(t); }
  await p.fill(".idea textarea", "銀行裡有人插隊，行員硬撐著笑"); await p.waitForFunction(() => /比較像「小型銀行」/.test(document.querySelector(".idea").innerText)); await p.click("text=換過去"); await waitDraw(p); assert.equal(await app(p, () => SD.scene().place), "SET21");
  await p.locator('select[aria-label="加一行鏡頭"]').selectOption("A"); await waitDraw(p); assert.equal(await script(), "鏡頭：櫃檯正面，不動。");
  await p.keyboard.type("\n△ 林行員坐在"); await p.locator('select[aria-label="加一個位置"]').selectOption("teller"); await waitDraw(p); await p.keyboard.type("的位子，低頭數鈔票。\n林行員：後面還有三位，請您稍等一下。\n△ 阿德衝到"); await p.locator('select[aria-label="加一個位置"]').selectOption("cust"); await waitDraw(p); await p.keyboard.type("的位子，手拍在櫃檯上。\n阿德（急）：我趕時間！");
  assert.equal(await script(), "鏡頭：櫃檯正面，不動。\n△ 林行員坐在二號窗口的行員的位子，低頭數鈔票。\n林行員：後面還有三位，請您稍等一下。\n△ 阿德衝到二號窗口的客人的位子，手拍在櫃檯上。\n阿德（急）：我趕時間！"); assert.equal(await p.innerText(".odd"), "C020：阿德講話的時候看不到臉，「櫃檯正面」拍二號窗口的客人的位置只拍得到身體。");
  await p.waitForFunction(() => { const l = document.querySelectorAll(".plan li"); return l.length > 1 && l[l.length - 1].querySelectorAll("img").length === 2; }); assert.equal(await app(p, () => SD.scene().cuts.length), 0, "還沒按之前只是先看"); const pics = await app(p, () => [...document.querySelectorAll(".plan li:last-child img")].map((x) => x.src)); assert.notEqual(pics[0], pics[1], "開始沒有他，結束有他");
  await p.fill(pen, (await script()).replace("衝到二號窗口的客人的位子", "衝到大門口")); await p.waitForFunction(() => /阿德要走到大門口，「櫃檯正面」拍不到那裡，畫面裡看不到人。要拍到的話，在這之前換成「大門口」/.test((document.querySelector(".odd") || {}).innerText)); await p.fill(pen, (await script()).replace("櫃檯正面", "空拍機")); await p.waitForFunction(() => /沒有「空拍機」這個機位/.test((document.querySelector(".odd") || {}).innerText)); await p.fill(pen, (await script()).replace("空拍機", "櫃檯正面").replace("大門口", "二號窗口的客人的位子")); await p.waitForFunction(() => { const o = document.querySelector(".odd"); return o && !/拍不到那裡|沒有「/.test(o.innerText); });
  /* 站在拍不到的地方：講清楚是誰、在哪裡、換哪個機位拍得到 */
  const kept = await script(); await p.fill(pen, "鏡頭：櫃檯正面，不動。\n△ 林行員坐在二號窗口的行員的位子。\n△ 阿德站在二號窗口的客人的位子。\n阿德：我就辦一件事。\n鏡頭：從櫃檯裡看客人，不動。\n阿德：很快。\n△ 林行員低頭蓋章。");
  await p.waitForFunction(() => /林行員在二號窗口的行員的位置，「從櫃檯裡看客人」拍不到，這個動作不會出現在畫面裡。要拍到的話，在這之前換成「櫃檯正面」或「兩個窗口」。/.test((document.querySelector(".odd") || {}).innerText)); await p.fill(pen, kept);
  const right = await script(); await p.fill(pen, right.replace("櫃檯正面", "兩個窗口") + "\n林行員：先生，請您先抽號碼牌。\n阿德：我就辦一件事。"); await p.waitForFunction(() => /「兩個窗口」拍過去，林行員的臉太小、阿德背對鏡頭，整場講話看不到表情。想看清楚：林行員講話用「櫃檯正面」，阿德講話用「從櫃檯裡看客人」。/.test((document.querySelector(".odd") || {}).innerText));
  await p.fill(pen, right.replace("手拍在櫃檯上", "坐在二號窗口的客人的位子")); await p.waitForFunction(() => /二號窗口的客人的位置沒有椅子，阿德先擺成站著。要坐的話，換一個有椅子的位置。/.test((document.querySelector(".odd") || {}).innerText)); await p.fill(pen, right); await p.waitForFunction(() => { const o = document.querySelector(".odd"); return o && !/椅子/.test(o.innerText); });
  await p.click("text=照劇本排時間"); await waitDraw(p); const n = await app(p, () => SD.scene().cuts.findIndex((c) => c.act.includes("衝到"))); assert(n > 0); assert.deepEqual([await marks("first", n), await marks("last", n)], [["ACT01@teller"], ["ACT01@teller", "ACT02@cust"]]); assert.deepEqual(await app(p, () => [...new Set(SD.scene().cuts.map((c) => c.cam))]), ["A"]);
  /* 站位的姿勢照坐著、站著分組；沒椅子的位置沒有坐著的；挑一個存進去 */
  await app(p, (n) => SD.go({ board: "board", cut: SD.scene().cuts[n].id, which: "last" }), n); await waitDraw(p); const pose = p.locator('select[aria-label="姿勢"]'); assert.deepEqual(await pose.evaluateAll((l) => l.map((s) => [...s.querySelectorAll("optgroup")].map((g) => g.label).sort())), [["坐著", "手上有事，頭轉向旁邊", "站著"], ["手上有事，頭轉向旁邊", "站著"]].map((l) => l.sort()));
  await pose.nth(1).selectOption({ label: "兩手拿著紙或資料" }); await waitDraw(p); assert.equal(await app(p, (n) => SD.scene().cuts[n].block.last[1].pose, n), "hold"); await app(p, () => SD.go({ board: "sound", which: "first" })); await waitDraw(p);
});
step("寫戲：別的地方寫好的整份貼進來：列出哪些不拍不唸，挑誰來演，拆成幾場，換掉沒有的機位，都能復原；副導補過的，備註還在", async (p) => {
  const was = await app(p, () => [SD.app.film.id, JSON.stringify(SD.app.lib.people)]), script = () => app(p, () => SD.scene().script), scenes = () => app(p, () => SD.app.film.scenes.map((s) => s.place)), says = (sel, re) => p.waitForFunction(([sel, re]) => new RegExp(re).test((document.querySelector(sel) || {}).innerText), [sel, re.source]);
  const bot = "好的！以下是根據您的想法寫的短劇劇本：\n\n# 《下播之後》\n\n**登場人物：**\n- 小美：電視台主播，30 歲\n- 阿強：導演，講話直接\n\n---\n\n## 第一場：攝影棚／夜／內\n\n**鏡頭 1（正面主鏡）**\n（燈光漸暗，小美還坐在主播台前。）\n\n**阿強**（拿著平板走過來）：今天的收視率出來了。\n**小美**（抬頭，微笑）：怎麼樣？\n（停頓）\n**小美**：（OS）又是零點三。\n*遠處傳來關燈聲*\n**字幕：** 每個人都有自己的戰場。\n\n## 第二場：咖啡店／白天／內\n\n**鏡頭 2（近景）**\n小美看著窗外，咖啡已經涼了。\n**店員**：小姐，要不要幫您換一杯熱的？\n**小美**：不用了，謝謝。\n「明天會更好的。」\n\n---\n希望這份劇本符合您的需求！";
  await app(p, async () => { await SD.newFilm("貼進來的"); const one = (id, name, sex, height) => ({ id, name, sex, age: 30, height, hair: "long", build: {}, marks: "", note: "", img: {}, outfits: [], voice: {}, local: false }); SD.editLib("加人", (l) => { l.people = [one("ACT01", "F001", "F", 168), one("ACT02", "M001", "M", 172)]; }); SD.go({ board: "write" }); }); await waitDraw(p);
  await p.fill(".pen > textarea", bot); await says(".seen", /這份寫了 2 場：攝影棚、咖啡店。一場只能在一個地方拍，先拆開再排。/); await says(".seen", /有 1 句沒寫是誰講的，不會唸：「明天會更好的/);
  await p.click(".asides summary"); assert.match(await p.innerText(".asides"), /有 \d 行不拍也不唸[^]*每個人都有自己的戰場/);
  /* 不在選角板上的人：挑一個來演，每一場的名字和動作一起換 */
  await p.selectOption('select[aria-label="找人演小美"]', "ACT01"); await waitDraw(p); assert.match(await script(), /\*\*F001\*\*：不用了[^]*/); assert(!/小美/.test((await script()).split("---")[1])); await p.click(".toast button"); await waitDraw(p); assert.equal(await script(), bot, "復原一個字都不能少");
  for (const [n, id] of [["小美", "ACT01"], ["阿強", "ACT02"]]) { await p.selectOption(`select[aria-label="找人演${n}"]`, id); await waitDraw(p); } assert.equal(await p.locator('select[aria-label^="找人演"]').count(), 1, "只剩店員沒人演");
  /* 拆場：每一場自己的場景和燈光，復原就是原本那一份 */
  const whole = await script(); await p.click(".foot button:has-text(\"拆成 2 場\")"); await waitDraw(p); assert.deepEqual(await scenes(), ["SET01", "SET51"]); await p.click(".toast button"); await waitDraw(p); assert.deepEqual([(await scenes()).length, await script()], [1, whole]); await p.click(".foot button:has-text(\"拆成 2 場\")"); await waitDraw(p);
  await p.click("text=照劇本排時間"); await waitDraw(p); const one = await app(p, () => { const s = SD.scene(); return [s.lines.map((l) => [l.kind, SD.nameOf(l.who), l.face, l.text]), s.cuts.every((c) => c.cam === "A"), [...new Set(s.cuts.flatMap((c) => c.who))].sort()]; });
  assert.deepEqual(one, [[["say", "M001", "mate", "今天的收視率出來了。"], ["say", "F001", "mate", "怎麼樣？"], ["say", "F001", "offm", "又是零點三。"], ["fx", "", "mate", "遠處傳來關燈聲"]], true, ["ACT01", "ACT02"]]); await see(p, ".tl-row.mind");
  /* 第二場：咖啡店沒有「近景」，旁邊直接換一個；只動那一行 */
  await app(p, () => SD.go({ board: "write", scene: SD.app.film.scenes[1].id })); await waitDraw(p); await says(".odd", /沒有「近景」這個機位/); const two = await script(); const pick = p.locator('select[aria-label="「近景」改用哪個機位"]'); await pick.selectOption(await pick.locator("option", { hasText: /^靠牆的位子/ }).getAttribute("value")); await waitDraw(p);
  const got = await script(), rows = (t) => t.split("\n"); assert.equal(rows(got).filter((x, i) => x !== rows(two)[i]).length, 1); assert(!/近景/.test(got)); await p.waitForFunction(() => !/沒有「/.test((document.querySelector(".odd") || { innerText: "" }).innerText));
  /* 交給副導：備註一起給它參考；它補完的，備註放回原本的位置 */
  await p.locator(".idea button", { hasText: "把下面這份補齊" }).click(); await waitDraw(p); const j = await app(p, () => SD.app.jobs.find((x) => x.kind === "write").text); assert.match(j, /場景：第二場：咖啡店[^]*店員：小姐/); assert.match(j, /備註：希望這份劇本/);
  await app(p, () => { const x = SD.app.jobs.find((y) => y.kind === "write"); x.state = "done"; x.result = "鏡頭：靠牆的位子，不動。\n△ F001坐在靠牆的皮長椅，看著窗外。\n店員：小姐，要不要幫您換一杯熱的？\nF001：不用了，謝謝。\nF001：明天會更好的。"; SD.app.jobRev++; SD.draw(); }); await see(p, ".draft");
  await p.click("text=換掉原本的"); await waitDraw(p); assert.equal(await script(), "場景：第二場：咖啡店／白天／內\n鏡頭：靠牆的位子，不動。\n△ F001坐在靠牆的皮長椅，看著窗外。\n店員：小姐，要不要幫您換一杯熱的？\nF001：不用了，謝謝。\nF001：明天會更好的。\n備註：希望這份劇本符合您的需求！");
  /* 貼錯格：整份貼到「想法」會講，按一下搬到劇本；寫大綱的不會被當成劇本 */
  const box = ".idea textarea", warn = (n) => p.waitForFunction((n) => document.querySelectorAll(".idea .whole").length === n, n), had = await script();
  await p.fill(box, "開頭：F001上播\n衝突：稿子拿反了\n結尾：她硬撐著笑"); await waitDraw(p); await warn(0); await p.fill(box, "小美：你來了。\n\n阿強：對。\n\n小美：坐。"); await warn(1);
  await p.click("text=接到下面的劇本後面"); await waitDraw(p); assert.deepEqual([await script(), await p.inputValue(box)], [had + "\n\n小美：你來了。\n\n阿強：對。\n\n小美：坐。", ""]); await warn(0); await p.click(".toast button"); await waitDraw(p); assert.equal(await script(), had); await warn(1);
  await app(p, async ([film, people]) => { const gone = SD.app.film.id; await SD.open(film); await SD.dropFilm(gone); SD.editLib("收尾", (l) => { l.people = JSON.parse(people); }); }, was); await waitDraw(p);
});
step("聽聲音：選單上沒有的語氣自己補一句；劇本括號裡寫的也留著；語氣改了，機器唸的那段標「舊的語氣」", async (p) => {
  const line = (i) => app(p, (i) => { const l = SD.scene().lines[i]; return [l.how, l.mood || ""]; }, i), note = p.locator(".field", { hasText: "語氣再補一句" }).locator("input"), rows = () => p.locator(".lines .tell").allInnerTexts(), was = await app(p, () => [SD.app.film.id, JSON.stringify(SD.app.lib.people)]);
  await app(p, async () => { await SD.newFilm("語氣"); const one = (id, name, sex, height) => ({ id, name, sex, age: 30, height, hair: "long", build: {}, marks: "", note: "", img: {}, outfits: [], voice: {}, local: false }); SD.editLib("加人", (l) => { l.people = [one("ACT01", "林主播", "F", 163), one("ACT02", "小安", "F", 158)]; }); SD.editScene("寫", (s) => { s.script = "鏡頭：正面主鏡，不動。\n△ 林主播在主播位。\n小安（像在背書，衝進來）：稿子反了。\n林主播：好。"; }); SD.go({ board: "write" }); }); await waitDraw(p);
  await p.click("text=照劇本排時間"); await waitDraw(p); await nav(p, "聽聲音"); await waitDraw(p); assert.deepEqual([await line(0), await line(1), await rows()], [["chat", "像在背書"], ["chat", ""], ["像在背書", "講話"]]);
  await p.locator(".lines tbody tr").nth(1).click(); await waitDraw(p); assert.deepEqual(await p.locator(".insp select[aria-label], .insp select").nth(1).locator("optgroup").evaluateAll((l) => l.map((x) => x.label)), ["情境", "情緒"]);
  const full = await app(p, () => { const s = SD.scene(), l = s.lines[1], id = SD.full(SD.app.film.id, s.id, l.id) + "_V01"; SD.app.media.set(id, { id, kind: "voice", by: "acting", dur: 1, text: l.text, how: "chat", made: Date.now() }); SD.edit("放", (f) => { const x = f.scenes[0].lines[1]; x.audio = id; x.src = "tts"; }); return id; }); await waitDraw(p); assert(!/舊的/.test(await p.innerText(".lines")));
  await note.fill(" 快哭出來"); assert.equal(await note.inputValue(), " 快哭出來", "打字的時候不能把空格吃掉"); await note.press("Tab"); await waitDraw(p); assert.deepEqual([await line(1), await rows()], [["chat", "快哭出來"], ["像在背書", "快哭出來"]]); assert.match(await p.innerText(".lines"), /舊的語氣/); assert.match(await p.innerText(".insp"), /表演聲音 1[\s\S]*舊的語氣/);
  await p.locator(".insp select").nth(1).selectOption({ label: "急" }); await waitDraw(p); assert.deepEqual(await rows(), ["像在背書", "急，快哭出來"]); await note.fill(""); await note.press("Tab"); await waitDraw(p); assert.deepEqual(await app(p, () => "mood" in SD.scene().lines[1]), false); await p.locator(".insp select").nth(1).selectOption({ label: "講話" }); await waitDraw(p); assert(!/舊的/.test(await p.innerText(".lines")), "改回來就不是舊的");
  await app(p, async ([id, film, people]) => { SD.app.media.delete(id); SD.editLib("換回來", (l) => { l.people = JSON.parse(people); }); await SD.open(film); }, [full, ...was]); await waitDraw(p);      // 後面的步驟還要用原本那支片和那幾個人
});
step("副導：想法或整份劇本交出去都帶著場景表；補齊的時候台詞被動到會講；規則寫一次就好，自己改得到", async (p) => {
  const jobs = () => app(p, () => SD.app.jobs.filter((j) => j.kind === "write").map((j) => [j.idea, j.text || "", (j.sees || {}).A, (j.half || {}).A])), done = (text) => app(p, (text) => { const A = SD.app, j = A.jobs.find((x) => x.kind === "write"); Object.assign(j, { state: "done", result: text }); A.jobRev++; SD.draw(); }, text);
  await nav(p, "寫戲"); await waitDraw(p); await p.click("text=照想法寫一份新的"); await waitDraw(p); assert.deepEqual(await jobs(), [["銀行裡有人插隊，行員硬撐著笑", "", ["teller", "cust"], ["cust"]]]); assert.deepEqual(await app(p, () => { const j = SD.app.jobs.find((x) => x.kind === "write"); return [j.tiny.A3.includes("teller"), j.back.A3.includes("cust"), "A" in j.tiny, "A" in j.back]; }), [true, true, false, false]); assert.match(await p.innerText(".idea"), /等電腦接上，副導會先寫這場/); await p.click("text=不要了"); await waitDraw(p); assert.deepEqual(await jobs(), []);
  const was = await app(p, () => SD.scene().script); await p.click("text=把下面這份補齊"); await waitDraw(p); assert.equal((await jobs())[0][1], was); await done(was.replace("我趕時間！", "我很趕！")); await see(p, ".draft"); assert.match(await p.innerText(".draft"), /有 1 句被改掉、漏掉或換了人講：「我趕時間！」/); await done(was.replace("阿德（急）：", "林行員（急）：")); await p.waitForFunction(() => /有 1 句被改掉、漏掉或換了人講：「我趕時間！」/.test(document.querySelector(".draft").innerText) && /林行員（急）/.test(document.querySelector(".draft").innerText)); assert.equal(await p.locator(".draft >> text=接在後面").count(), 0);
  await p.fill(".pen > textarea", was + "\n（停 1 秒）"); await p.waitForFunction(() => /你又改過劇本/.test(document.querySelector(".draft").innerText)); await done(was + "\n林行員（強裝鎮定）：先生，請您先抽號碼牌。"); await waitDraw(p); assert(!/換了人講/.test(await p.innerText(".draft"))); await p.locator(".draft").getByText("不要", { exact: true }).click(); await waitDraw(p);
  await p.click(".idea >> text=你的規則"); await waitDraw(p); assert.equal(await app(p, () => SD.app.ui.board), "setup"); assert.match(await p.innerText(".rules"), /固定鏡位[^]*突然衝進來[^]*擋鏡[^]*就算失敗/); await p.click("text=解鎖來改"); await waitDraw(p);
  const box = p.locator('textarea[aria-label="副導的規則，一行一條"]'); await box.press("Control+End"); await box.press("Enter"); await waitDraw(p); await p.keyboard.type("旁邊一直有人路過。"); await waitDraw(p); assert.match(await box.inputValue(), /就算失敗。\n旁邊一直有人路過。$/, "換行不能被吃掉"); assert.match(await app(p, () => SD.app.lib.taste), /旁邊一直有人路過。$/);
  const sec = p.locator(".sec", { hasText: "副導的規則" }); await sec.getByText("恢復原本的").click(); await waitDraw(p); assert.deepEqual(await app(p, () => ["taste" in SD.app.lib, /路過。$/.test(SD.taste(SD.app.lib))]), [false, false]); await p.click(".toast button"); await waitDraw(p); assert.match(await box.inputValue(), /路過。$/); await box.fill(""); await waitDraw(p); await p.click("text=鎖起來"); await waitDraw(p); assert.match(await p.innerText(".opts"), /沒有規則，副導自己決定/); assert.equal(await app(p, () => SD.taste(SD.app.lib)), "");
});
step("制服：分鏡挑這一場誰穿哪一套，選角那邊不動；有專用制服的場景先開那一類；換了衣服，舊的首尾幀會講", async (p) => {
  const now = () => app(p, () => ({ ...(SD.scene().wear || {}) })), kinds = (at = "dialog ") => p.locator(at + ".kinds button").allInnerTexts(), on = () => p.innerText('dialog .kinds button[aria-pressed="true"]'), slots = p.locator("dialog .slot");
  await app(p, async () => {
    window.keep = { id: SD.app.film.id, lib: SD.copy(SD.app.lib) }; await SD.newFilm("換制服");
    const one = (id, name, sex, more) => ({ id, name, sex, age: 30, height: 163, hair: "long", build: {}, marks: "", note: "", img: {}, outfits: [], voice: {}, local: false, ...more }), w = (id, name, sex, group) => ({ id, name, sex, group, text: name + "的樣子", img: "", from: "" });
    SD.editLib("放好", (l) => { l.people = [one("ACT01", "林行員", "F", { dress: "W01" }), one("ACT02", "阿德", "M")]; l.wardrobe = [w("W01", "套裝", "F", "便服"), w("W02", "制服甲", "F", "制服"), w("W03", "制服乙", "F", "制服"), w("W04", "櫃檯", "F", "銀行制服"), w("W05", "工作服", "M", "制服"), w("W06", "圍裙", "", "")]; });
    SD.setPlace("SET21"); SD.editScene("寫", (s) => { s.script = "鏡頭：櫃檯正面，不動。\n△ 林行員坐在二號窗口的行員的位子，低頭數鈔票。\n林行員：後面還有三位。\n△ 阿德走到二號窗口的客人的位子。\n阿德：我趕時間。"; }); SD.go({ board: "write" });
  }); await see(p, ".wearhint");
  /* 寫戲：只問穿得下那一類的人；按了直接開那一類 */
  assert.match(await p.innerText(".wearhint"), /^這個場景有「銀行制服」可以挑。\s*幫林行員挑$/); await p.click(".wearhint >> text=幫林行員挑"); await see(p, "dialog .slot"); assert.deepEqual(await kinds(), ["全部 5", "便服 1", "制服 2", "銀行制服 1", "其他 1"]); assert.equal(await on(), "銀行制服 1"); assert.equal(await slots.count(), 1);
  await p.locator("dialog .kinds button", { hasText: /^制服/ }).click(); await waitDraw(p); assert.equal(await slots.count(), 2); await p.click("dialog >> text=男裝女裝都看"); await waitDraw(p); assert.equal(await slots.count(), 3); await p.locator("dialog .kinds button", { hasText: "銀行制服" }).click(); await waitDraw(p); await slots.first().click(); await waitDraw(p);
  assert.deepEqual(await now(), { ACT01: "W04" }); assert.equal(await app(p, () => SD.app.lib.people[0].dress), "W01", "選角那邊不動"); assert.equal(await p.locator(".wearhint").count(), 0); await p.click(".toast button"); await waitDraw(p); assert.deepEqual(await now(), {}); assert.equal(await p.locator(".wearhint").count(), 1); await app(p, () => SD.redo());
  /* 沒有專用制服的場景：劇本寫到才講。寫了店名就是那一家的 */
  assert.deepEqual(await app(p, () => { const [w, v] = SD.app.lib.wardrobe.slice(4, 6), g = [w.group, v.group]; w.group = "麥當勞制服"; v.group = "藍鳥 店到店制服"; const l = ["她穿制服走進來", "她穿銀行的制服", "麥當勞店員端著餐盤", "她走進銀行", "藍鳥的店員在理貨", "她在店到店上班"].map((t) => (SD.groupIn("△ " + t) || {}).g || ""), at = ["小型銀行", "麥當勞", "小型辦公室", "制服店", "藍鳥門市"].map((name) => SD.groupAt({ name })); [w.group, v.group] = g; return [l, at]; }), [["制服", "銀行制服", "麥當勞制服", "", "藍鳥 店到店制服", "藍鳥 店到店制服"], ["銀行制服", "麥當勞制服", "", "", "藍鳥 店到店制服"]]);
  /* 分鏡：整場的衣服。男的在銀行沒有專用的，就看全部 */
  await p.click("text=照劇本排時間"); await waitDraw(p); await nav(p, "分鏡"); await waitDraw(p); const row = (name) => p.locator(".wears > div", { hasText: name }); assert.match(await row("林行員").innerText(), /櫃檯/); assert.match(await row("阿德").innerText(), /照選角那邊的/);
  await row("阿德").locator('button:text-is("換")').click(); await see(p, "dialog .slot"); assert.deepEqual([await kinds(), await on()], [["全部 2", "制服 1", "其他 1"], "全部 2"]); await p.click("dialog >> text=關掉"); await row("林行員").locator('button[title="這場照選角那邊的穿"]').click(); await waitDraw(p); assert.deepEqual(await now(), {}); assert.match(await p.innerText(".wears"), /照選角那邊的：套裝[^]*有「銀行制服」1 套/); await app(p, () => SD.undo());
  /* 首尾幀記得當時穿哪一套；後來換了，三個地方都會講。沒記的（自己傳的）不亂講 */
  await app(p, async (b) => { const blob = new Blob([Uint8Array.from(atob(b), (c) => c.charCodeAt(0))], { type: "image/png" }), at = SD.app.film.id + "_SC01_C010_"; for (const [id, suit] of [["S01", { ACT01: "W01" }], ["S02", { ACT01: "W04" }], ["U000a"]]) await SD.putMedia({ id: at + id, kind: "still", w: 54, h: 96, which: "first", ...(suit ? { suit } : {}) }, blob); SD.editScene("挑好", (s) => { s.cuts[0].first = at + "S01"; }); }, makePng(54, 96).toString("base64")); await waitDraw(p);
  assert.match(await p.innerText(".wears .warn"), /^C010 選好的首尾幀還穿著之前那套，要重出。/); await p.click("text=去重出"); await waitDraw(p); assert.equal(await app(p, () => SD.app.ui.board), "frames"); assert.match(await p.innerText(".main"), /林行員穿的是之前那套。這場後來換了衣服，要重出一張。/); assert.deepEqual(await app(p, () => [...document.querySelectorAll(".tray button")].map((b) => b.title.slice(-3) + (/舊衣服/.test(b.innerText) ? "舊" : "")).sort()), ["00a", "S01舊", "S02"]); assert.match(await p.innerText(".side, .insp"), /這場的衣服：林行員穿「櫃檯」。/);
  await p.locator('.tray button[title$="S02"]').click(); await waitDraw(p); assert.equal(await p.locator("text=穿的是之前那套").count(), 0);
  /* 跟本人比：還沒有核准的照片就沒有這顆按鈕。有了，圖裡的臉和身體照站位圖記的位置裁出來，跟核准的照片一樣大；角度可以點著換；自己傳的圖不知道誰在哪，放整張 */
  assert.equal(await p.locator("text=跟本人比").count(), 0); const said = () => app(p, () => [...document.querySelectorAll("dialog .tile")].map((t) => t.innerText.trim())), box = (k) => app(p, (n) => { const t = document.querySelectorAll("dialog .tile .pic")[n], a = t.getBoundingClientRect(), b = t.querySelector("img").getBoundingClientRect(); return { w: a.width, h: a.height, x: (b.left - a.left) / a.width, y: (b.top - a.top) / a.height, tall: b.height / a.height, wide: b.width / a.width }; }, k), close = (a, b, why) => assert.ok(Math.abs(a - b) < 0.02, `${why} ${a} ${b}`);
  await app(p, async (b) => { const blob = new Blob([Uint8Array.from(atob(b), (c) => c.charCodeAt(0))], { type: "image/png" }), one = SD.who("ACT01"), m = SD.app.media.get(SD.app.film.id + "_SC01_C010_S02"); for (const k of ["face_front", "face_3q", "view_front", "view_side"]) one.img[k] = await SD.putMedia({ id: "ACT01_" + k, kind: "still", w: 54, h: 96 }, blob); await SD.putMedia({ id: "ACT01_worn", kind: "still", w: 54, h: 96 }, blob); SD.suit("W04").img = one.img.view_front; Object.assign(one, { local: true, height: 164 }); m.seen = [{ who: "ACT01", x: 0.4, y: 0.3, far: 3, m: 0.4, size: 0.1, head: 1, torso: true, body: 20, look: 10 }, { who: "ACT99", x: 0.8, y: 0.3, m: 0.4, size: 0.1, head: 1 }, { who: "ACT02", size: 0 }]; m.like = { ACT01: 0.73 }; SD.draw(); }, makePng(54, 96).toString("base64")); await waitDraw(p);
  await p.click("text=跟本人比"); await see(p, "dialog .versus"); assert.match(await p.innerText("dialog"), /^C010 首幀，跟本人比\s+\d \/ 3\s+跟核准的臉比，73 分。\s+林行員/); assert.deepEqual(await said(), ["這張", "核准的臉，正面", "這張", "核准的全身，正面", "這場要穿的"]);
  const [f, mine, his] = [await box(0), await box(2), await box(3)]; close(f.y + 0.3 * f.tall, 0.5, "臉在中間"); close(f.x + 0.4 * f.wide, 0.5, "臉左右在中間"); close(mine.y + (0.3 - 0.115 * 0.4) * mine.tall, 0.08 / 1.8, "頭頂上面留一點"); close(mine.tall * 0.4, 1 / 1.8, "整個人剛好放得下"); close(mine.tall * 0.4, (his.tall * 0.957) / 1.64, "兩邊一公尺一樣長"); close(f.h / mine.h, 1, "同一排一樣高");
  await p.locator("dialog button.tile").first().click(); await waitDraw(p); assert.equal((await said())[1], "核准的臉，半側");
  /* 有穿著這場這套的定裝照：正面看就先拿那張比，點了才換；側身的先給側面。換過的角度，視窗關掉就忘了 */
  await app(p, () => { const one = SD.who("ACT01"); one.outfits = [{ id: "ACT01_view_front", name: "別套", wear: "W01" }, { id: "ACT01_worn", name: "銀行", wear: "W04" }]; SD.draw(); }); await waitDraw(p);
  assert.deepEqual((await said()).slice(1), ["核准的臉，半側", "這張", "核准的全身，穿這場的"]); await p.locator("dialog button.tile").nth(1).click(); await waitDraw(p); assert.deepEqual((await said()).slice(3), ["核准的全身，正面", "這場要穿的"]);
  await p.click("dialog >> text=關掉"); await app(p, () => { SD.app.media.get(SD.app.film.id + "_SC01_C010_S02").seen[0].body = -95; SD.draw(); }); await waitDraw(p); await p.click("text=跟本人比"); await see(p, "dialog .versus"); assert.deepEqual((await said()).slice(1), ["核准的臉，正面", "這張", "核准的全身，側面", "這場要穿的"]);
  await p.click("dialog >> text=下一張"); await waitDraw(p); assert.deepEqual(await said(), ["這張", "林行員", "林行員"], "沒有記誰在哪裡的，放整張");
  await p.click("dialog >> text=用這張"); await waitDraw(p); assert.equal(await p.locator("dialog").count(), 0); assert.doesNotMatch(await app(p, () => SD.scene().cuts[0].first), /S02$/); await app(p, () => SD.undo()); await waitDraw(p); assert.match(await app(p, () => SD.scene().cuts[0].first), /S02$/);
  await app(p, () => { const one = SD.who("ACT01"); one.img = {}; one.outfits = []; delete one.local; SD.suit("W04").img = ""; SD.draw(); }); await waitDraw(p);
  /* 整場換到別的地方拍也一樣：首尾幀不會自己變，三個地方都會講；換回來就沒事。自己傳的圖也記得傳的時候在哪 */
  const here = await app(p, () => { const s = SD.placeOf(SD.scene()); SD.app.media.get(SD.scene().cuts[0].first).place = s.id; SD.draw(); return s.name; }), old = new RegExp(`這是「${here}」的圖。場景換過了，要重出。`); await waitDraw(p); assert.equal(await p.locator("text=場景換過了").count(), 0);
  await app(p, () => SD.setPlace("SET51")); await waitDraw(p); assert.match(await p.innerText(".main"), old); assert.match(await p.innerText('.tray button[title$="S02"]'), /舊場景/); assert.doesNotMatch(await p.innerText('.tray button[title$="S01"]'), /舊場景/);
  await nav(p, "寫戲"); await waitDraw(p); assert.match(await p.innerText(".main"), /C010 選好的首尾幀還是原本的場景，要重出。/); await p.click("text=去重出"); await waitDraw(p); assert.equal(await app(p, () => SD.app.ui.board), "frames");
  await app(p, () => SD.undo()); await waitDraw(p); assert.equal(await p.locator("text=場景換過了").count(), 0);
  assert.deepEqual(await app(p, () => { const s = SD.scene(), f = (id) => { s.cuts[0].first = SD.app.film.id + "_SC01_C010_" + id; return SD.oldPics(s, 0); }, was = s.cuts[0].first, at = s.place, out = [f("S02"), f("S01"), f("U000a")]; s.place = "SET51"; out.push(f("S02")); s.place = at; s.cuts[0].first = was; return out; }), ["", "之前那套衣服", "", "原本的場景"]);
  /* 身材定案的人：先出穿著這套的定裝照，挑好了全身參考圖自己換過去；他另外指定的不動 */
  await app(p, () => { SD.editLib("定案", (l) => { Object.assign(l.people[0], { local: true, img: { view_front: "ACT01_X9" }, outfits: [{ id: "ACT01_X8", name: "外套脫一半" }] }); }); SD.editScene("帶圖", (s) => { s.cuts[0].refs.body = "ACT01_X9"; s.cuts[1].who = ["ACT01"]; s.cuts[1].refs.body = "ACT01_X8"; }); SD.go({ board: "board", cut: "C010" }); }); await waitDraw(p);
  await row("林行員").locator("text=出 4 張").click(); await waitDraw(p); assert.deepEqual(await app(p, () => SD.app.jobs.filter((j) => j.view === "outfit" && j.person === "ACT01" && j.wear === "W04").map((j) => j.count)), [4]); assert.match(await row("林行員").innerText(), /定裝照排著/);
  await app(p, () => { SD.editLib("挑好", (l) => { l.people[0].outfits.push({ id: "ACT01_X7", name: "櫃檯", wear: "W04" }); }); }); await waitDraw(p); assert.doesNotMatch(await row("林行員").innerText(), /定裝照/); const body = () => app(p, () => SD.scene().cuts.slice(0, 2).map((c) => c.refs.body));
  await row("林行員").locator('button[title="這場照選角那邊的穿"]').click(); await waitDraw(p); await row("林行員").locator('button:text-is("換")').click(); await see(p, "dialog .slot"); await slots.first().click(); await waitDraw(p); assert.deepEqual(await body(), ["ACT01_X7", "ACT01_X8"]); await row("林行員").locator('button[title="這場照選角那邊的穿"]').click(); await waitDraw(p); assert.deepEqual(await body(), ["ACT01_X9", "ACT01_X8"]);
  /* 服裝庫：照分類看，分類自己改得到 */
  await app(p, () => SD.go({ board: "people", tab: "wear", wkind: "", wear: "W06" })); await waitDraw(p); assert.deepEqual(await kinds(".body "), ["全部 6", "便服 1", "制服 3", "銀行制服 1", "其他 1"]); const kind = p.locator(".field", { hasText: "分類" }).locator("input"); await kind.fill("銀行制服"); await kind.press("Tab"); await waitDraw(p); assert.deepEqual(await kinds(".body "), ["全部 6", "便服 1", "制服 3", "銀行制服 2"]);
  await p.locator(".body .kinds button", { hasText: "銀行制服" }).click(); await waitDraw(p); assert.equal(await p.locator(".body .slot").count(), 2);
  await app(p, async () => { const id = SD.app.film.id; SD.app.jobs = SD.app.jobs.filter((j) => j.view !== "outfit"); await SD.open(keep.id); await SD.dropFilm(id); SD.editLib("收尾", (l) => { l.people = keep.lib.people; l.wardrobe = keep.lib.wardrobe || []; }); SD.go({ wkind: "", wear: "" }); });
});
step("場景：加自己拍的空景；還在用的不能拿掉；拿掉的號碼不再發", async (p) => {
  await app(p, () => SD.go({ board: "people", tab: "places" })); await p.click("text=加場景"); await p.fill('input[aria-label="場景名稱"]', "我的房間");
  const add = async () => { const n = await p.locator(".body figure img").count(), [f] = await Promise.all([p.waitForEvent("filechooser"), p.click("text=加空景照片")]); await f.setFiles({ name: "房間.png", mimeType: "image/png", buffer: makePng(270, 480) }); await p.waitForFunction((k) => document.querySelectorAll(".body figure img").length === k + 1, n); };
  await add(); await add(); const pl = () => app(p, () => { const x = SD.app.lib.places.find((y) => y.name === "我的房間"); return x && [x.id, x.cams.map((c) => c.id)]; }); assert.deepEqual(await pl(), ["SET02", ["P1", "P2"]]);
  await p.locator('button[title="拿掉這張"]').first().click(); await waitDraw(p); await add(); assert.deepEqual(await pl(), ["SET02", ["P2", "P3"]], "機位號碼用過不再發");
  await app(p, () => { SD.edit("一個 cut", (f) => { f.scenes[0].place = "SET02"; f.scenes[0].cuts = [SD.newCut("C010", 0, 4, { act: "站著", who: ["ACT01", "ACT02"] })]; }); }); await p.click('button[title="拿掉這個場景"]'); await p.waitForFunction(() => /還在用這個場景/.test((SD.app.toast || {}).text)); assert(await pl());
  await app(p, () => SD.edit("換回來", (f) => { f.scenes[0].place = "SET01"; })); await p.click('button[title="拿掉這個場景"]'); await waitDraw(p); assert.equal(await pl(), undefined); await app(p, () => SD.undo()); assert(await pl());
});
step("場景：平常的聲音每個地方先配好，換得掉、聽得到，自己錄的也可以；匯出帶著走，匯入不蓋掉這裡選好的", async (p) => {
  if (await app(p, () => SD.app.film.id === "F000")) await app(p, async () => { await SD.newFilm("平常的聲音"); SD.editLib("加一個自己拍的", (l) => l.places.some((x) => x.id === "SET02") || l.places.push({ id: "SET02", name: "我的房間", cams: [{ id: "P1", name: "門口" }] })); });      /* 示範片用的是另外一份名單，匯進來不會合在一起 */
  const row = p.locator(".body div.row", { has: p.locator('label:has-text("平常的聲音")') }).last(), pl = (id) => app(p, (id) => { const x = SD.app.lib.places.find((y) => y.id === id); return [x.bed, x.loud, x.tape]; }, id), at = (id) => app(p, (id) => SD.go({ board: "people", tab: "places", place: id }), id);
  for (const [id, want] of [["SET01", "ac"], ["SET12", "vent"], ["SET51", "fridge"], ["SET02", "ac"]]) { await at(id); await waitDraw(p); assert.equal(await row.locator("select").inputValue(), want, id); }
  assert.deepEqual(await pl("SET12"), [undefined, undefined, undefined], "只是看過，不會自己寫進去");
  await at("SET12"); await waitDraw(p); await row.locator("select").selectOption("rain"); await row.locator('button:text-is("大聲")').click(); await waitDraw(p); assert.deepEqual(await pl("SET12"), ["rain", 6, undefined]);
  await row.locator('button:text-is("聽")').click(); await p.waitForFunction(() => SD.sound.solo === "bed"); await row.locator('button:text-is("停")').click(); await p.waitForFunction(() => SD.sound.solo === "");
  assert.deepEqual(await app(p, async () => {      /* 還在準備就按停、馬上換一個地方聽：停掉的那個不能過一會兒自己響起來，也不能兩個疊在一起 */
    const P = AudioBufferSourceNode.prototype, old = P.start; let n = 0; P.start = function (...a) { n++; return old.apply(this, a); };
    try { const a = SD.sound.place(SD.bedOf({ id: "SET51" }), null); SD.sound.stop(); await a; const none = n; await Promise.all(["SET61", "SET12"].map((id) => SD.sound.place(SD.bedOf({ id }), null))); const now = SD.sound.solo; SD.sound.stop(); return [none, n, now, SD.sound.solo]; } finally { P.start = old; }
  }), [0, 1, "bed", ""]);
  await row.locator('button:text-is("聽")').click(); await p.waitForFunction(() => SD.sound.solo === "bed"); await p.locator('.body select[aria-label="場景"]').selectOption({ label: "我的房間" }); await waitDraw(p); assert.equal(await app(p, () => SD.sound.solo), "", "換去看別的場景，前一個就不要再響"); assert.equal(await row.locator('button:text-is("聽")').count(), 1); await at("SET12"); await waitDraw(p);
  await row.locator("select").selectOption("none"); await waitDraw(p); assert.equal(await row.locator('button:text-is("聽")').count(), 0, "不要就沒有東西可以聽"); await app(p, () => SD.undo()); await waitDraw(p); assert.deepEqual(await pl("SET12"), ["rain", 6, undefined]);
  const [f] = await Promise.all([p.waitForEvent("filechooser"), row.locator('button:text-is("放自己錄的")').click()]); await f.setFiles({ name: "廁所.wav", mimeType: "audio/wav", buffer: makeWav(3) }); await p.waitForFunction(() => SD.app.lib.places.find((x) => x.id === "SET12").bed === "own");
  const [bed, loud, tape] = await pl("SET12"); assert(/^SET12_R/.test(tape) && loud === 6 && bed === "own", tape); assert.equal(await row.locator("select option:checked").innerText(), "自己錄的"); assert.deepEqual(await app(p, () => SD.bedOf(SD.app.lib.places.find((x) => x.id === "SET12"))), { key: "", id: tape, db: -46 });
  await row.locator('button:text-is("聽")').click(); await p.waitForFunction(() => SD.sound.solo === "bed"); await p.waitForFunction(() => SD.sound.solo === "", null, { timeout: 12000 });      /* 放完自己停 */
  const back = await app(p, async () => {
    const { file } = await SD.exportFilm(), j = JSON.parse(await file.text()), was = SD.app.film.id, get = (id) => { const x = SD.app.lib.places.find((y) => y.id === id); return [x.bed, x.loud, x.tape]; };
    SD.editLib("這裡另外選", (l) => { const a = l.places.find((x) => x.id === "SET12"), b = l.places.find((x) => x.id === "SET51"); delete a.bed; delete a.loud; delete a.tape; b.bed = "fan"; }); j.library.places.find((x) => x.id === "SET51").bed = "road";
    await SD.importFilm(new File([JSON.stringify(j)], "x.shotdesk")); const got = [get("SET12"), get("SET51")]; await SD.open(was); return [j.media.some((m) => m.id === get("SET12")[2] && m.data), got];
  });
  assert.deepEqual(back, [true, [["own", 6, tape], ["fan", undefined, undefined]]]);
});
step("站位：換到自己拍的場景，灰模貼在照片上；拖、拉遠近、換方向都記得住，兩個人不會疊在一起", async (p) => {
  await nav(p, "分鏡"); await waitDraw(p); await p.locator(".field", { hasText: "場景（整場）" }).locator("select").selectOption({ label: "我的房間" }); await p.waitForFunction(() => document.querySelectorAll(".stage .who").length === 2);
  const man = () => app(p, () => SD.block(SD.app.film, SD.scene(), 0, "first").people), c = await app(p, () => { const x = SD.scene().cuts[0]; return [x.cam, x.refs.plate]; }); assert.equal(c[0], "P2"); assert.match(c[1], /^SET02_U/); let a = await man(); assert(a[1].x - a[0].x > 0.3);
  await p.waitForFunction(() => [...document.querySelectorAll(".stage .who")].every((i) => i.complete && i.naturalWidth > 10)); const w = p.locator(".stage .who").first(); await w.scrollIntoViewIfNeeded(); const r = await w.boundingBox(); await p.mouse.move(r.x + r.width / 2, r.y + r.height / 2); await p.mouse.down(); await p.mouse.move(r.x + r.width / 2 - 20, r.y + r.height / 2 + 9, { steps: 3 }); await p.mouse.up();
  let b = await man(); assert(b[0].x < a[0].x - 0.05 && b[0].y > a[0].y); assert.deepEqual([b[1].x, b[1].y], [a[1].x, a[1].y], "拖左邊的，右邊的不能動"); await app(p, () => SD.undo()); assert.equal((await man())[0].x, a[0].x); await app(p, () => SD.redo());
  const r2 = await p.locator(".stage .who").nth(1).boundingBox(); await p.mouse.move(r2.x + r2.width / 2, r2.y + r2.height / 2); await p.mouse.down(); await p.mouse.move(r2.x + r2.width / 2 + 15, r2.y + r2.height / 2, { steps: 3 }); await p.mouse.up(); const d = await man(); assert(d[1].x > b[1].x + 0.04 && d[0].x === b[0].x, "拖右邊的，左邊的不能動"); b = d;
  /* 灰模的腳真的踩在記下來的位置：從畫出來的圖量 */
  const foot = await app(p, () => { const i = document.querySelector(".stage .who"), s = document.querySelector(".stage").getBoundingClientRect(), r = i.getBoundingClientRect(); return [(r.left + r.width / 2 - s.left) / s.width, (r.top + (r.height * 2.1) / 2.2 - s.top) / s.height]; }); assert(Math.abs(foot[0] - b[0].x) < 0.01 && Math.abs(foot[1] - b[0].y) < 0.01, JSON.stringify([foot, b[0]]));
  await p.locator(".pair", { has: p.locator('select[aria-label="朝哪邊"]') }).first().locator('select[aria-label="朝哪邊"]').selectOption("back"); assert.equal((await man())[0].turn, "back");
  await p.locator(".field", { hasText: "場景（整場）" }).locator("select").selectOption({ label: "小新聞棚" }); await waitDraw(p); b = await man(); assert.deepEqual(b.map((x) => x.mark), ["seat", "seat2"], "換回攝影棚，兩個人不能坐同一張椅子"); assert.equal(await app(p, () => SD.scene().cuts[0].cam), "");
});

/* 另外開一台乾淨的。pinned：從 iPhone 主畫面的圖示打開。這裡沒有真的 iPhone，「分享」和「聲音用途」用假的頂著，只看有沒有叫對 */
const other = async (p, device, { pinned = false, host = "phone.localhost" } = {}, f) => {
  const c = await p.context().browser().newContext({ ...(device ? devices[device] : { viewport: { width: 1200, height: 800 } }), locale: "zh-TW" }), q = await c.newPage(), errs = []; q.on("pageerror", (e) => errs.push(e.message));
  await q.addInitScript((pinned) => {
    window.shared = []; const put = (k, value) => Object.defineProperty(navigator, k, { value, configurable: true });
    if (/iP(hone|ad)/.test(navigator.userAgent)) { put("standalone", pinned); put("audioSession", { type: "auto" }); put("canShare", (d) => d.files.length === 1); put("share", async (d) => { window.shared.push([d.files[0].name, d.files[0].size > 100, navigator.userActivation.isActive]); }); }
  }, pinned);
  await q.goto(`http://${host}:${srv.address().port}/`); await q.waitForFunction(() => window.SD && SD.app.ready); try { await f(q); } finally { await c.close(); } assert.deepEqual(errs, []);
};
const films = (q) => q.click('.topbar button[title="換片、開新片、匯出"]'), begin = async (q, name) => { await films(q); await q.fill('dialog input[aria-label="片名"]', name); await q.click("dialog >> text=開始"); await q.waitForFunction((n) => SD.app.film.title === n, name); };
step("電腦裝好之前先寫：iPhone 會說要從哪裡寫，桌機不用說；沒有鑰匙不能說成電腦沒開", async (p) => {
  const says = (q) => q.innerText("dialog");
  await other(p, "iPhone 13", {}, async (q) => { await films(q); assert.match(await says(q), /加入主畫面.*七天沒打開/); await q.keyboard.press("Escape"); await begin(q, "手機寫的"); await q.click('.topbar button[title="只存在這台"]'); assert.match(await says(q), /還沒設定[^]*加入主畫面/); });
  await other(p, "iPad Mini", { pinned: true }, async (q) => { await films(q); assert.match(await says(q), /這個圖示和 Safari 是分開存的/); });
  await other(p, "", {}, async (q) => { await films(q); assert.doesNotMatch(await says(q), /Safari/); });
  await other(p, "iPhone 13", { host: "localhost" }, async (q) => { await begin(q, "有網址沒鑰匙"); await q.click('.topbar button[title="只存在這台"]'); assert.match(await says(q), /還差一把鑰匙/); assert.doesNotMatch(await says(q), /加入主畫面/); await q.click("dialog >> text=/^連線$/"); await q.waitForFunction(() => /還沒貼鑰匙/.test((document.querySelector(".toast") || {}).innerText)); });
});
step("iPhone：匯出走「分享」，手指按下去那一刻才叫；匯入選得到自己的檔，選錯會講；按播放就算切靜音也有聲音", async (p) => {
  await other(p, "iPhone 13", { pinned: true }, async (q) => {
    await begin(q, "手機寫的"); await films(q); await q.click("dialog >> text=匯出這支片"); await q.click("dialog button >> text=存起來"); await q.waitForFunction(() => !SD.app.dialog);
    assert.deepEqual(await app(q, () => shared), [["手機寫的.shotdesk", true, true]]); const file = Buffer.from(await app(q, async () => (await SD.exportFilm()).file.text()));
    const pick = async (f) => { await films(q); const [box] = await Promise.all([q.waitForEvent("filechooser"), q.click("dialog >> text=匯入")]); assert.deepEqual(await box.element().evaluate((i) => [i.accept, i.isConnected]), ["", true]); await box.setFiles(f); };
    for (const bad of [Buffer.alloc(9000, 7), file.subarray(0, file.length - 40)]) { await app(q, () => { document.querySelector(".toast") && SD.say(""); }); await pick({ name: "別的.mp4", mimeType: "video/mp4", buffer: bad }); await q.waitForFunction(() => /不是從這裡匯出的檔案/.test((document.querySelector(".toast") || {}).innerText)); }
    await pick({ name: "手機寫的.shotdesk", mimeType: "application/octet-stream", buffer: file }); await q.waitForFunction(() => SD.app.film.id === "F002" && SD.app.film.title === "手機寫的"); assert.equal(await q.locator("input[type=file]").count(), 0);
    await app(q, () => SD.open("F000")); await nav(q, "聽聲音"); await q.locator('button[title^="播放"]').first().click(); await q.waitForFunction(() => SD.sound.playing); assert.equal(await app(q, () => navigator.audioSession.type), "playback");
  });
});
step("手機：下面只有四件事，其他收在「更多」；在裡面的時候「更多」亮著，按它回清單", async (p) => {
  await other(p, "iPhone 13", {}, async (q) => {
    const bar = () => app(q, () => [...document.querySelectorAll(".nav > button")].filter((b) => getComputedStyle(b).display !== "none").map((b) => b.title + (b.getAttribute("aria-current") ? "*" : ""))); await waitDraw(q);
    assert.deepEqual(await bar(), ["寫戲*", "聽聲音", "挑首尾幀", "挑片", "更多"]); await nav(q, "更多"); await waitDraw(q); assert.deepEqual(await q.locator(".menu b").allInnerTexts(), ["分鏡", "選角", "佇列", "進階設定"]);
    await q.click(".menu >> text=佇列"); await waitDraw(q); assert.equal((await bar()).pop(), "更多*"); assert.equal(await app(q, () => SD.app.ui.board), "queue"); await nav(q, "更多"); await waitDraw(q); assert.equal(await q.locator(".menu").count(), 1);
    for (const k of ["write", "setup", "more"]) { await app(q, (k) => SD.go({ board: k, adv: true }), k); await q.waitForTimeout(200); assert.equal(await app(q, () => document.documentElement.scrollWidth - innerWidth), 0, k); }
  });
});

/* 副導和聲音引擎的替身：主機會做的那半，直接把結果放回來。真的主機在 tests/together.js */
const cast = (q) => app(q, () => SD.editLib("加人", (l) => { for (const [id, name, sex] of [["ACT01", "小美", "F"], ["ACT02", "阿德", "M"]]) if (!l.people.some((x) => x.id === id)) l.people.push({ id, name, sex, age: 30, height: sex === "F" ? 163 : 178, hair: "short", build: {}, img: {}, outfits: [], voice: {} }); }));
const wrote = (q, text) => app(q, (text) => { const j = SD.app.jobs.find((x) => x.kind === "write"); Object.assign(j, { state: "done", result: text }); SD.app.jobRev++; SD.draw(); }, text);
const asked = (q) => app(q, () => SD.app.jobs.filter((j) => j.kind === "voice").map((j) => j.line));
const read = (q, ids, k = 1.6) => app(q, ([ids, k]) => { const s = SD.scene(); for (const id of ids) { const l = s.lines.find((x) => x.id === id), m = SD.full(SD.app.film.id, s.id, id) + "_V01"; SD.app.media.set(m, { id: m, kind: "voice", dur: SD.r2(l.dur * k), text: SD.saidText(l), how: l.how, made: Date.now() }); for (const j of SD.app.jobs.filter((x) => x.kind === "voice" && x.line === id)) SD.dropJob(j.id); } SD.draw(); }, [ids, k]);
const CLASS = "鏡頭：從座位看講台，固定。\n△ 小美站在講台上，翻開點名簿。\n小美：今天講第三章。\n△ 阿德從前門口走到講台上，手上拿著一張單子。\n阿德：妳這張還沒簽。\n小美（輕聲）：下課再簽，好嗎？\n阿德：現在簽。";
step("一句話做到底：按一次「交給副導」，場景、時間、配音、照聲音重切都自己接著做；中途關掉再開會接著做，復原回得去", async (p) => {
  await other(p, "", {}, async (q) => {
    const step = () => app(q, () => (SD.auto.of(SD.scene()) || {}).step || ""), bar = () => q.innerText(".bar"); await begin(q, "一句話"); await cast(q);
    await q.fill(".idea textarea", "小美在教室上課，阿德進來要她簽名"); await waitDraw(q); assert.match(await q.innerText(".idea"), /寫完自己接著排時間、配音，做到看得到分鏡/); await q.click("text=交給副導"); await waitDraw(q);
    assert.deepEqual([await step(), await app(q, () => SD.placeOf(SD.scene()).id)], ["write", "SET11"], "想法講到教室，還沒挑過場景就先選好"); assert.match(await q.innerText(".idea"), /寫好會自己排時間、配音/); assert.match(await q.innerText(".toast"), /場景照想法選了「高中教室/);
    await wrote(q, CLASS); await q.waitForFunction(() => SD.app.jobs.filter((j) => j.kind === "voice").length === 4); assert.deepEqual([await step(), await app(q, () => [SD.app.jobs.filter((j) => j.kind === "write").length, SD.scene().lines.length, SD.scene().cuts.every((c) => c.cam === "A")])], ["voice", [0, 4, true]]); await waitDraw(q); assert.match(await bar(), /還有 4 句，等電腦接上再配音/);
    const l = await asked(q), was = await app(q, () => SD.sceneEnd(SD.scene())); await read(q, l.slice(0, 2)); await q.waitForTimeout(1200); assert.deepEqual([await step(), await app(q, () => SD.scene().lines.filter((x) => x.audio).length)], ["voice", 0], "還沒到齊就不放，不然每來一句就重切一次");
    await q.waitForTimeout(700); await q.reload(); await q.waitForFunction(() => window.SD && SD.app.ready && document.querySelector(".bar")); assert.deepEqual([await step(), (await asked(q)).length], ["voice", 2], "關掉再開，接著做"); await read(q, l, 1.9);      /* 聲音檔的紀錄是替身放的，重開就沒了，再放一次 */
    await q.waitForFunction(() => (SD.auto.of(SD.scene()) || {}).step === "done"); const r = await app(q, () => { const s = SD.scene(); return { voiced: s.lines.every((x) => x.audio && x.src === "tts"), long: s.cuts.map((c) => SD.r2(c.out - c.in)), end: SD.sceneEnd(s), step: SD.app.jobs.length }; });
    assert(r.voiced && r.end > was + 2); assert(r.long.every((x) => x <= 5.3), "要照真的聲音重切：" + r.long); assert.equal(r.step, 0); await waitDraw(q); assert.match(await bar(), /做好了：\d+ 個 cut，\d+ 秒/); assert.match(await q.innerText(".toast"), /有聲音的分鏡做好了[^]*看分鏡/);
    await nav(q, "聽聲音"); await waitDraw(q); assert.match(await bar(), /做好了/); await q.click('.bar >> text=知道了'); await waitDraw(q); assert.equal(await q.locator(".bar").count(), 0);
    await q.keyboard.press("Control+z"); await waitDraw(q); assert.equal(await app(q, () => SD.scene().lines.some((x) => x.audio)), false); await q.waitForTimeout(1000); assert.deepEqual(await asked(q), [], "按了復原，不能又自己開始唸");
  });
});
step("一句話做到底，他中途插手：自己動筆就不蓋、改劇本就停下來等、自己錄的那句就用他的、按「先停」就停；開關在進階設定", async (p) => {
  await other(p, "", {}, async (q) => {
    const step = () => app(q, () => (SD.auto.of(SD.scene()) || {}).step || ""); await begin(q, "插手"); await cast(q); await q.fill(".idea textarea", "小美在教室上課，阿德進來要她簽名"); await q.click("text=交給副導"); await waitDraw(q);
    await q.fill(".pen > textarea", "小美：我自己寫。"); await wrote(q, CLASS); await see(q, ".draft"); await q.waitForFunction(() => !SD.auto.of(SD.scene())); assert.deepEqual([await step(), await app(q, () => SD.scene().script)], ["", "小美：我自己寫。"], "等的時候他自己動筆了，副導那份放旁邊");
    await q.locator(".draft").getByText("不要", { exact: true }).click(); await q.fill(".pen > textarea", ""); await q.click("text=交給副導"); await wrote(q, CLASS); await q.waitForFunction(() => SD.app.jobs.filter((j) => j.kind === "voice").length === 4);
    await q.click('.topbar button[title^="復原"]'); await q.waitForFunction(() => !SD.app.jobs.length); assert.deepEqual([await step(), await app(q, () => [SD.scene().script, SD.scene().cuts.length])], ["", ["", 0]], "按一次復原就回到還沒寫，排隊中的配音也收回來");
    await q.click("text=交給副導"); await q.fill(".pen > textarea", "小美：我自己寫。"); await wrote(q, CLASS); await q.click("text=換掉原本的"); await q.waitForFunction(() => SD.app.jobs.filter((j) => j.kind === "voice").length === 4); assert.equal(await step(), "voice", "按了放進去，後面一樣自己接著做"); const l = await asked(q);
    await nav(q, "寫戲"); await q.fill(".pen > textarea", CLASS.replace("現在簽。", "現在就簽，我等妳。")); await read(q, l); await q.waitForTimeout(1200); await waitDraw(q); assert.deepEqual([await step(), await app(q, () => SD.scene().lines.some((x) => x.audio))], ["voice", false], "劇本改到一半，不能拿舊的往下做"); assert.match(await q.innerText(".bar"), /劇本改過了/); assert.equal(await q.locator("text=照劇本重排").count(), 1); await nav(q, "聽聲音");
    await q.click('.bar >> text=照劇本重排'); await q.waitForFunction(() => SD.app.jobs.filter((j) => j.kind === "voice").length === 1); const [last] = await asked(q); assert(!l.includes(last), "改過的那句拿新號碼，不會認到舊的聲音"); assert.equal(await app(q, (id) => SD.scene().lines.find((x) => x.id === id).text, last), "現在就簽，我等妳。"); await waitDraw(q); assert.match(await q.innerText(".bar"), /還有 1 句/);
    /* 自己錄了那一句 */
    await app(q, async (id) => { const s = SD.scene(), a = await SD.putMedia({ id: SD.full(SD.app.film.id, s.id, id) + "_R01", kind: "voice", dur: 2.2, name: "我錄的" }, new Blob([new Uint8Array(64)], { type: "audio/wav" })); SD.useSound(s, s.lines.find((x) => x.id === id), a, 2.2, "rec"); }, last);
    await q.waitForFunction(() => (SD.auto.of(SD.scene()) || {}).step === "done"); assert.deepEqual([await asked(q), await app(q, () => SD.scene().lines.map((x) => x.src))], [[], ["tts", "tts", "tts", "rec"]], "他錄的不用再請機器唸，也不會被換掉");
    /* 先停 */
    await nav(q, "寫戲"); await q.fill(".pen > textarea", CLASS.replace("今天講第三章。", "翻到第三章。")); await q.click(".foot >> text=照劇本重排"); await see(q, "dialog"); assert.match(await q.innerText("dialog"), /1 句是你自己錄的，詞改過了/); await q.locator("dialog button", { hasText: /^重排$/ }).click(); await q.waitForFunction(() => SD.app.jobs.some((j) => j.kind === "voice")); await q.click(".bar >> text=先停"); await waitDraw(q); assert.deepEqual([await step(), await asked(q)], ["", []]);
    await nav(q, "進階設定"); await waitDraw(q); assert.match(await q.innerText(".main"), /寫戲到分鏡/); await app(q, () => SD.setNight({ auto: false })); await app(q, () => { SD.edit("清空", (f) => { const s = f.scenes[0]; s.script = ""; s.lines = []; s.cuts = []; }); }); await nav(q, "寫戲"); await q.click("text=交給副導"); await wrote(q, CLASS); await see(q, ".draft"); await q.waitForTimeout(1000); assert.deepEqual([await step(), await app(q, () => SD.scene().script)], ["", ""], "關掉就是以前那樣，寫好先給他看");
  });
});
step("看分鏡：圖好了自己開始播，人真的走過來，講話的那個名牌反白；開著又按一次不會卡住；手機那排按鈕看得全；存成影片一格都不少", async (p) => {
  const open = async (q) => { await begin(q, "看分鏡"); await cast(q); await app(q, (text) => { SD.setNight({ auto: false }); SD.setPlace("SET11"); SD.edit("寫", (f) => { f.scenes[0].script = text; }); }, CLASS + "\n△ 阿德把單子收好，從前門口走出去。\n小美（輕聲）：好。\n△ 小美走到黑板前，擦掉一行字。\n小美：我們再來一次。"); await q.click("text=照劇本排時間"); await waitDraw(q); await app(q, () => SD.reel(SD.scene())); await q.waitForFunction(() => SD.sound.playing, null, { timeout: 30000 }); };
  const pic = (q) => app(q, () => { const c = document.querySelector(".show-pic canvas"), d = c.getContext("2d").getImageData(0, 0, c.width, c.height).data, n = new Set(); let h = 0; for (let i = 0; i < d.length; i += 404) { n.add(d[i]); h = (h * 31 + d[i]) >>> 0; } return [n.size > 30, h, c.width]; });
  await other(p, "", {}, async (q) => {
    await open(q); await q.waitForTimeout(500); const a = await pic(q); assert(a[0], "畫面是空的"); await q.keyboard.press(" "); await waitDraw(q); assert.equal(await app(q, () => SD.sound.playing), false, "空白鍵要停得住");
    /* 走進來：一開始不在，中間在路上越走越近，最後站好。腳會動，不是用飄的 */
    const walk = await app(q, () => { const P = SD.reel.test.planOf(SD.scene()), x = P.list.find((y) => y.people.some((m) => !m.a && m.b)), m = x.people.find((y) => !y.a), far = (t) => { const d = SD.reel.test.during(m, t); return d && [Math.hypot(d.as.at[0] - m.b.as.at[0], d.as.at[1] - m.b.as.at[1]), d.as.pose.step || 0]; }; const [t0, t1] = m.go, l = [0.02, 0.25, 0.5, 0.75, 0.98].map((k) => far(t0 + (t1 - t0) * k)); return { before: t0 > x.c.in + 0.1 ? far(x.c.in) : null, l, after: far(x.c.out - 0.02), who: SD.nameOf(m.id), secs: t1 - t0 }; });
    assert.equal(walk.who, "阿德"); assert.equal(walk.before, null); assert(walk.l[0][0] > 1, "要從門口那邊走過來"); for (let i = 1; i < 5; i++) assert(walk.l[i][0] < walk.l[i - 1][0]); assert(new Set(walk.l.map((x) => x[1].toFixed(2))).size > 2, "腳沒有動"); assert(walk.after[0] < 0.01); assert(walk.secs > 0.8);
    /* 走出去、畫面上沒人了：走完剛好切，不要留一段空門。走了之後還有人在畫面外講話，就照劇本的時間先走 */
    const gone = await app(q, () => { const was = SD.scene().script, one = (tail) => { SD.edit("寫", (f) => { const s = f.scenes[0]; s.script = "鏡頭：前門口，不動。\n△ 阿德站在前門口，翻了一頁單子。\n阿德：老師在嗎？\n△ 阿德收起筆，往講台走。" + tail; SD.buildScene(s, SD.app.lib.people, [], SD.hallOf(s)); }); const x = SD.reel.test.planOf(SD.scene()).list.find((y) => y.people.some((m) => m.a && !m.b)), m = x.people.find((y) => !y.b); return [+(x.c.out - SD.reel.test.gone(m)).toFixed(2), SD.scene().lines.filter((l) => l.at > m.go[0] && l.at < x.c.out).length]; }; const r = [one("\n鏡頭：從座位看講台，固定。\n△ 小美站在講台上。\n小美：在。"), one("\n小美（畫面外左邊）：我在這裡，你先進來坐一下。")]; SD.edit("還回去", (f) => { const s = f.scenes[0]; s.script = was; SD.buildScene(s, SD.app.lib.people, [], SD.hallOf(s)); }); return r; });
    assert(gone[0][0] < 0.12 && gone[0][1] === 0, `走光了還留 ${gone[0][0]} 秒的空畫面`); assert(gone[1][0] > 1 && gone[1][1] === 1, "他走了之後才有人講話，不能等講完才走：" + gone[1]); await waitDraw(q);
    /* 走過去再拍桌：到了先把手舉起來，再拍下去。本來就站在那裡的也一樣 */
    const slam = await app(q, () => { const was = SD.scene().script, one = (text) => { SD.edit("寫", (f) => { const s = f.scenes[0]; s.script = "鏡頭：從座位看講台，固定。\n△ 小美坐在第一排。" + text + "\n阿德：通通坐好。"; SD.buildScene(s, SD.app.lib.people, [], SD.hallOf(s)); }); const P = SD.reel.test.planOf(SD.scene()), h = []; for (const x of P.list) for (const m of x.people) if (SD.nameOf(m.id) === "阿德") for (const q of m.post.filter((q) => /^sl/.test(q.to.as.pose.key))) for (let k = 0; k <= 20; k++) { const d = SD.reel.test.during(m, q.t[0] + ((q.t[1] - q.t[0]) * k) / 20); if (d) h.push([...d.as.pose.rh, q.t[0]]); } const z = h.map((x) => x[2]); return [Math.max(...z), z[z.length - 1], Math.max(...h.map((x) => x[0])) - h[h.length - 1][0], SD.scene().lines.slice(-1)[0].at - h[0][3]].map((x) => +x.toFixed(2)); }; const r = [one("\n△ 阿德從前門口走到講台上，一掌拍在講桌上。"), one("\n△ 阿德站在講台上，翻了一頁單子。\n阿德：安靜。\n△ 阿德一掌拍在講桌上。"), one("\n△ 阿德走到小美旁邊，一巴掌打在她臉上。")]; SD.edit("還回去", (f) => { const s = f.scenes[0]; s.script = was; SD.buildScene(s, SD.app.lib.people, [], SD.hallOf(s)); }); return r; });
    slam.forEach(([up, down, swing, left], i) => assert(up > 0.9 && (i < 2 ? down < 0.6 : down > 0.8 && swing > 0.25) && left > 0.3 && left < 2.2, "先舉手再打下去，打完才開口：" + JSON.stringify(slam))); await waitDraw(q);
    await q.keyboard.press("Home"); await waitDraw(q); await q.keyboard.press("ArrowRight"); await waitDraw(q); assert(Math.abs(await app(q, () => SD.sound.at - SD.scene().cuts[1].in)) < 0.05); await app(q, () => SD.sound.seek(SD.scene().lines[0].at + 0.3)); await q.waitForFunction(() => SD.reel.test.made.size > 20); await q.waitForTimeout(300); const on = await pic(q); await q.click('.show-bar >> text=字'); await q.waitForTimeout(200); assert.notEqual((await pic(q))[1], on[1], "字關得掉"); await q.click('.show-bar >> text=字');
    /* 開著又按一次（配好音的提示） */
    await app(q, () => SD.reel(SD.scene())); await q.waitForFunction(() => SD.sound.playing); const t = await pic(q); await q.waitForTimeout(1500); assert.notEqual((await pic(q))[1], t[1], "再按一次，畫面卡住了");
    /* 看到一半聲音到了：不用關掉重開 */
    await app(q, () => { window.runs = 0; const was = SD.sound.play; SD.sound.play = (...x) => { window.runs++; return was(...x); }; const s = SD.scene(); SD.giveSounds(s, [{ id: s.lines[0].id, dur: 3, audio: null, src: "tts" }], "聲音到了"); }); await q.waitForFunction(() => window.runs === 1 && SD.sound.playing);
    /* 存成影片：沒連電腦也先畫好、先記著 */
    await q.click("text=存成影片"); await q.waitForFunction(() => SD.app.jobs.some((j) => j.kind === "join" && j.ref), null, { timeout: 60000 }); const r = await app(q, async () => { const j = SD.app.jobs.find((x) => x.kind === "join"), b = new Uint8Array(await (await SD.box.get("blob", j.ref)).arrayBuffer()); let n = 0; for (let i = 0; i < b.length - 2; i++) if (b[i] === 255 && b[i + 1] === 216 && b[i + 2] === 255) n++; return [n, Math.ceil(SD.scene().cuts.slice(-1)[0].out * 12), j.scene, SD.app.media.get(j.ref).type]; });
    assert.deepEqual(r, [r[1], r[1], "SC01", "video/x-motion-jpeg"]); assert.match(await q.innerText(".show-bar"), /等電腦接上，配上聲音就好了/);
    /* 沒接成要講原因，再試一次就重畫一份。很長的戲放不下那麼多張（這裡把放得下的張數改小）：畫完眼前這一段就停，不會一直重畫；存出來的每一格都跟放得下的時候一樣 */
    const sum = () => app(q, async () => { const j = SD.app.jobs.filter((x) => x.kind === "join").pop(), b = new Uint8Array(await (await SD.box.get("blob", j.ref)).arrayBuffer()); let h = 7; for (const x of b) h = (Math.imul(h, 31) + x) >>> 0; return [b.length, h]; }), full = await sum();
    const [need, big] = await app(q, () => { const s = SD.scene(), n = SD.reel.test.planOf(s).list.map((x) => SD.reel.test.wants(s, x).length), j = SD.app.jobs.find((x) => x.kind === "join"); Object.assign(j, { state: "failed", say: "還沒安裝 ffmpeg" }); SD.app.jobRev++; const big = Math.max(...n) + 6; SD.reel.test.room(big); SD.reel.test.made.clear(); SD.sound.seek(0); SD.draw(); return [n.reduce((a, b) => a + b, 0), big]; }); assert(need > big * 1.3, `這場要夠長才考得到：要 ${need} 張，放得下 ${big} 張`);
    await q.waitForFunction(() => /影片沒接成：還沒安裝 ffmpeg/.test(document.querySelector(".show-bar").innerText) && !/還有 \d+ 張/.test(document.querySelector(".show-bar").innerText) && SD.reel.test.made.size > 0); await q.waitForTimeout(500); const still = () => app(q, () => [...SD.reel.test.made.keys()].join()), was = await still(); await q.waitForTimeout(700); assert.equal(await still(), was, "該畫的都畫好了還一直在重畫"); assert((await app(q, () => SD.reel.test.made.size)) <= big);
    await q.click("text=再試一次"); await q.waitForFunction(() => SD.app.jobs.some((j) => j.kind === "join" && j.state === "queued"), null, { timeout: 60000 }); assert.deepEqual(await sum(), full, "放不下的時候，存出來的影片要一模一樣"); await app(q, () => SD.reel.test.room(400)); await q.keyboard.press("Escape"); await q.waitForFunction(() => !document.querySelector(".show")); await q.waitForTimeout(200); assert.equal(await app(q, () => SD.sound.playing), false, "關掉就不能還在播");
  });
  await other(p, "iPhone 13", {}, async (q) => { await open(q); await waitDraw(q); const [w, over, n] = await app(q, () => [innerWidth, [...document.querySelectorAll(".show-bar button, .show-pic canvas")].filter((b) => { const r = b.getBoundingClientRect(); return r.left < -0.5 || r.right > innerWidth + 0.5 || r.bottom > innerHeight + 0.5; }).map((b) => b.title || b.tagName), document.querySelectorAll(".show-bar button").length]); assert.deepEqual([over, n], [[], 6], `螢幕寬 ${w}，有東西被切掉`); });
});

step("看分鏡的動作：做完就收手的中間演得到；先收好東西再走出去，往門口那邊走；拍桌從還沒拍的時候開始", async (p) => {
  await other(p, "", {}, async (q) => {
    await begin(q, "看動作"); await cast(q); await app(q, () => { SD.setNight({ auto: false }); SD.setPlace("SET11"); });
    /* 阿德在每個 cut 裡變成哪些樣子 [姿勢, 幾秒, 幾秒]，開頭和結尾是什麼樣子，什麼時候走、往哪邊走 */
    const run = (text) => app(q, (text) => {
      SD.edit("寫", (f) => { const s = f.scenes[0]; s.script = "鏡頭：從座位看講台，固定。\n△ 小美坐在第一排。\n" + text; SD.buildScene(s, SD.app.lib.people, [], SD.hallOf(s)); });
      const s = SD.scene(), T = SD.reel.test;
      return T.planOf(s).list.map((x) => [x, x.people.find((m) => SD.nameOf(m.id) === "阿德")]).filter(([, m]) => m).map(([x, m]) => ({ a: m.a && m.a.as.pose.key, b: m.b && m.b.as.pose.key, go: m.go, way: m.gate && Math.sign(m.gate.as.at[0] - (m.a || m.b).as.at[0]), does: [...m.pre, ...m.post].map((d) => [d.to.as.pose.key, ...d.t]), said: s.lines.filter((l) => SD.nameOf(l.who) === "阿德" && l.at >= x.c.in && l.at < x.c.out).map((l) => l.at), cut: [x.c.in, x.c.out] }));
    }, text);
    const give = (await run("△ 阿德站在講台上。\n阿德：拿去。\n△ 阿德把考卷遞給小美。\n阿德：看清楚。")).find((x) => x.does.some((d) => /^reach/.test(d[0]))), k = give ? give.does.findIndex((d) => /^reach/.test(d[0])) : -1;
    assert(give && !/^reach/.test(give.a) && !/^reach/.test(give.b) && give.does[k + 1] && give.does[k + 1][1] <= give.said.pop() + 0.01 && give.does[k + 1][1] > give.does[k][2], "遞過去、收回來、再開口：" + JSON.stringify(give));
    const left = (await run("△ 阿德站在講台上。\n阿德：下課。\n△ 阿德把考卷夾到腋下，走出畫面。\n小美：老師再見。")).pop(); assert(!left.b && left.does[0][0] === "stand" && left.go[0] - left.cut[0] > 0.7 && left.go[1] < left.cut[1], "先夾好再走：" + JSON.stringify(left));
    const door = (await run("△ 阿德站在講台上，把考卷收好，從前門口走出去。\n小美：老師再見。")).pop(); assert(door.a && !door.b && door.way === 1, "前門在講台的右手邊，往那邊走出去：" + JSON.stringify(door));
    const turn = (await run("△ 阿德站在講台上。\n阿德：下課。\n△ 阿德把考卷遞給小美，走到黑板前。\n阿德：看黑板。")).find((x) => x.go); assert(/^reach/.test(turn.does[0][0]) && turn.does[0][2] <= turn.go[0] + 0.01, "遞完才走：" + JSON.stringify(turn));
    const [slam] = await run("△ 阿德一掌拍在講桌上。\n阿德：通通坐好。"); assert(!/^slam/.test(slam.a) && /^slam/.test(slam.b) && slam.does[0][2] - slam.does[0][1] > 0.7, "從還沒拍的時候開始：" + JSON.stringify(slam));
  });
});

step("說明頁：現算的數字都算得出來，該填字的格子都有字", async (p) => {
  const q = await p.context().newPage(), bad = []; q.on("pageerror", (e) => bad.push(e.message));
  try {
    for (const n of fs.readdirSync(path.join(ROOT, "docs")).filter((f) => f.endsWith(".html"))) {
      await q.goto(new URL("docs/" + n, p.url()).href); await q.waitForFunction(() => document.readyState === "complete" && document.querySelector(".toc")); await waitDraw(q);
      const [odd, bare] = await app(q, () => [document.body.innerText.match(/.{0,20}(NaN|undefined|Infinity|\[object).{0,10}/g) || [], [...document.querySelectorAll("main span[id], .doc span[id], p span[id], li span[id], table[id] tbody")].filter((e) => !e.textContent.trim() && e.getAttribute("role") !== "status").map((e) => e.id || e.parentElement.id)]);
      assert.deepEqual([n, odd, bare], [n, [], []]);
    }
    assert.deepEqual(bad, []);
  } finally { await q.close(); }
});

(async () => {
  await new Promise((ok) => srv.listen(0, ok));
  const b = await chromium.launch({ args: ["--autoplay-policy=no-user-gesture-required"] }), c = await b.newContext({ viewport: { width: 1440, height: 860 }, locale: "zh-TW" }), p = await c.newPage(), bad = [];
  p.on("pageerror", (e) => bad.push(e.message)); p.on("console", (m) => m.type() === "error" && !/\/media\/SET01_A_L1\?/.test(m.location().url) && bad.push(m.text() + " " + m.location().url));      /* 那張是故意弄丟的 */
  await p.goto(`http://localhost:${srv.address().port}/`); await p.waitForFunction(() => window.SD && SD.app.ready && document.querySelector(".nav button"));
  let fail = 0;
  const run = steps.filter(([name]) => new RegExp(process.argv[2] || "").test(name));
  for (const [name, f] of run) { try { await f(p); console.log("過", name); } catch (e) { fail++; console.log("沒過", name, "\n   ", e.message.split("\n").slice(0, 40).join("\n    "), "\n   ", ((e.stack || "").match(/ui\.js:\d+:\d+/g) || []).join("、")); if (process.env.SHOT) await p.screenshot({ path: process.env.SHOT }); } }
  if (bad.length) { fail++; console.log("網頁錯誤：\n" + bad.slice(0, 10).join("\n")); }
  await b.close(); srv.close(); console.log(fail ? `有 ${fail} 項沒過` : `${run.length} 項都過`); process.exit(fail ? 1 : 0);
})();

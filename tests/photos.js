/* 打包（blender/pack.py）和照片頁（blender/page.py、page.html）：拿假照片從頭做一次，再用真的瀏覽器看、標、存。
   跑法：node tests/photos.js（PY=哪一個 python，要有 Pillow；要 playwright）。約 20 秒，不用真的照片，也不用 Blender。 */
const { chromium } = require("playwright"), { spawnSync } = require("child_process"), http = require("http"), fs = require("fs"), os = require("os"), path = require("path"), assert = require("assert");
const ROOT = path.join(__dirname, ".."), PY = process.env.PY || "python3", T = fs.mkdtempSync(path.join(os.tmpdir(), "photos-")), MIME = { ".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".json": "application/json", ".jpg": "image/jpeg" };      // 頁面讀得到的只有這幾種，zip 不一定，所以這裡一律不給
const py = (...a) => spawnSync(PY, a, { cwd: ROOT, encoding: "utf8", env: { ...process.env, PYTHONUTF8: "1" } }), run = (...a) => { const r = py(...a); assert.strictEqual(r.status, 0, r.stdout + r.stderr); return r.stdout.trim(); };

/* 每個場景、每個機位、每種時段一張純色的假照片，日期都訂在同一天 */
const FAKE = `
import os, sys, time
sys.path.insert(0, "blender")
import page
from PIL import Image
top, day, n = sys.argv[1], time.mktime((2026, 1, 2, 3, 4, 6, 0, 0, -1)), 0
def put(d, name, text=None):
    global n
    os.makedirs(os.path.join(top, d), exist_ok=True); p = os.path.join(top, d, name); n += 1
    open(p, "w").write(text) if text else Image.new("RGB", (60, 108), (n * 37 % 256, n * 71 % 256, 90)).save(p)
    os.utime(p, (day, day))
places, side = page.places()
for k, cams, lights in places:
    hall = k in ("SET01", "SET02")
    for c, _, _ in cams:
        for x in lights: put("hall" if hall else k, "%s_%s.960.png" % (c, x[0]) if hall else "%s_%s_%s.960.jpg" % (k, c, x[0]))
    put("hall" if hall else k, "cams.json", '{"id": "%s"}' % k)
`;
const LOOK = `
import glob, json, os, sys, zipfile
out = {}
for f in sorted(glob.glob(os.path.join(sys.argv[1], "*.zip"))):
    z = zipfile.ZipFile(f)
    assert z.testzip() is None, f
    out[os.path.basename(f)] = {i.filename: [i.CRC, list(i.date_time)] for i in z.infolist()}
print(json.dumps(out, ensure_ascii=False))
`;
const look = (d) => JSON.parse(run("-c", LOOK, d));
/* 網頁上那一份的清單：每一包有哪些檔 */
const LIST = (d) => JSON.parse(/^const P = (.*);$/m.exec(fs.readFileSync(path.join(d, "index.html"), "utf8"))[1]);

(async () => {
  const at = (...a) => path.join(T, ...a), ids = [11, 12, 13, 21, 31, 41, 51, 61, 71].map((n) => "SET" + n);
  run("-c", FAKE, at("done")); assert.deepStrictEqual(fs.readdirSync(at("done")).sort(), [...ids, "hall"].sort(), "多了新場景：pack.py 的 NAME、page.py 的 SETS 和這裡都要加");
  run("blender/pack.py", "--out", at("packs"), ...ids.map((k) => at("done", k)), at("done", "hall"));
  const packs = look(at("packs")), names = Object.keys(packs), files = Object.assign({}, ...Object.values(packs)), pics = Object.keys(files).filter((f) => f.endsWith(".jpg"));
  assert.strictEqual(new Set(pics.map((f) => f.split("/").pop())).size, pics.length, "同一張放了兩次");
  for (const [f, z] of Object.entries(packs)) { const d = f.slice(0, -4); assert(z[d + "/cams.json"], f + " 沒有 cams.json"); assert(Object.keys(z).every((n) => n.startsWith(d + "/")), f + " 的資料夾名字不對"); }
  assert(Object.values(files).every(([, d]) => d.join() === "2026,1,2,3,4,6"), "日期要留洗照片那天，匯入靠它分新舊");
  console.log("✓ 打包", names.length, "包，", pics.length, "張");

  /* 少一張、少一包都要停下來講 */
  fs.renameSync(at("done", "SET12", "SET12_A_L1.960.jpg"), at("away.jpg")); let r = py("blender/pack.py", "--out", at("packs2"), at("done", "SET12")); assert(r.status && /SET12_A_L1/.test(r.stderr), "少一張沒有講"); fs.renameSync(at("away.jpg"), at("done", "SET12", "SET12_A_L1.960.jpg"));
  fs.renameSync(at("packs", "空景_男生廁所.zip"), at("away.zip")); r = py("blender/page.py", "--out", at("page2"), at("packs")); assert(r.status && /SET12/.test(r.stderr), "少一包沒有講"); fs.renameSync(at("away.zip"), at("packs", "空景_男生廁所.zip"));
  console.log("✓ 少一張、少一包會停下來講是哪一張");
  run("blender/page.py", "--out", at("page"), at("packs")); run("blender/specpage.py", "--out", at("spec"));
  const list = LIST(at("page")), all = fs.readdirSync(at("page"), { recursive: true }).filter((f) => path.extname(f)); assert(all.every((f) => MIME[path.extname(f)]), "網頁讀不到這種檔：" + all.find((f) => !MIME[path.extname(f)]));
  for (const p of list) for (const [f, n, size] of p.f) { assert.strictEqual(fs.statSync(at("page", f)).size, size, f); assert(packs[p.n + ".zip"][p.n + "/" + n], n); } assert.strictEqual(list.flatMap((p) => p.f).length, Object.keys(files).length);
  /* 只給一個場景，其他照網頁上那一份：清單要跟全部重做的一樣，檔案只做那一個場景的 */
  fs.mkdirSync(at("few")); fs.copyFileSync(at("packs", "空景_男生廁所.zip"), at("few", "空景_男生廁所.zip")); run("blender/page.py", "--out", at("page3"), "--old", at("page", "index.html"), at("few"));
  assert.strictEqual(fs.readFileSync(at("page3", "index.html"), "utf8"), fs.readFileSync(at("page", "index.html"), "utf8")); assert(fs.readdirSync(at("page3")).filter((f) => f.endsWith(".jpg")).every((f) => f.startsWith("SET12"))); console.log("✓ 網頁上只有照片，沒有 zip；只改一個場景，其他照舊");
  /* 換了機器：網頁上的檔讀回來，變得回原本那幾包。讀壞一張、少讀一張都要講 */
  run("blender/page.py", "--back", "--out", at("back"), at("page")); assert.deepStrictEqual(look(at("back")), packs); const one12 = at("page", "SET12_A_L1.jpg"), good = fs.readFileSync(one12);
  for (const bad of [() => fs.writeFileSync(one12, good.subarray(1)), () => fs.rmSync(one12)]) { bad(); r = py("blender/page.py", "--back", "--out", at("back2"), at("page")); assert(r.status && /SET12_A_L1/.test(r.stderr), "讀回來的不對沒有講"); } fs.writeFileSync(one12, good); console.log("✓ 網頁上的檔變得回原本那幾包");

  let cut = 0, hits = []; const dir = { page: at("page"), spec: at("spec") };
  const srv = http.createServer((q, s) => {                            // cut：1 是收工那幾張只給一半，404 和 415 是不給
    const [, k, ...f] = decodeURIComponent(q.url.split("?")[0]).split("/"), p = path.join(dir[k] || "", f.join("/") || "index.html"), type = MIME[path.extname(p)];
    fs.readFile(p, (e, b) => { const photo = /SET51/.test(p), half = cut === 1 && photo && /_L3\.jpg$/.test(p), no = e ? 404 : !type ? 415 : cut > 1 && photo ? cut : 0; if (photo && !no && !half) hits.push(f.join("/")); s.writeHead(no || 200, { "Content-Type": type || "text/plain", "Cache-Control": "no-store" }); s.end(no ? "" : half ? b.subarray(0, b.length / 2) : b); });
  });
  await new Promise((k) => srv.listen(0, "127.0.0.1", k)); const url = `http://127.0.0.1:${srv.address().port}/`, b = await chromium.launch(), PC = { viewport: { width: 1280, height: 860 } }, PHONE = { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true };
  /* claude.ai 會給的「存檔」，這裡用假的：yes 真的存下來，no 他按不要，none 這個畫面不能存 */
  const open = async (size, mode, hash = "", where = "page/") => {
    const p = await (await b.newContext(size)).newPage(); p.bad = []; p.on("pageerror", (e) => p.bad.push(e.message)); p.on("console", (m) => m.type() === "error" && !/404|415/.test(m.text()) && p.bad.push(m.text()));
    await p.exposeFunction("put", (n, t) => { fs.mkdirSync(at("got"), { recursive: true }); fs.writeFileSync(at("got", n), Buffer.from(t, "base64")); });
    await p.addInitScript((mode) => { window.claude = { use: async () => (mode === "none" ? null : { save: async ({ filename, data }) => { if (mode === "no") throw Object.assign(new Error("no"), { code: "declined" }); const r = new FileReader(); await new Promise((k) => { r.onload = k; r.readAsDataURL(data); }); await window.put(filename, r.result.split(",")[1]); return { status: "saved" }; } }) }; }, mode);
    await p.goto(url + where + hash); return p;
  };
  const says = (p, sel, t) => p.waitForFunction(([s, t]) => document.querySelector(s).textContent.includes(t), [sel, t], { timeout: 20000 }), wide = (p) => p.evaluate(() => document.documentElement.scrollWidth - innerWidth), row = (i) => `#list li:nth-child(${i})`;

  let p = await open(PC, "yes", "#eatery"); assert.strictEqual(await p.locator("#tabs a").count(), 11); assert.strictEqual(await p.textContent("#tabs [aria-current]"), "小吃店"); assert.strictEqual(await p.locator("#roll img").count(), 48); await p.waitForFunction(() => [0, 1, 2].every((i) => { const m = document.querySelectorAll("#roll img")[i]; return m.complete && m.naturalWidth; }));
  await p.click("#all button >> nth=30"); assert.deepStrictEqual(await p.evaluate(() => [...document.querySelectorAll("#roll img")].flatMap((m, i) => (m.loading === "lazy" ? [] : i))), [0, 1, 2, 29, 30, 31, 32], "正在看的和前後幾張要先抓"); await p.click("#all button >> nth=0");
  await p.click("#no"); await p.click("#why button >> nth=1"); await p.click("#next"); await p.waitForTimeout(600); await p.click("#ok"); await says(p, "#msg", "標了 2 張，1 張假"); await p.reload(); await says(p, "#msg", "標了 2 張，1 張假"); console.log("✓ 看照片、標假的，重新打開還在");
  await says(p, "#got", "電腦"); assert.strictEqual(await p.locator("#list li").count(), names.length); await p.click(row(2) + " button"); await says(p, row(2) + " small", "存好了"); await p.click("#every"); await says(p, "#got", "存好了");
  const got = look(at("got")), one = Object.keys(got).find((f) => f !== "空景_全部.zip"); assert.deepStrictEqual(got[one], packs[one]); assert.deepStrictEqual(got["空景_全部.zip"], files); assert.deepStrictEqual(Object.keys(got[one]), Object.keys(packs[one])); console.log("✓ 存一包、存全部，檔名、順序、日期、內容跟打包的一模一樣");
  const cafe = list.findIndex((x) => x.k === "SET51-1") + 1, again = async (c, t) => { cut = c; await p.click(row(cafe) + " button"); await says(p, row(cafe) + " small", t); }; hits = [];
  await again(404, "回對話"); await again(415, "回對話"); await again(1, "再按一次"); const ok = new Set(hits); assert(ok.size > 4 && ok.size < list[cafe - 1].f.length); hits = []; await again(0, "存好了"); assert(hits.length && !hits.some((f) => ok.has(f)), "抓過的又抓了一次"); assert.deepStrictEqual(look(at("got"))[list[cafe - 1].n + ".zip"], packs[list[cafe - 1].n + ".zip"]); assert(!(await p.isDisabled("#every"))); assert.deepStrictEqual(p.bad, []);
  p = await open(PHONE, "no", "#packs"); await says(p, "#got", "電腦"); await p.tap(row(1) + " button"); await says(p, row(1) + " small", "沒有存"); assert.strictEqual(await wide(p), 0); assert.deepStrictEqual(p.bad, []);
  p = await open(PHONE, "none"); await says(p, "#got", "存不了"); assert(await p.isDisabled("#every")); console.log("✓ 斷線再按會接著抓；拿不到、他按不要、不能存，都有講，手機沒有超出畫面");
  for (const s of [PC, PHONE]) { p = await open(s, "none", "", "spec/"); await p.waitForTimeout(1200); assert.deepStrictEqual(p.bad, []); assert.strictEqual(await wide(p), 0); } console.log("✓ 規格頁單獨打開沒有壞");
  await b.close(); srv.close(); fs.rmSync(T, { recursive: true, force: true }); console.log("全部通過");
})().catch((e) => { console.error("✗", e.message, "\n暫存的東西在", T); process.exit(1); });

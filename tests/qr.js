/* 方塊碼：把各種長度的網址畫成圖，交給 OpenCV 的讀碼程式讀回來，要一字不差。用法：node tests/qr.js <有 cv2 的 python> */
const fs = require("fs"), os = require("os"), path = require("path"), vm = require("vm"), { spawnSync } = require("child_process");
const box = { window: {}, TextEncoder }; vm.runInNewContext(fs.readFileSync(path.join(__dirname, "../app/qr.js"), "utf8"), box);
const dir = fs.mkdtempSync(path.join(os.tmpdir(), "shotdesk-qr-")), rows = [], key = "Ab3_-xYz".repeat(4);
for (const t of ["a", "https://a.tw/", "https://someone.github.io/shotdesk/?k=" + key, "https://one-two-three-four.trycloudflare.com/?k=" + key, ...[14, 26, 42, 62, 84, 106, 122, 152, 180].flatMap((n) => [n - 1, n].map((k) => "https://x.tw/?k=".padEnd(k, "Q7k-_z")).map((s, i) => s.slice(0, n - 1 + i)))]) {
  const g = box.window.SD.qr(t), n = g.length + 8, s = 6, px = Buffer.alloc(n * s * n * s, 255);
  g.forEach((r, y) => r.forEach((c, x) => { if (c) for (let a = 0; a < s; a++) for (let b = 0; b < s; b++) px[((y + 4) * s + a) * n * s + (x + 4) * s + b] = 0; }));
  const f = path.join(dir, rows.length + ".pgm"); fs.writeFileSync(f, Buffer.concat([Buffer.from(`P5 ${n * s} ${n * s} 255\n`), px])); rows.push([f, t]);
}
const py = "import json,sys,numpy,cv2\nbad=0\nfor f,t in json.load(sys.stdin):\n g=cv2.imread(f,0); got=cv2.QRCodeDetector().detectAndDecode(g)[0]\n ok=got==t; bad+=not ok\n print('過' if ok else '讀不回來',(g.shape[0]//6-8-17)//4,len(t),'' if ok else repr(got))\nsys.exit(bad)";
const r = spawnSync(process.argv[2] || "python3", ["-c", py], { input: JSON.stringify(rows), encoding: "utf8" });
fs.rmSync(dir, { recursive: true }); console.log((r.stdout + r.stderr).trim()); process.exitCode = r.status;

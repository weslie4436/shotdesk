"""用 Safari 同一家的核心（WebKitGTK）把網頁走一遍。在台灣，iPhone、iPad 不管裝哪個瀏覽器，裡面都是這一家。
只能在 Linux 跑，先裝：apt-get install webkit2gtk-driver xvfb gstreamer1.0-libav gstreamer1.0-plugins-good fonts-noto-cjk
用法：python tests/safari.py [放截圖的資料夾]
它不是真的 iPhone。主畫面圖示、分享、側邊靜音、七天清資料，這裡都測不到（knowledge/phone-home.md），要拿真的手機按一次。"""
import base64, functools, glob, http.server, json, os, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="safari-")
PORT = 4466


class Site(http.server.SimpleHTTPRequestHandler):
    """影片要能只拿一段，不然 Safari 不肯播"""
    def log_message(self, *a): pass

    def do_GET(self):
        r = self.headers.get("Range")
        if not r: return super().do_GET()
        p = self.translate_path(self.path)
        try: b = open(p, "rb").read()
        except OSError: return self.send_error(404)
        a, z = r[6:].split("-"); a = int(a); z = min(int(z) if z else len(b) - 1, len(b) - 1)
        self.send_response(206)
        for k, v in (("Content-Type", self.guess_type(p)), ("Content-Range", f"bytes {a}-{z}/{len(b)}"), ("Content-Length", str(z - a + 1)), ("Accept-Ranges", "bytes")): self.send_header(k, v)
        self.end_headers(); self.wfile.write(b[a:z + 1])


class Safari:
    """最小的遙控器：照 WebDriver 的規矩送指令，不用另外裝東西"""
    def __init__(self):
        env = dict(os.environ, DISPLAY=":77", WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS="1", WEBKIT_DISABLE_COMPOSITING_MODE="1", LIBGL_ALWAYS_SOFTWARE="1", NO_AT_BRIDGE="1"); env.pop("HTTPS_PROXY", None)
        quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        self.mine = [subprocess.Popen(["Xvfb", ":77", "-screen", "0", "1500x1000x24", "-nolisten", "tcp"], **quiet)]; time.sleep(1)
        self.mine.append(subprocess.Popen(["WebKitWebDriver", f"--port={PORT}"], env=env, **quiet)); time.sleep(1.2); self.s = ""
        app = sorted(glob.glob("/usr/lib/*/webkit*gtk-*/MiniBrowser"))[-1]
        try: self.s = "/session/" + self.call("POST", "/session", {"capabilities": {"alwaysMatch": {"webkitgtk:browserOptions": {"binary": app, "args": ["--automation"]}}}}, 30)["sessionId"]
        except BaseException: self.bye(); raise
        self.call("POST", self.s + "/window/rect", {"x": 0, "y": 0, "width": 390, "height": 844})

    def call(self, how, path, body=None, wait=60):
        q = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", method=how, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        try: return json.load(urllib.request.build_opener(urllib.request.ProxyHandler({})).open(q, timeout=wait))["value"]
        except urllib.error.HTTPError as e: raise RuntimeError(e.read().decode()[:400]) from None

    def go(self, url): self.call("POST", self.s + "/url", {"url": url})
    def js(self, code): return self.call("POST", self.s + "/execute/sync", {"script": code, "args": []})

    def run(self, code):
        r = self.call("POST", self.s + "/execute/async", {"script": "const done = arguments[arguments.length - 1]; (async () => {" + code + "})().then((x) => done({ ok: x === undefined ? null : x }), (e) => done({ err: String(e && e.message || e) }))", "args": []})
        if r.get("err"): raise RuntimeError(r["err"][:400])
        return r["ok"]

    def until(self, code, t=20):
        end = time.time() + t
        while time.time() < end:
            if self.js(f"return !!({code})"): return
            time.sleep(.1)
        raise RuntimeError("等不到：" + code[:200])

    def find(self, what): return list(self.call("POST", self.s + "/element", {"using": "xpath" if what.startswith("//") else "css selector", "value": what}).values())[0]
    def click(self, what): self.call("POST", f"{self.s}/element/{self.find(what)}/click", {})
    def button(self, text): self.click(f"//button[contains(normalize-space(.), '{text}')]")
    def keys(self, what, text): self.call("POST", f"{self.s}/element/{self.find(what)}/value", {"text": text})
    def shot(self, name): open(os.path.join(OUT, name + ".png"), "wb").write(base64.b64decode(self.call("GET", self.s + "/screenshot")))

    def bye(self):
        try: self.s and self.call("DELETE", self.s, None, 10)
        except Exception: pass
        for p in reversed(self.mine): p.terminate()


steps = []
def step(name): return lambda f: steps.append((name, f)) or f
def nav(w, name):
    """手機下面只有每天要做的四件事，其他頁要先按「更多」"""
    bar = f'.nav button[title="{name}"]'
    if w.js(f"return !document.querySelector('{bar}')"): w.click('.nav button[title="更多"]'); w.until("document.querySelector('.menu')"); w.click(f"//ul[@class='menu']//button[.//b[normalize-space(.)='{name}']]")
    else: w.click(bar)
    w.until(f"SD.boards.find((b) => b.label === '{name}').key === SD.app.ui.board && document.querySelector('.nav [aria-current]')"); time.sleep(.6)
def ready(w): w.until("window.SD && SD.app && SD.app.ready"); w.js("window.oops = []; addEventListener('error', (e) => oops.push(String(e.message))); addEventListener('unhandledrejection', (e) => oops.push(String(e.reason && e.reason.message || e.reason)));")
PLAYERS = "[...document.querySelectorAll('%s video')]"


@step("每一頁都打得開，沒有破圖，也不會左右晃")
def _(w):
    for n in ("寫戲", "聽聲音", "挑首尾幀", "挑片", "分鏡", "選角", "佇列", "進階設定"):
        nav(w, n); time.sleep(1); w.shot(n)
        assert w.js("return [[...document.images].filter((i) => i.complete && !i.naturalWidth && getComputedStyle(i).visibility !== 'hidden').length, document.documentElement.scrollWidth - innerWidth]") == [0, 0], n

@step("開新片、寫劇本、照劇本排時間；關掉重開還在")
def _(w):
    w.click('.topbar button[title="換片、開新片、匯出"]'); w.until("document.querySelector('dialog[open]')"); w.shot("片子"); w.keys('dialog input[aria-label="片名"]', "Safari 開的"); w.click("//dialog//button[normalize-space(.)='開始']"); w.until("SD.app.film.title === 'Safari 開的'")
    nav(w, "寫戲"); w.js(r"SD.edit('寫劇本', (f) => { f.scenes[0].script = '△ 主播翻稿子。\n主播（播報）：各位觀眾晚安。\n主播（小聲）：欸，便當到了沒？'; })"); time.sleep(.4); w.button("照劇本排時間"); w.until("SD.scene().lines.length === 2 && SD.scene().cuts.length")
    w.run("await SD.flush()"); w.go(w.home); ready(w); assert w.js("return [SD.app.film.title, SD.scene().lines.length]") == ["Safari 開的", 2]

@step("匯出再匯入變成另一支；選錯檔會用中文講")
def _(w):
    assert w.run("const f = (await SD.exportFilm()).file; await SD.importFilm(new File([f], 'x.shotdesk')); return SD.app.film.id;") == "F002"
    assert "不是從這裡匯出" in w.run("try { await SD.importFilm(new File([new Uint8Array(9000)], 'x.mp4')); } catch (e) { return e.message; }")

@step("挑片：兩支一起播，只有一支出聲")
def _(w):
    p = PLAYERS % ".takes"; w.run("await SD.open('F000')"); nav(w, "挑片"); w.until(f"{p}.length > 1 && {p}.every((v) => v.readyState >= 2)"); w.click('.scrub button[title^="播放"]'); time.sleep(1.5)
    now = w.js(f"return {p}.map((v) => [v.paused, v.muted, v.currentTime])"); assert all(not a and t > .4 for a, _, t in now) and sum(not m for _, m, _ in now) == 1, now
    w.click('.scrub button[title^="播放"]'); w.shot("兩支一起播")

@step("接起來看：第一段播完，第二段自己接上；切走再回來是停的")
def _(w):
    p = PLAYERS % ".joined"; nav(w, "挑片"); w.js("SD.go({ scene: 'SC05', cut: 'C010', take: '', tab3: 'join' })"); w.until(f"{p}.some((v) => v.readyState >= 2)"); w.button("開始播"); seen = set(); end = time.time() + 25
    while time.time() < end and len(seen) < 2: seen |= {i for i, (top, off) in enumerate(w.js(f"return {p}.map((v) => [v.style.opacity === '1', v.paused || v.currentTime < .03])")) if top and not off}; time.sleep(.2)
    assert len(seen) == 2, "第二段沒有接上"; w.shot("接起來看"); nav(w, "分鏡"); nav(w, "挑片"); w.until(f"{p}.length === 2 && {p}.every((v) => v.paused) && /開始播/.test(document.querySelector('.scrub.wrap').innerText)")

@step("試聽整場，播放頭有在走")
def _(w): w.js("SD.go({ scene: 'SC01', cut: 'C010' })"); nav(w, "聽聲音"); w.click('button[title^="播放"]'); w.until("SD.sound.playing && SD.sound.at > .5"); w.js("SD.sound.stop()")

@step("場景平常的聲音：按「聽」會響，放完自己停")
def _(w):
    nav(w, "選角"); w.js("SD.go({ tab: 'places', place: 'SET51' })"); w.until("[...document.querySelectorAll('button')].some((b) => b.textContent.trim() === '聽')"); w.click("//button[normalize-space(.)='聽']"); w.until("SD.sound.solo === 'bed'"); time.sleep(1.5); w.shot("場景平常的聲音")
    w.until("SD.sound.solo === ''"); assert w.js("return SD.sound.wave('fridge', 1 << 15, 48000).map((x) => Math.max(...x) > .01 && x.every(Number.isFinite))") == [True, True]

@step("說明頁打得開")
def _(w):
    for n in ("setup", "skeleton", "ladder", "studio"): w.go(f"{w.home}docs/{n}.html"); w.until("document.querySelector('.toc') && document.body.innerText.length > 800"); w.js("window.oops = []"); w.shot("說明-" + n)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True); site = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Site, directory=ROOT)); threading.Thread(target=site.serve_forever, daemon=True).start()
    w = Safari(); w.home = f"http://localhost:{site.server_port}/"; bad = 0
    try:
        w.go(w.home); ready(w)
        for name, f in steps:
            try: f(w); oops = w.js("return oops.splice(0)"); assert not oops, oops; print("過", name, flush=True)
            except Exception as e: bad += 1; print("沒過", name, "\n   ", str(e)[:600], flush=True); w.shot(f"沒過-{bad}")
    finally: w.bye(); site.shutdown()
    print(f"全部都過，截圖在 {OUT}" if not bad else f"{bad} 項沒過，截圖在 {OUT}"); sys.exit(1 if bad else 0)

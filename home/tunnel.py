# -*- coding: utf-8 -*-
"""手機在外面連回家的通道。

用 cloudflared 的臨時通道，不用買網域、不用開路由器。缺點是每次重開網址都會變，
所以新網址一出來就寫進 config.js 推上 GitHub，網頁連不上時會自己去抓新的。
只推 config.js 這一個檔。鑰匙、圖、聲音、片子都不會上去。
"""
import os
import re
import ssl
import subprocess
import tempfile
import threading
import time
import traceback
import urllib.request

import core
import proc

# 只認 cloudflared 開起來時自己印的那個框，而且只認第一個。紀錄裡也會有外人打進來的網址，
# 有人故意把他自己的通道網址塞在裡面，照抄出去的話，你的手機就會連去他那裡、把鑰匙送給他
ADDR = re.compile(rb"^\S+ INF \|\s+(https://[a-z0-9-]+\.trycloudflare\.com)\s+\|\s*$", re.M)
CONFIG = """/* 家裡主機的網址（Cloudflare tunnel），主機程式會自己改這一行。空的就是還沒接上：照樣能寫劇本、排分鏡，資料先放在這台裝置。
   這個檔會上 GitHub，只能放網址，不能放鑰匙。鑰匙第一次用 ?k=… 打開，之後記在自己的裝置裡。 */
window.VAULT_ORIGIN = "%s";
"""


class Tunnel:
    def __init__(self, cfg, root=core.ROOT):
        self.cfg, self.root, self.url, self.say = cfg, root, "", "還沒開"
        self.mood, self.site = "wait", ""       # wait 還在開、ok 手機連得到、warn 要人看一下；site 是手機該打開的網址
        self.over = threading.Event()
        self.log = cfg.path("logs", "tunnel.log")
        self.server = proc.Server("對外通道", [cfg.path("tools", "cloudflared.exe" if proc.WIN else "cloudflared"), "tunnel", "--no-autoupdate", "--url",
                                               "http://%s:%d" % (cfg["server"]["host"], cfg["server"]["port"])], self.log)

    def start(self):
        if self.cfg["server"].get("tunnel", True):
            threading.Thread(target=self.loop, daemon=True, name="tunnel").start()
        else:
            self.mood, self.say = "warn", "設定檔把對外通道關掉了，只有這台電腦打得開"

    def stop(self):
        self.over.set()
        self.server.stop()

    def loop(self):
        rest, after = 5, 0                       # 開不起來就越隔越久再試，不要一直敲 Cloudflare 的門
        while not self.over.is_set():
            try:
                if not self.server.alive() and time.time() >= after:
                    self.url, after, rest = "", time.time() + rest, min(600, rest * 2)
                    self.server.start()
                up = self.server.alive()
                new = self.find() if up else ""
                if new and new != self.url:
                    # 連不回來也照樣公布：有時候只是這台電腦還查不到新網址，舊網址反正已經死了
                    note = "" if self.works(new) else "（這台電腦還連不回來，手機可能要等幾分鐘）"
                    if self.server.alive():
                        self.url, rest = new, 5
                        ok, say = publish(self.root, new)
                        self.site, self.say, self.mood = where(self.root, new), say + note, "ok" if ok else "warn"
                elif not new:
                    self.say, self.mood = ("通道開著，還沒拿到網址", "wait") if up else ("通道開不起來，等一下會再試", "warn")
            except proc.Dead as e:
                self.say, self.mood = str(e), "warn"
            except Exception as e:                       # 這條線不能死，死了手機就連不回來，畫面上還看不出來
                traceback.print_exc()
                self.url, self.say, self.mood = "", "通道出了點狀況，等一下會再試：%s" % e, "warn"
            self.over.wait(20 if self.url else 5)

    def find(self):
        try:
            with open(self.log, "rb") as f:
                m = ADDR.search(f.read(65536))
            return m.group(1).decode() if m else ""
        except OSError:
            return ""

    def works(self, url):
        """從外面繞一圈，看是不是真的連得回來。新網址要幾秒才查得到，太早問反而會被記成「沒有這個網址」。"""
        self.over.wait(4)
        for _ in range(12):
            if self.over.is_set():
                return False
            try:
                with urllib.request.urlopen(url + "/config.js", timeout=10, context=trust()) as r:
                    return r.status == 200
            except OSError:
                self.over.wait(5)
        return False


def trust():
    """要相信哪些網站憑證，兩份清單都要。Windows 自己的是用到才補，剛裝好的電腦可能少幾張，所以加上引擎附的 Python 帶的那份完整的；
    只用那份也不行，有些防毒會拿自己的憑證檢查連線，那張只在 Windows 的清單裡。"""
    both = ssl.create_default_context()
    try:
        import certifi
        both.load_verify_locations(cafile=certifi.where())
    except (ImportError, OSError):
        pass
    return both


def git(root, *args, wait=120):
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}       # 在背景不能跳出登入視窗
    with tempfile.TemporaryFile() as out:        # 印到檔案，不用管線接：太久沒回應砍掉 git 的時候，它開的小程式還抓著管線，會在那裡永遠等下去
        p = subprocess.run(["git", "-C", root] + list(args), stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, env=env, timeout=wait, creationflags=proc.HIDE)
        out.seek(0)
        return p.returncode, out.read().decode("utf-8", "replace").strip()


def where(root, url):
    """手機該打開哪一頁。接上 GitHub 而且網頁真的開著就用那個（網址不會變）；還沒有的話，先用通道的網址頂著，重開主機就會換。"""
    try:
        code, out = git(root, "remote", "get-url", "origin")
        m = re.search(r"github\.com[:/]([^/\s]+)/([^/\s]+?)(?:\.git)?/?$", out) if not code else None
        if m:
            user, repo = m.group(1).lower(), m.group(2)
            page = "https://%s.github.io/%s" % (user, "" if repo.lower() == user + ".github.io" else repo + "/")
            with urllib.request.urlopen(page + "config.js", timeout=10, context=trust()) as r:
                if r.status == 200:
                    return page
    except (OSError, subprocess.TimeoutExpired):
        pass
    return url + "/"


def publish(root, url):
    """把新網址寫進 config.js，只送這一個檔。你或別的工具正在改的東西不會被一起送出去。回傳 (手機連不連得到, 一句話)。"""
    path = os.path.join(root, "config.js")
    text = CONFIG % url
    try:
        with open(path, encoding="utf-8") as f:
            same = f.read() == text
    except OSError:
        same = False
    if not same:
        with open(path + ".part", "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        os.replace(path + ".part", path)
    try:
        if git(root, "rev-parse", "--is-inside-work-tree")[0] or git(root, "remote", "get-url", "origin")[0]:
            return True, "通道開好了。這個資料夾還沒接上 GitHub，網址重開就會換，手機要重掃一次"
        # 這台電腦沒設定過 git 的名字也要能存，不然會說推好了其實沒推
        me = [] if git(root, "config", "user.email")[1] else ["-c", "user.name=Shotdesk", "-c", "user.email=shotdesk@localhost"]
        git(root, *me, "commit", "-m", "更新主機網址", "--only", "--", "config.js")
        if git(root, "status", "--porcelain", "--", "config.js")[1]:
            return False, "通道開好了，但新網址存不進版本紀錄，要人看一下"
        for k in range(4):
            code, out = git(root, "push", "origin", "HEAD")
            if not code:
                return True, "通道開好了，新網址也推上去了"
            if "fetch first" in out or "non-fast-forward" in out or "rejected" in out:
                # 別的地方先推過了：把這個小改動接在後面。有沒存的東西會先收起來再放回去
                if git(root, *me, "pull", "--rebase", "--autostash", "origin", git(root, "rev-parse", "--abbrev-ref", "HEAD")[1])[0]:
                    git(root, "rebase", "--abort")
                    return False, "通道開好了，但網址推不上去：GitHub 上的版本跟這台不一樣，要人看一下"
            else:
                time.sleep(3 * (k + 1))
        return False, "通道開好了，但網址推不上去：" + out.splitlines()[-1][:120]
    except FileNotFoundError:
        return True, "通道開好了。這台電腦還沒裝 Git，網址重開就會換，手機要重掃一次"
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, "通道開好了，但推不上去：%s" % e

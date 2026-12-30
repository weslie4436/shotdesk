# -*- coding: utf-8 -*-
"""手機在外面連回家的通道。

用 cloudflared 的臨時通道，不用買網域、不用開路由器。缺點是每次重開網址都會變，
所以新網址一出來就推上 GitHub 的 config.js，網頁連不上時會自己去抓新的。
只多推「換網址」這一筆。你資料夾裡的東西一樣都不碰，鑰匙、圖、聲音、片子、你還沒推的都不會上去。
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
LINE = re.compile(r'^\s*(window\.VAULT_ORIGIN\s*=\s*")([^"\n]*)"', re.M)
OURS = re.compile(r"^(https://[a-z0-9-]+\.trycloudflare\.com/?)?$")          # 空的，或之前自己寫的，才可以換掉
AGAIN = 900                                      # 沒推成功的話，隔幾秒再試
ME = {k: v for who in ("AUTHOR", "COMMITTER") for k, v in (("GIT_%s_NAME" % who, "Shotdesk"), ("GIT_%s_EMAIL" % who, "shotdesk@localhost"))}      # 自動推的這一筆用中性的名字，不要把你的信箱寫上去


class Tunnel:
    def __init__(self, cfg, root=core.ROOT):
        self.cfg, self.root, self.url, self.say = cfg, root, "", "還沒開"
        self.mood, self.site = "wait", ""       # wait 還在開、ok 手機連得到、warn 要人看一下；site 是手機該打開的網址
        self.over, self.again = threading.Event(), 0      # again：網址沒推成功的話，什麼時候再試一次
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
                if new and new == self.url and self.again and time.time() >= self.again:      # 剛才 GitHub 沒回應，手機還在找舊網址
                    self.tell(new)
                elif new and new != self.url:
                    # 連不回來也照樣公布：有時候只是這台電腦還查不到新網址，舊網址反正已經死了
                    note = "" if self.works(new) else "（這台電腦還連不回來，手機可能要等幾分鐘）"
                    if self.server.alive():
                        self.url, rest = new, 5
                        self.tell(new, note)
                elif not new:
                    self.say, self.mood = ("通道開著，還沒拿到網址", "wait") if up else ("通道開不起來，等一下會再試", "warn")
            except proc.Dead as e:
                self.say, self.mood = str(e), "warn"
            except Exception as e:                       # 這條線不能死，死了手機就連不回來，畫面上還看不出來
                traceback.print_exc()
                self.url, self.say, self.mood = "", "通道出了點狀況，等一下會再試：%s" % e, "warn"
            self.over.wait(20 if self.url else 5)

    def tell(self, url, note=""):
        ok, say = publish(self.root, url)
        self.site, self.say, self.mood, self.again = where(self.root, url), say + note, "ok" if ok else "warn", 0 if ok else time.time() + AGAIN

    def page(self):
        """手機直接開通道網址的時候，要給它看的 config.js：裡面是現在的網址。資料夾裡那個檔不動，不然你更新工具的時候會打架。"""
        return CONFIG % self.url if self.url else None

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


def run(root, *args, feed=b"", wait=120):
    """叫 git 做一件事。回傳 (結束代碼, 印出來的東西, 錯誤訊息)。"""
    env = {**os.environ, **ME, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never", "GIT_ASKPASS": "", "SSH_ASKPASS_REQUIRE": "never"}       # 在背景不能跳出登入視窗
    with tempfile.TemporaryFile() as i, tempfile.TemporaryFile() as o, tempfile.TemporaryFile() as e:        # 印到檔案，不用管線接：太久沒回應砍掉 git 的時候，它開的小程式還抓著管線，會在那裡永遠等下去
        i.write(feed)
        i.seek(0)
        p = subprocess.run(["git", "-C", root, "-c", "gc.auto=0", "-c", "maintenance.auto=false"] + list(args), stdin=i, stdout=o, stderr=e, env=env, timeout=wait, creationflags=proc.HIDE)
        o.seek(0)
        e.seek(0)
        return p.returncode, o.read(), re.sub(r"://[^/@\s]*@", "://", e.read().decode("utf-8", "replace")).strip()      # 網址裡夾著帳號密碼的，不要印出來


def git(root, *args, wait=120):
    code, out, err = run(root, *args, wait=wait)
    return code, (out.decode("utf-8", "replace") + "\n" + err).strip()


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
    """把新網址推上 GitHub 的 config.js，只多這一筆。

    這一筆直接接在 GitHub 現在那版的後面做，不經過這台的資料夾：你的分支、暫存區、改到一半的檔、存了還沒推的，
    一樣都不動，也不會跟著上去。回傳 (手機連不連得到, 一句話)。"""
    try:
        code, why = git(root, "rev-parse", "--git-dir")
        if code and os.path.exists(os.path.join(root, ".git")):
            return False, "通道開好了，但 Git 讀不到這個資料夾：" + (why.splitlines() or [""])[0][:120]
        if code or git(root, "remote", "get-url", "origin")[0]:
            return True, "通道開好了。這個資料夾還沒接上 GitHub，網址重開就會換，手機要重掃一次"
        was, why = "", ""
        for k in range(4):
            tip, branch, why = there(root)
            if tip and tip == was:                   # 不是別人剛好先推，是網路或登入的問題，隔一下再試
                time.sleep(3 * k)
            was = tip
            if tip:
                made, why = one_more(root, tip, url)
                if not made:
                    return not why, "通道開好了，" + (why or "GitHub 上的網址也是新的")
                code, why = git(root, "push", "--no-follow-tags", "origin", "%s:refs/heads/%s" % (made, branch))
                if not code:
                    return True, "通道開好了，新網址也推上去了"
            elif k:
                time.sleep(3 * k)
        return False, "通道開好了，但網址推不上去：" + (why.splitlines() or ["GitHub 沒有回應"])[-1][:120]
    except FileNotFoundError:
        return True, "通道開好了。這台電腦還沒裝 Git，網址重開就會換，手機要重掃一次"
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, "通道開好了，但推不上去：%s" % e


def there(root):
    """GitHub 現在最新的那一版。回傳 (版本, 哪個分支, 沒拿到的原因)。網頁看的是預設分支，跟這台現在切到哪個分支沒關係。"""
    code, out = git(root, "ls-remote", "--symref", "origin", "HEAD")
    ref, tip = re.search(r"^ref: refs/heads/(\S+)\s+HEAD$", out, re.M), re.search(r"^([0-9a-f]{40,64})\s+HEAD$", out, re.M)
    if code or not ref or not tip:
        return "", "", out if code else "GitHub 上還是空的，先把工具推上去"
    code, out = git(root, "fetch", "--no-tags", "origin", ref.group(1), wait=600)
    return ("", "", out) if code else (tip.group(1), ref.group(1), "")


def one_more(root, tip, url):
    """在那一版後面多做一筆，只換 config.js 裡的網址。回傳 (新的一筆, 不能做的原因)；兩個都空的，就是本來就對。"""
    code, old, _ = run(root, "show", tip + ":config.js")
    if code:
        text = CONFIG % url
    else:
        text = old.decode("utf-8", "replace")
        m = LINE.search(text)
        if not m:
            return "", "但 GitHub 上的 config.js 找不到放網址的那一行，要人看一下"
        if not OURS.match(m.group(2)):
            return "", "GitHub 上的 config.js 填的是你自己的網址，沒有動它"
        if m.group(2) == url:
            return "", ""
        text = text[:m.start(2)] + url + text[m.end(2):]

    def make(*args, feed=b""):
        code, out, err = run(root, *args, feed=feed)
        if code:
            raise OSError(err.splitlines()[-1][:120] if err else "git 沒有說原因")
        return out
    blob = make("hash-object", "-w", "--stdin", feed=text.encode("utf-8")).strip()
    rows = [r for r in make("ls-tree", "-z", tip).split(b"\0") if r and not r.endswith(b"\tconfig.js")] + [b"100644 blob " + blob + b"\tconfig.js"]
    tree = make("mktree", "-z", feed=b"".join(r + b"\0" for r in rows)).strip().decode()
    return make("commit-tree", tree, "-p", tip, feed="更新主機網址\n".encode("utf-8")).strip().decode(), ""

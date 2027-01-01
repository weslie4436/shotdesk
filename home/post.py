# -*- coding: utf-8 -*-
"""郵差：這台沒有聲音引擎（home/lend.py）的時候，主機自己把聲音單子送去雲端錄、錄好自己收回來，不用再跟 Claude 說一聲。

這台自己的 home/config.json 要有這幾項才會動，預設是關的。信箱頁和雲端的錄音室都在他的 Claude 帳號裡、只有他看得到，
號碼只寫在這台，不進 GitHub（這個專案是公開的）：
  "voice": {"borrow": "cloud", "post": "claude", "mailbox": "<信箱頁的 slug>", "room": "<雲端錄音室那一場的號碼 cse_…>"}
  另外可以寫 "post_model"（背景那個 Claude 用哪一顆，預設 sonnet）。改了要重開主機。
  錄音室是一場固定的雲端工作階段，每一趟都叫同一場：裝過的引擎留著，不用每趟重裝。它不見了怎麼重開，寫在 knowledge/lend.md。

一趟怎麼走（一次只走一趟，走到一半主機被關掉，重開會接著走）：
  1. 出發  排著的聲音單子 30 秒沒有新的進來，就用 lend.out 包成一包，放在 work/post/<單號>/
  2. 送    在背景開一個這台的 Claude（claude --bg）把那一包放上信箱頁。它只准碰信箱頁，和跑下面那支小程式回報
  3. 叫    主機自己傳話給錄音室（claude --cloud <號碼> -p）：先 /clear 把上一趟的對話清掉，再請它照 setup/lend_cloud.md 錄
  4. 等    先估一個時間，到了才去看，之後每隔兩分半看一次（看了 4 次還沒有就改成 5 分鐘）
  5. 收    再開一個背景的 Claude 把錄好的拿回這台。大小和檢查碼對過才用 lend.into 收進資料庫、單子劃掉，網頁就會自己接下去
送不出去、叫不起來、等太久、拿回來的檔壞了，都不會自己再送一次：那幾張單子記成失敗、寫原因，等他再按一次。

背景的 Claude 碰不到資料庫，也沒有別的工具。它只能跑 work/post/post（就是這個檔）留下記號檔，主機看到記號才動手：
  ./post look <單號>                     這一包裡有什麼、要放上信箱頁的是哪幾個檔
  ./post sent <單號>                     放上信箱頁了
  ./post none <單號>                     雲端還沒錄好
  ./post take <單號> <檔案…>             錄好的拿回來了（這支會先對一次大小和檢查碼）
  ./post fail <單號> <哪一步> <原因…>    做不成

2027-01-01 實測過、所以才這樣做的兩件事：背景的 Claude 不能自己啟動雲端工作（那個動作沒辦法事先放行，只能查）；
沒有視窗的程式也開不了新的雲端工作階段，只能傳話給已經有的那一場。
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import lend  # noqa: E402
import proc  # noqa: E402
from store import now  # noqa: E402

KEY = "post"                                          # 記在資料庫 kv 的那一格：現在這一趟、最近幾趟幾點出發、信箱頁上還留著哪些檔
SETTLE = 30                                           # 秒：最後一張單子進來之後，這麼久沒有新的才出發（他可能還在按）
MOST = 6                                              # 一小時最多出發幾趟：出了沒想到的錯，也不會一直燒他的用量
HAND_WAIT = 8 * 60                                    # 秒：背景那個 Claude 一次最多給它這麼久
AGAIN = 150                                           # 秒：雲端還沒錄好，隔多久再看一次（看了 4 次還沒有，之後隔兩倍）
KEEP = 5                                              # work/post 裡留最近幾趟的包，再舊的清掉
PAUSE = 3                                             # 秒：/clear 和交代之間隔一下
GONE = "找不到那一場雲端工作階段（被刪掉了，或號碼寫錯）"
STALE = 3 * 3600                                      # 秒：交出去這麼久、又不在現在這一趟裡的單子，就是回不來了
ID = re.compile(r"^\d{8}_\d{6}$")
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07")
WARM = 40 * 60                                        # 秒：上一趟收回來之後這麼久以內，當作錄音室的引擎還裝著。2027-01-01 實測隔 14 分鐘引擎還在、隔 41 分鐘檔案還在，再久沒試過
SEND_TOOLS = ("Bash(./post *)", "mcp__claude-artifacts__get_artifact", "mcp__claude-artifacts__publish_files")
TAKE_TOOLS = ("Bash(./post *)", "mcp__claude-artifacts__list_files", "mcp__claude-artifacts__read_file")

HEAD = """你是 Shotdesk 主機叫起來的郵差。沒有人在看：不要問問題，不要做這裡沒寫的事，做完就結束。
信箱頁的 slug：{slug}
這一趟的單號：{oid}
"""
TAIL = """
哪一步做不成，就用 Bash 跑：./post fail {oid} <第幾步> <錯誤訊息，只用中英文、數字和空白，不要引號和括號>
然後結束，不要自己想別的辦法。"""
SEND = HEAD + """
照順序做：
1. 用 ToolSearch 載入工具，query 是 "select:mcp__claude-artifacts__get_artifact,mcp__claude-artifacts__publish_files"。
2. 用 Bash 跑：./post look {oid}
   它會印這一包的內容（哪幾句台詞、帶去哪幾段參考錄音），還有要照抄的 files 和 remove。要放上去的就是它印的這些，不用再自己打開檔案看。
3. 呼叫 get_artifact（slug）。read 不是 owner 就跑 ./post fail {oid} 3 shared 然後結束：信箱頁被分享出去了，他的東西不能放上去。
4. 呼叫 publish_files：slug、base_version 用剛拿到的 version、files 和 remove 照第 2 步印的（它說 remove 不用給就不要給），其他參數都不要給。
   說版本對不上（conflict）就重做第 3 步再交一次。
5. 用 Bash 跑：./post sent {oid}
""" + TAIL
WORK = """你是 Shotdesk 的雲端代錄工人，是 Shotdesk 主機叫你起來的。沒有人在看：不要問問題，不要做沒寫的事。

1. 先在這個 repo 的最上層用 Bash 跑：git pull --ff-only origin main
   （拿最新的說明和程式。失敗就照實寫一句，繼續做。）
2. 打開 repo 裡的 setup/lend_cloud.md，從頭照它一步一步做完。

信箱頁的 slug 是 {slug}。這個 slug 不要寫進任何檔案；不要 commit、不要 push。
主機這一趟要錄的單號是 {oid}（信箱頁的 order/next.json 寫的應該也是它）。"""
TAKE = HEAD + """
照順序做：
1. 用 ToolSearch 載入工具，query 是 "select:mcp__claude-artifacts__list_files,mcp__claude-artifacts__read_file"。
2. 呼叫 list_files（slug）。
3. 清單裡沒有 back/done_{oid}.json，就是雲端還沒錄好：用 Bash 跑 ./post none {oid} 然後結束。
4. 有的話，把 back/done_{oid}.json 和每一個名字是 back/back_{oid}_ 開頭的檔都拿回來：一個檔呼叫一次 read_file（slug，paths 是只放那一個檔的清單）。記下每個檔存到哪個路徑。
5. 用 Bash 跑：./post take {oid} <每個檔存到的完整路徑，用空白隔開；路徑裡有空白就用雙引號包起來>
   它印 OK 就結束。它說少了哪個檔、哪個檔壞了，就再拿一次那個檔、再跑一次同樣的 ./post take，最多再試 2 次。
""" + TAIL


def on(cfg):
    """這台要不要自己送、自己收。"""
    return lend.away(cfg) and (cfg.get("voice") or {}).get("post") == "claude"


def guess(n, warm=False):
    """雲端那一段大概要幾秒：從叫它到放回信箱頁。估早了要多看一次（多開一個背景的 Claude，算他的用量），所以寧可晚一點。
    2027-01-01 實測：要裝引擎的那一趟 2 張 267 秒；引擎還在的那一趟 1 張 154 秒（不用抓 4.5 GB，但引擎還是要重新開起來）；一張單子平均約 50 秒（10 張 8 分鐘）。"""
    return (120 if warm else 240) + 50 * n


def limit(n):
    """最多等幾秒。超過了、去看也還沒有，就算回不來了。"""
    return max(40 * 60, 3 * guess(n))


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for part in iter(lambda: f.read(1 << 20), b""):
            h.update(part)
    return h.hexdigest()


def read(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def write(path, doc):
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False)
    proc.swap(path + ".tmp", path)


def clock(ms):
    return time.strftime("%H:%M", time.localtime(ms / 1000))


def took(files):
    """信箱頁上這一趟的檔裡，有沒有收回來的那幾包（有就是整趟收完了，檔名都知道）。"""
    return any(f.startswith("back/") for f in files)


def pack_names(oid, done):
    """結果單上說有哪幾包、每一包是哪幾塊。名字不照規矩的不收（回 None）。"""
    out = []
    for p in (done or {}).get("packs") or []:
        name, files = str(p.get("name")), [str(x) for x in p.get("files") or [p.get("name")]]
        if not re.fullmatch(r"back_%s_\d\d\.zip" % oid, name) or not all(re.fullmatch(re.escape(name) + r"(\.\d{3})?", x) for x in files):
            return None
        out.append((name, files, p.get("size"), p.get("sha256")))
    return out


# ------------------------------------------------------------ 背景的 Claude
class Hand:
    """在背景開一個這台的 Claude，只給它清單上的工具，而且問都不問（dontAsk：清單以外的一律不准）。
    只關自己開的那幾個。用的是這台 Claude Code 的登入，算他帳號的用量。測試的時候換成假的。"""

    def __init__(self, cfg):
        self.cfg = cfg

    def exe(self):
        v = self.cfg.get("voice") or {}
        return next((p for p in (v.get("claude"), shutil.which("claude"), os.path.expanduser("~/.local/bin/claude")) if p and os.path.isfile(p)), None)

    @staticmethod
    def env():
        """主機如果是被某一場 Claude 對話開起來的，那一場的連線設定會跟著傳下來，它一關就斷。所以不沿用，讓背景那個用這台自己的登入。"""
        e = dict(os.environ)
        if "CLAUDECODE" in e or "CLAUDE_CODE_ENTRYPOINT" in e:
            e = {k: v for k, v in e.items() if not k.startswith(("CLAUDE", "ANTHROPIC"))}
        return e

    def call(self, *args, cwd=None, wait=60):
        exe = self.exe()
        if not exe:
            raise proc.Dead("找不到 claude 這支程式。先裝好 Claude Code 並登入")
        try:
            p = subprocess.run([exe, *args], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=cwd, env=self.env(), timeout=wait, creationflags=proc.HIDE)
        except subprocess.TimeoutExpired:
            raise proc.Dead("Claude 等了 %d 秒沒有回來" % wait) from None
        except OSError as e:
            raise proc.Dead("叫不動 Claude：%s" % e) from None
        return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")

    def start(self, name, prompt, tools, cwd):
        """開一個，回傳它的號碼。開不起來丟 proc.Dead，講原因。"""
        model = (self.cfg.get("voice") or {}).get("post_model") or "sonnet"
        rc, out, err = self.call("--bg", "-n", name, "--model", model, "--disable-slash-commands", "--allowedTools", ",".join(tools), "--permission-mode", "dontAsk", prompt, cwd=cwd, wait=120)
        m = re.search(r"backgrounded\s*·\s*([0-9a-f]{6,})", out)
        if rc or not m:
            text = " ".join((err + " " + out).split())
            raise proc.Dead("這台的 Claude 還不認得 Shotdesk 放資料的資料夾。在那個資料夾開一次 claude、選信任就好" if "not trusted" in text else text[:200] or "沒說原因")
        return m.group(1)

    def tell(self, room, text):
        """傳一句話給雲端那一場，傳到就回來，不等它做完。傳不到丟 proc.Dead，講原因。"""
        rc, out, err = self.call("--cloud", room, "-p", text, wait=90)
        if rc or "Sent to cloud session" not in out:
            why = " ".join(ANSI.sub("", err + " " + out).split()).split(room + ":", 1)[-1].replace(room, "").strip(" :")      # 只留原因，號碼不用再唸一次
            raise proc.Dead(GONE if why.lower() == "session not found" else why[:200] or "沒說原因")

    def alive(self, sid):
        """還在做事嗎。問不到就當作還在，下一圈再問，不因為一次沒問到就當它死了。"""
        try:
            _, out, _ = self.call("agents", "--json", "--all", wait=40)
            a = next((x for x in json.loads(out) if x.get("id") == sid), None)
        except (proc.Dead, ValueError, AttributeError):
            return True
        return bool(a) and a.get("state") == "working"

    def stop(self, sid):
        """停掉、從清單拿掉。對話紀錄 Claude 自己會留著。"""
        for what in ("stop", "rm") if sid else ():
            try:
                self.call(what, sid, wait=40)
            except proc.Dead:
                pass

    def tail(self, sid):
        """它最後印了什麼，出事的時候寫進原因裡。"""
        try:
            _, out, _ = self.call("logs", sid, wait=40)
        except proc.Dead:
            return ""
        return " ".join(ANSI.sub("", out).split())[-200:]


# ------------------------------------------------------------ 主機裡的那條執行緒
class Post:
    def __init__(self, cfg, store, hand=None, writer=None):
        self.cfg, self.store, self.hand, self.writer = cfg, store, hand or Hand(cfg), writer
        self.base = cfg.path("work", "post")
        self.over, self.thread, self.quiet, self.asked, self.keep = threading.Event(), None, 0, 0, None

    def start(self):
        self.tool()
        self.thread = threading.Thread(target=self.loop, daemon=True, name="post")
        self.thread.start()

    def stop(self):
        self.over.set()
        self.awake(False)

    def loop(self):
        print(time.strftime("%H:%M:%S"), "郵差：開著，聲音單子會自己送去雲端錄")
        while not self.over.wait(3):
            try:
                self.step()
            except Exception:                         # 不能因為一個沒想到的錯，整個主機的收送就停了
                traceback.print_exc()
                self.over.wait(30)

    def tool(self):
        """背景的 Claude 只准跑這一支：work/post/post。每次開主機重寫一次，專案搬了家也跟得上。"""
        os.makedirs(self.base, exist_ok=True)
        path = os.path.join(self.base, "post")
        with open(path, "w", encoding="utf-8") as f:
            f.write("#!/bin/sh\n# Shotdesk 主機寫的，不用改。說明在 home/post.py\nexec %s %s --at %s \"$@\"\n" % tuple("'%s'" % x.replace("'", "'\\''") for x in (sys.executable, os.path.abspath(__file__), self.base)))
        os.chmod(path, 0o755)

    def lack(self):
        v = self.cfg.get("voice") or {}
        if not (v.get("mailbox") and v.get("room")):
            return "主機還不會自己送：這台的設定少了信箱頁或雲端錄音室的號碼"
        return "" if self.hand.exe() else "主機沒辦法自己送：找不到 claude 這支程式，先裝好 Claude Code 並登入"

    def awake(self, on):
        """一趟在路上的時候不要讓 Mac 自己睡著，不然錄好了也收不回來。用內建的 caffeinate，跟著主機走，主機關了它也關。"""
        if on and sys.platform == "darwin" and not (self.keep and self.keep.poll() is None):
            try:
                self.keep = subprocess.Popen(["/usr/bin/caffeinate", "-i", "-w", str(os.getpid())], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError:
                self.keep = None
        elif not on and self.keep:
            try:
                self.keep.terminate()
            except OSError:
                pass
            self.keep = None

    def note(self, ids, say):
        """排著的那幾張單子旁邊寫一句現在怎樣（「佇列」那頁看得到）。"""
        for j in self.store.jobs("queued"):
            if j["id"] in ids and j.get("say") != say:
                self.store.patch_job(j["id"], say=say)

    def mark(self, at, name, since):
        """背景的 Claude 在這一次留下的記號。上一次留的不算。"""
        m = read(os.path.join(at, name + ".json"))
        return m if m and m.get("at", 0) >= since else None

    # -------------------------------------------------------- 一圈
    def step(self):
        st = self.store.get(KEY) or {}
        t = st.get("trip")
        if not t:
            self.lost()
            return self.leave(st)
        self.awake(True)
        at = os.path.join(self.base, t["id"])
        if not any(j.get("sent") == t["id"] and j["state"] != "failed" for j in self.store.jobs() if j["id"] in t["jobs"]):
            self.hand.stop(t.get("hand"))             # 等的時候他把這幾張都取消了：不用收了
            return self.close(st, t, "單子都取消了，這一趟不收")
        if t["step"] == "take":
            return self.take(st, t, at)
        bad = t.get("hand") and self.mark(at, "fail", t["hand_at"])
        if t["step"] == "send":
            self.send(st, t, at, bad)
        else:
            self.wait(st, t, at, bad)

    def gone(self, t):
        """背景那個 Claude 是不是沒回報就不見了。問一次要開一支程式，所以 15 秒才問一次。"""
        if now() - t["hand_at"] > HAND_WAIT * 1000:
            return True
        if time.time() - self.asked < 15:
            return False
        self.asked = time.time()
        return not self.hand.alive(t["hand"])

    def leave(self, st):
        """有沒有該出發的。有就包起來，記下這一趟。"""
        t0 = now()
        jobs = [j for j in self.store.jobs("queued") if j["kind"] == "voice" and not j.get("sent")]
        if not jobs or t0 < self.quiet or t0 - max(j["made"] for j in jobs) < SETTLE * 1000:
            return
        if not all(j.get("away") for j in jobs) or any(j["kind"] == "voice" for j in self.store.jobs("running")):
            return                                    # 夜班還沒看過這幾張（看過才會寫上 away）：等它看完再包，才不會漏一張、多跑一趟
        recent = [x for x in st.get("log") or [] if t0 - x < 3600000]
        why = self.lack() or (len(recent) >= MOST and "這一小時已經交給雲端 %d 趟了，晚一點會自己再送" % MOST) or ""
        if why:
            self.note({j["id"] for j in jobs}, why)
            self.quiet = t0 + 60000
            return
        new = os.path.join(self.base, "new")
        shutil.rmtree(new, ignore_errors=True)
        try:
            path, n = lend.out(self.cfg, self.store, new, self.writer)
        except Exception:
            traceback.print_exc()
            path, n = None, 0
        if not path:                                  # 沒有包成（那幾句被刪了、他自己錄的那段還沒傳回來）：等一下再看
            self.quiet = now() + 60000
            return
        oid = os.path.basename(path)[len("order_"):-len(".zip")]
        mine = [j for j in self.store.jobs("queued") if j.get("sent") == oid]
        st["trip"] = {"id": oid, "jobs": [j["id"] for j in mine], "n": sum((j.get("count") or 3) if j.get("person") else 1 for j in mine), "step": "send", "since": now(),
                      "hand": "", "hand_at": 0, "due": 0, "looks": 0, "miss": 0}
        st["log"] = recent + [now()]
        self.store.set(KEY, st)                       # 先記下這一趟，再慢慢整理要送的檔：中間主機被關掉，重開也知道有這一趟
        self.ready(st, st["trip"], path)
        print(time.strftime("%H:%M:%S"), "郵差：%s 出發，%d 張單子" % (oid, n))

    def ready(self, st, t, path=None):
        """把要放上信箱頁的檔備好：那一包（太大就切塊）、指著它的 next.json、順手要清掉的舊檔清單。做過了就不重做。"""
        at, oid = os.path.join(self.base, t["id"]), t["id"]
        pack = os.path.join(at, "order_%s.zip" % oid)
        os.makedirs(at, exist_ok=True)
        if path:
            proc.swap(path, pack)
        if os.path.isfile(os.path.join(at, "next.json")) or not os.path.isfile(pack):
            return os.path.isfile(pack)
        files = ["order/" + os.path.basename(p) for p in lend.cut(pack)]
        box = st.get("box") or {}
        old = [f for k, v in box.items() if k != oid for f in v + ([] if took(v) else ["back/done_%s.json" % k] + ["back/back_%s_%02d.zip" % (k, i) for i in range(1, 7)])]      # 沒收回來的那幾趟不知道雲端放了幾包：照規矩的檔名猜，信箱頁上沒有的它會略過
        write(os.path.join(at, "remove.json"), sorted(set(old) - set(files) - {"order/next.json"}))
        write(os.path.join(at, "next.json"), {"v": 1, "id": oid, "jobs": len(t["jobs"]), "size": os.path.getsize(pack), "sha256": digest(pack), "files": files})
        st["box"] = {**box, oid: files}
        self.store.set(KEY, st)
        return True

    def begin(self, st, t, what, prompt, tools):
        """開一個背景的 Claude 去做這一步。開不起來回原因。"""
        v = self.cfg.get("voice") or {}
        try:
            t["hand"] = self.hand.start("Shotdesk %s %s" % (what, t["id"]), prompt.format(slug=v.get("mailbox"), oid=t["id"]), tools, self.base)
        except proc.Dead as e:
            t["hand"] = ""
            return str(e)
        t["hand_at"], self.asked = now(), time.time()
        self.store.set(KEY, st)
        return ""

    def ring(self, t):
        """叫錄音室起來錄這一趟：先把上一趟的對話清掉（環境和裝好的引擎會留著），再交代。叫不起來回原因。"""
        v = self.cfg.get("voice") or {}
        try:
            self.hand.tell(v["room"], "/clear")
            self.over.wait(PAUSE)
            self.hand.tell(v["room"], WORK.format(slug=v.get("mailbox"), oid=t["id"]))
        except proc.Dead as e:
            return str(e)
        return ""

    def send(self, st, t, at, bad):
        sent = self.mark(at, "sent", t["hand_at"]) if t["hand"] else None
        if sent:
            self.hand.stop(t["hand"])
            t["hand"] = ""
            why = self.ring(t)
            if why:
                return self.fail(st, t, "單子放上信箱頁了，但雲端的錄音室叫不起來：%s。跟這台的 Claude 說「重開雲端錄音室」" % why)
            warm = now() - (st.get("warm") or 0) < WARM * 1000
            t.update(step="wait", cloud=(self.cfg.get("voice") or {}).get("room"), due=now() + guess(t["n"], warm) * 1000)
            box = st.get("box") or {}                 # 舊檔已經跟著這次一起清掉了。沒收回來的那幾趟多記兩趟：雲端晚了才放回來的，之後出發一樣清得到
            st["box"] = {**{k: box[k] for k in sorted(k for k, v in box.items() if k != t["id"] and not took(v))[-2:]}, t["id"]: box.get(t["id"]) or []}
            self.store.set(KEY, st)
            self.note(set(t["jobs"]), "交給雲端錄了，大約 %s 收回來" % clock(t["due"] + 60000))
            print(time.strftime("%H:%M:%S"), "郵差：%s 送到了，叫錄音室開始錄（%s）" % (t["id"], "剛用過，引擎應該還在" if warm else "可能要先裝引擎"))
        elif bad:
            self.hand.stop(t["hand"])
            self.fail(st, t, "單子沒送到雲端：%s" % (bad.get("say") or "沒說原因"))
        elif not t["hand"]:
            if not self.ready(st, t):
                return self.fail(st, t, "單子沒送到雲端：包好的那一包不見了")
            why = self.begin(st, t, "送單", SEND, SEND_TOOLS)
            if why:
                return self.fail(st, t, "單子沒送到雲端：%s" % why)
            self.note(set(t["jobs"]), "正在送去雲端")
        elif self.gone(t) and not (self.mark(at, "sent", t["hand_at"]) or self.mark(at, "fail", t["hand_at"])):
            tail = self.hand.tail(t["hand"])
            self.hand.stop(t["hand"])
            self.fail(st, t, "單子沒送到雲端：這台的 Claude 做到一半就停了（可能是用量到了，或網路斷了）" + ("：" + tail if tail else ""))

    def miss(self, st, t, why):
        """去看了一次沒看成。連續 3 次就不等了。"""
        self.hand.stop(t["hand"])
        t.update(hand="", miss=t.get("miss", 0) + 1, due=now() + 60000)
        if t["miss"] >= 3:
            return self.fail(st, t, "錄好的沒拿回來：%s" % why)
        self.store.set(KEY, st)

    def wait(self, st, t, at, bad):
        if t["hand"]:
            if self.mark(at, "got", t["hand_at"]):
                self.hand.stop(t["hand"])
                t.update(step="take", hand="")
                self.store.set(KEY, st)
            elif self.mark(at, "none", t["hand_at"]):
                self.hand.stop(t["hand"])
                if now() - t["since"] > limit(t["n"]) * 1000:
                    return self.fail(st, t, "等了 %d 分鐘，雲端還沒錄好。再請它唸一次；一直這樣就是雲端那邊出事了" % ((now() - t["since"]) // 60000))
                t.update(hand="", miss=0, due=now() + AGAIN * 1000 * (1 if t.get("looks", 0) < 4 else 2))      # 看了 4 次還沒有，就隔久一點再看：每看一次都算他的用量
                self.store.set(KEY, st)
            elif bad:
                self.miss(st, t, bad.get("say") or "沒說原因")
            elif self.gone(t) and not any(self.mark(at, k, t["hand_at"]) for k in ("got", "none", "fail")):
                self.miss(st, t, "這台的 Claude 做到一半就停了（可能是用量到了，或網路斷了）")
        elif now() >= t["due"]:
            t["looks"] = t.get("looks", 0) + 1
            why = self.begin(st, t, "收件", TAKE, TAKE_TOOLS)
            if why:
                self.miss(st, t, why)

    def take(self, st, t, at):
        """拿回來了：每一包接好、對過大小和檢查碼，才收進資料庫。"""
        oid, back = t["id"], os.path.join(at, "back")
        done = read(os.path.join(back, "done_%s.json" % oid)) or {}
        names, packs = pack_names(oid, done), []
        try:
            if names is None:
                raise ValueError("結果單上的檔名不對")
            for name, files, size, sha in names:
                p = lend.glue([os.path.join(back, f) for f in files], os.path.join(back, name))
                if os.path.getsize(p) != size or digest(p) != sha:
                    raise ValueError("%s 大小或檢查碼對不上" % name)
                packs.append(p)
            got, bad = lend.into(self.cfg, self.store, packs, say=lambda s: print(time.strftime("%H:%M:%S"), "郵差：" + s))
        except (OSError, ValueError, KeyError, zipfile.BadZipFile) as e:      # 路上壞了：記號拿掉，再去拿一次
            proc.wipe(os.path.join(at, "got.json"))
            t["step"] = "wait"
            return self.miss(st, t, "拿回來的檔案壞了（%s）" % e)
        why = "雲端沒錄成：%s" % done["say"] if done.get("say") else "雲端沒有錄到這一張，再請它唸一次"
        left = [j for j in self.store.jobs() if j["id"] in t["jobs"] and j.get("sent") == oid and j["state"] != "failed"]
        for j in left:                                # 單子上有、回來的包裡沒有的
            self.store.patch_job(j["id"], state="failed", say=why)
        st["box"] = {**(st.get("box") or {}), oid: (st.get("box") or {}).get(oid, []) + ["back/done_%s.json" % oid] + ["back/" + f for _, files, _, _ in names for f in files]}
        st["warm"] = now()                            # 錄音室剛用過：下一趟不用等它裝引擎
        self.close(st, t, "收回來 %d 段聲音，%d 張沒錄成，從出發到收好 %d 分鐘，去看了 %d 次" % (got, bad + len(left), (now() - t["since"]) // 60000, t.get("looks", 0)))

    def fail(self, st, t, say):
        for j in self.store.jobs():
            if j["id"] in t["jobs"] and j.get("sent") == t["id"] and j["state"] != "failed":
                self.store.patch_job(j["id"], state="failed", say=say)
        self.close(st, t, "沒成。" + say)

    def close(self, st, t, say):
        print(time.strftime("%H:%M:%S"), "郵差：%s %s" % (t["id"], say))
        st["trip"], st["last"] = None, {"id": t["id"], "at": now(), "say": say}
        self.store.set(KEY, st)
        self.awake(False)
        old = sorted(d for d in os.listdir(self.base) if ID.match(d) and os.path.isdir(os.path.join(self.base, d)))[:-KEEP]
        for d in old:                                 # 舊的包清掉：東西都已經收進資料庫了
            shutil.rmtree(os.path.join(self.base, d), ignore_errors=True)

    def lost(self):
        """交出去很久、又不在哪一趟裡的單子（剛好在記下來之前主機被關掉之類的）：不會有人送回來了，講出來等他再按一次。"""
        for j in self.store.jobs("queued"):
            sent = str(j.get("sent") or "")
            if j["kind"] == "voice" and ID.match(sent):
                try:
                    late = time.time() - time.mktime(time.strptime(sent, "%Y%m%d_%H%M%S")) > STALE
                except (ValueError, OverflowError):
                    late = False
                if late:
                    self.store.patch_job(j["id"], state="failed", say="交給雲端之後一直沒有回來，再請它唸一次")


# ------------------------------------------------------------ 背景的 Claude 跑的小程式
def look(at, oid):
    pack = os.path.join(at, "order_%s.zip" % oid)
    nxt = read(os.path.join(at, "next.json"))
    if not nxt or not os.path.isfile(pack):
        print("這一趟的包不在：%s" % at)
        return 1
    with zipfile.ZipFile(pack) as z:
        o, names = json.loads(z.read("order.json").decode("utf-8")), z.namelist()
    lines, cast = [j for j in o["jobs"] if not j.get("person")], [j for j in o["jobs"] if j.get("person")]
    scenes = sorted({"%s %s" % (j["film"], j.get("scene")) for j in lines})
    print("單號 %s：%d 張聲音單子（台詞 %d 句%s，編角色聲音 %d 張），帶去的參考錄音 %d 段，共 %d 位元組。" % (
        oid, len(o["jobs"]), len(lines), "，在 " + "、".join(scenes) if scenes else "", len(cast), sum(n.startswith("media/") for n in names), nxt["size"]))
    rows = []                                         # 這一包的內容攤開來印：放上去之前，放的那個 Claude 要看過自己放的是什麼
    for j in o["jobs"]:
        sc = next((x for x in (o["films"].get(j.get("film")) or {}).get("scenes", []) if x["id"] == j.get("scene")), None)
        l = next((x for x in (sc or {}).get("lines", []) if x["id"] == j.get("line")), None) or {}
        rows.append("編聲音 %s：%s" % (j["person"], (j.get("text") or "（沒寫要怎樣的聲音）")[:80]) if j.get("person") else
                    "台詞 %s %s %s（%s）：%s" % (j["film"], j.get("scene"), j.get("line"), l.get("who") or "旁邊的人", (l.get("text") or "（%s）" % l.get("kind"))[:80]))
    rows += ["參考錄音 %s（%s 秒）%s" % (m["id"], m.get("dur", "?"), "：" + str(m["said"])[:60] if m.get("said") else "") for m in o.get("media") or []]
    print("內容：\n" + "\n".join("  " + r for r in rows[:80]) + ("\n  …還有 %d 筆" % (len(rows) - 80) if len(rows) > 80 else ""))
    files = [{"as": f, "path": os.path.join(at, os.path.basename(f))} for f in nxt["files"]] + [{"as": "order/next.json", "path": os.path.join(at, "next.json")}]
    lost = [f["path"] for f in files if not os.path.isfile(f["path"])]
    if lost:
        print("要送的檔不見了：%s" % "、".join(lost))
        return 1
    print("publish_files 的 files 用下面這一行，整行照抄：")
    print(json.dumps(files, ensure_ascii=False))
    old = read(os.path.join(at, "remove.json")) or []
    print("publish_files 的 remove 用下面這一行，整行照抄（前幾趟留在信箱頁的舊檔）：" if old else "remove 不用給。")
    if old:
        print(json.dumps(old, ensure_ascii=False))
    return 0


def take(at, oid, paths):
    """拿回來的檔收到這一趟的資料夾，對一次。只認這一趟的結果單和那幾包，別的不收。"""
    back, ok = os.path.join(at, "back"), re.compile(r"(done_%s\.json|back_%s_\d\d\.zip(\.\d{3})?)" % (oid, oid))
    os.makedirs(back, exist_ok=True)
    for p in paths:
        name = os.path.basename(p)
        if ok.fullmatch(name) and os.path.isfile(p) and os.path.getsize(p) <= 40 << 20:
            shutil.copyfile(p, os.path.join(back, name + ".part"))
            proc.swap(os.path.join(back, name + ".part"), os.path.join(back, name))
        else:
            print("不收：%s（不是這一趟的檔，或檔案不在）" % p)
    done = read(os.path.join(back, "done_%s.json" % oid))
    if not done:
        print("少了 back/done_%s.json，再拿一次" % oid)
        return 1
    names = pack_names(oid, done)
    if names is None:
        print("結果單上的檔名不對，這一趟收不了")
        return 1
    lack = ["back/" + f for _, files, _, _ in names for f in files if not os.path.isfile(os.path.join(back, f))]
    bad = ["back/" + files[0] for name, files, size, sha in names if len(files) == 1 and not lack and (os.path.getsize(os.path.join(back, files[0])) != size or digest(os.path.join(back, files[0])) != sha)]
    if lack or bad:
        print("少了：%s" % "、".join(lack) if lack else "壞了（大小或檢查碼對不上），再拿一次：%s" % "、".join(bad))
        return 1
    write(os.path.join(at, "got.json"), {"at": now()})
    tmp = {os.path.realpath(x) for x in ("/tmp", tempfile.gettempdir())}
    for p in paths:                                   # 都收好了：Claude 自己存在暫存資料夾的那一份不留（裡面是他的聲音）。別的地方的檔不動
        real = os.path.realpath(p)
        if ok.fullmatch(os.path.basename(real)) and "artifact-files" in real.split(os.sep) and any(real.startswith(t + os.sep) for t in tmp):
            proc.wipe(real)
    print("OK，%d 包都到了" % len(names))
    return 0


def main(*args):
    args = list(args)
    base = os.path.abspath(args[1]) if args[:1] == ["--at"] and len(args) > 1 else ""      # 主機寫的那支 post 會帶上資料夾在哪
    args = args[2:] if base else args
    what, oid, more = (args + ["", ""])[0], (args + ["", ""])[1], args[2:]
    at = os.path.join(base, oid)
    if not base or what not in ("look", "sent", "none", "take", "fail") or not ID.match(oid) or not os.path.isdir(at):
        print("用法在 home/post.py 最上面。單號要是主機這一趟給的那個。")
        return 2
    if what == "look":
        return look(at, oid)
    if what == "take":
        return take(at, oid, more)
    write(os.path.join(at, what + ".json"), {"at": now(), **({"say": "第 %s 步，%s" % (more[0], " ".join(more[1:])[:240] or "沒說原因")} if what == "fail" and more else {})})
    print("記下了")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))

# -*- coding: utf-8 -*-
"""收手機和網頁送來的東西，也把片段、圖、聲音送回去。

只聽本機（127.0.0.1），外面進得來是因為 cloudflared 那條通道。每個請求都要帶鑰匙；沒有鑰匙的只拿得到「請給鑰匙」。
在這台電腦上直接開 http://127.0.0.1:8791 也是同一個畫面，不用上網。
"""
import hmac
import json
import os
import re
import sys
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import core
import models
import proc
import watch
from store import MEDIA_ID, Conflict

OPEN = ("app/", "specs/", "demo/", "docs/", "icons/", "templates/")          # 網頁本身。home/、setup/ 不給看，只有進階設定要的那兩份清單例外（GitHub 上本來就公開）
TOP = ("index.html", "config.js", "manifest.json", "setup/models.json", "home/config.default.json")
CAST = {v["key"] for v in core.R["views"] if v["group"] != "錨點" and not v.get("look")} | {"outfit", "anchor_head"}      # 選角可以請機器出的圖。臉錨點和整張設定圖只能你自己放；頭部錨點太小，可以照它出一張大的
EXT = core.R["files"]                                                        # 網頁收得進來的檔案，兩邊看同一份表
# 檔案種類自己列，不問系統：Windows 會去查登錄檔，裝過別的軟體可能把 .js、.css 改成純文字，瀏覽器就不肯執行，整頁空白
KIND = {**{ext: kind for kind, ext in reversed(list(EXT.items()))}, ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".json": "application/json; charset=utf-8", ".svg": "image/svg+xml"}
BIG = 400 * 1024 * 1024


def kind_of(path):
    return KIND.get(os.path.splitext(path)[1].lower(), "application/octet-stream")


def script_ok(j):
    """請副導寫劇本的單子：想法和劇本不能長到它讀不完，每個機位拍得到哪些位置只收代號。"""
    def table(t):
        return isinstance(t, dict) and len(t) <= 60 and all(isinstance(v, list) and len(v) <= 80 and all(re.match(r"^\w{1,16}$", str(x)) for x in [k, *v]) for k, v in t.items())
    return len(str(j.get("idea") or "")) <= 2000 and len(str(j.get("text") or "")) <= 4000 and all(table(j.get(k) or {}) for k in ("sees", "half", "tiny", "back"))


def clip_ok(j):
    """給副導看影片的單子：哪一支、第幾秒到第幾秒（沒寫就是整支）、要學它什麼。"""
    def sec(x):
        return x is None or isinstance(x, (int, float)) and not isinstance(x, bool) and 0 <= x <= 36000
    return bool(MEDIA_ID.match(str(j.get("ref") or ""))) and sec(j.get("from")) and sec(j.get("to")) and len(str(j.get("name") or "")) <= 40 and len(str(j.get("want") or "")) <= 300


def seen_ok(l, lib):
    """站位圖帶來的「誰在畫面的哪裡」（app/data.js 的 whereAll）。寫給機器看的句子會照它寫，所以只收認得的人、代號和正常的數字；不對就整份不要，照站位算。
    不認得的欄位丟掉就好：網頁一推就是新的，主機要重開才會新，為了多一個欄位整份不收，會連本來看得懂的也弄丟。"""
    word, num = (lambda x: isinstance(x, str) and re.fullmatch(r"\w{1,16}", x)), (lambda x, a, b: isinstance(x, (int, float)) and not isinstance(x, bool) and a <= x <= b)
    kind = {"who": lambda x: x in lib, "pose": word, "mark": word, "turn": word, "x": lambda x: num(x, -9, 9), "y": lambda x: num(x, -9, 9), "far": lambda x: num(x, 0, 999), "m": lambda x: num(x, 0, 99), "size": lambda x: num(x, 0, 1), "head": lambda x: num(x, 0, 1),
            "out": lambda x: isinstance(x, bool), "torso": lambda x: isinstance(x, bool), "body": lambda x: num(x, -180, 180), "look": lambda x: num(x, -180, 180),
            "bones": lambda x: isinstance(x, list) and len(x) == 18 and all(q is None or isinstance(q, list) and len(q) == 2 and all(num(v, -9, 9) for v in q) for q in x),
            "front": lambda x: isinstance(x, list) and len(x) <= 8 and all(isinstance(q, list) and len(q) == 4 and all(num(v, 0, 1) for v in q) for q in x)}
    good = isinstance(l, list) and len(l) <= 12 and all(isinstance(r, dict) and "who" in r and "size" in r and all(kind[k](v) for k, v in r.items() if k in kind) for r in l)
    return [{k: v for k, v in r.items() if k in kind} for r in l] if good else None


class Say(Exception):
    """要講給人聽的錯。"""

    def __init__(self, text, code=400, **more):
        super().__init__(text)
        self.code, self.body = code, {"say": text, **more}


class App:
    """伺服器要用的東西都掛在這裡。night 是夜班（可以沒有，測試時用）。"""

    def __init__(self, cfg, store, key, night=None, quit=None):
        self.cfg, self.store, self.key, self.night, self.quit = cfg, store, key, night, quit

    def allowed(self, given):
        """鑰匙有 32 個字，猜不到。猜錯的馬上回絕，不要讓他佔著位子，不然通道會被塞滿，你自己反而進不來。"""
        return bool(self.key) and hmac.compare_digest(str(given or "").encode(), self.key.encode())

    # ------------------------------------------------------------ 網頁要的
    def sync(self, q):
        film = q.get("film", "")
        if film and not re.match(r"^F\d{3}$", film):
            raise Say("片子編號不對")
        night = self.night.status(film) if self.night else {"run": None, "info": "", "night": self.store.get("night") or {}}      # 先看狀態再拿清單：說「收工了」的時候，每一支的結果一定都在裡面
        gate = getattr(self.night, "gate", None)
        return {**self.store.changes(film, q.get("since") or 0), "gate": gate.say if gate else "", "mood": gate.mood if gate else "", "site": gate.site if gate else "", "device": self.cfg["device"]["name"], "pace": self.store.pace(), **night}

    def put_doc(self, did, body):
        if did != "library" and not re.match(r"^F\d{3}$", did) or did == "F000":
            raise Say("不認得這份資料")
        doc = body.get("doc")
        if not isinstance(doc, dict):
            raise Say("沒有內容")
        base = body.get("base")
        with self.store.lock:
            if did != "library" and self.store.doc(did)[1] is None:
                try:
                    was = self.store.revive(did, doc)
                except OSError:
                    raise Say("片子的檔案正在用，等一下會再試", 503) from None
                if was and was == base:                  # 拿掉之後沒有人改過，就接著存；有的話，照平常問他要留哪一份
                    base = self.store.doc(did)[0]
        try:
            rev = self.store.save_library(doc, base) if did == "library" else self.store.save_film({**doc, "id": did}, base)
        except Conflict:
            with self.store.lock:
                rev, home = self.store.doc(did)
                at = self.store.db.execute("SELECT updated FROM docs WHERE id=?", (did,)).fetchone()[0]
            raise Say("家裡那份比較新", 409, rev=rev, doc=home, updated=at, era=self.store.get("era")) from None
        self.wake()
        return {"rev": rev}

    def drop_doc(self, did, b):
        if not re.match(r"^F\d{3}$", did) or did == "F000":
            raise Say("只能刪片子")
        old = b.get("era") and b["era"] != self.store.get("era")       # 家裡換過資料以前按的
        try:
            self.store.drop_film(did, b.get("rev"), b.get("born"), b.get("at") if old else None)
        except Conflict:
            raise Say("這支片後來在別台裝置又改過，先留著。看過還是不要的話，再拿掉一次") from None
        except OSError:
            raise Say("片子的檔案正在用，等一下會再試", 503) from None

    def back(self, name):
        try:
            return {"id": self.store.bring_back(str(name))}
        except (KeyError, ValueError) as e:
            raise Say(str(e.args[0])) from None
        except OSError:
            raise Say("檔案正在用，等一下再按一次", 503) from None

    def op(self, b):
        """判定、備註、交代一件事、取消。每件都有自己的編號，斷線重送不會做兩次。"""
        key, s = "op:" + str(b.get("key") or ""), self.store
        if len(key) > 4 and s.get(key):
            return {"ok": True, "again": True}
        kind = b.get("op")
        if kind in ("judge", "note"):
            try:
                t = s.take(b.get("take"))
                if t and b.get("made") and b["made"] != t["made"]:
                    raise KeyError("同一個號碼，但是已經是另一支影片了")        # 救回備份之後號碼重新發過
                if kind == "judge":
                    s.judge(b.get("take"), b.get("verdict"), b.get("why") or [], b.get("at"))
                else:
                    s.note(b.get("take"), b.get("note"), b.get("was"), b.get("seen"))
            except KeyError:
                pass                                 # 那支已經不在了，不用一直重送
            except ValueError as e:
                raise Say(str(e)) from None
        elif kind == "job":
            j, film = b.get("job") or {}, ""
            if j.get("person"):                      # 選角：不屬於哪支片
                good = re.match(r"^ACT\d{2,3}$", str(j["person"])) and (j.get("kind") == "voice" and len(str(j.get("text") or "")) <= 200 or j.get("kind") == "still" and j.get("view") in CAST and len(str(j.get("text") or "")) <= 400 and re.match(r"^(W\d{2,3})?$", str(j.get("wear") or "")))
            else:
                film = str(j.get("film"))
                good = j.get("kind") in ("voice", "still", "write", "join", "watch") and re.match(r"^F\d{3}$", film) and (j["kind"] != "write" or script_ok(j)) and (j["kind"] != "watch" or clip_ok(j))
            if not good or not re.match(r"^[A-Za-z0-9]{3,40}$", str(j.get("id"))):
                raise Say("這件事主機不會做")
            keep = {k: j[k] for k in ("scene", "cut", "line", "which", "count", "idea", "layout", "real", "rough", "like", "person", "view", "text", "wear", "sees", "half", "tiny", "back", "ref", "from", "to", "want", "name") if k in j}
            s.add_job(film, j["kind"], j["id"], **keep)
        elif kind == "dropfilm":
            self.drop_doc(str(b.get("film")), b)
        elif kind == "drop":
            if self.night:
                self.night.cancel(b.get("job"))
            else:
                s.drop_job(b.get("job"))
        else:
            raise Say("不認得的動作")
        if len(key) > 4:
            s.set(key, 1)
        self.wake()
        return {"ok": True}

    def lack(self, ids):
        """手機以為家裡有的這些檔，哪幾個其實不在。"""
        return {"lack": [i for i in ids if isinstance(i, str) and not self.store.media_path(i)] if isinstance(ids, list) else []}

    def put_media(self, mid, meta, body, kind):
        p = mid.split("_")
        if not MEDIA_ID.match(mid) or len(p) < 2:
            raise Say("檔名不對")
        ext = EXT.get(kind.split(";")[0].strip().lower())
        if not ext:
            raise Say("這種檔案不收：" + kind)
        what = {"layout": "layout", "sign": "signs", "ref": "refs"}.get(meta.get("kind")) or ("stills" if kind.startswith("image/") else "takes" if kind.startswith("video/") else "sound")
        if core.parse_name(p[0]):
            folder = self.store.path("films", *(p[:2] if len(p) > 2 else p[:1]), what)
        else:
            folder = self.store.path("library", p[0])
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, mid + ext)
        with open(path + ".part", "wb") as f:
            f.write(body)
        proc.swap(path + ".part", path)
        at = seen_ok(meta.get("seen"), {p["id"] for p in self.store.library()[1].get("people") or []}) if what == "layout" else None
        meta = {k: v for k, v in meta.items() if k in ("w", "h", "dur", "name", "made", "say") or k in ("said", "tone") and isinstance(v, str) and len(v) <= 300 or k == "place" and re.fullmatch(r"SET\d\d", str(v))}      # place：傳這張首尾幀的時候，這場在哪拍
        if at is not None:
            meta["seen"] = at
        self.store.add_media(mid, {"stills": "still", "takes": "video", "sound": "voice", "signs": "sign", "refs": "ref"}.get(what, what), path, type=kind.split(";")[0], size=len(body), **meta)
        self.wake()
        return {"ok": True}

    # ------------------------------------------------------------ 副導看影片學來的卡，也可以是你自己寫的
    def cards(self):
        at, out = self.store.path("learned"), []
        for f in sorted(os.listdir(at)) if os.path.isdir(at) else ():
            if f.endswith(".md"):
                with open(os.path.join(at, f), encoding="utf-8-sig", errors="replace") as g:
                    out.append({"name": f[:-3], "text": g.read()})
        return {"cards": out}

    def put_card(self, d):
        """改一張。was 是原本的名字；text 空的就是刪掉。回傳改好之後的整份清單。"""
        was, text, at = str(d.get("was") or ""), str(d.get("text") or ""), self.store.path("learned")
        if len(text) > 8000 or was and not re.fullmatch(r'[^\\/:*?"<>|#\x00-\x1f]{1,80}', was):
            raise Say("太長了，留重點就好" if len(text) > 8000 else "名字不對")
        try:
            name = watch.save(at, text) if text.strip() else ""
            if was and was != name and os.path.isfile(os.path.join(at, was + ".md")):
                os.remove(os.path.join(at, was + ".md"))
        except OSError:
            raise Say("檔案正在用，等一下再試", 503) from None
        return self.cards()

    # ------------------------------------------------------------ 用哪幾顆模型
    def put_model(self, d):
        """進階設定換了一顆：寫進設定檔，回傳換好之後的樣子。"""
        try:
            models.choose(self.cfg, str(d.get("role") or ""), d.get("value"))
        except models.Bad as e:
            raise Say(str(e)) from None
        self.wake()
        return models.options(self.cfg)

    def fetch(self, d):
        try:
            models.fetch(self.cfg, [str(k) for k in d["sets"]] if isinstance(d.get("sets"), list) else [])
        except models.Bad as e:
            raise Say(str(e)) from None
        return {"get": models.download(self.cfg)}

    def wake(self):
        if self.night:
            self.night.bell.set()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version, sys_version = "shotdesk", ""
    timeout = 120                                    # 連著不講話就掛掉。cloudflared 自己 90 秒會放掉，要比它久，不然會剛好撞在一起

    @property
    def app(self):
        return self.server.app

    def log_message(self, *a):
        pass                                         # 不把網址寫進紀錄，網址裡會有鑰匙

    def answer(self, code, body=b"", kind="application/json; charset=utf-8", more=()):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.cors()
        for k, v in more:
            self.send_header(k, v)
        if not any(k == "Cache-Control" for k, _ in more):
            self.send_header("Cache-Control", "no-store")
        if self.close_connection:
            self.send_header("Connection", "close")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def cors(self):
        # 網頁放在 GitHub Pages，跟這台不同網址，所以要開放。擋人的是鑰匙，不是來源網址，也沒有用 cookie
        for k, v in (("Access-Control-Allow-Origin", "*"), ("Access-Control-Allow-Headers", "X-Key, X-Era, Content-Type, Range"), ("Access-Control-Allow-Methods", "GET, PUT, POST, OPTIONS"),
                     ("Access-Control-Allow-Private-Network", "true"), ("Access-Control-Max-Age", "86400"), ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer")):
            self.send_header(k, v)

    def size(self):
        """他說要送多少。寫得不像數字、或用分段送的，回 -1。"""
        n = self.headers.get("Content-Length") or "0"
        return int(n) if re.match(r"^[0-9]{1,12}$", n) and not self.headers.get("Transfer-Encoding") else -1

    def refuse(self, text, code):
        """東西還沒收完就回絕：收掉一小段讓他聽得到回話，然後掛掉，剩下的才不會被當成下一個請求。"""
        self.close_connection = True
        try:
            self.connection.settimeout(2)
            if self.size():
                self.rfile.read1(65536)
        except OSError:
            pass
        self.connection.settimeout(self.timeout)
        raise Say(text, code)

    def handle_one(self, method):
        u = urllib.parse.urlsplit(self.path)
        path, q = urllib.parse.unquote(u.path), dict(urllib.parse.parse_qsl(u.query))
        n = self.size()
        if n < 0 or (n and method in ("GET", "HEAD")):
            self.refuse("看不懂這個請求", 400)
        if method in ("GET", "HEAD") and not path.startswith(("/api/", "/media/")):
            return self.page(path)
        if not self.app.allowed(self.headers.get("X-Key") or q.get("k")):           # 先看鑰匙，再收東西
            self.refuse("鑰匙不對", 401)
        if n > BIG:
            self.refuse("檔案太大", 413)
        read = self.rfile.read(n) if n else b""
        a, parts = self.app, path.strip("/").split("/")
        era = self.headers.get("X-Era")
        if era and method in ("PUT", "POST") and era != a.store.get("era"):              # 家裡換過資料（救回備份、換硬碟），他還沒對過：版本號、片號都對不上，先不要收
            raise Say("家裡的資料換過一份，要先重新對一次", 409, moved=True)

        def data(text=None):
            try:
                x = json.loads(read.decode("utf-8") if text is None else text) if read or text else {}
            except ValueError:
                raise Say("看不懂送來的東西") from None
            return x if isinstance(x, dict) else {}
        if parts[0] == "media" and method in ("GET", "HEAD") and len(parts) == 2:
            return self.media(parts[1])
        do = {("GET", "sync"): lambda: a.sync(q), ("PUT", "doc"): lambda: a.put_doc(parts[2], data()), ("POST", "op"): lambda: a.op(data()),
              ("GET", "trash"): lambda: {"films": a.store.trash()}, ("POST", "back"): lambda: a.back(data().get("name")), ("POST", "lack"): lambda: a.lack(data().get("ids")),
              ("PUT", "media"): lambda: a.put_media(parts[2], data(q.get("meta") or "{}"), read, self.headers.get("Content-Type") or ""),
              ("GET", "cards"): a.cards, ("PUT", "cards"): lambda: a.put_card(data()),
              ("GET", "models"): lambda: models.options(a.cfg), ("PUT", "models"): lambda: a.put_model(data()), ("POST", "fetch"): lambda: a.fetch(data()),
              ("PUT", "night"): lambda: a.night.plan(data()) if a.night else {}, ("POST", "now"): lambda: a.night.go() if a.night else {}, ("POST", "quit"): lambda: a.quit() if a.quit else {}}
        f = do.get((method, parts[1] if len(parts) > 1 else ""))
        if not f or parts[0] != "api" or (parts[1] in ("doc", "media") and len(parts) != 3):
            raise Say("沒有這個功能", 404)
        self.answer(200, f() or {"ok": True})

    def page(self, path):
        rel = path.lstrip("/") or "index.html"
        full = os.path.normpath(os.path.join(core.ROOT, *rel.split("/")))
        inside = os.path.relpath(full, core.ROOT).replace("\\", "/")
        if not (inside in TOP or inside.startswith(OPEN)) or not os.path.isfile(full):
            raise Say("沒有這一頁", 404)
        gate = getattr(self.app.night, "gate", None)
        now = gate.page() if gate and inside == "config.js" else None
        with open(full, "rb") as f:
            b = now.encode("utf-8") if now else f.read()
        self.answer(200, b, kind_of(full), [("Cache-Control", "no-cache")])

    def media(self, mid):
        path = self.app.store.media_path(mid)
        if not path:
            raise Say("找不到這個檔", 404)
        size, a, b, code = os.path.getsize(path), 0, None, 200
        m = re.match(r"^bytes=(\d*)-(\d*)$", self.headers.get("Range") or "")     # iPhone 播影片一定會分段拿
        b = size - 1
        if m and (m[1] or m[2]):
            a, b = (int(m[1]), min(int(m[2]) if m[2] else size - 1, size - 1)) if m[1] else (max(0, size - int(m[2])), size - 1)
            if a > b:
                return self.answer(416, b"", more=[("Content-Range", "bytes */%d" % size)])
            code = 206
        self.send_response(code)
        self.send_header("Content-Type", kind_of(path))
        self.send_header("Content-Length", str(b - a + 1))
        self.send_header("Accept-Ranges", "bytes")
        name = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(self.path).query)).get("save")
        if name:                                       # 「存到這台裝置」：叫瀏覽器存檔，不要直接播。前面那個英文檔名是給看不懂中文的瀏覽器
            self.send_header("Content-Disposition", "attachment; filename=\"%s\"; filename*=UTF-8''%s" % (os.path.basename(path), urllib.parse.quote(re.sub(r'[\\/:*?"<>|\r\n]', " ", name)[:80])))
        if code == 206:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (a, b, size))
        self.send_header("Cache-Control", "private, max-age=31536000, immutable")  # 檔名不會重複用，存著就好
        self.cors()
        self.end_headers()
        if self.command == "HEAD":
            return
        with open(path, "rb") as f:
            f.seek(a)
            left = b - a + 1
            while left > 0:
                x = f.read(min(262144, left))
                if not x:
                    break
                self.wfile.write(x)
                left -= len(x)

    def run(self, method):
        try:
            self.handle_one(method)
        except Say as e:
            self.answer(e.code, e.body)
        except (ConnectionError, TimeoutError):
            self.close_connection = True             # 手機切走了，正常（Windows 和 Linux 的說法不一樣，都算）
        except Exception:
            traceback.print_exc()
            self.answer(500, {"say": "主機自己出錯了，紀錄在 logs 資料夾"})

    def do_GET(self):
        self.run("GET")

    def do_HEAD(self):
        self.run("HEAD")

    def do_PUT(self):
        self.run("PUT")

    def do_POST(self):
        self.run("POST")

    def do_OPTIONS(self):
        self.close_connection = self.close_connection or self.size() != 0
        self.answer(204, b"")


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"            # Windows 上開著會讓兩個程式搶同一個連接埠

    def __init__(self, app):
        self.app = app
        super().__init__((app.cfg["server"]["host"], app.cfg["server"]["port"]), Handler)

    def handle_error(self, request, client_address):
        """手機進電梯、關掉網頁，連線本來就會斷，不用記一大串。其他的才是真的有問題。"""
        e = sys.exc_info()[1]
        if not isinstance(e, (ConnectionError, TimeoutError)):
            print("伺服器出錯：%s %s" % (type(e).__name__, e), file=sys.stderr)

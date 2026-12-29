# -*- coding: utf-8 -*-
"""收手機和網頁送來的東西，也把片段、圖、聲音送回去。

只聽本機（127.0.0.1），外面進得來是因為 cloudflared 那條通道。每個請求都要帶鑰匙；沒有鑰匙的只拿得到「請給鑰匙」。
在這台電腦上直接開 http://127.0.0.1:8791 也是同一個畫面，不用上網。
"""
import hmac
import json
import mimetypes
import os
import re
import sys
import threading
import time
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import core
from store import MEDIA_ID, Conflict

OPEN = ("app/", "specs/", "demo/", "docs/", "icons/", "templates/")          # 網頁本身。home/、setup/ 不給看
TOP = ("index.html", "config.js", "manifest.json")
EXT = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "audio/wav": ".wav", "audio/x-wav": ".wav", "audio/wave": ".wav", "audio/mpeg": ".mp3",
       "audio/mp4": ".m4a", "audio/x-m4a": ".m4a", "audio/aac": ".aac", "audio/webm": ".webm", "audio/ogg": ".ogg", "video/mp4": ".mp4", "video/webm": ".webm", "video/quicktime": ".mov"}
BIG = 400 * 1024 * 1024
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("application/json", ".json")


class Say(Exception):
    """要講給人聽的錯。"""

    def __init__(self, text, code=400, **more):
        super().__init__(text)
        self.code, self.body = code, {"say": text, **more}


class App:
    """伺服器要用的東西都掛在這裡。night 是夜班（可以沒有，測試時用）。"""

    def __init__(self, cfg, store, key, night=None, quit=None):
        self.cfg, self.store, self.key, self.night, self.quit = cfg, store, key, night, quit
        self.gate = threading.Lock()

    def allowed(self, given):
        if self.key and hmac.compare_digest(str(given or "").encode(), self.key.encode()):
            return True
        with self.gate:                              # 猜錯的一個一個排隊等，猜再快也沒用
            time.sleep(0.6)
        return False

    # ------------------------------------------------------------ 網頁要的
    def sync(self, q):
        film = q.get("film", "")
        if film and not re.match(r"^F\d{3}$", film):
            raise Say("片子編號不對")
        out = self.store.changes(film, q.get("since") or 0)
        gate = getattr(self.night, "gate", None)
        return {**out, "gate": gate.say if gate else "", "mood": gate.mood if gate else "", "site": gate.site if gate else "", "device": self.cfg["device"]["name"], "pace": self.store.pace(), **(self.night.status(film) if self.night else {"run": None, "info": "", "night": self.store.get("night") or {}})}

    def put_doc(self, did, body):
        if did != "library" and not re.match(r"^F\d{3}$", did) or did == "F000":
            raise Say("不認得這份資料")
        doc = body.get("doc")
        if not isinstance(doc, dict):
            raise Say("沒有內容")
        try:
            rev = self.store.save_library(doc, body.get("base")) if did == "library" else self.store.save_film({**doc, "id": did}, body.get("base"))
        except Conflict:
            with self.store.lock:
                rev, home = self.store.doc(did)
                at = self.store.db.execute("SELECT updated FROM docs WHERE id=?", (did,)).fetchone()[0]
            raise Say("家裡那份比較新", 409, rev=rev, doc=home, updated=at) from None
        self.wake()
        return {"rev": rev}

    def drop_doc(self, did):
        if not re.match(r"^F\d{3}$", did) or did == "F000":
            raise Say("只能刪片子")
        self.store.drop_film(did)
        return {"ok": True}

    def op(self, b):
        """判定、交代一件事、取消。每件都有自己的編號，斷線重送不會做兩次。"""
        key, s = "op:" + str(b.get("key") or ""), self.store
        if len(key) > 4 and s.get(key):
            return {"ok": True, "again": True}
        kind = b.get("op")
        if kind == "judge":
            try:
                s.judge(b.get("take"), b.get("verdict"), b.get("why") or [], b.get("note") or "")
            except KeyError:
                pass                                 # 那支已經不在了，不用一直重送
            except ValueError as e:
                raise Say(str(e)) from None
        elif kind == "job":
            j = b.get("job") or {}
            if j.get("kind") not in ("voice", "still", "write", "join") or not re.match(r"^F\d{3}$", str(j.get("film"))) or not re.match(r"^[A-Za-z0-9]{3,40}$", str(j.get("id"))):
                raise Say("這件事主機不會做")
            keep = {k: j[k] for k in ("scene", "cut", "line", "which", "count", "idea", "layout") if k in j}
            s.add_job(j["film"], j["kind"], j["id"], **keep)
        elif kind == "dropfilm":
            self.drop_doc(str(b.get("film")))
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

    def put_media(self, mid, meta, body, kind):
        p = mid.split("_")
        if not MEDIA_ID.match(mid) or len(p) < 2:
            raise Say("檔名不對")
        ext = EXT.get(kind.split(";")[0].strip().lower())
        if not ext:
            raise Say("這種檔案不收：" + kind)
        what = "layout" if meta.get("kind") == "layout" else "stills" if kind.startswith("image/") else "takes" if kind.startswith("video/") else "sound"
        if core.parse_name(p[0]):
            folder = self.store.path("films", *(p[:2] if len(p) > 2 else p[:1]), what)
        else:
            folder = self.store.path("library", p[0])
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, mid + ext)
        with open(path + ".part", "wb") as f:
            f.write(body)
        os.replace(path + ".part", path)
        meta = {k: v for k, v in meta.items() if k in ("w", "h", "dur", "name", "made", "say")}
        self.store.add_media(mid, {"stills": "still", "takes": "video", "sound": "voice"}.get(what, what), path, type=kind.split(";")[0], size=len(body), **meta)
        self.wake()
        return {"ok": True}

    def wake(self):
        if self.night:
            self.night.bell.set()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version, sys_version = "shotdesk", ""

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
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def cors(self):
        # 網頁放在 GitHub Pages，跟這台不同網址，所以要開放。擋人的是鑰匙，不是來源網址，也沒有用 cookie
        for k, v in (("Access-Control-Allow-Origin", "*"), ("Access-Control-Allow-Headers", "X-Key, Content-Type, Range"), ("Access-Control-Allow-Methods", "GET, PUT, POST, DELETE, OPTIONS"),
                     ("Access-Control-Allow-Private-Network", "true"), ("Access-Control-Max-Age", "86400"), ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer")):
            self.send_header(k, v)

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > BIG:
            self.close_connection = True
            raise Say("檔案太大", 413)
        return self.rfile.read(n)

    def handle_one(self, method):
        u = urllib.parse.urlsplit(self.path)
        path, q = urllib.parse.unquote(u.path), dict(urllib.parse.parse_qsl(u.query))
        read = self.body() if method in ("PUT", "POST", "DELETE") else b""        # 先收完，不然斷在一半
        if method in ("GET", "HEAD") and not path.startswith(("/api/", "/media/")):
            return self.page(path)
        if not self.app.allowed(self.headers.get("X-Key") or q.get("k")):
            raise Say("鑰匙不對", 401)
        a, parts = self.app, path.strip("/").split("/")

        def data():
            try:
                x = json.loads(read.decode("utf-8")) if read else {}
            except ValueError:
                raise Say("看不懂送來的東西") from None
            return x if isinstance(x, dict) else {}
        if parts[0] == "media" and method in ("GET", "HEAD") and len(parts) == 2:
            return self.media(parts[1])
        do = {("GET", "sync"): lambda: a.sync(q), ("PUT", "doc"): lambda: a.put_doc(parts[2], data()), ("DELETE", "doc"): lambda: a.drop_doc(parts[2]), ("POST", "op"): lambda: a.op(data()),
              ("PUT", "media"): lambda: a.put_media(parts[2], json.loads(q.get("meta") or "{}"), read, self.headers.get("Content-Type") or ""),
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
        with open(full, "rb") as f:
            b = f.read()
        self.answer(200, b, (mimetypes.guess_type(full)[0] or "application/octet-stream") + ("; charset=utf-8" if full.endswith((".html", ".js", ".css", ".json")) else ""), [("Cache-Control", "no-cache")])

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
        self.send_header("Content-Type", mimetypes.guess_type(path)[0] or "application/octet-stream")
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
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            self.close_connection = True             # 手機切走了，正常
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

    def do_DELETE(self):
        self.run("DELETE")

    def do_OPTIONS(self):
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

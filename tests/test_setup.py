# -*- coding: utf-8 -*-
"""安裝和下載腳本的測試。用一個會斷線、會給壞檔的假網站，確認真的抓得回來。

在 Windows 用內建的 PowerShell 5.1 跑，在別的系統用 pwsh 跑（PWSH 可以指定路徑）。
不會連外網，也不會動到真正的資料夾。
"""
import hashlib
import http.server
import io
import json
import math
import os
import re
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.parse
import urllib.request
import wave
import zipfile
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WIN = os.name == "nt"
SHELL = os.environ.get("PWSH") or ("powershell.exe" if WIN else shutil.which("pwsh"))


def blob(n, seed):
    out, i = bytearray(), 0
    while len(out) < n:
        out += hashlib.sha256(b"%d-%d" % (seed, i)).digest()
        i += 1
    return bytes(out[:n])


def sha(b):
    return hashlib.sha256(b).hexdigest()


def pack(files):
    f = io.BytesIO()
    with zipfile.ZipFile(f, "w") as z:
        for k, v in files.items():
            z.writestr(k, v)
    return f.getvalue()


def hold(f):
    """像 Windows 那樣抓著一個檔不放。Windows 上只要開著就算。"""
    if not WIN:
        import fcntl
        fcntl.flock(f, fcntl.LOCK_EX)


class Site(http.server.BaseHTTPRequestHandler):
    """/<怎麼搗蛋>/<檔名>。drop 前兩次傳一半就斷；bad1 第一次給壞的；bad 永遠壞；norange 不給接續。busy 是哪個網址還要說幾次「抓太快」。"""
    files, seen, trees, busy = {}, {}, {}, {}
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def say(self, code, body=b"", head=()):
        self.send_response(code)
        for k, v in head:
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path
        if path == "/":
            return self.say(200, b"hi")
        if self.busy.get(path):
            self.busy[path] -= 1
            return self.say(429, b'{"error":"We had to rate limit your IP"}')
        if path.startswith("/api/models/"):
            repo, folder = re.match(r"/api/models/([^/]+/[^/]+)/tree/main/?(.*)", urllib.parse.unquote(path)).groups()
            tree = self.trees.get(repo)
            if tree is None:
                return self.say(404)
            if tree == 403:
                return self.say(403)
            rows = [{"type": "directory", "oid": "x", "size": 0, "path": "docs"}]
            for name, how in tree.items():
                if os.path.dirname(name) == folder:
                    b = self.files[name]
                    rows.append({"type": "file", "oid": "x", "size": len(b), "path": name, "lfs": {"oid": sha(b), "size": len(b), "pointerSize": 135}})
            return self.say(200, json.dumps(rows).encode())
        m = re.match(r"/([^/]+/[^/]+)/resolve/main/(.+)", urllib.parse.unquote(path))
        if m:
            if self.trees.get(m.group(1)) in (None, 403):
                return self.say(404 if m.group(1) not in self.trees else 403)
            how = self.trees[m.group(1)][m.group(2)]
            return self.say(302, b"", [("Location", "/%s/%s" % (how, urllib.parse.quote(m.group(2))))])
        how, name = urllib.parse.unquote(path)[1:].split("/", 1)
        if how == "403":
            return self.say(403)
        body = self.files.get(name)
        if body is None:
            return self.say(404)
        k = self.seen[path] = self.seen.get(path, 0) + 1
        if how == "bad" or (how == "bad1" and k == 1):
            body = body[:-1] + bytes([body[-1] ^ 1])
        start = 0
        r = re.match(r"bytes=(\d+)-", self.headers.get("Range", ""))
        if r and how != "norange":
            start = int(r.group(1))
            if start >= len(body):
                return self.say(416)
        part = body[start:]
        self.send_response(206 if start else 200)
        if start:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, len(body) - 1, len(body)))
        self.send_header("Content-Length", str(len(part)))
        self.end_headers()
        if how in ("drop", "norange") and k <= 2 and not (how == "norange" and k == 2):
            self.wfile.write(part[: len(part) // 3])
            self.wfile.flush()
            self.connection.close()
            self.close_connection = True
            return
        self.wfile.write(part)


FAKE_OLLAMA = """#!%s
import http.server, json, os, time
host, port = os.environ["OLLAMA_HOST"].split(":")
store = os.environ["OLLAMA_MODELS"]
class H(http.server.BaseHTTPRequestHandler):
    n = 0
    def log_message(self, *a): pass
    def do_GET(self):
        self.send_response(200); self.send_header("Content-Length", "2"); self.end_headers(); self.wfile.write(b"{}")
    def do_POST(self):
        name = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["model"]
        H.n += 1
        self.send_response(200); self.end_headers()
        for i in range(3): self.wfile.write((json.dumps({"status": "pulling", "total": 8000000000, "completed": i * 1000000000}) + "\\n").encode())
        time.sleep(1)
        if H.n > 1:
            open(os.path.join(store, "got.txt"), "w").write(name); self.wfile.write(b'{"status":"success"}\\n')
            full, tag = name.split(":"); at = os.path.join(store, "manifests-v2", "ollama.com", *(full.split("/") if "/" in full else ["library", full]))
            os.makedirs(at); open(os.path.join(at, tag), "w").close()
        else: self.wfile.write(b'{"error":"connection reset"}\\n')
http.server.ThreadingHTTPServer((host, int(port)), H).serve_forever()
""" % sys.executable

# 只在測試用的複本裡，換掉要看真電腦的部分
HOOK = """
$RetryWait = 0.05
$BusyWait = 0.05
$HubSite = '%(site)s'
$CodeSite = '%(site)s'
function Get-Machine { [pscustomobject]@{ Name = 'Windows 10 Home'; Build = 19045; RamGb = %(ram)d; Sticks = 2; Slots = 2; PageGb = 20 } }
function Get-Gpu { %(gpu)s }
function Get-FreeGb([string]$Path) { %(free)d }
function Test-Port([int]$Port) { $false }
function Set-Awake { }
"""
GPU = "[pscustomobject]@{ Index = 0; Name = 'NVIDIA GeForce RTX 3060'; Id = 'GPU-old'; Gb = 12; Driver = '580.10' }; " \
      "[pscustomobject]@{ Index = 1; Name = 'NVIDIA GeForce RTX 5060 Ti'; Id = 'GPU-new'; Gb = 16; Driver = '%s' }"


class Box:
    """一份專案的複本，加上自己的假清單。"""

    def __init__(self, site, ram=64, driver="581.42", free=900, gpu=None, real=False):
        self.dir = tempfile.mkdtemp(prefix="shotdesk 測試 ")
        self.site, self.root = site, os.path.join(self.dir, "tool")
        self.home = os.path.join(self.dir, "shotdesk-home")
        for d in ("setup", "home", "app"):
            shutil.copytree(os.path.join(ROOT, d), os.path.join(self.root, d), ignore=shutil.ignore_patterns("config.json", "key.txt", "__pycache__"))
        with open(os.path.join(self.root, "setup", "lib.ps1"), "a", encoding="utf-8") as f:
            hook = HOOK % {"site": site, "ram": ram, "gpu": GPU % driver if gpu is None else gpu, "free": free}
            f.write(hook.replace("function Test-Port([int]$Port) { $false }\n", "") if real else hook)
        if real:
            self.engine_python()

    def engine_python(self):
        """放一個真的會動的 Python，主機程式真的開得起來。設定用臨時的連接埠，不開對外通道。"""
        for d in ("specs", "docs"):
            shutil.copytree(os.path.join(ROOT, d), os.path.join(self.root, d), ignore=shutil.ignore_patterns("*.mp4"))
        for f in ("index.html", "config.js"):
            shutil.copy(os.path.join(ROOT, f), self.root)
        os.makedirs(self.at("engine", "python_embeded"))
        for n in ("python.exe", "pythonw.exe"):
            shutil.copy(os.path.realpath(sys.executable), self.at("engine", "python_embeded", n))
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        with open(os.path.join(self.root, "home", "config.json"), "w", encoding="utf-8") as f:
            json.dump({"server": {"port": self.port, "tunnel": False}}, f)
        with open(os.path.join(self.root, "home", "key.txt"), "w") as f:
            f.write("test-key-1234567890")

    def alive(self, key="test-key-1234567890"):
        try:
            with urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:%d/api/sync" % self.port, headers={"X-Key": key}), timeout=5) as r:
                return r.status == 200
        except OSError:
            return False

    def write(self, name, data):
        with open(os.path.join(self.root, "setup", name), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)

    def run(self, name, *args, keys=""):
        # 印到檔案而不是管線：主機程式會留在背景，管線會一直等它
        with tempfile.TemporaryFile() as out:
            p = subprocess.run([SHELL, "-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", os.path.join(self.root, "setup", name), *args], input=keys.encode(), stdout=out,
                               stderr=subprocess.STDOUT, timeout=100, env={**os.environ, "POWERSHELL_TELEMETRY_OPTOUT": "1", **({"PYTHONHOME": sys.prefix} if hasattr(self, "port") else {})})
            out.seek(0)
            return p.returncode, out.read().decode("oem" if WIN else "utf-8", "replace")      # 5.1 印到檔案用的是 Windows 的舊編碼

    def at(self, *more):
        return os.path.join(self.home, *more)

    def read(self, *more):
        with open(self.at(*more), "rb") as f:
            return f.read()

    def close(self):
        shutil.rmtree(self.dir, ignore_errors=True)


@unittest.skipUnless(SHELL, "這台電腦沒有 PowerShell")
class Setup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
        cls.srv.handle_error = lambda *a: None          # 故意斷線會噴一堆訊息，不用看
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.site = "http://127.0.0.1:%d" % cls.srv.server_port

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def box(self, **k):
        b = Box(self.site, **k)
        self.addCleanup(b.close)
        return b

    @unittest.skipIf(WIN, "真的 Windows 上直接點「啟動」「停止」就是在測")
    def test_start_and_stop(self):
        b = self.box(real=True)
        self.addCleanup(lambda: b.alive() and b.run("stop.ps1", "-Yes"))
        code, out = b.run("start.ps1", keys="n\n\n")
        self.assertEqual(code, 0, out)
        self.assertTrue(b.alive(), out)
        self.assertIn("在背景跑了", out)
        self.assertIn("http://127.0.0.1:%d/?k=test-key-1234567890" % b.port, out)
        self.assertIn("設定檔把對外通道關掉了", out)
        self.assertIn("要拍片的晚上記得先點「啟動」", out)
        self.assertFalse(os.path.exists(b.at("logs", "Shotdesk.lnk")))
        pid = b.read("logs", "home.pid")
        code, out = b.run("start.ps1", "-Yes")                       # 點第二次不會開出兩個，也不再問
        self.assertEqual((code, "本來就在跑了" in out, "嗎？" in out, b.read("logs", "home.pid")), (0, True, False, pid), out)
        # 正在跑的時候試跑：先停、試完再開回來。這裡什麼都沒裝，所以它會說還不能試跑
        code, out = b.run("trial.ps1", "-Yes")
        self.assertEqual((code, "還不能試跑" in out, "開回來了" in out, b.alive()), (2, True, True, True), out)
        self.assertNotEqual(b.read("logs", "home.pid"), pid)
        code, out = b.run("stop.ps1")
        self.assertEqual((code, "停了" in out, b.alive(), os.path.exists(b.at("logs", "home.pid"))), (0, True, False, False), out)
        for n in os.listdir(b.at("logs")):                            # 紀錄檔會拿去貼給別人看，裡面不能有鑰匙
            self.assertNotIn(b"test-key-1234567890", b.read("logs", n), n)
        self.assertIn("本來就沒有在跑", b.run("stop.ps1")[1])

    @unittest.skipIf(WIN, "真的 Windows 上直接點「比靜圖」就是在測")
    def test_exam(self):
        """比靜圖：拖進來的題目包、一題幾張、考哪幾顆都傳得到；本來開著的主機，考完會開回來。"""
        b = self.box(real=True)
        self.addCleanup(lambda: b.alive() and b.run("stop.ps1", "-Yes"))
        self.assertEqual(b.run("start.ps1", "-Yes")[0], 0)
        pid, pack, main = b.read("logs", "home.pid"), os.path.join(b.dir, "對照組 題目 (1)"), os.path.join(b.root, "home", "main.py")
        os.makedirs(pack)
        code, out = b.run("exam.ps1", "-Yes", pack)                   # 空的資料夾：講清楚，不要卡住
        self.assertEqual((code, "裡面沒有 題目.json" in out, "開回來了" in out, b.alive()), (2, True, True, True), out)
        self.assertNotEqual(b.read("logs", "home.pid"), pid)
        b.run("stop.ps1", "-Yes")
        with open(main, "w", encoding="utf-8") as f:                  # 真的考一輪要好幾個小時，這裡只看交給主程式的是什麼
            f.write("import json, sys\nprint('收到', json.dumps(sys.argv[1:], ensure_ascii=False))\n")
        got = lambda *a: json.loads(re.search("收到 (.+)", b.run("exam.ps1", *a, keys="\n")[1]).group(1))
        self.assertEqual(got(pack), ["--exam", "4", pack])
        self.assertEqual(got("-Count", "2", "-Only", "a1,b2", pack + ".zip"), ["--exam", "2", "--only", "a1,b2", pack + ".zip"])
        self.assertEqual(got("-Yes"), ["--exam", "4"])
        os.makedirs(b.at("exam"))
        open(b.at("exam", "成績.html"), "w").close()
        self.assertIn("按 Enter 打開成績", b.run("exam.ps1", keys="\n")[1])

    @unittest.skipIf(WIN, "真的 Windows 上直接把包拖上去就是在測")
    def test_import(self):
        """匯入角色：壓縮檔不用先解開；整包、補充包、聲音小包一起拖，先後隨便，或丟進同一個資料夾再拖那個資料夾都行；壞檔、拖錯、還沒裝工具都講清楚，解開的暫存不會留著。"""
        b = self.box(real=True)
        shape = struct.pack(">IIBBBBB", 600, 800, 8, 0, 0, 0, 0)
        part = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
        pic = b"\x89PNG\r\n\x1a\n" + part(b"IHDR", shape) + part(b"IDAT", zlib.compress((b"\0" + b"\x80" * 600) * 800)) + part(b"IEND", b"")
        said = io.BytesIO()
        with wave.open(said, "wb") as w:
            w.setparams((1, 2, 24000, 0, "NONE", ""))
            w.writeframes(b"".join(struct.pack("<h", 3000 * (i // 60 % 2) - 1500) for i in range(24000)))
        table = "編號,名字,性別,年齡,身高\r\nACT01,小安,女,30,163\r\n".encode("utf-8-sig")
        people = {"角色包/people.csv": table, **{"角色包/ACT01_小安/%s.png" % n: pic for n in ("頭部錨點", "臉錨點", "全身正面")}}

        def put(name, files):
            at = os.path.join(b.dir, name)
            with open(at, "wb") as f:
                f.write(pack(files) if isinstance(files, dict) else files)
            return at
        cast, voice = put("角色 (1).zip", people), put("聲音小包.zip", {"聲音小包/F001_小安.wav": said.getvalue()})
        broken, other = put("下載一半.zip", pack(people)[:900]), put("角色.rar", b"Rar!")
        look = "import json, sys; sys.path.insert(0, %r); import config, store; print(json.dumps(store.Store(config.load().path('data')).library()[1]['people']))" % os.path.join(b.root, "home")
        now = lambda: json.loads(subprocess.run([sys.executable, "-c", look], check=True, stdout=subprocess.PIPE).stdout.decode())
        for given, code, text in (((), 1, "整個壓縮檔（zip）"), ((other,), 1, "「角色.rar」不是資料夾，也不是 zip"), ((broken,), 1, "「下載一半.zip」打不開，可能沒有下載完整"),
                                  ((voice,), 1, "先把整包角色拖進來")):
            got, out = b.run("import-seeds.ps1", *given)
            self.assertEqual((got, text in out, "Exception" in out, os.path.exists(b.at("data", "tmp", "unpack"))), (code, True, False, False), out)
        self.assertEqual(now(), [])
        code, out = b.run("import-seeds.ps1", voice, cast, keys="\n")       # 先後拖反了也沒關係；好幾包只問一次
        self.assertEqual(code, 0, out)
        self.assertIn("一共 2 包，照這個順序匯入：\n  1. 角色 (1).zip\n  2. 聲音小包.zip\n", out.replace("\r", ""))
        self.assertLess(out.index("第 1 包，共 2 包：角色 (1).zip"), out.index("第 2 包，共 2 包：聲音小包.zip"))
        self.assertIn("2 包都匯入好了", out)
        self.assertIn("補好了，聲音 1 位：F001", out)
        self.assertEqual((out.count("讀到 1 位角色"), out.count("匯入好了。原本"), "check" in out), (1, 2, False), out)      # 講過的不重複，也不講只有工程師看得懂的
        self.assertEqual([(p["name"], p["alias"], bool(p["voice"]["chat"]), len(p["img"])) for p in now()], [("F001", "小安", True, 3)])
        self.assertFalse(os.path.exists(b.at("data", "tmp", "unpack")))
        # 補充包沒有 people.csv；聲音小包裡有補充包才來的那位，一定要排最後
        more = put("補充 (2).zip", {"people_新.csv": "編號,slug,名稱,別名,性別,年齡,身高cm\r\nACT02,b-two,F002,小寶,女,26,158\r\n".encode("utf-8-sig"), "b-two/全身正面.png": pic})
        both = put("兩位的聲音.zip", {"聲音小包/F001_小安.wav": said.getvalue(), "聲音小包/F002_小寶.wav": said.getvalue()})
        want = [("F001", "小安", True, 3), ("F002", "小寶", True, 1)]
        for way in ("一個一個拖", "都是 zip 的資料夾", "解開了排在一起"):
            shutil.rmtree(b.at("data"))
            given, names = [both, more, cast], ["角色 (1).zip", "補充 (2).zip", "兩位的聲音.zip"]
            if way != "一個一個拖":
                box = os.path.join(b.dir, way)
                os.makedirs(box)
                given = [box]
                for x in (both, more, cast):
                    if way == "都是 zip 的資料夾":
                        shutil.copy(x, box)
                    else:
                        with zipfile.ZipFile(x) as z:
                            z.extractall(os.path.join(box, os.path.basename(x)[:-4]))
                if way == "都是 zip 的資料夾":                         # 旁邊有不相干的、還有一包已經解開過（不用做兩次）
                    with open(os.path.join(box, "別的東西.zip"), "wb") as f:
                        f.write(pack({"readme.txt": b"x"}))
                    with open(os.path.join(box, "抓一半.zip"), "wb") as f:
                        f.write(b"PK\x03\x04" + b"0" * 50)
                    with zipfile.ZipFile(cast) as z:
                        z.extractall(os.path.join(box, "角色 (1)"))
                names = ["角色包", "補充 (2).zip", "兩位的聲音.zip"] if way == "都是 zip 的資料夾" else ["角色包", "補充 (2)", "聲音小包"]
            code, out = b.run("import-seeds.ps1", *given, keys="\n")
            self.assertEqual((code, [x.split("：", 1)[1].strip() for x in out.splitlines() if x.strip().startswith("第 ")]), (0, names), way + "\n" + out)
            self.assertEqual([(p["name"], p["alias"], bool((p.get("voice") or {}).get("chat")), len(p["img"])) for p in now()], want, way + "\n" + out)
            self.assertEqual("1 個 zip 看起來不是角色也不是空景，沒有動：別的東西.zip" in out, way == "都是 zip 的資料夾", out)
            self.assertEqual("打不開，可能沒有下載完整，沒有動：抓一半.zip" in out, way == "都是 zip 的資料夾", out)
            self.assertFalse(os.path.exists(b.at("data", "tmp", "unpack")))
        # 一個 zip 裡面有好幾包（照片頁的「全部存成一個檔」）：講裡面每一包的名字，不是同一個檔名列好幾次
        shutil.rmtree(b.at("data"))
        code, out = b.run("import-seeds.ps1", put("全部.zip", dict(people, **{"聲音小包/F001_小安.wav": said.getvalue()})), keys="\n")
        self.assertIn("一共 2 包，照這個順序匯入：\n  1. 角色包\n  2. 聲音小包\n", out.replace("\r", ""))
        self.assertEqual((code, "2 包都匯入好了" in out, [(p["name"], bool(p["voice"]["chat"])) for p in now()]), (0, True, [("F001", True)]), out)
        # 會改到他定好的身材：做到那一包停下來再問，他說不要就跳過那一包，別包照做。一包壞掉也不影響別包，最後講清楚哪幾包沒進去
        fixed = lambda waist: "編號,名字,性別,年齡,身高,身材定案,腰\r\nACT01,小安,女,30,163,照表格,%s\r\n".encode("utf-8-sig") % waist
        first, thick = put("定案.zip", dict(people, **{"角色包/people.csv": fixed(b"-0.4")})), put("改身材.zip", dict(people, **{"角色包/people.csv": fixed(b"0.5")}))
        torn = put("圖壞掉.zip", {"people_壞.csv": "編號,slug,名稱,別名,性別,年齡,身高cm\r\nACT03,c-three,F003,小美,女,28,160\r\n".encode("utf-8-sig"), "c-three/全身正面.png": b"not a picture"})
        shutil.rmtree(b.at("data"))
        self.assertEqual(b.run("import-seeds.ps1", first, keys="\n")[0], 0)
        waist = lambda: [p["build"].get("waist") for p in now() if p["name"] == "F001"][0]
        code, out = b.run("import-seeds.ps1", voice, torn, thick, keys="\nn\n")
        self.assertEqual((code, waist(), bool(now()[0]["voice"]["chat"]), len(now())), (1, -0.4, True, 1), out)
        self.assertIn("這包的表格會改掉 1 位已經定好的身材", out)
        self.assertIn("你選了不匯入：改身材.zip", out)
        self.assertIn("這幾包沒有匯入：圖壞掉.zip。", out)
        code, out = b.run("import-seeds.ps1", voice, thick, keys="\n\n")    # 要的話按 Enter 就改
        self.assertEqual((code, waist(), "2 包都匯入好了" in out), (0, 0.5, True), out)
        with zipfile.ZipFile(cast) as z:                             # 資料夾照舊；自己的資料夾不會被清掉
            z.extractall(os.path.join(b.dir, "解開的"))
        code, out = b.run("import-seeds.ps1", os.path.join(b.dir, "解開的"), keys="\n")
        self.assertEqual((code, "第 1 包" in out, os.path.exists(os.path.join(b.dir, "解開的", "角色包", "people.csv"))), (0, False, True), out)
        shutil.rmtree(b.at("engine"))
        self.assertIn("先點「2 安裝工具」", b.run("import-seeds.ps1", cast)[1])

    @unittest.skipIf(WIN, "真的 Windows 上直接點「啟動」「停止」就是在測")
    def test_start_at_login(self):
        b = self.box(real=True)
        self.addCleanup(lambda: b.alive() and b.run("stop.ps1", "-Yes"))
        self.assertIn("以後會自己啟動", b.run("start.ps1", keys="\n\n")[1])
        self.assertTrue(os.path.exists(b.at("logs", "Shotdesk.lnk")))
        out = b.run("stop.ps1", keys="n\n")[1]
        self.assertIn("不會自己啟動了", out)
        self.assertFalse(os.path.exists(b.at("logs", "Shotdesk.lnk")))
        self.assertNotIn("嗎？", b.run("start.ps1", keys="\n")[1])       # 已經說過不要，就不再問

    @unittest.skipIf(WIN, "真的 Windows 上直接點「救回備份」就是在測")
    def test_restore(self):
        """資料弄亂了，點「救回備份」：看得到有哪幾天、選了就回到那天，現在那份留著，本來在跑的會開回來。
        救錯天了也回得來：換掉之前的那一份還在清單裡。換了新硬碟、忘了先救就啟動，會提醒。"""
        b = self.box(real=True)
        self.addCleanup(lambda: b.alive() and b.run("stop.ps1", "-Yes"))
        with open(os.path.join(b.root, "home", "config.json"), "w", encoding="utf-8") as f:
            json.dump({"server": {"port": b.port, "tunnel": False}, "backup": os.path.join(b.dir, "second disk", "backup")}, f)
        code, out = b.run("restore.ps1")
        self.assertEqual((code, "找不到備份" in out), (2, True), out)
        os.makedirs(os.path.join(b.dir, "second disk"))
        make = "import sys; sys.path.insert(0, %r); import config, backup, store; c = config.load(); backup.ROOM = 0; s = store.Store(c.path('data'))\n" % os.path.join(b.root, "home")
        for k, day in enumerate(("20261227", "20261228")):
            make += "s.save_film({'id': 'F001', 'title': %r}, %d); s.new_take('F001', 'SC01', 'C010', state='done'); backup.time.strftime = lambda f: %r; print(backup.run(c, s))\n" % (day, k, day + "-0310%02d" % k)
        subprocess.run([sys.executable, "-c", make + "s.save_film({'id': 'F001', 'title': 'now'}, 2)"], check=True, stdout=subprocess.PIPE)
        title = "import sys; sys.path.insert(0, %r); import config, store; print(store.Store(config.load().path('data')).film('F001')[1]['title'])" % os.path.join(b.root, "home")
        now = lambda: subprocess.run([sys.executable, "-c", title], check=True, stdout=subprocess.PIPE).stdout.decode().strip()
        code, out = b.run("restore.ps1", keys="7\n")
        self.assertEqual((code, "沒有「7」這個號碼" in out, now()), (2, True, "now"), out)
        self.assertEqual(b.run("start.ps1", "-Yes")[0], 0)
        db = os.path.join(b.dir, "second disk", "backup", "db")

        def wait(n):                                                  # 主機一開就會先把今天的備份做好，等它做完，號碼才不會跳
            for _ in range(100):
                got = sorted(f for f in os.listdir(db) if f.endswith(".db"))
                if len(got) == n:
                    return got
                time.sleep(0.2)
            self.fail("等不到第 %d 份備份：%s" % (n, got))
        wait(3)
        code, out = b.run("restore.ps1", keys="3\n")
        self.assertEqual((code, b.alive(), now()), (0, True, "20261227"), out)
        for t in ("2　12/28（一） 03:10　1 支片，2 支 take", "3　12/27（日） 03:10　1 支片，1 支 take", "救回 20261227 的備份：1 支片", "沒有刪，改名成", "開回來了"):
            self.assertIn(t, out)
        self.assertNotIn("換掉之前", out)
        first = next(f for f in wait(4) if f[15] == "-")                # 救回來之後又備份了一次：今天早一點那份要留著
        self.assertEqual(b.run("stop.ps1", "-Yes")[0], 0)
        code, out = b.run("restore.ps1", keys="2\n")
        self.assertRegex(out, r"2　\d+/\d+（.） \d\d:\d\d　1 支片，2 支 take　← 換掉之前的最後一份")
        self.assertEqual((code, "救回 %s 的備份" % first[7:-3] in out, "開回來了" in out, now()), (0, True, False, "now"), out)
        code, out = b.run("restore.ps1", "-Yes", "-Day", "20261228")
        self.assertEqual((code, b.alive(), now()), (0, False, "20261228"), out)
        shutil.rmtree(b.at("data"))                                     # 換了新硬碟，忘了先救就啟動
        code, out = b.run("start.ps1", "-Yes")
        self.assertEqual((code, "要接著以前的做，先點「救回備份」" in out), (0, True), out)
        self.assertEqual(b.run("stop.ps1", "-Yes")[0], 0)

    @unittest.skipIf(WIN, "真的 Windows 上直接點「啟動」「停止」就是在測")
    def test_start_trouble(self):
        b = self.box(real=True)
        with socket.socket() as s:                                   # 連接埠被別的程式佔住
            s.bind(("127.0.0.1", b.port))
            s.listen()
            code, out = b.run("start.ps1", "-Yes")
            self.assertEqual((code, "被別的程式佔住了" in out), (1, True), out)
        code, out = b.run("trial.ps1", "-Yes", "-Takes", "1")
        self.assertEqual((code, "先點「2 安裝工具」" in out, b.alive()), (2, True, False), out)
        with open(os.path.join(b.root, "home", "night.py"), "a", encoding="utf-8") as f:      # 程式壞掉，連紀錄都還沒開始寫
            f.write("\nimport no_such_thing\n")
        code, out = b.run("start.ps1", "-Yes")
        self.assertEqual((code, "no_such_thing" in out, "開不起來" in out), (1, True, True), out)
        os.remove(b.at("engine", "python_embeded", "pythonw.exe"))
        self.assertIn("先點「2 安裝工具」", b.run("start.ps1", "-Yes")[1])

    @unittest.skipIf(WIN, "真的 Windows 上直接點「啟動」「停止」就是在測")
    def test_stop_when_it_hangs(self):
        """不回話的也關得掉，而且只關自己開的那一個。"""
        b = self.box(real=True)
        self.addCleanup(lambda: b.alive() and b.run("stop.ps1", "-Yes"))
        self.assertEqual(b.run("start.ps1", "-Yes")[0], 0)
        pid = int(b.read("logs", "home.pid"))
        with open(os.path.join(b.root, "setup", "lib.ps1"), "a", encoding="utf-8") as f:
            f.write("\nfunction Start-Sleep { param([int]$Seconds, [int]$Milliseconds) [Threading.Thread]::Sleep(20) }\n")
        os.kill(pid, signal.SIGSTOP)
        other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        try:
            code, out = b.run("stop.ps1", "-Yes")
            self.assertEqual((code, "停了" in out, b.alive()), (0, True, False), out)
            with open(b.at("logs", "home.pid"), "w") as f:            # 編號留著，但那個號碼已經是別人的
                f.write(str(other.pid))
            self.assertIn("本來就沒有在跑", b.run("stop.ps1", "-Yes")[1])
            self.assertIsNone(other.poll())
        finally:
            other.kill()
            other.wait()

    def test_check(self):
        code, out = self.box().run("check.ps1")
        self.assertEqual(code, 0, out)
        self.assertIn("可以裝了", out)
        self.assertIn("RTX 5060 Ti，16GB", out)

    def test_check_counts_his_choice(self):
        """要多少硬碟，照你選的那幾顆算。"""
        def need(**pick):
            b = self.box()
            with open(os.path.join(b.root, "home", "config.json"), "w") as f:
                json.dump({"models": pick}, f)
            return int(re.search(r"需要約 (\d+) GB", b.run("check.ps1")[1]).group(1))
        with open(os.path.join(ROOT, "setup", "models.json"), encoding="utf-8") as f:
            t = json.load(f)
        gb = {k: sum(f["gb"] for f in t["files"] if f["set"] == k) for k in {f["set"] for f in t["files"]}}
        must = sum(gb[s["key"]] for s in t["sets"] if s["when"] == "must")
        self.assertEqual(need(), math.ceil(round(must + gb["main"] + gb["enc4"] + gb["klein4"] + gb["gemma12"], 3)) + 55)
        other = must + gb["main"] / 2 + gb["alt"] + gb["enc16"] + gb["qwen25"]
        self.assertEqual(need(encoder="enc16", rough="qwen25", still="qwen25", ref="alt", writer="someone/x:7b"), math.ceil(round(other, 3)) + 55)                 # 兩格靜圖放同一顆，只算一次
        self.assertEqual(need(encoder="enc16", still="qwen25", ref="alt", writer="someone/x:7b"), math.ceil(round(other + gb["klein4"], 3)) + 55)

    def test_check_finds_trouble(self):
        code, out = self.box(ram=32, driver="560.94", free=50).run("check.ps1")
        self.assertEqual(code, 2, out)
        for t in ("驅動 560.94 太舊", "省記憶體", "整組換成 32GB 兩條", "至少要"):
            self.assertIn(t, out)

    def test_check_no_card(self):
        self.assertIn("找不到 NVIDIA 驅動程式", self.box(gpu="").run("check.ps1")[1])

    def tool(self, key, how, name, body, **k):
        Site.files[name] = body
        return dict({"key": key, "name": key, "ver": "1", "url": "%s/%s/%s" % (self.site, how, name), "bytes": len(body), "sha256": sha(body), "place": "tools", "to": key}, **k)

    def fake_engine(self):
        # 真的引擎是 Windows 專用的，這裡放一個假的 Python：裝套件一律成功，問顯示卡就照規矩回答。
        ask = '#!/bin/sh\ncase "$*" in\n*torch*) echo "2.14.1+cu130 1 $CUDA_VISIBLE_DEVICES";;\n*unittest*) echo "OK" >&2;;\nesac\n'
        return pack({"pkg/python_embeded/python.exe": ask, "pkg/ComfyUI/main.py": "x"})

    @unittest.skipIf(WIN, "假的 Python 是給 Linux 用的")
    def test_install(self):
        b = self.box()
        os.makedirs(b.at())
        tools = [
            self.tool("one", "drop", "one.exe", blob(300000, 1), to="one.exe"),
            self.tool("engine", "ok", "engine.zip", self.fake_engine(), unpack="zip", inside="pkg", place="engine", to="", proof="ComfyUI/main.py", unpacked_gb=1),
            self.tool("two", "bad1", "two.zip", pack({"bin/two.exe": blob(90000, 2)}), unpack="zip", inside="", to="two", proof="bin/two.exe", unpacked_gb=1),
        ]
        b.write("tools.json", {"tools": tools, "python": [{"name": "cv", "ver": "1", "why": "認臉"}]})
        # 解開的假 Python 要能執行
        with open(os.path.join(b.root, "setup", "lib.ps1"), "a", encoding="utf-8") as f:
            f.write("\nfunction Get-Python { $p = Get-Place 'engine' 'python_embeded/python.exe'; chmod +x $p; $p }\n")
        code, out = b.run("install.ps1")
        self.assertEqual(code, 0, out)
        self.assertEqual(b.read("tools", "one.exe"), blob(300000, 1))
        self.assertTrue(os.path.isfile(b.at("engine", "ComfyUI", "main.py")))
        self.assertTrue(os.path.isfile(b.at("tools", "two", "bin", "two.exe")))
        self.assertIn("檢查碼對不上，重抓一次", out)
        self.assertIn("引擎認得 GPU-new", out)          # 指定的是 5060 Ti，不是排在前面的 3060
        self.assertEqual(os.listdir(b.at("tools", "_download")), [])
        with open(os.path.join(b.root, "home", "key.txt")) as f:
            key = f.read()
        self.assertRegex(key, r"^[A-Za-z0-9_-]{32}$")
        with open(os.path.join(b.root, "home", "config.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["device"]["name"], "5060 Ti")
        # 再裝一次：全部跳過，鑰匙不變
        asked = dict(Site.seen)
        code, out = b.run("install.ps1")
        self.assertEqual(code, 0, out)
        self.assertEqual(out.count("已經裝好"), 3)
        self.assertEqual(asked, Site.seen)
        with open(os.path.join(b.root, "home", "key.txt")) as f:
            self.assertEqual(f.read(), key)
        # 換版本：舊的改名留著
        new = self.tool("two", "ok", "two2.zip", pack({"bin/two.exe": b"new"}), unpack="zip", inside="", to="two", proof="bin/two.exe", unpacked_gb=1)
        b.write("tools.json", {"tools": tools[:2] + [new], "python": []})
        code, out = b.run("install.ps1")
        self.assertEqual(code, 0, out)
        self.assertEqual(b.read("tools", "two", "bin", "two.exe"), b"new")
        self.assertEqual(b.read("tools", "two.old", "bin", "two.exe"), blob(90000, 2))

    def test_install_stops_on_bad_file(self):
        b = self.box()
        b.write("tools.json", {"tools": [self.tool("evil", "bad", "evil.exe", blob(5000, 3), to="evil.exe")], "python": []})
        code, out = b.run("install.ps1")
        self.assertEqual(code, 1)
        self.assertIn("跟官方的檢查碼對不上", out)
        self.assertFalse(os.path.exists(b.at("tools", "evil.exe")))
        self.assertFalse(os.path.exists(b.at("tools", "evil.exe.part")))

    def lists(self, b, writer=False):
        """縮小的模型清單，樣子跟真的一樣。檔案都是假的，靜圖和影片那幾個有真的檔頭格式，認得出是哪一種。"""
        def model(n, *names):
            head = json.dumps({x: {"dtype": "I8", "shape": [1], "data_offsets": [0, 1]} for x in names}).encode()
            return len(head).to_bytes(8, "little") + head + blob(n, len(names[0]))
        with open(os.path.join(b.root, "setup", "lib.ps1"), "a", encoding="utf-8") as f:
            f.write("\nfunction Get-Python { '%s' }\n" % sys.executable.replace("'", "''"))
        self.a, self.k4, self.k9 = model(700000, "video.w"), model(60000, "four.w"), model(80000, "nine.w")
        Site.files.update({"diffusion_models/a.safetensors": self.a, "diffusion_models/a2.safetensors": model(50000, "video.w"), "vae/b.safetensors": blob(400000, 5), "x-q8_0.gguf": blob(100000, 6),
                           "x-q4_0.gguf": blob(100000, 7), "y-q8_0.gguf": blob(120000, 8), "c.onnx": blob(20000, 9), "k4.safetensors": self.k4, "r4.safetensors": blob(30000, 11), "k9.safetensors": self.k9,
                           "r9.safetensors": blob(40000, 12), "t.safetensors": blob(10000, 13), "sub/my k4.safetensors": model(70000, "four.w"), "video.safetensors": model(90000, "video.w"), "odd.safetensors": model(9000, "what.w")})
        Site.trees.update({"o/main": {"diffusion_models/a.safetensors": "drop", "diffusion_models/a2.safetensors": "ok", "vae/b.safetensors": "norange"}, "o/voice": {"x-q8_0.gguf": "ok", "x-q4_0.gguf": "ok", "y-q8_0.gguf": "ok"},
                           "o/still": {"k4.safetensors": "ok", "r4.safetensors": "ok", "r9.safetensors": "ok", "t.safetensors": "ok"}, "o/nine": {"k9.safetensors": "403"}, "o/gate": 403,
                           "some/mine": {"sub/my k4.safetensors": "ok", "video.safetensors": "ok", "odd.safetensors": "ok"}})
        one, pick = {"by": "x", "lic": "x", "gb": 0.1, "place": "models"}, [("main", ["fl", "ref"], "主線"), ("klein4", ["rough", "still"], "四號"), ("klein9", ["rough", "still"], "九號"), ("gemma12", ["writer"], "副導十二"), ("gemma26", ["writer"], "副導二六")]
        b.write("models.json", {
            "licenses": {"x": {"name": "x", "say": "x"}},
            "roles": [{"key": "fl", "name": "首尾幀影片", "to": "diffusion_models", "own": "file", "why": "", "looks": ['"video\\.w"']}, {"key": "ref", "name": "參考圖影片", "to": "diffusion_models", "own": "file", "why": "", "looks": ['"video\\.w"']},
                      {"key": "rough", "name": "看構圖的靜圖", "to": "diffusion_models", "own": "file", "why": ""}, {"key": "still", "name": "正式的靜圖", "to": "diffusion_models", "own": "file", "why": ""}] + ([{"key": "writer", "name": "本地副導", "own": "ollama", "why": ""}] if writer else []),
            "sets": [{"key": "base", "when": "must", "name": "共用的", "why": ""}, {"key": "voice", "when": "must", "name": "聲音", "why": ""}]
            + [{"key": k, "when": "pick", "for": at, "name": name, "why": "", **({"like": "x", "looks": ['"%s\\.w"' % ("four" if k == "klein4" else "nine")]} if "still" in at else {})} for k, at, name in pick if writer or at != ["writer"]]
            + [{"key": "turbo", "when": "later", "name": "加速", "why": ""}, {"key": "gate", "when": "later", "name": "要登入", "why": ""}],
            "files": [
                dict(one, set="base", repo="o/main", path="vae/b.safetensors", to="vae", what="轉畫面"),
                dict(one, set="base", url=self.site + "/ok/c.onnx", bytes=20000, sha256=sha(blob(20000, 9)), to="check", what="找臉"),
                dict(one, set="voice", repo="o/voice", match="*q8_0*.gguf", place="voice", to="breezy", what="聲音"),
                {**dict(one, set="main", repo="o/main", path="diffusion_models/a.safetensors", to="diffusion_models", what="首尾幀版"), "as": "fl"},
                {**dict(one, set="main", repo="o/main", path="diffusion_models/a2.safetensors", to="diffusion_models", what="參考圖版"), "as": "ref"},
                {**dict(one, set="klein4", repo="o/still", path="k4.safetensors", to="diffusion_models", what="四號模型"), "as": "model"},
                {**dict(one, set="klein4", repo="o/still", path="r4.safetensors", to="text_encoders", what="四號讀取器"), "as": "reader"},
                {**dict(one, set="klein9", repo="o/nine", path="k9.safetensors", to="diffusion_models", what="九號模型", login=True), "as": "model"},
                {**dict(one, set="klein9", repo="o/still", path="r9.safetensors", to="text_encoders", what="九號讀取器"), "as": "reader"},
                dict(one, set="turbo", repo="o/still", path="t.safetensors", to="loras", what="加速外掛"),
                dict(one, set="gate", repo="o/gate", path="d.safetensors", to="x", what="鎖住的")]
            + ([dict(one, set="gemma12", ollama="gemma4:12b", what="副導十二"), dict(one, set="gemma26", ollama="gemma4:26b", what="副導二六")] if writer else [])})

    def chosen(self, b):
        with open(os.path.join(b.root, "home", "config.json"), encoding="utf-8") as f:
            return json.load(f)["models"]

    def models_in(self, b, *at):
        return sorted(os.listdir(b.at("models", *at))) if os.path.isdir(b.at("models", *at)) else []

    def test_models(self):
        """直接按 Enter：一定要的，加上每個位子選的那一顆。沒選的不抓。"""
        b = self.box()
        self.lists(b)
        code, out = b.run("models.ps1", keys="\n")
        self.assertEqual(code, 0, out)
        self.assertIn("要的模型都在了", out)
        self.assertEqual(b.read("models", "diffusion_models", "a.safetensors"), self.a)
        self.assertEqual(b.read("models", "vae", "b.safetensors"), blob(400000, 5))
        self.assertEqual(sorted(os.listdir(b.at("voice", "breezy"))), ["x-q8_0.gguf", "y-q8_0.gguf"])
        self.assertEqual((self.models_in(b, "diffusion_models"), self.models_in(b, "text_encoders"), self.models_in(b, "loras")), (["a.safetensors", "a2.safetensors", "k4.safetensors"], ["r4.safetensors"], []))
        self.assertFalse(os.path.exists(os.path.join(b.root, "home", "config.json")))                # 沒換就不動設定檔
        code, out = b.run("models.ps1", "-Status")
        self.assertRegex(out, r"\*main +0\.1 GB　主線　已經有了")
        self.assertIn("九號　要先登入來源網頁", out)
        # 抓好的檔案被改壞一個，再執行一次會補回來
        with open(b.at("models", "vae", "b.safetensors"), "wb") as f:
            f.write(b"x")
        code, out = b.run("models.ps1", "-Yes")
        self.assertEqual(code, 0, out)
        self.assertEqual(b.read("models", "vae", "b.safetensors"), blob(400000, 5))

    def test_models_switch(self):
        """打代號：某個位子的就換成它（靜圖有兩格，會問放哪格），其他的是加抓；打錯會再問一次。要登入的講得出去哪裡登入、檔案放哪裡，放好再跑一次就核對。"""
        b = self.box()
        self.lists(b)
        code, out = b.run("models.ps1", keys="nope\nklein9, turbo\n1,2\n")
        self.assertEqual(code, 1, out)
        self.assertIn("沒有「nope」這一組", out)
        self.assertRegex(out, r"klein9 要放在哪個位子？\s+1　看構圖的靜圖\s+2　正式的靜圖")
        self.assertIn("看構圖的靜圖換成 九號", out)
        self.assertIn("正式的靜圖換成 九號", out)
        self.assertEqual(self.chosen(b), {"rough": "klein9", "still": "klein9"})
        self.assertEqual((self.models_in(b, "diffusion_models"), self.models_in(b, "text_encoders"), self.models_in(b, "loras")), (["a.safetensors", "a2.safetensors"], ["r9.safetensors"], ["t.safetensors"]))
        self.assertIn("「九號模型」要登入才能抓。用瀏覽器打開 %s/o/nine，登入、看過條款按同意，把 k9.safetensors 抓下來放進 %s" % (self.site, b.at("models", "diffusion_models")), out)
        with open(b.at("models", "diffusion_models", "k9.safetensors"), "wb") as f:
            f.write(self.k9[:-1] + b"?")
        self.assertIn("現在放著的那個不對", b.run("models.ps1", "-Yes")[1])
        with open(b.at("models", "diffusion_models", "k9.safetensors"), "wb") as f:
            f.write(self.k9)
        code, out = b.run("models.ps1", "-Yes")
        self.assertEqual((code, "九號模型　k9.safetensors　本來就有，核對過了" in out), (0, True), out)

    def test_models_of_his_own(self):
        """貼網址：看檔頭知道給誰用就直接換上去，配它的零件一起抓；兩個位子都能用就問；認不出來的靜圖模型不收。"""
        b = self.box()
        self.lists(b)
        hub = "https://huggingface.co/some/mine/blob/main/"
        code, out = b.run("models.ps1", keys=hub + "sub/my%20k4.safetensors?download=true\n2\n")
        self.assertEqual(code, 0, out)
        self.assertIn("正式的靜圖換成 my k4.safetensors", out)
        self.assertEqual(self.chosen(b), {"still": "https://huggingface.co/some/mine/resolve/main/sub/my%20k4.safetensors"})
        self.assertEqual((self.models_in(b, "diffusion_models"), self.models_in(b, "text_encoders")), (["a.safetensors", "a2.safetensors", "k4.safetensors", "my k4.safetensors"], ["r4.safetensors"]))
        code, out = b.run("models.ps1", keys=hub + "video.safetensors\n2\n")
        self.assertEqual(code, 0, out)
        self.assertRegex(out, r"要放在哪個位子？\s+1　首尾幀影片\s+2　參考圖影片")
        self.assertIn("參考圖影片換成 video.safetensors", out)
        self.assertEqual(sorted(self.chosen(b)), ["ref", "still"])
        self.assertIn("video.safetensors", self.models_in(b, "diffusion_models"))
        code, out = b.run("models.ps1", keys=hub + "odd.safetensors\n\nx.gguf\n\n")                 # 看不出是哪一種的：問了說不要，就回去再問要抓什麼
        self.assertRegex(out, r"要放在哪個位子？\s+1　首尾幀影片\s+2　參考圖影片\s")
        self.assertNotIn("的靜圖", out.split("要放在哪個位子？")[1].split("引擎讀不了")[0])
        self.assertIn("引擎讀不了 .gguf", out)
        self.assertEqual((code, "odd.safetensors" in self.models_in(b, "diffusion_models"), sorted(self.chosen(b))), (0, False, ["ref", "still"]))

    def test_models_does_not_fight_an_older_download(self):
        """上一次的下載還在背景寫同一個檔：等一下，等不到就講清楚，不要兩邊一起寫壞。"""
        b = self.box()
        self.lists(b)
        part = b.at("models", "diffusion_models", "a.safetensors.part")
        os.makedirs(os.path.dirname(part))
        with open(part, "wb") as f:
            f.write(self.a[:1000])
            f.flush()
            hold(f)
            code, out = b.run("models.ps1", "-Yes", "-Set", "main")
        self.assertEqual((code, "還在背景跑" in out, os.path.getsize(part)), (1, True, 1000), out)
        code, out = b.run("models.ps1", "-Yes", "-Set", "main")
        self.assertEqual((code, b.read("models", "diffusion_models", "a.safetensors")), (0, self.a), out)

    def test_small_tools(self):
        """幾個只有 Windows 會踩到的地方，先用同樣的情況試一次。"""
        b = self.box()
        os.makedirs(b.at("logs"))
        with open(os.path.join(b.root, "setup", "probe.ps1"), "w", encoding="utf-8-sig") as f:
            f.write("""param([string]$Log)
. "$PSScriptRoot/lib.ps1"
'mode ' + (Get-NoSelect 0x1F7) + ' ' + (Get-NoSelect 0x187)
Add-Type -Namespace Shotdesk -Name Power -MemberDefinition $Native
'calls ' + (@('SetThreadExecutionState', 'GetStdHandle', 'GetConsoleMode', 'SetConsoleMode') | Where-Object { [Shotdesk.Power].GetMethod($_) }).Count
'tail ' + ((Get-Tail $Log 2) -join '|')
try { [void](Get-Place 'voice' '*q8*.gguf'); 'star ok' } catch { 'star no' }
""")
        log = b.at("logs", "home.log")
        with open(log, "w", encoding="utf-8") as f:
            f.write("一\n\n二\n三\n")
            f.flush()
            code, out = b.run("probe.ps1", "-Log", log)                # 主機還開著它在寫也要讀得到。真的 Windows 上才測得出來
        self.assertEqual([x.strip() for x in out.strip().splitlines()], ["mode %d %d" % (0x1B7, 0x187), "calls 4", "tail 二|三", "star no"], out)

    def test_models_keeps_going(self):
        b = self.box()
        self.lists(b)
        code, out = b.run("models.ps1", "-Set", "gate,voice")            # 指定了就只抓這幾組，不問
        self.assertEqual(code, 1, out)
        self.assertIn("要先登入", out)
        self.assertEqual((len(os.listdir(b.at("voice", "breezy"))), self.models_in(b)), (2, []))
        self.assertIn("沒有「nope」這一組", b.run("models.ps1", "-Yes", "-Set", "nope")[1])

    def test_models_waits_its_turn(self):
        """對方說抓太快：等一下就好，次數比「斷線」多也不放棄。一直不理人才停，而且要講對原因，不能叫他檢查網路。"""
        b = self.box()
        self.lists(b)
        ask, get = "/api/models/o/voice/tree/main", "/o/voice/resolve/main/y-q8_0.gguf"
        Site.busy.update({ask: 5, get: 7})
        self.addCleanup(Site.busy.clear)
        code, out = b.run("models.ps1", "-Set", "voice")
        self.assertEqual(code, 0, out)
        self.assertEqual((sorted(os.listdir(b.at("voice", "breezy"))), Site.busy), (["x-q8_0.gguf", "y-q8_0.gguf"], {ask: 0, get: 0}))
        self.assertIn("127.0.0.1 說抓太快了，等一分鐘再繼續", out)
        os.remove(b.at("voice", "breezy", "y-q8_0.gguf"))
        for at in (ask, get):
            Site.busy.update({ask: 0, get: 0, at: 99})
            code, out = b.run("models.ps1", "-Set", "voice")
            self.assertEqual(code, 1, out)
            self.assertIn("127.0.0.1 一直說抓太快。過半小時再執行一次", out)
            self.assertNotIn("檢查網路", out)

    @unittest.skipIf(WIN, "假的 Python 是給 Linux 用的")
    def test_models_with_addon(self):
        b = self.box()
        self.lists(b)
        Site.files["Some-Node/archive/abc123.zip"] = pack({"Some-Node-abc123/__init__.py": "x"})
        b.write("tools.json", {"tools": [], "python": [], "nodes": [{"set": "voice", "name": "SomeNode", "repo": "drop/Some-Node", "commit": "abc123", "pip": ["gg==1"]},
                                                                      {"set": "voice", "name": "Plain", "repo": "drop/Plain", "commit": "def456", "pip": []}]})
        Site.files["Plain/archive/def456.zip"] = pack({"Plain-def456/__init__.py": "y"})
        with open(os.path.join(b.root, "setup", "lib.ps1"), "a", encoding="utf-8") as f:
            f.write("\nfunction Get-Python { Get-Place 'engine' 'python.exe' }\n")
        code, out = b.run("models.ps1", "-Yes", "-Set", "voice")
        self.assertEqual((code, "先點「2 安裝工具」" in out), (1, True), out)
        os.makedirs(b.at("engine"))
        with open(b.at("engine", "python.exe"), "w") as f:
            f.write('#!/bin/sh\ncase "$*" in\n*pip*) echo "$*" >> "%s";;\n*) exec "%s" "$@";;\nesac\n' % (b.at("pip.txt"), sys.executable))
        os.chmod(b.at("engine", "python.exe"), 0o755)
        code, out = b.run("models.ps1", "-Yes", "-Set", "voice")
        self.assertEqual(code, 0, out)
        self.assertEqual(b.read("work", "custom_nodes", "SomeNode", "__init__.py"), b"x")
        self.assertEqual(b.read("work", "custom_nodes", "Plain", "installed-version.txt"), b"def456")     # 主機看有沒有這個檔，決定能不能用
        self.assertEqual([b"gg==1" in x for x in b.read("pip.txt").splitlines()], [True])                  # 不用另外裝東西的外掛，就不要去叫 pip
        self.assertIn("已經裝好", b.run("models.ps1", "-Yes", "-Set", "voice")[1])

    def test_models_needs_room(self):
        b = self.box(free=5)
        self.lists(b)
        code, out = b.run("models.ps1", "-Yes")
        self.assertEqual(code, 1, out)
        self.assertIn("硬碟不夠", out)
        self.assertFalse(os.path.exists(b.at("models")))

    @unittest.skipIf(WIN, "假的 Ollama 是給 Linux 用的")
    def test_writer(self):
        b = self.box()
        self.lists(b, writer=True)
        os.makedirs(b.at("tools", "ollama"))
        with open(b.at("tools", "ollama", "ollama.exe"), "w") as f:
            f.write(FAKE_OLLAMA)
        os.chmod(b.at("tools", "ollama", "ollama.exe"), 0o755)
        code, out = b.run("models.ps1", "-Yes", "-Set", "gemma12")
        self.assertEqual(code, 0, out)
        self.assertEqual(b.read("models", "ollama", "got.txt"), b"gemma4:12b")
        self.assertIn("副導十二，已經有了", b.run("models.ps1", "-Yes", "-Set", "gemma12")[1])
        with open(b.at("logs", "download.json"), encoding="utf-8") as f:                    # 網頁看得到進度
            self.assertEqual(json.load(f)["name"], "gemma4:12b")
        code, out = b.run("models.ps1", keys="ollama run someone/other-one:7b\n")              # 清單上沒有的：貼 Ollama 網站上那一行就好
        self.assertEqual((code, self.chosen(b), b.read("models", "ollama", "got.txt")), (0, {"writer": "someone/other-one:7b"}, b"someone/other-one:7b"), out)

    def test_files_are_windows_ready(self):
        sys.path.insert(0, os.path.join(ROOT, "tests"))
        import winfiles
        self.assertEqual(winfiles.problems(), [])


if __name__ == "__main__":
    unittest.main()

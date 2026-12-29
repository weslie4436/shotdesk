# -*- coding: utf-8 -*-
"""安裝和下載腳本的測試。用一個會斷線、會給壞檔的假網站，確認真的抓得回來。

在 Windows 用內建的 PowerShell 5.1 跑，在別的系統用 pwsh 跑（PWSH 可以指定路徑）。
不會連外網，也不會動到真正的資料夾。
"""
import hashlib
import http.server
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import zipfile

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


class Site(http.server.BaseHTTPRequestHandler):
    """/<怎麼搗蛋>/<檔名>。drop 前兩次傳一半就斷；bad1 第一次給壞的；bad 永遠壞；norange 不給接續。"""
    files, seen, trees = {}, {}, {}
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
        if path.startswith("/api/models/"):
            repo, folder = re.match(r"/api/models/([^/]+/[^/]+)/tree/main/?(.*)", path).groups()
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
        m = re.match(r"/([^/]+/[^/]+)/resolve/main/(.+)", path)
        if m:
            how = self.trees[m.group(1)][m.group(2)]
            return self.say(302, b"", [("Location", "/%s/%s" % (how, m.group(2)))])
        how, name = path[1:].split("/", 1)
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
import http.server, json, os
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
        if H.n > 1:
            open(os.path.join(store, "got.txt"), "w").write(name); self.wfile.write(b'{"status":"success"}\\n')
        else: self.wfile.write(b'{"error":"connection reset"}\\n')
http.server.ThreadingHTTPServer((host, int(port)), H).serve_forever()
""" % sys.executable

# 只在測試用的複本裡，換掉要看真電腦的部分
HOOK = """
$RetryWait = 0.05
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

    def __init__(self, site, ram=64, driver="581.42", free=900, gpu=None):
        self.dir = tempfile.mkdtemp(prefix="shotdesk 測試 ")
        self.site, self.root = site, os.path.join(self.dir, "tool")
        self.home = os.path.join(self.dir, "shotdesk-home")
        for d in ("setup", "home", "app"):
            shutil.copytree(os.path.join(ROOT, d), os.path.join(self.root, d), ignore=shutil.ignore_patterns("config.json", "key.txt", "__pycache__"))
        with open(os.path.join(self.root, "setup", "lib.ps1"), "a", encoding="utf-8") as f:
            f.write(HOOK % {"site": site, "ram": ram, "gpu": GPU % driver if gpu is None else gpu, "free": free})

    def write(self, name, data):
        with open(os.path.join(self.root, "setup", name), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)

    def run(self, name, *args, keys=""):
        p = subprocess.run([SHELL, "-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", os.path.join(self.root, "setup", name), *args],
                           input=keys.encode(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=100)
        return p.returncode, p.stdout.decode("utf-8", "replace")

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

    def test_check(self):
        code, out = self.box().run("check.ps1")
        self.assertEqual(code, 0, out)
        self.assertIn("可以裝了", out)
        self.assertIn("RTX 5060 Ti，16GB", out)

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

    def lists(self, b):
        Site.files.update({"diffusion_models/a.safetensors": blob(700000, 4), "vae/b.safetensors": blob(400000, 5), "x-q8_0.gguf": blob(100000, 6),
                           "x-q4_0.gguf": blob(100000, 7), "y-q8_0.gguf": blob(120000, 8), "c.onnx": blob(20000, 9)})
        Site.trees.update({"o/main": {"diffusion_models/a.safetensors": "drop", "vae/b.safetensors": "norange"},
                           "o/voice": {"x-q8_0.gguf": "ok", "x-q4_0.gguf": "ok", "y-q8_0.gguf": "ok"}, "o/gate": 403})
        one = {"by": "x", "lic": "x", "gb": 0.1}
        b.write("models.json", {
            "sets": [{"key": "main", "when": "must", "name": "主線", "why": ""}, {"key": "voice", "when": "must", "name": "聲音", "why": ""},
                     {"key": "writer", "when": "later", "name": "副導", "why": ""}, {"key": "gate", "when": "later", "name": "要登入", "why": ""}],
            "files": [
                dict(one, set="main", repo="o/main", path="diffusion_models/a.safetensors", place="models", to="diffusion_models", what="主模型"),
                dict(one, set="main", repo="o/main", path="vae/b.safetensors", place="models", to="vae", what="轉畫面"),
                dict(one, set="main", url=self.site + "/ok/c.onnx", bytes=20000, sha256=sha(blob(20000, 9)), place="models", to="check", what="找臉"),
                dict(one, set="voice", repo="o/voice", match="*q8_0*.gguf", place="voice", to="breezy", what="聲音"),
                dict(one, set="gate", repo="o/gate", path="d.safetensors", place="models", to="x", what="鎖住的"),
                dict(one, set="writer", ollama="gemma4:12b", what="副導")]})

    def test_models(self):
        b = self.box()
        self.lists(b)
        code, out = b.run("models.ps1", keys="\n")
        self.assertEqual(code, 0, out)
        self.assertIn("要的模型都在了", out)
        self.assertEqual(b.read("models", "diffusion_models", "a.safetensors"), blob(700000, 4))
        self.assertEqual(b.read("models", "vae", "b.safetensors"), blob(400000, 5))
        self.assertEqual(sorted(os.listdir(b.at("voice", "breezy"))), ["x-q8_0.gguf", "y-q8_0.gguf"])
        code, out = b.run("models.ps1", "-Status")
        self.assertIn("已經有了", out)
        # 抓好的檔案被改壞一個，再執行一次會補回來
        with open(b.at("models", "vae", "b.safetensors"), "wb") as f:
            f.write(b"x")
        code, out = b.run("models.ps1", "-Yes")
        self.assertEqual(code, 0, out)
        self.assertEqual(b.read("models", "vae", "b.safetensors"), blob(400000, 5))

    def test_models_keeps_going(self):
        b = self.box()
        self.lists(b)
        code, out = b.run("models.ps1", "-Set", "gate,voice")
        self.assertEqual(code, 1, out)
        self.assertIn("要先登入", out)
        self.assertEqual(len(os.listdir(b.at("voice", "breezy"))), 2)
        self.assertIn("沒有「nope」這一組", b.run("models.ps1", "-Yes", "-Set", "nope")[1])

    @unittest.skipIf(WIN, "假的 Python 是給 Linux 用的")
    def test_models_with_addon(self):
        b = self.box()
        self.lists(b)
        Site.files["Some-Node/archive/abc123.zip"] = pack({"Some-Node-abc123/__init__.py": "x"})
        b.write("tools.json", {"tools": [], "python": [], "nodes": [{"set": "voice", "name": "SomeNode", "repo": "drop/Some-Node", "commit": "abc123", "pip": ["gg==1"]}]})
        with open(os.path.join(b.root, "setup", "lib.ps1"), "a", encoding="utf-8") as f:
            f.write("\nfunction Get-Python { Get-Place 'engine' 'python.exe' }\n")
        code, out = b.run("models.ps1", "-Yes", "-Set", "voice")
        self.assertEqual(code, 1, out)
        self.assertIn("先執行「2 安裝工具」", out)
        os.makedirs(b.at("engine"))
        with open(b.at("engine", "python.exe"), "w") as f:
            f.write('#!/bin/sh\necho "$*" >> "%s"\n' % b.at("pip.txt"))
        os.chmod(b.at("engine", "python.exe"), 0o755)
        code, out = b.run("models.ps1", "-Yes", "-Set", "voice")
        self.assertEqual(code, 0, out)
        self.assertEqual(b.read("work", "custom_nodes", "SomeNode", "__init__.py"), b"x")
        self.assertIn(b"gg==1", b.read("pip.txt"))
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
        self.lists(b)
        os.makedirs(b.at("tools", "ollama"))
        with open(b.at("tools", "ollama", "ollama.exe"), "w") as f:
            f.write(FAKE_OLLAMA)
        os.chmod(b.at("tools", "ollama", "ollama.exe"), 0o755)
        code, out = b.run("models.ps1", "-Yes", "-Set", "writer")
        self.assertEqual(code, 0, out)
        self.assertEqual(b.read("models", "ollama", "got.txt"), b"gemma4:12b")
        self.assertIn("已經有了", b.run("models.ps1", "-Yes", "-Set", "writer")[1])

    def test_files_are_windows_ready(self):
        sys.path.insert(0, os.path.join(ROOT, "tests"))
        import winfiles
        self.assertEqual(winfiles.problems(), [])


if __name__ == "__main__":
    unittest.main()

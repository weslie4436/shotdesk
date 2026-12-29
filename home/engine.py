# -*- coding: utf-8 -*-
"""影片引擎（ComfyUI），藏在背景。你不會看到它的畫面，也不用碰它。

記憶體三段，自動往下換，換過會記住：
  0  正常          64GB 用這個
  1  省記憶體      32GB 用這個：不鎖住記憶體、顯示卡多留一點空間
  2  更省          載入大檔會當掉時用：連檔案對應也關掉
"""
import base64
import json
import os
import re
import socket
import struct
import time
import urllib.error
import uuid

import machine
import proc

LEVEL = [[], ["--disable-pinned-memory", "--reserve-vram", "1.5"], ["--disable-pinned-memory", "--disable-mmap", "--reserve-vram", "1.5"]]


class Refused(Exception):
    """引擎不收這張工作單，或做到一半說不行。重跑也沒用，要改內容。"""


class Engine:
    def __init__(self, cfg, store=None):
        self.cfg, self.store = cfg, store
        self.port = cfg["engine"]["port"]
        self.url = "http://127.0.0.1:%d" % self.port
        self.me = uuid.uuid4().hex
        self.work = cfg.path("work")
        self.server = None

    def level(self):
        """用哪一段記憶體設定。以前當過機就記得往下換。"""
        want = {"normal": 0, "low": 1, "lowest": 2}.get(self.cfg["memory"])
        if want is None:
            want = 0 if machine.ram_gb() > 48 else 1
        return max(want, self.store.get("memory_level", 0) if self.store else 0)

    def command(self):
        py = self.cfg.path("engine", "python_embeded", "python.exe" if proc.WIN else "python")
        return [py, "-s", self.cfg.path("engine", "ComfyUI", "main.py"), "--port", self.port, "--base-directory", self.work,
                "--models-directory", self.cfg.path("models"), "--disable-auto-launch", "--disable-metadata", "--offline"] + LEVEL[self.level()] + list(self.cfg["engine"].get("extra") or [])

    def start(self):
        if self.server and self.server.alive():
            return
        for d in ("input", "output", "temp", "user", "custom_nodes"):
            os.makedirs(os.path.join(self.work, d), exist_ok=True)
        os.makedirs(self.cfg.path("models"), exist_ok=True)
        # 上次當機可能留了一半的東西。這裡只放半成品，做好的都搬走了
        for d in ("input", "output", "temp"):
            for f in os.scandir(os.path.join(self.work, d)):
                if f.is_file():
                    proc.wipe(f.path)
        self.server = proc.Server("影片引擎", self.command(), self.cfg.path("logs", "engine.log"), ready=lambda: proc.call(self.url + "/system_stats", wait=5),
                                  env={**machine.gpu_env(self.cfg["device"]["name"]), "PYTHONUTF8": "1"}, wait=300)
        self.server.start()

    def stop(self):
        if self.server:
            self.server.stop()

    def alive(self):
        return bool(self.server and self.server.alive())

    def rest(self):
        """把模型從顯示卡和記憶體拿掉，讓別的程式用。"""
        if self.alive():
            proc.call(self.url + "/free", {"unload_models": True, "free_memory": True})

    def step_down(self):
        """當機了：記憶體設定往下換一段。已經是最省的就回 False。"""
        n = self.level()
        if n >= 2 or not self.store:
            return False
        self.store.set("memory_level", n + 1)
        return True

    def put(self, path, name):
        """素材放進引擎的資料夾，回傳它認得的檔名。"""
        to = os.path.join(self.work, "input", name)
        if os.path.abspath(path) != os.path.abspath(to):
            with open(path, "rb") as a, open(to, "wb") as b:
                b.write(a.read())
        return name

    def run(self, graph, on=None, stall=1500):
        """送一張工作單，等它做完。回傳做出來的檔案路徑。on(進度 0～1) 會一直被叫。stall 秒沒有動靜就當它卡死。"""
        self.start()
        try:
            return self.work_on(graph, on, stall)
        except OSError as e:                           # 連不上、講到一半斷掉，都當作引擎死了
            raise proc.Dead("影片引擎沒有回應：%s %s" % (e, self.server.tail(3))) from None

    def work_on(self, graph, on, stall):
        ws = Listener(self.port, self.me)
        try:
            try:
                r = proc.call(self.url + "/prompt", {"prompt": graph, "client_id": self.me}, wait=60)
            except urllib.error.HTTPError as e:
                raise Refused(why(e.read().decode("utf-8", "replace"))) from None
            pid, last, steps = r["prompt_id"], time.time(), [n for n, x in graph.items() if x["class_type"].startswith("SamplerCustom")]
            while True:
                try:
                    m = ws.get(2)
                except OSError:                        # 連線斷了：引擎死了就往上報，沒死就重連
                    if not self.alive():
                        raise proc.Dead("影片引擎跑到一半不見了：" + self.server.tail(3)) from None
                    ws = Listener(self.port, self.me)
                    m = None
                if m:
                    last, d = time.time(), m.get("data") or {}
                    if m.get("type") == "progress" and on and d.get("max") and str(d.get("node")) in steps:
                        on(d["value"] / d["max"])
                    if m.get("type") == "execution_error" and d.get("prompt_id") == pid:
                        self.oops(d)
                done = proc.call(self.url + "/history/" + pid, wait=30).get(pid) if not m or m.get("type") in ("execution_success", "executing", "execution_error") else None
                if done and (done.get("status") or {}).get("completed"):
                    return self.files(done)
                if done and (done.get("status") or {}).get("status_str") == "error":
                    for k, d in (done["status"].get("messages") or []):
                        if k == "execution_error":
                            self.oops(d)
                    raise Refused("引擎說做不出來，但沒說原因")
                if not self.alive():
                    raise proc.Dead("影片引擎跑到一半不見了：" + self.server.tail(3))
                if time.time() - last > stall:
                    self.stop()
                    raise proc.Dead("影片引擎 %d 分鐘沒有動靜，先關掉重來" % (stall // 60))
        finally:
            ws.close()

    def oops(self, d):
        text = "%s：%s" % (d.get("node_type", ""), str(d.get("exception_message", "")).strip().splitlines()[0] if d.get("exception_message") else "")
        # 記憶體不夠是機器的問題，不是內容的問題，換省記憶體設定再試。顯示卡不夠、主記憶體不夠、Windows 的分頁檔不夠，講法都不一樣
        if re.search(r"OutOfMemory|MemoryError|out of memory|not enough memory|allocation failed|error 1455\b", "%s %s" % (d.get("exception_type"), d.get("exception_message")), re.I):
            raise proc.Dead("記憶體不夠：" + text)
        raise Refused(text)

    def files(self, done):
        out = []
        for node in (done.get("outputs") or {}).values():
            for rows in node.values():
                for f in rows if isinstance(rows, list) else []:
                    if isinstance(f, dict) and f.get("filename") and f.get("type") == "output":      # 引擎也會列出你給它的素材，那些不算
                        out.append(os.path.join(self.work, "output", f.get("subfolder") or "", f["filename"]))
        return sorted(out)


def why(text):
    """引擎退件時講的話很長，挑出有用的那句。"""
    try:
        d = json.loads(text)
        rows = [d.get("error", {}).get("message", "")]
        for n in (d.get("node_errors") or {}).values():
            rows += ["%s：%s %s" % (n.get("class_type"), e.get("message"), e.get("details", "")) for e in n.get("errors", [])]
        return "；".join(r for r in rows if r)[:600]
    except ValueError:
        return text[:300]


class Listener:
    """聽引擎報進度。只收文字訊息，標準的 WebSocket，不用多裝套件。"""

    def __init__(self, port, me):
        self.s = socket.create_connection(("127.0.0.1", port), 10)
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall(("GET /ws?clientId=%s HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                        "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n" % (me, port, key)).encode())
        self.buf = b""
        while b"\r\n\r\n" not in self.buf:
            self.more()
        head, self.buf = self.buf.split(b"\r\n\r\n", 1)
        if b" 101 " not in head.split(b"\r\n")[0]:
            raise OSError("引擎不給聽進度")
        self.part = b""

    def more(self):
        b = self.s.recv(65536)
        if not b:
            raise OSError("斷線")
        self.buf += b

    def need(self, n):
        while len(self.buf) < n:
            self.more()

    def get(self, wait):
        """等一則訊息，最多等 wait 秒，沒有就回 None。"""
        end = time.time() + wait
        while time.time() < end:
            self.s.settimeout(max(0.05, end - time.time()))
            try:
                self.need(2)
                op, n, at = self.buf[0], self.buf[1] & 127, 2
                if n > 125:
                    size = 2 if n == 126 else 8
                    self.need(at + size)
                    n, at = struct.unpack(">H" if size == 2 else ">Q", self.buf[at:at + size])[0], at + size
                self.need(at + n)
            except socket.timeout:
                return None
            body, self.buf = self.buf[at:at + n], self.buf[at + n:]
            kind = op & 15
            if kind == 8:
                raise OSError("引擎關掉連線")
            if kind == 9:                                # 對方問在不在，要回話
                mask = os.urandom(4)
                self.s.sendall(bytes([0x8A, 0x80 | len(body)]) + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(body)))
                continue
            if kind == 1 or (kind == 0 and self.part):
                self.part += body
                if op & 128:
                    text, self.part = self.part, b""
                    try:
                        return json.loads(text.decode("utf-8"))
                    except ValueError:
                        continue
        return None

    def close(self):
        try:
            self.s.close()
        except OSError:
            pass

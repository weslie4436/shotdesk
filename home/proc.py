# -*- coding: utf-8 -*-
"""在背景開關別的程式：不開視窗、不搶焦點、比較低的優先權，而且只關自己開的。"""
import json
import os
import subprocess
import threading
import time
import urllib.error
import urllib.request

WIN = os.name == "nt"
HIDE = 0x08000000 | 0x00004000 if WIN else 0        # 不開視窗＋比平常低一級的優先權


class Dead(Exception):
    """背景程式沒開起來，或跑到一半不見了。"""


def wipe(path):
    """刪暫存檔。Windows 上防毒或檔案總管正開著就刪不掉，那就留著，不能為了這個讓拍好的片算失敗。"""
    try:
        os.remove(path)
    except OSError:
        pass


def swap(a, b, tries=8):
    """把 a 改名成 b（b 有舊的就換掉），檔案、資料夾都可以。正被打開（手機在播、防毒在掃）會換不動，等一下再試；一直不行就丟 OSError，原本的不動。"""
    for k in range(tries):
        try:
            return os.replace(a, b)
        except PermissionError:
            if k == tries - 1:
                raise
            time.sleep(0.4)


def call(url, body=None, wait=30, method=None, head=None, raw=False):
    """跟本機的程式講話。body 是字典就送 JSON，是 bytes 就照原樣送。"""
    h = dict(head or {})
    if body is not None and not isinstance(body, (bytes, bytearray)):
        body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        h.setdefault("Content-Type", "application/json")
    q = urllib.request.Request(url, body, h, method=method)
    # 本機的連線不要經過代理伺服器
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(q, timeout=wait) as r:
        b = r.read()
    return b if raw else (json.loads(b.decode("utf-8")) if b.strip() else {})


def run(cmd, wait=600, cwd=None, env=None):
    """跑完才回來。回傳 (代碼, 印出來的字)。"""
    p = subprocess.run([str(c) for c in cmd], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       cwd=cwd, env=env, timeout=wait, creationflags=HIDE)
    return p.returncode, p.stdout.decode("utf-8", "replace")


class _Job:
    """Windows 的「工作群組」：主程式不管怎麼死，它開的背景程式都會一起收掉，不會留一顆模型佔著顯示卡。"""
    handle = None

    @classmethod
    def add(cls, p):
        if not WIN:
            return
        import ctypes
        from ctypes import wintypes as w
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateJobObjectW.restype = w.HANDLE
        k.CreateJobObjectW.argtypes = [w.LPVOID, w.LPCWSTR]
        k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, w.LPVOID, w.DWORD]
        k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
        if cls.handle is None:
            class Basic(ctypes.Structure):
                _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("flags", w.DWORD), ("c", ctypes.c_size_t), ("d", ctypes.c_size_t),
                            ("e", w.DWORD), ("f", ctypes.c_size_t), ("g", w.DWORD), ("h", w.DWORD)]

            class Limit(ctypes.Structure):
                _fields_ = [("basic", Basic), ("io", ctypes.c_uint64 * 6), ("m", ctypes.c_size_t * 4)]
            cls.handle = k.CreateJobObjectW(None, None)
            x = Limit()
            x.basic.flags = 0x2000                    # 主程式結束，群組裡的全部結束
            k.SetInformationJobObject(cls.handle, 9, ctypes.byref(x), ctypes.sizeof(x))
        k.AssignProcessToJobObject(cls.handle, w.HANDLE(int(p._handle)))


class Server:
    """一個會佔著連接埠的背景程式（影片引擎、聲音引擎、本地副導、對外通道）。"""

    def __init__(self, name, cmd, log, ready=None, cwd=None, env=None, wait=180):
        self.name, self.cmd, self.log, self.ready, self.cwd, self.env, self.wait = name, [str(c) for c in cmd], log, ready, cwd, env, wait
        self.p, self.lock = None, threading.RLock()

    def alive(self):
        return self.p is not None and self.p.poll() is None

    def start(self):
        with self.lock:
            if self.alive():
                return
            if not os.path.isfile(self.cmd[0]):
                raise Dead("%s還沒安裝（找不到 %s）" % (self.name, self.cmd[0]))
            try:
                os.makedirs(os.path.dirname(self.log), exist_ok=True)
                if os.path.isfile(self.log):              # 上一次的紀錄留一份，出事才查得到
                    swap(self.log, self.log + ".old")
                with open(self.log, "wb") as out:
                    self.p = subprocess.Popen(self.cmd, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, cwd=self.cwd,
                                              env={**os.environ, **(self.env or {})}, creationflags=HIDE)
            except OSError as e:                          # 防毒擋下來、紀錄檔被鎖住
                raise Dead("%s開不起來：%s" % (self.name, e)) from None
            _Job.add(self.p)
            end = time.time() + self.wait
            while self.ready:
                if not self.alive():
                    raise Dead("%s開不起來：%s" % (self.name, self.tail(3)))
                try:
                    if self.ready():
                        break
                except (OSError, ValueError, urllib.error.URLError):
                    pass
                if time.time() > end:
                    self.stop()
                    raise Dead("%s等了 %d 秒還沒準備好" % (self.name, self.wait))
                time.sleep(0.3)

    def stop(self):
        with self.lock:
            if self.alive():
                self.p.terminate()
                try:
                    self.p.wait(15)
                except subprocess.TimeoutExpired:
                    self.p.kill()
                    self.p.wait(15)
            self.p = None

    def tail(self, n=20):
        try:
            with open(self.log, "rb") as f:
                f.seek(max(0, os.path.getsize(self.log) - 8000))
                rows = [x.strip() for x in f.read().decode("utf-8", "replace").splitlines() if x.strip()]
            return " / ".join(rows[-n:])
        except OSError:
            return ""

# -*- coding: utf-8 -*-
"""主機程式的入口。平常由「啟動」那個檔在背景開，看不到視窗。

  python main.py              開起來，一直跑
  python main.py --selftest   只檢查東西齊不齊，印出結果就結束
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import json                      # noqa: E402
import secrets                   # noqa: E402
import threading                 # noqa: E402
import time                      # noqa: E402

import backup                    # noqa: E402
import config                    # noqa: E402
import core                      # noqa: E402
import engine                    # noqa: E402
import machine                   # noqa: E402
import night                     # noqa: E402
import proc                      # noqa: E402
import server                    # noqa: E402
import tunnel                    # noqa: E402
import voice                     # noqa: E402
import writer                    # noqa: E402
from check import Checker        # noqa: E402
from store import Store          # noqa: E402

KEY = os.path.join(core.ROOT, "home", "key.txt")


def key():
    """鑰匙只放在這台電腦，不會上 GitHub。沒有就產生一把。"""
    try:
        with open(KEY, encoding="utf-8-sig") as f:
            k = f.read().strip()
        if len(k) >= 8:
            return k
    except OSError:
        pass
    k = secrets.token_urlsafe(24)
    with open(KEY, "w", encoding="utf-8") as f:
        f.write(k)
    return k


def log_to(path):
    """背景程式沒有視窗，印出來的字全部進紀錄檔。上一次的留一份。"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.isfile(path):
        os.replace(path, path + ".old")
    f = open(path, "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = f


def selftest(cfg):
    """東西齊不齊。回傳 [(名稱, 好不好, 一句話)]。"""
    exe = ".exe" if proc.WIN else ""
    rows = []

    def has(name, *path):
        p = cfg.path(*path)
        rows.append((name, os.path.isfile(p), "" if os.path.isfile(p) else "找不到 " + p))
    has("影片引擎", "engine", "ComfyUI", "main.py")
    has("引擎的 Python", "engine", "python_embeded", "python" + exe)
    has("影音剪接", "tools", "ffmpeg", "bin", "ffmpeg" + exe)
    has("台灣腔聲音", "tools", "codec", "bin", "tts-server" + exe)
    has("表演聲音", "tools", "acting", "breeze-server" + exe)
    has("本地副導", "tools", "ollama", "ollama" + exe)
    has("對外通道", "tools", "cloudflared" + exe)
    g = machine.pick(cfg["device"]["name"])
    rows.append(("顯示卡", bool(g), "%s，%.0f GB" % (g["name"], g["total"]) if g else "找不到名字有「%s」的顯示卡" % cfg["device"]["name"]))
    rows.append(("記憶體", machine.ram_gb() > 28, "%.0f GB" % machine.ram_gb()))
    return rows


def main(parts=None):
    """parts 是排演用的替身（假引擎、假配音、排演用的鑰匙），平常不用給。"""
    parts, cfg = parts or {}, config.load()
    if "--selftest" in sys.argv:
        rows = selftest(cfg)
        print(json.dumps([{"name": n, "ok": ok, "say": say} for n, ok, say in rows], ensure_ascii=False))
        return 0 if all(ok for _, ok, _ in rows) else 1
    log_to(cfg.path("logs", "home.log"))
    print(time.strftime("%Y-%m-%d %H:%M:%S"), "開始")
    store, over = Store(cfg.path("data")), threading.Event()
    check = Checker(cfg, store)
    crew = night.Night(cfg, store, *(parts.get(k, make)(cfg, store) for k, make in (("engine", engine.Engine), ("voices", voice.Voices), ("writer", writer.Writer))),
                       check, lambda: backup.run(cfg, store, over.is_set)[2], parts.get("sense"))
    try:
        web = server.Server(server.App(cfg, store, parts.get("key") or key(), crew, over.set))
    except OSError as e:                               # 已經開著一個了，或連接埠被別的程式佔走
        print("開不起來：%s" % e)
        return 2
    pid = cfg.path("logs", "home.pid")
    with open(pid, "w", encoding="ascii") as f:
        f.write(str(os.getpid()))
    threading.Thread(target=web.serve_forever, daemon=True, name="web").start()
    gate = tunnel.Tunnel(cfg)
    crew.gate = gate
    if cfg["server"].get("tunnel", True):
        gate.start()
    check.start()
    crew.start()
    print("好了，http://%s:%d" % (cfg["server"]["host"], cfg["server"]["port"]))
    try:
        while not over.wait(1):
            pass
    except KeyboardInterrupt:
        pass
    print(time.strftime("%Y-%m-%d %H:%M:%S"), "收工")
    web.shutdown()
    crew.stop()
    gate.stop()
    check.stop()
    crew.thread.join(40)                               # 等它把背景的引擎都關好
    crew.rest()
    os.remove(pid)
    return 0


if __name__ == "__main__":
    sys.exit(main())

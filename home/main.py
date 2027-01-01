# -*- coding: utf-8 -*-
"""主機程式的入口。平常由「啟動」那個檔在背景開，看不到視窗。

  python main.py              開起來，一直跑
  python main.py --selftest   只檢查東西齊不齊，印出結果就結束
  python main.py --trial 3    試跑：真的唸一句、出一張圖、拍 3 支，量速度和記憶體（見 trial.py）
  python main.py --exam 4     對照組：每顆抓好的靜圖模型都考同一組題目，每題 4 張，分數放在同一頁（見 exam.py）
  python main.py --watch 影片檔 --from 12 --to 18 --want "要學它什麼" --name 打架那段    給副導看一段影片，寫成參考卡（見 watch.py）
  python main.py --backup     現在就備份一次。要動資料之前先跑，主機開著也可以
  python main.py --backups    有哪幾天的備份
  python main.py --restore    從備份救回來，用最近的一份。要指定哪一份就再加 20261229（--backups 印出來的 day）。主機要先停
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
import exam                      # noqa: E402
import models                    # noqa: E402
import night                     # noqa: E402
import parts as kit              # noqa: E402
import post                      # noqa: E402
import proc                      # noqa: E402
import server                    # noqa: E402
import trial                     # noqa: E402
import tunnel                    # noqa: E402
import voice                     # noqa: E402
import watch                     # noqa: E402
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
    try:
        if os.path.isfile(path):
            os.replace(path, path + ".old")
    except OSError:
        pass                                          # 你正開著看就接著寫，不要因為這個開不起來
    f = open(path, "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = f


def main(parts=None):
    """parts 是排演用的替身（假引擎、假配音、排演用的鑰匙），平常不用給。"""
    parts, cfg = parts or {}, config.load()
    if "--selftest" in sys.argv:
        rows = kit.report(cfg)
        print(json.dumps([{"name": n, "ok": ok, "say": say, "kind": kind} for n, ok, say, kind in rows], ensure_ascii=False))
        return 0 if all(r[1] for r in rows) else 1
    if "--backup" in sys.argv:
        ok, say = backup.run(cfg, Store(cfg.path("data")))
        print(say)
        return 0 if ok else 1
    if "--backups" in sys.argv:
        print(json.dumps(backup.tell(cfg), ensure_ascii=False))
        return 0
    if "--restore" in sys.argv:
        ok, say = backup.back(cfg, "".join(sys.argv[sys.argv.index("--restore") + 1:][:1]))
        print(say)
        return 0 if ok else 1
    make = [parts.get(k, cls) for k, cls in (("engine", engine.Engine), ("voices", voice.Voices), ("writer", writer.Writer))]
    if "--trial" in sys.argv:
        more = sys.argv[sys.argv.index("--trial") + 1:]
        return trial.main(cfg, make, int(more[0]) if more and more[0].isdigit() else 3)
    if "--exam" in sys.argv:
        return exam.start(cfg, make, sys.argv[sys.argv.index("--exam") + 1:])
    if "--watch" in sys.argv:
        store = Store(cfg.path("data"))
        return watch.start(cfg, store, make[2](cfg, store), sys.argv[sys.argv.index("--watch") + 1:])
    log_to(cfg.path("logs", "home.log"))
    print(time.strftime("%Y-%m-%d %H:%M:%S"), "開始")
    store, over = Store(cfg.path("data")), threading.Event()
    check = Checker(cfg, store)
    crew = night.Night(cfg, store, *(m(cfg, store) for m in make),
                       check, lambda: backup.run(cfg, store, over.is_set), parts.get("sense"))
    crew.hint = backup.hint(cfg, store)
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
    gate.start()
    check.start()
    crew.start()
    mail = None
    if post.on(cfg):                                   # 這台沒有聲音引擎：聲音單子自己送去雲端錄、自己收回來（post.py）。要叫副導的兩件事，副導是借來的才做得到
        mail = post.Post(cfg, store, parts.get("hand"), make[2](cfg, store) if models.borrow(cfg) else None)
        mail.start()
    print("好了，http://%s:%d" % (cfg["server"]["host"], cfg["server"]["port"]))
    try:
        while not over.wait(1):
            pass
    except KeyboardInterrupt:
        pass
    print(time.strftime("%Y-%m-%d %H:%M:%S"), "收工")
    web.shutdown()
    crew.stop()
    if mail:
        mail.stop()
    gate.stop()
    check.stop()
    crew.thread.join(40)                               # 等它把背景的引擎都關好
    crew.rest()
    proc.wipe(pid)
    return 0


if __name__ == "__main__":
    sys.exit(main())

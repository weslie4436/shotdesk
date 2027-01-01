# -*- coding: utf-8 -*-
"""排演用的主機：伺服器、資料庫、夜班、剪接、檢查、備份都是真的，只有影片引擎、配音、副導和時鐘是替身。

  python home/tests/rehearse.py [資料夾]     開起來，印出網址。tests/together.js 用它從頭到尾點一遍

時鐘和「你在不在電腦前」看資料夾裡的 say.json，改了馬上算數：
{"at": "14:00", "away": 60, "gpu": false, "die": 1, "bad": "動作裡的字", "locked": "F002"}      locked 是假裝那個資料夾正被打開，搬不動
"""
import datetime
import io
import json
import os
import socket
import sys
import tempfile
import time
import wave

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np  # noqa: E402

import core  # noqa: E402
import fakes  # noqa: E402
import voice  # noqa: E402

KEY = "rehearse-key-1234"
SCRIPT = """△ 女主播把稿子對齊，抬頭看鏡頭。
女主播（播報）：各位觀眾晚安，歡迎收看晚間新聞。
（吸一口氣）
導播（畫面外左邊，急）：稿子反了。
△ 女主播愣了一下，低頭把稿子轉回來。
女主播（播報）：今天下午，市場旁邊的老水管又破了，附近兩百多戶從三點開始沒有水。"""


# 有鏡頭、有人走進來的那種，看機位和站位有沒有跟著排好
RUSH = """△ 女主播在主播位，低頭對稿子。
女主播（播報）：各位觀眾晚安，歡迎收看晚間新聞。
△ 助理從門口衝到桌子前面，手上抓著一疊紙。
助理（急，打斷）：主播，稿子反了！"""


def told(folder):
    try:
        with open(os.path.join(folder, "say.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


class Sense(fakes.Sense):
    def __init__(self, folder):
        super().__init__()
        self.folder = folder

    def idle(self):
        return told(self.folder).get("away", 60)

    def busy(self):
        return bool(told(self.folder).get("gpu"))

    def clock(self):
        h, m = map(int, told(self.folder).get("at", "14:00").split(":"))
        return datetime.datetime.now().replace(hour=h, minute=m)


class Engine(fakes.Engine):
    """會花一點時間，網頁才看得到進度。"""

    def __init__(self, work, folder):
        super().__init__(work)
        self.folder = folder

    def run(self, graph, on=None, stall=0):
        x = told(self.folder)
        self.bad, self.die = x.get("bad"), self.die or (x.get("die", 0) if not self.sheets else 0)
        slow = x.get("slow", 0.6)
        for p in (0.1, 0.4, 0.7):
            if on:
                on(p)
            time.sleep(slow / 3)
        return super().run(graph, on)


class Voices(fakes.Voices):
    """不是人聲，是照字數長度的嗚嗚聲，看時間軸有沒有跟著走。用誰的錄音當底，走的是真的那一段程式，結果記在 heard.json。"""

    def __init__(self, cfg, store, folder):
        super().__init__()
        self.real, self.heard = voice.Voices(cfg, store), os.path.join(folder, "heard.json")
        self.real.ask_acting = lambda text, say, cfg_scale, ref, seed: 0.3 * np.sin(2 * np.pi * (120 + seed % 200) * np.arange(24000 * 5) / 24000).astype(np.float32)

    def invent(self, person, want="", way=None, like=None):
        self.up = True
        return self.real.invent(person, want, way, like)

    def line(self, l, person, start, mood=""):
        self.up = True
        if (person or {}).get("voice"):
            r, same = self.real.ref(person, l.get("how") or "chat", l.get("name"))
            with wave.open(io.BytesIO(r["wav"])) as f:
                x = np.frombuffer(f.readframes(f.getnframes()), "<i2") / 32768
            with open(self.heard, "w", encoding="utf-8") as f:
                json.dump({"key": r["key"], "text": r["text"], "same": same, "sec": round(r["sec"], 2), "peak": round(float(np.abs(x).max()), 3), "mood": mood}, f, ensure_ascii=False)
        n = int(24000 * (0.5 + 0.21 * len(l.get("text") or "")))
        for k, by in enumerate(("acting", "acting")):          # 跟真的一樣：表演聲音兩個版本
            t = np.arange(int(n * (1 + 0.1 * k))) / 24000
            yield (0.25 * np.sin(2 * np.pi * (180 + 40 * k) * t) * (0.6 + 0.4 * np.sin(2 * np.pi * 4 * t))).astype(np.float32), {"by": by, "nc": by == "acting"}

    def alike(self, l, person, path, again=0):
        for x, m in super().alike(l, person, path, again):
            yield x, {**m, "off": "觀安"}                         # 假裝耳朵聽到兩個怪字，看網頁標不標得出來


class Writer(fakes.Writer):
    def script(self, idea, people=(), title="", place=None, taste=None, now="", **more):
        self.up = True
        time.sleep(0.5)
        if now:                                             # 補齊：台詞照抄，前面加鏡頭
            return "鏡頭：%s，手持。\n%s" % (place.cams[0]["name"], now)
        return "鏡頭：%s，手持。%s\n%s" % (place.cams[0]["name"], (taste or [""])[-1], RUSH) if "衝進來" in idea else SCRIPT


def lent(cfg, folder):
    """沒有聲音引擎的電腦：單子包出去、別台（這裡是假的聲音）錄、收回來。走的是 home/lend.py 真的那三步，主機開著的時候跑，跟他那台一樣。"""
    import engine
    import lend
    import writer
    from store import Store
    s, there = Store(cfg.path("data")), {k: v for k, v in cfg["voice"].items() if k != "borrow"}
    pack, n = lend.out(cfg, s, os.path.join(folder, "box"))
    cfg["voice"] = there
    packs = lend.do(cfg, pack, os.path.join(folder, "back"), (engine.Engine, lambda c, x: Voices(c, x, folder), writer.Writer), lambda x: None)
    print(json.dumps([n, *lend.into(cfg, s, packs, lambda x: None)]))
    return 0


def main(folder):
    folder = os.path.abspath(folder)
    os.makedirs(os.path.join(folder, "backup"), exist_ok=True)
    path = os.path.join(folder, "config.json")
    if not os.path.isfile(path):
        with socket.socket() as s:                    # 找一個沒人用的連接埠，重開也用同一個
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"base": os.path.join(folder, "home"), "backup": os.path.join(folder, "backup", "studio"), "server": {"host": "127.0.0.1", "port": port, "tunnel": False}}, f)
    os.environ["SHOTDESK_CONFIG"] = path
    import config
    import main as host
    import parts
    cfg = config.load()
    fakes.stock(cfg)                                                   # 當作模型都抓好了，「快速預覽」也是
    fakes.stock(cfg, "flash")
    for n in parts.table("tools.json")["nodes"]:
        fakes.touch(cfg.path("work", "custom_nodes", n["name"], "installed-version.txt"))
    real = os.replace

    def replace(a, b, **k):
        if os.path.isdir(a) and os.path.basename(a) == told(folder).get("locked"):
            raise PermissionError(13, "in use")
        return real(a, b, **k)
    os.replace = replace
    core.R["sizes"].update({"9:16": [96, 160], "16:9": [160, 96]})      # 小圖，排演才跑得快
    if "--lend" in sys.argv:
        return lent(cfg, folder)
    print(json.dumps({"url": "http://127.0.0.1:%d/?k=%s" % (cfg["server"]["port"], KEY), "folder": folder}), flush=True)
    return host.main({"key": KEY, "sense": Sense(folder), "engine": lambda c, s: Engine(c.path("work", "engine"), folder), "voices": lambda c, s: Voices(c, s, folder), "writer": lambda c, s: Writer()})


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="shotdesk-")))

# -*- coding: utf-8 -*-
"""試跑：電腦裝好之後的第一件事，由「試跑」那個檔叫起來。

用的是晚上拍片那同一套程式，從唸一句話、出一張圖到拍三支片全部真的做一遍，順便量兩件事：
一支要幾分鐘、記憶體夠不夠。試的是你選的那幾顆。主線太慢或跑不動，而且小一號的已經抓好了，會接著比給你看；要不要換，你自己到進階設定按。
東西放在自己的資料夾（shotdesk-home/trial/日期-時間），不會碰到你的片子。
"""
import copy
import datetime
import os
import shutil
import statistics
import sys
import threading
import time
import traceback
import unicodedata

import alike
import core
import engine as eng
import machine
import media
import models
import night
import parts as kit
import proc
from check import Checker
from store import Store, now

TALK, SOFT = "清潔隊今天起調整收垃圾的時間。", "欸，便當到了沒？"
MARKED = "校長說，明天照常上課。", "校長[:ㄓㄤ3]說，明天照常上課。"
NOTE = "小小的新聞攝影棚，手機從旁邊拍的感覺，主播沒有置中，桌上有喝到一半的水和幾張稿子，燈光有點不平均"
ACT = "主播坐在主播台，看著鏡頭播報，偶爾眨眼，肩膀隨著呼吸微微起伏"
WHO = {"id": "ACT98", "name": "頂替主播", "sex": "F", "age": 31, "height": 163, "hair": "bob", "build": {}, "img": {}, "outfits": [], "voice": {}}
SLOW = core.js_json(os.path.join(core.ROOT, "specs", "ladder.js"))["rule"]["max_minutes"]      # 一支超過這麼久，一個晚上就跑不完
FAIL = (proc.Dead, eng.Refused, RuntimeError, KeyError, OSError, ValueError)
MARK = {"可以": 32, "注意": 33, "不行": 31}


def span(sec):
    return "%d 秒" % round(sec) if sec < 89.5 else "%d 分 %02d 秒" % divmod(round(sec), 60)


class Screen:
    """印到畫面，也記一份到紀錄檔。最後一行會一直更新，讓你知道它還活著。"""

    def __init__(self, log):
        self.live = sys.stdout is not None and sys.stdout.isatty()
        self.f = open(log, "a", encoding="utf-8", buffering=1)
        self.lock, self.color = threading.Lock(), self.live and self.paint()

    def paint(self):
        if not proc.WIN:
            return True
        import ctypes                                     # Windows 10 的視窗要先打開才認得顏色
        k, m = ctypes.windll.kernel32, ctypes.c_ulong()
        k.GetStdHandle.restype, k.GetStdHandle.argtypes = ctypes.c_void_p, [ctypes.c_long]
        k.GetConsoleMode.argtypes, k.SetConsoleMode.argtypes = [ctypes.c_void_p, ctypes.c_void_p], [ctypes.c_void_p, ctypes.c_ulong]
        # 滑鼠點到視窗，Windows 10 會整個停住等你按鍵，試跑量到的時間就不準了。先關掉這個視窗的「點一下就選字」
        i = k.GetStdHandle(-10)
        if k.GetConsoleMode(i, ctypes.byref(m)):
            k.SetConsoleMode(i, (m.value | 0x80) & ~0x40)
        h = k.GetStdHandle(-11)
        return bool(k.GetConsoleMode(h, ctypes.byref(m)) and k.SetConsoleMode(h, m.value | 4))

    def wipe(self):
        if self.live:
            sys.stdout.write("\r" + " " * (shutil.get_terminal_size((80, 20)).columns - 1) + "\r")

    def say(self, text="", mark=""):
        with self.lock:
            self.wipe()
            tag = "  %s  " % mark if mark else ""
            print(("\x1b[%dm%s\x1b[0m" % (MARK[mark], tag) if self.color and mark else tag) + text, flush=True)
            self.f.write("%s %s%s\n" % (time.strftime("%H:%M:%S"), "[%s] " % mark if mark else "", text))

    def busy(self, text):
        if self.live:
            with self.lock:
                room, out = shutil.get_terminal_size((80, 20)).columns - 4, ""
                for c in text:                            # 中文字佔兩格，太長會自己換行，畫面就亂了
                    room -= 2 if unicodedata.east_asian_width(c) in "WF" else 1
                    if room < 0:
                        break
                    out += c
                self.wipe()
                sys.stdout.write("  " + out)
                sys.stdout.flush()


class Trial:
    def __init__(self, cfg, folder, screen, make, check):
        self.cfg, self.folder, self.screen = copy.deepcopy(cfg), folder, screen
        self.cfg.file = ""                                    # 試跑中間你在網頁上換了模型，這一輪照原本的試完
        self.store = Store(folder)
        self.crew = night.Night(self.cfg, self.store, *(m(self.cfg, self.store) for m in make), None)
        self.checker = check or Checker(self.cfg, self.store)
        self.name, self.since, self.falls, self.bad = "", time.time(), 0, []
        self.voice, self.dur, self.pic, self.mute = "", 0.0, "", False
        self.ram, self.vram, self.over = machine.memory(), [0, 0], threading.Event()
        self.low = self.ram["free"]
        down = self.crew.engine.step_down

        def fell():
            self.falls += 1
            return down()
        self.crew.engine.step_down = fell
        self.store.save_library({"people": [WHO], "places": []}, 0)
        self.save()
        self.eye = threading.Thread(target=self.watch, daemon=True, name="watch")
        self.eye.start()

    # ------------------------------------------------------------ 一邊做一邊看
    def watch(self):
        """每秒更新畫面最後一行，順便記下記憶體和顯示卡最緊的時候。"""
        n = 0
        while not self.over.wait(1):
            self.low = min(self.low, machine.memory()["free"])
            if n % 6 == 0:
                g = machine.pick(self.cfg["device"]["name"])
                if g:
                    self.vram = [max(self.vram[0], g["used"]), g["total"]]
            n += 1
            if self.name:
                j = next(iter(self.store.jobs("running")), {})
                more = "　%d%%，大約還要 %s" % (j["progress"] * 100, span(j["left"] * 60)) if j.get("left") else ""
                self.screen.busy("%s…　%s%s" % (self.name, span(time.time() - self.since), more))

    def step(self, name, do):
        """做一件事，講結果。壞了就記下來繼續往下做，一次把有問題的都找出來。"""
        self.name, self.since = name, time.time()
        try:
            say, bad = do(), ""
        except FAIL as e:
            say, bad = "", night.plain(e)
            self.screen.f.write(traceback.format_exc())
            self.crew.rest()
        took, self.name = time.time() - self.since, ""
        self.screen.say("%s：%s" % (name, bad) if bad else "%s，%s" % (name, say or "花 " + span(took)), "不行" if bad else "可以")
        if bad:
            self.bad.append(name)
        return not bad

    def copy(self, mid, name):
        """做好的放一份在最外面，名字看得懂。"""
        src = self.store.media_path(mid)
        if src:
            shutil.copy(src, os.path.join(self.folder, name + os.path.splitext(src)[1]))
        return src

    # ------------------------------------------------------------ 一件一件做
    def save(self):
        """一句話、一個鏡頭，三場戲內容都一樣：主模型、小一號的、快速預覽。"""
        end = round(max(core.L["min_frames"] / core.FPS, 0.5 + self.dur + 0.3), 3)
        cut = {"id": "C010", "in": 0, "out": end, "who": ["ACT98"], "act": ACT, "cam": "A", "move": "still", "link": "none", "first": self.pic, "last": self.pic, "refs": {}, "route": "fl",
               "lock": True, "note": "", "block": None, "takes": core.TUNE["tries"]}

        def line(text, how, audio="", d=0.0):
            return {"id": "L010", "kind": "say", "who": "ACT98", "text": text, "how": how, "face": "cam", "at": 0.5, "dur": d, "audio": audio}
        scenes = [{"id": "SC0%d" % n, "title": t, "lines": [] if self.mute else [line(TALK, "anchor", self.voice, self.dur)], "cuts": [dict(cut)]}
                  for n, t in ((1, "主模型"), (2, "小一號"), (3, "快速預覽"))]
        scenes.append({"id": "SC09", "title": "聲音", "cuts": [], "lines": [
            line(SOFT, "whisper"), {**line("吸一口氣", "chat"), "id": "L020", "kind": "breath", "who": "", "at": 2.0, "dur": 0.7},
            {**line(MARKED[0], "chat"), "id": "L030", "at": 2.8, "dur": 2.0, "spell": MARKED[1]}]})
        self.store.save_film({"id": "F001", "title": "試跑", "ratio": "9:16", "look": {"note": NOTE}, "scenes": scenes}, self.store.film("F001")[0])

    def speak(self, scene, name, line="L010", by="acting"):
        """唸一句，把指定那顆模型唸的第一個版本放到最外面。"""
        self.crew.do_voice({"film": "F001", "scene": scene, "line": line})
        m = next((x for x in self.store.media("F001_%s_%s_V" % (scene, line), "voice") if x.get("by") == by), None)
        if not m:
            raise RuntimeError("唸出來是空的")
        self.copy(m["id"], name)
        return m

    def talk(self):
        m = self.speak("SC01", "1 播報")
        self.voice, self.dur = m["id"], m["dur"]
        self.save()

    def heard(self):
        """剛剛那句請耳朵聽一遍。聽不成也照樣能唸，只是唸錯字要你自己聽。"""
        got = self.crew.voices.listen([(media.load(self.store.media_path(self.voice), 24000)[:, 0], TALK)])
        if not got:
            raise RuntimeError("沒聽成。台詞照樣會唸，只是唸錯字要你自己聽")
        off = alike.names(TALK, got["rows"][0])
        return "「%s」可能唸錯" % "、".join(off) if off else "字都對"

    def write(self):
        for t in (NOTE, ACT):
            self.crew.words(t)
        if self.crew.no_writer:
            raise RuntimeError(self.crew.no_writer)
        if self.crew.raw:
            raise RuntimeError("翻不出來。片子還是拍得成，只是動作會照中文送")

    def still(self):
        self.crew.do_still({"id": "trial", "film": "F001", "scene": "SC01", "cut": "C010", "which": "first", "count": 1})
        self.use(self.store.media("F001_SC01_C010_S", "still")[0]["id"])

    def use(self, pic):
        self.copy(pic, "3 靜圖")
        self.pic = pic
        self.save()

    def grey(self):
        """靜圖沒出來也照樣試影片，用一張灰的頂著。"""
        p = os.path.join(self.store.scene_dir("F001", "SC01", "stills"), "F001_SC01_C010_S99.png")
        shutil.copy(self.crew.grey(tuple(core.R["sizes"]["9:16"])), p)
        self.use(self.store.add_media("F001_SC01_C010_S99", "still", p, type="image/png"))

    def shoot(self, scene, what, count, small=False, fast=""):
        """同一個鏡頭拍幾支。回傳 {per 一支幾分鐘, first 第一支幾分鐘, n 拍成幾支, falls 當過幾次, why 為什麼停}。"""
        mine = dict(self.cfg["models"])
        if small:
            self.cfg["models"].update(fl="small", ref="small")
        try:
            return self.shots(scene, what, count, fast)
        finally:
            self.cfg["models"].update(mine)

    def shots(self, scene, what, count, fast):
        was, took, why = self.falls, [], ""
        for k in range(count):
            self.name, self.since = "%s第 %d 支" % (what, k + 1), time.time()
            j = self.store.add_job("F001", "video", scene=scene, cut="C010", lap=k, frames=0, model="")
            self.crew.video(j, {"fast": bool(fast), "by": fast, "only": True})
            t = (self.store.takes("F001", scene) or [{}])[-1]
            label, self.name = self.name, ""
            if t.get("state") != "done":
                why = t.get("say") or next((x.get("say") for x in self.store.jobs("failed")), "") or "沒有拍出來"
                self.screen.say("%s：%s" % (label, why), "不行")
                self.bad.append(what)
                break
            took.append(t["took"])
            self.copy(t["id"], "%d %s" % (3 + int(scene[2:]), label))
            self.screen.say("%s，%s%s" % (label, span(t["took"]), "（含第一次把模型搬進來）" if k == 0 else ""), "可以")
        return {"n": len(took), "per": round(statistics.median(took[1:] or took) / 60, 2) if took else 0, "first": round(took[0] / 60, 2) if took else 0, "falls": self.falls - was, "why": why}

    def look(self):
        rows = self.checker.one(self.store.takes("F001", "SC01")[0]["id"]) or []
        broken = [r["text"] for r in rows if not r.get("key")]
        if broken:
            raise RuntimeError(broken[0])
        see = sum(r["level"] in ("warn", "bad") for r in rows)
        return "看了 %d 項%s" % (len(rows), "，%d 項要你看" % see if see else "")

    def mend(self):
        """拿剛拍好的第一格定住，故意弄得越來越黃，看修片拉不拉得回來，順便知道修一支要多久。用定住的，才不會分不清是片子本來就在變，還是修片沒跑成。"""
        t = self.store.takes("F001", "SC01")[0]
        src, n = self.store.media_path(t["id"]), t["frames"]
        bad = self.store.new_take("F001", "SC01", "C010", state="done", frames=n, where=t.get("where"))["id"]
        out = os.path.join(os.path.dirname(src), bad + ".mp4")
        media.frame(src, 0, out + ".png")
        yellow = "split[a][b];[b]colorchannelmixer=rr=1.04:bb=0.7[c];[a][c]xfade=transition=fade:duration=%.3f:offset=0," % (n / core.FPS - 0.1)
        media.ff("-loop", 1, "-framerate", core.FPS, "-t", n / core.FPS, "-i", out + ".png", *(yellow + x if str(x).startswith("scale=") else x for x in media.VIDEO), "-frames:v", n, out)
        self.store.add_media(bad, "video", out, type="video/mp4")
        self.copy(bad, "7 修片前（故意弄黃的）")
        start = time.time()
        self.checker.repair(bad)
        f = self.store.take(bad).get("fix") or {}
        if not any(d["key"] == "color" for d in f.get("did") or []):
            raise RuntimeError(next((x["text"] for x in f.get("not") or []), "沒看出顏色跑掉，沒有修") + "。片子照樣拍得成，只是不會自動修")
        self.copy(f["id"], "7 修片後")
        return "故意弄黃的那支拉回來了，修一支花 " + span(time.time() - start)

    def close(self):
        self.over.set()
        self.eye.join(10)
        self.crew.over.set()
        self.crew.rest()
        self.store.db.close()


def advice(main, small, has, ram, name="H3 主線"):
    """看數字講結論和可以走的路。順序照驗證階梯寫的：先換設定，再換小一號、裝加速外掛，都不行才加記憶體。換不換是你按，這裡不動。
    回傳 (小一號的有沒有比較好, [幾句話])。"""
    good = [x for x in (main, small) if x and x["n"] and not x["why"]]
    use = bool(small and small["n"] and not small["why"] and (main["why"] or main["per"] > SLOW and small["per"] < main["per"]))
    pick, out, line = small if use else main, [], name == "H3 主線"
    if not good:
        out.append("%s%s都跑不完，今天先不要拍片。" % (name, "和小一號的" if small else ""))
        if line and not has["small"]:
            out.append("可以試的：點「3 下載模型」，打 small 按 Enter 換成小一號，抓完再點一次「試跑」。")
        else:
            out.append("把下面那個紀錄檔給我看。如果原因是記憶體，才需要考慮換成 64GB。")
        return use, out
    if use:
        out.append("%s在這台%s，小一號的可以。要換的話：打開分鏡桌的進階設定，兩個影片的位子都選「H3 小一號」。" % (name, "跑不完" if main["why"] else "太慢"))
    if pick["per"] > SLOW:
        ways = ["打 small 換成小一號"] if line and not has["small"] else []
        ways += ["打 turbo 抓加速外掛"] if not has["turbo"] and not has["flash"] else []
        out.append("一支超過 %d 分鐘，一個晚上拍不了幾支。" % SLOW + ("可以試的：點「3 下載模型」，%s，抓完再點一次「試跑」。" % "，或".join(ways) if ways else "先少排幾個 cut，片子短一點。"))
    elif ram < 48:
        out.append("這台 %d GB 記憶體，%d 支都跑得完，先不用買 64GB。" % (round(ram), pick["n"]))
    return use, out


def main(cfg, make, count=3, check=None):
    """make 是 (影片引擎, 聲音, 副導) 三個怎麼開。回傳 0 都好、1 有東西不行、2 東西沒裝齊。"""
    stamp = datetime.datetime.now().strftime("%m%d-%H%M%S")
    folder, log = cfg.path("data", "..", "trial", stamp), cfg.path("logs", "trial-%s.log" % stamp)
    os.makedirs(os.path.dirname(log), exist_ok=True)
    s = Screen(log)
    s.say("試跑：從唸一句話到拍 %d 支片，全部真的做一遍。第一次大概半小時到一小時，可以先去做別的事，這個視窗不要關。" % count)
    s.say()
    rows = kit.report(cfg)
    if "--cpu" in (cfg["engine"].get("extra") or []):         # 沒有顯示卡的電腦上測試用
        rows = [r for r in rows if r[0] != "顯示卡"]
    for name, ok, say, kind in rows:
        if not ok:
            s.say("%s：%s" % (name, say), "不行" if kind != "machine" or name == "顯示卡" else "注意")
        elif kind == "machine":
            s.say("%s %s" % (name, say), "可以")
    gone = {kind for name, ok, _, kind in rows if not ok and name != "記憶體"}
    if gone:
        s.say()
        s.say("還不能試跑。" + ("先點「2 安裝工具」。" if "tool" in gone else "先點「3 下載模型」。" if "model" in gone else "先點「1 檢查電腦」看是什麼問題。"))
        s.f.close()
        return 2
    s.say("工具和模型都在", "可以")
    machine.stay_awake(True)
    t = Trial(cfg, folder, s, make, check)
    if t.crew.sense.busy():
        s.say("顯示卡現在有別的程式在用，量出來的時間會偏長。要準的話，關掉之後再試一次", "注意")
    try:
        result = run(t, s, count)
    except KeyboardInterrupt:
        s.say("停下來了，模型都收掉了")
        return 1
    finally:
        t.name = ""
        t.close()
        machine.stay_awake(False)
    real = Store(cfg.path("data"))                            # 結論寫進真正的資料庫，晚上和網頁都會用到
    try:
        if result["main"]["n"] or (result["small"] or {}).get("n"):
            real.set("memory_level", result["level"])
        real.set("trial", result)
    finally:
        real.db.close()
    s.say("東西在 " + folder)
    s.say("紀錄在 " + log)
    s.f.close()
    return 1 if t.bad else 0


def run(t, s, count):
    if not t.step("表演聲音（播報）", t.talk):
        t.mute = True                                         # 沒有聲音也照樣試影片，拍不講話的
        t.save()
    else:
        t.step("聽台詞有沒有唸錯字", t.heard)
    t.step("表演聲音（小聲講話）", lambda: t.speak("SC09", "2 小聲") and None)
    t.step("表演聲音（吸一口氣）", lambda: t.speak("SC09", "2 吸氣", "L020") and None)
    t.step("基本聲音（照注音唸）", lambda: t.speak("SC09", "2 照注音", "L030", "basic") and None)
    t.step("本地副導（中文動作翻成英文）", t.write)
    if not t.step("出一張靜圖", t.still):
        t.grey()
    has, mine = {k: not kit.missing(t.cfg, k) for k in ("small", "turbo", "flash")}, models.pick(t.cfg, "fl")
    main_, small, fast = t.shoot("SC01", "影片", count), None, []
    if main_["n"]:
        t.step("自動檢查", t.look)
        t.step("修片", t.mend)
    if has["small"] and mine["set"] == "main" and (main_["why"] or main_["per"] > SLOW):
        small = t.shoot("SC02", "小一號的影片", 2, small=True)
    use, words = advice(main_, small, has, t.ram["total"], mine["name"])
    fall = bool(use and main_["why"])                         # 你選的那顆跑不完，後面就拿小一號的量
    best = small if fall else main_
    if best["n"]:
        fast = [{"by": k, **t.shoot("SC03", "快速預覽（%s）" % night.QUICK[k], 1, small=fall, fast=k)} for k in night.QUICK if has[k]]
    n, level = t.cfg["night"], t.store.get("memory_level", 0)
    long = (core.minutes(n["end"]) - core.minutes(n["start"])) % 1440 or 1440
    s.say()
    s.say("結果（影片用的是 %s）" % ("H3 小一號" if fall else mine["name"]))
    if best["n"]:
        s.say("  一支 5 秒的片大約 %.1f 分鐘，一個晚上（%s 到 %s）大約 %d 支。" % (best["per"], n["start"], n["end"], long / max(0.1, best["per"])))
    if small and small["n"] and not fall:
        s.say("  小一號的 %.1f 分鐘。" % small["per"])
    for f in fast:
        if f["n"]:
            s.say("  快速預覽版（%s，含換模型）%.1f 分鐘。" % (night.QUICK[f["by"]], f["per"]))
    used, mode = t.ram["total"] - t.low, t.crew.engine.level
    s.say("  記憶體最多用到 %.0f GB（共 %.0f GB）%s。" % (used, t.ram["total"], "，用的是省記憶體設定" if (mode() if callable(mode) else mode) else ""))
    if t.falls and best["n"]:
        s.say("  中途當過 %d 次，自動換成更省記憶體的設定後接著跑，之後都用那個設定。" % t.falls)
    if t.vram[1]:
        s.say("  顯示卡最多用到 %.1f GB（共 %.0f GB）。" % tuple(t.vram))
    for w in words:
        s.say("  " + w)
    if t.bad:
        s.say("  不行的有：" + "、".join(dict.fromkeys(t.bad)) + "。")
    if best["n"]:
        s.say("  人是隨便生的，不是你的角色。先看機器跑不跑得動，好不好看不算數。")
    return {"at": now(), "main": main_, "small": small, "fast": fast, "better_small": use, "model": mine["name"], "level": level, "per": best["per"], "ram": [round(used, 1), round(t.ram["total"], 1)],
            "vram": [round(x, 1) for x in t.vram], "bad": t.bad}

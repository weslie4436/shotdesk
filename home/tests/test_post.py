# -*- coding: utf-8 -*-
"""郵差：主機自己把聲音單子送去雲端錄、自己收回來（home/post.py）。
背景的 Claude、信箱頁、雲端那台都是假的：測試自己扮演它們，照它們被交代的做。主機這一頭、那支小程式、包和結果單都是真的。"""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "setup"))
try:
    import numpy as np
    import media
    import engine
    import fakes
    import night
    import writer
    READY = True
except Exception:                                     # 少套件的電腦就跳過
    READY = False
import config  # noqa: E402
import lend  # noqa: E402
import lend_cloud  # noqa: E402
import post  # noqa: E402
import proc  # noqa: E402
import store as store_  # noqa: E402
from store import Store  # noqa: E402


class Hand:
    """假的背景 Claude：只記下主機叫它做什麼。它該做的事，測試自己照著做。"""

    def __init__(self):
        self.made, self.up, self.stopped, self.dead, self.told, self.deaf = [], set(), [], "", [], ""

    def tell(self, room, text):
        if self.deaf:
            raise proc.Dead(self.deaf)
        self.told.append((room, text))

    def exe(self):
        return "claude"

    def start(self, name, prompt, tools, cwd):
        if self.dead:
            raise proc.Dead(self.dead)
        self.made.append({"name": name, "prompt": prompt, "tools": tools, "cwd": cwd})
        self.up.add("h%d" % len(self.made))
        return "h%d" % len(self.made)

    def alive(self, sid):
        return sid in self.up

    def stop(self, sid):
        self.stopped.append(sid)
        self.up.discard(sid)

    def tail(self, sid):
        return "它最後印的字"


@unittest.skipUnless(READY and os.name != "nt", "這台電腦少了要用的套件，或不是 Mac／Linux")
class PostTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.cfg = config.load("沒有這個檔")
        self.cfg["base"] = os.path.join(self.tmp.name, "home")
        self.cfg["voice"] = {**self.cfg["voice"], "borrow": "cloud", "post": "claude", "mailbox": "BOX-SLUG", "room": "cse_ROOM"}
        self.s = Store(self.cfg.path("data"))
        self.addCleanup(self.s.db.close)
        p = self.s.path("library", "ACT01", "ACT01_M01.wav")
        os.makedirs(os.path.dirname(p))
        media.save(p, np.zeros(24000, np.float32) + 0.2, 24000)
        self.s.add_media("ACT01_M01", "voice", p, type="audio/wav", dur=1, nc=True, said="大家好")
        self.s.save_library({"v": 1, "people": [{"id": "ACT01", "sex": "F", "age": 30, "voice": {"chat": "ACT01_M01"}}], "words": {}}, self.s.library()[0])
        line = {"kind": "say", "who": "ACT01", "how": "chat", "face": "cam", "dur": 1}
        self.s.save_film({"id": "F001", "title": "測試", "ratio": "9:16", "look": {}, "scenes": [
            {"id": "SC01", "title": "", "cuts": [], "lines": [{**line, "id": "L0%d0" % k, "text": "第 %d 句" % k, "at": k} for k in range(1, 6)]}]}, self.s.film("F001")[0])
        self.night = night.Night(self.cfg, self.s, fakes.Engine(os.path.join(self.tmp.name, "work")), fakes.Voices(), fakes.Writer(), None, None, fakes.Sense())
        self.hand, self.skew = Hand(), 0
        self.p = post.Post(self.cfg, self.s, self.hand)
        self.p.awake = lambda on: None                # 測試不要真的叫電腦不睡
        self.p.tool()
        self.box = os.path.join(self.tmp.name, "mailbox")          # 假的信箱頁：一個資料夾
        for name, was in (("now", post.now), ("SETTLE", post.SETTLE), ("PAUSE", post.PAUSE), ("CHUNK", lend.CHUNK)):
            self.addCleanup(setattr, lend if name == "CHUNK" else post, name, was)
        post.now, post.SETTLE, post.PAUSE = lambda: store_.now() + self.skew, 0, 0

    # -------------------------------------------------------- 測試扮演的幾個角色
    def ask(self, *lines):
        """他按了「請機器唸」，夜班看過一次（這台沒有引擎，單子留著等交出去）。"""
        for l in lines:
            self.s.add_job("F001", "voice", "v" + l, scene="SC01", line=l)
        for j in self.s.jobs("queued"):
            if not j.get("away"):
                self.night.small(j)

    def later(self, seconds):
        self.skew += int(seconds * 1000)

    def trip(self):
        return (self.s.get(post.KEY) or {}).get("trip")

    def tool(self, *args):
        """背景的 Claude 只能跑的那一支。這裡直接叫它，才跟測試用同一個（可以快轉的）鐘；真的從 work/post/post 跑在最下面另外測。"""
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = post.main("--at", self.p.base, *args)
        return code, out.getvalue()

    def lists(self, text):
        return [json.loads(x) for x in text.splitlines() if x.startswith("[")]

    def deliver(self):
        """扮演送單的那個 Claude：看這一包、放上信箱頁、回報。回傳它看到的字。"""
        oid = self.trip()["id"]
        code, text = self.tool("look", oid)
        self.assertEqual(code, 0, text)
        got = self.lists(text)
        for f in got[0]:
            os.makedirs(os.path.dirname(os.path.join(self.box, f["as"])), exist_ok=True)
            shutil.copyfile(f["path"], os.path.join(self.box, f["as"]))
        for f in got[1] if len(got) > 1 else []:
            proc.wipe(os.path.join(self.box, f))
        self.assertEqual(self.tool("sent", oid)[0], 0)
        return text

    def cloud(self, bad=(), dead=0):
        """扮演雲端那台：照信箱頁的 next.json 拿單子、用同一個 do_voice 錄（引擎是假的）、結果單和包放回信箱頁。
        bad 是哪幾句唸不出來；dead 是錄了幾張之後引擎就開不起來。"""
        nxt = post.read(os.path.join(self.box, "order", "next.json"))
        oid, at = nxt["id"], os.path.join(self.tmp.name, "cloud", nxt["id"])
        os.makedirs(at, exist_ok=True)
        pack = lend.glue([os.path.join(self.box, f) for f in nxt["files"]], os.path.join(at, "order.zip"))
        self.assertEqual((os.path.getsize(pack), post.digest(pack)), (nxt["size"], nxt["sha256"]), "雲端拿到的跟這台包的是同一包")
        there, made = config.load("沒有這個檔"), []
        there["base"] = os.path.join(at, "home")

        class Voices(fakes.Voices):
            def __init__(self, cfg, store):
                super().__init__()

            def line(self, l, person, start, mood=""):
                if dead and len(made) >= dead:
                    raise proc.Dead("聲音引擎沒有回應")
                made.append(l["id"])
                if l["id"] in bad:
                    raise RuntimeError("唸出來是空的，換個寫法再試")
                yield from super().line(l, person, start, mood)
        try:
            packs, why = lend.do(there, pack, at, (engine.Engine, Voices, writer.Writer), lambda s: None), ""
        except proc.Dead as e:
            packs, why = lend.parcel(os.path.join(at, "back_" + oid), oid, at), "聲音引擎開不起來：%s" % e
        done = lend_cloud.bill(at, oid, packs, why)
        post.write(os.path.join(at, "done_%s.json" % oid), done)
        os.makedirs(os.path.join(self.box, "back"), exist_ok=True)
        for f in ["done_%s.json" % oid] + [f for p in done["packs"] for f in p["files"]]:
            shutil.copyfile(os.path.join(at, f), os.path.join(self.box, "back", f))
        return done

    def fetch(self):
        """扮演收件的那個 Claude：信箱頁有結果單就全部拿回來，沒有就回報還沒好。回傳那支小程式印的字。"""
        oid, back = self.trip()["id"], os.path.join(self.box, "back")
        names = sorted(f for f in (os.listdir(back) if os.path.isdir(back) else []) if f == "done_%s.json" % oid or f.startswith("back_%s_" % oid))
        if "done_%s.json" % oid not in names:
            return self.tool("none", oid)[1]
        self.saved = os.path.join(self.tmp.name, "claude", "scratchpad", "artifact-files", "BOX-SLUG", "back")      # Claude 把拿回來的檔存在它自己的暫存資料夾
        os.makedirs(self.saved, exist_ok=True)
        for f in names:
            shutil.copyfile(os.path.join(back, f), os.path.join(self.saved, f))
        return self.tool("take", oid, *[os.path.join(self.saved, f) for f in names])[1]

    def steps(self, n=1):
        for _ in range(n):
            self.p.asked = 0                          # 每一圈都去問背景的 Claude 還在不在
            self.p.step()

    def sounds(self, line):
        return [m["id"] for m in self.s.media("F001_SC01_%s_V" % line, "voice")]

    # -------------------------------------------------------- 一趟走到底
    def test_one_press_goes_out_and_comes_back(self):
        self.assertTrue(post.on(self.cfg))
        self.assertFalse(post.on(config.load("沒有這個檔")), "預設是關的")
        self.ask("L010", "L020")
        self.assertEqual({j["say"] for j in self.s.jobs()}, {lend.WAIT})
        self.steps(2)                                 # 包起來 → 開一個背景的 Claude 去送
        t = self.trip()
        oid = t["id"]
        self.assertEqual((t["step"], t["jobs"], t["n"], t["hand"]), ("send", ["vL010", "vL020"], 2, "h1"))
        h = self.hand.made[0]
        self.assertEqual((h["tools"], h["cwd"]), (post.SEND_TOOLS, self.p.base), "它只拿得到這幾樣工具，而且待在只有包的那個資料夾")
        for word in ("BOX-SLUG", oid, "./post look %s" % oid, "./post sent %s" % oid):
            self.assertIn(word, h["prompt"])
        self.assertNotIn("RemoteTrigger", h["prompt"] + " ".join(h["tools"]), "背景的 Claude 不碰雲端工作：2027-01-01 實測它啟動不了，也不用給它這個權限")
        self.assertEqual({j["say"] for j in self.s.jobs()}, {"正在送去雲端"})

        text = self.deliver()
        self.assertIn("2 張聲音單子（台詞 2 句，在 F001 SC01", text)
        self.assertIn("  台詞 F001 SC01 L010（ACT01）：第 1 句", text)
        self.assertIn("  參考錄音 ACT01_M01（1 秒）：大家好", text)
        self.assertIn("remove 不用給", text)
        self.assertEqual(sorted(os.listdir(os.path.join(self.box, "order"))), ["next.json", "order_%s.zip" % oid])
        self.assertEqual(self.hand.told, [], "放上信箱頁之前不叫錄音室")
        self.steps()
        t = self.trip()
        self.assertEqual((t["step"], t["cloud"], t["hand"], self.hand.stopped), ("wait", "cse_ROOM", "", ["h1"]))
        self.assertEqual([(r, x[:6]) for r, x in self.hand.told], [("cse_ROOM", "/clear"), ("cse_ROOM", "你是 Sho")], "主機自己叫錄音室：先清掉上一趟的對話，再交代")
        for word in ("BOX-SLUG", oid, "git pull --ff-only origin main", "setup/lend_cloud.md"):
            self.assertIn(word, self.hand.told[1][1])
        self.assertTrue(all(j["say"].startswith("交給雲端錄了，大約 ") and j["sent"] == oid for j in self.s.jobs()))

        self.steps(3)
        self.assertEqual(len(self.hand.made), 1, "還沒到估的時間，不會一直去看（每看一次都算他的用量）")
        self.later(post.guess(2) + 1)
        self.steps()
        h = self.hand.made[1]
        self.assertEqual((h["tools"], self.trip()["hand"]), (post.TAKE_TOOLS, "h2"))
        self.assertIn("./post take %s" % oid, h["prompt"])
        self.assertEqual(self.fetch().strip(), "記下了")          # 雲端還沒錄好
        self.steps()
        self.assertEqual((self.trip()["hand"], self.trip()["step"]), ("", "wait"))
        self.steps(2)
        self.assertEqual(len(self.hand.made), 2, "隔兩分半才再看一次")

        done = self.cloud()
        self.assertEqual((done["ok"], done["jobs"], done["parts"], len(done["packs"])), (True, 2, 4, 1))
        self.later(post.AGAIN + 1)
        self.steps()
        self.assertEqual(self.trip()["hand"], "h3")
        self.assertIn("OK，1 包都到了", self.fetch())
        self.assertEqual((os.listdir(self.saved), len(os.listdir(os.path.join(self.box, "back")))), ([], 2), "收好了，Claude 暫存的那一份不留；信箱頁的不是它管的")
        self.steps(2)                                 # 看到記號 → 對過、收進來
        self.assertIsNone(self.trip())
        self.assertEqual(self.s.jobs(), [], "單子都劃掉了，網頁那邊就會自己接下去")
        self.assertEqual((self.sounds("L010"), self.sounds("L020")), (["F001_SC01_L010_V01", "F001_SC01_L010_V02"], ["F001_SC01_L020_V01", "F001_SC01_L020_V02"]))
        self.assertTrue(all(self.s.media_path(m) for m in self.sounds("L010")))
        st = self.s.get(post.KEY)
        self.assertIn("收回來 4 段聲音，0 張沒錄成", st["last"]["say"])
        self.assertEqual(st["box"][oid], ["order/order_%s.zip" % oid, "back/done_%s.json" % oid, "back/back_%s_01.zip" % oid])
        self.assertEqual(self.hand.stopped, ["h1", "h2", "h3"], "開過的都自己收掉")

        # 下一趟：順手把上一趟留在信箱頁的檔清掉
        time.sleep(1.1)                               # 單號是用秒編的
        self.ask("L030")
        self.steps(2)
        new = self.trip()["id"]
        self.assertNotEqual(new, oid)
        text = self.deliver()
        self.assertEqual(self.lists(text)[1], sorted(st["box"][oid]))
        self.assertEqual((sorted(os.listdir(os.path.join(self.box, "order"))), os.listdir(os.path.join(self.box, "back"))), (["next.json", "order_%s.zip" % new], []))
        self.steps()
        self.assertEqual(list(self.s.get(post.KEY)["box"]), [new])
        self.assertLess(self.trip()["due"] - post.now(), post.guess(1) * 1000, "錄音室剛用過，引擎還裝著：早一點去看")
        self.assertEqual(self.trip()["due"] - post.now() > (post.guess(1, True) - 5) * 1000, True)

    def test_what_comes_back_half_done(self):
        """有一句唸不出來、錄到一半引擎又掛了：錄好的收進來，其他的講原因，等他再按一次。"""
        self.ask("L010", "L020", "L030")
        self.steps(2)
        self.deliver()
        self.steps()
        done = self.cloud(bad=("L010",), dead=2)
        self.assertEqual((done["ok"], done["jobs"], [b["id"] for b in done["bad"]]), (False, 2, ["vL010"]))
        self.later(post.guess(3) + 1)
        self.steps()
        self.assertIn("OK", self.fetch())
        self.steps(2)
        self.assertIsNone(self.trip())
        self.assertEqual([(j["id"], j["state"], j["say"]) for j in self.s.jobs()],
                         [("vL010", "failed", "唸出來是空的，換個寫法再試"), ("vL030", "failed", "雲端沒錄成：聲音引擎開不起來：聲音引擎沒有回應")])
        self.assertEqual(len(self.sounds("L020")), 2)
        self.assertIn("收回來 2 段聲音，2 張沒錄成", self.s.get(post.KEY)["last"]["say"])

    def test_big_packs_travel_in_pieces(self):
        lend.CHUNK = 700                              # 信箱頁一次拿不動太大的檔：切成幾塊送，到了接回來
        self.ask("L010", "L020")
        self.steps(2)
        oid = self.trip()["id"]
        self.deliver()
        parts = sorted(f for f in os.listdir(os.path.join(self.box, "order")) if f != "next.json")
        self.assertTrue(len(parts) > 1 and parts[0] == "order_%s.zip.001" % oid, parts)
        self.steps()
        done = self.cloud()
        self.assertTrue(len(done["packs"][0]["files"]) > 1)
        self.later(post.guess(2) + 1)
        self.steps()
        self.assertIn("OK", self.fetch())
        self.steps(2)
        self.assertEqual((self.trip(), self.s.jobs(), len(self.sounds("L020"))), (None, [], 2))

    # -------------------------------------------------------- 出事的時候
    def failed(self):
        return [(j["id"], j["state"], j["say"]) for j in self.s.jobs()]

    def test_not_sent(self):
        self.ask("L010")
        self.steps(2)
        self.hand.up.clear()                          # 背景的 Claude 沒回報就不見了
        self.steps()
        self.assertEqual(self.failed(), [("vL010", "failed", "單子沒送到雲端：這台的 Claude 做到一半就停了（可能是用量到了，或網路斷了）：它最後印的字")])
        self.assertIsNone(self.trip())
        self.steps(3)
        self.assertEqual(len(self.hand.made), 1, "不會自己再送一次：等他再按")

        time.sleep(1.1)
        self.s.drop_job("vL010")
        self.ask("L010")                              # 他再按一次
        self.steps(2)
        oid = self.trip()["id"]
        self.assertEqual(self.tool("fail", oid, "4", "publish", "refused")[0], 0)
        self.steps()
        self.assertEqual(self.failed(), [("vL010", "failed", "單子沒送到雲端：第 4 步，publish refused")])

        time.sleep(1.1)
        self.s.drop_job("vL010")
        self.ask("L010")
        self.hand.dead = "這台的 Claude 還不認得 Shotdesk 放資料的資料夾"
        self.steps(2)
        self.assertEqual(self.failed()[0][2], "單子沒送到雲端：這台的 Claude 還不認得 Shotdesk 放資料的資料夾")

    def test_the_room_does_not_answer(self):
        self.hand.deaf = "Session not found"
        self.ask("L010")
        self.steps(2)
        self.deliver()
        self.steps()
        self.assertEqual(self.failed(), [("vL010", "failed", "單子放上信箱頁了，但雲端的錄音室叫不起來：Session not found。跟這台的 Claude 說「重開雲端錄音室」")])
        self.assertEqual((self.trip(), self.hand.stopped), (None, ["h1"]))

    def test_never_comes_back(self):
        self.ask("L010")
        self.steps(2)
        self.deliver()
        self.steps()
        for k in range(40):                           # 一直去看都還沒有
            self.later(post.AGAIN + 1)
            self.steps()
            if not self.trip():
                break
            self.assertEqual(self.fetch().strip(), "記下了")
            self.steps()
        self.assertEqual(self.failed()[0][1], "failed")
        self.assertRegex(self.failed()[0][2], r"^等了 \d+ 分鐘，雲端還沒錄好")
        self.assertLess(len(self.hand.made), 14, "不會無止盡地看下去，後面還會隔久一點才看")

        # 雲端晚了才把那一趟放回信箱頁：之後兩趟出發的時候，照規矩的檔名一起清
        old = self.s.get(post.KEY)["last"]["id"]
        for k in range(2):
            time.sleep(1.1)
            for j in self.s.jobs():
                self.s.drop_job(j["id"])
            self.ask("L020")
            self.steps(2)
            gone = self.lists(self.deliver())[1]
            self.assertTrue({"order/order_%s.zip" % old, "back/done_%s.json" % old, "back/back_%s_01.zip" % old} <= set(gone), gone)
            self.steps()
            self.assertIn(old, self.s.get(post.KEY)["box"])
            self.cloud()
            self.later(post.guess(1) + 1)
            self.steps()
            self.assertIn("OK", self.fetch())
            self.steps(2)
            self.assertIsNone(self.trip())

    def test_the_helper_keeps_dying_while_collecting(self):
        self.ask("L010")
        self.steps(2)
        self.deliver()
        self.steps()
        self.cloud()
        for k in range(3):
            self.later(post.guess(1) + 61)
            self.steps()
            self.hand.up.clear()
            self.steps()
        self.assertEqual(self.failed(), [("vL010", "failed", "錄好的沒拿回來：這台的 Claude 做到一半就停了（可能是用量到了，或網路斷了）")])
        self.assertEqual(len(self.hand.made), 4)

    def test_a_damaged_pack_is_not_taken(self):
        self.ask("L010")
        self.steps(2)
        oid = self.trip()["id"]
        self.deliver()
        self.steps()
        self.cloud()
        good = os.path.join(self.box, "back", "back_%s_01.zip" % oid)
        with open(good, "rb") as f:
            whole = f.read()
        with open(good, "wb") as f:
            f.write(whole[:-7])                       # 路上少了一截
        self.later(post.guess(1) + 1)
        self.steps()
        self.assertIn("壞了（大小或檢查碼對不上），再拿一次：back/back_%s_01.zip" % oid, self.fetch())
        self.assertEqual(len(os.listdir(self.saved)), 2, "還沒收成，暫存的先留著")
        self.steps()
        self.assertEqual((self.trip()["step"], self.sounds("L010")), ("wait", []), "沒對過的不收")
        code, text = self.tool("take", oid, os.path.join(self.tmp.name, "home", "data", "studio.db"), "/etc/hosts")
        self.assertEqual((code, text.count("不收：")), (1, 2), "不是這一趟的檔，那支小程式不碰")
        with open(good, "wb") as f:
            f.write(whole)
        self.assertIn("OK", self.fetch())
        self.steps(2)
        self.assertEqual((self.trip(), len(self.sounds("L010"))), (None, 2))

    def test_he_cancels_while_waiting(self):
        self.ask("L010", "L020")
        self.steps(2)
        self.deliver()
        self.steps()
        self.s.drop_job("vL010")
        self.steps()
        self.assertIsNotNone(self.trip(), "還有一張在等")
        self.s.drop_job("vL020")
        self.steps()
        self.assertIsNone(self.trip())
        self.assertIn("取消", self.s.get(post.KEY)["last"]["say"])

    def test_waits_for_him_to_finish_pressing(self):
        post.SETTLE = 30
        self.ask("L010")
        self.steps(2)
        self.assertIsNone(self.trip(), "最後一張進來 30 秒內先不出發，他可能還在按")
        self.s.add_job("F001", "voice", "vL020", scene="SC01", line="L020")
        self.later(31)
        self.steps()
        self.assertIsNone(self.trip(), "夜班還沒看過的那張先等它看完，才不會漏一張、多跑一趟")
        self.ask()
        self.steps()
        self.assertEqual(self.trip()["jobs"], ["vL010", "vL020"])

    def test_speaks_up_when_it_cannot_go(self):
        self.cfg["voice"].pop("room")
        self.ask("L010")
        self.steps(2)
        self.assertEqual((self.trip(), self.failed()), (None, [("vL010", "queued", "主機還不會自己送：這台的設定少了信箱頁或雲端錄音室的號碼")]))
        self.cfg["voice"]["room"] = "cse_ROOM"
        self.s.set(post.KEY, {"log": [post.now() - 1000] * post.MOST})
        self.p.quiet = 0
        self.steps(2)
        self.assertEqual((self.trip(), self.failed()[0][2]), (None, "這一小時已經交給雲端 %d 趟了，晚一點會自己再送" % post.MOST))
        self.later(3601)
        self.p.quiet = 0
        self.steps()
        self.assertIsNotNone(self.trip(), "過了一小時自己接著送")

    def test_picks_up_after_the_host_restarts(self):
        self.ask("L010")
        self.steps(2)
        self.deliver()
        again = post.Post(self.cfg, self.s, self.hand)            # 主機被關掉再開：新的一個郵差，同一個資料庫
        again.awake = lambda on: None
        self.p = again
        self.steps()
        self.assertEqual(self.trip()["step"], "wait")
        self.cloud()
        self.later(post.guess(1) + 1)
        self.steps()
        self.assertIn("OK", self.fetch())
        self.steps(2)
        self.assertEqual((self.trip(), len(self.sounds("L010"))), (None, 2))

    def test_a_job_sent_long_ago_and_never_returned(self):
        self.ask("L010")
        old = time.strftime("%Y%m%d_%H%M%S", time.localtime(time.time() - post.STALE - 60))
        self.s.patch_job("vL010", sent=old, say=lend.SENT)
        self.steps()
        self.assertEqual(self.failed(), [("vL010", "failed", "交給雲端之後一直沒有回來，再請它唸一次")])

    def test_the_little_program_runs_from_where_the_helper_stands(self):
        """背景的 Claude 待在 work/post，只准跑 ./post …：真的這樣跑一次，跟直接叫是同一個結果。"""
        self.ask("L010")
        self.steps(2)
        oid = self.trip()["id"]
        r = subprocess.run(["./post", "look", oid], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=self.p.base)
        self.assertEqual((r.returncode, r.stdout.decode("utf-8")), self.tool("look", oid))
        for bad in (["look", "../" + oid], ["look", "20270101_000000"], ["rm", oid], ["--at", "/tmp", "look", oid], []):
            r = subprocess.run(["./post", *bad], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=self.p.base)
            self.assertEqual(r.returncode, 2, bad)
        self.assertEqual(sorted(os.listdir(os.path.join(self.p.base, oid))), ["next.json", "order_%s.zip" % oid, "remove.json"], "亂打的指令不會留下東西")

    def test_old_packs_are_cleared(self):
        for k in range(post.KEEP + 2):
            os.makedirs(os.path.join(self.p.base, "2027010%d_000000" % (k + 1)))
        self.p.close({}, {"id": "20270109_000000"}, "測試")
        left = sorted(d for d in os.listdir(self.p.base) if d != "post")
        self.assertEqual(left, ["2027010%d_000000" % (k + 1) for k in range(2, post.KEEP + 2)])


@unittest.skipIf(os.name == "nt", "用 sh 寫的假 claude")
class HandTest(unittest.TestCase):
    """真的那個 Hand，對一支假的 claude：看它怎麼開、怎麼問、怎麼收。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.log = os.path.join(self.tmp.name, "calls.txt")
        exe = os.path.join(self.tmp.name, "claude")
        with open(exe, "w", encoding="utf-8") as f:
            f.write("""#!/bin/sh
echo "$PWD|${CLAUDECODE:-no}|${ANTHROPIC_BASE_URL:-no}|${KEEP_ME:-no}|$*" >> "%s"
case "$1" in
  --bg) if [ -f "%s/untrusted" ]; then echo "Workspace not trusted. Run claude in this directory once" >&2; exit 1; fi
        echo "Starting background service…" >&2; echo "backgrounded · 2555a40b · $3"; echo "  claude agents             list sessions";;
  agents) cat "%s/agents.json";;
  --cloud) if [ "$2" = "cse_GONE" ]; then echo "Error: failed to send message to cloud session $2: Session not found: $2" >&2; exit 1; fi
           if [ "$2" = "cse_ODD" ]; then echo "Error: failed to send message to cloud session $2: rate limited, try later" >&2; exit 1; fi
           echo "Sent to cloud session."; echo "Session ID: $2";;
  logs) printf '\\033[1mAPI Error\\033[0m: usage limit reached\\n';;
  stop) echo "stopped $2";;
  rm) echo "removed $2";;
esac
""" % (self.log, self.tmp.name, self.tmp.name))
        os.chmod(exe, 0o755)
        self.cfg = config.load("沒有這個檔")
        self.cfg["voice"] = {**self.cfg["voice"], "claude": exe, "post_model": "haiku"}
        self.hand = post.Hand(self.cfg)
        for k in ("CLAUDECODE", "ANTHROPIC_BASE_URL", "KEEP_ME"):
            self.addCleanup(os.environ.__setitem__, k, os.environ[k]) if k in os.environ else self.addCleanup(os.environ.pop, k, None)

    def calls(self):
        with open(self.log, encoding="utf-8") as f:
            return [x.split("|") for x in f.read().splitlines()]

    def say(self, rows):
        with open(os.path.join(self.tmp.name, "agents.json"), "w", encoding="utf-8") as f:
            json.dump(rows, f)

    def test_start_ask_stop(self):
        os.environ.update(CLAUDECODE="1", ANTHROPIC_BASE_URL="http://127.0.0.1:9", KEEP_ME="yes")
        sid = self.hand.start("Shotdesk 送單 X", "做這件事", post.SEND_TOOLS, self.tmp.name)
        self.assertEqual(sid, "2555a40b")
        cwd, code, base, keep, args = self.calls()[0]
        self.assertEqual((os.path.realpath(cwd), code, base, keep), (os.path.realpath(self.tmp.name), "no", "no", "yes"), "主機是被某一場 Claude 對話開起來的時候，不沿用那一場的連線")
        self.assertEqual(args, "--bg -n Shotdesk 送單 X --model haiku --disable-slash-commands --allowedTools %s --permission-mode dontAsk 做這件事" % ",".join(post.SEND_TOOLS))
        self.assertNotIn("--dangerously", args)

        self.say([{"id": "aaaa0000", "kind": "interactive", "status": "busy"}, {"id": sid, "kind": "background", "status": "busy", "state": "working"}])
        self.assertTrue(self.hand.alive(sid))
        self.say([{"id": sid, "kind": "background", "status": "idle", "state": "done"}])
        self.assertFalse(self.hand.alive(sid))
        self.say([])
        self.assertFalse(self.hand.alive(sid))
        with open(os.path.join(self.tmp.name, "agents.json"), "w") as f:
            f.write("不是 JSON")
        self.assertTrue(self.hand.alive(sid), "問不到就當作還在，下一圈再問")

        self.assertEqual(self.hand.tail(sid), "API Error: usage limit reached")
        self.hand.stop(sid)
        self.hand.stop("")
        self.assertEqual([c[4] for c in self.calls()[-2:]], ["stop " + sid, "rm " + sid], "只關自己開的那一個")

    def test_tell_the_room(self):
        self.hand.tell("cse_ROOM", "/clear")
        self.hand.tell("cse_ROOM", "照 setup/lend_cloud.md 錄")
        self.assertEqual([c[4] for c in self.calls()], ["--cloud cse_ROOM -p /clear", "--cloud cse_ROOM -p 照 setup/lend_cloud.md 錄"], "傳到就回來，不等它做完")
        for room, why in (("cse_GONE", post.GONE), ("cse_ODD", "rate limited, try later")):      # 2027-01-01 實測：不存在的號碼，claude 結束碼 1，印的就是這個格式
            with self.assertRaises(proc.Dead) as e:
                self.hand.tell(room, "/clear")
            self.assertEqual(str(e.exception), why, "只講原因，號碼不用再唸一次")

    def test_says_why_it_cannot_start(self):
        open(os.path.join(self.tmp.name, "untrusted"), "w").close()
        with self.assertRaises(proc.Dead) as e:
            self.hand.start("x", "y", post.TAKE_TOOLS, self.tmp.name)
        self.assertIn("還不認得 Shotdesk 放資料的資料夾", str(e.exception))
        self.cfg["voice"]["claude"] = os.path.join(self.tmp.name, "沒有這支")
        if not post.Hand(self.cfg).exe():             # 這台真的有裝 claude 的話，它會去找那一支
            with self.assertRaises(proc.Dead):
                post.Hand(self.cfg).start("x", "y", post.TAKE_TOOLS, self.tmp.name)


if __name__ == "__main__":
    unittest.main()

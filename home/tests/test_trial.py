# -*- coding: utf-8 -*-
"""試跑：都順、當機後換設定、太慢就比小一號的給你看、壞了一樣還是把後面試完、東西沒裝齊就說缺什麼。引擎和聲音是替身，其他是真的。"""
import contextlib
import io
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    import media
    READY = bool(shutil.which("ffmpeg") or media.tool("ffmpeg"))
except Exception:
    READY = False
import config  # noqa: E402
import core  # noqa: E402
import machine  # noqa: E402
import models  # noqa: E402
import parts  # noqa: E402
import proc  # noqa: E402
from store import Store  # noqa: E402

if READY:
    import fakes
    import trial
    from fakes import Engine, Voices, Writer

OK = [("影片引擎", True, "", "tool"), ("模型：影片主線", True, "", "model"), ("顯示卡", True, "NVIDIA GeForce RTX 5060 Ti，16 GB", "machine"), ("記憶體", True, "32 GB", "machine")]


class Checker:
    """假的檢查和修片。fix 是修完會記在那支上的東西。"""

    def __init__(self, test):
        self.test = test

    def one(self, tid):
        return self.test.checks

    def repair(self, tid):
        s, new = self.test.e.store, tid + "_fix01"
        self.test.sent = media.count(s.media_path(tid)), s.take(tid)
        if self.test.fix["did"]:
            out = s.media_path(tid).replace(tid, new)
            shutil.copy(s.media_path(tid), out)
            s.add_media(new, "video", out, type="video/mp4")
        s.patch_take(tid, fix={"id": new if self.test.fix["did"] else "", **self.test.fix})


@unittest.skipUnless(READY, "這台電腦還沒裝剪接工具")
class TrialTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.was, core.R["sizes"]["9:16"] = core.R["sizes"]["9:16"], [96, 160]
        self.cfg = config.load(os.path.join(self.tmp.name, "config.json"))
        self.cfg["base"] = self.tmp.name
        fakes.stock(self.cfg)
        self.v, self.w, self.have, self.rows, self.slow = Voices(), Writer(), set(), OK, {}
        self.checks = [{"key": "face", "level": "ok", "text": "臉"}, {"key": "hand", "level": "warn", "text": "手"}]
        self.fix = {"did": [{"key": "color", "text": "顏色拉回來"}], "not": []}

    def tearDown(self):
        core.R["sizes"]["9:16"] = self.was
        self.tmp.cleanup()

    def engine(self, cfg, store):
        """會記住記憶體設定的假引擎；slow 讓某一種模型看起來很慢。"""
        t = self

        class E(Engine):
            def step_down(self):
                self.level += 1
                store.set("memory_level", self.level)

            def run(self, graph, on=None):
                name = next((x["inputs"]["unet_name"] for x in graph.values() if x["class_type"] == "UNETLoader"), "")
                t.used.append(name)
                if t.broken and t.broken in name:
                    self.up = False
                    raise proc.Dead("假裝記憶體不夠")
                return super().run(graph, on)
        self.e = E(cfg.path("work"))
        self.e.store = store
        self.e.die, self.e.hate = self.die, self.hate
        return self.e

    def go(self, die=0, broken="", ram=32, count=3, hate=""):
        self.die, self.broken, self.used, self.hate, out = die, broken, [], hate, io.StringIO()
        self.mine = dict(self.cfg["models"])
        real = trial.Trial.shoot

        def shoot(me, scene, what, n, small=False, fast=""):
            r = real(me, scene, what, n, small, fast)
            return {**r, "per": self.slow["fast" if fast else "small" if small else "main"]} if self.slow and r["n"] else r
        with mock.patch.object(parts, "report", lambda cfg: self.rows), mock.patch.object(parts, "missing", lambda cfg, k: [] if k in self.have else ["缺"]), \
                mock.patch.object(machine, "memory", lambda: {"total": ram, "free": ram * 0.2, "limit": ram * 2, "left": ram}), mock.patch.object(trial.Trial, "shoot", shoot), contextlib.redirect_stdout(out):
            code = trial.main(self.cfg, (self.engine, lambda c, s: self.v, lambda c, s: self.w), count, Checker(self))
        s = Store(self.cfg.path("data"))
        self.kept = {k: s.get(k) for k in ("trial", "memory_level")}
        self.assertEqual(self.cfg["models"], self.mine)                          # 試歸試，用哪一顆還是你選的那顆
        s.db.close()
        return code, out.getvalue()

    def files(self):
        top = self.cfg.path("data", "..", "trial")
        return sorted(f for d in os.listdir(top) for f in os.listdir(os.path.join(top, d)) if f[0].isdigit()) if os.path.isdir(top) else []

    def test_all_good(self):
        code, out = self.go()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.files(), ["1 播報.wav", "2 吸氣.wav", "2 小聲.wav", "2 照注音.wav", "3 靜圖.png", "4 影片第 1 支.mp4", "4 影片第 2 支.mp4", "4 影片第 3 支.mp4", "7 修片前（故意弄黃的）.mp4", "7 修片後.mp4"])
        for word in ("聽台詞有沒有唸錯字，字都對", "影片第 1 支，", "（含第一次把模型搬進來）", "看了 2 項，1 項要你看", "修片，故意弄黃的那支拉回來了，修一支花 ", "3 支都跑得完，先不用買 64GB", "記憶體最多用到 26 GB（共 32 GB）"):
            self.assertIn(word, out)
        self.assertNotIn("不行", out)
        self.assertIn("結果（影片用的是 H3 主線）", out)
        self.assertEqual((self.kept["memory_level"], self.kept["trial"]["main"]["n"], self.kept["trial"]["model"], self.kept["trial"]["better_small"]), (0, 3, "H3 主線", False))
        self.assertFalse(self.e.up or self.v.up or self.w.up)                     # 試完模型都要收掉
        self.assertTrue(all("fl2va" in n or "flux" in n for n in self.used))
        self.assertEqual((self.sent[0], self.sent[1]["where"]["cam"]), (self.sent[1]["frames"], "A"), "弄黃的那支格數要跟原本一樣，修片才對得起來")

    def test_mend_does_not_work(self):
        """修片的小模型沒裝，或沒修回來：講得出來，其他的照試，片子一樣拍得成。"""
        self.fix = {"did": [], "not": [{"key": "", "text": "修補用的小模型還沒裝，這支沒修"}]}
        code, out = self.go(count=1)
        self.assertEqual((code, self.kept["trial"]["main"]["n"]), (1, 1))
        self.assertIn("修片：修補用的小模型還沒裝，這支沒修。片子照樣拍得成", out)
        self.assertNotIn("7 修片後.mp4", self.files())

    def test_crash_then_ok(self):
        code, out = self.go(die=2, count=2)                                      # 出靜圖就先當一次，影片又當一次
        self.assertEqual(code, 1, out)
        self.assertIn("出一張靜圖：", out)
        self.assertIn("影片第 2 支", out)
        self.assertIn("中途當過 1 次", out)
        self.assertEqual((self.kept["memory_level"], self.kept["trial"]["falls"] if "falls" in self.kept["trial"] else self.kept["trial"]["main"]["falls"]), (1, 1))

    def test_main_dead_small_ok(self):
        self.have = {"small"}
        code, out = self.go(broken="fl2va_pruned_int8")
        self.assertEqual(code, 1)
        self.assertIn("影片第 1 支：連當 3 次", out)
        self.assertIn("H3 主線在這台跑不完，小一號的可以。要換的話：打開分鏡桌的進階設定，兩個影片的位子都選「H3 小一號」", out)
        self.assertIn("結果（影片用的是 H3 小一號）", out)
        self.assertEqual((self.kept["trial"]["better_small"], self.kept["memory_level"]), (True, 0))     # 換設定救不了，就不要留著最省的設定

    def test_main_dead_no_small(self):
        code, out = self.go(broken="fl2va")
        self.assertIn("可以試的：點「3 下載模型」，打 small 按 Enter 換成小一號", out)
        self.assertEqual((code, self.kept["trial"]["better_small"], self.kept["trial"]["per"]), (1, False, 0))

    def test_slow(self):
        self.slow = {"main": 22, "small": 9, "fast": 4}
        code, out = self.go(count=2)
        self.assertIn("可以試的：點「3 下載模型」，打 small 換成小一號，或打 turbo 抓加速外掛，抓完再點一次「試跑」", out)
        self.have = {"flash"}
        self.assertIn("打 small 換成小一號，抓完再點一次", self.go(count=2)[1])      # 已經有一種快速預覽，就不用再叫他抓另一種
        self.have = {"small", "turbo", "flash"}
        code, out = self.go(count=2)
        self.assertEqual((code, self.kept["trial"]["better_small"], self.kept["trial"]["per"], self.kept["trial"]["small"]["per"]), (0, True, 22, 9))      # 主線還是能跑，所以照它的時間算，小一號的列在旁邊給你比
        self.assertIn("一支 5 秒的片大約 22.0 分鐘", out)
        self.assertIn("小一號的 9.0 分鐘", out)
        self.assertIn("H3 主線在這台太慢，小一號的可以", out)
        for name in ("HyperFlow", "加速外掛"):
            self.assertIn("快速預覽版（%s，含換模型）4.0 分鐘" % name, out)
        self.assertEqual([(f["by"], f["n"]) for f in self.kept["trial"]["fast"]], [("flash", 1), ("turbo", 1)])
        self.assertIn("6 快速預覽（HyperFlow）第 1 支.mp4", self.files())

    def test_his_own_choice(self):
        """選的不是主線：就試那一顆，不會拿小一號的來比，也不會叫你換。"""
        models.choose(self.cfg, "fl", "small")
        fakes.stock(self.cfg, "small")
        self.have, self.slow = {"small"}, {"main": 22}
        code, out = self.go(count=2)
        self.assertIn("結果（影片用的是 H3 小一號）", out)
        self.assertIn("一支超過 15 分鐘，一個晚上拍不了幾支。可以試的：點「3 下載模型」，打 turbo 抓加速外掛", out)
        self.assertNotIn("要換的話", out)
        self.assertEqual((self.kept["trial"]["small"], [n for n in self.used if "fl2va" in n and "small" not in n and "w6a8" not in n]), (None, []))

    def test_quick_dead(self):
        """快速預覽跑不起來：講得出來，不拿別種頂替，不影響主模型的結論，記憶體設定也不動。"""
        self.have = {"flash", "turbo"}
        code, out = self.go(count=1, hate="HyperFlowLoader")
        self.assertEqual((code, self.kept["memory_level"], self.kept["trial"]["main"]["n"]), (1, 0, 1), out)
        self.assertEqual([(f["by"], f["n"]) for f in self.kept["trial"]["fast"]], [("flash", 0), ("turbo", 1)])
        self.assertIn("快速預覽（HyperFlow）第 1 支：假裝當機", out)
        self.assertIn("快速預覽版（加速外掛，含換模型）", out)
        self.assertNotIn("快速預覽版（HyperFlow", out)

    def test_ear(self):
        """耳朵聽到怪的會說是哪個字；耳朵沒裝好要講，但是片子照拍。"""
        self.v.listen = lambda items, split=None: {"rows": [{"miss": [0], "more": [3], "heard": ""}]}
        self.assertIn("聽台詞有沒有唸錯字，「清、今」可能唸錯", self.go(count=1)[1])
        self.v.listen = lambda items, split=None: None
        code, out = self.go(count=1)
        self.assertEqual((code, self.kept["trial"]["main"]["n"]), (1, 1))
        self.assertIn("聽台詞有沒有唸錯字：沒聽成。台詞照樣會唸", out)

    def test_voice_and_writer_dead(self):
        self.w.dead, self.v.line = True, mock.Mock(side_effect=proc.Dead("聲音開不起來"))
        code, out = self.go(count=1)
        self.assertEqual(code, 1)
        for word in ("表演聲音（播報）：聲音開不起來", "本地副導（中文動作翻成英文）：副導開不起來", "影片第 1 支，", "不行的有：表演聲音（播報）、表演聲音（小聲講話）、表演聲音（吸一口氣）、基本聲音（照注音唸）、本地副導（中文動作翻成英文）"):
            self.assertIn(word, out)

    def test_not_installed(self):
        self.rows = [("影片引擎", False, "找不到 x", "tool"), ("模型：影片主線", False, "缺 首尾幀版（21.0 GB）", "model")] + OK[2:]
        code, out = self.go()
        self.assertEqual((code, self.files(), self.kept["trial"]), (2, [], None))
        self.assertIn("先點「2 安裝工具」", out)
        self.rows = [OK[0], ("模型：影片主線", False, "缺 首尾幀版（21.0 GB）", "model")] + OK[2:]
        self.assertIn("先點「3 下載模型」", self.go()[1])


class PartsTest(unittest.TestCase):
    def test_lists(self):
        """清單上每一樣都要找得到該放哪，放好了就算有，抓到一半的不算。"""
        with tempfile.TemporaryDirectory() as tmp:
            cfg = config.load("沒有這個檔")
            cfg["base"] = tmp
            self.assertTrue(all(not ok for _, ok, _ in parts.tools(cfg)))
            self.assertTrue(all(gone for _, gone in parts.models(cfg)))
            with mock.patch.object(parts.metadata, "version", lambda name: "1" if name == "pypinyin" else (_ for _ in ()).throw(parts.metadata.PackageNotFoundError(name))):
                self.assertEqual([p for _, ok, p in parts.packages() if ok], ["pypinyin"])
                self.assertIn(("聽台詞有沒有唸錯字", False, "還沒裝 sherpa-onnx", "tool"), parts.report(cfg))
            for _, _, p in parts.tools(cfg):
                os.makedirs(os.path.dirname(p), exist_ok=True)
                open(p, "w").close()
            for f in parts.table("models.json")["files"]:
                if f.get("ollama"):
                    p = cfg.path("models", "ollama", "manifests", "registry.ollama.ai", "library", *f["ollama"].split(":"))
                else:
                    p = cfg.path(f["place"], f["to"], (f.get("path") or f.get("url") or f["match"].replace("*", "x")).split("/")[-1])
                os.makedirs(os.path.dirname(p), exist_ok=True)
                shared = os.path.isfile(p)                                     # 有些檔兩組共用，第二組就不用再抓
                open(p + ".part", "w").close()
                if not f.get("ollama") and not shared:
                    self.assertTrue(parts.missing(cfg, f["set"]), f["what"])
                os.replace(p + ".part", p)
            self.assertTrue(all(ok for _, ok, _ in parts.tools(cfg)))
            self.assertEqual([gone for _, gone in parts.models(cfg)], [[] for _ in parts.models(cfg)])
            for n in parts.table("tools.json")["nodes"]:                       # 模型在、它要的引擎外掛沒裝好，也算缺
                self.assertEqual(parts.missing(cfg, n["set"]), ["引擎外掛 " + n["name"]])
                p = cfg.path("work", "custom_nodes", n["name"], "installed-version.txt")
                os.makedirs(os.path.dirname(p))
                open(p, "w").close()
                self.assertEqual(parts.missing(cfg, n["set"]), [])


if __name__ == "__main__":
    unittest.main()

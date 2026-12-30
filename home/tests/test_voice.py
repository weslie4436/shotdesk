# -*- coding: utf-8 -*-
"""數字要唸得像台灣人；呼吸要從「呼吸＋一句話」切得出來，而且不能帶到字。引擎是替身，聲音是算出來的。"""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
import config
import core
import media
import voice
from store import Store

SAY = {
    "2026年12月29日": "二零二六年十二月二十九日",
    "今天下午3點15分，附近200多戶停水": "今天下午三點十五分，附近兩百多戶停水",
    "0800-123-456": "零八零零一二三四五六",
    "打0912-345-678": "打零九一二三四五六七八",
    "氣溫25.5度，降雨機率80%": "氣溫二十五點五度，降雨機率百分之八十",
    "一張NT$1,200": "一張一千兩百元",
    "大概1/2的人": "大概二分之一的人",
    "2:30開始": "兩點三十分開始",
    "第2次": "第二次",
    "2個便當": "兩個便當",
    "2萬人": "兩萬人",
    "110報案": "一一零報案",
    "2,000元": "兩千元",
    "漲了1.5倍": "漲了一點五倍",
    "等5~10分鐘": "等五到十分鐘",
    "3-5天": "三到五天",
    "7-11門口": "seven eleven門口",
    "7-11點營業": "七到十一點營業",
    "101大樓": "一零一大樓",
    "台北101": "台北一零一",
    "打119": "打一一九",
    "165反詐騙": "一六五反詐騙",
    "撥1999": "撥一九九九",
    "100%": "百分之百",
    "2月2日": "二月二日",
    "2點2分": "兩點兩分",
    "2點25分": "兩點二十五分",
    "2樓": "二樓",
    "20萬2千": "二十萬兩千",
    "12位": "十二位",
    "22000": "兩萬兩千",
    "108課綱": "一零八課綱",
    "民國115年": "民國一百一十五年",
    "-5度": "零下五度",
    "＄500": "五百元",
    "2號": "二號",
    "2名男子": "兩名男子",
    "2死3傷": "兩死三傷",
    "2年前": "兩年前",
    "2年級": "二年級",
    "第2年": "第二年",
    "2億元": "兩億元",
    "2成": "兩成",
    "2度就業": "二度就業",
    "2手車": "二手車",
    "12/25": "十二月二十五日",
    "1/2開工": "一月二日開工",
    "2元": "兩元",
    "2戶": "兩戶",
    "119輛車": "一百一十九輛車",
    "收到110元": "收到一百一十元",
    "2分之1": "二分之一",
    "102年": "一百零二年",
    "22個": "二十二個",
    "2位來賓": "兩位來賓",
}


class Numbers(unittest.TestCase):
    def test_numbers(self):
        for text, want in SAY.items():
            self.assertEqual(voice.aloud(text), want, text)

    def test_bopomofo_marks_stay(self):
        self.assertEqual(voice.aloud("校長[:ㄓㄤ3]有2個"), "校長[:ㄓㄤ3]有兩個")


SR = voice.SR


def talk(n, sec=0.2):
    """n 個字：每個字是一小段有音高的聲音，中間收小。一個字拉很長就是「啊——」。"""
    t = np.arange(int(SR * sec)) / SR
    one = sum(np.sin(2 * np.pi * 190 * k * t) / k for k in range(1, 8)) * np.sin(np.pi * np.minimum(t / sec / 0.9, 1)) ** 2 * 0.2
    return np.tile(one, n).astype(np.float32)


def air(sec, loud=0.02, seed=1):
    """一口氣：沒有音高的沙沙聲，慢慢起來、慢慢收掉。"""
    n = int(SR * sec)
    return (np.random.RandomState(seed).randn(n) * np.hanning(n) * loud).astype(np.float32)


def hush(sec):
    return np.zeros(int(SR * sec), np.float32)


def join(*x):
    return np.concatenate(x)


def seconds(x):
    return None if x is None else round(len(x) / SR, 1)


class Breath(unittest.TestCase):
    def test_only_the_breath_is_left(self):
        x = voice.breath_of(join(air(0.6), hush(0.2), talk(8)), -22)
        self.assertTrue(0.4 < len(x) / SR < 0.8, seconds(x))
        self.assertLess(voice.look(x)[1].max(), 0.5)                                       # 切出來的那段沒有人在講話
        self.assertLess(media.loud(x[:, None]), -26)                                       # 比話小聲

    def test_sigh_may_have_a_tone(self):
        x = join(talk(1, 0.9), hush(0.4), talk(9))                                         # 「啊——」嘆氣有音高
        self.assertTrue(0.6 < len(voice.breath_of(x, -22, 9, True)) / SR < 1.1)
        self.assertIsNone(voice.breath_of(x, -22, 9))                                      # 要的是吸氣就不行，吸氣沒有音高
        self.assertIsNone(voice.breath_of(join(talk(4), hush(0.4), talk(5)), -22, 9, True))      # 講到一半停下來，前半句不是嘆氣

    def test_pant_keeps_every_breath(self):
        x = voice.breath_of(join(air(0.4), hush(0.15), air(0.4, seed=3), hush(0.15), air(0.4, seed=4), hush(0.1), talk(8)), -22)
        self.assertTrue(1.2 < len(x) / SR < 1.7, seconds(x))

    def test_grunt_before_the_breath_is_dropped(self):
        x = voice.breath_of(join(talk(1, 0.4), hush(0.5), air(0.6), hush(0.3), talk(8)), -22)      # 「嗯」一聲才吸氣：只要吸氣
        self.assertTrue(0.4 < len(x) / SR < 0.8, seconds(x))
        self.assertLess(voice.look(x)[1].max(), 0.5)

    def test_forgot_to_breathe(self):
        self.assertIsNone(voice.breath_of(talk(9), -22))                                   # 一開口就是話
        self.assertIsNone(voice.breath_of(join(talk(4), hush(0.3), talk(5)), -22))         # 中間停一下，前半句不是呼吸
        self.assertIsNone(voice.breath_of(join(air(0.1), hush(0.2), talk(9)), -22))        # 太短，聽不出來
        self.assertIsNone(voice.breath_of(hush(3), -22))
        self.assertIsNone(voice.breath_of(hush(0.1), -22))

    def test_noise_long_before_is_dropped(self):
        x = voice.breath_of(join(air(0.3), hush(0.6), air(0.5, seed=2), hush(0.15), talk(8)), -22)
        self.assertTrue(0.3 < len(x) / SR < 0.7, seconds(x))


class Shake(unittest.TestCase):
    def test_shake(self):
        """坐在按摩椅上：一秒抖十來下，每一下都不一樣；字沒有掉，只會變長一點。"""
        t = np.arange(SR * 6) / SR
        x = join(np.sin(2 * np.pi * 200 * t).astype(np.float32) * 0.3, hush(0.05), talk(12))
        y = voice.shake(x, 1)
        self.assertTrue(np.isfinite(y).all() and np.abs(y).max() <= np.abs(x).max() * 1.05)
        self.assertTrue(len(x) <= len(y) < len(x) * 1.25, (seconds(x), seconds(y)))
        self.assertTrue(np.array_equal(y, voice.shake(x, 1)))
        self.assertNotEqual(len(y), len(voice.shake(x, 2)))
        e = np.abs(y[SR:SR * 5]).reshape(-1, 120).max(1)                                    # 平平的一個長音，抖完要看得出一秒幾下
        f = np.abs(np.fft.rfft((e - e.mean()) * np.hanning(len(e))))
        at = np.fft.rfftfreq(len(e), 120 / SR)[f.argmax()]
        self.assertTrue(9 < at < 14, at)
        beats = [k for k in range(1, len(e) - 1) if e[k - 1] < e[k] >= e[k + 1] and e[k] > e.mean()]
        self.assertGreater(np.std(np.diff(beats)), 0.5)                                     # 太整齊就變成機器的顫音


class Takes(unittest.TestCase):
    """一句話叫哪顆模型唸幾次、呼吸跟誰一起生。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        cfg = config.load("沒有這個檔")
        cfg["base"] = self.tmp.name
        self.store = Store(cfg.path("data"))
        self.v, self.asked = voice.Voices(cfg, self.store), []
        self.v.ask_acting = lambda text, say, cfg_, ref, seed: self.asked.append(("acting", text, seed, ref and ref["key"])) or self.sound(text)
        self.v.ask_basic = lambda text, ref, seed: self.asked.append(("basic", text, seed, ref["key"])) or talk(10)
        self.breaths = [True] * 9

    def tearDown(self):
        self.store.db.close()
        self.tmp.cleanup()

    def sound(self, text):
        if text[0] not in "([" or text.startswith("(whisper"):
            return talk(len(text))
        return join(air(0.6), hush(0.2), talk(8)) if self.breaths.pop(0) else talk(8)

    def line(self, **l):
        return {"id": "L010", "kind": "say", "who": "ACT01", "text": "清潔隊今天起調整時間。", "how": "anchor", "at": 1.0, "dur": 2.0, **l}

    def test_acting_twice(self):
        got = [m["by"] for _, m in self.v.line(self.line(), {"id": "ACT01", "sex": "F", "age": 31})]
        self.assertEqual(got, ["acting", "acting"])
        self.assertTrue(self.store.media_path("ACT01_M01"))                                # 沒有錄音：先編一個，存起來，選角板聽得到
        self.assertEqual({a[3] for a in self.asked[1:]}, {"ACT01_M01"})
        n = len(self.asked)
        list(self.v.line(self.line(), {"id": "ACT01", "sex": "F", "age": 31}, 2))
        self.assertEqual(len(self.asked), n + 2)                                           # 第二次不用再編
        self.assertEqual(len({a[2] for a in self.asked[1:]}), 4)                           # 每個版本的種子都不同

    def test_pick_a_voice(self):
        """選角板編了三個，他挑第二個：每句都照第二個。編的聲音不算「錄了這種語氣」，也不能商用。"""
        who = {"id": "ACT02", "sex": "M", "age": 62}
        self.assertEqual([self.v.invent(who) for _ in range(3)], ["ACT02_M01", "ACT02_M02", "ACT02_M03"])
        self.assertEqual(len({a[2] for a in self.asked}), 3)                               # 三個不同的人
        self.assertTrue(all(m["nc"] and m["dur"] > 0 for m in self.store.media("ACT02_M", "voice")))
        self.assertEqual(self.v.ref(who, "chat")[0]["key"], "ACT02_M01")                   # 還沒挑：用第一個，不會再編
        ref, same = self.v.ref({**who, "voice": {"chat": "ACT02_M02"}}, "chat")
        self.assertEqual((ref["key"], ref["nc"], same, len(self.asked)), ("ACT02_M02", True, False, 3))
        mine = os.path.join(self.tmp.name, "data", "library", "ACT02", "ACT02_anchor_Rabc.wav")
        voice.media.save(mine, talk(12), SR)
        self.store.add_media("ACT02_anchor_Rabc", "voice", mine)
        ref, same = self.v.ref({**who, "voice": {"anchor": "ACT02_anchor_Rabc", "chat": "ACT02_M02"}}, "anchor")
        self.assertEqual((ref["key"], ref["nc"], same), ("ACT02_anchor_Rabc", False, True))

    def test_situations(self):
        """按摩椅上：唸完要加震動，別種不加。情境沒有自己的錄音，播報分神照播報那段學，其他照講話那段學。"""
        who = {"id": "ACT03", "sex": "F", "age": 31, "voice": {}}
        for k in ("anchor", "chat"):
            p = os.path.join(self.tmp.name, "data", "library", "ACT03", "ACT03_%s_Rabc.wav" % k)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            voice.media.save(p, talk(12), SR)
            self.store.add_media("ACT03_%s_Rabc" % k, "voice", p)
            who["voice"][k] = "ACT03_%s_Rabc" % k
        self.assertEqual({k: self.v.ref(who, k)[0]["key"].split("_")[1] for k in ("stray", "polite", "threat", "jolt", "ache", "whisper")},
                         {"stray": "anchor", "polite": "chat", "threat": "chat", "jolt": "chat", "ache": "chat", "whisper": "anchor"})
        with mock.patch.object(voice, "shake", wraps=voice.shake) as s:
            for how in ("chat", "ache", "jolt"):
                got = list(self.v.line(self.line(how=how), who))
                self.assertEqual([m["by"] for _, m in got], ["acting", "acting"] + ["basic"] * (how == "chat"), how)      # 情境沒有自己的錄音，不多唸基本聲音
                self.assertEqual(s.call_count, 2 if how == "jolt" else 0, how)
        self.assertNotEqual(*[c.args[1] for c in s.call_args_list])                         # 兩個版本震得不一樣

    def test_marks_go_to_basic(self):
        got = list(self.v.line(self.line(text="校長說好。", spell="校長[:ㄓㄤ3]說好。"), {"id": "ACT01", "sex": "F", "age": 31}))
        self.assertEqual([m["by"] for _, m in got], ["acting", "acting", "basic"])
        self.assertTrue(all("[:" not in a[1] for a in self.asked if a[0] == "acting"))
        self.assertIn("[:ㄓㄤ3]", self.asked[-1][1])
        self.assertTrue(all(m["nc"] for _, m in got))                                      # 底子是編的聲音，基本聲音學它也算非商用

    def test_breath_comes_with_words(self):
        self.breaths = [False, True, False, True]
        near = self.line(text="水公司說，最快要到半夜才修得好。")
        got = list(self.v.line({**self.line(kind="breath", text="吸一口氣"), "beside": near}, {"id": "ACT01", "sex": "F", "age": 31}))
        self.assertEqual(len(got), 2)
        said = [a[1] for a in self.asked[1:]]
        self.assertEqual(said, ["(inhales) 水公司說最快要到半夜才修得好。", "[深吸一口气] 水公司說最快要到半夜才修得好。"] * 2)
        self.assertTrue(all(len(x) / SR < 1 for x, _ in got))

    def test_sigh_stays_with_its_line(self):
        """嘆氣跟台詞一口氣演完，不切：切開再接，導演兩段都說不像。沒嘆到氣的不算，換一次。"""
        self.breaths = [False, True, False, True]
        l = self.line(text="好，等我五分鐘。", how="tired", lead="嘆氣")
        got = list(self.v.line(l, {"id": "ACT01", "sex": "F", "age": 31}))
        self.assertEqual([m["by"] for _, m in got], ["acting", "acting"])
        self.assertEqual([a[1] for a in self.asked[1:]], ["(sigh) 好，等我五分鐘。"] * 4)
        self.assertEqual(len({a[2] for a in self.asked[1:]}), 4)
        self.assertTrue(all(len(x) / SR > 2 for x, _ in got), [seconds(x) for x, _ in got])      # 話還在，沒被切掉
        self.assertEqual(core.said_text(l), "（嘆氣）好，等我五分鐘。")
        self.assertEqual(core.said_text({**l, "kind": "breath"}), "好，等我五分鐘。")
        self.breaths = [False] * 6
        self.assertEqual(len(list(self.v.line(l, {"id": "ACT01", "sex": "F", "age": 31}))), 1)      # 六次都直接開口，給最後那次

    def test_follow_his_own_acting(self):
        """AI 演得不自然，他自己演一次：整段錄音交出去，換成角色的聲音。頭尾的空白不要，中間的停頓要留著。"""
        sent, me = [], os.path.join(self.tmp.name, "me.wav")
        self.v.send = lambda path, f, files: sent.append((path, f, files)) or talk(10)
        media.save(me, join(hush(1), talk(4), hush(0.6), talk(4), hush(1)), SR)
        (x, m), = self.v.alike(self.line(text="清潔隊今天調整2次。"), {"id": "ACT01", "sex": "F", "age": 31}, me)
        self.assertEqual((m["by"], m["nc"]), ("alike", True))
        path, f, files = sent[0]
        self.assertEqual((path, f["text"], f["ref_text"]), ("/v1/audio/convert", "清潔隊今天調整兩次。", voice.HOW["chat"]["read"]))
        self.assertTrue(2.2 < len(files["source"][1]) / 2 / SR < 2.5)
        self.assertNotEqual(files["source"][1], files["ref_audio"][1])
        self.assertNotIn("seed", f)
        for again in (1, 2):
            list(self.v.alike(self.line(text="好"), None, me, again))
        self.assertEqual([(s[1]["seed"], s[1]["top_k"]) for s in sent[1:]], [(43, 20), (44, 20)])  # 再按一次才會不一樣
        media.save(me, hush(2), SR)
        with self.assertRaisesRegex(RuntimeError, "聽不到聲音"):
            list(self.v.alike(self.line(), None, me))
        list(self.v.alike(self.line(kind="breath", text="嘆氣"), None, self.store.media_path("ACT01_M01")))
        self.assertNotIn("text", sent[-1][1])                                              # 呼吸沒有字，不要叫它唸「嘆氣」

    def test_no_breath_says_so(self):
        self.breaths = [False] * 6
        with self.assertRaisesRegex(RuntimeError, "沒有呼吸聲"):
            list(self.v.line(self.line(kind="breath", text="嘆氣"), None))
        n = len(self.asked)
        with self.assertRaisesRegex(RuntimeError, "做不出「吞口水」"):                      # 知道做不出來的，不要浪費時間試
            list(self.v.line(self.line(kind="breath", text="吞口水"), None))
        self.assertEqual(len(self.asked), n)


class Beside(unittest.TestCase):
    def pick(self, l, *say):
        lines = [{"id": i, "kind": "say", "who": w, "text": "好。", "at": a, "dur": 1.0} for i, w, a in say]
        return (core.beside({"lines": lines + [l]}, l) or {}).get("id")

    def test_beside(self):
        b = {"id": "B", "kind": "breath", "who": "", "at": 5.0, "dur": 0.7}
        self.assertEqual(self.pick(b, ("前", "甲", 3.5), ("後", "乙", 5.8)), "後")          # 吸氣是為了講下一句
        self.assertEqual(self.pick(b, ("前", "甲", 3.5), ("後", "乙", 9.0)), "前")          # 下一句還很久，就是剛講完的人
        self.assertEqual(self.pick(b, ("前", "甲", 1.0), ("後", "乙", 9.0)), "後")
        self.assertEqual(self.pick({**b, "who": "甲"}, ("前", "甲", 3.5), ("後", "乙", 5.8)), "前")
        self.assertIsNone(self.pick({**b, "who": "丙"}, ("前", "甲", 3.5)))
        self.assertIsNone(self.pick(b))


if __name__ == "__main__":
    unittest.main()

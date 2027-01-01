# -*- coding: utf-8 -*-
"""數字要唸得像台灣人；呼吸要從「呼吸＋一句話」切得出來，而且不能帶到字；唸錯字要聽得出來、換得掉。引擎是替身，聲音是算出來的。"""
import importlib.util
import os
import re
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
import alike
import config
import core
import ear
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


def hum(hz, sec, air=1.0):
    """一個人一直講話的樣子：固定的高低，字和字中間小聲一點。air 是中高音多不多。"""
    t = np.arange(int(SR * sec)) / SR
    one = sum(np.sin(2 * np.pi * hz * k * t) / k * (1 if hz * k < 2000 else air) for k in range(1, int(6000 / hz)))
    return (one * (0.6 + 0.4 * np.sin(2 * np.pi * 4 * t)) * 0.1).astype(np.float32)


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

    def test_voice_without_age(self):
        """沒填年齡的人也編得出聲音，只是不講幾歲，不會自己編一個歲數。"""
        told = []
        self.v.ask_acting = lambda text, say, cfg_, ref, seed: told.append(say) or self.sound(text)
        for age in (None, 62):
            self.v.invent({"id": "ACT02", "sex": "M", "age": age})
        self.assertEqual([re.findall(r"\d+", t) for t in told], [[], ["62"]])
        self.assertTrue(all(t.startswith("A Taiwanese man") and "Taiwanese accent" in t for t in told), told)

    def test_three_different_voices(self):
        """沒寫想要怎樣的，三個候選各往一個方向編；寫了就照他寫的。編完會量：要低的不低，換一個再編，最多三次。旁邊標的高低是量到的，不是照要求寫的。"""
        told, hz = [], []
        def ask(text, say, cfg_, ref, seed):
            told.append((say, seed))
            return hum(*(hz.pop(0) if hz else (220, 5)))
        self.v.ask_acting = ask
        who = {"id": "ACT05", "sex": "F", "age": 28}
        for k in range(3):
            self.v.invent(who, "", k)
        first = [next(s for s, _ in told if x in s) for x in ("low-pitched", "clear and bright", "soft and gentle")]
        self.assertEqual(len(set(first)), 3)
        self.assertTrue(all(s.startswith("A Taiwanese woman, about 28 years old,") and "Her voice is " in s for s in first), first)
        self.assertEqual([m["tone"] for m in self.store.media("ACT05_M", "voice")], ["偏低、穩", "偏低、咬字清楚", "偏低、軟"])      # 要它低、量到的是偏低，就寫偏低
        for hz[:], want, times, tone in (([(300, 5), (270, 5), (190, 5)], "低一點，有點沙啞", 3, "低、照你寫的"), ([(190, 5)], "低一點，有點沙啞", 1, "低、照你寫的"), ([(300, 5), (280, 5), (290, 5)], "沉", 3, "偏高、照你寫的"), ([(310, 5)], "高一點", 1, "高、照你寫的"), ([(180, 5)], "講話慢", 1, "低、照你寫的"), ([(180, 5, 0.05), (290, 5)], "講話慢", 2, "偏高、照你寫的")):
            told.clear()
            mid = self.v.invent(who, want, 0)
            self.assertEqual((len(told), len({s for _, s in told}), next(m["tone"] for m in self.store.media(mid, "voice"))), (times, times, tone), want)
            self.assertTrue(all(want in s for s, _ in told), told)
        hz[:] = [(350, 5), (340, 5), (260, 5)]                       # 工具自己編的太尖就換，像小孩；他自己寫要高的，照他的
        told.clear()
        mid = self.v.invent(who, "", 1)
        self.assertEqual((len(told), next(m["tone"] for m in self.store.media(mid, "voice"))), (3, "中等、咬字清楚"))
        hz[:] = [(350, 5), (260, 5)]
        told.clear()
        mid = self.v.invent(who, "聲音高一點，很尖", 1)
        self.assertEqual((len(told), next(m["tone"] for m in self.store.media(mid, "voice"))), (1, "高、照你寫的"))
        hz[:] = [(255, 5), (330, 5), (280, 5)]                       # 副導把他寫的拆成幾種講法：一個候選照一種，說明也寫那一種。太尖的還是換
        told.clear()
        mids = [self.v.invent(who, "屁孩一點", k, way) for k, way in enumerate((["不耐煩", "She is bratty and impatient."], ["懶散", "Her voice is lazy."]))]
        self.assertEqual([s.split("everyday voice. ")[1] for s, _ in told], ["She is bratty and impatient.", "Her voice is lazy.", "Her voice is lazy."])
        self.assertEqual([next(m["tone"] for m in self.store.media(x, "voice")) for x in mids], ["中等、不耐煩", "偏高、懶散"])
        hz.clear()
        told.clear()
        self.v.invent({"id": "ACT06", "sex": "M", "age": None}, "", 0)
        self.assertTrue(all("His voice is low-pitched" in s and "years old" not in s for s, _ in told), told)
        told.clear()
        self.v.stand_in({"id": "ACT07", "sex": "F", "age": 40})      # 沒挑過、也沒請它編：只照性別和年齡，不會全部的人都變低
        self.assertEqual([s for s, _ in told], ["A Taiwanese woman, about 40 years old, speaking Mandarin with a natural Taiwanese accent in an everyday voice."])

    def test_what_he_wants(self):
        """看得懂他要低的還是高的。寫「不要」的不亂猜。"""
        want = {"低一點，有點沙啞": "low", "沉穩": "low", "高一點，像小女生": "high", "聲音亮": "high", "有點沙啞": "", "不要太低沉": "", "不要那麼高": "", "高中老師的感覺": "", "講話慢": ""}
        self.assertEqual({k: voice.aim(k) for k in want}, want)

    def test_how_high(self):
        """量得出聲音高低，沒聲音和氣音不會亂講。"""
        self.assertEqual([voice.high(voice.tone(hum(f, 2))[0], False) for f in (180, 220, 250, 285, 320)], ["低", "偏低", "中等", "偏高", "高"])
        self.assertEqual([voice.high(voice.tone(hum(f, 2))[0], True) for f in (95, 120, 138, 160, 190)], ["低", "偏低", "中等", "偏高", "高"])
        self.assertEqual([voice.tone(x)[0] for x in (np.zeros(SR, np.float32), np.zeros(10, np.float32), np.random.default_rng(1).normal(0, 0.1, SR).astype(np.float32))], [0, 0, 0])
        self.assertEqual(voice.high(0, True), "")
        self.assertLess(voice.tone(hum(200, 2, 0.05))[1], voice.DULL["F"])                        # 悶在棉被裡的那種
        self.assertGreater(voice.tone(hum(200, 2))[1], voice.DULL["F"])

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
        self.store.add_media("ACT02_M02", "voice", self.store.media_path("ACT02_M02"), nc=True, said="湯頭很濃。")      # 這段唸的是別句話：照它自己記的字；他在網頁上改過的字優先
        self.assertEqual([self.v.ref({**who, "voice": {"chat": "ACT02_M02"}, "said": s}, "chat")[0]["text"] for s in ({}, {"chat": "湯頭好濃。"})], ["湯頭很濃。", "湯頭好濃。"])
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

    def test_his_own_words_for_a_tone(self):
        """他自己形容的語氣接在指令裡。選了別的語氣的，兩樣都要；寫到小聲的，音量也要小。沒翻成英文就用中文講。"""
        told = []
        self.v.ask_acting = lambda text, say, cfg, ref, seed: told.append((say, cfg)) or self.sound(text)
        who, chat, rush = {"id": "ACT01", "sex": "F", "age": 30, "voice": {}}, voice.HOW["chat"]["act"], voice.HOW["rush"]["act"]
        list(self.v.line(self.line(how="chat"), who))
        self.assertEqual(told[-1], (chat["say"], chat["cfg"]))
        list(self.v.line(self.line(how="chat", mood="快哭出來"), who, 0, "on the edge of tears"))
        self.assertEqual(told[-1], ("Speaking on the edge of tears.", 2.5), "平常講話那句會把情緒拉平，不要一起給")
        list(self.v.line(self.line(how="rush", mood="壓著火"), who, 0, "壓著火"))
        self.assertEqual(told[-1], (rush["say"] + " 用壓著火的語氣說話。", 2.5))
        told.clear()
        list(self.v.line(self.line(how="chat", mood="快哭出來", lead="嘆氣"), who, 0, "on the edge of tears"))
        self.assertTrue(told and all("on the edge of tears" in t for t, _ in told[1:] or told), told)
        with mock.patch.object(voice, "tidy", wraps=voice.tidy) as t:
            list(self.v.line(self.line(how="rush", mood="小聲，壓著火"), who, 0, "quietly, holding back anger"))
        self.assertEqual({c.args[1] for c in t.call_args_list}, {voice.HOW["whisper"]["db"] + 3})

    def test_he_or_she(self):
        """播報分神的指令寫到「她」。男主播要換成「他」那句，不然聲音會被拉往女生。先嘆氣再講的也一樣。"""
        told = []
        self.v.ask_acting = lambda text, say, cfg_, ref, seed: told.append(say) or join(air(0.6), hush(0.2), talk(8))
        for sex, yes, no in (("F", " she steadies herself", " he steadies"), ("M", " he steadies himself", " she steadies")):
            for lead in (None, "嘆氣"):
                told.clear()
                list(self.v.line(self.line(how="stray", lead=lead), {"id": "ACT0%d" % (1 + (sex == "M")), "sex": sex, "age": 40, "voice": {}}))
                mine = [t for t in told if "news anchor reading" in t]
                self.assertTrue(mine and all(yes in t and no not in t for t in mine), (sex, lead, told))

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
        self.assertEqual([(s[1]["seed"], s[1]["top_k"]) for s in sent[1:]], [(42 + voice.TRIES, 20), (42 + voice.TRIES * 2, 20)])      # 再按一次，不能跟上次換過的重複
        media.save(me, hush(2), SR)
        with self.assertRaisesRegex(RuntimeError, "聽不到聲音"):
            list(self.v.alike(self.line(), None, me))
        with self.assertRaisesRegex(RuntimeError, "直接用你錄的"):                          # 呼吸沒有字，換出來是亂的
            list(self.v.alike(self.line(kind="breath", text="嘆氣"), None, self.store.media_path("ACT01_M01")))

    def test_ear_picks_the_clean_take(self):
        """唸完先自己聽一遍。漏字的換一次再唸，三次都不乾淨就留最好的那次，並且說是哪幾個字。"""
        rows = [{"miss": [0, 1], "more": [], "heard": ""}, {"miss": [], "more": [2], "heard": ""}, {"miss": [3, 4, 5], "more": [], "heard": ""}]
        self.v.listen, l = lambda items, split=None: {"rows": [rows.pop(0)]}, self.line(text="好，等我五分鐘。", how="chat")
        rows.insert(0, {"miss": [], "more": [], "heard": ""})                               # 先替她編一個聲音，那段是乾淨的
        rows += [{"miss": [], "more": [], "heard": ""}]
        got = [m for _, m in self.v.line(l, {"id": "ACT01", "sex": "F", "age": 31})]
        self.assertEqual([(m["by"], m["off"]) for m in got], [("acting", "我"), ("acting", "")])
        self.assertEqual((len(self.asked), len({a[2] for a in self.asked}), rows), (5, 5, []))
        self.v.listen = lambda items, split=None: None                                      # 沒裝耳朵：照樣唸，不說「都對」
        self.assertTrue(all("off" not in m for _, m in self.v.line(l, None)))

    def test_easier_spelling(self):
        """有些繁體字表演聲音每次都唸錯，寫成簡體給它看就對。固定那幾個一開始就換，其他的唸錯了才換，稿子上的字不變。"""
        self.assertEqual(voice.easy("提醒民眾到櫃檯，電費調漲。"), "提醒民众到柜台，電費調漲。")
        self.assertEqual(voice.easy("電費調漲。", ["漲"]), "電費調涨。")
        self.assertEqual(voice.easy("還給我啦。還有，你還沒還錢。"), "環給我啦。還有，你還沒環錢。")
        self.assertEqual(voice.easy("(whispering) 天氣很好。", ["好"]), "(whispering) 天氣很好。")       # 沒有簡體寫法的字、標記都不動
        self.assertTrue(voice.LOOK <= set(voice.SIMPLE) and all(len(k) == len(v) == 1 and k != v for k, v in voice.SIMPLE.items()))
        sent, V = [], voice.Voices
        self.v.send = lambda path, f, files: sent.append(f["text"]) or talk(8)
        V.ask_acting(self.v, "各位觀眾。", "", 1, None, 7), V.ask_swap(self.v, talk(8), "各位觀眾。", {"text": "", "wav": b""})
        self.assertEqual(sent, ["各位觀众。"] * 2)                                          # 不管誰叫它唸、叫它換聲音，送出去的都換過
        ok, bad = {"miss": [], "more": [], "heard": ""}, {"miss": [3], "more": [], "heard": ""}
        rows = [ok, bad, ok, ok]                                                            # 先替她編聲音；第一個版本唸錯「漲」，再唸一次就對；第二個版本一次就對
        self.v.listen = lambda items, split=None: {"rows": [rows.pop(0)]}
        got = [m["off"] for _, m in self.v.line(self.line(text="電費調漲。", how="chat"), {"id": "ACT01", "sex": "F", "age": 31})]
        self.assertEqual((got, rows, [a[1] for a in self.asked[1:]]), (["", ""], [], ["電費調漲。", "電費調涨。", "電費調漲。"]))
        self.asked.clear()                                                                  # 只有聲調怪：也換寫法再唸一次，但是不說它唸錯
        rows += [{**ok, "tone": [2]}, ok, ok]
        got = [m["off"] for _, m in self.v.line(self.line(text="電費調漲。", how="chat"), {"id": "ACT01", "sex": "F", "age": 31})]
        self.assertEqual((got, rows, [a[1] for a in self.asked]), (["", ""], [], ["電費調漲。", "電費调漲。", "電費調漲。"]))

    def test_no_breath_says_so(self):
        self.breaths = [False] * 6
        with self.assertRaisesRegex(RuntimeError, "沒有呼吸聲"):
            list(self.v.line(self.line(kind="breath", text="嘆氣"), None))
        n = len(self.asked)
        with self.assertRaisesRegex(RuntimeError, "做不出「吞口水」"):                      # 知道做不出來的，不要浪費時間試
            list(self.v.line(self.line(kind="breath", text="吞口水"), None))
        self.assertEqual(len(self.asked), n)
        for quiet in ("……", "…？！", "。"):                                                # 只有「……」：沒有字，引擎會亂唸一串，不送
            with self.assertRaisesRegex(RuntimeError, "沒有字可以唸"):
                list(self.v.line(self.line(text=quiet), {"id": "ACT01", "sex": "F", "age": 31}))
        self.assertEqual(len(self.asked), n)


class Patch(unittest.TestCase):
    """換聲音：每次壞的字不一樣，一小段一小段挑好的拼起來。用不同高低的嗶聲當「第幾次換的」，聽得出來拼了誰。"""

    def setUp(self):
        self.said = "沒事我沒事你們先去吃我把稿子看完就過去"
        self.own = ["沒事我沒事", "你們先去吃", "我把稿子看完就過去"]
        self.src = join(talk(5), hush(0.5), talk(5), hush(0.5), talk(9))
        self.made, self.calls = [], 0

    def make(self, k):
        self.made.append(k)
        t = np.arange(len(self.src)) / SR
        return (np.abs(self.src) * np.sin(2 * np.pi * (300 + 200 * k) * t)).astype(np.float32)

    def which(self, x):
        """這段是第幾次換的（看頻率）。"""
        f = np.abs(np.fft.rfft(x * np.hanning(len(x))))
        return int(round((np.argmax(f) * SR / len(x) - 300) / 200))

    def ear(self, bad):
        """bad[k] 是第 k 次換的哪一小段有壞掉。整句聽的時候，照每一小段是誰來算。"""
        def listen(items, split=None):
            self.calls += 1
            out = {"rows": []}
            for x, text in items:
                miss = []
                if text == self.said:
                    for p, piece in enumerate(alike.cut(x, alike.seams(self.src))):
                        if p in bad.get(self.which(piece), ()):
                            miss.append(sum(map(len, self.own[:p])))
                elif self.own.index(text) in bad.get(self.which(x), ()):
                    miss = [0]
                out["rows"].append({"miss": miss, "more": [], "heard": ""})
            if split:
                out["share"] = self.own
            return out
        return listen

    def test_first_one_clean(self):
        y, off = alike.best(self.src, self.said, self.make, self.ear({}))
        self.assertEqual((self.made, off, self.calls, self.which(y)), ([0], [], 1, 0))

    def test_no_ear(self):
        y, off = alike.best(self.src, self.said, self.make, lambda items, split=None: None)
        self.assertEqual((self.made, off, self.which(y)), ([0], None, 0))

    def test_takes_the_good_bits(self):
        y, off = alike.best(self.src, self.said, self.make, self.ear({0: (0, 1), 1: (1, 2), 2: (0, 2)}))
        self.assertEqual((self.made, off), ([0, 1, 2], []))
        self.assertEqual([self.which(p) for p in alike.cut(y, alike.seams(self.src))], [1, 2, 0])
        self.assertAlmostEqual(len(y) / SR, len(self.src) / SR, delta=0.02)                 # 停頓和快慢照他演的，不能變
        self.assertLess(np.abs(np.diff(y)).max(), np.abs(np.diff(self.make(2))).max() * 1.2)      # 接縫不能有喀的一聲

    def test_never_clean(self):
        y, off = alike.best(self.src, self.said, self.make, self.ear({k: (1,) for k in range(9)}), 4)
        self.assertEqual((self.made, off), ([0, 1, 2, 3], ["你"]))

    def test_broken_takes(self):
        """換出來是空的、只有一半的、耳朵做到一半壞掉：都不能當掉，留手上最好的。"""
        make, ears = self.make, self.ear({1: (0,), 2: (1,), 3: (0,)})
        self.make = lambda k: [None, make(1)[:len(self.src) // 2], make(2), make(3)][k]
        y, off = alike.best(self.src, self.said, self.make, ears, 4)
        self.assertEqual((off, [self.which(p) for p in alike.cut(y, alike.seams(self.src))]), ([], [2, 3, 2]))
        n = [0]

        def dies(items, split=None):
            n[0] += 1
            return ears(items, split) if n[0] < 3 else None
        y, off = alike.best(self.src, self.said, make, dies, 4)
        self.assertEqual((off, self.which(y)), ([], 0))                                      # 第 0 次本來就乾淨
        n[0] = 0
        y, off = alike.best(self.src, self.said, lambda k: make(k + 1), dies, 4)
        self.assertEqual((off, self.which(y)), (["沒"], 1))

    def test_one_breath_no_seam(self):
        self.src, self.own = join(talk(9)), [self.said]
        y, off = alike.best(self.src, self.said, self.make, self.ear({0: (0,), 1: ()}))
        self.assertEqual((self.made, off, self.which(y)), ([0, 1], [], 1))

    def test_noisy_room(self):
        """手機錄的有底噪，停頓還是要找得到。"""
        clean, noise = alike.seams(self.src), np.random.default_rng(1).normal(0, 0.004, len(self.src)).astype(np.float32)
        self.assertEqual(len(clean), 4)
        for a, b in zip(clean, alike.seams(self.src + noise)):
            self.assertLess(abs(a - b), 12)


@unittest.skipUnless(importlib.util.find_spec("pypinyin"), "這台沒裝 pypinyin")
class Ear(unittest.TestCase):
    """只比音，不比字。右邊那句是聽寫工具真的寫出來的。"""

    def off(self, text, heard):
        r = ear.compare(text, heard)
        return len(r["miss"]) + len(r["more"]), "".join(alike.names(text, r))

    def test_same_sound(self):
        for text, heard in [("對，那份合約你先不要送。", "对那份合约你先不要送"), ("那改天……再約，嗯，謝謝你。", "呃那改天再月谢谢你"), ("今天倒垃圾，和昨天一樣。", "今天到乐色寒昨天一样"),
                            ("水公司說，最快要到半夜才修得好。", "水公司所最快要到半夜才修的好"), ("行長說銀行不行。", "航长说银行不行"), ("大哥，我不是要推銷啦，你先聽我講。", "大哥啊我不是要推销了你先听我讲")]:
            self.assertEqual(self.off(text, heard), (0, ""), text)

    def test_wrong_tone(self):
        """音對、聲調像別的字：不算錯，另外記。兩個三聲連著、輕聲、同音同調的字不記。"""
        low = lambda text, heard: (self.off(text, heard)[0], "".join(alike.slips(text, ear.compare(text, heard))))
        self.assertEqual(low("提醒民眾，出門記得帶傘。", "提醒名钟出门记得带伞"), (0, "眾"))
        for text, heard in (("山區要注意豪雨。", "山区要注意好雨"), ("婦人排隊排到馬路上。", "富人排队排到马路上"), ("她把垃圾倒了。", "他把乐色倒了"), ("東西放著就好。", "东西放着就好"), ("姊姊說服我攜帶雨傘。", "姐姐睡服我西带雨伞")):
            self.assertEqual(low(text, heard), (0, ""), text)

    def test_two_readings(self):
        """他聽出來的：「妳還給我」唸成「妳孩給我」，耳朵說對。還＝孩、環都有人唸，所以先照前後文換成只有一種唸法的字，再拿去唸、拿去對。"""
        for x in ("妳、妳還給我。|還給我啦……|你錢什麼時候還？|快把東西還我。|你還我錢|還他一個人情|我還他五百|還錢|還不還？|他要還|先還再說|快還來|歸還|他還你了嗎|你什麼時候還，講清楚").split("|"):
            self.assertEqual(ear.spell(x), x.replace("還", "環"), x)
        for x in ("妳還特地打電話|還有那個巴掌。妳是在打她，還是在幫她拍化妝水？|他還沒回來|你還在喔|還他是你弟弟呢|還你在說|我還……|我還、還沒講完|交還是不交|還來得及|他還欠我|還你不是說要走").split("|"):
            self.assertEqual(ear.spell(x), x, x)
        self.assertEqual(self.off("妳還給我！", "你孩给我"), (1, "還"))                      # 報錯的時候寫的是稿子上的字
        self.assertEqual(self.off("妳還給我！", "你还给我"), (0, ""))
        self.assertEqual(self.off("你還沒吃喔？", "你孩没吃"), (0, ""))

    def test_what_went_wrong(self):
        self.assertEqual(self.off("你剛剛看到的事，最好忘掉。", "你刚干到的事最好忘掉"), (2, "剛看"))
        self.assertEqual(self.off("最好忘掉，我知道你每天幾點下班。", "最好忘掉我知道你每天几几点下班"), (1, "天"))
        self.assertEqual(self.off("好。", "你好"), (1, "好"))                                # 一開頭就多唸
        self.assertEqual(self.off("好，等我五分鐘。", ""), (6, "好等我五分鐘"))

    def test_share(self):
        self.assertEqual(ear.share("沒事，我沒事。你們先去吃，我把稿子看完，就過去。", ["没事没事", "", "你们先去吃", "我把搞子看完", "就过去"]),
                         ["沒事我沒事", "", "你們先去吃", "我把稿子看完", "就過去"])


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

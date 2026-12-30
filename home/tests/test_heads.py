# -*- coding: utf-8 -*-
"""看臉、換回本人的臉。臉是用橢圓畫的，誰是誰看臉頰上那一點黑，不放任何人的照片。真的小模型要拿真的圖在那台電腦上試。"""
import contextlib
import io
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import config  # noqa: E402
try:
    import numpy as np
    import heads
    READY = True
except ImportError:
    READY = False
try:
    import cv2
except ImportError:
    cv2 = None


def unit(*v):
    v = np.array(v, float)
    return v / np.linalg.norm(v)


class Fake:
    """假的眼睛：圖左上角那一點寫著這是哪一張，臉在哪、怎麼轉照 card 記的。左臉頰有黑點是甲，右臉頰有黑點是乙，兩邊都有是丙，都沒有就照 card 寫的。"""

    def __init__(self, limit=None):
        self.cv, self.limit, self.card = cv2, {**heads.LIMIT, **(limit or {})}, {}

    def draw(self, path, *faces, size=(400, 500), over=None):
        """faces：{box: (x, y, 寬, 高), mark: 甲、乙或丙, turn: 轉幾度, grin: 嘴角翹多少, white: 眼白的顏色, shine: 右臉頰的反光, seem: 沒有黑點時看起來像誰}"""
        k, im = len(self.card) + 1, np.full((size[1], size[0], 3), (128, 122, 118), np.uint8)
        for f in faces:
            x, y, w, h = f["box"]
            mid = (int(x + w / 2), int(y + h / 2))
            cv2.ellipse(im, (mid[0], int(y + h * 0.42)), (int(w * 0.72), int(h * 0.68)), 0, 0, 360, (34, 30, 28), -1)
            cv2.ellipse(im, mid, (w // 2, h // 2), 0, 0, 360, f.get("skin", (165, 190, 225)), -1)
            for s in (-1, 1):
                at = (int(mid[0] + s * w * 0.2), int(y + h * 0.42))
                cv2.ellipse(im, at, (int(w * 0.09), int(h * 0.035)), 0, 0, 360, f.get("white", (40, 40, 45)), -1)
                cv2.circle(im, at, int(h * 0.03), (40, 40, 45), -1)
            cv2.ellipse(im, (mid[0], int(y + h * 0.76)), (int(w * 0.17), int(h * 0.04)), 0, 0, 360, (110, 110, 200), -1)
            if f.get("shine"):
                cv2.circle(im, (int(mid[0] + w * 0.25), int(y + h * 0.62)), int(w * 0.08), f["shine"], -1)
            for s in {"甲": (-1,), "乙": (1,), "丙": (-1, 1)}.get(f.get("mark"), ()):
                cv2.circle(im, (int(mid[0] + s * w * 0.25), int(y + h * 0.62)), int(w * 0.07), (30, 30, 34), -1)
        if over:
            cv2.rectangle(im, *over, (60, 200, 60), -1)
        im[0, 0], im[0, -1] = (k, 0, 0), (k, 1, 0)
        self.card[k] = faces
        heads.write(path, im)
        return path

    def those(self, im):
        """這張圖上的臉。左右翻過來的圖，右上角那一點會跑到左上角。"""
        got = self.card[int(im[0, 0, 0])]
        return [{**c, "box": (im.shape[1] - c["box"][0] - c["box"][2], *c["box"][1:]), "turn": -c.get("turn", 0)} for c in got] if im[0, 0, 1] else got

    def faces(self, im):
        out = np.zeros((len(self.those(im)), 15), np.float32)
        for r, f in zip(out, self.those(im)):
            r[:4] = f["box"]
        return out[np.argsort(-out[:, 2] * out[:, 3])]

    def of(self, im, f):
        return next(c for c in self.those(im) if c["box"][0] == int(round(float(f[0]))))

    def code(self, im, f):
        x, y, w, h = [float(v) for v in f[:4]]
        dark = [im[int(y + h * 0.62), int(x + w / 2 + s * w * 0.25)].mean() < 90 for s in (-1, 1)]
        return unit(*dark, 0) if any(dark) else unit(*self.of(im, f).get("seem", (0, 0, 1)))

    def mesh(self, im, f):
        c, (x, y, w, h) = self.of(im, f), [float(v) for v in f[:4]]
        p = np.zeros((478, 3))
        p[:, :2] = x + w / 2, y + h / 2

        def loop(ids, at, rx, ry, start=np.pi, way=-1, bend=0.0):
            for k, i in enumerate(ids):
                t = start + way * 2 * np.pi * k / len(ids)
                p[i, :2] = x + w * (at[0] + rx * np.cos(t)), y + h * (at[1] - ry * np.sin(t) - bend * abs(np.cos(t)) ** 2)
        loop(heads.RING, (0.5, 0.5), 0.5, 0.5, np.pi / 2)
        loop(heads.EYES[:16], (0.3, 0.42), 0.09, 0.035, np.pi, 1)
        loop(heads.EYES[16:], (0.7, 0.42), 0.09, 0.035, 0)
        loop(heads.LIPS, (0.5, 0.76), 0.17, 0.04, np.pi, 1, c.get("grin", 0))
        for k, i in enumerate(heads.NOSE):
            p[i, :2] = x + w * (0.5 + 0.06 * (k % 3 - 1)), y + h * (0.45 + 0.012 * k)
        for k, i in enumerate(heads.BROW):
            p[i, :2] = x + w * ((0.18 if k < 10 else 0.6) + 0.022 * (k % 10)), y + h * 0.34
        p[468, :2], p[473, :2] = (x + w * 0.3, y + h * 0.42), (x + w * 0.7, y + h * 0.42)
        p[:, 2] = -(p[:, 0] - x - w / 2) * np.tan(np.radians(c.get("turn", 0)))
        return p

    def like(self, code, codes):
        return float(np.mean([code @ c for c in codes]))


@unittest.skipUnless(READY and cv2, "這台的 Python 沒有 cv2")
class Back(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.eye = Fake()

    def tearDown(self):
        self.tmp.cleanup()

    def at(self, name):
        return os.path.join(self.tmp.name, name)

    def person(self, name, **pics):
        """pics：哪張 → 那張臉怎麼畫"""
        return heads.Person(self.eye, {"id": name, "img": {k: self.eye.draw(self.at("%s_%s.png" % (name, k)), {"box": (150, 170, 220, 280), "mark": name, **f}, size=f.pop("size", (520, 640))) for k, f in pics.items()}})

    def test_puts_his_own_face_back(self):
        a = self.person("甲", face_front={}, face_3q={"turn": -30})
        pic = self.eye.draw(self.at("出圖 1.png"), {"box": (150, 120, 100, 124), "seem": (0.5, 0, 0.8)})
        got = heads.one(self.eye, {"pic": pic, "to": self.at("好.png")}, [a])
        self.assertAlmostEqual(got["like"]["甲"], 0.53, 2)
        self.assertGreater(got["now"]["甲"], 0.99, "黑點跟著回來了")
        was, new = heads.read(pic), heads.read(self.at("好.png"))
        self.assertEqual(was.shape, new.shape)
        far = np.ones(was.shape[:2], bool)
        far[120 - 90:244 + 90, 150 - 90:250 + 90] = False
        self.assertTrue((was[far] == new[far]).all(), "頭以外的地方一點都不能動")
        self.assertLess(np.abs(new[170:180, 195:205].astype(int) - was[170:180, 195:205]).mean(), 12, "膚色跟著機器那張")

    def test_skin_follows_the_light_there(self):
        a = self.person("甲", face_front={})
        pic = self.eye.draw(self.at("暗.png"), {"box": (150, 120, 100, 124), "skin": (70, 92, 120)})
        self.assertTrue(heads.one(self.eye, {"pic": pic, "to": self.at("好.png")}, [a])["now"])
        new = heads.read(self.at("好.png")).astype(int)
        for y, x in ((178, 200), (240, 200), (200, 235)):          # 鼻子上面、下巴、右臉頰
            self.assertLess(np.abs(new[y - 3:y + 3, x - 3:x + 3].mean((0, 1)) - (70, 92, 120)).max(), 10, "棚裡很暗，臉不能是亮的")

    def test_white_stays_white(self):
        """暖光拍的照片貼進白光的棚裡：皮膚變成棚裡的膚色，反光和眼白還是白的，不能發藍。反過來，棚裡是黃光，那張圖的眼白是黃的，反光就要跟著黃。"""
        clean, yellow = (225, 227, 229), (170, 212, 232)
        for name, shot, skin, white, low, high in (("白光的棚", (105, 160, 225), (178, 186, 204), clean, -14, 8), ("黃光的棚", (178, 186, 204), (105, 160, 215), yellow, -90, -30)):
            with self.subTest(name):
                a = self.person("甲", face_front={"skin": shot, "white": clean, "shine": clean})
                pic = self.eye.draw(self.at(name + ".png"), {"box": (150, 120, 100, 124), "skin": skin, "white": white})
                self.assertTrue(heads.one(self.eye, {"pic": pic, "to": self.at("好.png")}, [a])["now"])
                new = heads.read(self.at("好.png")).astype(int)
                at = lambda y, x: new[y - 2:y + 3, x - 2:x + 3].mean((0, 1))
                self.assertLess(np.abs(at(184, 200) - skin).max(), 14, "皮膚跟著機器那張")
                blue = at(197, 225)[0] - at(197, 225)[2]
                self.assertTrue(low < blue < high, "藍減紅 %d" % blue)

    def test_leaves_it_alone(self):
        front = {"face_front": {}}
        for why, seem, box, a in (("", (1, 0, 0.5), (150, 120, 100, 124), self.person("甲", **front)),                       # 已經夠像
                                  ("沒有這個角度的核准照片", (0, 0, 1), (150, 120, 100, 124), self.person("甲", face_3q={"turn": 35})),
                                  ("角度有，但沒有這個表情的核准照片", (0, 0, 1), (150, 120, 100, 124), self.person("甲", face_front={"grin": 0.09})),
                                  ("臉太大，核准的照片放大會糊", (0, 0, 1), (20, 20, 350, 440), self.person("甲", **front)),
                                  ("沒有核准的照片", (0, 0, 1), (150, 120, 100, 124), self.person("甲", face_front={"box": (150, 430, 220, 280)}))):      # 下巴被裁掉的
            with self.subTest(why):
                pic = self.eye.draw(self.at("x.png"), {"box": box, "seem": seem})
                got = heads.one(self.eye, {"pic": pic, "to": self.at("不該有.png")}, [a])
                self.assertEqual((got["now"], got["why"]), ({}, {"甲": why} if why else {}))
                self.assertFalse(os.path.exists(self.at("不該有.png")))
        pic = self.eye.draw(self.at("手.png"), {"box": (150, 120, 100, 124)}, over=((150, 185), (250, 260)))
        self.assertEqual(heads.one(self.eye, {"pic": pic, "to": self.at("不該有.png")}, [self.person("甲", **front)])["why"], {"甲": "臉前面有東西擋住"})

    def test_same_mood(self):
        a = self.person("甲", expr_2={"grin": 0.05}, face_front={"turn": 9})
        pic = heads.read(self.eye.draw(self.at("x.png"), {"box": (150, 120, 100, 124)}))
        self.assertEqual(heads.pick(self.eye, self.eye.mesh(pic, self.eye.faces(pic)[0]), a)[0], "face_front", "抿著嘴的不要貼成在笑的，差幾度沒關係")

    def test_other_side(self):
        """核准的半側臉只朝一邊：頭轉到另一邊，就把那張左右翻過來貼。有原本的可以用，就不用翻過來的。"""
        a = self.person("丙", face_front={}, face_3q={"turn": -30})
        for turn, want in ((30, "face_3q~"), (-30, "face_3q"), (6, "face_front")):
            with self.subTest(turn=turn):
                pic = self.eye.draw(self.at("x.png"), {"box": (150, 120, 100, 124), "turn": turn})
                im = heads.read(pic)
                self.assertEqual(heads.pick(self.eye, self.eye.mesh(im, self.eye.faces(im)[0]), a)[0], want)
                self.assertGreater(heads.one(self.eye, {"pic": pic, "to": self.at("好.png")}, [a])["now"]["丙"], 0.99, "翻過來還是他")

    def test_two_people(self):
        a, b = self.person("甲", face_front={}), self.person("乙", face_front={})
        pic = self.eye.draw(self.at("x.png"), {"box": (60, 150, 90, 112), "seem": (0.1, 0.5, 0.8)}, {"box": (250, 130, 100, 124), "seem": (0.5, 0.1, 0.8)})
        got = heads.one(self.eye, {"pic": pic, "to": self.at("好.png")}, [a, b])
        self.assertEqual(sorted(got["now"]), ["乙", "甲"])
        new = heads.read(self.at("好.png"))
        f = {int(f[0]): self.eye.code(new, f) for f in self.eye.faces(new)}
        self.assertTrue(f[60][1] > 0.9 and f[250][0] > 0.9, "左邊的是乙，右邊的是甲")

    def test_how_round(self):
        """跟角度差不多的那張核准照片比：側的本來就量得窄，不能拿正面的來比。表情照嘴巴會動，不算。"""
        a = self.person("甲", face_front={}, face_3q={"turn": 30, "box": (150, 170, 180, 280)}, expr_2={"box": (150, 170, 300, 280)})
        for wide, turn, want in ((110, 0, 10), (100, 0, 0), (90, 0, -10), (82, 30, 0)):
            with self.subTest(wide=wide, turn=turn):
                pic = self.eye.draw(self.at("x.png"), {"box": (150, 120, wide, 127), "turn": turn})
                got = heads.gauge(self.eye, {"pic": pic}, [a])["甲"]
                self.assertEqual((got["turn"], got["box"]), (turn, [150, 120, wide, 127]))
                self.assertAlmostEqual(got["round"], want, delta=1)


class Look:
    """只會認人的眼睛：臉和像不像直接給。"""
    limit = {"tiny": 36} if not READY else heads.LIMIT

    def __init__(self, *faces):
        self.rows = faces                                # (x, 高, 像甲, 像乙)

    def faces(self, im):
        return np.array([[x, 0, h * 0.8, h] for x, h, *_ in self.rows], np.float32)

    def code(self, im, f):
        return np.array(next(r[2:] for r in self.rows if r[0] == int(f[0])))

    def like(self, code, codes):
        return float(code[codes[0]])


class Who:
    def __init__(self, name, k):
        self.id, self.codes = name, {"face_front": k}


@unittest.skipUnless(READY, "這台的 Python 沒有 numpy")
class Match(unittest.TestCase):
    def names(self, *faces, who=None, order=None):
        got = heads.match(Look(*faces), None, who or [Who("甲", 0), Who("乙", 1)], order)
        return {n: int(f[0]) for n, (f, _) in got.items()}

    def test_who_is_who(self):
        self.assertEqual(self.names((10, 90, 0.2, 0.5), (200, 90, 0.4, 0.3)), {"甲": 200, "乙": 10})
        self.assertEqual(self.names((10, 90, 0.45, 0.4), (200, 90, 0.42, 0.1)), {"甲": 200, "乙": 10}, "看總分，不是誰先搶到")
        self.assertEqual(self.names((10, 90, 0.4, 0.4), (200, 90, 0.4, 0.4)), {}, "分不出來就不亂認")
        self.assertEqual(self.names((10, 90, 0.4, 0.4), (200, 90, 0.4, 0.4), order=["乙", "甲"]), {"乙": 10, "甲": 200}, "知道站位就照站位")
        self.assertEqual(self.names((10, 90, 0.2, 0.6)), {"乙": 10}, "另一個背對鏡頭")
        self.assertEqual(self.names((10, 90, 0.2, 0.6), order=["甲", "乙"]), {"乙": 10}, "人比臉多，站位對不起來")
        self.assertEqual(self.names((10, 90, 0.3, 0), (200, 90, 0.6, 0), who=[Who("甲", 0)]), {"甲": 200}, "機器多畫一個人")
        self.assertEqual(self.names((10, 20, 0.6, 0)), {}, "臉太小")
        self.assertEqual(self.names(), {})


@unittest.skipUnless(READY, "這台的 Python 沒有 numpy")
class Host(unittest.TestCase):
    """主機這頭：分數記在原圖上，貼好的多放一張，出什麼事都不能弄丟圖。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cfg = config.load("沒有這個檔")
        self.cfg["base"] = self.tmp.name
        os.makedirs(self.cfg.path("models", "check"))
        self.heads = heads.Heads(self.cfg, self)
        self.people = [{"id": "ACT01", "img": {"face_front": "f1", "expr_2": "e1", "view_front": "v1"}}, {"id": "ACT02", "img": {"expr_2": "e2"}}, {"id": "ACT03"}]
        self.next = iter("x%d" % k for k in range(9))

    def tearDown(self):
        self.tmp.cleanup()

    def media_path(self, mid):
        return os.path.join(self.tmp.name, mid + ".png") if mid and mid != "gone" else None

    def stock(self):
        for n in heads.MODELS:
            open(self.cfg.path("models", "check", n), "w").close()

    def made(self, n=2):
        out = []
        for k in range(n):
            p = self.media_path("s%d" % k)
            with open(p, "wb") as f:
                f.write(b"old%d" % k)
            out.append(("s%d" % k, p, {}))
        return out

    def after(self, made, answer=None):
        def ask(jobs, who, order):
            self.asked = (jobs, who, order)
            for j, a in zip(jobs, answer or []):
                if a.get("now"):
                    with open(j["to"], "wb") as f:
                        f.write(b"new")
            return answer
        if answer is not None:
            self.heads.ask = ask
        return self.heads.after(made, lambda: (self.people, ["ACT01"]), lambda: next(self.next))

    def test_who_has_photos(self):
        self.assertEqual(self.heads.known(self.people), [{"id": "ACT01", "img": {"face_front": self.media_path("f1"), "expr_2": self.media_path("e1")}}], "全身照不拿來比；只有表情照的不比")
        self.assertEqual(self.heads.known([{"id": "ACT01", "img": {"face_front": "gone"}}]), [])

    def test_one_more_to_pick(self):
        self.stock()
        made = self.made()
        more = self.after(made, [{"like": {"ACT01": 0.8}, "now": {}, "why": {}}, {"like": {"ACT01": 0.5}, "now": {"ACT01": 0.75}, "why": {}}])
        self.assertEqual([n for _, _, n in made], [{"like": {"ACT01": 0.8}}, {"like": {"ACT01": 0.5}}])
        self.assertEqual(more, [("x0", self.media_path("x0"), {"like": {"ACT01": 0.75}, "face": "s1"})])
        with open(more[0][1], "rb") as f, open(made[1][1], "rb") as g:
            self.assertEqual((f.read(), g.read()), (b"new", b"old1"), "原本那張留著")
        self.assertEqual(sorted(x for x in os.listdir(self.tmp.name) if x.startswith("tmp")), [], "暫存要清掉")

    def test_says_why(self):
        self.stock()
        made = self.made(1)
        self.assertEqual(self.after(made, [{"like": {"ACT01": 0.5}, "now": {}, "why": {"ACT01": "沒有這個角度的核准照片"}}]), [])
        self.assertEqual(made[0][2], {"like": {"ACT01": 0.5}, "why": {"ACT01": "沒有這個角度的核准照片"}})

    def test_only_measures(self):
        """對照組打分數用：只給圖，不給要存去哪，另一頭就只量不貼。"""
        self.assertIsNone(self.heads.measure(["a.png"], self.people), "小模型還沒下載")
        self.stock()
        self.heads.ask = lambda jobs, who, order: (jobs, [w["id"] for w in who], order)
        self.assertEqual(self.heads.measure(["a.png", "b.png"], self.people, ["ACT01"]), ([{"pic": "a.png"}, {"pic": "b.png"}], ["ACT01"], ["ACT01"]))
        self.assertIsNone(self.heads.measure([], self.people))
        self.assertIsNone(self.heads.measure(["a.png"], self.people[1:]), "沒有核准的臉可以比")

    def test_never_loses_a_picture(self):
        made = self.made()
        self.assertEqual(sorted(self.heads.lost()), sorted(heads.MODELS))
        self.assertEqual(self.after(made), [], "小模型還沒下載")
        self.stock()                                     # 檔案在，但打不開
        with contextlib.redirect_stderr(io.StringIO()) as said:
            self.assertEqual(self.after(made), [])
        self.assertIn("Error", said.getvalue(), "要留下紀錄")
        self.assertEqual([n for _, _, n in made], [{}, {}])
        self.assertTrue(all(os.path.isfile(p) for _, p, _ in made))

    def test_trouble_stays_here(self):
        """圖已經出好了。不管是查不到這場戲、還是貼好的圖不見了，都只留下紀錄，前面做好的照樣算。"""
        self.stock()

        def gone():
            raise KeyError("這場戲剛剛被刪掉了")
        ok = {"like": {"ACT01": 0.5}, "now": {"ACT01": 0.75}, "why": {}}
        with contextlib.redirect_stderr(io.StringIO()) as said:
            self.assertEqual(self.heads.after(self.made(), gone, lambda: next(self.next)), [])
            self.heads.ask = lambda jobs, who, order: [open(jobs[0]["to"], "wb").close(), [ok, ok]][1]       # 第二張說貼好了，可是沒有檔案
            more = self.heads.after(self.made(), lambda: (self.people, None), lambda: next(self.next))
        self.assertEqual([m[0] for m in more], ["x0"])
        self.assertIn("KeyError", said.getvalue())
        self.assertIn("FileNotFoundError", said.getvalue())


if __name__ == "__main__":
    unittest.main()

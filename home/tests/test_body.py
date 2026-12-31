# -*- coding: utf-8 -*-
"""照選角的設定把身體推寬推窄。人是畫出來的：身體、手、腳各塗一種顏色，推完量每一種顏色有多寬。不放任何人的照片。"""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import core  # noqa: E402
try:
    import cv2
    import numpy as np
    import body
    READY = True
except ImportError:
    READY = False

SKIN, HAIR, BODY, ARM, LEG, SHOE = (150, 180, 225), (40, 40, 45), (60, 60, 200), (60, 170, 60), (190, 80, 50), (30, 30, 30)      # BGR
TALL, FOOT = 1000, 1060                                             # 畫出來的人幾點高、腳底在哪一列
KIND = {b["key"]: b["build"] for b in core.R["bodies"] if b["sex"] == "F"}


def who(build=None, **more):
    return {"sex": "F", "height": 165, "build": build or {}, **more}


def room(w=520, h=1110):
    """淺灰的牆，左右有一點亮暗。"""
    x, y = np.meshgrid(np.linspace(0, 1, w), np.linspace(0, 1, h))
    return np.repeat((205 - 14 * x - 10 * y)[:, :, None], 3, 2).astype(np.uint8)


def front(im=None, x=260, head=True):
    im, s = room() if im is None else im, body.sized(who())
    at = lambda t: int(FOOT - TALL * t)                              # noqa: E731
    for k in (-1, 1):
        cv2.rectangle(im, (x + k * 12, at(.49)), (x + k * 62, at(.012)), LEG, -1)
        cv2.ellipse(im, (x + k * 37, at(.012)), (34, 12), 0, 0, 360, SHOE, -1)
    line = [(.82, .045), (.80, s["sho"]), (.72, s["chest"] * 1.03), (.615, s["waist"] * 1.08), (.50, s["hips"]), (.47, s["hips"])]
    cv2.fillPoly(im, [np.array([(x - r * TALL, at(t)) for t, r in line] + [(x + r * TALL, at(t)) for t, r in line[::-1]], np.int32)], BODY)
    for k in (-1, 1):
        cv2.line(im, (int(x + k * (s["sho"] * TALL + 8)), at(.79)), (int(x + k * (s["hips"] * TALL + 40)), at(.44)), ARM, 40)
    if head:
        cv2.rectangle(im, (x - 26, at(.87)), (x + 26, at(.81)), SKIN, -1)
        cv2.ellipse(im, (x, at(.93)), (52, 70), 0, 0, 360, HAIR, -1)
        cv2.ellipse(im, (x, at(.92)), (40, 52), 0, 0, 360, SKIN, -1)
        cv2.circle(im, (x + 14, at(.92)), 5, HAIR, -1)
    return im


def side(im=None, x=260):
    """側面，臉朝右。"""
    im, at = room() if im is None else im, lambda t: int(FOOT - TALL * t)
    cv2.rectangle(im, (x - 48, at(.50)), (x + 44, at(.012)), LEG, -1)
    cv2.ellipse(im, (x + 22, at(.012)), (62, 12), 0, 0, 360, SHOE, -1)
    cv2.fillPoly(im, [np.array([(x - 40, at(.82)), (x - 66, at(.72)), (x - 58, at(.62)), (x - 72, at(.52)), (x - 60, at(.46)), (x + 60, at(.46)), (x + 62, at(.56)), (x + 60, at(.64)), (x + 84, at(.725)), (x + 40, at(.82))], np.int32)], BODY)
    cv2.line(im, (x - 6, at(.78)), (x - 4, at(.46)), ARM, 40)
    cv2.rectangle(im, (x - 26, at(.87)), (x + 22, at(.81)), SKIN, -1)
    cv2.ellipse(im, (x - 8, at(.93)), (62, 70), 0, 0, 360, HAIR, -1)
    cv2.ellipse(im, (x + 26, at(.92)), (32, 50), 0, 0, 360, SKIN, -1)
    return im


def pale(im, back, parts=(BODY, LEG, SHOE)):
    """把衣服換成跟背景只差一點點的淺色：白上衣、米色褲子、白鞋站在淺灰的牆前面。"""
    im, near = im.copy(), np.clip(back.astype(int) + 8, 0, 255).astype(np.uint8)
    for c in parts:
        on = np.abs(im.astype(int) - c).sum(2) < 3
        im[on] = near[on]
    return im


def span(im, t, colour):
    """身高 t 那一列，這個顏色從哪裡到哪裡。"""
    x = np.flatnonzero(np.abs(im[int(FOOT - TALL * t)].astype(int) - colour).sum(1) < 70)
    return (int(x[0]), int(x[-1])) if len(x) else (0, 0)


def wide(im, t, colour):
    a, b = span(im, t, colour)
    return b - a


@unittest.skipUnless(READY, "這台沒有 numpy、cv2")
class Body(unittest.TestCase):
    def test_finds_the_person(self):
        s = body.stand(front())
        self.assertAlmostEqual(s["foot"], FOOT, delta=4)
        self.assertAlmostEqual(s["one"], TALL, delta=8)
        for k in ("neck", "hip", "feet"):
            self.assertAlmostEqual(s[k], 260, delta=3)
        for im in (room(), np.zeros((400, 300, 3), np.uint8), front(front(room(1000), 260), 740), front()[600:]):       # 沒有人、全黑、兩個人、只剩下半身
            self.assertIsNone(body.push(im, who(KIND["full"])))

    def test_every_part_is_as_wide_as_the_setting(self):
        im, a = front(), body.sized(who())
        for key, build in KIND.items():
            with self.subTest(key):
                b = body.sized(who(build))
                out = body.push(im, who(build))
                x0 = (out.shape[1] - im.shape[1]) / 2                # 不夠寬會往外補，人還是在中間
                for t, part in ((.80, "sho"), (.72, "chest"), (.615, "waist"), (.50, "hips")):
                    was, now = wide(im, t, BODY), wide(out, t, BODY)
                    self.assertAlmostEqual(now, was * b[part] / a[part], delta=7, msg=part)
                l, r = span(out, .615, BODY)
                self.assertAlmostEqual((l + r) / 2, 260 + x0, delta=4)
                self.assertAlmostEqual(wide(out, .30, LEG), wide(im, .30, LEG) * (1 + (b["leg"] / a["leg"] - 1) * .6), delta=6)

    def test_the_head_does_not_move(self):
        im, top = front(), int(FOOT - TALL * .885)
        for build in (KIND["full"], KIND["slim"], KIND["pear"]):
            out = body.push(im, who(build))
            pad = (out.shape[1] - im.shape[1]) // 2
            here = out[:top, pad + 160:pad + 360].astype(int)
            self.assertLess(min(np.abs(here[:, 5 + d:195 + d] - im[:top, 165:355].astype(int)).max() for d in (-1, 0, 1)), 4)
        self.assertEqual(out.shape[0], im.shape[0])

    def test_arms_step_aside(self):
        """身體變寬，手臂往外讓開：不會被蓋掉、不會變成一條線，也不會黏到身體上。"""
        im = front()
        for build in (KIND["full"], KIND["apple"], KIND["slim"]):
            out, fat = body.push(im, who(build)), body.sized(who(build))["arm"] / body.sized(who())["arm"]
            for t in (.70, .62, .52):
                n = lambda q: (np.abs(q[int(FOOT - TALL * t)].astype(int) - ARM).sum(1) < 70).sum()                    # noqa: E731,B023
                self.assertAlmostEqual(n(out), n(im) * fat, delta=10)
                l, r = span(out, t, BODY)
                a, b = span(out, t, ARM)
                self.assertTrue(a < l and b > r)

    def test_belly_and_chest_from_the_side(self):
        im = side()
        self.assertEqual(body.faces(im, body.stand(im)), 1)
        self.assertEqual(body.faces(im[:, ::-1], body.stand(im[:, ::-1])), -1)
        pad = lambda q: (q.shape[1] - im.shape[1]) / 2               # noqa: E731
        apple, slim = body.push(im, who(KIND["apple"]), "view_side"), body.push(im, who(KIND["slim"]), "view_side")
        belly = lambda q: span(q, .57, BODY)[1] - pad(q)             # noqa: E731
        self.assertGreater(belly(apple), belly(im) + 20)             # 肚子往前
        self.assertLess(belly(slim), belly(im) - 3)
        big, flat = [body.push(im, who({"bust": v}), "view_side") for v in (2, -2)]
        chest = lambda q: span(q, .727, BODY)[1] - pad(q)            # noqa: E731
        self.assertAlmostEqual(chest(big) - chest(im), .019 * TALL, delta=6)
        self.assertAlmostEqual(chest(im) - chest(flat), .019 * TALL, delta=6)
        self.assertAlmostEqual(span(big, .57, BODY)[1] - pad(big), belly(im), delta=2)                                # 只動胸口

    def test_left_and_right_are_the_same(self):
        im = side()
        a, b = body.push(im, who(KIND["apple"]), "view_side"), body.push(im[:, ::-1], who(KIND["apple"]), "view_side")
        self.assertEqual(a.shape, b.shape)
        self.assertLess(np.abs(a.astype(int) - b[:, ::-1]).mean(), 1.5)

    def test_thick_already(self):
        """外套本來就厚、肚子本來就大的，側面少推一點，不要加兩次。"""
        im, fat = side(), side()
        cv2.ellipse(fat, (300, int(FOOT - TALL * .60)), (60, 130), 0, 0, 360, BODY, -1)
        more = [span(q, .58, BODY)[1] - span(k, .58, BODY)[1] - (q.shape[1] - k.shape[1]) / 2 for k in (im, fat) for q in [body.push(k, who(KIND["apple"]), "view_side")]]
        self.assertLess(more[1], more[0] - 5)
        self.assertGreater(more[1], 0)

    def test_clothes_picture_without_a_head(self):
        im = front(head=False)[int(FOOT - TALL * .87):]
        a, b = body.sized(who()), body.sized(who(KIND["full"]))
        out = body.push(im, who(KIND["full"]), head=False)
        row = lambda q, t: wide(np.concatenate([np.zeros((int(FOOT - TALL * .87),) + q.shape[1:], np.uint8), q]), t, BODY)           # noqa: E731
        for t, part in ((.615, "waist"), (.50, "hips")):
            self.assertAlmostEqual(row(out, t), row(im, t) * b[part] / a[part], delta=9, msg=part)

    def test_nothing_to_do(self):
        im = front()
        self.assertTrue(np.array_equal(body.push(im, who()), im))
        self.assertTrue(np.array_equal(body.push(im, who(KIND["pear"]), base=who(KIND["pear"])), im))                    # 照片上已經是這個身材

    def test_starts_from_the_body_in_the_picture(self):
        """圖上的人本來就胖：同樣胖的人穿不用推，瘦的人穿要往內收很多，不是照一般身材只收一點。男裝給女生穿，肩膀也收成女生的。"""
        im, fat = front(), who(KIND["apple"])
        self.assertTrue(np.array_equal(body.push(im, fat, base={"build": KIND["apple"]}), im))
        a, b, s = body.sized(fat), body.sized(who(KIND["slim"])), body.sized(who())
        self.assertAlmostEqual(wide(body.push(im, who(KIND["slim"]), base={"build": KIND["apple"]}), .615, BODY), wide(im, .615, BODY) * b["waist"] / a["waist"], delta=10)
        man = body.sized(who(sex="M"))
        self.assertAlmostEqual(wide(body.push(im, who(), base={"sex": "M"}), .50, BODY), wide(im, .50, BODY) * s["hips"] / man["hips"], delta=10)
        self.assertEqual([body.same(who(), x) for x in (None, {}, {"sex": "F"}, {"sex": "M"}, {"build": {"waist": 1}})], [True, True, True, False, False])

    def test_two_ends(self):
        """主機叫另一個程式推：推得了的寫回去，推不了的、壞掉的維持原樣，也不拖累別張。"""
        with tempfile.TemporaryDirectory() as d:
            at = [os.path.join(d, "圖%d.png" % k) for k in range(4)]
            im, empty = front(), room()
            for p, x in zip(at, (im, empty, im, None)):
                cv2.imencode(".png", x)[1].tofile(p) if x is not None else open(p, "w").close()
            full, load = who(KIND["full"]), lambda p: cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_COLOR)                # noqa: E731
            self.assertEqual(body.fit([{"pic": at[0], "who": full}, {"pic": at[1], "who": full}, {"pic": at[2], "who": who()}, {"pic": at[3], "who": full}]), [True, False, None, False])
            self.assertGreater(wide(load(at[0]), .615, BODY), wide(im, .615, BODY) + 10)
            self.assertTrue(np.array_equal(load(at[1]), empty) and np.array_equal(load(at[2]), im))
            self.assertEqual(sorted(os.listdir(d)), ["圖%d.png" % k for k in range(4)], "暫存檔要收乾淨")
            cv2.imencode(".png", side())[1].tofile(at[1])                                                                         # 側面照的推法不一樣，要講是側面
            self.assertEqual(body.fit([{"pic": at[1], "who": full, "view": "view_side"}]), [True])
            self.assertTrue(np.array_equal(load(at[1]), body.push(side(), full, "view_side")))
            with mock.patch.object(body.subprocess, "run", side_effect=OSError("沒有這個程式")), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(body.fit([{"pic": at[2], "who": who()}, {"pic": at[2], "who": full}]), [None, False], "叫不動也不能讓出圖停下來")

    def test_light_clothes_on_a_light_wall(self):
        """白衣服站在淺色的牆前面，頭、手、鞋子會斷成好幾塊。要接回來，不能只拿最大的那一塊當成一個人。"""
        im, back = front(), room()
        full = body.cut(im)
        for parts in ((BODY,), (LEG,), (BODY, ARM), (BODY, LEG), (BODY, SHOE), (LEG, SHOE)):                                  # 有袖子的就連手臂也看不見
            with self.subTest(parts):
                light = pale(im, back, parts)
                m, s = body.cut(light), body.stand(light)
                self.assertGreater((m & full).sum() / (m | full).sum(), .93)
                self.assertAlmostEqual(s["foot"], FOOT, delta=25 if SHOE in parts else 8)                                       # 鞋底整個看不見，差一個鞋底
                self.assertAlmostEqual(s["one"], TALL, delta=25 if SHOE in parts else 12)
        s = body.stand(pale(im, back))                                # 全身都看不清楚：量得到就要對，量不到就說量不到
        self.assertTrue(s is None or abs(s["one"] - TALL) < 30)
        for parts in ((BODY,), (BODY, ARM), (BODY, SHOE)):                         # 裁在脖子的衣服圖，上面沒有線可以接
            top = int(FOOT - TALL * .87)
            suit = front(head=False)[top:]
            a, b = body.stand(suit, False), body.stand(pale(suit, back[top:], parts), False)
            self.assertAlmostEqual(b["one"], a["one"], delta=35)
            self.assertAlmostEqual(b["foot"], a["foot"], delta=25 if SHOE in parts else 8)

        light = pale(np.vstack([back[:60], suit]), np.vstack([back[:60], back[top:]]), (BODY,))                                    # 帽子自己飄在上面：不算身體，也不能拿它去接衣服
        cv2.ellipse(light, (260, 34), (64, 22), 0, 180, 360, (150, 60, 20), -1)
        self.assertFalse(body.cut(light, False)[:45].any())
        self.assertAlmostEqual(body.stand(light, False)["one"], a["one"], delta=35)

    def test_only_the_person(self):
        """影子的邊是糊的，圖邊的細線不是人：都不能算進去。"""
        im, back = front(), room()
        full, shade = body.cut(im), np.zeros(im.shape[:2], np.float32)
        cv2.ellipse(shade, (380, FOOT - 20), (90, 26), 0, 0, 360, 1, -1)
        dark = cv2.GaussianBlur(shade, (0, 0), 18)[:, :, None] * 9
        light = np.where(full[:, :, None], pale(im, back, (BODY,)), np.clip(back - dark, 0, 255)).astype(np.uint8)                              # 腳邊一片淡淡的影子
        self.assertLess((body.cut(light) & ~full).sum(), full.sum() * .06)
        light[20:, :2] = light[-2:, 4:] = 245                                                                                    # 裁圖留在左邊、下面的線
        m, s = body.cut(light), body.stand(light)
        self.assertLess((m & ~full).sum(), full.sum() * .06)
        self.assertFalse(m[:, :8].any())
        self.assertAlmostEqual(s["one"], TALL, delta=12)

    def test_line_at_the_edge(self):
        """裁下來的照片邊邊有一條白線，推的時候不能被拉成一條寬的。"""
        im = front(room(420), 210)
        im[:, :4] = im[:, -3:] = 250
        out = body.push(im, who(KIND["full"]))
        self.assertLess(int((out[100:900].min(2) > 235).sum()), 50)


if __name__ == "__main__":
    unittest.main()

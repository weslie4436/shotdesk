# -*- coding: utf-8 -*-
"""提示詞：誰的圖拿來用、誰的不行，特徵和衣服有沒有帶進去。"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import core  # noqa: E402
import graph  # noqa: E402
import prompt  # noqa: E402


def who(i, **more):
    a = "ACT%02d" % i
    return {"id": a, "name": "演員%d" % i, "sex": "F", "age": 27, "height": 160 + i, "hair": "long", "build": {}, "marks": "", "keep": "", "wear": "", "dress": "", "local": False,
            "img": {k: "%s_%s" % (a, k) for k in ("anchor_head", "anchor_face", "face_front", "view_front")}, **more}


CLOTHES = [{"id": "W03", "name": "藍套裝", "text": "淺藍西裝外套和窄裙", "img": "W03_pic"}, {"id": "W04", "name": "沒有圖的", "text": "黑洋裝", "img": ""}]


class PromptTest(unittest.TestCase):
    def cut(self, people, route="fl", refs=None):
        c = {"id": "C010", "in": 0, "out": 4, "act": "", "note": "", "cam": "A", "move": "still", "who": [p["id"] for p in people], "route": route, "refs": refs or {}, "first": None, "last": None, "link": "none", "block": {}, "takes": 1}
        sc = {"id": "SC01", "place": "SET01", "light": "L1", "lines": [], "cuts": [c]}
        film = {"id": "F001", "ratio": "9:16", "look": {}, "scenes": [sc]}
        return prompt.Script(film, sc, 0, {"people": people, "places": [], "wardrobe": CLOTHES}, graph.clip(sc, 0), say=lambda t: "<%s>" % t)

    def test_a_body_that_is_not_final_is_never_copied(self):
        """雲端的全身照每個人身材都一樣。身材還沒定案的人，首尾幀和影片都不能拿那張，改用寫的；定案的才拿。"""
        a, b = who(1, build={"waist": -1.6, "bust": 1.0}, wear="白襯衫"), who(2, local=True)
        for turn, people in enumerate(([a, b], [b, a])):
            text, pics = self.cut(people).still("first")
            self.assertNotIn("ACT01_view_front", pics)
            self.assertIn("ACT02_view_front", pics)
            self.assertIn("a very slim waist", text)
            self.assertIn("a full bust", text)
            self.assertIn("wears <白襯衫>", text)
            s = self.cut(people, "ref", {"face": people[0]["id"] + "_anchor_head"})
            got = dict(s.pictures())
            self.assertNotIn("ACT01:body", got)
            self.assertEqual(got.get("ACT02:body"), None if turn else "ACT02_view_front", "第一個人看你在參考圖挑的，第二個人自動帶")
            self.assertIn("The body: 161 cm tall", s.text())
        self.assertIn("ACT01_view_front", self.cut([a], refs={"body": "ACT01_view_front"}).still("first")[1], "自己指定的照他的")

    def test_the_face_comes_from_the_head_picture(self):
        a = who(1)
        self.assertEqual(self.cut([a]).still("first")[1][0], "ACT01_anchor_head")
        del a["img"]["anchor_head"], a["img"]["anchor_face"]
        self.assertEqual(self.cut([a]).still("first")[1][0], "ACT01_face_front")

    def test_traits_go_into_every_picture(self):
        a = who(1, marks="左臉頰小痣", keep="頭髮不可剪短")
        for text in (self.cut([a]).still("last")[0], self.cut([a], "ref", {"face": "ACT01_anchor_head"}).text(), prompt.cast(a, "view_front")[0], prompt.cast(a, "expr_2", "笑")[0]):
            self.assertIn("左臉頰小痣", text)
            self.assertIn("頭髮不可剪短", text)

    def test_clothes_from_the_wardrobe(self):
        """服裝庫的圖只抄衣服。還沒定案的人穿著它出全身；定案的人照自己的身材換上去。"""
        a = who(1, dress="W03", wear="")
        lib = {"people": [a], "wardrobe": CLOTHES}
        suit = prompt.outfit_of(lib, a)
        text, pics = prompt.cast(a, "view_front", layout="ACT01_G1", wear=suit)
        self.assertEqual(pics, ["ACT01_G1", "ACT01_anchor_head", "W03_pic"])
        self.assertIn("Image 3 is only for the clothes", text)
        self.assertIn("淺藍西裝外套和窄裙", text)
        self.assertIn("W03_pic", self.cut([a]).still("first")[1])
        done = who(2, local=True, dress="W03")
        self.assertNotIn("W03_pic", self.cut([done]).still("first")[1], "定案的全身照已經穿好了")
        self.assertNotIn("W03_pic", prompt.cast(done, "view_side", layout="G", wear=suit)[1])
        text, pics = prompt.cast(done, "outfit", wear=suit)
        self.assertEqual(pics, ["ACT02_view_front", "ACT02_anchor_head", "W03_pic"])
        self.assertIn("take off these clothes and dress the person", text)
        text, pics = prompt.cast(done, "outfit", "外套脫到一半")
        self.assertIn("the same clothes except for the change described below", text)
        self.assertEqual(prompt.cast(a, "view_front", wear=CLOTHES[1])[1], ["ACT01_anchor_head"], "沒有圖就只用寫的")

    def test_sliders_only_women_have(self):
        self.assertEqual([b["key"] for b in core.build_of({"sex": "M"})], [b["key"] for b in core.R["build"] if not b["key"].startswith("bust")])
        self.assertIn("a slightly low, soft, natural bust line", prompt.shape(who(1, build={"bust_shape": -0.6})))
        self.assertNotIn("bust", prompt.shape(who(1, sex="M", build={"bust": 2, "bust_shape": 2})))


if __name__ == "__main__":
    unittest.main()

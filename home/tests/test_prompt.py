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

    def rush(self, route="fl", **more):
        """演員1 坐在主播位對稿子，演員2 中途從門口衝進來，前面有東西擋著。"""
        a, b = who(1), who(2)
        s = self.cut([a, b], route, {"face": "ACT01_anchor_head"} if route != "fl" else {"face": "ACT01_mine"})
        s.cut.update({"act": "演員1低頭對稿子。演員2從門口衝到桌子前面，手上抓著一疊紙。", "note": "左邊被一疊紙箱擋掉一點",
                      "block": {"first": [{"who": "ACT01", "mark": "seat", "pose": "sit_down"}], "last": [{"who": "ACT01", "mark": "seat", "pose": "sit_read"}, {"who": "ACT02", "mark": "front", "pose": "stand_talk"}]}, **more})
        return s

    def test_who_walks_in_is_not_in_the_first_picture(self):
        """中途衝進來的人：首幀沒有他，也不能提到他衝進來，不然圖裡會多畫一個人；尾幀才有。"""
        s = self.rush()
        text, pics = s.still("first")
        self.assertEqual(pics, ["ACT01_mine"], "你指定的臉是第一個人的")
        self.assertIn("Nobody else is in the picture.", text)
        self.assertIn("In the picture: the 27-year-old Taiwanese woman with long hair. Nobody else", text)
        self.assertIn("The woman sits at the desk", text)
        self.assertRegex(text, "The moment this begins: <.*低頭對稿子")
        self.assertNotIn("衝到", text)
        self.assertIn("Framing: <左邊被一疊紙箱擋掉一點>.", text)
        text, pics = s.still("last")
        self.assertEqual(pics, ["ACT01_mine", "ACT02_anchor_head"])
        self.assertIn("衝到", text)
        self.assertNotIn("Nobody", text)
        text = self.rush().text()
        self.assertIn("established by Picture 1 with the first 27-year-old Taiwanese woman with", text)
        self.assertEqual(text.count("is not in view yet and comes into the frame during the shot."), 1)
        self.assertRegex(text, "The first woman with .* and the second woman with .* settle into the pose")
        # 反過來：走掉的人，尾幀沒有他，也不提他做的事
        s = self.rush(act="演員1低頭對稿子。演員2跑出畫面。")
        s.cut["block"] = {"first": s.cut["block"]["last"], "last": s.cut["block"]["first"]}
        self.assertNotIn("跑出畫面", s.still("last")[0])
        self.assertIn("leaves the frame before the shot ends.", s.text())

    def test_two_people_at_one_spot(self):
        """衝到主播旁邊：兩個人派在同一個位置。站著的那個寫成在她旁邊，跟灰模畫的一樣，誰先寫都一樣。"""
        sat, up = {"who": "ACT01", "mark": "seat", "pose": "sit_read"}, {"who": "ACT02", "mark": "seat", "pose": "stand_talk"}
        for l in ([sat, up], [up, sat]):
            text = self.rush(block={"first": [sat], "last": l}).still("last")[0]
            self.assertRegex(text, r"The second woman with long hair stands and talks with one hand slightly raised, right next to the first woman with long hair\.")
            self.assertRegex(text, r"hands resting on the script\.")
        self.assertNotIn("right next to", self.rush().still("last")[0])
        self.assertIn("<Subject 2> stands and talks with one hand slightly raised, right next to <Subject 1>.", self.rush("ref", block={"first": [sat, up], "last": [sat, up]}).text())
        spot = [{"who": w, "mark": "seat", "pose": "stand", "x": x, "y": 1} for w, x in (("ACT01", -1), ("ACT02", 1))]
        self.assertNotIn("right next to", self.rush(block={"first": spot, "last": spot}).still("last")[0], "自己拍的場景，位置是拖的")

    def test_two_people_who_look_the_same_in_words(self):
        """兩個都是長頭髮、差不多歲數：每一句都要分得出是誰，臉才不會裝到別人身上。畫面外的人也不能跟畫面裡的混在一起。"""
        def names(a, b, hair=("long", "long"), **more):
            s = self.cut([who(1, height=a, hair=hair[0]), who(2, height=b, hair=hair[1])], **more)
            return s, s.still("first")[0], s.text()
        s, pic, film = names(168, 158)
        self.assertIn("Image 1 shows the face of the taller 27-year-old Taiwanese woman with long hair.", pic)
        self.assertIn("Image 2 shows the face of the shorter 27-year-old Taiwanese woman with long hair.", pic)
        self.assertIn("The shorter woman with long hair: 158 cm tall.", pic)
        self.assertIn("the taller 27-year-old Taiwanese woman with long hair and the shorter 27-year-old", film)
        self.assertEqual((names(158, 168)[0].short("ACT01"), names(160, 161)[0].short("ACT01"), names(160, 161)[0].short("ACT02")),
                         ("the shorter woman with long hair", "the first woman with long hair", "the second woman with long hair"))
        self.assertNotRegex(names(168, 158, ("long", "bob"))[1], "taller|shorter|first 27|second 27")
        s = self.cut([who(1)])
        s.people["ACT02"], s.people["ACT03"] = who(2), who(3, sex="M")
        self.assertEqual((s.short("ACT01"), s.short("ACT02"), s.short("ACT03")), ("the woman", "another woman", "a man"))

    def test_nobody_in_the_picture_yet(self):
        """空的門口：站位排過、是空的，就是沒人，不能當成沒排過把人放回去。沒排過的照舊，人都在。"""
        s = self.rush(who=["ACT02"], act="演員2推門走進來。", block={"first": [], "last": [{"who": "ACT02", "mark": "front", "pose": "stand"}]})
        text, pics = s.still("first")
        self.assertEqual(pics, [])
        self.assertIn("Nobody is in the picture.", text)
        self.assertNotIn("推門", text)
        self.assertIn("established by Picture 1 with nobody in view.", s.text())
        self.assertEqual(self.rush(block={}).still("first")[1], ["ACT01_mine", "ACT02_anchor_head"])
        self.assertNotIn("not in view", self.rush(block={}).text())

    def test_reference_route_says_who_comes_in(self):
        text = self.rush("ref").text()
        self.assertIn("<Subject 1> is visible", text)
        self.assertIn("<Subject 2> is not in view yet and comes into the frame during the shot.", text)
        self.assertIn("<Subject 1> and <Subject 2> are visible", self.rush("ref", block={}).text())

    def test_first_picture_follows_the_cut_before(self):
        """接著前一個 cut 拍：開頭有誰看前一個 cut 的結尾，因為首幀就是他的尾幀。"""
        s = self.rush(link="still")
        before = {**s.cut, "id": "C005", "in": -4, "out": 0, "link": "none", "last": "X", "block": {"first": [], "last": s.cut["block"]["last"]}}
        s.scene["cuts"].insert(0, before)
        s.i = 1
        self.assertEqual((s.on("first"), s.on("last")), (["ACT01", "ACT02"], ["ACT01", "ACT02"]))
        self.assertNotIn("not in view", s.text())

    def test_sliders_only_women_have(self):
        self.assertEqual([b["key"] for b in core.build_of({"sex": "M"})], [b["key"] for b in core.R["build"] if not b["key"].startswith("bust")])
        self.assertIn("a slightly low, soft, natural bust line", prompt.shape(who(1, build={"bust_shape": -0.6})))
        self.assertNotIn("bust", prompt.shape(who(1, sex="M", build={"bust": 2, "bust_shape": 2})))


if __name__ == "__main__":
    unittest.main()

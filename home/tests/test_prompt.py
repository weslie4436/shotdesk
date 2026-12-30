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
            "img": {k: "%s_%s" % (a, k) for k in ("anchor_head", "anchor_face", "view_front")}, **more}


CLOTHES = [{"id": "W03", "name": "藍套裝", "text": "淺藍西裝外套和窄裙", "img": "W03_pic"}, {"id": "W04", "name": "沒有圖的", "text": "黑洋裝", "img": ""}, {"id": "W05", "name": "行員制服", "text": "", "img": "W05_pic"}]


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
        a["img"] = {"face_front": "ACT01_face_front"}
        self.assertEqual(self.cut([a]).still("first")[1], ["ACT01_face_front"], "只有正面的，同一張不要給兩次")

    def test_front_and_half_turned_pictures(self):
        """頭部錨點常常是側著的，或下巴被切掉：他做的正面和半側也要給，一個角度一張。位子不夠就先拿掉這兩張，衣服和場景不能少。"""
        def full(i, **more):
            a = who(i, **more)
            a["img"].update(face_front=a["id"] + "_face_front", face_3q=a["id"] + "_face_3q", face_side=a["id"] + "_face_side")
            return a
        a, b = full(1, dress="W03"), full(2, dress="W05")
        plate = {"face": "ACT01_mine", "plate": "ROOM"}
        text, pics = self.cut([a], refs=plate).still("first", layout="G1")
        self.assertEqual(pics, ["G1", "ACT01_mine", "ACT01_face_front", "ACT01_face_3q", "W03_pic", "ROOM"], "一個人剛好六張")
        self.assertRegex(text, r"Image 3 shows the head of [^.]+ from the front\. Image 4 shows the head of [^.]+ turned halfway\.")
        self.assertIn("Image 5 is only for the clothes", text)
        self.assertEqual(self.cut([a, b], refs=plate).still("first", layout="G1")[1], ["G1", "ACT01_mine", "W03_pic", "ACT02_anchor_head", "W05_pic", "ROOM"], "兩個人就沒有位子了")
        self.assertEqual(self.cut([a], refs=plate).still("first", layout="G1", most=3)[1], ["G1", "ACT01_mine", "ROOM"], "一次只看得懂三張的模型")
        room = lambda who, most: self.cut(who, refs=plate).still("first", layout="G1", real=True, most=most)[1]
        self.assertEqual(room([a], 6), pics, "位子夠就通通給")
        self.assertEqual(room([a], 4), ["G1", "ACT01_mine", "ACT01_face_front", "W03_pic"], "站位圖上已經是真的房間，先拿掉的是空景圖")
        self.assertEqual(room([a, b], 6), ["G1", "ACT01_mine", "ACT01_face_front", "W03_pic", "ACT02_anchor_head", "W05_pic"])
        bare = self.cut([a], refs=plate).still("first", layout="G1", real=True, room=True)
        self.assertEqual(bare[1], pics[:-1], "只畫人站的地方，背景會蓋回空景原圖，不用再給它看空景")
        self.assertNotIn("the empty room", bare[0])
        self.assertEqual(self.cut([a]).still("last", before="FIRST")[1], ["FIRST", "ACT01_anchor_head"], "首幀上已經有的人照首幀")
        suit = CLOTHES[0]
        self.assertEqual(prompt.cast(a, "view_front", layout="G1", wear=suit)[1], ["G1", "ACT01_anchor_head", "ACT01_face_front", "ACT01_face_3q", "W03_pic"])
        self.assertEqual(prompt.cast(a, "face_front")[1], ["ACT01_anchor_face", "ACT01_anchor_head", "ACT01_face_3q"], "正在重出正面，不能拿舊的正面去抄")
        self.assertNotIn("ACT01_face_front", prompt.cast({**a, "local": True}, "view_back", layout="G1")[1], "背面看不到臉")

    def test_traits_go_into_every_picture(self):
        a = who(1, marks="左臉頰小痣", keep="頭髮不可剪短")
        for text in (self.cut([a]).still("last")[0], self.cut([a], "ref", {"face": "ACT01_anchor_head"}).text(), prompt.cast(a, "view_front")[0], prompt.cast(a, "expr_2", "笑")[0]):
            self.assertIn("左臉頰小痣", text)
            self.assertIn("頭髮不可剪短", text)

    def test_clothes_in_the_features_stay_out(self):
        """特徵裡順手寫了衣服：他穿什麼另外講了，那幾句就不帶進去，不然換穿別套會兩件打架。什麼都沒寫的人照舊帶，至少有件衣服。"""
        a = who(1, marks="左臉頰小痣；深藍西裝", keep="紅裙不可過長；珍珠項鍊不可移除", wear="灰色帽T")
        for text in (self.cut([a]).still("first")[0], self.cut([a], "ref", {"face": "ACT01_anchor_head"}).text(), prompt.cast(a, "view_front")[0], prompt.cast({**a, "wear": ""}, "view_front", wear=CLOTHES[0])[0]):
            self.assertIn("左臉頰小痣", text)
            self.assertIn("珍珠項鍊不可移除", text)
            self.assertNotIn("深藍西裝", text)
            self.assertNotIn("紅裙", text)
        self.assertIn("深藍西裝", prompt.cast({**a, "wear": ""}, "view_front")[0])
        table = {"左臉頰小痣；深藍西裝": "A small mole on the left cheek; a navy suit."}      # 英文對照是整句對整句，先查到再拿掉
        text = prompt.cast(a, "view_front", say=lambda t: table.get(t, t))[0]
        self.assertIn("Distinctive marks: A small mole on the left cheek.", text)
        self.assertNotIn("navy", text)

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

    def test_reads_like_one_sentence(self):
        for said, want in (("a white shirt", "The woman wears a white shirt."), ("T-shirt", "The woman wears T-shirt."), ("ID card", "The woman wears ID card.")):
            s = self.cut([who(1, wear="白襯衫")])
            s.say = lambda t: said
            self.assertIn(want, s.still("first")[0])

    def suited(self, people, wear, *more, **k):
        """在分鏡挑好這場誰穿哪一套。"""
        s = self.cut(people, *more, **k)
        s.scene["wear"] = wear
        return s

    def test_a_suit_for_this_scene(self):
        """分鏡上挑的衣服：這場從頭到尾都穿它，選角那邊的不動。只抄衣服，身材還是這個人的。"""
        a, b = who(1, dress="W03", wear="白襯衫"), who(2, local=True, wear="自己的外套")
        text, pics = self.suited([a, b], {"ACT01": "W05", "ACT02": "W03"}).still("first")
        self.assertEqual(sorted(pics), sorted(["ACT01_anchor_head", "ACT02_anchor_head", "W05_pic", "W03_pic", "ACT02_view_front"]))
        self.assertIn("wears <行員制服>", text, "沒有說明就寫名字")
        self.assertIn("wears <淺藍西裝外套和窄裙>", text)
        self.assertNotIn("白襯衫", text)
        self.assertNotIn("自己的外套", text)
        n = pics.index("ACT02_view_front") + 1
        self.assertRegex(text, r"Image %d shows the body of [^.]*\. Keep this build and height, but not these clothes\." % n)
        self.assertNotIn("Keep this build and these clothes", text)
        self.assertIn("whatever is worn on the head or neck", text)
        # 沒挑的人照舊；挑的那套後來從服裝庫拿掉了，也照舊
        for wear in ({}, {"ACT02": "W99"}, {"ACT09": "W03"}):
            text, pics = self.suited([a, b], wear).still("first")
            self.assertIn("W03_pic", pics)
            self.assertIn("wears <白襯衫>", text)
            self.assertIn("Keep this build and these clothes", text)

    def test_a_picture_in_that_suit_is_used_alone(self):
        """他已經有穿著這套的定裝照：直接用那張，不要拿全身照和衣服圖去拼。這個 cut 指定了別張衣服狀態，就照 cut 的。"""
        a = who(1, local=True, outfits=[{"id": "ACT01_X1", "name": "外套脫到一半"}, {"id": "ACT01_X2", "name": "行員制服", "wear": "W05"}])
        for refs in ({}, {"body": "ACT01_view_front"}):
            text, pics = self.suited([a], {"ACT01": "W05"}, refs=refs).still("first")
            self.assertEqual(pics, ["ACT01_anchor_head", "ACT01_X2"])
            self.assertIn("Keep this build and these clothes", text)
            self.assertNotIn("行員制服", text)
        text, pics = self.suited([a], {"ACT01": "W05"}, refs={"body": "ACT01_X1"}).still("first")
        self.assertEqual(pics, ["ACT01_anchor_head", "ACT01_X1"], "這個 cut 說了算")
        got = dict(self.suited([a], {"ACT01": "W05"}, "ref", {"face": "ACT01_anchor_head", "body": "ACT01_view_front"}).pictures())
        self.assertEqual(got, {"ACT01:face": "ACT01_anchor_head", "ACT01:body": "ACT01_X2"})

    def test_reference_route_does_not_show_the_old_clothes(self):
        """看參考圖拍的：這場換了一套、又沒有穿著它的定裝照，就不給它看穿舊衣服的全身照，身材和衣服用寫的。"""
        a, b = who(1, local=True, build={"waist": -1.6}), who(2, local=True)
        s = self.suited([a, b], {"ACT01": "W03", "ACT02": "W05"}, "ref", {"face": "ACT01_anchor_head", "body": "ACT01_view_front"})
        got = dict(s.pictures())
        self.assertEqual({k for k in got if k.endswith(":body")}, set())
        text = s.text()
        self.assertIn("a very slim waist", text)
        self.assertIn("Clothes: <淺藍西裝外套和窄裙>.", text)
        self.assertIn("Clothes: <行員制服>.", text)
        s = self.suited([a, b], {}, "ref", {"face": "ACT01_anchor_head", "body": "ACT01_view_front"})
        self.assertEqual({k: v for k, v in s.pictures() if k.endswith(":body")}, {"ACT01:body": "ACT01_view_front", "ACT02:body": "ACT02_view_front"})
        self.assertNotIn("Clothes:", s.text())

    def test_who_walks_in_gets_clothes_in_the_last_picture(self):
        """中途走進來的人，首幀上沒有他，尾幀照首幀抄也抄不到：身體和衣服要另外給，不然會亂穿。原本就在的人照首幀，不另外給。"""
        for final, pic in ((False, None), (True, "ACT02_view_front")):
            s = self.rush()
            s.people["ACT02"].update({"local": final, "wear": "灰色帽T"})
            text, pics = s.still("last", before="FIRST")
            self.assertEqual(pics[:3], ["FIRST", "ACT01_mine", "ACT02_anchor_head"])
            self.assertEqual(pics[3:], [pic] if pic else [])
            self.assertEqual("wears <灰色帽T>" in text, not final)
            self.assertEqual("Keep this build and these clothes" in text, final)
            self.assertEqual(text.count("wears <"), 0 if final else 1)
        s = self.rush()
        s.scene["wear"] = {"ACT01": "W03", "ACT02": "W05"}
        text, pics = s.still("last", before="FIRST")
        self.assertIn("W05_pic", pics)
        self.assertNotIn("W03_pic", pics, "原本就在的人，衣服照首幀")

    def test_what_they_wore_is_written_on_the_picture(self):
        """靜圖上記著誰穿哪一套，之後換衣服才講得出哪幾張是舊的。尾幀照首幀記的寫；首幀是自己傳的就不知道，不寫。"""
        s = self.rush()
        s.people["ACT01"]["dress"] = "W03"
        self.assertEqual((s.worn("first"), s.worn("last")), ({"ACT01": "W03"}, {"ACT01": "W03", "ACT02": ""}))
        s.scene["wear"] = {"ACT01": "W05", "ACT02": "W99"}
        self.assertEqual(s.worn("first"), {"ACT01": "W05"})
        self.assertEqual(s.worn("last", {"ACT01": "W03"}), {"ACT01": "W03", "ACT02": ""}, "首幀還是舊的那套，尾幀照它抄")
        self.assertEqual(s.worn("last", {}), {"ACT02": ""})

    def rush(self, route="fl", **more):
        """演員1 坐在主播位對稿子，演員2 中途從門口衝進來，前面有東西擋著。"""
        a, b = who(1), who(2)
        s = self.cut([a, b], route, {"face": "ACT01_anchor_head"} if route != "fl" else {"face": "ACT01_mine"})
        s.cut.update({"act": "演員1低頭對稿子。演員2從門口衝到桌子前面，手上抓著一疊紙。", "note": "左邊被一疊紙箱擋掉一點",
                      "block": {"first": [{"who": "ACT01", "mark": "seat", "pose": "sit_down"}], "last": [{"who": "ACT01", "mark": "seat", "pose": "sit_read"}, {"who": "ACT02", "mark": "front", "pose": "stand_talk"}]}, **more})
        return s

    def test_bigger_head_anchor(self):
        """頭部錨點太小：照它出一張大的。只有頭、不能有衣服和身材的話，也要講明手上那張是糊的。大張的照舊不講。"""
        a = {**who(1), "marks": "", "wear": "灰色帽T", "img": {"anchor_head": "ACT01_small"}}
        text, pics = prompt.cast(a, "anchor_head", wear=CLOTHES[0])
        self.assertEqual(pics, ["ACT01_small"])
        self.assertIn("The head only, large in the frame", text)
        self.assertIn("Image 1 is small and soft", text)
        self.assertNotIn("灰色帽T", text)
        self.assertNotIn("The body", text)
        self.assertNotIn("small and soft", prompt.cast(a, "face_front")[0])

    def test_no_age_is_not_made_up(self):
        """沒填年齡：不替他寫一個數字，六十歲的人才不會被講成三十歲，只講他是成年人。有填就照填的寫，選角和拍片都一樣。"""
        p = {**who(1), "sex": "M", "age": None, "hair": "thin"}
        self.assertEqual(prompt.person(p), "adult Taiwanese man with thinning, balding hair")
        self.assertEqual(prompt.person({**p, "age": 62}), "62-year-old Taiwanese man with thinning, balding hair")
        text, _ = prompt.cast(p, "view_front")
        self.assertIn("In the picture: the adult Taiwanese man with", text)
        self.assertNotIn("year", text)
        self.assertIn("He looks exactly 62 years old", prompt.cast({**p, "age": 62}, "view_front")[0])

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

    def test_whose_face_shows(self):
        """出好圖要比臉：這張圖看得到誰、從左到右怎麼排。"""
        def seen(which, first=None, last=None, **more):
            people, row = self.rush(block={"first": first, "last": last} if first is not None else {}, **more).faces(which)
            return [p["id"] for p in people], row
        a, b = {"who": "ACT01", "mark": "seat"}, {"who": "ACT02", "mark": "front"}
        self.assertEqual(seen("first"), (["ACT01", "ACT02"], None), "沒排站位就是這個 cut 的人都在")
        self.assertEqual((seen("first", [a], [a, b]), seen("last", [a], [a, b])), ((["ACT01"], ["ACT01"]), (["ACT01", "ACT02"], ["ACT01", "ACT02"])), "還沒走進來的不算")
        self.assertEqual([seen("last", [a], [a, {**b, "mark": "deskR"}], cam=c)[1] for c in "AD"], [["ACT01", "ACT02"], ["ACT02", "ACT01"]], "同一個站位，從主播背後拍過去左右就反過來")
        self.assertEqual([seen("last", [a], [a, x], cam=c)[1] for x, c in (({**b, "mark": "seat"}, "A"), ({**b, "mark": "沒這個"}, "A"), (b, "沒這台"), ({"who": "ACT02", "mark": "crew"}, "A3"))], [None] * 4, "兩個擠在同一點、查不到、站在鏡頭後面：不亂猜")
        self.assertEqual(seen("last", [a], [{**a, "x": 0.7}, {**b, "x": 0.2}]), (["ACT01", "ACT02"], ["ACT02", "ACT01"]))
        self.assertEqual(seen("last", [a], [{**a, "x": 0.7}, {**b, "x": 0.2, "turn": "back"}]), (["ACT01"], ["ACT01"]), "背對鏡頭的看不到臉")
        self.assertEqual(seen("first", [], []), ([], None))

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

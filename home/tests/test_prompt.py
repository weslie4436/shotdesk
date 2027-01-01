# -*- coding: utf-8 -*-
"""提示詞：誰的圖拿來用、誰的不行，特徵和衣服有沒有帶進去。"""
import json
import os
import re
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
        self.assertEqual(prompt.cast(a, "view_front", layout="G1", wear=suit)[1], ["ACT01_view_front", "G1", "ACT01_anchor_head", "ACT01_face_front", "ACT01_face_3q", "W03_pic"], "剛好六張")
        self.assertEqual(prompt.cast(a, "face_front")[1], ["ACT01_anchor_face", "ACT01_anchor_head", "ACT01_face_3q"], "正在重出正面，不能拿舊的正面去抄")
        self.assertNotIn("ACT01_face_front", prompt.cast({**a, "local": True}, "view_back", layout="G1")[1], "背面看不到臉")

    def test_formal_frame_from_his_draft(self):
        """照他挑好的構圖出正式的：要改的那張放第一，不提灰模；臉上的痣、皮膚的瑕疵交給照片，不用寫的（寫了會畫成一片黑點）。身高體型照樣寫。"""
        a, b = who(1, dress="W03", height=167, marks="左臉頰小痣"), who(2, dress="W05", marks="雀斑")
        text, pics = self.cut([a]).still("first", layout="G1", real=True, room=True, edit=True, draft="D1")
        self.assertEqual(pics, ["D1", "ACT01_anchor_head", "W03_pic"], "構圖上的衣服是小顆畫的，圖案會糊，衣服圖要一起給")
        self.assertRegex(text, "Image 1 is the photo to edit\\. Replace the person in it with the real person described below: .*Image 2 shows the face of ")
        self.assertEqual([x in text for x in ("mannequin", "痣", "blemishes", "opening frame", "167 cm tall", "visible pores")], [False, False, False, False, True, True], text)
        at = {"first": [{"who": "ACT01", "pose": "stand", "x": 0.3, "y": 0.4, "far": 3, "size": 0.2, "head": 1, "body": 0, "look": 0}, {"who": "ACT02", "pose": "stand", "x": 0.7, "y": 0.4, "far": 3, "size": 0.2, "head": 1, "body": 0, "look": 0}]}
        both = self.cut([a, b])
        both.seen = at
        text, pics = both.still("first", layout="G1", real=True, room=True, edit=True, draft="D1", most=3)
        self.assertEqual(pics, ["D1", "ACT01_anchor_head", "ACT02_anchor_head"], "一次只看得懂三張：兩張臉要留著，衣服照構圖和寫的")
        self.assertIn("The woman on the left wears <淺藍西裝外套和窄裙>.", text)
        self.assertRegex(text, "Replace every person in it with the real person described below: .*The person on the left in Image 1 is the woman in Image 2, .*The person on the right in Image 1 is the woman in Image 3, ")
        text, pics = self.cut([a]).still("last", layout="G1", before="F1", real=True, room=True, edit=True, draft="D1")
        self.assertEqual(pics[:2], ["D1", "F1"])
        self.assertRegex(text, "Image 1 is the photo to edit\\. .*Image 2 is the opening frame of this same shot\\.")

    def test_models_that_edit_see_the_staging_as_a_photo(self):
        """會自己改照片的那幾顆：站位圖講成「要改的那張照片」，假人哪裡要換掉一樣一樣點名，不然它會留一半。看不到臉的不能講眼睛嘴巴。小顆的句子不變。"""
        a, b = who(1, dress="W03", marks="左臉頰小痣"), who(2, dress="W05")
        big = lambda s, **more: s.still("first", layout="G1", real=True, room=True, edit=True, **more)
        text, pics = big(self.cut([a]))
        self.assertEqual(pics, ["G1", "ACT01_anchor_head", "W03_pic"])
        self.assertRegex(text, "^Image 1 is the photo to edit\\. It shows the real room with a grey mannequin in it\\. Replace the whole mannequin .*Nothing of the mannequin may be left: a real face with eyes and a mouth, real hands")
        self.assertEqual([x in text for x in ("痣", "blemishes", "standing in for the people", "clutter")], [False] * 4, "房間是照片，不能再說有雜物，它會自己放一盤點心：" + text)
        self.assertIn("clutter", self.cut([a]).still("first", layout="G1", edit=True)[0], "房間還是灰模的，要它自己畫，照講")
        self.assertIn("the arms and hands are exactly where the mannequin has them", text, "衣服圖上那個人的手勢不要抄")
        text = big(self.cut([a, b]))[0]
        self.assertRegex(text, "It shows the real room with grey mannequins in it\\. Replace every mannequin .*make it the same black mesh office chair")
        behind = self.cut([a])
        behind.seen = {"first": [{"who": "ACT01", "pose": "stand", "x": 0.5, "y": 0.4, "far": 3, "size": 0.2, "head": 1, "body": 180, "look": 180}]}
        text = big(behind)[0]
        self.assertEqual(("eyes and a mouth" in text, "own face, hair" in text, "real hair, real hands" in text), (False, False, True), text)
        behind.seen = {"first": [{"who": "ACT01", "pose": "cover", "x": 0.5, "y": 0.4, "far": 3, "size": 0.2, "head": 1, "body": 0, "look": 0}]}
        text = big(behind)[0]
        self.assertEqual([x in text for x in ("eyes and a mouth", "Keep this exact face", "Do not uncover the face")], [False, False, True], "手摀著臉的也不能講，講了手會放下來")
        text = self.cut([a]).still("first", layout="G1", real=True, room=True)[0]
        self.assertEqual(("standing in for the people" in text, "where the mannequin has them" in text, "ordinary clutter" in text), (True, False, True), text)

    def test_big_models_see_lines_not_a_mannequin(self):
        """會自己改照片的那幾顆會把灰色假人當成照片的一部分留著，真人畫在旁邊（實測過）。站位圖帶了關節在哪，就改看骨架線：句子裡不能再有假人，要換的那張標得出來。
        沒帶關節的舊站位圖、骨架線畫不出來的、小顆的，照舊講假人。"""
        a, b = who(1, dress="W03"), who(2, dress="W05")
        at = lambda *l, **more: [{"who": w, "pose": "sit", "x": x, "y": 0.4, "far": 3, "size": 0.2, "head": 1, "body": 0, "look": 0, "bones": [[x, 0.4]] * 18, **more} for w, x in l]      # noqa: E731

        def shoot(people, seen, which="first", **more):
            s = self.cut(people)
            s.seen = seen
            text, pics = s.still(which, layout="G1", real=True, **{"room": True, "edit": True, "most": 3, **more})
            return text, pics, [str(x) for x in pics if isinstance(x, prompt.Lines)]
        one, two = at(("ACT01", 0.5)), at(("ACT01", 0.3), ("ACT02", 0.7))
        text, pics, lines = shoot([a], {"first": one})
        self.assertEqual((pics, lines), (["G1", "ACT01_anchor_head", "W03_pic"], ["G1"]))
        self.assertRegex(text, "^Image 1 is the photo to edit\\. It shows the real room, with a coloured stick figure drawn on it that marks where the person is\\. .*None of the coloured lines and dots may be left\\. ")
        self.assertIn("the arms and hands are exactly where the stick figure has them", text)
        self.assertNotIn("mannequin", text)
        text, pics, lines = shoot([a, b], {"first": two})
        self.assertEqual((lines, [str(x.suit) for x in pics[1:]]), (["G1"], ["W03_pic", "W05_pic"]))
        self.assertRegex(text, "with coloured stick figures drawn on it .*Replace every stick figure .*The stick figure on the left is the woman in Image 2, .*The stick figure on the right is the woman in Image 3, ")
        self.assertIn("sits on the same black mesh office chair as the one at the desk", text, "副位的椅子不在空景裡，圖上也沒有，要講")
        self.assertNotIn("mannequin", text)
        text, pics, lines = shoot([a], {"first": one, "last": one}, "last", before="S1", kept={"ACT01": "W03"})
        self.assertEqual((pics, lines), (["S1", "G1", "ACT01_anchor_head"], ["G1"]))
        self.assertRegex(text, "the person moves into the pose of the coloured stick figure in Image 2, at exactly the same position and size as the stick figure\\. .*None of the coloured lines and dots may be left in the photo\\.")
        self.assertNotIn("mannequin", text)
        hidden = shoot([a], {"first": at(("ACT01", 0.5), body=180, look=180)})[0]
        self.assertEqual(("eyes and a mouth" in hidden, "stick figure" in hidden), (False, True), "背對鏡頭的不能講眼睛嘴巴")
        old = [{k: v for k, v in r.items() if k != "bones"} for r in two]
        for why, (text, pics, lines) in (("舊的站位圖", shoot([a, b], {"first": old})), ("有一個人沒帶", shoot([a, b], {"first": [two[0], old[1]]})), ("骨架線畫不出來", shoot([a], {"first": one}, grey=True)),
                                         ("整張重畫的", shoot([a], {"first": one}, room=False)), ("小顆的", shoot([a], {"first": one}, edit=False))):
            self.assertEqual((lines, "stick figure" in text, "mannequin" in text), ([], False, True), why)

    def test_big_models_see_the_face_from_the_front_and_nothing_else(self):
        """會自己改照片的那幾顆，給它看什麼就抄什麼：頭部錨點側著往上看，頭就跟著轉；正面近照拍得到衣服，衣服就跟著換。所以認臉看正面近照，而且只留頭（heads.only 會裁）。小顆的照舊。"""
        a = who(1, dress="W03")
        a["img"].update(face_front="ACT01_face_front", face_3q="ACT01_face_3q", face_side="ACT01_face_side")
        big = lambda edit=True, people=(a,), refs=None, **more: self.cut(list(people), refs=refs).still("first", layout="G1", real=True, room=True, edit=edit, **more)[1]      # noqa: E731
        heads = lambda pics: [str(x) for x in pics if isinstance(x, prompt.Head)]                              # noqa: E731
        self.assertEqual((big(), heads(big())), (["G1", "ACT01_face_front", "W03_pic"], ["ACT01_face_front"]))
        self.assertEqual((big(edit=False)[:3], heads(big(edit=False))), (["G1", "ACT01_anchor_head", "ACT01_face_front"], []))
        self.assertEqual(heads(big(refs={"face": "ACT01_mine"})), ["ACT01_mine"], "這個 cut 指定了哪張臉就照他的，一樣只留頭")
        self.assertEqual(heads(big(people=[who(1)])), ["ACT01_anchor_head"], "沒有近照的才看頭部錨點")
        self.assertEqual(big(people=[a, who(2, dress="W05")], most=3), ["G1", "ACT01_face_front", "ACT02_anchor_head"])

    def test_two_people_and_only_three_pictures(self):
        """一次只看得懂三張的那顆，兩個人同框：站位圖加兩張臉就滿了，衣服只剩用寫的，畫出來不是他給的那套。所以一個人一張，左邊頭、右邊衣服。擺得下的、小顆的不拼。"""
        a, b = who(1, dress="W03"), who(2, dress="W05")
        def shoot(*l, most=3, edit=True, wear=None):
            s = self.cut(list(l))
            s.scene["wear"], s.seen = wear or {}, {"first": [{"who": p["id"], "pose": "sit", "x": x, "y": 0.4, "far": 3, "size": 0.2, "head": 1, "body": 0, "look": 0} for p, x in zip(l, (0.3, 0.7))]}
            return s.still("first", layout="G1", real=True, room=True, edit=edit, most=most)
        text, pics = shoot(a, b)
        self.assertEqual([(str(x), str(getattr(x, "suit", "")), (getattr(getattr(x, "suit", None), "who", None) or {}).get("id")) for x in pics],
                         [("G1", "", None), ("ACT01_anchor_head", "W03_pic", "ACT01"), ("ACT02_anchor_head", "W05_pic", "ACT02")])
        self.assertRegex(text, "Image 2 shows .* twice, side by side on a plain background: the head up close on the left, the clothes on the right\\. .*Image 3 shows .* twice, side by side")
        self.assertRegex(text, "The mannequin on the left is the woman in Image 2, .*The mannequin on the right is the woman in Image 3, ")
        self.assertIn(" wears <淺藍西裝外套和窄裙>.", text, "衣服再寫一次，兩個人才不會穿反")
        for why, (text, pics) in (("一個人擺得下", shoot(a)), ("六張都擺得下", shoot(a, b, most=6)), ("小顆的", shoot(a, b, edit=False))):
            self.assertEqual(("side by side" in text, any(isinstance(x, prompt.Both) for x in pics)), (False, False), why)
        b["outfits"] = [{"id": "ACT02_X1", "name": "行員制服", "wear": "W05"}]
        text, pics = shoot(a, b, wear={"ACT02": "W05"})
        self.assertEqual([str(x.suit) for x in pics[1:]], ["W03_pic", "ACT02_X1"], "出過這套定裝照的，右邊放他自己那張")
        self.assertIn("the head up close on the left, the whole body in these clothes on the right", text)

    def test_a_cap_on_the_approved_photo_does_not_come_along(self):
        """核准的近照戴著帽子，這場換穿沒有帽子的那套：講明白頭上什麼都沒有，額頭和頭髮是什麼樣子。還穿原本那套的、小顆的，句子不變。"""
        cap = {"id": "W20", "name": "警衛", "text": "深藍色制服、大盤帽", "sex": "M", "img": "W20_pic"}
        guard = who(1, sex="M", hair="short", dress="W20", wear="深藍色制服、大盤帽", table={"dress": "W20", "wear": "深藍色制服、大盤帽"})
        def said(edit=True, wear=None, **more):
            s = self.cut([{**guard, **more}])
            s.lib["wardrobe"] = s.lib["wardrobe"] + [cap]
            s.scene["wear"] = {"ACT01": wear} if wear else {}
            return s.still("first", layout="G1", real=True, room=True, edit=edit)[0]
        self.assertRegex(said(wear="W03"), "Keep this exact face, age, skin and every other detail of the face, but nothing that is worn on the head there\\. The head is bare: .*forehead of normal height\\.")
        self.assertIn("The head is bare", said(dress="W03", wear=None), "平常穿的換成沒有帽子的也一樣")
        for why, text in (("還穿制服", said()), ("小顆的", said(edit=False, wear="W03"))):
            self.assertNotIn("The head is bare", text, why)
            self.assertIn("Keep this exact face, age, skin and hair.", text, why)

    def test_a_last_frame_is_the_first_one_with_a_new_pose(self):
        """會自己改照片的那幾顆出尾幀：要改的是挑好的首幀，站位圖只看姿勢，不然它會把假人的灰褲子抄下來。衣服照首幀記的那一套再寫一次，不是照現在挑的；這個 cut 會動到衣服的不寫。
        中間才走進來的人首幀上沒有，那張就照站位圖改，他的衣服另外給。"""
        a, b, c = who(1, dress="W05"), who(2, dress="W05"), who(3, sex="M", wear="灰色襯衫")
        at = lambda *who_: {"first": [{"who": w, "pose": "sit", "x": x, "y": 0.4, "far": 3, "size": 0.2, "head": 1, "body": 0, "look": 0} for w, x in who_]}      # noqa: E731
        last = lambda s, **more: s.still("last", layout="G1", before="S1", real=True, room=True, **{"edit": True, "kept": {"ACT01": "W03", "ACT03": ""}, **more})      # noqa: E731
        text, pics = last(self.cut([a]))
        self.assertEqual(pics, ["S1", "G1", "ACT01_anchor_head"])
        self.assertRegex(text, "^Image 1 is the photo to edit\\. It is the opening frame of this same shot\\. .*the person moves into the pose of the grey mannequin in Image 2, .* Image 2 is only a guide for the pose\\.")
        self.assertIn("The woman wears <淺藍西裝外套和窄裙>.", text, "首幀穿的是 W03，現在選角換成別套也不管")
        self.assertNotIn("Replace the whole mannequin", text)
        for why, k in (("首幀沒記", {"kept": {}}), ("那一套刪掉了", {"kept": {"ACT01": "W99"}})):
            self.assertNotIn(" wears ", last(self.cut([a]), **k)[0], why)
        off = self.cut([a])
        off.cut["act"] = "脫下西裝外套"
        self.assertNotIn(" wears ", last(off)[0], "正在脫的不能講還穿著")
        both = self.cut([a, c])
        both.seen = {**at(("ACT01", 0.3), ("ACT03", 0.7)), "last": at(("ACT01", 0.3), ("ACT03", 0.7))["first"]}
        text, pics = last(both, most=3)
        self.assertEqual(pics, ["S1", "G1", "ACT01_anchor_head"])
        self.assertIn("every person moves into the pose of the grey mannequin of that person in Image 2", text)
        self.assertIn("The man wears <灰色襯衫>.", text)
        gone = self.cut([a, c])
        gone.seen = {**at(("ACT01", 0.3), ("ACT03", 0.7)), "last": at(("ACT01", 0.3))["first"]}
        gone.cut["block"] = {"first": [{"who": "ACT01", "mark": "seat"}, {"who": "ACT03", "mark": "seat2"}], "last": [{"who": "ACT01", "mark": "seat"}]}
        self.assertIn("Take the man on the right out of the picture.", last(gone)[0])
        later = self.cut([a, b])
        later.seen = at(("ACT01", 0.3))
        text, pics = last(later)
        self.assertIn("wearing the clothes of the opening frame or, for whoever is not in it, the clothes described below. ", text)
        self.assertEqual([x for x in pics if str(x).startswith("W")], ["W05_pic"], "後來才進來的人給衣服圖，原本就在的照首幀")
        self.assertRegex(last(self.cut([a]), edit=False)[0], "Image 1 is the opening frame of this same shot\\. .*Image 2 is the real room with grey mannequins standing in for the people", "小顆的照舊")

    def test_big_models_are_told_where_the_hair_ends(self):
        """衣服圖上那個人的長髮，會自己改照片的那幾顆會照著抄：及肩、鮑伯的講清楚到哪裡為止。長髮每個人長度不一樣，不講；看不到頭的不講；小顆的句子不變。"""
        said = lambda hair, edit=True, **more: re.findall("The hair of [^.]*\\.", self.cut([who(1, hair=hair)]).still("first", layout="G1", real=True, room=True, edit=edit, **more)[0])
        self.assertEqual(said("mid"), ["The hair of the woman ends at the shoulders, exactly as long as the hair of the mannequin."])
        self.assertEqual(said("bob"), ["The hair of the woman ends at the chin, exactly as long as the hair of the mannequin."])
        self.assertEqual(said("mid", draft="S1"), ["The hair of the woman ends at the shoulders."], "照構圖畫的，圖上沒有假人")
        self.assertEqual([said("long"), said("short"), said("mid", edit=False)], [[], [], []])
        off = self.cut([who(1, hair="mid")])
        off.seen = {"first": [{"who": "ACT01", "pose": "stand", "x": 0.5, "y": 0.4, "far": 1, "size": 0.2, "head": 0, "torso": True, "out": True, "body": 0, "look": 0}]}
        self.assertNotIn("The hair of", off.still("first", layout="G1", real=True, room=True, edit=True)[0])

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
        self.assertIn("深藍西裝", prompt.cast({**a, "wear": "", "img": {"anchor_head": "ACT01_anchor_head"}}, "view_front")[0])
        self.assertNotIn("深藍西裝", prompt.cast({**a, "wear": ""}, "view_front")[0], "有全身照就照那身穿，不用再講")
        table = {"左臉頰小痣；深藍西裝": "A small mole on the left cheek; a navy suit."}      # 英文對照是整句對整句，先查到再拿掉
        text = prompt.cast(a, "view_front", say=lambda t: table.get(t, t))[0]
        self.assertIn("Distinctive marks: A small mole on the left cheek.", text)
        self.assertNotIn("navy", text)

    def test_clothes_from_the_wardrobe(self):
        """服裝庫的圖只抄衣服。沒定案、定案的都是照自己的身材換上去。"""
        a = who(1, dress="W03", wear="")
        lib = {"people": [a], "wardrobe": CLOTHES}
        suit = prompt.outfit_of(lib, a)
        text, pics = prompt.cast(a, "view_front", layout="ACT01_G1", wear=suit)
        self.assertEqual(pics, ["ACT01_view_front", "ACT01_G1", "ACT01_anchor_head", "W03_pic"])
        self.assertIn("take off these clothes and dress the person", text)
        self.assertIn("Image 4 is only for the clothes", text)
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
        self.assertIn("The same framing and pose as Image 1", text)
        text, pics = prompt.cast(done, "outfit", wear=suit, layout="G1")                      # 換一整套：給灰模，畫面裡才不會多一個人
        self.assertEqual(pics, ["ACT02_view_front", "G1", "ACT02_anchor_head", "W03_pic"])
        self.assertNotIn("as Image 1", text)
        self.assertEqual(prompt.cast(a, "view_front", wear=CLOTHES[1])[1], ["ACT01_view_front", "ACT01_anchor_head"], "沒有圖就只用寫的")

    def test_copied_bodies_are_made_theirs_first(self):
        """模型的身材是照圖抄的：衣服圖上的人、雲端的全身照都是一般身材，要先推成他的（home/body.py）。在本地定案的那張本來就對，不推。"""
        asks = lambda pics: {str(x): (x.who["id"], x.head) for x in pics if getattr(x, "who", None)}                 # noqa: E731
        a, b = who(1, dress="W03", build={"waist": 1}), who(2, local=True, dress="W05", build={"hip": 1})
        suit = CLOTHES[0]
        self.assertEqual(asks(prompt.cast(a, "view_front", layout="G1", wear=suit)[1]), {"ACT01_view_front": ("ACT01", True), "W03_pic": ("ACT01", False)})
        self.assertEqual(asks(prompt.cast(b, "outfit", layout="G1", wear=suit)[1]), {"W03_pic": ("ACT02", False)})
        self.assertEqual(asks(prompt.cast(b, "view_side", layout="G1", wear=suit)[1]), {}, "側面照定案的正面那身穿")
        new = {**b, "shots": {"ACT02_view_front": {"hip": -1}, "ACT02_S09": {"hip": 1}}, "outfits": [{"id": "ACT02_S08"}, {"id": "ACT02_S09"}]}                                             # 定案之後他又動了滑桿：照片從原本的身材推過去
        own = prompt.cast(new, "view_side", layout="G1")[1][0]
        self.assertEqual((own, own.base, own.view), ("ACT02_view_front", {"build": {"hip": -1}}, "view_front"))
        got = {i: prompt.theirs(i, {**new, "img": {**new["img"], "view_side": "ACT02_x"}, "shots": {**new["shots"], "ACT02_x": {}}}) for i in ("ACT02_S08", "ACT02_S09", "ACT02_x")}
        self.assertEqual({i: (getattr(x, "base", None), getattr(x, "view", None)) for i, x in got.items()}, {"ACT02_S08": (None, None), "ACT02_S09": ({"build": {"hip": 1}}, "view_front"), "ACT02_x": ({"build": {}}, "view_side")}, "沒記的不推")
        self.assertEqual([getattr(x, "base", None) for x in self.cut([new]).still("first", layout="G1")[1] if x == "ACT02_view_front"], [{"build": {"hip": -1}}], "拍戲的時候也一樣")
        self.assertEqual(asks(prompt.cast(a, "face_front")[1]), {})
        self.assertEqual(asks(self.cut([a]).still("first", layout="G1", real=True, room=True)[1]), {"W03_pic": ("ACT01", False)})
        self.assertEqual(asks(self.suited([a, b], {"ACT01": "W05", "ACT02": "W03"}).still("first")[1]), {"W05_pic": ("ACT01", False), "W03_pic": ("ACT02", False)}, "誰穿就推成誰的")
        self.assertEqual(json.loads(json.dumps(prompt.cast(a, "view_front", wear=suit)[1]))[0], "ACT01_view_front", "存起來就是一般的編號")
        self.assertEqual([x.base for x in prompt.cast(a, "view_front", wear={**suit, "sex": "F"})[1] if isinstance(x, prompt.Fit)], [{"build": {}}, {"sex": "F"}])
        fat = prompt.cast(b, "outfit", wear={**suit, "sex": "M", "build": {"waist": 2}})[1][-1]
        self.assertEqual((fat, fat.base), ("W03_pic", {"sex": "M", "build": {"waist": 2}}), "圖上的人本來就胖，就從那裡推起，才不會胖兩次")

    def test_change_clothes_from_their_own_photo(self):
        """換衣服從他自己的照片開始畫、只放開下巴以下（home/dress.py）：只給那張和衣服，臉和灰模都不給，給了會被畫進去。"""
        a, suit = who(1, dress="W03", build={"waist": 1}), CLOTHES[0]
        text, pics = prompt.cast(a, "view_front", layout="G1", wear=suit, start=prompt.start_of(a, "view_front"))
        self.assertEqual(([(x, x.who["id"], x.head) for x in pics], "take off these clothes" in text, "mannequin" in text, "the head of" in text), ([("ACT01_view_front", "ACT01", True), ("W03_pic", "ACT01", False)], True, False, False), text)
        text, pics = prompt.cast(a, "outfit", "外套滑到手肘", start=prompt.start_of(a, "outfit"))
        self.assertEqual((pics, "Keep the same clothes except for the change described below" in text, "The clothes right now: <外套滑到手肘>" in text or "The clothes right now: 外套滑到手肘" in text), (["ACT01_view_front"], True, True), text)
        b = who(2, local=True, build={"hip": 1})                    # 定案的人出側面：從他自己的側面開始，穿正面那身
        b["img"].update(view_side="ACT02_view_side")
        b["shots"] = {"ACT02_view_side": {}}
        text, pics = prompt.cast(b, "view_side", layout="G1", start=prompt.start_of(b, "view_side"))
        self.assertEqual((pics, pics[0].start, pics[0].start.base, pics[0].start.view), (["ACT02_view_front"], "ACT02_view_side", {"build": {}}, "view_side"), "側面照穿的是舊衣服，只拿來開始畫，不給模型看")
        self.assertIn("seen from the side", text)
        self.assertEqual((prompt.start_of(who(1), "view_side"), prompt.start_of({**b, "local": False}, "view_side")), (None, None), "還沒挑好正面，側面整張從頭畫")
        self.assertEqual([prompt.keeps(*x) for x in (("outfit", "藍色西裝", "連帽外套、短裙"), ("outfit", "藍色西裝", "黑色洋裝、白蕾絲頭飾"), ("view_front", "警衛制服、大盤帽", "藍色西裝"), ("view_back", "", "綠圍裙、黑色鴨舌帽"), ("outfit", None, None))], ["head", "face", "face", "pose", "head"], "頭上戴的要一起換")
        self.assertEqual(["with its hat or headpiece on the head" in prompt.cast(a, "outfit", wear=suit, start="ACT01_view_front", had="藍色西裝", gets=g)[0] for g in ("黑色洋裝、白蕾絲頭飾", "連帽外套、短裙")], [True, False], "有帽子就講明要戴著")
        bald = {**who(2), "sex": "M", "hair": "thin"}
        hat, bare = (prompt.cast(bald, "outfit", wear=suit, start="ACT02_view_front", gets=g)[0] for g in ("灰色襯衫、深藍色鴨舌帽、皮鞋", "灰色襯衫、皮鞋"))
        self.assertEqual([("hair" in t.split("Image 2")[0].split("Keep the same person")[0], "on his head: 深藍色鴨舌帽." in t) for t in (hat, bare)], [(False, True), (True, False)], "戴了帽子就不講頭髮，最後單獨講頭上戴什麼")
        self.assertEqual([re.findall("on his head: ([^.]*)", prompt.cast(bald, "outfit", t, start="ACT02_view_front", had="制服、大盤帽", gets="制服、大盤帽")[0]) for t in ("外套脫下來", "大盤帽戴歪", "帽子摘下來，拿在手上")], [["大盤帽"], ["大盤帽戴歪"], []], "寫了帽子怎麼樣就照寫的，拿在手上的不能說戴著")
        self.assertIn("take off these clothes and what is worn on the head and dress", prompt.cast(a, "view_front", wear=suit, start="ACT01_view_front", had="警衛制服、大盤帽", gets="藍色西裝")[0])
        self.assertEqual([(x.keep, x.strip) for x in (prompt.cast(a, "view_front", wear=suit, start="ACT01_view_front", had="警衛制服、大盤帽", gets="藍色西裝")[1][0], prompt.cast(a, "outfit", "外套滑到手肘", start="ACT01_view_front")[1][0], prompt.cast(b, "view_side", start="ACT02_view_side")[1][0])], [("face", "all"), ("head", ""), ("head", "suit")])
        self.assertEqual([prompt.start_of(b, v) for v in ("outfit", "view_front", "view_back", "face_front", "expr_1", "anchor_head")], ["ACT02_view_front", "ACT02_view_front", None, None, None, None])

    def test_models_that_edit_get_the_whole_photo(self):
        """會自己改照片的那幾顆（graph.STILL 的 edit）：每個角度都是那個角度的照片直接給它改。什麼都沒鎖，所以臉、站法一樣一樣講清楚；帽子拿掉的，講頭上該是什麼樣子。"""
        a, suit = who(1, dress="W03", hair="short"), CLOTHES[0]
        say = lambda p, view, text="", start="ACT01_view_front", **k: prompt.cast(p, view, text, start=start, edit=True, **k)      # noqa: E731
        text, pics = say(a, "outfit", wear=suit, had="警衛制服、大盤帽", gets="藍色西裝")
        self.assertEqual((pics, pics[0].keep, pics[0].start, text.startswith("Image 1 is the photo of")), (["ACT01_view_front", "W03_pic"], "face", None, True))
        for w in ("Take off these clothes and what is worn on the head and dress the person as described below.", "The head is bare: short hair, with the same hair colour and hair length as the hair that shows in that photo, a natural hairline and a forehead of normal height.", "mouth, skin, ears and expression", "Image 2 is only for the clothes"):
            self.assertIn(w, text)
        plain, half, on, doff = (say(a, "outfit", t, had=had, gets=gets, **k)[0] for t, had, gets, k in (
            ("", "白襯衫", "藍色西裝", {"wear": suit}), ("外套滑到手肘", "藍色西裝", "藍色西裝", {}), ("", "白襯衫", "灰色襯衫、鴨舌帽", {"wear": suit}), ("帽子摘下來，拿在手上", "制服、大盤帽", "制服、大盤帽", {})))
        self.assertEqual([("The head is bare" in t, "ears, hair and expression" in t, "Keep the same clothes except for the change" in t, "on the head. Keep the same person" in t) for t in (plain, half, on, doff)],
                         [(False, True, False, False), (False, True, True, False), (False, False, False, True), (True, False, True, False)])
        near = [say({**a, "img": {**a["img"], "face_front": "ACT01_face_front"}}, "outfit", wear=suit, had=had, gets=gets)[1] for had, gets in (("白襯衫", "藍色西裝"), ("白襯衫", "灰色襯衫、鴨舌帽"), ("制服、大盤帽", "藍色西裝"))]
        self.assertEqual((near, isinstance(near[0][2], prompt.Head)), ([["ACT01_view_front", "W03_pic", "ACT01_face_front"], ["ACT01_view_front", "W03_pic"], ["ACT01_view_front", "W03_pic"]], True), "全身照上的臉太小，多給一張近照；要戴上或拿掉帽子的不給，近照上戴著沒戴著會跟著抄")
        self.assertEqual([prompt.bare_head({"hair": h}) for h in ("bald", "cap", "")], [" The head is bare: a shaved head."] + [" The head is bare, with the same hair colour and hair length as the hair that shows in that photo, a natural hairline and a forehead of normal height."] * 2, "光頭沒有髮際線；選角寫戴帽子的，帽子底下是什麼沒人知道，不能編")
        b = who(2, local=True)
        b.update(marks="圓臉、單眼皮")
        for view, turned, face in (("view_front", "", True), ("view_side", "from the side", True), ("view_back", "from behind", False)):
            b["img"][view] = "ACT02_" + view
            text, pics = say(b, view, start="ACT02_" + view)
            if turned:
                self.assertEqual((pics, "to edit, seen %s. " % turned in text, "in exactly the clothes of the front view" in text, "Image 2 is the front view" in text, "The same framing and pose as Image 1" in text), (["ACT02_" + view, "ACT02_view_front"], True, True, True, True), text)
            self.assertEqual(("eyebrows, eyes, nose, mouth" in text, "facing away from the camera" in text), (face, not face), "背面看不到臉，講五官它會把人轉過來")
            self.assertEqual(("Distinctive marks" in text, "blemishes" in text, "no moles, dots or spots that are not already there" in text), (False, False, True), "痣和瑕疵照片上都有，再寫一次它會畫成一臉黑點")

    def test_two_people_in_the_same_suit(self):
        """兩個人穿同一套制服：一人一張，各推成自己的身材，也講清楚哪一張是誰的。圖放不下的那個人，衣服改用寫的。"""
        a, b = who(1, dress="W03", build={"waist": 1}), who(2, dress="W03", build={"waist": -1})
        text, pics = self.cut([a, b]).still("first")
        self.assertEqual([x.who["id"] for x in pics if x == "W03_pic"], ["ACT01", "ACT02"])
        self.assertEqual(text.count("is only for the clothes of"), 2)
        text, pics = self.cut([a, b]).still("first", most=3)
        self.assertEqual(([x.who["id"] for x in pics if x == "W03_pic"], text.count("wears <%s>" % CLOTHES[0]["text"])), (["ACT01"], 1), text)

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
        # 從灰模開始畫的，體型已經在裡面：不給換了衣服那個人的身材照，他身上那件的袖長會跑過來。穿自己那件的照給
        s = self.suited([a, b], {"ACT01": "W05", "ACT02": "W03"})
        text, pics = s.still("first", layout="G1", real=True, room=True)
        self.assertEqual(sorted(pics), sorted(["G1", "ACT01_anchor_head", "ACT02_anchor_head", "W05_pic", "W03_pic"]))
        self.assertNotIn("shows the body", text)
        self.assertEqual(text.count("The body in that picture already has the right height and build"), 2, "衣服圖推成他們的身材了，要講，不然它不敢照抄")
        self.assertIn("ACT02_view_front", self.suited([a, b], {}).still("first", layout="G1", real=True, room=True)[1])
        # 沒挑的人照舊；挑的那套後來從服裝庫拿掉了，也照舊
        for wear in ({}, {"ACT02": "W99"}, {"ACT09": "W03"}):
            text, pics = self.suited([a, b], wear).still("first")
            self.assertIn("W03_pic", pics)
            self.assertIn("wears <白襯衫>", text)
            self.assertIn("Keep this build and these clothes", text)

    def test_a_picture_in_that_suit_is_used_alone(self):
        """他已經有穿著這套的定裝照：直接用那張，不要拿全身照和衣服圖去拼。這個 cut 指定了別張衣服狀態，就照 cut 的。"""
        a = who(1, local=True, build={"bust": 1.3}, outfits=[{"id": "ACT01_X1", "name": "外套脫到一半"}, {"id": "ACT01_X2", "name": "行員制服", "wear": "W05"}])
        for refs in ({}, {"body": "ACT01_view_front"}):
            text, pics = self.suited([a], {"ACT01": "W05"}, refs=refs).still("first")
            self.assertEqual(pics, ["ACT01_anchor_head", "ACT01_X2"])
            self.assertIn("Keep this build and these clothes", text)
            self.assertIn("The woman: 161 cm tall and a full bust.", text, "全身照給了，身高和體型還是要一起寫")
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
        """演員1 坐在主播位對稿子，演員2 中途從門口衝到桌子右邊，前面有東西擋著。"""
        a, b = who(1), who(2)
        s = self.cut([a, b], route, {"face": "ACT01_anchor_head"} if route != "fl" else {"face": "ACT01_mine"})
        s.cut.update({"act": "演員1低頭對稿子。演員2從門口衝到桌子右邊，手上抓著一疊紙。", "note": "左邊被一疊紙箱擋掉一點", "cam": "A2",
                      "block": {"first": [{"who": "ACT01", "mark": "seat", "pose": "sit_down"}], "last": [{"who": "ACT01", "mark": "seat", "pose": "sit_read"}, {"who": "ACT02", "mark": "deskR", "pose": "stand_talk"}]}, **more})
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
        self.assertIn("established by Picture 1 with the 27-year-old Taiwanese woman with long hair. Another person, a 27-year-old Taiwanese woman with long hair, is not in view yet and comes into the frame during the shot.", text)
        self.assertIn("The woman who is there from the start and the woman who comes in settle into the pose", text)
        # 反過來：走掉的人，尾幀沒有他，也不提他做的事
        s = self.rush(act="演員1低頭對稿子。演員2跑出畫面。")
        s.cut["block"] = {"first": s.cut["block"]["last"], "last": s.cut["block"]["first"]}
        self.assertNotIn("跑出畫面", s.still("last")[0])
        self.assertIn("leaves the frame before the shot ends.", s.text())

    def test_a_gap_around_a_serial_number(self):
        """「F001 走到 F019 旁邊」名字前後空一格只是排版，不能從那裡拆成兩件事。網頁用空格接起來的好幾件事才要拆，拆完接回去要斷得開。"""
        for act, want in (("F001 走到 F019 旁邊，小聲說話", ["F001 走到F019 旁邊，小聲說話"]), ("F001 看著 F019 走開", ["F001 看著F019 走開"]), ("F001 拍了 F019 的肩膀 M010 離開", ["F001 拍了F019 的肩膀", "M010 離開"]),
                          ("F001坐下 F019走進來", ["F001坐下", "F019走進來"]), ("F001坐著 F019走進來。", ["F001坐著", "F019走進來。"]), ("F001拿 iPad 走過來", ["F001拿iPad 走過來"]), ("F001低頭。F019進來！ 坐下", ["F001低頭。", "F019進來！", "坐下"]), ("F001坐下 電視在播 F1", ["F001坐下", "電視在播F1"]), ("F001坐下 Amy走進來", ["F001坐下", "Amy走進來"]), ("過了 2 秒 F001 抬頭", ["過了2 秒", "F001 抬頭"]), ("", []), (None, [])):
            self.assertEqual(core.apart(act, [{"name": "F001"}, {"name": "Amy"}, {"name": "小安"}, {}]), want)

    def test_serial_numbers_in_the_action(self):
        """演員叫 F001、M001：動作裡寫 f1、寫別名，都要對到同一個人。首幀寫到還沒進來的那個人就停；別人的號碼長得像，不能當成他。"""
        a, b = who(1, name="F001", alias="早班主播"), who(20, name="M001", alias="值班店長", sex="M")
        for act, first in (("F001坐著翻稿子。M001從右邊走進來。F001抬頭。", "<F001坐著翻稿子。>"), ("早班主播坐著翻稿子。值班店長從右邊走進來。", "<F001坐著翻稿子。>"), ("f1 坐著翻稿子，電視在播 F1。m1 走進來。", "<F001 坐著翻稿子，電視在播F1。>"),
                           ("F001坐著，旁邊放著一台 M1 筆電。", "<F001坐著，旁邊放著一台M1 筆電。>")):
            s = self.cut([a, b])
            s.cut["act"] = act
            s.cut["seen"] = {"first": ["ACT01"], "last": ["ACT01", "ACT20"]}
            s.on = lambda which: s.cut["seen"][which]
            self.assertEqual("<%s>" % s.moment("first"), first, act)
            self.assertEqual("M001" in s.moment("last"), "店長" in act or "m1" in act or "M001" in act, act)

    def test_two_people_at_one_spot(self):
        """衝到主播旁邊：兩個人派在同一個位置。站著的那個寫成在她旁邊，跟灰模畫的一樣，誰先寫都一樣。"""
        sat, up = {"who": "ACT01", "mark": "seat", "pose": "sit_read"}, {"who": "ACT02", "mark": "seat", "pose": "stand_talk"}
        for l in ([sat, up], [up, sat]):
            text = self.rush(block={"first": [sat], "last": l}).still("last")[0]
            self.assertRegex(text, r"The second woman with long hair stands and talks with one hand slightly raised, facing the camera, right next to the first woman with long hair\.")
            self.assertRegex(text, r"hands resting on the script, facing the camera\.")
        self.assertNotIn("right next to", self.rush().still("last")[0])
        self.assertIn("<Subject 2> stands and talks with one hand slightly raised, facing the camera, right next to <Subject 1>.", self.rush("ref", block={"first": [sat, up], "last": [sat, up]}).text())
        spot = [{"who": w, "mark": "seat", "pose": "stand", "x": x, "y": 1} for w, x in (("ACT01", -1), ("ACT02", 1))]
        self.assertNotIn("right next to", self.rush(block={"first": spot, "last": spot}).still("last")[0], "自己拍的場景，位置是拖的")

    def test_whose_face_shows(self):
        """出好圖要比臉：這張圖看得到誰、從左到右怎麼排。"""
        def seen(which, first=None, last=None, **more):
            people, row = self.rush(block={"first": first, "last": last} if first is not None else {}, **more).faces(which)
            return [p["id"] for p in people], row
        a, b = {"who": "ACT01", "mark": "seat"}, {"who": "ACT02", "mark": "deskR"}
        self.assertEqual(seen("first"), (["ACT01", "ACT02"], None), "沒排站位就是這個 cut 的人都在")
        self.assertEqual((seen("first", [a], [a, b]), seen("last", [a], [a, b])), ((["ACT01"], ["ACT01"]), (["ACT01", "ACT02"], ["ACT01", "ACT02"])), "還沒走進來的不算")
        two = [{"who": "ACT01", "mark": "front"}, {"who": "ACT02", "mark": "door"}]
        self.assertEqual(seen("last", [a], two, cam="D"), (["ACT01", "ACT02"], ["ACT02", "ACT01"]), "從主播背後拍出去")
        self.assertEqual(seen("last", [a], [a, {**b, "mark": "front"}]), (["ACT01"], ["ACT01"]), "站在桌子前面的背對鏡頭，看不到臉")
        self.assertEqual(seen("last", [a], [a, b], cam="A"), (["ACT01"], ["ACT01"]), "這個機位桌子右邊的頭在畫面外")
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
        self.assertEqual((s.short("ACT01"), s.short("ACT02"), s.short("ACT03")), ("the woman", "someone outside the frame", "someone outside the frame"))

    def test_nobody_sits_at_the_desk(self):
        """拍得到桌子底下的機位要講桌子是空的。沒有人坐著，就不能講「坐著的那個人」，會多畫一個出來。"""
        s = self.cut([who(1)])
        for pose, sits in (("sit", True), ("stand", False), (None, True)):          # 沒擺站位的當他坐著
            s.cut["block"] = {"first": [{"who": "ACT01", "mark": "seat" if sits else "deskL", "pose": pose}]} if pose else {}
            text = s.still("first")[0]
            self.assertEqual(("the person sitting there are visible under it" in text, "the floor behind it is visible under it" in text), (sits, not sits), pose)

    def test_reference_route_knows_if_somebody_sits(self):
        """看參考圖拍影片也一樣：整個 cut 都站著，就不要講「坐著的那個人」的腿。頭或尾有人坐著才講。"""
        at = lambda pose: [{"who": "ACT01", "mark": "seat" if pose == "sit" else "deskL", "pose": pose}]
        for first, last, sits in (("sit", "sit", True), ("stand", "stand", False), ("stand", "sit", True), ("sit", "stand", True)):
            s = self.cut([who(1)], "ref", {"face": "ACT01_anchor_head"})
            s.cut["block"] = {"first": at(first), "last": at(last)}
            self.assertEqual(("the person sitting there are visible under it" in s.text(), "the floor behind it is visible under it" in s.text()), (sits, not sits), (first, last))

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


def at(w, x, **more):
    """站位圖上量到的一個人：頭在左右哪裡（0 到 1）、朝哪邊。"""
    return {"who": "ACT%02d" % w, "pose": "stand", "x": x, "y": 0.3, "far": 3, "size": 0.2, "head": 1, "torso": True, "body": 0, "look": 0, **more}


class WhereTest(unittest.TestCase):
    """誰在畫面的哪裡、朝哪邊、看著誰。以前工作單沒講誰在左誰在右，兩個人同框機器只能猜。"""

    def shot(self, people, seen=None, lines=(), last=None, place="SET01", light="L1", say=lambda t: t, lib=None, **more):
        c = {"id": "C010", "in": 0, "out": 6, "act": "", "note": "", "cam": "A2", "move": "still", "who": [p["id"] for p in people], "route": "fl", "refs": {}, "first": None, "last": None, "link": "none", "block": {}, "takes": 1, **more}
        rows = [{"id": "L%03d" % (k * 10), "kind": "say", "who": w, "text": t, "how": "chat", "face": "mate", "at": 0.2 + k * 2, "dur": 1.5, **dict(x)} for k, (w, t, *x) in enumerate(lines)]
        sc = {"id": "SC01", "place": place, "light": light, "lines": rows, "cuts": [c]}
        got = {k: v for k, v in (("first", seen), ("last", last)) if v is not None}
        return prompt.Script({"id": "F001", "ratio": "9:16", "look": {}, "scenes": [sc]}, sc, 0, {"people": lib or people, "places": [], "wardrobe": CLOTHES}, graph.clip(sc, 0), say=say, seen=got)

    def test_which_side(self):
        """兩個都是長頭髮的女生：哪一邊的灰模是誰、臉在第幾張圖，一個一個對清楚；之後每一句都叫「左邊那個」「右邊那個」。"""
        two = [who(1), who(2, height=172)]
        s = self.shot(two, [at(1, 0.7), at(2, 0.3)])
        text, pics = s.still("first", layout="G1")
        self.assertEqual(pics[:2], ["G1", "ACT01_anchor_head"])
        n = pics.index("ACT02_anchor_head") + 1
        self.assertIn("Image 2 shows the face of the woman on the right.", text)
        self.assertIn("Two people are in the picture. The mannequin on the left is the woman in Image %d, a 27-year-old Taiwanese woman with long hair. The mannequin on the right is the woman in Image 2, a 27-year-old" % n, text)
        self.assertIn("The woman on the left stands with arms at the sides, facing the camera.", text)
        self.assertIn("The woman on the right is 161 cm tall and the woman on the left is 172 cm tall; the height difference is clearly visible.", text)
        self.assertIn("On the left is the woman in Image", s.still("first")[0], "沒給站位圖就不要提灰模")
        self.assertIn("two people in view: on the left, a 27-year-old Taiwanese woman with long hair; on the right, a 27-year-old Taiwanese woman with long hair.", s.text())
        self.assertEqual((s.tag, s.here), (None, None), "寫完靜圖要收乾淨，不然影片會照靜圖的叫法")
        self.assertNotRegex(self.shot([who(1)], [at(1, 0.7)]).still("first", layout="G1")[0], "on the (left|right)|mannequin on", "只有一個人，不用分左右")

    def test_sides_of(self):
        """左右差不多的用前後分；三個人是左、中、右；一前一後差很多的，對站位圖那句多講遠近。"""
        sides = lambda *l: {k: v for k, v in prompt.sides_of([(r["who"], r) for r in l]).items()}
        self.assertEqual(sides(at(1, 0.5, far=4), at(2, 0.54, far=2)), {"ACT02": ("in the foreground",) * 2, "ACT01": ("in the background",) * 2})
        self.assertEqual({k: v[0] for k, v in sides(at(1, 0.8), at(2, 0.2), at(3, 0.5)).items()}, {"ACT02": "on the left", "ACT03": "in the middle", "ACT01": "on the right"})
        self.assertEqual(sides(at(1, 0.8, far=5), at(2, 0.2, far=1.2)), {"ACT02": ("on the left", "in the foreground on the left"), "ACT01": ("on the right", "further back on the right")})
        self.assertEqual([v[0] for v in sides(at(1, 0.2, far=2), at(2, 0.22, far=4), at(3, 0.8)).values()], ["on the left in the foreground", "on the left in the background", "on the right"])
        self.assertEqual((sides(at(1, 0.5)), sides(at(1, 0.5), {"who": "ACT02"})), ({}, {}), "一個人不用分；有人不知道在哪就都不要講")

    def test_no_face_to_show(self):
        """頭在畫面外的人：臉不給，也不寫長相和身高，不然機器會硬塞一顆頭進來。背對鏡頭的：臉只拿來看頭髮，不能把人轉過來。"""
        a, b = who(1), who(2, height=175, sex="M", marks="左眼下有痣")
        text, pics = self.shot([a, b], [at(1, 0.6), at(2, 0.1, head=0, out=True, torso=False, body=140, look=140)]).still("first", layout="G1")
        self.assertNotIn("ACT02_anchor_head", pics)
        self.assertIn("The head of the man is outside the frame; only a small part of the body can be seen.", text)
        self.assertIn("on the left is a 27-year-old Taiwanese man. The mannequin", text, "看不到頭就不寫頭髮")
        self.assertNotRegex(text, "左眼下有痣|is 175 cm tall")
        text, pics = self.shot([a, b], [at(1, 0.6), at(2, 0.1, head=0.1)]).still("first", layout="G1")
        self.assertIn("The head of the man is hidden behind something; only the body can be seen.", text)
        text, pics = self.shot([a, b], [at(1, 0.6), at(2, 0.1, body=160, look=170)]).still("first", layout="G1")
        k = pics.index("ACT02_anchor_head") + 1
        self.assertIn("Image %d shows the head of the man on the left, who is seen from behind here. Use it only for the hair and the skin. Do not turn the face to the camera." % k, text)
        self.assertIn("The mannequin on the left is a 27-year-old Taiwanese man", text, "沒有給臉就不要說他在第幾張圖")
        self.assertNotIn("左眼下有痣", text, "背對鏡頭還寫臉，機器會把頭轉過來")
        self.assertEqual([p["id"] for p in self.shot([a, b], [at(1, 0.6), at(2, 0.1, look=170)]).faces("first")[0]], ["ACT01"], "看不到臉就不用比臉")

    def test_from_behind(self):
        """背對鏡頭的人：寫到臉的那一小段拿掉，頭髮、頭套、身材留著。中文、英文對照都一樣。"""
        for text, left in (("A narrow face, a pointed chin, a small head in proportion to the body", "a small head in proportion to the body"),
                           ("Straight-cut bangs and two low ponytails; a naturally asymmetrical face. The left side of the face stays different, do not even it out; the hair stays in two ponytails.",
                            "Straight-cut bangs and two low ponytails; the hair stays in two ponytails"),
                           ("a black knitted balaclava that shows only the eyes and mouth", "a black knitted balaclava that shows only the eyes and mouth"),
                           ("A bob between chin and shoulder length", "A bob between chin and shoulder length"), ("thick eyebrows and single eyelids", ""),
                           ("圓臉、短髮；左眼下有痣。身材很壯。", "短髮； 身材很壯"), ("", "")):
            self.assertEqual(prompt.from_behind(text), left)
        a = who(1, marks="Long pointed ears, a small mole on the left cheek", keep="左眼下有痣")
        self.assertEqual((prompt.traits(a, str), prompt.traits(a, str, back=True)), ("Long pointed ears, a small mole on the left cheek. 左眼下有痣.", "Long pointed ears."))

    def test_only_a_hand(self):
        """人在旁邊、鏡頭只拍得到一隻手：影片不能寫成他從畫面走過去，他講的話也不能叫畫面裡的人張嘴。真的走過去的照寫走過去。"""
        a, b, gone = who(1), who(2, sex="M"), {"who": "ACT02", "pose": "stand", "size": 0, "head": 0}
        desk = [at(1, 0.4, head=0, out=True, torso=False, pose="sit_hands"), gone]
        s = self.shot([a, b], desk, [("ACT02", "吃完再走。")], last=desk, act="演員2的手指在碗旁邊敲兩下。").text()
        self.assertIn("with the 27-year-old Taiwanese woman, whose head stays outside the frame.", s)
        self.assertIn("Another person, a 27-year-old Taiwanese man with long hair, stays outside the frame; at most a hand or an arm comes into view.", s)
        self.assertIn("The man (S1) says from off-screen in a natural conversational voice: <d>[Chinese] 吃完再走。</d> The lips of everyone in the frame stay closed.", s)
        s = self.shot([a, b], [at(1, 0.4), gone], last=[at(1, 0.4), gone], act="演員2從鏡頭前走過去。").text()
        self.assertIn("is not in view yet and only passes through the frame during the shot.", s)
        s = self.shot([a, b], [at(1, 0.4), gone], last=[at(1, 0.4), at(2, 0.1, head=0, out=True)], act="演員2走到櫃檯前。").text()
        self.assertIn("is not in view yet and comes into the frame during the shot, the head staying outside the frame.", s)
        s = self.shot([a, b], [at(1, 0.6), at(2, 0.1, head=0, out=True)], [("ACT02", "我很趕。")], last=[at(1, 0.6), at(2, 0.1, head=0, out=True)]).text()
        self.assertIn("on the left, a 27-year-old Taiwanese man, whose head stays outside the frame; on the right,", s)
        self.assertIn("The man (S1) says in a natural", s, "看不到頭的人，不用寫他看著誰")

    def test_his_own_words_for_a_tone(self):
        """他自己形容的語氣，影片也要知道：聲音是哭腔，臉上不能沒事。不是語氣的字，副導會回空的，就照平常。"""
        a, say = who(1), {core.TONE + "快哭出來": "on the edge of tears", core.TONE + "沒關係": ""}
        shot = lambda how, mood: self.shot([a], [at(1, 0.5)], [("ACT01", "你不要走。", ("how", how), ("mood", mood))], say=lambda t: say.get(t, t)).text()
        self.assertIn("in a natural conversational voice, on the edge of tears: <d>", shot("chat", "快哭出來"))
        self.assertIn("in a hurried voice, on the edge of tears: <d>", shot("rush", "快哭出來"))
        self.assertIn("in a natural conversational voice: <d>", shot("chat", "沒關係"))
        self.assertIn("in a natural conversational voice, 壓著火: <d>", shot("chat", "壓著火"), "翻不出來就照中文給，不能不見")

    def test_a_breath_belongs_to_someone(self):
        """劇本單獨寫一行（吸一口氣），沒講是誰的，就是旁邊那句話的人。不能多出一個 a person。"""
        s = self.shot([who(1)], [at(1, 0.5)], [("ACT01", "各位觀眾晚安。", ("face", "cam"), ("how", "anchor"), ("at", 2))])
        s.scene["lines"].insert(0, {"id": "L005", "kind": "breath", "who": "", "name": "", "text": "吸一口氣", "how": "chat", "face": "cam", "at": 0.5, "dur": 1.2})
        self.assertIn("The woman (S1) takes an audible breath in. The woman (S1) looks into the camera and says", s.text())

    def test_mouths_that_are_busy(self):
        """在旁邊聽的人正在喝水、吃東西，不能叫他閉著嘴。"""
        a, b, sip = who(1), who(2, sex="M"), [at(1, 0.4, pose="sit_drink"), at(2, 0.8)]
        self.assertIn("The woman listens and does not speak.", self.shot([a, b], sip, [("ACT02", "少喝一點。")], last=sip).text())
        self.assertIn("The man listens with the lips closed.", self.shot([a, b], sip, [("ACT01", "你管我。")], last=sip).text())
        self.assertIn("The woman listens to someone outside the frame and does not speak.", self.shot([a], sip[:1], [("ACT02", "少喝一點。", ("face", "offl"))], last=sip[:1], lib=[a, b]).text())

    def test_thoughts_and_narration(self):
        """心裡的話、旁白後製才加：模型不會看到那句話，人在畫面裡嘴巴閉著，別人也不會在聽。有人真的在講話的，照平常那樣寫。"""
        a, b, here, mind = who(1), who(2, sex="M"), [at(1, 0.3), at(2, 0.7)], ("face", "offm")
        for more in ({}, {"lock": False}, {"hear": True}):
            s = self.shot([a], here[:1], [("ACT01", "又是颱風。", mind)], last=here[:1], **more)
            self.assertIn("The woman is lost in thought with the lips closed.", s.text(), more)
            self.assertNotRegex(s.text() + s.still("first")[0], "颱風|says|listens|looks at", more)
        self.assertIn("The woman is lost in thought, on the edge of tears, with the lips closed.", self.shot([a], here[:1], [("ACT01", "又是颱風。", mind, ("mood", "快哭出來"))], last=here[:1], say=lambda t: t.replace("快哭出來", "on the edge of tears")).text())
        sip = [at(1, 0.4, pose="sit_drink")]
        self.assertIn("The woman is lost in thought and does not speak.", self.shot([a], sip, [("ACT01", "好燙。", mind)], last=sip).text(), "正在喝水的人，不能叫她閉著嘴")
        self.assertIn("The woman is lost in thought with the lips closed. The man stays silent with the lips closed.", self.shot([a, b], here, [("ACT01", "他怎麼還不走。", mind)], last=here).text())
        self.assertIn("The woman and the man stay silent with the lips closed.", self.shot([a, b], here, [("", "那一年。", mind, ("name", "旁白"))], last=here).text())
        s = self.shot([a, b], here, [("ACT02", "你先坐。"), ("ACT01", "他怎麼還不走。", mind)], last=here)
        self.assertIn("The man (S1) looks at the woman and says", s.text())
        self.assertIn("The woman listens with the lips closed.", s.text())
        self.assertNotIn("怎麼還不走", s.text())
        air = self.shot([a, b], here, [("ACT01", "各位觀眾晚安。", ("face", "cam"), ("how", "anchor")), ("ACT01", "又是我。", mind), ("ACT02", "欸，稿子錯了。")], last=here)
        self.assertTrue(air.on_air("ACT01"), "播報到一半心裡想別的，還是在播報，不會轉頭")

    def test_facing(self):
        """朝哪邊是量出來的：0 正對鏡頭，正的朝畫面右邊。頭轉到另一邊要分開講；已經寫了他看著誰，就不用再講頭。"""
        say = lambda body, look=None, **k: prompt.facing({"body": body, "look": body if look is None else look}, **k)
        self.assertEqual([say(x) for x in (0, 25, -50, 90, -130, 175)], ["facing the camera", "facing the camera", "turned halfway to the left of the frame", "in profile, facing the right of the frame",
                                                                       "seen from behind at an angle, facing the left of the frame", "with the back to the camera"])
        self.assertEqual((say(0, -50), say(0, -50, head=False), say(0, 15), say(20, 30)), ("facing the camera, the head turned partly to the left of the frame", "the body facing the camera", "facing the camera", "facing the camera"))
        self.assertEqual(prompt.facing({"pose": "stand"}), "", "不知道就不要講")
        self.assertEqual(prompt.stance({"pose": "stand", "body": 90, "look": 90}), "stands with arms at the sides, in profile, facing the right of the frame")
        # 手上有事、頭轉向旁邊的：做的事一樣，臉朝哪邊照量到的寫。摀著臉、擦眼睛的，不寫眼睛看著誰
        self.assertEqual(prompt.stance({"pose": "hold_l", "body": 0, "look": 60}), "stands holding papers in both hands in front of the chest, facing the camera, the head turned partly to the right of the frame")
        self.assertEqual((prompt.POSE["sit_mic_r"], prompt.HEAD["sit_mic_r"], prompt.HEAD["counter_l"]), (prompt.POSE["sit_mic"], -50, 60)); self.assertLessEqual({"cover", "sit_cover", "wipe", "sit_wipe"}, prompt.BUSY)

    def test_who_looks_at_whom(self):
        """平常講話是看著對方，不是看鏡頭。對方不在畫面裡就看畫面外；沒在講的人閉著嘴聽；對著鏡頭播報的人，旁邊有人講話也不轉頭。"""
        two, here = [who(1), who(2, sex="M")], [at(1, 0.3), at(2, 0.7)]
        s = self.shot(two, here, [("ACT01", "便當到了沒？"), ("ACT02", "還沒。")], last=here)
        first = s.still("first")[0]
        self.assertIn("The woman looks at the man. The man looks at the woman.", first)
        self.assertNotIn("camera, ", first.split("People")[-1].split("The moment")[0].replace("facing the camera, ", ""))
        self.assertIn("The woman (S1) looks at the man and says", s.text())
        self.assertIn("Only the person who is speaking moves the lips.", s.text())
        s = self.shot(two, here, [("ACT01", "便當到了沒？")])
        self.assertIn("The man keeps the lips closed.", s.still("first")[0], "整場沒講過話的，不知道他在不在聽")
        s = self.shot(two[:1], here[:1], [("ACT01", "你先坐。"), ("ACT02", "好。")], lib=two)
        self.assertIn("The woman looks at someone outside the frame.", s.still("first")[0])
        self.assertIn("The woman (S1) looks at someone outside the frame and says", s.text())
        self.assertIn("Someone outside the frame (S2) says from off-screen in a natural conversational voice: <d>[Chinese] 好。</d> The lips of everyone in the frame stay closed.", s.text(), "講話的人不在這個 cut 裡，不能寫成畫面裡有人開口")
        s = self.shot(two[:1], here[:1], [("ACT01", "誰把我的便當拿走了？"), ("ACT02", "我。", ("at", 9))], lib=two)
        self.assertIn("The woman looks slightly away from the camera.", s.still("first")[0], "對方還沒來，自言自語")
        air = [("ACT01", "各位觀眾晚安。", ("face", "cam"), ("how", "anchor")), ("ACT02", "欸，稿子錯了。")]
        s = self.shot(two, here, air)
        self.assertIn("The woman looks into the camera.", s.still("first")[0])
        self.assertIn("The woman (S1) looks into the camera and says", s.text())
        side = self.shot(two, [at(1, 0.3, body=52, look=52), at(2, 0.7)], air[:1], cam="B")
        self.assertIn("The woman looks straight ahead into the studio camera, which is outside the frame.", side.still("first")[0], "從旁邊拍播報：她對的是棚裡那台，不是我們這台")
        self.assertIn("into the studio camera, which is outside the frame, and says", side.text())
        busy = self.shot(two, [at(1, 0.3, pose="sit_write"), at(2, 0.7)], [("ACT01", "放那邊就好。"), ("ACT02", "好。")], last=[at(1, 0.3, pose="sit_write"), at(2, 0.7)])
        self.assertNotIn("The woman looks at", busy.still("first")[0] + busy.text(), "低頭寫字的人，眼睛在紙上")

    def test_said_to_someone_he_named(self):
        """劇本寫了「（對某某）」：看著他，不是看上一個講話的人。他不在這個 cut 裡、或不在選角板上，就是看畫面外，不能看成別人。"""
        three, here = [who(1), who(2, sex="M"), who(3, sex="M", height=185)], [at(1, 0.5), at(2, 0.2), at(3, 0.8)]
        look = lambda to, seen=here, cast=three: re.search(r"The woman (looks [^.]*)\.", self.shot(cast, seen, [("ACT02", "要開會了嗎？"), ("ACT01", "你先走。", *([("to", to)] if to else []))], lib=three).still("first")[0]).group(1)
        self.assertEqual([look(x) for x in ("", "ACT02", "ACT03", "助理")], ["looks at the man on the left", "looks at the man on the left", "looks at the man on the right", "looks at someone outside the frame"])
        self.assertEqual(look("ACT03", here[:2], three[:2]), "looks at someone outside the frame")
        self.assertIn("The woman (S2) looks at the man on the right and says", self.shot(three, here, [("ACT02", "要開會了嗎？"), ("ACT01", "你先走。", ("to", "ACT03"))]).text())

    def test_room_in_words(self):
        """沒有空景照片給它看的時候，這是什麼地方、什麼光要寫；有真的房間可以看就不寫。九個場景、每個機位、三種燈都講得出來。"""
        self.assertEqual(set(prompt.ROOM), {"SET01", *core.sets()})
        self.assertEqual(set(prompt.LIGHT), set(prompt.ROOM))
        for sid, rooms in prompt.ROOM.items():
            S = core.set_of(sid)
            cams = [c["id"] for c in S["cams"]]
            self.assertEqual([k for x in rooms for k in x.split() if k not in cams], [], sid)
            for cam in cams:
                for light in ("L1", "L2", "L3"):
                    self.assertRegex(self.shot([who(1)], cam=cam, place=sid, light=light).setting(), r"^The room: [a-z][ -~]+\. [A-Z][ -~]+\.$", (sid, cam, light))
        s = self.shot([who(1)], [at(1, 0.5)], refs={"plate": "ROOM"})
        self.assertNotIn("The room: ", s.still("first")[0])
        s = self.shot([who(1)], [at(1, 0.5)])
        self.assertIn("The room: a small television news studio", s.still("first", layout="G1")[0])
        self.assertNotIn("The room: ", s.still("first", layout="G1", real=True)[0] + s.still("last", before="F")[0])

    def test_things_done_by_someone_who_is_not_in_the_cut(self):
        """這個 cut 沒拍到的人做的事不寫，不然會多畫一個人出來。"""
        a, b = who(1), who(2)
        s = self.shot([a], [at(1, 0.5)], lib=[a, b], act="演員2把門關上。演員1抬頭看演員2。")
        self.assertIn("The woman 抬頭看 someone outside the frame", s.still("first")[0])
        self.assertNotIn("把門關上", s.still("first")[0] + s.text())
        self.assertIn("someone outside the frame", s.text())


if __name__ == "__main__":
    unittest.main()

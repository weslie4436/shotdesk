# -*- coding: utf-8 -*-
"""副導寫出來的東西要先檢查：格式、亂碼、簡體字、中國用詞。不用真的模型。"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
import core
import writer
from store import Store

SPEC = core.studio()
SEES = {"A": ["seat", "front"], "A3": ["seat"], "C": ["seat", "seat2", "deskL", "deskR", "behind", "dress"]}
CAST = [{"name": "女主播", "sex": "F", "age": 30, "height": 163}, {"name": "小安", "sex": "F", "age": 26, "height": 158}]
RUSH = """鏡頭：正面主鏡，不動。桌子左邊有一疊稿紙擋到一角。
△ 女主播在主播位，右手轉著筆，低頭對稿子。
女主播（播報）：目前針對這項政策，相關單位已經……
△ 小安從更衣室門口衝到桌子前面，撞到桌角。
小安（急，打斷）：稿子反了！
（停 1 秒）
女主播（尷尬客套）：啊，不好意思，那……
導播（畫面外左邊）：繼續、繼續。"""

GOOD = "△ 女主播把稿子對齊，抬頭看鏡頭。\n女主播（播報）：各位觀眾晚安。\n導播（畫面外左邊，急）：稿子反了。"


class Fake(writer.Writer):
    def __init__(self, root, answers):
        super().__init__(config.load(), Store(root))
        self.answers, self.asked = list(answers), 0

    def ask(self, system, user, warm=0.3, wait=600, images=None, most=1600):
        self.asked += 1
        self.system, self.user = system, user
        return self.answers.pop(0)


class Check(unittest.TestCase):
    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        self.addCleanup(self.box.cleanup)

    def go(self, *answers):
        w = Fake(self.box.name, answers)
        self.addCleanup(w.store.db.close)
        return w

    def test_the_world_is_told_first(self):
        """這部戲的世界觀：每一場都先給副導看，放在想法前面；太長只讀前面那一段；沒寫就完全不提。補齊他寫好的劇本時也一樣給。"""
        world = "2030 年的台北。  大家只看直播。\n\n每個人頭上都看得到分數。"
        w = self.go(GOOD)
        self.assertEqual(w.script("稿子拿反", world=world), GOOD)
        self.assertTrue(w.user.startswith("這部戲的世界觀（導演寫的）：\n2030 年的台北。 大家只看直播。\n每個人頭上都看得到分數。\n每一場都發生在這個世界裡。"), w.user[:80])
        self.assertLess(w.user.index("世界觀"), w.user.index("導演說：\n稿子拿反"))
        w = self.go(GOOD)
        w.script("稿子拿反", world="甲" * writer.WORLD + "乙乙乙")
        self.assertTrue("甲" * writer.WORLD in w.user and "乙" not in w.user)
        for none in ("", "  \n ", None):
            w = self.go(GOOD)
            w.script("稿子拿反", world=none)
            self.assertNotIn("世界觀", w.system + w.user)
        w = self.go(GOOD)
        w.script("", now=GOOD, world=world)
        self.assertIn("世界觀", w.user)

    def test_a_machine_without_a_card_borrows_claude(self):
        """沒有顯示卡的那台：設定寫了借用 Claude，副導就不開本地模型，把同一份規矩和同一段話交給 claude 那支程式，只拿它回的字。
        不給它工具、不讓它讀設定；它說不行就照實講；要傳圖的（看影片）這條路不做。沒這樣設定就照舊。"""
        import json, subprocess, sys, types
        import models, proc
        cfg = config.load()
        cfg["writer"] = {"port": cfg["writer"]["port"]}
        self.assertEqual(models.borrow(cfg), "")
        cfg["writer"] = {"port": cfg["writer"]["port"], "borrow": "claude", "claude": os.path.join(self.box.name, "nobody")}
        if not models.borrow(cfg):      # 這台剛好有裝 claude 就找得到，沒裝才會說找不到
            self.assertIn("找不到 claude", models.trouble(cfg, "writer"))
        cfg["writer"]["claude"] = sys.executable
        self.assertEqual((models.borrow(cfg), models.trouble(cfg, "writer")), (sys.executable, ""))
        w = writer.Writer(cfg, Store(self.box.name))
        self.addCleanup(w.store.db.close)
        seen, answer = [], {"returncode": 0, "stdout": json.dumps({"is_error": False, "result": " 寫好了 \n"}).encode(), "stderr": b""}
        real = writer.subprocess.run
        writer.subprocess.run = lambda cmd, **k: seen.append((cmd, k)) or types.SimpleNamespace(**answer)
        self.addCleanup(setattr, writer.subprocess, "run", real)
        self.assertEqual(w.ask("規矩", "導演說：稿子反了"), "寫好了")
        cmd, k = seen[0]
        self.assertEqual((cmd[0], cmd[cmd.index("--system-prompt") + 1], cmd[cmd.index("--tools") + 1], cmd[cmd.index("--setting-sources") + 1], k["input"].decode()), (sys.executable, "規矩", "", "", "導演說：稿子反了"))
        self.assertTrue(os.path.isdir(k["cwd"]) and not os.listdir(k["cwd"]), "在空資料夾裡跑，它讀不到別的東西")
        self.assertFalse(w.loaded(), "沒有開本地模型")
        answer["stdout"] = json.dumps({"is_error": True, "result": "用量滿了"}).encode()
        with self.assertRaisesRegex(proc.Dead, "用量滿了"):
            w.ask("規矩", "話")
        with self.assertRaisesRegex(proc.Dead, "看影片"):
            w.ask("規矩", "話", images=["x"])

    def test_first_good_one_is_used(self):
        w = self.go(GOOD, "不該問到這裡")
        self.assertEqual((w.script("稿子拿反"), w.asked), (GOOD, 1))

    def test_rewrites_when_something_is_off(self):
        for dirty in (GOOD.replace("對齊", "fij ёр 對齊"), GOOD.replace("觀眾", "观众"), GOOD.replace("反了", "反了，我破防了"), "好的，這是一個關於主播的故事。"):
            w = self.go(dirty, GOOD)
            self.assertEqual((w.script("稿子拿反"), w.asked), (GOOD, 2), dirty)

    def test_keeps_the_least_bad(self):
        one = GOOD.replace("對齊", "ёр 對齊")
        w = self.go(GOOD.replace("對齊", "ёр abc 對齊"), one, "聽不懂。")
        self.assertEqual((w.script("稿子拿反"), w.asked), (one, 3))

    def test_normal_words_are_fine(self):
        self.assertEqual(writer.odd("△ 她用 iPhone 傳 LINE，比 OK。\n導播：NG！垃圾ㄌㄜˋㄙㄜˋ拿去丟，便當囉，唉唷，汙漬還在。", "她用 iphone 傳訊息"), [])
        self.assertEqual(writer.odd("這段視頻很長", "他說這段視頻很長"), [])          # 導演自己講的就照寫
        for bad, word, ours in (("F019：我傳了五條了。", "傳了五條", "則"), ("F019：你有三條訊息沒看。", "三條訊息", "則"), ("各位觀眾晚上好。", "晚上好", "早安、午安、晚安"), ("F019：手機沒信號。", "沒信號", "訊號"),
                                ("F019：你在哪兒？", "哪兒", "這裡、那裡、事情"), ("F019：我立馬過去。", "立馬", "馬上"), ("這個視頻有破防", "破防", "")):
            self.assertIn(word, writer.odd(bad))
            told = [t for _, t in writer.faults("鏡頭：正面主鏡，不動。\n" + bad, "", writer.Place(), [{"name": "F019"}])]
            self.assertIn("不要用「%s」這個寫法%s。" % (word, "，台灣講「%s」" % ours if ours else ""), told)
        self.assertEqual(writer.odd("△ 她把一條毛巾和兩條線收好，回頭看那兒子。\nF019：今天晚上好冷，這條新聞唸完就回家。保安宮那邊塞車，紅綠燈的信號燈壞了。她在抽屜裡發現一條項鍊，回頭拿起兩條毛巾。"), [])      # 這些是正常講法

    def place(self):
        return writer.Place({"id": "SET01", "name": "小新聞棚"}, SPEC, SEES, "播出中")

    def test_told_where_and_how_he_likes_it(self):
        """它拿得到：這個場景有哪些機位、各拍得到哪裡、你的規則、有哪些演員。例子用的也是這個場景的名字，才不會抄到別的地方。"""
        w = self.go(RUSH)
        self.assertEqual((w.script("稿子反了", CAST, place=self.place()), w.asked), (RUSH, 1))
        for x in ("固定鏡位", "突然衝進來", "擋到鏡頭一角", "不放在正中間", "太乾淨", "小新聞棚", "現在是播出中", "- 正面主鏡：", "拍得到的位置：主播位、桌子前面。", "鏡頭：正面主鏡，手持。", "不動、手持、慢慢靠近、跟著人"):
            self.assertIn(x, w.system)
        self.assertNotIn("{", w.system)
        self.assertIn("最前面先寫一行「演員：誰演誰」", w.system)
        self.assertEqual(self.go("演員：女主播演主播，小安演助理。\n" + RUSH).script("稿子反了", CAST, place=self.place()), RUSH, "誰演誰是給它自己想的，不進劇本")
        four = [{"name": n, "sex": "F", "age": 30, "height": 160} for n in ("女主播", "小安", "阿德", "蒙面男")]
        crowd = RUSH + "\n△ 阿德坐在主播位，蒙面男站在旁邊。"
        w = self.go(crowd, RUSH)
        self.assertEqual((w.script("稿子反了", four, place=self.place()), w.asked), (RUSH, 2))
        self.assertIn("人太多，畫面裡一次放不下，留 3 個以內", w.user)
        w = self.go(crowd)
        self.assertEqual(w.script("女主播、小安、阿德、蒙面男一起對稿", four, place=self.place()), crowd, "導演自己點名的不算多")
        w = self.go(RUSH)
        w.script("稿子反了", CAST, place=self.place())
        for x in ("稿子反了", "女主播（女，30 歲，163 公分）", "小安（女，26 歲，158 公分）"):
            self.assertIn(x, w.user)
        w = self.go(RUSH, RUSH)
        w.script("稿子反了", CAST, place=self.place(), taste=["一直跟著人走", "  "])
        self.assertTrue("- 一直跟著人走\n" in w.system and "固定鏡位" not in w.system)
        w.script("稿子反了", CAST, place=self.place(), taste=[])
        self.assertIn("- 沒有特別的。", w.system)

    def test_two_people_do_not_get_the_same_seat(self):
        """12B 真的跑過：叫它把第二個人「派到拍得到的：靠牆的座位」，第一個人已經坐在那裡。"""
        room = {"marks": [{"id": "wall", "name": "靠牆的座位", "sit": True}, {"id": "aisle", "name": "靠走道的座位", "sit": True}], "cams": [{"id": "A", "name": "對面的同事"}, {"id": "B", "name": "全景"}]}
        p = writer.Place({"id": "SET31", "name": "辦公室"}, room, {"A": ["wall"], "B": ["wall", "aisle"]})
        rows = "鏡頭：對面的同事，固定。\n△ 女主播坐在靠牆的座位，對齊報表。\n△ 小安坐在靠走道的座位，拿著紅筆。\n小安：對不起來。"
        said = [t for _, t in writer.faults(rows, "", p, CAST) if "拍不到" in t]
        self.assertEqual(said, ["「對面的同事」拍不到「靠走道的座位」。換成拍得到的機位（全景），或把人派到女主播旁邊。"])
        said = [t for _, t in writer.faults(rows.replace("△ 女主播坐在靠牆的座位，對齊報表。\n", ""), "", p, CAST) if "拍不到" in t]
        self.assertTrue(said[0].endswith("或把人派到「對面的同事」拍得到的：靠牆的座位。"), said)

    def test_catches_what_the_camera_cannot_see(self):
        """機位名字亂編、把人派到拍不到的地方、忘了寫鏡頭、演員不在名單上：講給它聽，請它重寫。"""
        for wrong, why in ((RUSH.replace("正面主鏡", "空拍機"), "「空拍機」不是這裡的機位"), (RUSH.replace("衝到桌子前面", "衝到桌子右邊"), "「正面主鏡」拍不到「桌子右邊」"),
                           (RUSH.split("\n", 1)[1], "第一行要是「鏡頭"), (RUSH.replace("小安（急", "老闆（急"), "「老闆」不在演員名單上"),
                           (RUSH.replace("導播（畫面外左邊）", "畫面外左邊（導播）（急）"), "括號只有一個"), (RUSH + "\n△ 畫面外左邊的導播敲桌子。", "畫面外的人拍不到"),
                           (RUSH + "\n△ 小安站在畫面外左邊，手在揮動。", "畫面外的人拍不到")):
            w = self.go(wrong, RUSH)
            self.assertEqual((w.script("稿子反了", CAST, place=self.place()), w.asked), (RUSH, 2), why)
            self.assertIn(why, w.user)
            self.assertIn(wrong.split("\n")[0], w.user)                     # 上一次寫的也給它看，才知道要改哪裡
        for fine in ("△ 小安在畫面外左邊喊了一聲，衝進來。", "△ 小安從畫面外左邊伸手遞來一張紙。", "△ 小安在畫面外，只伸手把紙推到桌上。", "△ 女主播看著在畫面外的小安。", "△ 小安退到畫面外。"):
            self.assertEqual(self.go(RUSH + "\n" + fine).script("稿子反了", CAST, place=self.place()), RUSH + "\n" + fine, "看得到東西的不算錯")
        leave = RUSH + "\n△ 小安轉身走回門口。"
        self.assertEqual(self.go(leave).script("稿子反了", CAST, place=self.place()), leave, "本來在畫面裡的人走到拍不到的地方，是走出畫面，沒有錯")
        w = self.go(RUSH.replace("衝到桌子前面", "衝到桌子右邊"))
        self.assertEqual(w.script("稿子反了", CAST, place=writer.Place({"name": "小新聞棚"}, SPEC, {})), RUSH.replace("衝到桌子前面", "衝到桌子右邊"))      # 不知道拍得到哪裡，就不挑這個

    def test_fills_in_but_keeps_his_words(self):
        """補齊：導演寫好的台詞一個字都不能動。動到了就請它重寫，還是不行就留少動的那份，網頁會標出來。"""
        mine = "女主播：今天北部下大雨。\n小安：稿子反了啦！"
        full = "鏡頭：正面主鏡，不動。\n△ 女主播在主播位，低頭對稿子。\n女主播（播報）：今天北部下大雨。\n△ 小安從門口衝到桌子前面。\n小安（急）：稿子反了啦！"
        w = self.go(full.replace("今天北部下大雨", "北部今天有大雨"), full)
        self.assertEqual((w.script("", CAST, place=self.place(), now=mine), w.asked), (full, 2))
        self.assertIn("要照抄：「今天北部下大雨。」", w.user)
        for wrong, why in ((full.replace("稿子反了啦", "稿子……稿子反了啦"), "要照抄：「稿子反了啦！」"), (full.replace("女主播（播報）：", "小安（播報）："), "「今天北部下大雨。」是女主播講的，不能換人講。"), ("\n".join(full.split("\n")[:2] + full.split("\n")[3:] + ["女主播：今天北部下大雨。"]), "「稿子反了啦！」的先後被調過")):
            w = self.go(wrong, full)
            self.assertEqual((w.script("", CAST, place=self.place(), now=mine), w.asked), (full, 2), why)
            self.assertIn(why, w.user)
        one, two = full.replace("下大雨", "下雨"), full.replace("下大雨", "下雨").replace("反了啦", "錯了")
        self.assertEqual(self.go(two, one, two).script("", CAST, place=self.place(), now=mine), one)

    def test_a_script_from_somewhere_else(self):
        """別的地方寫好、貼進來的：旁白、音效、心裡的話、不在名單上的人，都照抄，不能挑成錯。備註只給它參考。"""
        mine = "備註：類型：職場\n場景：第一場：攝影棚／夜\n鏡頭：近景，手持。\n旁白：那天晚上，棚裡只剩她一個人。\n音效：手機震動聲\n小美：姐，還沒走喔？\n女主播（OS）：他怎麼還不回我。\n「明天會更好的。」\n備註：字幕：每個人都有自己的戰場"
        full = "鏡頭：正面半身，手持。桌邊的杯子擋到一角。\n旁白：那天晚上，棚裡只剩她一個人。\n△ 女主播在主播位，低頭看手機。\n音效：手機震動聲\n小美：姐，還沒走喔？\n女主播（OS）：他怎麼還不回我。\n（停 1 秒）\n女主播：明天會更好的。"
        w = self.go(full, "不該問到這裡")
        self.assertEqual((w.script("", CAST, place=self.place(), now=mine), w.asked), (full, 1))
        script, notes = w.user.split("導演另外記的")[0], w.user.split("導演另外記的")[1]
        for word in ("旁白：那天晚上", "音效：手機震動聲", "女主播（OS）：他怎麼還不回我。", "「明天會更好的。」", "小美不在演員名單上，名字照寫", "嘴巴不動的聲音，整行照抄", "「音效：」是聽得到的聲音", "補上名字，字不要改"):
            self.assertIn(word, script)
        for word in ("類型：職場", "字幕：每個人都有自己的戰場", "場景：第一場：攝影棚／夜"):
            self.assertNotIn(word, script)
            self.assertIn(word, notes.split("演員只有")[0])
        w = self.go(GOOD)                              # 沒有這些的，就不多講
        w.script("稿子拿反", CAST, now="女主播：各位觀眾晚安。")
        for word in ("照抄，", "不在演員名單上", "導演另外記的", "OS"):
            self.assertNotIn(word, w.user)
        for wrong, why in ((full.replace("音效：手機震動聲\n", ""), "要照抄：「手機震動聲」"), (full.replace("小美：", "小安："), None), (full.replace("女主播：明天會更好的。", "△ 女主播把手機放下。"), "「明天會更好的。」這句沒寫是誰講的"), (full + "\n備註：字幕：每個人都有自己的戰場", None)):
            w = self.go(wrong, full)
            self.assertEqual((w.script("", CAST, place=self.place(), now=mine), w.asked), (full, 2 if why else 1), why)
            self.assertIn(why or "", w.user)

    def test_voices_it_makes_up_itself(self):
        """想法沒講要旁白，它自己寫就請它改；想法講了就教它寫法。它自己寫的「音效：」改成動作，不然沒有人知道是什麼在響。"""
        for extra, why in (("旁白：沒有人知道她在想什麼。", "「旁白」不在演員名單上"), ("音效：手機震動聲", "寫成動作，例：")):
            w = self.go(RUSH + "\n" + extra, RUSH)
            self.assertEqual((w.script("稿子反了", CAST, place=self.place()), w.asked), (RUSH, 2), extra)
            self.assertIn(why, w.user)
        told = RUSH + "\n旁白：沒有人知道她在想什麼。\n女主播（OS）：完了。"
        w = self.go(told, "不該問到這裡")
        self.assertEqual((w.script("稿子反了，最後用旁白收尾", CAST, place=self.place()), w.asked), (told, 1))
        self.assertIn("旁白寫成「旁白：……」", w.user)
        w = self.go(RUSH)
        w.script("稿子反了，她心裡很慌", CAST, place=self.place())      # 講的是心情，不是要聽到心裡的話
        self.assertNotIn("旁白寫成", w.user)

    def test_what_he_put_in_brackets_stays(self):
        """導演自己寫在括號裡的（OS、小聲、轉頭向左、講到一半停一下），副導抄漏了就放回去。漏了 OS，心裡的話會變成講出口。"""
        k = writer.kept
        for wrote, mine, want in (("甲：他怎麼還不回我。", "甲（OS）：他怎麼還不回我。", "甲（OS）：他怎麼還不回我。"),
                                  ("甲（難過）：他怎麼還不回我。", "甲（OS）：他怎麼還不回我。", "甲（OS，難過）：他怎麼還不回我。"),
                                  ("甲（生氣，轉頭向左）：便當到了沒？", "甲（小聲）：便當到了沒？", "甲（小聲，轉頭向左）：便當到了沒？"),
                                  ("甲（小聲，急）：便當到了沒？", "甲（小聲）：便當到了沒？", "甲（小聲，急）：便當到了沒？"),
                                  ("甲：各位觀眾大家晚安。", "甲：各位觀眾（停 1 秒）大家晚安。", "甲：各位觀眾（停 1 秒）大家晚安。"),
                                  ("（嘆一口氣）\n甲：零點三。", "甲：（嘆氣）零點三。", "甲：（嘆氣）零點三。"),
                                  ("甲（嘆氣）：零點三。", "甲：（嘆氣）零點三。", "甲：（嘆氣）零點三。"),
                                  ("△ 甲坐下。\n甲（播報）：各位觀眾晚安。", "甲：各位觀眾晚安。", "△ 甲坐下。\n甲（播報）：各位觀眾晚安。"),
                                  ("甲：喂？\n甲：喂？", "甲（小聲）：喂？\n甲（生氣）：喂？", "甲（小聲）：喂？\n甲（生氣）：喂？"),
                                  ("乙：好。", "甲（小聲）：好。", "乙：好。"),
                                  ("△ 甲從右邊走進畫面，拿著平板。\n甲：收視率出來了。", "甲（拿著平板走過來）：收視率出來了。", "△ 甲從右邊走進畫面，拿著平板。\n甲：收視率出來了。"),      # 動作已經寫成一行，不要做兩次
                                  ("△ 乙走進畫面。\n甲：收視率出來了。", "甲（拿著平板走過來）：收視率出來了。", "△ 乙走進畫面。\n甲（拿著平板走過來）：收視率出來了。"),
                                  ("△ 甲轉頭向左，看著乙。\n甲：便當到了沒？", "甲（轉頭向左，小聲）：便當到了沒？", "△ 甲轉頭向左，看著乙。\n甲（轉頭向左，小聲）：便當到了沒？"),      # 方向是這一句怎麼講
                                  ("甲：他怎麼還不回我。", "甲：（OS）他怎麼還不回我。", "甲：（OS）他怎麼還不回我。")):
            self.assertEqual(k(wrote, mine), want)
            self.assertEqual(k(want, mine), want, "再跑一次不會變")
        w = self.go("鏡頭：正面主鏡，不動。\n△ 女主播在主播位，看著手機。\n女主播（難過）：他怎麼還不回我。", "不該問到這裡")
        self.assertIn("女主播（OS，難過）：他怎麼還不回我。", w.script("", CAST, place=self.place(), now="女主播（OS）：他怎麼還不回我。"))

    def test_a_line_that_changes_halfway(self):
        """他一句話講到一半換語氣，格式規定一行一個括號，副導不是漏掉就是拆成三行。漏掉的補回去；拆開、中間沒插別的事就放回他那一句；插了動作就讓它拆著，語氣照他的。都不算改他的台詞。"""
        his = "女主播（播報）：北部明天有雨。（小聲）等一下，那是什麼？（播報）抱歉，我們繼續。"
        for got in ("女主播（播報）：北部明天有雨。等一下，那是什麼？抱歉，我們繼續。", "女主播（播報）：北部明天有雨。\n女主播（小聲）：等一下，那是什麼？\n女主播（播報）：抱歉，我們繼續。", "女主播：北部明天有雨。\n女主播：等一下，那是什麼？抱歉，我們繼續。", his):
            self.assertEqual(writer.kept("鏡頭：正面主鏡，不動。\n" + got + "\n小安：好。", his), "鏡頭：正面主鏡，不動。\n" + his + "\n小安：好。")
        split = writer.kept("女主播（播報）：北部明天有雨。\n△ 女主播轉頭看向門口。\n女主播（疑惑）：等一下，那是什麼？\n女主播：抱歉，我們繼續。", his)
        self.assertEqual(split, "女主播（播報）：北部明天有雨。\n△ 女主播轉頭看向門口。\n女主播（小聲）：等一下，那是什麼？\n女主播（播報）：抱歉，我們繼續。")
        lost = lambda got: [x for n, x in writer.faults(got, his, writer.Place(), CAST, his) if n == 4]
        self.assertEqual([len(lost(split)), len(lost(split.replace("那是什麼", "那什麼"))), len(lost(split.replace("女主播（小聲）", "小安（小聲）")))], [0, 1, 1], "字少了、換人講了，還是要叫它重寫")

    def test_done_after_the_line_only_once(self):
        """他在句尾寫「（轉身離開）」，副導在下一行又寫了一次 △：留一次就好，不然人走了又走一次。"""
        his = "小安：我先走了。（轉身離開）"
        self.assertEqual(writer.kept("小安：我先走了。\n△ 小安轉身離開，順手關燈。\n女主播：慢走。", his), "小安：我先走了。\n△ 小安轉身離開，順手關燈。\n女主播：慢走。")
        self.assertEqual(writer.kept("小安：我先走了。\n女主播：慢走。\n△ 小安轉身離開。", his), his + "\n女主播：慢走。\n△ 小安轉身離開。", "別人講完才走的是另一次")
        self.assertEqual(writer.kept("小安：我先走了。\n△ 女主播抬頭。", his), his + "\n△ 女主播抬頭。")

    def test_what_he_does_is_not_a_tone(self):
        """減語氣的時候，「（點點頭）」「（對小安）」是動作和方向，要留著。"""
        raw = "\n".join(["女主播（點點頭）：一。", "女主播（對小安）：二。", "女主播（後退，生氣）：三。", "小安（疲累）：四。", "小安（無奈）：五。", "小安（開心）：六。", "小安（把門關上）：七。"])
        out = writer.calm(raw)
        self.assertEqual([x for x in ("（點點頭）", "（對小安）", "後退", "（把門關上）") if x not in out], [])
        self.assertEqual(writer.calm(raw.replace("（無奈）", "（無奈）")), raw, "七句才四句有語氣，不用減")

    def test_stays_where_the_camera_sees(self):
        """機位挑好了，想好的格子裡有人待在拍不到的地方，搬到拍得到的。他自己寫的格子不動。"""
        room = {"cams": [{"id": "A", "name": "對桌"}], "marks": [{"id": "desk", "name": "主管桌前"}, {"id": "boss", "name": "主管的座位", "sit": True}, {"id": "tea", "name": "茶水櫃前"}, {"id": "sink", "name": "洗手台前"}, {"id": "side", "name": "洗手台旁邊"}]}
        p = writer.Place({"id": "SET31", "name": "辦公室"}, room, {"A": ["desk", "boss"]})
        plan = lambda: {"平常": "F001 站在茶水櫃旁，轉著一支筆。", "打斷": "F002 從茶水櫃前衝過來。", "停": "F002 坐在茶水櫃前面，三秒。", "最後": "F001 在主管桌前，F002 在茶水櫃前。"}
        self.assertEqual(p.stay(plan(), ["主管桌前", "主管的座位"]), {"平常": "F001 站在主管桌前，轉著一支筆。", "打斷": "F002 從茶水櫃前衝過來。", "停": "F002 坐在主管的座位，三秒。", "最後": "F001 在主管桌前，F002 在主管的座位。"})
        self.assertEqual(p.stay(plan(), ["主管桌前"], {"平常": 1})["平常"], "F001 站在茶水櫃旁，轉著一支筆。")
        told = lambda row: [t for _, t in writer.faults("鏡頭：對桌，不動。\n" + row, "", p, [{"name": "F001"}]) if "拍不到" in t]
        self.assertTrue(told("△ F001 站在茶水櫃旁，轉著一支筆。"))
        self.assertEqual(told("△ F001 站在主管桌前，轉著一支筆。"), [])
        self.assertEqual(p.call("洗手台前"), "洗手台前面?")          # 旁邊是另一個位置，不能混在一起

    def test_a_cut_has_to_change_the_camera(self):
        """真的跑過：照參考片段快切，連著五行都是「鏡頭：座位，手持。」，同一台切到同一台等於沒切。"""
        p = writer.Place({"id": "SET31", "name": "辦公室", "cams": [{"id": "A", "name": "座位"}, {"id": "B", "name": "對面的同事"}]})
        text = "鏡頭：座位，手持。\n△ 甲推乙。\n鏡頭：座位，手持。\n△ 乙退一步。\n鏡頭：座位，推近。左邊有一疊紙箱。\n△ 乙撿起膠台。\n鏡頭：對面的同事，固定。\n△ 甲躲開。"
        self.assertEqual([x for x in p.turns(text).splitlines() if x.startswith("鏡頭")], ["鏡頭：座位，手持。", "鏡頭：座位，推近。左邊有一疊紙箱。", "鏡頭：對面的同事，固定。"])      # 平常：沒有換就不用再寫，運鏡不一樣的留著
        self.assertEqual([x[3:8] for x in p.turns(text, p.cams, True).splitlines() if x.startswith("鏡頭")], ["座位，手持", "對面的同事", "座位，推近", "對面的同事"])      # 照參考片段快切：兩台一來一回
        self.assertEqual(p.turns("△ 甲推乙。\n鏡頭：天花板，固定。\n△ 乙退一步。", p.cams, True), "△ 甲推乙。\n鏡頭：天花板，固定。\n△ 乙退一步。")

    def test_a_fight_needs_arms_reach(self):
        """真的跑過：搶紙箱、互相推，副導挑了「對面的同事＋座位」，兩個人隔著屏風快兩公尺，手碰不到，網頁也排不出兩個人同框。"""
        sees = {"C": ["desk1", "aisle", "tea"], "D": ["desk1", "bdoor"], "D2": ["desk2"], "H": ["sofa", "sofa2"], "A2": ["visitor", "gdoor"]}
        p = writer.Place({"id": "SET31", "name": "小型辦公室"}, core.set_of("SET31"), sees, "", {}, {"A2": ["visitor", "gdoor"]}, {"C": ["desk1", "tea"], "D": ["bdoor"]})
        self.assertEqual([round(p.gap(*x), 1) for x in (("靠走道的座位", "靠牆的座位"), ("辦公區走道", "靠走道的座位"))], [2.0, 1.4])
        got = p.menu("兩個女同事在辦公室搶一個紙箱，一直被推的那個突然反撲", 99)
        self.assertEqual([[c["name"] for c in m[1]] for m in got], [["辦公區全景", "座位"], ["會客沙發"]])      # 一台兩個人都拍得到，再配一台看得到另一張臉的；臉太小的那台不算
        self.assertEqual(got[0][2], ["辦公區走道", "靠走道的座位"])
        self.assertTrue(all(p.gap(*m[2][:2]) <= writer.REACH for m in got))
        calm = [[c["name"] for c in m[1]] for m in p.menu("加班到很晚，她一邊打電話一邊泡麵，同事隔著屏風問她吃了沒", 99)]
        self.assertIn(["對面的同事", "座位"], calm)                    # 沒有要動手的（打電話不算），照原本的挑
        self.assertEqual([[c["name"] for c in m[1]] for m in p.menu("他推她一把，用「對面的同事」拍", 99)], [["對面的同事", "座位"]])      # 導演自己講了用哪一台，就照他的

    def classroom(self):
        """教室的表（網頁在 9:16 算出來的那一份，只留用得到的）。"""
        sees = {"A": ["teach", "front", "board", "mid"], "A3": ["front", "win", "aisle"], "B": ["win"], "C": ["midr", "cwin"], "D": ["bdoor", "midr", "mid", "front", "last"], "H": ["fdoor"]}
        return writer.Place({"id": "SET11", "name": "高中教室"}, core.set_of("SET11"), sees, "白天", {"A": ["mid"]}, {"A3": ["win"], "D": ["bdoor", "midr", "mid", "last"]}, {"A": ["front", "board"], "A3": ["aisle"], "C": ["cwin"]})

    def test_everybody_gets_a_seat(self):
        """真的跑過：教室那場五個人，副導只拿到講台和第一排兩個位子，另外兩個學生站到黑板前面，老師從教室中間冒出來。
        人比位子多就先分位子：它分得好照它的，漏掉的、坐同一張椅子的程式補；機器跟著補到每張臉都有人拍，再一台拍全部的人、一台拍門口。"""
        p = self.classroom()
        pick = next(m for m in p.menu("老師在上課，學生在聊天", 99) if [c["id"] for c in m[1]] == ["A3", "A"])
        told, may, doors = p.choices(pick)
        self.assertEqual(doors[0], "前門口", "有機器拍得到他進門的那扇門排第一個，不是走道")
        for x in ("- 第一排的座位（可以坐）：「從講台看學生」「從講台看全班」看得到臉。伸手碰得到中間的座位。", "- 中間的座位（可以坐）：「從講台看全班」拍得到，臉很小。", "「從講台看全班」一次拍得到：", "從外面進來的門口：前門口、"):
            self.assertIn(x, told)
        who = ["F001", "F002", "F003", "F004", "M001"]
        good = {"F001": ("", "講台上"), "F002": ("", "第一排的座位"), "F003": ("", "中間的座位"), "F004": ("", "隔壁排的座位"), "M001": ("前門口", "講台上")}
        text = "F001：站在講台上\nF002：坐在第一排的座位\nF003：坐在中間的座位\nF004：坐在隔壁排的座位\n- M001：從前門口走到講台上"
        self.assertEqual(p.deal(text, who, may, doors, ["M001"]), good)
        self.assertEqual(p.deal(p.told(good), who, may, doors, ["M001"]), good, "寫給他看的那一句，他改過再讀回來要一樣")
        for bad in ("", text.replace("中間的座位", "第一排的座位").replace("坐在隔壁排的座位", "坐在樹上")):
            got = p.deal(bad, who, may, doors, ["M001"])
            here = [to for way, to in got.values() if not way]
            self.assertEqual((len(set(here)), got["M001"][0], got["F001"]), (4, "前門口", ("", "講台上")), got)
            self.assertTrue(all(to in p.sit for to in here[1:]), got)
        self.assertEqual([c["id"] for c in p.cover(pick[1], good)], ["A3", "A", "D", "C", "H"])

    def test_the_seat_is_written_where_they_first_appear(self):
        """位子要寫在他看得到的劇本裡，網頁才排得出來。它忘了寫就補上，寫過的不動；只是被看一眼、這台又拍不到的人先不補。"""
        p, seats = self.classroom(), {"F001": ("", "講台上"), "F002": ("", "第一排的座位"), "F003": ("", "中間的座位"), "F004": ("", "隔壁排的座位"), "M001": ("前門口", "講台上")}
        got = p.seated("鏡頭：從講台看學生，不動。\n△ F002撥瀏海，看了F001一眼。\n鏡頭：從座位看講台，不動。\n△ F001在講台上寫黑板。\nF003（畫面外左邊）：好無聊。\n鏡頭：從講台看全班，不動。\n△ F003把一包餅乾遞給F004。\nF004：好吃。\n鏡頭：前門口，不動。\n△ M001推門，手上拿著點名簿。", seats)
        self.assertEqual(got.splitlines()[1::2][:2] + got.splitlines()[6:7], ["△ F002坐在第一排的座位，撥瀏海，看了F001一眼。", "△ F001在講台上寫黑板。", "△ F003坐在中間的座位，F004坐在隔壁排的座位。F003把一包餅乾遞給F004。"])
        self.assertEqual(got.splitlines()[-1], "△ M001推門，手上拿著點名簿。")
        self.assertEqual(p.seated(got, seats), got, "補過一次就不會再補")
        self.assertEqual(p.seated("鏡頭：從講台看學生，不動。\nF002：老師好。", seats).splitlines()[1], "△ F002坐在第一排的座位。", "一開口就是第一次出現：前面補一行")
        self.assertEqual(p.seated("△ M001瞪著大家。", seats), "△ M001從前門口走進來，瞪著大家。")
        self.assertEqual(p.seated("△ F002舉手。", seats, ["△ F002坐在第一排的座位。"]), "△ F002舉手。", "前面幾段寫過的不用再寫")

    def test_only_a_crowd_is_seated_first(self):
        """位子夠就照以前那樣寫，不多問一次。有人是中途才進來的，站到別人旁邊就好，不用多一個位子。"""
        p = self.classroom()
        pick, asked = next(m for m in p.menu("老師在上課", 99) if [c["id"] for c in m[1]] == ["A3", "A"]), []
        seat = lambda who, idea, his="", **plan: self.go().seat(lambda *a, **k: asked.append(a) or "", {"誰": "、".join(who), **plan}, p, pick, who, his, idea)      # noqa: E731
        self.assertEqual(seat(["F001", "F002"], "老師在上課"), {})
        self.assertEqual(seat(["F001", "F002", "M001"], "老師在上課，校長走進來"), {})
        self.assertEqual(asked, [])
        self.assertEqual(list(seat(["F001", "F002", "F003"], "老師在上課")), ["F001", "F002", "F003"])
        self.assertEqual(seat(["F001", "F002", "F003", "M001"], "老師在上課", 經過="1. F001 上課；2. M001 走進教室")["M001"][0], "前門口")
        self.assertEqual(len(asked), 2)
        self.assertIn("人：F001、F002、F003", asked[0][1])
        self.assertEqual(seat(["F001", "F002"], "老師在上課", "F001站在黑板前；F002坐在靠窗的座位"), {"F001": ("", "黑板前"), "F002": ("", "靠窗的座位")}, "他自己改過的那格照用")
        self.assertEqual(len(asked), 2)

    def test_place_that_reads_like_a_person(self):
        """銀行的「二號窗口的行員」是位置。寫進句子要加「的位子」，不然它會以為在講人。"""
        bank = core.set_of("SET21")
        p = writer.Place({"id": "SET21", "name": "小型銀行"}, bank, {"A": ["teller", "cust"]})
        self.assertIn("在二號窗口的行員的位子", p.example())
        self.assertIn("拍得到的位置：二號窗口的行員的位子、二號窗口的客人的位子。", p.say())
        self.assertEqual(writer.faults("鏡頭：櫃檯正面，不動。\n△ 女主播坐在二號窗口的行員的位子，低頭數鈔票。\n女主播：您好。", "", p, CAST), [])
        # 只拍得到身體的位置要講明，示範的人也不能派到那裡去
        p = writer.Place({"name": "小新聞棚"}, SPEC, {**SEES, "A": ["seat", "front"], "A2": ["seat", "seat2", "deskL", "front"]}, "", {"A": ["front"]})
        self.assertIn("拍得到的位置：主播位、桌子前面（看不到臉）。", p.say())
        self.assertIn("只拍得到他的身體或手", p.say())
        self.assertNotIn("看不到臉", writer.Place({"name": "小新聞棚"}, SPEC, SEES).say())
        self.assertIn("鏡頭：正面全景，手持。", p.example())
        self.assertIn("衝到桌子左邊，", p.example())
        photo = writer.Place({"id": "SET02", "name": "我的房間", "cams": [{"id": "P1", "name": "窗邊", "pic": "x"}]})
        self.assertIn("- 窗邊", photo.say())
        self.assertNotIn("人只能待在", photo.say())
        self.assertEqual(writer.Place().say(), "")

    def test_somebody_has_to_see_the_faces(self):
        """真的稿子：銀行那場從頭到尾用「兩個窗口」，行員的臉只有 18 點寬、客人整場背對。退回去，講清楚換哪個機位；開場用遠的、導演自己點名要的不管。"""
        bank = writer.Place({"id": "SET21", "name": "小型銀行"}, core.set_of("SET21"), {"A": ["teller", "cust"], "A3": ["teller", "cust"], "B2": ["cust"]}, "", {"A": ["cust"]}, {"A3": ["teller"]}, {"A3": ["cust"]})
        self.assertIn("二號窗口的行員的位子（臉太小）、二號窗口的客人的位子（背對）", bank.say())
        self.assertIn("寫了「臉太小」「背對」的，看不到表情", bank.say())
        self.assertEqual([bank.face(c) for c in bank.cams if c["id"] in ("A", "A3", "B2")], [["二號窗口的行員"], ["二號窗口的行員", "二號窗口的客人"], ["二號窗口的客人"]])
        cast = [{"name": "F001"}, {"name": "F019"}, {"name": "M010"}]
        rows = ["鏡頭：兩個窗口，固定。F019在二號窗口的行員的位子，F001在二號窗口的客人的位子。", "F001：我想來辦個……", "F019：你是那個新聞台的？", "F001：對，我是。", "F019：真的是你！"]

        def wrong(rows, place, idea="", now=""):
            return [x for _, x in writer.faults("\n".join(rows), idea, place, cast, now)]
        self.assertEqual(wrong(rows, bank), ["「兩個窗口」拍過去，F001背對鏡頭、F019的臉太小，整場看不到表情，不行。留它開場就好，台詞不要多寫，在原本最重要的那幾句前面插一行換過去：F001講話用「鏡頭：從櫃檯裡看客人，固定。」，F019講話用「鏡頭：櫃檯正面，固定。」。"])
        self.assertEqual(wrong(rows[:3] + ["鏡頭：從櫃檯裡看客人，固定。", rows[3], "鏡頭：櫃檯正面，固定。", rows[4]], bank), [], "開場用遠的沒有錯")
        self.assertEqual(wrong(rows[:3], bank), [], "一人只講一句，不算整場")
        self.assertEqual(wrong(rows, bank, "用兩個窗口那個機位，從頭拍到尾"), [], "導演自己點名要的")
        self.assertEqual(wrong([rows[0].split("。")[0] + "。"] + rows[1:], bank), [], "不知道人在哪裡，不亂講")
        room = writer.Place({"id": "SET01", "name": "小新聞棚"}, SPEC, {"A2": ["seat", "deskL", "deskR"], "C": ["seat", "deskL", "deskR"]}, "", {}, {"A2": ["seat", "deskL", "deskR"]}, {"C": ["deskR"]})
        talk = ["鏡頭：正面全景，不動。", "△ F001坐在主播位，低頭看著桌上的手機。", "△ M010從畫面外走進，走到桌子右邊。", "M010：今天的收視率很差。", "F001：哪一段最慘？", "M010：下午那段。", "F001：我知道。"]
        self.assertEqual(wrong(talk, room), ["「正面全景」拍過去，M010的臉太小、F001的臉太小，整場看不到表情，不行。整場改用「鏡頭：側面，固定。」，把M010改派到「桌子左邊」，每個人的臉都看得到。"])
        self.assertEqual(wrong([x.replace("正面全景", "側面").replace("桌子右邊", "桌子左邊") for x in talk], room), [])
        self.assertIn("鏡頭：側面，手持。", room.example(), "例子用哪個機位它就愛用哪個，不要拿全景當例子")

    def test_office_people_do_not_talk_like_anchors(self):
        """「播報」「播報但分神」是唸稿的語氣，辦公室的人用了會像主播。那裡沒人在播報就不給它選；想法真的講到播報、連線才給。「行員認出她是主播」不算。"""
        office = writer.Place({"id": "SET31", "name": "小型辦公室"}, core.set_of("SET31"), {"A": ["recep", "visitor"]})
        good = "鏡頭：櫃檯，不動。\n△ 小安在櫃檯人員的位子，低頭吃泡麵。\n小安（尷尬客套）：哈哈，經理你還沒走喔。"
        cam = office.cams[0]["name"]
        good = good.replace("櫃檯，不動", cam + "，不動")
        w = self.go(good.replace("尷尬客套", "播報但分神"), good)
        self.assertEqual((w.script("加班吃泡麵被看到", CAST, place=office), w.asked), (good, 2))
        self.assertIn("「播報但分神」是主播唸稿的語氣", w.user)
        self.assertNotIn("播報", w.system)
        self.assertIn("尷尬客套", w.system)
        self.assertIn("看著對方講話不用寫。", w.system)
        w = self.go(good)
        w.script("記者來辦公室連線", CAST, place=office)
        self.assertIn("播報但分神", w.system)
        w = self.go(good)
        w.script("主播請假來辦事，櫃檯認出她是播新聞的", CAST, place=office)
        self.assertNotIn("播報", w.system)
        w = self.go(RUSH)
        w.script("稿子反了", CAST, place=self.place())
        self.assertIn("「播報」只有主播對著鏡頭唸稿才用。", w.system)
        w = self.go(RUSH, RUSH.replace("（播報）", ""))
        w.script("下播之後，導演過來講收視率", CAST, place=self.place())
        self.assertNotIn("播報但分神", w.system, "播完了，在攝影棚也是平常講話")
        self.assertIn("「播報」是主播唸稿的語氣，這裡沒有人在播報", w.user)
        w = self.go(RUSH, RUSH, RUSH)
        w.script("下播之後補錄一段", CAST, place=self.place(), now="小安（播報）：各位觀眾晚安。")
        self.assertIn("播報但分神", w.system, "他自己寫了播報，就還是有")

    def test_most_lines_are_just_talking(self):
        """範例三句全有括號的時候，真的小模型每一句都寫語氣（六場 43 句，全部都有），演起來會一直很用力。範例裡平常講話的要比有語氣的多。"""
        for p in (self.place(), writer.Place()):
            said = [hint for _, hint, _ in writer.lines(p.example())]
            self.assertGreater(said.count(""), len(said) / 2, said)
            self.assertEqual(len([x for x in said if x]), 2)
        w = self.go(RUSH)
        w.script("稿子反了", CAST, place=self.place())
        self.assertIn("\n名字：台詞\n名字（語氣，方向）：台詞\n", w.system)
        # 「（平淡）」等於沒寫，拿掉；導演自己寫的不動
        self.assertEqual(writer.flat("女主播（平淡）：還在等嗎？\n女主播（語氣變了，焦慮）：嗯。\n小安（語氣冷淡）：喔。\n小安（自然，轉頭向右）：欸。\n小安（平淡）：好。", "小安（平淡）：好。"),
                         "女主播：還在等嗎？\n女主播（焦慮）：嗯。\n小安（冷淡）：喔。\n小安（轉頭向右）：欸。\n小安（平淡）：好。")

    def test_too_much_acting_is_thinned_out(self):
        """真的稿子：行員認出主播那場，八句有七句標了語氣。以前退回去叫它改，它把「我剛才在直播……」整句刪掉。現在程式自己挑，字一個都不動。"""
        raw = ("△ F001從大門口走進來，拿著一張存摺。\nF001（尷尬客套）：那個，我想來辦個……\nF019（驚訝）：欸？你是那個……那個新聞台的？\nF001（低頭）：對，我是……\nF019（興奮）：我的天，你真的是那個「小女神」？\n"
               "F001（強裝鎮定）：那個，我只是來辦點公事……\nF019（大聲）：真的！我剛才在直播，你真的來了！\nF001（慌張，轉頭向左）：那個，我今天請假是為了……\n（停 1 秒）\nF001（急）：我真的只是要領錢。")
        out = writer.calm(raw)
        self.assertEqual(out, "△ F001從大門口走進來，拿著一張存摺。\nF001：那個，我想來辦個……\nF019（驚訝）：欸？你是那個……那個新聞台的？\nF001（低頭）：對，我是……\nF019：我的天，你真的是那個「小女神」？\n"
                         "F001：那個，我只是來辦點公事……\nF019（大聲）：真的！我剛才在直播，你真的來了！\nF001（轉頭向左）：那個，我今天請假是為了……\n（停 1 秒）\nF001（急）：我真的只是要領錢。")
        self.assertEqual(writer.calm(out), out, "減過的再減一次不變")
        self.assertEqual(writer.calm(raw, raw), raw, "導演自己寫的，幾句都可以")
        # 播報是在唸稿，不算、不拿掉（拿掉就不看鏡頭了）；只寫方向、搶話、嘆氣的也不算；四句以下不管
        news = "女主播（播報）：第一則。\n女主播（播報）：第二則。\n女主播（播報但分神）：第三則。\n小安（急，打斷）：稿子反了！\n女主播（尷尬客套）：不好意思。"
        self.assertEqual(writer.calm(news), news)
        side = "小安（轉頭向左）：第一句。\n小安（打斷）：第二句。\n小安（嘆一口氣）：……\n小安（急）：第四句。\n小安（停 1 秒，生氣）：第五句。"
        self.assertEqual(writer.calm(side), side)
        # 括號裡的動作也不是語氣：語氣拿掉，動作留著
        acts = "小安（走進畫面，急）：一。\n小安（拍桌，生氣）：二。\n小安（站起來，氣音）：三。\n小安（把手機放下，疲累）：四。\n小安（指著門，哭腔）：五。\n小安（放鬆）：六。"
        self.assertEqual(writer.calm(acts), "小安（走進畫面）：一。\n小安（拍桌，生氣）：二。\n小安（站起來）：三。\n小安（把手機放下）：四。\n小安（指著門，哭腔）：五。\n小安：六。")
        few = "小安（急）：一。\n小安（生氣）：二。\n小安（哭腔）：三。\n小安（氣音）：四。"
        self.assertEqual(writer.calm(few), few)
        # 整條路走一次：不用重寫，直接交出減過的；「副導的規則」裡他自己寫了語氣怎麼用，就不減
        cast = [{"name": "F001", "sex": "F"}, {"name": "F019", "sex": "F"}]
        w = self.go(raw)
        self.assertEqual((w.script("辦事被認出來", cast), w.asked), (out, 1))
        w = self.go(raw)
        self.assertEqual(w.script("辦事被認出來", cast, taste=["每一句都要標語氣。"]), raw)

    def test_who_plays_the_others_is_up_to_him(self):
        """劇本裡的助理不在選角板上：副導自己派了一個人去演，名字換回來，誰來演由導演在網頁上挑。整句包在引號裡的，引號拿掉。"""
        cast = [{"name": "F001", "sex": "F", "age": 30}, {"name": "F021", "sex": "F", "age": 27}, {"name": "M010", "sex": "M", "age": 55}]
        mine = "F001：怎麼樣？\n助理：導演，外面有人找你。\nM010（小聲）：等我一下。\n「明天會更好的。」"
        wrote = "演員：F021演助理。\n鏡頭：正面主鏡，不動。\n△ F001在主播位，低頭看稿。\nF001：怎麼樣？\n△ F021從畫面外左邊走進來。\n%s：導演，外面有人找你。\nM010：等我一下。\nF001：「明天會更好的。」"
        want = "鏡頭：正面主鏡，不動。\n△ F001在主播位，低頭看稿。\nF001：怎麼樣？\n△ 助理從畫面外左邊走進來。\n助理：導演，外面有人找你。\nM010（小聲）：等我一下。\nF001：明天會更好的。"
        for who in ("F021", "助理（F021）"):
            w = self.go(wrote % who, "不該問到這裡")
            self.assertEqual(w.script("", cast, place=self.place(), now=mine), want)
        t = writer.theirs
        self.assertIn("F021：導演", t(wrote % "F021", mine, mine + "助理找 F021 演", cast), "導演自己點名的，照他的")
        two = "助理：導演。\n櫃檯：您好。"
        self.assertEqual(t("△ F021走過來。\nF021：導演。\nF021：您好。", two, two, cast), "△ F021走過來。\nF021：導演。\nF021：您好。", "一個人演兩個角色：不猜，退回去改")
        self.assertEqual(t("F0210：導演。\nF021：導演。", "助理：導演。", "", cast), "F0210：導演。\n助理：導演。")

    def test_the_role_it_wrote_in_the_cast_line(self):
        """真的副導寫過：開頭「F001演櫃檯小姐」，台詞照寫櫃檯小姐，動作卻寫 F001。照這樣排，畫面裡是一個不講話的 F001，櫃檯小姐只有聲音。"""
        now = "女主播：我等人。\n櫃檯小姐：請問有預約嗎？"
        self.assertEqual(writer.parts("**演員：**女主播演女主播，小安演櫃檯小姐。\n△ 女主播演得很累。"), ["女主播演女主播", "小安演櫃檯小姐"])
        for head in ("女主播演女主播，小安演櫃檯小姐", "女主播、櫃檯小姐（小安）", "櫃檯小姐由小安飾演"):
            got = writer.theirs("△ 小安在桌子右邊打字。\n女主播：我等人。\n櫃檯小姐：請問有預約嗎？\n△ 女主播看著小安。", now, now, CAST, writer.parts("演員：" + head))
            self.assertEqual(got.splitlines()[0], "△ 櫃檯小姐在桌子右邊打字。", head)
            self.assertEqual(got.splitlines()[-1], "△ 女主播看著櫃檯小姐。", head)
        same = "△ 小安在桌子右邊打字。\n女主播：我等人。\n櫃檯小姐：請問有預約嗎？"
        self.assertEqual(writer.theirs(same, now + "\n小安：嗯。", now + "\n小安：嗯。", CAST, ["小安演櫃檯小姐"]), same)      # 導演自己也寫了小安：她是另一個人
        self.assertEqual(writer.theirs(same, now, now, CAST, ["小安演路人"]), same)
        w = self.go("演員：女主播演女主播，小安演櫃檯小姐。\n鏡頭：側面。\n△ 小安在桌子右邊打字。\n女主播：我等人。\n櫃檯小姐：請問有預約嗎？")
        got = w.script("", CAST, place=self.place(), now=now)
        self.assertIn("△ 櫃檯小姐在桌子右邊打字。", got); self.assertNotIn("小安", got)

    def test_thoughts_are_not_a_tone(self):
        """語氣太多會減掉一些。OS、旁白不是語氣，拿掉的話，心裡的話會變成講出口。"""
        rows = ["甲（OS，難過）：他怎麼還不回我。", "甲（無奈）：好啊。", "乙（生氣）：你又遲到。", "甲（疲累）：對不起。", "乙（冷淡）：算了。", "甲（心裡的話）：完了。"]
        got = writer.calm("\n".join(rows)).splitlines()
        self.assertTrue(got[0].startswith("甲（OS") and got[5] == rows[5], got)
        self.assertLess(sum("（" in x and "OS" not in x and "心裡" not in x for x in got), 4)

    def test_his_own_words_for_a_tone(self):
        """「快哭出來」是語氣，不是動作：翻成講話聽起來怎樣。寫到他、她、小孩的重翻；根本不是語氣的，就當沒寫。翻過的記著。"""
        w = self.go("She is crying.", '"Speaking on the edge of tears, voice shaking."')
        self.assertEqual((w.english(core.TONE + "快哭出來"), w.asked, w.user), ("on the edge of tears, voice shaking", 2, "快哭出來"))
        self.assertIn("how one line is spoken", w.system)
        self.assertEqual((w.english(core.TONE + "快哭出來"), w.asked), ("on the edge of tears, voice shaking", 2))
        w = self.go("none")
        self.assertEqual((w.english(core.TONE + "沒關係"), w.known(core.TONE + "沒關係"), w.asked), ("", "", 1))
        w = self.go("他很難過", "她很難過", "...")
        self.assertEqual(w.english(core.TONE + "難過"), core.TONE + "難過", "翻不出來就照中文")

    def test_only_chairs_can_be_sat_on(self):
        """空景裡沒有椅子的位置，寫「坐在那裡」機器會憑空畫一張椅子出來：先跟副導講哪裡有椅子，寫錯了請它改。"""
        office = writer.Place({"id": "SET31", "name": "小型辦公室"}, core.set_of("SET31"), {"A3": ["visitor", "gdoor"], "A2": ["recep", "visitor"]})
        self.assertIn("有椅子可以坐的只有：櫃檯人員的位子、會客沙發、", office.say())
        self.assertNotIn("櫃檯前的訪客", office.say().split("有椅子可以坐的只有：")[1].split("。")[0])
        cam = {c["id"]: c["name"] for c in office.cams}
        wrong = "鏡頭：%s，不動。\n△ 小安坐在櫃檯前的訪客的位子，抓著手機。\n小安：怎麼還不回我。"
        self.assertEqual(writer.faults(wrong % cam["A3"], "", office, CAST), [(1, "「櫃檯前的訪客」沒有椅子，不能坐。改成站著。")])
        self.assertEqual(writer.faults(wrong % cam["A2"], "", office, CAST), [(1, "「櫃檯前的訪客」沒有椅子，不能坐。改成站著，或坐到「櫃檯人員的位子」。")])
        for fine in (wrong.replace("坐在", "站在") % cam["A3"], wrong.replace("櫃檯前的訪客的位子", "櫃檯人員的位子") % cam["A2"], RUSH):
            self.assertEqual(writer.faults(fine, "", self.place() if fine == RUSH else office, CAST), [])

    def test_code_names_stay_out_of_the_lines(self):
        """選角用的名字（短髮圓框眼鏡、老清潔工）不是人名，台詞裡不會有人這樣叫人。你自己這樣寫就照你的。"""
        cast = CAST + [{"name": "短髮圓框眼鏡", "sex": "F", "age": 22, "height": 160}]
        good = RUSH + "\n短髮圓框眼鏡（畫面外左邊）：欸，還有三十秒。"
        w = self.go(good + "\n小安：短髮圓框眼鏡，你先不要講話。", good)
        self.assertEqual((w.script("稿子反了", cast, place=self.place()), w.asked), (good, 2))
        self.assertIn("台詞裡不要叫「短髮圓框眼鏡」", w.user)
        mine = "小安：短髮圓框眼鏡，你先不要講話。"
        w = self.go(good + "\n" + mine)
        w.script("稿子反了", cast, place=self.place(), now=mine)
        self.assertEqual(w.asked, 1)

    def test_numbers_and_what_he_wrote_about_them(self):
        """角色叫 F001、M001：想法裡寫 f1、別名都認得，交出來一律寫號碼，台詞裡不能叫號碼。背景和個性它讀得到：點到名的給整段，其他人只給開頭。"""
        cast = [{"name": "F001", "alias": "早班主播", "sex": "F", "age": 30, "height": 163, "story": "屏東人，家裡賣魚。\n表面客氣，其實記仇，緊張就一直摸耳環。" + "很長" * 400}, {"name": "F002", "alias": "短髮圓框眼鏡", "sex": "F", "age": 26, "height": 158, "story": "話很多" * 40},
                {"name": "M001", "alias": "", "sex": "M", "age": None, "height": 185}]
        good = RUSH.replace("女主播", "F001").replace("小安", "F002")
        w = self.go(good.replace("F002（急", "短髮圓框眼鏡（急").replace("△ F001", "△ 早班主播"))
        self.assertEqual((w.script("f1 的稿子反了", cast, place=self.place()), w.asked), (good, 1), "它寫別名也收成號碼")
        for x in ("導演說：\nF001 的稿子反了", "F001（女，30 歲，163 公分，長相代號「早班主播」）", "F002（女，26 歲，158 公分，長相代號「短髮圓框眼鏡」）", "M001（男，185 公分）", "劇本上寫他的編號（像 F001）", "- F001：屏東人，家裡賣魚。 表面客氣，其實記仇，緊張就一直摸耳環。很長", "- F002：話很多"):
            self.assertIn(x, w.user)
        told = {n: next(x for x in w.user.splitlines() if x.startswith("- %s：" % n)) for n in ("F001", "F002")}
        self.assertTrue(writer.STORY < len(told["F001"]) < writer.STORY + 20 and 60 < len(told["F002"]) < 80 and "- M001" not in w.user, told)
        self.assertIn("也不要叫他自己把背景講出來", w.system)
        for line in ("F002：F001，妳先不要講話。", "F002：短髮圓框眼鏡在叫妳。"):
            w = self.go(good + "\n" + line, good)
            self.assertEqual((w.script("f1 的稿子反了", cast, place=self.place()), w.asked), (good, 2), line)
            self.assertIn("台詞裡不要叫「", w.user)
        w = self.go(good + "\nF002：F001，妳先不要講話。")
        w.script("", cast, place=self.place(), now="f2：F001，妳先不要講話。")
        self.assertEqual(w.asked, 1, "你自己寫的台詞照抄")
        w = self.go(RUSH)
        w.script("稿子反了", CAST, place=self.place())
        self.assertTrue("背景和個性" not in w.system + w.user and "劇本上寫他的名字" in w.user)

    def test_who_it_picks_first(self):
        """它多半從名單最前面挑人。真的跑過：想法只講到 F019 在經紀公司等通告，它把寫了「當主播」的 F001 派去當公司的人。"""
        cast = [{"name": "F001", "sex": "F", "story": "新聞台的主播。"}, {"name": "F002", "sex": "F", "story": " "}, {"name": "F003", "sex": "F", "story": "歌手，很黏人。"}, {"name": "M001", "sex": "M"}]
        w = self.go("△ F003 坐著。\nF003：怎麼還沒回。")
        w.script("F003 在等通告", cast)
        self.assertIn("用得到的才寫：F003（女）、F002（女）、M001（男）、F001（女）。", w.user)
        self.assertIn("先挑沒寫背景的人來演", w.system)

    def test_nobody_calls_a_thirty_year_old_auntie(self):
        """真的發生過：代號裡有「阿姨」，助理就對 30 歲的主播喊阿姨。在場的人都不到 45 歲就叫它改；真的有年紀的、講到不在場的阿姨、名單外的人在出聲、導演自己這樣寫的，都不管。"""
        cast = [{"name": "F001", "alias": "早班阿姨", "sex": "F", "age": 30}, {"name": "F002", "sex": "F", "age": 26}, {"name": "M001", "sex": "M", "age": 67}]
        head, good = "鏡頭：正面半身，不動。\n△ F001坐在主播位，翻稿子。\n", "F002（急）：稿子換了。"
        for line, idea, asked in (("F002（急）：阿姨！稿子換了！", "f1 的稿子換了", 2), ("F002：欸，阿姨，妳等一下。", "f1 的稿子換了", 2), ("F002：打掃阿姨剛走。", "f1 的稿子換了", 1), ("F002：阿姨！稿子換了！", "f1 的外甥女喊她阿姨", 1),
                                  ("F002：阿姨！\n清潔人員（畫面外左邊）：來了。", "f1 的稿子換了", 1), ("△ M001從門口走進來。\nF002：阿伯，這裡不能進來。", "f1 的稿子換了", 1), ("M001：阿姨，借過。", "f1 的稿子換了", 2)):
            w = self.go(head + line, head + good)
            got = w.script(idea, cast, place=self.place())
            self.assertEqual((w.asked, "阿姨" in got or "阿伯" in got), (asked, asked == 1), line)
            if asked == 2:
                self.assertRegex(w.user, "台詞裡叫「阿姨」，可是在場的人最大才 30 歲")

    def test_what_others_wrote_about_the_ones_in_the_scene(self):
        """想法只講到 F001，可是 F021 的背景最後一句寫到 F001：那一句也要讓副導看到。"""
        cast = [{"name": "F001", "sex": "F", "age": 30}, {"name": "F021", "sex": "F", "age": 27, "story": "南部來的，做事很快。" * 8 + "平常對誰都客氣。只有對 F001 口氣很差，覺得她拖累大家。家裡養貓。"}]
        w = self.go("鏡頭：正面半身，不動。\n△ F001坐在主播位，翻稿子。\nF001：這張反了。")
        w.script("f1 的稿子反了", cast, place=self.place())
        self.assertRegex(w.user, r"- F021：南部來的.*……只有對 F001 口氣很差，覺得她拖累大家。\n")
        self.assertNotIn("養貓", w.user)

    def test_ways_to_talk(self):
        """他寫的一句和背景，拆成幾種不一樣的講法，一個候選照一種。格式不對、講到年紀、男女寫錯、同一種寫兩次的不收；想過的記住。"""
        lines = ["1. 屁孩、不耐煩 | She is bratty and impatient, dragging out her endings.", "- 「懶散」｜Her voice is lazy and flat, mumbling a little", "這行沒有分開", "年紀 | Her voice is 20 years old and calm.",
                 "幼 | She sounds small, sweet and fast.", "小朋友 | She sounds like a child, high and thin.", "寫成男的 | His voice is quick and careless.", "懶散 | Her voice is lazy again, very slow."]
        w = self.go("她講話很快", "\n".join(lines), "", "冷、平 | His voice is flat and unhurried.")
        good = [["屁孩、不耐煩", "She is bratty and impatient, dragging out her endings."], ["懶散", "Her voice is lazy and flat, mumbling a little."]]
        self.assertEqual((w.ways("屁孩一點", "手機成癮，\n長不大"), w.ways("屁孩一點", "手機成癮，\n長不大"), w.asked), (good, good, 2))
        self.assertIn("導演想要的聲音：屁孩一點\n背景和個性：手機成癮， 長不大", w.user)
        self.assertIn('"Her voice is" or "She"', w.system)
        self.assertEqual((w.ways("", "沉默寡言", True), w.asked), ([["冷、平", "His voice is flat and unhurried."]], 4), "第一次空的，再想一次")
        self.assertTrue('"His voice is" or "He"' in w.system and "導演想要" not in w.user)
        self.assertEqual((w.ways(" ", ""), w.asked), ([], 4), "什麼都沒寫就不用問")

    def test_nothing_at_all(self):
        with self.assertRaises(RuntimeError):
            self.go("", "", "").script("稿子拿反")

    def test_english_has_no_other_letters(self):
        w = self.go("She looks at the ёр left.", "She looks 左邊.", "She looks to the left. A café is behind her.")
        self.assertEqual((w.english("她看左邊，後面是咖啡店"), w.asked), ("She looks to the left. A café is behind her.", 3))
        self.assertEqual((w.english("她看左邊，後面是咖啡店"), w.asked), ("She looks to the left. A café is behind her.", 3))      # 翻過的記住了


if __name__ == "__main__":
    unittest.main()

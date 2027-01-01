# -*- coding: utf-8 -*-
"""寫戲的本領：先想、挑技巧、挑毛病、只改那幾行、記得他改過什麼。模型是假的，真的寫得好不好在 knowledge/writer.md。

python home/tests/test_craft.py
"""
import os
import re
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import craft
import writer
from test_writer import RUSH, SEES, SPEC, Fake

SHEET = """玩法：東西替人講話。她一直不承認，可是那個杯子一直在她手上。
平常：F001 站在流理台前洗一個白色馬克杯，水龍頭開很小。
打斷：F002 從門口進來，把一串鑰匙丟在桌上，伸手要拿那個杯子。
秘密：F001 已經把房子退租了，F002 還不知道。
露餡：F001 把鑰匙推回去的時候，少了一把，鑰匙圈空了一格。
東西：一個白色馬克杯。第一次是要洗乾淨的，最後一次被包進報紙裡。
講話：F002 問個不停，F001 只嗯一聲，低著頭洗杯子。
停：F002 的手停在空掉的那一格鑰匙圈上，兩秒。
最後：F001 把水關掉，說：那你要不要喝點什麼。"""

DRAFT = """鏡頭：櫃台前，固定。
△ F001站在流理台前洗馬克杯，水龍頭開很小。
F002：妳在幹嘛？
△ F002緊張地走到桌子前面。
F001：房子我已經退租了。
△ F002一巴掌打過去，F001的頭偏到旁邊，馬克杯掉到地上破掉，水也灑了。
△ F001站在流理台前洗馬克杯，水龍頭開很小。
F002：你到底想怎樣？
△ F001嘆了口氣，轉身離開。"""


def ask_of(*answers):
    """假的模型：照順序回答，問過什麼都記下來。"""
    left, asked = list(answers), []

    def ask(system, user, warm=0.3, wait=600, images=None, most=1600):
        asked.append((system, user))
        return left.pop(0)
    ask.asked = asked
    return ask


class Cards(unittest.TestCase):
    def test_every_card_reads(self):
        for c in craft.Skill().files():
            self.assertTrue(c.title and c.words and c.write, c.title)
            self.assertLessEqual(len(c.write), 6, c.title)      # 講太多小模型記不住

    def test_picks_what_the_idea_talks_about(self):
        names = lambda told: [c.title for c in craft.Skill().pick(told)]
        self.assertEqual(names("主播稿子拿反了"), ["台詞"])
        self.assertIn("動作戲", names("她氣到打他一巴掌，把桌上的東西掃掉"))
        self.assertEqual(names("咖啡廳裡兩個人，整場沒有台詞"), ["沒有台詞的戲"])      # 沒人講話就不教怎麼寫台詞
        self.assertLessEqual(len(names("吵架、打架、追逐、害怕、好笑、告白，一個人在電話裡")), 3)

    def test_his_own_card_wins(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "a.md"), "w", encoding="utf-8-sig") as f:
                f.write("# 動作戲\n用在：巴掌\n\n## 寫\n- 照我的\n")
            with open(os.path.join(d, "b.md"), "w", encoding="utf-8") as f:
                f.write("# 雨中那段\n用在：雨中那段\n\n## 寫\n- 先聽到雨聲\n")
            s = craft.Skill(d)
            self.assertEqual([c.write for c in s.pick("打一巴掌") if c.title == "動作戲"], [["- 照我的"]])
            self.assertIn("雨中那段", [c.title for c in s.pick("照雨中那段的感覺")])


class Think(unittest.TestCase):
    def test_asks_again_only_for_what_is_missing(self):
        rows = SHEET.splitlines()
        ask = ask_of("\n".join(rows[:6] + ["講話：很尷尬"]), "\n".join(rows[6:]))
        plan = craft.Skill().think(ask, "導演說：她要搬走了")
        self.assertEqual(list(plan), list(craft.KEYS[4:]))      # 沒給演員、沒給機位，就不問那兩格。站位是機位挑好了才分，也不在這裡問
        self.assertIn("只要再寫這幾格，一格一行：講話、停、最後。", ask.asked[1][1])

    def test_who_and_where_come_first(self):
        """演員和機位先定死：選單挑號碼；沒派到的人，別格寫到他就重問。"""
        rows = SHEET.splitlines()
        ask = ask_of("沒照格式", "\n".join(["誰：F001 演要搬走的人，F002 演室友。", "機位：2"] + rows[:3] + ["秘密：M001 躲在門外偷聽，F001 不知道。"] + rows[4:]), rows[3])
        plan = craft.Skill().think(ask, "她要搬走了", names=["F001", "F002", "M001"], menu=["客廳全景：…", "流理台旁邊：…"], idea="她要搬走了")
        self.assertIn("2. 流理台旁邊", ask.asked[1][0])
        self.assertIn("只要再寫這幾格，一格一行：秘密。", ask.asked[2][1])
        self.assertEqual((list(plan), plan["機位"]), ([k for k in craft.KEYS if k not in ("經過", "站位")], "2"))      # 派人那一步沒問出來，就跟別格一起問

    def test_casts_first_and_says_who_does_what(self):
        """真的跑過：「她把東西推過去就走」寫成另一個人走掉。先把每一件事換成誰做了什麼，再往下想。"""
        idea, rows = "一段三分鐘的戲：一個女生在咖啡店等人，等的人來了，她打他一巴掌就走。", SHEET.splitlines()
        ask = ask_of("誰：M001 演等人的女生，F001 演等的人。\n1. M001 坐著等。\n2. F001 推門進來。\n3. M001 很生氣。", "\n".join(["機位：1"] + rows[:7] + ["停：F002 的手掌打在 F001 臉上，停兩秒。"] + rows[8:]))
        plan = craft.Skill().think(ask, idea, names=["F001", "F002", "M001"], menu=["客廳全景：…"], idea=idea, sex={"F001": "F", "F002": "F", "M001": "M"})
        self.assertEqual(ask.asked[0][1].split("導演講的：\n")[1], "1. 一個女生在咖啡店等人\n2. 等的人來了\n3. 她（第 1 件的那個人）打他一巴掌就走\n")      # 幾分鐘那句不算一件事
        self.assertTrue(plan["誰"].startswith("F002 演等人的女生，"))                 # 派錯的換過來
        self.assertEqual(craft.steps(plan), ["F002 坐著等", "F001 推門進來", "她打他一巴掌就走"])      # 第三件把巴掌改掉了，用導演原本那句
        self.assertNotIn("- 誰：", ask.asked[1][0])                                  # 派好了就不再問
        self.assertIn("人已經派好：F002 演等人的女生", ask.asked[1][1])
        brief = craft.Skill().brief(plan, [], idea)
        self.assertEqual((brief.count("F001 推門進來"), "經過：" in brief), (1, False))      # 照順序列一次就好

    def test_what_the_director_said_has_to_be_in_it(self):
        """真的跑過：導演講了一巴掌，小模型想好的那張表從頭到尾沒有人動手。"""
        idea, rows = "兩個人吵架，一個打了另一個一巴掌。", SHEET.splitlines()
        ask = ask_of(SHEET, "停：F002 的手掌打在 F001 左臉，杯子先掉，手停在半空兩秒。")
        plan = craft.Skill().think(ask, idea, idea=idea)
        self.assertIn("2. 一個打了另一個一巴掌", ask.asked[0][1])
        self.assertIn("裡面要寫到導演講的「一個打了另一個一巴掌」", ask.asked[1][1])
        self.assertIn("手掌打在", plan["停"])
        self.assertEqual(craft.lost(["她打電話來", "推車經過", "把水倒掉"], ""), [])      # 有「打」「推」「倒」，可是沒有人動手

    def test_no_extra_walking_away_at_the_end(self):
        """真的跑過：「掃掉報表，說了一句，然後轉身走向走道」。已經收完了，後面那半句不要；導演自己講要走的不動。"""
        rows = SHEET.splitlines()[:8] + ["最後：F001 把報表掃到地上，對著 F002 說「這工作你做爛了」，然後轉身走向走道。"]
        self.assertEqual(craft.Skill().think(ask_of("\n".join(rows)), "兩個人在辦公室講話")["最後"], "F001 把報表掃到地上，對著 F002 說「這工作你做爛了」。")
        self.assertIn("轉身走向走道", craft.Skill().think(ask_of("\n".join(rows)), "兩個人在辦公室講話，講完轉身走掉")["最後"])
        plan = {"誰": "F001演女同事，F002演女同事。", "最後": "F001把報表掃到地上，對著F002說「這工作你做爛了」。"}
        text = "△ F002看著報表。\nF001：這工作你做爛了。\n△ F001把桌上的報表掃到地上。\n△ F001轉身走向走道。"
        bad = craft.faults(text, plan, told="兩個人在辦公室講話")
        self.assertEqual(craft.prune(text, bad, True), text.rsplit("\n", 1)[0])
        self.assertFalse([x for _, x in craft.faults(text, plan, told="講完轉身走掉") if craft.GONE in x])

    def test_nothing_usable_means_no_plan(self):
        self.assertEqual(craft.Skill().think(ask_of("好的", "我想想", "沒有"), "她要搬走了"), {})

    def test_copied_example_does_not_count(self):
        example = craft.Skill().sheet()[3]
        self.assertFalse(craft.solid("東西", example[5].split("：", 1)[1], "她要搬走了", example))

    def test_keeps_the_cells_he_changed(self):
        had = craft.read(SHEET.replace("一個白色馬克杯。第一次", "一支舊手機。第一次"))
        ask = ask_of()
        self.assertEqual(craft.Skill().think(ask, "她要搬走了", had=had), had)      # 九格都有，不用再問

    def test_when_to_reuse_his_cells(self):
        was = craft.read(SHEET)
        last = {"idea": "她要搬走了", "plan": was}
        self.assertEqual(craft.keep(was, last, "她要搬走了"), {})                      # 一格都沒改：想看不一樣的
        his = {**was, "最後": "F001 把燈關掉，說：走吧。"}
        self.assertEqual(craft.keep(his, last, "她要搬走了。"), his)
        self.assertEqual(craft.keep(his, last, "換一個故事"), {"最後": his["最後"]})      # 故事換了，只留他寫的那格
        self.assertEqual(craft.keep(his, None, "她要搬走了"), his)


class Faults(unittest.TestCase):
    def test_finds_what_is_wrong(self):
        bad = dict()
        for i, how in craft.faults(DRAFT, craft.read(SHEET), (), "她打他一巴掌"):
            bad.setdefault(i, "")
            bad[i] += how
        self.assertIn("緊張", bad[3])
        self.assertIn("秘密", bad[4])
        self.assertIn("拆開", bad[5])
        self.assertIn("一樣", bad[6])
        self.assertIn("每部戲", bad[7])
        self.assertIn("照想好的寫", bad[8])
        self.assertNotIn(1, bad)
        self.assertNotIn(2, bad)

    def test_leaves_his_own_lines_alone(self):
        his = {craft.bare(x) for x in DRAFT.splitlines()}
        self.assertEqual(craft.faults(DRAFT, craft.read(SHEET), his, "她打他一巴掌"), [])

    def test_right_person(self):
        """導演講了是男是女，派錯的換過來，整張表一起換。點了名的不動。"""
        sex = {"F001": "F", "F002": "F", "M001": "M", "M002": "M"}
        idea = "超商店員在找包裹，前男友衝進來要拿回寄給她的東西，兩個人搶同一個箱子。"
        plan = {"誰": "M002 演超商店員，F001 演前女友，兩個人從前認識。", "平常": "M002 拿著掃把在掃地。", "打斷": "F001 推開玻璃門衝進來。"}
        self.assertEqual(craft.right(plan, idea, sex), {"誰": "F001 演超商店員，M002 演前男友，兩個人從前認識。", "平常": "F001 拿著掃把在掃地。", "打斷": "M002 推開玻璃門衝進來。"})
        ok = {"誰": "F001 演店員，M002 演前男友。", "平常": "F001 在找包裹。"}
        self.assertEqual(craft.right(ok, idea, sex), ok)
        got = craft.right({"誰": "M001 演泡麵的人，M002 演同事。", "平常": "M001 在泡麵。"}, "加班到很晚，她在茶水間泡麵，同事走進來說了一句話。", sex)
        self.assertEqual(sorted(sex[n] for n in sex if n in got["誰"]), ["F", "M"])
        two = craft.right({"誰": "F001 演同事甲，M001 演同事乙。"}, "兩個女同事在辦公室吵架。", sex)
        self.assertEqual(two, {"誰": "F001 演同事甲，F002 演同事乙。"})
        self.assertEqual(craft.right({"誰": "M001 演老公，M002 演老婆。"}, "老公忘了結婚紀念日，老婆在等他開口。", sex)["誰"], "M001 演老公，F001 演老婆。")
        she = lambda who, idea: craft.right({"誰": who}, idea, sex)["誰"]      # 「她」講的是哪一個
        self.assertEqual(she("M001 演主播，F002 演助理。", "主播播到一半，發現稿子拿反了，她硬撐著笑，助理衝進來要換稿子。"), "F001 演主播，F002 演助理。")
        self.assertEqual(she("M001 演老闆，F001 演員工。", "老闆罵員工，她哭了。"), "M001 演老闆，F001 演員工。")
        self.assertEqual(she("M001 演泡麵的人，F001 演同事。", "加班到很晚，她在茶水間泡麵，同事走進來說了一句話。"), "F002 演泡麵的人，F001 演同事。")
        named = {"誰": "F001 演前男友，M001 演店員。"}
        self.assertEqual(craft.right(named, "F001 演前男友，來拿東西。", sex), named)
        self.assertEqual(craft.right({}, idea, sex), {})

    def test_nobody_lives_in_the_cupboard(self):
        rows = "△ M002 推開茶水櫃門進來，把公文包放在地上。\n△ F001 打開冰箱拿牛奶。\n△ M001 從櫃檯後面走出來。\n△ M001 推開門進來。"
        self.assertEqual([i for i, x in craft.faults(rows) if "走不出人" in x], [0])

    def test_like_that_clip_is_not_something_to_act(self):
        """「照哪一段的感覺」是拍法，不是要演出來的事。引號裡講的話、真的在做的事不能跟著不見。"""
        self.assertEqual(craft.events("兩個同事搶一個紙箱，被推的那個突然反撲。照「雪地打鬥」的感覺。"), ["兩個同事搶一個紙箱", "其中一個被推", "被推的那個突然反撲"])
        for x in ("照「雪地打鬥」的感覺", "像「打架那段」那樣", "學「雨中」的剪法", "這場要像「追車」那段", "參考「推一把」那段的節奏", "像昨天那支影片的感覺"):
            self.assertEqual(craft.events("她把門關上。" + x), ["她把門關上"], x)
        for x in ("照著稿子念「早安各位」", "她像瘋了一樣拍桌子", "他學她講「不要動」", "有人在拍門"):
            self.assertEqual(craft.events(x), [x])

    def test_rhythm_without_the_picture(self):
        """真的跑過：卡片上「右手從模糊狀態向下伸向地面」原封不動抄進辦公室那場。交給它的只留做什麼、多久、哪裡大聲。"""
        for a, b in (("左邊的人從畫面中央向左側移動，右手從模糊狀態向下伸向地面。", "一個人右手向下伸向地面"),
                     ("左邊的人身體從左側向右方移動，右手從低處舉高，最後被右邊的人頭部遮擋。", "一個人右手從低處舉高"),
                     ("右邊的人左手從胸前伸向左邊的人胸部，右邊的人身體往左邊移動。", "一個人左手從胸前伸向另一個人胸部"),
                     ("兩人的臉部從對峙狀態向彼此靠近直到重疊，雙手持續抓著對方的手臂。", "兩人的臉部向彼此靠近，雙手持續抓著對方的手臂"),
                     ("左邊的人在畫面中央偏左，半身露出，臉部模糊，面向右前方，雙手看不清楚。", "")):
            self.assertEqual(craft.gist(a), b)
        pace = ["- 0.3 秒：到 1.7 秒，手部從左側向右上方移動，手指從鬆鬆抓握變成緊握長棍。", "- 0.8 秒：突然很大聲", "- 2.1 秒：換鏡頭（往上抬，手持）", "- 2.2 秒：到 3.0 秒，兩個人同時伸手。", "- 3.2 秒：換鏡頭（動得太快，量不出來）", "- 3.3 秒：突然很大聲，然後安靜 1.5 秒", "- 3.9 秒：右邊的人坐在地上，臉部模糊。"]
        self.assertEqual(craft.beat(pace, 5.0), ["第 1 個鏡頭，2.1 秒：手指從鬆鬆抓握變成緊握長棍；中間突然很大聲", "第 2 個鏡頭，1.1 秒，往上抬、手持：兩個人同時伸手", "第 3 個鏡頭，1.8 秒，機器甩得很快：一個人坐在地上；一切過去就很大聲；安靜 1.5 秒"])
        self.assertEqual(craft.beat(["- 先假裝要走，再回頭打", "- 0.8 秒：畫面全黑兩秒"]), ["先假裝要走，再回頭打", "0.8 秒：畫面全黑兩秒"])      # 他自己改過的，一個字都不動
        c = craft.Card("# 打架\n用在：打架\n\n## 量到的\n- 長度 5.0 秒，3 個鏡頭\n\n## 節奏\n" + "\n".join(pace))
        got = craft.Skill().brief({}, [c])
        self.assertIn("第 3 個鏡頭，1.8 秒", got)
        self.assertNotIn("模糊", got)

    def test_the_one_being_told_is_not_the_one_talking(self):
        """真的跑過：表上寫「F001 掃掉報表，對著 F002 說「……」」，程式把那句換給 F002 講，打人的變成被打的在嗆。"""
        plan = {"誰": "F001演女同事，F002演女同事。", "最後": "F001雙手用力將報表掃落到地，隨後對著F002說「這工作你做爛了」，然後轉身走向走道。"}
        N = ["F001", "F002", "M001"]
        self.assertEqual(craft.speak("F001（輕聲）：這工作你做爛了。", plan, N), "F001（輕聲）：這工作你做爛了。")
        self.assertEqual(craft.speak("F002：這工作你做爛了。", plan, N), "F001：這工作你做爛了。")
        for x, who in (("F001跟F002說", "F001"), ("F002被打了，F001問F002", "F001"), ("F001看了她一眼，F002說", "F002"), ("F001推開F002，大聲說", "F001"), ("隨後對著F002說", "")):
            self.assertEqual(craft.mouth(x, N), who, x)
        got = craft.tidy("△ F001雙手用力將桌上的報表掃落到地。\n△ F001雙手用力將報表掃落到地，對著F002說：「這工作你做爛了。」", N)
        self.assertEqual(got, "△ F001雙手用力將桌上的報表掃落到地。\n△ F001雙手用力將報表掃落到地。\nF001：這工作你做爛了。".replace("△ F001雙手用力將報表掃落到地。\n", ""))

    def test_the_same_thing_twice_in_a_row(self):
        N = ["F001", "F002"]
        self.assertEqual(craft.tidy("△ F001把報表掃到地上。\n△ F001用力把桌上的報表掃到地上。", N), "△ F001用力把桌上的報表掃到地上。")
        for x in ("△ F001用左手把紙箱往前推。\n△ F001用右手把紙箱往前推。", "△ F001用力推F002的肩膀。\n△ F001又用力推F002的肩膀。", "△ F001坐下。\n△ F001坐下來喝了一口水。"):
            self.assertEqual(craft.tidy(x, N), x)      # 換一隻手、又一次，都是故意的

    def test_pushing_with_a_box_is_pushing(self):
        """真的跑過：它照著補了「把紙箱推向她的肩膀」，程式以為那是在搬東西，補的整段就被丟掉。"""
        hit = lambda x: bool(craft.HARSH.search(craft.CALM.sub("", x)))
        for x in ("F001用雙手把紙箱推向F002的肩膀", "F001把紙箱推進F002懷裡", "甲把紙箱推到乙身上", "F001推開F002"):
            self.assertTrue(hit(x), x)
        for x in ("F001把咖啡推到F002面前", "她把杯子推過去", "F001推開玻璃門走進來", "F001把椅子推到桌邊"):
            self.assertFalse(hit(x), x)

    def test_a_camera_line_is_only_about_the_camera(self):
        """真的跑過：參考卡上量出來的那句，被抄在機位後面。"""
        self.assertEqual(craft.tidy("鏡頭：座位，手持，慢慢靠近。切過 0.1 秒，聲音就下去。\n△ 甲抓住紙箱。"), "鏡頭：座位，手持，慢慢靠近。\n△ 甲抓住紙箱。")
        for x in ("鏡頭：座位，手持。左邊有一疊紙箱擋住。", "鏡頭：對面的同事，固定。", "鏡頭：座位"):
            self.assertEqual(craft.tidy(x + "\n△ 甲抓住紙箱。"), x + "\n△ 甲抓住紙箱。")

    def test_the_one_who_kept_getting_pushed(self):
        """真的跑過：「一直被推的那個突然反撲」，小模型只拍了反撲，前面一次都沒有被推。"""
        idea = "兩個女同事在辦公室搶一個紙箱，一直被推的那個突然反撲。"
        self.assertEqual(craft.events(idea)[1:], ["其中一個一直被推", "被推的那個突然反撲"])
        for x, n in (("一個打了另一個一巴掌，被打的那個笑了", 2), ("兩個人吵架，先動手的那個哭了", 3), ("她昨天寄給她的那個包裹不見了", 1), ("被摔壞的那個杯子掉在地上", 1), ("兩個人在搶，挨罵的那個女生站起來走出去", 3)):
            self.assertEqual(len(craft.events(x)), n, x)      # 前面講過的那一下不重複；講的是東西就不拆
        two = ["F001", "F002"]
        self.assertEqual([craft.struck(x, two) for x in ("F001 推 F002", "F002 一直被 F001 推", "F001把F002推倒在地上", "F002被推倒在地上", "F001 哭了")], [("F001", "F002")] * 3 + [("", "F002"), ("F001", "")])
        ask = ask_of("誰：F001 演同事，F002 演同事。\n1. F001 跟 F002 搶紙箱。\n2. F002 一直被 F001 推。\n3. F001 突然反撲，撞開 F002。")
        plan = craft.Skill().cast(ask, idea, idea, two)
        self.assertEqual(craft.steps(plan)[1:], ["F002 一直被 F001 推", "F002 突然反撲，撞開 F001"])      # 反撲的是被推的那個，派反了換過來
        plan["誰"] = "F001 演同事，F002 演同事。"
        rows = "△ F001 和 F002 同時抓住紙箱。\n%s\n△ F002 把紙箱往前一頂，撞在 F001 胸口。\n△ 紙箱的角凹了一塊。\nF001：……喔。"
        bad = lambda x: [(i, how) for i, how in craft.faults(rows % x, plan, told=idea, names=two, idea=idea) if "一直" in how or "反撲" in how]
        self.assertEqual([(i, "這裡只有一次" in how) for i, how in bad("△ F001 推了 F002 肩膀一下。")], [(1, True)])
        self.assertEqual([(i, "還沒有拍到" in how) for i, how in bad("△ F002 鬆開一隻手。")], [(2, True)])      # 一次都沒有的只講一次，不重複
        self.assertEqual(bad("△ F001 推了 F002 肩膀一下。\n△ F001 又推，F002 的背撞到櫃子。"), [])
        rows = "△ F001 和 F002 同時抓住紙箱。\n△ F001 推了 F002 肩膀一下。\n△ F001 又推，F002 退了一步。\n△ F002 抬頭看 F001。\n%s"
        plan["經過"] = plan["經過"].replace("，撞開 F001", " F001")      # 只寫了「反撲」，沒講怎麼打：要是他動的手才算
        self.assertIn("F002哪隻手", bad("F001：……喔。")[0][1])
        self.assertEqual(bad("△ F002 把紙箱往前一頂，撞在 F001 胸口。"), [])

    def test_who_she_is(self):
        """「她」是誰程式先算好再講給它聽。看不準的不講。"""
        for idea, want in {"整場沒有人講話。一個女生在咖啡店等人，等的人來了，她把東西推過去就走。": {3: 1},
                           "主播播到一半，發現稿子拿反了，她硬撐著笑，助理衝進來要換稿子。": {2: 0},
                           "超商店員在找包裹，前男友衝進來要拿回寄給她的東西，兩個人搶同一個箱子。": {1: 0},
                           "加班到很晚，她在茶水間泡麵，同事走進來說了一句話，她就不吃了。": {1: 1, 3: 1},
                           "兩個很久沒見的朋友在咖啡店碰面，一個是來借錢的，另一個以為她是來還東西的。": {2: 1},
                           "老闆罵員工，她哭了。": {}, "店員在找包裹，客人來了，她放下錢就走。": {}}.items():
            self.assertEqual(craft.hers(craft.events(idea)), want, idea)

    def test_who_left_is_gone(self):
        """真的跑過：她推完東西就走，結尾她還坐在那裡，走掉的變成另一個人。"""
        must = ["F001 坐著等", "F002 推門進來", "F001 把紙袋推給 F002，然後轉身離開"]
        self.assertEqual((craft.leaver(must, ["F001", "F002"]), craft.leaver(must[:2], ["F001", "F002"])), ("F001", ""))
        self.assertEqual(craft.leaver(["F001 把錢放下，F002 就走了"], ["F001", "F002"]), "F002")
        sheet = SHEET.splitlines()[:-1]
        ask = ask_of("誰：F001 演等人的，F002 演朋友。\n1. F001 坐著等。\n2. F002 推門進來。\n3. F001 把紙袋推給 F002，然後轉身離開。", "\n".join(sheet + ["最後：F001 低頭看手機，很久沒有動。"]), "最後：F001 走出去，F002 看著桌上的紙袋，沒有打開。")
        plan = craft.Skill().think(ask, "", names=["F001", "F002"], idea="一個女生在等人，等的人來了，她把東西推過去就走。")
        self.assertIn("「最後」寫F002或那樣東西，F001已經走了。", ask.asked[2][1])
        self.assertTrue(plan["最後"].startswith("F001 走出去"))      # 講的是她走掉之後剩下什麼，可以
        plan = {"誰": "F001 演等人的，F002 演朋友。", "經過": "；".join(must)}
        rows = "△ F001 坐著等。\n△ F002 推門進來。\n△ F001 把紙袋推給 F002。\n%s\n△ F001 低頭看手機。"
        bad = lambda x: [(i, how) for i, how in craft.faults(rows % x, plan, told="她把紙袋推過去", names=["F001", "F002"]) if re.search("走了|走掉|拍到|太快", how)]
        self.assertEqual([i for i, _ in bad("△ F001 轉身走出去。")], [4])
        self.assertIn("最後走掉的是F001", bad("△ F002 拿起紙袋，慢慢推開，轉身走出去，門還在晃。")[0][1])      # 走的人不對。推的是東西，不是動手，不用拆成慢動作
        self.assertEqual(len(bad("△ F002 拿起紙袋，慢慢推開，轉身走出去，門還在晃。")), 1)

    def test_pushing_a_thing_is_not_a_fight(self):
        hard = lambda x: bool(craft.HARSH.search(craft.CALM.sub("", x)))
        self.assertEqual([hard(x) for x in ("她把東西推過去就走", "他把杯子推給她", "她把信封推到他面前")], [False] * 3)
        self.assertEqual([hard(x) for x in ("她推了他一把", "把他推倒在地上", "她把桌子推翻", "把椅子推倒")], [True] * 4)
        self.assertEqual(craft.lost(["助理衝進來要換稿子"], "△ 助理站在門口。"), ["助理衝進來要換稿子"])
        row = "△ 甲把紙袋推開，推向乙，轉身背對乙，手指離開紙袋，門還在晃。"
        self.assertEqual([x for _, x in craft.faults(row + "\n△ 乙坐著。", told="她把東西推過去就走") if "太快" in x], [])
        self.assertEqual(craft.noun("一鍋泡麵。第一次是剛開的熱湯。"), "泡麵")

    def test_small_slips_the_program_fixes(self):
        self.assertEqual("他们说这个杯子湿了".translate(writer.BACK), "他們說這個杯子濕了")
        self.assertEqual("喂，你的碗里面，台北，咔".translate(writer.BACK), "喂，你的碗里面，台北，咔")      # 台灣也有的字不動
        self.assertEqual(craft.tidy("△ 甲把杯子推開。\n結束的時候：杯子在地上。\n乙：喔。"), "△ 甲把杯子推開。\n乙：喔。")

    def test_says_half_a_line_only_once(self):
        """真的跑過：「手在桌子底下悄悄攥緊了包包的側邊，指節發白」接在三行後面。"""
        rows = "△ F001 轉身離開，手在桌子底下攥緊了包包的側邊，指節發白。\n△ F002 坐下，F002 手在桌子底下攥緊了包包的側邊，看著門。\n△ F001 轉身離開，走到門口停了一下。"
        self.assertEqual(craft.tidy(rows, ["F001", "F002"]).splitlines()[1:], ["△ F002 坐下，看著門。", "△ F001 轉身離開，走到門口停了一下。"])
        self.assertEqual(craft.prune("甲\n乙\n丙", [(1, "跟前面一樣，改一下，不然就刪掉。"), (2, "太長了")]), "甲\n丙")

    def test_lines_go_to_the_right_mouth(self):
        plan = {"誰": "F002 演店員，M001 演前男友。", "講話": "F002 只說「請稍待」，M001 一直喊「那是我寄給你的」。", "最後": "M001 走回門口，F002 把掃把放回去，小聲說「請再等一會」。"}
        N = ["F001", "F002", "M001", "M002"]
        rows = "M002：請稍待。\n△ M001 衝進來。\nM001：那是我寄給你的。\nM002：這個？\nM001：拿來。\nM001：請再等一會。"
        self.assertEqual([x.split("：")[0] for x in craft.speak(rows, plan, N).splitlines() if x[0] != "△"], ["F002", "M001", "F002", "M001", "F002"])
        self.assertEqual(craft.speak("M002：喂。\nF002：喂。", plan, N, "M002 在電話裡"), "M002：喂。\nF002：喂。")      # 導演點名的不動
        self.assertEqual(craft.tidy("△ 一個紙箱在 F002 手邊，第一次是放在貨架上的商品，被掃把碰了一下。"), "△ 一個紙箱在 F002 手邊，被掃把碰了一下。")

    def test_no_english_halfway(self):
        """12B 真的寫過：「F001突然揮動右手， slapped 在F002臉上」。"""
        x = "△ F001突然揮動右手， slapped 在F002臉上，F002的頭歪到一旁。"
        self.assertIn((0, "「slapped」換成中文，其他照舊。"), craft.faults(x, told="兩個女同事吵架"))
        self.assertFalse(craft.solid("停", x, ""))
        for ok in ("△ F001 拿出手機，打開 line 看了一眼。", "△ F001 把 LED 燈關掉，F002 穿 T 恤。", "△ M010 走到 F001 旁邊。"):
            self.assertEqual(craft.foreign(ok), "", ok)
        self.assertEqual(craft.foreign("她在 lounge 等", "她在 lounge 等"), "")      # 導演自己寫的

    def test_little_cloth(self):
        """他的規則寫了場景少放布才挑。身上穿的、想法裡講到的不算。"""
        rows = "鏡頭：茶水櫃前，不動。右邊被掛著的工裝褲擋住半邊。\n△ F001 拉了拉外套的拉鍊。\n△ F001 拿抹布擦桌子。"
        bad = lambda told="", hard=True: [i for i, x in craft.faults(rows, told=told, hard=hard) if "少放布" in x]
        self.assertEqual((bad(), bad("她拿抹布擦桌子"), bad(hard=False)), ([0, 2], [0], []))

    def test_says_which_words_are_copied(self):
        bad = craft.faults("鏡頭：桌邊，不動。\n△ F002 的掌根拍在 F001 臉上，F001 退一步，腰撞到抽屜把手。", example=["△ 乙的頭偏到右邊，退一步，腰撞到抽屜把手。"])
        self.assertIn("「退一步，腰撞到抽屜把手」是照抄的", " ".join(x for _, x in bad))

    def test_a_good_script_passes(self):
        self.assertEqual(craft.faults(RUSH, {}, (), "稿子反了"), [])

    def test_missing_slap_and_extra_people(self):
        plan = craft.read(SHEET + "\n誰：F001 演要搬走的人，F002 演室友。")
        text = "鏡頭：櫃台前，固定。\n△ F001洗馬克杯。\n△ M001從門外探頭進來看。\nF002：鑰匙呢。\n△ F002把馬克杯包進報紙。\nF001：要不要喝點什麼。"
        bad = dict(craft.faults(text, plan, (), "她打她一巴掌", idea="她打她一巴掌", names=["F001", "F002", "M001"]))
        self.assertIn("M001不在這場", bad[2])
        self.assertIn("拆開：導演講的「她打她一巴掌」還沒有拍到", bad[4])

    def test_nobody_talks(self):
        self.assertIn("這場沒有人講話", craft.faults("△ F001把杯子放下。\nF001：走吧。\n△ F002把燈關掉。", {}, (), "", True)[0][1])


class Shown(unittest.TestCase):
    def test_one_whole_scene(self):
        """寫的時候給它看一整場寫好的，那一場自己要過得了每一項檢查，不然就是教壞它。"""
        k = craft.Skill()
        sheet, whole = k.sheet()[3:]
        plan, names = craft.read("\n".join(sheet)), ["甲", "乙"]
        self.assertEqual(list(plan), [x for x in craft.KEYS if x not in ("經過", "站位")])      # 經過是導演講的，不是想出來的
        self.assertEqual(craft.faults("\n".join(whole), plan, (), "乙來拿錶", names=names), [])
        self.assertEqual(craft.tidy("\n".join(whole), names), "\n".join(whole))
        say = k.brief(craft.read(SHEET), k.pick("她來拿錶"), "她來拿錶")
        self.assertIn(whole[-1], say)
        self.assertIn("這場的秘密是「乙知道錶的主人上禮拜走了", say)
        self.assertNotIn(whole[-1], k.brief(craft.read(SHEET), k.pick("整場沒有人講話"), "整場沒有人講話"))      # 沒人講話的戲不看有台詞的

    def test_every_small_piece(self):
        """每張卡片的小片段也一樣。"""
        for c in craft.Skill().files():
            if c.demo:
                bad = [x for i, x in craft.faults("\n".join(c.demo), {}, (), c.title, craft.silent(c), names=["甲", "乙"])]
                self.assertEqual(bad, [], c.title)


class Mend(unittest.TestCase):
    def test_changes_only_those_lines(self):
        bad = craft.faults(DRAFT, craft.read(SHEET), (), "她打他一巴掌")
        ask = ask_of("1｜△ F002一手抓著椅背走到桌子前面，鑰匙還在響。\n2｜F001：你要不要先喝水。\n3｜△ F002右手從肩膀後面揮過來。\n3｜△ 打在F001左臉上，馬克杯先掉。\n3｜（停 2 秒）\n△ 沒有編號的不收\n5｜F001：換人講不行\n99｜沒有這行")
        got = craft.Skill().mend(ask, DRAFT, bad).splitlines()
        self.assertEqual(got[1], DRAFT.splitlines()[1])      # 沒叫它改的不收
        self.assertIn("\n1｜△ F002緊張地走到桌子前面。\n2｜F001：房子我已經退租了。\n", ask.asked[0][1])      # 只有要改的那幾行有編號，它才不會整份重抄
        self.assertIn("\nF002：妳在幹嘛？\n", ask.asked[0][1])
        self.assertEqual(got[3:8], ["△ F002一手抓著椅背走到桌子前面，鑰匙還在響。", "F001：你要不要先喝水。", "△ F002右手從肩膀後面揮過來。", "△ 打在F001左臉上，馬克杯先掉。", "（停 2 秒）"])
        self.assertIn("F002：你到底想怎樣？", got)            # 換了人講，不收

    def test_can_drop_a_line(self):
        text = "△ F001洗杯子。\n△ M001在旁邊看。\nF001：走吧。"
        self.assertEqual(craft.Skill().mend(ask_of("1｜△ M001在旁邊看。（刪掉）\n2｜刪掉"), text, [(1, "M001不在這場。換不了就刪掉。"), (2, "太長了")]), "△ F001洗杯子。\nF001：走吧。")      # 沒說可以刪的不刪

    def test_tidy(self):
        """小模型會把話夾在動作裡、寫一句只有刪節號的台詞、連停兩次。"""
        text = "△ F002 低頭去撿碎片，說聲「我來掃吧」。\nF001：……\n（停 2 秒）\n△ F001小聲說「好」。\nF001：走。"
        self.assertEqual(craft.tidy(text, ["F001", "F002"]), "△ F002 低頭去撿碎片。\nF002：我來掃吧。\n（停 2 秒）\nF001：好。\nF001：走。")

    def test_same_passage_twice(self):
        """小模型寫長了會鬼打牆：後面整段又抄一次。開頭那兩行到結尾再來一次是故意的，留著。"""
        a, b = ["△ F001把筷子放下。", "F002：這個過期了吧。", "△ F002伸手去拿咖啡，手停在半空。", "F002：我沒那個意思。"], ["F001：我餓了。"]
        self.assertEqual(craft.tidy("\n".join(["△ F001泡麵。"] * 1 + a + b + a + b + ["△ F001把蓋子蓋回去。"]), ["F001", "F002"]).splitlines(), ["△ F001泡麵。"] + a + b + ["△ F001把蓋子蓋回去。"])
        c = ["△ F001拿起電話。", "F001：各位觀眾晚安。"]
        self.assertEqual(craft.tidy("\n".join(c + a + b + c), ["F001", "F002"]).splitlines(), c + a + b + c)
        self.assertEqual(craft.tidy("△ F002：啊……你早就知道。\n△ F001（小聲）：嗯。", ["F001", "F002"]), "F002：啊……你早就知道。\nF001（小聲）：嗯。")

    def test_stops_three_times_at_most(self):
        text = "\n".join("△ F001第%d件事。\n（停 %d 秒）" % (i, n) for i, n in enumerate((1, 2, 1, 3, 1)))
        self.assertEqual([x for x in craft.tidy(text, ["F001"]).splitlines() if x.startswith("（停")], ["（停 1 秒）", "（停 2 秒）", "（停 3 秒）"])

    def test_never_his(self):
        ask = ask_of()
        self.assertEqual(craft.Skill().mend(ask, DRAFT, [(4, "改")], {craft.bare(DRAFT.splitlines()[4])}), DRAFT)


class Long(unittest.TestCase):
    """好幾分鐘的戲：先分段，再一段一段接著寫。"""
    def test_how_long(self):
        for n, x in ((5, "五分鐘的聲音戲，主播跟助理"), (3.5, "拍三分半，兩個人搶箱子"), (3, "寫一齣大概3分鐘，吵架"), (2, "來一段兩分鐘的動作戲"), (0, "她等了十分鐘才有人來"), (0, "遲到五分鐘被罵"), (0, "十分鐘後她走了"), (0, "")):
            self.assertEqual(craft.minutes(x), n, x)

    def test_parts(self):
        k, plan = craft.Skill(), craft.read(SHEET)
        rows = ["第一段：F001洗杯子，F002進來要拿。結束的時候：杯子在F002手上。", "第二段：F002拿杯子砸在桌上。結束的時候：杯子裂了。", "第三段：F001把杯子包起來。結束的時候：鑰匙少了一把。"]
        ask = ask_of("\n".join(x.replace("砸", "放") for x in rows), "\n".join(rows))
        got = k.acts(ask, "導演說", plan, 3, None, "她把杯子砸在桌上")
        self.assertEqual(list(got), ["第一段", "第二段", "第三段"])
        self.assertIn("砸", got["第二段"])                 # 導演講的那一下分段的時候漏掉了，再問一次
        self.assertIn("要一齣 3 分鐘的戲", ask.asked[0][0])
        self.assertEqual(k.acts(ask_of(), "", plan, 3, got), got)      # 他改過的照用，不再問
        self.assertEqual(craft.read(craft.show({**plan, **got})), {**plan, **got})
        self.assertEqual(craft.split("△ F001坐著。\n" + craft.notes({**plan, **got}))[1], {**plan, **got})


class Remember(unittest.TestCase):
    def test_learns_his_changes(self):
        with tempfile.TemporaryDirectory() as d:
            s, now = craft.Skill(os.path.join(d, "learned")), DRAFT.replace("F002：你到底想怎樣？", "F002：鑰匙少一把。").replace("△ F002緊張地走到桌子前面。\n", "")
            s.remember(DRAFT, now)
            s.remember(DRAFT, now)                           # 同一件事不記兩次
            self.assertEqual(s.fixes(), ["你寫「F002緊張地走到桌子前面。」，他整行刪掉。", "你寫「F002：你到底想怎樣？」，他改成「F002：鑰匙少一把。」。"])
            self.assertIn("鑰匙少一把", s.brief({}, []))

    def test_a_different_script_is_not_a_change(self):
        self.assertEqual(craft.learned(DRAFT, "△ 完全不一樣的一場。\n甲：早安。"), [])
        self.assertEqual(craft.learned("", DRAFT), [])

    def test_his_own_words_are_not_ours(self):
        self.assertEqual(craft.learned(DRAFT, DRAFT.replace("妳在幹嘛？", "在忙喔？"), "F002：妳在幹嘛？"), [])


class InWriter(unittest.TestCase):
    """接進副導以後：先想、再寫、只改那幾行，想好的放在最後面給他看。"""

    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        self.addCleanup(self.box.cleanup)

    def test_whole_way(self):
        good = "△ 女主播在主播位，用筆夾住一疊舊稿紙。\n導播：新的那份呢？\n女主播（尷尬客套）：哈哈，在……在路上。\n△ 女主播把稿紙翻過來，背面是空白的。\n（停 2 秒）\n女主播：那你先放片頭。"
        sheet = "玩法：東西替人講話。稿紙是空白的，她一直用手壓著。\n平常：女主播用筆夾住一疊舊稿紙，低頭對時間。\n打斷：導播從門口喊，要她交新的那份。\n秘密：新的稿子根本還沒有寫。\n露餡：她翻稿紙的時候，背面全部是空白的。\n東西：一疊稿紙。第一次拿來壓著，最後翻過來是空白的。\n講話：導播一直催，女主播一直笑著拖時間。\n停：女主播的手停在空白的那一面，兩秒。\n最後：女主播說：那你先放片頭。"
        w = Fake(self.box.name, ["誰：女主播演主播，導播演導播。\n1. 女主播壓著一疊空白的稿紙，稿子還沒寫好。", sheet.replace("壓著", "压著").replace("片頭", "片头"), good])      # 12B 想的表裡真的混過「竹篓」
        got = w.script("主播的稿子還沒寫好", [{"name": "女主播", "sex": "F"}, {"name": "導播", "sex": "M"}], skill=craft.Skill())
        text, plan = craft.split(got)
        self.assertEqual(text, good)
        self.assertEqual(plan["最後"], "女主播說：那你先放片頭。")      # 表他也看得到，簡體字一樣要換掉
        self.assertIn("一直用手壓著", plan["玩法"])
        self.assertEqual(plan["經過"], "1. 女主播壓著一疊空白的稿紙，稿子還沒寫好")
        self.assertEqual(w.asked, 3)                         # 派人、想、寫。寫得好就不用再改
        self.assertTrue(all(writer.ASIDE.match(x) for x in got.splitlines()[len(good.splitlines()):]))      # 想好的那幾格是備註：不拍也不唸

    def test_one_part_after_another(self):
        """想法裡講了幾分鐘：先分段，第二段看得到第一段寫到哪裡。抄回來的那幾行、沒有換地方的鏡頭都拿掉。"""
        sheet = "誰：女主播演主播，導播演導播。\n機位：1\n玩法：東西替人講話。稿紙是空白的，她一直用手壓著。\n平常：女主播用筆夾住一疊舊稿紙，低頭對時間。\n打斷：導播從門口喊，要她交新的那份。\n秘密：新的稿子根本還沒有寫。\n露餡：她翻稿紙的時候，背面全部是空白的。\n東西：一疊稿紙。第一次拿來壓著，最後翻過來是空白的。\n講話：導播一直催，女主播一直笑著拖時間。\n停：女主播的手停在空白的那一面，兩秒。\n最後：女主播說：那你先放片頭。"
        place = writer.Place({"id": "SET01", "name": "攝影棚"}, SPEC, SEES)
        head = "鏡頭：%s，固定。\n" % place.picked("1", place.menu("主播的稿子還沒寫好"))[1][0]["name"]
        one, two = "△ 女主播在主播位，用筆夾住一疊舊稿紙。\n導播：新的那份呢？\n女主播：在路上。", "△ 女主播把稿紙翻過來，背面是空白的。\n（停 2 秒）\n女主播：那你先放片頭。"
        three = "△ 導播走到桌子前面，伸手要拿。\n女主播：這份是舊的。"
        w = Fake(self.box.name, ["看不懂", sheet, "第一段：導播來要稿子。結束的時候：她說在路上。\n第二段：導播走過來拿。結束的時候：導播手上有稿紙了。\n第三段：她翻稿紙。結束的時候：導播看到是空白的。", head + one, head + one + "\n" + three, head + two])
        got = w.script("一分半的戲，主播的稿子還沒寫好", [{"name": "女主播", "sex": "F"}, {"name": "導播", "sex": "M"}], place=place, skill=craft.Skill())
        text, plan = craft.split(got)
        self.assertEqual(text, head + one + "\n" + three + "\n" + two)
        self.assertEqual(plan["第三段"], "她翻稿紙。結束的時候：導播看到是空白的。")
        self.assertIn("現在只寫「第三段」", w.user)
        self.assertIn("女主播：在路上。", w.user)               # 看得到前面寫到哪裡
        self.assertEqual(w.asked, 6)

    def test_long_plays_come_out_long(self):
        """以前一段最多 18 行、最多六段，「五分鐘的戲」寫滿只有三分鐘。"""
        k = craft.Skill()
        for much, parts in ((1.5, 3), (2, 4), (3, 5), (5, 9), (10, 12)):
            n = []
            k.acts(lambda system, user, *_, **__: n.append(int(re.search(r"分成 (\d+) 段", system).group(1))) or "", "", {"誰": "甲"}, much)
            self.assertEqual(n[0], parts, much)
            self.assertTrue(much > 6 or 17 <= much * 60 / craft.ROW / parts <= 22)      # 一段大約二十行
        t = "鏡頭：座位，固定。\n△ F001把杯子放下，看著F002。\n（停 2 秒）\nF001：這個不是我的。\nF002（小聲）：……喔。"
        self.assertTrue(5 < craft.lasts(t) < 9, craft.lasts(t))
        for x in ("第一段", "第十二段"):                       # 它把那一段的說明抄進來的，拿掉
            self.assertEqual(craft.tidy("△ F001把杯子放下。\n%s：F002走進來。\nF001：嗯。" % x, ["F001", "F002"]), "△ F001把杯子放下。\nF001：嗯。")

    def test_without_a_plan_it_still_writes(self):
        good = "△ 女主播把稿子對齊，抬頭看鏡頭。\n女主播（播報）：各位觀眾晚安。\n導播（畫面外左邊，急）：稿子反了。"
        w = Fake(self.box.name, ["?", "?", "?", "?", good])
        self.assertEqual(w.script("稿子反了", [{"name": "女主播"}, {"name": "導播"}], skill=craft.Skill()), good)

    def test_filling_in_keeps_every_word_he_wrote(self):
        mine = "女主播：各位觀眾晚安。\n導播：你到底想怎樣？"
        w = Fake(self.box.name, ["△ 女主播在主播位，把稿子對齊。\n女主播：各位觀眾晚安。\n△ 導播把耳機拿下來。\n導播：你到底想怎樣？"])
        got = w.script("", [{"name": "女主播"}, {"name": "導播"}], now=mine, skill=craft.Skill())
        self.assertIn("導播：你到底想怎樣？", got)             # 他寫的，再老套也不動
        self.assertEqual(w.asked, 1)
        self.assertNotIn(craft.MARK, got)


if __name__ == "__main__":
    unittest.main()

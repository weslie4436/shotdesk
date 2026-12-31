# -*- coding: utf-8 -*-
"""對照組：每顆抓好的模型都考同一組題目、同一組亂數；當掉換設定再試；一題壞了其他題照考；題目不對就講哪裡不對。引擎和比臉是替身，人和衣服是編的。"""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config  # noqa: E402
import engine as eng  # noqa: E402
import exam  # noqa: E402
import fakes  # noqa: E402
import heads  # noqa: E402
from fakes import Engine, Voices, Writer  # noqa: E402


class Picky(Engine):
    """替身引擎：工作單上看到這句話就退件。"""
    no = ""

    def run(self, graph, on=None):
        if self.no and any(self.no in str(x["inputs"].get("text")) for x in graph.values()):
            raise eng.Refused("假裝退件")
        return super().run(graph, on)


class ExamTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cfg = config.load(os.path.join(self.tmp.name, "config.json"))
        self.cfg["base"] = self.tmp.name
        fakes.stock(self.cfg)
        for p in ("ComfyUI/main.py", "python_embeded/python", "python_embeded/python.exe"):
            fakes.touch(self.cfg.path("engine", *p.split("/")))
        self.top, self.engines, self.die, self.no, self.asked, self.used = self.cfg.path("data", "..", "exam"), [], 0, "", [], []
        self.like, self.fall = {"ACT01": 0.5}, 0
        self.pack = self.questions()

    def tearDown(self):
        self.tmp.cleanup()

    def questions(self):
        at = os.path.join(self.tmp.name, "隨便一個資料夾")
        os.makedirs(os.path.join(at, "圖"))
        for n in ("ACT01_anchor_head", "ACT01_face_front", "ACT01_face_3q", "ACT01_view_front", "W01_pic", "ACT01_G1", "F001_SC01_C010_G1", "SET01_A_L1"):
            Image.new("RGB", (60, 90), "gray").save(os.path.join(at, "圖", n + ".png"))
        who = {"id": "ACT01", "name": "甲", "sex": "F", "age": 30, "height": 160, "hair": "long", "marks": "圓臉", "dress": "W01", "wear": "藍套裝", "local": False,
               "img": {k: "ACT01_" + k for k in ("anchor_head", "face_front", "face_3q", "view_front")}}
        cut = {"id": "C010", "in": 0, "out": 5, "who": ["ACT01"], "act": "", "cam": "A", "link": "none", "refs": {"plate": "SET01_A_L1"}, "route": "fl", "note": "", "block": {"first": [{"who": "ACT01", "mark": "seat", "pose": "sit_read"}]}}
        room = {"film": "F001", "scene": "SC01", "cut": "C010", "which": "first", "layout": "F001_SC01_C010_G1", "real": True}
        self.say = {"name": "測試用", "note": "題目是編的", "library": {"people": [who], "wardrobe": [{"id": "W01", "name": "藍套裝", "text": "藍套裝", "img": "W01_pic"}], "places": [], "words": {"圓臉": "a round face", "藍套裝": "a blue suit"}},
                    "films": [{"id": "F001", "title": "題目", "ratio": "9:16", "look": {}, "scenes": [{"id": "SC01", "title": "", "place": "SET01", "light": "L1", "lines": [], "cuts": [cut], "wear": {"ACT01": "W01"}}]}],
                    "asks": [{"key": "A", "title": "全身", "keep": "臉", "job": {"person": "ACT01", "view": "view_front", "layout": "ACT01_G1"}, "answer": [{"file": "圖/W01_pic.png", "say": "衣服"}, {"file": "圖/ACT01_face_front.png", "say": "臉", "row": "face"}]},
                             {"key": "B", "title": "首幀", "keep": "房間", "job": room}, {"key": "C", "title": "首幀，少給幾張", "keep": "房間", "job": room, "most": 4}]}
        self.write(at)
        return at

    def write(self, at):
        with open(os.path.join(at, "題目.json"), "w", encoding="utf-8") as f:
            json.dump(self.say, f, ensure_ascii=False)

    def make(self, cfg, store):
        e = Picky(cfg.path("work"))
        e.die, e.no = self.die, self.no
        self.engines.append(e)
        return e

    def judge(self, me, jobs, who, order=None):
        """替身：第一張像、其他不像；不像的都換得回來。"""
        if "cut" in jobs[0]:
            return [[] for _ in jobs]                    # 貼好的就好，不用再修順
        self.asked.append(who)
        self.used += [j["used"] for j in jobs if "used" in j]
        if "to" not in jobs[0]:
            return [{"ACT01": {"like": round(0.55 - self.fall * ("view_front" not in j["pic"]), 2), "round": 5.0 - k, "turn": 0, "box": [10, 10, 20, 30]}} for k, j in enumerate(jobs)]
        out = []
        for k, j in enumerate(jobs):
            if k:
                shutil.copy(j["pic"], j["to"])
            out.append({"like": self.like, "now": {"ACT01": 0.72}, "why": {}, "from": {"ACT01": {"pic": "face_front"}}} if k else {"like": {"ACT01": 0.8}, "now": {}, "why": {}})
        return out

    def go(self, folder="", cv=True, **more):
        """考一次。比臉用假的，所以這台有沒有裝 cv2 都一樣考得完；cv=False 是裝成沒有。"""
        out = io.StringIO()
        with mock.patch.object(heads.Heads, "ask", lambda me, *a: self.judge(me, *a)), mock.patch.object(exam, "find_spec", lambda n: cv or None), contextlib.redirect_stdout(out):
            code = exam.main(self.cfg, (self.make, lambda c, s: Voices(), lambda c, s: Writer()), folder, count=2, **more)
        return code, out.getvalue()

    def page(self):
        with open(os.path.join(self.top, exam.PAGE), encoding="utf-8") as f:
            return f.read()

    def test_everyone_starts_from_the_same_draft(self):
        """首幀那題附了一張挑好的構圖：能照構圖畫的那幾顆照它畫，每一顆都是同一張。小顆的不看它，照站位圖。"""
        fakes.stock(self.cfg, "qwen25")
        self.say["asks"], me = [{**self.say["asks"][1], "draft": "F001_SC01_C010_S90"}], self.pack
        Image.new("RGB", (60, 90), "green").save(os.path.join(me, "圖", "F001_SC01_C010_S90.png"))
        self.write(me)
        with mock.patch.dict(exam.night.graph.STILL["qwen25"], {"edit": True, "draft": True}):
            code, out = self.go(me)
        self.assertEqual(code, 0, out)
        got = {r["model"]: r["rows"][0] for r in exam.runs(self.top)}
        self.assertEqual((got["klein4"]["pics"][0], got["qwen25"]["pics"][0]), ("F001_SC01_C010_G1", "F001_SC01_C010_S90"))
        self.assertEqual(("mannequin" in got["klein4"]["text"], "mannequin" in got["qwen25"]["text"]), (True, False))

    def test_what_was_written_beside_the_pictures(self):
        """站位圖旁邊記的（誰在哪、關節在哪）、首幀上誰穿哪一套，跟著題目一起擺進去，考的才是平常那一套。沒寫的跟以前一樣。"""
        seen = [{"who": "ACT01", "pose": "sit_read", "x": 0.5, "y": 0.4, "far": 3, "size": 0.2, "head": 1, "body": 0, "look": 0, "bones": [[0.5, 0.4]] + [None] * 17}]
        self.say["more"], first = {"F001_SC01_C010_G1": {"seen": seen}, "F001_SC01_C010_S90": {"suit": {"ACT01": "W01"}}}, "F001_SC01_C010_S90"
        Image.new("RGB", (60, 90), "green").save(os.path.join(self.pack, "圖", first + ".png"))
        for draft in (None, first):
            self.say["asks"][1]["draft"] = draft
            self.write(self.pack)
            store = exam.Store(os.path.join(self.tmp.name, "擺進去", str(draft)))
            exam.lay(store, exam.pack(self.pack))
            got = {m["id"]: m for m in store.media()}
            store.db.close()
            self.assertEqual((got["F001_SC01_C010_G1"]["seen"], got[first]["suit"], got[first].get("rough"), got[first]["w"]), (seen, {"ACT01": "W01"}, True if draft else None, 60))
            self.assertNotIn("seen", got["ACT01_G1"])

    def test_two_people_are_still_asked(self):
        """一次只畫得對一個人的那顆，平常兩個人的格子不畫。考試照畫，才看得出它現在行不行。"""
        fakes.stock(self.cfg, "qwen25")
        who, c = self.say["library"]["people"], self.say["films"][0]["scenes"][0]["cuts"][0]
        who.append({**who[0], "id": "ACT02", "name": "乙"})
        c.update(who=["ACT01", "ACT02"], block={"first": c["block"]["first"] + [{"who": "ACT02", "mark": "seat2", "pose": "stand"}]})
        self.say["asks"] = [self.say["asks"][1]]
        self.write(self.pack)
        code, out = self.go(self.pack)
        self.assertEqual(code, 0, out)
        self.assertEqual({r["model"]: len(r["rows"][0]["shots"]) for r in exam.runs(self.top)}, {"klein4": 2, "qwen25": 2})

    def test_same_questions_for_every_model(self):
        fakes.stock(self.cfg, "qwen21")
        code, out = self.go(self.pack)
        self.assertEqual(code, 0, out)
        got = exam.runs(self.top)
        self.assertEqual([(r["model"], r["pack"], r["count"]) for r in got], [("klein4", "測試用", 2), ("qwen21", "測試用", 2)])
        self.assertEqual(self.cfg["models"]["still"], "klein4", "考歸考，用哪一顆還是你選的那顆")
        seeds = [[x["inputs"]["noise_seed"] for g in e.sheets for x in g.values() if x["class_type"] == "RandomNoise"] for e in self.engines]
        self.assertEqual(seeds[0], seeds[1], "同一題每次用同一組亂數，才比得出是模型的差別")
        self.assertEqual([sum(x["class_type"] == "LoadImage" for x in g.values()) for g in self.engines[0].sheets], [6, 6, 4], "第三題最多給 4 張")
        row = got[0]["rows"][0]
        self.assertEqual([(s["pic"], s["like"], "back" in s) for s in row["shots"]], [("A-1.png", {"ACT01": 0.8}, False), ("A-2.png", {"ACT01": 0.5}, True)])
        self.assertEqual((row["shots"][1]["back"]["pic"], row["shots"][1]["back"]["like"], row["raw"]), ("A-2b.png", {"ACT01": 0.72}, False))
        self.assertEqual((row["shots"][1]["back"]["used"], len(self.used)), ({"ACT01": "face_front"}, 6), "貼的是哪張照片要記著，量的時候那張不算分")
        self.assertEqual([len(r["pics"]) for r in got[0]["rows"]], [6, 6, 4])
        d = os.path.join(self.top, got[0]["at"])
        self.assertTrue(all(os.path.isfile(os.path.join(d, x)) for x in ("A-1.png", "A-2b.png", "A-2b-face1.jpg", "C-1-face1.jpg", exam.SCORE)))
        self.assertFalse(os.path.exists(os.path.join(d, "tmp")), "暫存要清掉")
        self.assertFalse(any(e.up for e in self.engines), "考完模型都要收掉")
        page = self.page()
        for word in ("FLUX.2 klein 4B", "Qwen-Image 2.1 Turbo", "題目/圖/W01_pic.png", "臉換回本人 <b class=\"good\">72 分</b>", "機器畫的 <b class=\"bad\">50 分</b>", "給它看了 4 張圖", "題目是編的", "A-2b-face1.jpg", "自己核准的全身照：甲 55 分"):
            self.assertIn(word, page)
        self.assertIn("臉 65 分，換回本人之後 76 分", out)

    def test_fixed_pair(self):
        """固定的那一組：可以只考它，全部考的時候它先考，成績頁最上面一張小表只比它。"""
        self.say["asks"][2]["fixed"] = "認不認得人"
        self.say["asks"].append({"key": "H", "title": "拿掉帽子", "keep": "臉", "fixed": "會不會把影子畫成東西", "own": True, "job": {"person": "ACT01", "view": "outfit", "wear": "W01"},
                                 "answer": [{"file": "圖/ACT01_face_3q.png", "say": "影子變成黑框", "row": "bad"}]})
        self.write(self.pack)
        ways, real = [], exam.night.Night.do_still
        with mock.patch.object(exam.night.Night, "do_still", lambda me, j: (ways.append((j["id"], j["whole"])), real(me, j))[1]):
            code, out = self.go(self.pack, only_fixed=True, say="換個餵法")
        self.assertEqual((code, ways), (0, [("exam-C", True), ("exam-H", False)]), "只考固定的；平常那種換法（own）不能整張從頭畫\n" + out)
        self.assertIn("固定對照組，FLUX.2 klein 4B，換個餵法", out)
        self.assertIn("C 題 65 → 76 分，H 題 65 → 76 分", out)
        self.assertNotIn("臉 — 分", out, "沒有全部考，就不要印空的總分")
        page = self.page()
        for word in ("固定對照組", "看認不認得人", "看會不會把影子畫成東西", "以前畫錯的樣子", "題目/圖/ACT01_face_3q.png", "FLUX.2 klein 4B，換個餵法", "65 → 76</b>", "C-2b-face1.jpg"):
            self.assertIn(word, page)
        self.assertLess(page.index("固定對照組"), page.index("全部的題目"))
        self.assertEqual(self.go()[0], 0)
        self.assertEqual([r["key"] for r in exam.runs(self.top)[1]["rows"]], ["C", "H", "A", "B"], "固定的先考，考到一半停掉也比得到")
        old = exam.runs(self.top)[0]
        old["rows"] = [x for x in old["rows"] if x["key"] == "C"]
        exam.save(self.top, old)
        self.assertIn("C 題 65 → 76 分，H 題 沒考", self.go(only_fixed=True)[1].replace("沒考 分", "多一個分"))

    def test_own_face_is_not_pasted(self):
        """換衣服那題，臉是他自己照片上的：不貼，比那張照片少很多就寫頭畫壞了。以前貼過的，重量的時候也拿掉：貼了分數會變高，圖卻更糟。"""
        self.say["asks"] = [{"key": "H", "title": "拿掉帽子", "keep": "臉", "fixed": "會不會把影子畫成東西", "own": True, "job": {"person": "ACT01", "view": "outfit", "wear": "W01"}}]
        self.write(self.pack)
        dress = exam.night.dress

        def area(own, size, folder, *more):
            for k in ("base", "room", "mask", "soft"):
                Image.new("RGB", (8, 8)).save(os.path.join(folder, k + ".png"))
            return {k: k + ".png" for k in ("base", "room", "mask", "soft")}
        with mock.patch.object(dress, "area", area), mock.patch.object(dress, "level", lambda *a: None):
            self.assertEqual(self.go(self.pack)[0], 0)
            shots = exam.runs(self.top)[0]["rows"][0]["shots"]
            self.assertEqual([(s["like"], s.get("off"), "back" in s) for s in shots], [({"ACT01": 0.55}, None, False)] * 2)
            self.assertIn("臉就是他自己照片上的，不用換", self.page())
            self.assertIn("<b class=\"good\">55</b>", self.page(), "跟他自己那張照片一樣，就是過關")
            run = exam.runs(self.top)[0]
            run["rows"][0]["shots"][0]["back"] = {"pic": "H-1b.png", "like": {"ACT01": 0.76}, "smooth": ["ACT01"]}
            exam.save(self.top, run)
            self.fall = 0.3
            with mock.patch.object(exam, "ruler", lambda: "new"):
                code, out = self.go()
        self.assertEqual(code, 0, out)
        for r in exam.runs(self.top):
            self.assertEqual([(s["like"], s.get("off"), "back" in s) for s in r["rows"][0]["shots"]], [({"ACT01": 0.25}, {"ACT01": 0.55}, False)] * 2)
        self.assertIn("比他原本那張照片少 30 分，頭那邊畫壞了", self.page())
        self.assertIn("<b class=\"bad\">25</b>", self.page())
        self.assertIn("H 題 25 分", out)

    def test_models_that_edit_draw_the_face_too(self):
        """會自己改照片的那幾顆，換衣服那題是整張給它改：臉也是它畫的，照一般的算，不像的照樣換回本人。以後重量也一樣，不能當成鎖著的。"""
        self.say["asks"] = [{"key": "H", "title": "拿掉帽子", "keep": "臉", "fixed": "會不會把影子畫成東西", "own": True, "job": {"person": "ACT01", "view": "outfit", "wear": "W01"}}]
        self.write(self.pack)
        fakes.stock(self.cfg, "qwen25")
        gave = []
        with mock.patch.object(exam.night.dress, "wide", lambda pic, size, folder: gave.append(size)), mock.patch.object(exam.night.dress, "area", side_effect=AssertionError("不能先塗底圖")):
            code, out = self.go(self.pack, only=["qwen25"])
            self.assertEqual((code, len(gave)), (0, 1), out)
            for ruler in (None, "new"):
                row = exam.runs(self.top)[0]["rows"][0]
                self.assertEqual((row["lock"], [bool(s.get("back")) for s in row["shots"]], any(s.get("off") for s in row["shots"])), (False, [False, True], False), ruler)
                self.assertNotIn("臉就是他自己照片上的", self.page())
                if not ruler:
                    self.fall = 0.3
                    with mock.patch.object(exam, "ruler", lambda: "new"):
                        self.go(only=["qwen25"])

    def test_no_fixed_pair(self):
        code, out = self.go(self.pack, only_fixed=True)
        self.assertEqual(code, 2)
        self.assertIn("沒有固定的那一組", out)
        self.go()
        self.assertNotIn("固定對照組", self.page())

    def test_numbers(self):
        shots = [{"like": {"ACT01": 0.6, "ACT02": 0.4}, "round": {"ACT01": 4.0, "ACT02": 2.0}, "back": {"like": {"ACT01": 0.8, "ACT02": 0.6}}}, {"like": {"ACT01": 0.9}, "round": {"ACT01": 0.0}}, {"like": {}}]
        t = exam.tally({"shots": shots})
        self.assertEqual({k: round(v, 3) for k, v in t.items()}, {"face": 0.7, "back": 0.8, "round": 2.0, "weak": 1, "fixed": 1, "n": 3})
        asks = [{"key": "A"}, {"key": "B"}]
        run = {"rows": [{"key": "A", "shots": shots, "per": 10}, {"key": "B", "shots": [{"like": {"ACT01": 0.5}, "round": {"ACT01": 6.0}}], "per": 20}]}
        t = exam.total(run, asks)
        self.assertEqual([round(t[k], 3) for k in ("face", "back", "round", "per")], [0.6, 0.65, 4.0, 15.0], "一題一份，不是張數多的比較重")
        run["rows"][1] = {"key": "B", "bad": "當掉", "shots": []}
        t = exam.total(run, asks)
        self.assertEqual((t["face"], t["back"], t["each"]), (None, None, {"A": t["each"]["A"], "B": None}), "少一題的平均不能拿去跟別人比")

    def test_new_ruler_measures_the_old_ones_again(self):
        """比臉、貼臉的程式改過，以前考的要照新的重量，不重畫。沒改過就不要重來。"""
        self.go(self.pack)
        old = exam.runs(self.top)[0]

        def pic(n):
            with open(os.path.join(self.top, old["at"], n), "rb") as f:
                return f.read()
        drawn = pic("A-2.png")
        with open(os.path.join(self.top, old["at"], "A-2b.png"), "wb") as f:
            f.write(b"old paste")
        with mock.patch.object(exam, "ruler", lambda: "new"):
            self.like, self.asked = {"ACT01": 0.6}, []
            code, out = self.go()
            self.assertEqual(code, 0, out)
            self.assertIn("以前考的照新的重量好了", out)
            a, b = exam.runs(self.top)
            self.assertEqual([r["ruler"] for r in (a, b)], ["new", "new"])
            self.assertEqual([(s["like"]["ACT01"], (s.get("back") or {}).get("like")) for s in a["rows"][0]["shots"]], [(0.8, None), (0.6, {"ACT01": 0.72})])
            self.assertEqual((pic("A-2.png"), pic("A-2b.png")), (drawn, drawn), "機器畫的不動，貼臉那張換成新貼的")
            self.assertEqual(sorted(os.listdir(os.path.join(self.top, a["at"]))), sorted(os.listdir(os.path.join(self.top, b["at"]))), "暫存的都收掉了")
            self.assertEqual([len(e.sheets) for e in self.engines], [3, 0, 3], "重量不會去叫引擎出圖")
            self.assertEqual([r["own"] for r in (a, b)], [{"ACT01": 0.55}] * 2)
            self.assertIn("機器畫的 <b class=\"good\">60 分</b>", self.page(), "不輸本人自己的全身照，就算像")
            self.asked = []
            self.assertNotIn("以前考的", self.go()[1])
            self.assertEqual(len(self.asked), 7, "同一版量過的不用再量：只有這次的三題各兩次，加上本人的全身照")
        with mock.patch.object(exam, "ruler", lambda: "newer"), mock.patch.object(exam.Sitting, "redo", side_effect=RuntimeError("臉比不成")):
            code, out = self.go()
        self.assertEqual(code, 0, "舊的量不成，不能擋著這次要考的")
        self.assertIn("先留著舊的分數", out)
        self.assertEqual([r["ruler"] for r in exam.runs(self.top)], ["new", "new", "new", "newer"])

    def test_window_closed_half_way(self):
        """上次考到一半視窗被關掉，暫存會留著。下次重量那一輪，不能因為它停下來。"""
        self.go(self.pack)
        left = os.path.join(self.top, exam.runs(self.top)[0]["at"], "tmp")
        s = exam.Store(left)
        s.save_library({"people": []}, 0)
        s.db.close()
        with mock.patch.object(exam, "ruler", lambda: "new"):
            code, out = self.go()
        self.assertEqual(code, 0, out)
        self.assertIn("以前考的照新的重量好了", out)
        self.assertFalse(os.path.exists(left))

    def test_new_ruler_keeps_redrawn_heads(self):
        """頭放大重畫過的那張也是機器畫的：重量的時候圖不能動，也不能換成貼照片的，只重新打分數。"""
        self.go(self.pack)
        at = os.path.join(self.top, exam.runs(self.top)[0]["at"])
        name = next(n for n in os.listdir(at) if n.endswith(".json"))
        with open(os.path.join(at, name), encoding="utf-8") as f:
            old = json.load(f)
        old["rows"][0]["shots"][1]["back"]["drawn"] = ["ACT01"]
        with open(os.path.join(at, name), "w", encoding="utf-8") as f:
            json.dump(old, f, ensure_ascii=False)
        Image.new("RGB", (60, 90), "red").save(os.path.join(at, "A-2b.png"))
        self.used = []
        with mock.patch.object(exam, "ruler", lambda: "new"):
            self.assertEqual(self.go()[0], 0)
        self.assertEqual(self.used[:3], [{"ACT01": "face_front"}] * 3, "重量的時候，貼的那張照片一樣不算")
        back = exam.runs(self.top)[0]["rows"][0]["shots"][1]["back"]
        self.assertEqual((back["pic"], back["like"], back["drawn"]), ("A-2b.png", {"ACT01": 0.55}, ["ACT01"]))
        with Image.open(os.path.join(at, "A-2b.png")) as im:
            self.assertEqual(im.convert("RGB").getpixel((5, 5)), (255, 0, 0))
        self.assertFalse([n for n in os.listdir(at) if "again" in n], "暫存的要收掉")

    def test_try_once_more(self):
        self.die = 1
        code, out = self.go(self.pack)
        self.assertEqual((code, self.engines[0].level), (0, 1), out)

    def test_one_bad_question(self):
        self.no = "real room"
        code, out = self.go(self.pack)
        self.assertEqual(code, 1)
        self.assertEqual([bool(r.get("bad")) for r in exam.runs(self.top)[0]["rows"]], [False, True, True])
        self.assertIn("不行", out)
        self.assertIn("假裝退件", self.page())

    def test_second_time_needs_no_folder(self):
        self.assertEqual(self.go()[0], 2)
        self.assertIn("拖到「比靜圖」", self.go()[1])
        old = os.path.join(self.pack, "成績", "20260101-000000-old")
        os.makedirs(old)
        with open(os.path.join(old, exam.SCORE), "w", encoding="utf-8") as f:
            json.dump({"made": 1, "model": "old", "name": "舊的那顆", "count": 1, "rows": []}, f)
        self.assertEqual(self.go(self.pack)[0], 0)
        self.assertEqual(self.go()[0], 0)
        self.assertEqual([r["name"] for r in exam.runs(self.top)], ["舊的那顆", "FLUX.2 klein 4B", "FLUX.2 klein 4B"], "包裡附的舊成績一起收，之前考的都留著")
        self.assertFalse(os.path.exists(os.path.join(self.top, exam.PACK, "成績")))

    def test_drop_the_zip(self):
        """下載回來的壓縮檔直接拖上去就好，不用先解壓縮。"""
        z = shutil.make_archive(os.path.join(self.tmp.name, "題目包"), "zip", os.path.dirname(self.pack), os.path.basename(self.pack))
        self.assertEqual(self.go(z)[0], 0)
        self.assertEqual(len(os.listdir(os.path.join(self.top, exam.PACK, "圖"))), 8)
        with open(z, "wb") as f:
            f.write(b"not a zip")
        code, out = self.go(z)
        self.assertEqual(code, 2)
        self.assertIn("沒有下載完整", out)
        self.assertEqual(self.go()[0], 0, "壞的沒有蓋掉原本那包")

    def test_what_comes_after_exam(self):
        with mock.patch.object(exam, "main", lambda cfg, make, *a, only_fixed, say: (*a, only_fixed, say)):
            for more, want in (([], ("", 4, [], False, "")), (["2"], ("", 2, [], False, "")), (["4", "--only", "klein4,qwen21", "C:\\題目 包.zip"], ("C:\\題目 包.zip", 4, ["klein4", "qwen21"], False, "")),
                               (["C:\\包"], ("C:\\包", 4, [], False, "")), (["1", "--fixed", "--say", "全身照先推身材"], ("", 1, [], True, "全身照先推身材")), (["--say", "3", "--fixed", "1"], ("", 1, [], True, "3"))):
                self.assertEqual(exam.start(None, None, more), want)

    def test_says_what_is_wrong(self):
        os.remove(os.path.join(self.pack, "圖", "W01_pic.png"))
        code, out = self.go(self.pack)
        self.assertEqual(code, 2)
        self.assertIn("W01_pic", out)
        self.assertIn("不是題目包", self.go(self.tmp.name)[1])
        self.assertFalse(os.path.isdir(os.path.join(self.top, exam.PACK)), "壞的那包不要收進來")

    def test_untranslated_is_flagged(self):
        self.say["library"]["words"].pop("藍套裝")
        self.write(self.pack)
        with mock.patch.object(Writer, "english", lambda me, t: t):
            code, out = self.go(self.pack)
        self.assertEqual(code, 0)
        self.assertIn("有句子沒翻成英文，這題不準", out)

    def test_nothing_to_test(self):
        for f in os.listdir(self.cfg.path("models", "diffusion_models")):
            os.remove(self.cfg.path("models", "diffusion_models", f))
        self.assertIn("沒有抓齊的靜圖模型可以考", self.go(self.pack)[1])
        fakes.stock(self.cfg)
        self.assertIn("沒有抓齊的靜圖模型可以考", self.go(only=["qwen21"])[1])
        os.remove(self.cfg.path("models", "check", heads.MODELS[2]))
        self.assertIn("沒有它打不了分數", self.go(self.pack)[1])
        self.assertIn("工具還沒裝齊（認臉的小工具）", self.go(self.pack, cv=False)[1])


if __name__ == "__main__":
    unittest.main()

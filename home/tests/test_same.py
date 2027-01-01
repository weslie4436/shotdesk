# -*- coding: utf-8 -*-
"""網頁（JavaScript）和主機（Python）各有一套算法，這裡隨機出題，兩邊答案要一樣。"""
import functools
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import core  # noqa: E402

JS = """
global.window = global;
require(%r); require(%r);
const q = JSON.parse(require("fs").readFileSync(0, "utf8"));
const mark = (film, takes) => takes.map((t) => { const s = film.scenes[0], i = s.cuts.findIndex((c) => c.id === t.cut); return { ...t, fp: t.fp === "now" ? SD.print(film, s, i) : t.fp }; });
console.log(JSON.stringify(q.map(({film, takes, tune}) => { SD.tune = tune; const ts = mark(film, takes); return { cuts: film.scenes.map((s) => s.cuts.map((c, i) => ({
  fp: SD.print(film, s, i), missing: SD.missing(s, i, ts), frames: SD.frames(c.out - c.in), keep: SD.keepFrames(c), state: SD.cutState(film, s, i, ts).key, tail: SD.tailId({ id: "T", frames: 100, tail: "end" }, c)
}))), tonight: SD.tonight(film, ts, []).map((x) => [x.scene, x.cut, x.lap, x.frames]) }; })));
""" % (os.path.join(core.ROOT, "app", "rules.js"), os.path.join(core.ROOT, "app", "core.js"))


def film(rng):
    pick = rng.choice
    t, cuts, lines = 0.0, [], []
    for i in range(rng.randint(1, 6)):
        d = pick([3, 3.5, 4.2, 4.98, 5, 5.17, 6.04, rng.random() * 9 + 1])
        cuts.append({"id": "C%03d" % ((i + 1) * 10), "in": round(t, 2), "out": round(t + d, 2), "act": pick(["", " ", "她抬頭看鏡頭。", "喝水 ☕"]),
                     "cam": pick(["A", "B", ""]), "move": pick(["still", "hand"]), "who": rng.sample(["ACT01", "ACT02"], rng.randint(0, 2)),
                     "link": pick(["none", "still", "take", "motion"]), "first": pick([None, "F001_SC01_C010_S01"]), "last": pick([None, "F001_SC01_C010_U0a9z"]),
                     "refs": pick([{}, {"face": "ACT01_face_front", "plate": None}]), "route": pick(["fl", "ref", "both"]), "lock": pick([True, False]), "note": pick(["", "不要笑"]), "on": pick([True, True, True, False]), **pick([{}, {}, {"takes": 1}, {"takes": 5}]), "auto": pick([False, True]), "all": pick([False, False, True]), "hear": pick([False, True]),
                     "block": pick([None, {}, {"first": [{"who": "ACT01", "mark": "seat", "pose": "sit_read"}], "last": [{"who": "ACT01", "mark": "deskL", "pose": "stand", "top": "shirt"}]},
                                    {"first": [{"who": "ACT02", "pose": "sit", "turn": "back", "x": 0.4, "y": 0.9, "m": 0.4}]},
                                    {"last": [{"who": "ACT01", "mark": "seat", "pose": "sit"}, {"who": "ACT02", "mark": "seat", "pose": "stand", "way": pick([0, 4, 184])}]}])})
        t += d
    for i in range(rng.randint(0, 5)):
        lines.append({"id": "L%03d" % ((i + 1) * 10), "kind": pick(["say", "breath"]), "who": pick(["ACT01", ""]), "text": pick(["稿子反了。", "……等一下喔"]),
                      "how": "chat", "face": "cam", "at": round(rng.random() * t, 2), "dur": round(rng.random() * 4 + 0.5, 2), "audio": pick([None, "F001_SC01_L010_V01"]), **pick([{}, {}, {"lead": "嘆氣"}]), **pick([{}, {}, {"mood": "快哭出來，越講越小聲"}]), **pick([{}, {}, {"to": "ACT02"}, {"to": "助理"}])})
    f = {"id": "F001", "ratio": "9:16", "look": pick([{}, {"note": "手機夜拍"}]), "scenes": [{"id": "SC01", "place": pick([None, "SET01", "SET02"]), "light": pick(["", "L1", "L3"]), "lines": lines, "cuts": cuts, **pick([{}, {}, {"wear": {}}, {"wear": {"ACT01": "W46"}}, {"wear": {"ACT01": "W46", "ACT02": "W07"}}, {"wear": {"ACT02": None, "ACT09": "W01"}}])}]}
    takes = [{"id": "x%d" % i, "scene": "SC01", "cut": pick(cuts)["id"], "n": i, "verdict": pick([None, "pass", "fail", "fail"]), "state": pick(["done", "done", "done", "error"]), "fp": pick(["now", "now", "old"])} for i in range(rng.randint(0, 8))]
    return {"film": f, "takes": takes, "tune": pick([core.TUNE, core.TUNE, {**core.TUNE, "takes": 4, "tries": 4}, {**core.TUNE, "takes": 1, "tries": 1}, {**core.TUNE, "takes": 3, "tries": 6}])}


@unittest.skipUnless(shutil.which("node"), "這台電腦沒有 Node，網頁那一半在雲端已經比過")
class Same(unittest.TestCase):
    def test_what_people_are_called(self):
        """劇本裡叫人的寫法（F001、f1、別名），兩邊認出來的要是同一個人、換成同一個名字。"""
        import writer
        cast = [{"id": "ACT01", "name": "F001", "alias": "早班主播"}, {"id": "ACT02", "name": "F012", "alias": "短髮(圓框)"}, {"id": "ACT26", "name": "M004", "alias": "值班店長"}, {"id": "ACT31", "name": "M009", "alias": "院長"},
                {"id": "ACT40", "name": "林主播", "alias": "主播"}, {"id": "ACT41", "name": "小安", "alias": ""}, {"id": "ACT42", "name": "老王"}]
        names = ["F001", "f1", "F01", "Ｆ００１", "ｆ １", "F 12", "f012", "F0012", "F000", "F0010", "F1001", "M4", "m9", "M001", "主播", "早班主播", "林主播", "值班店長", "店長", "院長", "短髮(圓框)", "小安", "安", "老王", "路人", "", "ACT26", "F001 主播"]
        texts = ["f1 從門口走進來，Ｆ１２ 跟在後面。", "電視在播 F1，F1盯著看", "F1 賽車、M1 筆電、M4的手", "值班店長走進院長室，院長抬頭，院長的位子空著", "AF001 和 F0012 和 F001", "主播看早班主播", "短髮(圓框)坐著", "小安看 f1", "", "播F1", "F001M004"]
        rows = ["f1（小聲）：你有看 F1 嗎？", "值班店長：院長找你", "△ 院長：看 f1", "鏡頭：F，f1 偏左邊", "場景：f1 的家", "F1 遲到：m4 很生氣", "f1在滑手機，m4衝進來", "路人（畫面外）：F1！", "（停 1 秒）"]
        js = """global.window = global; require(%r); require(%r); const [cast, names, texts, rows] = JSON.parse(require("fs").readFileSync(0, "utf8"));
const ids = (n) => { const x = SD.parseScript(n + "：好", cast).find((r) => r.type === "line"); return x ? x.who : ""; };
console.log(JSON.stringify([names.map(SD.codeOf), names.map((n) => (n ? ids(n) : "")), texts.map((t) => (t ? SD.parseScript("△ " + t, cast)[0].text : "")), SD.callNames(rows.join("\\n"), cast)]));""" % (os.path.join(core.ROOT, "app", "rules.js"), os.path.join(core.ROOT, "app", "core.js"))
        out = subprocess.run(["node", "-e", js], input=json.dumps([cast, names, texts, rows]), capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(out.returncode, 0, out.stderr)
        codes, ids, acts, script = json.loads(out.stdout)
        self.assertEqual(codes, [core.code_of(n) for n in names])
        self.assertEqual(ids, [(core.who_is(n, cast) or {}).get("id", "") for n in names])
        self.assertEqual(acts, [core.called(t, cast).replace(" ", "") for t in texts])          # 網頁讀動作的時候，名字前後的空格一起收掉
        self.assertEqual(script, writer.named("\n".join(rows), cast))
        self.assertEqual(dict(zip(names, ids)), {**dict.fromkeys(["F001", "f1", "F01", "Ｆ００１", "ｆ １", "早班主播", "F001 主播"], "ACT01"), **dict.fromkeys(["F 12", "f012", "F0012", "短髮(圓框)"], "ACT02"), **dict.fromkeys(["M4", "值班店長", "店長", "ACT26"], "ACT26"), **dict.fromkeys(["m9", "院長"], "ACT31"),
                                                 **dict.fromkeys(["主播", "林主播"], "ACT40"), **dict.fromkeys(["小安", "安"], "ACT41"), "老王": "ACT42", **dict.fromkeys(["F000", "F0010", "F1001", "M001", "路人", ""], "")})
        self.assertEqual(acts[:7], ["F001從門口走進來，F012跟在後面。", "電視在播F1，F001盯著看", "F1賽車、M1筆電、M004的手", "M004走進院長室，M009抬頭，院長的位子空著", "AF001和F012和F001", "主播看F001", "F012坐著"])
        self.assertIn("F001 遲到：m4 很生氣", script, "冒號前面不只是名字的，一個字都不能掉")
        self.assertEqual(script.split("\n")[:4], ["F001（小聲）：你有看 F1 嗎？", "M004：院長找你", "△ M009：看 F001", "鏡頭：F，F001 偏左邊"])

    def test_web_and_home_agree(self):
        rng = random.Random(7)
        qs = [film(rng) for _ in range(300)]
        out = subprocess.run(["node", "-e", JS], input=json.dumps(qs), capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(out.returncode, 0, out.stderr)
        for q, web in zip(qs, json.loads(out.stdout)):
            sc = q["film"]["scenes"][0]
            for t in q["takes"]:                      # "now" 表示這支 take 用的就是現在的設定
                i = next(k for k, c in enumerate(sc["cuts"]) if c["id"] == t["cut"])
                t["fp"] = core.fingerprint(q["film"], sc, i) if t["fp"] == "now" else t["fp"]
            home = [{"fp": core.fingerprint(q["film"], sc, i), "missing": core.missing(sc, i, q["takes"]),
                     "frames": core.frames(c["out"] - c["in"]), "keep": core.keep_frames(c), "state": core.state(q["film"], sc, i, q["takes"], q["tune"]), "tail": core.tail_id({"id": "T", "frames": 100, "tail": "end"}, c)} for i, c in enumerate(sc["cuts"])]
            self.assertEqual(home, web["cuts"][0])
            self.assertEqual([[x["scene"], x["cut"], x["lap"], x["frames"]] for x in core.tonight(q["film"], q["takes"], q["tune"])], web["tonight"])

    def test_a_new_suit_is_a_new_round_only_when_it_is_written(self):
        """這場換一套衣服：看參考圖拍的 cut，衣服寫在提示詞裡，就是新的一輪；首尾幀拍法看的是圖，圖沒換就不算。沒挑過衣服的舊片，指紋不能變。"""
        for route in ("fl", "ref", "both"):
            c = {"id": "C010", "in": 0, "out": 4, "act": "", "cam": "A", "move": "still", "who": ["ACT01"], "link": "none", "first": None, "last": None, "refs": {}, "route": route, "note": "", "block": None}
            sc = {"id": "SC01", "place": "SET01", "light": "L1", "lines": [], "cuts": [c]}
            f = {"id": "F001", "ratio": "9:16", "look": {}, "scenes": [sc]}
            was = core.fingerprint(f, sc, 0)
            sc["wear"] = {}
            self.assertEqual(core.fingerprint(f, sc, 0), was)
            sc["wear"] = {"ACT02": "W46"}
            self.assertEqual(core.fingerprint(f, sc, 0), was, "換的是不在這個 cut 的人")
            sc["wear"] = {"ACT01": "W46"}
            self.assertEqual(core.fingerprint(f, sc, 0) == was, route == "fl")

    def test_talking_to_someone_else_is_a_new_round(self):
        """改成對別人講，頭要轉到別邊，拍好的就算舊的。沒寫對誰的舊片，指紋不能變。"""
        c = {"id": "C010", "in": 0, "out": 4, "act": "", "cam": "A", "move": "still", "who": ["ACT01"], "link": "none", "first": None, "last": None, "refs": {}, "route": "fl", "note": "", "block": None}
        l = {"id": "L010", "kind": "say", "who": "ACT01", "text": "你先走。", "how": "chat", "face": "mate", "at": 0.5, "dur": 2, "audio": None}
        sc = {"id": "SC01", "place": "SET01", "light": "L1", "lines": [l], "cuts": [c]}
        f, got = {"id": "F001", "ratio": "9:16", "look": {}, "scenes": [sc]}, []
        for more in ({}, {"to": ""}, {"to": "ACT02"}, {"to": "ACT03"}):
            sc["lines"] = [{**l, **more}]
            got.append(core.fingerprint(f, sc, 0))
        self.assertEqual((got[0] == got[1], len(set(got))), (True, 3))

    def test_what_counts_as_doing_something(self):
        """括號裡的字，網頁當成動作的，主機也要當成動作，不然副導整理語氣的時候會把動作一起刪掉。"""
        said = """後退 緊張地後退 點點頭 搖頭 低頭 低著頭 低下頭 走進畫面 轉身離開 站在門口 站起來 坐下 坐直 站得住腳 拍桌 拍馬屁 把門關上 把手機遞給小安 慢慢站起來 一邊滑手機 開門 開心 關心 關燈 換了個語氣 壓低聲音 聲音發抖
            打哈欠 憋笑 冷笑 笑著說 嘆氣 看手錶 看了一眼時間 看著她 看開了 看起來很累 跟著小安 跟著唸 倒水 倒過來說 過來 過去的事 借筆 借過 放空 放下杯子 放慢語速 抓狂 抓頭 吃驚 吃便當 脫口而出 脫外套 眼神閃爍 比OK 比ya 比讚 面向窗外 面無表情 生氣 小聲 對小安說
            掛電話 接話 接不下去 接起電話 撐著 撐傘 撐不住 端莊 端著咖啡 端架子 一動也不動 沒有動怒 不動聲色 歪頭 掉眼淚 汗如雨下 路過 經過 順口 脫稿 收斂 收拾桌子 指責 指著稿子 推眼鏡 推託""".split() + ["", "，"]
        js = "global.window = global; for (const f of ['rules', 'core']) require(process.argv[1] + '/app/' + f + '.js'); console.log(JSON.stringify(JSON.parse(process.argv[2]).map(SD.deed)));"
        out = subprocess.run(["node", "-e", js, core.ROOT, json.dumps(said)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(dict(zip(said, json.loads(out.stdout))), {x: core.deed(x) for x in said})
        self.assertEqual([x for x in ("後退", "點點頭", "開門", "把門關上", "一動也不動") if not core.deed(x)] + [x for x in ("開心", "小聲", "冷笑", "低頭", "換了個語氣", "放空", "跟著唸") if core.deed(x)], [])

    def test_clothes_written_in_the_features(self):
        """特徵裡哪幾句是衣服，網頁講的和主機拿掉的要一樣。"""
        said = ["圓臉；左臉頰小痣；深藍西裝", "黑色頭套只露眼睛；灰西裝", "30歲整不可拍老、不可圓臉；紅裙不可過長；珍珠項鍊不可移除", "黑緞帶蝴蝶結", "深綠polo", "A round face; a navy suit. Black glasses, a polo shirt", "hair tied back", "", "圓臉"]
        js = "global.window = global; for (const f of ['rules', 'core']) require(process.argv[1] + '/app/' + f + '.js'); console.log(JSON.stringify(JSON.parse(process.argv[2]).map(SD.garb)));"
        out = subprocess.run(["node", "-e", js, core.ROOT, json.dumps(said)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(out.returncode, 0, out.stderr)
        home = [core.garb(x) for x in said]
        self.assertEqual(json.loads(out.stdout), home)
        self.assertEqual(home, [["深藍西裝"], ["灰西裝"], ["紅裙不可過長"], [], ["深綠polo"], ["a navy suit", "a polo shirt"], [], [], []])

    def test_sigh_is_told_to_the_picture_too(self):
        """嘆氣跟台詞連著：畫面的指令要寫到嘆氣，而且台詞開口的時間要往後讓。"""
        import graph
        import prompt
        sc = {"id": "SC01", "place": None, "lines": [{"id": "L010", "kind": "say", "who": "ACT01", "text": "好，等我五分鐘。", "how": "tired", "face": "cam", "at": 0.5, "dur": 3.0}],
              "cuts": [{"id": "C010", "in": 0, "out": 5, "act": "", "cam": "A", "move": "still", "who": ["ACT01"], "link": "none", "first": None, "last": None, "refs": {}, "route": "fl", "lock": True, "note": "", "block": None}]}
        lib = {"people": [{"id": "ACT01", "name": "女主播", "sex": "F", "age": 30, "height": 163}], "places": []}
        said = lambda: prompt.Script({"id": "F001", "ratio": "9:16", "look": {}, "scenes": [sc]}, sc, 0, lib, graph.clip(sc, 0), say=lambda t: t).text()
        without = said()
        sc["lines"][0]["lead"] = "嘆氣"
        self.assertNotIn("sigh", without)
        self.assertIn("lets out a long sigh, then starts speaking", said())

    def test_body_sizes(self):
        """給模型看的照片推多寬（home/body.py），跟分鏡桌的灰模（PV.body）是同一套尺寸。"""
        import body
        rng = random.Random(11)
        q = [{"sex": rng.choice("FM"), "height": rng.randint(150, 192), "build": {k: round(rng.uniform(-2.4, 2.4), 1) for k in ("shoulder", "frame", "waist", "hip", "legs", "bust", "bust_shape", "stoop") if rng.random() < .8}} for _ in range(200)] + [{}, {"sex": "M"}]
        js = """global.window = global; for (const f of ["app/rules.js", "specs/studio.js", "app/previz.js"]) require(process.argv[1] + "/" + f);
console.log(JSON.stringify(JSON.parse(require("fs").readFileSync(0, "utf8")).map((p) => SD.PV.body(p))));"""
        out = subprocess.run(["node", "-e", js, core.ROOT], input=json.dumps(q), capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(out.returncode, 0, out.stderr)
        for p, web in zip(q, json.loads(out.stdout)):
            for k, v in body.shape(p).items():
                self.assertAlmostEqual(v * (1 if k == "perk" else web["H"]), web[k], places=9, msg="%s %s" % (k, p))

    def test_every_hairstyle_is_known_everywhere(self):
        """選角頁選得到的每一種髮型：句子講得出來、匯入的表認得、灰模畫得出來，而且每一種看起來都不一樣。"""
        import seeds
        js = """global.window = global; for (const f of ["app/rules.js", "specs/studio.js", "app/previz.js"]) require(process.argv[1] + "/" + f);
const o = {}; for (const hair of Object.keys(SD_RULES.hair)) o[hair] = [180, 270].map((yaw) => require("crypto").createHash("md5").update(SD.PV.lineup([{ height: 160, sex: "F", hair, build: {} }], 120, 240, { yaw }).data).digest("hex")); console.log(JSON.stringify(o));"""
        out = subprocess.run(["node", "-e", js, core.ROOT], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(out.returncode, 0, out.stderr)
        drawn = json.loads(out.stdout)
        self.assertEqual(len({x[1] for x in drawn.values()}), len(drawn), "側面看，有兩種髮型畫成一樣的")
        with open(os.path.join(core.ROOT, "app", "boards", "people.js"), encoding="utf-8") as f:
            picks = re.search(r'SD\.field\("頭髮", SD\.pickOne\(p\.hair, \[(.*?)\]\.map', f.read())
        self.assertEqual(sorted(re.findall(r'\["(\w+)", "[^"]+"\]', picks[1])), sorted(drawn))
        self.assertEqual(sorted(seeds.HAIR.values()), sorted(drawn))
        for text, key in (("深棕色長髮編成一條麻花辮、垂在右邊肩膀前面", "braid"), ("兩條麻花辮", "tails"), ("雙馬尾、齊瀏海", "tails"), ("低馬尾", "tail"), ("黑長直髮", "long")):
            self.assertEqual(seeds.looks(text), (key, True), text)

    def test_every_pose_and_place_can_be_described(self):
        """網頁上選得到的站位和姿勢，主機都要講得出英文；更衣室裡不能講成主播桌。"""
        js = """global.window = global; for (const f of ["app/rules.js", "specs/studio.js", "app/previz.js"]) require(process.argv[1] + "/" + f);
const S = SD_STUDIO; console.log(JSON.stringify({ marks: S.marks.map((m) => [m.id, m.room || "", SD.PV.posesAt(m).map((p) => p.key)]), any: SD.PV.ANY, cams: S.cams.map((c) => [c.id, SD.PV.marksOf(S, c.id).map((m) => m.id)]) }));"""
        out = subprocess.run(["node", "-e", js, core.ROOT], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(out.returncode, 0, out.stderr)
        import prompt
        web = json.loads(out.stdout)
        for mark, room, poses in web["marks"]:
            self.assertTrue(poses, mark)
            for pose in poses:
                say = prompt.stance({"who": "ACT01", "mark": mark, "pose": pose})
                self.assertTrue(say and say.isascii(), (mark, pose, say))
                self.assertFalse(room and ("at the desk" in say or "facing the camera" in say), (mark, pose, say))
        self.assertTrue(all(prompt.stance({"pose": p}) for p in web["any"]))
        rooms = {m: room for m, room, _ in web["marks"]}
        for cam, marks in web["cams"]:
            self.assertEqual({rooms[m] for m in marks}, {prompt.CAMS[cam].get("room", "")}, cam)
            self.assertEqual(bool(prompt.open_desk({"cam": cam}, False)), bool(prompt.CAMS[cam].get("legs")), cam)
        self.assertEqual(prompt.open_desk({"cam": "A"}, True), "")

    PAGE = """const fs = require("fs"), vm = require("vm"), no = () => {}, w = { addEventListener: no, matchMedia: () => ({ addEventListener: no }), location: { hash: "", href: "http://x/" }, navigator: {}, localStorage: { getItem: () => null, setItem: no },
  document: { addEventListener: no, createElement: () => ({ getContext: () => null, style: {} }), documentElement: { style: {}, dataset: {} }, querySelector: () => null }, setInterval: no, setTimeout, clearTimeout, console, URL, Blob };
w.window = w.self = w; vm.createContext(w); for (const f of ["specs/studio.js", "specs/sets.js", "app/rules.js", "app/core.js", "app/previz.js", "app/sets.js", "app/dom.js", "app/data.js"]) vm.runInContext(fs.readFileSync(process.argv[1] + "/" + f, "utf8"), w, { filename: f });
"""

    def page(self, js):
        out = subprocess.run(["node", "-e", self.PAGE + js, core.ROOT], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def test_other_places(self):
        """學校、銀行、辦公室：空景的名字兩邊一樣；選得到的姿勢主機都講得出來；不會把主播桌、副位的椅子、更衣室講進去。"""
        web = self.page("""const out = {}; for (const s of w.SD.ST.all()) { const pl = { id: s.id, studio: s.id }, K = w.SD.kit(pl), who = (l) => l.map((x) => ({ who: x, pose: "sit_read" }));
  out[s.id] = { list: w.SD.plateList(pl), keys: [s.id + "_A_L1.960.jpg", "A_L2.png", "SET01_A_L1.jpg", "Z_L1.jpg"].map((n) => w.SD.plateKey(n, pl)), name: w.SD.plateName("A_L1", pl),
    cams: s.cams.map((c) => ({ id: c.id, marks: K.marks(c.id).map((m) => [m.id, K.poses(m).map((p) => p.key)]), three: w.SD.fitPeople(c.id, who(["ACT01", "ACT02", "ACT03"]), pl), one: (c.show || []).map((q) => [q[1], q[2]]) })) }; }
console.log(JSON.stringify(out));""")
        import prompt
        import seeds
        self.assertEqual(set(web), set(core.sets()))
        for sid, s in web.items():
            self.assertEqual((s["list"], s["keys"]), (seeds.plate_list(sid), ["A_L1", "A_L2", "", ""]))
            self.assertIn("，", s["name"])
            for c in s["cams"]:
                self.assertTrue(c["marks"], (sid, c["id"]))
                for mark, poses in c["marks"]:
                    for pose in poses:
                        say = prompt.stance({"who": "ACT01", "mark": mark, "pose": pose}, False)
                        self.assertTrue(say and say.isascii() and "make-up" not in say and "script" not in say, (sid, mark, pose, say))
                have, stood = dict(c["marks"]), c["three"]
                self.assertTrue(all(p["pose"] in have[p["mark"]] for p in stood), (sid, c["id"], stood))
                self.assertEqual(stood[0]["mark"], c["one"][0][0], (sid, c["id"]))
                self.assertEqual(len({p["mark"] for p in stood}), 3, (sid, c["id"], stood))                      # 沒指定的人不會站同一個地方
        clip = {"head": 0, "keep": 96, "length": 124, "hold": False}

        def told(place, lib=()):
            sc = {"id": "SC01", "place": place, "lines": [], "cuts": [{"id": "C010", "in": 0, "out": 4, "act": "", "cam": "A", "who": ["ACT01", "ACT02"], "route": "ref", "refs": {}, "lock": True,
                  "block": {"first": [{"who": "ACT01", "mark": "seat", "pose": "sit"}, {"who": "ACT02", "mark": "seat2", "pose": "sit"}]}}]}
            people = [{"id": "ACT01", "name": "甲", "sex": "F", "height": 163}, {"id": "ACT02", "name": "乙", "sex": "M", "height": 185}]
            s = prompt.Script({"id": "F001", "ratio": "9:16", "look": {}, "scenes": [sc]}, sc, 0, {"people": people, "places": list(lib)}, clip, say=lambda t: t)
            return s.posed("first", s.who, ["ACT01", "ACT02"]), s.places(), s.spare("first")
        self.assertIn("anchor desk", told("SET01")[1])
        self.assertIn("grey chair", told("SET01")[2])
        for sid in web:
            for lib in ((), ({"id": sid, "studio": sid, "img": {}},)):                                               # 手機還沒存過選角資料的時候，清單裡沒有這個場景也要認得
                pose, said, chair = told(sid, lib)
                self.assertEqual((len(pose), [x for x in (*pose, said, chair) if "open metal frame" in x or "make-up" in x or "script" in x or "grey chair" in x]), (2, []), sid)
                self.assertIn("The room: ", said)

    def test_places_on_the_list(self):
        """選角資料裡沒存過場景、只存過其中幾個的時候，兩邊補出來的清單要一樣。主機少一個，那個場景的戲就會被當成在攝影棚。"""
        libs = [{}, {"places": []}, {"places": [{"id": "SET21", "name": "小型銀行", "studio": "SET21", "note": "", "img": {"A_L1": "x"}}]},
                {"places": [{"id": "SET02", "name": "我的房間", "cams": [{"id": "P1", "name": "窗邊", "pic": "x"}]}, {"id": "SET01", "name": "棚", "studio": "SET01", "note": "", "img": {}}]}]
        web = self.page("w.SD.app.film = { id: 'F001' }; console.log(JSON.stringify(%s.map((d) => { w.SD.adopt({ id: 'library', rev: 1, doc: d }); return w.SD.app.lib.places; })));" % json.dumps(libs))
        self.assertEqual([core.with_places(d)["places"] for d in libs], web)
        self.assertEqual({p["id"] for p in web[0]}, {"SET01", *core.sets()})

    def test_where_everyone_is(self):
        """站位圖沒帶資料的時候，主機照尺寸表自己算誰在畫面哪裡、臉朝哪邊，要跟網頁在圖上量的差不多；轉頭的姿勢兩邊也要一樣，不然左右會講反。"""
        web = self.page("""const out = []; let n = 0;
for (const S of [w.SD_STUDIO, ...w.SD.ST.all()]) { const K = w.SD.kit({ id: S.id, studio: S.id }); for (const c of S.cams) for (const m of K.marks(c.id)) { const l = K.poses(m).map((p) => p.key).filter((k) => k !== "lean_in"), pose = l[n % l.length], tall = [158, 170, 185][n++ % 3]; if (!K.sees(c.id, m.id)) continue;
  const s = K.scene([{ who: { height: tall, sex: "F", hair: "long", build: {}, tone: 0.4 }, mark: m.id, pose }], c, "L1").spots[0], q = w.SD.PV.project(c, 480, 864, s.head);
  out.push([S.id, c.id, m.id, pose, tall, q.x / 480, q.y / 864, q.z, w.SD.PV.toward(c, s.chest, s.yaw), w.SD.PV.toward(c, s.head, s.look), !!m.sit && !/^sit/.test(pose), Math.abs(K.pose(pose).lean || 0)]); } }
const turn = {}; for (const l of [w.SD.PV.POSE, w.SD.ST.POSE]) for (const [k, p] of Object.entries(l)) if ((p.hy || 0) + (p.twist || 0)) turn[k] = p.hy + p.twist;
console.log(JSON.stringify({ out, turn }));""")
        import prompt
        self.assertEqual(web["turn"], prompt.HEAD, "哪些姿勢會轉頭、轉幾度")
        near, off, gap = 0, [], lambda a, b: abs((a - b + 180) % 360 - 180)
        for sid, cam, mark, pose, tall, x, y, far, body, look, up, lean in web["out"]:
            sc = {"id": "SC01", "place": sid, "lines": [], "cuts": [{"id": "C010", "in": 0, "out": 4, "cam": cam, "who": ["ACT01"], "block": {"first": [{"who": "ACT01", "mark": mark, "pose": pose}]}}]}
            r = prompt.Script({"id": "F001", "ratio": "9:16", "scenes": [sc]}, sc, 0, {"people": [{"id": "ACT01", "height": tall}], "places": []}, {"head": 0, "keep": 96, "length": 124, "hold": False}).view("first")["ACT01"]
            if up and not (0 <= x <= 1 and 0 <= y <= 1) and "x" not in r:                                         # 在位子上站起來：拍坐著的人的機位，頭會跑出畫面
                continue
            self.assertEqual("x" in r, True, (sid, cam, mark, pose))
            if far < 1.5 or not (0 <= x <= 1 and 0 <= y <= 1):                                                    # 太近的、頭在畫面外的，差一點點角度就差很多
                continue
            near += 1
            # 身體彎超過 12 度的，頭離腳站的地方遠，主機不算彎腰，所以放寬一點
            if abs(r["x"] - x) > (0.25 if lean > 12 else 0.15) or abs(r["y"] - y) > 0.16 or gap(r["body"], body) > 9 or gap(r["look"], look) > 9 or abs(r["far"] - far) > 0.45:
                off.append((sid, cam, mark, pose, tall, r, (round(x, 2), round(y, 2), round(far, 2), body, look)))
        self.assertGreater(near, 150)
        self.assertEqual(off, [])

    def test_screens(self):
        """電視、招牌、公告：每個場景、每個機位、每種燈光、直式橫式，拍得到哪幾塊、四個角在哪、螢幕開著還是關著，網頁給你看的和主機貼的要是同一個地方。"""
        web = self.page("""vm.runInContext(fs.readFileSync(process.argv[1] + "/app/signs.js", "utf8"), w); const out = {};
for (const S of [w.SD_STUDIO, ...w.SD.ST.all()]) for (const c of S.cams) for (const r of ["9:16", "16:9"]) for (const l of ["L1", "L2", "L3"]) out[[S.id, c.id, r, l].join(" ")] = w.SD.SG.seen(S, c.id, r, l);
console.log(JSON.stringify(out));""")
        import signs
        n = 0
        for k, theirs in web.items():
            sid, cam, ratio, light = k.split()
            mine = signs.seen(core.set_of(sid), cam, ratio, light)
            what = lambda l: [[b[x] for x in ("key", "screen", "lit", "art", "tone")] for b in l]
            self.assertEqual(what(mine), what(theirs), k)
            for a, b in zip(mine, theirs):
                n += 1
                self.assertLess(max([abs(x - y) for p, q in zip(a["quad"], b["quad"]) for x, y in zip(p, q)] + [abs(a["ratio"] - b["ratio"])]), 1e-6, (k, a["key"]))
        self.assertGreater(n, 300)
        self.assertEqual({k.split()[0] for k in web}, {"SET01", *core.sets()})
        see = lambda k: {b["key"]: b["lit"] for b in web[k]}
        self.assertIn("叫號螢幕", see("SET41 E 9:16 L1"))
        self.assertNotIn("叫號螢幕", see("SET41 B 9:16 L1"), "從櫃檯後面看到的是螢幕的背面")
        self.assertIn("櫃檯上方的吊牌", see("SET41 B 9:16 L1"), "吊牌兩面都是亮的")
        self.assertFalse({"叫號螢幕", "櫃檯上方的吊牌"} & set(see("SET41 E 9:16 L3")), "打烊了，鐵捲門擋在前面")
        self.assertIn("門口招牌", see("SET41 E 9:16 L3"))
        self.assertTrue(any("對面" in x for x in see("SET21 B 9:16 L1")) and not any("對面" in x for x in see("SET21 B 9:16 L2")), "銀行關門以後看不到對街")
        self.assertEqual([see("%s 9:16 %s" % (c, l))[x] for c, x in (("SET01 B", "背景螢幕"), ("SET61 F", "牆上電視")) for l in ("L1", "L2", "L3")], [True, True, False] * 2)
        self.assertEqual({len(signs.clear(core.set_of("SET61"), "F", "牆上電視")), sum(map(sum, signs.clear(core.set_of("SET61"), "F", "牆上電視"))) / 12}, {8, 8.0}, "前面沒有東西擋著")

    def test_what_is_on_the_screen(self):
        """這一場上面寫什麼：自己設的、沿用前面同一個地方的、寫明不要的，兩邊要一樣。"""
        import signs
        rng, films = random.Random(3), []
        for _ in range(120):
            films.append({"id": "F001", "scenes": [{"id": "SC%02d" % i, "place": rng.choice(["SET01", "SET01", "SET31"]), **rng.choice([{}, {"signs": {}}, {"signs": {k: rng.choice([{"pic": "P%d" % rng.randint(1, 9), "text": "字"}, {"pic": ""}]) for k in rng.sample(["電視", "公告"], rng.randint(1, 2))}}])} for i in range(rng.randint(1, 6))]})
        web = self.page("""vm.runInContext(fs.readFileSync(process.argv[1] + "/app/signs.js", "utf8"), w); const films = %s;
console.log(JSON.stringify(films.map((f) => f.scenes.map((s) => ["電視", "公告"].map((k) => (w.SD.SG.of(f, s, k) || {}).pic || "")))));""" % json.dumps(films))
        self.assertEqual(web, [[[(signs.of(f, s, k) or {}).get("pic", "") for k in ("電視", "公告")] for s in f["scenes"]] for f in films])

    def test_which_version(self):
        """修過的還是原本的：片子裡用哪個檔、下一個 cut 接哪一格、看哪一份檢查結果，兩邊要一樣。"""
        rng, qs = random.Random(5), []
        for _ in range(300):
            own = rng.choice(["", "T_fix01"])
            qs.append([{"id": "T", "frames": rng.choice([100, 124]), "tail": "T_tail", "qa": [{"key": "a"}], **rng.choice([{}, {"fix": None}, {"fix": {"id": "", "own": ""}}, {"fix": {"id": rng.choice(["T_fix01", "T_fix02"]), "own": own, **({"qa": [{"key": "b"}]} if own else {})}}])},
                       {"in": 1.0, "out": rng.choice([3.0, 4.5, 5.1667, 6.2, 9.0]), **rng.choice([{}, {"raw": []}, {"raw": ["T"]}, {"raw": ["X"]}])}])
        web = self.page("""console.log(JSON.stringify(%s.map(([t, c]) => [w.SD.mended(t, c), w.SD.clipId(t, c), w.SD.tailId(t, c), w.SD.qaOf(t, c)])));""" % json.dumps(qs))
        self.assertEqual(web, [[core.mended(t, c), core.clip_id(t, c), core.tail_id(t, c), core.qa_of(t, c)] for t, c in qs])
        self.assertEqual({w[2] for w in web} & {"T_tail", "T_fix01_tail"}, {"T_tail", "T_fix01_tail"})
        self.assertFalse(any("fix02" in w[2] for w in web), "只貼字的那份不能拿來接")

    def test_which_plate(self):
        """拍的時候用的是哪一張空景：兩邊要挑同一張，不然修片會拿錯圖去對。"""
        web = self.page("""const out = []; for (const S of [w.SD_STUDIO, ...w.SD.ST.all()]) for (const some of [0, 1, 2]) { const img = {}, pl = { id: S.id, studio: S.id, img }; w.SD.plateList(pl).forEach((x, i) => { const k = x.key || x; if ((i * 7 + some) % 3 !== some - 1) img[k] = "P_" + k; });
  for (const c of S.cams) for (const l of ["", "L1", "L2", "L3"]) for (const who of [undefined, [], [{ who: "ACT01" }], [{ who: "ACT01", top: "shirt" }]]) out.push([pl, c.id, l, who || null, w.SD.plateOf(pl, c.id, l, who) || ""]); }
console.log(JSON.stringify(out));""")
        self.assertGreater(len({x[4] for x in web}), 40)
        with mock.patch.object(core, "set_of", functools.lru_cache(None)(core.set_of)):      # 尺寸表每次都重讀檔案，這裡問幾千次會很慢
            for pl, cam, light, who, want in web:
                self.assertEqual(core.plate_of(pl, cam, light, who), want, (pl["id"], cam, light, who))

    def test_height_in_other_places(self):
        """量身高：灰模站進別的場景，照那個場景的機位換算回來，要跟設定的一樣高（講台上也是）。"""
        try:
            import numpy as np
        except ImportError:
            self.skipTest("這台沒有 numpy")
        import base64
        import qa
        got = self.page("""const out = [], W = 240, H = 432; for (const s of w.SD.ST.all()) { let n = 0; const K = w.SD.kit({ studio: s.id }); for (const c of s.cams) for (const m of K.marks(c.id)) { if (n > 2 && !m.z) continue;
  const tall = [158, 172, 185][n % 3], who = { height: tall, sex: "M", build: {} }, q = { who, mark: m.id, pose: "stand" }, l = w.SD.ST.look(s, c, "L1", q, W, H); if (!l.in || l.by || l.cut || l.top.y < 12 || !l.legs) continue; n++;
  const im = K.over([q], c, "L1", W, H, 1), bit = Buffer.alloc(W * H); for (let i = 0; i < bit.length; i++) bit[i] = im.data[i * 4 + 3] > 127 ? 1 : 0; out.push({ place: s.id, cam: c.id, mark: m.id, tall, mask: bit.toString("base64") }); } }
console.log(JSON.stringify(out));""")
        self.assertEqual({g["place"] for g in got}, set(core.sets()))
        self.assertTrue(any(g["mark"] in ("teach", "board") for g in got), "講台上的要量到")

        class Clip:
            w, h, n, limit = 240, 432, 8, {"body": 5}
        for g in got:
            v = Clip()
            v.x, mask = [0] * 8, np.frombuffer(base64.b64decode(g["mask"]), np.uint8).reshape(432, 240)
            v.people = lambda _: mask
            spot = {"mark": g["mark"], "pose": "stand", "sit": False}
            v.job = {"cam": g["cam"], "place": g["place"], "move": "still", "who": [{"id": "ACT01", "name": "甲", "height": g["tall"], "spot": [spot, spot]}]}
            r = qa.body(v)[0]
            self.assertEqual(r["level"], "ok", (g["place"], g["cam"], g["mark"], r))
            seen = int(re.search(r"約 (\d+)", r["text"]).group(1))
            self.assertLess(abs(seen - g["tall"]), 6, (g["place"], g["cam"], g["mark"], g["tall"], r["text"]))

    def test_every_tone_is_understood(self):
        """副導只會寫語氣的名字，網頁要認得每一個。情境先比：「小聲威脅」是威脅，不是氣音。"""
        js = """global.window = global; for (const f of ["app/rules.js", "app/core.js"]) require(process.argv[1] + "/" + f);
const how = (h) => SD.parseScript("\u5c0f\u7f8e\uff08" + h + "\uff09\uff1a\u4f60\u597d\u3002").find((x) => x.kind === "say").how; console.log(JSON.stringify([SD_RULES.how.map((h) => [h.key, how(h.label)]), process.argv.slice(2).map(how)]));"""
        hints = ["小聲威脅", "小聲", "尷尬地笑", "在按摩椅上講電話", "肚子痛，硬撐", "播報，一直分心", "硬撐", "累"]
        out = subprocess.run(["node", "-e", js, core.ROOT] + hints, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(out.returncode, 0, out.stderr)
        pairs, got = json.loads(out.stdout)
        self.assertTrue(all(a == b for a, b in pairs), pairs)
        self.assertEqual(got, ["threat", "whisper", "polite", "jolt", "ache", "stray", "forced", "tired"])
        for h in core.R["how"]:
            self.assertTrue(h["act"]["say"].isascii() and h["en"].isascii(), h["key"])
            self.assertEqual(bool(re.search(r"\b(she|her)\b", h["act"]["say"])), bool(re.search(r"\b(he|his)\b", h["act"].get("him", ""))), h["key"])       # 寫到「她」的，男生要有自己的一句
            self.assertEqual(bool(h.get("scene")), h.get("group") in ("情境", "情緒"), h["key"])
            self.assertTrue(h.get("group") != "情境" or h["hint"], h["key"])           # 情境要教人怎麼寫台詞；一般語氣要有錄音時照著唸的句子
            self.assertTrue(h.get("scene") or h["read"], h["key"])

    def test_sound_of_a_place(self):
        """場景平常的聲音：網頁說會鋪哪一種、多大聲，主機就鋪那一種；網頁試聽的跟主機做的，聽起來一樣大、每個音高的比例也一樣。"""
        try:
            import numpy as np
            import bed
            import media
        except ImportError:
            self.skipTest("這台電腦還沒裝剪接工具")
        places = [None, {}] + [{"id": s, **more} for s in ("SET01", "SET02", "SET12", "SET51", "SET61") for more in ({}, {"bed": "rain"}, {"bed": "none", "loud": 6}, {"bed": "own"}, {"bed": "own", "tape": s + "_Rab12", "loud": -6}, {"bed": "以後才有的", "loud": None})]
        with tempfile.TemporaryDirectory() as d:
            js = """global.window = global; for (const f of ["rules", "core", "sound"]) require(process.argv[1] + "/app/" + f + ".js"); const fs = require("fs");
for (const b of SD.R.beds) { const x = SD.sound.wave(b.key, 1 << 18, 48000); fs.writeFileSync(process.argv[2] + "/" + b.key, Buffer.concat(x.map((c) => Buffer.from(c.buffer)))); }
console.log(JSON.stringify(JSON.parse(process.argv[3]).map(SD.bedOf)));"""
            out = subprocess.run(["node", "-e", js, core.ROOT, d, json.dumps(places)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertEqual(json.loads(out.stdout), [core.bed_of(p) for p in places])
            for b in core.R["beds"]:
                self.assertEqual(len(b["curve"]), 26, b["key"])
                x = np.fromfile(os.path.join(d, b["key"]), "<f4").reshape(2, -1).T
                self.assertAlmostEqual(bed.heard(x), 0, delta=2, msg=b["key"])
                f, look = np.fft.rfftfreq(len(x), 1 / media.SR), []
                for y in (x, bed.make(b["key"], len(x), 0)):
                    p = np.abs(np.fft.rfft(y[:, 0])) ** 2
                    look.append(np.array([10 * np.log10(p[(f > c / 2 ** (1 / 6)) & (f < c * 2 ** (1 / 6))].mean()) for c in 100 * 2 ** (np.arange(22) / 3)]))
                off = look[0] - look[1]
                self.assertLess(np.abs(off - np.median(off)).max(), 2.5, b["key"])
        self.assertLessEqual(set(core.R["bed_at"].values()), {b["key"] for b in core.R["beds"]})
        self.assertLessEqual(set(core.R["bed_at"]), set(core.sets()))

    def test_how_much_of_a_story_is_read(self):
        """選角頁說副導一次讀背景的前幾個字，主機真的讀那麼多。"""
        import writer
        with open(os.path.join(core.ROOT, "app", "boards", "people.js"), encoding="utf-8") as f:
            page = f.read()
        self.assertIn("length > %d &&" % writer.STORY, page)
        self.assertIn("一次讀前 %d 個字" % writer.STORY, page)

    def test_how_much_of_the_world_is_read(self):
        """寫戲那頁說副導一次讀世界觀的前幾個字，主機真的讀那麼多；夜班有把片子裡的世界觀交給副導。"""
        import writer
        with open(os.path.join(core.ROOT, "app", "boards", "write.js"), encoding="utf-8") as f:
            page = f.read()
        self.assertIn("length > %d &&" % writer.WORLD, page)
        self.assertIn("一次讀前 %d 個字" % writer.WORLD, page)
        self.assertIn("f.world = t", page)
        with open(os.path.join(core.ROOT, "home", "night.py"), encoding="utf-8") as f:
            self.assertIn('world=film.get("world")', f.read())

    def test_cameras_by_name(self):
        """劇本寫的機位名字，副導挑錯的時候和網頁排分鏡的時候要認成同一個。位置的簡稱也要一樣，不然寫了排不出來。"""
        js = """global.window = global; for (const f of ["app/rules.js", "specs/studio.js", "specs/sets.js", "app/core.js", "app/previz.js", "app/sets.js"]) require(process.argv[1] + "/" + f);
const sets = [SD_STUDIO, ...SD.ST.all()], say = JSON.parse(process.argv[2]);
console.log(JSON.stringify(sets.map((s) => [s.id, say.concat(s.cams.flatMap((c) => [c.name, c.id + " 機位", c.id.toLowerCase(), c.name + "那邊", c.name.slice(0, -1)])).map((t) => [t, SD.parseScript("鏡頭：" + t + "，不動。", [], s.cams)[0].cam])])));"""
        out = subprocess.run(["node", "-e", js, core.ROOT, json.dumps(["空拍機", "主鏡", "全景", "門口", "特寫", "Z", "正面", "看得到手", "近景", "中近景", "中景", "MS", "遠景", "全身", "過肩", "反打", "俯拍", "側拍", "CU", "空鏡", "手持，近景", "慢慢靠近，全景", "近景，手持",
                "手的特寫", "特寫她的手", "特寫F001的臉", "F001的臉部特寫", "只拍她的手", "拍她的臉", "特寫手機", "特寫她手上的稿子", "從她後面拍", "從老闆後面拍", "從門口拍", "從騎樓拍過去", "從櫃檯裡往外拍", "從裡面拍", "從側面拍", "從上面往下拍", "同上", "跟剛剛一樣", "機位不變", "手持，特寫她的手", "慢慢推到她的臉", "看得到手", "拍兩個人"])], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(out.returncode, 0, out.stderr)
        import writer
        n = 0
        for sid, pairs in json.loads(out.stdout):
            place = writer.Place({"id": sid}, core.set_of(sid))
            for text, want in pairs:
                self.assertEqual((place.cam(text + "，不動。") or {}).get("id", ""), want, (sid, text))
                n += bool(want)
        self.assertGreater(n, 100)

    def test_a_close_up_of_a_face_or_of_a_hand(self):
        """只寫「特寫」：後面寫到手和東西才是手部特寫，不然就是臉。後面那幾行也要看，兩邊看的一樣多。"""
        import writer
        more = ["", "△ F001的手翻著稿子。", "△ F001抬頭看著稿子。", "F001：這支筆給你。", "音效：手機震動", "△ F001愣住。\n△ 桌上的手機亮了。", "△ 紙條從門縫塞進來。", "鏡頭：正面主鏡。\n△ F001的手。", "（停 1 秒）\n△ F001走過去。\n△ 門開了。\n△ 她的手在抖。", "（停 1 秒）\n△ 她的手在抖。", "旁白：那支筆，她留了三年。", "△ 歌手F001抬頭。\\n△ 她的手在抖。", "△ F001坐在桌前，眼眶紅了。", "△ 新手機放在桌上。", "△ 助手手上拿著信封。", "△ 她對手機發呆。"]
        say = [[x, y] for x in ("特寫，不動。", "特寫，手持。", "特寫。", "大特寫，手持。", "CU，不動。", "特寫，F001的手。", "手部特寫，不動。", "臉部特寫，不動。") for y in more]
        js = """global.window = global; for (const f of ["app/rules.js", "specs/studio.js", "app/core.js"]) require(process.argv[1] + "/" + f);
console.log(JSON.stringify(JSON.parse(process.argv[2]).map(([x, y]) => SD.parseScript("鏡頭：" + x + (y ? "\\n" + y : ""), [{ id: "P", name: "F001" }], SD_STUDIO.cams)[0].cam)));"""
        out = subprocess.run(["node", "-e", js, core.ROOT, json.dumps(say)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(out.returncode, 0, out.stderr)
        place, web = writer.Place({"id": "SET01"}, core.set_of("SET01")), json.loads(out.stdout)
        self.assertEqual([[x, y, (place.cam(x, writer.upnext(["鏡頭：" + x] + y.split("\n"), 0)) or {}).get("id", "")] for x, y in say], [[x, y, w] for (x, y), w in zip(say, web)])
        self.assertEqual((web[0], web[1], web[2]), ("A3", "E", "A3"))
        self.assertEqual(dict(zip([y for x, y in say if x == "特寫，手持。"], [w for (x, y), w in zip(say, web) if x == "特寫，手持。"])),
                         {**dict.fromkeys(more, "A3"), **dict.fromkeys([more[i] for i in (1, 4, 6, 9, 10, 13, 14, 15)], "E")}, "手持不是手")

    def test_who_is_not_speaking_aloud(self):
        """心裡的話、旁白：網頁認得的寫法，副導也要認得，不然它會叫人改掉，或抄漏了變成講出口。"""
        import writer
        said = ["OS", "os", "VO", "V.O.", "旁白", "畫外音", "內心獨白", "心裡想", "心裡的話", "心聲", "暗想", "小聲", "畫面外左邊", "CEO", "轉頭向左", "VOICE", "O.S.", "傷心", "小心"]
        js = """global.window = global; for (const f of ["app/rules.js", "specs/studio.js", "app/core.js"]) require(process.argv[1] + "/" + f);
const l = JSON.parse(process.argv[2]), face = (s) => (SD.parseScript(s, [{ id: "P", name: "F001" }], SD_STUDIO.cams).find((x) => x.type === "line") || {}).face === "offm";
console.log(JSON.stringify([l.map((x) => face("F001（" + x + "）：好。")), ["旁白", "口白", "畫外音", "小美"].map((x) => face(x + "：好。")), ["場景", "時間", "地點", "人物", "備註", "場次", "日", "夜", "內", "外", "音效", "旁白", "小美"].map((x) => SD.parseScript(x + "：好。", [], SD_STUDIO.cams).some((y) => y.type === "line" && y.kind === "say"))]));"""
        out = subprocess.run(["node", "-e", js, core.ROOT, json.dumps(said)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(out.returncode, 0, out.stderr)
        mind, nobody, aloud = json.loads(out.stdout)
        self.assertEqual([bool(writer.MIND.search(x)) for x in said], mind)
        self.assertEqual([bool(writer.NOBODY.fullmatch(x)) for x in ("旁白", "口白", "畫外音", "小美")], nobody)
        self.assertEqual([bool(writer.lines(x + "：好。")) and x != "音效" for x in ("場景", "時間", "地點", "人物", "備註", "場次", "日", "夜", "內", "外", "音效", "旁白", "小美")], aloud)

    def test_room_photos(self):
        """空景圖的名字，網頁和主機要認同一套。兩個人同框、沒特別擺位置的話，第二個人坐副位：那張椅子不在空景圖裡，也要講。"""
        js = """const fs = require("fs"), vm = require("vm"), no = () => {}, w = { addEventListener: no, matchMedia: () => ({ addEventListener: no }), location: { hash: "", href: "http://x/" }, navigator: {}, localStorage: { getItem: () => null, setItem: no },
  document: { addEventListener: no, createElement: () => ({ getContext: () => null, style: {} }), documentElement: { style: {}, dataset: {} }, querySelector: () => null }, setInterval: no, setTimeout, clearTimeout, console, URL, Blob };
w.window = w.self = w; vm.createContext(w); for (const f of ["specs/studio.js", "app/rules.js", "app/core.js", "app/previz.js", "app/dom.js", "app/data.js"]) vm.runInContext(fs.readFileSync(process.argv[1] + "/" + f, "utf8"), w, { filename: f });
const list = w.SD.plateList(), two = ["A", "F"].map((cam) => w.SD.fitPeople(cam, ["ACT01", "ACT02"].map((who) => ({ who, pose: "sit_read" }))).map((p) => p.mark));
console.log(JSON.stringify({ list, two, keys: ["A_L1.jpg", "f_l2_x.960.PNG", "A_L1.480.jpg", "A_open.depth.960.png", "A.front.960.png", "F_L1.jpg", "H_L1.jpg", "\u8c93.png"].map(w.SD.plateKey) }));"""
        out = subprocess.run(["node", "-e", js, core.ROOT], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(out.returncode, 0, out.stderr)
        import prompt
        import seeds
        web = json.loads(out.stdout)
        self.assertEqual(web["list"], seeds.plate_list())
        self.assertEqual(web["keys"], ["A_L1", "F_L2_x", "A_L1", "", "", "", "", ""])
        self.assertEqual(web["two"], [["seat", "seat2"], ["vanity", "rail"]])

        def chair(cam, block=None, who=("ACT01", "ACT02")):
            s = prompt.Script.__new__(prompt.Script)
            s.cut, s.photo = {"cam": cam, "who": list(who), "block": block}, None
            return bool(s.spare("first"))
        self.assertEqual([chair("A"), chair("F"), chair("A", who=["ACT01"])], [True, False, False])
        spot = lambda mark, pose: {"first": [{"who": "ACT01", "mark": "seat", "pose": "sit"}, {"who": "ACT02", "mark": mark, "pose": pose}]}
        self.assertEqual([chair("A", spot("seat2", "sit_read")), chair("A", spot("seat2", "stand")), chair("A", spot("deskR", "stand"))], [True, False, False])


if __name__ == "__main__":
    unittest.main()

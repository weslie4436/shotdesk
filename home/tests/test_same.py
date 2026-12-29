# -*- coding: utf-8 -*-
"""網頁（JavaScript）和主機（Python）各有一套算法，這裡隨機出題，兩邊答案要一樣。"""
import json
import os
import random
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import core  # noqa: E402

JS = """
global.window = global;
require(%r); require(%r);
const q = JSON.parse(require("fs").readFileSync(0, "utf8"));
const mark = (film, takes) => takes.map((t) => { const s = film.scenes[0], i = s.cuts.findIndex((c) => c.id === t.cut); return { ...t, fp: t.fp === "now" ? SD.print(film, s, i) : t.fp }; });
console.log(JSON.stringify(q.map(({film, takes}) => { const ts = mark(film, takes); return { cuts: film.scenes.map((s) => s.cuts.map((c, i) => ({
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
                     "refs": pick([{}, {"face": "ACT01_face_front", "plate": None}]), "route": pick(["fl", "ref", "both"]), "lock": pick([True, False]), "note": pick(["", "不要笑"]), "on": pick([True, True, True, False]), "takes": pick([2, 2, 1, 5]), "auto": pick([False, True]), "all": pick([False, False, True]), "hear": pick([False, True]),
                     "block": pick([None, {}, {"first": [{"who": "ACT01", "mark": "seat", "pose": "sit_read"}], "last": [{"who": "ACT01", "mark": "deskL", "pose": "stand", "top": "shirt"}]},
                                    {"first": [{"who": "ACT02", "pose": "sit", "turn": "back", "x": 0.4, "y": 0.9, "m": 0.4}]}])})
        t += d
    for i in range(rng.randint(0, 5)):
        lines.append({"id": "L%03d" % ((i + 1) * 10), "kind": pick(["say", "breath"]), "who": pick(["ACT01", ""]), "text": pick(["稿子反了。", "……等一下喔"]),
                      "how": "chat", "face": "cam", "at": round(rng.random() * t, 2), "dur": round(rng.random() * 4 + 0.5, 2), "audio": pick([None, "F001_SC01_L010_V01"])})
    f = {"id": "F001", "ratio": "9:16", "look": pick([{}, {"note": "手機夜拍"}]), "scenes": [{"id": "SC01", "place": pick([None, "SET01", "SET02"]), "light": pick(["", "L1", "L3"]), "lines": lines, "cuts": cuts}]}
    takes = [{"id": "x%d" % i, "scene": "SC01", "cut": pick(cuts)["id"], "n": i, "verdict": pick([None, "pass", "fail", "fail"]), "state": pick(["done", "done", "done", "error"]), "fp": pick(["now", "now", "old"])} for i in range(rng.randint(0, 8))]
    return {"film": f, "takes": takes}


@unittest.skipUnless(shutil.which("node"), "這台電腦沒有 Node，網頁那一半在雲端已經比過")
class Same(unittest.TestCase):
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
                     "frames": core.frames(c["out"] - c["in"]), "keep": core.keep_frames(c), "state": core.state(q["film"], sc, i, q["takes"]), "tail": core.tail_id({"id": "T", "frames": 100, "tail": "end"}, c)} for i, c in enumerate(sc["cuts"])]
            self.assertEqual(home, web["cuts"][0])
            self.assertEqual([[x["scene"], x["cut"], x["lap"], x["frames"]] for x in core.tonight(q["film"], q["takes"])], web["tonight"])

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


if __name__ == "__main__":
    unittest.main()

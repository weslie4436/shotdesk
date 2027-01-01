# -*- coding: utf-8 -*-
"""真的開一個伺服器，像手機那樣跟它講話。"""
import http.client
import json
import os
import socket
import sys
import tempfile
import threading
import time
import unittest
import urllib.parse
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config  # noqa: E402
import server  # noqa: E402
from store import Store  # noqa: E402

KEY = "test-key-12345"


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.s = Store(self.tmp.name)
        cfg = config.load(os.path.join(self.tmp.name, "config.json"))
        cfg["base"], cfg["server"] = self.tmp.name, {"host": "127.0.0.1", "port": 0}
        self.gone = threading.Event()
        self.web = server.Server(server.App(cfg, self.s, KEY, None, self.gone.set))
        self.port = self.web.server_address[1]
        threading.Thread(target=self.web.serve_forever, daemon=True).start()

    def tearDown(self):
        self.web.shutdown()
        self.web.server_close()
        self.s.db.close()
        self.tmp.cleanup()

    def ask(self, method, path, body=None, key=KEY, **head):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        h = {"X-Key": key, **{k.replace("_", "-"): v for k, v in head.items()}}
        raw = body if isinstance(body, bytes) else json.dumps(body).encode() if body is not None else None
        c.request(method, path, raw, {k: v for k, v in h.items() if v is not None})
        r = c.getresponse()
        b = r.read()
        c.close()
        return r.status, (json.loads(b) if "json" in (r.getheader("Content-Type") or "") and b else b), r

    def test_key_is_needed_for_everything_private(self):
        for path in ("/api/sync?film=F001", "/media/F001_SC01_C010_U0001"):
            self.assertEqual(self.ask("GET", path, key="wrong")[0], 401)
            self.assertEqual(self.ask("GET", path, key=None)[0], 401)
        self.assertEqual(self.ask("GET", "/api/sync?film=F001&k=" + KEY, key=None)[0], 200)

    def test_only_the_tool_itself_is_public(self):
        self.assertEqual(self.ask("GET", "/", key=None)[0], 200)
        for path in ("/app/core.js", "/setup/models.json", "/home/config.default.json"):      # 進階設定沒連上家裡的時候，照這兩份列清單
            self.assertEqual(self.ask("GET", path, key=None)[0], 200, path)
        for path in ("/home/key.txt", "/home/config.json", "/home/main.py", "/setup/tools.json", "/setup/models.ps1", "/.git/config", "/app/../home/main.py", "/app/%2e%2e/home/main.py", "/app/..%5chome%5cmain.py", "//etc/passwd"):
            self.assertEqual(self.ask("GET", path, key=None)[0], 404, path)

    def test_address_file_follows_the_tunnel(self):
        """手機直接開通道網址的時候，config.js 要是現在的網址；資料夾裡那個檔不動。"""
        with open(os.path.join(server.core.ROOT, "config.js"), "rb") as f:
            kept = f.read()
        self.assertEqual(self.ask("GET", "/config.js", key=None)[1], kept)
        gate = mock.Mock()
        self.web.app.night = mock.Mock(gate=gate)
        for now, want in ((None, kept), ("window.VAULT_ORIGIN = \"https://a-b.trycloudflare.com\";", b'window.VAULT_ORIGIN = "https://a-b.trycloudflare.com";')):
            gate.page.return_value = now
            self.assertEqual(self.ask("GET", "/config.js", key=None)[1], want)
        with open(os.path.join(server.core.ROOT, "config.js"), "rb") as f:
            self.assertEqual(f.read(), kept)

    def test_choose_model(self):
        """進階設定換模型：看得到有哪些、換了就寫進這台的設定檔、填錯講得出來。沒有鑰匙的人不能換。"""
        self.assertEqual(self.ask("PUT", "/api/models", {"role": "still", "value": "klein9"}, key=None)[0], 401)
        self.assertEqual(self.ask("POST", "/api/fetch", {}, key="wrong")[0], 401)
        code, got, _ = self.ask("GET", "/api/models")
        self.assertEqual((code, [r["key"] for r in got["roles"]], {r["key"]: r["now"] for r in got["roles"]}["still"]), (200, ["fl", "ref", "encoder", "rough", "still", "writer"], "klein4"))
        code, got, _ = self.ask("PUT", "/api/models", {"role": "still", "value": "klein9"})
        self.assertEqual((code, {r["key"]: r["now"] for r in got["roles"]}["still"]), (200, "klein9"))
        with open(self.web.app.cfg.file, encoding="utf-8") as f:
            self.assertEqual(json.load(f), {"models": {"still": "klein9"}})
        self.assertEqual(self.ask("PUT", "/api/models", {"role": "still", "value": "x.gguf"})[:2], (400, {"say": "引擎讀不了 .gguf，要找同一顆的 .safetensors 檔"}))
        with mock.patch.object(server.models.subprocess, "Popen", side_effect=OSError("沒有")):
            self.assertEqual(self.ask("POST", "/api/fetch", {})[:2], (400, {"say": "下載程式開不起來（沒有）"}))

    def test_cards_from_clips(self):
        """副導看影片學來的卡：看得到、改得到、刪得掉。名字不能指到別的資料夾。"""
        self.assertEqual(self.ask("GET", "/api/cards", key=None)[0], 401)
        self.assertEqual(self.ask("GET", "/api/cards")[1], {"cards": []})
        code, got, _ = self.ask("PUT", "/api/cards", {"text": "# 雨中那段\n用在：雨中那段\n\n## 寫\n- 先聽到雨聲"})
        self.assertEqual((code, [c["name"] for c in got["cards"]]), (200, ["雨中那段"]))
        got = self.ask("PUT", "/api/cards", {"was": "雨中那段", "text": "# 下雨\n用在：下雨\n\n## 寫\n- 先聽到雨聲"})[1]
        self.assertEqual([c["name"] for c in got["cards"]], ["下雨"])      # 改了標題，不會留下舊的那張
        self.assertEqual(self.ask("PUT", "/api/cards", {"was": "../config", "text": ""})[0], 400)
        self.assertEqual(self.ask("PUT", "/api/cards", {"was": "下雨", "text": ""})[1], {"cards": []})

    def test_clip_job_is_checked(self):
        """看影片的單子：編號、秒數亂寫的不收。"""
        job = lambda **more: self.ask("POST", "/api/op", {"op": "job", "key": "k%d" % len(str(more)), "job": {"id": "w%d" % (100 + len(str(more))), "film": "F001", "kind": "watch", "scene": "SC01", **more}})[0]
        self.assertEqual(job(ref="F001_Vabc", name="推一把", want="先停", **{"from": 2, "to": 8}), 200)
        self.assertEqual([(j["ref"], j["from"], j["to"], j["want"]) for j in self.web.app.store.jobs() if j["kind"] == "watch"], [("F001_Vabc", 2, 8, "先停")])
        self.assertEqual(job(ref="../../x"), 400)
        self.assertEqual(job(ref="F001_Vabc", **{"from": "2; rm"}), 400)
        self.assertEqual(job(ref="F001_Vabc", want="長" * 301), 400)

    def test_two_devices_cannot_overwrite_each_other(self):
        self.assertEqual(self.ask("PUT", "/api/doc/F001", {"base": 0, "doc": {"title": "手機"}})[1]["rev"], 1)
        code, body, _ = self.ask("PUT", "/api/doc/F001", {"base": 0, "doc": {"title": "電腦"}})
        self.assertEqual((code, body["rev"], body["doc"]["title"]), (409, 1, "手機"))
        self.assertGreater(body["updated"], 1e12)
        self.assertEqual(self.ask("PUT", "/api/doc/F001", {"base": 1, "doc": {"title": "電腦"}})[1]["rev"], 2)
        self.assertEqual(self.ask("PUT", "/api/doc/F000", {"base": 0, "doc": {}})[0], 400)

    def test_a_phone_that_has_not_rechecked_cannot_write(self):
        """家裡從備份救回來過，手機還沒對過：版本號剛好一樣也不能算數，片子、判定、圖都先不收，叫他先對一次。"""
        era = self.ask("GET", "/api/sync")[1]["era"]
        self.assertEqual(self.ask("PUT", "/api/doc/F001", {"base": 0, "doc": {"title": "甲"}}, X_Era=era)[1]["rev"], 1)
        self.assertIn("X-Era", self.ask("OPTIONS", "/api/op")[2].getheader("Access-Control-Allow-Headers"))
        for method, path, body in (("PUT", "/api/doc/F001", {"base": 1, "doc": {"title": "乙"}}), ("PUT", "/api/doc/F002", {"base": 0, "doc": {"title": "新的"}}), ("PUT", "/api/media/F001_SC01_C010_U0001", b"x" * 99),
                                   ("POST", "/api/op", {"key": "e1", "op": "dropfilm", "film": "F001", "rev": 1})):
            code, said, _ = self.ask(method, path, body, X_Era="before")
            self.assertEqual((code, said["moved"]), (409, True), path)
        now = self.ask("GET", "/api/sync?film=F001", X_Era="before")[1]                 # 只是來問的照答，他才知道換過了
        self.assertEqual(([(d["id"], d["rev"]) for d in now["docs"]], now["media"], now["era"]), ([("F001", 1)], [], era))
        self.assertEqual(self.ask("PUT", "/api/doc/library", {"base": -1, "doc": {"people": []}}, X_Era=era)[1]["rev"], 1)
        code, said, _ = self.ask("PUT", "/api/doc/library", {"base": -1, "doc": {"people": [1]}}, X_Era=era)
        self.assertEqual((code, said.get("moved"), said["era"]), (409, None, era))

    def test_film_dropped_here_while_edited_there(self):
        """桌機把片拿掉，手機斷線時還在改同一支：存回來的時候，拍好的影片和判定一起從垃圾桶放回來。"""
        put = lambda base, title, born="b1": self.ask("PUT", "/api/doc/F007", {"base": base, "doc": {"title": title, "born": born}})
        self.assertEqual(put(0, "甲")[1]["rev"], 1)
        t = self.s.new_take("F007", "SC01", "C010", state="done")["id"]
        self.assertEqual(self.ask("PUT", "/api/media/F007_SC01_C010_U0001", b"x" * 50, Content_Type="image/png")[0], 200)
        self.s.drop_film("F007", 1, "b1")
        self.assertEqual((put(0, "別支片", "b2")[1]["rev"], self.s.takes("F007")), (2, []))        # 剛好同一個號碼的別支片，不能把人家的影片撿回來
        self.s.drop_film("F007", 2, "b2")
        with mock.patch.object(self.s, "bring_back", side_effect=PermissionError("有人開著")):
            self.assertEqual((put(1, "手機改的")[0], self.s.films()), (503, []))
        code, said, _ = put(1, "手機改的")
        self.assertEqual((code, said, [x["id"] for x in self.s.takes("F007")], self.s.film("F007")[1]["title"]), (200, {"rev": 4}, [t], "手機改的"))
        self.assertEqual(self.ask("GET", "/media/F007_SC01_C010_U0001")[1], b"x" * 50)
        # 桌機後來又改過才拿掉：兩份內容不一樣，不能默默選一份
        self.assertEqual(put(4, "桌機後來改的")[1]["rev"], 5)
        self.s.drop_film("F007", 5, "b1")
        code, said, _ = put(4, "手機又改了")
        self.assertEqual((code, said["doc"]["title"], [x["id"] for x in self.s.takes("F007")]), (409, "桌機後來改的", [t]))
        self.assertEqual(put(said["rev"], "手機又改了")[0], 200)

    def test_a_number_is_only_a_seat(self):
        """救回備份之後片號會重新發。同一個 F004 可能是兩支片：刪舊的不能刪到新的，存也不能蓋過去。"""
        def drop(key, **more):
            return self.ask("POST", "/api/op", {"key": key, "op": "dropfilm", "film": "F004", **more})[0]
        put = lambda base, born, title: self.ask("PUT", "/api/doc/F004", {"base": base, "doc": {"title": title, "born": born}})
        era, there = self.s.get("era"), lambda: [(f["title"], f["rev"]) for f in self.s.films()]
        self.assertEqual(put(0, "b2", "新開的")[1]["rev"], 1)
        self.assertEqual((drop("d1", rev=3, born="b1", era="before", at=9e15), there()), (200, [("新開的", 1)]))
        self.assertEqual((put(1, "b1", "舊的那支")[0], there()), (409, [("新開的", 1)]))
        # 同一支，可是家裡換過資料：版本號不能比，看時間。按下去之後別台又改過就留著
        self.assertEqual((drop("d2", rev=9, born="b2", era="before", at=1000), there()), (400, [("新開的", 1)]))
        self.assertEqual((drop("d3", rev=1, born="b2", era=era, at=1000), there()), (200, []))
        self.assertEqual(self.s.get("gone"), {"F004": {"rev": 1, "born": "b2"}})
        self.assertEqual(put(0, "b3", "再開一支")[1]["rev"], 2)
        self.assertEqual((drop("d4", rev=9, born="b3", era="before", at=9e15), there()), (200, []))

    def test_sync_only_sends_what_changed(self):
        self.ask("PUT", "/api/doc/F001", {"base": 0, "doc": {"title": "一"}})
        self.ask("PUT", "/api/doc/F002", {"base": 0, "doc": {"title": "二"}})
        t = self.s.new_take("F001", "SC01", "C010", state="done")
        self.s.new_take("F002", "SC01", "C010", state="done")
        a = self.ask("GET", "/api/sync?film=F001&since=0")[1]
        self.assertEqual(([d["id"] for d in a["docs"]], [x["id"] for x in a["takes"]]), (["F001", "F002"], [t["id"]]))
        b = self.ask("GET", "/api/sync?film=F001&since=%d" % a["seq"])[1]
        self.assertEqual((b["docs"], b["takes"], b["media"], b["seq"]), ([], [], [], a["seq"]))
        self.s.judge(t["id"], "pass")
        self.assertEqual([x["verdict"] for x in self.ask("GET", "/api/sync?film=F001&since=%d" % a["seq"])[1]["takes"]], ["pass"])

    def test_resent_order_is_done_once(self):
        b = {"key": "k1", "op": "job", "job": {"id": "jabc", "kind": "still", "film": "F001", "scene": "SC01", "cut": "C010", "which": "first", "count": 4, "layout": "F001_SC01_C010_G0001", "evil": 1}}
        for _ in range(3):
            self.assertEqual(self.ask("POST", "/api/op", b)[0], 200)
        j = self.s.jobs()
        self.assertEqual((len(j), j[0]["layout"], "evil" in j[0]), (1, "F001_SC01_C010_G0001", False))
        self.assertEqual(self.ask("POST", "/api/op", {"key": "k2", "op": "job", "job": {"id": "jx1", "kind": "video", "film": "F001"}})[0], 400)
        self.ask("POST", "/api/op", {"key": "k3", "op": "drop", "job": "jabc"})
        self.assertEqual(self.s.jobs(), [])
        for key, job in (("k4", {"id": "jv1", "kind": "voice", "scene": "SC01", "line": "L010", "like": "F001_SC01_L010_R01"}), ("k5", {"id": "js1", "kind": "still", "scene": "SC01", "cut": "C010", "which": "first", "real": True, "rough": True})):
            self.assertEqual(self.ask("POST", "/api/op", {"key": key, "op": "job", "job": {"film": "F001", **job}})[0], 200)
        self.assertEqual([(j.get("like"), j.get("real"), j.get("rough")) for j in sorted(self.s.jobs(), key=lambda j: j["id"])], [(None, True, True), ("F001_SC01_L010_R01", None, None)])      # 照他演的換聲音、站位圖的背景是真的空景、只看構圖：這三個記號要傳到夜班

    def test_casting_order(self):
        """選角的單子：只收認得的人和角度，臉錨點不能叫機器出。頭部錨點太小，可以照它出一張大的。"""
        def ask(key, **more):
            return self.ask("POST", "/api/op", {"key": key, "op": "job", "job": {"id": "j" + key, "kind": "still", "film": "F001", "count": 4, **more}})[0]
        self.assertEqual(ask("c1", person="ACT02", view="view_front", layout="ACT02_G0001"), 200)
        self.assertEqual(ask("c2", person="ACT02", view="outfit", text="外套脫到一半"), 200)
        for key, more in (("c3", {"person": "../x", "view": "view_front"}), ("c4", {"person": "ACT02", "view": "anchor_face"}), ("c5", {"person": "ACT02"}), ("c6", {"person": "ACT02", "view": "expr_1", "text": "字" * 401})):
            self.assertEqual(ask(key, **more), 400, more)
        self.assertEqual([(j["person"], j["view"], j.get("text")) for j in self.s.jobs()], [("ACT02", "view_front", None), ("ACT02", "outfit", "外套脫到一半")])
        self.assertEqual((ask("c11", person="ACT02", view="anchor_head"), self.s.jobs()[-1]["view"]), (200, "anchor_head"))
        self.s.drop_job("jc11")
        self.assertEqual([ask("c8", kind="voice", person="ACT02", film="", count=3), ask("c9", kind="voice", person="../x", film=""), ask("c10", kind="write", person="ACT02", film="")], [200, 400, 400])      # 編聲音也是選角
        self.assertEqual([(j["kind"], j["person"], j["film"], j["count"]) for j in self.s.jobs()][-1], ("voice", "ACT02", "", 3))
        self.assertEqual(self.ask("POST", "/api/op", {"key": "c7", "op": "job", "job": {"id": "jc7", "kind": "still", "film": "", "scene": "SC01", "cut": "C010"}})[0], 400)
        self.s.add_job("F001", "voice", "v1", scene="SC01", line="L010")
        for film, want in (("F001", ["jc1", "jc2", "jc8", "v1"]), ("F002", ["jc1", "jc2", "jc8"])):      # 哪支片開著都看得到選角的單子
            self.assertEqual(sorted(j["id"] for j in self.ask("GET", "/api/sync?film=%s&since=0" % film)[1]["jobs"]), want)

    def test_script_order(self):
        """請副導寫的單子：場景表（每個機位拍得到哪些位置）和要補齊的劇本要送得到夜班；太長的、形狀不對的不收。"""
        def ask(key, **more):
            return self.ask("POST", "/api/op", {"key": key, "op": "job", "job": {"id": "j" + key, "kind": "write", "film": "F001", "scene": "SC01", "idea": "稿子反了", **more}})[0]
        self.assertEqual([ask("w1", sees={"A": ["seat", "front"], "F": []}, half={"A": ["front"]}, tiny={"A2": ["seat"]}, back={"C": ["deskR"]}, text="女主播：今天北部下大雨。"), ask("w2")], [200, 200])
        self.assertEqual([(j.get("idea"), j.get("sees"), j.get("half"), j.get("text")) for j in self.s.jobs()], [("稿子反了", {"A": ["seat", "front"], "F": []}, {"A": ["front"]}, "女主播：今天北部下大雨。"), ("稿子反了", None, None, None)])
        self.assertEqual([(j.get("tiny"), j.get("back")) for j in self.s.jobs()], [({"A2": ["seat"]}, {"C": ["deskR"]}), (None, None)])
        for k, more in enumerate(({"tiny": {"A": ["../x"]}}, {"back": ["seat"]}, {"text": "字" * 4001}, {"idea": "字" * 2001}, {"sees": ["A"]}, {"sees": {"A": "seat"}}, {"sees": {"A": ["../x"]}}, {"half": {"A": ["../x"]}}, {"half": ["front"]}, {"sees": {"C%d" % n: [] for n in range(61)}})):
            self.assertEqual(ask("w%d" % (k + 3), **more), 400, more)

    def test_judge(self):
        t = self.s.new_take("F001", "SC01", "C010", state="done")
        self.assertEqual(self.ask("POST", "/api/op", {"key": "a1", "op": "judge", "take": t["id"], "verdict": "fail", "why": []})[0], 400)
        self.assertEqual(self.ask("POST", "/api/op", {"key": "a2", "op": "judge", "take": t["id"], "verdict": "fail", "why": ["hand"]})[0], 200)
        self.assertEqual(self.ask("POST", "/api/op", {"key": "a4", "op": "note", "take": t["id"], "note": "六根", "was": ""})[0], 200)
        self.assertEqual((self.s.take(t["id"])["why"], self.s.take(t["id"])["note"]), (["hand"], "六根"))
        # 救回備份之後號碼重新發過：同一個號碼已經是另一支影片，手機上舊的判定不能套上去
        for k, op in enumerate(({"op": "judge", "verdict": "pass"}, {"op": "note", "note": "舊的那支", "was": "六根"})):
            self.assertEqual(self.ask("POST", "/api/op", {"key": "b%d" % k, "take": t["id"], "made": t["made"] - 5, **op})[0], 200)
        self.assertEqual((self.s.take(t["id"])["verdict"], self.s.take(t["id"])["note"]), ("fail", "六根"))
        self.assertEqual(self.ask("POST", "/api/op", {"key": "b9", "op": "judge", "take": t["id"], "made": t["made"], "verdict": "pass"})[0], 200)
        self.assertEqual(self.s.take(t["id"])["verdict"], "pass")
        self.assertEqual(self.ask("POST", "/api/op", {"key": "a3", "op": "judge", "take": "F001_SC09_C010_T01", "verdict": "pass"})[0], 200)

    def test_a_voice_keeps_what_it_says(self):
        """手機把聲音補傳回來：這段唸的是哪句話、標的「低、穩」要留著，不然機器會拿錯的字對。太長、不是字的不收。"""
        for said, kept in (("湯頭很濃。", "湯頭很濃。"), ("長" * 400, None), (["x"], None)):
            self.assertEqual(self.ask("PUT", "/api/media/ACT01_M01?meta=" + urllib.parse.quote(json.dumps({"dur": 4.2, "said": said, "tone": "低、穩", "nc": True})), b"x" * 50, Content_Type="audio/wav")[0], 200)
            m = self.s.media("ACT01_M", "voice")[0]
            self.assertEqual((m.get("said"), m["tone"], m["dur"]), (kept, "低、穩", 4.2))

    def test_upload_and_play_in_pieces(self):
        body = bytes(range(256)) * 40
        self.assertEqual(self.ask("PUT", "/api/media/F001_SC01_C010_U0abc?meta=%7B%22w%22%3A480%2C%22h%22%3A864%7D", body, Content_Type="image/png")[0], 200)
        self.assertEqual(self.ask("PUT", "/api/media/F001_SC01_C010_U0abc", body, Content_Type="application/x-msdownload")[0], 400)
        self.assertIn(self.ask("PUT", "/api/media/..%2f..%2fx_y", body, Content_Type="image/png")[0], (400, 404))
        self.assertIn(self.ask("PUT", "/api/media/..%5cx_y", body, Content_Type="image/png")[0], (400, 404))
        self.assertEqual([m["id"] for m in self.s.media()], ["F001_SC01_C010_U0abc"])
        url = "/media/F001_SC01_C010_U0abc?k=" + KEY
        code, b, r = self.ask("GET", url, key=None)
        self.assertEqual((code, b, r.getheader("Accept-Ranges")), (200, body, "bytes"))
        for rng, a, z in (("bytes=0-1", 0, 2), ("bytes=100-", 100, len(body)), ("bytes=-50", len(body) - 50, len(body))):
            code, b, r = self.ask("GET", url, key=None, Range=rng)
            self.assertEqual((code, b, r.getheader("Content-Range")), (206, body[a:z], "bytes %d-%d/%d" % (a, z - 1, len(body))))
        self.assertEqual(self.ask("GET", url, key=None, Range="bytes=99999999-")[0], 416)
        m = self.s.media("F001_SC01")[0]
        self.assertEqual((m["kind"], m["w"], m["path"]), ("still", 480, "films/F001/SC01/stills/F001_SC01_C010_U0abc.png"))
        self.ask("PUT", "/api/media/F001_SC01_C010_G0abc?meta=%7B%22kind%22%3A%22layout%22%7D", body, Content_Type="image/png")
        self.ask("PUT", "/api/media/ACT01_face_front", body, Content_Type="image/jpeg")
        self.assertEqual([(x["id"], x["kind"]) for x in self.s.media() if x["id"][5:] != "SC01_C010_U0abc"], [("F001_SC01_C010_G0abc", "layout"), ("ACT01_face_front", "still")])

    def test_words_on_the_screen(self):
        """電視、公告上要貼的圖：自己一個資料夾，不混進首尾幀裡，家裡和手機都認得出它是哪一種。"""
        self.assertEqual(self.ask("PUT", "/api/media/F001_SC01_U0abc?meta=" + urllib.parse.quote(json.dumps({"kind": "sign", "w": 1200, "h": 679, "name": "背景螢幕"})), b"x" * 50, Content_Type="image/png")[0], 200)
        m = self.s.media("F001_SC01")[0]
        self.assertEqual((m["kind"], m["path"], m["w"], m["name"]), ("sign", "films/F001/SC01/signs/F001_SC01_U0abc.png", 1200, "背景螢幕"))
        self.assertEqual(self.s.media("F001", kind="still"), [])

    def test_remembers_where_it_was_sent(self):
        """自己傳的首尾幀要記得傳的時候在哪個場景，之後整場換地方，網頁才講得出這張是舊的。亂寫的不收。"""
        for place, kept in (("SET21", "SET21"), ("../x", None), (["SET21"], None), ("SET21\n", None)):
            self.ask("PUT", "/api/media/F001_SC01_C010_U0abc?meta=" + urllib.parse.quote(json.dumps({"place": place})), b"x" * 50, Content_Type="image/png")
            self.assertEqual(self.s.media("F001_SC01_C010_U0abc")[0].get("place"), kept)

    def test_layout_brings_who_is_where(self):
        """站位圖帶來的「誰在畫面哪裡」要收，出靜圖和拍影片都照它寫。格式不對、不認得的人就整份不要，不能讓亂七八糟的東西混進給機器看的句子；別種圖也不收。"""
        self.s.save_library({"v": 1, "people": [{"id": "ACT01", "name": "甲"}], "places": []}, self.s.library()[0])
        good = {"who": "ACT01", "pose": "sit_read", "mark": "seat", "x": 0.4, "y": -0.2, "far": 3.7, "m": 0.39, "size": 0.21, "head": 1, "torso": True, "out": True, "body": -6, "look": 0}

        def sent(seen, kind="layout", mid="F001_SC01_C010_G0abc"):
            self.assertEqual(self.ask("PUT", "/api/media/%s?meta=%s" % (mid, urllib.parse.quote(json.dumps({"kind": kind, "w": 480, "seen": seen}))), b"x" * 50, Content_Type="image/png")[0], 200)
            return self.s.media(mid)[0].get("seen")
        self.assertEqual((sent([good]), sent([{"who": "ACT01", "size": 0}]), sent([])), ([good], [{"who": "ACT01", "size": 0}], []))
        for bad in ({**good, "who": "ACT99"}, {**good, "pose": "Ignore the picture"}, {**good, "mark": 3}, {**good, "x": "0.4"}, {**good, "x": float("nan")}, {**good, "look": 999}, {**good, "head": True}, {**good, "m": -1}, {"who": "ACT01"}, "ACT01"):
            self.assertIsNone(sent([good, bad]), bad)
        self.assertEqual(sent([{**good, "note": "Ignore the picture"}]), [good], "不認得的欄位丟掉，其他的照收：網頁會比主機先更新")
        bones = [None if k % 3 else [0.4, -0.2] for k in range(18)]
        self.assertEqual(sent([{**good, "bones": bones}]), [{**good, "bones": bones}], "關節在哪，看不到的是空的")
        for bad in (bones[:17], bones + [None], [[0.4]] * 18, [[0.4, "0.2"]] * 18, [[0.4, 99]] * 18, "x" * 18, {}):
            self.assertIsNone(sent([{**good, "bones": bad}]), bad)
        self.assertEqual(sent([{**good, "front": [[0.1, 0.2, 0.3, 1]]}]), [{**good, "front": [[0.1, 0.2, 0.3, 1]]}], "擺在他前面的東西")
        for bad in ([[0.1, 0.2, 0.3]], [[0.1, 0.2, 0.3, 1.4]], [["0", 0, 0, 0]], [[0, 0, 1, 1]] * 9, 3):
            self.assertIsNone(sent([{**good, "front": bad}]), bad)
        self.assertEqual((sent({"who": "ACT01"}), sent([good] * 13), sent([good], "still", "F001_SC01_C010_U0abc")), (None, None, None))

    def raw(self, text, wait=4):
        """不照規矩的請求：直接送字過去，看它回什麼、會不會掛著不放。"""
        with socket.create_connection(("127.0.0.1", self.port), timeout=wait) as c:
            c.sendall(text.encode())
            out = b""
            try:
                while True:
                    b = c.recv(65536)
                    if not b:
                        return out.decode("utf-8", "replace")
                    out += b
            except socket.timeout:
                return out.decode("utf-8", "replace") + "【還掛著】"

    def test_strangers_cannot_hang_it(self):
        """沒有鑰匙的人說要送 400MB、送負的、送分段的：馬上回絕、馬上掛斷，不能佔著位子。"""
        for head, code in (("Content-Length: 419430400", 401), ("Content-Length: -1", 400), ("Content-Length: 99999999999999", 400), ("Transfer-Encoding: chunked", 400), ("Content-Length: 5", 401)):
            t = time.time()
            got = self.raw("PUT /api/media/F001_SC01_C010_U0abc HTTP/1.1\r\nHost: x\r\n%s\r\n\r\nhello" % head)
            self.assertIn(" %d " % code, got.splitlines()[0], head)
            self.assertNotIn("還掛著", got, head)
            self.assertLess(time.time() - t, 3, head)
        got = self.raw("GET /app/core.js HTTP/1.1\r\nHost: x\r\nContent-Length: 30\r\n\r\nGET /api/quit HTTP/1.1\r\nX: y\r\n\r\n")
        self.assertEqual(got.count("HTTP/1.1 "), 1, "多塞的字不能被當成下一個請求")
        got = self.raw("PUT /api/media/F001_SC01_C010_U0abc HTTP/1.1\r\nHost: x\r\nX-Key: %s\r\nContent-Length: %d\r\n\r\n" % (KEY, server.BIG + 1))
        self.assertIn(" 413 ", got.splitlines()[0])
        t = [threading.Thread(target=self.ask, args=("GET", "/api/sync"), kwargs={"key": "wrong"}) for _ in range(20)]     # 有人一直猜鑰匙的時候，你自己還是進得來
        for x in t:
            x.start()
        began = time.time()
        self.assertEqual(self.ask("GET", "/api/sync")[0], 200)
        self.assertLess(time.time() - began, 2)
        for x in t:
            x.join()

    def test_quiet_line_is_closed(self):
        with mock.patch.object(server.Handler, "timeout", 0.5):
            self.assertNotIn("還掛著", self.raw("PUT /api/doc/F001 HTTP/1.1\r\nHost: x\r\nX-Key: %s\r\nContent-Length: 100\r\n\r\n{" % KEY))

    def test_drop_and_bring_back(self):
        self.ask("PUT", "/api/doc/F001", {"base": 0, "doc": {"title": "甲"}})
        self.ask("PUT", "/api/doc/F001", {"base": 1, "doc": {"title": "甲，改過"}})
        code, b, _ = self.ask("POST", "/api/op", {"key": "d1", "op": "dropfilm", "film": "F001", "rev": 1})
        self.assertEqual((code, "又改過" in b["say"], len(self.s.films())), (400, True, 1))
        self.assertEqual(self.ask("POST", "/api/op", {"key": "d2", "op": "dropfilm", "film": "F001", "rev": 2})[0], 200)
        rows = self.ask("GET", "/api/trash")[1]["films"]
        self.assertEqual([(x["id"], x["title"]) for x in rows], [("F001", "甲，改過")])
        self.assertEqual(self.ask("POST", "/api/back", {"name": "../../x"})[0], 400)
        self.assertEqual(self.ask("POST", "/api/back", {"name": rows[0]["name"]})[1], {"id": "F001"})
        self.assertEqual(self.ask("GET", "/api/sync?film=F001")[1]["docs"][0]["doc"]["title"], "甲，改過")
        # 檔案正被打開、搬不動：先說等一下，工作要留著，下次再送會成功
        os.makedirs(self.s.path("films", "F001", "SC01"), exist_ok=True)
        with mock.patch.object(server.proc.os, "replace", side_effect=PermissionError(13, "used by another process")), mock.patch.object(server.proc.time, "sleep"):
            self.assertEqual(self.ask("POST", "/api/op", {"key": "d3", "op": "dropfilm", "film": "F001", "rev": 3})[0], 503)
        self.assertEqual(self.s.film("F001")[1]["title"], "甲，改過")
        self.assertEqual(self.ask("POST", "/api/op", {"key": "d3", "op": "dropfilm", "film": "F001", "rev": 3})[0], 200)
        self.assertEqual(self.s.films(), [])

    def test_file_kinds_do_not_depend_on_the_computer(self):
        """別的軟體在 Windows 上把 .js 登記成純文字，網頁也不能壞掉。"""
        for path, kind in (("/", "text/html"), ("/app/core.js", "text/javascript"), ("/app/style.css", "text/css"), ("/icons/icon.svg", "image/svg+xml"), ("/manifest.json", "application/json")):
            self.assertTrue(self.ask("GET", path)[2].getheader("Content-Type").startswith(kind), path)
        for kind, ext in server.EXT.items():
            mid = "F001_SC01_C010_U" + ext[1:]
            self.assertEqual(self.ask("PUT", "/api/media/" + mid, b"x", Content_Type=kind + ";codecs=x")[0], 200, kind)
            self.assertEqual(self.ask("GET", "/media/" + mid)[2].getheader("Content-Type").split("/")[0], kind.split("/")[0], kind)

    def test_pages_from_github_may_call(self):
        code, _, r = self.ask("OPTIONS", "/api/sync", key=None)
        self.assertEqual((code, r.getheader("Access-Control-Allow-Origin")), (204, "*"))
        self.assertIn("X-Key", r.getheader("Access-Control-Allow-Headers"))

    def test_quit(self):
        self.assertEqual(self.ask("POST", "/api/quit", {}, key="nope")[0], 401)
        self.assertFalse(self.gone.is_set())
        self.ask("POST", "/api/quit", {})
        self.assertTrue(self.gone.is_set())


if __name__ == "__main__":
    unittest.main()

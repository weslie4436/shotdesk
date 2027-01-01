# -*- coding: utf-8 -*-
"""雲端代錄的工人跑的那一個指令（setup/lend_cloud.py）。

把它搬到一個暫時的專案資料夾裡真的跑：裝引擎的腳本、聲音引擎是假的，其他（背景開工、在前面等、接回切塊的單子、分包、結果單）都是真的。
不會連外網，不會裝任何東西。
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "home"))
import lend  # noqa: E402

FAKE_LEND = '''# -*- coding: utf-8 -*-
"""假的聲音引擎：cut、glue、parcel 用真的，do 照 FAKE_DO 說的演。"""
import importlib.util, json, os, sys, time
_s = importlib.util.spec_from_file_location("real_lend", %r)
_m = importlib.util.module_from_spec(_s)
_s.loader.exec_module(_m)
cut, glue, parcel = _m.cut, _m.glue, _m.parcel
import proc


def do(cfg, pack, to, make=None, say=print):
    sys.modules["__main__"].PAUSE = 0                 # 測試不用真的等 20 秒再試
    how, oid = os.environ.get("FAKE_DO", "ok"), os.path.basename(pack)[len("order_"):-len(".zip")]
    keep = os.path.join(to, "back_" + oid)
    os.makedirs(keep, exist_ok=True)
    with open(os.path.join(to, "calls.txt"), "a") as f:
        f.write("do\\n")
    for k in (1, 2, 3):
        file = os.path.join(keep, "j%%d.json" %% k)
        if os.path.isfile(file):
            continue
        if how == "dead" or (how == "half" and k == 2):
            raise proc.Dead("聲音引擎沒有回應")
        if how == "slow":
            time.sleep(3)
        if how == "crash" and k == 2:
            os._exit(9)
        with open(os.path.join(keep, "X_V%%02d.wav" %% k), "wb") as f:
            f.write(bytes(range(256)) * 40)
        with open(file, "w", encoding="utf-8") as f:
            json.dump({"id": "j%%d" %% k, "media": [{"id": "X_V%%02d" %% k, "kind": "voice"}], **({"say": "唸出來是空的"} if how == "bad" and k == 3 else {})}, f, ensure_ascii=False)
        say("%%d/3 錄好" %% k)
    return parcel(keep, oid, to)
'''


@unittest.skipIf(os.name == "nt", "雲端那台是 Linux")
class LendCloudTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        t = self.root = os.path.join(self.tmp.name, "shotdesk")
        for d in ("setup", "home", "stubs/sherpa_onnx", "stubs/pypinyin", "stubs/numpy", "stubs/PIL", "bin", "got"):
            os.makedirs(os.path.join(t, d))
        shutil.copy(os.path.join(ROOT, "setup", "lend_cloud.py"), os.path.join(t, "setup"))
        for name in ("home/config.py", "home/config.default.json", "home/core.py", "home/proc.py", "app/rules.js"):      # 設定和共用的小工具用真的（只用到 Python 內建的東西）
            os.makedirs(os.path.dirname(os.path.join(t, name)), exist_ok=True)
            shutil.copy(os.path.join(ROOT, name), os.path.join(t, name))
        with open(os.path.join(t, "setup", "tools.json"), "w") as f:
            json.dump({"python": [{"name": "sherpa-onnx", "ver": "9"}, {"name": "pypinyin", "ver": "9"}]}, f)
        with open(os.path.join(t, "setup", "voice_linux.py"), "w", encoding="utf-8") as f:
            f.write("import os, sys\nopen(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'installed.txt'), 'a').write('x')\nprint('裝好了')\nsys.exit(1 if os.environ.get('FAKE_DO') == 'noinstall' else 0)\n")
        with open(os.path.join(t, "home", "lend.py"), "w", encoding="utf-8") as f:
            f.write(FAKE_LEND % os.path.join(ROOT, "home", "lend.py"))
        for d in ("sherpa_onnx", "pypinyin", "numpy", "PIL"):      # 當作套件都裝好了：不會去叫 pip
            open(os.path.join(t, "stubs", d, "__init__.py"), "w").close()
        for name in ("ffmpeg", "apt-get", "sudo", "pip"):         # 萬一它想裝東西，叫到的也是這幾支假的，而且會留下紀錄
            path = os.path.join(t, "bin", name)
            with open(path, "w") as f:
                f.write("#!/bin/sh\necho \"%s $*\" >> \"%s\"\n" % (name, os.path.join(t, "installs.txt")))
            os.chmod(path, 0o755)
        self.oid = "20270101_120000"
        self.pack = os.path.join(t, "got", "order_%s.zip" % self.oid)
        with zipfile.ZipFile(self.pack, "w") as z:
            z.writestr("order.json", json.dumps({"v": 1, "id": self.oid, "jobs": []}))
            z.writestr("media/a.wav", os.urandom(5000))
        self.nxt = os.path.join(t, "got", "next.json")
        self.want(files=["order/order_%s.zip" % self.oid])
        self.at = os.path.join(t, "out", "lend", self.oid)

    def want(self, **more):
        with open(self.pack, "rb") as f:
            h = hashlib.sha256(f.read()).hexdigest()
        with open(self.nxt, "w", encoding="utf-8") as f:
            json.dump({"v": 1, "id": self.oid, "jobs": 3, "size": os.path.getsize(self.pack), "sha256": h, **more}, f)

    def run_it(self, how="ok", wait=None, packs=None):
        env = {**os.environ, "FAKE_DO": how, "PYTHONPATH": os.path.join(self.root, "stubs"), "PATH": os.path.join(self.root, "bin") + os.pathsep + os.environ["PATH"],
               "SHOTDESK_CONFIG": os.path.join(self.root, "沒有這個檔.json")}
        args = [self.nxt] + (packs or [self.pack])
        cmd = [sys.executable, "-X", "utf8", os.path.join(self.root, "setup", "lend_cloud.py")] + args
        if wait is not None:                          # 在前面等的時間縮短，才不用真的等 8 分鐘
            cmd = [sys.executable, "-X", "utf8", "-c", "import sys; sys.path.insert(0, %r); import lend_cloud; lend_cloud.WAIT = %r; sys.exit(lend_cloud.main(*sys.argv[1:]))" % (os.path.join(self.root, "setup"), wait)] + args
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=self.root, env=env, timeout=120)
        return r.returncode, r.stdout.decode("utf-8")

    def done(self):
        with open(os.path.join(self.at, "done_%s.json" % self.oid), encoding="utf-8") as f:
            return json.load(f)

    def calls(self):
        with open(os.path.join(self.at, "calls.txt")) as f:
            return f.read().count("do")

    def files(self, text):
        return json.loads(text.splitlines()[-1])

    def test_records_and_says_what_to_hand_back(self):
        code, text = self.run_it()
        self.assertEqual(code, 0, text)
        self.assertIn("3/3 錄好", text)
        self.assertIn("=== 可以交了 ===\n錄了 3 張單子、3 段聲音，0 張沒錄成", text)
        files, done = self.files(text), self.done()
        self.assertEqual([f["as"] for f in files], ["back/back_%s_01.zip" % self.oid, "back/done_%s.json" % self.oid])
        self.assertTrue(all(f["path"].startswith(os.path.join(os.path.realpath(self.root), "out", "lend")) or f["path"].startswith(os.path.join(self.root, "out", "lend")) for f in files), "放在 out/ 底下：不會進 git，交得出去")
        p = done["packs"][0]
        with open(files[0]["path"], "rb") as f:
            whole = f.read()
        self.assertEqual((done["ok"], done["say"], done["jobs"], done["parts"], done["bad"], p["size"], p["files"]), (True, "", 3, 3, [], len(whole), ["back_%s_01.zip" % self.oid]))
        self.assertEqual(p["sha256"], hashlib.sha256(whole).hexdigest())
        with zipfile.ZipFile(files[0]["path"]) as z:
            self.assertEqual([r["id"] for r in json.loads(z.read("back.json"))["jobs"]], ["j1", "j2", "j3"])
        self.assertFalse(os.path.exists(os.path.join(self.root, "installs.txt")), "套件都在的時候不會去裝東西")
        self.assertEqual(self.run_it(), (code, text[text.index("=== 可以交了"):]), "再跑一次不會重錄，講的是同一份")
        self.assertEqual(self.calls(), 1)

        # 同一台接著錄下一趟：上一趟留下的單子和聲音清掉
        old, self.oid = self.at, "20270101_130000"
        self.pack = os.path.join(self.root, "got", "order_%s.zip" % self.oid)
        shutil.copy(os.path.join(old, "order_20270101_120000.zip"), self.pack)
        self.want(files=["order/order_%s.zip" % self.oid])
        self.at = os.path.join(self.root, "out", "lend", self.oid)
        self.assertEqual(self.run_it()[0], 0)
        self.assertEqual(os.listdir(os.path.join(self.root, "out", "lend")), [self.oid])

    def test_keeps_waiting_in_short_turns(self):
        code, text = self.run_it("slow", wait=2)
        self.assertEqual(code, 3)
        self.assertIn("=== 還在錄 ===\n同一個指令原樣再跑一次", text)
        for _ in range(20):
            code, text = self.run_it("slow", wait=2)
            if code != 3:
                break
        self.assertEqual(code, 0, text)
        self.assertEqual((self.calls(), self.done()["jobs"]), (1, 3), "後面幾次只是接著等，沒有重開")

    def test_a_damaged_order_is_not_recorded(self):
        with open(self.pack, "ab") as f:
            f.write(b"x")
        code, text = self.run_it()
        self.assertEqual(code, 1)
        self.assertIn("=== 沒錄成 ===\n原因：單子在路上壞了（大小或檢查碼對不上），這一趟沒有錄", text)
        self.assertEqual([f["as"] for f in self.files(text)], ["back/done_%s.json" % self.oid], "還是交一張結果單回去，主機才知道不用再等")
        self.assertEqual((self.done()["ok"], self.done()["packs"]), (False, []))
        self.assertFalse(os.path.exists(os.path.join(self.at, "calls.txt")))

    def test_an_order_in_pieces_is_put_back_together(self):
        parts = lend.cut(self.pack, 2000)
        self.assertGreater(len(parts), 2)
        self.want(files=["order/" + os.path.basename(p) for p in parts])
        code, text = self.run_it(packs=list(reversed(parts)))        # 順序給反了也照 next.json 的接
        self.assertEqual(code, 0, text)
        code, text = self.run_it(packs=parts[:1])
        self.assertEqual(code, 0, "接好之後再跑，不用每一塊都在")
        shutil.rmtree(self.at)
        code, text = self.run_it(packs=parts[1:])
        self.assertEqual(code, 1)
        self.assertIn("單子沒有拿齊（少了 order_%s.zip.001）" % self.oid, text)

    def test_the_engine_will_not_start(self):
        code, text = self.run_it("dead")
        self.assertEqual(code, 1)
        self.assertIn("原因：聲音引擎開不起來：聲音引擎沒有回應（已經錄好 0 張，一起交回去）", text)
        self.assertEqual((self.calls(), [f["as"] for f in self.files(text)]), (2, ["back/done_%s.json" % self.oid]), "再試一次還是不行就停")

    def test_what_was_recorded_before_it_broke_still_goes_back(self):
        code, text = self.run_it("half")
        self.assertEqual(code, 1)
        self.assertEqual([f["as"] for f in self.files(text)], ["back/back_%s_01.zip" % self.oid, "back/done_%s.json" % self.oid])
        d = self.done()
        self.assertEqual((d["ok"], d["jobs"], d["say"]), (False, 1, "聲音引擎開不起來：聲音引擎沒有回應"))

    def test_one_line_that_cannot_be_read(self):
        code, text = self.run_it("bad")
        self.assertEqual(code, 0)
        self.assertIn("1 張沒錄成", text)
        self.assertEqual(self.done()["bad"], [{"id": "j3", "say": "唸出來是空的"}])

    def test_setup_fails(self):
        code, text = self.run_it("noinstall")
        self.assertEqual(code, 1)
        self.assertIn("原因：裝聲音引擎和模型沒成功", text)

    def test_the_worker_keeps_getting_killed(self):
        code, text = self.run_it("crash", wait=60)
        self.assertEqual(code, 1, text)
        self.assertIn("原因：雲端那台錄到一半一直被中斷，試了 3 次都沒錄完（已經錄好 1 張，一起交回去）", text)
        self.assertEqual((self.calls(), self.done()["ok"], [f["as"] for f in self.files(text)]), (3, False, ["back/back_%s_01.zip" % self.oid, "back/done_%s.json" % self.oid]))

    def test_picks_up_when_the_machine_was_taken_away(self):
        """錄到一半整台被收走（背景那支和等它的那支都不見了）：同一個指令再跑一次，從沒錄的接下去。"""
        code, text = self.run_it("slow", wait=5)
        self.assertEqual(code, 3, text)
        with open(os.path.join(self.at, "state.json")) as f:
            pid = json.load(f)["pid"]
        os.kill(pid, 9)
        for _ in range(50):
            try:
                os.kill(pid, 0)
                time.sleep(0.1)
            except OSError:
                break
        code, text = self.run_it()
        self.assertEqual(code, 0, text)
        self.assertEqual((self.calls(), self.done()["jobs"], self.done()["ok"]), (2, 3, True))

    def test_wrong_arguments(self):
        self.assertEqual(self.run_it(packs=[os.path.join(self.root, "沒有這個檔")])[0], 2)
        with open(self.nxt, "w") as f:
            f.write('{"id": "../../x"}')
        code, text = self.run_it()
        self.assertEqual(code, 1)
        self.assertIn("單號不對", text)
        self.assertFalse(os.path.exists(os.path.join(self.root, "out")))

    def test_the_sheet_and_the_program_agree(self):
        """工人照的那份說明，講的指令和三種結尾要跟程式印的一樣。"""
        with open(os.path.join(ROOT, "setup", "lend_cloud.md"), encoding="utf-8") as f:
            sheet = f.read()
        with open(os.path.join(ROOT, "setup", "lend_cloud.py"), encoding="utf-8") as f:
            code = f.read()
        for word in ("python3 setup/lend_cloud.py", "=== 還在錄 ===", "=== 可以交了 ===", "=== 沒錄成 ===", "back/done_"):
            self.assertIn(word, sheet)
            self.assertIn(word, code)
        self.assertIn("order/next.json", sheet)
        self.assertNotRegex(sheet + code, r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|trig_[0-9A-Za-z]{10,}", "信箱頁和雲端工作的號碼不能寫進這個公開的專案")


if __name__ == "__main__":
    unittest.main()

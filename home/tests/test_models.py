# -*- coding: utf-8 -*-
"""每個位子用哪一顆模型：清單對不對、換了有沒有真的換、自己的檔和網址認不認得、少了講不講得清楚。檔案都是假的，只有檔頭是真的格式。"""
import http.server
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.parse
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config  # noqa: E402
import graph  # noqa: E402
import models  # noqa: E402
import proc  # noqa: E402
import fakes  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HF = "https://huggingface.co/"
# 每一家的檔頭裡認得出來的零件（真的檔案讀出來的），前面加 model.diffusion_model. 的也有人這樣存
HEADS = {
    "klein4": {"double_stream_modulation_img.lin.weight": [18432, 3072], "txt_in.weight": [3072, 7680]},
    "klein9": {"model.diffusion_model.double_stream_modulation_img.lin.weight": [24576, 4096], "model.diffusion_model.txt_in.weight": [4096, 12288]},
    "qwen21": {"txt_in.text_norm.weight": [4096], "transformer_blocks.0.attn.to_q.weight": [8, 8]},
    "qwen25": {"txt_norm.weight": [3584], "__index_timestep_zero__": [0]},
    "fl": {"video_patch_proj.weight": [8, 8], "condition_proj.weight": [8, 8]},
    "encoder": {"visual.deepstack_merger_list.0.norm.weight": [8], "model.layers.49.self_attn.q_proj.weight": [8, 8]},
}


def packed(head):
    """只有檔頭的檔。"""
    text = json.dumps({k: {"dtype": "I8", "shape": s, "data_offsets": [0, 0]} for k, s in head.items()}).encode()
    return struct.pack("<Q", len(text)) + text


def base_not_in(f, files):
    return models.base(f) not in {x["name"] for x in files}


class Hub(http.server.BaseHTTPRequestHandler):
    """假的 Hugging Face：files 是有的檔，寫數字的是要登入。whole 是不理「只要一段」的那種。"""
    files, whole, asked = {}, False, []

    def do_GET(self):
        self.asked.append(self.headers.get("Range"))
        b = self.files.get(urllib.parse.unquote(self.path), 401)
        code = b if isinstance(b, int) else 200 if self.whole else 206
        if code == 206:
            lo, hi = self.headers["Range"][6:].split("-")
            b = b[int(lo):int(hi) + 1]
        self.send_response(code)
        self.send_header("Content-Length", str(0 if isinstance(b, int) else len(b)))
        self.end_headers()
        self.wfile.write(b"" if isinstance(b, int) else b)

    def log_message(self, *a):
        pass


class ModelsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hub = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Hub)
        threading.Thread(target=cls.hub.serve_forever, daemon=True).start()
        cls.old = os.environ.get("HF_ENDPOINT")
        os.environ["HF_ENDPOINT"] = "http://127.0.0.1:%d" % cls.hub.server_port

    @classmethod
    def tearDownClass(cls):
        cls.hub.shutdown()
        cls.hub.server_close()
        os.environ.pop("HF_ENDPOINT") if cls.old is None else os.environ.update(HF_ENDPOINT=cls.old)

    def setUp(self):
        Hub.files, Hub.whole, Hub.asked = {}, False, []
        self.tmp = tempfile.TemporaryDirectory()
        self.file = os.path.join(self.tmp.name, "config.json")
        with open(self.file, "w", encoding="utf-8") as f:
            json.dump({"base": self.tmp.name, "server": {"key": "abc"}, "voice": {"備註": "不要動我"}}, f, ensure_ascii=False)
        self.cfg, self.t = config.load(self.file), models.table()
        models._getting = None

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, name, head, key="still"):
        """在那個位子的資料夾放一個只有檔頭的檔。"""
        p = self.cfg.path("models", models.role(self.t, key)["to"], name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(packed(head))
        return p

    def bad(self, key, text):
        with self.assertRaises(models.Bad) as e:
            models.choose(self.cfg, key, text)
        return str(e.exception)

    # -------------------------------------------------------- 清單
    def test_table(self):
        """清單自己要對得起來：每個檔有主、每個授權查得到、每個位子有得選、預設的那幾顆真的在清單上。"""
        t, sets = self.t, {s["key"]: s for s in self.t["sets"]}
        self.assertEqual(len(sets), len(t["sets"]))
        for f in t["files"]:
            self.assertIn(f["set"], sets)
            self.assertIn(f["lic"], t["licenses"])
            self.assertTrue(f.get("ollama") or f.get("to") is not None, f["what"])
        for s in t["sets"]:
            self.assertTrue([f for f in t["files"] if f["set"] == s["key"]], s["key"])
            self.assertTrue(all(models.role(t, k) for k in s.get("for", [])), s["key"])
            if "still" in s.get("for", []):
                self.assertIn(s["like"], graph.STILL)
                self.assertTrue(s["looks"])
                self.assertEqual(s["for"], list(models.STILLS))                  # 看構圖和正式，能坐的一樣
        for x in t["roles"] + t["sets"]:
            for r in x.get("looks") or []:
                re.compile(r)
        with open(config.DEFAULT, encoding="utf-8") as f:
            self.assertEqual(sorted(json.load(f)["models"]), sorted(r["key"] for r in t["roles"]))
        for r in t["roles"]:
            self.assertTrue(models.fits(t, r["key"], self.cfg["models"][r["key"]]), r["key"])
            self.assertTrue(r["name"] and r["why"])

    # -------------------------------------------------------- 換一顆
    def test_choose(self):
        """選了就寫進設定檔，別的設定一個字都不動；引擎拿到的檔名跟著換。"""
        models.choose(self.cfg, "still", "klein9")
        models.choose(self.cfg, "encoder", "enc8")
        models.choose(self.cfg, "ref", "alt")
        with open(self.file, encoding="utf-8") as f:
            now = json.load(f)
        self.assertEqual((now["models"], now["server"], now["voice"]), ({"still": "klein9", "encoder": "enc8", "ref": "alt"}, {"key": "abc"}, {"備註": "不要動我"}))
        n = models.names(self.cfg)
        self.assertIn("9b", n["still"]["model"])
        self.assertIn("ref", n["ref"])
        self.assertNotEqual(n["ref"], n["fl"])
        self.assertEqual(models.names(config.load(self.file)), n)                     # 重開之後還是你選的
        self.assertEqual(self.bad("fl", "alt"), "「Singularity V3」不是給這個位子用的")
        self.assertEqual(self.bad("fl", ""), "還沒填")
        self.assertEqual(self.bad("什麼", "main"), "沒有這個位子")

    def test_by_hand(self):
        """用記事本改設定檔，不用重開就算數；改到一半格式壞了先照舊的，也不會被蓋掉。"""
        with open(self.file, "w", encoding="utf-8-sig") as f:
            f.write('{"base": %s, "models": {"writer": "gemma26"}}' % json.dumps(self.tmp.name))
        self.assertEqual(models.pick(self.cfg, "writer")["value"], "gemma26")
        self.assertEqual(models.pick(self.cfg, "still")["value"], "klein4")           # 沒寫的照預設
        with open(self.file, "w", encoding="utf-8") as f:
            f.write('{"models": {"writer": ')
        self.assertEqual(models.pick(self.cfg, "writer")["value"], "gemma26")
        self.assertIn("格式壞了，先修好才能換", self.bad("writer", "gemma12"))
        with open(self.file, encoding="utf-8") as f:
            self.assertEqual(f.read(), '{"models": {"writer": ')

    # -------------------------------------------------------- 自己的檔、網址、名字
    def test_own_still(self):
        """自己放的靜圖模型：看檔頭認出是哪一家，就用那一家的做法和零件；認不出來講得出為什麼。"""
        like = {"klein4": "flux2", "klein9": "flux2", "qwen21": "qwen21", "qwen25": "qwen25"}
        for code, kind in like.items():
            self.put("我改的-%s.safetensors" % code, HEADS[code])
            models.choose(self.cfg, "still", "F:\\抓下來\\我改的-%s.safetensors" % code)
            n = models.names(self.cfg)["still"]
            self.assertEqual((n["like"], n["model"]), (kind, "我改的-%s.safetensors" % code))
            self.assertEqual(n["encoder"], next(f["path"] for f in self.t["files"] if f["set"] == code and f["as"] == "reader").split("/")[-1], code)
            g, size = graph.still(models.names(self.cfg), {"prompt": "x", "size": (800, 1440), "refs": ["a.png"], "seed": 1, "count": 1, "prefix": "s"})
            self.assertEqual(next(x["inputs"]["unet_name"] for x in g.values() if x["class_type"] == "UNETLoader"), n["model"])
            self.assertIn("還沒抓齊", models.trouble(self.cfg, "still"))                # 那一家的讀取器還沒有
        self.put("怪.safetensors", {"blocks.0.weight": [1]})
        said = self.bad("still", "怪.safetensors")
        self.assertIn("看不出 怪.safetensors 是哪一家的靜圖模型。接得上的有 FLUX.2 klein 4B、", said)
        self.assertIn("資料夾裡沒有 沒有.safetensors。先把檔案放進 ", self.bad("still", "沒有.safetensors"))
        self.assertEqual(models.pick(self.cfg, "still")["value"], "我改的-qwen25.safetensors")     # 不能用的不會寫進去

    def test_own_video(self):
        """影片和讀取器：不像 H3 的只提醒，不擋；像的列出來給你選。"""
        self.put("mine-h3.safetensors", HEADS["fl"], "fl")
        self.put("other.safetensors", {"blocks.0.weight": [1]}, "fl")
        self.put("my-reader.safetensors", HEADS["encoder"], "encoder")
        rows = {r["key"]: r for r in models.options(self.cfg)["roles"]}
        self.assertEqual([[x["v"] for x in rows[k]["list"] if x["own"]] for k in ("fl", "ref", "encoder", "still")], [["mine-h3.safetensors"], ["mine-h3.safetensors"], ["my-reader.safetensors"], []])
        models.choose(self.cfg, "fl", "other.safetensors")
        models.choose(self.cfg, "encoder", "my-reader.safetensors")
        rows = {r["key"]: r for r in models.options(self.cfg)["roles"]}
        self.assertIn("看起來不像 H3 的影片模型", rows["fl"]["note"])
        self.assertEqual((rows["encoder"]["note"], models.trouble(self.cfg, "fl"), models.trouble(self.cfg, "encoder")), ("", "", ""))
        os.remove(self.cfg.path("models", "diffusion_models", "other.safetensors"))
        self.assertIn("首尾幀影片：找不到你指定的 other.safetensors，它要放在 ", models.trouble(self.cfg, "fl"))

    def test_address(self):
        """貼 Hugging Face 的檔案網址：整理成抓得下來的樣子，抓好之後認得就是它；貼錯的講得出怎麼貼。"""
        models.choose(self.cfg, "still", HF + "someone/thing/blob/main/a%20b/my%20klein.safetensors?download=true")
        p = models.pick(self.cfg, "still")
        self.assertEqual((p["value"], p["name"]), (HF + "someone/thing/resolve/main/a%20b/my%20klein.safetensors", "my klein.safetensors"))
        self.assertEqual({k: p["files"][0][k] for k in ("repo", "rev", "path", "to")}, {"repo": "someone/thing", "rev": "main", "path": "a b/my klein.safetensors", "to": "diffusion_models"})
        self.assertIn("靜圖選的是 my klein.safetensors，還沒抓齊", models.trouble(self.cfg, "still"))
        self.put("my klein.safetensors", HEADS["klein9"])
        self.assertEqual(models.names(self.cfg)["still"]["like"], "flux2")
        mine = [x for x in next(r for r in models.options(self.cfg)["roles"] if r["key"] == "still")["list"] if x["own"]]
        self.assertEqual([(x["v"], x["name"], x["have"]) for x in mine], [(p["value"], "my klein.safetensors", False)])      # 同一顆只列一次；讀取器還沒抓，所以還不算有
        self.assertEqual(len(Hub.asked), 1)
        self.assertIn("這是整個專案的頁面", self.bad("still", HF + "someone/thing"))
        self.assertIn("這是整個專案的頁面", self.bad("still", HF + "someone/thing/tree/main"))
        self.assertEqual(self.bad("still", HF + "someone/thing/blob/main/readme.md"), "這個網址不是 .safetensors 檔")
        self.assertIn("引擎讀不了 .gguf", self.bad("still", HF + "someone/thing/blob/main/x-Q4.gguf"))
        self.assertIn("只認得 Hugging Face 的檔案網址", self.bad("still", "https://example.com/x.safetensors"))

    def test_look_before_download(self):
        """貼網址的時候先看遠端的檔頭：不是靜圖模型就當場講，不用等抓完；看不到（要登入、斷網）的先收。"""
        at = HF + "someone/thing/resolve/main/"
        Hub.files = {"/someone/thing/resolve/main/%s.safetensors" % k: v for k, v in {"nine": packed(HEADS["klein9"]) + bytes(5000), "video": packed(HEADS["fl"]), "junk": b"<html>" + bytes(5000), "gone": 404, "locked": 401}.items()}
        for whole in (False, True):
            Hub.whole = whole
            self.assertEqual(models.tidy(self.cfg, "still", at + "nine.safetensors"), at + "nine.safetensors")
            for name in ("video", "junk"):
                self.assertIn("看不出 %s.safetensors 是哪一家的靜圖模型" % name, self.bad("still", at + name + ".safetensors"))
        self.assertTrue(all(re.match(r"bytes=\d+-\d+$", x) for x in Hub.asked))         # 只要一小段，不會把整個檔抓下來
        self.assertIn("沒有這個檔", self.bad("still", at + "gone.safetensors"))
        self.assertEqual(models.tidy(self.cfg, "still", at + "locked.safetensors"), at + "locked.safetensors")
        with mock.patch.dict(os.environ, HF_ENDPOINT="http://127.0.0.1:9"):
            self.assertEqual(models.tidy(self.cfg, "still", at + "junk.safetensors"), at + "junk.safetensors")
        self.assertEqual(models.pick(self.cfg, "still")["value"], "klein4")

    # -------------------------------------------------------- 給「3 下載模型」用的
    def test_take(self):
        """打的字：代號、網址、名字混著打也行。看得出放哪裡就換，看不出就回要問什麼，看不懂的講出來。"""
        got = models.take(self.cfg, " Small，klein9  turbo ollama run someone/x:7b nope")
        both = [{"key": "rough", "name": "看構圖的靜圖"}, {"key": "still", "name": "正式的靜圖"}]
        self.assertEqual(got, {"sets": ["turbo"], "say": ["首尾幀影片、參考圖影片換成 H3 小一號", "本地副導換成 someone/x:7b"], "ask": [{"text": "klein9", "seats": both}], "bad": got["bad"]})      # 靜圖有兩格，要放哪格問你
        self.assertIn("沒有「nope」這一組，有的是 video、main、small", got["bad"][0])
        with open(self.file, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["models"], {"fl": "small", "ref": "small", "writer": "someone/x:7b"})
        at = HF + "someone/thing/resolve/main/"
        Hub.files = {"/someone/thing/resolve/main/%s.safetensors" % k: packed(v) for k, v in {"still": HEADS["klein4"], "video": HEADS["fl"], "read": HEADS["encoder"], "odd": {"x": [1]}}.items()}

        def ask(text):
            got = models.take(self.cfg, text)
            return [s["key"] for q in got["ask"] for s in q["seats"]] or got["say"] + got["bad"]
        self.assertEqual(ask(at + "still.safetensors"), ["rough", "still"])                     # 認得出是靜圖，只問哪一格
        self.assertEqual(ask(at + "read.safetensors"), ["影片的文字讀取器換成 read.safetensors"])
        self.assertEqual(ask(at + "video.safetensors"), ["fl", "ref"])
        self.assertEqual(ask(at + "odd.safetensors"), ["fl", "ref", "encoder"])                  # 靜圖一定認得出來，所以不會問要不要放靜圖
        self.assertEqual(ask(at + "locked.safetensors"), ["fl", "ref", "encoder", "rough", "still"])
        self.assertEqual(ask(HF + "someone/thing-GGUF/blob/main/x-Q4.gguf"), ["本地副導換成 hf.co/someone/thing-GGUF:x-Q4.gguf"])
        self.assertIn("引擎讀不了 .gguf", ask("x-Q4.gguf")[0])
        self.assertIn("資料夾裡沒有 沒有.safetensors", ask("沒有.safetensors")[0])
        self.assertIn("只認得 Hugging Face 的檔案網址", ask("https://example.com/x.safetensors")[0])
        f = next(f for f in self.t["files"] if f["set"] == "main" and f["as"] == "ref")           # 貼的就是清單上那個檔：只換它本來那個位子
        self.assertEqual(ask(HF + "%s/blob/main/%s" % (f["repo"], f["path"])), ["參考圖影片換成 H3 主線"])
        f = next(f for f in self.t["files"] if f["set"] == "qwen21" and f["as"] == "model")       # 清單上的靜圖模型：一樣問哪一格
        self.assertEqual(ask(HF + "%s/blob/main/%s" % (f["repo"], f["path"])), ["rough", "still"])
        self.assertEqual([models.pick(self.cfg, k)["value"] for k in ("fl", "ref")], ["small", "main"])

    def test_need(self):
        """要抓哪些檔：一定要的、你選的、再加指定的那幾組。共用的檔只列一次，清單上沒有的照網址抓。"""
        n = models.need(self.cfg)
        self.assertEqual((n["sets"], n["bad"]), (["video", "acting", "voice", "check", "main", "enc4", "klein4", "gemma12"], []))
        self.assertEqual(len({f["key"] for f in n["files"]}), len(n["files"]))
        self.assertAlmostEqual(sum(f["gb"] for f in n["files"]), 86.1, 0)                        # 兩格靜圖選同一顆，只抓一份
        self.assertFalse(any(f["have"] for f in n["files"]))
        for f in n["files"]:
            self.assertEqual(bool(f["ollama"]), not f["to"])
            self.assertTrue(f["ollama"] or f["url"] or f["repo"] and (f["path"] and f["name"] or f["match"]), f)
        fakes.stock(self.cfg)
        self.assertTrue(all(f["have"] for f in models.need(self.cfg)["files"]))
        more = models.need(self.cfg, ["turbo"])
        self.assertEqual((more["sets"][:5], len(more["files"]) - len(n["files"])), (["video", "acting", "voice", "check", "turbo"], 2))
        self.assertEqual([f["what"] for f in models.need(self.cfg, ["turbo"], True)["files"]], [f["what"] for f in self.t["files"] if f["set"] == "turbo"])
        # 清單上沒有的：先抓那一顆，抓好看得到檔頭，再補它要配的零件
        models.choose(self.cfg, "still", HF + "someone/thing/resolve/v2/a%20b/my.safetensors")
        f = models.need(self.cfg)["files"]
        mine = next(x for x in f if x["name"] == "my.safetensors")
        self.assertEqual({k: mine[k] for k in ("repo", "rev", "path", "to", "have")}, {"repo": "someone/thing", "rev": "v2", "path": "a b/my.safetensors", "to": self.cfg.path("models", "diffusion_models"), "have": False})
        self.put("my.safetensors", HEADS["qwen21"])
        extra = [x["name"] for x in models.need(self.cfg)["files"] if x["name"] not in {y["name"] for y in f}]
        self.assertEqual(extra, [models.base(x) for x in self.t["files"] if x["set"] == "qwen21" and x["as"] != "model" and base_not_in(x, f)])
        self.assertTrue(extra)
        # 自己放的檔不見了：講出來，不會叫它去抓
        self.put("gone.safetensors", HEADS["fl"], "fl")
        models.choose(self.cfg, "fl", "gone.safetensors")
        os.remove(self.cfg.path("models", "diffusion_models", "gone.safetensors"))
        n = models.need(self.cfg)
        self.assertEqual((len(n["bad"]), "gone.safetensors" in n["bad"][0], any(x["name"] == "gone.safetensors" for x in n["files"])), (1, True, False))

    def test_line(self):
        """「3 下載模型」真的這樣叫它：另外開一個 Python，資料夾不幫它加，回來的是一行 JSON。"""
        def run(*a):
            r = subprocess.run([sys.executable, "-I", "-X", "utf8", os.path.join(ROOT, "home", "models.py"), *a], capture_output=True, encoding="utf-8", env={**os.environ, "SHOTDESK_CONFIG": self.file})
            self.assertEqual((r.returncode, r.stderr, r.stdout.count("\n")), (0, "", 1))
            return json.loads(r.stdout)
        text = "\n".join(run("show")["lines"])
        for want in ("*main ", "*enc4 ", "*klein4 ", "*gemma12", " turbo ", "FLUX.2 klein 9B　要先登入來源網頁"):
            self.assertIn(want, text)
        got = run("take", "klein9", "small")
        self.assertEqual((got["say"], [q["key"] for q in got["ask"][0]["seats"]]), (["首尾幀影片、參考圖影片換成 H3 小一號"], ["rough", "still"]))
        self.assertEqual(run("choose", "rough", "klein9")["say"], "看構圖的靜圖換成 FLUX.2 klein 9B")
        self.assertIn("*klein9", "\n".join(run("show")["lines"]))
        self.assertEqual(run("choose", "fl", "small"), {"say": "首尾幀影片換成 H3 小一號", "bad": ""})
        self.assertIn("不是給這個位子用的", run("choose", "fl", "klein4")["bad"])
        self.assertEqual(run("only", "swap")["sets"], ["swap"])
        self.assertEqual((run("need", "nope")["files"], "沒有「nope」這一組" in run("need", "nope")["bad"][0]), ([], True))

    def test_page_says_the_same(self):
        """說明頁的清單是手寫的：代號、大小、哪一顆是預設、哪幾顆要登入、授權那句話，要跟這份對得上。"""
        with open(os.path.join(ROOT, "docs", "setup.html"), encoding="utf-8") as f:
            page = f.read()
        rows = {m[0]: m[1] for m in re.findall(r'<tr><td class="mono nw">(\w+)</td>(.*?)</tr>', page, re.S)}
        sets = {s["key"]: s for s in self.t["sets"] if s["when"] != "must"}
        self.assertEqual(list(rows), list(sets))
        with open(config.DEFAULT, encoding="utf-8") as f:
            now = set(json.load(f)["models"].values())
        for k, row in rows.items():
            files = [f for f in self.t["files"] if f["set"] == k]
            size = [float(x) for x in re.findall(r"[\d.]+", re.search(r'data-l="大小" class="nw">([^<]+) GB', row)[1])]
            self.assertAlmostEqual(sum(size), sum(f["gb"] for f in files), 1, k)
            self.assertEqual(("現在放的" in row, "要先登入" in row), (k in now, any(f.get("login") for f in files)), k)
        for k in ("flux_nc", "kommunity", "qwen_nc", "breeze2", "funasr"):
            self.assertIn(self.t["licenses"][k]["name"], page)
            for say in filter(None, re.split("[。；]", self.t["licenses"][k]["say"])):
                self.assertIn(say, page, k)
        self.assertIn("86 GB", page)
        self.assertEqual(round(sum(f["gb"] for f in models.need(self.cfg)["files"])), 86)

    def test_same_name(self):
        """貼的就是清單上那一顆，記成代號；別人的檔跟清單上的同名，存的時候前面加作者，不會互相蓋掉。"""
        f = next(f for f in self.t["files"] if f["set"] == "klein9" and f["as"] == "model")
        self.assertEqual(models.tidy(self.cfg, "still", HF + "%s/blob/main/%s" % (f["repo"], f["path"])), "klein9")
        self.assertEqual(models.tidy(self.cfg, "still", models.base(f)), "klein9")
        self.assertEqual(models.tidy(self.cfg, "writer", "gemma4:12b"), "gemma12")
        models.choose(self.cfg, "still", HF + "someone/mod/resolve/main/%s" % models.base(f))
        self.assertEqual(models.names(self.cfg)["still"]["model"], "someone-" + models.base(f))

    def test_writer(self):
        for text, want in {"gemma26": "gemma26", " ollama run someone/gemma-mod:12b ": "someone/gemma-mod:12b", "https://ollama.com/library/qwen3.6": "qwen3.6:latest", "https://ollama.com/someone/thing": "someone/thing:latest",
                           HF + "someone/thing-GGUF": "hf.co/someone/thing-GGUF:latest", HF + "someone/thing-GGUF/blob/main/thing-Q4_K_M.gguf": "hf.co/someone/thing-GGUF:thing-Q4_K_M.gguf", "hf.co/someone/thing-GGUF:Q4_K_M": "hf.co/someone/thing-GGUF:Q4_K_M"}.items():
            self.assertEqual(models.tidy(self.cfg, "writer", text), want)
        self.assertIn("看不懂這個名字", self.bad("writer", "幫我選 一顆"))
        models.choose(self.cfg, "writer", "hf.co/someone/thing-GGUF:Q4_K_M")
        self.assertEqual(models.writer(self.cfg), "hf.co/someone/thing-GGUF:Q4_K_M")
        self.assertIn("本地副導選的是 hf.co/someone/thing-GGUF:Q4_K_M，還沒抓齊", models.trouble(self.cfg, "writer"))
        for at in (("manifests-v2", "ollama.com", "library", "gemma4", "12b"), ("manifests", "registry.ollama.ai", "someone", "small", "latest"), ("manifests-v2", "hf.co", "someone", "thing-GGUF", "Q4_K_M")):
            p = self.cfg.path("models", "ollama", *at)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "w").close()
        self.assertEqual((models.installed(self.cfg), models.trouble(self.cfg, "writer")), (["gemma4:12b", "hf.co/someone/thing-GGUF:Q4_K_M", "someone/small:latest"], ""))
        r = next(r for r in models.options(self.cfg)["roles"] if r["key"] == "writer")
        self.assertEqual([(x["v"], x["have"]) for x in r["list"]], [("gemma12", True), ("gemma26", False), ("qwen9", False), ("hf.co/someone/thing-GGUF:Q4_K_M", True), ("someone/small:latest", True)])

    def test_wrong_in_file(self):
        """設定檔手動打錯：不會當掉，講得出是哪個位子、打了什麼，網頁上也看得到。"""
        with open(self.file, "w", encoding="utf-8") as f:
            json.dump({"base": self.tmp.name, "models": {"still": "kelin4", "writer": 3}}, f)
        self.assertEqual(models.trouble(self.cfg, "still"), "正式的靜圖：「kelin4」不在清單上，也不是檔名。到進階設定換一顆")
        self.assertIn("本地副導：「3」不在清單上", models.trouble(self.cfg, "writer"))
        r = models.options(self.cfg)["roles"]
        self.assertEqual([x for x in r if x["key"] == "still"][0]["list"][-1]["v"], "kelin4")
        self.assertEqual(models.names(self.cfg)["still"]["model"], "")

    # -------------------------------------------------------- 從網頁叫電腦去抓
    def test_fetch(self):
        """按「現在抓」：開的是「3 下載模型」那支，抓的時候看得到進度，不會開第二個，抓不成講得出原因。"""
        class Shell:
            returncode = None

            def poll(self):
                return self.returncode
        self.assertEqual(models.download(self.cfg), {"on": False})
        with mock.patch.object(models.subprocess, "Popen", return_value=Shell()) as start:
            models.fetch(self.cfg)
            line = start.call_args[0][0]
            self.assertEqual((os.path.basename(line[-2]), line[-1], os.path.isfile(line[-2])), ("models.ps1", "-Yes", True))
            self.assertEqual(start.call_args[1]["creationflags"], proc.HIDE)
            self.assertEqual(models.download(self.cfg), {"on": True})
            with self.assertRaises(models.Bad):
                models.fetch(self.cfg)
            self.assertEqual(start.call_count, 1)
        logs = self.cfg.path("logs")
        os.makedirs(logs)
        with open(os.path.join(logs, "download.json"), "w", encoding="utf-8") as f:
            json.dump({"name": "首尾幀版", "got": 5, "bytes": 10, "speed": 2, "at": "x"}, f)
        self.assertEqual(models.download(self.cfg), {"on": True, "name": "首尾幀版", "got": 5, "bytes": 10, "speed": 2})
        with open(os.path.join(logs, "models-1.log"), "w", encoding="utf-8") as f:
            f.write("01:02:03 [可以] a\n01:02:04 [不行] 「FLUX 9B」要先登入\n")
        os.utime(os.path.join(logs, "download.json"), (time.time() - 100, time.time() - 100))
        models._getting.returncode = 1
        self.assertEqual(models.download(self.cfg), {"on": False, "say": "「FLUX 9B」要先登入"})
        models._getting.returncode = 0
        self.assertEqual(models.download(self.cfg)["say"], "都抓好了")
        with mock.patch.object(models.subprocess, "Popen", side_effect=FileNotFoundError("x")):
            with self.assertRaises(models.Bad):
                models.fetch(self.cfg)
        with mock.patch.object(models.subprocess, "Popen", return_value=Shell()) as start:             # 快速預覽那種要用才抓的，只抓那一組
            models._getting.returncode = 0
            models.fetch(self.cfg, ["flash"])
            self.assertEqual(start.call_args[0][0][-3:], ["-Yes", "-Set", "flash"])
            for bad in (["flush"], ["flash -List"], [""]):
                with self.assertRaises(models.Bad):
                    models.fetch(self.cfg, bad)
        self.assertEqual({x["v"]: (x["gb"], x["have"]) for x in models.options(self.cfg)["later"] if x["v"] in ("flash", "turbo")}, {"flash": (32.4, False), "turbo": (4.0, False)})


if __name__ == "__main__":
    unittest.main()

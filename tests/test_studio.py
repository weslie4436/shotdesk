# -*- coding: utf-8 -*-
"""建棚腳本裡不用 Blender 的部分：機位的算法、材質清單、把光洗成手機照片、深度和遮罩。

真的蓋起來、拍出來對不對，要有 Blender 才能驗，寫在 knowledge/studio.md。
"""
import ast
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "blender"))
import numpy as np

import get
import phone
import table

S = table.spec()
CAMS = {c["id"]: c for c in S["cams"]}


class Table(unittest.TestCase):
    def test_looks_at_the_middle(self):
        for c in CAMS.values():
            x, y, z = table.pixel(c, c["look"], 480, 864)
            self.assertTrue(abs(x - 240) < 1e-6 and abs(y - 432) < 1e-6 and z > 0, c["id"])

    @unittest.skipUnless(shutil.which("node"), "沒有 node")
    def test_same_as_the_page(self):
        """同一個點，網頁的灰模和這裡算出來要落在同一格，不然空景跟站位對不起來。"""
        js = """const vm=require("vm"),fs=require("fs"),w={};w.window=w;const c=vm.createContext(w);
for(const f of ["specs/studio.js","app/rules.js","app/core.js","app/previz.js"])vm.runInContext(fs.readFileSync(f,"utf8"),c);
const out={};for(const k of w.SD_STUDIO.cams)out[k.id]=PTS.map(p=>w.SD.PV.project(k,480,864,p));console.log(JSON.stringify(out))"""
        pts, n = [[0, 0.05, 1.2], [-1.0, -0.9, 0.74], [1.3, 1.6, 2.0], [4.0, 1.0, 1.0], [3.4, -0.5, 0.3]], 0
        r = subprocess.run(["node", "-e", js.replace("PTS", json.dumps(pts))], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr[-600:])
        for k, got in json.loads(r.stdout).items():
            for p, g in zip(pts, got):
                x, y, z = table.pixel(CAMS[k], p, 480, 864)
                if z > 0.05:
                    n += 1
                    self.assertTrue(abs(x - g["x"]) < 0.01 and abs(y - g["y"]) < 0.01 and abs(z - g["z"]) < 0.001, (k, p, (x, y), g))
        self.assertGreater(n, 20)

    def test_boards_are_the_right_way_up(self):
        """留白的螢幕要後製貼字，四個角的順序錯了，字會反過來。"""
        n = {}
        for c in CAMS.values():
            for b in phone.card(S, c, 480, 864)["blank"]:
                a, r, d, l = b["corners"]
                n[c["id"]] = n.get(c["id"], 0) + 1
                self.assertTrue(a[0] < r[0] and l[0] < d[0] and a[1] < l[1] and r[1] < d[1], (c["id"], b))
        self.assertEqual(n.get("F"), 2)                                                    # 置物櫃上的兩張名牌
        self.assertEqual((n.get("A2"), n.get("B")), (1, 1))                                # 背景螢幕

    def test_back_of_a_board_does_not_count(self):
        """鏡頭在板子後面的時候，不能叫人往那裡貼字"""
        p, c = next(p for p in S["parts"] if p.get("blank") and p["at"][0] > 0), CAMS["A2"]
        self.assertGreater(phone.seen(S, c, p, 480, 864, None), 0.5)
        behind = dict(c, pos=[p["at"][0], p["at"][1] + 2, p["at"][2]], look=p["at"])
        self.assertEqual(phone.seen(S, behind, p, 480, 864, None), 0)

    def test_name_plates_cannot_be_seen_from_the_studio(self):
        """從側面那台看進更衣室，置物櫃的名牌被門框擋住：視線穿過牆的那一點不在門洞裡"""
        eye, (lo, hi), wall = CAMS["C"]["pos"], S["gap"]["y"], S["side"]["x"][1]
        for p in S["parts"]:
            if p["name"].startswith("名牌"):
                t = (wall - eye[0]) / (p["at"][0] - eye[0])
                self.assertFalse(lo < eye[1] + (p["at"][1] - eye[1]) * t < hi, p["at"])

    def test_hidden_board_is_left_out(self):
        near = np.full((432, 240), 0.5, np.float32)                                        # 鏡頭前面擋著一片東西
        self.assertEqual(phone.card(S, CAMS["F"], 480, 864, near)["blank"], [])
        self.assertEqual(len(phone.card(S, CAMS["F"], 480, 864, near + 9)["blank"]), 2)


def outline(p):
    """從上面看，一件東西的四個角"""
    q, a, b = math.radians(p.get("turn", 0)), p["size"][0] / 2, p["size"][1] / 2
    return [(p["at"][0] + x * math.cos(q) - y * math.sin(q), p["at"][1] + x * math.sin(q) + y * math.cos(q)) for x, y in ((-a, -b), (a, -b), (a, b), (-a, b))]


def touch(P, Q):
    """兩個四邊形有沒有疊到：找得到一條線把它們分開，就是沒有"""
    for A in (P, Q):
        for (x0, y0), (x1, y1) in zip(A, A[1:] + A[:1]):
            n = (y1 - y0, x0 - x1)
            a, b = ([x * n[0] + y * n[1] for x, y in V] for V in (P, Q))
            if max(a) <= min(b) + 1e-9 or max(b) <= min(a) + 1e-9:
                return False
    return True


def blocked(parts):
    """櫃門、抽屜拉開要的那塊地方，有什麼擋著"""
    out = []
    for p in parts:
        if "opens" not in p:
            continue
        (x, y, z), (a, b, c), (dx, dy) = p["at"], p["size"], p["opens"]
        k = 0.015                                                                           # 門片比櫃子窄一點；貼在門上的名牌、門縫不算擋住
        w, d = (a - 2 * k, abs(dy) - k) if dy else (abs(dx) - k, b - 2 * k)
        far = [math.copysign(size / 2 + (k + abs(go)) / 2, go) if go else 0 for size, go in ((a, dx), (b, dy))]
        way = outline({"at": [x + far[0], y + far[1]], "size": [w, d]})
        out += [(p["name"], q["name"]) for q in parts if q is not p and q["at"][2] - q["size"][2] / 2 < z + c / 2 - 0.005 and q["at"][2] + q["size"][2] / 2 > z - c / 2 + 0.02 and touch(way, outline(q))]
    return out


class Room(unittest.TestCase):
    """導演 2026-12-30 對更衣室講的兩件事"""
    def test_doors_and_drawers_can_open(self):
        """衣桿頂著櫃門，一看就知道打不開"""
        for p in S["parts"]:
            if re.search("櫃$|冰箱", p["name"]):
                self.assertIn("opens", p, p["name"] + " 要寫往哪邊開、要多少空間")
        self.assertEqual(blocked(S["parts"]), [])
        locker = next(p for p in S["parts"] if p["name"] == "置物櫃")
        rack = {"name": "衣桿的底", "at": [locker["at"][0], locker["at"][1] - 0.35, 0.03], "size": [0.04, 0.44, 0.04]}
        self.assertEqual(blocked(S["parts"] + [rack]), [("置物櫃", "衣桿的底")])            # 照他抓到的那個樣子放回去，要擋得下來

    def test_only_one_piece_of_cloth(self):
        """更衣室只留今天要穿的那件外套，其他的布都不放"""
        cloth = re.compile("布|(?<!更)衣(?!帽架|架|桿)|外套|襯衫|裙|褲|毛巾|簾|枕|坐墊|毯|圍巾|提袋|背包|手套")
        hit = [p for p in S["parts"] if cloth.search(p["name"])]
        self.assertEqual([p["name"].split("，")[0] for p in hit], ["今天要穿的外套"])
        self.assertTrue(hit[0].get("extra"))                                                # 平常的空景裡沒有它


def textures(roots, known):
    """從攝影棚的做法往下追：會用到哪些函數，那些函數裡寫了哪些材質"""
    code, where, look = {}, {}, {}
    for f in os.listdir(os.path.join(ROOT, "blender")):
        if f.endswith(".py"):
            with open(os.path.join(ROOT, "blender", f), encoding="utf-8") as g:
                code[f[:-3]] = ast.parse(g.read())
    for m, t in code.items():
        look[m] = {}
        where.update({(m, n.name): n for n in t.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))})
        for n in ast.walk(t):
            if isinstance(n, ast.Import):
                look[m].update({a.asname or a.name: (a.name, "") for a in n.names if a.name in code})
            elif isinstance(n, ast.ImportFrom) and n.module in code:
                look[m].update({a.asname or a.name: (n.module, a.name) for a in n.names})
            elif isinstance(n, ast.Dict):                                                   # "紙箱": lambda n: ... 叫到這個名字才會做
                where.update({("", k.value): (m, v) for k, v in zip(n.keys, n.values) if isinstance(k, ast.Constant) and isinstance(v, ast.Lambda)})
    later = {id(v[1]) for k, v in where.items() if not k[0]}
    done, got, todo = set(), set(), [(m, n) for m in roots for n in code[m].body]
    while todo:
        m, top = todo.pop()
        if id(top) in done:
            continue
        done.add(id(top))
        rest = [top]
        while rest:
            n, k = rest.pop(), None
            rest += [c for c in ast.iter_child_nodes(n) if id(c) not in later]
            if isinstance(n, ast.Constant) and isinstance(n.value, str):
                got |= {n.value} & known
                todo += [where["", n.value]] if ("", n.value) in where else []
            elif isinstance(n, ast.Name):
                k = (m, n.id) if (m, n.id) in where else look[m].get(n.id)
            elif isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in look[m]:
                k = (look[m][n.value.id][0], n.attr)
            if k in where:
                todo.append((k[0], where[k]))
    return got


class Stuff(unittest.TestCase):
    def test_list(self):
        """材質都是固定版本、有檢查碼、可以商用的。"""
        jobs = get.listing()
        self.assertGreater(len(jobs), 40)
        self.assertEqual(len({j[1] for j in jobs}), len(jobs))
        for url, name, size, sha in jobs:
            self.assertRegex(url, r"^https://[^/]+/.*/[0-9a-f]{40}/")
            self.assertNotIn("{", url)
            self.assertRegex(sha, r"^[0-9a-f]{64}$")
            self.assertTrue(0 < size < 30e6 and ".." not in name, name)
        self.assertLess(sum(j[2] for j in jobs), 100e6)
        with open(os.path.join(ROOT, "blender", "stuff.json"), encoding="utf-8") as f:
            self.assertIn("CC0", f.read())

    def test_everything_asked_for_is_on_the_list(self):
        """程式裡寫到的材質，清單上都要有，不然蓋到一半才發現少一張。"""
        have = {j[1].split("/")[0] for j in get.listing()}
        more = {j[1].split("/")[0] for j in get.listing(os.path.join(ROOT, "blender", "stuff_sets.json"))}
        need = textures(("build", "hall", "dress"), have | more)
        self.assertGreater(len(need), 20)
        self.assertEqual(need - have, set())

    def test_a_broken_file_is_fetched_again(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "a.jpg")
            with open(p, "wb") as f:
                f.write(b"good")
            sha = hashlib.sha256(b"good").hexdigest()
            self.assertTrue(get.good(p, 4, sha))
            self.assertFalse(get.good(p, 5, sha))
            self.assertFalse(get.good(p, 4, "0" * 64))
            self.assertFalse(get.good(p + "x", 4, sha))
            self.assertEqual(get.fetch(("http://127.0.0.1:9/a", "a.jpg", 4, sha), tmp), "有了")      # 好的不重抓


def room(k=1.0):
    """假的光：上面暗、下面亮，中間一塊灰，角落一盞很亮的燈。"""
    a = np.ones((432, 240, 3), np.float32) * np.linspace(0.01, 0.2, 432, dtype=np.float32)[:, None, None] * k
    a[180:260, 80:160] = 0.12 * k
    a[10:30, 200:230] = 40 * k
    return a


class Phone(unittest.TestCase):
    def test_every_room_and_light(self):
        for c in CAMS.values():
            for light in ("L1", "L2", "L3"):
                y = phone.develop(room(), S, c, light)
                self.assertTrue(y.shape == (432, 240, 3) and np.isfinite(y).all() and 0 <= y.min() and y.max() <= 1, (c["id"], light))
                self.assertGreater(y[15:25, 208:222].min(), 0.9)                          # 燈要爆掉，才像手機
                self.assertTrue(0.1 < y[180:260, 80:160].mean() < 0.9, (c["id"], light, y[180:260, 80:160].mean()))

    def test_same_picture_every_time(self):
        a, b = (phone.develop(room(), S, CAMS["A"], "L1", 5) for _ in range(2))
        self.assertTrue(np.array_equal(a, b))
        self.assertFalse(np.array_equal(a, phone.develop(room(), S, CAMS["A"], "L1", 6)))

    def test_night_is_noisier(self):
        rough = [np.abs(np.diff(phone.develop(room(k), S, CAMS["A"], l)[190:250, 90:150].mean(-1), axis=1)).mean() for l, k in (("L1", 1), ("L3", 0.15))]      # 收工後真的比較暗
        self.assertGreater(rough[1], rough[0] * 1.2)

    def test_depth(self):
        z = np.tile(np.linspace(1, 6, 200, dtype=np.float32), (100, 1))
        z[0, 0] = 0                                                                        # 沒打到東西
        d, near, far = phone.depth(z)
        self.assertEqual(d.dtype, np.uint16)
        self.assertTrue(d[50, 0] > 60000 and d[50, -1] < 100 and d[0, 0] == 0 and (np.diff(d[50].astype(int)) <= 0).all())
        self.assertTrue(abs(near - 1) < 0.1 and abs(far - 6) < 0.01)

    def test_mask(self):
        """擋在人前面的整件都要是白的，不能一個瓶子切成兩半；桌面是灰的；人後面的是黑的。"""
        seat = next(m for m in S["marks"] if m["id"] == "seat")
        reach = table.pixel(CAMS["A"], (*seat["at"], 1.0), 480, 864)[2]
        z, idx = np.full((90, 60), reach + 2, np.float32), np.zeros((90, 60), np.float32)
        z[10:30, 10:20], idx[10:30, 10:20] = reach - 0.5, 1                               # 水瓶
        z[25:30, 10:20] = reach + 0.1                                                      # 瓶底剛好比人遠一點，還是同一個瓶子
        z[40:60], idx[40:60] = reach - 0.3, 2
        z[70:80, 5:30], idx[70:80, 5:30] = reach - 0.2, 3
        z[62:68, 40:50], idx[62:68, 40:50] = reach - 0.2, 4
        tab = {"1": {"name": "水瓶", "prop": True}, "2": {"name": "主播桌面", "prop": True}, "3": {"name": "辦公椅 1", "prop": True}, "4": {"name": "牆", "prop": False}}
        m = phone.front(z, idx, tab, S, CAMS["A"])
        self.assertEqual((set(m[10:30, 10:20].flat), set(m[40:60].flat), int(m[70:80].max()), int(m[62:68].max()), int(m[:9].max())), ({255}, {128}, 0, 0, 0))

    def test_png_reads_back(self):
        """自己寫的 PNG，別的程式要讀得到：八位元彩色、十六位元灰階。"""
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("沒有 Pillow")
        with tempfile.TemporaryDirectory() as tmp:
            a = (np.random.default_rng(1).random((31, 17, 3)) * 255).astype(np.uint8)
            b = (np.random.default_rng(2).random((31, 17)) * 65535).astype(np.uint16)
            for n, x in (("a", a), ("b", b)):
                phone.png(os.path.join(tmp, n + ".png"), x)
                self.assertTrue(np.array_equal(np.asarray(Image.open(os.path.join(tmp, n + ".png"))), x))


if __name__ == "__main__":
    unittest.main()

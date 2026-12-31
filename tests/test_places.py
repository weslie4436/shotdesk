# -*- coding: utf-8 -*-
"""攝影棚以外的場景：不用 Blender 也能查的部分。

蓋起來像不像真的，只能自己看照片。這裡查的是會漏掉的事：尺寸表寫了、卻沒有人教怎麼做的東西；
材質清單的版本；鏡頭算法跟網頁對不對得上。
"""
import ast
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.join(ROOT, "blender")
sys.path.insert(0, HERE)
import get
import table

with open(os.path.join(ROOT, "specs", "sets.js"), encoding="utf-8") as f:
    t = f.read()
BOOK = json.loads(re.sub(r";\s*$", "", t[t.index("=", t.index("window.SD_SETS")) + 1:].strip()))
HOME = {"SET1": "school.py", "SET2": "bank.py", "SET3": "office.py", "SET4": "parcel.py", "SET5": "cafe.py", "SET6": "gym.py", "SET7": "eatery.py"}


def code(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return ast.parse(f.read())


def texts(node):
    return {n.value for n in ast.walk(node) if isinstance(n, ast.Constant) and isinstance(n.value, str)}


def recipes(name):
    """這個檔教了哪些東西：@common("名字")、@part("名字")、simple("名字", …)、DO[…]["名字"] = …"""
    out = {}
    def add(where, names):
        out.setdefault(where, set()).update(names)
    tree = code(name)
    tables = {g.id: texts(n.value) for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.value, ast.Dict) for g in n.targets if isinstance(g, ast.Name)}
    for n in ast.walk(tree):
        if isinstance(n, ast.FunctionDef):
            for d in n.decorator_list:
                if isinstance(d, ast.Call) and getattr(d.func, "id", "") in ("common", "part"):
                    got = [a.value for a in d.args if isinstance(a, ast.Constant)]
                    got += [x for a in d.args if isinstance(a, ast.Starred) and isinstance(a.value, ast.Name) for x in tables.get(a.value.id, ())]
                    sid = got[0] if d.func.id == "part" and re.match(r"SET\d+$", got[0]) else ""
                    add(sid, got)
        elif isinstance(n, ast.Call) and getattr(n.func, "id", "") == "simple":
            add("", texts(n.args[0]))
        elif isinstance(n, ast.Assign):
            for g in n.targets:
                if isinstance(g, ast.Subscript) and isinstance(g.slice, ast.Constant) and isinstance(g.slice.value, str):
                    sid = g.value.slice.value if isinstance(g.value, ast.Subscript) and isinstance(g.value.slice, ast.Constant) else ""
                    add(sid, {g.slice.value} | (texts(n.value) if g.slice.value == "不用做" else set()))
        elif isinstance(n, ast.For):                                                        # for n in ("名字", …): DO[…][n] = …
            if any(isinstance(q, ast.Subscript) and isinstance(q.ctx, ast.Store) or isinstance(q, ast.Call) and getattr(q.func, "id", "") == "simple" for q in ast.walk(n)):
                add("", texts(n.iter).union(*(tables.get(q.id, set()) for q in ast.walk(n.iter) if isinstance(q, ast.Name))))
    return out


class Recipes(unittest.TestCase):
    def test_everything_has_a_recipe(self):
        both = set().union(*recipes("common.py").values())
        for s in BOOK["sets"]:
            mine = recipes(HOME[s["id"][:4]])
            know = both | mine.get("", set()) | mine.get(s["id"], set())
            miss = sorted({p.get("name") or p["kind"] for p in s["parts"] if not {p.get("name"), p.get("kind")} & know})
            self.assertEqual(miss, [], s["id"] + "：尺寸表有、但沒人教怎麼做")


class Cloth(unittest.TestCase):
    def test_only_the_bags(self):
        """場景裡盡量不放布（AGENTS.md「場景要像真的」）。會用到布料材質的，只剩他點名要的書包和背包。"""
        ok = {"satchel", "backpack"}
        for f in ("bank", "cafe", "clutter", "common", "desk", "eatery", "furniture", "goods", "gym", "office", "officeware", "parcel", "rooms", "school", "traces"):
            for n in code(f + ".py").body:
                hit = [c for c in ast.walk(n) if isinstance(c, ast.Call) and getattr(c.func, "attr", getattr(c.func, "id", "")) == "cloth_mat"]
                self.assertTrue(not hit or getattr(n, "name", "") in ok, f"{f}.py 的 {getattr(n, 'name', '?')} 用了布")


class Cams(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "沒有 node")
    def test_same_as_the_page(self):
        """同一個點，灰模和空景圖要落在同一格。"""
        js = """const vm=require("vm"),fs=require("fs"),w={};w.window=w;const c=vm.createContext(w);
for(const f of ["specs/studio.js","specs/sets.js","app/rules.js","app/core.js","app/previz.js"])vm.runInContext(fs.readFileSync(f,"utf8"),c);
const out={};for(const s of w.SD_SETS.sets)for(const k of s.cams)out[s.id+"/"+k.id]=s.marks.map(m=>w.SD.PV.project(k,480,864,[m.at[0],m.at[1],1.2]));console.log(JSON.stringify(out))"""
        r = subprocess.run(["node", "-e", js], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr[-600:])
        got, n = json.loads(r.stdout), 0
        for s in BOOK["sets"]:
            for c in s["cams"]:
                for m, g in zip(s["marks"], got[s["id"] + "/" + c["id"]]):
                    x, y, z = table.pixel(c, [m["at"][0], m["at"][1], 1.2], 480, 864)
                    if z > 0.3:
                        n += 1
                        self.assertTrue(abs(x - g["x"]) < 0.02 and abs(y - g["y"]) < 0.02, (s["id"], c["id"], m["id"], (x, y), g))
        self.assertGreater(n, 200)


class Stuff(unittest.TestCase):
    def test_list(self):
        """現成物件和材質：固定版本、有檢查碼、可以商用，而且沒有跟攝影棚那份重複存兩種。"""
        jobs = get.listing(os.path.join(HERE, "stuff_sets.json"))
        self.assertGreater(len(jobs), 100)
        self.assertEqual(len({j[1] for j in jobs}), len(jobs))
        for url, name, size, sha in jobs:
            self.assertRegex(url, r"^https://[^/]+/.*/[0-9a-f]{40}/")
            self.assertNotIn("{", url)
            self.assertRegex(sha, r"^[0-9a-f]{64}$")
            self.assertTrue(0 < size < 40e6 and ".." not in name, name)
        with open(os.path.join(HERE, "stuff_sets.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["license"], "CC0")
        old = {j[1]: j[3] for j in get.listing()}
        self.assertEqual([j[1] for j in jobs if old.get(j[1], j[3]) != j[3]], [])

    def test_used(self):
        """程式用到的現成物件和材質都要在下載清單裡。店到店的手推車漏過：手上早就有那個檔，換一台機器才會停下來。"""
        have = {j[1].split("/")[0] for j in get.listing() + get.listing(os.path.join(HERE, "stuff_sets.json"))}
        where = {"place": 0, "asset": 0, "image": 0, "leak": 1, "leafmat": 1, "surface": 2, "S": 2, "cloth_mat": 2, "glass": 3}      # 名字是第幾個參數
        used = {}
        for f in sorted(f for f in os.listdir(HERE) if f.endswith(".py")):
            for n in ast.walk(code(f)):
                if not isinstance(n, ast.Call):
                    continue
                i = where.get(getattr(n.func, "attr", getattr(n.func, "id", "")))
                names = [n.args[i]] if i is not None and len(n.args) > i else []
                names += [k.value.elts[0] for k in n.keywords if k.arg in ("smudge", "scratch") and isinstance(k.value, ast.Tuple)]
                for a in names:
                    if isinstance(a, ast.Constant) and isinstance(a.value, str):
                        used.setdefault(a.value, f)
        self.assertGreater(len(used), 40)
        self.assertEqual({k: f for k, f in used.items() if k not in have}, {}, "程式有用到，下載清單沒有")


if __name__ == "__main__":
    unittest.main()

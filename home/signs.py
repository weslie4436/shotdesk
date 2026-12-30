# -*- coding: utf-8 -*-
"""畫面上留白的地方（電視、招牌、公告、黑板）：每個機位拍得到哪幾塊、四個角在畫面哪裡，還有這一場上面要貼什麼。
跟 app/signs.js 前半段同一套算法，home/tests/test_same.py 會比。改一邊要改兩邊。"""
import math
import re

import core
import qa

NINE = [(u, v) for u in (-0.8, 0, 0.8) for v in (-0.8, 0, 0.8)]
_memo = {}


def _list(x):
    return x if isinstance(x, list) else [x] if x else []


def _off(k, j):
    return ((k * k * 379 + k * 1187 + j * 761 + 113) % 1999) / 999.5 - 1


def _open(s, kinds):
    """尺寸表攤開成一塊一塊。"""
    out = []
    for i, p in enumerate(s["parts"]):
        if p.get("extra"):
            continue
        nx, dx, ny, dy = p.get("grid") or [1, 0, 1, 0]
        sx, sa = p.get("loose") or [0, 0]
        many = [{"at": b[:3], "size": b[3:6], **(b[7] if len(b) > 7 else {})} if isinstance(b, list) else b for b in kinds[p["kind"]]] if p.get("kind") else [{"at": [0, 0, 0], "size": p["size"]}]
        for k in range(nx * ny):
            if k in _list(p.get("skip")) or (p.get("keep") and k not in p["keep"]):
                continue
            turn = (p.get("turn") or 0) + _off(k, 3) * sa
            c, z = math.cos(math.radians(turn)), math.sin(math.radians(turn))
            at = [p["at"][0] + (k % nx) * dx + _off(k, 1) * sx, p["at"][1] + (k // nx) * dy + _off(k, 2) * sx, p["at"][2] if len(p["at"]) > 2 else 0]
            out += [{"part": p, "of": "%d/%d" % (i, k), "many": len(many), "lamp": bool(b.get("lamp")), "main": bool(b.get("main")), "size": b["size"], "turn": turn + (b.get("turn") or 0), "hide": p.get("hide"),
                     "at": [at[0] + b["at"][0] * c - b["at"][1] * z, at[1] + b["at"][0] * z + b["at"][1] * c, at[2] + b["at"][2]], "thin": bool(p.get("see")), "when": [x for x in (p.get("only"), b.get("only")) if x]} for b in many]
    return out


def _walls(s):
    """牆照洞切開。窗戶、開得開的門看得過去；關著的門、霧面玻璃看不過去。"""
    every, out = s.get("walls") or [], []
    if s.get("side"):
        a, b = s["side"]["x"][1], s["room"]["x"][0]
        every = [{"x": (a + b) / 2, "y": s["room"]["y"], "t": b - a, "h": s["room"]["h"], "holes": [{"span": s["gap"]["y"], "z": [0, s["gap"]["h"]]}]}]
    for w in every:
        flat = isinstance(w["x"], list)
        (a, b), line = (w["x"], w["y"]) if flat else (w["y"], w["x"])
        base = w.get("z") or 0
        top = base + w["h"]
        holes = [o for o in _list(w.get("holes")) if o.get("fill") is None and not any(not x.get("glass") and not x.get("open") for x in _list(o.get("leaf")))]

        def slab(u0, u1, z0, z1):
            if u1 - u0 > 1e-3 and z1 - z0 > 1e-3:
                u, z = (u0 + u1) / 2, (z0 + z1) / 2
                out.append({"at": [u, line, z] if flat else [line, u, z], "size": [u1 - u0, w["t"], z1 - z0] if flat else [w["t"], u1 - u0, z1 - z0], "turn": 0, "hide": w.get("hide"), "thin": False, "when": [x for x in (w.get("only"),) if x], "of": None})
        cut = sorted(u for u in {a, b, *(u for o in holes for u in o["span"])} if a - 1e-6 <= u <= b + 1e-6)
        for u0, u1 in zip(cut, cut[1:]):
            z = base
            for lo, hi in sorted(o["z"] for o in holes if o["span"][0] <= u0 + 1e-6 and o["span"][1] >= u1 - 1e-6):
                slab(u0, u1, z, lo)
                z = max(z, hi)
            slab(u0, u1, z, top)
    return out


def _hits(o, to, b):
    """從機位到那一點，中間有沒有穿過這一塊。"""
    t = math.radians(-b["turn"])
    c, s = math.cos(t), math.sin(t)
    x, y, d = o[0] - b["at"][0], o[1] - b["at"][1], [to[i] - o[i] for i in range(3)]
    p, q = [x * c - y * s, x * s + y * c, o[2] - b["at"][2]], [d[0] * c - d[1] * s, d[0] * s + d[1] * c, d[2]]
    lo, hi = 0, 0.985
    for i in range(3):
        e = b["size"][i] / 2
        if abs(q[i]) < 1e-9:
            if abs(p[i]) > e:
                return False
            continue
        u, v = (-e - p[i]) / q[i], (e - p[i]) / q[i]
        lo, hi = max(lo, min(u, v)), min(hi, max(u, v))
        if lo > hi:
            return False
    return True


def _here(b, light):
    """這種燈光的時候在不在：打烊的鐵捲門、白天才擺出來的立牌。"""
    return all(light in x for x in b["when"])


def _name(p):
    return re.sub("（[^）]*）", "", p.get("name") or p["kind"]).strip()


def _blanks(s):
    if s["id"] not in _memo:
        every, by, count, n, out = _open(s, {**core.kinds(), **(s.get("kinds") or {})}), {}, {}, {}, []
        lit, body = {b["of"] for b in every if b["lamp"]}, {b["of"]: b["at"] for b in reversed(every) if b["main"]}
        for b in every:
            p = b["part"]
            if p.get("blank") and not (p.get("kind") and not b["lamp"] and (b["main"] or b["many"] > 2 or b["of"] in lit)):
                if b["lamp"] and b["of"] in body and math.hypot(*(b["at"][i] - body[b["of"]][i] for i in (0, 1))) > 1e-3:      # 螢幕只有一面會亮，從後面看到的是外殼
                    b["face"] = [b["at"][i] - body[b["of"]][i] for i in (0, 1)]
                by.setdefault(b["of"], []).append(b)
        for x in by.values():
            count[_name(x[0]["part"])] = count.get(_name(x[0]["part"]), 0) + 1
        for of, x in by.items():
            k = _name(x[0]["part"])
            n[k] = n.get(k, 0) + 1
            out.append({"key": "%s %d" % (k, n[k]) if count[k] > 1 else k, "of": of, "faces": x, "part": x[0]["part"]})
        _memo[s["id"]] = out, [b for b in _walls(s) + every if not b["thin"]]
    return _memo[s["id"]]


def _front(b, cam):
    """朝鏡頭那一面。回傳 (離那一面多遠, 寬, 高, (u, v) → 那一點)，太斜的回 None。"""
    (w, d, tall), a, p = b["size"], math.radians(b["turn"]), cam["pos"]
    slim = w < d
    wide, thick = (d, w) if slim else (w, d)
    if tall < thick or b.get("face") and sum((p[i] - b["at"][i]) * b["face"][i] for i in (0, 1)) <= 0:
        return None
    n = [math.cos(a), math.sin(a)] if slim else [-math.sin(a), math.cos(a)]
    s = (p[0] - b["at"][0]) * n[0] + (p[1] - b["at"][1]) * n[1]
    if s < 0:
        n, s = [-n[0], -n[1]], -s
    if (s - thick / 2) / math.sqrt(sum((p[i] - b["at"][i]) ** 2 for i in range(3))) < 0.12:
        return None
    c, r = [b["at"][0] + n[0] * thick / 2, b["at"][1] + n[1] * thick / 2, b["at"][2]], [-n[1], n[0]]
    return s, wide, tall, lambda u, v: [c[0] + r[0] * wide * u / 2, c[1] + r[1] * wide * u / 2, c[2] + tall * v / 2]


def _view(x, cam, light):
    """這一塊最靠近鏡頭的那一面。"""
    f = sorted((f for f in (_front(b, cam) for b in x["faces"] if _here(b, light)) if f), key=lambda f: f[0])
    return f[0] if f else None


def _open_to(p, x, cam, light, solid):
    """從這個機位看得到那一點嗎，中間有沒有東西擋著。"""
    return not any(b["of"] != x["of"] and _here(b, light) and cam["id"] not in _list(b["hide"]) and _hits(cam["pos"], p, b) for b in solid)


def _lit(p, light):
    return light in p["on"] if p.get("on") else (p["glow"].get(light) or 0) > 0.35 if isinstance(p.get("glow"), dict) else light != "L3"


def clear(s, cam_id, key, light="L1", n=(12, 8)):
    """把這一塊切成小格，從左上角一排一排看：1 是看得到，0 是照尺寸表前面有東西擋著。"""
    k = ("clear", s["id"], cam_id, key, light)
    if k not in _memo:
        every, solid = _blanks(s)
        cam, x = next(c for c in s["cams"] if c["id"] == cam_id), next(x for x in every if x["key"] == key)
        on = _view(x, cam, light)[3]
        _memo[k] = [[int(_open_to(on((2 * i + 1) / n[0] - 1, 1 - (2 * j + 1) / n[1]), x, cam, light, solid)) for i in range(n[0])] for j in range(n[1])]
    return _memo[k]


def seen(s, cam_id, ratio, light="L1"):
    """這個機位、這種燈光拍得到哪幾塊：[{key, quad 四個角 0～1 從左上角順時針, ratio 寬比高, screen 會發光的螢幕, lit 這時候開著, art 開著的時候本來就有畫面, tone 底色深淺}]"""
    k = (s["id"], cam_id, ratio, light)
    if k not in _memo:
        _memo[k] = _seen(s, cam_id, ratio, light)
    return _memo[k]


def _seen(s, cam_id, ratio, light):
    cam, (w, h), out = next((c for c in s["cams"] if c["id"] == cam_id), None), core.R["sizes"].get(ratio) or core.R["sizes"]["9:16"], []
    if not cam:
        return out
    every, solid = _blanks(s)
    ahead = [(cam["look"][i] - cam["pos"][i]) for i in range(3)]
    size = math.sqrt(sum(x * x for x in ahead))

    def deep(p):
        return sum((p[i] - cam["pos"][i]) * ahead[i] for i in range(3)) / size

    def flat(p):
        x, y = qa.project(cam, w, h, p)
        return x / w, y / h
    for x in every:
        if cam["id"] in _list(x["part"].get("hide")):
            continue
        f = _view(x, cam, light)
        if not f:
            continue
        _, wide, tall, on = f
        p = [on(*q) for q in ((-1, 1), (1, 1), (1, -1), (-1, -1))]
        if min(map(deep, p)) < 0.1:
            continue
        q = [flat(i) for i in p]
        (a, b), (c, d) = ([min(1, max(0, g(i[k] for i in q))) for g in (min, max)] for k in (0, 1))
        if b - a < 0.03 or d - c < 0.01:
            continue
        pts = [i for i in (on(u, v) for u, v in NINE) if all(0 <= t <= 1 for t in flat(i))]
        free = [i for i in pts if _open_to(i, x, cam, light, solid)]
        if not pts or len(free) * 3 < len(pts):
            continue
        tone, art = x["part"].get("tone"), any(b["lamp"] for b in x["faces"])
        screen = art or bool(re.search("螢幕|電視", x["key"]))
        out.append({"key": x["key"], "quad": [[float(i), float(j)] for i, j in q], "ratio": wide / tall, "screen": screen, "lit": not screen or _lit(x["part"], light), "art": art, "tone": tone if isinstance(tone, (int, float)) else 0.9})
    return out


def of(film, sc, key):
    """這一場上面貼什麼：自己有設過照自己的，沒有就跟前面最近一場同一個地方的一樣。寫明不要貼的就是 None。"""
    scenes = film["scenes"]
    for x in reversed(scenes[:next((i for i, s in enumerate(scenes) if s["id"] == sc["id"]), -1) + 1]):
        v = (x.get("signs") or {}).get(key) if x.get("place") == sc.get("place") else None
        if v:
            return v if v.get("pic") else None
    return None

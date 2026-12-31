# -*- coding: utf-8 -*-
"""把照片上的身體照選角的設定推寬、推窄。

出圖的模型不聽身材那一格，給它看灰模、再用字講一次都沒有用（大小張都考過）。它畫的身體是從衣服圖上那個人抄來的。
所以給它看的那兩張先推成這個人的身材：他自己的全身照、要穿的那套衣服。兩張都推，畫出來就跟；只推一張只跟三成（knowledge/casting.md）。
只有左右移動，臉一點都不碰，一張不到一秒，同一張推幾次都一樣。推多少照灰模的公式（app/previz.js 的 PV.body），兩邊要一致，home/tests/test_same.py 會對。

正面、背面：肩、胸、腰、臀、腿變寬變窄；手臂只往外讓開或跟著往內收，不會變彎。
側面：肚子、胸口、背、大腿往前後推，朝哪邊自己認。
衣服圖：下巴以下的那種，頭不在圖裡，身高用肩膀到腳底推。
只收一個人站好、背景乾淨的全身照。看不出人站在哪裡、或圖裡不只一個人，就回 None，用原圖，不硬推。

跟比臉（heads.py）一樣另外開一個程式跑，這個檔有兩頭：
  主機這頭   fit()：把要給模型看的那幾張推好
  另一頭     python body.py，JSON 從標準輸入進、從標準輸出出
"""
import json
import os
import subprocess
import sys
import traceback

import numpy as np

import proc

cv2 = None                                                             # 另一頭才載，主機這頭不用
CHAIN = .095 + .105 + .115 + .016                                      # 骨盆 → 腰 → 胸 → 脖子 → 下巴，身高的幾成（PV.figure 那一串）
SOFT = 1                                                               # cv2.BORDER_REPLICATE


# ---------------------------------------------------------------- 主機這頭
def pair(p, base=None):
    """(圖上那個人的尺寸, 這個人的尺寸)。base 是圖上那個人：性別、身材，沒寫就是同性別、一般身材。"""
    b = base or {}
    return sized({"sex": b.get("sex") or p.get("sex"), "height": p.get("height"), "build": b.get("build")}), sized(p)


def same(p, base=None):
    """圖上那個人的身材跟這個人一樣，沒有東西好推。"""
    a, b = pair(p, base)
    return all(abs(b[k] - a[k]) < .0006 for k in a if k not in ("perk", "head"))


def fit(jobs):
    """把這幾張圖檔推成那個人的身材，直接寫回去（是要給模型看的那一份，不是素材本身）。jobs：[{"pic": 檔案, "who": 選角那個人, "base": 圖上那個人, "head": 有沒有頭, "view": 正面、側面、背面}]。
    回傳每一張推了沒有：True 推好了，None 不用推，False 推不了（維持原樣，圖照出，在圖旁邊講清楚）。"""
    todo = [j for j in jobs if not same(j["who"], j.get("base"))]
    if not todo:
        return [None] * len(jobs)
    try:
        ask = [{"pic": j["pic"], "base": j.get("base") or {}, "head": j.get("head", True), "view": j.get("view") or "view_front", "who": {k: j["who"].get(k) for k in ("sex", "height", "build")}} for j in todo]
        p = subprocess.run([sys.executable.replace("pythonw", "python"), "-s", "-X", "utf8", os.path.abspath(__file__)], input=json.dumps(ask, ensure_ascii=False).encode("utf-8"),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60 + 10 * len(todo), creationflags=proc.HIDE)
        if p.returncode:
            raise RuntimeError(p.stderr.decode("utf-8", "replace").strip()[-400:])
        done = json.loads(p.stdout.decode("utf-8"))
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError):
        traceback.print_exc()
        done = [False] * len(todo)
    done = iter(done)
    return [bool(next(done)) if any(j is x for x in todo) else None for j in jobs]


# ---------------------------------------------------------------- 另一頭
def load():
    global cv2
    if cv2 is None:
        import cv2 as lib
        cv2 = lib


def shape(p):
    """這個人每個地方多大，單位是身高的幾成。跟 PV.body 一樣，只是它的單位是公尺。"""
    b, man, tall = p.get("build") or {}, p.get("sex") == "M", float(p.get("height") or 165) / 100
    g = lambda k: max(-2.0, min(2.0, float(b.get(k) or 0)))                                                # noqa: E731
    fr, k = g("frame"), 1 + .02 * g("frame")
    return dict(hip=.505 + .011 * g("legs"), sho=(.117 if man else .104) * (1 + .06 * g("shoulder")) * k, chest=(.1 if man else .088) * (1 + .035 * g("shoulder") + .05 * fr),
                waist=(.086 if man else .073) * (1 + .12 * g("waist") + .02 * fr), hips=(.096 if man else .101) * (1 + .075 * g("hip") + .03 * g("waist")) * k,
                dep=.062 * (1 + .1 * g("waist") + .06 * fr), belly=.057 * (1 + .2 * g("waist")), gut=.0105 * max(0, g("waist")) ** 2,
                arm=.0255 * (1 + .12 * fr + .05 * g("waist")), leg=.047 * (1 + .08 * fr + .06 * g("hip") + .05 * g("waist")),
                neck=(.035 if man else .029) * (1 + .06 * fr), head=.1 / tall + .074, bust=0 if man else .022 + .0095 * g("bust"), perk=g("bust_shape"))


def sized(p):
    """站直之後的樣子：腿長的人其他地方短一點，加起來還是同樣高。"""
    s = shape(p)
    k = (1 - s["head"]) / (s["hip"] + CHAIN)
    return {n: v if n in ("head", "perk") else v * k for n, v in s.items()}


def _plain(lab):
    """沒有人的話背景長怎樣：先拿左右兩邊的顏色一列一列接起來，再用平滑的曲面補上中間的亮暗。"""
    h, w = lab.shape[:2]
    n = max(4, w // 40)
    side = [np.median(x, 1, keepdims=True) for x in (lab[:, 2:2 + n], lab[:, -2 - n:-2])]
    t = np.linspace(0, 1, w, dtype=np.float32)[None, :, None]
    back = cv2.GaussianBlur(side[0] * (1 - t) + side[1] * t, (1, h // 30 | 1), 0)
    y, x = np.mgrid[0:h:4, 0:w:4]
    f = lambda x, y: np.stack([x ** a * y ** b for a in range(4) for b in range(4)], -1)                    # noqa: E731
    left, base = (lab - back)[::4, ::4], f(x / w * 2 - 1, y / h * 2 - 1)
    use = np.abs(left).sum(2) < 24
    for _ in range(4):
        if use.sum() < 200:
            return back
        k = np.linalg.lstsq(base[use], left[use], rcond=None)[0]
        use = np.abs(left - base @ k).sum(2) < 8
    return back + cv2.resize(np.clip(base @ k, -20, 20).astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)


def cut(im, head=True):
    """人在哪裡：跟背景不一樣的就是人。淺色衣服站在淺色背景前面差很少，所以分兩段：差很多的先算，差一點點的要連著它才算。
    白衣服、米色褲子跟背景幾乎一樣，一個人會斷成好幾塊（頭、手、裙子、鞋子），就照輪廓線接回來。"""
    load()
    lab = cv2.GaussianBlur(cv2.cvtColor(im, cv2.COLOR_BGR2LAB), (3, 3), 0).astype(np.float32)
    far, (h, w) = np.abs(lab - _plain(lab)).sum(2), im.shape[:2]
    sure, maybe = far > 30, cv2.morphologyEx((far > 11).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, tag, box, _ = cv2.connectedComponentsWithStats(maybe, connectivity=8)
    if n < 2:
        return sure
    size = np.bincount(tag[sure], minlength=n).astype(float)
    size[0] = 0
    who, x0, y0, wide, tall = int(np.argmax(size)), *(box[:, k] for k in (cv2.CC_STAT_LEFT, cv2.CC_STAT_TOP, cv2.CC_STAT_WIDTH, cv2.CC_STAT_HEIGHT))
    e = max(6, w // 40)                                                                                                     # 裁圖留在外圍的線，不是他：整塊貼在圖邊，或繞了一圈
    frame = (x0 + wide <= e) | (x0 >= w - e) | (y0 + tall <= e) | (y0 >= h - e) | (x0 < 5) & (x0 + wide > w - 5) | (y0 < 5) & (y0 + tall > h - 5)
    hat = (y0 > 3) & (y0 + tall < y0[who] + 4) & (wide > h * .05) & (not head)                                              # 衣服圖的帽子自己飄在上面，不算身體（dress.topper 會另外找）
    frame |= hat
    big = [k for k in range(1, n) if k == who or (tall[k] > tall[who] * .5 and size[k] > size[who] * .2 and not frame[k])]
    left, right = x0[big].min(), (x0 + wide)[big].max()
    some = [k for k in range(1, n) if k in big or (size[k] > h * w * .0003 and not frame[k])]
    high = (y0 + tall)[some].max() - y0[some].min()
    if len(big) > 1 and right - left > high * .55:                                                                          # 旁邊還有一個人，推了會把他擠扁
        return np.zeros(sure.shape, bool)
    mid = x0 + wide / 2
    mine = [k for k in some if k in big or left - high * .08 < mid[k] < right + high * .08]
    m = cv2.morphologyEx((tag == who).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)) > 0
    full = m | _whole(np.isin(tag, mine), lab, head, int((y0 + tall)[1:][hat[1:]].max(initial=0)))
    if full.sum() <= m.sum() * 1.03:                                                                                        # 本來就是完整的，照舊
        return m
    n, tag, box, _ = cv2.connectedComponentsWithStats(full.astype(np.uint8), connectivity=8)
    who, area = 1 + int(np.argmax(box[1:, cv2.CC_STAT_AREA])), box[1:, cv2.CC_STAT_AREA]
    if area.sum() - area.max() > area.sum() * (.03 if head else .12):                                                       # 接完還是斷的，量了不準，寧可不推
        return np.zeros(sure.shape, bool)
    return full if head else tag == who


def _whole(m, lab, head, roof):
    """斷成好幾塊的人接回來：衣服跟背景顏色再像，邊邊還是一條利的線，影子的邊是糊的。把線接起來，圍在裡面的都算他。roof 是帽子的下緣，那以上不看。"""
    y, x = m.nonzero()
    top, foot = int(y.min()), int(y.max())
    tall, e = foot - top, max(6, m.shape[1] // 40)
    room, mid, one = np.zeros(m.shape, np.uint8), float(np.median(x)), tall if head else (foot - roof) / .87           # 衣服圖從脖子開始，身高的 0.87
    more = [(r, foot - one * v) for v, r in ((.81, .15), (.45, .17))]                                                       # 整件上衣都看不見的時候，肩膀和手會在外面：人就這麼寬，先圍進來
    if foot < len(m) * .9:                                                                                                  # 褲子、鞋子可能整段都看不見，往下找到底
        more.append((.1, len(m)))
    if not head and not roof:                                                                                               # 衣服圖裁在脖子，肩膀一路到圖的最上面
        more.append((.15, 0))
    area = np.concatenate([np.stack([x, y], 1), [[mid + s * one * r, v] for r, v in more for s in (-1, 1)]])
    cv2.fillConvexPoly(room, cv2.convexHull(area.astype(np.int32)), 1)
    room = cv2.dilate(room, np.ones((int(tall * .025) | 1 if roof else 3, int(tall * .03) | 1), np.uint8))
    room[:, :e] = room[:, -e:] = room[:max(e, roof + 3)] = room[-e:] = 0                                                                   # 圖邊常有一條淺色的線，不是他
    g = np.zeros(m.shape, np.float32)
    g[:, 2:-2] = np.abs(lab[:, 4:] - lab[:, :-4]).sum(2)
    g[2:-2] = np.maximum(g[2:-2], np.abs(lab[4:] - lab[:-4]).sum(2))
    wall = g[e:-e, e:-e][room[e:-e, e:-e] == 0]                                                                             # 圍起來的外面一定沒有人，拿來估背景本身有多花
    line = ((g > max(3., 1.75 * float(np.percentile(wall, 80)) if wall.size > 500 else 3.5)) & (room > 0)).astype(np.uint8)
    n, tag, box, _ = cv2.connectedComponentsWithStats(line, connectivity=8)
    line = np.isin(tag, [k for k in range(1, n) if max(box[k, cv2.CC_STAT_HEIGHT], box[k, cv2.CC_STAT_WIDTH]) > tall * .04])
    k = lambda f: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(tall * f) | 1,) * 2)                                    # noqa: E731
    b = int(tall * .02) + 2
    out = cv2.copyMakeBorder((m | line).astype(np.uint8), b, b, b, b, cv2.BORDER_CONSTANT)                                  # 外面先補一圈空的，不然靠近圖邊的鞋子、頭髮會黏到邊
    x = out[b:b + e * 2].any(0).nonzero()[0]
    if not head and len(x):                                                                                                 # 上面是開的，先封起來
        out[:b + e + 1, x[0]:x[-1] + 1] = 1
    out = cv2.morphologyEx(out, cv2.MORPH_CLOSE, k(.02))
    cv2.drawContours(out, cv2.findContours(out, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0], -1, 1, -1)
    return cv2.erode(cv2.morphologyEx(out, cv2.MORPH_OPEN, k(.012)), np.ones((5, 5), np.uint8))[b:-b, b:-b] > 0             # 線有五格粗，往外多算了兩格，收回來


def stand(im, head=True):
    """人怎麼站：腳底在哪一列、身高幾點、每一段的身體中間。量不出來回 None。"""
    load()
    m = cut(im, head)
    h, w = m.shape
    rows = np.flatnonzero(m.sum(1) > w * .02)
    if len(rows) < h * .5:
        return None
    top, foot = int(rows[0]), int(rows[-1])
    if head:
        one = float(foot - top)
        if foot > h - 3 and top < 3:                                   # 頭腳都貼到邊，多半是切到了
            return None
        up = [m[y].nonzero()[0] for y in range(top, top + int(one * .12)) if m[y].any()]
        if np.median([len(x) / (np.ptp(x) + 1) for x in up]) < .9:     # 最上面中間是空的：那是兩條腿，不是一個頭
            return None
    else:                                                              # 沒有頭：找肩膀，肩膀在身高的 0.81
        wide = np.array([np.ptp(m[y].nonzero()[0]) if m[y].any() else 0 for y in range(h)], np.float32)
        sho = int(np.argmax(wide > wide[top:top + int((foot - top) * .22)].max() * .84))
        one = (foot - sho) / .81
        if not .8 < one / h < 1.6:
            return None

    def mid(a, b):
        """身高 a 到 b 成這一段，人的左邊、右邊、中間。"""
        v = [m[y].nonzero()[0] for y in range(max(0, int(foot - one * b)), min(h, int(foot - one * a) + 1)) if m[y].any()]
        return (np.nan,) * 3 if not v else tuple(float(np.median(x)) for x in zip(*[(q[0], q[-1], (q[0] + q[-1]) / 2) for q in v]))

    neck, hip, foot3 = mid(.77, .81), mid(.50, .60), mid(.02, .05)
    if any(np.isnan(x[2]) for x in (neck, hip, foot3)) or abs(neck[2] - hip[2]) > one * .12 or neck[1] - neck[0] > one * .45:
        return None
    return dict(mask=m, foot=foot, one=one, neck=neck[2], hip=hip[2], feet=foot3[2])


def _soft(v, n):
    return cv2.GaussianBlur(np.asarray(v, np.float32).reshape(-1, 1), (1, int(n) | 1), 0, borderType=SOFT).ravel()


def _rim(im):
    """圖左邊那條淺色的線有幾格寬。裁下來的照片常常有，寬的有 4 格；沒有也算 2 格。"""
    n = max(4, im.shape[1] // 40)
    col = np.median(im[:, :n * 2].astype(np.float32).mean(2), 0)
    off = np.flatnonzero(np.abs(col[:n] - np.median(col[n:])) > 6)
    return max(2, int(off[-1]) + 2 if len(off) else 0)


def _room(im, left=0, right=0):
    """旁邊不夠推就往外補一點背景。圖邊那條淺色的線先蓋掉，不然會被拉寬。"""
    e, n, h = (_rim(im), _rim(im[:, ::-1])), [max(0, int(x)) for x in (left, right)], im.shape[0]
    im = cv2.copyMakeBorder(im[:, e[0]:-e[1]], 0, 0, n[0] + e[0], n[1] + e[1], SOFT)
    for x in (slice(0, n[0] + e[0]), slice(im.shape[1] - n[1] - e[1], None)):
        im[:, x] = cv2.GaussianBlur(im[:, x], (1, h // 60 | 1), 0)
    return im, n[0]


HIGH = (0, .05, .28, .42, .50, .555, .615, .72, .80, .86)              # 由下往上：腳底、腳踝、膝蓋、大腿、臀、肚子、腰、胸、肩、脖子


def _front(im, a, b, s):
    r = {k: b[k] / a[k] for k in ("sho", "chest", "waist", "hips", "leg", "arm")}
    one, foot, n = s["one"], s["foot"], int(s["one"] * .055)
    tummy = max(r["waist"], r["hips"]) if r["waist"] > 1 else (r["waist"] + r["hips"]) / 2                    # 腰粗的人肚子跟腰一樣粗
    scale = [1, 1, 1 + (r["leg"] - 1) * .6, (r["leg"] + r["hips"]) / 2, r["hips"], tummy, r["waist"], r["chest"], r["sho"], 1]
    edge = [.07, .07, .078, .095, a["hips"], (a["hips"] + a["waist"]) / 2, a["waist"] * 1.08, a["chest"] * 1.03, a["sho"], a["sho"]]
    grow = max(e * (k - 1) for e, k in zip(edge, scale)) * one
    m, w = s["mask"], im.shape[1]
    keep = w if grow <= 0 else None                                                                         # 往內收的，做完裁回原本的大小
    x = np.flatnonzero(m[int(max(0, foot - one * .8)):int(foot - one * .4)].any(0))
    need = grow + one * .03 if grow > 0 else one * .06                                                     # 往內收也要留背景，不然手貼著圖的邊，會被拉寬
    im, pad = _room(im, need - x[0], need - (w - 1 - x[-1]))
    h, w = im.shape[:2]
    y = np.arange(h, dtype=np.float32)
    t = (foot - y) / one
    scale, edge = _soft(np.interp(t, HIGH, scale), n), _soft(np.interp(t, HIGH, edge), n) * one
    mid = _soft(np.interp(t, [0, .06, .5, .62, .80], [s["feet"], s["feet"], (s["hip"] + s["neck"]) / 2, (s["hip"] + s["neck"]) / 2, s["neck"]]), n) + pad
    move = edge * (scale - 1)                                                                               # 身體邊動多少
    hand = float(move[(t > .46) & (t < .70)].max())                                                         # 手動多少：看胸口到臀部動最多的地方，才不會壓到身體
    near = _soft(np.interp(t, [.30, .38, .68, .78], [0, 1, 1, 0]), n)                                        # 手臂那一段才用 hand，其他地方跟著身體邊
    out = near * hand + (1 - near) * move
    gap, thick, fat = .022 * one, .058 * one, (r["arm"] - 1) * near
    far = np.array([[max(0, c - q[0] - pad), max(0, q[-1] + pad - c)] if len(q) else [0, 0] for q, c in zip((v.nonzero()[0] for v in m), mid)], np.float32)
    far = [np.maximum(thick, _soft(cv2.medianBlur(far[:, k:k + 1].copy(), 5), n / 2) + .008 * one - edge - gap) for k in (0, 1)]          # 手臂、袖子、包包、裙襬到哪裡：整塊一起移，不能拉
    mx = np.empty((h, w), np.float32)
    xs = np.arange(w, dtype=np.float32)
    for i in range(h):
        e, d = edge[i], xs - mid[i]
        for sign, end, arm in ((-1, mid[i], far[0][i]), (1, w - 1 - mid[i], far[1][i])):
            on = d < 0 if sign < 0 else d >= 0
            src = np.array([0, e, e + gap, e + gap + arm, max(end, e + gap + arm + 2)], np.float32)
            dst = np.array([0, e + move[i], e + gap + out[i], e + gap + out[i] + arm + thick * fat[i], src[-1]], np.float32)
            dst[1:4] = np.minimum(dst[1:4], src[-1] - np.array([3, 2, 1], np.float32))
            mx[i, on] = mid[i] + sign * np.interp(np.abs(d[on]), np.maximum.accumulate(dst), src)
    out = cv2.remap(im, mx, np.repeat(y[:, None], w, 1), cv2.INTER_CUBIC, borderMode=SOFT)
    return out[:, pad:pad + keep] if keep else out


def faces(im, s):
    """側面照朝哪邊：1 朝右、-1 朝左。先看臉的膚色在頭的哪一邊，看不出來（頭髮跟皮膚同色）再看鞋尖往哪邊伸。"""
    m, foot, one = s["mask"], s["foot"], s["one"]
    band = slice(max(0, int(foot - one * .965)), int(foot - one * .885))
    y, cr, cb = np.moveaxis(cv2.cvtColor(im[band], cv2.COLOR_BGR2YCrCb).astype(int), 2, 0)
    head = m[band]
    skin = head & (y > 90) & (cr > 134) & (cr < 178) & (cb > 84) & (cb < 128)
    if skin.sum() > head.sum() * .08:
        x = np.arange(m.shape[1])[None]
        off = ((skin * x).sum() / skin.sum() - (head * x).sum() / head.sum()) / max(1, np.ptp(head.any(0).nonzero()[0]))
        if abs(off) > .06:
            return 1 if off > 0 else -1
    span = lambda a, b: np.mean([(q[0] + q[-1]) / 2 for q in (m[k].nonzero()[0] for k in range(int(foot - one * b), int(foot - one * a))) if len(q)])      # noqa: E731
    return 1 if span(.005, .03) > span(.08, .14) else -1


def _bust(s, v):
    """胸口在離胸線 v 的高度往前多少（PV.figure 的 front）。"""
    hill = lambda t: np.where(t >= 1, 0, .5 + .5 * np.cos(np.pi * np.minimum(t, 1)))                       # noqa: E731
    d = v - (.004 + .0055 * s["perk"])
    return s["bust"] * hill(np.where(d > 0, d / (.066 - .005 * s["perk"]), -d / (.046 + .004 * s["perk"]))) ** (1 - .16 * s["perk"])


def _side(im, a, b, s):
    one, foot, n = s["one"], s["foot"], int(s["one"] * .03)
    h, w = im.shape[:2]
    y = np.arange(h, dtype=np.float32)
    t = (foot - y) / one
    v = t - .73                                                        # 離胸線多高
    level = [.05, .28, .42, .50, .56, .62, .66, .73, .80, .85]
    depth = lambda q: np.interp(t, level, [0, q["leg"] * .6, q["leg"], q["dep"] * 1.1, q["dep"] * 1.1, q["belly"] * 1.03, q["belly"], q["dep"] * 1.08, q["dep"] * .8, 0])      # noqa: E731
    gut = lambda q: q["gut"] * np.maximum(0, 1 - ((v + .15) / .2) ** 2)                                     # noqa: E731
    back = _soft(depth(b) - depth(a), n) * one
    more = _bust(b, v) - _bust(a, v) + gut(b) - gut(a)
    lr = np.array([(q[0], q[-1]) if len(q) else (np.nan, np.nan) for q in (s["mask"][i].nonzero()[0] for i in range(h))], np.float32)
    ok = ~np.isnan(lr[:, 0])
    lr = np.stack([_soft(np.interp(y, y[ok], cv2.medianBlur(lr[ok, k].reshape(-1, 1), 5).ravel()), n) for k in (0, 1)], 1)
    grow = float((back + more * one).max())
    need = grow + one * .03
    im, pad = _room(im, *((need - lr[:, 0].min(), need - (w - 1 - lr[:, 1].max())) if grow > 0 else ()))
    lr, w = lr + pad, im.shape[1]
    thick = np.interp(t, [.28, .42, .50, .73, .84], [.105, .11, .125, .125, .12]) * one                      # 身體最厚就這樣。頭髮、包包會凸出去，不要量到那邊去
    axis = _soft(np.interp(t, [0, .5, .78], [s["feet"], s["hip"], s["neck"]]), n) + pad
    lo, hi = np.maximum(lr[:, 0], axis - thick), np.minimum(lr[:, 1], axis + thick)                          # 臉朝右：lo 是背，hi 是肚子
    now = (hi - lo) / one - 2.3 * depth(a) - _bust(a, v)                                                    # 本來就比一般身材厚的（肚子大、外套厚），要扣掉，不然會加兩次
    now = _soft(np.where((t > .52) & (t < .78), np.maximum(0, now), 0), n * 3)
    more = np.where(more > 0, np.maximum(more * .3, more - now * .8), more)
    front = back + _soft(more, n) * one
    mx = np.empty((h, w), np.float32)
    xs = np.arange(w, dtype=np.float32)
    for i in range(h):
        d = hi[i] - lo[i]
        src = np.array([0, lo[i], lo[i] + d * .3, lo[i] + d * .62, hi[i], w - 1], np.float32)
        dst = src + np.array([0, -back[i], front[i] * .06 - back[i] * .4, front[i] * .3 - back[i] * .1, front[i], 0], np.float32)       # 手臂垂在中間，儘量不動它，多的長在前面和後面
        mx[i] = np.interp(xs, np.maximum.accumulate(dst), src)
    return cv2.remap(im, mx, np.repeat(y[:, None], w, 1), cv2.INTER_CUBIC, borderMode=SOFT)


def push(im, p, view="view_front", base=None, head=True, at=None):
    """推好的圖，量不出來回 None。p 是選角那個人；base 是圖上那個人（沒給就當同性別、一般身材）；at 是量過的 stand()，同一張要推好幾種的時候不用重量。"""
    s = at or stand(im, head)
    if s is None:
        return None
    if same(p, base):
        return im.copy()
    a, b = pair(p, base)
    if view != "view_side":
        return _front(im, a, b, s)
    if faces(im, s) > 0:
        return _side(im, a, b, s)
    turned = {**s, "mask": s["mask"][:, ::-1], **{k: im.shape[1] - 1 - s[k] for k in ("neck", "hip", "feet")}}
    return _side(im[:, ::-1], a, b, turned)[:, ::-1]                   # 臉朝左的翻過來做，做完翻回去


def main(jobs):
    """一張一張推，寫回原檔。一張壞了不拖累別張。"""
    load()
    out = []
    for j in jobs:
        try:
            im = cv2.imdecode(np.fromfile(j["pic"], np.uint8), cv2.IMREAD_COLOR)                          # imread 不認中文路徑
            got = None if im is None else push(im, j["who"], j["view"], base=j["base"], head=j["head"])
            if got is not None:
                cv2.imencode(".png", got)[1].tofile(j["pic"] + ".part")
                os.replace(j["pic"] + ".part", j["pic"])
            out.append(got is not None)
        except Exception:
            traceback.print_exc()
            out.append(False)
    return out


if __name__ == "__main__":
    sys.stdout.write(json.dumps(main(json.loads(sys.stdin.buffer.read().decode("utf-8")))))

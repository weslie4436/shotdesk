# -*- coding: utf-8 -*-
"""看片：他給一支影片（整支，或第幾秒到第幾秒），副導看完寫成一張「參考卡」，他改過再拿去用。

  1. 程式先量：哪裡切、每個鏡頭多長、機器固定還是手持、哪一下動得最大、亮不亮、哪裡最大聲、哪裡突然沒聲音、講了什麼話
  2. 挑幾格畫面給看得懂圖的模型看，一格一格講誰在做什麼。最重的那一下前後多挑幾格
  3. 合起來寫成卡：這段在演什麼、幾秒到幾秒發生什麼、為什麼有感覺、拿來用的時候照什麼做

數字都是量的，不是模型猜的。影片只留在家裡。學的是節奏、切點、鏡位、動作怎麼拆，不是那些人的臉和聲音。
什麼題材都一樣看，這裡沒有寫什麼不能看。

不用網頁也可以，主機先停掉：python home/main.py --watch 影片檔 --from 12 --to 18 --want "要學它手忙腳亂的感覺" --name 打架那段
卡片存在主機資料夾的 learned，寫戲的時候在想法裡講到那個名字就會用上。
"""
import base64
import io
import json
import os
import re
import subprocess
import sys
import urllib.error

import numpy as np
from PIL import Image

import media
import proc

LONG = 45                                              # 超過這麼多秒就當成「看整支的味道」：不拆動作，看快慢怎麼變、多久才出事、最後停多久
KEYS = ("這段在演", "畫面", "為什麼有感覺", "照著做")

# 「用手持鏡頭製造臨場感」：後半句做不出來，拿掉
EMPTY = re.compile("[，、]?(?:來|以|好|從而|藉此|進而)?(?:製造|營造|增加|增強|加強|強化|呈現|展現|突顯|凸顯|傳達|表現|帶出|創造)出?[^，；、]{0,12}(?:感|感覺|氣氛|氛圍|張力|效果|情緒|對比|反差|衝擊力?|幽默|滑稽|荒謬)$")

SEE = """你在幫導演看一段參考影片。下面 %(n)d 張圖是同一段影片照時間順序抓的，每張左上角寫著第幾秒。
一張圖寫一行，格式：「秒數｜看到什麼」。照這個順序寫：人在畫面哪邊、露出多少（全身、半身、只有臉、頭在畫面外）；面向哪裡、眼睛看哪裡；站著、坐著、躺著還是趴著；兩隻手各在哪裡、手上拿著什麼、碰到什麼。有兩個人就兩個都寫，用「左邊的人」「右邊的人」分清楚。換了地方或換了人，先講是什麼地方。
第二張開始，先寫跟前一張哪裡不一樣（誰靠近了、手換到哪裡、東西舉高了）。
只寫這一張看得到的。被擋住、太亮、太糊就寫「看不清楚」，不要猜。不要猜劇情、不要寫心情。用台灣的中文，一行 20 到 50 個字。"""

LINK = """
最後多寫一行，格式：「連起來｜從第一張到最後一張，誰的哪個部位從哪裡動到哪裡，碰到什麼，人往哪邊移」。沒有動就寫「幾乎沒動」。"""

SUM = """你是台灣短片的副導。導演給你一段參考影片，要你學它的拍法。下面是量出來的數字和看到的畫面。
整段合起來只寫四行，不要一個鏡頭一個鏡頭分開寫。用白話，不要寫空話，一行最多 70 個字。
這段在演：一句話，誰對誰做了什麼，從什麼變成什麼。
畫面：機器擺哪裡、多近、動不動，人在畫面哪裡。
為什麼有感覺：只講時間和先後，例如誰先停住、哪裡比想的快、碰到之後另一個人慢了多久才有反應。
照著做：寫 3 件下次拍別的故事也用得上的做法，用「；」隔開。只寫人的動作怎麼拆、機器怎麼擺：哪一隻手從哪裡過來、先拍到什麼、碰到之後身體往哪邊。幾秒切一次、哪裡大聲，程式已經寫了，不要再寫。不要提到影片裡的人是誰、穿什麼；手上拿的寫「手上的東西」，換一個故事才用得上。"""


WHOLE = """你是台灣短片的副導。導演給你一整支參考影片，要你學它的味道，以後拍同一種戲用。下面是量出來的數字，和從頭到尾抽幾格看到的畫面。
整支合起來只寫四行，不要一格一格講。用白話，不要寫空話，一行最多 70 個字。
這段在演：一句話，這支在拍什麼樣的人、在做什麼事。
畫面：人多半在畫面哪裡、拍多近、機器動不動、亮不亮、前面常常有什麼擋著。
為什麼有感覺：只講時間和先後，例如一開始慢慢來、到哪裡突然變快、哪裡停下來不講話。
照著做：寫 3 件拍別的故事也用得上的做法，用「；」隔開。只寫機器怎麼擺、人在做什麼、什麼事一直重複發生，寫做得出來的，不要寫要製造什麼感覺。幾秒切一次、哪裡大聲，程式已經寫了，不要再寫。不要提到影片裡的人是誰、穿什麼。"""


# ---------------------------------------------------------------- 量
def probe(path):
    """（幾秒, 寬, 高, 有沒有聲音）。"""
    p = subprocess.run([media.tool("ffprobe"), "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height", "-of", "json", path], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120, creationflags=proc.HIDE)
    try:
        d = json.loads(p.stdout.decode("utf-8", "replace") or "{}")
        v = next(s for s in d["streams"] if s["codec_type"] == "video")
        return float(d["format"]["duration"]), int(v["width"]), int(v["height"]), any(s["codec_type"] == "audio" for s in d["streams"])
    except (ValueError, KeyError, StopIteration):
        raise RuntimeError("這個檔案打不開，或不是影片") from None


def grays(path, a, b, fps, w=96):
    """一小張一小張的灰階，量動作和切點用。"""
    raw = media.ff("-ss", "%.3f" % a, "-t", "%.3f" % (b - a), "-i", path, "-an", "-vf", "fps=%g,scale=%d:%d:flags=area,format=gray" % (fps, w, w), "-f", "rawvideo", "-", wait=1800)
    return np.frombuffer(raw, np.uint8).reshape(-1, w, w)


def shift(a, b):
    """整個畫面往哪邊移了多少（格）。相位相關，算到小數。"""
    n = a.shape[0]
    k = np.hanning(n)[:, None] * np.hanning(n)[None]
    f = np.fft.rfft2((a - a.mean()) * k) * np.conj(np.fft.rfft2((b - b.mean()) * k))
    c = np.fft.irfft2(f / np.maximum(np.abs(f), 1e-6), (n, n))
    y, x = np.unravel_index(c.argmax(), c.shape)

    def fine(l, i):
        p, q, r = l[(i - 1) % n], l[i], l[(i + 1) % n]
        d = p - 2 * q + r
        v = i + (0.5 * (p - r) / d if abs(d) > 1e-9 else 0)
        return v - n if v > n / 2 else v
    return fine(c[y], x), fine(c[:, x], y), float(c.max())


def blank(g, fps):
    """片頭、片尾有幾格是黑底字幕：整個畫面八成是黑的，而且幾乎不動。暗的戲會動，不會算進來。回傳（前面幾格, 後面幾格）。"""
    dark = (g < 28).mean((1, 2)) > 0.8
    move = np.r_[0, np.abs(np.diff(g.astype(np.float32), axis=0)).mean((1, 2))]
    out = []
    for d, m, most in ((dark, move, 0.15), (dark[::-1], move[::-1], 0.3)):
        k = int(np.argmin(d)) if not d.all() else 0
        out.append(k if 0.5 * fps <= k <= most * len(g) and np.median(m[:k]) < 1 else 0)
    return tuple(out)


def rest(a, b, r=12, n=12):
    """b 的每一小塊，到 a 的附近找最像的，找到之後還差多少。動作再快也找得到差不多的，切了鏡頭就找不到。整片一起變亮變暗不算，很暗的片子也一樣量。"""
    h, k = a.shape[0], max(6.0, (a.std() + b.std()) / 2)
    a, b = a / k, (b - np.median(b - a)) / k
    if np.abs(b - a).mean() < 0.12:
        return np.full((h // n, h // n), np.abs(b - a).mean(), np.float32)
    p, best = np.pad(a, r, "edge"), np.full((h // n, h // n), 9.0, np.float32)
    for y in range(0, 2 * r + 1, 2):
        for x in range(0, 2 * r + 1, 2):
            best = np.minimum(best, np.abs(b - p[y:y + h, x:x + h]).reshape(h // n, n, h // n, n).mean((1, 3)))
    return best


def splits(g, fps):
    """哪幾格是切鏡頭。打架的時候整個畫面本來就變很多，所以不看變多少，看「找不找得到剛剛那些東西」，再跟前後幾格比。"""
    n, at, found = len(g), lambda i: g[i].astype(np.float32), []
    left, part = np.zeros(n), np.zeros(n)
    for i in range(1, n):
        k = rest(at(i - 1), at(i))
        left[i], part[i] = k.mean(), (k > 0.25).mean()
    for i in range(1, n):
        near = np.median(np.r_[left[max(1, i - 5):i], left[i + 1:i + 6]]) if n > 2 else 0
        if left[i] < 0.3 or part[i] < 0.4 or left[i] ** 2 / (near + 0.05) < 0.72 or left[i] < left[max(0, i - 2):i + 3].max():
            continue
        if any(rest(at(x), at(y)).mean() < 0.5 * left[i] for k in (2, 3, 4) for x, y in ((i - 1, i + k), (i - k, i)) if x >= 0 and y < n):      # 過一下又回到原本的畫面：閃光，或有東西從鏡頭前面過去
            continue
        if found and (i - found[-1]) / fps < 0.25:
            if left[i] > left[found[-1]]:
                found[-1] = i
            continue
        found.append(i)
    return found


def drift(a, b, k=36):
    """機器從 a 到 b 移了多少：（往右, 往下, 推近）。四個角和旁邊三塊各量各的，過半講一樣的才算。
    不看整張：人一站起來，整張去比會以為是機器在動。量不出來就是 None。"""
    got = []
    for y, x in ((0, 0), (0, 30), (0, 60), (30, 0), (30, 60), (60, 0), (60, 60)):
        p, q = a[y:y + k, x:x + k], b[y:y + k, x:x + k]
        if p.std() < 4 or q.std() < 4:                  # 一片白牆，量不出來
            continue
        dx, dy, sure = shift(p, q)
        if sure > 0.08 and max(abs(dx), abs(dy)) < 14:
            got.append((dx, dy, x + k / 2 - 48, y + k / 2 - 48))
    if len(got) < 3:
        return None
    got = np.array(got)
    same = max((np.hypot(*(got[:, :2] - v[:2]).T) < 0.9 + 0.03 * np.hypot(*(got[:, 2:] - v[2:]).T) for v in got), key=lambda o: o.sum())
    if same.sum() < max(3, len(got) / 2):
        return None
    got = got[same]
    go = np.median(got[:, :2], 0)
    return go[0], go[1], -((got[:, :2] - go) * got[:, 2:]).sum() / (got[:, 2:] ** 2).sum()


def moves(g, cuts):
    """每一格跟前一格：（人動多大, 機器移多少，量不出來的是 nan）。cuts 是切鏡頭的那幾格，不算在動。"""
    g = g.astype(np.float32)
    n = len(g)
    cam, act = np.zeros((n, 3)), np.zeros(n)
    for i in range(1, n):
        if i in cuts:
            continue
        go = drift(g[i - 1], g[i])
        cam[i] = go or np.nan
        dx, dy = (int(round(v)) for v in go[:2]) if go else (0, 0)
        act[i] = np.abs(g[i] - np.roll(g[i - 1], (-dy, -dx), (0, 1)))[8:-8, 8:-8].mean()
    return act, cam


def rig(g, cam, fps, start=0.0):
    """這個鏡頭的機器怎麼動：固定、手持、往上抬、慢慢推近……只有中間一小段在動的，寫是第幾秒。"""
    n = len(g)
    if n < 4:
        return "固定"
    known = ~np.isnan(cam[1:, 0])
    if known.mean() < 0.4:
        return "動得太快，量不出來"
    step, g = np.nan_to_num(cam[1:]), g.astype(np.float32)
    shake = np.abs(np.diff(step[:, :2], axis=0))[known[1:] & known[:-1]].mean() if (known[1:] & known[:-1]).any() else 0

    def far_apart(i, j):                                 # 很慢的移動，一格一格量會少算一半：先隔一秒量，量不出來再切一半
        go = drift(g[i], g[j]) if j - i > 1 else None
        if go:
            step[i:j] = np.array(go) / (j - i)
        elif j - i > 3:
            far_apart(i, (i + j) // 2)
            far_apart((i + j) // 2, j)
    for i in range(0, n - 1, max(2, round(fps))):
        far_apart(i, min(n - 1, i + max(2, round(fps))))
    way = np.cumsum(step, 0) / (96, 96, 1)
    out = []
    for k, (less, more) in enumerate((("往左", "往右"), ("往上抬", "往下"), ("拉遠", "推近"))):
        far = way[-1, k]
        if abs(far) < (0.12 if k < 2 else 0.09):
            continue
        part = np.flatnonzero((way[:, k] / far > 0.1) & (way[:, k] / far < 0.9))
        s, t = (part[0], part[-1] + 1) if len(part) else (0, n - 1)
        long = max((t - s) / fps, 1 / fps)
        word = less if far < 0 else more
        word = "很快%s" % word if abs(far) / long > 0.5 else "慢慢%s" % word if abs(far) / long < 0.1 else word
        out.append((abs(far), word + ("（%.1f 到 %.1f 秒）" % (start + s / fps, start + t / fps) if long < 0.6 * n / fps and n / fps > 3 else "")))
    out = [w for _, w in sorted(out, reverse=True)[:2]]
    if shake > (0.45 if out else 0.22):
        out.append("手持" if out else "手持，會晃")
    return "，".join(out) or "固定"


def sound(path, a, b):
    """聲音大小（每 0.05 秒一格，分貝）。"""
    try:
        raw = media.ff("-ss", "%.3f" % a, "-t", "%.3f" % (b - a), "-i", path, "-vn", "-ar", 16000, "-ac", 1, "-f", "f32le", "-", wait=900)
    except RuntimeError:
        return np.zeros(0), np.zeros(0, np.float32)
    x = np.frombuffer(raw, np.float32)
    n = 800
    return 10 * np.log10((x[:len(x) // n * n].reshape(-1, n) ** 2).mean(1) + 1e-10) if len(x) >= n else np.zeros(0), x


def hits(e):
    """突然很大聲的那幾下：（第幾格, 比前面大多少）。"""
    out = []
    for i in range(2, len(e)):
        up = e[i] - max(e[max(0, i - 6):i - 1].mean(), -70)
        if up > 12 and e[i] > -38 and e[i] >= e[max(0, i - 3):i + 4].max() and (not out or i - out[-1][0] > 5):
            out.append((i, up))
    return out


def quiet(e):
    """安靜下來的那幾段：[(從第幾格, 到第幾格)]，半秒以上。"""
    if not len(e):
        return []
    on = e < min(-42, np.percentile(e, 90) - 22)
    d = np.flatnonzero(np.diff(np.r_[0, on.astype(int), 0]))
    return [(s, t) for s, t in zip(d[::2], d[1::2]) if t - s >= 10]


def native(w):
    """聽寫出來的是簡體字，換成繁體。台灣電腦也打得出來的那幾個（么、后、里），看前後的字才換。"""
    from writer import BACK
    for a, b in (("么", "麼"), ("(?<![皇王太影天歌母])后", "後"), ("(?<![公英海鄰千萬故])里(?![長民])", "裡"), ("干(?=[嘛吗嗎什掉活过過得])", "幹"), ("(?<!茶)几", "幾"), ("准(?=[备備时時确確])", "準")):
        w = re.sub(a, b, w)
    return w.translate(BACK)


def hear(models, x):
    """講了什麼話：[(幾秒, 幾秒, 字)]。沒裝耳朵就是空的。另外開一個程式跑，它當掉不會拖累主機。"""
    at = os.path.join(models, "ear")
    if not len(x) or not os.path.isfile(os.path.join(at, "model.int8.onnx")):
        return []
    try:
        p = subprocess.run([sys.executable.replace("pythonw", "python"), "-s", "-X", "utf8", os.path.abspath(__file__), at], input=x.astype("<f4").tobytes(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=900, creationflags=proc.HIDE)
        return [(round(s, 1), round(t, 1), native(w)) for s, t, w in json.loads(p.stdout.decode("utf-8").splitlines()[-1])]
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return []


def look(path, a=None, b=None, models=""):
    """整段量一遍。a、b 是這支影片裡的第幾秒；量出來的時間都從這一段的開頭算起。"""
    total, w, h, loud = probe(path)
    a, b = max(0.0, a or 0.0), min(total, b or total)
    if b - a < 0.3:
        raise RuntimeError("這支影片只有 %.1f 秒，你寫的那一段不在裡面" % total)
    sec = b - a
    fps = 12 if sec <= 90 else 6 if sec <= 600 else 3 if sec <= 2400 else 1.5
    fine = grays(path, a, b, fps * 2)                       # 找切點要看細一倍，動作快的才分得出來
    long = sec > LONG
    skip = blank(fine, fps * 2) if long else (0, 0)      # 整支的：片頭片尾黑底的字幕不算，不然「最後停多久」量到的是工作人員名單
    if any(skip):
        fine = fine[skip[0]:len(fine) - skip[1]]
        a, b = a + skip[0] / fps / 2, b - skip[1] / fps / 2
        sec = b - a
    found, g = splits(fine, fps * 2), fine[::2]
    cuts = sorted({-(-i // 2) for i in found})
    act, cam = moves(g, cuts)
    edge = [0] + cuts + [len(g)]
    shots = [{"a": round(s / fps, 2), "b": round(t / fps, 2), "rig": rig(g[s:t], cam[s:t], fps, s / fps), "act": float(act[s:t].mean()), "light": float(g[s:t].mean())} for s, t in zip(edge, edge[1:]) if t > s]
    top = []
    smooth = np.convolve(act, np.ones(3) / 3, "same") if len(act) > 3 else act
    for i in np.argsort(-smooth):
        if len(top) == 5 or smooth[i] < max(2.0, 1.6 * np.median(smooth)):
            break
        if all(abs(i - j) > 0.7 * fps for j in top) and all(abs(i - c) > 1 for c in cuts):
            top.append(int(i))
    calm, rest_ = smooth < max(0.8, 0.3 * np.percentile(smooth, 90)), []      # 幾乎不動的那幾段
    for s, t in zip(*[iter(np.flatnonzero(np.diff(np.r_[0, calm.astype(int), 0])))] * 2):
        if t - s >= 0.4 * fps:
            rest_.append((round(float(s) / fps, 1), round(float(t) / fps, 1)))
    e, x = sound(path, a, b) if loud else (np.zeros(0), np.zeros(0, np.float32))
    talk = hear(models, x) if models else []
    bang = [(round(i * 0.05, 2), round(float(u))) for i, u in hits(e)]
    bang = [h for h in bang if not any(s - 0.2 <= h[0] <= t for s, t, _ in talk)]      # 有人開口講話也是突然變大聲，那不算
    return {"len": round(total, 1), "a": round(a, 1), "b": round(b, 1), "size": [w, h], "shots": shots,
            "peaks": sorted((round(i / fps, 2), round(float(smooth[i] / (np.median(smooth) + 0.5)), 1)) for i in top),
            "hits": bang[:40], "quiet": [(round(float(s) * 0.05, 1), round(float(t) * 0.05, 1)) for s, t in quiet(e)][:20], "still": rest_[:20],
            "loud": bool(len(e)) and float(np.percentile(e, 95)) > -60, "talk": talk, "light": float(g.mean()), "skip": [round(k / fps / 2, 1) for k in skip], "all": long}


# ---------------------------------------------------------------- 看
def spread(l, n):
    """一排裡面平均挑 n 個。"""
    return l if len(l) <= n else [l[int(round(i * (len(l) - 1) / max(1, n - 1)))] for i in range(n)]


def moments(d, most=16):
    """要看哪幾格，一組最多四格：[(是不是同一個鏡頭, [幾秒, …])]。最重的那一下前後看細一點，其他照鏡頭長短分，每個鏡頭至少一格。鏡頭比格子多，就平均挑。"""
    end = d["b"] - d["a"] - 0.04
    shots = [(s["a"], min(s["b"], end)) for s in d["shots"] if min(s["b"], end) - s["a"] > 0.12] or [(0.0, end)]
    if taste(d):                                         # 看整支的味道：從頭到尾平均抽，短的鏡頭抽中間那一格
        t = []
        for i in range(most):
            x = end * (i + 0.5) / most
            a, b = next((s for s in shots if x < s[1]), shots[-1])
            x = x if b - a > end / most else (a + b) / 2
            if not t or x - t[-1] > 0.4:
                t.append(round(x, 2))
        part = [[float(x) for x in g] for g in np.array_split(t, -(-len(t) // 4))]
        return [(len(g) > 2 and any(a <= g[0] and g[-1] <= b for a, b in shots), g) for g in part]
    top, loud = ([t for t, _ in sorted(d[k], key=lambda p: -p[1])] for k in ("peaks", "hits"))
    near = [t + k for t in top[:1] for k in (-0.35, -0.1, 0.15, 0.6)]
    near += [t + k for t in loud[:1] if all(abs(t - p) > 0.5 for p in top[:1]) for k in (-0.1, 0.25)]
    near = [x for i, x in enumerate(near) if all(abs(x - y) > 0.08 for y in near[:i])]
    room, out = most - len(near), []
    some = spread(shots, room)
    whole = sum(b - a for a, b in some)
    for a, b in shots:
        here = sorted(round(x, 2) for x in near if a + 0.03 <= x <= b - 0.05)
        n = max(0 if here else 1, int(round(room * (b - a) / whole)), 3 - len(here) if len(shots) * 3 <= most and b - a > 0.6 else 0) if (a, b) in some else 0      # 鏡頭不多的時候，一個至少三格，才講得出動作
        t = here or [round(a + (b - a) * (i + 0.5) / n, 2) for i in range(n)]
        for _ in range(n if here else 0):                # 空得最多的地方補一格
            x = max((a + (b - a) * k / 24 for k in range(1, 24)), key=lambda x: min(abs(x - y) for y in t))
            if min(abs(x - y) for y in t) > 0.15:
                t = sorted(t + [round(x, 2)])
        for g in np.array_split(t, max(1, -(-len(t) // 4))) if t else ():
            g = [float(x) for x in g]
            if out and len(g) < 3 and not out[-1][0] and len(out[-1][1]) + len(g) <= 4:      # 短的鏡頭湊在一起看
                out[-1][1].extend(g)
            else:
                out.append((len(g) > 2, g))
    return out


def picture(path, t, size, start=0.0, wide=1024):
    """那一秒的畫面，左上角寫第幾秒。start 是這一段從影片的第幾秒開始。"""
    from PIL import ImageDraw, ImageFont
    w, h = size
    k = min(1, wide / max(w, h))
    raw = media.ff("-ss", "%.3f" % (start + t), "-i", path, "-frames:v", 1, "-vf", "scale=%d:%d" % (max(2, round(w * k / 2) * 2), max(2, round(h * k / 2) * 2)), "-f", "image2pipe", "-c:v", "png", "-")
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    p = ImageDraw.Draw(im)
    try:
        f = ImageFont.load_default(size=26)
    except TypeError:
        f = ImageFont.load_default()
    p.rectangle((0, 0, 104, 36), fill=(0, 0, 0))
    p.text((8, 3), "%.1f s" % t, fill=(255, 255, 255), font=f)
    out = io.BytesIO()
    im.save(out, "JPEG", quality=88)
    return base64.b64encode(out.getvalue()).decode()


def views(ask, path, d, groups):
    """請模型一格一格講。一次最多四張，太多它會搞混。回傳（[(幾秒, 看到什麼)], [(從幾秒, 到幾秒, 怎麼動)]）。
    上一組講的不餵給它：講錯一次，後面會跟著錯（真的跑過，一件沒有的事講了九格）。"""
    out, move = [], []
    for same, part in groups:
        try:
            text = ask(SEE % {"n": len(part)} + (LINK if same else ""), "這 %d 張是第 %s 秒。" % (len(part), "、".join("%.1f" % t for t in part)), 0.2, images=[picture(path, t, d["size"], d["a"]) for t in part], most=600)
        except urllib.error.HTTPError:                # 這顆只看得懂字。量到的照樣有用，講出來讓他自己決定要不要換一顆
            if out:
                raise
            d["blind"] = True
            return [], []
        lines = [x.strip().replace("**", "") for x in text.splitlines() if x.strip()]
        link = [m.group(1).strip() for x in lines for m in [re.match(r"^[\s*\-•]*連起來\s*[｜|：:，,]\s*(.+)$", x)] if m]
        lines = [x for x in lines if "連起來" not in x[:6]]
        rows = [m.group(1).strip() for x in lines for m in [re.match(r"^[\s*\-•]*(?:第)?\s*[\d.]+\s*(?:秒|s)?\s*[｜|：:，,]\s*(.+)$", x)] if m]
        if len(rows) < len(part):                      # 沒照格式寫：一行當一張
            rows = [x.strip(" *-•") for x in lines if len(x) > 5]
        out += list(zip(part, rows))
        if same and link:
            move.append((part[0], part[-1], re.sub(r"^(?:從)?第?(?:一張|[\d.]+ ?秒)到(?:最後一張|第? ?[\d.]+ ?秒)[，,：:]?\s*", "", link[0])))
    return out, move


def beats(d, seen, move=()):
    """幾秒到幾秒發生什麼：畫面、動作、聲音、切點排在同一條時間線上。"""
    at = [(t, "看到", w) for t, w in seen] + [(a, "動作", "到 %.1f 秒，%s" % (b, w)) for a, b, w in move]
    at += [(s["a"], "切", "換鏡頭（%s）" % s["rig"]) for s in d["shots"][1:]]
    hush = list(d["quiet"])
    for t, u in [h for h in d["hits"] if h[1] >= 14][:8]:
        after = next((q for q in hush if 0 < q[0] - t < 1.2), None)
        at.append((t, "聲音", "突然很大聲" + ("，然後安靜 %.1f 秒" % (after[1] - after[0]) if after else "")))
        if after:
            hush.remove(after)
    at += [(s, "聲音", "安靜下來，%.1f 秒" % (t - s)) for s, t in hush][:6]
    at += [(s, "講話", "「%s」" % w[:40]) for s, t, w in d["talk"]][:12]
    return sorted(at, key=lambda x: (x[0], x[1] != "切"))


def numbers(d):
    """量出來的，用白話講。"""
    sec, n = d["b"] - d["a"], len(d["shots"])
    long = [s["b"] - s["a"] for s in d["shots"]]
    rigs = [s["rig"] for s in d["shots"]]
    out = ["長度 %.1f 秒，%s" % (sec, "一個鏡頭到底" if n == 1 else "%d 個鏡頭，平均 %.1f 秒切一次，最短 %.1f 秒，最長 %.1f 秒" % (n, sec / n, min(long), max(long)))]
    kind = [re.sub("（.+?秒）|很快|慢慢", "", r) for r in rigs]
    kinds = sorted(dict.fromkeys(kind), key=lambda k: -kind.count(k))
    out.append("機器：%s" % (rigs[0] if n == 1 else kinds[0] if len(kinds) == 1 else "多半%s（%d / %d 個鏡頭）" % (kinds[0], kind.count(kinds[0]), n) if kind.count(kinds[0]) * 2 > n else "；".join("%d 個%s" % (kind.count(k), k.replace("，", "、")) for k in kinds[:4])))
    out.append("亮度：%s" % ("很暗" if d["light"] < 50 else "偏暗" if d["light"] < 90 else "普通" if d["light"] < 160 else "很亮"))
    if d["peaks"]:
        out.append("動得最大的時候：%s" % "、".join("%.1f 秒" % t for t, _ in d["peaks"]))
    if not d["loud"]:
        out.append("沒有聲音")
    else:
        talk = sum(t - s for s, t, _ in d["talk"])
        out += [x for x in ("突然很大聲：%s" % "、".join("%.1f 秒" % t for t, _ in d["hits"][:6]) if d["hits"] else "", "安靜下來：%s" % "、".join("%.1f–%.1f 秒" % q for q in d["quiet"][:5]) if d["quiet"] else "", "講話佔 %d%%" % round(100 * talk / sec) if d["talk"] else "") if x]
    return out


def flavor(d):
    """一整支的味道：快慢怎麼變、開場多久才出事、中間最長安靜多久、最後停多久。"""
    sec, n, out = d["b"] - d["a"], len(d["shots"]), []
    first, last = (sum(1 for s in d["shots"] if a <= s["a"] < b) for a, b in ((0, sec / 3), (sec * 2 / 3, sec)))
    a, b = (sec / 3 / max(1, k) for k in (first, last))
    if n < 4:
        out.append("整支只有 %d 個鏡頭，平均 %.0f 秒才換一次" % (n, sec / n))
    elif max(a, b) > 1.6 * min(a, b):
        out.append("%s：開頭平均 %.1f 秒換一個鏡頭，最後平均 %.1f 秒" % ("前面慢、後面快" if a > b else "前面快、後面慢", a, b))
    else:
        out.append("從頭到尾差不多快，大約每 %.1f 秒換一個鏡頭" % (sec / n))
    big = sorted([t for t, u in d["hits"] if u >= 18] + [t for t, _ in d["peaks"]])
    if big:
        out.append("一開場就有大動作或很大聲" if big[0] < 3 else "開場 %.0f 秒都很平常，才有第一個大動作或很大聲" % big[0])
    calm = max(d["quiet"], key=lambda q: q[1] - q[0], default=None)
    if calm and calm[1] - calm[0] >= 1.5 and calm[1] < sec - 1:
        out.append("中間整個安靜下來 %.1f 秒（%.0f 秒的時候），再繼續" % (calm[1] - calm[0], calm[0]))
    tail = sec - max([t for t, _ in d["hits"]] + [t for t, _ in d["peaks"]] + [t for _, t, _ in d["talk"]] + [d["shots"][-1]["a"]])
    if tail >= 2:
        out.append("最後一句、最後一下都結束以後，還多留 %.0f 秒才收" % tail)
    return out


def taste(d):
    """要看的是整支的味道，不是一個鏡頭一個鏡頭學。扣掉黑底字幕以前就決定好了。"""
    return d.get("all", d["b"] - d["a"] > LONG)


def shape(d, line):
    """整支怎麼走：開頭、中間、最後三段，每段多久切一次、哪裡突然很大聲、安靜多久、有沒有人講話、看到什麼。一格一格列會有幾十行，誰都記不住。"""
    sec, out = d["b"] - d["a"], []
    for k, name in enumerate(("開頭", "中間", "最後")):
        a, b = sec * k / 3, sec * (k + 1) / 3
        n = sum(1 for s in d["shots"] if a <= s["a"] < b or s["a"] < a and s["b"] >= b)      # 一顆長鏡頭跨過整段，也算這段有一個
        loud, hush = sum(1 for t, u in d["hits"] if a <= t < b and u >= 14), max([min(t, b) - max(s, a) for s, t in d["quiet"]] or [0])
        talk = sum(max(0, min(t, b) - max(s, a)) for s, t, _ in d["talk"])
        say = ["%d 個鏡頭，平均 %.1f 秒一個" % (n, (b - a) / n) if n > 1 else "幾乎沒有切", "突然很大聲 %d 次" % loud if loud else "", "最長安靜 %.1f 秒" % hush if hush >= 1 else "", "講話佔 %d%%" % round(100 * talk / (b - a)) if talk > 1 else "沒有人講話" if d["talk"] or k == 0 and d["loud"] else ""]
        seen = [w for t, kind, w in line if kind == "看到" and a <= t < b]
        seen = [seen[int(round(i * (len(seen) - 1) / 2))] for i in range(3)] if len(seen) > 3 else seen
        out.append((a, "段落", "%s這段 %.0f 秒，%s%s" % (name, b - a, "；".join(filter(None, say)), "。看到：" + "；".join(w.rstrip("。") for w in seen) if seen else "")))
    return out


def habits(d):
    """量得到的拍法，寫成照著做得出來的話。模型在這裡最會講空話，所以數字的這幾條不讓它寫。"""
    sec, n, out = d["b"] - d["a"], len(d["shots"]), []
    if taste(d):
        return flavor(d)
    cut, long = [s["a"] for s in d["shots"][1:]], [s["b"] - s["a"] for s in d["shots"]]
    if n == 1:
        out.append("一個鏡頭到底，不切。機器%s" % d["shots"][0]["rig"])
    elif n > 2:
        out.append("大約每 %.1f 秒換一個鏡頭，最短的只有 %.1f 秒" % (sec / n, min(long)))
    loud = [t for t, u in d["hits"] if u >= 14]
    into, away = [t - c for t in loud for c in cut if 0 <= t - c <= 0.4], [c - t for t in loud for c in cut if 0 < c - t <= 0.4]
    if into and len(into) * 2 >= min(len(loud), 4):
        out.append("一換鏡頭就打到：切過去 %.1f 秒，聲音就下去，不要先讓人看清楚" % max(0.1, sum(into) / len(into)))
    elif away and len(away) * 2 >= min(len(loud), 4):
        out.append("打到之後 %.1f 秒就切走，不要停在那裡看" % max(0.1, sum(away) / len(away)))
    big = max(d["hits"], key=lambda h: h[1])[0] if d["hits"] else d["peaks"] and max(d["peaks"], key=lambda p: p[1])[0]
    if big:
        mute = next((q for q in d["quiet"] if 0 <= big - q[1] < 0.6), None)
        hold = next((q for q in d["still"] if 0 <= big - q[1] < 0.8), None)
        after = next((q for q in d["quiet"] if 0 < q[0] - big < 1.0), None)
        if hold or mute:
            out.append("最重的那一下之前，先%s %.1f 秒" % ("停住、沒有聲音" if hold and mute else "停住不動" if hold else "安靜", (hold or mute)[1] - (hold or mute)[0]))
        if after:
            out.append("最重的那一下之後，整個安靜 %.1f 秒" % (after[1] - after[0]))
    return out[:4]


def card(ask, path, name="", a=None, b=None, want="", models="", say=lambda x: None):
    """整件事做一次，回傳卡片的字（他看得懂、可以直接改），格式跟 skills/play/cards 一樣，寫戲的時候才拿得到。"""
    say("正在量切點和聲音")
    d = look(path, a, b, models)
    say("正在一格一格看")
    line, num = beats(d, *views(ask, path, d, moments(d))), numbers(d)
    facts = "%s\n時間線：\n%s\n" % ("\n".join(num), "\n".join("%.1f 秒｜%s" % (t, w) for t, _, w in line))
    say("正在寫成參考卡")
    got = {}
    for warm in (0.4, 0.7):
        new = four(ask(WHOLE if taste(d) else SUM, ("導演要學的是：%s\n\n" % want if want else "") + facts + "\n第一行從「這段在演：」開始寫，總共四行。", warm, most=700))
        got = {**new, **got}
        if len(got) == len(KEYS):
            break
    return put(d, name, want, num, line, got), d


def four(text):
    """它寫的那四行。小模型常常只記得寫第一行的名字，後面幾行沒名字就照順序認；「照著做」也常常分成好幾行寫。"""
    got, loose, now = {}, [], ""
    for x in text.splitlines():
        x = re.sub(r"^[\s*#\-•]*(?:\d+\s*[.、）)])?\s*", "", x).replace("**", "").strip()
        m = re.match(r"(%s)\s*[：:]\s*(.*)$" % "|".join(KEYS), x)
        if m:
            now = m.group(1) if m.group(1) not in got else ""
            if now:
                got[now] = m.group(2)
        elif x and now and not got[now]:
            got[now] = x
        elif x:
            loose.append(x)
    miss = [k for k in KEYS if not got.get(k)]
    if miss and len(loose) >= len(miss):
        got.update(zip(miss, loose))
        loose = loose[len(miss):]
    if loose and now == KEYS[-1]:
        got[now] = "；".join([got[now]] + loose)
    return {k: v for k, v in got.items() if v}


def titled(name):
    """當標題，也當檔名。"""
    return re.sub(r'[\\/:*?"<>|#.\r\n\t]', "", name or "").strip()[:24].strip() or "參考片段"


def put(d, name, want, num, line, got):
    """卡片長這樣。"""
    name = titled(name)
    head, tail = d.get("skip") or (0, 0)
    whole = d["a"] - head < 0.1 and d["b"] + tail > d["len"] - 0.1
    black = "、".join("%s %.0f 秒" % (k, v) for k, v in (("片頭", head), ("片尾", tail)) if v)
    rows = ["# " + name, "用在：" + name, "看的是：%s%s" % ("整支，%.0f 秒。" % d["len"] + ("%s是黑底字幕，沒有算%s。" % (black, "，下面的秒數從第 %.1f 秒開始數" % head if head else "") if black else "") if whole else "影片的 %.1f 到 %.1f 秒。下面的秒數從這段的開頭算。" % (d["a"], d["b"]), want.strip())]
    if d.get("blind"):
        got = {k: v for k, v in got.items() if k == "照著做"}
        rows.append("畫面：現在這顆副導看不懂圖片，下面只有量到的數字。換一顆看得懂圖的，再看一次。")
    rows += ["%s：%s" % (k, got[k]) for k in KEYS[:3] if k in got]
    rows += ["", "## 量到的"] + ["- " + x for x in num]
    rows += ["", "## 節奏"] + ["- %.1f 秒：%s" % (t, w) for t, _, w in (shape(d, line) if taste(d) else thin(line))]
    do = habits(d)
    do += [x for x in (EMPTY.sub("", re.sub(r"^\s*(?:\d+\s*[.、）)]|[-•])\s*", "", x).strip(" 。")) for x in re.split("[；;]", got.get("照著做", ""))) if len(x) > 3 and not re.search(r"(鏡頭|畫面).{0,6}(最長|最短|平均|超過|低於)|[\d.]+ ?秒|哪[一裡邊隻]", x)][:min(3, 6 - len(do))]      # 自己編的秒數、照抄問題的，不要
    return "\n".join(rows + ["", "## 寫"] + ["- " + x for x in do or ["照上面的節奏。"]]) + "\n"


def thin(line, most=13):
    """太長的時間線留重點：切點、動作、聲音全留，看到的平均抽掉幾格。"""
    seen = [x for x in line if x[1] == "看到"]
    room = max(4, most - (len(line) - len(seen)))
    if len(seen) > room:
        seen = [seen[int(round(i * (len(seen) - 1) / (room - 1)))] for i in range(room)]
    return sorted([x for x in line if x[1] != "看到"][:most] + seen, key=lambda x: (x[0], x[1] != "切"))


def save(folder, text):
    """存成一張卡，檔名就是標題。同一個標題的會蓋掉。"""
    name = titled(next((x.lstrip("# ") for x in text.splitlines() if x.startswith("# ")), ""))
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, name + ".md.part"), "w", encoding="utf-8-sig", newline="\n") as f:
        f.write(text.strip() + "\n")
    proc.swap(os.path.join(folder, name + ".md.part"), os.path.join(folder, name + ".md"))
    return name


def start(cfg, store, writer, more):
    """main.py --watch 後面那串。"""
    import models
    opt, rest = {}, list(more)
    for k in ("--from", "--to", "--want", "--name"):
        if k in rest:
            i = rest.index(k)
            opt[k[2:]] = "".join(rest[i + 1:i + 2])
            del rest[i:i + 2]
    path = rest[0] if rest else ""
    if not os.path.isfile(path):
        print("要看哪一支？照這樣寫：--watch 影片檔 --from 12 --to 18 --want \"要學它什麼\" --name 打架那段")
        return 2
    gone = models.trouble(cfg, "writer")
    if gone:
        print(gone)
        return 2
    num = lambda k: float(opt[k]) if re.fullmatch(r"\d+(\.\d+)?", opt.get(k) or "") else None
    try:
        text, _ = card(writer.ask, path, opt.get("name") or os.path.splitext(os.path.basename(path))[0], num("from"), num("to"), opt.get("want") or "", cfg.path("models"), lambda x: print(x, flush=True))
    except (RuntimeError, OSError) as e:
        print("沒看成：%s" % e)
        return 1
    finally:
        writer.stop()
    at = store.path("learned")
    print(text + "\n存在 %s" % os.path.join(at, save(at, text) + ".md"))
    return 0


def main():
    """耳朵：從標準輸入拿 16 kHz 的聲音，切成一段一段聽寫。"""
    import sherpa_onnx
    at = sys.argv[1]
    x = np.frombuffer(sys.stdin.buffer.read(), "<f4")
    ear = sherpa_onnx.OfflineRecognizer.from_sense_voice(os.path.join(at, "model.int8.onnx"), os.path.join(at, "tokens.txt"), num_threads=2, use_itn=True, language="auto")
    e = 10 * np.log10((x[:len(x) // 800 * 800].reshape(-1, 800) ** 2).mean(1) + 1e-10)
    on = e > max(-46, np.percentile(e, 90) - 26) if len(e) else np.zeros(0, bool)
    d, part = np.flatnonzero(np.diff(np.r_[0, on.astype(int), 0])), []
    for s, t in zip(d[::2], d[1::2]):
        if part and s - part[-1][1] < 8 and t - part[-1][0] < 240:
            part[-1][1] = t
        elif t - s >= 4:
            part.append([s, t])
    out = []
    for s, t in part[:200]:
        r = ear.create_stream()
        r.accept_waveform(16000, x[max(0, s * 800 - 1600):t * 800 + 1600])
        ear.decode_stream(r)
        w = r.result.text.strip()
        if len(re.findall(r"[\u3400-\u9fff]|[A-Za-z]+", w)) > 1:      # 只聽到一個英文字（Yeah、Wow）多半是雜音
            out.append((s * 0.05, t * 0.05, w))
    print("\n" + json.dumps(out))


if __name__ == "__main__":
    main()

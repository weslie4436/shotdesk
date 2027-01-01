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

LONG = 45                                              # 超過這麼多秒就當成「看整支的味道」，不逐格講
KEYS = ("這段在演", "畫面", "為什麼有感覺", "照著做")

SEE = """你在幫導演看一段參考影片。下面 %(n)d 張圖是同一段影片照時間順序抓的，每張左上角寫著第幾秒。
一張圖寫一行，格式：「秒數｜看到什麼」。寫三樣：誰在畫面哪裡、身體和手正在做什麼、碰到什麼或看哪裡。跟前一張不一樣的地方要講出來。
只寫看得到的，不要猜劇情、不要形容好不好看、不要寫心情。用台灣的中文，一行 15 到 40 個字。"""

SUM = """你是台灣短片的副導。導演給你一段參考影片，要你學它的拍法。下面是量出來的數字和看到的畫面。
照這四格寫，一格一行，每行從格子的名字開始。用白話，不要寫空話。
這段在演：一句話，誰對誰做了什麼，從什麼變成什麼。
畫面：機器擺哪裡、多近、動不動，人在畫面哪裡。
為什麼有感覺：講時間和先後，例如哪裡先停住、哪裡比想的快、哪裡突然沒聲音。
照著做：寫 3 到 5 件下次拍別的故事也用得上的做法，用「；」隔開。每一件都要具體，有秒數、有先後，不要提到影片裡的人是誰、穿什麼。"""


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


def moves(g, fps):
    """每一格跟前一格差多少：（切點, 人動多大, 機器移多少）。"""
    g = g.astype(np.float32)
    n = len(g)
    if n < 3:
        return [], np.zeros(n), np.zeros((n, 2))
    d = np.diff(g, axis=0)
    d = np.abs(d - np.median(d, (1, 2), keepdims=True))      # 整片一起變亮變暗（閃光、開燈）不算
    raw, part = np.r_[0, d.mean((1, 2))], d.reshape(n - 1, 8, g.shape[1] // 8, 8, -1).mean((2, 4))      # part：畫面分成 64 塊，每一塊變多少
    cuts = []
    for i in range(1, n):
        near = np.median(np.r_[raw[max(1, i - 5):i], raw[i + 1:i + 6]])
        busy = 0.3 * max(8.0, min(g[i - 1].std(), g[i].std()))      # 暗的、灰灰的片子本來就差不多，門檻要跟著低
        if raw[i] > busy and raw[i] > 2.6 * (near + 1) and raw[i] >= raw[max(0, i - 2):i + 3].max() and (part[i - 1] > 0.6 * busy).mean() > 0.6:      # 整個畫面都換了才是切。一個東西突然衝進來，只有那幾塊變
            cuts.append(i)
    cam, act = np.zeros((n, 2)), np.zeros(n)
    for i in range(1, n):
        if i in cuts:
            continue
        x, y, sure = shift(g[i - 1], g[i])
        if sure > 0.04 and abs(x) < 24 and abs(y) < 24:
            cam[i] = x, y
        dx, dy = int(round(cam[i][0])), int(round(cam[i][1]))
        moved = np.roll(g[i - 1], (-dy, -dx), (0, 1))
        act[i] = np.abs(g[i] - moved)[8:-8, 8:-8].mean()
    return cuts, act, cam


def rig(cam, fps):
    """這個鏡頭的機器怎麼動：固定、手持、橫移……"""
    if len(cam) < 4:
        return "固定"
    step, sec = cam[1:], (len(cam) - 1) / fps
    go, shake = step.sum(0), np.abs(np.diff(step, axis=0)).mean()
    far = np.abs(go) / 96
    if far.max() > 0.12 and far.max() / sec > 0.04:
        return ("左右" if far[0] >= far[1] else "上下") + ("甩過去" if far.max() / sec > 0.5 else "移動") + ("，手持" if shake > 0.45 else "")
    return "手持，會晃" if shake > 0.22 else "固定"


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


def hear(models, x):
    """講了什麼話：[(幾秒, 幾秒, 字)]。沒裝耳朵就是空的。另外開一個程式跑，它當掉不會拖累主機。"""
    at = os.path.join(models, "ear")
    if not len(x) or not os.path.isfile(os.path.join(at, "model.int8.onnx")):
        return []
    try:
        p = subprocess.run([sys.executable.replace("pythonw", "python"), "-s", "-X", "utf8", os.path.abspath(__file__), at], input=x.astype("<f4").tobytes(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=900, creationflags=proc.HIDE)
        return [(round(s, 1), round(t, 1), w) for s, t, w in json.loads(p.stdout.decode("utf-8").splitlines()[-1])]
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return []


def look(path, a=None, b=None, models=""):
    """整段量一遍。a、b 是這支影片裡的第幾秒；量出來的時間都從這一段的開頭算起。"""
    total, w, h, loud = probe(path)
    a, b = max(0.0, a or 0.0), min(total, b or total)
    if b - a < 0.3:
        raise RuntimeError("這支影片只有 %.1f 秒，你寫的那一段不在裡面" % total)
    sec = b - a
    fps = 12 if sec <= 90 else 6 if sec <= 600 else 3
    g = grays(path, a, b, fps)
    cuts, act, cam = moves(g, fps)
    edge = [0] + cuts + [len(g)]
    shots = [{"a": round(s / fps, 2), "b": round(t / fps, 2), "rig": rig(cam[s:t], fps), "act": float(act[s:t].mean()), "light": float(g[s:t].mean())} for s, t in zip(edge, edge[1:]) if t > s]
    top = []
    smooth = np.convolve(act, np.ones(3) / 3, "same") if len(act) > 3 else act
    for i in np.argsort(-smooth):
        if len(top) == 5 or smooth[i] < max(2.0, 1.6 * np.median(smooth)):
            break
        if all(abs(i - j) > 0.7 * fps for j in top) and all(abs(i - c) > 1 for c in cuts):
            top.append(int(i))
    e, x = sound(path, a, b) if loud else (np.zeros(0), np.zeros(0, np.float32))
    return {"len": round(total, 1), "a": round(a, 1), "b": round(b, 1), "size": [w, h], "shots": shots,
            "peaks": sorted((round(i / fps, 2), round(float(smooth[i] / (np.median(smooth) + 0.5)), 1)) for i in top),
            "hits": [(round(i * 0.05, 2), round(float(u))) for i, u in hits(e)][:40], "quiet": [(round(s * 0.05, 1), round(t * 0.05, 1)) for s, t in quiet(e)][:20],
            "loud": bool(len(e)) and float(np.percentile(e, 95)) > -60, "talk": hear(models, x) if models else [], "light": float(g.mean())}


# ---------------------------------------------------------------- 看
def spread(l, n):
    """一排裡面平均挑 n 個。"""
    return l if len(l) <= n else [l[int(round(i * (len(l) - 1) / max(1, n - 1)))] for i in range(n)]


def moments(d, most=12):
    """要看哪幾格：最重的那一下前後看細一點，每個鏡頭至少看一格，還有空位再看鏡頭的頭和尾。"""
    end, short = d["b"] - d["a"] - 0.04, d["b"] - d["a"] <= LONG
    top, loud = ([t for t, _ in sorted(d[k], key=lambda p: -p[1])] for k in ("peaks", "hits"))
    near = [(t, (-0.35, -0.12, 0.05, 0.3, 0.8)) for t in top[:1]] + [(t, (-0.15, 0.15, 0.6)) for t in top[1:2]]
    near += [(t, (-0.1, 0.2)) for t in loud[:1] if all(abs(t - p) > 0.5 for p, _ in near)]
    out = {min(end, max(0, round(t + k, 2))) for t, ks in near for k in (ks if short else (-0.2, 0.2))}
    far = lambda x: all(abs(x - y) > 0.25 for y in out)
    out |= set(spread([round((s["a"] + s["b"]) / 2, 2) for s in d["shots"] if not any(s["a"] <= x < s["b"] for x in out)], max(3, most - len(out))))
    ends = [round(x, 2) for s in d["shots"] if s["b"] - s["a"] > 0.6 for x in (s["a"] + 0.08, s["b"] - 0.12)]
    out |= set(spread([x for x in ends if 0 <= x <= end and far(x)], max(0, most - len(out))))
    return sorted(out)


def picture(path, t, size, start=0.0, wide=640):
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


def views(ask, path, d, times, each=4):
    """請模型一格一格講。一次給四張，太多它會搞混。回傳 [(幾秒, 看到什麼)]。"""
    out = []
    for i in range(0, len(times), each):
        part = times[i:i + each]
        try:
            text = ask(SEE % {"n": len(part)}, "這 %d 張是第 %s 秒。%s" % (len(part), "、".join("%.1f" % t for t in part), "上一張看到：" + out[-1][1] if out else ""), 0.2, images=[picture(path, t, d["size"], d["a"]) for t in part], most=500)
        except urllib.error.HTTPError:                # 這顆只看得懂字。量到的照樣有用，講出來讓他自己決定要不要換一顆
            if out:
                raise
            d["blind"] = True
            return []
        rows = [m.group(2).strip() for x in text.splitlines() for m in [re.match(r"^[\s*\-•]*(?:第)?\s*([\d.]+)\s*(?:秒|s)?\s*[｜|：:，,]\s*(.+)$", x)] if m]
        if len(rows) < len(part):                      # 沒照格式寫：一行當一張
            rows = [x.strip(" *-•") for x in text.splitlines() if len(x.strip()) > 5]
        out += list(zip(part, rows))
    return out


def beats(d, seen):
    """幾秒到幾秒發生什麼：畫面、聲音、切點排在同一條時間線上。"""
    at = [(t, "看到", w) for t, w in seen]
    at += [(s["a"], "切", "換鏡頭（%s）" % s["rig"]) for s in d["shots"][1:]]
    at += [(t, "聲音", "突然很大聲") for t, u in d["hits"] if u >= 14][:8]
    at += [(s, "聲音", "安靜下來，%.1f 秒" % (t - s)) for s, t in d["quiet"]][:6]
    at += [(s, "講話", "「%s」" % w[:40]) for s, t, w in d["talk"]][:12]
    return sorted(at, key=lambda x: (x[0], x[1] != "切"))


def numbers(d):
    """量出來的，用白話講。"""
    sec, n = d["b"] - d["a"], len(d["shots"])
    long = [s["b"] - s["a"] for s in d["shots"]]
    rigs = [s["rig"] for s in d["shots"]]
    out = ["長度 %.1f 秒，%s" % (sec, "一個鏡頭到底" if n == 1 else "%d 個鏡頭，平均 %.1f 秒切一次，最短 %.1f 秒，最長 %.1f 秒" % (n, sec / n, min(long), max(long)))]
    most = max(dict.fromkeys(rigs), key=rigs.count)
    out.append("機器：%s" % (most if rigs.count(most) == n else "多半%s（%d / %d 個鏡頭）" % (most, rigs.count(most), n)))
    out.append("亮度：%s" % ("很暗" if d["light"] < 50 else "偏暗" if d["light"] < 90 else "普通" if d["light"] < 160 else "很亮"))
    if d["peaks"]:
        out.append("動得最大的時候：%s" % "、".join("%.1f 秒" % t for t, _ in d["peaks"]))
    if not d["loud"]:
        out.append("沒有聲音")
    else:
        talk = sum(t - s for s, t, _ in d["talk"])
        out += [x for x in ("突然很大聲：%s" % "、".join("%.1f 秒" % t for t, _ in d["hits"][:6]) if d["hits"] else "", "安靜下來：%s" % "、".join("%.1f–%.1f 秒" % q for q in d["quiet"][:5]) if d["quiet"] else "", "講話佔 %d%%" % round(100 * talk / sec) if d["talk"] else "") if x]
    return out


def card(ask, path, name="", a=None, b=None, want="", models="", say=lambda x: None):
    """整件事做一次，回傳卡片的字（他看得懂、可以直接改），格式跟 skills/play/cards 一樣，寫戲的時候才拿得到。"""
    say("正在量切點和聲音")
    d = look(path, a, b, models)
    say("正在一格一格看")
    seen = views(ask, path, d, moments(d))
    line, num = beats(d, seen), numbers(d)
    facts = "%s\n時間線：\n%s\n" % ("\n".join(num), "\n".join("%.1f 秒｜%s" % (t, w) for t, _, w in line))
    say("正在寫成參考卡")
    got = {}
    for warm in (0.4, 0.7):
        text = ask(SUM, ("導演要學的是：%s\n\n" % want if want else "") + facts, warm, most=900)
        for x in text.splitlines():
            m = re.match(r"^[\s*#\-•\d.、]*(%s)\**\s*[：:]\s*\**(.+)$" % "|".join(KEYS), x)
            if m:
                got.setdefault(m.group(1), m.group(2).replace("**", "").strip())
        if len(got) == len(KEYS):
            break
    return put(d, name, want, num, line, got), d


def titled(name):
    """當標題，也當檔名。"""
    return re.sub(r'[\\/:*?"<>|#.\r\n\t]', "", name or "").strip()[:24].strip() or "參考片段"


def put(d, name, want, num, line, got):
    """卡片長這樣。"""
    name = titled(name)
    whole = d["a"] < 0.1 and d["b"] > d["len"] - 0.1
    rows = ["# " + name, "用在：" + name, "看的是：%s%s" % ("整支，%.0f 秒。" % d["len"] if whole else "影片的 %.1f 到 %.1f 秒。下面的秒數從這段的開頭算。" % (d["a"], d["b"]), want.strip())]
    if d.get("blind"):
        got = {k: v for k, v in got.items() if k == "照著做"}
        rows.append("畫面：現在這顆副導看不懂圖片，下面只有量到的數字。換一顆看得懂圖的，再看一次。")
    rows += ["%s：%s" % (k, got[k]) for k in KEYS[:3] if k in got]
    rows += ["", "## 量到的"] + ["- " + x for x in num]
    rows += ["", "## 節奏"] + ["- %.1f 秒：%s" % (t, w) for t, _, w in thin(line)]
    do = [x.strip(" 。-") for x in re.split("[；;]", got.get("照著做", "")) if len(x.strip()) > 3][:6]
    return "\n".join(rows + ["", "## 寫"] + ["- " + x for x in do or ["照上面的節奏。"]]) + "\n"


def thin(line, most=14):
    """太長的時間線留重點：切點、聲音全留，看到的平均抽掉幾格。"""
    seen = [x for x in line if x[1] == "看到"]
    room = max(6, most - (len(line) - len(seen)))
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
        if len(re.findall(r"[\u3400-\u9fffA-Za-z]", w)) > 1:
            out.append((s * 0.05, t * 0.05, w))
    print("\n" + json.dumps(out))


if __name__ == "__main__":
    main()

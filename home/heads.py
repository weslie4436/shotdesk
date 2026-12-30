# -*- coding: utf-8 -*-
"""看臉、換回本人的臉。

出圖的模型很會換衣服和換場景，不太記得住一張臉：臉會變圓、變年輕、眼睛變小，一眼就知道換了人。所以靜圖出好之後先比一次，
不像的，就拿這個人核准的照片，挑角度最合的一張，把臉貼回去，多放一張讓你挑。原本那張留著。用哪一顆出圖的模型都一樣。
只貼臉和蓋在臉上的頭髮；髮型外緣、脖子、身體、衣服、光都是機器那張的。

比臉和貼臉要用 cv2 和三個小模型，跟自動檢查一樣另外開一個程式跑，只用處理器，一張大約一兩秒。這個檔有兩頭：
  主機這頭   Heads：出完靜圖叫它一次
  另一頭     python heads.py，JSON 從標準輸入進、從標準輸出出
"""
import json
import os
import subprocess
import sys
import tempfile
import traceback
import zipfile

import numpy as np

import core
import proc

# like：跟核准的臉比，平均到幾分才算像；不到就貼。拿 28 位角色自己的圖量的：同一個人的全身照中間是 0.73，不同人最像的一對 0.51（knowledge/casting.md）
# gain：貼完至少要多像多少才留；turn：頭的角度最多差幾度，再多貼上去是歪的；fit、lips：五官的位置、嘴型最多差臉寬的百分之幾；gaze：眼珠最多差眼睛寬的幾成
# tiny：臉不到幾點高就看不準；big：核准的照片最多放大幾倍，再多會糊；hide：臉被手或東西擋住多少就不貼
LIMIT = {"like": 0.7, "gain": 0.03, "turn": 15, "fit": 4.0, "lips": 3.2, "gaze": 0.13, "tiny": 36, "big": 1.4, "hide": 0.12, "see": 0.6}
KNOWN = ("anchor_face", "face_front", "face_3q", "anchor_head")                                 # 拿來比像不像的
FROM = KNOWN + ("expr_1", "expr_2", "expr_3", "expr_4", "face_side")                            # 拿來貼的：表情、角度愈多，愈挑得到合的

FLIP = "~"                                                 # 左右翻過來的那張，代號後面加這個

# ---------------------------------------------------------------- 主機這頭
class Heads:
    def __init__(self, cfg, store):
        self.cfg, self.store = cfg, store

    def lost(self):
        """少哪幾個小模型。"""
        return [n for n in MODELS if not os.path.isfile(self.cfg.path("models", "check", n))]

    def known(self, people):
        """這幾個人各有哪些核准的照片。一張都沒有的不比。"""
        out = []
        for p in people:
            img = {k: self.store.media_path((p.get("img") or {}).get(k)) for k in FROM}
            img = {k: v for k, v in img.items() if v}
            if any(k in img for k in KNOWN):
                out.append({"id": p["id"], "img": img})
        return out

    def after(self, made, who, new):
        """剛出好的靜圖 made：[(編號, 路徑, 要記的事)]。先比臉，分數記進去；不像的貼好另外存一張。回傳多出來的那幾張，寫法跟 made 一樣。
        who() 要回答（這張圖裡看得到的人, 他們從左到右怎麼站，不知道就是 None），new() 要給下一個編號。圖已經出好了，這裡出什麼問題都只記下來，不能害它變成失敗。"""
        more = []
        try:
            people, order = who()
            known = self.known(people)
            if not made or not known or self.lost():
                return more
            with tempfile.TemporaryDirectory(dir=os.path.dirname(made[0][1])) as tmp:            # 放同一個硬碟，搬過去才是一瞬間
                jobs = [{"pic": path, "to": os.path.join(tmp, "%d.png" % k)} for k, (_, path, _) in enumerate(made)]
                for (mid, path, note), job, got in zip(made, jobs, self.ask(jobs, known, order) or []):
                    if got.get("like"):
                        note["like"] = got["like"]
                    if got.get("why"):
                        note["why"] = got["why"]
                    if got.get("now"):
                        one = new()
                        to = os.path.join(os.path.dirname(path), one + ".png")
                        os.replace(job["to"], to)
                        more.append((one, to, {"like": {**got["like"], **got["now"]}, "face": mid, **({"why": got["why"]} if got.get("why") else {})}))
        except Exception:
            traceback.print_exc()
        return more

    def measure(self, pics, people, order=None):
        """只量不貼，對照組打分數用（exam.py）：每張圖上每個人像幾分、臉比本人圓了百分之幾、頭轉了幾度、在哪裡。[{角色: {like, round, turn, box}}]，量不成就是 None。"""
        who = self.known(people)
        return None if not pics or not who or self.lost() else self.ask([{"pic": x} for x in pics], who, order)

    def ask(self, jobs, who, order=None):
        """叫另一頭做。它出了什麼問題都回 None，圖照樣給你挑，只是沒比過。"""
        cfg = self.cfg.get("check") or {}
        job = {"models": self.cfg.path("models", "check"), "limit": {k: cfg[k] for k in LIMIT if k in cfg and k != "see"}, "jobs": jobs, "who": who, "order": order}
        try:
            p = subprocess.run([sys.executable.replace("pythonw", "python"), "-s", "-X", "utf8", os.path.join(core.ROOT, "home", "heads.py")], input=json.dumps(job, ensure_ascii=False).encode("utf-8"),
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60 + 60 * len(jobs), creationflags=proc.HIDE)
            if p.returncode:
                raise RuntimeError(p.stderr.decode("utf-8", "replace").strip()[-400:])
            return json.loads(p.stdout.decode("utf-8"))
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError):
            traceback.print_exc()
            return None


# ---------------------------------------------------------------- 另一頭
MODELS = ("face_detection_yunet_2026may.onnx", "face_recognition_sface_2021dec.onnx", "face_landmarker.task")

# MediaPipe 臉部 478 點裡的哪幾點。臉的外圈照順序繞一圈，從額頭正中間開始
RING = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]
EYES = [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246, 263, 249, 390, 373, 374, 380, 381, 382, 362, 398, 384, 385, 386, 387, 388, 466]
LIPS = [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 409, 270, 269, 267, 0, 37, 39, 40, 185]
NOSE = [168, 6, 197, 195, 5, 4, 1, 19, 94, 2, 98, 327, 48, 278, 64, 294]
BROW = [70, 63, 105, 66, 107, 55, 65, 52, 53, 46, 300, 293, 334, 296, 336, 285, 295, 282, 283, 276]
FIT = EYES + LIPS + NOSE
SKIN = RING[8:29] + BROW                               # 眉毛以下，一定是皮膚的那塊。額頭常常被瀏海蓋住，不能拿來算膚色


def read(path):
    import cv2
    im = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)            # 路徑有中文時 imread 會失敗
    if im is None:
        raise ValueError("圖打不開：" + path)
    return im


def write(path, im):
    import cv2
    ok, b = cv2.imencode(".png", im, [cv2.IMWRITE_PNG_COMPRESSION, 3])
    if not ok:
        raise ValueError("圖存不起來")
    b.tofile(path)


class Eye:
    """找臉、認臉、找五官。"""

    def __init__(self, at, limit=None):
        import cv2
        self.cv, self.limit = cv2, {**LIMIT, **(limit or {})}
        self.see = cv2.FaceDetectorYN.create(os.path.join(at, MODELS[0]), "", (320, 320), self.limit["see"], 0.3, 20)
        self.net = cv2.FaceRecognizerSF.create(os.path.join(at, MODELS[1]), "")
        with zipfile.ZipFile(os.path.join(at, MODELS[2])) as z:
            self.dots = cv2.dnn.readNetFromTFLite(np.frombuffer(z.read("face_landmarks_detector.tflite"), np.uint8))
        self.outs = self.dots.getUnconnectedOutLayersNames()

    def faces(self, im):
        """畫面上的臉，大的在前：[[x, y, 寬, 高, 五官…, 分數]]。太大的圖縮小來找，太小的放大，同一張臉在不同大小的圖上才會找到一樣的位置。"""
        z = min(1.0, 1280 / max(im.shape[:2])) if max(im.shape[:2]) > 640 else 640 / max(im.shape[:2])
        s = im if z == 1 else self.cv.resize(im, None, fx=z, fy=z, interpolation=self.cv.INTER_AREA if z < 1 else self.cv.INTER_CUBIC)
        self.see.setInputSize((s.shape[1], s.shape[0]))
        f = self.see.detect(s)[1]
        if f is None:
            return np.zeros((0, 15), np.float32)
        f = f[np.argsort(-f[:, 2] * f[:, 3])].copy()
        f[:, :14] /= z
        return f

    def code(self, im, f):
        v = self.net.feature(self.net.alignCrop(im, f.reshape(1, -1))).ravel().copy()
        return v / np.linalg.norm(v)

    def mesh(self, im, f):
        """臉上 478 個點在圖上哪裡，第三個數字是深淺。"""
        cv = self.cv
        t = float(np.degrees(np.arctan2(f[7] - f[5], f[6] - f[4])))              # 兩隻眼睛先轉平
        mid, side = (float(f[0] + f[2] / 2), float(f[1] + f[3] / 2)), 1.5 * float(max(f[2], f[3]))
        m = cv.getRotationMatrix2D(mid, t, 256 / side)
        m[:, 2] += 128 - np.array(mid)
        x = cv.warpAffine(im, m, (256, 256), flags=cv.INTER_AREA if side > 320 else cv.INTER_LINEAR, borderMode=cv.BORDER_REPLICATE)
        self.dots.setInput(x[:, :, ::-1].astype(np.float32).transpose(2, 0, 1)[None] / 255)
        p = next(o for o in self.dots.forward(self.outs) if o.size == 1434).reshape(-1, 3)
        return np.concatenate([cv.transform(p[None, :, :2].astype(np.float32), cv.invertAffineTransform(m))[0], p[:, 2:] * side / 256], 1)

    def like(self, code, codes):
        return float(np.mean([code @ c for c in codes]))


def turned(p):
    """頭往左右轉幾度、上下抬幾度。"""
    r = p[263] - p[33]
    r = r / np.linalg.norm(r)
    u = p[152] - p[10]
    u = u - r * (u @ r)
    return float(np.degrees(np.arctan2(-r[2], r[0]))), float(np.degrees(np.arctan2(u[2], u[1])))


def chubby(p):
    """臉有多圓：頭轉正之後，臉寬是眼睛到下巴的幾倍。出圖的模型最常把這個畫大。一張會晃 2～3%，要看好幾張的平均。"""
    r, u = p[263] - p[33], p[152] - p[10]
    r = r / np.linalg.norm(r)
    u = u - r * (u @ r)
    u = u / np.linalg.norm(u)
    return float(np.ptp(p[RING] @ r) / ((p[152] - p[[33, 133, 263, 362]].mean(0)) @ u))


def look(p):
    """眼睛睜多大、眼珠看左還是看右，都用眼睛寬度當尺。"""
    d = lambda a, b: float(np.linalg.norm(p[a, :2] - p[b, :2])) + 1e-6
    at = lambda k, a, b: float((p[k, :2] - p[a, :2]) @ (p[b, :2] - p[a, :2])) / d(a, b) ** 2
    return np.array([(d(159, 145) / d(33, 133) + d(386, 374) / d(362, 263)) / 2, (at(468, 33, 133) + at(473, 362, 263)) / 2])


class Person:
    """一個人核准的照片：認臉用的數字，還有每一張的五官位置。"""

    def __init__(self, eye, w):
        self.id, self.codes, self.pics, self.round = w["id"], {}, [], []
        for k, path in w["img"].items():
            im = read(path)
            for flip in (False, True):                     # 核准的半側臉只有朝一邊的，左右翻過來就有另一邊
                x = im[:, ::-1].copy() if flip else im
                f = eye.faces(x)
                if not len(f):
                    continue
                p = eye.mesh(x, f[0])
                if k in KNOWN and not flip:
                    self.codes[k] = eye.code(x, f[0])
                    self.round.append((turned(p)[0], chubby(p)))
                if (p[RING, :2] > 1).all() and (p[RING, :2] < (x.shape[1] - 2, x.shape[0] - 2)).all():        # 下巴或額頭被裁掉的，不能拿來貼
                    self.pics.append((k + FLIP * flip, x, p, turned(p), look(p)))


def match(eye, im, people, order=None):
    """畫面上的臉各是誰：{角色: (臉, 分數)}。站位知道的話，臉和人一樣多就從左到右對；不然一張臉只算給一個人，挑總分最高的配法，兩種配法差不多就是分不出來，不亂認。"""
    faces, names = [f for f in eye.faces(im) if f[3] >= eye.limit["tiny"]][:6], [p.id for p in people if p.codes]
    if not faces or not names:
        return {}
    codes = {p.id: list(p.codes.values()) for p in people}
    like = [{n: eye.like(eye.code(im, f), codes[n]) for n in names} for f in faces]
    if order and len(order) == len(faces) > 1:
        row = sorted(range(len(faces)), key=lambda i: faces[i][0] + faces[i][2] / 2)
        return {n: (faces[i], like[i][n]) for i, n in zip(row, order) if n in names}
    best = []

    def go(k, used, total, pick):
        if k == len(names):
            best.append((len(used), total, pick))
            return
        for i in range(len(faces)):
            if i not in used:
                go(k + 1, used | {i}, total + like[i][names[k]], pick + [i])
        if len(names) > len(faces):                        # 人比臉多：有人背對，或被擋住
            go(k + 1, used, total, pick + [None])
    go(0, frozenset(), 0.0, [])
    best.sort(key=lambda x: (-x[0], -x[1]))
    if len(names) > 1 and len(best) > 1 and best[0][0] == best[1][0] and best[0][1] - best[1][1] < 0.08:
        return {}
    return {n: (faces[i], like[i][n]) for n, i in zip(names, best[0][2]) if i is not None}


def disk(cv, r):
    return cv.getStructuringElement(cv.MORPH_ELLIPSE, (max(1, int(round(r))) * 2 + 1,) * 2)


def area(cv, shape, pts):
    m = np.zeros(shape[:2], np.uint8)
    cv.fillConvexPoly(m, cv.convexHull(pts.astype(np.float32)).round().astype(np.int32), 255)
    return m


def pick(eye, p, person):
    """核准的照片裡，哪一張的角度和表情跟這張臉最合。回傳 (哪張, 圖, 對過去的矩陣, 對過去之後的五官, 放大幾倍)；都不合就回一句為什麼。
    表情也要合：原本抿著嘴，貼成在笑的，戲就變了。"""
    limit, wide, (yaw, tilt), eyes, best, why = eye.limit, float(np.ptp(p[RING, 0])), turned(p), look(p), None, {}
    far = lambda a, b: 100 * float(np.sqrt(((a - b) ** 2).sum(1).mean())) / wide
    for k, im, q, (a, b), was in person.pics:
        m = eye.cv.estimateAffinePartial2D(q[FIT, :2].astype(np.float32), p[FIT, :2].astype(np.float32), method=eye.cv.LMEDS)[0]      # 只放大縮小、轉、挪，不拉歪，拉歪就不是他了
        if m is None:
            continue
        r = eye.cv.transform(q[None, :, :2].astype(np.float32), m)[0]
        fit, lips, big = far(r[FIT], p[FIT, :2]), far(r[LIPS] - r[LIPS].mean(0), p[LIPS, :2] - p[LIPS, :2].mean(0)), float(np.hypot(m[0, 0], m[1, 0]))
        lids, gaze = np.abs(was - eyes)
        if abs(a - yaw) > limit["turn"] or abs(b - tilt) > limit["turn"] * 1.4 or fit > limit["fit"]:
            why[0] = "沒有這個角度的核准照片"
        elif lips > limit["lips"] or gaze > limit["gaze"]:
            why[1] = "角度有，但沒有這個表情的核准照片"
        elif big > limit["big"]:
            why[2] = "臉太大，核准的照片放大會糊"
        else:
            cost = fit + 2 * lips + 10 * lids + 20 * gaze + 1000 * k.endswith(FLIP)                     # 有原本的可以用，就不用翻過來的：痣、瀏海的邊會反
            if best is None or cost < best[0]:
                best = (cost, k, im, m, r, big)
    return best[1:] if best else why[max(why)] if why else "沒有核准的照片"


def squeeze(cv, im, old, new, h):
    """把舊臉的外圈推到新臉的外圈，耳朵、頭髮、脖子跟著一起動，愈遠動愈少。臉變窄了，耳朵才不會留在原地。"""
    z = max(1, int(h / 60))                                # 位移很平滑，用小圖算就夠
    y, x = np.mgrid[0:im.shape[0] // z + 2, 0:im.shape[1] // z + 2].astype(np.float32) * z
    w = np.exp(-((x[..., None] - new[:, 0]) ** 2 + (y[..., None] - new[:, 1]) ** 2) / (2 * (0.13 * h) ** 2)) + 1e-9
    move = (w @ (new - old).astype(np.float32)) / w.sum(-1, keepdims=True)
    size = (x.shape[1] * z, x.shape[0] * z)
    move = cv.resize(move.astype(np.float32), size, interpolation=cv.INTER_LINEAR)
    # resize 對齊的是格子中心，補回半格
    yy, xx = np.mgrid[0:im.shape[0], 0:im.shape[1]].astype(np.float32)
    move = cv.remap(move, xx + (z - 1) / 2, yy + (z - 1) / 2, cv.INTER_LINEAR, borderMode=cv.BORDER_REPLICATE)
    out = cv.distanceTransform(255 - area(cv, im.shape, new), cv.DIST_L2, 5)
    k = np.clip(1 - out / (0.55 * h), 0, 1)[..., None]
    move = move * k * k * (3 - 2 * k)
    return cv.remap(im, xx - move[..., 0], yy - move[..., 1], cv.INTER_CUBIC, borderMode=cv.BORDER_REPLICATE)


def soft(cv, x, m, r):
    """只在 m 裡面糊，外面的顏色不會滲進來。"""
    w = cv.GaussianBlur(m, (0, 0), r) + 1e-3
    return cv.GaussianBlur(x * m[..., None], (0, 0), r) / w[..., None]


def white(cv, x, p):
    """眼白是什麼顏色：兩隻眼睛裡最亮的那三成。"""
    eyes = (area(cv, x.shape, p[EYES[:16]]) > 0) | (area(cv, x.shape, p[EYES[16:]]) > 0)
    got = x[eyes]
    return np.median(got[got[:, 0] >= np.percentile(got[:, 0], 70)], 0)[1:]


def grain(cv, x, y, mx, my, h):
    """皮膚的細紋和雜訊：核准的照片磨得比較滑，補到跟機器那張一樣細碎，看起來才不像開了美肌。x 是貼上去的亮度，y 是機器那張的，mx、my 是各自的皮膚。只補不減。"""
    fine = lambda z: z - cv.GaussianBlur(z, (0, 0), max(0.7, h * 0.006))
    has, want = (1.48 * float(np.median(np.abs(fine(z)[m]))) for z, m in ((x, mx), (y, my)))
    n = fine(cv.GaussianBlur(np.random.default_rng(1).standard_normal(x.shape).astype(np.float32), (0, 0), 0.6))
    return x + n / n.std() * np.sqrt(max(0.0, min(want, 4.0) ** 2 - has ** 2))


def graft(eye, im, f, person):
    """把核准的臉貼到 im 上 f 這張臉的位置。回傳 (貼好的圖, 用了哪張)；貼不了就回一句為什麼。"""
    cv, p = eye.cv, eye.mesh(im, f)
    got = pick(eye, p, person)
    if isinstance(got, str):
        return got
    name, src, m, q, big = got
    h = float(np.ptp(p[RING, 1]))                          # 臉多高，下面每個距離都照它的比例
    # 只動頭那一塊，整張圖其他地方一點都不會變
    x0, y0, x1, y1 = [int(v) for v in (max(0, p[:, 0].min() - h * 0.7), max(0, p[:, 1].min() - h * 0.7), min(im.shape[1], p[:, 0].max() + h * 0.7), min(im.shape[0], p[:, 1].max() + h * 0.7))]
    dst, p, q = im[y0:y1, x0:x1], p[:, :2] - (x0, y0), q - (x0, y0)
    m = m.copy()
    m[:, 2] -= (x0, y0)
    if big < 0.6:                                          # 縮很多，先糊一點才不會有鋸齒
        src = cv.GaussianBlur(src, (0, 0), 0.45 / big)
    new = cv.warpAffine(src, m, (dst.shape[1], dst.shape[0]), flags=cv.INTER_CUBIC, borderMode=cv.BORDER_REPLICATE)
    up = np.array([0, h * 0.04])                           # 額頭往上一點，瀏海才接得起來
    fresh, stale = area(cv, dst.shape, np.concatenate([q[RING], q[RING[:3] + RING[-2:]] - up])), area(cv, dst.shape, np.concatenate([p[RING], p[RING[:3] + RING[-2:]] - up]))
    a, b = (cv.cvtColor(x, cv.COLOR_BGR2LAB).astype(np.float32) for x in (new, dst))
    fa, fb = (area(cv, dst.shape, x[SKIN]).astype(np.float32) / 255 for x in (q, p))
    la, lb = float(np.median(a[..., 0][fa > 0])), float(np.median(b[..., 0][fb > 0]))                          # 皮膚多亮
    lit = lambda x, mid: np.clip((x - mid * 0.45) / (mid * 0.3), 0, 1)                                         # 亮的是皮膚，暗的是頭髮、眉毛、眼珠

    # 臉前面有手或東西：顏色跟皮膚差很多的一大塊。頭髮和眼鏡是暗的，不算
    tone = np.median(b[fb > 0], 0)
    odd = ((np.hypot(b[..., 1] - tone[1], b[..., 2] - tone[2]) > 26) & (b[..., 0] > lb * 0.5) & (stale > 0)).astype(np.uint8)
    if cv.morphologyEx(odd, cv.MORPH_OPEN, disk(cv, h * 0.03)).sum() > eye.limit["hide"] * (stale > 0).sum():
        return "臉前面有東西擋住"

    # 膚色和明暗跟著機器那張，只拿皮膚算，頭髮不算：整張先調到一樣亮、一樣色，再一塊一塊慢慢靠過去
    # 眼白、牙齒、反光本來是白的，不能跟皮膚動一樣多，不然暖光拍的照片貼進白光的棚裡，眼白會發藍。動多少看機器那張的眼白：棚裡真的是暖光，眼白也會黃
    skin, far = lit(a[..., 0], la), h * 0.16
    a[..., 0] *= lb / la
    ta, (wa, wb) = np.median(a[fa > 0], 0), (white(cv, x, y) for x, y in ((a, q), (b, p)))
    move, far_from = tone[1:] - ta[1:], ta[1:] - wa
    least = float(np.clip((wb - wa) @ move / max(1.0, float(move @ move)), 0, 1))
    much = np.clip((a[..., 1:] - wa) @ far_from / (far_from @ far_from), least, 1) if far_from @ far_from > 40 else np.ones(a.shape[:2], np.float32)
    much = cv.GaussianBlur(much, (0, 0), max(0.6, h * 0.006))[..., None]
    a[..., 1:] += move * much
    la = lb
    shift = (soft(cv, b, fb * lit(b[..., 0], lb), far) - soft(cv, a, fa * skin, far)) * np.array([0.75, 0.9, 0.9], np.float32)
    shift[..., 1:] *= much
    skin = cv.GaussianBlur(skin, (0, 0), max(0.6, h * 0.0045))[..., None]
    hair, ha, hb = a.copy(), (fresh > 0) & (a[..., 0] < la * 0.4), (cv.dilate(stale, disk(cv, h * 0.09)) > 0) & (b[..., 0] < lb * 0.4)
    if ha.sum() > 60 and hb.sum() > 60:                    # 頭髮：深淺跟著機器那張，顏色淡一點就好，不要染色
        hair[..., 0] += np.clip(np.median(b[..., 0][hb]) - np.median(a[..., 0][ha]), -12, 12)
        hair[..., 1:] = (a[..., 1:] - 128) * 0.3 + np.median(b[hb], 0)[1:]
    a += shift
    mx, my = (cv.erode((m * lit(x[..., 0], lb) > 0.95).astype(np.uint8), disk(cv, h * 0.02)) > 0 for m, x in ((fa, a), (fb, b)))
    if mx.sum() > 200 and my.sum() > 200:
        a[..., 0] = grain(cv, a[..., 0], b[..., 0], mx, my, h)
    new = cv.cvtColor(np.clip(a * skin + hair * (1 - skin), 0, 255).astype(np.uint8), cv.COLOR_LAB2BGR).astype(np.float32)

    # 舊臉的外圈先推到新臉的外圈，再把新臉蓋上去，只剩一圈細細的接縫要淡掉
    r = max(1.2, h * 0.02)
    base = squeeze(cv, dst, p[RING], q[RING], h).astype(np.float32)
    edge = np.clip(cv.GaussianBlur(cv.erode(fresh, disk(cv, r * 0.5)).astype(np.float32) / 255, (0, 0), r), 0, 1)
    brow = float(q[BROW, 1].min())
    fade = np.clip((np.arange(dst.shape[0], dtype=np.float32) - (brow - h * 0.24)) / (h * 0.18), 0, 1)[:, None]      # 瀏海從額頭往下慢慢接，不然會有一條橫線
    t = edge * fade * fade * (3 - 2 * fade)
    # 眉毛以下、靠近邊緣那一圈：核准的照片上是頭髮或背景，機器那張是皮膚，就用機器那張，不然下巴邊會黏一小塊別的東西
    flesh = lambda x, mid, tone: lit(x[..., 0], mid) * np.clip(2 - np.hypot(x[..., 1] - tone[1], x[..., 2] - tone[2]) / 11, 0, 1)
    rim = np.clip(1 - cv.distanceTransform(fresh, cv.DIST_L2, 5) / (h * 0.1), 0, 1) * (np.arange(dst.shape[0])[:, None] > q[BROW, 1].max())
    stray = (1 - flesh(a, la, np.median(a[fa > 0], 0))) * flesh(cv.cvtColor(np.clip(base, 0, 255).astype(np.uint8), cv.COLOR_BGR2LAB).astype(np.float32), lb, tone)
    t = (t * (1 - cv.GaussianBlur((np.minimum(1, rim * 2) * stray).astype(np.float32), (0, 0), max(0.8, h * 0.01))))[..., None]
    out = im.copy()
    out[y0:y1, x0:x1] = (base * (1 - t) + new * t).round().astype(np.uint8)
    return out, name


def one(eye, job, people, order=None):
    """一張靜圖：比臉，不像的貼回去。回傳 {like: 原本幾分, now: 貼好之後幾分, why: 為什麼有人不像又沒貼}。"""
    im = read(job["pic"])
    seen, now, why, pic = match(eye, im, people, order), {}, {}, im
    for person in sorted((p for p in people if p.id in seen), key=lambda p: seen[p.id][1]):
        f, was = seen[person.id]
        if was >= eye.limit["like"]:
            continue
        got = graft(eye, pic, f, person)
        if isinstance(got, str):
            why[person.id] = got
            continue
        rest = [c for k, c in person.codes.items() if k != got[1].removesuffix(FLIP)] or list(person.codes.values())             # 拿來貼的那張不算，不然是自己跟自己比
        g = eye.faces(got[0])
        g = min(g, key=lambda g: abs(g[0] + g[2] / 2 - f[0] - f[2] / 2) + abs(g[1] + g[3] / 2 - f[1] - f[3] / 2)) if len(g) else None
        new = eye.like(eye.code(got[0], g), rest) if g is not None else -1
        if new >= eye.like(eye.code(im, f), rest) + eye.limit["gain"]:
            pic, now[person.id] = got[0], round(new, 3)
        else:
            why[person.id] = "貼了也沒有比較像"
    if now:
        write(job["to"], pic)
    return {"like": {n: round(v, 3) for n, (_, v) in seen.items()}, "now": now, "why": why}


def gauge(eye, job, people, order=None):
    """一張靜圖只量不貼。"""
    im, out = read(job["pic"]), {}
    for n, (f, like) in match(eye, im, people, order).items():
        p, own = eye.mesh(im, f), next(x.round for x in people if x.id == n)
        turn = turned(p)[0]
        near = min(abs(t - turn) for t, _ in own) + 6              # 頭側一點，量起來就窄一點，所以只跟角度最接近的那幾張核准照片比
        out[n] = {"like": round(like, 3), "round": round(100 * (chubby(p) / float(np.mean([v for t, v in own if abs(t - turn) <= near])) - 1), 1), "turn": round(turn), "box": [round(float(v)) for v in f[:4]]}
    return out


def main(task):
    eye = Eye(task["models"], task.get("limit"))
    people = [Person(eye, w) for w in task["who"]]
    return [(one if "to" in job else gauge)(eye, job, people, task.get("order")) for job in task["jobs"]]


if __name__ == "__main__":
    sys.stdout.write(json.dumps(main(json.loads(sys.stdin.buffer.read().decode("utf-8"))), ensure_ascii=False))

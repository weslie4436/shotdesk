# -*- coding: utf-8 -*-
"""看臉、換回本人的臉。

出圖的模型很會換衣服和換場景，不太記得住一張臉：臉會變圓、變年輕、眼睛變小，一眼就知道換了人。所以靜圖出好之後先比一次，
不像的，多放一張修過的讓你挑，原本那張留著。用哪一顆出圖的模型都一樣。修的方法照順序：
  1. 拿這個人核准的照片，挑角度和表情最合的一張，把臉貼回去。只貼臉和蓋在臉上的頭髮；髮型外緣、脖子、身體、衣服、光都是機器那張的。
     貼完請出圖的模型輕輕重畫最後一步，接縫和光線才會順。
  2. 沒有合的照片：把那顆頭裁出來放大，請出圖的模型照核准的照片重畫一次，再縮回去。全景裡的臉只有八、九十點高，那麼小本來就畫不出一張認得的臉。
兩種不修，只講出來：核准的照片戴著帽子、這張沒戴（或反過來），貼了帽簷會一起貼到額頭上，圖更糟、分數反而變高；選角換衣服是從他自己的照片開始畫的（dress.py），臉本來就是他的，只量分數。

比臉和貼臉要用 cv2 和三個小模型，跟自動檢查一樣另外開一個程式跑，只用處理器，一張大約一兩秒。這個檔有兩頭：
  主機這頭   Heads：出完靜圖叫它一次
  另一頭     python heads.py，JSON 從標準輸入進、從標準輸出出
"""
import copy
import itertools
import json
import os
import shutil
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
# cap：額頭不到臉頰的幾成亮，就是帽子壓著（見 bare）；drop：從他自己的照片開始畫的，分數比那張少多少，就是頭那邊畫壞了（正常的少 0～7 分，壞的少 14 分以上，量了 42 張）
LIMIT = {"like": 0.7, "gain": 0.03, "turn": 10, "tilt": 21, "fit": 4.0, "lips": 3.2, "gaze": 0.13, "lids": 0.1, "gap": 3, "tiny": 36, "big": 1.4, "hide": 0.12, "cap": 0.3, "drop": 0.12, "see": 0.6}
KNOWN = ("anchor_face", "face_front", "face_3q", "anchor_head")                                 # 拿來比像不像的
FROM = KNOWN + ("expr_1", "expr_2", "expr_3", "expr_4", "face_side")                            # 拿來貼的：表情、角度愈多，愈挑得到合的

FLIP, SIDE = "~", 15                                       # 左右翻過來的那張，代號後面加這個；原本那面差不到幾度，就不用翻過來的：痣、瀏海會跑到另一邊

HEAD, WIDE, NEAR = 1024, 2.7, 2.4                          # 重畫的頭放大到幾點，跟出圖的大小一樣（graph.canvas），參考圖和畫布才對得準；裁多寬，是臉高的幾倍：圖上那顆、給它照著畫的核准照片
FREE = ((0.40, 1.0), (0.52, 0.94), (0.62, 0.8))            # 可以重畫的地方：(臉的外面多幾成臉高, 放開幾成)，愈外面愈晚放開，跟 room.py 同一個道理
BASE = ("沒有這個角度的核准照片", "角度有，但沒有這個表情的核准照片", "臉太大，核准的照片放大會糊")          # 貼了不能直接用，拿來當底再重畫剛好：模型照著底下的臉畫，底下不是本人，畫出來就不像
AGAIN, HAND = BASE + ("貼了也沒有比較像",), "臉前面有東西擋住"            # 會重畫的；前面有手的不重畫，手會被畫掉
CAP = "核准的照片跟這張，一張戴著帽子、一張沒戴，額頭接不起來"            # 也不重畫：照著戴帽子的照片畫，帽子會長回來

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

    def after(self, made, who, new, draw=None, own=None, calm=False):
        """剛出好的靜圖 made：[(編號, 路徑, 要記的事)]。先比臉，分數記進去；不像的貼好另外存一張。回傳多出來的那幾張，寫法跟 made 一樣。
        who() 要回答（這張圖裡看得到的人, 他們從左到右怎麼站，不知道就是 None），new() 要給下一個編號，draw(頭) 要請出圖的模型把裁好的那顆頭重畫一次、回傳畫好的圖在哪（沒給就只貼照片）。圖已經出好了，這裡出什麼問題都只記下來，不能害它變成失敗。
        own 有給，就是這幾張從他自己的照片開始畫、臉沒有重畫：不貼也不重畫，只量。own 是那張照片在哪，分數比它少很多的記 off（那張照片幾分）；給空字串就只量不比。calm 是定裝照，見 pick。"""
        more = []
        try:
            people, order = who()
            known = self.known(people)
            if not made or not known or self.lost():
                return more
            if own is not None:
                was, *seen = self.measure([own or made[0][1]] + [path for _, path, _ in made], people, order) or [{}]
                for (_, _, note), got in zip(made, seen):
                    note["like"] = {n: x["like"] for n, x in got.items()}
                    off = {n: x["like"] for n, x in was.items() if own and x["like"] - note["like"].get(n, 0) > (self.cfg.get("check") or {}).get("drop", LIMIT["drop"])}
                    if off:
                        note["off"] = off
                return more
            with tempfile.TemporaryDirectory(dir=os.path.dirname(made[0][1])) as tmp:            # 放同一個硬碟，搬過去才是一瞬間
                jobs = [{"pic": path, "to": os.path.join(tmp, "%d.png" % k), "calm": calm} for k, (_, path, _) in enumerate(made)]
                seen = self.ask(jobs, known, order) or []
                if draw:
                    self.again(jobs, seen, known, order, draw, tmp)
                for (mid, path, note), job, got in zip(made, jobs, seen):
                    if got.get("like"):
                        note["like"] = got["like"]
                    if got.get("why"):
                        note["why"] = got["why"]
                    if got.get("now"):
                        one = new()
                        to = os.path.join(os.path.dirname(path), one + ".png")
                        os.replace(job["to"], to)
                        got["used"] = {n: x for n, x in {**{n: x["pic"] for n, x in (got.get("from") or {}).items()}, **(got.get("used") or {})}.items() if n in got["now"]}
                        more.append((one, to, {"like": {**got["like"], **got["now"]}, "face": mid, **{k: got[k] for k in ("why", "drawn", "moved", "smooth", "used") if got.get(k)}}))
        except Exception:
            traceback.print_exc()
        return more

    def again(self, jobs, seen, known, order, draw, tmp):
        """貼好的，輕輕修一遍；貼完表情變了的、貼不了照片的，把那顆頭放大重畫。修好才算，算進 seen：分數放 now，誰的頭是重畫的放 drawn，只修順的放 smooth，誰的眼神變了放 moved，拿哪張照片墊底的放 used。做到一半出事，前面貼好的照樣算。"""
        try:
            todo = []
            for k, (job, got) in enumerate(zip(jobs, seen)):
                ids = {n: why for n, why in (got.get("why") or {}).items() if why in AGAIN}
                if ids or got.get("from"):
                    todo.append((job, got, {"pic": job["to"] if got.get("now") else job["pic"], "cut": os.path.join(tmp, "%d" % k), "ids": ids, "from": got.get("from") or {}}))
            put = []
            for (job, got, cut), found in zip(todo, self.ask([t[2] for t in todo], known, order) or [] if todo else []):
                done = [h for h in found if self.kept(draw(h), h["new"])]
                if done:
                    put.append((got, {"pic": cut["pic"], "to": job["to"], "put": done}))
            for (got, one), res in zip(put, self.ask([p for _, p in put], known, order) or [] if put else []):
                tried = {h["id"] for h in one["put"]}
                got["now"] = {**(got.get("now") or {}), **res["now"]}
                got["why"] = {n: v + ("，放大重畫也沒有比較像" if n in tried else "") for n, v in got["why"].items() if n not in res["now"]}
                got["drawn"], got["smooth"], got["moved"] = res["drawn"], res["smooth"], [n for n in got.get("moved") or [] if n not in res["now"]] + res["moved"]
                got["used"] = {h["id"]: h["used"] for h in one["put"] if h.get("used") and h["id"] in res["now"]}
        except Exception:
            traceback.print_exc()

    def kept(self, pic, to):
        """引擎畫好的圖先收起來，下一張單子會清掉它的資料夾。"""
        return bool(pic and shutil.move(pic, to))

    def measure(self, pics, people, order=None, used=()):
        """只量不貼，對照組打分數用（exam.py）：每張圖上每個人像幾分、臉比本人圓了百分之幾、頭轉了幾度、在哪裡。[{角色: {like, round, turn, box}}]，量不成就是 None。
        used 跟 pics 一樣長：那張圖上誰的臉是拿哪張核准照片貼的，那張照片就不算，不然是自己跟自己比。"""
        who = self.known(people)
        return None if not pics or not who or self.lost() else self.ask([{"pic": x, **({"used": u} if u else {})} for x, u in itertools.zip_longest(pics, used)], who, order)

    def only(self, pics):
        """這幾張近照裁到只剩頭，直接蓋回去（都是引擎資料夾裡的那一份，選角的照片不動）。小模型不在、照片上認不出臉，就整張給它看。"""
        return self.ask([{"pic": x, "only": True} for x in pics], [], None) if pics and not self.lost() else None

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


def upright(p):
    """這張臉的橫方向，還有一把「往下多少」的尺，量出來是占臉高的百分之幾。頭歪著也準。"""
    r, u = p[263] - p[33], p[152] - p[10]
    r = r / np.linalg.norm(r)
    u = u - r * (u @ r)
    return r, lambda v: 100 * float(v @ u) / float(u @ u)


def look(p):
    """眼睛睜多大、眼珠看左還是看右（都用眼睛寬度當尺）、嘴巴開多大（占臉高的百分之幾）、有沒有在笑（嘴角翹起來，嘴也變寬）。"""
    r, down = upright(p)
    lift, wide = down((p[13] + p[14] - p[61] - p[291]) / 2), float(np.linalg.norm(p[61] - p[291]) / np.ptp(p[RING] @ r))
    d = lambda a, b: float(np.linalg.norm(p[a, :2] - p[b, :2])) + 1e-6
    at = lambda k, a, b: float((p[k, :2] - p[a, :2]) @ (p[b, :2] - p[a, :2])) / d(a, b) ** 2
    return np.array([(d(159, 145) / d(33, 133) + d(386, 374) / d(362, 263)) / 2, (at(468, 33, 133) + at(473, 362, 263)) / 2, down(p[14] - p[13]), lift > 0.8 and wide > 0.38])


def pose(p):
    """頭朝哪、眼睛看哪、嘴巴怎樣。重畫的時候照這個講，修完也拿這個比有沒有變。"""
    (turn, tilt), (_, gaze, gap, smile) = turned(p), look(p)
    return {"turn": round(turn), "tilt": round(tilt), "look": round(float(gaze), 2), "lips": "closed" if gap < 1.5 else "parted" if gap < 4.5 else "open", "smile": bool(smile)}


def strayed(eye, a, b):
    """眼神、嘴巴、頭的方向差多少，超過 1 就是看得出來變了。嘴巴差一級（抿著和微張）看不太出來，抿著變成張開、沒笑變成在笑才算。"""
    mouth = ("closed", "parted", "open")
    return max(abs(a["look"] - b["look"]) / eye.limit["gaze"], abs(a["turn"] - b["turn"]) / 10, abs(mouth.index(a["lips"]) - mouth.index(b["lips"])) * 0.6, 1.2 * (a["smile"] != b["smile"]))


class Person:
    """一個人核准的照片：認臉用的數字，還有每一張的五官位置。"""

    def __init__(self, eye, w):
        self.id, self.codes, self.pics, self.round, self.brow = w["id"], {}, [], [], {}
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
                    self.brow[k + FLIP * flip] = bare(eye.cv, x, p)

    def rest(self, used=None):
        """認臉用的數字。拿 used 那張貼的，那張就不算，不然是自己跟自己比。"""
        return [c for k, c in self.codes.items() if k != (used or "").removesuffix(FLIP)] or list(self.codes.values())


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


def bare(cv, im, p):
    """額頭露出來多少：眉毛以上那塊有臉頰的幾成亮。整片皮膚差不多是 1，最厚的瀏海 0.38，帽簷壓著的 0.2（拿 31 位的核准照片量的）。轉到側面、太小的看不準，回 None。"""
    brow, mid, wide = float(p[BROW, 1].mean()), float(p[RING, 0].mean()), float(np.ptp(p[RING, 0]))
    up, g = area(cv, im.shape, np.concatenate([p[[k for k in RING if p[k, 1] < brow], :2], p[BROW, :2]])), cv.cvtColor(im, cv.COLOR_BGR2GRAY)
    up[:, np.abs(np.arange(im.shape[1]) - mid) > wide * 0.38] = 0          # 兩邊的鬢角不算
    skin = area(cv, im.shape, p[SKIN, :2]) > 0
    return float(np.median(g[up > 0]) / max(1.0, np.percentile(g[skin], 60))) if (up > 0).sum() > 20 and skin.any() and abs(turned(p)[0]) < 45 else None


def hatted(eye, im, p, person):
    """同一個人，核准的照片只留頭上跟這張一樣的：都戴著帽子，或都沒戴。"""
    now, out = bare(eye.cv, im, p), copy.copy(person)
    odd = lambda was: None not in (now, was) and min(now, was) < eye.limit["cap"] and abs(now - was) > eye.limit["cap"] / 2        # 差一點點的不算，光暗一點就差那麼多
    out.pics = [x for x in person.pics if not odd(person.brow[x[0]])]
    return out


def pick(eye, p, person, loose=False, calm=False):
    """核准的照片裡，哪一張的角度和表情跟這張臉最合。回傳 (哪張, 圖, 對過去的矩陣, 對過去之後的五官, 放大幾倍)；都不合就回一句為什麼。
    表情也要合：原本抿著嘴，貼成在笑的、嚇一跳的，戲就變了。loose 是只要當底，等一下還會重畫：表情不合、放大會糊都沒關係，角度也放寬。calm 是定裝照：不是在演戲，嘴巴開一點還是閉著都可以。"""
    limit, wide, (yaw, tilt), eyes, best, why, near = eye.limit, float(np.ptp(p[RING, 0])), turned(p), look(p), None, {}, {}
    far = lambda a, b: 100 * float(np.sqrt(((a - b) ** 2).sum(1).mean())) / wide
    for k, im, q, (a, b), was in person.pics:
        m = eye.cv.estimateAffinePartial2D(q[FIT, :2].astype(np.float32), p[FIT, :2].astype(np.float32), method=eye.cv.LMEDS)[0]      # 只放大縮小、轉、挪，不拉歪，拉歪就不是他了
        if m is None:
            continue
        r = eye.cv.transform(q[None, :, :2].astype(np.float32), m)[0]
        lids, gaze, gap, smile = np.abs(was - eyes)
        near[k] = (far(r[FIT], p[FIT, :2]), abs(a - yaw), abs(b - tilt), gaze, np.array([far(r[LIPS] - r[LIPS].mean(0), p[LIPS, :2] - p[LIPS, :2].mean(0)), lids, gap, smile]), im, m, r)
    for k, (fit, turn, tilt, gaze, mood, im, m, r) in near.items():
        flip, more, big = k.endswith(FLIP), 2 if loose else 1, float(np.hypot(m[0, 0], m[1, 0]))
        other = near.get(k.removesuffix(FLIP) if flip else k + FLIP)
        if flip and other and other[1] <= SIDE:
            continue
        lips, lids, gap, smile = mood if flip or not other else np.minimum(mood, other[4])                        # 同一張照片，正反兩面量出來會差一點點：正面剛好沒過、反面剛好過的，算它過
        if turn > limit["turn"] * (3 if loose else 1) or tilt > limit["tilt"] * more or fit > limit["fit"] * more:
            why[0] = "沒有這個角度的核准照片"
        elif not loose and (lips > limit["lips"] or gaze > limit["gaze"] or lids > limit["lids"] or gap > limit["gap"] * (2 if calm else 1) or smile):
            why[1] = "角度有，但沒有這個表情的核准照片"
        elif not loose and big > limit["big"]:
            why[2] = "臉太大，核准的照片放大會糊"
        else:
            cost = fit + 2 * lips + 10 * lids + 20 * gaze + 0.5 * gap + 3 * smile + 1000 * flip                     # 有原本的可以用，就不用翻過來的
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


def graft(eye, im, f, person, loose=False, calm=False):
    """把核准的臉貼到 im 上 f 這張臉的位置。回傳 (貼好的圖, 用了哪張)；貼不了就回一句為什麼。loose、calm 見 pick。"""
    cv, p = eye.cv, eye.mesh(im, f)
    same = hatted(eye, im, p, person)
    got = pick(eye, p, same, loose, calm) if same.pics or not person.pics else CAP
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
        return HAND

    # 膚色和明暗跟著機器那張，只拿皮膚算，頭髮不算：整張先調到一樣亮、一樣色，再一塊一塊慢慢靠過去
    # 眼白、牙齒、反光本來是白的，不能跟皮膚動一樣多，不然暖光拍的照片貼進白光的棚裡，眼白會發藍。動多少看機器那張的眼白：棚裡真的是暖光，眼白也會黃
    skin, far = lit(a[..., 0], la), h * 0.16
    a[..., 0] *= lb / la
    dim = np.clip(a[..., 0] / (lb * 0.75), 0, 1)[..., None]                                                    # 暗的地方照比例動。眉毛、眼珠跟皮膚加一樣多，會變淡、發灰
    ta, (wa, wb) = np.median(a[fa > 0], 0), (white(cv, x, y) for x, y in ((a, q), (b, p)))
    move, far_from = tone[1:] - ta[1:], ta[1:] - wa
    least = float(np.clip((wb - wa) @ move / max(1.0, float(move @ move)), 0, 1))
    much = np.clip((a[..., 1:] - wa) @ far_from / (far_from @ far_from), least, 1) if far_from @ far_from > 40 else np.ones(a.shape[:2], np.float32)
    much = cv.GaussianBlur(much, (0, 0), max(0.6, h * 0.006))[..., None]
    a[..., 1:] += move * much * dim
    la = lb
    shift = (soft(cv, b, fb * lit(b[..., 0], lb), far) - soft(cv, a, fa * skin, far)) * np.array([0.75, 0.9, 0.9], np.float32)
    shift[..., 1:] *= much
    hair, ha, hb = a.copy(), (fresh > 0) & (a[..., 0] < la * 0.4), (cv.dilate(stale, disk(cv, h * 0.09)) > 0) & (b[..., 0] < lb * 0.4)
    if ha.sum() > 60 and hb.sum() > 60:                    # 頭髮：深淺跟著機器那張，顏色淡一點就好，不要染色
        hair[..., 0] += np.clip(np.median(b[..., 0][hb]) - np.median(a[..., 0][ha]), -12, 12)
        hair[..., 1:] = (a[..., 1:] - 128) * 0.3 + np.median(b[hb], 0)[1:]
    # 哪裡是頭髮：從頭髮的深淺慢慢過渡到皮膚，瀏海下面的額頭才不會一塊灰。眉毛、眼睛、嘴巴裡的暗色不是頭髮，跟著皮膚走，不然眉毛會變成一條黑的
    low, own = min(0.3, float(np.median(a[..., 0][ha])) / la) if ha.sum() > 60 else 0.2, np.zeros(dst.shape[:2], np.uint8)
    for part in (BROW[:10], BROW[10:], EYES[:16], EYES[16:], LIPS):
        own |= area(cv, dst.shape, q[part])
    own = cv.GaussianBlur(cv.dilate(own, disk(cv, h * 0.015)).astype(np.float32) / 255, (0, 0), max(0.6, h * 0.012))
    skin = cv.GaussianBlur(np.maximum(np.clip((a[..., 0] / la - low) / (0.8 - low), 0, 1), own), (0, 0), max(0.6, h * 0.0045))[..., None]
    a += shift * dim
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
    """一張靜圖：比臉，不像的貼回去。回傳 {like: 原本幾分, now: 貼好之後幾分, why: 為什麼有人不像又沒貼, from: 拿哪一張貼的、貼之前頭朝哪眼睛看哪, moved: 誰貼完眼神或方向變了}。"""
    im = read(job["pic"])
    seen, now, why, pic, used, moved = match(eye, im, people, order), {}, {}, im, {}, []
    for person in sorted((p for p in people if p.id in seen), key=lambda p: seen[p.id][1]):
        f, was = seen[person.id]
        if was >= eye.limit["like"]:
            continue
        got = graft(eye, pic, f, person, calm=job.get("calm"))
        if isinstance(got, str):
            why[person.id] = got
            continue
        rest = person.rest(got[1])
        g = beside(eye.faces(got[0]), f)
        new = eye.like(eye.code(got[0], g), rest) if g is not None else -1
        if new >= eye.like(eye.code(im, f), rest) + eye.limit["gain"]:
            was, then = pose(eye.mesh(im, f)), pose(eye.mesh(got[0], g))
            if job.get("calm"):                            # 定裝照的嘴巴跟著核准的照片就好，不算表情變了，後面也照這個修
                was["lips"] = then["lips"]
            pic, now[person.id], used[person.id] = got[0], round(new, 3), {"pic": got[1], **was}
            if strayed(eye, was, then) > 1:
                moved.append(person.id)
        else:
            why[person.id] = "貼了也沒有比較像"
    if now:
        write(job["to"], pic)
    return {"like": {n: round(v, 3) for n, (_, v) in seen.items()}, "now": now, "why": why, "from": used, "moved": moved}


def frame(p, wide):
    """以臉為中心的一塊正方形：(左, 上, 邊長)。往上挪一點，頭髮才不會切到。"""
    r = p[RING, :2]
    h, (x, y) = float(np.ptp(r[:, 1])), (r.max(0) + r.min(0)) / 2
    return float(x - h * wide / 2), float(y - h * (wide / 2 + 0.12)), h * wide


def carve(eye, job, people, order=None):
    """把還不像的頭裁出來放大，跟可以重畫的地方、三張角度最接近的核准照片一起放進 job["cut"]，等模型重畫。回傳一顆頭一筆。
    job["from"] 是貼過照片的：眼神、方向都沒變的，輕輕修一遍就好（light）；變了的，照貼之前的樣子重畫。job["ids"] 是貼不了的和為什麼。"""
    cv, im, out = eye.cv, read(job["pic"]), []
    faces = eye.faces(im)
    os.makedirs(job["cut"], exist_ok=True)
    for n, (f, _) in match(eye, im, people, order).items():
        person = next(x for x in people if x.id == n)
        told = job["from"].get(n)
        if n not in job["ids"] and not told or not person.pics:
            continue
        at = lambda what: os.path.join(job["cut"], "%s_%s.png" % (n, what))
        p = eye.mesh(im, f)
        person = hatted(eye, im, p, person)
        if not person.pics:
            continue
        now, (x, y, s), src = pose(p), frame(p, WIDE), im
        light, used = bool(told) and strayed(eye, told, now) <= 1, told and told["pic"]
        got = graft(eye, im, f, person, True) if job["ids"].get(n) in BASE else ""
        if got == HAND:
            continue
        if not isinstance(got, str):
            src, used = got[:2]
        if s > min(im.shape[:2]):                          # 臉本來就很大，裁不出一塊正方形：整張照原來的大小重畫，縮小再放大會糊
            x, y, k, base = 0.0, 0.0, 1.0, src
        else:                                              # 靠邊的頭往裡面挪，不要補假的邊
            x, y, k = max(0.0, min(x, im.shape[1] - s)), max(0.0, min(y, im.shape[0] - s)), HEAD / s
            base = cv.warpAffine(src, np.float32([[k, 0, -x * k], [0, k, -y * k]]), (HEAD, HEAD), flags=cv.INTER_CUBIC, borderMode=cv.BORDER_REPLICATE)
        face, h = area(cv, base.shape, (p[RING, :2] - (x, y)) * k), float(np.ptp(p[RING, 1])) * k
        free = np.zeros_like(face)
        for more, v in sorted(FREE, reverse=True):
            free[cv.dilate(face, disk(cv, h * more)) > 0] = round(255 * v)
        for g in faces:                                    # 旁邊的人靠很近，他的臉不能跟著被改
            if abs(g[0] - f[0]) + abs(g[1] - f[1]) > f[2] * 0.3:
                cv.ellipse(free, [round(float(v)) for v in ((g[0] + g[2] / 2 - x) * k, (g[1] + g[3] / 2 - y) * k)], [round(float(v) * k) for v in (g[2] * 0.75, g[3] * 0.75)], 0, 0, 360, 0, -1)
        on = (free > 0).astype(np.uint8) * 255
        write(at("base"), base)
        write(at("mask"), cv.merge([free] * 3))
        write(at("soft"), cv.merge([np.minimum(on, cv.GaussianBlur(cv.erode(on, disk(cv, h * 0.05)), (0, 0), h * 0.03))] * 3))
        refs = {}
        for name, pic, q, _, _ in sorted(person.pics, key=lambda z: abs(z[3][0] - now["turn"]) + SIDE * z[0].endswith(FLIP)):              # 翻過來的痣會在另一邊，角度差很多才用
            name = name.removesuffix(FLIP)
            if name in KNOWN and name not in refs and len(refs) < 3:
                l, t, w = [int(round(v)) for v in frame(q, NEAR)]
                cut = pic[max(0, t):t + w, max(0, l):l + w]
                m = HEAD / max(cut.shape[:2])
                refs[name] = at(str(len(refs) + 1))
                write(refs[name], cv.resize(cut, None, fx=m, fy=m, interpolation=cv.INTER_AREA if m < 1 else cv.INTER_CUBIC))
        out.append({"id": n, **(now if light or not told else {k: told[k] for k in now}), "from": told and told["pic"], "used": used, "light": light, "box": [x, y, k], "size": list(base.shape[1::-1]), "refs": list(refs.values()), **{w: at(w) for w in ("base", "mask", "soft", "new")}})
    return out


def settle(eye, job, people, order=None):
    """重畫好的頭縮回去，比原本像才留。輕輕修一遍的，不能變得不像，表情和方向也不能動；貼完表情變了才重畫的，可以少像一點，表情要拉回來。
    回傳 {now: 新的分數, drawn: 誰的頭是重畫的, smooth: 誰只是修順, moved: 誰的眼神或方向跟機器原本畫的不一樣}。"""
    cv, im, now, drawn, smooth, moved = eye.cv, read(job["pic"]), {}, [], [], []
    seen = match(eye, im, people, order)
    for d in job["put"]:
        f, codes = seen[d["id"]][0], next(p for p in people if p.id == d["id"]).rest(d["used"])
        new, soft, (x, y, k) = read(d["new"]), read(d["soft"])[..., 0], d["box"]
        if k > 1.25:                                       # 縮很多，先糊一點才不會有鋸齒
            new = cv.GaussianBlur(new, (0, 0), 0.45 * k)
        back, t = (cv.warpAffine(z, np.float32([[1 / k, 0, x], [0, 1 / k, y]]), (im.shape[1], im.shape[0]), flags=cv.INTER_LINEAR if z.ndim == 2 else cv.INTER_CUBIC) for z in (new, soft))
        t = t[..., None].astype(np.float32) / 255
        pic = (im * (1 - t) + back * t).round().astype(np.uint8)
        g = beside(eye.faces(pic), f)
        if g is None:
            continue
        p, q = eye.mesh(im, f), eye.mesh(pic, g)
        pic = tone(cv, im, pic, p, q, t)
        like, was = eye.like(eye.code(pic, g), codes), eye.like(eye.code(im, f), codes)
        gone, before = strayed(eye, d, pose(q)), strayed(eye, d, pose(p))
        if like < was + (-0.03 if d["light"] else -0.1 if d["from"] else eye.limit["gain"]) or d["from"] and gone > (1 if d["light"] else before - 0.2):
            continue
        now[d["id"]], im = round(like, 3), pic
        (smooth if d["light"] else drawn).append(d["id"])
        if gone > 1:
            moved.append(d["id"])
    if now:
        write(job["to"], im)
    return {"now": now, "drawn": drawn, "smooth": smooth, "moved": moved}


def tone(cv, old, new, p, q, t):
    """重畫過的那一塊，顏色拉回重畫之前的。皮膚都會偏紅一點（量了六張，同一個方向）；頭旁邊的牆和衣服會暗一階，看得出一圈印子。
    只調顏色，不把原本的像素搬回來，搬了邊會變成兩條。p、q 是重畫前後的五官，t 是哪裡重畫過。"""
    a, b = (cv.cvtColor(x.astype(np.float32) / 255, cv.COLOR_BGR2LAB) for x in (old, new))
    h, faces = float(np.ptp(q[RING, 1])), [area(cv, a.shape, m[SKIN, :2]) > 0 for m in (p, q)]
    fa, fb = (np.median(x[m], 0) for x, m in zip((a, b), faces))
    skin = np.clip(1.6 - np.hypot(b[..., 1] - fb[1], b[..., 2] - fb[2]) / 10, 0, 1)                            # 多像皮膚，頭髮和背景不動
    b[..., 1:] += (fa - fb)[1:] * cv.GaussianBlur(skin, (0, 0), max(0.6, h * 0.02))[..., None] * t
    d, out = a - b, 1 - cv.GaussianBlur(cv.dilate(area(cv, a.shape, q[RING, :2]), disk(cv, h * 0.06)).astype(np.float32) / 255, (0, 0), h * 0.04)
    same = np.clip((13 - np.abs(cv.GaussianBlur(d, (0, 0), max(0.6, h * 0.012))).max(2)) / 6, 0, 1) * out      # 臉的外面，重畫前後差不多的地方。頭髮換了位置的不算
    b += soft(cv, d, same, h * 0.05) * same[..., None] * np.clip(t * 4, 0, 1)
    return np.where(t > 0, (np.clip(cv.cvtColor(b, cv.COLOR_LAB2BGR), 0, 1) * 255).round(), new).astype(np.uint8)


def beside(faces, f):
    """離 f 最近的那張臉。"""
    return min(faces, key=lambda g: abs(g[0] + g[2] / 2 - f[0] - f[2] / 2) + abs(g[1] + g[3] / 2 - f[1] - f[3] / 2)) if len(faces) else None


def gauge(eye, job, people, order=None):
    """一張靜圖只量不貼。job["used"] 是誰的臉用到哪一張核准照片，那張不算分。"""
    im, out, used = read(job["pic"]), {}, job.get("used") or {}
    for n, (f, like) in match(eye, im, people, order).items():
        who = next(x for x in people if x.id == n)
        p, own = eye.mesh(im, f), who.round
        if n in used:
            like = eye.like(eye.code(im, f), who.rest(used[n]))
        turn = turned(p)[0]
        near = min(abs(t - turn) for t, _ in own) + 6              # 頭側一點，量起來就窄一點，所以只跟角度最接近的那幾張核准照片比
        out[n] = {"like": round(like, 3), "round": round(100 * (chubby(p) / float(np.mean([v for t, v in own if abs(t - turn) <= near])) - 1), 1), "turn": round(turn), "box": [round(float(v)) for v in f[:4]]}
    return out


def alone(eye, job, people, order=None):
    """近照裁到只剩頭：頭髮上面留一點，下巴底下只留一點點脖子，衣服不要入鏡。認不出臉就不動，回 False。"""
    im = read(job["pic"])
    f = eye.faces(im)
    if not len(f):
        return False
    r = eye.mesh(im, f[0])[RING, :2]
    h, x = float(np.ptp(r[:, 1])), float(r[:, 0].max() + r[:, 0].min()) / 2
    y, z, a, b = (int(round(v)) for v in (r[:, 1].min() - h * 0.7, r[:, 1].max() + h * 0.08, x - h, x + h))
    write(job["pic"], im[max(0, y):z, max(0, a):b])
    return True


def main(task):
    eye = Eye(task["models"], task.get("limit"))
    people = [Person(eye, w) for w in task["who"]]
    return [(alone if "only" in job else settle if "put" in job else carve if "cut" in job else one if "to" in job else gauge)(eye, job, people, task.get("order")) for job in task["jobs"]]


if __name__ == "__main__":
    sys.stdout.write(json.dumps(main(json.loads(sys.stdin.buffer.read().decode("utf-8"))), ensure_ascii=False))

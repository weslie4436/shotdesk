# -*- coding: utf-8 -*-
"""修一支拍好的片。只用處理器，不跟影片模型搶顯示卡。會修三樣：

  color  顏色、亮度越跑越遠：拉回開頭那個樣子
  scene  背景自己變了（多一扇門、杯子自己滑走）：拿還沒變之前的那塊蓋回去。人碰得到的不動，機器分不出那是他拿走的，還是自己不見的
  text   留白的電視、招牌、公告：把你給的圖貼上去，墊在人的後面

原來那支不動，修好的另外存一支，兩支都看得到，用哪一支你挑。
單獨跑：把 job 的 JSON 餵進來，做了什麼的 JSON 印出去。
"""
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np                # noqa: E402

import core                       # noqa: E402
import signs                      # noqa: E402

FPS, VER = core.FPS, 1            # 修法改了 VER 就加 1，還用得到的片會自己重修一次
CUTOUT = "rvm_mobilenetv3_fp32.torchscript"
LIMIT = {"tone": 2.5, "jump": 6, "differ": 12, "hint": 5, "small": 24, "near": 0.03, "hole": 0.15, "match": 0.72, "wild": 0.03, "same": 0.75, "around": 14, "slid": 0.7}
ABOUT = re.compile("電視|螢幕|畫面|投影|白板|黑板|公告|招牌|海報|[寫貼畫]")      # 劇本自己講到這些，上面多出東西就可能是戲
TOUCH = re.compile("[進出開關推拉拿放搬丟掉倒撞貼撕寫擦換坐按踢打摔翻收遞端掛脫穿衝闖]|起身|站起")      # 動作裡有這些字，背景的東西多半是人去動的


def spot_of(sc, c, lib):
    """拍的時候在哪、哪個機位、哪張空景。拍片那一刻就記在那支上，你之後改 cut 也不會貼錯地方。"""
    pl = next((p for p in (lib or {}).get("places") or [] if p.get("id") == (sc.get("place") or "SET01")), {})
    return {"place": sc.get("place") or "SET01", "cam": c.get("cam") or "", "light": sc.get("light") or "L1", "move": c.get("move") or "still", "act": " ".join(filter(None, (c.get("act"), c.get("note")))),
            "plate": (c.get("refs") or {}).get("plate") or core.plate_of(pl, c.get("cam") or "", sc.get("light") or "L1", (c.get("block") or {}).get("first"))}


def hold(store, lib, at):
    """片子拍好的那一刻，把那張空景留一份。空景之後重拍、換成別張，這支還是照它拍的時候那張修，貼上去的字才不會不見。"""
    pl = next((p for p in (lib or {}).get("places") or [] if p.get("id") == at["place"]), {})
    ours = at["plate"] in (pl.get("img") or {}).values()                      # 建好的場景算出來的，不是你自己挑的照片
    want = [("plate", at["plate"])] + [(l, core.plate_of(pl, at["cam"], l)) for l in ("L1", "L2", "L3") if ours and l != at["light"]]      # 其他燈光的也留：螢幕關著的那場要拿開著的來比
    return {**at, "ours": ours, "kept": {name: store.keep(store.media_path(mid)) for name, mid in want if store.media_path(mid)}}


def job(store, film, sc, i, lib, t, small, only="all"):
    """主機把一支 take 變成修片單。路徑都先查好，修片程式不碰資料庫。
    key 變了就要重修。點的前面是背景和顏色怎麼修，後面是貼了哪些字：只換字的時候前面不會變，下一個 cut 已經接的那一格就不用換。"""
    c, find = sc["cuts"][i], store.media_path
    at = t.get("where") or spot_of(sc, c, lib)
    pl = next((p for p in (lib or {}).get("places") or [] if p.get("id") == at["place"]), {})

    def shot(name, mid):                                                     # (記號, 檔案)。拍的時候留的那份優先；沒留到的，空景後來又重拍過就不能拿來對
        old = (at.get("kept") or {}).get(name)
        if store.kept(old):
            return old, store.kept(old)
        return (mid, find(mid)) if find(mid) and next((m["made"] for m in store.media(mid) if m["id"] == mid), 0) <= (t.get("made") or 0) else ("", None)
    (plate, view), light, said, boards, others = shot("plate", at["plate"]), at.get("light") or "L1", [], [], []
    ours = at["ours"] if "ours" in at else plate in (pl.get("img") or {}).values()
    spec = core.set_of(at["place"]) if pl.get("cams") is None else None
    look = lambda l: signs.seen(spec, at["cam"], film.get("ratio"), l) if spec else []

    def other(b):                                                            # 螢幕關著、開著，同一個機位的另一張空景：少了反光或少了畫面，才量得準前面有什麼
        return next((x for x in (shot(l, core.plate_of(pl, at["cam"], l)) for l in ("L1", "L2", "L3") if l != light and any(x["key"] == b["key"] and x["lit"] != b["lit"] for x in look(l))) if x[1]), ("", None))
    for b in look(light):
        v = signs.of(film, sc, b["key"]) if (sc.get("place") or "SET01") == at["place"] else None
        pic = find(v["pic"]) if v else None                                  # 圖還沒從手機傳回來的，先當沒有，傳到了 key 會變
        if pic:
            said.append([b["key"], v["pic"]])
        more = {}
        if view and ours and b["screen"] and (b["art"] or not b["lit"]):
            mark, more = other(b)
            others.append(mark)
            more = {"free": signs.clear(spec, at["cam"], b["key"], light), "other": more}
        boards.append({"name": b["key"], "quad": b["quad"], "screen": b["screen"], "lit": b["lit"], "art": b["art"], "tone": b["tone"], "pic": pic, **more})
    ready, root, been = os.path.isfile(os.path.join(small, CUTOUT)), t, {t["id"]}
    while root.get("src") and root["src"] not in been and store.take(root["src"]):      # 一支接一支拍的，顏色都對齊最前面那張，不然會一支比一支偏
        root = store.take(root["src"])
        been.add(root["id"])
    return {"key": "%s.%s" % (core.hash16(json.dumps([VER, ready, only, at["place"], at["cam"], plate] + [x for x in others if x])), core.hash16(json.dumps(said, ensure_ascii=False)) if said else ""), "ready": ready, "only": only,
            "video": find(t["id"]), "sound": find(t["id"]), "size": core.R["sizes"][film.get("ratio") or "9:16"], "move": at["move"], "act": at["act"], "models": small,
            "aim": [p for p in dict.fromkeys(map(find, (root.get("first"), t.get("first")))) if p], "plate": view, "signs": boards}


def lin(x):
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - 0.055)


def ease(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def cutout(path, x):
    """每一格哪裡是人，0～255。頭髮和手指有半透明的邊。先把第一格看幾遍，它才不會一開始猶豫。"""
    import warnings
    warnings.filterwarnings("ignore", category=FutureWarning)
    import torch
    torch.set_num_threads(max(2, (os.cpu_count() or 4) // 2))                 # 留一半給你用
    net, mem, out = torch.jit.load(path, map_location="cpu").eval(), [None] * 4, np.empty(x.shape[:3], np.uint8)
    small = min(1.0, 512 / max(x.shape[1:3]))
    with torch.inference_mode():
        for i, k in enumerate([0] * 6 + list(range(len(x)))):
            t = torch.from_numpy(x[k][..., ::-1].copy()).permute(2, 0, 1)[None].float() / 255
            _, a, *mem = net(t, *mem, small)
            if i >= 6:
                out[k] = (a[0, 0] * 255 + 0.5).byte().numpy()
    return out


class Mend:
    def __init__(self, job):
        import cv2
        import media
        self.cv, self.job, self.media = cv2, job, media
        self.limit = {**LIMIT, **(job.get("limit") or {})}
        self.w, self.h = job["size"]
        self.x = media.pixels(job["video"], self.w, self.h)
        self.n = len(self.x)
        self.a = cutout(os.path.join(job["models"], CUTOUT), self.x)
        self.fat = np.stack([cv2.dilate(a, np.ones((7, 7), np.uint8)) for a in self.a]) > 8          # 人再胖一圈，圈外才算背景
        self.did, self.not_ = [], []
        self.T, self.patches, self.boards, self.rim, self.eye, self.first, self.memo, self.leave = None, [], [], self.w // 8, None, None, {}, []
        self.lineup()

    # ------------------------------------------------------------ 對位：開頭那格的點，在第 k 格跑到哪裡
    def ecc(self, a, b, free_a, free_b, M, kind, rounds=40):
        """把 a 對到 b。M 是起點。回傳 (像不像, 3×3)，對不起來回 (0, None)。只看兩邊都是背景的地方。"""
        cv = self.cv
        W = np.float32(M if kind == cv.MOTION_HOMOGRAPHY else M[:2])
        how = (cv.TERM_CRITERIA_EPS | cv.TERM_CRITERIA_COUNT, rounds, 1e-5)
        try:
            if hasattr(cv, "findTransformECCWithMask"):
                cc, W = cv.findTransformECCWithMask(a, b, free_a, free_b, W, kind, how, 5)
            else:
                cc, W = cv.findTransformECC(a, b, W, kind, how, free_b, 5)
        except cv.error:
            return 0.0, None
        return float(cc), np.float64(W if len(W) == 3 else np.vstack([W, [0, 0, 1]]))

    def match(self, a, b, free_a, free_b, M, kind, rounds=40, skip=None):
        """對位，而且不要被「後來多出來的東西」帶著跑：對完還差很多的那幾塊拿掉，從原來的起點重對。回傳 (像不像, 3×3, 拿掉的地方)。"""
        cv, (h, w) = self.cv, a.shape
        left = free_a if skip is None else free_a * ~skip
        cc, W = self.ecc(a, b, left, free_b, M, kind, rounds)

        def odd(W):
            put = lambda im, how: cv.warpPerspective(im, W, (w, h), flags=how | cv.WARP_INVERSE_MAP, borderMode=cv.BORDER_CONSTANT)
            z, ok = put(b.astype(np.float32), cv.INTER_LINEAR), (left > 0) & (put(free_b, cv.INTER_NEAREST) > 0)
            use, d = ok, None
            for _ in range(3):                                               # 整體亮度先拉一樣
                y, x = a[use][::5].astype(np.float32), z[use][::5]
                if len(x) < 100:
                    return None, 1.0
                k = np.clip(((x - x.mean()) * (y - y.mean())).sum() / max(1.0, ((x - x.mean()) ** 2).sum()), 0.6, 1.6)
                d = np.abs(z * k + (y.mean() - k * x.mean()) - a)
                use = ok & (d < 18)
            m = cv.morphologyEx((ok & (d > 24)).astype(np.uint8), cv.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0
            return m, m.sum() / ok.sum()
        new, share = min((odd(V) for V in (W, M) if V is not None), key=lambda r: r[1])      # 上一格的位置也試一次：新東西很大的時候，剛對出來的反而歪
        if new is None or not 0.004 < share < 0.35:
            return cc, W, skip
        new = cv.dilate(new.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
        skip = new if skip is None or ((skip | new) & (free_a > 0)).sum() > 0.6 * (free_a > 0).sum() else skip | new
        c2, W2 = self.ecc(a, b, free_a * ~skip, free_b, M, kind, rounds)
        return (cc, W, skip) if W2 is None else (c2, W2, skip)

    def grey(self, im, s=1.0):
        g = self.cv.cvtColor(im, self.cv.COLOR_BGR2GRAY)
        return self.cv.resize(g, None, fx=s, fy=s, interpolation=self.cv.INTER_AREA) if s != 1 else g

    def lineup(self):
        cv, s = self.cv, 0.5
        S, back = np.diag([s, s, 1.0]), np.diag([1 / s, 1 / s, 1.0])
        corner = np.float64([[0, 0, 1], [self.w, 0, 1], [0, self.h, 1], [self.w, self.h, 1], [self.w / 2, self.h / 2, 1]]).T
        size = (self.w // 2, self.h // 2)
        look = lambda k: (self.grey(self.x[k], s)[:size[1], :size[0]], (~self.fat[k][::2, ::2]).astype(np.uint8)[:size[1], :size[0]] * 255)
        g0, f0 = look(0)

        def one(k, M, skip):
            g, f = look(k)
            cc, W, skip = self.match(g0, g, f0, f, S @ M @ back, cv.MOTION_AFFINE, skip=skip)
            return cc, None if W is None else back @ W @ S, skip

        def far(M):
            p = M @ corner
            return float(np.abs(p[:2] / p[2] - corner[:2]).max())
        self.move, self.fixed, self.ok, self.skip, skip = [np.eye(3)] * self.n, True, True, [None] * self.n, None
        if self.job.get("move", "still") == "still":             # 固定鏡位：抽幾格看，真的沒動就不要自己製造晃動
            for k in range(12, self.n, 12):
                _, M, skip = one(k, np.eye(3), skip)
                if M is None or far(M) >= 1.5:
                    break
            else:
                return
        self.fixed, M, lost, skip = False, np.eye(3), 0, None
        for k in range(1, self.n):
            cc, W, skip = one(k, M, skip)
            if W is None or cc < 0.6:
                lost += 1
            else:
                M = W
            self.move[k], self.skip[k] = M, skip
        self.ok = lost < self.n * 0.05

    def to(self, im, k, flags=None, border=None, move=None):
        """開頭那格的畫面 → 第 k 格的位置"""
        cv = self.cv
        return im if self.fixed else cv.warpPerspective(im, (move or self.move)[k], (self.w, self.h), flags=cv.INTER_CUBIC if flags is None else flags, borderMode=cv.BORDER_REPLICATE if border is None else border)

    def back(self, im, k, flags=None, border=None):
        """第 k 格的畫面 → 開頭那格的位置"""
        cv = self.cv
        return im if self.fixed else cv.warpPerspective(im, self.move[k], (self.w, self.h), flags=(cv.INTER_LINEAR if flags is None else flags) | cv.WARP_INVERSE_MAP, borderMode=cv.BORDER_REPLICATE if border is None else border)

    def bare(self, k):
        """第 k 格哪裡是背景，換成開頭那格的位置"""
        return ~self.fat[k] if self.fixed else self.back((~self.fat[k]).astype(np.float32), k, border=self.cv.BORDER_CONSTANT) > 0.99

    def him(self, k):
        """第 k 格哪裡有人，換成開頭那格的位置。晃到畫面外的不算"""
        return self.fat[k] if self.fixed else self.back(self.fat[k].astype(np.float32), k, border=self.cv.BORDER_CONSTANT) > 0.01

    def alike(self):
        """背景跟開頭還是不是同一個樣子：顏色調過之後，有幾成對得上。對焦在換、太陽在走、中間換了鏡頭，都對不上，那些不是壞掉。
        回傳第幾格開始對不上，一直都對得上就是 None。"""
        cv, s, bad = self.cv, 8, []
        size = (self.w // s, self.h // s)
        little = lambda im: cv.resize(im, size, interpolation=cv.INTER_AREA)
        goal, ok0 = little(self.x[0]).reshape(-1, 3) / 255.0, little((~self.fat[0]).astype(np.float32)).ravel() > 0.99
        for k in range(6, self.n, 6):
            y, ok = little(self.back(self.x[k], k)).reshape(-1, 3) / 255.0, ok0 & (little(self.bare(k).astype(np.float32)).ravel() > 0.99)
            if ok.sum() >= 60:
                T = fit(y[ok], goal[ok])
                bad.append((k, (np.abs(y[ok] @ T[:, :3].T + T[:, 3] - goal[ok]).max(1) < 0.047).mean() < self.limit["same"]))
        return next(k for k, b in bad if b) if bad and np.mean([b for _, b in bad]) > 0.1 else None

    # ------------------------------------------------------------ 顏色
    def tones(self):
        """每一格要怎麼調，背景的顏色才會跟 aim 一樣。回傳 (格數, 3, 4)：新的 = 前三欄 × 舊的 + 最後一欄。"""
        cv, s = self.cv, 8
        aim, keep = self.aim()
        size = (self.w // s, self.h // s)
        little = lambda im: cv.resize(im, size, interpolation=cv.INTER_AREA)
        goal, ok0 = little(aim).reshape(-1, 3) / 255.0, little(keep.astype(np.float32)).ravel() > 0.99
        T, ks = np.zeros((self.n, 3, 4)), list(range(0, self.n, 2))
        for k in ks:
            y = little(self.back(self.x[k], k)).reshape(-1, 3) / 255.0
            ok = ok0 & (little(self.bare(k).astype(np.float32)).ravel() > 0.99) & (y.max(1) < 0.985) & (goal.max(1) < 0.985)
            T[k] = fit(y[ok], goal[ok])
        for k in range(1, self.n, 2):
            T[k] = (T[k - 1] + T[min(k + 1, ks[-1])]) / 2
        return T

    def aim(self):
        """顏色要拉到誰那邊：你選的首幀（接著拍的，就是這一串最前面那張）。對不起來就用這支自己的開頭。人站的地方不比。"""
        cv = self.cv
        for path in self.job.get("aim") or []:
            im = self.picture(path)
            if im is None:
                continue
            him = cv.dilate(cutout(os.path.join(self.job["models"], CUTOUT), im[None])[0], np.ones((7, 7), np.uint8)) > 8
            cc, M = self.ecc(self.grey(im), self.grey(self.x[0]), (~him).astype(np.uint8) * 255, (~self.fat[0]).astype(np.uint8) * 255, np.eye(3), cv.MOTION_AFFINE)
            if cc > 0.9:
                put = lambda y, border: cv.warpPerspective(y, M, (self.w, self.h), flags=cv.INTER_LINEAR, borderMode=border)
                return put(im, cv.BORDER_REPLICATE), ~self.fat[0] & (put((~him).astype(np.float32), cv.BORDER_CONSTANT) > 0.99)
        return self.x[0], ~self.fat[0]

    def picture(self, path, raw=False):
        cv = self.cv
        im = cv.imdecode(np.fromfile(path, np.uint8), cv.IMREAD_UNCHANGED if raw else cv.IMREAD_COLOR) if path else None
        return im if raw or im is None else cv.resize(im, (self.w, self.h), interpolation=cv.INTER_AREA)

    def toned(self, k, box=np.s_[:, :]):
        y = self.x[k][box].astype(np.float32)
        if self.T is None:
            return y
        z = np.clip(self.cv.transform(y, np.float32(np.c_[self.T[k][:, :3], self.T[k][:, 3:] * 255])), 0, 255)
        low = np.minimum(np.minimum(y[..., 0], y[..., 1]), y[..., 2])
        if low.max(initial=0) > 236:                                         # 已經白到頂的（白紙、白襯衫的亮面），原本偏什麼色看不出來了，硬拉會發藍：當成白的
            z += ease(low, 236, 253)[..., None] * (np.maximum(np.maximum(z[..., 0], z[..., 1]), z[..., 2])[..., None] - z)
        return z

    def near(self, k):
        """toned 的整格，先存著：找人後面的背景時，同一格會被問很多次"""
        if k not in self.memo:
            if len(self.memo) > 90:
                self.memo.pop(next(iter(self.memo)))
            self.memo[k] = bytes8(self.toned(k))
        return self.memo[k]

    def color(self):
        T = self.tones()
        probe = self.x[0][~self.fat[0]][::97].astype(np.float64) / 255
        seen = np.stack([probe @ t[:, :3].T + t[:, 3] for t in T]) * 255
        far = np.abs(seen - probe * 255).mean((1, 2))
        k = int(np.argmax(far))
        if far[k] < self.limit["tone"]:
            return
        jump = np.abs(seen[4:] - seen[:-4]).mean((1, 2))
        if jump.max() > max(self.limit["jump"], 0.5 * far[k]):                 # 慢慢跑掉的才是模型的毛病，一下子變的多半是戲裡有人開關燈
            at = (int(np.argmax(jump)) + 2) / FPS
            self.not_.append({"key": "color", "text": "%.1f 秒燈光一下子變了，像是有人開關燈，顏色沒有動它" % at, "at": round(at, 2)})
            return
        self.T = np.stack([smooth(T[:, i, j], 5) for i in range(3) for j in range(4)], 1).reshape(-1, 3, 4)
        self.did.append({"key": "color", "text": "顏色慢慢跑掉（%.1f 秒最明顯），拉回開頭的樣子" % (k / FPS), "at": round(k / FPS, 2), "v": round(float(far[k]), 1)})

    # ------------------------------------------------------------ 背景
    def clean(self):
        """乾淨的背景：每一點拿最早看得到的那幾格平均。回傳 (圖, 每一點是第幾格拿到的)，一直被人擋住的是 9999。"""
        if self.first:
            return self.first
        s, c, at = np.zeros((self.h, self.w, 3), np.float32), np.zeros((self.h, self.w), np.float32), np.full((self.h, self.w), 9999)
        for k in range(self.n):
            use = self.bare(k) & (c < 7)
            if not use.any():
                if k > 7 and (c >= 7).all():
                    break
                continue
            s[use] += self.back(self.toned(k), k)[use]
            c[use] += 1
            at[use & (c == 1)] = k
        self.first = s / np.maximum(c, 1)[..., None], at
        return self.first

    def changed(self, R, seen):
        """哪幾塊背景變了。回傳 [(哪裡, 從第幾格)]，都是開頭那格的位置。留白的那幾塊另外處理，這裡不看。"""
        cv, lim, ks = self.cv, self.limit, list(range(0, self.n, 3))
        soft, tight = cv.GaussianBlur(R, (0, 0), 1.0), max(2, self.w // 160)
        slips = [tight] if self.fixed else [self.w // 60, tight]               # 邊緣本來就會差一兩格，容許它在這個範圍裡動。鏡頭會晃的放寬
        band = [(cv.erode(soft, np.ones((2 * q + 1,) * 2, np.uint8)), cv.dilate(soft, np.ones((2 * q + 1,) * 2, np.uint8))) for q in slips]
        far, free = [np.zeros((len(ks), self.h, self.w), np.uint8) for _ in slips], np.zeros((len(ks), self.h, self.w), bool)
        for i, k in enumerate(ks):
            z = cv.GaussianBlur(self.back(self.toned(k), k), (0, 0), 1.0)
            for f, (lo, hi) in zip(far, band):
                f[i] = np.clip(np.maximum(lo - z, z - hi).max(2), 0, 255)
            free[i] = self.bare(k) & (seen < k)
            for b in self.boards:
                free[i] &= ~b["area"]

        def stays(f, limit):
            """連著半秒都不一樣才算，影子和手晃過去不算。回傳 (有沒有, 從第幾格開始)"""
            bad, hit, at = (f > limit) & free, np.zeros((self.h, self.w), bool), np.full((self.h, self.w), self.n)
            for i in range(len(ks) - 1):
                part, open_ = bad[i:i + 4], free[i:i + 4]
                now = (part | ~open_).all(0) & (part.sum(0) >= min(2, len(part)))
                at[now & ~hit] = ks[i]
                hit |= now
            return hit, at
        reach = lambda m, r: cv.dilate(m.astype(np.uint8), np.ones((2 * r + 1,) * 2, np.uint8)) > 0
        usual = np.median([np.percentile(f[o], 90) if o.any() else 0 for f, o in zip(far[0], free)])   # 這支片平常就會差多少
        seed, at = stays(far[0], max(lim["differ"], 3 * usual))
        seed = cv.morphologyEx(seed.astype(np.uint8), cv.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0
        wide = stays(far[0], max(lim["hint"], 1.5 * usual))[0] & reach(seed, self.w // 24)             # 淡淡的邊只收旁邊一小圈，不要一路爬出去
        if len(far) > 1:
            wide |= stays(far[1], max(lim["differ"], 3 * usual))[0] & reach(seed, self.w // 10)       # 旁邊還有東西在變就一起收，不然補丁的邊會切在它上面
        n, lab = cv.connectedComponents(cv.morphologyEx((wide | seed).astype(np.uint8), cv.MORPH_CLOSE, np.ones((5, 5), np.uint8)))
        out, rim = [], np.ones((self.h, self.w), bool)
        r = 0 if self.fixed else self.w // 24                                  # 鏡頭會晃的：貼著畫面邊邊的一細條，多半是晃過去才露出來的門框、桌角，不是背景變了
        rim[r:self.h - r, r:self.w - r] = False
        for i in range(1, n):
            deep = (lab == i) & seed
            if deep.sum() >= (self.w / lim["small"]) ** 2 and (deep & rim).sum() < 0.8 * deep.sum():
                out.append((lab == i, int(np.percentile(at[deep], 10))))
        return sorted(out, key=lambda r: -r[0].sum())

    def shade(self, m, k, R):
        """這塊只是變暗變亮（影子、燈）嗎？影子的邊是糊的，顏色也只是一起變深。"""
        cv = self.cv
        z = self.back(self.toned(min(self.n - 1, k + 9)), min(self.n - 1, k + 9))
        ok = m & self.bare(min(self.n - 1, k + 9))
        if ok.sum() < 50:
            return False
        d = cv.GaussianBlur(z - R, (0, 0), 1.0)
        edge = np.hypot(cv.Sobel(d.mean(2), cv.CV_32F, 1, 0) / 8, cv.Sobel(d.mean(2), cv.CV_32F, 0, 1) / 8)
        hue = np.abs(z / np.maximum(z.sum(2, keepdims=True), 30) - R / np.maximum(R.sum(2, keepdims=True), 30)).max(2)
        return np.percentile(edge[ok], 95) < 3 and np.median(hue[ok]) < 0.02

    def slid(self, m, k, R):
        """手持的時候，離鏡頭近的東西（擋在前面的螢幕、椅背）晃得比背景多，它的邊會差一截。整塊挪一下就對得上的，是它晃了，不是背景變了。"""
        cv, r, pad, got = self.cv, self.w // 12, self.w // 40, []
        (y0, x0), (y1, x1) = np.maximum(np.argwhere(m).min(0) - pad, 0), np.argwhere(m).max(0) + pad + 1
        P, M = cv.GaussianBlur(R, (0, 0), 1.0)[y0:y1, x0:x1], m[y0:y1, x0:x1]
        (h, w), wide = M.shape, lambda im, border: cv.copyMakeBorder(im, r, r, r, r, border)
        for q in range(k + 3, min(self.n, k + 40), 6):
            z = wide(cv.GaussianBlur(self.back(self.toned(q), q), (0, 0), 1.0), cv.BORDER_REPLICATE)[y0:y0 + h + 2 * r, x0:x0 + w + 2 * r]
            ok = wide(self.bare(q).astype(np.uint8), cv.BORDER_CONSTANT)[y0:y0 + h + 2 * r, x0:x0 + w + 2 * r] > 0
            bad = M & ok[r:-r, r:-r] & (np.abs(z[r:-r, r:-r] - P).max(2) > self.limit["differ"])
            if bad.sum() < 40:                                               # 晃回來了，這一格沒差
                continue
            D = cv.matchTemplate(z, P, cv.TM_SQDIFF)
            y, x = np.unravel_index(D.argmin(), D.shape)
            see = bad & ok[y:y + h, x:x + w]
            if see.sum() > 20:
                got.append((np.abs(z[y:y + h, x:x + w] - P).max(2)[see] < self.limit["differ"]).mean())
        return len(got) > 0 and np.median(got) > self.limit["slid"]

    def whole(self, m, core, k, R, near):
        """補丁的邊不要把別的東西切成兩半，不然會留半個影子：大半在裡面的整個收進來，大半在外面的整個讓開。core 是真的變了的那塊，不讓。"""
        cv, big = self.cv, lambda v, r: cv.dilate(v.astype(np.uint8), np.ones((r, r), np.uint8)) > 0
        bad, seen, soft = np.zeros((self.h, self.w), np.float32), np.zeros((self.h, self.w), np.float32), cv.GaussianBlur(R, (0, 0), 1.0)
        for q in range(min(self.n - 1, k + 6), self.n, max(3, (self.n - k) // 8)):
            ok = self.bare(q)
            bad += ok & (np.abs(cv.GaussianBlur(self.back(self.toned(q), q), (0, 0), 1.0) - soft).max(2) > self.limit["differ"])
            seen += ok
        odd = ((bad > 0.7 * seen) & big(m, 2 * (self.w // 20) + 1)).astype(np.uint8)
        n, lab = cv.connectedComponents(cv.morphologyEx(cv.morphologyEx(odd, cv.MORPH_OPEN, np.ones((3, 3), np.uint8)), cv.MORPH_CLOSE, np.ones((5, 5), np.uint8)))
        for i in range(1, n):
            c = lab == i
            inside = (c & m).sum() / c.sum()
            if inside > 0.5 and not (c & near).any():
                m = m | big(c, 5)
            elif inside:
                m = m & ~big(c, 11) | core
        return m

    def someone(self, m, k):
        """多出來的這塊是不是一個人。太遠、太糊、只露一截的，去背那個模型會漏掉，換檢查用的那個再看一次。"""
        path = os.path.join(self.job["models"], "human_segmentation_pphumanseg_2023mar.onnx")
        if not os.path.isfile(path):
            return False
        if not self.eye:
            import qa
            self.eye = qa.Look.__new__(qa.Look)                               # 只借它認人那一個，其他的不開
            self.eye.cv, self.eye.at, self.eye.w, self.eye.h, self.eye.memo = self.cv, self.job["models"], self.w, self.h, {}
        got = [(self.back(self.eye.people(self.x[q]).astype(np.float32), q) > 0.5)[m].mean() for q in sorted({min(self.n - 1, k + d) for d in (6, 18, 36, 60)})]
        return np.mean(np.array(got) > 0.2) >= 0.5

    def scene(self):
        """找出自己變掉的背景，準備好要蓋的圖。真正蓋是在 draw。"""
        cv, lim = self.cv, self.limit
        if not self.ok or self.job.get("move") in ("in", "follow"):
            return
        R, seen = self.clean()
        spots, mask, touch = self.changed(R, seen), np.zeros((self.h, self.w), np.uint8), bool(TOUCH.search(self.job.get("act") or ""))
        if sum(int(m.sum()) for m, _ in spots) > 0.45 * self.w * self.h:
            self.not_.append({"key": "scene", "text": "背景大半都變了，蓋不回來"})
            return
        keep, leave = [], [cv.dilate(a.astype(np.uint8), np.ones((31, 31), np.uint8)) > 0 for a in self.leave]
        for m, k in spots:
            if self.shade(m, k, R) or any((m & a).any() for a in leave) or not self.fixed and self.slid(m, k, R):
                continue
            near = np.zeros((self.h, self.w), bool)
            for q in range(max(0, k - 12), min(self.n, k + 36), 3) if touch else range(max(0, k - 5), min(self.n, k + 9), 2):       # 開門的人，門先動，他才走進來
                near |= self.him(q)
            core, m = m, cv.dilate(m.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
            x, y = (np.argwhere(m).mean(0)[::-1] / (self.w, self.h))
            if (m & near).any() and (touch or m.sum() < lim["near"] * self.w * self.h):
                self.not_.append({"key": "scene", "text": "%.1f 秒，%s的東西變了。是人碰的還是自己變的，機器分不出來，沒有動它" % (k / FPS, spot(x, y)), "at": round(k / FPS, 2)})
                continue
            if self.someone(m, k):
                self.not_.append({"key": "scene", "text": "%.1f 秒起，%s多了一個人。要不要這個人你決定，沒有動它" % (k / FPS, spot(x, y)), "at": round(k / FPS, 2)})
                continue
            m = self.whole(m, core, k, R, near)
            late = m & (seen >= k)
            if late.sum() > lim["hole"] * m.sum():
                self.not_.append({"key": "scene", "text": "%s變了，可是那裡一開始被人擋住，沒有乾淨的可以蓋" % spot(x, y), "at": round(k / FPS, 2)})
                continue
            if late.any():
                R = np.where(late[..., None], cv.inpaint(bytes8(R), late.astype(np.uint8), 5, cv.INPAINT_TELEA), R).astype(np.float32)
            mask[m] = 1
            ring = (cv.dilate(m.astype(np.uint8), np.ones((29, 29), np.uint8)) > 0) & (cv.dilate(m.astype(np.uint8), np.ones((5, 5), np.uint8)) == 0) & (seen < k)
            keep.append((m, ring))
            self.did.append({"key": "scene", "text": "%.1f 秒起，%s的背景自己變了，蓋回開頭的樣子" % (k / FPS, spot(x, y)), "at": round(k / FPS, 2), "v": round(float(m.mean()), 3)})
        for m, ring in keep:
            off, move = np.zeros((self.n, 3), np.float32), self.follow(m, m)
            ring &= mask == 0
            for k in range(self.n):                                            # 周圍現在比開頭亮多少，蓋上去的也跟著亮多少，才不會有一塊補丁
                ok = ring & self.bare(k)
                if ok.sum() > 60:
                    off[k] = np.clip(np.median((self.back(self.toned(k), k) - R)[ok], 0), -8, 8)
            off = np.stack([smooth(off[:, c], 4) for c in range(3)], 1).astype(np.float32)
            self.patches.append((R, cv.GaussianBlur(cv.dilate(m.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(np.float32), (0, 0), 2.5), off, move))

    # ------------------------------------------------------------ 留白的地方：螢幕、招牌、公告
    def signs(self):
        """每一塊留白：找到它在這支片裡的位置、看得到的範圍、打在上面的光。有給圖的就貼，沒給的只在模型亂畫的時候擦乾淨。"""
        P = self.shot(self.job.get("plate"))
        for s in self.job.get("signs") or []:
            b = "沒有這個機位的空景圖可以對" if P is None else self.board(P, s) if abs(P.shape[1] / P.shape[0] / (self.w / self.h) - 1) < 0.1 else "空景圖是直的、片子是橫的，對不起來" if self.w > self.h else "空景圖是橫的、片子是直的，對不起來"
            if isinstance(b, str):
                if s.get("pic"):
                    self.not_.append({"key": "text", "text": "%s沒有貼：%s" % (s["name"], b)})
                continue
            if b["pic"] is None and (b["wild"][:6] > self.limit["wild"]).any():   # 你沒給圖，首幀上面又本來就有東西：那是你挑的，不擦
                continue
            bad = b["wild"] > self.limit["wild"]
            k, b["dirty"] = int(np.argmax(bad)), bool(bad.any()) and not self.ahead(b, int(np.argmax(bad)))
            b["now"] = np.convolve(bad, np.ones(7), "same") > 0.5 if b["dirty"] else np.zeros(self.n, bool)
            if b["pic"] is None and b["dirty"] and ABOUT.search(self.job.get("act") or ""):
                self.not_.append({"key": "text", "text": "%.1f 秒起，%s上面多了東西。劇本有講到它，機器分不出是不是戲，沒有擦" % (k / FPS, s["name"]), "at": round(k / FPS, 2)})
                self.leave.append(b["area"])
                continue
            if bad.any() and not b["dirty"]:                                     # 有東西擋在它前面：整樣都不動，不要只擦掉框外面那半截
                self.not_.append({"key": "scene", "text": "%.1f 秒起，%s前面多了東西，機器分不出是不是戲，沒有動它" % (k / FPS, s["name"]), "at": round(k / FPS, 2)})
                self.leave.append(b["odd"])
            if b["pic"] is None and not b["dirty"]:
                continue
            self.boards.append(b)
            if b["dirty"] and k > 5 and self.ok:
                R, seen = self.clean()
                b["edge"] = R.astype(np.float32), (b["area"] & (seen < k - FPS // 2)).astype(np.uint8)
            self.did.append({"key": "text", "text": "%s貼上去了" % s["name"] if b["pic"] is not None else "%s自己長出東西，擦乾淨了" % s["name"], **({"at": round(k / FPS, 2)} if b["dirty"] else {})})

    def shot(self, path):
        """一張空景圖。黑白的當沒有。"""
        im = self.picture(path, raw=True)
        return im[..., :3] if im is not None and im.ndim == 3 else None

    def board(self, P, s):
        cv, w, h = self.cv, self.w, self.h
        big = P.shape[1] / w                                                   # 空景圖有兩倍大的，邊緣比較準
        Q = np.float64(s["quad"]) * (w, h)
        if s.get("art"):                                                       # 本來的畫面比尺寸表寫的大一點點，多蓋一圈，舊的邊才不會露出來
            Q = np.float64(cv.perspectiveTransform(np.float32([[[-.015, -.027], [1.015, -.027], [1.015, 1.027], [-.015, 1.027]]]), cv.getPerspectiveTransform(np.float32([[0, 0], [1, 0], [1, 1], [0, 1]]), np.float32(Q)))[0])
        x0, y0, x1, y1 = Q[:, 0].min(), Q[:, 1].min(), Q[:, 0].max(), Q[:, 1].max()
        m = max(24, 0.35 * max(x1 - x0, y1 - y0))
        a, b, c, d = int(max(0, x0 - m)), int(max(0, y0 - m)), int(min(w, x1 + m)), int(min(h, y1 + m))
        if c - a < 24 or d - b < 24 or min(x1, w) - max(x0, 0) < 6 or min(y1, h) - max(y0, 0) < 4:
            return "這個角度幾乎拍不到"
        # 空景圖和這支片的開頭對一次：出圖的模型會把背景挪個一兩格
        near, home = np.float64([[1, 0, -a], [0, 1, -b], [0, 0, 1]]), np.float64([[1, 0, a], [0, 1, b], [0, 0, 1]])
        small = cv.resize(P, (w, h), interpolation=cv.INTER_AREA)
        ga, gb, free = self.grey(small)[b:d, a:c], self.grey(self.x[0])[b:d, a:c], (~self.fat[0][b:d, a:c]).astype(np.uint8) * 255
        ring = 255 - cv.erode(cv.fillConvexPoly(np.zeros((h, w), np.uint8), np.int32(np.round(Q)), 255), np.ones((9, 9), np.uint8))[b:d, a:c]      # 只看框和旁邊：裡面是會變的，模型畫的又不一樣，會把位置帶歪
        best, W = 0.0, np.eye(3)
        for kind in (cv.MOTION_TRANSLATION, cv.MOTION_AFFINE, cv.MOTION_HOMOGRAPHY):
            cc, V = self.ecc(ga, gb, ring, free, W, kind, 120)
            if V is not None and cc > best + (0.003 if best else 0):
                best, W = cc, V
        M = home @ W @ near
        q = cv.perspectiveTransform(np.float32(Q)[None], M)[0]
        if best < self.limit["match"] or np.abs(q - Q).max() > 0.12 * w:
            return "這支片裡找不到它在哪（背景跟空景圖差太多）"
        # 打在上面的光、看得到的範圍：在空景圖上量，那裡一定是乾淨的
        r, got, glow, rest, calm = self.rim, self.blank(P, Q, big), None, None, None
        if s.get("screen") and "free" in s:
            got, glow, rest, calm = self.screen(P, s, Q, big, got)
        if isinstance(got, str):
            return got
        flat, see = got
        U = np.float64([[1, 0, r], [0, 1, r], [0, 0, 1]]) @ M @ np.float64([[1 / big, 0, -r], [0, 1 / big, -r], [0, 0, 1]])      # 空景圖的點 → 開頭那格（外面多一圈）的點
        size, inner = (w + 2 * r, h + 2 * r), np.s_[r:-r, r:-r]
        see, calm = (None if v is None else np.clip(cv.warpPerspective(cv.GaussianBlur(v.astype(np.float32), (0, 0), 0.45 * big) if big > 1.2 else v.astype(np.float32), U, size), 0, 1) for v in (see, calm))
        flat, glow, rest = (None if v is None else cv.warpPerspective(np.ascontiguousarray(v), U, size, borderMode=cv.BORDER_REPLICATE) for v in (flat, glow, rest))
        # 這支片如果比空景圖亮或暗，光也跟著改。拿開頭那格還是素色的地方量
        z, f = self.toned(0), np.maximum(flat[inner], 1)
        look = (see[inner] > 0.95) & ~self.fat[0]
        look &= np.abs(z - f * np.median(z[look] / f[look], 0)).max(2) < 40 if look.sum() > 60 else False
        if look.sum() > 60:
            flat = np.clip(flat * np.clip(np.median(z[look] / f[look], 0), 0.55, 1.5), 1, 255)
        flat = flat.astype(np.float32)
        area = cv.dilate((see[inner] > 0.02).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
        me = {"name": s["name"], "pic": None, "q": q, "flat": flat, "glow": glow, "rest": rest, "calm": calm, "area": area, "screen": bool(s.get("screen")), "still": None, "edge": None, "tone": max(0.02, float(s.get("tone") or 1.0))}
        edge = area if glow is None else (cv.dilate(area.astype(np.uint8), np.ones((25, 25), np.uint8)) > 0) & (see[inner] < 0.5)
        me["soft"] = self.softness(cv.warpPerspective(small, M, (w, h), flags=cv.INTER_CUBIC, borderMode=cv.BORDER_REPLICATE), edge & ~self.fat[0])
        me["see"] = cv.GaussianBlur(see.astype(np.float32), (0, 0), me["soft"])                    # 片子多糊，邊緣就暈開多少，不然白邊會露出來
        me["move"] = self.follow(area, me["see"][inner] > 0.5)
        if not self.there(me):
            return "鏡頭後來離開它了，或中間換了畫面"
        me["wild"] = self.wild(me)
        if s.get("pic"):
            pic = self.picture(s["pic"], raw=True)
            if pic is None:
                return "要貼的圖打不開"
            pic = cv.cvtColor(pic, cv.COLOR_GRAY2BGRA) if pic.ndim == 2 else cv.cvtColor(pic, cv.COLOR_BGR2BGRA) if pic.shape[2] == 3 else pic
            wide = max(np.linalg.norm(q[1] - q[0]), np.linalg.norm(q[2] - q[3])) * 3
            me["pic"] = cv.resize(pic, (max(8, int(wide)), max(8, int(round(wide * pic.shape[0] / pic.shape[1])))), interpolation=cv.INTER_AREA) if pic.shape[1] > wide else pic
        return me

    def blank(self, P, Q, big):
        """空景圖上留白的這一塊：(打在上面的光, 看得到的範圍 0～1)，量不出來就回一句話。四周多留一圈，鏡頭晃到外面時才有得補。"""
        cv, t = self.cv, int(round(self.rim * big))
        P = cv.copyMakeBorder(P, t, t, t, t, cv.BORDER_REPLICATE).astype(np.float32)
        poly, real = np.zeros(P.shape[:2], np.uint8), np.zeros(P.shape[:2], bool)
        real[t:-t, t:-t] = True
        cv.fillConvexPoly(poly, np.int32(np.round((Q * big + t) * 16)), 255, cv.LINE_AA, 4)
        deep, out = cv.distanceTransform((poly > 127).astype(np.uint8), cv.DIST_L2, 3), cv.distanceTransform((poly <= 127).astype(np.uint8), cv.DIST_L2, 3)
        yy, xx = np.nonzero((deep > 3 * big) & real)
        if len(yy) < 40:
            return "這個角度幾乎拍不到"
        (cx, cy), (rx, ry) = Q.mean(0) * big + t, np.maximum(8, np.ptp(Q, 0) * big / 2)
        curve = lambda u, v: np.stack([np.ones_like(u), u, v, u * u, u * v, v * v], -1)
        X, col = curve((xx - cx) / rx, (yy - cy) / ry), P[yy, xx]
        ok = np.abs(col - np.median(col, 0)).max(1) < 45
        for _ in range(3):
            if ok.sum() < 40:
                return "它的底色太花，機器分不出哪裡是留白"
            k = np.linalg.solve(X[ok].T @ X[ok] + np.diag([0, .02, .02, .2, .2, .2]) * ok.sum(), X[ok].T @ col[ok])
            ok = np.abs(col - X @ k).max(1) < 24
        gy, gx = np.mgrid[0:P.shape[0], 0:P.shape[1]]
        flat = np.clip(curve(np.clip((gx - cx) / rx, -1.2, 1.2), np.clip((gy - cy) / ry, -1.2, 1.2)) @ k, 1, 255).astype(np.float32)
        # 看得到的範圍：裡面有東西擋在前面的不算；邊緣那一兩點是底色和框混在一起，算出各佔幾成
        off = np.where(real, np.abs(P - flat).max(2), 0)
        frame = (out > 1.5 * big) & (out < 7 * big) & (off > 40)
        see = np.where(deep > 2.5 * big, 1 - ease(off, 14, 40), poly / 255.0)
        if frame.any():
            g = self.spread(P, frame, int(9 * big) | 1)
            v = flat - g
            gap = (v * v).sum(2)
            mix = np.clip(((P - g) * v).sum(2) / np.maximum(gap, 1), 0, 1)
            see = np.where((deep <= 2.5 * big) & (out < 2.5 * big) & (gap > 1600) & real, mix, see)
        return flat, np.where(out < 2.5 * big, see, 0)

    def screen(self, P, s, Q, big, got):
        """會亮的螢幕有兩種不能照著原本的底貼，要整塊換掉，而且是它自己在亮：關著的（收工、打烊，一片會反光的黑玻璃。量過，底色 44～118，開著的 214～225），
        還有開著、可是本來就有畫面的（叫號、健身房的電視）。got 是 blank 量的。
        回傳 (原本的樣子和看得到的範圍, 白的地方多亮, 黑的地方是什麼樣子（None 就是原本的樣子）, 哪裡本來是素的)。照一般的貼就好的，後面三個是 None。"""
        cv, t, full = self.cv, int(round(self.rim * big)), 0.8 * max(0.02, float(s.get("tone") or 1.0))
        E = cv.copyMakeBorder(P, t, t, t, t, cv.BORDER_REPLICATE).astype(np.float32)
        free = cv.warpPerspective(cv.resize(np.float32(s["free"]), (240, 160)), cv.getPerspectiveTransform(np.float32([[-.5, -.5], [239.5, -.5], [239.5, 159.5], [-.5, 159.5]]), np.float32(Q * big + t)), E.shape[1::-1])
        here, L = free > 0.9, self.shot(s.get("other"))                        # free：照尺寸表，前面沒有東西擋著的地方
        if here.sum() < 40:
            return got, None, None, None
        plain = lambda g: not isinstance(g, str) and (g[1][here] > 0.9).mean() > 0.75
        level = lambda im: float(lin(np.median(im[here], 0) / 255).mean())
        other = self.blank(L, Q, big) if L is not None and L.shape == P.shape else ""      # 同一個機位，螢幕換成關著或開著的那張
        see = other[1] if plain(other) else free
        white = lambda v: np.full(E.shape, 255 * srgb(v), np.float32)
        if s.get("lit"):
            if plain(got):
                return got, None, None, None
            dark = np.percentile(E[here], 4, axis=0).astype(np.float32)        # 開著的時候最黑有多黑，看它自己的畫面。關著那張的反光是另一種燈下的，比這個亮的不算
            return (E, see), white(full), np.minimum(other[0], dark) if plain(other) else np.broadcast_to(np.minimum(dark, 255 * srgb(0.03)), E.shape), np.zeros(here.shape)
        full = level(other[0]) if plain(other) else full
        if level(E) >= 0.5 * full:                                             # 說是關著，圖上卻是亮的，照圖
            return got, None, None, None
        ok = not isinstance(got, str)                                          # 本來就有倒影的地方，不能算模型亂畫
        see = other[1] if plain(other) else got[1] if plain(got) else free
        return (got[0] if ok else np.broadcast_to(np.median(E[here], 0).astype(np.float32), E.shape), see), other[0] if plain(other) else white(full), None, got[1] if ok else np.zeros(here.shape)

    def softness(self, plate, ok):
        """這支片有多糊：把空景圖糊幾種程度，看哪一種最像。貼上去的字要跟著一樣糊，太利會像貼紙。
        只看有輪廓的地方：空景圖照手機的樣子加了雜訊，素的牆比起來，糊掉的一定比較像，會以為片子很糊。"""
        cv, z, plate = self.cv, self.x[0].astype(np.float32), plate.astype(np.float32)
        if ok.sum() < 200:
            return 0.7
        g = cv.GaussianBlur(plate, (0, 0), 1.5)
        g = np.hypot(cv.Sobel(g, cv.CV_32F, 1, 0), cv.Sobel(g, cv.CV_32F, 0, 1)).max(2)
        line = ok & (g > np.percentile(g[ok], 80))
        ok = line if line.sum() > 120 else ok
        best = (1e9, 0.7)
        for s in (0.01, 0.4, 0.6, 0.8, 1.0, 1.3, 1.7):
            y = cv.GaussianBlur(plate, (0, 0), s) if s > 0.1 else plate
            y, t = y[ok], z[ok]
            y = (y - y.mean(0)) * (t.std(0) / np.maximum(y.std(0), 1)) + t.mean(0)
            best = min(best, (float(np.minimum(np.abs(y - t), 40).mean()), s))
        return max(0.4, best[1])

    def follow(self, area, inside):
        """鏡頭會動的時候，這一塊自己再對一次：前後景動的距離不一樣，只照整個畫面對，貼的東西會在上面滑。inside 是會變的那塊，不拿來對。"""
        if self.fixed:
            return self.move
        cv = self.cv
        (y0, x0), (y1, x1) = np.argwhere(area).min(0), np.argwhere(area).max(0) + 1
        r = max(20, int(0.25 * max(x1 - x0, y1 - y0)))
        a, t, c, d = max(0, x0 - r), max(0, y0 - r), min(self.w, x1 + r), min(self.h, y1 + r)
        home = np.float64([[1, 0, a], [0, 1, t], [0, 0, 1]])
        fa = (~self.fat[0] & (cv.erode(inside.astype(np.uint8), np.ones((9, 9), np.uint8)) == 0))[t:d, a:c].astype(np.uint8) * 255
        tpl, D = self.grey(self.x[0])[t:d, a:c], np.tile(np.eye(3), (self.n, 1, 1))
        for k in range(1, self.n):
            off = fa if self.skip[k] is None else fa * ~(cv.resize(self.skip[k].astype(np.uint8), (self.w, self.h), interpolation=cv.INTER_NEAREST)[t:d, a:c] > 0)
            cc, W = self.ecc(tpl, self.grey(self.x[k]), off, (~self.fat[k]).astype(np.uint8) * 255, self.move[k] @ home @ (np.linalg.inv(home) @ D[k - 1] @ home), cv.MOTION_AFFINE, 25)
            E = np.linalg.inv(self.move[k]) @ W @ np.linalg.inv(home) if W is not None and cc > 0.8 else None
            D[k] = E if E is not None and np.abs(E - np.eye(3))[:2, 2].max() < self.w / 12 else D[k - 1]
        D = np.stack([smooth(D[:, i, j], 1.5) for i in range(3) for j in range(3)], 1).reshape(-1, 3, 3)
        return [self.move[k] @ D[k] for k in range(self.n)]

    def there(self, b):
        """它旁邊那一圈，後來還在不在。不在了就不能貼，不然字會飄在別的東西上。"""
        cv, r, got = self.cv, self.rim, []
        fat = cv.dilate(b["area"].astype(np.uint8), np.ones((31, 31), np.uint8)) > 0
        (y0, x0), (y1, x1) = np.argwhere(fat).min(0), np.argwhere(fat).max(0) + 1
        ring, home = (fat & (b["see"][r:-r, r:-r] < 0.02) & ~self.fat[0])[y0:y1, x0:x1], self.x[0][y0:y1, x0:x1].astype(np.float32)
        for k in range(3, self.n, 3):
            M = b["move"][k] @ np.float64([[1, 0, x0], [0, 1, y0], [0, 0, 1]])
            put = lambda im, border: cv.warpPerspective(im, M, (x1 - x0, y1 - y0), flags=cv.INTER_LINEAR | cv.WARP_INVERSE_MAP, borderMode=border)
            z, ok = put(self.x[k], cv.BORDER_REPLICATE).astype(np.float32), ring & (put((~self.fat[k]).astype(np.float32), cv.BORDER_CONSTANT) > 0.99)
            if ok.sum() >= 40:
                got.append(np.median(np.abs(z * np.clip(np.median(home[ok] / np.maximum(z[ok], 8), 0), 0.6, 1.6) - home)[ok].max(1)) < self.limit["around"])
        return not got or np.mean(got) > 0.8

    def wild(self, b):
        """每一格，這塊留白有幾成被畫了東西。待在同一個地方不走的才算；從前面晃過去的手和道具，每一處只停一下下，不算。人擋住的地方不看。"""
        cv, c = self.cv, 12
        (y0, x0), (y1, x1) = np.argwhere(b["area"]).min(0), np.argwhere(b["area"]).max(0) + 1
        box, r = np.s_[y0:y1, x0:x1], self.rim
        sure = b["see"] if b["calm"] is None else np.minimum(b["see"], b["calm"])
        deep, flat = cv.erode((sure > 0.97).astype(np.uint8), np.ones((5, 5), np.uint8))[r:-r, r:-r][box] > 0, b["flat"][r:-r, r:-r][box]
        odd, seen = np.zeros((self.n, y1 - y0, x1 - x0), bool), np.zeros(self.n)
        cells = lambda m: np.add.reduceat(np.add.reduceat(m.astype(np.int32), np.arange(0, y1 - y0, c), 0), np.arange(0, x1 - x0, c), 1)
        run = gap = best = np.zeros(cells(deep).shape, int)
        for k in range(self.n):
            if self.fixed:
                z, free = self.toned(k, box), ~self.fat[k][box]
            else:
                M = b["move"][k] @ np.float64([[1, 0, x0], [0, 1, y0], [0, 0, 1]])
                put = lambda im, border: cv.warpPerspective(im, M, (x1 - x0, y1 - y0), flags=cv.INTER_LINEAR | cv.WARP_INVERSE_MAP, borderMode=border)
                z, free = put(self.toned(k), cv.BORDER_REPLICATE), put((~self.fat[k]).astype(np.float32), cv.BORDER_CONSTANT) > 0.99
            ok = deep & (cv.erode(free.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0)
            seen[k] = ok.sum()
            if seen[k] < 30:
                continue
            odd[k] = ok & (np.abs(z - flat * np.clip(np.median((z / flat)[ok], 0), 0.6, 1.4)).max(2) > 28)
            some, on = cells(ok), cells(odd[k])                              # 一小塊一小塊看：字會抖、會變形，可是不會離開那一塊
            on, off = on > np.maximum(2, 0.05 * some), some > 0
            gap = np.where(on, 0, gap + off)                                 # 被人擋住的那幾格不算斷掉
            run = np.where(gap > 4, 0, run + on)
            best = np.maximum(best, run)
        stay = ((best >= FPS) | (run >= FPS // 2)).repeat(c, 0).repeat(c, 1)[:y1 - y0, :x1 - x0]      # 待滿一秒，或是到片尾都還在
        b["odd"] = np.zeros((self.h, self.w), bool)
        b["odd"][box] = (odd & stay).any(0)
        return (odd & stay).sum((1, 2)) / np.maximum(seen, 1) * (seen >= 30)

    def ahead(self, b, k):
        """多出來的這塊其實是站在它前面的東西嗎：是人，或是一直伸到框外面去。模型亂畫的只會待在框裡。"""
        cv, q = self.cv, min(self.n - 1, k + 9)
        if self.someone(b["odd"], k):
            return True
        ring = (cv.dilate(b["odd"].astype(np.uint8), np.ones((31, 31), np.uint8)) > 0) & ~b["area"] & ~self.him(q) & ~self.him(0)
        far = np.abs(cv.GaussianBlur(self.back(self.toned(q), q) - self.toned(0), (0, 0), 1.0)).max(2) > 28
        return ring.sum() > 60 and far[ring].mean() > 0.5

    def paint(self, b, k):
        """這塊留白在第 k 格的樣子：(貼好的, 哪裡要換 0～1, 原本的底色)。沒給圖的，貼好的就是底色。"""
        cv, w, h, ss = self.cv, self.w, self.h, 3
        if self.fixed and b["still"] is not None:
            return b["still"]
        r = self.rim
        put = lambda im, border: im[r:-r, r:-r] if self.fixed else cv.warpPerspective(im, b["move"][k] @ np.float64([[1, 0, -r], [0, 1, -r], [0, 0, 1]]), (w, h), flags=cv.INTER_LINEAR, borderMode=border)
        see, base = np.clip(put(b["see"], cv.BORDER_CONSTANT), 0, 1), put(b["flat"], cv.BORDER_REPLICATE)
        new = base
        if b["pic"] is not None and (see > 0.004).any():
            yy, xx = np.nonzero(see > 0.004)
            x0, y0, x1, y1 = max(0, xx.min() - 8), max(0, yy.min() - 8), min(w, xx.max() + 9), min(h, yy.max() + 9)
            ph, pw = b["pic"].shape[:2]
            q = cv.perspectiveTransform(np.float32(b["q"])[None], np.float64(b["move"][k]))[0]
            M = np.float64([[ss, 0, -ss * x0 + (ss - 1) / 2], [0, ss, -ss * y0 + (ss - 1) / 2], [0, 0, 1]]) @ cv.getPerspectiveTransform(np.float32([[-.5, -.5], [pw - .5, -.5], [pw - .5, ph - .5], [-.5, ph - .5]]), np.float32(q))
            im = cv.warpPerspective(b["pic"], M, ((x1 - x0) * ss, (y1 - y0) * ss), flags=cv.INTER_CUBIC, borderMode=cv.BORDER_REPLICATE)
            im = cv.resize(im, (x1 - x0, y1 - y0), interpolation=cv.INTER_AREA).astype(np.float32) / 255
            under, cover = base[y0:y1, x0:x1], np.clip(im[..., 3:], 0, 1)
            ink = lin(np.clip(im[..., :3], 0, 1))
            if b["screen"]:
                ink = 0.03 + 0.97 * ink                                       # 螢幕開著的時候，黑也不是全黑
            if b["glow"] is None:
                y = lin(under / 255) / b["tone"] * ink
            else:                                                            # 整塊換掉的螢幕：反光加上它自己的光。圖上透明的地方是亮著的白
                off, on = under if b["rest"] is None else put(b["rest"], cv.BORDER_REPLICATE)[y0:y1, x0:x1], put(b["glow"], cv.BORDER_REPLICATE)[y0:y1, x0:x1]
                y, cover = lin(off / 255) + lin(on / 255) * (ink / b["tone"] * cover + 1 - cover), 1
            new = base.copy()
            new[y0:y1, x0:x1] = cv.GaussianBlur((under + (srgb(y) * 255 - under) * cover).astype(np.float32), (0, 0), b["soft"])
        out = new, see.astype(np.float32), base
        if self.fixed:
            b["still"] = out
        return out

    # ------------------------------------------------------------ 合起來
    def spread(self, z, ok, r=21):
        """把 ok 那些點的顏色往外抹開，補滿其他地方"""
        cv, f = self.cv, ok.astype(np.float32)
        out, have = None, None
        for q in (r, r * 3 | 1, 0):
            if q:
                n = cv.blur(f, (q, q))
                y, good = cv.blur(z * f[..., None], (q, q)) / np.maximum(n, 1e-6)[..., None], n > 2.0 / (q * q)
            else:
                y, good = np.broadcast_to(z[ok].mean(0) if ok.any() else np.float32([128] * 3), z.shape), np.ones(f.shape, bool)
            out, have = (y.copy(), good) if out is None else (np.where(have[..., None], out, y), have | good)
        return out.astype(np.float32)

    def behind(self, k, box, Z):
        """人的邊邊後面現在是什麼：去前後一秒找同一個位置、人不在那裡的時候。好幾個都有就拿最像現在的。"""
        cv, best, D = self.cv, np.full(Z.shape[:2], 1e9, np.float32), np.zeros_like(Z)
        for s in (k + d for d in (-3, 3, -7, 7, -12, 12, -18, 18, -26, 26, -36, 36)):
            if not 0 <= s < self.n:
                continue
            free = ~self.fat[s]
            if self.fixed:
                y, free = self.near(s)[box].astype(np.float32), free[box]
            else:
                M = self.move[k] @ np.linalg.inv(self.move[s])
                y = cv.warpPerspective(self.near(s), M, (self.w, self.h), flags=cv.INTER_LINEAR)[box].astype(np.float32)
                free = cv.warpPerspective(free.astype(np.float32), M, (self.w, self.h), flags=cv.INTER_LINEAR)[box] > 0.99
            d = np.where(free, np.abs(y - Z).sum(2), 1e9)
            take = d < best
            D[take], best[take] = y[take], d[take]
        return D, best < 1e8

    def under(self, k, z, a, new, m, base=None, dirty=False, edge=None):
        """把 new 墊到人的後面。z 這一格，a 人（0～1），m 要換的地方（0～1），base 那裡原本的底色（知道的話），dirty 底色被畫花了，edge 乾淨的框（圖, 哪裡能用）。"""
        cv = self.cv
        yy, xx = np.nonzero(m > 0.004)
        if not len(yy):
            return z
        r, plain = 24, base is not None and not dirty
        box = np.s_[max(0, yy.min() - r):yy.max() + r + 1, max(0, xx.min() - r):xx.max() + r + 1]
        Z, A, N, M = z[box], a[box], new[box], m[box]
        B = base[box] if base is not None else self.spread(Z, (A < 0.02) & (M > 0.5))
        grow = lambda v, r: cv.dilate(v.astype(np.uint8), np.ones((r, r), np.uint8)) > 0
        trim = lambda v, r: cv.erode(v.astype(np.uint8), np.ones((r, r), np.uint8)) > 0
        solid = A > 0.98
        band, D, odd = grow(A > 0.02, 7) & ~trim(solid, 5), B, None

        def key(A, solid, band, other):
            """邊邊那一圈：前後兩個顏色都知道，就照顏色算前面的佔幾成，比模型猜的準。"""
            v = self.spread(Z, trim(solid, 3)) - D
            gap = (v * v).sum(2)
            share = np.clip(((Z - D) * v).sum(2) / np.maximum(gap, 1), 0, 1)
            return np.where(band, other + (share - other) * ease(np.sqrt(gap), 40, 110), A)
        if plain:                                                            # 影子、旁邊的光：底色一起變深多少，貼上去的也變深多少。很暗的、有顏色的是東西，不是影子
            rate = Z / np.maximum(B, 1)
            grey = rate.mean(2)
            free = (A < 0.02) & (M > 0.9) & (grey > 0.6) & (np.abs(rate - grey[..., None]).max(2) < 0.08)
            if free.sum() > 40:
                s = self.spread(np.clip(grey, 0.6, 1.15)[..., None].repeat(3, 2), free)[..., :1]
                N, D = N * s, B * s
            T = np.where(band | (M < 0.9), 0, ease(np.abs(Z - D).max(2), 28, 70)).astype(np.float32)      # 不是人、也不是底色：有東西擋在前面，留著
            hard = cv.morphologyEx((T > 0.98).astype(np.uint8), cv.MORPH_OPEN, np.ones((5, 5), np.uint8)) > 0
            if hard.any():
                T = np.where(M < 0.9, cv.dilate(np.where(grow(hard, 7), T, 0), np.ones((9, 9), np.uint8)), key(T, hard, grow(hard, 7) & ~trim(hard, 5) & ~band & (M >= 0.9), T))
            A = np.maximum(A, T)
        elif band.any():
            got, known = self.behind(k, box, Z)
            D = np.where(known[..., None], got, B)
            if dirty and solid.any():                                        # 亂碼緊貼著人，那幾格從頭到尾沒露出來過：顏色像人、去背說不是人，或是哪邊都不像的，就是它
                F = self.spread(Z, trim(solid, 3))
                v = F - D
                at = np.clip(((Z - D) * v).sum(2) / np.maximum((v * v).sum(2), 1), 0, 1)
                odd = band & ~known & ((at - a[box] > 0.35) | (np.sqrt(((Z - D - at[..., None] * v) ** 2).sum(2)) > 45))
        if band.any() and solid.any():
            A = key(A, solid, band, a[box] if plain else a[box] * grow(solid, 7))      # 亂碼跟頭髮一樣黑，分不出來：只信緊貼著人的
        out = Z + (1 - A)[..., None] * (N - D)
        if not plain:                                                        # 整塊換掉。留白的邊緣有框混在裡面，只換底色那幾成
            out = np.where((A < 0.02)[..., None], N, out)
            if base is not None:
                out = np.where((M > 0.98)[..., None], out, Z + (1 - A)[..., None] * (N - B))
            if odd is not None and odd.any():                                # 原本的點不能用：人的顏色照去背的濃淡重新疊一次
                q = (a[box] * grow(solid, 7))[..., None]
                out = np.where(odd[..., None], q * F + (1 - q) * N, out)
            if dirty:                                                        # 剩下一兩點、沒有連著人的，是沒擦乾淨的筆畫
                body = grow(solid, 3)
                for more, few in ((40, 1e9), (16, 14)):                      # 很明顯的不管多大；淡淡的只收一兩點那種，免得擦到飛起來的頭髮
                    n, lab, stat, _ = cv.connectedComponentsWithStats((body | (np.abs(out - N).max(2) > more) & (M > 0.98)).astype(np.uint8))
                    loose = ~np.isin(np.arange(n), np.unique(lab[body])) & (np.arange(n) > 0) & (stat[:, cv.CC_STAT_AREA] <= few)
                    out = np.where(loose[lab][..., None], N, out)
        out = Z + M[..., None] * (out - Z)
        if edge is not None:                                                 # 亂畫的常常畫到框上去：那一圈用開頭乾淨的框
            out = np.where((edge[1][box] & (A < 0.02) & (M <= 0.98))[..., None], edge[0][box] + M[..., None] * (N - B), out)
        if base is not None and new is not base:
            clean = np.ones(M.shape, bool) if plain else edge[1][box] if edge is not None else np.zeros(M.shape, bool)
            out = self.trim(out, Z if edge is None else np.where(edge[1][box][..., None], edge[0][box], Z), D if plain else B, N, M, A < 0.02, clean)
        z = z.copy()
        z[box] = out
        return z

    def trim(self, out, Z, B, N, M, bare, clean):
        """貼上去的東西，邊邊那一圈。對位只要差不到半格，或原片的邊有銳利化的白線，原本的底就會從縫裡透出來，深色的字卡看起來像鑲了一圈亮點。
        框是暗的、底是亮的（clean 的地方），那一點自己看得出底佔幾成、框佔幾成，照那個比例換成新的底色；本來就有畫面的看不出來，拿外面的顏色接。"""
        cv, box = self.cv, lambda r: np.ones((r, r), np.uint8)
        grow = lambda v, r: cv.dilate(v.astype(np.uint8), box(r)) > 0
        line = bare & grow(M > 0.5, 3) & grow(M < 0.9, 5)                       # 裡面兩格到外面一格。再外面就是牆了，不能動
        if not line.any():
            return out
        F = cv.erode(Z, box(5))                                               # 旁邊最暗的：框
        v = B - F
        part = np.clip(((Z - F) * v).sum(2) / np.maximum((v * v).sum(2), 1), 0, 1)[..., None]
        out = np.where((line & clean & (v.mean(2) > 45))[..., None], F + part * (N - F), out)
        far = bare & ~grow(M > 0.02, 5)
        if (line & ~clean).any() and far.any():
            frame = cv.erode(np.where((bare & (M < 0.5))[..., None], Z, 255).astype(np.float32), box(5))      # 只看外面那半邊，裡面是舊的畫面
            out = np.where((line & ~clean & (M < 0.98))[..., None], M[..., None] * N + (1 - M[..., None]) * np.minimum(self.spread(Z, far, 9), frame), out)
        return out

    def draw(self, k):
        """第 k 格修好的樣子，兩份：貼字之前（給下一個 cut 接）、貼字之後（片子裡用）。"""
        z, a = self.toned(k), self.a[k].astype(np.float32) / 255
        for R, m, off, move in self.patches:
            z = self.under(k, z, a, self.to(R, k, move=move) + off[k], np.clip(self.to(m, k, self.cv.INTER_LINEAR, self.cv.BORDER_CONSTANT, move), 0, 1))
        full = z
        for b in self.boards:
            new, m, base = self.paint(b, k)
            edge = (self.to(b["edge"][0], k, move=b["move"]), self.to(b["edge"][1], k, self.cv.INTER_NEAREST, self.cv.BORDER_CONSTANT, b["move"]) > 0) if b["now"][k] and b["edge"] else None
            if b["pic"] is not None:                                         # 本來就有畫面的螢幕，模型不會畫得一模一樣，整塊換掉
                full = self.under(k, full, a, new, m, base, b["now"][k] or b["rest"] is not None, edge)
            if b["now"][k]:
                z = self.under(k, z, a, base, m, base, True, edge)
                full = full if b["pic"] is not None else self.under(k, full, a, base, m, base, True, edge)
        return bytes8(z), bytes8(full)

    def run(self):
        roams, words = self.job.get("move") in ("in", "follow"), self.job.get("only") == "text"
        late = 0 if words or not self.ok else self.alike()
        if late is not None and not roams and not words:
            self.not_.append({"key": "scene", "text": "%s，背景大半跟開頭對不起來（對焦在換、光在走，或是換了鏡頭），背景和顏色都沒有動它" % ("%.1f 秒起" % (late / FPS) if late else "這支"), **({"at": round(late / FPS, 2)} if late else {})})
        for f in (self.color, self.signs, self.scene) if late is None else (self.signs,):
            try:
                f()
            except Exception as e:                                           # 一樣修不成，其他的照修，但要說出來
                if self.job.get("loud"):
                    raise
                self.not_.append({"key": {"signs": "text"}.get(f.__name__, f.__name__), "text": "這樣沒修成：%s" % ((str(e).strip() or type(e).__name__).splitlines()[0][:100])})
        if not self.did:
            return {"did": [], "not": self.not_, "own": False}
        # own：貼字以外的也動過。下一個 cut 要接修好的，而且要接沒貼字的，不然模型會自己亂改那些字
        own = self.T is not None or bool(self.patches) or any(b["now"].any() for b in self.boards)
        bare = own and self.job.get("bare") and any(b["pic"] is not None for b in self.boards)
        outs, last = [Out(self, self.job["out"], self.job.get("sound"))] + ([Out(self, self.job["bare"], None)] if bare else []), []
        for k in range(self.n):
            z, full = self.draw(k)
            for o, im in zip(outs, (full, z)):
                o.add(im)
            if k >= self.n - core.L["tail_frames"]:
                last.append(z)
        for o in outs:
            o.close()
        if own and self.job.get("tail"):
            self.cv.imencode(".png", last[-1])[1].tofile(self.job["tail"])
            move = Out(self, self.job["move_to"], None, exact=True)
            for z in last:
                move.add(z)
            move.close()
        return {"did": self.did, "not": self.not_, "own": own}


class Out:
    """把修好的一格一格餵給 ffmpeg。壓法跟原來那支一樣。"""

    def __init__(self, me, path, sound, exact=False):
        self.path = path
        m = me.media
        self.p = subprocess.Popen([m.tool("ffmpeg"), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "%dx%d" % (me.w, me.h), "-r", str(FPS), "-i", "-"] + (["-i", sound, "-map", "0:v", "-map", "1:a?", "-c:a", "copy"] if sound else [])
                                  + [str(a) for a in (m.EXACT if exact else m.VIDEO)] + ["-r", str(FPS), path + ".part.mp4"], stdin=subprocess.PIPE, creationflags=m.proc.HIDE)

    def add(self, im):
        self.p.stdin.write(im.tobytes())

    def close(self):
        import proc
        self.p.stdin.close()
        if self.p.wait():
            raise RuntimeError("修好的片存不起來")
        proc.swap(self.path + ".part.mp4", self.path)


def bytes8(z):
    return np.clip(z + 0.5, 0, 255).astype(np.uint8)


def smooth(v, sd):
    """沿著時間抹平，頭尾補一樣的"""
    r = max(1, int(3 * sd))
    g = np.exp(-0.5 * (np.arange(-r, r + 1) / sd) ** 2)
    return np.convolve(np.pad(v, r, mode="edge"), g / g.sum(), "valid")


def fit(y, goal):
    """顏色怎麼調。先用 7 個數字（三色各自的明暗和底、加上濃淡）找大方向，再容許一點點個別的差。差很多的點（多出來的東西、影子）不聽它的。
    一開始什麼點都聽，再一步一步收緊。一開始就收緊的話，一半天空一半草地的畫面會只顧對準天空，草地整片偏掉。"""
    n = len(y)
    if n < 60:
        return np.eye(3, 4)
    X, w, start = np.zeros((3, n, 7)), np.ones(n), np.float64([1, 1, 1, 0, 0, 0, 0])
    for c in range(3):
        X[c, :, c], X[c, :, 3 + c], X[c, :, 6] = y[:, c], 1, y.mean(1) - y[:, c]
    hold = np.eye(7) * 0.0006 * n
    for least in (.25, .15, .09, .05, .03, .018, .01, .006):
        A, b = hold.copy(), hold @ start
        for c in range(3):
            A += (X[c] * w[:, None]).T @ X[c]
            b += (X[c] * w[:, None]).T @ goal[:, c]
        p = np.linalg.solve(A, b)
        M = np.c_[np.diag(p[:3]) + p[6] * (np.full((3, 3), 1 / 3) - np.eye(3)), p[3:6]]
        r = goal - y @ M[:, :3].T - M[:, 3]
        far = np.abs(r).max(1)
        w = 1 / (1 + (far / max(least, 1.5 * float(np.median(far)))) ** 2) ** 2
    Z = np.c_[y, np.ones(n)]
    return M + np.linalg.solve((Z * w[:, None]).T @ Z + np.eye(4) * 0.03 * n, (Z * w[:, None]).T @ r).T


def spot(x, y):
    import qa
    return qa.where(min(0.999, max(0, x)), min(0.999, max(0, y)))


if __name__ == "__main__":
    sys.stdout.buffer.write(json.dumps(Mend(json.loads(sys.stdin.buffer.read().decode("utf-8"))).run(), ensure_ascii=False).encode("utf-8"))

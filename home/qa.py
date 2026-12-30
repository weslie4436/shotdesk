# -*- coding: utf-8 -*-
"""自動檢查一支片。只用處理器，不跟影片模型搶顯示卡。

每一項回答四種之一：
  ok    沒發現問題
  warn  要你看，會說第幾秒、哪裡怪
  bad   明顯壞掉，當晚補拍
  none  這支沒辦法判，會說為什麼
機器看不出來的（年齡感、衣服狀態、是不是太漂亮）不裝懂，留給你。

單獨跑：把 job 的 JSON 餵進來，結果的 JSON 印出去。數字都留在結果裡，之後拿你的判定來校準。
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np                # noqa: E402

import core                       # noqa: E402

FPS = core.FPS
# 起始值，等你判過第一、二層的片再校準。
# face、alike：臉要幾分。拿 32 位角色自己的照片，縮到影片裡臉的大小、壓縮過再比：正面的，本人最低 0.48、中間 0.8；別人有 97% 不到 0.45。模型官方說 0.363 就算同一人，在這裡太鬆
# turn、nod：頭轉開多少就不比。轉開之後連本人也只剩 0.2 到 0.5，拿來判會冤枉人
# 其他是拿灰人偶片段、真人講話片段、H3 官方範例量出來的
LIMIT = {"see": 0.45, "face": 0.45, "alike": 0.6, "face_share": 0.9, "face_drop": 0.12, "turn": 0.2, "nod": (0.42, 0.7), "lag": 3, "lips": 2.0, "small": 0.09, "cloth": 0.3, "jump": 14, "skip": 2.4, "freeze": 8, "flicker": 1.2, "scene": 0.55, "body": 5, "seam": 8, "tall": 0.1, "shift": 0.05}


def job(store, film, sc, i, lib, t):
    """主機把一支 take 變成檢查單。路徑都先查好，檢查程式不碰資料庫。"""
    c, find, people = sc["cuts"][i], store.media_path, {p["id"]: p for p in (lib or {}).get("people", [])}
    f, prev = core.first_of(sc, i), store.take(t.get("src")) if t.get("src") else None
    who = []
    for w in c.get("who") or []:
        p = people.get(w) or {}
        img = p.get("img") or {}
        ref = (c.get("refs") or {}).get("face") if w == (c.get("who") or [None])[0] else None
        ids = [x for x in dict.fromkeys([ref, img.get("anchor_face"), img.get("face_front"), img.get("face_3q"), img.get("anchor_head")]) if x]
        spot = [next((dict(b, sit=(b.get("pose") or "").startswith("sit")) for b in (c.get("block") or {}).get(k) or [] if b.get("who") == w), None) for k in ("first", "last")]
        who.append({"id": w, "name": p.get("name") or w, "height": p.get("height"), "faces": [x for x in map(find, ids) if x], "spot": spot})
    lines = [{**l, "path": find(l["audio"])} for l in core.moved(core.lines_in(sc.get("lines"), c["in"], c["out"]), c, t.get("shift")) if l.get("audio") and l["kind"] == "say" and not (l.get("face") or "cam").startswith("off")
             and l.get("who") in (c.get("who") or [])]
    place, plate, at = next((p for p in (lib or {}).get("places") or [] if p["id"] == sc.get("place")), {}), (c.get("refs") or {}).get("plate"), t.get("where") or {}
    return {"id": t["id"], "photo": place.get("cams") is not None, "place": sc.get("place") or "", "video": find(t["id"]), "size": core.R["sizes"][film.get("ratio") or "9:16"], "frames": t["frames"], "route": c.get("route", "fl"), "move": c.get("move") or "still", "cam": c.get("cam") or "",
            "lock": c.get("lock") is not False, "in": c["in"], "lines": [l for l in lines if l["path"]], "who": who, "first": find(t.get("first") or (prev["tail"] if prev else f["id"])), "last": find(c.get("last")),
            "own": f["from"] == "own", "plate": (store.kept((at.get("kept") or {}).get("plate")) if plate and plate == at.get("plate") else None) or find(plate), "limit": {}}


def row(key, level, text, **more):
    return {"key": key, "level": level, "text": text, **more}


def sec(k):
    return "%.1f 秒" % (k / FPS)


def where(x, y):
    """0～1 的位置 → 左上、中間、右下。"""
    a, b = "左中右"[min(2, int(x * 3))], "上中下"[min(2, int(y * 3))]
    return "中間" if a + b == "中中" else (a if b == "中" else b if a == "中" else a + b) + ("邊" if b == "中" else "面" if a == "中" else "角")


class Look:
    """一支片，還有看它用的四個小模型。"""

    def __init__(self, job):
        import cv2
        import media
        self.cv, self.job, self.media, self.at = cv2, job, media, job["models"]
        self.w, self.h = job["size"]
        self.x = media.pixels(job["video"], self.w, self.h)
        self.n = len(self.x)
        self.gray = np.stack([cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in self.x])
        self.zoom = max(1.0, 480 / min(self.w, self.h))         # 太小的片放大再找臉
        self.limit = {**LIMIT, **(job.get("limit") or {})}
        self.eye = cv2.FaceDetectorYN.create(self.model("face_detection_yunet_2026may"), "", (320, 320), self.limit["see"], 0.3, 20)
        self.memo = {}

    def model(self, name):
        return os.path.join(self.at, name + ".onnx")

    def picture(self, path):
        im = self.cv.imdecode(np.fromfile(path, np.uint8), self.cv.IMREAD_COLOR) if path else None        # 路徑有中文時 imread 會失敗
        return self.cv.resize(im, (self.w, self.h), interpolation=self.cv.INTER_AREA) if im is not None else None

    def pair(self, r, a, b, says, box=None):
        """機器說哪裡怪，就把兩張圖並排存起來，掛在那一行底下。a、b 是第幾格或一張圖；有給位置就只放大那一塊。"""
        if not self.job.get("pics") or self.memo.get("pics", 0) >= 6:
            return r
        cv, ims, half = self.cv, [], int(0.32 * max(self.w, self.h))
        for im in (a, b):
            im = self.x[int(np.clip(im, 0, self.n - 1))] if np.isscalar(im) else im
            if box:
                im = cv.resize(cv.getRectSubPix(im, (half, half), (box[0] * self.w, box[1] * self.h)), (320, 320), interpolation=cv.INTER_CUBIC)
            ims.append(im)
        n = self.memo["pics"] = self.memo.get("pics", 0) + 1
        self.save("_d%d" % n, np.hstack([ims[0], np.full((ims[0].shape[0], 8, 3), 34, np.uint8), ims[1]]))
        return {**r, "pic": "_d%d" % n, "pair": list(says)}

    def save(self, tail, im):
        ok, b = self.cv.imencode(".jpg", im, [self.cv.IMWRITE_JPEG_QUALITY, 86])
        if ok:
            b.tofile(self.job["pics"] + tail + ".jpg")

    def faces(self, im, zoom=None):
        """[[x, y, w, h, 右眼xy, 左眼xy, 鼻xy, 右嘴角xy, 左嘴角xy, 分數]]，大的在前。"""
        z = zoom or self.zoom
        big = self.cv.resize(im, None, fx=z, fy=z) if z != 1 else im
        self.eye.setInputSize((big.shape[1], big.shape[0]))
        _, f = self.eye.detect(big)
        if f is None:
            return np.zeros((0, 15), np.float32)
        f = f.copy()
        f[:, :14] /= z
        return f[np.argsort(-f[:, 2] * f[:, 3])]

    def people(self, im):
        """人在哪裡：0/1 的遮罩。四周先補一圈再看，不然站在畫面邊邊的人會漏掉。"""
        cv = self.cv
        if "seg" not in self.memo:
            self.memo["seg"] = cv.dnn.readNet(self.model("human_segmentation_pphumanseg_2023mar"))
        net, tall = self.memo["seg"], self.h > self.w
        x, y = int(self.w * (0.25 if tall else 0.1)), int(self.h * (0 if tall else 0.25))
        big = cv.copyMakeBorder(im, y, y, x, x, cv.BORDER_REPLICATE)
        net.setInput(cv.dnn.blobFromImage(big, 1 / 127.5, (192, 192), (127.5, 127.5, 127.5), swapRB=True))
        o = net.forward()[0]
        return (cv.resize(o[1] - o[0], (big.shape[1], big.shape[0])) > 0).astype(np.uint8)[y:y + self.h, x:x + self.w].copy()

    def figure(self, im):
        """畫面上最大的那個人 (左, 上, 寬, 高, 頭在左右哪裡)，太小就當沒有。手邊的手機、稿子有時候會被一起圈進來，
        外框的中間就歪了，所以人站在哪看頭，不看外框。"""
        n, lab, st, _ = self.cv.connectedComponentsWithStats(self.people(im))
        k = 1 + int(st[1:, 4].argmax()) if n > 1 else 0
        if not k or st[k][4] <= self.w * self.h * 0.015:
            return None
        x, y, w, h = (int(a) for a in st[k][:4])
        return x, y, w, h, float(np.flatnonzero((lab[y:y + max(4, h // 6)] == k).any(0)).mean())

    def grew(self, a, b):
        """同一個人從外框 a 變成外框 b，大了幾成。桌子底下是空的，腿有時候圈得到、有時候圈不到，
        所以只比兩張都圈到的那一段：頭頂到比較高的那個下緣。"""
        low = min(a[1] + a[3], b[1] + b[3])
        p, q = low - a[1], low - b[1]
        return q / p - 1 if min(p, q) > 0.3 * max(a[3], b[3]) else 0.0

    def tracks(self):
        """每個人的臉從頭到尾的位置。回傳 [{格: 臉}]，照人數最多留幾條。"""
        if "tracks" in self.memo:
            return self.memo["tracks"]
        out = []
        for k in range(self.n):
            for f in self.faces(self.x[k]):
                mid, best = f[:2] + f[2:4] / 2, None
                for t in out:
                    last = max(t)
                    if last == k or k - last > 24:
                        continue
                    g = t[last]
                    d = np.hypot(*(g[:2] + g[2:4] / 2 - mid)) / max(1, g[2])
                    if d < 0.9 and 0.5 < f[2] / g[2] < 2 and (best is None or d < best[0]):
                        best = (d, t)
                if best:
                    best[1][k] = f
                else:
                    out.append({k: f})
        out = [t for t in out if len(t) >= max(4, self.n * 0.08)]
        # 窗簾、花紋偶爾會被當成臉：不在人身上的不要，比較沒把握的排後面
        real = [t for t in out if self.on_person(t)]
        self.memo["tracks"] = sorted(real or out, key=lambda t: -sum(f[2] * f[3] * max(0.02, f[14] - 0.3) for f in t.values()))[:max(1, len(self.job["who"]))]
        return self.memo["tracks"]

    def on_person(self, t):
        ks, hit = sorted(t), 0
        for k in (ks[len(ks) // 6], ks[len(ks) // 2], ks[-1 - len(ks) // 6]):
            x, y, w, h = t[k][:4]
            part = self.people(self.x[k])[max(0, int(y + h * 0.25)):int(y + h * 0.75), max(0, int(x + w * 0.25)):int(x + w * 0.75)]
            hit += bool(part.size and part.mean() > 0.6)
        return hit >= 2


# ---------------------------------------------------------------- 長度、停格、跳格、閃爍、接點
def motion(v):
    cv, out, want = v.cv, [], v.job["frames"]
    if abs(v.n - want) > 1:
        out.append(row("motion", "bad", "長度不對：應該 %d 格，實際 %d 格" % (want, v.n), v=v.n - want))
    # 縮小再比，雜訊會互相抵掉。只看變最多的那 1%，人在畫面裡很小也看得出來
    k = 45 / min(v.w, v.h)
    small = np.stack([cv.resize(cv.GaussianBlur(g, (0, 0), 0.2 / k), None, fx=k, fy=k, interpolation=cv.INTER_AREA) for g in v.gray]).astype(np.float32)
    diff = np.abs(np.diff(small, axis=0)).reshape(len(small) - 1, -1)
    d, top = diff.mean(1), np.sort(diff, 1)[:, -max(8, diff.shape[1] // 100):].mean(1)
    if len(d) > 12:
        # 跳格：只有這一格突然變很多，前後各兩格都沒有。手揮很快是連著好幾格都變，不會被算進來
        z = np.r_[0, 0, top, 0, 0]
        side = np.max([z[:-4], z[1:-3], z[3:-1], z[4:]], axis=0)
        spike = np.where((top > v.limit["jump"]) & (top > side * v.limit["skip"]), top, 0)
        for k in np.argsort(-spike)[:2]:
            if spike[k]:
                whole = d[k] > 12                                       # 整個畫面換掉，等於中間多剪了一刀
                x, y = np.unravel_index(int(diff[k].argmax()), small.shape[1:])[::-1]
                x, y = (x + 0.5) / small.shape[2], (y + 0.5) / small.shape[1]
                r = row("motion", "bad" if whole else "warn", "%s，%s" % (sec(k + 1), "整個畫面突然換掉" if whole else where(x, y) + "突然跳了一下"), at=round(float(k + 1) / FPS, 2), v=round(float(top[k]), 1))
                out.append(v.pair(r, k, k + 1, ("跳之前", "下一格"), None if whole else (x, y)))
        # 停格：動作平常有在動，卻有一段幾乎不變
        still, run, best = top < max(0.25, 0.15 * float(np.median(top))), 0, (0, 0)
        for k, s in enumerate(still):
            run = run + 1 if s else 0
            if run > best[0]:
                best = (run, k)
        if best[0] >= v.limit["freeze"] and np.median(top) > 1:
            a = best[1] - best[0] + 1
            out.append(row("motion", "warn", "%s開始，畫面停住 %.1f 秒" % (sec(a), best[0] / FPS), at=round(a / FPS, 2), v=best[0]))
    # 閃爍：把慢慢變的亮度扣掉，剩下的抖動
    lum = v.gray.reshape(v.n, -1).mean(1)
    if v.n > 24:
        wave = float(np.percentile(np.abs((lum - np.convolve(np.pad(lum, 4, mode="edge"), np.ones(9) / 9, "valid"))[2:-2]), 75))       # 一直在抖才算，開燈那種一次性的不算
        if wave > v.limit["flicker"]:
            out.append(row("motion", "warn", "畫面亮度一直在閃", v=round(wave, 2)))
    # 接點：開頭跟該接的那張像不像。自己選的首幀也順便看有沒有照著來
    if v.job["route"] != "ref":
        for name, path, k in (("開頭", v.job.get("first"), 0), ("結尾", v.job.get("last"), v.n - 1)):
            im = v.picture(path)
            if im is None:
                continue
            a, b = cv.cvtColor(cv.GaussianBlur(im, (0, 0), 6), cv.COLOR_BGR2LAB).astype(np.float32), cv.cvtColor(cv.GaussianBlur(v.x[k], (0, 0), 6), cv.COLOR_BGR2LAB).astype(np.float32)
            tone = (b - a).reshape(-1, 3).mean(0)
            off = float(np.abs(b - a).mean())
            if abs(tone[0]) > v.limit["seam"] or np.hypot(tone[1], tone[2]) > v.limit["seam"] * 0.75:
                out.append(v.pair(row("motion", "warn", "%s的亮度或顏色跟你選的圖差一截" % name, at=round(k / FPS, 2), v=round(float(np.abs(tone).max()), 1)), im, k, ("你選的圖", name)))
            else:
                p, q = v.figure(im), v.figure(v.x[k])
                if p and q:
                    tall, shift = v.grew(p, q), max(abs(q[1] - p[1]) / v.h, abs(q[4] - p[4]) / v.w)
                    if abs(tall) > v.limit["tall"]:
                        out.append(v.pair(row("motion", "warn", "%s的人比你選的圖%s了大約 %d%%" % (name, "高" if tall > 0 else "矮", round(abs(tall) * 100)), at=round(k / FPS, 2), v=round(tall, 2)), im, k, ("你選的圖", name)))
                    elif shift > v.limit["shift"]:
                        out.append(v.pair(row("motion", "warn", "%s的人跟你選的圖位置不一樣" % name, at=round(k / FPS, 2), v=round(shift, 2)), im, k, ("你選的圖", name)))
                elif off > v.limit["seam"] * 2:
                    out.append(v.pair(row("motion", "warn", "%s的畫面跟你選的圖對不起來" % name, at=round(k / FPS, 2), v=round(off, 1)), im, k, ("你選的圖", name)))
    who = v.job["who"][0]["spot"] if len(v.job["who"]) == 1 else None
    if not v.job.get("last") and v.job["move"] in ("still", "hand") and who and who[0] and who[1] and (who[0].get("mark"), who[0].get("pose")) == (who[1].get("mark"), who[1].get("pose")):
        p, q = v.figure(v.x[0]), v.figure(v.x[-1])
        tall = v.grew(p, q) if p and q else 0
        if abs(tall) > v.limit["tall"]:
            out.append(v.pair(row("motion", "warn", "到結尾時，人%s了大約 %d%%" % ("變大" if tall > 0 else "縮小", round(abs(tall) * 100)), at=round((v.n - 1) / FPS, 2), v=round(tall, 2)), 0, v.n - 1, ("開頭", "結尾")))
    return out or [row("motion", "ok", "長度對，沒有停格、跳格、閃爍")]


# ---------------------------------------------------------------- 背景有沒有自己動
def scene(v):
    cv = v.cv
    ref, name, least = v.x[0], "開頭", 4                                 # 開頭那格是你選的圖，跟它比，看後來有沒有自己變
    if v.job["route"] == "ref" and v.job.get("plate"):
        ref, name, least = v.picture(v.job["plate"]), "空場景", 12
    mask0 = v.people(ref)
    g0, step = cv.cvtColor(ref, cv.COLOR_BGR2GRAY), 6
    pad = np.ones((max(3, v.w // 24) | 1,) * 2, np.uint8)
    b = max(12, v.w // 18)                                              # 一塊大約畫面寬的 1/18
    slip = v.w // 24 if v.job["move"] == "hand" else max(3, v.w // 90)     # 手持時近的東西會比遠的晃得多，容許它動一點
    cells = [(x, y) for y in range(slip, v.h - b - slip, b // 2) for x in range(slip, v.w - b - slip, b // 2)]      # 每塊疊一半，小東西才不會剛好被切開
    seen, lost, ks, miss = np.zeros(len(cells)), np.zeros((0, len(cells)), bool), list(range(0, v.n, step)), []
    turn = None
    if v.job["move"] == "still" or v.job["move"] == "hand":
        for k in ks:
            f, m = v.gray[k], cv.dilate(cv.bitwise_or(mask0, v.people(v.x[k])), pad)
            if v.job["move"] == "hand":                                 # 手持會晃，先把畫面對齊再比
                f, t = align(cv, g0, f, m, turn)
                if t is None:
                    miss.append(k)
                    lost = np.vstack([lost, np.zeros((1, len(cells)), bool)])
                    continue
                turn = t
            bad = np.zeros(len(cells), bool)
            for i, (x, y) in enumerate(cells):
                if m[y:y + b, x:x + b].any():
                    continue
                seen[i] += 1
                a, z = g0[y:y + b, x:x + b], f[y - slip:y + b + slip, x - slip:x + b + slip]
                if a.std() > 6:                                         # 有紋路的地方：花樣還在不在。淡淡的花紋被壓縮糊掉不算
                    q = cv.matchTemplate(z, a, cv.TM_CCOEFF_NORMED)
                    _, score, _, (mx, my) = cv.minMaxLoc(q)
                    bad[i] = score < v.limit["scene"] and float(np.abs(z[my:my + b, mx:mx + b].astype(np.int16) - a).mean()) > 9
                else:                                                   # 素色的地方：有沒有冒出東西
                    q, round_ = f[y:y + b, x:x + b], g0[y - slip:y + b + slip, x - slip:x + b + slip]       # 旁邊就有一條邊的話，邊滑進來一兩格不算
                    bad[i] = v.job["move"] != "hand" and q.std() > max(10, round_.std() + 8) or abs(float(q.mean()) - float(a.mean())) > 30
            lost = np.vstack([lost, bad])
    if not len(lost) or (seen > 0).sum() < 40:
        return [row("scene", "none", "鏡頭在動、或背景露出來太少，機器比不出來")]
    # 連著一秒都不對才算，手和影子晃過去不算。片尾來不及滿一秒的，要一路不對到最後
    keep = np.zeros_like(lost)
    for r in range(len(lost) - 2):
        keep[r] = lost[r:r + 4].all(0)
    hit = keep.any(0)
    share = float(hit.sum() / max(1, (seen > 0).sum()))
    if share > 0.3:
        k = int(np.argmax(keep.sum(1) > hit.sum() * 0.3))
        return [v.pair(row("scene", "bad", "%s起，背景大半跟%s不一樣" % (sec(k * step), name), at=round(k * step / FPS, 2), v=round(share, 2)), ref, k * step + 12, (name, sec(k * step + 12)))]
    groups, left = [], {i for i in range(len(cells)) if hit[i]}
    while left:                                                         # 相鄰的格子算同一個東西
        pile, group = [left.pop()], []
        while pile:
            i = pile.pop()
            group.append(i)
            for j in [j for j in left if abs(cells[i][0] - cells[j][0]) <= b and abs(cells[i][1] - cells[j][1]) <= b]:
                left.discard(j)
                pile.append(j)
        groups.append(group)
    groups = sorted((g for g in groups if len(g) >= least), key=len, reverse=True)
    run = next((k for k in miss if all(k + step * j in miss for j in range(4))), None)
    if not groups and run is None:
        return [row("scene", "ok", "背景跟%s一樣，沒有多東西少東西" % name, v=round(share, 3))]
    out = []
    if run is not None:                                                 # 連著一秒對不起來，那一段等於沒比到，不能說沒問題
        out.append(v.pair(row("scene", "warn", "%s起，背景跟%s對不起來，機器沒辦法比，你看一下" % (sec(run), name), at=round(run / FPS, 2)), ref, run + step, (name, sec(run + step))))
    for g in groups[:2 - len(out)]:
        k = min(int(np.argmax(keep[:, i])) for i in g)
        x, y = np.mean([cells[i] for i in g], 0) + b / 2
        r, spot = row("scene", "warn", "%s起，%s有東西變了（跟%s比）" % (sec(k * step), where(x / v.w, y / v.h), name), at=round(k * step / FPS, 2), v=len(g)), (float(x / v.w), float(y / v.h))
        out.append(v.pair(r, ref, k * step + 12, (name, sec(min(v.n - 1, k * step + 12))), spot))
    return out


def align(cv, a, b, mask, last=None):
    """手持的晃動：找同樣的點，把 b 轉回 a 的位置。回傳 (轉好的, 怎麼轉的)，對不起來的時候怎麼轉的是 None。
    點要整張圖分散著挑，不然哪裡冒出一堆字，點就全擠在那裡，反而對不起來。背景太素、找不到點的，從上一次的位置 last 慢慢推過去。"""
    orb, free, (h, w) = cv.ORB_create(4000, fastThreshold=8), np.where(mask > 0, 0, 255).astype(np.uint8), a.shape

    def points(g):
        n, keep = {}, []
        for p in sorted(orb.detect(g, free), key=lambda p: -p.response):
            at = int(p.pt[0] * 6 / w), int(p.pt[1] * 10 / h)
            n[at] = n.get(at, 0) + 1
            if n[at] <= 20:
                keep.append(p)
        return orb.compute(g, keep)
    (p, d), (q, e), t, n = points(a), points(b), None, 0
    m = cv.BFMatcher(cv.NORM_HAMMING, crossCheck=True).match(d, e) if d is not None and e is not None else []
    if len(m) >= 15:
        t, ok = cv.estimateAffinePartial2D(np.float32([p[x.queryIdx].pt for x in m]), np.float32([q[x.trainIdx].pt for x in m]), method=cv.RANSAC, ransacReprojThreshold=2)
        n = int(ok.sum())
    put = lambda t: cv.warpAffine(b, np.float64(t), (w, h), flags=cv.INTER_LINEAR | cv.WARP_INVERSE_MAP, borderMode=cv.BORDER_REPLICATE)
    if t is None or n < 12:
        last, like = np.float32(np.eye(2, 3) if last is None else last), 0
        odd = cv.dilate((cv.absdiff(cv.blur(a, (5, 5)), cv.blur(put(last), (5, 5))) > 30).astype(np.uint8), np.ones((9, 9), np.uint8)) * (free > 0)
        for use in (free, free * (1 - odd)) if odd.sum() < 0.4 * (free > 0).sum() else (free,):      # 剛冒出來的東西會把它帶歪：對不起來就把差很多的那幾塊拿掉，再對一次
            try:
                like, t = cv.findTransformECC(a, b, last.copy(), cv.MOTION_AFFINE, (cv.TERM_CRITERIA_EPS | cv.TERM_CRITERIA_COUNT, 60, 1e-4), use, 5)
            except cv.error:
                like = 0
            if like >= 0.75:
                break
        else:
            return b, None
    return put(t), t


# ---------------------------------------------------------------- 臉
def aside(f):
    """頭轉開多少。往旁邊轉：鼻子離兩眼正中間多遠，算成兩眼距離的幾成；低頭抬頭：鼻子在眼睛到嘴巴之間的哪裡。正對鏡頭大約是 (0, 0.55)。"""
    a, b, nose, mouth = f[4:6], f[6:8], f[8:10], (f[10:12] + f[12:14]) / 2
    d, mid = float(np.hypot(*(b - a))), (a + b) / 2
    if d < 1:
        return 9.0, 9.0
    x = (b - a) / d
    y = np.array([-x[1], x[0]])
    return abs(float((nose - mid) @ x)) / d, float((nose - mid) @ y) / max(1e-3, float((mouth - mid) @ y))


def face(v):
    cv, who = v.cv, [w for w in v.job["who"] if w["faces"]]
    if not v.job["who"]:
        return []
    if not who:
        return [row("face", "none", "這個角色還沒有核准的臉可以比")]
    net = cv.FaceRecognizerSF.create(v.model("face_recognition_sface_2021dec"), "")

    def code(im, f):
        f = f.copy()
        return net.feature(net.alignCrop(im, f.reshape(1, -1)))
    def close(im, f):
        x, y, w, h = f[:4]
        half = int(max(w, h) * 1.8)
        return cv.resize(cv.getRectSubPix(im, (half, half), (float(x + w / 2), float(y + h / 2))), (320, 320), interpolation=cv.INTER_CUBIC)
    known, mine = [], []
    for w in who:
        codes, pic = [], None
        for path in w["faces"]:
            im = cv.imdecode(np.fromfile(path, np.uint8), cv.IMREAD_COLOR)
            if im is None:
                continue
            z = 640 / max(im.shape[:2])
            im = cv.resize(im, None, fx=z, fy=z)
            f = v.faces(im, 1)
            if len(f):
                codes.append(code(im, f[0]))
                pic = close(im, f[0]) if pic is None else pic
        known.append(codes)
        mine.append(pic)
    if not any(known):
        return [row("face", "none", "核准的臉那張圖裡找不到臉，換一張正面的")]
    tracks = v.tracks()
    if not tracks:
        return [row("face", "none", "整支都沒拍到看得清楚的臉")]
    like, front = [], []                                                # 每條軌跡 × 每個人的相似度；哪幾格是正對鏡頭的
    for t in tracks:
        ks = [k for k in sorted(t)][::max(1, len(t) // 20)]
        front.append({k for k in ks for x, y in [aside(t[k])] if x < v.limit["turn"] and v.limit["nod"][0] < y < v.limit["nod"][1]})
        codes = {k: code(v.x[k], t[k]) for k in ks}
        like.append([[(k, max(net.match(c, o, cv.FaceRecognizerSF_FR_COSINE) for o in codes_)) for k, c in codes.items()] if codes_ else [] for codes_ in known])
    out = []

    def fair(t, w):
        """只拿正對鏡頭的那幾格來比。幾乎沒有的話，才整支一起看。"""
        return [s for s in like[t][w] if s[0] in front[t]] if len(front[t]) >= 3 else like[t][w]
    mean = [[float(np.mean([x for _, x in fair(t, w)])) if like[t][w] else -1.0 for w in range(len(who))] for t in range(len(tracks))]
    for w in range(len(who)):
        if not known[w]:
            continue
        t = max(range(len(tracks)), key=lambda t: mean[t][w])
        # 那張臉明明是別人：這個人的臉沒拍到（背對、太小、中途才進來），不是長得不像，不要拿別人的臉來說他走樣
        if any(k != w and mean[t][k] >= v.limit["face"] and mean[t][k] > mean[t][w] for k in range(len(who))) and mean[t][w] < v.limit["face"]:
            late = None in who[w]["spot"] and who[w]["spot"] != [None, None]
            out.append(row("face", "none" if late else "warn", "%s的臉沒拍清楚%s，像不像要自己看" % (who[w]["name"], "，中途才進來或先走掉" if late else "（背對、太小，或被擋住）")))
            continue
        name = who[w]["name"] if len(who) > 1 else "臉"

        def beside(r, k):
            return v.pair(r, mine[w], close(v.x[k], tracks[t][k]), ("你核准的臉", sec(k)))
        if len(front[t]) < 3:
            k = min(like[t][w], key=lambda x: aside(tracks[t][x[0]])[0])[0]
            out.append(beside(row("face", "none", "%s整支都沒有正對鏡頭，像不像要自己看" % name, at=round(k / FPS, 2)), k))
            continue
        s = fair(t, w)
        val = np.array([x for _, x in s])
        avg, share, low, n = float(val.mean()), float((val >= v.limit["face"]).mean()), s[int(val.argmin())], len(val) // 3
        drop, usual = float(np.median(val[:n]) - np.median(val[-n:])) if n >= 2 else 0.0, "本人通常有 %.1f 以上" % v.limit["alike"]
        at = {"at": round(low[0] / FPS, 2), "v": round(avg, 3)}
        if 0.3 < share < 0.7:
            out.append(beside(row("face", "bad", "%s有 %d 成的時間不像同一個人（最低 %.2f，%s）" % (name, round((1 - share) * 10), low[1], usual), **at), low[0]))
        elif avg < v.limit["face"] or share < 0.7:
            out.append(beside(row("face", "bad", "%s不像同一個人（平均 %.2f，%s）" % (name, avg, usual), **at), low[0]))
        elif avg < v.limit["alike"]:
            out.append(beside(row("face", "warn", "%s有點不像，你看一下（平均 %.2f，%s）" % (name, avg, usual), **at), low[0]))
        elif share < v.limit["face_share"]:
            out.append(beside(row("face", "warn", "%s附近，%s最不像（%.2f）" % (sec(low[0]), name, low[1]), **at), low[0]))
        elif drop > v.limit["face_drop"]:
            out.append(beside(row("face", "warn", "%s越到後面越不像" % name, at=round(s[-1][0] / FPS, 2), v=round(avg, 3)), s[-1][0]))
        else:
            some = "" if len(s) > 0.6 * len(like[t][w]) else "，頭轉開的時候沒有比"
            out.append(row("face", "ok", "%s從頭到尾是同一個人（最低 %.2f%s）" % (name, low[1], some), v=round(avg, 3)))
    return out


# ---------------------------------------------------------------- 衣服
def cloth(v):
    """外套整件不見、換了一件這種大變化。釦子、袖子、皺摺看不出來，要你看。"""
    cv, out = v.cv, []
    if not v.job["who"] or v.job["move"] in ("in", "follow"):
        return []
    if any(w["spot"][0] and w["spot"][1] and (w["spot"][0].get("top") or "") != (w["spot"][1].get("top") or "") for w in v.job["who"]):
        return [row("cloth", "none", "這個 cut 本來就要換衣服狀態，要你看")]
    for t in v.tracks():
        if np.median([f[2] for f in t.values()]) < v.w * v.limit["small"] * 0.6:
            continue
        got = []
        for k in sorted(t)[::max(1, len(t) // 24)]:
            x, y, w, h = t[k][:4]
            a, b, c, d = (int(max(0, q)) for q in (x - 0.9 * w, y + 1.5 * h, x + 1.9 * w, y + 3.4 * h))
            m, lab = v.people(v.x[k])[b:d, a:c] > 0, cv.cvtColor(cv.GaussianBlur(v.x[k][b:d, a:c], (3, 3), 0), cv.COLOR_BGR2LAB) if d - b > 8 and c - a > 8 else None
            if lab is None or m.sum() < 80:
                continue
            p = np.histogram(lab[..., 0][m], 16, (0, 256))[0] / m.sum()
            q = np.histogram2d(lab[..., 1][m], lab[..., 2][m], 8, [[64, 192], [64, 192]])[0].ravel() / m.sum()
            got.append((k, np.r_[p, q]))
        if len(got) < 8:
            continue
        head = np.median([a for _, a in got[:max(2, len(got) // 5)]], 0)
        far = np.array([0.25 * np.abs(a - head).sum() for _, a in got])
        run = np.convolve(far, np.ones(3) / 3, "valid")                     # 連著三次都不一樣才算，手晃過去不算
        if run.max() > v.limit["cloth"]:
            k = got[int(np.argmax(run > v.limit["cloth"]))][0]
            out.append(v.pair(row("cloth", "warn", "%s起，衣服跟開頭差很多" % sec(k), at=round(k / FPS, 2), v=round(float(run.max()), 2)), 0, k + 6, ("開頭", sec(min(v.n - 1, k + 6)))))
        else:
            out.append(row("cloth", "ok", "衣服的顏色跟開頭一樣", v=round(float(run.max()), 2)))
    return sorted(out, key=lambda r: RANK[r["level"]])[:1] or [row("cloth", "none", "衣服露出來太少，看不出來")]


# ---------------------------------------------------------------- 嘴
def lips(v):
    if not v.job["lines"] or not v.job["lock"]:
        return []
    import lips as sync
    tracks = [t for t in v.tracks() if len(t) >= v.n * 0.35]
    if not tracks:
        return [row("lips", "none", "臉常常看不清楚，嘴沒辦法對")]
    tracks = [t for t in tracks if np.median([f[2] for f in t.values()]) >= v.w * v.limit["small"]]
    if not tracks:
        return [row("lips", "none", "臉在畫面裡太小，看不清楚嘴")]
    find = {l["audio"]: l["path"] for l in v.job["lines"]}
    x = v.media.mix(v.job["lines"], v.job["in"], v.job["in"] + v.n / FPS, find.get, dry=True).mean(1)
    x = x.reshape(-1, 3).mean(1) if len(x) % 3 == 0 else x[:len(x) // 3 * 3].reshape(-1, 3).mean(1)      # 48000 → 16000
    size = sync.SR // FPS
    loud = np.sqrt((np.pad(x, (0, max(0, v.n * size + size - len(x))))[:v.n * size].reshape(v.n, size) ** 2).mean(1))
    talk = np.flatnonzero(loud > max(0.002, loud.max() * 0.12))
    if len(talk) < 14:
        return [row("lips", "none", "這支講話太短，對不準")]
    a, b = max(0, talk[0] - 10), min(v.n, talk[-1] + 11)                 # 只看有講話的那一段
    if b - a < 40:
        a, b = max(0, min(a, v.n - 40)), min(v.n, max(b, 40))
    got = [sync.measure(v.model("syncnet_v2")[:-5] + ".model", sync.crops(v.cv, v.x, t)[a:b], x[int(a * sync.SR / FPS):int(b * sync.SR / FPS)], FPS) for t in tracks]
    got = [g for g in got if g]
    if not got:
        return [row("lips", "none", "這支講話太短，對不準")]
    best = max(got, key=lambda g: g["conf"])
    lag, num = best["lag"], dict(v=best["conf"], lag=best["lag"])
    if best["conf"] < v.limit["lips"]:
        return [row("lips", "warn", "嘴沒有跟著聲音動", **num)]
    sure = best["conf"] >= v.limit["lips"] + 0.5
    if abs(lag) > v.limit["lag"]:
        return [row("lips", "warn", "嘴比聲音%s %d 格（%.1f 秒），可以平移聲音救回來" % ("慢" if lag > 0 else "快", abs(lag), abs(lag) / FPS), **num, **({"fix": lag} if sure else {}))]
    if not sure:
        return [row("lips", "warn", "嘴有跟，但跟得有點勉強，看一下", **num)]
    return [row("lips", "ok", "嘴有跟上聲音，差 %d 格" % abs(lag), **num)]


# ---------------------------------------------------------------- 身高：照尺寸蓋的場景用鏡頭位置換算，自己拍的場景用你擺灰模的位置和大小換算
def height(cam, w, h, at, px, py):
    """畫面上一個點，如果它在地上 at 這個位置的正上方，離地幾公尺。跟 app/previz.js 用同一套鏡頭。"""
    pos, look = np.array(cam["pos"], float), np.array(cam["look"], float)
    f = (look - pos) / np.linalg.norm(look - pos)
    r = np.cross(f, [0, 0, 1])
    r /= np.linalg.norm(r)
    u, s = np.cross(r, f), cam["mm"] / 36 * max(w, h)
    d = f + (px - w / 2) / s * r - (py - h / 2) / s * u
    flat = np.array([f[0], f[1], 0]) / math.hypot(f[0], f[1])
    t = ((np.array([at[0], at[1], 0]) - pos) @ flat) / (d @ flat)
    return float(pos[2] + t * d[2])


def stood(m):
    """站在這個位置的人，腳在哪裡。有椅子的位置站起來會往後讓一點，跟 app/previz.js 的 PV.scene 一樣。"""
    return m["at"] if not m.get("sit") else m.get("up") or [m["at"][0], m["at"][1] + 0.1]


def body(v):
    """站著的人有多高。用人形遮罩量頭頂，側臉、背對也量得到。"""
    who = [w for w in v.job["who"] if w.get("height")]
    if not who or v.job["move"] in ("in", "follow"):
        return []
    st = {} if v.job.get("photo") else core.set_of(v.job.get("place"))
    cam = next((c for c in st.get("cams") or [] if c["id"] == v.job["cam"]), None)
    floor = {m["id"]: m.get("z") or 0 for m in st.get("marks") or []}             # 講台那種墊高的地方
    marks = {m["id"]: stood(m) for m in st.get("marks") or [] if m.get("room") == (cam or {}).get("room")}
    if st and not cam:
        return [row("body", "none", "這個機位不在這個場景的設定裡，身高沒辦法換算")]
    if not st and not any(s for w in who for s in w["spot"]):
        return [row("body", "none", "這個 cut 還沒擺站位，身高沒有東西可以換算")]

    def ruler(spot, tall):
        """這個人站的地方：頭頂應該在畫面哪裡、一公尺多少點、還有把畫面上一個點換算成離地幾公尺的算法。"""
        if not st:
            foot, one = spot["y"] * v.h, spot["m"] * v.h
            return spot["x"] * v.w, foot - tall * one, one, lambda x, y: (foot - y) / one
        at, up = marks[spot["mark"]], floor[spot["mark"]]
        x, y = project(cam, v.w, v.h, [*at, up + tall])
        return x, y, abs(project(cam, v.w, v.h, [*at, up + tall - 0.5])[1] - y) / 0.5, lambda px, py: height(cam, v.w, v.h, at, px, py) - up
    tall = {}
    for end, ks in ((0, (0, 3, 6)), (1, (v.n - 7, v.n - 4, v.n - 1))):
        for w in who:
            spot = w["spot"][end]
            if not spot or spot["sit"] or not (spot.get("m") if not st else spot.get("mark") in marks):
                continue
            x, y, one, real = ruler(spot, w["height"] / 100)
            got = [real(*top) * 100 for top in (head_top(v, v.people(v.x[k]), x, y, one) for k in ks) if top]
            if got:
                tall[(w["id"], end)] = float(np.median(got))
    if not tall:
        return [row("body", "none", "沒有從頭到腳站著的人，身高沒辦法量")]
    out, name = [], {w["id"]: w["name"] for w in who}
    for end in (0, 1):
        pair = [w for w in who if (w["id"], end) in tall]
        for a, b in [(pair[i], pair[k]) for i in range(len(pair)) for k in range(i + 1, len(pair))][:3]:
            real, seen = a["height"] - b["height"], tall[(a["id"], end)] - tall[(b["id"], end)]
            if abs(real - seen) > v.limit["body"]:
                out.append(row("body", "warn", "%s%s和%s差 %.0f 公分，設定是差 %d" % (("開頭", "結尾")[end], a["name"], b["name"], abs(seen), abs(real)), at=round((v.n - 1) / FPS * end, 2), v=round(seen - real, 1)))
    for w in who:
        a, b = tall.get((w["id"], 0)), tall.get((w["id"], 1))
        if a and b and abs(a - b) > v.limit["body"] and not out:
            out.append(row("body", "warn", "%s從開頭到結尾%s了 %.0f 公分" % (w["name"], "長高" if b > a else "變矮", abs(b - a)), at=round((v.n - 1) / FPS, 2), v=round(b - a, 1)))
    return out or [row("body", "ok", "站著的身高對得上（" + "、".join("%s 約 %.0f" % (name[i], x) for (i, e), x in tall.items() if e == max(k[1] for k in tall if k[0] == i)) + "）", v=0)]


def head_top(v, mask, x, y, one):
    """這個人應該站的位置附近，人形最高的那一點。頭被切掉就不量。頭頂應該在 (x, y)，一公尺在畫面上 one 點高。"""
    a, b = max(0, int(x - one * 0.3)), min(v.w, int(x + one * 0.3))
    if b - a < 4 or not -one * 0.1 < y < v.h:
        return None
    part = mask[:, a:b]
    chest = part[int(np.clip(y + one * 0.35, 0, v.h - 1))]                  # 胸口那排找得到人，才確定是這個人
    if chest.sum() < one * 0.12:
        return None

    def climb(y0):
        """從 y0 那一排往上走，走到沒有人為止，才不會抓到後面別的東西"""
        y0 = int(np.clip(y0, 0, v.h - 1))
        if not part[y0].any():
            return None
        mid = a + int(np.median(np.flatnonzero(part[y0])))
        c, d = max(0, int(mid - one * 0.13)), min(v.w, int(mid + one * 0.13))
        solid = mask[:, c:d].sum(1) > one * 0.05
        while y0 >= 0 and solid[y0]:
            y0 -= 1
        return mid, y0 + 1
    top = climb(y + one * 0.35)
    if top and top[1] > y + one * 0.18:                                     # 肩膀被咖啡機、螢幕擋掉一半，走到脖子就斷了。臉還露在外面的話，從臉往上量
        face = climb(y + one * 0.12)
        top = face if face and face[1] < y + one * 0.12 else top
    return top if top and top[1] > 2 else None


def project(cam, w, h, p):
    pos, look = np.array(cam["pos"], float), np.array(cam["look"], float)
    f = (look - pos) / np.linalg.norm(look - pos)
    r = np.cross(f, [0, 0, 1])
    r /= np.linalg.norm(r)
    q, s = np.array(p, float) - pos, cam["mm"] / 36 * max(w, h)
    return w / 2 + (q @ r) / (q @ f) * s, h / 2 - (q @ np.cross(r, f)) / (q @ f) * s


# ---------------------------------------------------------------- 字
def laps(v):
    """坐著的人，桌子底下的腿、鞋、椅腳在畫面哪一塊 [(左, 上, 右, 下)]，0～1。照那個場景的尺寸算。"""
    st, out = {} if v.job.get("photo") else core.set_of(v.job.get("place")), []
    cam = next((c for c in st.get("cams") or [] if c["id"] == v.job["cam"]), None)
    for m in st.get("marks") or []:
        if not cam or m.get("room") != cam.get("room") or not any(s and s["sit"] and s.get("mark") == m["id"] for w in v.job["who"] for s in w["spot"]):
            continue
        a, f = math.radians(m["yaw"]), np.subtract(cam["look"], cam["pos"])
        p = [[m["at"][0] - math.sin(a) * y + math.cos(a) * x, m["at"][1] + math.cos(a) * y + math.sin(a) * x, z] for x in (-0.38, 0.38) for y in (-0.4, 0.8) for z in (0, 0.7)]
        if min(np.subtract(q, cam["pos"]) @ f for q in p) > 0:
            q = np.array([project(cam, v.w, v.h, i) for i in p]) / (v.w, v.h)
            out.append((*q.min(0), *q.max(0)))
    return out


def text(v):
    cv = v.cv
    net = cv.dnn.TextDetectionModel_DB(v.model("text_detection_cn_ppocrv3_2023may"))
    net.setBinaryThreshold(0.3)
    net.setPolygonThreshold(0.55)
    net.setMaxCandidates(60)
    net.setUnclipRatio(1.8)
    w, h = max(32, round(v.w * v.zoom / 32) * 32), max(32, round(v.h * v.zoom / 32) * 32)
    net.setInputParams(1 / 255.0, (w, h), (123.675, 116.28, 103.53))

    def boxes(im):
        q, _ = net.detect(cv.resize(im, (w, h)))
        out = []
        for p in q:
            p = np.array(p).reshape(-1, 2) / (w, h)
            a, b = p.min(0), p.max(0)
            if (b[0] - a[0]) * v.w * v.zoom > 14 and (b[1] - a[1]) * v.h * v.zoom > 7:
                out.append((*a, *b))
        return out
    low = laps(v)

    def leg(b):
        """桌子底下的腿和鞋。橫的長條不算，它有時候會在桌子前面畫一塊寫著字的板子。"""
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        return (b[2] - b[0]) * v.w < 2.5 * (b[3] - b[1]) * v.h and any(r[0] < cx < r[2] and r[1] < cy < r[3] for r in low)
    given = [im for im in (v.picture(v.job.get("plate")), v.picture(v.job.get("first")), v.picture(v.job.get("last"))) if im is not None]
    ref = [b for im in given or [v.x[0]] for b in boxes(im) if not leg(b)]      # 一張圖都沒給，就跟它自己的開頭比
    seen = []
    for k in np.linspace(0, v.n - 1, 8).astype(int):
        mask = v.people(v.x[k])
        for a in boxes(v.x[k]):
            cx, cy = (a[0] + a[2]) / 2, (a[1] + a[3]) / 2
            if mask[int(a[1] * v.h):int(a[3] * v.h) + 1, int(a[0] * v.w):int(a[2] * v.w) + 1].mean() > 0.4:
                continue                                                # 在人身上：手指、五官、領口常被當成字
            if not leg(a) and not any(r[0] - 0.03 < cx < r[2] + 0.03 and r[1] - 0.03 < cy < r[3] + 0.03 for r in ref):
                seen.append((int(k), cx, cy))
    fresh = [a for a in seen if any(b[0] != a[0] and abs(a[1] - b[1]) < 0.06 and abs(a[2] - b[2]) < 0.04 for b in seen)]     # 同一個地方出現兩次才算
    if not fresh:
        return [row("text", "ok", "沒有冒出多的字")]
    k, x, y = fresh[0]
    return [v.pair(row("text", "warn", "%s，%s多了像字的東西，%s沒有" % (sec(k), where(x, y), "你給的圖上" if given else "開頭"), at=round(k / FPS, 2), v=len(fresh)), 0, k, ("開頭", sec(k)), (float(x), float(y)))]


# ---------------------------------------------------------------- 手：只負責找出來放大
def palms(v, im):
    """手掌在哪裡，[(中心x, 中心y, 大小)]。照官方範例的算法。"""
    cv = v.cv
    if "palm" not in v.memo:
        v.memo["palm"] = cv.dnn.readNet(v.model("palm_detection_mediapipe_2023feb"))
        v.memo["spots"] = np.array([((x + 0.5) / g, (y + 0.5) / g) for g, n in ((24, 2), (12, 6)) for y in range(g) for x in range(g) for _ in range(n)], np.float32)
    s = 192 / max(v.w, v.h)
    a = cv.resize(im, None, fx=s, fy=s)
    t, l = (192 - a.shape[0]) // 2, (192 - a.shape[1]) // 2
    a = cv.copyMakeBorder(a, t, 192 - a.shape[0] - t, l, 192 - a.shape[1] - l, cv.BORDER_CONSTANT)
    v.memo["palm"].setInput(cv.cvtColor(a, cv.COLOR_BGR2RGB)[None].astype(np.float32) / 255)
    out = v.memo["palm"].forward(v.memo["palm"].getUnconnectedOutLayersNames())
    box, score = out[0][0], 1 / (1 + np.exp(-np.clip(out[1][0, :, 0], -50, 50)))
    mid, size = box[:, :2] / 192 + v.memo["spots"], box[:, 2:4] / 192
    keep = cv.dnn.NMSBoxes(np.c_[mid - size / 2, size].tolist(), score.tolist(), 0.55, 0.3, top_k=50)
    return [((mid[i][0] * 192 - l) / s, (mid[i][1] * 192 - t) / s, float(size[i].max()) * 192 / s) for i in np.array(keep).flatten()[:4]]


def sheet(v):
    """放大圖：上排是臉（開頭、中間、結尾），下排是手。給人掃一眼用。回傳找到幾次手。"""
    cv, cell, rows = v.cv, 220, [[], []]

    def crop(k, cx, cy, half):
        a = cv.getRectSubPix(v.x[k], (int(half * 2), int(half * 2)), (float(cx), float(cy)))
        a = cv.resize(a, (cell, cell), interpolation=cv.INTER_CUBIC)
        cv.putText(a, "%.1f" % (k / FPS), (8, cell - 10), cv.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 4, cv.LINE_AA)
        cv.putText(a, "%.1f" % (k / FPS), (8, cell - 10), cv.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv.LINE_AA)
        return a
    for t in v.tracks()[:2]:
        ks = sorted(t)
        rows[0] += [crop(k, t[k][0] + t[k][2] / 2, t[k][1] + t[k][3] / 2, max(t[k][2:4]) * 0.8) for k in dict.fromkeys((ks[0], ks[len(ks) // 2], ks[-1]))]
    hands = 0
    for k in np.linspace(0, v.n - 1, 9).astype(int):
        for cx, cy, size in palms(v, v.x[k])[:2]:
            hands += 1
            if len(rows[1]) < 12:
                rows[1].append(crop(int(k), cx, cy, max(20, size * 1.7)))      # 模型圈的是手掌，放大才看得到整根手指
    rows = [r for r in rows if r]
    if not rows:
        return 0
    wide = 3                                                            # 一排三格，手機上也看得清楚
    lines = [r[k:k + wide] for r in rows for k in range(0, len(r), wide)]
    blank = np.full((cell, cell, 3), 34, np.uint8)
    v.save("_sheet", np.vstack([np.hstack(r + [blank] * (wide - len(r))) for r in lines]))
    return hands


def hand(v):
    n = sheet(v) if v.job.get("pics") else 0
    if n:
        return [row("hand", "none", "找到 %d 次手，放大圖幫你排好了，好壞要你看" % n, v=n)]
    return [row("hand", "none", "這支沒找到看得清楚的手")]


# ----------------------------------------------------------------
RANK = {"bad": 0, "warn": 1, "ok": 2, "none": 3}


def check(job):
    v, out = Look(job), []
    for f in (motion, scene, face, lips, body, cloth, text, hand):
        if job.get("only") and f.__name__ not in job["only"]:           # 修過之後只重看背景那幾項
            continue
        try:
            out += f(v)
        except Exception as e:                                          # 一項壞掉不影響其他項，但要說出來
            out.append(row(f.__name__, "none", "這項沒檢查成：%s" % str(e).strip().splitlines()[0][:100] if str(e).strip() else "這項沒檢查成：" + type(e).__name__))
    return sorted(out, key=lambda r: RANK[r["level"]])


if __name__ == "__main__":
    sys.stdout.buffer.write(json.dumps(check(json.loads(sys.stdin.buffer.read().decode("utf-8"))), ensure_ascii=False).encode("utf-8"))

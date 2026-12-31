# -*- coding: utf-8 -*-
"""換衣服：從他自己的照片開始畫，只放開下巴以下，臉、頭髮、背景用原本的照片。

整張重畫的話，臉會變成別人，照片又比畫布窄很多，旁邊空出來的地方會多畫一個人或幾張大頭照（knowledge/casting.md「換衣服」）。
跟首尾幀「只畫人站的地方」（room.py）是同一套畫法，差在從哪裡開始、放開哪裡：換一整套的，舊衣服先塗掉、塗成新衣服抹開的顏色再開始畫（dummy）；只寫一句的，衣服還是那一套，就從原本那張開始。
照片要先推成這個人的身材（body.py）再拿來用。

認人、認臉要用 cv2，跟 body.py 一樣另外開一個程式跑，只用處理器，一張一兩秒。這個檔有兩頭：
  主機這頭   area() 畫之前準備四張圖；level() 畫完把背景接起來；wide() 給會自己改照片的模型，只補寬、不塗
  另一頭     python dress.py，JSON 從標準輸入進、從標準輸出出
"""
import json
import os
import subprocess
import sys
import traceback

import numpy as np

import proc

cv2 = body = None
HEAD = 0.12                                                  # 連頭髮的頭寬是身高的幾成（服裝庫那些圖）
GROW = ((0.045, 1.0), (0.056, 0.94), (0.072, 0.8))        # 身體和衣服外面多留幾圈：(畫面高的幾成, 放開幾成)。愈外面愈晚放開，跟 room.RINGS 同一個道理
CHIN = 0.855                                               # 認不出臉（背面、蒙面）的時候，下巴大約在身高的這裡


# ---------------------------------------------------------------- 主機這頭
def ask(job):
    """叫另一頭做。出了什麼問題都回 None。"""
    try:
        p = subprocess.run([sys.executable.replace("pythonw", "python"), "-s", "-X", "utf8", os.path.abspath(__file__)], input=json.dumps(job, ensure_ascii=False).encode("utf-8"),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120, creationflags=proc.HIDE)
        if p.returncode:
            raise RuntimeError(p.stderr.decode("utf-8", "replace").strip()[-400:])
        return json.loads(p.stdout.decode("utf-8"))
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError):
        traceback.print_exc()
        return None


def area(pic, size, folder, suit=None, models="", keep="head", bare=True, strip=""):
    """pic 是他自己的照片，suit 是要穿的那套（沒有就是只寫一句的衣服狀態），bare 是那張圖只有衣服、沒有頭。keep 是哪裡不能動：head 整顆頭；face 只有臉，帽子、頭飾要換的時候頭髮一起放開；pose 都放開，只照他站的樣子（背面換帽子）。strip 是舊的要先塗掉什麼：suit 衣服，all 連帽子、頭飾，沒寫就是不塗。
    做好四張圖放進 folder，寫法跟 room.make 一樣；多一張 ref 的話，給模型看的那張照片要換成它。認不出人站在哪裡、或要留臉卻找不到臉就回 None，照原來的方法整張畫。"""
    return ask({"do": "area", "pic": pic, "size": list(size), "folder": folder, "suit": suit, "models": models, "keep": keep, "bare": bare, "strip": strip})


def level(pics, folder, room):
    """畫好的那幾張，放開過的那一圈背景會暗一階，看得出一個人形的印子。補回去，直接寫回檔案。做不成就維持原樣。"""
    return ask({"do": "level", "pics": list(pics), **{k: os.path.join(folder, room[k]) for k in ("room", "base", "soft")}})


def wide(pic, size, folder):
    """會自己改照片的那幾顆（graph.STILL 的 edit）用：照片補寬到跟畫布一樣的形狀，別的都不動，人才會留在原本的大小和位置。放進 folder，回傳檔名；做不成就是 None。"""
    return ask({"do": "wide", "pic": pic, "size": list(size), "folder": folder})


# ---------------------------------------------------------------- 另一頭
def load():
    global cv2, body
    if cv2 is None:
        import cv2 as a
        import body as b
        b.load()
        cv2, body = a, b


def read(path):
    im = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)                                      # imread 不認中文路徑
    if im is None:
        raise ValueError("圖打不開：" + path)
    return im


def write(path, im):
    cv2.imencode(".png", im)[1].tofile(path + ".part")
    os.replace(path + ".part", path)


def disk(r):
    r = max(1, int(round(r)))
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))


def widen(im, wide):
    """照片補寬到 wide：兩邊接上照片自己的背景，上下抹開、加一點顆粒，才不會一條一條的。太寬就兩邊各裁一點。回傳 (圖, 原本的左邊跑到哪裡)。"""
    h, w = im.shape[:2]
    more = int(round((wide - w) / 2))
    if more <= 0:
        return im[:, -more:-more + wide], more
    e, n, f = (body._rim(im), body._rim(im[:, ::-1])), max(4, w // 25), im.astype(np.float32)
    band = [f[:, e[0]:e[0] + n], f[:, w - e[1] - n:w - e[1]]]
    side = [cv2.GaussianBlur(np.median(x, 1, keepdims=True), (1, h // 5 | 1), 0, borderType=cv2.BORDER_REPLICATE).reshape(h, 1, 3) for x in band]
    rough = max(0.6, float(np.mean([(x - cv2.GaussianBlur(x, (0, 0), 2)).std() for x in band])))
    out = np.zeros((h, wide, 3), np.float32)
    a, z = more + e[0], more + w - e[1]
    out[:, :a], out[:, z:] = side
    grain = np.random.default_rng(3).normal(0, rough, (h, wide, 1)).astype(np.float32)
    out += grain
    k = max(6, w // 14)                                                                                   # 照片的邊和補的地方慢慢接
    t = np.linspace(0, 1, k, dtype=np.float32)[None, :, None]
    mid = f[:, e[0]:w - e[1]].copy()
    mid[:, :k] = mid[:, :k] * t + out[:, :1] * (1 - t)
    mid[:, -k:] = mid[:, -k:] * (1 - t) + out[:, -1:] * t
    out[:, a:z] = mid
    return np.clip(out, 0, 255).astype(np.uint8), more


def face(im, models):
    """臉的外圈那些點、嘴巴在哪一列、臉多高、眉毛和上眼皮在哪一列。小模型不在、認不出臉、或認反了（側面偶爾會，嘴巴跑到眉毛上面）就回 None。"""
    try:
        import heads
        eye = heads.Eye(models)
        found = eye.faces(im)
        if not len(found):
            return None
        p = eye.mesh(im, found[0])
        ring, lips, brow = p[heads.RING, :2], float(p[heads.LIPS, 1].mean()), float(p[heads.BROW, 1].mean())
        return (ring, lips, float(np.ptp(ring[:, 1])), brow, float(p[heads.EYES, 1].min())) if brow < lips else None
    except Exception:
        return None


def clothes(suit, s, k, shift, size, bare=True):
    """要穿的那套在他身上會到哪裡、哪裡是什麼顏色：衣服圖上那個人照腳底和身高疊到畫布上。裙襬、外套比身體寬，放開的地方要跟著寬。回傳 (輪廓, 輪廓裡的顏色)。"""
    g = body.stand(suit, not bare)
    if g is None:
        return None
    z = s["one"] * k / g["one"]
    m = np.float32([[z, 0, s["hip"] * k + shift - g["hip"] * z], [0, z, s["foot"] * k - g["foot"] * z]])
    on = g["mask"].astype(np.float32)
    lay = lambda x: cv2.warpAffine(x, m, tuple(size), flags=cv2.INTER_LINEAR)                               # noqa: E731
    return lay(on) > 0.5, lay(suit.astype(np.float32) * on[..., None])


def topper(suit, got, who, size):
    """要換的那套有帽子、頭飾的話，戴在他頭上會到哪裡、什麼顏色。衣服圖的臉是裁掉的，帽子自己一塊飄在身體上面，clothes 不會算到它。
    照頭髮的寬度縮放，左右對準臉的中間，頂端比頭頂高一點。飄多高不準，不拿來算。回傳 (多濃, 顏色)，沒有就回 None。"""
    g, (h, w) = body.stand(suit, False), suit.shape[:2]
    if g is None:
        return None
    lab = cv2.GaussianBlur(cv2.cvtColor(suit, cv2.COLOR_BGR2LAB), (3, 3), 0).astype(np.float32)
    far = cv2.morphologyEx((np.abs(lab - body._plain(lab)).sum(2) > 14).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    far[max(0, int(np.flatnonzero(g["mask"].any(1))[0]) - 2):] = 0                                        # 只看身體上面那一截
    n, tag, box, _ = cv2.connectedComponentsWithStats(cv2.morphologyEx(far, cv2.MORPH_CLOSE, disk(h * 0.004)), connectivity=8)
    big = max(range(1, n), key=lambda k: box[k, cv2.CC_STAT_AREA], default=0)
    if not big or box[big, cv2.CC_STAT_AREA] < h * h * 0.0005 or box[big, cv2.CC_STAT_WIDTH] < h * 0.05:
        return None
    ring, brow = got[0], got[3]
    x, y, wide = (int(v) for v in box[big, :3])
    rows = [np.flatnonzero(r) for r in who[:int(brow)] if r.any()]
    high, chin = int(np.flatnonzero(who.any(1))[0]), ring[:, 1].max()
    z = max(np.ptp(r) for r in rows) / (HEAD * g["one"])
    m, on = np.float32([[z, 0, ring[:, 0].mean() - (x + wide / 2) * z], [0, z, high - (chin - high) * 0.05 - y * z]]), (tag == big).astype(np.float32)
    lay = lambda p: cv2.warpAffine(p, m, tuple(size), flags=cv2.INTER_AREA if z < 1 else cv2.INTER_LINEAR)                                 # noqa: E731
    return lay(on), lay(suit.astype(np.float32) * on[..., None])


def solid(base, who, hip, ankle):
    """人的輪廓收乾淨：身上的破洞補起來（白襯衫、淺色的衣服常被當成背景），腳邊的影子拿掉。hip、ankle 是大腿根、腳踝在哪一列。"""
    who = who.astype(np.uint8)
    top = np.zeros_like(who)
    cv2.drawContours(top, cv2.findContours(who[:hip], cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], -1, 1, -1)
    who[:hip] = top[:hip]
    low, on = base[ankle:].astype(np.float32), who[ankle:] > 0
    if on.any() and (~on).any():
        ratio = low / np.maximum(np.median(low[~on], 0), 1)
        shade = (ratio.max(2) < 1) & (ratio.min(2) > 0.5) & (np.ptp(ratio, axis=2) < 0.08)                 # 比地板暗一點、顏色一樣的就是影子
        who[ankle:][cv2.morphologyEx(shade.astype(np.uint8), cv2.MORPH_OPEN, disk(2)) > 0] = 0
    return who > 0


def dummy(base, who, wear=None):
    """舊衣服塗掉：身體的外形、站法留著，衣服的顏色和長短看不出來。直接從原本那張開始畫，舊衣服的長短會留下來，長裙被畫成短裙。
    塗的是新衣服的顏色（wear，看 clothes），抹到看不出形狀。塗成灰的，全尺寸會透出來，黑上衣變成灰的、平平的一片。沒有衣服圖才塗灰的。"""
    h, w = base.shape[:2]
    if wear is None:
        r = max(1.0, h * 0.05)
        v = 118 + 62 * np.sqrt(np.clip(cv2.distanceTransform(who.astype(np.uint8), cv2.DIST_L2, 5) / r, 0, 1))
        paint = cv2.GaussianBlur(v, (0, 0), r * 0.12)[..., None]
    else:
        little = [cv2.resize(x, (w // 4, h // 4), interpolation=cv2.INTER_AREA) for x in (wear[1], wear[0].astype(np.float32))]
        colour, on = [sum(part * cv2.GaussianBlur(x, (0, 0), h / 4 * s) for s, part in ((0.018, 1.0), (0.09, 0.02))) for x in little]      # 衣服沒蓋到的地方拿最近的顏色補
        paint = cv2.resize(colour / np.maximum(on, 1e-6)[..., None], (w, h), interpolation=cv2.INTER_LINEAR)
    t = cv2.GaussianBlur(who.astype(np.float32), (0, 0), 1.2)[..., None]
    return base.astype(np.float32) * (1 - t) + paint * t


def hatless(base, who, got, at):
    """舊帽子拿掉：at 那一列以上換成旁邊的背景，再放一個額頭和一圈頭髮的顏色，當開始畫的底。照片上看得到帽子它就照畫，叫它拿掉也沒用。
    got 是 face 找到的臉。at 在眼皮上面，眉毛一起塗掉：那裡壓著帽簷的影子，留著它會畫成一條眼鏡框。眉毛它自己會補。"""
    ring, lips, tall, brow = got[:4]
    (h, w), out, more = base.shape[:2], base.astype(np.float32), max(0, at - brow)
    mid, wide = int(ring[:, 0].mean()), float(np.ptp(ring[:, 0]))
    gone, oval = cv2.dilate(who.astype(np.uint8), disk(h * 0.008)), np.zeros((h, w), np.uint8)
    for y in np.flatnonzero(gone[:at + int(tall * 0.1)].any(1)):                                          # 一列一列，左右兩邊外面的顏色接過去。at 以下只擦頭的兩邊，帽簷會垂下來
        x = np.flatnonzero(gone[y])
        a, b = max(1, x[0]), min(w - 1, x[-1] + 1)
        t = np.linspace(0, 1, b - a, dtype=np.float32)[:, None]
        put = np.flatnonzero((y < at) | (np.abs(np.arange(a, b) - mid) > wide * 0.56))
        out[y, a + put] = (out[y, max(0, a - 5):a].mean(0) * (1 - t) + out[y, b:b + 5].mean(0) * t)[put]
    cv2.fillPoly(oval, [np.round(ring).astype(np.int32)], 1)
    side = who & (oval == 0) & (base.max(2) < 90)                                                         # 帽子下面露出來的頭髮
    side[:at] = side[int(lips):] = False
    hair = np.median(base[side], 0) if side.sum() > 40 else np.float32([28, 26, 28])
    near = base[at:int(lips)][oval[at:int(lips)] > 0]
    skin = np.median(near[near.sum(1) >= np.percentile(near.sum(1), 55)], 0)                              # 臉上亮的那一半。兩道眉毛中間被帽簷的影子壓著，拿它當額頭會太暗

    def lay(color, across, up, down=0, soft=0.06):
        on = np.zeros((h, w), np.float32)
        cv2.ellipse(on, (mid, at), (int(wide * across), int(up)), 0, 180, 360, 1, -1)
        if down:
            cv2.ellipse(on, (mid, at), (int(wide * across), int(down)), 0, 0, 180, 1, -1)
        on = cv2.GaussianBlur(on, (0, 0), max(1.0, tall * soft))                                          # 抹開：邊邊太清楚，它會照著畫一塊平的額頭
        on[at:][oval[at:] > 0] = 0                                                                        # 臉那塊還是照片
        return out * (1 - on[..., None]) + color * on[..., None]
    out = lay(hair, 0.56, (ring[:, 1].max() - brow) * 0.7 + more, tall * 0.15)
    return lay(skin, 0.42, tall * 0.2 + more)


def bare_neck(base, got, to):
    """脖子上的舊領子、領結塗成皮膚的顏色，不然畫完脖子上會留一塊印子。to 是肩膀那一列。回傳 (皮膚的顏色, 哪裡要塗)。"""
    ring, lips, tall = got[:3]
    mid, wide, chin, on = ring[:, 0].mean(), np.ptp(ring[:, 0]), ring[:, 1].max(), np.zeros(base.shape[:2], np.float32)
    a, b = int(lips + (chin - lips) * 0.4), int(chin - tall * 0.04)
    skin = np.median(base[a:max(a + 1, b), int(mid - wide * 0.15):int(mid + wide * 0.15) + 1].reshape(-1, 3), 0) * 0.93      # 下巴的顏色，脖子暗一點
    on[int(chin):max(int(chin), to), int(mid - wide * 0.33):int(mid + wide * 0.33)] = 1
    return skin, cv2.GaussianBlur(on, (0, 0), max(1.0, tall * 0.05))[..., None]


def open_up(im, size, suit=None, models="", keep="head", bare=True, strip=""):
    """回傳 {base, room, mask, soft} 四張圖。base 是開始畫的那張，room 是他的照片；mask 是可以畫的地方；soft 是蓋回去的邊，往裡面淡。帽子要拿掉的多一張 ref，拿去換掉給模型看的那張照片。"""
    s = body.stand(im)
    if s is None:
        return None
    w, h = size
    k = h / im.shape[0]
    wide, left = widen(im, int(round(w / k)))
    base = cv2.resize(wide, (w, h), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
    who = cv2.warpAffine(s["mask"].astype(np.uint8) * 255, np.float32([[k, 0, left * k], [0, k, 0]]), (w, h), flags=cv2.INTER_LINEAR) > 127
    got = face(base, models) if keep != "pose" else None
    if keep == "face" and not got:
        return None
    off = strip == "all" and keep == "face"
    cut = 0 if keep != "face" else int(got[4] - got[2] * 0.02 if off else got[3])                         # 有帽子的，這一列以上放開：帽簷、頭飾會壓到額頭，從眉毛切；帽子拿掉的，從眼皮上面切
    if off:
        base = np.clip(hatless(base, who, got, cut), 0, 255).round().astype(np.uint8)
    line = lambda t: max(0, int((s["foot"] - s["one"] * t) * k))                                          # noqa: E731  身高的幾成在哪一列
    hold = np.zeros((h, w), np.uint8)                                                                     # 不能動的：臉，還有嘴巴那一列以上。下巴旁邊的領子要放開，不然舊領子會留一截
    if got:
        ring, top, tall = got[:3]
        cv2.fillPoly(hold, [np.round(ring).astype(np.int32)], 255)
        hold = cv2.dilate(hold, disk(tall * 0.03))
        if keep == "face":                                                                                # 從那裡到嘴巴整條不動，兩邊的耳朵、頭髮也是：放開的話它會另外畫一隻耳朵
            hold[:cut], hold[cut:int(top)] = 0, 255
    else:
        top, tall = line(CHIN), s["one"] * k * 0.11
    m, wear = who.copy(), None if suit is None else clothes(suit, s, k, left * k, size, bare)
    more = None if wear is None else wear[0].copy()
    hat = topper(suit, got, who, size) if keep == "face" and suit is not None and bare else None
    if keep == "head":
        hold[:int(top)] = 255
        m[:int(top)] = False
    if keep != "pose" and more is not None:
        more[:line(.84)] = False                                                                          # 衣服只看肩膀以下，圖上那個人的脖子和頭髮不算
    if more is not None:
        m |= more
    if hat:
        m |= hat[0] > 0.5
    m, free = m.astype(np.uint8), np.zeros((h, w), np.uint8)
    for r, v in sorted(GROW, reverse=True):
        free[cv2.dilate(m, disk(h * r)) > 0] = round(255 * v)
    free = np.minimum(free, 255 - cv2.GaussianBlur(hold, (0, 0), max(1.0, tall * 0.035)))
    free[free < 12] = 0
    on, r = (free > 0).astype(np.uint8) * 255, max(8, h * 0.007)                                          # 模型是 8 點一格在畫，交界那一格會混到，用原本的蓋掉
    soft = np.minimum(on, cv2.GaussianBlur(cv2.erode(on, disk(r)), (0, 0), max(0.6, r / 1.6)))
    first, out = base, {"room": base, "mask": cv2.merge([free] * 3), "soft": cv2.merge([soft] * 3)}
    if off:                                                                                               # 給模型看的只留眼睛以下：看得到塗上去的額頭，它就照畫一塊平的
        out["ref"] = base[cut:, max(0, round(left * k)):round((left + im.shape[1]) * k)]
    if strip:                                                                                             # 不能乾脆從一片空白開始：它自己想的頭會跟留著的臉錯開，帽子也常常不見
        old = solid(base, who.copy(), line(.45), line(.12))
        t = free.astype(np.float32)[..., None] / 255
        if got:
            skin, on = bare_neck(base, got, line(.815))
            first = first * (1 - on * t) + skin * on * t
        if keep != "pose":                                                                                # 下巴到肩膀慢慢塗上去，頭髮、脖子才沒有一條接縫
            old[:line(CHIN)] = False
            t = t * np.clip((np.arange(h) - line(CHIN)) / max(1, line(.815) - line(CHIN)), 0, 1)[:, None, None]
        if more is not None and bare:
            old[line(.5):line(.1)] |= more[line(.5):line(.1)]                                             # 裙子、褲子照新的那套那麼寬
        first = first * (1 - t) + dummy(first, old, wear) * t
    if hat:                                                                                               # 帽子的顏色先擺到頭上：不擺，全尺寸常常畫成沒戴
        on, colour = (cv2.GaussianBlur(x, (0, 0), h * 0.003) for x in hat)
        t = free.astype(np.float32)[..., None] / 255
        first = first * (1 - on[..., None] * t) + colour * t
    return {"base": np.clip(first, 0, 255).round().astype(np.uint8), **out}


def flat(new, base, soft, first=None):
    """把放開過的地方，背景的亮暗拉回原本的。只看畫之前、畫之後都是背景的地方差多少，抹開之後整塊一起補，人身上也補一樣多，才沒有邊。
    base 是他的照片，first 是開始畫的那張（舊衣服塗掉了的），兩張不一樣的地方就是舊衣服，不算背景。"""
    if new.shape != base.shape:
        return new
    h, t = new.shape[0], soft.astype(np.float32) / 255
    who = body.cut(base) | body.cut(new)
    if first is not None:
        who = who | (np.abs(first.astype(np.int16) - base).max(2) > 3)
    who = cv2.dilate(who.astype(np.uint8), disk(h * 0.008)) > 0
    d = base.astype(np.float32) - new
    ok = ((t > 0.98) & ~who & (np.abs(d).max(2) < 30)).astype(np.float32)
    if ok.sum() < h:
        return new
    blur = lambda x: cv2.GaussianBlur(x, (0, 0), h * 0.03)                                                  # noqa: E731
    near = blur(ok)
    a = np.clip(near / 0.05, 0, 1)[..., None]
    fix = blur(d * ok[..., None]) / np.maximum(near, 1e-4)[..., None] * a + np.median(d[ok > 0], 0) * (1 - a)
    return np.clip(new + fix * t[..., None], 0, 255).round().astype(np.uint8)


def main(job):
    load()
    if job["do"] == "level":
        base, soft, first = read(job["room"]), read(job["soft"])[..., 0], read(job["base"])
        for p in job["pics"]:
            write(p, flat(read(p), base, soft, first))
        return True
    if job["do"] == "wide":
        im, (w, h) = read(job["pic"]), job["size"]
        write(os.path.join(job["folder"], "dress_own.png"), widen(im, int(round(im.shape[0] * w / h)))[0])
        return "dress_own.png"
    got = open_up(read(job["pic"]), job["size"], read(job["suit"]) if job.get("suit") else None, job.get("models") or "", job.get("keep") or "head", job.get("bare", True), job.get("strip") or "")
    if not got:
        return None
    for k, im in got.items():
        write(os.path.join(job["folder"], "dress_%s.png" % k), im)
    return {**{k: "dress_%s.png" % k for k in got}, "share": round(float((got["mask"][..., 0] > 0).mean()), 3)}


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))                                        # 引擎附的 Python 不會自己找同資料夾的檔案
    sys.stdout.write(json.dumps(main(json.loads(sys.stdin.buffer.read().decode("utf-8"))), ensure_ascii=False))

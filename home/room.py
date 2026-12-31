"""首尾幀：只讓模型畫人站的那一塊，其他地方用空景原圖。
修圖模型會順手改背景：桌角變了、瓶子不見、人站到桌子前面。站位圖是網頁拿空景加灰模排的，兩張相減就知道人站在哪，不用再問模型。
只用 Pillow，跟縮圖同一套，不用另外開程式。"""
import math
import os

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

# 灰模外面多留幾圈給頭髮、寬褲管、腳下的影子：(多留畫面高的幾分之幾, 放開幾成)。愈外面愈晚放開。
# 只留緊緊一圈，褲管和鞋子會被切掉；一次全放開，桌上的紙筆又會被改。三圈是兩邊都顧到（實測過）
RINGS = ((0.026, 1.0), (0.04, 0.94), (0.055, 0.8))
LEAST, MOST = 0.004, 0.75        # 找到的地方小於這個是沒有人，大於這個是兩張圖根本對不上，都不要用
NEAR = 0.72                      # 人太小要放大來畫的時候，放到佔那一塊的幾成高（或幾成寬）


def load(path, size=None):
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    return ImageOps.fit(im, size, Image.LANCZOS) if size and im.size != tuple(size) else im


def fat(m, r):
    """往外長一圈。用糊的再切，角才是圓的；Pillow 的 MaxFilter 是方的，而且大一點就很慢。"""
    for _ in range(3):
        m = m.filter(ImageFilter.GaussianBlur(r / 4.6)).point(lambda v: 255 if v > 16 else 0)
    return m


def people(layout, plate):
    """灰模在哪：255 是人，0 是空景。plate 要跟 layout 一樣大。"""
    d = ImageChops.difference(layout, plate).split()
    m = ImageChops.lighter(ImageChops.lighter(d[0], d[1]), d[2]).point(lambda v: 255 if v > 16 else 0)
    m = m.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))                  # 存成 jpg 的雜點去掉
    return m.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MinFilter(9))               # 灰西裝剛好跟後面一樣灰的地方補起來


def share(m):
    return m.histogram()[255] / (m.size[0] * m.size[1])


def beside(head, suit):
    """一個人一張：左邊頭、右邊衣服，直接蓋回 head 那個檔。衣服圖差不多八、九百點高，放到 1200 小圖案才留得住；模型會把整張縮到一百萬畫素，頭就用剩下的寬，最少 400。"""
    a, b, high = load(head), load(suit), 1200
    b = b.resize((round(b.width * high / b.height), high), Image.LANCZOS)
    wide = max(400, round(1024 * 1024 / high) - b.width)
    a = ImageOps.contain(a, (wide, high), Image.LANCZOS)
    out = Image.new("RGB", (wide + b.width, high), b.getpixel((1, 1)))
    out.paste(a, ((wide - a.width) // 2, 0))
    out.paste(b, (wide, 0))
    out.save(head)


def match(layout, plate):
    """這兩張是同一個房間、同一個機位的話，回傳 (站位圖, 空景, 灰模在哪)。沒有人、或根本對不上，就回 None。"""
    big, bare = load(layout), load(plate)
    m = people(big, ImageOps.fit(bare, big.size, Image.LANCZOS))
    return (big, bare, m) if LEAST < share(m) < MOST else None


def rings(body, tall):
    """可以畫的地方：人身上全放開，往外一圈一圈收。"""
    out = Image.new("L", body.size, 0)
    for grow, free in sorted(RINGS, reverse=True):
        out.paste(round(255 * free), mask=fat(body, max(2, round(tall * grow))))
    return out


def near(body):
    """人太小，要放大哪一塊來畫：(左, 上, 寬, 高)。形狀跟整張一樣，人在中間，不超出畫面。body 是灰模在哪，跟出圖一樣大。"""
    (w, h), (a, b, c, d) = body.size, body.getbbox()
    k = min(1.0, max((d - b) / h, (c - a) / w) / NEAR)
    wide, tall = round(w * k), round(h * k)
    return round(min(max((a + c - wide) / 2, 0), w - wide)), round(min(max((b + d - tall) / 2, 0), h - tall)), wide, tall


# 骨架線：哪兩個關節連起來、什麼顏色。順序和顏色是骨架圖通用的那一套（OpenPose），模型學過的就是這種，不要自己換
LIMBS = ((1, 2), (1, 5), (2, 3), (3, 4), (5, 6), (6, 7), (1, 8), (8, 9), (9, 10), (1, 11), (11, 12), (12, 13), (1, 0), (0, 14), (14, 16), (0, 15), (15, 17))
TINT = ((255, 0, 0), (255, 85, 0), (255, 170, 0), (255, 255, 0), (170, 255, 0), (85, 255, 0), (0, 255, 0), (0, 255, 85), (0, 255, 170), (0, 255, 255),
        (0, 170, 255), (0, 85, 255), (0, 0, 255), (85, 0, 255), (170, 0, 255), (255, 0, 255), (255, 0, 170), (255, 0, 85))


def figure(im, people):
    """在 im 上面畫骨架線，一個人一副。people 是每個人的 18 個關節，im 上的 0 到 1，看不到的是 None（app/previz.js 的 lines）；遠的排前面，近的才會蓋在上面。"""
    k = 3
    (w, h), out = im.size, im.resize((im.width * k, im.height * k), Image.LANCZOS)
    r, d = max(2.0, h / 216) * k, ImageDraw.Draw(out)
    for bones in people:
        at = [q and (q[0] * w * k, q[1] * h * k) for q in bones]
        for (a, b), c in zip(LIMBS, TINT):
            if at[a] and at[b]:
                (x, y), (X, Y) = at[a], at[b]
                long, way = math.hypot(X - x, Y - y) / 2, math.atan2(Y - y, X - x)
                d.polygon([((x + X) / 2 + long * math.cos(t) * math.cos(way) - r * math.sin(t) * math.sin(way), (y + Y) / 2 + long * math.cos(t) * math.sin(way) + r * math.sin(t) * math.cos(way))
                           for t in (math.tau * n / 60 for n in range(60))], fill=tuple(round(v * 0.6) for v in c))
        for q, c in zip(at, TINT):
            if q:
                d.ellipse((q[0] - r, q[1] - r, q[0] + r, q[1] + r), fill=c)
    return out.resize(im.size, Image.LANCZOS)


def make(layout, plate, size, folder, draft=None, small=0, first=None, bones=None, front=()):
    """做好四張圖放進 folder，回傳檔名。不能用就回 None，照原來的方法整張畫。
    base 空景加灰模（從這張開始畫）  room 空景  mask 可以畫的地方  soft 蓋回去的邊，往裡面淡
    draft 是他挑好的構圖：從它開始畫，不從灰模。
    small 是人佔畫面多少以下要放大來畫：上面四張都換成人站的那一塊放大，另外多三樣：look 站位圖的同一塊（給模型看的也換成它）、near 那一塊在整張的哪裡、whole 整張空景（畫完縮小貼回去）。
    first 是要改成尾幀的那張首幀：放大的那一塊要連他原本站的地方一起框進來，多一張 first 是首幀的同一塊。
    bones 是每個人的關節在站位圖的哪裡，遠的排前面：給了，look 就不是灰色假人，是空的房間上畫骨架線。
    front 是擺在人前面的小東西（杯子、瓶子、桌腳）在站位圖的哪一塊：人身體的外圈會放開讓它畫頭髮和衣服，這幾塊不放，不然杯子會被多畫一個。"""
    got = match(layout, plate)
    if not got:
        return None
    big, bare, m = got
    hard = lambda im: im.point(lambda v: 255 if v > 127 else 0)      # noqa: E731
    body, more, at = hard(m.resize(size, Image.BILINEAR)), {}, lambda q: q      # at：站位圖上的一點，在要畫的那一塊的哪裡
    if share(body) < small and not draft:
        was = first and load(first, size)
        old = was and hard(people(was, ImageOps.fit(bare, size, Image.LANCZOS)))
        x, y, wide, tall = near(ImageChops.lighter(body, old) if old and share(old) < MOST else body)
        cut = lambda im, how=Image.LANCZOS: ImageOps.fit(im, (size[0] * 2, size[1] * 2), how).crop((x * 2, y * 2, (x + wide) * 2, (y + tall) * 2)).resize(size, how)      # noqa: E731
        more = {"near": [x, y, wide, tall], "look": cut(big), "whole": ImageOps.fit(bare, size, Image.LANCZOS), **({"first": cut(was)} if was else {})}
        big, bare, body, at = more["look"], cut(bare), hard(cut(m, Image.BILINEAR)), lambda q: ((q[0] * size[0] - x) / wide, (q[1] * size[1] - y) / tall)
    mask, room = rings(body, size[1]), ImageOps.fit(bare, size, Image.LANCZOS)
    if bones and not draft:
        more["look"] = figure(room, [[q and at(q) for q in b] for b in bones])
    area = mask.point(lambda v: 255 if v else 0)
    base = load(draft, size) if draft else Image.composite(big.resize(size, Image.LANCZOS), room, body.filter(ImageFilter.GaussianBlur(1.2)))
    r = max(1, round(size[1] * 0.006))
    soft = ImageChops.darker(area, ImageChops.invert(fat(ImageChops.invert(area), r)).filter(ImageFilter.GaussianBlur(r / 1.6)))
    if front:                                         # 人身上的那幾點還是人的：手擋在杯子前面，手要畫
        keep = Image.new("L", size, 0)
        for x0, y0, x1, y1 in front:
            (l, u), (r, d) = at((x0, y0)), at((x1, y1))
            ImageDraw.Draw(keep).rectangle((l * size[0] - 2, u * size[1] - 2, r * size[0] + 2, d * size[1] + 2), fill=255)
        keep = ImageChops.subtract(keep, body)
        mask, soft = ImageChops.subtract(mask, keep), ImageChops.subtract(soft, keep)
    os.makedirs(folder, exist_ok=True)
    out = {}
    for k, im in (("base", base), ("room", room), ("mask", mask), ("soft", soft), *((k, more[k]) for k in ("look", "whole", "first") if k in more)):
        out[k] = "room_%s.png" % k
        im.convert("RGB").save(os.path.join(folder, out[k]))
    return {**out, "share": round(share(area), 3), **({"near": more["near"]} if "near" in more else {})}

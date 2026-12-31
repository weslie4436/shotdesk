"""首尾幀：只讓模型畫人站的那一塊，其他地方用空景原圖。
修圖模型會順手改背景：桌角變了、瓶子不見、人站到桌子前面。站位圖是網頁拿空景加灰模排的，兩張相減就知道人站在哪，不用再問模型。
只用 Pillow，跟縮圖同一套，不用另外開程式。"""
import os

from PIL import Image, ImageChops, ImageFilter, ImageOps

# 灰模外面多留幾圈給頭髮、寬褲管、腳下的影子：(多留畫面高的幾分之幾, 放開幾成)。愈外面愈晚放開。
# 只留緊緊一圈，褲管和鞋子會被切掉；一次全放開，桌上的紙筆又會被改。三圈是兩邊都顧到（實測過）
RINGS = ((0.026, 1.0), (0.04, 0.94), (0.055, 0.8))
LEAST, MOST = 0.004, 0.75        # 找到的地方小於這個是沒有人，大於這個是兩張圖根本對不上，都不要用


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


def make(layout, plate, size, folder, draft=None):
    """做好四張圖放進 folder，回傳檔名。不能用就回 None，照原來的方法整張畫。
    base 空景加灰模（從這張開始畫）  room 空景  mask 可以畫的地方  soft 蓋回去的邊，往裡面淡
    draft 是他挑好的構圖：從它開始畫，不從灰模。"""
    got = match(layout, plate)
    if not got:
        return None
    big, bare, m = got
    body = m.resize(size, Image.BILINEAR).point(lambda v: 255 if v > 127 else 0)
    mask, room = rings(body, size[1]), ImageOps.fit(bare, size, Image.LANCZOS)
    area = mask.point(lambda v: 255 if v else 0)
    base = load(draft, size) if draft else Image.composite(big.resize(size, Image.LANCZOS), room, body.filter(ImageFilter.GaussianBlur(1.2)))
    r = max(1, round(size[1] * 0.006))
    soft = ImageChops.darker(area, ImageChops.invert(fat(ImageChops.invert(area), r)).filter(ImageFilter.GaussianBlur(r / 1.6)))
    os.makedirs(folder, exist_ok=True)
    out = {}
    for k, im in (("base", base), ("room", room), ("mask", mask), ("soft", soft)):
        out[k] = "room_%s.png" % k
        im.convert("RGB").save(os.path.join(folder, out[k]))
    return {**out, "share": round(share(area), 3)}

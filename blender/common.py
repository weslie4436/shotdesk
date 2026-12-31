"""攝影棚以外的場景共用的配方：尺寸表裡叫這個名字、或是這種家具，就這樣做。各場景自己的 DO 優先，沒有才來這裡找。
f(p, at, turn, 第幾個) 回傳做好的東西。p 是尺寸表裡那一筆，可以帶顏色、種類這些只有 Blender 看得懂的欄位。"""
import math
import random

import bpy
import numpy as np
from mathutils import Matrix, Vector

import clutter as cl
import desk
import furniture as fu
import kit
import officeware as ow
import rooms
import things
import traces
from kit import box, group, lathe, put, slab, surface
from rooms import place, stamp
from things import M

DO = {}


def common(*names):
    def w(f):
        for n in names:
            DO[n] = f
        return f
    return w


def fit(p, key="size"):
    return p[key]


# ---------- 掃具、清潔用品 ----------
@common("拖把")
def mops(p, at, turn, k):
    c = p.get("look", "站")
    return stamp(("拖把", c, p.get("seed", 1), p.get("wet")), lambda: things.mop(c, p.get("tall", 1.28), p.get("wet"), p.get("handle", "木柄"), p.get("seed", 1)), at, turn, tilt=p.get("lean", (0, 0)))


@common("掃把")
def brooms(p, at, turn, k):
    return stamp(("掃把", p.get("color"), p.get("loop")), lambda: things.broom(p.get("color", "#b5493c"), loop=p.get("loop", False)), at, turn, tilt=p.get("lean", (0, 0)))


@common("長柄畚箕")
def pans(p, at, turn, k):
    return stamp(("畚箕", p.get("color")), lambda: things.longpan(p.get("color", "#5b7f8f")), at, turn, tilt=p.get("lean", (0, 0)))


@common("水桶")
def buckets(p, at, turn, k):
    return stamp(("水桶", p.get("color"), p.get("water")), lambda: things.bucket(p.get("color", "#2f6f9c"), water=p.get("water", 0)), at, turn + 30)


@common("水瓢")
def ladles(p, at, turn, k):
    return stamp("水瓢", things.ladle, at, turn, tilt=p.get("lean", (0, 0)))


@common("通馬桶的")
def plungers(p, at, turn, k):
    return place("plunger", at, turn)


@common("馬桶刷")
def brushes(p, at, turn, k):
    return stamp("馬桶刷", things.toilet_brush, at, turn)


BOTTLE = {"漂白水": dict(name="bleach_bottle", scale=1.0), "清潔劑": dict(name="multi_cleaner_bottle", scale=1.05), "通水管的": dict(name="drain_cleaner", scale=1.15), "大罐清潔劑": dict(name="multi_cleaner_5_litre", scale=1.0), "大桶洗手乳": dict(name="plastic_bottle_gallon", scale=1.0)}


@common(*BOTTLE)
def bottles(p, at, turn, k):
    q = BOTTLE[p["name"]]
    return place(q["name"], at, turn, q["scale"], blank=True)


@common("橡膠手套")
def gloves(p, at, turn, k):
    return stamp("橡膠手套", things.rubber_gloves, at, turn)


@common("地上的水管")
def hose(p, at, turn, k):
    return stamp("水管捲", lambda: things.coil_hose("#3f7d63", 0.17, 5, tail=[(0.26, 0.1, 0.01), (0.36, 0.22, 0.02), (0.44, 0.27, 0.12), (0.46, 0.28, 0.4)]), at, turn)


@common("肥皂（網袋）")
def soap(p, at, turn, k):
    return stamp("肥皂網袋", things.soap_net, at, turn)


@common("黃金葛")
def plant(p, at, turn, k):
    return stamp(("黃金葛", p.get("jar", "瓶")), lambda: things.pothos(p.get("jar", "瓶"), 3), at, turn)


@common("備用衛生紙")
def rolls(p, at, turn, k):
    out = []
    for i, (dx, dy, dz) in enumerate(((0, 0, 0), (0.118, 0.012, 0), (0.055, 0.004, 0.096))):
        out += stamp(("衛生紙", i), lambda: things.roll(used=1.0 if i else 0.75, seed=i + 1, tail=i == 0), (at[0] + dy, at[1] + dx, at[2] + dz), 40 * i)
    return out


@common("小心地滑立牌（留白）")
def sign(p, at, turn, k):
    return place("WetFloorSign_01", at, turn, blank=True)


@common("掉在地上的衛生紙")
def dropped(p, at, turn, k):
    return stamp(("揉掉的衛生紙", k % 3), lambda: things.litter(1, 0.034, 31 + k % 3), (at[0], at[1], 0.001), turn + 77 * k)


@common("日光燈")
def lamps(p, at, turn, k):
    i = 0 if at[1] < 3 else 1
    return rooms.tube_lamp(at, turn, p.get("on", []), k=5300, power=30.0, dead=None if i == 0 else 1, warm=4300 if i == 0 else None)


@common("電燈開關")
def switches(p, at, turn, k):
    import hall
    return hall.switch(at, M("黃白塑膠"), "y")


@common("牆上的公告（留白）", "打掃表（留白）")
def notice(p, at, turn, k):
    return blankcard(p, at, turn)


def blankcard(p, at, turn=0, holder=True):
    """牆上貼的一張紙，字後製才貼：四個角膠帶，護貝膠膜有點反光"""
    (w, d, h) = p["size"]
    face = "x" if w < d else "y"
    wide = d if face == "x" else w
    m = surface("護貝紙", "#d6d4ca", "Paper001", 0.4, detail=0.25, rough=(0.16, 0.3), dirt=0.12, soft=0.004, smudge=("Fingerprints006", 0.4, 0.25))
    out = [slab(p["name"], at, (wide, min(w, d), h), m, 0.006, 0.001, face=face, turn=turn)]
    t = surface("透明膠帶", "#cdbf95", rough=(0.12, 0.25), dirt=0.2)
    n = -1 if (at[0] > 0 if face == "x" else at[1] > 3) else 1
    for sx in (-1, 1):
        for sz in (-1, 1):
            u, z = sx * (wide / 2 - 0.004), at[2] + sz * (h / 2 - 0.004)
            q = (at[0] + n * 0.0066, at[1] + u, z) if face == "x" else (at[0] + u, at[1] + n * 0.0066, z)
            s = (0.0008, 0.04, 0.016) if face == "x" else (0.04, 0.0008, 0.016)
            out.append(box("膠帶", q, s, t, r=0, tilt=(sx * sz * 42, 0) if face == "x" else (0, -sx * sz * 42)))
    return out


# ---------- 桌上的東西 ----------
@common("桌上的課本")
def books_on_desk(p, at, turn, k):
    q = lambda x, y: spot(at, turn, x, y, 0.7512)
    out = stamp(("桌上的書", k % 5), lambda: desk.books(2 + k % 3, 11 + k % 5), q(-0.1, 0.03), turn + (k * 7) % 11 - 5)
    c = ("#4a5a66", "#7a5148", "#6b6f52", "#2f3440")[k % 4]
    out += stamp(("鐵鉛筆盒", c, k % 2), lambda: traces.tinbox(c, 3 + k % 4, k % 2 == 0), q(0.13, 0.11), turn + 8 - (k * 13) % 30)
    return out


def spot(at, turn, x, y, z=0.0):
    """東西自己的座標換成房間的"""
    a = math.radians(turn)
    return (at[0] + x * math.cos(a) - y * math.sin(a), at[1] + x * math.sin(a) + y * math.cos(a), at[2] + z)


def top(name, x, y, r=0.3):
    """已經擺好的那一樣東西頂端多高，要在它上面再疊一樣的時候用"""
    bpy.context.view_layer.update()
    z = [(o.matrix_world @ Vector(c)).z for o in bpy.context.scene.objects if o.get("part") == name and not o.get("proto") and math.hypot(o.matrix_world.translation.x - x, o.matrix_world.translation.y - y) < r for c in o.bound_box]
    if not z:
        raise ValueError(f"({x}, {y}) 旁邊沒有「{name}」")
    return max(z)


@common("攤開的課本")
def open_books(p, at, turn, k):
    return stamp(("攤開的書", k % 4), lambda: desk.open_book(2 + k % 4), at, turn)


@common("桌上的考卷和筆")
def test_paper(p, at, turn, k):
    q = lambda x, y, z=0.0: spot(at, turn, x, y, 0.7512 + z)
    a, w, d = (k * 5) % 9 - 4, 0.257, 0.364
    out = stamp(("考卷", k % 4), lambda: [desk.page("考卷", w, d, desk.paper("寫過的考卷", "#d7d2c4", 3 + k % 4), k % 4 + 1, 0.008)], q(0, -0.05), turn + a)
    if k % 3 == 0:
        low = desk.drape(w, d, desk.lie(k % 4 + 1, 0.008))

        def under(x, y):                                         # 講義上這一點，底下的考卷有多高
            x, y, _ = spot((0.03, 0.02, 0), -13, x, y)
            return low(*spot((0, 0, 0), -a, x, y + 0.05)[:2])
        out += stamp(("講義", k), lambda: [desk.page("講義", 0.21, 0.297, desk.paper("筆記", "#cfcfc4", 5 + k % 2), k % 2 + 4, 0.01, 0.0012, under)], q(0.03, 0.02), turn - 13)
    c = ("#22262e", "#8a2a2a", "#2f4f86", "#c9b25a")[k % 4]
    out += stamp(("筆", c), lambda: [group("筆", desk.pen(c, 0.142, "鉛筆" if k % 4 == 3 else "原子筆"))], q(0.13, -0.05, 0.001), turn + 25 - (k * 17) % 60)
    c = ("#5a4a58", "#3f5a55", "#8a6a45", "#30343b")[k % 4]
    # 直著擺在考卷旁邊。壓在紙上的話，紙會從盒底穿進去
    out += stamp(("鐵鉛筆盒", c, k % 2), lambda: traces.tinbox(c, 5 + k % 4, k % 2 == 0), q(-0.206, 0.055), turn + 95 - (k * 11) % 13)
    if k % 2:
        out += stamp("橡皮擦", desk.eraser, q(0.16, 0.08), turn + 40 + k * 20)
    return out


@common("鐵鉛筆盒")
def pencilboxes(p, at, turn, k):
    c = ("#3a4f66", "#8a5560", "#55604a", "#8b8d8a", "#9a7f55")[k % 5]
    return stamp(("鐵鉛筆盒", c, k % 2), lambda: traces.tinbox(c, 7 + k % 5, k % 2 == 0), at, turn - 6)


@common("水壺")
def bottles_on_desk(p, at, turn, k):
    c = ("#6f8fa6", "#a9b0a8", "#7f6a86", "#8fa07a", "#c9a08a")[k % 5]
    if k % 5 == 1:
        return stamp(("保溫瓶", "#3b4a55"), lambda: desk.flask("#3b4a55", 0.235, 0.034), spot(at, turn, 0.245, 0.1, 0.7512), turn + 50 * k)
    return stamp(("水壺", c), lambda: desk.bottle(c), spot(at, turn, 0.245, 0.1, 0.7512), turn + 50 * k)


@common("保溫瓶")
def flasks(p, at, turn, k):
    c = p.get("color", "#4b5f58")
    return stamp(("保溫瓶", c), lambda: desk.flask(c), at, turn + 30)


@common("手搖杯")
def bobas(p, at, turn, k):
    t, l = (("#8a5a34", 0.62), ("#b98a5a", 0.35), ("#7a3f22", 0.8), ("#9fae8a", 0.12))[(p.get("seed") or k) % 4]
    return stamp(("手搖杯", t, l), lambda: desk.boba(t, l, (p.get("seed") or k) + 1), at, turn + k * 70)


@common("寶特瓶")
def pets(p, at, turn, k):
    c = ("#6f96a8", "#7f9a6a", "#b08a5a")[k % 3]
    return stamp(("寶特瓶", c), lambda: desk.pet((0.5, 0.28, 0.72)[k % 3], label=c), at, turn)


@common("面紙盒")
def tissues(p, at, turn, k):
    c, bx = p.get("color", "#8fa7a0"), p.get("name") != "面紙包"
    return stamp(("面紙", c, bx), lambda: desk.tissue(c, bx), at, turn)


@common("一疊作業本")
def workbooks(p, at, turn, k):
    s = p.get("seed", k + int(abs(at[0]) * 10) % 5)
    return stamp(("作業本", s), lambda: desk.notebooks(p.get("n", 24), s), at, turn)


def tabletop(p):
    """這幾樣在尺寸表裡的高度是「比桌面高多少」：矮櫃 80 公分高，寫的是 0.06。寫得比膝蓋高的，才是離地多高"""
    return 0.7405 if len(p["at"]) < 3 or p["at"][2] < 0.3 else 0.0


@common("一疊紙")
def papers(p, at, turn, k):
    s = p.get("seed", (k + int(abs(at[0] * 7 + at[1] * 3) * 10)) % 6)
    lo = tabletop(p)
    return stamp(("一疊紙", s), lambda: desk.pile(30 + s * 14, mats=[desk.paper(("表格", "課本", None)[s % 3], "#d5d1c5", s + 1), desk.paper(), desk.paper("橫線", "#cdd0c8", s + 2)], seed=s), (at[0], at[1], at[2] + lo), turn)


@common("一排檔案夾")
def bindersrow(p, at, turn, k):
    s = p.get("seed", (k + int(abs(at[0] * 5 + at[1]) * 10)) % 6)
    lo = tabletop(p)
    return stamp(("檔案夾", s), lambda: desk.binders(4, s + 1), (at[0], at[1], at[2] + lo), turn)


@common("電腦螢幕和鍵盤")
def computers(p, at, turn, k):
    on = p.get("screen", {"L1": 0.6, "L2": 0.4, "L3": 0.4} if k % 3 else {"L1": 0.6, "L2": 0.0, "L3": 0.4})
    if isinstance(on, dict) and not any(on.values()):
        on = None
    lo = tabletop(p)
    return stamp(("電腦", str(on), k % 3), lambda: desk.computer(on, k % 3), (at[0], at[1], at[2] + lo), turn)


def screen_notes(S, picks, top=0.7405):
    """便利貼貼在螢幕下緣，垂下來。picks 一筆是（大概在哪 x、y，第幾種），自己找最近的那台螢幕；top 是那張桌子多高。
    以前直接擺在桌面的高度，每一張都直直插進桌子裡"""
    L, out = [], []
    for p in S["parts"]:
        if (p.get("kind") or p["name"]) == "電腦螢幕和鍵盤":
            for k, at, turn in rooms.each(p):
                a = turn + random.Random(k % 3).uniform(-3, 3)       # 跟 desk.computer 裡螢幕歪的一樣多
                L.append((spot((at[0], at[1], top), turn, 0, 0.17), a))
    for x, y, s in picks:
        c, a = min(L, key=lambda q: math.hypot(q[0][0] - x, q[0][1] - y))
        r = math.radians(a)
        u = max(-0.13, min(0.13, (x - c[0]) * math.cos(r) + (y - c[1]) * math.sin(r)))
        out += stamp(("便條紙", s), lambda: desk.sticky(3, s), spot(c, a, u, -0.0068, 0.1215), a)
    return out


@common("桌上電話")
def phones(p, at, turn, k):
    lo = tabletop(p)
    return stamp(("桌上電話", p.get("color")), lambda: desk.deskphone(p.get("color", "深灰塑膠")), (at[0], at[1], at[2] + lo), turn)


@common("紙杯")
def papercups(p, at, turn, k):
    return stamp(("紙杯", k % 3), lambda: desk.papercup((0.55, 0.2, 0)[k % 3], k), at, turn)


# ---------- 書包、外套、雨傘 ----------
@common("掛在桌邊的書包")
def satchels(p, at, turn, k):
    return stamp(("書包", k % 3), lambda: fu.satchel(("#33443b", "#2c3b48", "#33443b")[k % 3], k % 3 + 1, (1.0, 1.15, 0.8)[k % 3]), at, turn)


@common("掛在椅背的後背包")
def backpacks(p, at, turn, k):
    c, a = (("#26282c", "#26282c"), ("#34465c", "#2b3a4d"), ("#5c4a42", "#4a3b35"), ("#59614f", "#3f453a"), ("#6a6d72", "#33363a"))[k % 5]
    x, y, z = spot(at, turn, 0.006 * (k % 5 - 2), -0.237, 0.37)
    return stamp(("後背包", c), lambda: fu.backpack(c, a, k % 5 + 1), (x, y, z), turn, tilt=(4, (k * 7) % 9 - 4))


# ---------- 用過的痕跡、硬的雜物（不用布的，見 traces.py） ----------
def onwall(p, at):
    """貼在牆上、玻璃上的扁東西：(多寬, 多高, 轉幾度)。照尺寸看是哪個方向的牆，一律朝房間裡面"""
    w, d, h = p["size"]
    return (d, h, 90 if at[0] < 0 else -90) if w < d else (w, h, 0 if at[1] > 3 else 180)


@common("擋太陽的紙")
def sunpapers(p, at, turn, k):
    w, h, t = onwall(p, at)
    c, n, s = p.get("color", "#c9b98f"), p.get("sheets", 1), p.get("seed", 1)
    return stamp(("擋太陽的紙", c, w, h, n, s), lambda: traces.sunpaper(w, h, c, s, n), at, t)


@common("撕掉海報的印子")
def ghosts(p, at, turn, k):
    w, h, t = onwall(p, at)
    s = p.get("seed", 1)
    return stamp(("海報印子", w, h, s, p.get("color")), lambda: traces.ghost(w, h, s, p.get("color", "#dcd7c8"), s % 3 == 0), at, t)


@common("裱框的獎狀（留白）")
def awards(p, at, turn, k):
    w, h, t = onwall(p, at)
    c = p.get("color", "#6f5a34")
    return stamp(("獎狀", w, h, c), lambda: traces.award(w, h, len(c) + int(w * 100), c), at, t, tilt=(0, ((int(at[1] * 50) * 7) % 5 - 2) * 0.35))


@common("手機架（留白）")
def phoneracks(p, at, turn, k):
    return stamp("手機架", traces.phonerack, at, turn)


@common("安全帽")
def helmets(p, at, turn, k):
    c, b = p.get("color", "#bfbab0"), p.get("band", "#4a4f55")
    return stamp(("安全帽", c, b), lambda: traces.helmet(c, b), at, turn)


@common("籃球")
def basketballs(p, at, turn, k):
    return stamp(("籃球", k % 2), lambda: traces.basketball(seed=k + 1), at, turn)


@common("鐵便當盒")
def bentos(p, at, turn, k):
    return stamp("鐵便當盒", traces.bento, at, turn + (k * 23) % 31 - 15)


@common("紙袋")
def paperbags(p, at, turn, k):
    c, s = p.get("color", "#a98f6a"), p.get("bag", (0.26, 0.105, 0.33))
    return stamp(("紙袋", c, tuple(s)), lambda: traces.paperbag(c, *s, seed=len(c) + int(s[2] * 100)), at, turn)


@common("推桿和高爾夫球")
def putters(p, at, turn, k):
    return stamp("推桿", traces.putter, at, turn)


@common("椅子上疊的書")
def chairbooks(p, at, turn, k):
    """有人把書整疊放在椅子上：座位沒人坐，書先佔著"""
    return stamp(("椅子上的書", k % 4), lambda: desk.books(5 + k % 3, 41 + k % 4, loose=1.5), spot(at, turn, 0.01, 0.0, 0.447), turn + (k * 13) % 25 - 12)


@common("靠牆的雨傘")
def leaning_umbrella(p, at, turn, k):
    c = p.get("color", "#8d999b")
    return stamp(("靠牆的傘", c), lambda: fu.umbrella(c, 0.86, k + 1), at, turn, tilt=p.get("lean", (6, 3)))


@common("雨傘桶")
def stand(p, at, turn, k):
    return stamp("雨傘桶", fu.umbrella_stand, at, turn)


# ---------- 家具、設備 ----------
@common("學生置物櫃")
def lockerrow(p, at, turn, k):
    return stamp(("置物櫃", k), lambda: fu.lockers(k + 1, colors=("#8ba098", "#8ba098", "#9aa79a")), at, turn)


@common("掃具櫃")
def closet(p, at, turn, k):
    return stamp("掃具櫃", fu.broomcloset, at, turn)


@common("鐵櫃")
def steel(p, at, turn, k):
    return stamp(("鐵櫃", k % 3), lambda: fu.cabinet(0.9, 0.42, 1.8, "#8f9490", (0.9, 0.88), {1: 7} if k % 3 == 1 else None, name="鐵櫃"), at, turn)


@common("矮櫃")
def lowcab(p, at, turn, k):
    return stamp(("矮櫃", k % 2), lambda: fu.cabinet(0.9, 0.42, 0.8, "#9a9a90", (1,), {0: 5} if k % 2 else None, name="矮櫃"), at, turn)


@common("垃圾桶")
def bins(p, at, turn, k):
    c = p.get("color", "#4b5a52")
    return stamp(("垃圾桶", c), lambda: things.bin_(c, 0.36, 0.58, "垃圾袋", 0.9, 5 + len(c) + int(c[1:3], 16) % 7), at, turn)


@common("循環扇")
def fans(p, at, turn, k):
    return stamp("循環扇", fu.orbitfan, at, turn + 95 * k)


@common("分離式冷氣")
def aircons(p, at, turn, k):
    return stamp(("冷氣", p.get("pipe", 0.0)), lambda: fu.aircon(pipe=p.get("pipe", 0.0)), at, turn)


@common("小盆栽")
def smallplants(p, at, turn, k):
    n = (k + int(abs(at[1]) * 10)) % 3
    if n == 0:
        return place("potted_plant_04", at, turn + 40, 0.75)
    v = int(at[2] > 0.8)                                        # 擺在窗台、矮牆、櫃檯上的才有一條垂下來；桌上的垂下來會穿過桌面
    return stamp(("小盆黃金葛", n, v), lambda: things.pothos(("白塑膠", "素燒盆")[n - 1], 4 + n, 9, v, 0.06), at, turn, 0.8)


@common("盆栽")
def pots(p, at, turn, k):
    return place(("potted_plant_02", "shrub_04", "potted_plant_01")[k % 3], at, turn + 100 * k, (0.78, 0.8, 0.55)[k % 3]) if k % 3 != 1 else stamp("鐵樹盆", lambda: things.pothos("綠塑膠", 9, 16, 2, 0.12), at, turn, 1.8)


@common("滅火器")
def extinguishers(p, at, turn, k):
    return stamp("滅火器", fu.extinguisher, at, turn)


@common("收納籃")
def baskets(p, at, turn, k):
    return stamp(("收納籃", p.get("color")), lambda: fu.basket(color=p.get("color", "#8fa0a8")), at, turn)


@common("獎盃")
def trophies(p, at, turn, k):
    t = p.get("tall", 1.0)
    return stamp(("獎盃", t), lambda: fu.trophy(t), at, turn + 180 if p.get("back") else turn)


@common("澆花器")
def cans(p, at, turn, k):
    return stamp("澆花器", fu.watercan, at, turn)


@common("無線麥克風")
def mics(p, at, turn, k):
    return stamp("無線麥克風", fu.microphone, at, turn)


# ---------- 辦公家具 ----------
def up(p, z=0.7405):
    """尺寸表沒寫高度的桌上東西，直接放在桌面上"""
    return 0.0 if len(p["at"]) > 2 and p["at"][2] else z


def kind_of(c, n):
    """用顏色決定是哪一款，同一個顏色每次都一樣"""
    return (int(c[1:3], 16) + int(c[3:5], 16) * 3 + int(c[5:7], 16)) % n


@common("辦公桌")
def officedesks(p, at, turn, k):
    a, b = p.get("top", "#b7b0a0"), p.get("color", "#9a9c98")
    return stamp(("辦公桌", a, b), lambda: ow.officedesk(a, b), at, turn)


@common("桌上隔板")
def deskscreens(p, at, turn, k):
    c = p.get("color", "#7d8a8c")
    N = [((-0.38, 0.98, 0.12, 0.17, -1), (0.12, 1.0, 0.076, 0.076, -1), (0.21, 0.97, 0.076, 0.076, -1), (0.3, 0.98, 0.148, 0.21, 1)), ((-0.2, 0.97, 0.21, 0.148, 1), (0.36, 1.0, 0.1, 0.14, -1), (-0.42, 0.99, 0.076, 0.076, 1)), ((0.05, 0.98, 0.18, 0.12, -1), (-0.3, 0.96, 0.12, 0.17, 1), (-0.13, 1.02, 0.076, 0.076, 1), (0.4, 0.99, 0.076, 0.076, -1))][k % 3]
    return stamp(("隔板", c, k % 3), lambda: ow.deskscreen(1.2, 0.4, c, 0.74, notes=N, seed=k % 3 + 1), at, turn)


@common("辦公屏風")
def floorscreens(p, at, turn, k):
    c = p.get("color", "#7f8780")
    N = [((-0.42, 0.98, 0.148, 0.21, -1), (0.3, 1.0, 0.076, 0.076, -1), (0.2, 0.96, 0.12, 0.17, 1)), ((0.1, 0.97, 0.21, 0.148, 1), (-0.36, 1.0, 0.076, 0.076, 1), (0.44, 0.98, 0.1, 0.15, -1)), ()][k % 3]
    return stamp(("屏風", c, k % 3), lambda: ow.deskscreen(1.3, 1.18, c, 0.02, False, 0.022, 0.045, N, "辦公屏風", k % 3 + 4), at, turn)


@common("主管桌")
def bossdesks(p, at, turn, k):
    c = p.get("color", "#5a3d28")
    return stamp(("主管桌", c), lambda: ow.bossdesk(c), at, turn)


@common("辦公椅")
def officechairs(p, at, turn, k):
    c = p.get("color", "#39424c")
    if p.get("look") == "網":
        return stamp(("網椅", c), lambda: ow.meshchair(True, c), at, turn)
    return stamp(("皮椅", c), lambda: ow.taskchair(c), at, turn)


@common("會議椅")
def stackchairs(p, at, turn, k):
    c = p.get("color", "#4a5258")
    return stamp(("會議椅", c), lambda: ow.stackchair(c), at, turn)


@common("主管椅")
def bosschairs(p, at, turn, k):
    return stamp("主管椅", ow.bosschair, at, turn)


@common("三人沙發")
def sofas(p, at, turn, k):
    c = p.get("color", "#33291f")
    return stamp(("沙發", c), lambda: ow.sofa(mat=ow.leather(c)), at, turn)


@common("茶几")
def teatables(p, at, turn, k):
    return stamp("茶几", ow.teatable, at, turn)


@common("影印機")
def copiers(p, at, turn, k):
    return stamp("影印機", ow.copier, at, turn)


@common("飲水機")
def dispensers(p, at, turn, k):
    return stamp("飲水機", lambda: ow.dispenser(["L1", "L2", "L3"]), at, turn)


@common("平板燈")
def panels(p, at, turn, k):
    return rooms.panel_lamp(at, 0.6, 0.6, p.get("on", []), k=p.get("k", 4800), power=p.get("power", 24.0))


@common("逃生燈")
def exits(p, at, turn, k):
    """逃生燈箱：整塊透綠光，圖案後製貼"""
    g = rooms.lit("逃生燈面", (0.32, 1.0, 0.5), {"L1": 0.55, "L2": 0.8, "L3": 1.1}, lambda N, v: N.ramp(N.noise(N.add("ShaderNodeNewGeometry").outputs["Position"], 5.0, 2), 0.3, 0.7, 0.85, 1.05))
    wh = rooms.lit("逃生燈白", (0.86, 1.0, 0.9), {"L1": 1.3, "L2": 1.8, "L3": 2.4})

    def line(a, b, w):
        """圖案上的一筆：兩頭圓的粗線"""
        (x0, z0), (x1, z1) = a, b
        q = math.atan2(z1 - z0, x1 - x0)
        r = [(x1 + w / 2 * math.cos(q + t), z1 + w / 2 * math.sin(q + t)) for t in np.linspace(-math.pi / 2, math.pi / 2, 7)] + [(x0 + w / 2 * math.cos(q + t), z0 + w / 2 * math.sin(q + t)) for t in np.linspace(math.pi / 2, math.pi * 1.5, 7)]
        return kit.new("逃生燈圖案", [(x, -0.0209, z) for x, z in r], [tuple(range(len(r)))], wh)

    def f():
        o = [slab("逃生燈", (0, 0.004, 0), (0.42, 0.046, 0.17), M("白塑膠"), 0.008, 0.003, face="y"), box("逃生燈面", (0, -0.0195, 0), (0.396, 0.002, 0.146), g, r=0)]
        s, x = 1.15, 0.07                                        # 跑步的小人：頭、身體、手腳
        o += [line((x + a * s, b * s), (x + c * s, d * s), w * s) for a, b, c, d, w in ((0.012, 0.043, 0.0121, 0.043, 0.02), (0.002, 0.022, -0.009, -0.004, 0.017), (0.003, 0.024, 0.02, 0.012, 0.007), (0.02, 0.012, 0.033, 0.02, 0.007), (0.0, 0.024, -0.02, 0.02, 0.007), (-0.02, 0.02, -0.027, 0.004, 0.007), (-0.007, -0.006, 0.013, -0.016, 0.009), (0.013, -0.016, 0.009, -0.043, 0.009), (-0.01, -0.006, -0.018, -0.027, 0.009), (-0.018, -0.027, -0.042, -0.031, 0.009))]
        o += [line((-0.13, 0), (-0.045, 0), 0.013), line((-0.13, 0), (-0.1, 0.03), 0.013), line((-0.13, 0), (-0.1, -0.03), 0.013)]
        return [group("逃生燈", o)]
    return stamp("逃生燈", f, at, turn)


@common("百葉窗")
def venetian(p, at, turn, k):
    d = p.get("drop", 0.55)
    return stamp(("百葉", d), lambda: ow.blinds(1.0, d), at, turn)


@common("大盆栽")
def bigplants(p, at, turn, k):
    """馬拉巴栗（發財樹）種在大盆裡"""
    import math as m
    kind = p.get("tree", "c")
    out = place("pachira_aquatica_01", (at[0], at[1], 0.26), turn + 50 + 80 * k, 1.12 if kind == "c" else 0.86, part=("_bark_" + kind, "_leaves_" + kind))
    # 這棵樹的原點不在樹幹的腳上，差了快 18 公分。不挪的話樹幹會從盆子外面長出來
    bpy.context.view_layer.update()
    foot = [o.matrix_world @ v.co for o in out for v in o.data.vertices]
    low = min(q.z for q in foot) + 0.05
    foot = [q for q in foot if q.z < low]
    move = Matrix.Translation((at[0] - sum(q.x for q in foot) / len(foot), at[1] - sum(q.y for q in foot) / len(foot), 0))
    for o in out:
        o.matrix_world = move @ o.matrix_world
    c = p.get("color", "#8b8478")

    def pot():
        r, h = 0.165, 0.31
        q = [lathe("大花盆", [(0, 0.012), (0.118, 0.012), (0.122, 0.016), (0.158, h - 0.03), (r + 0.006, h - 0.026), (r + 0.006, h), (r - 0.006, h), (0.12, 0.03), (0, 0.03)], (0, 0, 0), surface("大花盆 " + c, c, rough=(0.3, 0.5), dirt=0.35, coat=0.15, low=0.3), 56), lathe("盆底盤", [(0, 0), (0.165, 0), (0.185, 0.022), (0.18, 0.022), (0.162, 0.006), (0, 0.006)], (0, 0, 0), surface("盆底盤", "#4d4a44", rough=(0.4, 0.6), dirt=0.4), 48), lathe("土", [(r - 0.01, h - 0.035), (0.08, h - 0.022), (0, h - 0.026)], (0, 0, 0), surface("土", "#33281d", rough=(0.9, 1.0), dirt=0.4, grain=4.0), 36)]
        return [group("大花盆", q)]
    return out + stamp(("大花盆", c), pot, (at[0], at[1], 0), turn)


# ---------- 辦公室裡的雜物 ----------
@common("馬克杯")
def mugs(p, at, turn, k):
    c = p.get("color", "#d6d2c7")
    return stamp(("馬克杯", c), lambda: desk.mug(c, level=(0.55, 0.3, 0.1)[kind_of(c, 3)], seed=kind_of(c, 7), spoon=kind_of(c, 5) == 1), at, turn)


@common("計算機")
def calcs(p, at, turn, k):
    return stamp("計算機", desk.calculator, at, turn)


@common("筆筒")
def penpots(p, at, turn, k):
    s = (k + int(abs(at[0] * 3 + at[1]) * 10)) % 3
    return stamp(("筆筒", s), lambda: desk.pens(("#2f3134", "#7d8f94", "#8a6a4c")[s], (6, 9, 7)[s], s + 1), at, turn + 40 * s)


@common("桌曆（留白）")
def calendars(p, at, turn, k):
    return stamp("桌曆", desk.calendar, at, turn)


@common("零食袋")
def snacks(p, at, turn, k):
    c = p.get("color", "#a3472f")
    return stamp(("零食", c), lambda: desk.snack(c, seed=kind_of(c, 5)), at, turn)


@common("便當盒")
def lunches(p, at, turn, k):
    return stamp("便當盒", desk.lunchbox, at, turn)


@common("電腦主機")
def towers(p, at, turn, k):
    return stamp("主機", desk.tower, at, turn)


@common("桌扇")
def smallfans(p, at, turn, k):
    return stamp("桌扇", ow.deskfan, at, turn)


@common("立扇")
def standfans(p, at, turn, k):
    return stamp("立扇", ow.standfan, at, turn)


@common("壁扇")
def wallfans(p, at, turn, k):
    return stamp(("壁扇", p.get("swing", 16)), lambda: ow.wallfan(swing=p.get("swing", 16)), at, turn)


@common("延長線")
def strips(p, at, turn, k):
    def f():
        s = desk.sock_strip()
        return [group("延長線", (s if isinstance(s, list) else [s]) + [kit.cable("延長線", [(0.18, 0, 0.012), (0.42, 0.1, 0.004), (0.36, 0.42, 0.004), (0.6, 0.62, 0.004)], 0.0036, M("白線"), 0.0045, 0.05, 6, 4), kit.cable("延長線", [(-0.1, 0.02, 0.03), (-0.16, 0.2, 0.004), (-0.02, 0.4, 0.004)], 0.0028, M("黑線"), 0.0035, 0.05, 5, 7)])]
    return stamp("延長線", f, at, turn)


@common("老花眼鏡")
def glasses(p, at, turn, k):
    out = place("round_spectacles", (at[0], at[1], at[2] + 0.0232), turn)       # 這副的原點在正中間，不墊高會陷進桌面一半
    for o in out:
        for i, m in enumerate(o.data.materials):
            if m and "glass" in m.name:                          # 原本的鏡片會把光折走，底下的紙照不到光，老花眼鏡變成墨鏡
                o.data.materials[i] = rooms.glass("老花眼鏡的鏡片", 0.015, (0.97, 0.985, 0.98))
    return out


@common("大聲公")
def horns(p, at, turn, k):
    return place("Megaphone_01", at, turn, blank=True)


@common("茶具")
def teasets(p, at, turn, k):
    def tray():
        w = surface("茶盤", "#5b4029", "oak_veneer_01", 0.5, keep=0.25, rough=(0.3, 0.5), dirt=0.25, smudge=("SurfaceImperfections016", 0.3, 0.4))
        return [group("茶盤", [slab("茶盤", (0, 0, 0.007), (0.4, 0.27, 0.014), w, 0.02, 0.003)] + [box("茶盤", (0, s * 0.128, 0.018), (0.36, 0.012, 0.016), w, r=0.003) for s in (-1, 1)] + [box("茶盤", (s * 0.193, 0, 0.018), (0.012, 0.23, 0.016), w, r=0.003) for s in (-1, 1)])]
    out = stamp("茶盤", tray, at, turn)
    for n, x, y, z, t in (("_teapot_01", -0.085, 0.01, 0.0145, 60), ("_cup_small_01", 0.075, 0.055, 0.0145, 20), ("_cup_small_02", 0.12, -0.06, 0.0145, -70)):
        out += place("tea_set_01", spot(at, turn, x, y, z), turn + t, 0.8, part=n)
    return out


@common("地上的紙箱")
def floorboxes(p, at, turn, k):
    s = (k + int(abs(at[0] * 3 + at[1] * 7) * 10)) % 4
    if p.get("name") == "資源回收紙箱":                           # 敞開的，丟了一堆紙
        out = place("cardboard_box_01", at, turn, 1.0, blank=True)
        return out + stamp("回收的紙", lambda: desk.pile(120, mats=[desk.paper("表格", "#d2cec1", 2), desk.paper(), desk.paper("課本", "#c9c8bd", 3)], seed=8, loose=5.0), (at[0], at[1], 0.03), turn + 12)
    g = ((0.46, 0.38, 0.36), (0.44, 0.36, 0.32))
    out = stamp(("紙箱", g[0], s), lambda: ow.carton(*g[0], seed=s + 1), at, turn)
    return out + stamp(("紙箱", g[1], s), lambda: ow.carton(*g[1], seed=s + 7), spot(at, turn, 0.02, -0.01, 0.366), turn + (s * 7) % 9 - 4)


@common("鐵櫃上的紙箱", "桌子旁的紙箱", "影印紙箱", "送來的包裹", "櫃檯上的包裹")
def sizedbox(p, at, turn, k):
    (w, d, h), s = p["size"], (k + int(abs(at[0] * 3 + at[1] * 7) * 10)) % 5
    return stamp(("紙箱", tuple(p["size"]), s), lambda: ow.carton(w, d, h, seed=s + 1), (at[0], at[1], at[2] - h / 2), turn)


def simple(name, make, key=None):
    """沒有花樣的東西：照名字放一件"""
    @common(name)
    def f(p, at, turn, k):
        c = p.get("color")
        return stamp((name, c, key(k) if key else 0), (lambda: make(c)) if c else make, at, turn)
    return f


for _n, _f in (("拖鞋", cl.slippers), ("耳機", cl.headset), ("名片座", cl.cardholder), ("報紙", cl.newspaper), ("熱水壺", cl.kettle), ("碗盤架", cl.dishrack), ("微波爐", cl.microwave), ("小冰箱", cl.fridge), ("碎紙機", cl.shredder), ("吸塵器", cl.vacuum), ("礦泉水箱", cl.watercase), ("禮盒", cl.giftbox), ("交通錐", cl.cone), ("急救箱", cl.firstaid), ("酒精噴瓶", cl.spray), ("糖果盤", cl.candydish), ("小蜜蜂", cl.voiceamp), ("血壓計", cl.bpmachine)):
    simple(_n, _f)


@common("手機充電")
def phonesoncharge(p, at, turn, k):
    c = p.get("cable", True)                                    # 桌上太擠、線沒地方拉的時候寫 "cable": false，就只是一支放著的手機
    return stamp(("手機充電", c), lambda: cl.phone_flat(c), at, turn)


@common("公仔")
def figures(p, at, turn, k):
    s = p.get("seed", k)
    return stamp(("公仔", s), lambda: cl.figure(s), at, turn)


@common("衣帽架")
def coatracks(p, at, turn, k):
    s = int(abs(at[0] * 3 + at[1])) % 3
    return stamp(("衣帽架", s), lambda: cl.coatrack(seed=s), at, turn)


def wallturn(p, at):
    """貼在牆上的東西要朝哪邊：看它薄的是哪個方向、在房間的哪一側"""
    w, d, _ = p["size"]
    if w < d:
        return -90 if p.get("face", "-x" if at[0] > 0 else "+x") == "-x" else 90
    return 180 if p.get("face", "+y" if at[1] < 3 else "-y") == "+y" else 0


@common("牆上的通知（留白）", "課表（留白）")
def wallpapers(p, at, turn, k):
    w, d, h = p["size"]
    s = int(abs(at[2] * 100 + at[1] * 10)) % 6
    return [put(o, at, wallturn(p, at), (0, s % 3 - 1)) for o in fu.pinned(max(w, d), h, "表格" if "課表" in p["name"] else ("橫線", "課本")[s % 2], s, ("#d5d1c4", "#d3cdb4", "#ccd2cf")[s % 3], pins=False, tape=True)]


@common("月行事曆白板（留白）", "白板（留白）")
def whiteboards(p, at, turn, k):
    w, d, h = p["size"]
    n = 5 if "行事曆" in p["name"] else 0
    return [put(o, at, wallturn(p, at)) for o in ow.whiteboard(max(w, d), h, seed=2 + n, lines=n)]


@common("鐵架")
def racks(p, at, turn, k):
    return stamp("鐵架", ow.rack, at, turn)


@common("架上的紙箱")
def rackboxes(p, at, turn, k):
    """每個架子放的箱子不一樣：大小、開口、有的塞文件盒"""
    L = {0.175: ((-0.2, 0, 0.42, 0.34, 0.3), (0.22, 0.02, 0.36, 0.32, 0.24)), 0.735: ((-0.22, 0, 0.38, 0.32, 0.27), (0.2, -0.01, 0.4, 0.34, 0.33)), 1.295: ((-0.12, 0.01, 0.44, 0.34, 0.27), (0.29, 0, 0.24, 0.3, 0.24)), 1.855: ((-0.2, 0, 0.44, 0.34, 0.29), (0.24, 0.02, 0.34, 0.3, 0.22))}
    out, n = [], 0
    for z, row in L.items():
        for x, y, w, d, h in row:
            s = (k * 3 + n) % 7
            n += 1
            if (k + n) % 7 == 3:                                 # 有幾格放的是一排檔案夾
                out += stamp(("架上檔案夾", s % 3), lambda: desk.binders(4, s % 3 + 7), spot(at, turn, x, y, z), turn)
                continue
            w2, d2 = w * (1 - 0.05 * (s % 3)), d * (1 - 0.04 * (s % 2))
            out += stamp(("紙箱", w, d, h, s), lambda: ow.carton(w2, d2, h, seed=s + 1, used=s % 3 == 0), spot(at, turn, x, y, z), turn + (s * 5) % 9 - 4)
    return out


@common("咖啡機和杯子")
def coffee(p, at, turn, k):
    return stamp("咖啡機", cl.coffeemaker, (at[0], at[1], at[2] + up(p, 0.8)), turn)

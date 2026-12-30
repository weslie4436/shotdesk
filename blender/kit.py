"""蓋棚用的小工具：形狀和材質。單位公尺，方向跟 specs/studio.js 一樣（x 往右、y 往裡面、z 往上）。"""
import math
import os
import random

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

if bpy.app.version < (4, 1, 0):
    raise SystemExit("要 Blender 4.1 以上，這台是 %s。" % bpy.app.version_string)

STUFF = ""          # 材質和零件放哪裡，build.py 會填
RNG = random.Random(7)          # 固定的亂數：重算出來每次都一樣
MATS = {}


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    MATS.clear()
    RNG.seed(7)
    IMG.clear()


# ---------- 形狀 ----------
def new(name, verts, faces, mat=None, smooth=False, uv=None, sharp=35):
    """頂點和面變成一個東西。sharp：超過幾度的邊保持銳利"""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    if uv is not None:
        lay = me.uv_layers.new(name="UVMap")
        for poly in me.polygons:
            for li in poly.loop_indices:
                lay.data[li].uv = uv[me.loops[li].vertex_index]
    me.validate()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if mat:
        me.materials.append(mat)
    fix(ob, smooth, sharp)
    return ob


def fix(ob, smooth=True, sharp=35):
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        if sharp < 180:
            me.set_sharp_from_angle(angle=math.radians(sharp))
    me.update()
    return ob


def flat(ob, n):
    """最大的幾面保持平的。不然邊角磨圓之後，整面的光影會被帶歪，像吹氣的"""
    P = sorted(ob.data.polygons, key=lambda p: -p.area)
    for p in P[:n]:
        p.use_smooth = False
    return ob


def put(ob, at=(0, 0, 0), turn=0, tilt=(0, 0)):
    """一個東西放到 at。它自己原本的位置會被蓋掉，所以一整組要搬用 move() 或 stamp()，不然全部疊到同一點"""
    ob.location = at
    ob.rotation_euler = (math.radians(tilt[0]), math.radians(tilt[1]), math.radians(turn))
    return ob


def move(obs, at=(0, 0, 0), turn=0, tilt=(0, 0)):
    """一整組搬過去：每一個零件在這一組裡的位置和角度都留著（一疊紙的每一層、公佈欄的四根邊框）"""
    M = Matrix.Translation(at) @ Euler((math.radians(tilt[0]), math.radians(tilt[1]), math.radians(turn))).to_matrix().to_4x4()
    for o in obs:
        o.matrix_basis = M @ o.matrix_basis
    return obs


def box(name, at, size, mat, turn=0, r=0.0025, seg=2, tilt=(0, 0)):
    """方塊，邊角磨圓。真的東西沒有完全銳利的邊"""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    r = min(r, min(size) * 0.45)
    if r > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=r, segments=seg, profile=0.5, affect="EDGES")
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(mat)
    flat(fix(ob, True, 50), 6)
    return put(ob, at, turn, tilt)


def slab(name, at, size, mat, corner, edge=0.001, turn=0, face="z", seg=8, tilt=(0, 0)):
    """圓角的板子（手機、電視、坐墊）。face 是最大那一面朝哪個方向"""
    w, d, h = size
    dims = {"z": (w, d, h), "y": (w, h, d), "x": (d, h, w)}[face]
    a, b, t = dims[0] / 2, dims[1] / 2, dims[2] / 2
    c = min(corner, a * 0.98, b * 0.98)
    ring = []
    for cx, cy, s in ((a - c, b - c, 0), (-a + c, b - c, 90), (-a + c, -b + c, 180), (a - c, -b + c, 270)):
        for i in range(seg + 1):
            q = math.radians(s + 90 * i / seg)
            ring.append((cx + c * math.cos(q), cy + c * math.sin(q)))
    rows = []
    e = min(edge, t * 0.95)
    steps = 3 if e > 0 else 1
    for i in range(steps + 1):
        q = math.pi / 2 * i / steps
        rows.append((1 - e * (1 - math.sin(q)) / a, 1 - e * (1 - math.sin(q)) / b, -t + e * (1 - math.cos(q))))
    rows += [(x, y, -z) for x, y, z in reversed(rows)]
    V, F, n = [], [], len(ring)
    turnto = {"z": lambda p: p, "y": lambda p: (p[0], -p[2], p[1]), "x": lambda p: (-p[2], p[0], p[1])}[face]
    for x, y, z in rows:
        V += [turnto((p[0] * x, p[1] * y, z)) for p in ring]
    for k in range(len(rows) - 1):
        F += [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for i in range(n)]
    F += [tuple(range(n - 1, -1, -1)), tuple(range((len(rows) - 1) * n, len(rows) * n))]
    return put(flat(new(name, V, F, mat, True, sharp=40), 2), at, turn, tilt)


def rod(name, a, b, r, mat, seg=20, r2=None, r_edge=0.001):
    """兩點之間的圓棒，可以一粗一細"""
    a, b = Vector(a), Vector(b)
    L = (b - a).length
    r2 = r if r2 is None else r2
    e = min(r_edge, r * 0.4, r2 * 0.4, L * 0.4)
    ob = lathe(name, [(0, 0), (r - e, 0), (r, e), (r2, L - e), (r2 - e, L), (0, L)], (0, 0, 0), mat, seg)
    ob.matrix_world = Matrix.Translation(a) @ (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
    return ob


def lathe(name, prof, at, mat, seg=48, turn=0, sharp=35, tilt=(0, 0)):
    """繞一圈轉出來的東西（杯子、瓶子、燈泡）。prof 是 (半徑, 高度)"""
    V, F, prev = [], [], None
    for r, z in prof:
        if r < 1e-6:
            idx = [len(V)]
            V.append((0, 0, z))
        else:
            idx = list(range(len(V), len(V) + seg))
            V += [(r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), z) for i in range(seg)]
        if prev:
            for i in range(seg):
                j = (i + 1) % seg
                if len(prev) == 1 and len(idx) > 1:
                    F.append((prev[0], idx[i], idx[j]))
                elif len(idx) == 1 and len(prev) > 1:
                    F.append((prev[i], prev[j], idx[0]))
                elif len(idx) > 1:
                    F.append((prev[i], prev[j], idx[j], idx[i]))
        prev = idx
    return put(new(name, V, F, mat, True, sharp=sharp), at, turn, tilt)


def loft(name, rings, mat, cap=(True, True), smooth=True, sharp=35, wrap=True):
    """一圈一圈接起來。每圈的點數要一樣"""
    n = len(rings[0])
    V = [p for ring in rings for p in ring]
    F = []
    for k in range(len(rings) - 1):
        for i in range(n if wrap else n - 1):
            j = (i + 1) % n
            F.append((k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i))
    if cap[0]:
        F.append(tuple(range(n - 1, -1, -1)))
    if cap[1]:
        F.append(tuple(range((len(rings) - 1) * n, len(rings) * n)))
    return new(name, V, F, mat, smooth, sharp=sharp)


def through(pts, n=8, cyclic=False):
    """把幾個點連成順順的彎，而且每一點都真的經過。tube 的 smooth 不會經過轉角的點，尖的地方會短一截，要接東西的地方先用這個"""
    P = [Vector(p) for p in pts]
    L = len(P)
    at = (lambda i: P[i % L]) if cyclic else (lambda i: P[i] if 0 <= i < L else (P[0] * 2 - P[1] if i < 0 else P[-1] * 2 - P[-2]))
    out = []
    for i in range(L if cyclic else L - 1):
        q = [at(i + k) for k in (-1, 0, 1, 2)]
        t = [0.0]
        for a, b in zip(q[:-1], q[1:]):
            t.append(t[-1] + max(1e-6, (b - a).length) ** 0.5)
        for j in range(n):
            u = t[1] + (t[2] - t[1]) * j / n
            mix = lambda a, b, ta, tb: a * ((tb - u) / (tb - ta)) + b * ((u - ta) / (tb - ta))
            a1, a2, a3 = mix(q[0], q[1], t[0], t[1]), mix(q[1], q[2], t[1], t[2]), mix(q[2], q[3], t[2], t[3])
            out.append(tuple(mix(mix(a1, a2, t[0], t[2]), mix(a2, a3, t[1], t[3]), t[1], t[2])))
    return out if cyclic else out + [tuple(P[-1])]


def tube(name, pts, r, mat, smooth=True, cyclic=False, res=6, flat=None):
    """彎彎的線和管子。smooth 會把轉角拉圓，不會剛好經過中間的點（頭尾會）；一定要經過的用 through 先算好，再 smooth=False"""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = r
    cu.bevel_resolution = 3
    cu.resolution_u = res
    cu.use_fill_caps = True
    sp = cu.splines.new("NURBS" if smooth else "POLY")
    sp.points.add(len(pts) - 1)
    for p, q in zip(sp.points, pts):
        p.co = (*q, 1)
    sp.use_cyclic_u = cyclic
    if smooth:
        sp.order_u = min(4, len(pts))
        sp.use_endpoint_u = not cyclic
    ob = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(ob)
    cu.materials.append(mat)
    return ob


def cable(name, pts, r, mat, z=None, wob=0.03, n=5, seed=1):
    """沒收好的線：在給的點中間自己亂彎。z：貼在地上的高度"""
    g = random.Random(seed)
    out = []
    for a, b in zip(pts[:-1], pts[1:]):
        a, b = Vector(a), Vector(b)
        side = (b - a).cross(Vector((0, 0, 1)))
        side = side.normalized() if side.length > 1e-6 else Vector((1, 0, 0))
        for i in range(n):
            t = i / n
            out.append(a.lerp(b, t) + (side * g.uniform(-wob, wob) if i else Vector((0, 0, 0))))
    out.append(Vector(pts[-1]))
    if z is not None:
        out = [Vector((p.x, p.y, z)) for p in out]
    return tube(name, [tuple(p) for p in out], r, mat)


def coil(name, at, R, r, turns, mat, axis="y", seed=2):
    """掛在牆上的一捲線：每一圈大小不一樣，上面擠在鉤子上，下面散開，最後一截垂下來"""
    g = random.Random(seed)
    P = []
    for t in range(turns):
        big, lean, lay = R * g.uniform(0.86, 1.12), g.uniform(-0.03, 0.03), g.uniform(-1, 1)
        for i in range(12):
            q = math.pi / 2 + 2 * math.pi * i / 12
            low = (1 - math.sin(q)) / 2                            # 0 在鉤子、1 在最底下
            a, b = big * 0.62 * math.cos(q) + lean * low + g.uniform(-0.004, 0.004), big * (math.sin(q) - 1)
            c = (0.004 + 0.022 * low) * lay + g.uniform(-0.002, 0.002)
            P.append((at[0] + a, at[1] + c, at[2] + b) if axis == "y" else (at[0] + c, at[1] + a, at[2] + b))
    e = P[-1]
    for d in (0.1, 0.22, 0.33):
        P.append((e[0] + 0.01 * math.sin(d * 20), e[1], e[2] - R * 0.9 - d))
    return tube(name, P, r, mat)


def group(name, obs):
    """幾個東西併成一個，之後好開關"""
    dep = bpy.context.evaluated_depsgraph_get()
    V, F, MI, SM, mats = [], [], [], [], []
    bpy.context.view_layer.update()
    for ob in obs:
        ev = ob.evaluated_get(dep)
        me = bpy.data.meshes.new_from_object(ev, depsgraph=dep)
        base, M = len(V), ob.matrix_world
        V += [tuple(M @ v.co) for v in me.vertices]
        slot = [mats.index(m) if m in mats else (mats.append(m) or len(mats) - 1) for m in me.materials]
        for p in me.polygons:
            F.append(tuple(base + i for i in p.vertices))
            MI.append(slot[p.material_index] if slot else 0)
            SM.append(p.use_smooth)
        bpy.data.meshes.remove(me)
        bpy.data.objects.remove(ob)
    me = bpy.data.meshes.new(name)
    me.from_pydata(V, [], F)
    for m in mats:
        me.materials.append(m)
    me.polygons.foreach_set("material_index", MI)
    me.polygons.foreach_set("use_smooth", SM)
    me.set_sharp_from_angle(angle=math.radians(40))
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ---------- 材質 ----------
IMG = {}


def image(name, kind, color=False):
    """讀一張材質圖。同一張只讀一次"""
    p = next((os.path.join(STUFF, name, kind + e) for e in (".jpg", ".png") if os.path.exists(os.path.join(STUFF, name, kind + e))), None)
    if not p:
        raise FileNotFoundError(f"少了材質 {name}/{kind}，先跑 get.py")
    if p not in IMG:
        im = bpy.data.images.load(p)
        im.colorspace_settings.name = "sRGB" if color else "Non-Color"
        IMG[p] = im
    return IMG[p]


MEAN = {}


def mean(im):
    """這張圖的平均亮度（線性）。拿來把圖換成我要的顏色，又留著紋路"""
    if im.name not in MEAN:
        a = np.empty(len(im.pixels), dtype=np.float32)
        im.pixels.foreach_get(a)
        a = a.reshape(-1, 4)[::97, :3]
        if im.colorspace_settings.name == "sRGB":
            a = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
        MEAN[im.name] = float((a @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)).mean())
    return MEAN[im.name]


def lin(c):
    """網頁那種 #rrggbb 變成算圖用的線性顏色"""
    c = c.lstrip("#")
    v = [int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in v)


class Nodes:
    """接節點用的短寫"""

    def __init__(self, tree):
        self.t = tree

    def add(self, kind, **kw):
        n = self.t.nodes.new(kind)
        for k, v in kw.items():
            if k.startswith("i_"):
                key = k[2:]
                n.inputs[int(key) if key.isdigit() else key.replace("_", " ")].default_value = v
            else:
                setattr(n, k, v)
        return n

    def link(self, a, b):
        self.t.links.new(a, b)

    def math(self, op, a, b=0.0, clamp=False):
        n = self.add("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                self.link(v, n.inputs[i])
        return n.outputs[0]

    def ramp(self, v, a, b, c=0.0, d=1.0):
        """把 a~b 對應到 c~d，超過就停住"""
        n = self.add("ShaderNodeMapRange", clamp=True)
        self.link(v, n.inputs[0])
        for i, x in enumerate((a, b, c, d), 1):
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            else:
                self.link(x, n.inputs[i])
        return n.outputs[0]

    def mix(self, f, a, b, kind="MIX"):
        n = self.add("ShaderNodeMix", data_type="RGBA", blend_type=kind, clamp_factor=True)
        for i, v in ((0, f), (6, a), (7, b)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v if i == 0 else (v, v, v, 1)
            elif isinstance(v, tuple):
                n.inputs[i].default_value = (*v[:3], 1)
            else:
                self.link(v, n.inputs[i])
        return n.outputs[2]

    def noise(self, vec, scale, detail=3, rough=0.55, warp=0.0):
        n = self.add("ShaderNodeTexNoise", i_Scale=scale, i_Detail=detail, i_Roughness=rough, i_Distortion=warp)
        self.link(vec, n.inputs["Vector"])
        return n.outputs["Fac"]

    def pic(self, vec, im, size, shift=0.0, turn=0.0, box=True):
        """貼一張圖。size：這張圖實際上有幾公尺寬"""
        m = self.add("ShaderNodeMapping")
        s = 1 / size
        m.inputs["Scale"].default_value = (s, s, s)
        m.inputs["Location"].default_value = (shift, shift * 0.7, shift * 1.3)
        m.inputs["Rotation"].default_value = (0, 0, turn) if not isinstance(turn, tuple) else turn
        self.link(vec, m.inputs["Vector"])
        n = self.add("ShaderNodeTexImage", image=im, projection="BOX" if box else "FLAT")
        if box:
            n.projection_blend = 0.15
        self.link(m.outputs[0], n.inputs["Vector"])
        return n.outputs["Color"]


def glyph(ink, x, y, k, t, g):
    """在 ink 這張圖上畫一個像字、但不是字的東西，k 個點高、筆劃 t 個點粗。左右兩半或整個一塊，每一半幾橫、一直，有的加一撇一捺，跟真的字一樣密。
    紙上不能有真的字（模型會跟著亂寫），可是用灰方塊、灰橫槓代替，一拍特寫就露餡"""
    f = k / 35
    r = lambda n: round(n * f)
    for u0, u1 in (((0, 12), (15, 32)) if g.random() < 0.55 else ((1, 31),)):
        m, lo, hi = g.randint(2, 4), g.randint(0, 5), g.randint(24, 30)
        for i in range(m):                                      # 橫的大致分開，不會擠在一起變成一團
            c = g.randint(0, (u1 - u0) // 3)
            e = g.randint(0, c + 1)
            n = y + r(max(0, min(30, lo + round((hi - lo) * i / (m - 1)) + g.randint(-2, 2))))
            ink[n:n + t, x + r(u0 + c):x + r(u1 - e)] = 1
        if g.random() < 0.8:
            a, b, n = g.randint(0, 12), g.randint(20, 33), x + r(g.randint(u0 + (u1 - u0) // 4, u1 - (u1 - u0) // 4))
            ink[y + r(a):y + r(b), n:n + t] = 1
        if g.random() < 0.55:
            c, L = (u0 + u1) // 2, r(min(20, round((u1 - u0) * 0.7)))
            for m in ((-1, 1) if g.random() < 0.6 else (g.choice((-1, 1)),)):
                for i in range(L):
                    q = x + r(c) + round(m * i * 0.62)
                    ink[y + r(32) - L + i, max(x, q):max(x, min(q + t, x + k))] = 1


def surface(name, color="#808080", tex=None, size=1.0, keep=0.0, detail=1.0, rough=(0.4, 0.6), bump=0.0, metal=0.0, smudge=None, scratch=None, dirt=0.0,
            spots=0.0, coat=0.0, sheen=0.0, spec=0.5, uv=False, turn=0.0, grain=0.0, low=0.0, extra=None, glass=0.0, ior=1.45, alpha=None, soft=0.0, dust=0.0):
    """一種表面。
    color 主色；tex 用哪張照片當紋路，size 那張照片實際幾公尺寬，keep 保留照片原本的顏色多少（0 全部換成主色）。
    rough 最亮到最霧的範圍；bump 凹凸的深度（公尺）；smudge 指紋髒污 (圖, 幾公尺寬, 多明顯)；scratch 刮痕一樣。
    dirt 大片不均勻的深淺；low 靠近地板的地方多髒；spots 小髒點；dust 落下來的灰（黑色的東西用這個，spots 近看會像星空）；grain 沒有照片時自己加的細顆粒。"""
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    N = Nodes(t)
    out = N.add("ShaderNodeOutputMaterial")
    b = N.add("ShaderNodeBsdfPrincipled", i_IOR=ior)
    N.link(b.outputs[0], out.inputs[0])
    co = N.add("ShaderNodeTexCoord")
    info = N.add("ShaderNodeObjectInfo")
    if uv:
        vec = co.outputs["UV"]
    else:                                                       # 每個東西的紋路錯開，兩塊板子才不會長得一模一樣
        sh = N.add("ShaderNodeVectorMath", operation="ADD")
        k = N.add("ShaderNodeCombineXYZ")
        N.link(N.math("MULTIPLY", info.outputs["Random"], 7.13), k.inputs[0])
        N.link(N.math("MULTIPLY", info.outputs["Random"], 3.71), k.inputs[1])
        N.link(N.math("MULTIPLY", info.outputs["Random"], 5.37), k.inputs[2])
        N.link(co.outputs["Object"], sh.inputs[0])
        N.link(k.outputs[0], sh.inputs[1])
        vec = sh.outputs[0]
    base = lin(color) if isinstance(color, str) else color
    col = N.add("ShaderNodeRGB")
    col.outputs[0].default_value = (*base, 1)
    c = col.outputs[0]
    lum = None
    if tex:
        im = image(tex, "Color", True)
        p = N.pic(vec, im, size, 0.13, turn, not uv)
        bw = N.add("ShaderNodeRGBToBW")
        N.link(p, bw.inputs[0])
        lum = N.math("DIVIDE", bw.outputs[0], max(mean(im), 1e-3))
        f = N.math("ADD", N.math("MULTIPLY", lum, detail), 1 - detail)
        g = N.add("ShaderNodeCombineColor")
        for i in range(3):
            N.link(f, g.inputs[i])
        c = N.mix(1.0, c, g.outputs[0], "MULTIPLY")
        if keep:
            c = N.mix(keep, c, p)
    if dirt:
        n = N.ramp(N.noise(vec, 1.7, 5, 0.62, 0.6), 0.36, 0.72)
        c = N.mix(N.math("MULTIPLY", n, dirt), c, tuple(x * 0.45 for x in base), "MIX")
    if spots:
        n = N.math("MULTIPLY", N.ramp(N.noise(vec, 420, 2, 0.5), 0.66, 0.74), N.ramp(N.noise(vec, 9, 3), 0.42, 0.62))      # 細灰塵，一片一片的
        c = N.mix(N.math("MULTIPLY", n, spots), c, (0.5, 0.48, 0.45))
    if dust:                                                    # 灰是落下來的：朝上的面積一層，直立的面只沾到一點。一顆不到半公釐，遠看是一片霧，不是白點
        geo = N.add("ShaderNodeNewGeometry")
        s = N.add("ShaderNodeSeparateXYZ")
        N.link(geo.outputs["Normal"], s.inputs[0])
        n = N.math("MULTIPLY", N.ramp(s.outputs[2], 0.1, 0.9, 0.2, 1.0), N.ramp(N.noise(vec, 7, 4, 0.6, 0.5), 0.34, 0.68, 0.25, 1.0))
        n = N.math("MULTIPLY", n, N.ramp(N.noise(vec, 1500, 1), 0.52, 0.74, 0.3, 1.0))
        c = N.mix(N.math("MULTIPLY", n, dust), c, (0.36, 0.345, 0.32))
    if low:
        geo = N.add("ShaderNodeNewGeometry")
        s = N.add("ShaderNodeSeparateXYZ")
        N.link(geo.outputs["Position"], s.inputs[0])
        h = N.ramp(s.outputs[2], 0.02, 0.42, 1, 0)
        n = N.ramp(N.noise(vec, 9, 4, 0.7, 1.2), 0.42, 0.66)
        c = N.mix(N.math("MULTIPLY", N.math("MULTIPLY", h, n), low), c, tuple(x * 0.35 for x in base))
    if extra:
        c = extra(N, vec, c)
    N.link(c, b.inputs["Base Color"])
    # 亮度：照片的粗糙度 ＋ 指紋 ＋ 刮痕
    try:
        rp = N.pic(vec, image(tex, "Roughness"), size, 0.13, turn, not uv) if tex else None
    except FileNotFoundError:
        rp = None
    if rp is not None:
        r = N.ramp(rp, 0.1, 0.9, rough[0], rough[1])
    else:
        r = N.ramp(N.noise(vec, 3.1, 4), 0.3, 0.7, rough[0], rough[1])
    for q, sign in ((smudge, 1), (scratch, 1)):
        if q:
            kind = "Roughness" if os.path.exists(os.path.join(STUFF, q[0], "Roughness.jpg")) else "Opacity"
            im = image(q[0], kind)
            p = N.pic(vec, im, q[1], 0.31, 0.5, not uv)
            av = mean(im)
            r = N.math("ADD", r, N.math("MULTIPLY", N.math("SUBTRACT", p, av), q[2] * sign), True)
    N.link(r, b.inputs["Roughness"])
    # 凹凸
    h = None
    if bump and tex:
        try:
            h = N.pic(vec, image(tex, "Displacement"), size, 0.13, turn, not uv)
        except FileNotFoundError:
            h = lum
    if grain:
        g = N.noise(vec, 900, 2, 0.6)
        g = N.math("MULTIPLY", g, grain)
        h = g if h is None else N.math("ADD", N.math("MULTIPLY", h, 1.0), g)
        bump = bump or 0.001
    if soft:                                                    # 板金、皮面不會完全平：很緩的起伏
        w = N.math("MULTIPLY", N.noise(vec, 2.6, 2, 0.4), soft)
        h = N.math("MULTIPLY", h, bump) if h is not None else None
        h = w if h is None else N.math("ADD", h, w)
        bump = 1.0
    if h is not None:
        bn = N.add("ShaderNodeBump", i_Strength=1.0, i_Distance=bump)
        N.link(h, bn.inputs["Height"])
        N.link(bn.outputs[0], b.inputs["Normal"])
    b.inputs["Metallic"].default_value = metal
    b.inputs["Specular IOR Level"].default_value = spec
    if coat:
        b.inputs["Coat Weight"].default_value = coat
        b.inputs["Coat Roughness"].default_value = 0.08
    if sheen:
        b.inputs["Sheen Weight"].default_value = sheen
        b.inputs["Sheen Roughness"].default_value = 0.4
    if glass:
        b.inputs["Transmission Weight"].default_value = glass
    if alpha:
        N.link(alpha(N, vec), b.inputs["Alpha"])
    MATS[name] = m
    return m


def glow(name, color, power, side="both", dim=None, glass=False):
    """會發光的面。power 之後照燈光狀態開關。glass 是螢幕：關掉就是一片黑玻璃，不是白塑膠"""
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    N = Nodes(t)
    out = N.add("ShaderNodeOutputMaterial")
    e = N.add("ShaderNodeEmission")
    e.inputs[0].default_value = (*color, 1)
    v = N.add("ShaderNodeValue")
    v.name = "power"
    v.outputs[0].default_value = power
    s = v.outputs[0]
    if dim:
        co = N.add("ShaderNodeTexCoord")
        s = N.math("MULTIPLY", s, dim(N, co.outputs["Object"]))
    N.link(s, e.inputs[1])
    off = N.add("ShaderNodeBsdfPrincipled", i_Roughness=0.35)     # 沒亮的時候是一片霧霧的塑膠
    off.inputs["Base Color"].default_value = (0.62, 0.62, 0.6, 1)
    if glass:
        off.inputs["Base Color"].default_value = (0.006, 0.006, 0.007, 1)
        co = N.add("ShaderNodeTexCoord")
        N.link(N.ramp(N.noise(co.outputs["Object"], 7.0, 4), 0.35, 0.7, 0.07, 0.17), off.inputs["Roughness"])       # 擦過、摸過，反光不會每個地方一樣清楚
    add = N.add("ShaderNodeAddShader")
    N.link(e.outputs[0], add.inputs[0])
    N.link(off.outputs[0], add.inputs[1])
    N.link(add.outputs[0], out.inputs[0])
    m["glow"] = power
    MATS[name] = m
    return m


def kelvin(k):
    """色溫變成顏色（線性，亮度固定）"""
    t = k / 100
    r = 255 if t <= 66 else 329.7 * (t - 60) ** -0.1332
    g = 99.47 * math.log(t) - 161.12 if t <= 66 else 288.12 * (t - 60) ** -0.0755
    b = 255 if t >= 66 else (0 if t <= 19 else 138.52 * math.log(t - 10) - 305.04)
    v = [max(0, min(255, x)) / 255 for x in (r, g, b)]
    v = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
    y = 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
    return tuple(x / y for x in v)

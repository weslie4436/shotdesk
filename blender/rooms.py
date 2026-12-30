"""很多間房連在一起的場景：照 specs/sets.js 蓋地板、牆、門窗、天花板、窗外和日光。
攝影棚自己的蓋法在 hall.py，這裡不管。擺得多歪的算法跟 app/sets.js 一樣，灰模和這裡才會對得起來。"""
import json
import math
import os
import random

import bpy
import numpy as np
from mathutils import Matrix, Vector

import kit
from kit import Nodes, box, glow, kelvin, lin, new, put, rod, surface, tube

HERE = os.path.dirname(os.path.abspath(__file__))
LIGHTS = ("L1", "L2", "L3")


# ---------- 尺寸表 ----------
def book(path=None):
    with open(path or os.path.join(HERE, "..", "specs", "sets.js"), encoding="utf-8") as f:
        s = f.read()
    return json.loads(s[s.index("=", s.index("window.")) + 1:].strip().rstrip(";"))


def both(v, light):
    return v[light] if isinstance(v, dict) else v


def off(k, j):
    """歪多少：照號碼算，跟 app/sets.js 的 off 一樣"""
    return ((k * k * 379 + k * 1187 + j * 761 + 113) % 1999) / 999.5 - 1


def each(p):
    """一筆資料裡的每一件：(第幾個, 位置, 轉幾度)"""
    nx, dx, ny, dy = p.get("grid") or [1, 0, 1, 0]
    sx, sa = p.get("loose") or [0, 0]
    k = 0
    for iy in range(ny):
        for ix in range(nx):
            if not (k in (p.get("skip") or []) or (p.get("keep") and k not in p["keep"])):
                yield k, (p["at"][0] + ix * dx + off(k, 1) * sx, p["at"][1] + iy * dy + off(k, 2) * sx, p["at"][2] if len(p["at"]) > 2 else 0), (p.get("turn") or 0) + off(k, 3) * sa
            k += 1


# ---------- 重複的東西只做一次 ----------
PROTO = {}


def proto(key, make):
    """做好一件當樣本，之後都是它的分身，記憶體和時間都省"""
    if key not in PROTO or PROTO[key][0].name not in bpy.data.objects:
        obs = make()
        obs = obs if isinstance(obs, list) else [obs]
        for o in obs:
            o.hide_render = o.hide_viewport = True
            o["proto"] = 1
        PROTO[key] = obs
    return PROTO[key]


def stamp(key, make, at=(0, 0, 0), turn=0, scale=1.0, tilt=(0, 0)):
    """蓋一個分身。tilt 是往前後、左右倒幾度"""
    out = []
    M = Matrix.Translation(at) @ Matrix.Rotation(math.radians(turn), 4, "Z") @ Matrix.Rotation(math.radians(tilt[0]), 4, "X") @ Matrix.Rotation(math.radians(tilt[1]), 4, "Y") @ Matrix.Diagonal((*(scale if isinstance(scale, tuple) else (scale,) * 3), 1))
    for o in proto(key, make):
        c = bpy.data.objects.new(o.name.split(".")[0], o.data)
        for m in o.modifiers:                                    # 分身也要有一樣的修飾（圓滑、厚度）
            n = c.modifiers.new(m.name, m.type)
            for a in m.bl_rna.properties:
                if not a.is_readonly and a.identifier not in ("name", "type"):
                    try:
                        setattr(n, a.identifier, getattr(m, a.identifier))
                    except (AttributeError, TypeError):
                        pass
        for k in ("glow",):
            if o.get(k):
                c[k] = o[k]
        c.hide_render = c.hide_viewport = False
        bpy.context.scene.collection.objects.link(c)
        c.matrix_world = M @ o.matrix_basis
        out.append(c)
    return out


def join(name, obs):
    """幾個東西併成一個（用 Blender 自己的，比 kit.group 快很多，面數多的時候用）"""
    bpy.context.view_layer.update()
    obs = [o for o in obs if o.type == "MESH"]
    for o in obs:
        if o.data.users > 1:
            o.data = o.data.copy()
        o.data.transform(o.matrix_world)
        o.parent, o.matrix_world = None, Matrix()
    if len(obs) > 1:
        with bpy.context.temp_override(active_object=obs[0], object=obs[0], selected_objects=obs, selected_editable_objects=obs):
            bpy.ops.object.join()
    obs[0].name = obs[0].data.name = name
    return obs[0]


# ---------- 現成的物件（CC0，清單在 stuff_sets.json） ----------
ASSET = {}


def smudge_text(im, r=26):
    """瓶子標籤上的英文糊掉。畫面裡不能有字，字要後製才貼"""
    w, h = im.size
    a = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)
    b = a[..., :3]
    for ax in (0, 1):
        for _ in range(2):
            c = np.cumsum(np.pad(b, [(r + 1, r) if i == ax else (0, 0) for i in range(3)], mode="edge"), axis=ax, dtype=np.float64)
            hi, lo = [slice(None)] * 3, [slice(None)] * 3
            hi[ax], lo[ax] = slice(2 * r + 1, None), slice(None, -(2 * r + 1))
            b = ((c[tuple(hi)] - c[tuple(lo)]) / (2 * r + 1)).astype(np.float32)
    a[..., :3] = b
    im.pixels.foreach_set(a.ravel())
    im.update()
    im.pack()


def asset(name, part=None, blank=False, tint=None, rough=None):
    """載入一件現成的東西，回傳做分身用的 (key, make)。part 挑裡面的哪幾塊；blank 把字糊掉；tint 整件染色"""
    key = ("asset", name, part, blank, tint, rough)

    def make():
        before = set(bpy.data.objects)
        folder = os.path.join(kit.STUFF, name)
        f = next(x for x in sorted(os.listdir(folder)) if x.endswith(".gltf"))
        bpy.ops.import_scene.gltf(filepath=os.path.join(folder, f))
        got = [o for o in bpy.data.objects if o not in before]
        bpy.context.view_layer.update()
        ms = [o for o in got if o.type == "MESH" and (part is None or any(q in o.name for q in (part if isinstance(part, tuple) else (part,))))]
        rest = [o.name for o in got if o not in ms]
        ob = join(name, ms)
        for n in rest:                                            # 用不到的那幾塊和空的骨架丟掉
            if n in bpy.data.objects and n != ob.name:
                bpy.data.objects.remove(bpy.data.objects[n])
        if part is not None:                                      # 挑出來的那塊移回原點，底貼著地
            ob.data.transform(ob.matrix_world)
            ob.matrix_world = Matrix.Identity(4)
            c = np.empty(len(ob.data.vertices) * 3)
            ob.data.vertices.foreach_get("co", c)
            c = c.reshape(-1, 3)
            ob.data.transform(Matrix.Translation((-(c[:, 0].min() + c[:, 0].max()) / 2, -(c[:, 1].min() + c[:, 1].max()) / 2, -c[:, 2].min())))
        for s in ob.material_slots:
            t = s.material.node_tree
            b = next((n for n in t.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if b is None:
                continue
            q = b.inputs["Base Color"]
            if blank and q.links:
                n = q.links[0].from_node
                while n.type != "TEX_IMAGE" and any(i.links for i in n.inputs):
                    n = next(i.links[0].from_node for i in n.inputs if i.links)
                if n.type == "TEX_IMAGE":
                    smudge_text(n.image)
            if tint:
                N, src = Nodes(t), q.links[0].from_socket if q.links else tuple(q.default_value)[:3]
                bw = N.add("ShaderNodeHueSaturation")
                bw.inputs["Saturation"].default_value = tint[1]
                bw.inputs["Value"].default_value = tint[2] if len(tint) > 2 else 1.0
                if isinstance(src, tuple):
                    bw.inputs["Color"].default_value = (*src, 1)
                else:
                    N.link(src, bw.inputs["Color"])
                N.link(N.mix(1.0, bw.outputs[0], lin(tint[0]), "MULTIPLY"), q)
            if rough is not None:
                for l in list(b.inputs["Roughness"].links):
                    t.links.remove(l)
                b.inputs["Roughness"].default_value = rough
        return ob
    return key, make


def place(name, at, turn=0, scale=1.0, tilt=(0, 0), **kw):
    k, m = asset(name, **kw)
    return stamp(k, m, at, turn, scale, tilt)


# ---------- 材質：磁磚、磨石子、油漆牆 ----------
class Flat(Nodes):
    """牆、地板都是正的，直接用世界座標貼：u 是沿著牆走幾公尺，v 是高度（地板是 x、y）"""

    def uv(self):
        g = self.add("ShaderNodeNewGeometry")
        p, n = self.add("ShaderNodeSeparateXYZ"), self.add("ShaderNodeSeparateXYZ")
        self.link(g.outputs["Position"], p.inputs[0])
        self.link(g.outputs["Normal"], n.inputs[0])
        nx, nz = self.math("GREATER_THAN", self.math("ABSOLUTE", n.outputs[0]), 0.6), self.math("GREATER_THAN", self.math("ABSOLUTE", n.outputs[2]), 0.6)
        self.x, self.y, self.z, self.pos, self.nrm, self.flat = *p.outputs[:3], g.outputs["Position"], g.outputs["Normal"], nz
        self.u = self.lerp(nx, self.x, self.y)
        self.v = self.lerp(nz, self.z, self.y)
        return self.u, self.v

    def lerp(self, t, a, b):
        n = self.add("ShaderNodeMix", data_type="FLOAT")
        for i, v in ((0, t), (2, a), (3, b)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                self.link(v, n.inputs[i])
        return n.outputs[0]

    def xyz(self, x, y, z=0.0):
        n = self.add("ShaderNodeCombineXYZ")
        for i, v in enumerate((x, y, z)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                self.link(v, n.inputs[i])
        return n.outputs[0]

    def rnd(self, vec):
        n = self.add("ShaderNodeTexWhiteNoise", noise_dimensions="3D")
        self.link(vec, n.inputs["Vector"])
        return n.outputs["Value"], n.outputs["Color"]

    def grid(self, w, h, shift=0.0, gap=0.003, u0=0.0, v0=0.0):
        """格子：回傳 (第幾塊的亂數, 亂數三個一組, 離縫多遠)。shift 是交丁，隔一排錯開幾塊"""
        a, b = self.math("DIVIDE", self.math("SUBTRACT", self.u, u0), w), self.math("DIVIDE", self.math("SUBTRACT", self.v, v0), h)
        j = self.math("FLOOR", b)
        if shift:
            a = self.math("ADD", a, self.math("MULTIPLY", self.math("MODULO", self.math("ABSOLUTE", j), 2), shift))
        i = self.math("FLOOR", a)
        fa, fb = self.math("SUBTRACT", a, i), self.math("SUBTRACT", b, j)
        da = self.math("MULTIPLY", self.math("MINIMUM", fa, self.math("SUBTRACT", 1.0, fa)), w)
        db = self.math("MULTIPLY", self.math("MINIMUM", fb, self.math("SUBTRACT", 1.0, fb)), h)
        r, c = self.rnd(self.xyz(i, j, 3.7))
        return r, c, self.math("MINIMUM", da, db)

    def shade(self, color, rough, metal=0.0, height=None, bump=0.001, normal=None, spec=0.5, coat=None):
        out = self.add("ShaderNodeOutputMaterial")
        b = self.add("ShaderNodeBsdfPrincipled")
        self.link(b.outputs[0], out.inputs[0])
        for k, v in (("Base Color", color), ("Roughness", rough), ("Metallic", metal), ("Specular IOR Level", spec)):
            if isinstance(v, tuple):
                b.inputs[k].default_value = (*v[:3], 1)
            elif isinstance(v, (int, float)):
                b.inputs[k].default_value = v
            else:
                self.link(v, b.inputs[k])
        if coat:
            b.inputs["Coat Weight"].default_value, b.inputs["Coat Roughness"].default_value = coat
        if height is not None:
            n = self.add("ShaderNodeBump", i_Strength=1.0, i_Distance=bump)
            self.link(height, n.inputs["Height"])
            if normal is not None:
                self.link(normal, n.inputs["Normal"])
            normal = n.outputs[0]
        if normal is not None:
            self.link(normal, b.inputs["Normal"])
        return b


def blank_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    kit.MATS[name] = m
    return m, Flat(m.node_tree)


def leak(N, img, z0, tall, wide=1.4, seed=0.0):
    """往下流的水痕、從地板往上返潮的髒：沿著牆貼一條，z0 是圖的下緣，tall 是多高"""
    t = N.add("ShaderNodeTexImage", image=kit.image(img, "Opacity"), extension="EXTEND")
    u = N.math("FRACT", N.math("ADD", N.math("DIVIDE", N.u, wide), seed))
    v = N.math("DIVIDE", N.math("SUBTRACT", N.z, z0), tall)
    N.link(N.xyz(u, v), t.inputs[0])
    keep = N.math("MULTIPLY", N.math("GREATER_THAN", v, 0.0), N.math("LESS_THAN", v, 1.0))
    return N.math("MULTIPLY", t.outputs["Color"], keep)


def tiles(name, color, w, h, gap=0.003, grout="#8d897d", vary=0.10, rough=(0.08, 0.2), tilt=0.010, shift=0.0, odd=None, dirt=0.35, band=None, drip=0.0, damp=0.0, wet=None, u0=0.0, v0=0.0, bump=0.0009, stain="#6b5c42", face=None, upper=None):
    """貼磁磚的牆或地板。每一塊的深淺、亮度、角度都差一點點，反光才會一塊一塊碎掉，不像一整片塑膠。
    odd 後來補的那幾塊（顏色, 幾成）；band 腰線（從多高到多高, 顏色）；drip 上面滴下來的水痕、damp 牆腳返潮多明顯；wet 地上濕掉的地方 [(x, y, 半徑)]；face 磁磚表面的花紋 (圖, 幾公尺寬, 多明顯)；upper 磁磚只貼到多高、上面刷什麼顏色 (高度, 顏色)"""
    if name in kit.MATS:
        return kit.MATS[name]
    m, N = blank_mat(name)
    N.uv()
    r, c3, d = N.grid(w, h, shift, gap, u0, v0)
    base = lin(color)
    mortar = N.ramp(d, gap / 2, gap / 2 + 0.0012, 1, 0)
    k = N.math("ADD", 1 - vary, N.math("MULTIPLY", r, 2 * vary))
    c = N.mix(1.0, base, N.xyz(k, k, k), "MULTIPLY")
    if odd:
        c = N.mix(N.math("GREATER_THAN", r, 1 - odd[1]), c, lin(odd[0]))
    if band:
        c = N.mix(N.math("MULTIPLY", N.math("GREATER_THAN", N.z, band[0]), N.math("LESS_THAN", N.z, band[1])), c, N.mix(1.0, lin(band[2]), N.xyz(k, k, k), "MULTIPLY"))
    if face:
        p = N.pic(N.pos, kit.image(face[0], "Color", True), face[1], 0.2)
        bw = N.add("ShaderNodeRGBToBW")
        N.link(p, bw.inputs[0])
        f = N.math("ADD", 1 - face[2], N.math("MULTIPLY", N.math("DIVIDE", bw.outputs[0], max(kit.mean(kit.image(face[0], "Color", True)), 1e-3)), face[2]))
        c = N.mix(1.0, c, N.xyz(f, f, f), "MULTIPLY")
    grime = N.ramp(N.noise(N.pos, 2.3, 5, 0.62, 0.7), 0.42, 0.75)
    g = N.mix(N.math("MULTIPLY", N.ramp(N.noise(N.pos, 5.1, 4, 0.65, 0.4), 0.35, 0.7), 0.75), lin(grout), tuple(v * 0.38 for v in lin(grout)))
    c = N.mix(mortar, c, g)
    st = lin(stain)
    c = N.mix(N.math("MULTIPLY", grime, dirt * 0.45), c, st)
    ro = N.lerp(mortar, N.lerp(r, rough[0], rough[1]), 0.85)
    sm = N.pic(N.pos, kit.image("SurfaceImperfections014", "Roughness"), 1.7, 0.31, 0.5)
    ro = N.math("ADD", ro, N.math("MULTIPLY", N.math("SUBTRACT", sm, kit.mean(kit.image("SurfaceImperfections014", "Roughness"))), 0.4), True)
    lowest = N.math("MULTIPLY", N.ramp(N.z, 0.0, 0.32, 1, 0), N.math("SUBTRACT", 1.0, N.flat))        # 牆腳：拖把打到、水噴到，髒一截
    a = N.math("MULTIPLY", N.math("MULTIPLY", lowest, N.ramp(N.noise(N.pos, 6.5, 4, 0.7, 1.0), 0.3, 0.7)), dirt)
    c = N.mix(a, c, tuple(v * 0.7 for v in st))
    if damp:
        q = N.math("MULTIPLY", leak(N, "Leaking007", 0.0, 0.75, 1.9), damp)
        c = N.mix(q, c, tuple(v * 0.55 for v in st))
    if drip:
        for img, top, tall, wide, s in (("Leaking003", 3.0, 1.15, 1.7, 0.2), ("Leaking001", 1.5, 0.9, 2.3, 0.6)):
            q = N.math("MULTIPLY", N.math("MULTIPLY", leak(N, img, top - tall, tall, wide, s), drip), N.ramp(N.noise(N.pos, 0.9, 2), 0.45, 0.62))
            c = N.mix(q, c, tuple(v * 0.8 for v in st))
    puddle = None
    for x, y, rr in wet or []:
        a = (x * 7.3 + y * 3.1) % math.pi                         # 每一灘拉長的方向不一樣，邊邊順著磚縫亂跑，不會是一個圓
        ex, ey = N.math("SUBTRACT", N.x, x), N.math("SUBTRACT", N.y, y)
        dx = N.math("MULTIPLY", N.math("ADD", N.math("MULTIPLY", ex, math.cos(a)), N.math("MULTIPLY", ey, math.sin(a))), 0.72)
        dy = N.math("MULTIPLY", N.math("SUBTRACT", N.math("MULTIPLY", ey, math.cos(a)), N.math("MULTIPLY", ex, math.sin(a))), 1.35)
        n = N.math("ADD", N.math("MULTIPLY", N.math("SUBTRACT", N.noise(N.pos, 4.2, 5, 0.62, 1.0), 0.5), rr * 2.7), N.math("MULTIPLY", N.math("SUBTRACT", N.noise(N.pos, 13.0, 3, 0.6), 0.5), rr * 0.8))
        q = N.math("SUBTRACT", N.math("SQRT", N.math("ADD", N.math("MULTIPLY", dx, dx), N.math("MULTIPLY", dy, dy))), n)
        q = N.ramp(q, rr * 0.84, rr, 1, 0)
        puddle = q if puddle is None else N.math("MAXIMUM", puddle, q)
    hgt = N.ramp(d, gap / 2, gap / 2 + 0.0022)
    if upper:                                                   # 上半截是油漆
        im = kit.image("painted_plaster_wall", "Color", True)
        bw = N.add("ShaderNodeRGBToBW")
        N.link(N.pic(N.pos, im, 1.9, 0.13), bw.inputs[0])
        f = N.math("ADD", 0.6, N.math("MULTIPLY", N.math("DIVIDE", bw.outputs[0], max(kit.mean(im), 1e-3)), 0.4))
        p = N.mix(1.0, lin(upper[1]), N.xyz(f, f, f), "MULTIPLY")
        p = N.mix(N.math("MULTIPLY", N.ramp(N.noise(N.pos, 1.1, 5, 0.65, 0.7), 0.42, 0.75), dirt * 0.5), p, st)
        q = N.math("MULTIPLY", leak(N, "Leaking003", 1.75, 1.3, 1.9, 0.4), N.ramp(N.noise(N.pos, 0.8, 2), 0.42, 0.6))
        p = N.mix(N.math("MULTIPLY", q, max(drip, 0.35)), p, tuple(v * 0.7 for v in st))
        up = N.math("GREATER_THAN", N.z, upper[0])
        c, ro, hgt = N.mix(up, c, p), N.lerp(up, ro, 0.72), N.lerp(up, hgt, N.math("MULTIPLY", N.pic(N.pos, kit.image("painted_plaster_wall", "Displacement"), 1.9, 0.13), 1.6))
        tilt = N.math("MULTIPLY", N.math("SUBTRACT", 1.0, up), tilt)
    if puddle is not None:
        c = N.mix(N.math("MULTIPLY", puddle, 0.42), c, tuple(v * 0.3 for v in base))
        ro = N.lerp(puddle, ro, 0.02)
        hgt = N.lerp(puddle, hgt, N.math("ADD", 0.75, N.math("MULTIPLY", hgt, 0.25)))
    tl = N.add("ShaderNodeVectorMath", operation="SUBTRACT")
    N.link(c3, tl.inputs[0])
    tl.inputs[1].default_value = (0.5, 0.5, 0.5)
    sc = N.add("ShaderNodeVectorMath", operation="SCALE")
    N.link(tl.outputs[0], sc.inputs[0])
    amt = tilt if puddle is None else N.math("MULTIPLY", N.math("SUBTRACT", 1.0, puddle), tilt)
    if isinstance(amt, (int, float)):
        sc.inputs["Scale"].default_value = amt
    else:
        N.link(amt, sc.inputs["Scale"])
    ad = N.add("ShaderNodeVectorMath", operation="ADD")
    N.link(N.nrm, ad.inputs[0])
    N.link(sc.outputs[0], ad.inputs[1])
    nn = N.add("ShaderNodeVectorMath", operation="NORMALIZE")
    N.link(ad.outputs[0], nn.inputs[0])
    N.shade(c, ro, height=hgt, bump=bump, normal=nn.outputs[0])
    return m


def terrazzo(name="磨石子", base="#8f8d80", chips=("#d9d5c8", "#5d5b52", "#a99a78", "#7f8a7b"), strip=1.2, rough=(0.16, 0.42), wear=0.3, u0=0.0, v0=0.0, stripc="#9c8a55"):
    """磨石子地板：水泥裡面磨出來的小石頭，每 1.2 公尺一條銅條。走道的亮光被踩掉一點"""
    if name in kit.MATS:
        return kit.MATS[name]
    m, N = blank_mat(name)
    N.uv()
    c = lin(base)
    n = N.noise(N.pos, 1.6, 5, 0.6, 0.5)
    c = N.mix(N.math("MULTIPLY", N.ramp(n, 0.35, 0.7), 0.35), c, tuple(v * 0.72 for v in lin(base)))
    for scale, size, seed in ((62, 0.36, 0.0), (125, 0.34, 9.1), (250, 0.33, 4.4)):
        v = N.add("ShaderNodeTexVoronoi", feature="F1", i_Scale=scale, i_Randomness=1.0)
        N.link(N.xyz(N.u, N.v, seed), v.inputs["Vector"])
        s = N.add("ShaderNodeSeparateColor")
        N.link(v.outputs["Color"], s.inputs[0])
        hit = N.math("LESS_THAN", v.outputs["Distance"], N.math("MULTIPLY", N.math("ADD", 0.35, s.outputs[0]), size))
        cr = N.add("ShaderNodeValToRGB")
        cr.color_ramp.interpolation = "CONSTANT"
        for i, q in enumerate(chips):
            e = cr.color_ramp.elements[i] if i < 2 else cr.color_ramp.elements.new(0)
            e.position, e.color = i / len(chips), (*lin(q), 1)
        N.link(s.outputs[1], cr.inputs[0])
        c = N.mix(N.math("MULTIPLY", hit, 0.85), c, cr.outputs[0])
    _, _, d = N.grid(strip, strip, 0, 0.003, u0, v0)
    line = N.ramp(d, 0.0016, 0.0022, 1, 0)
    c = N.mix(line, c, lin(stripc))
    dirty = N.ramp(N.noise(N.pos, 0.8, 5, 0.65, 0.6), 0.4, 0.72)
    c = N.mix(N.math("MULTIPLY", dirty, wear), c, tuple(v * 0.42 for v in lin(base)))
    edge = N.ramp(d, 0.002, 0.03, 1, 0)                         # 銅條旁邊卡垢
    c = N.mix(N.math("MULTIPLY", N.math("MULTIPLY", edge, N.ramp(N.noise(N.pos, 7, 3), 0.35, 0.65)), 0.35), c, (0.05, 0.045, 0.038))
    sc = N.ramp(N.pic(N.pos, kit.image("Scratches005", "Opacity"), 1.7, 0.6, 1.1), 0.2, 0.7)
    c = N.mix(N.math("MULTIPLY", sc, 0.16), c, (0.5, 0.49, 0.45))
    sm = N.pic(N.pos, kit.image("SurfaceImperfections016", "Roughness"), 2.3, 0.1, 0.4)
    ro = N.math("ADD", N.lerp(dirty, rough[0], rough[1]), N.math("MULTIPLY", N.math("SUBTRACT", sm, kit.mean(kit.image("SurfaceImperfections016", "Roughness"))), 0.45), True)
    N.shade(c, ro, height=N.noise(N.pos, 2.1, 2, 0.4), bump=0.0012)
    return m


def paint(name, color, low=None, split=1.2, rough=(0.55, 0.78), gloss=(0.22, 0.4), dirt=0.22, scuff=0.3, drip=0.0, damp=0.0, line=None, bump=0.0016, stain="#6d6455"):
    """油漆牆。low 是下半截另一個顏色的亮光漆（老學校那種），split 是分界多高；scuff 椅背、鞋子撞出來的痕跡"""
    if name in kit.MATS:
        return kit.MATS[name]
    m, N = blank_mat(name)
    N.uv()
    im = kit.image("painted_plaster_wall", "Color", True)
    p = N.pic(N.pos, im, 1.9, 0.13)
    bw = N.add("ShaderNodeRGBToBW")
    N.link(p, bw.inputs[0])
    f = N.math("ADD", 0.62, N.math("MULTIPLY", N.math("DIVIDE", bw.outputs[0], max(kit.mean(im), 1e-3)), 0.38))
    c = lin(color)
    ro = N.ramp(N.noise(N.pos, 3.1, 4), 0.3, 0.7, *rough)
    if low:
        wob = N.math("ADD", N.z, N.math("MULTIPLY", N.math("SUBTRACT", N.noise(N.pos, 11, 3), 0.5), 0.008))     # 手刷的，分界不會是一條直線
        under = N.math("LESS_THAN", wob, split)
        c = N.mix(under, c, lin(low))
        ro = N.lerp(under, ro, N.ramp(N.noise(N.pos, 4.3, 4), 0.3, 0.7, *gloss))
        if line:
            c = N.mix(N.math("LESS_THAN", N.math("ABSOLUTE", N.math("SUBTRACT", wob, split)), 0.012), c, lin(line))
    c = N.mix(1.0, c, N.xyz(f, f, f), "MULTIPLY")
    st = lin(stain)
    c = N.mix(N.math("MULTIPLY", N.ramp(N.noise(N.pos, 0.9, 5, 0.62, 0.6), 0.42, 0.75), dirt * 0.5), c, st)
    hand = N.math("MULTIPLY", N.ramp(N.math("ABSOLUTE", N.math("SUBTRACT", N.z, 0.78)), 0.03, 0.3, 1, 0), N.ramp(N.noise(N.pos, 5.5, 6, 0.72, 0.35), 0.54, 0.74))
    foot = N.math("MULTIPLY", N.ramp(N.z, 0.05, 0.35, 1, 0), N.ramp(N.noise(N.pos, 8, 6, 0.74, 0.5), 0.48, 0.68))
    c = N.mix(N.math("MULTIPLY", N.math("MAXIMUM", hand, foot), scuff), c, tuple(v * 0.45 for v in st))
    sc = N.ramp(N.pic(N.pos, kit.image("Scratches002", "Opacity"), 0.9, 0.3, 0.2), 0.25, 0.7)
    c = N.mix(N.math("MULTIPLY", N.math("MULTIPLY", sc, N.ramp(N.z, 0.5, 1.15, 1, 0)), scuff * 0.7), c, (0.62, 0.6, 0.56))
    if damp:
        c = N.mix(N.math("MULTIPLY", leak(N, "Leaking008", 0.0, 0.8, 2.1), damp), c, tuple(v * 0.7 for v in st))
    if drip:
        q = N.math("MULTIPLY", leak(N, "Leaking004", 2.1, 1.2, 1.9, 0.3), N.ramp(N.noise(N.pos, 0.7, 2), 0.5, 0.66))
        c = N.mix(N.math("MULTIPLY", q, drip), c, tuple(v * 0.8 for v in st))
    N.shade(c, ro, height=N.pic(N.pos, kit.image("painted_plaster_wall", "Displacement"), 1.9, 0.13), bump=bump)
    return m


def boards(name="輕鋼架天花板", size=0.6, color="#cfccc2", bar="#d9d7cf", stain=0.5, u0=0.0, v0=0.0):
    """辦公室那種一格一格的礦纖天花板：有小洞、有幾塊漏水的黃漬、有幾塊沒放平"""
    if name in kit.MATS:
        return kit.MATS[name]
    m, N = blank_mat(name)
    N.uv()
    r, c3, d = N.grid(size, size, 0, 0.024, u0, v0)
    im = kit.image("OfficeCeiling001", "Color", True)
    p = N.pic(N.pos, im, 1.2, 0.0)
    k = N.math("ADD", 0.93, N.math("MULTIPLY", r, 0.11))
    c = N.mix(1.0, lin(color), N.xyz(k, k, k), "MULTIPLY")
    v = N.add("ShaderNodeTexVoronoi", feature="F1", i_Scale=95.0)
    N.link(N.xyz(N.u, N.v), v.inputs["Vector"])
    s = N.add("ShaderNodeSeparateColor")
    N.link(v.outputs["Color"], s.inputs[0])
    hole = N.math("MULTIPLY", N.ramp(v.outputs["Distance"], 0.1, 0.2, 1, 0), N.math("GREATER_THAN", s.outputs[0], 0.45))
    c = N.mix(N.math("MULTIPLY", hole, 0.55), c, tuple(q * 0.25 for q in lin(color)))
    if stain:                                                   # 冷氣或樓上漏過水：一圈一圈的黃漬
        q = N.math("MULTIPLY", N.math("GREATER_THAN", r, 0.93), N.ramp(N.noise(N.pos, 3.4, 4, 0.6, 0.9), 0.44, 0.56))
        c = N.mix(N.math("MULTIPLY", q, stain), c, lin("#a2854e"))
    t = N.ramp(d, 0.0118, 0.0124, 1, 0)
    c = N.mix(t, c, lin(bar))
    N.shade(c, N.lerp(t, 0.9, 0.45), height=N.math("ADD", N.math("MULTIPLY", t, 1.0), N.math("MULTIPLY", hole, -0.4)), bump=0.004)
    return m


def carpet(name, color, tex="Carpet012", size=0.5, scale=0.7, stain=0.35, turn=True):
    """方塊地毯：每塊 50 公分，鋪的時候轉 90 度，所以深淺一格一格"""
    if name in kit.MATS:
        return kit.MATS[name]
    m, N = blank_mat(name)
    N.uv()
    r, _, d = N.grid(size, size, 0, 0.002)
    im = kit.image(tex, "Color", True)
    p = N.pic(N.pos, im, scale, 0.13)
    bw = N.add("ShaderNodeRGBToBW")
    N.link(p, bw.inputs[0])
    f = N.math("DIVIDE", bw.outputs[0], max(kit.mean(im), 1e-3))
    chk = N.math("MODULO", N.math("ABSOLUTE", N.math("ADD", N.math("FLOOR", N.math("DIVIDE", N.u, size)), N.math("FLOOR", N.math("DIVIDE", N.v, size)))), 2)
    k = N.math("MULTIPLY", f, N.math("ADD", N.math("MULTIPLY", chk, 0.09 if turn else 0.0), N.math("ADD", 0.92, N.math("MULTIPLY", r, 0.08))))
    c = N.mix(1.0, lin(color), N.xyz(k, k, k), "MULTIPLY")
    c = N.mix(N.math("MULTIPLY", N.ramp(N.noise(N.pos, 1.2, 5, 0.65, 0.8), 0.48, 0.72), stain), c, tuple(q * 0.45 for q in lin(color)))
    c = N.mix(N.math("MULTIPLY", N.ramp(d, 0.0, 0.0035, 1, 0), 0.5), c, tuple(q * 0.3 for q in lin(color)))
    N.shade(c, 0.95, height=N.pic(N.pos, kit.image(tex, "Displacement"), scale, 0.13), bump=0.004, spec=0.15)
    return m


def glass(name="窗玻璃", dirt=0.05, tint=(0.93, 0.97, 0.95), smear="Smear004"):
    """一片玻璃：看得穿、會反光、有一點灰。不算折射，快很多，也不會有雜點"""
    if name in kit.MATS:
        return kit.MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    kit.MATS[name] = m
    N = Flat(t)
    N.uv()
    out = N.add("ShaderNodeOutputMaterial")
    tr = N.add("ShaderNodeBsdfTransparent")
    tr.inputs[0].default_value = (*tint, 1)
    gl = N.add("ShaderNodeBsdfGlossy")
    gl.inputs["Roughness"].default_value = 0.015
    df = N.add("ShaderNodeBsdfDiffuse")
    df.inputs[0].default_value = (0.72, 0.7, 0.65, 1)
    # 反光多少看角度。不用內建的 Fresnel：它從背面看會變成全反射，光就被擋住了
    q, dot = N.add("ShaderNodeNewGeometry"), N.add("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    N.link(q.outputs["Normal"], dot.inputs[0])
    N.link(q.outputs["Incoming"], dot.inputs[1])
    f = N.math("ADD", 0.06, N.math("MULTIPLY", 0.94, N.math("POWER", N.math("SUBTRACT", 1.0, N.math("ABSOLUTE", dot.outputs["Value"])), 5.0)))
    a = N.add("ShaderNodeMixShader")
    N.link(f, a.inputs[0])
    N.link(tr.outputs[0], a.inputs[1])
    N.link(gl.outputs[0], a.inputs[2])
    b = N.add("ShaderNodeMixShader")
    s = N.ramp(N.pic(N.pos, kit.image(smear, "Roughness"), 1.3, 0.2, 0.3), 0.25, 0.9)
    e = N.ramp(N.noise(N.pos, 1.7, 4, 0.6, 0.6), 0.35, 0.75)
    N.link(N.math("ADD", N.math("MULTIPLY", N.math("MULTIPLY", s, e), dirt * 2.2), dirt * 0.35), b.inputs[0])
    N.link(a.outputs[0], b.inputs[1])
    N.link(df.outputs[0], b.inputs[2])
    N.link(b.outputs[0], out.inputs[0])
    return m


# ---------- 牆 ----------
def wallmesh(name, flat, a, b, line, t, z0, z1, holes, plus, minus, edge=None, cap=None):
    """一道牆，挖好洞。plus 是朝 +y（或 +x）那面的材質，minus 是另一面，edge 是洞裡面的側邊，cap 是牆的兩頭"""
    U = sorted({a, b, *(u for h in holes for u in h["span"] if a < u < b)})
    Z = sorted({z0, z1, *(z for h in holes for z in h["z"] if z0 < z < z1)})
    hole = lambda u, z: any(h["span"][0] < u < h["span"][1] and h["z"][0] - 1e-6 < z < h["z"][1] for h in holes)
    solid = [[not hole((U[i] + U[i + 1]) / 2, (Z[j] + Z[j + 1]) / 2) for j in range(len(Z) - 1)] for i in range(len(U) - 1)]
    V, F, MI, idx = [], [], [], {}

    def vert(i, j, s):
        k = (i, j, s)
        if k not in idx:
            idx[k] = len(V)
            V.append((U[i], line + s * t / 2, Z[j]) if flat else (line + s * t / 2, U[i], Z[j]))
        return idx[k]
    at = lambda i, j: 0 <= i < len(U) - 1 and 0 <= j < len(Z) - 1 and solid[i][j]
    for i in range(len(U) - 1):
        for j in range(len(Z) - 1):
            if not solid[i][j]:
                continue
            for s, mi in ((1, 0), (-1, 1)):
                F.append((vert(i, j, s), vert(i + 1, j, s), vert(i + 1, j + 1, s), vert(i, j + 1, s)))
                MI.append(mi)
            for di, dj, p, q in ((-1, 0, (i, j), (i, j + 1)), (1, 0, (i + 1, j), (i + 1, j + 1)), (0, -1, (i, j), (i + 1, j)), (0, 1, (i, j + 1), (i + 1, j + 1))):
                if not at(i + di, j + dj):
                    F.append((vert(*p, 1), vert(*q, 1), vert(*q, -1), vert(*p, -1)))
                    MI.append(3 if di and i + di in (-1, len(U) - 1) else 2)
    ob = new(name, V, F)
    for mm in (plus, minus, edge or plus, cap or minus):
        ob.data.materials.append(mm)
    ob.data.polygons.foreach_set("material_index", MI)
    ob.data.update()
    return ob


def fr(flat, line):
    """牆上的座標換成空間座標：(沿著牆 u, 離牆中心 n, 高度 z)"""
    return (lambda u, n, z: (u, line + n, z)) if flat else (lambda u, n, z: (line + n, u, z))


def bar(name, P, flat, u, n, z, su, sn, sz, mat, r=0.002):
    return box(name, P(u, n, z), (su, sn, sz) if flat else (sn, su, sz), mat, r=r, seg=1)


def pane(name, P, u0, u1, n, z0, z1, mat):
    return new(name, [P(u0, n, z0), P(u1, n, z0), P(u1, n, z1), P(u0, n, z1)], [(0, 1, 2, 3)], mat)


def window(flat, line, t, h, frame, gl, slid=None, latch=None, screen=None, side=1, name="窗框"):
    """鋁窗：外框、橫料、一扇一扇前後錯開的滑軌窗。slid 哪一扇拉開了 {第幾扇: 拉開幾成}；screen 裝紗窗的是哪一扇；side 房間在哪一邊"""
    P = fr(flat, line)
    (u0, u1), (z0, z1), n = h["span"], h["z"], h.get("panes") or 1
    f = 0.036
    out = [bar(name, P, flat, (u0 + u1) / 2, 0, z0 + f / 2, u1 - u0, 0.1, f, frame), bar(name, P, flat, (u0 + u1) / 2, 0, z1 - f / 2, u1 - u0, 0.1, f, frame)]
    for u in (u0 + f / 2, u1 - f / 2):
        out.append(bar(name, P, flat, u, 0, (z0 + z1) / 2, f, 0.0985, z1 - z0 - 2 * f, frame))
    rows, lo = [], z0 + f
    for b in sorted(h.get("bars") or []):
        out.append(bar(name, P, flat, (u0 + u1) / 2, 0, b, u1 - u0 - 2 * f, 0.09, 0.05, frame))
        rows.append((lo, b - 0.025))
        lo = b + 0.025
    rows.append((lo, z1 - f))
    s, dp = 0.042, 0.026
    for ri, (a, b) in enumerate(rows):
        W = (u1 - u0 - 2 * f + s * 0.9 * (n - 1)) / n
        for i in range(n):
            u = u0 + f + i * (W - s * 0.9)
            tr = (0.017 if i % 2 else -0.017) if n > 1 else 0
            if ri == 0 and slid and i in slid:                   # 拉開：往旁邊那扇的方向滑
                u += (W - s * 0.9) * slid[i]
            for uu, w2 in ((u + s / 2, s), (u + W - s / 2, s)):
                out.append(bar("窗扇", P, flat, uu, tr, (a + b) / 2, w2, dp, b - a - 0.004, frame))
            for zz, hh in ((a + 0.03, 0.055), (b - 0.022, 0.04)):
                out.append(bar("窗扇", P, flat, u + W / 2, tr, zz, W - 2 * s, dp - 0.002, hh, frame))
            out.append(pane("玻璃", P, u + s * 0.8, u + W - s * 0.8, tr, a + 0.05, b - 0.036, gl))
            if ri == 0 and n > 1 and i < n - 1 and latch:          # 月牙鎖
                q = P(u + W - s / 2, side * 0.034, (a + b) / 2 - 0.12)
                out.append(rod("窗鎖", tuple(np.array(q) - np.array(P(0, 0.012, 0)) + np.array(P(0, 0, 0))), tuple(np.array(q) + np.array(P(0, 0.012, 0)) - np.array(P(0, 0, 0))), 0.017, latch, 20))
                out.append(bar("窗鎖", P, flat, u + W - s / 2, side * 0.04, (a + b) / 2 - 0.09, 0.012, 0.012, 0.055, latch))
    if screen is not None:                                      # 紗窗：灰灰一層，推到一邊
        W = (u1 - u0 - 2 * f) / n
        u = u0 + f + screen * W
        a, b = rows[0]
        net = kit.MATS.get("紗網") or netmat()
        for uu in (u + 0.012, u + W - 0.012):
            out.append(bar("紗窗", P, flat, uu, -side * 0.046, (a + b) / 2, 0.024, 0.012, b - a, frame))
        for zz in (a + 0.012, b - 0.012):
            out.append(bar("紗窗", P, flat, u + W / 2, -side * 0.046, zz, W - 0.048, 0.012, 0.024, frame))
        out.append(pane("紗網", P, u + 0.02, u + W - 0.02, -side * 0.046, a + 0.02, b - 0.02, net))
    return out


def netmat():
    m = bpy.data.materials.new("紗網")
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    N = Nodes(t)
    out, tr, df, mx = N.add("ShaderNodeOutputMaterial"), N.add("ShaderNodeBsdfTransparent"), N.add("ShaderNodeBsdfDiffuse"), N.add("ShaderNodeMixShader")
    df.inputs[0].default_value = (0.09, 0.1, 0.1, 1)
    mx.inputs[0].default_value = 0.42
    N.link(tr.outputs[0], mx.inputs[1])
    N.link(df.outputs[0], mx.inputs[2])
    N.link(mx.outputs[0], out.inputs[0])
    kit.MATS["紗網"] = m
    return m


def frame_of(flat, line, t, h, mat, wide=0.05, deep=None, name="門框", sill=None):
    """門框：三邊包起來，凸出牆面一點點"""
    P = fr(flat, line)
    (u0, u1), (z0, z1) = h["span"], h["z"]
    d = deep or t + 0.024
    out = []
    for u in (u0 + wide / 2, u1 - wide / 2):
        out.append(bar(name, P, flat, u, 0, (z0 + z1 - wide) / 2, wide, d, z1 - z0 - wide, mat, 0.003))
    out.append(bar(name, P, flat, (u0 + u1) / 2, 0, z1 - wide / 2, u1 - u0, d, wide, mat, 0.003))
    if sill:
        out.append(bar("門檻", P, flat, (u0 + u1) / 2, 0, z0 + 0.006, u1 - u0 - 2 * wide, t + 0.03, 0.012, sill, 0.003))
    return out


def leaves(flat, line, t, h, wall_side=1):
    """門片在三種燈光各開幾度：[(哪幾種燈光, 門片資料, 鉸鏈的位置, 轉幾度, 寬, 高)]。算法跟 app/sets.js 一樣"""
    (u0, u1), (z0, z1) = h["span"], h["z"]
    f = h.get("frame", 0.045)
    out = []
    ls = h.get("leaf") or []
    for s in ls if isinstance(ls, list) else [ls]:
        by = {}
        for l in LIGHTS:
            by.setdefault(both(s.get("open") or 0, l) or 0, []).append(l)
        for deg, ll in by.items():
            hi, sd = s.get("hinge") == "hi", s.get("side") or 1
            wide = (u1 - u0 - 2 * f) * (0.5 if s.get("half") else 1) - 0.01
            a, d = math.radians(deg), -1 if hi else 1
            along, away = math.cos(a) * d, math.sin(a) * sd
            u = u1 - f if hi else u0 + f
            n0 = sd * t / 2 if deg else 0
            pos = (u, line + n0) if flat else (line + n0, u)
            turn = math.degrees(math.atan2(away, along) if flat else math.atan2(along, away))
            out.append((ll, s, (*pos, z0 + 0.005), turn, wide, z1 - z0 - f - 0.01))
    return out


# ---------- 天光 ----------
SKY = {                                                         # 天空多亮、什麼顏色；太陽的顏色、多強、從哪裡來（方位、仰角）。1 單位大約 350 尼特
    "L1": dict(sky=(0.80, 0.90, 1.0), power=16.0, sun=(1.0, 0.93, 0.82), sunp=150.0, az=-62, el=52, soft=1.2),
    "L2": dict(sky=(0.62, 0.66, 0.86), power=3.0, sun=(1.0, 0.56, 0.26), sunp=34.0, az=-78, el=13, soft=2.0),
    "L3": dict(sky=(0.30, 0.36, 0.55), power=0.012, sun=(0.6, 0.7, 1.0), sunp=0.0, az=0, el=40, soft=2.0),
}


def daylight(light, sky=None):
    """天空和太陽。az 是太陽在哪個方向（0 是 +y、90 是 +x），el 是多高"""
    q = {**SKY[light], **(sky or {}).get(light, {})}
    sc = bpy.context.scene
    if sc.world is None:
        sc.world = bpy.data.worlds.new("天空")
    sc.world.use_nodes = True
    t = sc.world.node_tree
    t.nodes.clear()
    N = Nodes(t)
    out, bg, co, s = N.add("ShaderNodeOutputWorld"), N.add("ShaderNodeBackground"), N.add("ShaderNodeTexCoord"), N.add("ShaderNodeSeparateXYZ")
    N.link(co.outputs["Generated"], s.inputs[0])
    up = N.ramp(s.outputs[2], -0.05, 0.6)
    N.link(N.mix(up, tuple(v * 0.5 + 0.5 for v in q["sky"]), q["sky"]), bg.inputs[0])
    N.link(N.math("MULTIPLY", N.ramp(s.outputs[2], -0.25, 0.02, 0.18, 1.0), q["power"]), bg.inputs[1])
    N.link(bg.outputs[0], out.inputs[0])
    ob = bpy.data.objects.get("太陽")
    if ob is None:
        ob = bpy.data.objects.new("太陽", bpy.data.lights.new("太陽", "SUN"))
        sc.collection.objects.link(ob)
    a, e = math.radians(q["az"]), math.radians(q["el"])
    d = Vector((-math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), -math.sin(e)))
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    ob.data.color, ob.data.energy, ob.data.angle = q["sun"], q["sunp"], math.radians(q["soft"])
    ob.hide_render = q["sunp"] <= 0


def portal(P, u0, u1, z0, z1, n, into):
    """告訴算圖程式「光從這個窗戶進來」，雜點少很多。into 是房間在哪個方向"""
    L = bpy.data.lights.new("採光窗", "AREA")
    L.shape, L.size, L.size_y = "RECTANGLE", abs(u1 - u0), abs(z1 - z0)
    L.cycles.is_portal = True
    ob = bpy.data.objects.new("採光窗", L)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = P((u0 + u1) / 2, n, (z0 + z1) / 2)
    ob.rotation_euler = Vector(into).to_track_quat("-Z", "Z").to_euler()
    return ob


# ---------- 窗外 ----------
def veil(at, w, h, turn, lights, keep):
    """半夜掛在窗戶外面的一片：從鏡頭看出去只剩 keep 這麼亮，照進來的光一點都不擋。屋裡暗、曝光拉高的時候，窗外的夜空才不會亮得像清晨。
    keep 給三個數字就是紅綠藍各剩多少：天色暗了，樹不會還那麼綠"""
    keep = tuple(keep) if isinstance(keep, (tuple, list)) else (keep,) * 3
    m = kit.MATS.get(f"夜色{keep}")
    if m is None:
        m = kit.MATS[f"夜色{keep}"] = bpy.data.materials.new(f"夜色{keep}")
        m.use_nodes = True
        t = m.node_tree
        t.nodes.clear()
        N = Nodes(t)
        tr = N.add("ShaderNodeBsdfTransparent")
        N.link(N.mix(N.add("ShaderNodeLightPath").outputs["Is Camera Ray"], (1.0, 1.0, 1.0), keep), tr.inputs[0])
        N.link(tr.outputs[0], N.add("ShaderNodeOutputMaterial").inputs[0])
    ob = kit.new("夜色", [(-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2)], [(0, 1, 2, 3)], m)
    ob.location, ob.rotation_euler = at, (0, 0, math.radians(turn))
    ob["only"] = ",".join(lights)
    return ob


def leafmat(name, tex, tint=(1, 1, 1), light=0.5):
    if name in kit.MATS:
        return kit.MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    kit.MATS[name] = m
    N = Nodes(t)
    out, co = N.add("ShaderNodeOutputMaterial"), N.add("ShaderNodeTexCoord")
    c, a = N.add("ShaderNodeTexImage", image=kit.image(tex, "Color", True)), N.add("ShaderNodeTexImage", image=kit.image(tex, "Opacity"))
    N.link(co.outputs["UV"], c.inputs[0])
    N.link(co.outputs["UV"], a.inputs[0])
    deep = N.math("SUBTRACT", 1.0, N.math("MULTIPLY", N.add("ShaderNodeAttribute", attribute_name="深淺").outputs["Fac"], 0.85))      # 每片葉子深淺不一樣，沒寫的就照原色
    col = N.mix(1.0, N.mix(1.0, c.outputs[0], tint, "MULTIPLY"), deep, "MULTIPLY")
    df, tl, gl, tr = N.add("ShaderNodeBsdfDiffuse"), N.add("ShaderNodeBsdfTranslucent"), N.add("ShaderNodeBsdfGlossy", i_Roughness=0.5), N.add("ShaderNodeBsdfTransparent")
    N.link(col, df.inputs[0])
    N.link(col, tl.inputs[0])
    x, y, z = N.add("ShaderNodeMixShader"), N.add("ShaderNodeMixShader"), N.add("ShaderNodeMixShader")
    x.inputs[0].default_value, y.inputs[0].default_value = light, 0.04
    N.link(df.outputs[0], x.inputs[1])
    N.link(tl.outputs[0], x.inputs[2])
    N.link(x.outputs[0], y.inputs[1])
    N.link(gl.outputs[0], y.inputs[2])
    N.link(N.math("GREATER_THAN", a.outputs[0], 0.5), z.inputs[0])
    N.link(tr.outputs[0], z.inputs[1])
    N.link(y.outputs[0], z.inputs[2])
    N.link(z.outputs[0], out.inputs[0])
    return m


def tree(at, size, seed=1, n=5200, leaf=0.085, tex="LeafSet024", tint=(0.33, 0.35, 0.54), trunk=True):
    """窗外的樹：n 小把葉子，中間鬆、外圍密，底下露一點樹幹。一片葉子一個方向，大多朝天；整把用同一張九片的貼圖卡，近看會變成一排一排的圓點。
    越裡面的葉子越暗，樹才有裡外，不會每片都一樣亮"""
    g, q = random.Random(seed), np.random.default_rng(seed)
    lumps = np.array([(g.uniform(-0.55, 0.55), g.uniform(-0.55, 0.55), g.uniform(-0.45, 0.6), g.uniform(0.38, 0.62)) for _ in range(9)])

    def unit(v):
        return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)
    k, d = q.integers(0, len(lumps), n), unit(q.normal(size=(n, 3)))
    far = q.random((n, 1)) ** 0.42                             # 離那一團的中心多遠，1 是最外面
    c = (lumps[k, :3] + d * lumps[k, 3:] * far) * np.array(size) / 2
    m = n * 9
    d, p = np.repeat(d, 9, 0), np.repeat(c, 9, 0) + q.normal(0, 0.085, (m, 3))
    nrm = unit(d * 0.45 + q.normal(0, 0.5, (m, 3)) + np.array([0, 0, 0.65]))
    a = unit(np.cross(nrm, unit(q.normal(size=(m, 3)))))
    s = leaf * q.uniform(0.62, 1.15, (m, 1)) / 2
    a, b = a * s, np.cross(nrm, a) * s
    V = np.stack([p - a - b, p + a - b, p + a + b, p - a + b], 1).reshape(-1, 3)
    cell = np.stack([q.integers(0, 3, m), q.integers(0, 3, m)], 1)[:, None]                      # 貼圖是三排三片，一片葉子用一格
    uv = (cell + np.array([[0, 0], [1, 0], [1, 1], [0, 1]])) / 3
    me = bpy.data.meshes.new("樹葉")
    me.from_pydata(V.tolist(), [], np.arange(m * 4).reshape(-1, 4).tolist())
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv.astype(np.float32).ravel())
    me.attributes.new("深淺", "FLOAT", "FACE").data.foreach_set("value", np.clip(1.5 * (1 - np.repeat(far[:, 0], 9)) + 0.6 * q.random(m) ** 1.6, 0, 1).astype(np.float32))
    ob = bpy.data.objects.new("窗外的樹", me)
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(leafmat("樹葉" + tex, tex, tint, 0.4))
    ob.location = at
    out = [ob]
    if trunk:
        bark = surface("樹皮", "#5b5043", rough=(0.8, 0.95), dirt=0.4, soft=0.01)
        lo = at[2] - size[2] * 0.5
        out.append(rod("樹幹", (at[0], at[1], lo - 6), (at[0] + 0.1, at[1], at[2]), 0.16, bark, 14, r2=0.09))
        for x, y, z, _ in lumps[:6]:                       # 樹枝都通到一團葉子裡，不會有禿的伸在外面
            out.append(rod("樹枝", (at[0], at[1], lo + g.uniform(0.2, 1.0)), (at[0] + x * size[0] * 0.42, at[1] + y * size[1] * 0.42, at[2] + z * size[2] * 0.42), 0.06, bark, 10, r2=0.02))
    return out


# ---------- 燈 ----------
def lit(name, color, power, dim=None):
    """會亮的面。power 是 {"L1": 多亮, "L2": …}，沒寫的時段就是關著。1 大約 350 尼特"""
    m = kit.glow(name, color if isinstance(color, tuple) else (1, 1, 1), 1.0, dim=dim)
    m["lit"] = json.dumps({l: float(power.get(l, 0)) for l in LIGHTS})
    if isinstance(color, dict):                                 # 每種時段顏色不一樣（傍晚的窗戶是橘的）
        m["hue"] = json.dumps({l: list(color.get(l, (1, 1, 1))) for l in LIGHTS})
    return m


def on(lights, power, **other):
    """這幾種時段亮著，一樣亮"""
    return {**{l: power for l in lights}, **other}


def tube_lamp(at, turn, lights, k=5200, L=1.2, twin=True, name="日光燈", hood=True, power=30.0, dead=None, warm=None):
    """日光燈：白鐵皮燈座、反光片、兩管燈管、燈管兩頭的燈腳。dead 是壞掉不亮的那一管；warm 是後來換的、顏色不一樣的那一管"""
    wh = surface("燈座白鐵", "#c9c7bf", rough=(0.35, 0.55), dirt=0.25, spots=0.2)
    pl = surface("燈腳", "#d8d5cb", rough=(0.4, 0.55), dirt=0.2)
    cap = surface("燈帽", "#a9aaa8", rough=(0.25, 0.4), metal=1)

    def body():
        out = []
        if hood:
            q = L / 2 + 0.03
            V = [(x, y, z) for x, z in ((-0.15, -0.012), (-0.045, 0.018), (0.045, 0.018), (0.15, -0.012)) for y in (-q, q)]
            o = new("燈罩", V, [(0, 1, 3, 2), (2, 3, 5, 4), (4, 5, 7, 6)], wh)
            o.modifiers.new("t", "SOLIDIFY").thickness = 0.0012
            out.append(o)
        out.append(box("燈座", (0, 0, 0.0), (0.075, L + 0.03, 0.042), wh, r=0.004))
        for x in ((-0.07, 0.07) if twin else (0,)):
            for y in (-1, 1):
                out.append(box("燈腳", (x, y * (L / 2 - 0.004), -0.03), (0.026, 0.014, 0.05), pl, r=0.004))
                out.append(rod("燈腳", (x, y * (L / 2 - 0.012), -0.045), (x, y * (L / 2 - 0.036), -0.045), 0.0128, cap, 20))
        return kit.group(name, out)
    out = stamp(("tube", L, twin, hood), body, at, turn)
    a = math.radians(turn)
    for i, x in enumerate((-0.07, 0.07) if twin else (0,)):
        kk = warm if warm and i else k
        if dead == i:
            g = lit("暗的燈管", kelvin(k), {})
        else:
            ends = lambda N, v: N.ramp(N.math("ABSOLUTE", sep3(N, v)[2]), L / 2 - 0.12, L / 2 - 0.04, 1.0, 0.55)     # 燈管兩頭用久了會發黑
            g = lit(f"燈管{kk}{L}{power}" + "".join(lights), kelvin(kk), on(lights, power), ends)
        o = stamp(("lamp", L, g.name), lambda: upright("燈管", L - 0.072, 0.0127, g), (at[0] + x * math.cos(a), at[1] + x * math.sin(a), at[2] - 0.045), turn, tilt=(90, 0))
        out += o
    return out


def sep3(N, v):
    s = N.add("ShaderNodeSeparateXYZ")
    N.link(v, s.inputs[0])
    return s.outputs


def upright(name, L, r, mat):
    """直的圓管，中心在原點"""
    return kit.lathe(name, [(0, -L / 2), (r, -L / 2), (r, L / 2), (0, L / 2)], (0, 0, 0), mat, 20)


def panel_lamp(at, w, d, lights, k=4600, name="平板燈", power=22.0):
    """嵌在輕鋼架裡的平板燈"""
    wh = surface("燈框白", "#d4d2ca", rough=(0.35, 0.5), dirt=0.1)

    def body():
        out = [box("燈框", (sx * (w / 2 - 0.008), 0, -0.004), (0.016, d, 0.012), wh, r=0.002) for sx in (-1, 1)]
        out += [box("燈框", (0, sy * (d / 2 - 0.008), -0.004), (w - 0.032, 0.016, 0.012), wh, r=0.002) for sy in (-1, 1)]
        return kit.group("燈框", out)
    g = lit(f"平板燈{k}{power}" + "".join(lights), kelvin(k), on(lights, power))
    q, e = w / 2 - 0.016, d / 2 - 0.016
    return stamp(("panel", w, d), body, at) + stamp(("panelglow", w, d, g.name), lambda: new(name, [(-q, -e, -0.006), (q, -e, -0.006), (q, e, -0.006), (-q, e, -0.006)], [(3, 2, 1, 0)], g), at)


# ---------- 照尺寸表蓋出房子 ----------
def shell(S, skin):
    """地板、天花板、牆、窗、門。skin 說每一塊長什麼樣：
    floor、ceil：房間編號 → 材質；wall(w) → (朝 + 那面, 朝 - 那面, 洞裡面, 牆的兩頭)；hole(w, h) → 這個洞怎麼做；doors：門的名字 → 做門的函數；
    stretch：名字 → (從哪, 到哪)，看得到盡頭的走廊要拉長；fill：霧面玻璃的名字 → 每種時段多亮；portal(w, h) → 光從這裡進來的話，房間在哪個方向"""
    out = []
    far = skin.get("stretch", {})
    for r in S["rooms"]:
        (x0, x1), (y0, y1) = far.get(r["id"], (r["x"], r["y"]))
        m = skin["floor"].get(r["id"])
        if m:
            z = r.get("z", 0)
            out.append(new("地板", [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [(0, 1, 2, 3)], m))
        m = skin["ceil"].get(r["id"])
        if m and r.get("h"):
            e, z = 0.06, r["h"]
            out.append(new("天花板", [(x0 - e, y0 - e, z), (x1 + e, y0 - e, z), (x1 + e, y1 + e, z), (x0 - e, y1 + e, z)], [(3, 2, 1, 0)], m))
    for w in S["walls"]:
        mats = skin["wall"](w)
        if not mats:
            continue
        flat = isinstance(w["x"], list)
        a, b = far.get(w["name"], w["x"] if flat else w["y"])
        line, z0 = w["y"] if flat else w["x"], w.get("z", 0)
        hs = w.get("holes") or []
        ob = wallmesh(w["name"], flat, a, b, line, w["t"], z0, z0 + w["h"], hs, *mats)
        out.append(ob)
        for h in hs:
            q = skin["hole"](w, h) or {}
            got = q["make"](flat, line, w["t"], h) if q.get("make") else []
            if q.get("window"):
                got += window(flat, line, w["t"], h, **q["window"])
            if q.get("frame"):
                got += frame_of(flat, line, w["t"], h, **q["frame"])
            if h.get("fill") is not None and h.get("fillname") in skin.get("fill", {}):
                P, f = fr(flat, line), 0.03
                got.append(pane(h["fillname"], P, h["span"][0] + f, h["span"][1] - f, q.get("deep", 0.0), h["z"][0] + f, h["z"][1] - f, skin["fill"][h["fillname"]]))
            if q.get("portal"):
                portal(fr(flat, line), *h["span"], *h["z"], q["portal"][0], q["portal"][1])
            for ll, leaf, at, turn, wide, tall in leaves(flat, line, w["t"], h):
                f = skin["doors"].get(leaf.get("name", "門"))
                if not f:
                    continue
                for o in stamp(("door", leaf.get("name"), leaf.get("hinge"), leaf.get("side"), round(wide, 3), round(tall, 3)), lambda: f(wide, tall, leaf), at, turn):
                    if len(ll) < 3:
                        o["only"] = ",".join(ll)
                    got.append(o)
            if w.get("only"):
                for o in got:
                    o["only"] = ",".join(w["only"])
            out += got
        if w.get("hide"):
            for o in out[out.index(ob):]:
                o["hide"] = ",".join(w["hide"])
    return out


def frosted(name, power, color=None, low=0.55, spots=0.5):
    """霧面玻璃：外面的光透進來是一片柔柔的亮，上面亮下面暗，還有外面樹和房子糊掉的影子"""
    def dim(N, v):
        p = N.add("ShaderNodeNewGeometry").outputs["Position"]
        n = N.ramp(N.noise(p, 1.9, 4, 0.55, 0.5), 0.3, 0.72, 1 - spots, 1.0)
        fine = N.ramp(N.noise(p, 160, 2, 0.6), 0.3, 0.7, 0.93, 1.05)
        return N.math("MULTIPLY", N.math("MULTIPLY", n, fine), N.ramp(sep3(N, p)[2], low, low + 0.9, 0.7, 1.0))
    return lit(name, color or (1, 1, 1), power, dim)

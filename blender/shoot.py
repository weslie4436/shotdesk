"""蓋好之後拍照。九個機位乘三種燈光，不開視窗。

  blender -b -P shoot.py -- --out 資料夾 --stuff 材質資料夾 [--cams A,B] [--lights L1,L2] [--big]

這裡只存「感光元件收到的光」，還不是照片。曝光、白平衡、噪點是 phone.py 的事，要改樣子不用重算。
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bpy
import numpy as np
from mathutils import Vector

import build
import table

# 每一種光有多亮。照實際燈具的亮度排比例：平板燈約 8,800 尼特當 25，電視在棚裡都會調暗，0.2，不然拍起來整片死白
POWER = {"主燈": 25.0, "補燈": 9.0, "背光": 130.0, "螢幕": 0.2, "小螢幕": 0.25, "日光燈": 30.0, "更衣室": 12.0, "燈泡": 20.0, "錄影": 4.0, "一直": 1.6}
STATE = {
    "L1": {"日光燈": 0.0},
    "L2": {"主燈": 0.5, "補燈": 0.0, "背光": 0.0, "錄影": 0.0, "螢幕": 0.6, "小螢幕": 0.7},
    "L3": {"主燈": 0.0, "補燈": 0.0, "背光": 0.0, "螢幕": 0.0, "小螢幕": 0.0, "燈泡": 0.0, "錄影": 0.0},
}


DOOR = ("C",)                                                    # 看得到更衣室拉門的機位：門開、門關各量一次距離


def args():
    a = argparse.ArgumentParser()
    a.add_argument("--out", required=True)
    a.add_argument("--stuff", required=True)
    a.add_argument("--cache", default="")
    a.add_argument("--cams", default="")
    a.add_argument("--lights", default="L1,L2,L3")
    a.add_argument("--extra", default="0", help="0 今天要穿的外套不在，1 還掛著，01 兩種都拍")
    a.add_argument("--big", action="store_true", help="960×1728，不加就是 480×864")
    a.add_argument("--samples", type=int, default=0)
    a.add_argument("--only", default="", help="只蓋名字符合的東西，試做用")
    a.add_argument("--crop", default="", help="只算一塊，試做用：左,上,右,下，都是 0 到 1")
    a.add_argument("--no-plate", action="store_true")
    a.add_argument("--no-depth", action="store_true")
    a.add_argument("--again", action="store_true", help="已經有的也重拍")
    v = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    return a.parse_args(v)


def camera(c, depth=False):
    """跟分鏡桌灰模同一套算法：長邊當 36 mm"""
    sc = bpy.context.scene
    ob = bpy.data.objects.get("機位") or bpy.data.objects.new("機位", bpy.data.cameras.new("機位"))
    if ob.name not in sc.collection.objects:
        sc.collection.objects.link(ob)
    d = ob.data
    d.sensor_fit, d.sensor_height, d.sensor_width, d.lens = "VERTICAL", 36, 36, c["mm"]
    d.clip_start, d.clip_end = 0.02, 50
    ob.location = c["pos"]
    ob.rotation_euler = (Vector(c["look"]) - Vector(c["pos"])).to_track_quat("-Z", "Y").to_euler()
    d.dof.use_dof = not depth                                    # 手機的景深很深，只有很近的東西會糊一點
    d.dof.focus_distance = (Vector(c["look"]) - Vector(c["pos"])).length
    d.dof.aperture_fstop = 10
    sc.camera = ob
    return ob


def state(cam, light, extra):
    """哪些東西在、哪些燈亮"""
    for o in bpy.data.objects:
        if o.name == "機位":
            continue
        off = (o.get("only") and light not in o["only"].split(",")) or (o.get("hide") and cam in o["hide"].split(",")) or (o.get("extra") and not extra)
        o.hide_render = bool(off)
    for o in bpy.data.objects:
        g = o.get("glow")
        if isinstance(g, str):
            for s in o.material_slots:
                n = s.material.node_tree.nodes.get("power")
                if n:
                    n.outputs[0].default_value = POWER[g] * STATE[light].get(g, 1.0)


def setup(w, h, samples):
    sc = bpy.context.scene
    r = sc.render
    r.engine = "CYCLES"
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
    r.image_settings.file_format = "OPEN_EXR"
    r.image_settings.color_mode = "RGB"
    r.image_settings.color_depth = "32"
    r.use_persistent_data = True                                 # 同一個棚換機位，不用每次重新準備
    r.threads_mode = "AUTO"
    c = sc.cycles
    c.samples = samples
    c.use_adaptive_sampling, c.adaptive_threshold = True, 0.015
    c.use_denoising, c.denoiser = True, "OPENIMAGEDENOISE"
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.transparent_max_bounces = 10, 5, 4, 8, 12
    c.sample_clamp_indirect, c.sample_clamp_direct = 4.0, 0.0
    c.caustics_reflective = c.caustics_refractive = False
    c.blur_glossy = 0.6
    if sc.world is None:
        sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    b = sc.world.node_tree.nodes.get("Background")
    if b:
        b.inputs[1].default_value = 0.0                              # 沒有窗戶，外面是黑的


def crop(box):
    """只算畫面的一塊，看細節用。平常不用"""
    r = bpy.context.scene.render
    x0, y0, x1, y1 = (float(v) for v in box.split(","))
    r.use_border = r.use_crop_to_border = True
    r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = x0, x1, 1 - y1, 1 - y0


def grab(path):
    """算完的圖讀回來，存成數字"""
    im = bpy.data.images.load(path)
    im.colorspace_settings.name = "Non-Color"
    w, h = im.size
    a = np.empty(w * h * im.channels, dtype=np.float32)
    im.pixels.foreach_get(a)
    a = a.reshape(h, w, im.channels)[::-1, :, :3].copy()
    bpy.data.images.remove(im)
    os.remove(path)
    return a


def shoot(out):
    """算一張。算到一半斷掉不會留下壞檔"""
    sc = bpy.context.scene
    tmp = out + ".tmp.exr"
    sc.render.filepath = tmp
    bpy.ops.render.render(write_still=True)
    a = grab(tmp)
    np.save(out + ".part.npy", a.astype(np.float16) if out.endswith(".light") else a.astype(np.float32))
    os.replace(out + ".part.npy", out + ".npy")
    return a


def ids():
    """每件東西一個號碼，挑擋在前面的東西用"""
    got = {}
    for o in sorted((o for o in bpy.data.objects if o.type in ("MESH", "CURVE")), key=lambda o: o.name):
        o.pass_index = len(got) + 1
        got[o.pass_index] = {"name": o.get("part") or o.name.split(".")[0], "room": o.get("room", "hall"), "prop": bool(o.get("part"))}
    return got


def ruler():
    """量距離用的材質：紅色＝離鏡頭多遠（公尺），綠色＝東西的號碼"""
    m = bpy.data.materials.get("量距離") or bpy.data.materials.new("量距離")
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    add = t.nodes.new
    out, e, c, d, o = add("ShaderNodeOutputMaterial"), add("ShaderNodeEmission"), add("ShaderNodeCombineColor"), add("ShaderNodeCameraData"), add("ShaderNodeObjectInfo")
    t.links.new(d.outputs["View Z Depth"], c.inputs[0])
    t.links.new(o.outputs["Object Index"], c.inputs[1])
    t.links.new(c.outputs[0], e.inputs[0])
    t.links.new(e.outputs[0], out.inputs[0])
    return m


def measure(c, light, extra, w, h, out):
    sc = bpy.context.scene
    state(c["id"], light, extra)
    camera(c, True)
    vl, cy = bpy.context.view_layer, sc.cycles
    was = (cy.samples, cy.use_denoising, cy.use_adaptive_sampling, cy.pixel_filter_type, cy.filter_width, cy.max_bounces, cy.sample_clamp_indirect)
    vl.material_override = ruler()
    cy.samples, cy.use_denoising, cy.use_adaptive_sampling, cy.pixel_filter_type, cy.filter_width, cy.max_bounces, cy.sample_clamp_indirect = 1, False, False, "BOX", 0.01, 0, 0
    try:
        return shoot(out)
    finally:
        vl.material_override = None
        cy.samples, cy.use_denoising, cy.use_adaptive_sampling, cy.pixel_filter_type, cy.filter_width, cy.max_bounces, cy.sample_clamp_indirect = was


def jobs(S, A):
    """要拍哪些：棚裡七個機位各三種燈；更衣室的燈泡只有開和關，外套在不在各一張"""
    want = [x for x in A.cams.split(",") if x]
    lights = A.lights.split(",")
    side_l = {"L1": "L2", "L2": "L2", "L3": "L3"}                     # 更衣室：播出中跟開播前一樣，燈泡都亮著
    seen = []
    for c in S["cams"]:
        if want and c["id"] not in want:
            continue
        side = c.get("room") == "side"
        for l in lights:
            for e in (A.extra if side else "0"):
                j = (c["id"], side_l[l] if side else l, e == "1")
                if j not in seen:
                    seen.append(j)
    return seen


def main():
    A = args()
    S = table.spec()
    os.makedirs(A.out, exist_ok=True)
    w, h = (960, 1728) if A.big else (480, 864)
    t = time.time()
    miss = build.build(S, A.stuff, A.cache or os.path.join(A.out, "cache"), A.only or None)
    print(f"蓋好了，{len(bpy.data.objects)} 個東西，{time.time() - t:.0f} 秒" + (f"；還沒教怎麼做的先放方塊：{miss}" if miss else ""), flush=True)
    setup(w, h, A.samples or (48 if A.big else 96))
    if A.crop:
        crop(A.crop)
    tab = ids()
    json.dump(tab, open(os.path.join(A.out, "ids.json"), "w", encoding="utf-8"), ensure_ascii=False)
    cams = {c["id"]: c for c in S["cams"]}
    done_z = set()
    for cam, light, extra in jobs(S, A):
        c = cams[cam]
        tail = "_x" if extra else ""
        out = os.path.join(A.out, f"{cam}_{light}{tail}.light")
        if not A.no_plate and (A.again or not os.path.exists(out + ".npy")):
            t = time.time()
            state(cam, light, extra)
            camera(c)
            shoot(out)
            print(f"{cam} {light}{tail} 算好，{time.time() - t:.0f} 秒", flush=True)
        door = "shut" if light == "L1" and cam in DOOR else "open"      # 看不到門的機位，門開門關量出來一樣，只量一次
        z = os.path.join(A.out, f"{cam}_{door}{tail}.far")
        if not A.no_depth and z not in done_z and (A.again or not os.path.exists(z + ".npy")):
            measure(c, light, extra, w, h, z)
        done_z.add(z)
    print("全部好了", flush=True)


if __name__ == "__main__":
    main()

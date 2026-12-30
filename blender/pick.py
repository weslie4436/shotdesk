"""照片裡有一塊怪怪的，問它是什麼：把場景蓋起來，從那個機位往那一點看出去，一路穿過去列出打到的東西。

    python pick.py --stuff 材質資料夾 SET51 A3 0.42,0.46 0.25,0.47      兩個數字是從左上角算起，橫的、直的各佔畫面幾成

一個場景蓋一兩分鐘。每一點列五層，最前面那個就是照片上看到的（玻璃也算一層）。
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--stuff", required=True)
    a.add_argument("which")
    a.add_argument("cam")
    a.add_argument("at", nargs="+")
    a.add_argument("--light", default="L1")
    A = a.parse_args()
    import bpy
    import sets
    import shoot
    B = sets.book()
    S = next(s for s in B["sets"] if s["id"] == A.which)
    cam = next(c for c in S["cams"] if c["id"] == A.cam)
    sets.build(S, B, A.stuff)
    sets.state(S, A.cam, A.light)
    for o in bpy.data.objects:                                     # 找東西的功能看的是「畫面上有沒有」，不是「拍不拍」，兩個對齊
        o.hide_viewport = o.hide_render
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = 480, 864
    shoot.camera(cam)
    c = sc.camera
    bpy.context.view_layer.update()
    dg, M = bpy.context.evaluated_depsgraph_get(), c.matrix_world
    tr, br, bl, tl = [M @ v for v in c.data.view_frame(scene=sc)]
    for s in A.at:
        x, y = map(float, s.split(","))
        p = tl + (tr - tl) * x + (bl - tl) * y
        o = M.translation.copy()
        d, q = (p - o).normalized(), o.copy()
        print(f"{A.which} {A.cam} {s}", flush=True)
        for _ in range(5):
            ok, at, n, i, ob, m = sc.ray_cast(dg, q, d)
            if not ok:
                print("   天空" if _ == 0 else "   後面沒東西了")
                break
            me = ob.evaluated_get(dg).data
            mat = me.materials[me.polygons[i].material_index].name if len(me.materials) and i < len(me.polygons) else "沒有材質"
            print(f"   {(at - o).length:6.2f} 公尺  {ob.get('part') or '沒人認領'}／{ob.name}  材質 {mat}  在 {[round(v, 2) for v in at]}", flush=True)
            q = at + d * 0.003


if __name__ == "__main__":
    main()

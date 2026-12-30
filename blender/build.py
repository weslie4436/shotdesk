"""照 specs/studio.js 把棚和更衣室蓋出來。只負責蓋，算圖在 shoot.py。"""
import re

import bpy

import cloth
import dress
import hall
import kit

def build(S, stuff, cache, only=None):
    """only：只蓋名字符合的東西（試做的時候用）"""
    kit.STUFF, cloth.CACHE, cloth.SPEC = stuff, cache, S
    kit.clear()
    H = hall.mats()
    D = dress.mats()
    M = {**H, **{k: v for k, v in D.items() if v}}
    def tag(obs, room, p=None):
        for o in obs:
            o["room"] = room
            if p:
                o["part"] = p["name"]
                for k in ("only", "hide"):
                    if p.get(k):
                        o[k] = ",".join(p[k])
                if p.get("extra"):
                    o["extra"] = 1
    tag(hall.room(S, M), "hall")
    if S.get("side"):
        tag(dress.room(S, M, H), "side")
    side = S["side"]["x"][1] if S.get("side") else -99
    missing = []
    for p in S["parts"]:
        if only and not re.search(only, p["name"]):
            continue
        f = hall.DO.get(p["name"])
        if not f:                                               # 尺寸表多了新東西、這裡還沒教它怎麼做：先放一塊方的，不要整個停掉
            missing.append(p["name"])
            obs = [kit.box(p["name"], p["at"], p["size"], M["深灰塑膠"], p.get("turn", 0))]
        else:
            obs = f(p, S, M)
        tag(obs, "side" if p["at"][0] < side else "hall", p)
    seat = next(m for m in S["marks"] if m["id"] == "seat")
    if not only or re.search(only, "辦公椅"):
        obs = hall.chair(S, M, seat["at"], seat["yaw"] - 24)
        tag(obs, "hall", {"name": "辦公椅"})
    bpy.context.view_layer.update()
    return missing

# -*- coding: utf-8 -*-
"""把一個 cut 變成引擎的工作單。引擎版本固定在 setup/tools.json 寫的那一版，節點名稱照那一版的原始碼。

時間怎麼算：模型一次最少生 124 格（5.17 秒），而且只收 17k+5 格。你的 cut 通常是 3 到 5 秒，所以會多生一段再剪掉。
  head    前面剪掉幾格。接前一張圖是 1 格（那張前一個 cut 已經播過），接動作是 22 格，自己的首幀是 0
  keep    留下來的格數，等於 cut 的長度
  length  總共生幾格
尾幀釘在「留下來的最後一格」，最後一格也釘同一張，中間多的那段剪掉。
"""
import math
import re

import core

HEAD = {"own": 0, "still": 1, "take": 1, "motion": core.L["tail_frames"]}


def clip(scene, i, first=None):
    """算這個 cut 要生多長、剪哪裡。first 是主機找到的首幀圖（接前一支影片的時候才有）。"""
    c, f = scene["cuts"][i], core.first_of(scene, i)
    route = c.get("route", "fl")
    head = HEAD[f["from"]] if route != "ref" else 0
    keep = core.keep_frames(c)
    length = core.frames((head + keep) / core.FPS)
    if head + keep > length:                      # 超過模型上限（362 格）就只能到上限
        keep = length - head
    # 有一句話跨過切點，提示詞就不寫「停住」，讓嘴自然講完
    over = any(l["kind"] == "say" and l["at"] < c["out"] - 0.05 < c["out"] + 0.1 < l["at"] + l["dur"] and not (l.get("face") or "").startswith("off")
               for l in scene.get("lines") or [])
    return {"head": head, "keep": keep, "length": length, "from": f["from"], "first": first or f["id"], "hold": not over and head + keep < length}


class Graph(dict):
    def add(self, kind, **inputs):
        k = str(len(self) + 1)
        self[k] = {"class_type": kind, "inputs": inputs}
        return [k, 0]


def video(names, shot):
    """一支影片。names 是這次用哪幾顆模型（models.names 給的檔名）。shot 要有：
    route  fl／ref／both        prompt  英文提示詞        size (寬, 高)     length  格數      seed
    first, last  檔名（已經裁成剛好的大小）       pin  尾幀釘在第幾格（最後一格也會釘同一張，多的那段才不會亂跑）
    motion  前一支最後 22 格的影片檔名（可以沒有）  refs  參考圖檔名清單     audio  要鎖住的聲音檔名（可以沒有）
    steps 走幾步, sampler, cache 前後兩步差不多的就不重算（省時間）, prefix
    fast  快速預覽版用哪一種：flash 整顆換成 HyperFlow，turbo 在主模型上加外掛，空的就是正常拍"""
    g, (w, h), route = Graph(), shot["size"], shot["route"]
    task, fast, sampler = "fl" if route == "fl" else "ref", shot.get("fast"), shot.get("sampler", "res_multistep")
    if fast == "flash":                           # 走幾步、每步多大，都要照它訓練時的那一套，不能用平常的
        model, sampler = g.add("HyperFlowLoader", unet_name=names["flash"][task]), "euler"
        sigmas = g.add("HyperFlowSigmas", model=model, steps=6)
    else:
        model, steps = g.add("UNETLoader", unet_name=names[task], weight_dtype="default"), shot.get("steps", 20)
        if fast:
            model = g.add("LoraLoaderModelOnly", model=model, lora_name=names["turbo"][task], strength_model=1.0)
            steps = 8 if route == "fl" else 4
        elif shot.get("cache"):
            model = g.add("EasyCache", model=model, reuse_threshold=0.3, start_percent=0.2, end_percent=0.9, verbose=False)
        sigmas = g.add("BasicScheduler", model=model, scheduler="simple", steps=steps, denoise=1.0)
    clip_ = g.add("CLIPLoader", clip_name=names["encoder"], type="minimax", device="default")
    vae = g.add("VAELoader", vae_name=names["video_vae"])
    avae = g.add("VAELoader", vae_name=names["audio_vae"])
    sound = g.add("LoadAudio", audio=shot["audio"]) if shot.get("audio") else None
    size = dict(width=w, height=h, length=shot["length"])
    first = g.add("LoadImage", image=shot["first"]) if shot.get("first") else None
    last = g.add("LoadImage", image=shot["last"]) if shot.get("last") else None
    if route == "fl":
        ends = {k: v for k, v in (("first_frame", first), ("last_frame", last)) if v}
        node = g.add("MiniMaxH3ImageToVideo", clip=clip_, vae=vae, prompt=shot["prompt"], **size, **ends)
    else:
        refs = {"ref_images.ref_image_%d" % k: g.add("LoadImage", image=x) for k, x in enumerate(shot["refs"])}
        if sound:
            refs["ref_audios.ref_audio_0"] = sound
        node = g.add("MiniMaxH3ReferenceToVideo", clip=clip_, vae=vae, audio_vae=avae, prompt=shot["prompt"], ref_image_size="match", **size, **refs)
    cond, latent = node, [node[0], 1]

    def pin(image, at):
        return g.add("MiniMaxH3AddGuide", positive=cond, vae=vae, latent=latent, image=image, frame_idx=at)
    if shot.get("motion"):                        # 接前一支的最後 22 格，連動作一起接
        frames = g.add("GetVideoComponents", video=g.add("LoadVideo", file=shot["motion"]))
        cond = pin(frames, 0)
    elif route == "both" and first:
        cond = pin(first, 0)
    if last and route != "ref":
        end = shot["length"] - 1
        if shot["pin"] < end:
            cond = pin(last, shot["pin"])
        if route == "both":
            cond = pin(last, end)
    if sound:                                     # 把這段聲音放進去，然後鎖住不准改，影片只能跟著它走
        fixed = g.add("SetLatentNoiseMask", samples=g.add("VAEEncodeAudio", audio=sound, vae=avae), mask=g.add("SolidMask", value=0.0, width=64, height=64))
        latent = g.add("LTXVConcatAVLatent", video_latent=latent, audio_latent=fixed)
    done = g.add("SamplerCustomAdvanced", noise=g.add("RandomNoise", noise_seed=shot["seed"]), guider=g.add("BasicGuider", model=model, conditioning=cond),
                 sampler=g.add("KSamplerSelect", sampler_name=sampler), sigmas=sigmas, latent_image=latent)
    g.add("SaveImage", images=g.add("VAEDecode", samples=done, vae=vae), filename_prefix=shot.get("prefix", "take"))
    if not sound:                                 # 沒鎖聲音才要存模型自己配的聲音
        g.add("SaveAudio", audio=g.add("VAEDecodeAudio", samples=done, vae=avae), filename_prefix=shot.get("prefix", "take"))
    return g


# 靜圖模型一家一種用法，都照官方範本。most 一次給它看幾張參考圖；name 提示詞裡怎麼叫第幾張（從 base 開始數）；step 圖的邊長要是幾的倍數；
# skip 從空景加灰模開始畫的時候，前面跳過幾步。那一兩步是從一片空白想構圖，走了人就不照灰模的大小和位置（實測過：坐著的人縮成小孩那麼小）。跳到剩 0.9 到 0.97 的雜訊；klein 是真的試過的，另外三家照各自的步數算
#      下面寫 edit 的不從灰模開始畫：2511 試過，假人會留在圖上，所以人那一塊從雜訊畫起（still 的 fresh）。它們的 skip 只有重畫頭、照構圖改的時候用
# last 貼好照片之後輕輕修一遍，只畫最後四分之一，前面跳過幾步
# edit 這顆本來就會改照片：選角換衣服整張照片直接給它，不先塗底圖、不鎖臉；首尾幀把站位圖講成「要改的那張照片」。塗了、從灰模開始，它連糊的、灰的都照抄（knowledge/casting.md「大顆的會照抄」）。沒考過的不寫，照小顆那一套
# draft 這顆可以照他挑好的構圖出正式的，只把人換成本人。一樣考過才寫；2511 考過四種畫法都沒過（同一份筆記），所以沒寫，正式的照站位圖畫
# small 人佔畫面不到這麼多，這顆就不換，灰色假人原封不動（實測過）：那一塊先放大來畫，再縮小貼回去（room.make）
# alone 這顆看灰色假人的時候，一次只畫得對一個人：兩個人以上的首幀不要白畫，講清楚讓他選（night.crowded）。站位圖帶了關節、給它看骨架線的不算，兩個人畫得對（實測過）
STILL = {
    "flux2": {"clip": "flux2", "most": 6, "name": "Image %d", "base": 1, "step": 16, "skip": 1, "last": 3},
    "flux3": {"clip": "flux3", "most": 6, "name": "<ref_image_%d>", "base": 0, "step": 16, "skip": 2, "last": 12},
    "qwen25": {"clip": "qwen_image", "most": 3, "name": "Picture %d", "base": 1, "step": 16, "skip": 1, "last": 3, "edit": True, "small": 0.12, "alone": True},
    "qwen21": {"clip": "qwen_image", "most": 6, "name": "<image%d>", "base": 1, "step": 32, "skip": 2, "last": 6},
}


def canvas(size, step):
    """出圖的大小：形狀照你要的，總共一百萬畫素。跟參考圖縮完一樣大，人才會站在灰模站的地方，不會整個跑掉一點。"""
    k = math.sqrt(1024 * 1024 / (size[0] * size[1]))
    return tuple(core.rnd(x * k / step) * step for x in size)


def still(names, shot):
    """首尾幀和選角的候選圖。names["still"] 是用哪一顆：{like 照哪一家的做法, model, encoder, vae, lora}。
    shot 要有 prompt（圖都寫成 Image 1、Image 2）、size、refs（檔名清單，第一張最重要）、seed、count、prefix。回傳 (工作單, 真的會出多大)。
    room 只畫人站的那一塊，其他地方用空景原圖（room.make 給的四張圖）；沒有就整張從頭畫。light 是輕輕修一遍，只畫最後四分之一。
    room 裡寫了 fresh，那一塊就一步都不跳過、從雜訊畫起：會自己改照片的那幾顆，從灰模開始畫會把假人留在圖上（實測過）。"""
    g, use = Graph(), names["still"]
    kind = STILL[use["like"]]
    w, h = canvas(shot["size"], kind["step"])
    text = re.sub(r"\bImage (\d+)\b", lambda m: kind["name"] % (int(m[1]) - 1 + kind["base"]), shot["prompt"])
    model = g.add("UNETLoader", unet_name=use["model"], weight_dtype="default")
    clip_ = g.add("CLIPLoader", clip_name=use["encoder"], type=kind["clip"], device="default")
    vae = g.add("VAELoader", vae_name=use["vae"])
    pics = [g.add("LoadImage", image=x) for x in shot["refs"][:kind["most"]]]
    model, pos, neg, sigmas, empty = {"flux2": _flux2, "flux3": _flux3, "qwen25": _qwen25, "qwen21": _qwen21}[use["like"]](g, use, model, clip_, vae, text, pics, w, h)
    room = shot.get("room")
    if room:
        model = g.add("DifferentialDiffusion", model=model, strength=1.0)            # 可以畫的地方，愈外圈愈晚放開，跟旁邊才接得起來
        sigmas = [g.add("SplitSigmas", sigmas=sigmas, step=0 if room.get("fresh") else kind["last" if shot.get("light") else "skip"])[0], 1]
        empty = g.add("SetLatentNoiseMask", samples=g.add("VAEEncode", pixels=g.add("LoadImage", image=room["base"]), vae=vae), mask=g.add("LoadImageMask", image=room["mask"], channel="red"))
        x, y, *there = room.get("near") or (0, 0)                                    # 放大那一塊來畫的：縮回原來的大小，貼回整張空景的原位
        bare, soft = g.add("LoadImage", image=room["whole" if there else "room"]), g.add("LoadImageMask", image=room["soft"], channel="red")
    guide = g.add("CFGGuider", model=model, positive=pos, negative=neg, cfg=1.0)
    sampler = g.add("KSamplerSelect", sampler_name="euler")
    for k in range(shot.get("count", 4)):
        out = g.add("SamplerCustomAdvanced", noise=g.add("RandomNoise", noise_seed=shot["seed"] + k), guider=guide, sampler=sampler, sigmas=sigmas, latent_image=empty)
        pic = g.add("VAEDecode", samples=out, vae=vae)
        if room:
            pic = g.add("ImageScale", image=pic, upscale_method="lanczos", width=there[0], height=there[1], crop="disabled") if there else pic
            pic = g.add("ImageCompositeMasked", destination=bare, source=pic, x=x, y=y, resize_source=False, mask=soft)
        g.add("SaveImage", images=pic, filename_prefix="%s_%d" % (shot.get("prefix", "still"), k + 1))
    return g, (w, h)


def _flux2(g, use, model, clip_, vae, text, pics, w, h):
    """FLUX.2 klein：每張參考圖都掛進正面和反面條件，4 步。"""
    pos = g.add("CLIPTextEncode", clip=clip_, text=text)
    neg = g.add("ConditioningZeroOut", conditioning=pos)
    for x in pics:
        lat = g.add("VAEEncode", pixels=g.add("ImageScaleToTotalPixels", image=x, upscale_method="lanczos", megapixels=1.0, resolution_steps=16), vae=vae)
        pos, neg = g.add("ReferenceLatent", conditioning=pos, latent=lat), g.add("ReferenceLatent", conditioning=neg, latent=lat)
    return model, pos, neg, g.add("Flux2Scheduler", steps=4, width=w, height=h), g.add("EmptyFlux2LatentImage", width=w, height=h, batch_size=1)


def _flux3(g, use, model, clip_, vae, text, pics, w, h):
    """FLUX 3 Image klein（濃縮版）：16 步。"""
    pos = g.add("CLIPTextEncode", clip=clip_, text=text)
    neg = g.add("ConditioningZeroOut", conditioning=pos)
    if pics:
        pos = g.add("ReferenceMultiLatent", positive=pos, negative=neg, vae=vae, resolution="resize", **{"resolution.megapixels": 1.0}, **{"images.image%d" % k: x for k, x in enumerate(pics)})
        neg = [pos[0], 1]
    return model, pos, neg, g.add("BasicScheduler", model=model, scheduler="simple", steps=16, denoise=1.0), g.add("EmptyFlux2LatentImage", width=w, height=h, batch_size=1)


def _qwen25(g, use, model, clip_, vae, text, pics, w, h):
    """Qwen-Image-Edit 2511：裝官方範本用的加速外掛，4 步。這顆一次只看得懂 3 張參考圖。"""
    model = g.add("LoraLoaderModelOnly", model=model, lora_name=use["lora"], strength_model=1.0)
    model = g.add("CFGNorm", model=g.add("ModelSamplingAuraFlow", model=model, shift=3.1), strength=1.0)
    pos = g.add("TextEncodeQwenImageEditPlus", clip=clip_, vae=vae, prompt=text, **{"image%d" % (k + 1): x for k, x in enumerate(pics)})
    neg = g.add("ConditioningZeroOut", conditioning=pos)
    return model, pos, neg, g.add("BasicScheduler", model=model, scheduler="simple", steps=4, denoise=1.0), g.add("EmptySD3LatentImage", width=w, height=h, batch_size=1)


def _qwen21(g, use, model, clip_, vae, text, pics, w, h):
    """Qwen-Image 2.1 Turbo：8 步，每一步多大照官方給的那一排數字。"""
    model = g.add("QwenImage21Cache", model=model, device="auto", dtype="default")
    pos = g.add("TextEncodeQwenImage21", clip=clip_, vae=vae, prompt=text, negative_prompt="", resolution=1024, **{"images.image_%d" % (k + 1): x for k, x in enumerate(pics)})
    sigmas = g.add("ManualSigmas", sigmas="1.0, 0.978453, 0.95418, 0.926626, 0.89508, 0.845148, 0.704534, 0.414568, 0")
    return model, pos, [pos[0], 1], sigmas, g.add("EmptyLatentImage", width=w, height=h, batch_size=1)

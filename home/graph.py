# -*- coding: utf-8 -*-
"""把一個 cut 變成引擎的工作單。引擎版本固定在 setup/tools.json 寫的那一版，節點名稱照那一版的原始碼。

時間怎麼算：模型一次最少生 124 格（5.17 秒），而且只收 17k+5 格。你的 cut 通常是 3 到 5 秒，所以會多生一段再剪掉。
  head    前面剪掉幾格。接前一張圖是 1 格（那張前一個 cut 已經播過），接動作是 22 格，自己的首幀是 0
  keep    留下來的格數，等於 cut 的長度
  length  總共生幾格
尾幀釘在「留下來的最後一格」，最後一格也釘同一張，中間多的那段剪掉。
"""
import json
import os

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


def models(root):
    """模型清單 → 引擎認得的檔名（setup/models.json 是唯一的一份）。"""
    with open(os.path.join(root, "setup", "models.json"), encoding="utf-8") as f:
        return json.load(f)["files"]


def pick(files, group, to, word=""):
    for f in files:
        if f["set"] == group and f.get("to") == to:
            name = os.path.basename(f.get("path") or f.get("match") or "")
            if word in name:
                return name
    raise KeyError("模型清單裡沒有 %s %s" % (group, word))


def video(files, shot):
    """一支影片。shot 要有：
    route  fl／ref／both        prompt  英文提示詞        size (寬, 高)     length  格數      seed
    first, last  檔名（已經裁成剛好的大小）       pin  尾幀釘在第幾格（最後一格也會釘同一張，多的那段才不會亂跑）
    motion  前一支最後 22 格的影片檔名（可以沒有）  refs  參考圖檔名清單     audio  要鎖住的聲音檔名（可以沒有）
    steps, sampler, speedup, small, prefix
    fast  快速預覽版用哪一種：flash 整顆換成 HyperFlow，turbo 在主模型上加外掛，空的就是正常拍"""
    g, (w, h), route = Graph(), shot["size"], shot["route"]
    task, fast, sampler = "fl2va" if route == "fl" else "ref2va", shot.get("fast"), shot.get("sampler", "res_multistep")
    if fast == "flash":                           # 走幾步、每步多大，都要照它訓練時的那一套，不能用平常的
        model, sampler = g.add("HyperFlowLoader", unet_name=pick(files, "flash", "diffusion_models", task)), "euler"
        sigmas = g.add("HyperFlowSigmas", model=model, steps=6)
    else:
        model, steps = g.add("UNETLoader", unet_name=pick(files, "small" if shot.get("small") else "main", "diffusion_models", task), weight_dtype="default"), shot.get("steps", 20)
        if fast:
            model = g.add("LoraLoaderModelOnly", model=model, lora_name=pick(files, "turbo", "loras", "fl2v" if route == "fl" else "ref2v"), strength_model=1.0)
            steps = 8 if route == "fl" else 4
        elif shot.get("speedup"):
            model = g.add("EasyCache", model=model, reuse_threshold=0.3, start_percent=0.2, end_percent=0.9, verbose=False)
        sigmas = g.add("BasicScheduler", model=model, scheduler="simple", steps=steps, denoise=1.0)
    clip_ = g.add("CLIPLoader", clip_name=pick(files, "main", "text_encoders"), type="minimax", device="default")
    vae = g.add("VAELoader", vae_name=pick(files, "main", "vae", "video"))
    avae = g.add("VAELoader", vae_name=pick(files, "main", "vae", "audio"))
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


def still(files, shot):
    """首尾幀候選圖。照官方「多張參考圖改圖」的範本：每張參考圖都掛進正面和反面條件。
    shot 要有 prompt、size、refs（檔名清單，第一張最重要）、seed、count、prefix。"""
    g, (w, h) = Graph(), shot["size"]
    model = g.add("UNETLoader", unet_name=pick(files, "still", "diffusion_models"), weight_dtype="default")
    clip_ = g.add("CLIPLoader", clip_name=pick(files, "still", "text_encoders"), type="flux2", device="default")
    vae = g.add("VAELoader", vae_name=pick(files, "still", "vae"))
    pos = g.add("CLIPTextEncode", clip=clip_, text=shot["prompt"])
    neg = g.add("ConditioningZeroOut", conditioning=pos)
    for x in shot["refs"]:
        lat = g.add("VAEEncode", pixels=g.add("ImageScaleToTotalPixels", image=g.add("LoadImage", image=x), upscale_method="lanczos", megapixels=1.0, resolution_steps=16), vae=vae)
        pos, neg = g.add("ReferenceLatent", conditioning=pos, latent=lat), g.add("ReferenceLatent", conditioning=neg, latent=lat)
    guide = g.add("CFGGuider", model=model, positive=pos, negative=neg, cfg=1.0)
    sampler, sigmas = g.add("KSamplerSelect", sampler_name="euler"), g.add("Flux2Scheduler", steps=4, width=w, height=h)
    empty = g.add("EmptyFlux2LatentImage", width=w, height=h, batch_size=1)
    for k in range(shot.get("count", 4)):
        out = g.add("SamplerCustomAdvanced", noise=g.add("RandomNoise", noise_seed=shot["seed"] + k), guider=guide, sampler=sampler, sigmas=sigmas, latent_image=empty)
        g.add("SaveImage", images=g.add("VAEDecode", samples=out, vae=vae), filename_prefix="%s_%d" % (shot.get("prefix", "still"), k + 1))
    return g

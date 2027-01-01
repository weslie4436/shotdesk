# -*- coding: utf-8 -*-
"""圖、聲音、影片的加工：裁圖、混音、壓成影片、接成整支。畫面和聲音只壓一次，不會越存越糊。"""
import os
import shutil
import subprocess
import wave

import numpy as np

import config
import core
import proc

FACE = core.table("face")
SR = 48000


def tool(name):
    """ffmpeg 在 tools 資料夾；找不到就用系統裡的。"""
    cfg = config.load()
    for p in (cfg.path("tools", "ffmpeg", "bin", name + ".exe"), cfg.path("tools", "ffmpeg", "bin", name)):
        if os.path.isfile(p):
            return p
    p = shutil.which(name)
    if not p:
        raise proc.Dead("還沒安裝 ffmpeg")
    return p


def ff(*args, data=None, wait=900):
    if proc.WIN and sum(len(str(a)) + 3 for a in args) > 32000:
        raise RuntimeError("這支片的 cut 太多，一次接不起來。先一場一場接")      # Windows 一行指令最多這麼長
    p = subprocess.run([tool("ffmpeg"), "-v", "error", "-nostdin", "-y"] + [str(a) for a in args] if data is None else [tool("ffmpeg"), "-v", "error", "-y"] + [str(a) for a in args],
                       input=data, stdin=subprocess.DEVNULL if data is None else None, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=wait, creationflags=proc.HIDE)
    if p.returncode:
        raise RuntimeError("影片工具做不下去：" + p.stderr.decode("utf-8", "replace").strip()[-300:])
    return p.stdout


# ---------------------------------------------------------------- 聲音
def load(path, sr=SR, ch=1):
    """任何聲音或影片檔 → 小數陣列 (格數, 聲道)。"""
    return np.frombuffer(ff("-i", path, "-vn", "-ar", sr, "-ac", ch, "-f", "f32le", "-"), np.float32).reshape(-1, ch).copy()


def save(path, x, sr=SR):
    x = np.clip(np.atleast_2d(x.T).T, -1, 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(x.shape[1])
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((x * 32767).round().astype("<i2").tobytes())


def seconds(path):
    x = load(path, 8000)
    return len(x) / 8000


def _low(x, hz):
    """悶化：跟網頁試聽用的那一種低通一樣（二階，Q 1 dB）。"""
    if hz >= SR / 2:
        return x
    w, q = 2 * np.pi * hz / SR, 10 ** (1 / 20)
    al, c = np.sin(w) / (2 * q), np.cos(w)
    b, a = np.array([(1 - c) / 2, 1 - c, (1 - c) / 2]) / (1 + al), np.array([1, -2 * c / (1 + al), (1 - al) / (1 + al)])
    n = len(x) + SR // 10                             # 用頻率的方式算，一次做完，比一格一格快很多
    f = np.exp(-1j * 2 * np.pi * np.fft.rfftfreq(n))
    h = (b[0] + b[1] * f + b[2] * f * f) / (a[0] + a[1] * f + a[2] * f * f)
    return np.fft.irfft(np.fft.rfft(x, n) * h, n)[:len(x)].astype(np.float32)


def _room():
    """小房間的殘響，形狀和大小照網頁那一份（0.45 秒、3.2 次方衰減、同一種音量校正）。"""
    n = round(SR * 0.45)
    ir = np.random.default_rng(7).uniform(-1, 1, (n, 2)) * ((1 - np.arange(n) / n) ** 3.2)[:, None]
    return ir * (0.00125 * 44100 / SR / np.sqrt((ir ** 2).mean()))


def placed(x, face):
    """一句話照方向放進左右聲道：偏一邊、變悶、退後。回傳立體聲，尾巴多 0.45 秒殘響。"""
    f = FACE.get(face) or FACE["cam"]
    x = _low(x, f["cut"])
    p = (f["pan"] + 1) / 2 * np.pi / 2
    dry = np.stack([x * np.cos(p), x * np.sin(p)], 1) * f["gain"]
    ir = _room()
    n = len(x) + len(ir)
    wet = np.fft.irfft(np.fft.rfft(dry, n, axis=0) * np.fft.rfft(ir, n, axis=0), n, axis=0)
    wet[:len(x)] += dry / f["wet"] if f["wet"] else 0
    return (wet * f["wet"]).astype(np.float32) if f["wet"] else dry


def mix(lines, a, b, find, dry=False, hear=False):
    """a 到 b 秒的聲音，立體聲。
    dry：給影片模型聽的版本。只放畫面裡的人、不加效果，而且不放 b 之後才開始的話。hear 是連畫面外的人講話也放。旁白、心裡的話（offm）嘴巴不能動，怎樣都不放。"""
    out = np.zeros((round((b - a) * SR), 2), np.float32)
    for l in lines or []:
        path = find(l.get("audio"))
        if not path or l["at"] >= b or l["at"] + l["dur"] + 0.5 <= a:
            continue
        if dry and (((l.get("face") or "").startswith("off") and not hear) or l.get("face") == "offm" or l["kind"] not in ("say", "breath")):
            continue
        x = load(path)[:, 0]
        x = x[:max(1, round((l["dur"] + 0.02) * SR))] if l["kind"] == "room" else x
        y = np.stack([x, x], 1) if dry or l["kind"] == "room" else placed(x, l.get("face"))
        at = round((l["at"] - a) * SR)
        i, j = max(0, at), min(len(out), at + len(y))
        if j > i:
            out[i:j] += y[i - at:j - at]
    top = float(np.abs(out).max()) if len(out) else 0
    return out * (0.89 / top) if top > 0.89 else out     # 只有會破音才壓，平常不動音量


def loud(x):
    """有聲音的地方平均多大（dB）。整段沒聲音回 -99。"""
    n = SR // 20
    r = np.sqrt((x[:len(x) // n * n].reshape(-1, n * x.shape[1]) ** 2).mean(1)) if len(x) >= n else np.zeros(1)
    on = r[r > max(1e-4, r.max() * 0.1)]
    return 20 * np.log10(on.mean()) if len(on) else -99.0


K = (((1.53512485958697, -2.69169618940638, 1.19839281085285), (1, -1.69065929318241, 0.73248077421585)), ((1, -2, 1), (1, -1.99004745483398, 0.99007225036621)))


def lufs(x):
    """整支片聽起來多大聲，跟影音平台用的同一種算法（BS.1770）。停頓、特別小聲的地方不算進去。整段沒聲音回 -99。"""
    n = (len(x) // SR + 2) * SR            # 補成整秒，算得快很多
    z = np.exp(-2j * np.pi * np.fft.rfftfreq(n))
    h = np.prod([np.abs((b[0] + b[1] * z + b[2] * z * z) / (a[0] + a[1] * z + a[2] * z * z)) for b, a in K], 0)
    c = np.cumsum(np.concatenate([[0], sum(np.fft.irfft(np.fft.rfft(ch, n) * h, n)[:len(x)] ** 2 for ch in x.T)]))
    at = np.arange(0, max(1, len(x) - SR * 4 // 10 + 1), SR // 10)
    p = (c[np.minimum(at + SR * 4 // 10, len(x))] - c[at]) / (SR * 0.4)
    p = p[p > 10 ** ((-70 + 0.691) / 10)]
    p = p[p > p.mean() * 0.1] if len(p) else p
    return 10 * np.log10(p.mean()) - 0.691 if len(p) else -99.0


def lift(x):
    """整支片一起調大幾 dB，講話才剛好（-16 LUFS，手機上聽得清楚）。沒人講話、只有很小的底噪，就不要拉，不然會變成很大聲的沙沙聲。"""
    return float(np.clip(-16 - lufs(x), -12, 24)) if loud(x) > -45 else 0.0


# ---------------------------------------------------------------- 圖
def fit(src, dst, size):
    """裁成剛好的大小。引擎對首幀是直接拉伸，不先裁好人會變形。"""
    from PIL import Image, ImageOps
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        ImageOps.fit(im, size, Image.LANCZOS, centering=(0.5, 0.42)).save(dst)      # 稍微偏上，不要切到頭
    return dst


def small(src, dst, side):
    """轉正、去掉透明、長邊縮到 side 以內。給參考圖用。"""
    from PIL import Image, ImageOps
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im)
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            bg = Image.new("RGB", im.size, (255, 255, 255))
            bg.paste(im, mask=im.getchannel("A"))
            im = bg
        im = im.convert("RGB")
        im.thumbnail((side, side), Image.LANCZOS)
        im.save(dst)
    return dst


def cut_off_side(src, size):
    """裁掉多少（0～1），超過 0.25 就值得提醒。"""
    from PIL import Image
    with Image.open(src) as im:
        r, want = im.width / im.height, size[0] / size[1]
    return 1 - min(r, want) / max(r, want)


# ---------------------------------------------------------------- 影片
TRUE = "bicubic+accurate_rnd+full_chroma_int"      # 圖和影片互轉，ffmpeg 平常用求快的算法，每轉一次整張暗掉一兩級。修過、接過、再輸出會越疊越暗，所以全部用準的
SHADE = "out_color_matrix=bt709:out_range=tv:flags=" + TRUE
TAGS = ("-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv")
VIDEO = ("-c:v", "libx264", "-preset", "slow", "-crf", "15", "-pix_fmt", "yuv420p", *TAGS, "-vf", "scale=" + SHADE, "-movflags", "+faststart")
EXACT = ("-c:v", "libx264rgb", "-preset", "veryfast", "-qp", "0", "-pix_fmt", "rgb24", "-sws_flags", TRUE, "-movflags", "+faststart")


def encode(frames, sound, out, fps=core.FPS, exact=False):
    """一疊 PNG（照順序的路徑）＋一段聲音 → mp4。exact 是一格都不失真，給下一個 cut 接動作用。"""
    listing = out + ".txt"
    with open(listing, "w", encoding="utf-8") as f:
        f.writelines("file '%s'\nduration %.6f\n" % (os.path.abspath(p).replace("\\", "/").replace("'", "'\\''"), 1 / fps) for p in frames)
    try:
        ff("-f", "concat", "-safe", "0", "-r", fps, "-i", listing, *(("-i", sound) if sound else ()), *(EXACT if exact else VIDEO), "-r", fps, *(("-c:a", "aac", "-b:a", "192k", "-t", "%.4f" % (len(frames) / fps)) if sound else ()), out + ".part.mp4")
        proc.swap(out + ".part.mp4", out)
    finally:
        proc.wipe(listing)
    return out


def resound(video, x):
    """只換聲音，畫面一格都不動。"""
    wav, part = video + ".wav", video + ".part.mp4"
    save(wav, x)
    try:
        ff("-i", video, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", part)
        proc.swap(part, video)
    finally:
        proc.wipe(wav)


def frame(video, k, out):
    """影片的第 k 格（從 0 算）存成圖。"""
    ff("-i", video, "-vf", "select=eq(n\\,%d)" % k, "-frames:v", "1", "-sws_flags", TRUE, out)
    return out


def pixels(video, w, h):
    """整支片的每一格（格數, 高, 寬, 藍綠紅）。"""
    return np.frombuffer(ff("-i", video, "-an", "-f", "rawvideo", "-pix_fmt", "bgr24", "-sws_flags", TRUE, "-s", "%dx%d" % (w, h), "-"), np.uint8).reshape(-1, h, w, 3)


def piece(video, a, b, out):
    """影片的第 a 格到第 b 格（不含 b）另存一份，不再壓縮一次，給下一個 cut 接動作用。"""
    ff("-i", video, "-an", "-vf", "select=between(n\\,%d\\,%d),setpts=N/%d/TB" % (a, b - 1, core.FPS), "-r", core.FPS, *EXACT, out + ".part.mp4")
    proc.swap(out + ".part.mp4", out)
    return out


def count(video):
    p = subprocess.run([tool("ffprobe"), "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", video],
                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, creationflags=proc.HIDE, timeout=120)
    return int(p.stdout.decode().strip().strip(",") or 0)


def join(parts, sound, out, size, up=None):
    """parts：[(影片或圖的路徑, 幾格)]，照順序接起來，聲音整段鋪上去，切點不會有聲音斷掉。
    up：整支片一起調大幾 dB（沒給就自己算），太尖的地方壓住。不用 ffmpeg 的 loudnorm：它邊走邊調，悄悄話和停頓裡的底聲會被推大聲，等於白演。"""
    args, chain, note = [], [], out + ".txt"
    up = lift(load(sound, ch=2)) if up is None else up
    even = ["-af", "volume=%.2fdB,alimiter=level=0:limit=0.84:attack=5:release=80:latency=1" % up] if up else []
    for k, (p, n) in enumerate(parts):
        still, board = p.lower().endswith((".png", ".jpg", ".jpeg", ".webp")), p.lower().endswith(".mjpg")      # mjpg：分鏡的畫面，網頁一秒畫 12 張（app/reel.js 的 FPS）
        args += (["-loop", "1", "-framerate", core.FPS] if still else ["-f", "mjpeg", "-framerate", 12] if board else ["-threads", 1]) + ["-i", p]       # 每支只用一條線解，幾百支一起開才不會吃光記憶體
        chain.append("[%d:v]fps=%d,trim=end_frame=%d,setpts=PTS-STARTPTS,scale=%d:%d:force_original_aspect_ratio=increase:%s,crop=%d:%d,setsar=1,format=yuv420p,tpad=stop_mode=clone:stop=%d,trim=end_frame=%d[v%d]"
                     % (k, core.FPS, n, size[0], size[1], SHADE, size[0], size[1], n, n, k))
    chain.append("".join("[v%d]" % k for k in range(len(parts))) + "concat=n=%d:v=1:a=0[v]" % len(parts))
    how = ["-filter_complex", ";".join(chain)]
    if len(how[1]) > 20000:                           # 一百多個 cut 的長片，剪接清單長到塞不進一行指令，改寫成檔案給它讀
        with open(note, "w", encoding="utf-8") as f:
            f.write(how[1])
        how = ["-/filter_complex", note]
    ff(*args, "-i", sound, *how, "-map", "[v]", "-map", "%d:a" % len(parts), "-c:v", "libx264", "-preset", "slow", "-crf", "16", *TAGS, "-r", core.FPS,
       *even, "-ar", SR, "-c:a", "aac", "-b:a", "192k", "-t", "%.4f" % (sum(n for _, n in parts) / core.FPS), "-movflags", "+faststart", out + ".part.mp4", wait=3600)
    proc.swap(out + ".part.mp4", out)
    if how[1] == note:
        proc.wipe(note)
    return out

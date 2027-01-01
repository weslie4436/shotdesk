# -*- coding: utf-8 -*-
"""唸台詞。主力是表演聲音，基本聲音補它做不到的：

  表演聲音（Breeze TTS 2）     聽得懂表演指示，會氣音、嘆氣、喘。只能非商用。試聽六段，導演六段都說像台灣人。
  基本聲音（BreezyVoice）      讀音可以用注音指定。聽不懂「小聲一點」這種指示，語氣完全跟著參考錄音走。試聽五段只有一段像。

每句用表演聲音唸兩個版本。標了注音的、或角色正好有這種語氣的錄音，再加一個基本聲音的版本。版本都留著給你挑。
呼吸不單獨生（試聽過，不像真人），跟旁邊那句話一起生，再把話切掉。嘆氣連切都不能切：切開再接，導演兩段都說不像；
跟台詞一口氣演完的那段說像。所以嘆氣記在台詞上（lead），整句一起出。

唸完先請耳朵（ear.py）聽一遍跟稿子對，漏字、多字就換一次再唸。它只管字對不對，演得自不自然要他自己聽。
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import wave

import numpy as np

import alike
import core
import ear
import machine
import media
import proc

R = core.R
HOW = core.table("how")
SR = 24000
TRIES = 6                                             # 換聲音最多換幾次
MARK = re.compile(r"\[:[^\]]*\]")                     # 注音記號，例：長[:ㄓㄤ3]
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "simple.txt"), encoding="utf-8") as _f:
    SIMPLE = dict(zip(*_f.read().split("\n")[1:3]))      # 繁體字 → 同一個字的簡體寫法
LOOK = set("眾櫃檯颱販畫廠")                          # 換幾次種子都唸錯、寫成簡體就對的。怎麼量的寫在 knowledge/voice.md
# 請機器編聲音的時候，三個候選各往一個方向編，聽起來才真的是三個人。(他看得到的說法, 給引擎的那句, 該落在多高)
WAYS = (("穩", "low-pitched, calm and steady", "low"), ("咬字清楚", "clear and bright, every word crisp", "high"), ("軟", "soft and gentle, a little slow", ""),
        ("冷", "cool and dry, with little emotion", "low"), ("暖", "warm and full", ""), ("懶懶的", "lazy and relaxed, slightly nasal", ""))
HIGH = {"F": (210, 237, 270, 300), "M": (112, 128, 148, 170)}      # 這幾條線把聲音高低分成五段（Hz）
DULL = {"F": -48, "M": -62}                          # 中高音比這個少就是悶。男生本來就少，他說像的那兩段是 -53、-58
NUM = "零一二三四五六七八九"
PAIR = "個位名人次天年隻張支件家台輛車艘架部杯碗公噸坪倍成分小塊元萬千百億兆點週季層間棟戶條根片顆朵包盒瓶罐箱袋句步趟遍場口度秒組排圈邊側旁岸國縣市校者手眼腳死傷"      # 這些字前面的 2 要唸「兩」


# ---------------------------------------------------------------- 數字怎麼唸
def _int(n):
    """整數 → 中文。12 → 十二，105 → 一百零五，20000 → 兩萬。"""
    n = int(n)
    if n < 10:
        return NUM[n]
    if n >= 10 ** 16:
        return "".join(NUM[int(c)] for c in str(n))
    out, zero = "", False
    for unit, name in ((10 ** 12, "兆"), (10 ** 8, "億"), (10 ** 4, "萬")):
        if n >= unit:
            head = _int(n // unit)
            out += ("兩" if head == "二" else head) + name
            n %= unit
            zero = 0 < n < unit // 10
            if zero:
                out += "零"
    small, zero = "", False
    for unit, name in ((1000, "千"), (100, "百"), (10, "十"), (1, "")):
        d = n // unit
        n %= unit
        if d:
            if zero and small:
                small += "零"
            small += ("兩" if d == 2 and unit >= 100 else NUM[d]) + name
            zero = False
        elif small:
            zero = True
    if small.startswith("一十") and not out:
        small = small[1:]
    return out + small


def _each(s):
    return "".join(NUM[int(c)] if c.isdigit() else "" for c in s)


def _num(s):
    a, _, b = s.replace(",", "").partition(".")
    return _int(a) + ("點" + _each(b) if b else "")


def aloud(text):
    """把數字和符號寫成要唸的字。基本聲音不會自己轉，直接丟數字會亂唸。"""
    keep = []

    def hide(m):                                      # 注音裡的聲調數字不要動
        keep.append(m[0])
        return "\x00%s\x00" % chr(0xE000 + len(keep) - 1)
    s = MARK.sub(hide, text or "")
    s = s.translate(str.maketrans("０１２３４５６７８９％：．＄／", "0123456789%:.$/"))
    s = re.sub(r"(?<!\d)7-(?:11|ELEVEN)(?!\s*(?:\d|[%s月日號歲時]))" % PAIR, "seven eleven", s, flags=re.I)      # 便利商店，不是「七到十一」
    s = re.sub(r"(?<!\d)1\d\d(?=\s*(?:報案|專線|反詐|課綱|大樓|勤務|救護))|(?<=[打撥播])1\d\d(?!\d)|(?<=[台臺]北)101(?!\d)|(?<!\d)1999(?=\s*(?:專線|市民))|(?<=[打撥播])1999(?!\d)", lambda m: _each(m[0]), s)      # 119、165、101 一個一個唸
    s = re.sub(r"(?<![\d.])(\d{1,2}):([0-5]\d)(?![\d:])", lambda m: ("兩" if m[1] in ("2", "02") else _int(m[1])) + "點" + ("整" if m[2] == "00" else ("零" if m[2][0] == "0" else "") + _int(m[2]) + "分"), s)
    s = re.sub(r"(\d[\d,]*(?:\.\d+)?)\s*%", lambda m: "百分之" + ("百" if m[1] == "100" else _num(m[1])), s)
    s = re.sub(r"(?<!\d)([1-9])/([2-9]|10)(?=\s*(?:的|以上|以下|左右|強|弱))", lambda m: _int(m[2]) + "分之" + _int(m[1]), s)
    s = re.sub(r"(?<!\d)(\d{4})(?=\s*年)", lambda m: _each(m[1]), s)
    s = re.sub(r"(?<!\d)(0\d{1,3}-?\d{3,4}-?\d{3,4})(?!\d)", lambda m: _each(m[1]), s)                      # 電話一個一個唸
    s = re.sub(r"(?<![\d/])(1[0-2]|[1-9])/(3[01]|[12]\d|[1-9])(?![\d/])", lambda m: _int(m[1]) + "月" + _int(m[2]) + "日", s)
    s = re.sub(r"(?:NT)?\$\s*(\d[\d,]*(?:\.\d+)?)", lambda m: _num(m[1]) + "元", s)
    s = re.sub(r"(\d(?:[\d,.]*\d)?)\s*[-~～]\s*(?=\d)", r"\1到", s)
    s = re.sub(r"(?<![\d.A-Za-z])-(\d[\d.]*)(?=\s*(?:度|°|℃))", r"零下\1", s)
    s = re.sub(r"(?<![\d.第])2(?=\s*[%s])(?!\s*(?:分之|點\d(?!\d?\s*分)|年級|手[貨車屋]|度[^，。！？、]?[就空戒燒]))" % PAIR, "兩", s)
    s = re.sub(r"\d[\d,]*(?:\.\d+)?", lambda m: _num(m[0]) if m[0].strip(",.") else m[0], s)
    for a, b in (("°C", "度"), ("℃", "度"), ("km", "公里"), ("cm", "公分"), ("kg", "公斤"), ("&", "和"), ("+", "加")):
        s = s.replace(a, b)
    return re.sub("\x00(.)\x00", lambda m: keep[ord(m[1]) - 0xE000], s)


# ---------------------------------------------------------------- 聲音修整
def tidy(x, db):
    """頭尾的空白剪掉，音量調到這種語氣該有的大小。回傳聲音；整段沒聲音回 None。"""
    n = SR // 100
    r = np.sqrt((x[:len(x) // n * n].reshape(-1, n) ** 2).mean(1)) if len(x) >= n else np.zeros(0)
    if not len(r) or r.max() < 0.002:
        return None
    on = np.flatnonzero(r > max(r.max() * 0.03, 0.0008))
    x = x[max(0, on[0] * n - SR * 4 // 100):on[-1] * n + SR * 12 // 100].copy()
    k = min(len(x) // 2, SR // 200)
    if k:
        x[:k] *= np.linspace(0, 1, k)
        x[-k:] *= np.linspace(1, 0, k)
    loud = media.loud(x[:, None])
    x *= 10 ** ((db - loud) / 20)
    top = np.abs(x).max()
    return x * (0.89 / top) if top > 0.89 else x


def tone(x):
    """這段聲音多高（Hz，取中間那一格，量不到是 0）、中高音剩多少（dB）。中高音太少就是悶在棉被裡，每句台詞照它學都會悶。"""
    n, w = SR // 50, SR // 25
    if len(x) < w or np.abs(x).max() < 1e-4:
        return 0, 0
    s = x[np.arange((len(x) - w) // n + 1)[:, None] * n + np.arange(w)].astype(np.float64)
    s = s[(s ** 2).mean(1) > (x.astype(np.float64) ** 2).mean() / 4]                    # 只看有在講話的那幾格
    k, lag, hz = np.hanning(w), slice(SR // 420, SR // 65), np.fft.rfftfreq(2048, 1 / SR)
    p = np.abs(np.fft.rfft((s - s.mean(1, keepdims=True)) * k, 2048)) ** 2
    q, a = np.fft.irfft(np.abs(np.fft.rfft(k, 2048)) ** 2), np.fft.irfft(p)
    a = a[:, lag] / np.maximum(a[:, :1], 1e-12) / (q[lag] / q[0])                         # 往後錯開幾格還跟自己像不像，1 是一模一樣
    top, m = a.max(1), p.mean(0)
    f = SR / ((a > top[:, None] * 0.94).argmax(1) + lag.start)[top > 0.75]                # 錯開兩倍也會像，拿最短的那個
    return (float(np.median(f)) if len(f) else 0), float(sum(10 * np.log10(m[(hz >= lo) & (hz < hi)].sum() / m.sum() + 1e-12) for lo, hi in ((2000, 4000), (4000, 6000))))


def aim(want):
    """他寫的那句要低的還是要高的。寫了「不要」的就不猜，照原句給它，編完也不挑高低。"""
    return "" if re.search("[不別]", want) else "low" if re.search("[低沉粗]", want) else "high" if re.search("高一點|高音|音高|聲音高|[尖亮細嬌]", want) else ""


def high(hz, man):
    """這個人的聲音算低還是高。0 是量不到。"""
    return "" if not hz else ("低", "偏低", "中等", "偏高", "高")[sum(hz >= x for x in HIGH["M" if man else "F"])]


def shake(x, seed=0, strong=1.0):
    """坐在按摩椅上講話。表演聲音自己抖不出來，所以唸完再算。strong 是椅子開多強，1 是最強那一段。

    椅子一秒敲十一二下，每敲一下胸口的氣被擠一下：聲音變大、變高一點，再掉下來。滾輪大約 1.3 秒推上來一次，
    那幾下最重，字和字中間會被頂斷。每一下的輕重和間隔都不一樣，太整齊就變成機器的顫音。"""
    r = np.random.default_rng(seed)

    def wave(sec):
        """每個取樣點：推多重（0～1）、這一下擠到哪裡（大約 -0.4～0.6）。"""
        n, gaps = int(SR * sec), np.clip(r.normal(1, 0.07, int(sec * 12) + 9), 0.7, 1.3) / 11.5
        at = np.cumsum(gaps) - gaps[0]
        t, k = np.arange(n) / SR, np.arange(0, sec + 2, 0.26)
        i = np.searchsorted(at, t, side="right") - 1
        f = (t - at[i]) / gaps[i + 1]                     # 這一下走到哪裡：前五分之一衝上去，後面慢慢掉
        hit = np.where(f < 0.2, f / 0.2, np.clip((1 - f) / 0.8, 0, 1) ** 1.4) * r.uniform(0.7, 1.0, len(at))[i]
        hit -= hit.mean()                                 # 擠的時候大聲、放的時候小聲，平均起來不變
        roll = np.interp(t, k, np.clip(0.62 + 0.38 * np.sin(2 * np.pi * k / 1.3 + r.uniform(0, 6)) + r.normal(0, 0.1, len(k)), 0.2, 1))
        return roll, hit
    roll, _ = wave(len(x) / SR + 0.01)
    level, _ = look(x)
    quiet = np.convolve(np.pad(level, 1, mode="edge"), np.ones(3) / 3, "valid")
    cuts, i, last = [], 30, 0
    while i < len(quiet) - 40:                            # 滾輪頂上來的時候，挑最近的字縫停一下
        j = i + int(np.argmin(quiet[i:i + 16]))
        if roll[j * SR // 100] > 0.86 and j - last > 60:
            cuts.append(j * SR // 100)
            last, i = j, j + 60
        else:
            i += 8
    parts, a, k = [], 0, SR // 125
    for c in cuts:
        p = x[a:c].copy()
        p[-k:] *= np.linspace(1, 0, k)
        parts += [p, np.zeros(int(SR * r.uniform(0.06, 0.15)), np.float32)]
        a = c
    x = np.concatenate(parts + [x[a:]])
    roll, hit = wave(len(x) / SR + 0.01)
    roll, hit, n = roll[:len(x)], hit[:len(x)], len(x)
    roll = roll * strong
    d = np.cumsum(0.11 * roll * hit)                      # 開到最強，音高上下大約一個半音
    c = np.cumsum(np.pad(d, (SR // 4 + 1, SR // 4), mode="edge"))
    d -= (c[SR // 2:] - c[:-(SR // 2)])[:n] / (SR // 2)      # 減掉半秒的平均：快慢只在原地晃，不要愈走愈偏
    y = np.interp(np.arange(n) + d, np.arange(n), x)
    return (y * (1 + 1.25 * roll * hit) / (1 + 0.75 * strong)).astype(np.float32)


def look(x):
    """每 0.01 秒一格：多大聲（dB），有沒有音高（0～1，講話的母音接近 1，氣聲接近 0）。"""
    n, w = SR // 100, SR // 25
    m = len(x) // n
    db = 20 * np.log10(np.maximum(np.sqrt((x[:m * n].reshape(m, n) ** 2).mean(1)), 1e-6))
    s = np.pad(x, w // 2)[np.arange(m)[:, None] * n + np.arange(w)]
    s = s - s.mean(1, keepdims=True)
    a = np.fft.irfft(np.abs(np.fft.rfft(s, 2048)) ** 2)
    return db, np.where(a[:, 0] > 1e-7, a[:, SR // 420:SR // 75].max(1) / np.maximum(a[:, 0], 1e-7), 0)


def words(db, tone, top):
    """大概幾個字：有音高、夠大聲的小山頂在哪幾格。"""
    k = np.hanning(7)
    e, out, low = np.convolve(np.pad(db, 3, mode="edge"), k / k.sum(), "valid"), [], db[0]
    for i in range(1, len(e) - 1):
        low = min(low, e[i])
        if not (e[i - 1] <= e[i] > e[i + 1] and e[i] > top - 20 and tone[max(0, i - 2):i + 3].max() > 0.5):
            continue
        if out and i - out[-1] < 8:                   # 同一個字的兩個小尖，算高的那個
            if e[i] > e[out[-1]]:
                out[-1], low = i, e[i]
        elif e[i] - low > 2:
            out.append(i)
            low = e[i]
    return out


def breath_of(x, db, n=8, voiced=False):
    """「呼吸＋一句話」只留前面那口氣，切不出來回 None。n 是那句話有幾個字，voiced 是這種聲音本來就帶音（嘆氣、咳嗽、清喉嚨）。

    照 0.3 秒以上的空白分成一口一口，再看哪一口是呼吸、哪裡開始是話。寧可不要，也不能把字留在裡面：
    - 吸氣、喘氣沒有音高，每個中文字都有。所以完全沒有音高的那一段一定不是話，挑最長的。
    - 嘆氣、咳嗽有音高，只能靠字數和停頓：縫後面的字數跟稿子一樣多，或是縫夠長、前面頂多一兩個音。挑最大聲的那一口。
    大小聲照它自己跟那句話的比例，話調到 db 的時候這口氣該多大就多大：吸氣很輕，嘆氣跟講話差不多。
    """
    f = SR // 100
    if len(x) < SR // 2:
        return None
    level, tone = look(x)
    top = np.percentile(level, 95)
    peaks = words(level, tone, top)

    def runs(on, least):
        e = np.flatnonzero(np.diff(np.concatenate(([0], on.astype(int), [0]))))
        return [(a, b) for a, b in zip(e[::2], e[1::2]) if b - a >= least]
    hush, air = runs(level < top - 44, 30), []
    for a, b in hush + runs(level < top - 34, 5):
        after = sum(p >= b for p in peaks)
        if not (after >= n or (b - a >= 30 and after >= n * 0.6 and len(peaks) - after <= 2) if voiced else after >= 3):
            continue
        for s, e in zip([0] + [v for _, v in hush], [u for u, _ in hush] + [len(level)]):      # 這條縫前面的每一口
            e = min(e, b - 3)
            sound = (level[s:e] > top - 42).sum() if e > s else 0                              # 太短就聽不出來是什麼
            if sound >= (15 if voiced else 25) and (voiced or ((tone[s:e] > 0.6) & (level[s:e] > top - 20)).sum() <= 3):
                air.append(((10 ** (level[s:e] / 10)).sum() if voiced else sound, s, e, b))
    if not air:
        return None
    _, s, e, b = max(air)
    gap = media.loud(x[b * f:, None]) - media.loud(x[s * f:e * f, None])
    return tidy(x[s * f:e * f], db - min(14, max(0, gap)))


def form(fields, files):
    """網頁表單的格式。files：{欄位: (檔名, 內容)}。"""
    cut = "----shotdesk" + os.urandom(8).hex()
    b = b""
    for k, v in fields.items():
        b += ('--%s\r\nContent-Disposition: form-data; name="%s"\r\n\r\n' % (cut, k)).encode() + str(v).encode("utf-8") + b"\r\n"
    for k, (name, data) in files.items():
        b += ('--%s\r\nContent-Disposition: form-data; name="%s"; filename="%s"\r\nContent-Type: audio/wav\r\n\r\n' % (cut, k, name)).encode() + data + b"\r\n"
    return b + ("--%s--\r\n" % cut).encode(), {"Content-Type": "multipart/form-data; boundary=" + cut}


class Voices:
    def __init__(self, cfg, store):
        self.cfg, self.store = cfg, store
        exe, v = ".exe" if proc.WIN else "", cfg["voice"]
        cpu, env = bool(v.get("cpu")), machine.gpu_env(cfg["device"]["name"])
        self.keep, self.deaf = cfg.path("work", "voices"), 0
        os.makedirs(self.keep, exist_ok=True)
        self.at = "http://127.0.0.1:%d" % v["breezy_port"]
        self.at2 = "http://127.0.0.1:%d" % v["acting_port"]
        self.basic = proc.Server("基本聲音", [cfg.path("tools", "codec", "bin", "tts-server" + exe), "--backbone", cfg.path("voice", "breezy", "breezyvoice-lm-q8_0.gguf"),
                                               "--model", cfg.path("voice", "breezy", "breezyvoice-codec-q8_0.gguf"), "--port", v["breezy_port"], "--voice-dir", self.keep, "--allow-voice-create"]
                                 + (["--n-threads", max(2, (os.cpu_count() or 4) - 1)] if cpu else ["--gpu"]),
                                 cfg.path("logs", "voice-basic.log"), ready=lambda: proc.call(self.at + "/v1/audio/voices", wait=5) is not None, env=env, wait=180)
        self.acting = proc.Server("表演聲音", [cfg.path("tools", "acting", "breeze-server" + exe), cfg.path("voice", "acting", "breeze-tts-2-q8_0.gguf"), "--port", v["acting_port"],
                                              "--voices-dir", os.path.join(self.keep, "acting"), "--ws-port", -1, "--no-warmup"] + (["--cpu"] if cpu else []),
                                  cfg.path("logs", "voice-acting.log"), ready=lambda: proc.call(self.at2 + "/health", wait=5) is not None, env=env, wait=180)

    def stop(self):
        self.basic.stop()
        self.acting.stop()

    def loaded(self):
        return self.basic.alive() or self.acting.alive()

    # ------------------------------------------------------------ 耳朵
    def listen(self, items, split=None):
        """請耳朵聽幾段，跟稿子對。items 是 [(聲音, 稿子)]；split 是 (整句, [一小段一小段])，順便問每一小段該唸哪些字。

        還沒裝、或它自己出錯，回 None：少這一關照樣能唸，只是字要他自己聽。"""
        at, tmp, pad = self.cfg.path("models", "ear"), self.cfg.path("work", "ear", str(os.getpid())), np.zeros(SR // 10, np.float32)      # 每個程式自己一格：兩個同時在聽，檔名一樣會聽到對方那段
        if self.deaf > 1 or not all(os.path.isfile(os.path.join(at, f)) for f in ear.FILES):
            return None
        os.makedirs(tmp, exist_ok=True)

        def put(name, x):
            path = os.path.join(tmp, name + ".wav")
            media.save(path, np.concatenate([pad, x, pad]), SR)
            return path
        job = {"models": at, "items": [{"wav": put("a%d" % i, x), "text": t} for i, (x, t) in enumerate(items)]}
        if split:
            job["split"] = {"text": split[0], "wavs": [put("b%d" % i, x) for i, x in enumerate(split[1])]}
        try:
            p = subprocess.run([sys.executable.replace("pythonw", "python"), "-s", "-X", "utf8", os.path.join(core.ROOT, "home", "ear.py")], input=json.dumps(job, ensure_ascii=False).encode("utf-8"),
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300, creationflags=proc.HIDE)
            if p.returncode:
                raise RuntimeError(p.stderr.decode("utf-8", "replace").strip().splitlines()[-1] if p.stderr.strip() else "沒說原因")
            got, self.deaf = json.loads(p.stdout.decode("utf-8").splitlines()[-1]), 0
            return got
        except (OSError, ValueError, IndexError, RuntimeError, subprocess.SubprocessError) as e:
            self.deaf += 1                            # 連續兩次就不再試，不要每句都等它；重開主機才會再試
            print("耳朵沒聽成：%s" % str(e)[:200], flush=True)
            return None
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    # ------------------------------------------------------------ 兩顆模型各自的叫法
    def ask_basic(self, text, ref, seed):
        self.basic.start()
        b = {"model": "breezyvoice", "input": text, "voice": {"id": self.known(ref)}, "response_format": "wav", "speed": 1.0, "seed": seed}
        r = proc.call(self.at + "/v1/audio/speech", b, wait=900, raw=True)
        i = r.index(b"data") + 8                      # 檔頭寫的長度不準，自己從資料開頭算
        return np.frombuffer(r[i:i + (len(r) - i) // 2 * 2], "<i2").astype(np.float32) / 32768

    def known(self, ref):
        """參考錄音先登記一次，之後直接用。伺服器忘記了就重新登記。"""
        key = "voice:" + hashlib.sha1((ref["key"] + "\0" + ref["text"]).encode()).hexdigest()[:16]
        have = proc.call(self.at + "/v1/audio/voices")
        have = {v.get("id") if isinstance(v, dict) else v for v in (have.get("voices") or have.get("data") or [])} if isinstance(have, dict) else set()
        vid = self.store.get(key)
        if vid not in have:
            b, h = form({"name": key.replace(":", "_"), "ref_text": ref["text"]}, {"audio_sample": ("ref.wav", ref["wav"])})
            vid = proc.call(self.at + "/v1/audio/voices", b, head=h, wait=300)["id"]
            self.store.set(key, vid)
        return vid

    def ask_acting(self, text, say, cfg, ref, seed):
        f = {"text": easy(text), "cfg_scale": cfg, "seed": seed}
        if say:
            f["instruction"] = say
        if ref:
            f["ref_text"] = ref["text"]
        return self.send("/v1/audio/speech", f, {"ref_audio": ("ref.wav", ref["wav"])} if ref else {})

    def ask_swap(self, x, text, ref, again=0):
        """x 是別人演的那段：字、停頓、快慢照它，聲音換成 ref 這個人。

        第一次用它的預設，聲音最不會混到原本那個人，但是每次做出來都一樣。again 是第幾次重做：放寬一點才會換一個版本，掉字、重複字的時候作者也建議這樣調。"""
        return self.send("/v1/audio/convert", {**({"text": easy(text)} if text else {}), "ref_text": ref["text"], **({"temperature": 0.6, "top_k": 20, "seed": 42 + again} if again else {})},
                         {"source": ("me.wav", pack(x)), "ref_audio": ("ref.wav", ref["wav"])})

    def send(self, path, fields, files):
        self.acting.start()
        b, h = form(fields, files)
        for _ in range(60):
            try:
                r = proc.call(self.at2 + path, b, head=h, wait=900, raw=True)
                return np.frombuffer(r[:len(r) // 2 * 2], "<i2").astype(np.float32) / 32768
            except urllib.error.HTTPError as e:
                if e.code != 409:                     # 409 是還在忙上一句
                    raise
                time.sleep(1)
        raise proc.Dead("表演聲音一直在忙")

    # ------------------------------------------------------------ 用誰的聲音當底
    def ref(self, person, how, name=""):
        """參考錄音。有這種語氣的就用這種，沒有就用播報或講話的（情境的 base 寫哪一種比較近）；一段都沒有就用編的。回傳 (錄音, 是不是真的錄了這種語氣)。"""
        mine = (person or {}).get("voice") or {}
        for k in [how, HOW.get(how, {}).get("base") or "anchor", "anchor", "chat"] + list(mine):
            p = self.store.media_path(mine.get(k)) if mine.get(k) else None
            if p:
                m = next((m for m in self.store.media(mine[k], "voice") if m["id"] == mine[k]), {})
                text = ((person.get("said") or {}).get(k) or "").strip() or m.get("said") or HOW[k]["read"]
                x, made = media.load(p, SR)[:SR * 20, 0], bool(m.get("nc"))      # nc：挑的是機器編的
                return {"key": mine[k], "text": text, "wav": pack(x), "who": person.get("id"), "sec": len(x) / SR, "nc": made}, k == how and not made
        return self.stand_in(person, name), False

    def stand_in(self, person, name=""):
        """沒有錄音、也還沒挑的：用編好的第一個，沒編過就先編一個。編好就固定，不會每句換一個人。"""
        text = HOW["chat"]["read"]
        if person:
            m = next((m for m in self.store.media(person["id"] + "_M", "voice") if self.store.media_path(m["id"])), {})
            key, text = m.get("id") or self.invent(person), m.get("said") or text
            path = self.store.media_path(key)
        else:
            key = "extra_" + hashlib.sha1((name or "").encode()).hexdigest()[:6]
            path = os.path.join(self.keep, key + ".wav")
            if not os.path.isfile(path):
                media.save(path, self.made_up(not re.search(r"[女姐姊妹媽婆她]|小姐|阿姨|太太", name or ""), 45, key)[0], SR)
        with open(path, "rb") as f:
            return {"key": key, "text": text, "wav": f.read(), "who": (person or {}).get("id") or key, "sec": 6, "nc": True}

    def invent(self, person, want="", way=None, like=None):
        """照性別和年齡編一個聲音，存進他的資料夾。選角板聽得到，用哪個由他挑。

        want 是他寫的「想要怎樣的聲音」，way 是第幾個候選。like 是副導照他寫的和背景想的其中一種講法 [中文說明, 英文]，有就照它編。
        沒有副導就把他寫的那句直接給機器；什麼都沒寫，每個候選往不同方向編。"""
        mid, man = self.store.next_media(person["id"], "M"), person.get("sex") == "M"
        name, say, to = (*like, aim(want)) if like else ("照你寫的", want, aim(want)) if want else WAYS[way % len(WAYS)] if way is not None else ("", "", "")
        if say and not like and say.isascii():
            say = "%s voice is %s." % ("His" if man else "Her", say)
        x, hz = self.made_up(man, person.get("age"), mid, say, to, to == "high" and bool(want), 2 if like else 1.5)
        path = self.store.path("library", person["id"], mid + ".wav")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        media.save(path, x, SR)
        self.store.add_media(mid, "voice", path, type="audio/wav", size=os.path.getsize(path), dur=round(len(x) / SR, 2), nc=True, tone="、".join(filter(None, [high(hz, man), name])))
        return mid

    def made_up(self, man, age, seed, want="", to="", sharp=False, cfg=1.5):
        """表演聲音不用錄音也能編一個人（試聽過，像台灣人）。每個種子是不同的人。沒填年齡就不講幾歲。回傳 (聲音, 多高)。

        指令寫「低」，十個有三四個出來不低，所以編完量一次：該低的不低、該高的不高、悶住的，換一個再編，最多三次，都不行就拿最接近的。
        太尖的也換：聽起來像小孩，跟大人的臉對不上。他自己寫要高的（sharp）就不管。"""
        text, best = HOW["chat"]["read"], None
        say = "A Taiwanese %s%s speaking Mandarin with a natural Taiwanese accent in an everyday voice." % ("man" if man else "woman", ", about %d years old," % age if age else "")
        say += " " + want if want else ""
        line, dull = HIGH["M" if man else "F"], DULL["M" if man else "F"]
        for turn in range(3 if want else 1):
            at = int(hashlib.sha1((seed + "x" * turn).encode()).hexdigest()[:6], 16)
            x, _ = self.sane(lambda again, off: self.ask_acting(easy(text, off), say, cfg, None, at + again), -23, text, HOW["chat"]["rate"])
            if x is None:
                continue
            hz, air = tone(x)
            bad = (air < dull) * 1000 + (max(0, hz - line[0] - 8) if to == "low" else max(0, line[1] - hz) if to == "high" else 0) + (0 if sharp else max(0, hz - line[3]))
            if best is None or bad < best[0]:
                best = bad, x, hz
            if bad < 8:
                break
        if best is None:
            raise RuntimeError("編出來是空的，再按一次試試")
        return best[1:]

    # ------------------------------------------------------------ 唸一句
    def line(self, l, person, start=0, mood=""):
        """一句話或一段呼吸，做幾個版本。一次給一個：(聲音, 說明)。start 是已經做過幾個，種子才不會重複。
        mood 是他自己形容的語氣（快哭出來、壓著火），副導翻成英文的那句；沒翻就是中文。"""
        if l["kind"] == "breath":
            yield from self.breathe(l, person, start)
            return
        how = HOW.get(l.get("how") or "chat", HOW["chat"])
        plain, marked, act = said(l), aloud(l.get("spell") or l.get("text")), how["act"]
        if not re.search(r"[^\W_]", plain):              # 只有「……」：引擎會亂唸一串聲音出來
            raise RuntimeError("這句沒有字可以唸。要他不說話，就寫成動作")
        say = (person or {}).get("sex") == "M" and act.get("him") or act["say"]      # 指令裡寫到「她」的，男生有自己的一句
        cfg, db = act["cfg"], how["db"]
        if mood:
            own = "Speaking %s." % mood if mood.isascii() else "用%s的語氣說話。" % mood
            say, cfg = own if how["key"] == "chat" else say + " " + own, max(cfg, 2.5)
            db = min(db, HOW["whisper"]["db"] + 3) if any(w in l.get("mood", "") for w in HOW["whisper"]["words"]) else db      # 「小聲，生氣」：生氣，但是小聲
        ref, same = self.ref(person, how["key"], l.get("name"))
        if core.lead(l):
            yield from self.sigh(l, plain, how, say, ref, start, bool(mood))
            return
        for by, k in [("acting", 0), ("acting", 1)] + [("basic", 0)] * bool(same and not mood or MARK.search(l.get("spell") or "")):      # 基本聲音不會演，有寫語氣的就不多唸它
            seed = 7 + 13 * (start + k)
            x, off = self.sane((lambda again, off: self.ask_basic(marked, ref, seed + 1009 * again)) if by == "basic" else
                          (lambda again, off: self.ask_acting((act["tag"] + " " + easy(plain, off)).strip(), say, cfg, ref, seed + 1009 * again)), db, plain, how["rate"])
            if x is not None and how.get("shake"):           # 坐在按摩椅上：唸完再加椅子的震動
                x = tidy(shake(x, seed, how["shake"]), how["db"])
            if x is not None:
                yield x, {"by": by, "nc": by == "acting" or bool(ref.get("nc")), **told(off)}

    def alike(self, l, person, path, again=0):
        """你自己演的那段，換成他的聲音。AI 演得不自然就用這個：戲是你的，聲音是他的。同一段再換一次，again 就加 1。"""
        if l["kind"] != "say":                        # 引擎要有字才換得準；而且吸氣、喘氣聽不出是誰
            raise RuntimeError("呼吸不用換聲音，直接用你錄的那段就好")
        how = HOW.get(l.get("how") or "chat", HOW["chat"])
        x, text, ref = tidy(media.load(path, SR)[:SR * 60, 0], -23), said(l), self.ref(person, how["key"], l.get("name"))[0]
        if x is None:
            raise RuntimeError("你錄的那段聽不到聲音，再錄一次")
        y, off = alike.best(x, text, lambda k: self.ask_swap(x, text, ref, again * TRIES + k), self.listen, TRIES)
        y = None if y is None else tidy(y, how["db"])
        if y is None:
            raise RuntimeError("換出來是空的，再按一次試試")
        yield y, {"by": "alike", "nc": True, **told(off)}

    def sigh(self, l, plain, how, say, ref, start, mood=False):
        """先嘆一口氣再講：整句一口氣演完，不切。做兩個版本，聽得到那口氣的才算。

        導演說像的那段，嘆氣很輕：開口前漏一口氣，第一個字拖長往下掉。寫成又長又大聲的嘆氣，他說不像。所以指令只寫累，不寫嘆氣多大聲。"""
        import prompt
        b, n, last, off = prompt.breath(l["lead"]), 0, None, []
        say = b["first"] if how["key"] in ("chat", "tired", "pant") and not mood else say + " " + b["first"]
        for k in range(6):
            x = tidy(self.ask_acting(b["tag"][0] + " " + easy(plain, off), say, 2.5, ref, 7 + 13 * k + 1009 * start), how["db"])
            if x is None:
                continue
            last = x
            if breath_of(x, how["db"], len(re.sub(r"\W", "", plain)), True) is not None:
                got = self.listen([(x, plain)])
                bad = got and alike.names(plain, got["rows"][0])
                yield x, {"by": "acting", "nc": True, **told(bad)}
                off = off + (bad or [])
                n += 1
                if n == 2:
                    return
        if not n and last is not None:                # 六次都直接開口：給他聽最後那次，總比沒有好
            yield last, {"by": "acting", "nc": True}

    def breathe(self, l, person, start):
        """呼吸跟旁邊那句話（beside）一起生，再把話切掉。旁邊沒有人講話，就借這種語氣的稿子。

        指令要寫得很白：很大聲、聽得到、停一下再講（rules.js 的 breaths）。寫含蓄了它會跳過呼吸，直接開口。"""
        import prompt
        b, near = prompt.breath(l.get("text")), l.get("beside") or {}
        how, n = HOW.get(near.get("how") or "chat", HOW["chat"]), 0
        if not b["tag"]:                              # 試過 3 次：兩次變成「嗯」「噢」，一次沒聲音
            raise RuntimeError("機器做不出「%s」的聲音，按「自己演一次」錄一段" % l["text"])
        ref, _ = self.ref(person, "chat" if how["key"] == "whisper" else how["key"], l.get("name"))      # 氣音沒有音高，會分不出哪裡開始講話
        text = ""
        for part in re.split(r"[\W_]+", (re.sub(r"^[欸誒喂嗨哈啊喔哦嗯唉哎好\W]+", "", said(near)) + "，" + how["read"]).strip("，")):
            text += part                              # 八個字就夠它入戲。標點和開頭的「欸、好」拿掉，它才不會講一個字就停，被當成呼吸
            if len(text) >= 8:
                break
        text = text[:16]
        for k in range(6):
            x = breath_of(self.ask_acting(b["tag"][k % 2] + " " + text + "。", b["say"], 3, ref, 11 + 7 * k + 1009 * start), how["db"],
                          len(text), bool(b.get("voiced")))
            if x is not None:
                yield x[:SR * 4], {"by": "acting", "nc": True}
                n += 1
                if n == 2:
                    return
        if not n:
            raise RuntimeError("試了 6 次都沒有呼吸聲。換個寫法，或按「自己演一次」錄一段")

    def sane(self, ask, db, text, rate):
        """唸一次，長度不合理（唸到一半就停、或一直拖）或字不對就換一次，最多三次，留最好的。回傳 (聲音, 還不對的字)。

        ask(第幾次, 前面幾次唸錯過的字)：表演聲音再唸的時候，那幾個字會換一種寫法給它看（easy）。"""
        want, top, bad = max(0.4, len(re.sub(r"\W", "", text)) / rate), (None, None, 99), []
        for again in range(3):
            x = tidy(ask(again, bad), db)
            if x is None:
                continue
            if not want * 0.45 < len(x) / SR < want * 2.6 + 1:
                top = (x, None, 98) if top[2] >= 98 else top
                continue
            got = self.listen([(x, text)])
            off, low = (alike.names(text, got["rows"][0]), alike.slips(text, got["rows"][0])) if got else (None, [])
            if len(off or []) + len(low) / 99 < top[2]:
                top = (x, off, len(off or []) + len(low) / 99)
            if not off and not low:
                break
            bad = bad + (off or []) + low
        return top[:2]


def told(off):
    """跟著聲音一起記下來的：耳朵聽起來不對的字。沒裝耳朵就不記，才不會變成「都對」。"""
    return {} if off is None else {"off": "".join(off)[:12]}


def easy(text, off=()):
    """只給表演聲音看的寫法。有些繁體字它換幾次種子都唸成別的音（「民眾」變「林村」，「櫃檯」變「控台」），同一個字寫成簡體就對。
    一個字兩種唸法、它常挑錯的（「還給我」唸成「孩給我」），換成同音字（ear.py 的 spell）。

    LOOK 那幾個一開始就換。其他的，前面被耳朵聽出不對（off）才換那幾個字。稿子和畫面上的字都不動，整句都換怕腔調跑掉。"""
    return "".join(SIMPLE.get(c, c) if c in LOOK or c in off else c for c in ear.spell(text))


def said(l):
    """這句話實際要唸的字：拿掉注音，數字寫成國字。"""
    return aloud(MARK.sub("", l.get("spell") or "") or l.get("text") or "")


def pack(x):
    """小數陣列 → WAV 檔的內容。"""
    import io
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
    return b.getvalue()


def rate(sec, text):
    """錄音跟文字對不對得起來：每秒 1.8 到 8 個字才像真的。"""
    n = len(re.sub(r"\W", "", text))
    return sec <= 0 or 1.8 <= n / sec <= 8


if __name__ == "__main__":
    print(json.dumps({t: aloud(t) for t in ("2個人", "10:30", "9.5%", "2026年")}, ensure_ascii=False))

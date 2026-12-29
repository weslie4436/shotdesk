# -*- coding: utf-8 -*-
"""唸台詞。兩顆聲音模型分工：

  基本聲音（BreezyVoice）      台灣腔，讀音可以用注音指定。聽不懂「小聲一點」這種指示，語氣完全跟著參考錄音走。
  表演聲音（Breeze TTS 2）     聽得懂表演指示，會氣音、嘆氣、喘。只能非商用，口音要用耳朵確認。

平常的話用基本聲音唸兩個版本；氣音、疲累、喘和呼吸用表演聲音唸兩個版本。版本都留著給你挑。
"""
import hashlib
import json
import os
import re
import time
import urllib.error
import wave

import numpy as np

import core
import machine
import media
import proc

R = core.R
HOW = core.table("how")
SR = 24000
MARK = re.compile(r"\[:[^\]]*\]")                     # 注音記號，例：長[:ㄓㄤ3]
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
        self.keep = cfg.path("work", "voices")
        os.makedirs(self.keep, exist_ok=True)
        self.at = "http://127.0.0.1:%d" % v["breezy_port"]
        self.at2 = "http://127.0.0.1:%d" % v["acting_port"]
        self.basic = proc.Server("台灣腔聲音", [cfg.path("tools", "codec", "bin", "tts-server" + exe), "--backbone", cfg.path("voice", "breezy", "breezyvoice-lm-q8_0.gguf"),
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
        self.acting.start()
        f = {"text": text, "cfg_scale": cfg, "seed": seed}
        if say:
            f["instruction"] = say
        if ref:
            f["ref_text"] = ref["text"]
        b, h = form(f, {"ref_audio": ("ref.wav", ref["wav"])} if ref else {})
        for _ in range(60):
            try:
                r = proc.call(self.at2 + "/v1/audio/speech", b, head=h, wait=900, raw=True)
                return np.frombuffer(r[:len(r) // 2 * 2], "<i2").astype(np.float32) / 32768
            except urllib.error.HTTPError as e:
                if e.code != 409:                     # 409 是還在忙上一句
                    raise
                time.sleep(1)
        raise proc.Dead("表演聲音一直在忙")

    # ------------------------------------------------------------ 用誰的聲音當底
    def ref(self, person, how, name=""):
        """參考錄音。有這種語氣的就用這種，沒有就用播報或講話的；一段都沒有就用頂替的。回傳 (錄音, 是不是正好這種語氣)。"""
        mine = (person or {}).get("voice") or {}
        for k in [how, "anchor", "chat"] + list(mine):
            p = self.store.media_path(mine.get(k)) if mine.get(k) else None
            if p:
                text = ((person.get("said") or {}).get(k) or "").strip() or HOW[k]["read"]
                x = media.load(p, SR)[:SR * 20, 0]
                return {"key": mine[k], "text": text, "wav": pack(x), "who": person.get("id"), "sec": len(x) / SR}, k == how
        return self.stand_in(person, name), False

    def stand_in(self, person, name=""):
        """還沒有錄音的角色：女的先用聯發科公開的範例錄音，男的先請表演聲音照年齡編一個。編好就固定，不會每句換一個人。"""
        man = person.get("sex") == "M" if person else not re.search(r"[女姐姊妹媽婆她]|小姐|阿姨|太太", name or "")
        sample = self.cfg.path("voice", "sample", "example.wav")
        if not man and os.path.isfile(sample):
            with open(sample, "rb") as f:
                return {"key": "sample", "text": SAMPLE, "wav": pack(media.load(sample, SR)[:, 0]), "who": "", "sec": 17}
        who = (person or {}).get("id") or "extra_" + hashlib.sha1((name or "").encode()).hexdigest()[:6]
        path, text = os.path.join(self.keep, "made_%s.wav" % who), HOW["chat"]["read"]
        if not os.path.isfile(path):
            age = (person or {}).get("age") or 45
            say = "A Taiwanese %s, about %d years old, speaking Mandarin with a natural Taiwanese accent in an everyday voice." % ("man" if man else "woman", age)
            x = tidy(self.ask_acting(text, say, 1.5, None, int(hashlib.sha1(who.encode()).hexdigest()[:6], 16)), -23)
            if x is None:
                raise RuntimeError("編不出頂替的聲音")
            media.save(path, x, SR)
        with open(path, "rb") as f:
            return {"key": "made_" + who, "text": text, "wav": f.read(), "who": who, "sec": 6, "nc": True}

    # ------------------------------------------------------------ 唸一句
    def line(self, l, person, start=0):
        """一句話或一段呼吸，做幾個版本。一次給一個：(聲音, 說明)。start 是已經做過幾個，種子才不會重複。"""
        how = HOW.get(l.get("how") or "chat", HOW["chat"])
        if l["kind"] == "breath":
            import prompt
            b = prompt.breath(l.get("text"))
            ref, _ = self.ref(person, "chat", l.get("name"))
            for k in range(2):
                x = tidy(self.ask_acting(b["tag"], b["say"], 2.5, ref, 11 + 7 * (start + k)), -33)
                if x is not None:
                    yield x[:SR * 4], {"by": "acting", "nc": True}
            return
        plain = MARK.sub("", l.get("spell") or "") or l.get("text") or ""
        marked = aloud(l.get("spell") or l.get("text"))
        ref, same = self.ref(person, how["key"], l.get("name"))
        want = max(0.4, len(re.sub(r"\W", "", plain)) / how["rate"])
        act = how["by"] == "acting"
        plan = [("acting", k) for k in range(2)] * act + [("basic", k) for k in range(2 if not act else 1)] * (not act or same)
        for by, k in plan:
            for again in range(3):                    # 偶爾會唸到一半就停、或一直拖，長度不合理就換一次
                seed = 7 + 13 * (start + k) + 1009 * again
                if by == "basic":
                    x = self.ask_basic(marked, ref, seed)
                else:
                    a = how["act"]
                    x = self.ask_acting((a["tag"] + " " + aloud(plain)).strip(), a["say"], a["cfg"], ref, seed)
                x = tidy(x, how["db"])
                if x is not None and want * 0.45 < len(x) / SR < want * 2.6 + 1:
                    break
            if x is not None:
                yield x, {"by": by, "nc": by == "acting" or bool(ref.get("nc")), **({"stand": True} if ref["key"] == "sample" or ref["key"].startswith("made_") else {})}


SAMPLE = "在密碼學中，加密是將明文資訊改變為難以讀取的密文內容，使之不可讀的方法。只有擁有解密方法的對象,經由解密過程才能將密文還原為正常可讀的內容。"      # 聯發科附的範例錄音的稿子，一個標點都不要改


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

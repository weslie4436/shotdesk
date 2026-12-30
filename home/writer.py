# -*- coding: utf-8 -*-
"""本地副導（Ollama 跑的 Gemma）。做兩件事：

  1. 把你隨口講的一場戲寫成劇本格式
  2. 把中文的動作翻成影片模型看得懂的英文，翻過的會記住，不會每晚重翻

它跟影片模型搶同一張顯示卡，所以整晚的翻譯一次做完就卸掉，再開始拍。
"""
import hashlib
import re

import core
import machine
import models
import proc

R = core.R

SCRIPT = """你是台灣短片的副導。導演會用平常講話的方式說一場戲，你把它寫成可以直接拍的劇本。

只能用這三種行，一行一件事，前後不要加說明：
△ 動作。只寫鏡頭拍得到的動作，寫清楚手在哪裡、看哪裡。
角色名（語氣，方向）：台詞
（吸一口氣）或（嘆一口氣）或（停 1 秒）

語氣只有這些：%s。普通講話就不用寫。
方向只有這些：轉頭向左、轉頭向右、低頭、背對、畫面外左邊、畫面外右邊。對著鏡頭講就不用寫。

規矩：
- 台詞用台灣人平常講話的用詞和語氣，一句不超過 25 個字，不要像在念稿，播報的部分除外。
- 不要用中國的用詞和流行語，例如破防、視頻、屏幕、質量、信息、靠譜、給力、小夥伴。
- 照導演講的寫，不要自己加劇情，不要寫心情、旁白、場景標題、鏡頭術語、編號。
- 全長大約 20 到 60 秒，除非導演有說。
- 有聲音從旁邊進來的，用畫面外。
- 用到 %s 這幾種語氣的時候，要演的東西直接寫進台詞：結巴寫「影響三……三萬戶」，停一下寫「……」，乾笑寫「哈哈」，忍痛就把句子拆短。

例子：
△ 女主播把稿子對齊，抬頭看鏡頭。
女主播（播報）：各位觀眾晚安。
導播（畫面外左邊，急）：稿子反了。
（停 1 秒）
△ 她低頭看了一眼，把稿子轉過來，嘴角僵了一下。
女主播（強裝鎮定）：我們先來看今天的天氣。"""

ENGLISH = """You translate stage directions from Traditional Chinese (Taiwan) into plain English for a video generation prompt.

Rules:
- Present tense, concrete visible actions, in the order they happen. Say which hand, which way, how fast, when the source says so.
- %s "left" and "right" are the left and right of the frame.
- State what is there. If the source says something does not happen, leave it out.
- Add nothing: no mood words, no beauty words, no camera words, no explanation.
- Answer with the English sentence or sentences only."""
TAGGED = "PERSON1, PERSON2 and so on stand for people's names. Keep each one exactly as written."
PLAIN = 'Call people "she", "he" or "they", the same way the source does. Never invent a name or a label.'


class Writer:
    def __init__(self, cfg, store):
        self.cfg, self.store = cfg, store
        self.at, self.using = "http://127.0.0.1:%d" % cfg["writer"]["port"], ""
        self.server = proc.Server("本地副導", [cfg.path("tools", "ollama", "ollama.exe" if proc.WIN else "ollama"), "serve"], cfg.path("logs", "writer.log"),
                                  ready=lambda: proc.call(self.at + "/api/version", wait=5),
                                  env={**machine.gpu_env(cfg["device"]["name"]), "OLLAMA_HOST": self.at[7:], "OLLAMA_MODELS": cfg.path("models", "ollama"), "OLLAMA_NUM_PARALLEL": "1",
                                       "OLLAMA_MAX_LOADED_MODELS": "1", "OLLAMA_NOPRUNE": "1"}, wait=60)

    @property
    def model(self):
        """現在請哪一顆。你在進階設定換了，下一件事就換人做。"""
        return models.writer(self.cfg)

    def loaded(self):
        return self.server.alive()

    def stop(self):
        """卸載，顯示卡整張還給影片。"""
        if self.server.alive():
            try:
                proc.call(self.at + "/api/generate", {"model": self.using or self.model, "keep_alive": 0}, wait=20)
            except OSError:
                pass
        self.server.stop()

    def ask(self, system, user, warm=0.3, wait=600, images=None):
        gone = models.trouble(self.cfg, "writer")
        if gone:
            raise proc.Dead(gone)
        model = self.model
        if self.using and self.using != model:       # 換過人：舊的先請出去，兩顆一起放不下
            self.stop()
        self.using = model
        self.server.start()
        m = {"role": "user", "content": user, **({"images": images} if images else {})}
        r = proc.call(self.at + "/api/chat", {"model": model, "stream": False, "think": False, "keep_alive": "5m",
                                              "messages": [{"role": "system", "content": system}, m], "options": {"temperature": warm, "min_p": 0.05, "num_ctx": 8192, "num_predict": 1600}}, wait=wait)
        return re.sub(r"<think>.*?</think>", "", (r.get("message") or {}).get("content") or "", flags=re.S).strip()

    # ------------------------------------------------------------ 寫劇本
    def script(self, idea, people=(), title=""):
        names = "、".join("%s（%s，%s 歲）" % (p["name"], "男" if p.get("sex") == "M" else "女", p.get("age") or "") for p in people if p.get("name"))
        ask = "導演說：\n%s\n" % idea.strip() + ("\n有這些角色可以用，名字照寫：%s\n" % names if names else "") + ("這場叫「%s」。\n" % title if title else "")
        best, least = "", 1e9
        for warm in (0.6, 0.8, 0.5):                 # 格式不對、夾了亂碼或中國用詞就重寫，三次裡挑毛病最少的
            got = clean(self.ask(SCRIPT % ("、".join(h["label"] for h in R["how"] if h["key"] != "chat"), "、".join(h["label"] for h in R["how"] if h.get("scene"))), ask, warm))
            bad = len(odd(got, ask)) + (0 if usable(got) else 100)
            if got and bad < least:
                best, least = got, bad
            if got and not bad:
                break
        if not best:
            raise RuntimeError("副導沒有寫出東西")
        return best

    # ------------------------------------------------------------ 中文動作 → 英文
    def known(self, text):
        """翻過的直接拿。沒翻過回 None。英文的不用翻。"""
        text = (text or "").strip()
        if not re.search(r"[\u3400-\u9fff]", text):
            return text
        return self.store.get(self.key(text))

    def key(self, text):
        return "en:" + hashlib.sha1((self.model + "\0" + text).encode("utf-8")).hexdigest()

    def english(self, text):
        got = self.known(text)
        if got is not None:
            return got
        tags = set(re.findall(r"PERSON\d+", text))
        for warm in (0.1, 0.5, 0.8):
            en = " ".join(self.ask(ENGLISH % (TAGGED if tags else PLAIN), text.strip(), warm).split()).strip('"“”')
            same = set(re.findall(r"PERSON\d+", en)) == tags
            if en and same and not re.search(r"[^\W\d_A-Za-z\u00c0-\u00ff]", en) and len(en) < 40 + len(text) * 12:      # 只能有英文字母
                self.store.set(self.key(text), en)
                return en
        return text                                  # 翻不好就照用中文，take 上會註明


def clean(s):
    """模型有時會自己加粗體、編號或開場白，拿掉。"""
    out = []
    for x in s.replace("```", "\n").splitlines():
        x = re.sub(r"\*\*|__|^#+\s*|^\s*[-•]\s+|^\s*\d+[.、]\s*", "", x).strip()
        x = re.sub(r"^[▲∆Δ]\s*", "△ ", x)
        x = re.sub(r"^△(?=\S)", "△ ", x)
        if x and not re.match(r"^(劇本|以下|場景|時間|地點|人物|好的|當然)[：:，,]?", x):
            out.append(x)
    return "\n".join(out)


MAINLAND = "破防 視頻 音頻 屏幕 質量 信息 靠譜 給力 小夥伴 牛逼 絕絕子 接地氣 走心 攝像頭 打印 軟件 硬件 網絡 早上好".split()
LATIN = {"ok", "cut", "line", "app", "email", "wifi", "youtube", "facebook", "instagram", "pizza", "kitty"}


def odd(s, known=""):
    """不該出現的字：亂碼字母、簡體字、中國用詞。known 是導演自己講的話，裡面有的都算正常。"""
    out = [w for w in MAINLAND if w in s and w not in known]
    for w in re.findall(r"[^\W\d_\u2e80-\u9fff\uf900-\ufaffˇˊˋ˙]+", s):
        if re.fullmatch(r"[A-Z]{1,5}", w) or w.lower() in LATIN or w.lower() in known.lower():
            continue
        out.append(w)
    for c in set(re.findall(r"[\u4e00-\u9fff]", s)) - set(known):
        try:
            c.encode("cp950")                        # 台灣電腦打不出來的字，多半是簡體
        except UnicodeEncodeError:
            out.append(c)
    return out


def usable(s):
    rows = s.splitlines()
    ok = [x for x in rows if x[0] in "△（(" or re.match(r"^[^：:（(]{1,12}\s*(?:[（(][^）)]*[）)])?\s*[：:]\s*\S", x)]
    return len(rows) >= 2 and len(ok) >= len(rows) * 0.8


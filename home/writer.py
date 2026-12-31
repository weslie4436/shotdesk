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

SCRIPT = """你是台灣短片的副導。導演只講一個想法，剩下的你補齊：機器架在哪、畫面裡有什麼、誰從哪裡走到哪裡、台詞怎麼接、停在哪裡。寫好導演會看、會改，所以每一行都要具體，拍得出來。
導演講到的事每一件都要拍到，故事不要換掉。他沒講的你決定。

導演的品味，每一場都照做，他這次另外講的優先：
{taste}

{cast_line}只有這四種行，一行一件事，前後不要加說明：
{lens_line}△ 動作和走位。
名字（語氣，方向）：台詞
（停 1 秒）或（吸一口氣）或（嘆一口氣）

{where}

語氣只有：{how}。平常講話不用寫。{air}
方向只有：轉頭向左、轉頭向右、低頭、背對、畫面外左邊、畫面外右邊。看著對方講話不用寫{straight}。
搶話、打斷別人的那句，括號裡加「打斷」。

規矩：
{lens_rule}- 動作只寫鏡頭拍得到的：手在做什麼、眼睛看哪裡、碰到什麼東西。不寫心情，不寫比喻，不寫旁白。
- 台詞是台灣人平常講話的樣子，一句不超過 25 個字，會講一半、會沒人接、會停一下再講。
- 演員的名字是代號，寫在冒號前面和動作裡。台詞裡要叫人，就叫職稱，或「欸」；叫輩分要看兩個人差幾歲。
- 話講到一半被打斷，句尾寫「……」。{scene}要演的東西直接寫進台詞：結巴寫「影響三……三萬戶」，乾笑寫「哈哈」，忍痛就把句子拆短。
- 不要用中國的用詞，例如視頻、屏幕、質量、信息、靠譜、給力、破防、小夥伴。
{tale_rule}- 一場只講一件事，用 1 到 3 個人，不要再牽扯別人進來。
- 整場 20 到 60 秒，大約 8 到 18 行，除非導演有說。

例子，只學寫法，故事、人名、東西都不要抄：
{example}"""

ENGLISH = """You translate stage directions from Traditional Chinese (Taiwan) into plain English for a video generation prompt. The director has already approved every word of the source.

Rules:
- Present tense, concrete visible actions, in the order they happen. Say which hand, which way, how fast, when the source says so.
- %s "left" and "right" are the left and right of the frame.
- Carry over every detail, including the awkward, clumsy, messy and imperfect ones. Do not tidy up, beautify or soften anything.
- Keep what the source says about framing, camera and things blocking the view.
- State what is there. If the source says something does not happen, leave it out.
- Do not invent anything that is not in the source, and do not explain.
- Answer with the English sentence or sentences only."""
TAGGED = "PERSON1, PERSON2 and so on stand for people's names. Keep each one exactly as written."
PLAIN = 'Call people "she", "he" or "they", the same way the source does. Never invent a name or a label.'


ONAIR = re.compile("主播|記者|播報|新聞|連線|開播|播出|攝影棚")
LIVE = re.compile("播報|連線|開播|播出|攝影棚|唸稿|讀稿")      # 在別的地方：主播去銀行辦事不是在播報，行員更不會用播報的語氣講話


class Place:
    """這場戲在哪裡拍：機器能架在哪、每個機位拍得到哪些位置。副導只能從這裡挑，網頁才排得出來。
    place 是選角庫裡的場景，spec 是照尺寸蓋好的那份規格（自己拍的空景沒有），sees 是網頁算好的 {機位: [位置]}，
    half 是裡面看不到臉的那些（只拍得到身體或手）。"""

    def __init__(self, place=None, spec=None, sees=None, light="", half=None):
        self.name = (place or {}).get("name") or (spec or {}).get("name") or ""
        self.cams = [c for c in ((spec or {}).get("cams") if spec else (place or {}).get("cams")) or [] if c.get("name")]
        self.photo, self.light, self.marks = not spec, light, {}
        self.air = not place and not spec or (spec or {}).get("id") == "SET01" or bool(ONAIR.search(self.name))      # 在攝影棚，會有人對著鏡頭唸稿。沒說在哪就是攝影棚
        for m in (spec or {}).get("marks") or []:
            self.marks[m["id"]] = re.split("[，,]", m["name"])[0]
        self.sit = {self.marks[m["id"]] for m in (spec or {}).get("marks") or [] if m.get("sit")}
        self.sees, self.half = ({c["id"]: list(dict.fromkeys(self.marks[m] for m in (t or {}).get(c["id"]) or [] if m in self.marks)) for c in self.cams} for t in (sees, half))
        if not any(self.sees.values()):              # 換過場景，表對不上了：不講哪裡拍得到，也不挑這個錯
            self.sees = {}

    def cam(self, text):
        """劇本寫的機位是哪一個。寬鬆的程度跟網頁一樣（app/core.js 的 lensOf）。"""
        head = re.split("[，,、；;。]", text.strip())[0].strip()
        ab = re.match(r"^(?:機位|鏡位)?\s*([A-Za-z]\d?)\s*(?:機位|鏡位|機)?$", head)
        for c in self.cams:
            if c["name"] == head or (ab and c["id"] == ab.group(1).upper()):
                return c
        held = sorted((c for c in self.cams if c["name"] in head), key=lambda c: -len(c["name"])) or sorted((c for c in self.cams if len(head) > 1 and head in c["name"]), key=lambda c: len(c["name"]))
        return held[0] if held else None

    def say(self):
        if not self.cams:
            return "這場在「%s」。" % self.name if self.name else ""
        rows = ["這場在「%s」%s。機器只能架在這幾個地方，名字照寫：" % (self.name, "，現在是" + self.light if self.light else "")]
        for c in self.cams:
            rows.append("- %s%s%s" % (c["name"], "：" + c["use"].rstrip("。") + "。" if c.get("use") else "", "拍得到的位置：%s。" % "、".join(self.there(n) + ("（看不到臉）" if n in self.half[c["id"]] else "") for n in self.sees[c["id"]]) if self.sees.get(c["id"]) else ""))
        rows.append("運鏡只有：%s。" % "、".join(m["label"] for m in R["moves"]))
        if self.marks:
            rows.append("人只能待在這些位置，名字照寫，當地點用：%s。走進來、換位置的時候把位置寫出來，例：%s。要站到別人旁邊，就寫「小芬衝到阿明旁邊」。要拍到這個人，就要派到這個機位拍得到的位置；拍不到的地方只能從畫面外出聲。%s%s" % (
                "、".join(map(self.there, dict.fromkeys(self.marks.values()))), "小芬從%s衝到%s" % tuple(map(self.there, self.way()[2:])),
                "有椅子可以坐的只有：%s。其他地方都是站著。" % "、".join(self.there(n) for n in dict.fromkeys(self.marks.values()) if n in self.sit) if self.sit and set(self.marks.values()) - self.sit else "",
                "寫了「看不到臉」的，在那個機位只拍得到他的身體或手，適合擋鏡頭；他要講重要的話、要有表情，就換一個看得到臉的機位。" if self.sees and any(self.half.values()) else ""))
        return "\n".join(rows)

    @staticmethod
    def there(name):
        """「二號窗口的行員」是那個人待的地方。寫成一句話要加「的位子」，不然像是在講人。"""
        return name + "的位子" if re.search("(員|客人|訪客|警衛|另一位|的人)$", name) else name

    def face(self, cam):
        """這個機位看得到臉的位置。一個都沒有（拍手的特寫）就給拍得到的那些。"""
        seen = self.sees.get(cam["id"]) or []
        return [n for n in seen if n not in self.half[cam["id"]]] or seen

    def way(self):
        """示範用的：哪個機位、本來在那裡的人在哪、衝進來的人從哪裡到哪裡。從拍不到的地方，到看得到臉的地方。"""
        names = list(dict.fromkeys(self.marks.values()))
        for c in self.cams:
            near, far = self.face(c), [n for n in names if n not in (self.sees.get(c["id"]) or [])]
            to = [n for n in near[1:] if n not in self.sit] or near[1:]
            if to and far:
                return c, near[0], far[-1], to[0]
        return self.cams[0] if self.cams else None, "", names[-1] if names else "", names[0] if names else ""

    def example(self):
        """例子用這個場景自己的機位和位置寫，它才不會抄到別的地方的名字。"""
        cam, at, *way = self.way()
        sit, stand = "在" + self.there(at) if at else "坐著", "從%s衝到%s" % tuple(map(self.there, way)) if at else "衝進來"
        awkward = next(h["label"] for h in R["how"] if h["key"] == "polite")
        return "\n".join(["演員：阿明演值班的人，小芬演來找他的同事。"] + (["鏡頭：%s，手持。左邊被一疊紙箱擋掉一點。" % cam["name"]] if cam else []) + [
            "△ 阿明%s，一手拿筷子夾便當，眼睛盯著手機。" % sit, "阿明（小聲）：又漲價喔……", "△ 小芬%s，手上抓著一張單子，撞到紙箱。" % stand, "小芬（急，打斷）：你電話怎麼都不接！",
            "（停 1 秒）", "△ 阿明嘴裡還有飯，筷子停在半空。", "阿明（%s）：哈哈，我……我手機沒電。" % awkward])


TALES = "- 演員有寫背景和個性的，照那個演：他碰到事情怎麼反應、怎麼講話、有什麼小動作；旁邊的人平常怎麼對他，演在對方的口氣和動作裡。這場碰不到的不用寫，也不要叫他自己把背景講出來。\n"
OLDER = re.compile(r"(?:^|(?<=[，。！？、…,!?\s]))(阿姨|阿嬤|阿婆|大媽|大嬸|阿伯|阿公|伯伯|大叔|叔叔)(?=[，。！？、…,!?\s]|$)")      # 當面這樣叫人


WAYS = """You cast voice actors in Taiwan. The director tells you in Chinese what the voice should be like, or what kind of person the character is, or both. Think of %(n)d ways this one person could sound that all fit, clearly different from each other, so that the director can choose by ear.
Write %(n)d lines and nothing else. Each line: a Chinese label, then |, then one English sentence.
- The label is Traditional Chinese, at most 10 characters, and says how this one sounds.
- The English sentence starts with "%(His)s voice is" or "%(He)s" and is an instruction for the voice actor, at most 25 words: pitch, tone, pace, energy, attitude, how sentences end.
- Every line keeps what the director asked for. Only the way of doing it changes.
- No age, looks, family, places or things that happen. Never write that %(he)s sounds like a child."""


STORY = 600      # 一個人的背景和個性，一次讀前面這麼多字。選角頁超過會提醒，兩邊要一樣


def stories(cast, told):
    """導演在選角頁寫的背景和個性。想法裡點到名的給整段，其他人只給開頭，讓副導挑人的時候有個印象；裡面提到這場的人的那幾句（誰對誰不好）也給。都沒寫就是空的。"""
    out, here = [], [n for p in cast for n in (p["name"], p.get("alias")) if n and n in told]
    for p in cast:
        text = " ".join((p.get("story") or "").split())
        most = STORY if p["name"] in here or p.get("alias") in here else 60
        if text:
            about = "".join(x for x in re.findall(r"[^。！？!?]+[。！？!?]?", text[most:]) if any(n in x for n in here))[:120]
            out.append("- %s：%s%s" % (p["name"], text[:most].rstrip("，。、"), "……" + about if len(text) > most else "。"))
    return "\n他們的背景和個性：\n%s\n" % "\n".join(out) if out else ""


def ways_of(line, man):
    """副導寫的一行「說明 | 英文」拆開。格式不對、講到年紀、男女寫錯的不要。"""
    m = re.match(r"^[\s\-*・\d.、)]*(.{1,24}?)\s*[|｜]\s*(.+)$", line.strip())
    if not m:
        return None
    name, en = re.sub(r"[「」『』“”\"*]", "", m.group(1)).strip(" ，。："), " ".join(m.group(2).split()).strip('"“” ')
    good = 1 < len(name) <= 14 and re.search(r"[\u4e00-\u9fff]", name) and en.isascii() and 10 < len(en) < 260
    if not good or re.search(r"\d|\byears?\b|\bold\b|\bchild|\bkids?\b|\b(little|small|young) (girl|boy)", en, re.I) or re.search(r"\b(her|she)\b" if man else r"\b(his|he)\b", en, re.I):
        return None
    return [name, en if en.endswith((".", "!")) else en + "."]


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

    def ask(self, system, user, warm=0.3, wait=600, images=None, most=1600):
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
                                              "messages": [{"role": "system", "content": system}, m], "options": {"temperature": warm, "min_p": 0.05, "num_ctx": 8192 if len(system) + len(user) + most < 7600 else 16384, "num_predict": most}}, wait=wait)
        return re.sub(r"<think>.*?</think>", "", (r.get("message") or {}).get("content") or "", flags=re.S).strip()

    # ------------------------------------------------------------ 寫劇本
    def script(self, idea, people=(), title="", place=None, taste=None, now=""):
        """一句想法補成一整場。now 是你已經寫好的劇本：台詞照抄，只補缺的。
        寫完自己先挑一次錯，有錯就把錯處講給它聽再寫一次，最多三次，留毛病最少的那份。改不掉的不會藏起來，網頁上會標。"""
        cast = [p for p in people if p.get("name")]
        place, idea, now = place or Place(), named(idea.strip(), cast), named(now, cast)
        air = place.air or bool(LIVE.search(idea + title + now))
        how = [h for h in R["how"] if h["key"] != "chat" and (air or not reads(h))]
        names = "、".join("%s（%s）" % (p["name"], "，".join(filter(None, ["男" if p.get("sex") == "M" else "女", "%s 歲" % p["age"] if p.get("age") else "", "%s 公分" % p["height"] if p.get("height") else "", "長相代號「%s」" % p["alias"] if p.get("alias") else ""]))) for p in cast)
        tales = stories(cast, "\n".join([idea, title, now]))
        system = SCRIPT.format(taste="\n".join("- " + x.strip() for x in (R["taste"] if taste is None else taste) if x.strip()) or "- 沒有特別的。", where=place.say(), how="、".join(h["label"] for h in how), air="「播報」只有主播對著鏡頭唸稿才用。" if air else "", straight="，對著鏡頭唸稿也不用寫" if air else "",
                               cast_line="最前面先寫一行「演員：誰演誰」，想好了再往下寫。後面" if cast else "", tale_rule=TALES if tales else "",
                               lens_line="鏡頭：機位，運鏡。前面被什麼擋到、畫面邊邊有什麼。\n" if place.cams else "", scene="、".join(h["label"] for h in how if h.get("scene")) + "，", example=place.example(),
                               lens_rule="- 劇本從「鏡頭」那行開始。整場 1 到 3 個機位，換了才再寫一行「鏡頭」，一個機位至少拍 4 秒。\n" if place.cams else "")
        ask = ("導演說：\n%s\n" % idea if idea else "") + ("這場叫「%s」。\n" % title if title else "")
        if now.strip():
            ask += "\n現在的劇本：\n%s\n\n這份是導演寫的，把它補齊，不是重寫：缺的鏡頭、走位、動作、停頓補上，動作可以寫得更具體。已經有的台詞一個字都不要改、不要加、不要刪，誰講的、先後順序都不要動。整份寫出來。\n" % now.strip()
        if cast:
            ask += "\n演員只有這些人，用得到的才寫：%s。想法裡講到的每一個人物，都從裡面挑一個人來演，挑年紀和樣子最像的，劇本上寫他的%s，不寫角色。想法沒講到的人物不要加。人不夠的，讓那個角色只在畫面外出聲。\n" % (names, "編號（像 %s）" % next(p["name"] for p in cast if core.CODE.match(p["name"])) if any(core.CODE.match(p["name"]) for p in cast) else "名字") + tales
        best, least, more = "", 1e9, ""
        for warm in (0.7, 0.6, 0.8):
            got = named(clean(self.ask(system, ask + more, warm, most=2400 + 2 * len(now))), cast)
            bad = faults(got, ask, place, cast, now, air) if got else []
            score = sum(n for n, _ in bad)
            if got and score < least:
                best, least = got, score
            if got and not bad:
                break
            more = "\n你上一次寫的：\n%s\n\n這幾個地方不對，改掉，其他照舊，整份重寫一次：\n%s\n" % (got, "\n".join("- " + x for _, x in bad[:8])) if got and score < 100 else ""
        if not best:
            raise RuntimeError("副導沒有寫出東西")
        return best

    def ways(self, want="", story="", man=False, n=4):
        """他寫的「想要怎樣的聲音」、背景和個性 → 幾種不一樣的講法 [[中文說明, 給機器的英文]]，編聲音的時候一個候選照一種。想不出來就是空的。"""
        ask = "\n".join(filter(None, [want.strip() and "導演想要的聲音：" + want.strip()[:200], story.strip() and "背景和個性：" + " ".join(story.split())[:STORY]]))
        if not ask:
            return []
        key = "ways:" + hashlib.sha1("\0".join((self.model, str(man), ask)).encode("utf-8")).hexdigest()
        best = self.store.get(key) or []
        for warm in (0.6, 0.9):
            if best:
                break
            got = [ways_of(x, man) for x in self.ask(WAYS % ({"n": n, "His": "His", "He": "He", "he": "he"} if man else {"n": n, "His": "Her", "He": "She", "he": "she"}), ask, warm, most=500).splitlines()]
            best = [x for i, x in enumerate(got) if x and x[0] not in [y[0] for y in got[:i] if y]][:n]
            if best:
                self.store.set(key, best)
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
        x = re.sub(r"^(?:△\s*)?(?:鏡頭|機位|鏡位)\s*[\d一二三]*\s*[：:]\s*", "鏡頭：", x)
        if x and not re.match(r"^(劇本|以下|場景|時間|地點|人物|好的|當然)[：:，,]?|^(演員|角色|卡司)[：:]", x):
            out.append(x)
    return "\n".join(out)


# 中國的講法 → 台灣怎麼講。左邊是正規式；右邊空的是沒有對應的詞，換句話說
MAINLAND = [("破防|絕絕子|接地氣|走心|給力|牛逼|小夥伴", ""), ("視頻", "影片"), ("音頻", "聲音檔"), ("屏幕", "螢幕"), ("質量", "品質"), ("信息", "訊息"), ("短信", "簡訊"), ("靠譜", "可靠"), ("攝像頭", "鏡頭"),
            ("打印", "列印"), ("軟件", "軟體"), ("硬件", "硬體"), ("網絡", "網路"), ("(早上|下午|晚上)好(?=[，。！!、\\s]|$)", "早安、午安、晚安"), ("[沒有]信號|信號(不|很)", "訊號"), ("充電寶", "行動電源"),
            ("打車", "叫車"), ("出租車", "計程車"), ("公交", "公車"), ("地鐵", "捷運"), ("盒飯", "便當"), ("方便麵", "泡麵"), ("保安(?![宮警])", "警衛"), ("立馬", "馬上"), ("性價比", "CP 值"),
            ("[傳發回](了|過|出|給[^，。！？!?、…\\s]{1,4})?[一二兩三四五六七八九十百幾好多\\d]+條|[一二兩三四五六七八九十百幾好多\\d]+條(訊息|簡訊|留言|語音)", "則"), ("[這哪事]兒|那兒(?![子女])", "這裡、那裡、事情"), ("比划", "比劃")]
LATIN = {"ok", "cut", "line", "app", "email", "wifi", "youtube", "facebook", "instagram", "pizza", "kitty"}


def odd(s, known=""):
    """不該出現的字：亂碼字母、簡體字、中國用詞。known 是導演自己講的話，裡面有的都算正常。"""
    out = [m.group(0) for m, w in ((re.search(w, s), w) for w, _ in MAINLAND) if m and not re.search(w, known)]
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


LENS = re.compile(r"^鏡頭：(.+)$")
SAY = re.compile(r"^([^：:（(△]{1,12}?)\s*(?:[（(]([^）)]*)[）)])?\s*[：:]\s*(\S.*)$")


def bare(s):
    return re.sub(r"[^\u3400-\u9fffA-Za-z0-9]", "", s)


def reads(h):
    """這個語氣是在唸稿的：播報、播報但分神。平常人講話不能用，不然聽起來像主播。"""
    return "anchor" in (h["key"], h.get("base"))


def lines(s):
    """劇本裡的台詞 [(誰, 括號裡寫的, 講什麼)]"""
    return [m.groups(default="") for m in (SAY.match(x.strip()) for x in s.splitlines()) if m and m.group(1) not in ("鏡頭", "機位", "鏡位")]


def named(text, cast):
    """劇本裡叫人的寫法統一：用流水號的人，冒號前面和動作裡都寫號碼。台詞一個字都不動。跟 app/core.js 的 SD.callNames 一樣。"""
    out = []
    for x in (text or "").splitlines():
        m = None if re.match(r"\s*([△▲]|(鏡頭|機位|鏡位|場景|時間|地點|人物|備註|場次|日|夜|內|外)\s*[：:])", x) else re.match(r"\s*([^：:（(]{1,12}?)(\s*(?:[（(][^）)]*[）)])?\s*[：:]\s*.*)$", x)
        p = m and core.who_is(m.group(1).strip(), cast, True)
        out.append((p["name"] if core.CODE.match(p["name"]) else m.group(1).strip()) + m.group(2) if p else core.called(m.group(1), cast) + m.group(2) if m else core.called(x, cast))
    return "\n".join(out)


def faults(got, ask, place, cast, now="", air=True):
    """挑錯：[(多嚴重, 講給它聽的話)]。只挑會害網頁排不出來、或跟導演講的對不上的，寫得好不好給導演看。"""
    out, rows = [], got.splitlines()
    away = re.compile(r"△\s*(%s)[^，,。看聽]{0,4}在(畫面|鏡頭)外" % "|".join([re.escape(p["name"]) for p in cast] + ["[她他]"]))
    if not usable(got):
        out.append((100, "格式不對。只能用說好的那四種行，前後不要加說明。"))
    for w in odd(got, ask):
        ours = next((b for a, b in MAINLAND if re.search(a, w)), "")
        out.append((1, "不要用「%s」這個寫法%s。" % (w, "，台灣講「%s」" % ours if ours else "")))
    cam, last, seen = None, "", set()                # seen：這個機位裡已經站好的人
    if place.cams and not (rows and LENS.match(rows[0])):
        out.append((3, "第一行要是「鏡頭：機位，運鏡。」"))
    for x in rows:
        m = LENS.match(x)
        if m and place.cams:
            cam, last, seen = place.cam(m.group(1)), re.split("[，,。]", m.group(1))[0], set()
            if not cam:
                out.append((3, "「%s」不是這裡的機位，只能從這些挑：%s。" % (last, "、".join(c["name"] for c in place.cams))))
        elif not m and x[0] not in "△（(" and not SAY.match(x):
            out.append((2, "「%s」這行的寫法不對。台詞只能寫成「名字（語氣，方向）：台詞」，括號只有一個。" % x[:20]))
        elif x.startswith("△ 畫面外") or (away.match(x) and not re.search(r"[衝跑走][進到過]|進(來|畫面|鏡頭)|伸|遞|丟|露出|影子", x)):
            out.append((2 if x.startswith("△ 畫面外") else 1, "「%s」畫面外的人拍不到，不能寫他的動作，只能寫他出聲。" % x[2:20]))
        elif x.startswith("△") and cam and place.sees.get(cam["id"]):
            for name in sorted(set(place.marks.values()) - place.sit, key=len, reverse=True) if place.sit else ():
                if re.search(r"[坐癱窩][在到進回上下]*[了著]?\s*" + re.escape(name), x):
                    can = [n for n in place.sees[cam["id"]] if n in place.sit]
                    out.append((1, "「%s」沒有椅子，不能坐。改成站著%s。" % (name, "，或坐到「%s」" % "」「".join(map(place.there, can[:3])) if can else "")))
                    break
            who = min((p["name"] for p in cast if p["name"] in x), key=x.index, default="")
            for name in sorted(set(place.marks.values()), key=len, reverse=True):
                if not re.search(r"(到|在|回|往|向|進|坐|站|停|靠|近)[了著]?\s*" + re.escape(name), x):
                    continue
                if name in place.sees[cam["id"]]:
                    seen.add(who)
                elif who and who in seen:            # 本來在畫面裡，走到拍不到的地方，就是走出畫面，沒有錯
                    seen.discard(who)
                else:
                    can = [c["name"] for c in place.cams if name in (place.sees.get(c["id"]) or [])]
                    out.append((2, "「%s」拍不到「%s」。%s把人派到「%s」拍得到的：%s。" % (cam["name"], place.there(name), "換成拍得到的機位（%s），或" % "、".join(can[:4]) if can else "", cam["name"], "、".join(map(place.there, place.face(cam))))))
                break
    known = [p["name"] for p in cast]
    for who in dict.fromkeys(w for w, hint, _ in lines(got) if known and "畫面外" not in hint and not any(w in n or n in w for n in known)):
        out.append((1, "「%s」不在演員名單上。從名單挑一個人來演他，寫那個人的名字；或在括號裡寫畫面外左邊、畫面外右邊，只聽到聲音。" % who))
    told = now + ask.split("\n演員只有")[0]
    for n in known + [p["alias"] for p in cast if p.get("alias")]:      # 「短髮圓框眼鏡」「老清潔工」這種是選角用的代號，不會有人這樣叫人。兩三個字的多半是真的名字，不管
        said = [x for _, _, x in lines(got) if n in x and not (core.CODE.match(n) and x in now)]
        if said and (core.CODE.match(n) or len(n) > 3 and n not in told):
            out.append((1, "台詞裡不要叫「%s」，那是演員的代號。要叫人就叫職稱、輩分，或「欸」。" % n))
    ages, extra = {p["name"]: p.get("age") for p in cast}, any(who not in known for who, _, _ in lines(got))
    for who, _, x in [] if extra else lines(got):    # 對面的人才 30 歲，不會有人當面叫阿姨。有名單以外的人在出聲就不管，叫的可能是他
        m, them = OLDER.search(x), [ages[n] for n in known if n != who and any(n in y for y in rows)]
        if m and them and all(them) and max(them) < 45 and m.group(1) not in told:
            out.append((1, "台詞裡叫「%s」，可是在場的人最大才 %d 歲，不會有人這樣叫。改叫職稱，或直接講事情。" % (m.group(1), max(them))))
            break
    if not air:
        for hint in dict.fromkeys(hint for _, hint, _ in lines(got) if any(w in hint for h in R["how"] if reads(h) for w in h["words"]) and hint not in now):
            out.append((1, "「%s」是主播唸稿的語氣，這裡沒有人在播報。平常講話括號不用寫，不然就從說好的語氣挑一個。" % hint))
    said, at = [(w, bare(x)) for w, _, x in lines(got)], 0
    for who, _, x in lines(now):                     # 導演寫好的：字不能改、不能換人講、先後不能調
        mine = [(k, w) for k, (w, t) in enumerate(said) if bare(x) and bare(x) == t]
        after = [k for k, w in mine if w == who and k >= at]
        if after:
            at = after[0]
        elif bare(x):
            out.append((4, "導演寫好的這句不見了或被改過，要照抄：「%s」" % x if not mine else "「%s」是%s講的，不能換人講。" % (x, who) if all(w != who for _, w in mine) else "「%s」的先後被調過，照導演原本的順序。" % x))
    on = {p["name"] for p in cast if any(p["name"] in x for x in rows)}
    if len(on) > 3 and len(on) > len({n for n in known if n in told}):
        out.append((1, "人太多，畫面裡一次放不下，留 3 個以內：%s。" % "、".join(sorted(on))))
    if len(rows) > 32 and len(rows) > 1.6 * len(now.splitlines()):
        out.append((1, "太長了，刪到 18 行以內。"))
    return out

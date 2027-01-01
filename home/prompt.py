# -*- coding: utf-8 -*-
"""把一個 cut 寫成影片模型看得懂的英文提示詞。

格式照 MiniMax 官方的寫法（首尾幀三段、參考圖六段）。你寫的中文動作由本地副導翻成英文；
副導不在就照用中文，並且記在 take 上，效果不好時才知道原因。
台詞不翻，原文放在 <d>[Chinese] …</d> 裡。

兩個人以上同框，機器最會搞錯的是「誰是誰」：站位圖上兩個灰模長得差不多，只給兩張臉，它會亂配。所以每個人都講他在畫面的哪一邊、臉在第幾張圖、
朝哪邊、看著誰。這些不是猜的，是站位圖存檔時量好、跟著圖一起回家的（app/data.js 的 whereAll），見 view()。
"""
import math
import re

import core

R = core.R
HOW, FACE, MOVE = core.table("how"), core.table("face"), core.table("moves")
PUNCT = "，。！？、；：,.!?;:…— "


def breath(text):
    return next((b for b in R["breaths"] if any(w in (text or "") for w in b["words"])), R["breaths"][-1])


def heard(line, a, b):
    """這句話在 a 到 b 秒之間聽得到的那一段。照字數比例切，切點靠到最近的標點。回傳 (文字, 前面被切掉, 後面被切掉)。"""
    text, n = line.get("text") or "", len(line.get("text") or "")
    sigh = min(1.2, line["dur"] * 0.5) if core.lead(line) else 0         # 開口前那聲嘆氣，不算在字裡
    at, dur = line["at"] + sigh, line["dur"] - sigh
    lo, hi = (a - at) / dur if dur else 0, (b - at) / dur if dur else 1
    i, j = 0 if lo <= 0.04 else round(n * lo), n if hi >= 0.96 else round(n * hi)

    def near(k):
        hit = [p + 1 for p in range(n) if text[p] in PUNCT and abs(p + 1 - k) <= 2]
        return min(hit, key=lambda p: abs(p - k)) if hit else k
    i, j = near(i) if i else 0, near(j) if j < n else n
    return text[i:j].strip(), i > 0, j < n


def person(p, head=True):
    """一個人的樣子：只寫實際歲數，不寫「成熟」「年輕」這種會讓模型跑掉的字。沒填年齡就只寫成年（角色全是成年人），不能替他編一個數字，臉看圖就好。head 是看不看得到他的頭：看不到就不要寫頭髮，寫了機器會硬畫一顆頭。"""
    if not p:
        return "a person"
    noun = "man" if p.get("sex") == "M" else "woman"
    hair = R["hair"].get(p.get("hair") or "") if head else ""
    return "%sTaiwanese %s%s" % ("%s-year-old " % p["age"] if p.get("age") else "adult ", noun, " with " + hair if hair else "")


FACES = ("anchor_head", "anchor_face", "face_front")          # 認臉先看哪張：頭部錨點最大張，也沒拍到身體和衣服
# 頭部錨點常常是側著的，或下巴被切掉，臉型看不出來，所以他做的正面和半側也要給。一個角度一張：拼成一張，模型會照著畫出兩個人
SIDES = (("face_front", "@ shows the head of %s from the front."), ("face_3q", "@ shows the head of %s turned halfway. Use it only for the shape of the face, not for the direction."))


def face_of(p, first=FACES):
    img = (p or {}).get("img") or {}
    return next((img[k] for k in first if img.get(k)), None)


def sides(p, name, skip=None):
    """這個人的正面和半側：[(圖的編號, 說明)]。skip 是正在出的那個角度，不能拿舊的那張去抄。"""
    img = (p or {}).get("img") or {}
    return [(img[k], words % name) for k, words in SIDES if img.get(k) and k != skip]


class Head(str):
    """認臉的近照，給模型看之前裁到只剩頭（heads.py 的 only）。近照上看得到衣服，會自己改照片的那幾顆連那件一起抄（實測過：星巴克的制服上半身變回她原本的紫西裝）。"""


def near(p):
    """會自己改照片的那幾顆，認臉看正面近照。頭部錨點常常是側著往上看的，它連頭的方向一起抄（實測過）。沒有近照的才看頭部錨點。"""
    mid = face_of(p, ("face_front",) + FACES)
    return mid and Head(mid)


HANDS = " Do not copy the pose of that body: the arms and hands are exactly where the %s has them."      # 會自己改照片的那幾顆連衣服圖的姿勢也抄（實測過：西裝那張手交握在前面，畫出來就交握放在桌上）


class Lines(str):
    """站位圖的編號。給模型看之前要換掉：不是灰色假人那張，是空的房間上畫骨架線（night.room、room.figure）。"""


class Both(Head):
    """一個人一張：左邊是裁到只剩頭的近照，右邊是衣服，或他穿著這一套的全身照（night.copies 拼的）。一次只看得懂三張的那顆，兩個人同框的時候，
    站位圖加兩張臉就滿了，衣服只剩用寫的，畫出來就不是他給的那套。suit 是右邊那張。"""
    suit = None


BOTH = ("@ shows %s twice, side by side on a plain background: the head up close on the left, %s on the right. Keep this exact face, age, skin%s"
        " Copy the garments, their colours, fabric, length and shoes, and whatever is worn on the head or neck. The body on the right already has the right height and build, so keep its proportions."
        " Copy nothing else from it: not the plain background, not the pose, not anything held in the hands. Draw this person only once.")


class Fit(str):
    """一張參考圖的編號，給模型看之前要先推成 who 的身材（home/body.py）。別的地方當一般的編號用就好，比起來是一樣的。
    keep、strip、start 只有換衣服的第一張圖才有，看 cast。"""
    who, base, head, view, keep, strip, start = None, None, True, "view_front", None, "", None


def fit(mid, p, base=None, head=True):
    """出圖的模型抄的是圖上那個人的身材，所以要先推成他的。base 是圖上那個人的性別和身材，沒寫就是同性別、一般身材（雲端的全身照、大部分的衣服圖）。
    head 是圖裡有沒有頭（衣服圖從下巴以下開始）。"""
    out = Fit(mid or "")
    out.who, out.base, out.head = p, base or {}, head
    return out if mid else mid


def theirs(mid, p):
    """他自己的照片，給模型看之前推成現在設定的身材。照片上是什麼身材記在 shots（網頁和匯入寫的）。
    沒記的：定案的人就是現在這樣，不推；沒定案的是雲端那種一般身材。定案之後他又動了滑桿，照片才會跟著變。"""
    was = (p.get("shots") or {}).get(mid, None if p.get("local") else {})
    if not mid or was is None:
        return mid
    out = fit(mid, p, {"build": was})
    out.view = next((k for k in ("view_side", "view_back") if (p.get("img") or {}).get(k) == mid), "view_front")
    return out


def garment(suit, p):
    """要穿的那套衣服的圖，推成穿的這個人的身材。"""
    s = suit or {}
    return fit(s.get("img"), p, {k: s[k] for k in ("sex", "build") if s.get(k)}, head=False)


def outfit_of(lib, p):
    """他現在穿服裝庫的哪一套。沒挑就是 None。"""
    return next((w for w in lib.get("wardrobe") or [] if w.get("id") == (p or {}).get("dress")), None) if (p or {}).get("dress") else None


def suit_of(lib, scene, who):
    """在分鏡挑的：這個人這場從頭到尾穿服裝庫的哪一套。沒挑就是 None，照選角那邊的。"""
    k = (scene.get("wear") or {}).get(who)
    return next((w for w in lib.get("wardrobe") or [] if w.get("id") == k), None) if k else None


# 特徵裡寫到臉的、寫到頭髮和頭套的、寫到身體的。背對鏡頭的人只寫後兩種
FACIAL = re.compile(r"\b(face|facial|eyes?|eyelids?|lashes|eyelashes|eyebrows?|brows?|nose|lips?|mouth|chin|cheeks?|cheekbones?|forehead|teeth|smile|dimples?|jaw|jawline|wrinkle[sd]?)\b|臉|眼|眉|鼻|嘴|唇|下巴|額頭|法令紋|臥蠶|顴骨|牙|皺紋", re.I)
HAIRY = re.compile(r"hair|\b(bob|bangs|fringe|ponytails?|braids?|bun|bald\w*|balaclava|mask|hat|cap|bow|ribbon)\b|髮|瀏海|馬尾|辮|禿|頭套|面罩|帽|蝴蝶結", re.I)
BODILY = re.compile(r"\b(body|frame|shoulders?|neck|belly|waist|legs?|stocky|overweight|heavy|thin|bony|stooped|hunched|skin|ears?|earrings?|necklace|choker)\b|身|肩|脖子|肚子|腰|腿|胖|瘦|駝背|皮膚|耳|項鍊", re.I)


def from_behind(text):
    """背對鏡頭的時候，寫到臉的那一小段拿掉：寫了機器會把頭轉過來。"""
    part, out = re.split(r"([；;。.\n]+)", text) + [""], ""                         # 一句、標點、一句、標點
    for a, b in zip(part[::2], part[1::2]):
        if FACIAL.search(a):
            a = ", ".join(x.strip() for x in re.split(r"[，,、]", a) if HAIRY.search(x) or BODILY.search(x) and not FACIAL.search(x))
        out += (" " if out and a.strip() else "") + a.strip() + b if a.strip() else ""
    return out.strip(" ；;，,、。.\n")


def traits(p, say, clad=False, back=False):
    """認人的特徵，和不能變的地方。clad 是穿什麼另外講了：裡面寫到衣服的那幾句就拿掉，不然換穿別套，兩件會打架。back 是背對鏡頭：寫到臉的那幾句拿掉，寫了他會把頭轉過來。整句翻完才拿，你寫好的英文對照才對得上。"""
    out = []
    for text in ((p.get(k) or "").strip() for k in ("marks", "keep")):
        said = say(text).strip() if text else ""
        if clad and core.garb(text):
            part = re.split(r"([；;，,、。.\n]+)", said) + [""]                   # 一句、標點、一句、標點
            said = "".join(a + b for a, b in zip(part[::2], part[1::2]) if a.strip() and not core.garb(a)).strip(" ；;，,、。.\n")
        said = from_behind(said) if back else said
        if said:
            out.append(cap(said).rstrip("。.") + ".")
    return " ".join(out)


EDIT = ("@ is the photo of %s to edit%s. %s Keep the same person: %s. "
        "Keep the body, height, build, hands, pose, direction, size and place in the frame, the background and the light exactly as in that photo.")
KEEP = "Keep the room, the furniture, the objects, the light, the camera angle and the framing exactly as they are."
PLAIN = R["look"]["still"].replace(" and small blemishes", "")          # 會自己改照片的那幾顆：寫了瑕疵、寫了痣，它會畫過頭，變成一片黑點（實測過）。臉上有什麼照照片就好
TIDY = PLAIN.replace(" ordinary clutter in the room,", "")            # 房間已經是照片了，再講「房間有點雜物」，它會自己加東西（實測過：桌上憑空多一盤點心）
GARMENT = "@ is only for the clothes%s. Copy the garments, their colours, fabric, length and shoes, and whatever is worn on the head or neck. The body in that picture already has the right height and build, so keep its proportions. Copy nothing else from it: not the hair, not anything held in the hands, not the person."      # 衣服圖給它看之前推成這個人的身材了（garment），所以身材也照它

ENDS = {"mid": "the shoulders", "bob": "the chin"}      # 頭髮到哪裡為止。衣服圖上那個人是長髮，2511 會照著抄，這句擋不住（實測過）；真的有用的是不給它看那張。留著是多講一次


def stand_in(n, faces, wear, lines=False):
    """會自己改照片的那幾顆，站位圖講成「要改的那張照片」：假人整個換掉，一樣一樣點名，不然它會留一半。
    faces 是每個人的臉都看得到；看不到的不能講眼睛嘴巴，講了會把人轉過來。wear 是衣服照哪裡：下面寫的，還是首幀那張。
    lines 是站位圖上畫的是骨架線（room.figure），不是假人：灰色假人只有坐主播桌那種又大又正面的換得掉，站著的、站遠的它原封不動留著（實測過）。"""
    if lines:
        a, it, each = ("coloured stick figures drawn on it that mark where the people are", "every stick figure", "") if n > 1 else ("a coloured stick figure drawn on it that marks where the person is", "the stick figure", "")
        return ("@ is the photo to edit. It shows the real room, with %s. Replace %s with the real living person described below, at exactly the same position, size, pose and direction as the stick figure: that person's own %shair and skin, "
                "%sreal hands, and real clothes on the upper body and on the legs, the clothes %s, with natural contact shadows. None of the coloured lines and dots may be left. %s"
                % (a, it, "face, " if faces else "", "a real face with eyes and a mouth, " if faces else "real hair, ", wear, KEEP))
    a, all_, it, each = ("grey mannequins", "every mannequin", "the mannequins", "Every person is at exactly the same position, size, pose and direction as the mannequin there") if n > 1 else (
        "a grey mannequin", "the whole mannequin", "the mannequin", "The person is at exactly the same position, size, pose and direction as the mannequin")
    return ("@ is the photo to edit. It shows the real room with %s in it. Replace %s with the real living person described below: that person's own %shair and skin, wearing the clothes %s. "
            "Nothing of %s may be left: %sreal hands, and real clothes on the upper body and on the legs. %s, with natural contact shadows. %s"
            % (a, all_, "face, " if faces else "", wear, it, "a real face with eyes and a mouth, " if faces else "real hair, ", each, KEEP))


def moves(n, gone, lines=False):
    """會自己改照片的那幾顆出尾幀：要改的是挑好的首幀，只換姿勢；站位圖只拿來看姿勢（下面那句）。反過來把站位圖當要改的那張，它會把假人的灰褲子抄下來（實測過）。
    gone 是首幀上有、這張已經不在的人。"""
    doll = "coloured stick figure" if lines else "grey mannequin"
    who, move, its = ("people", "every person moves", "the %s of that person" % doll) if n > 1 else ("person", "the person moves", "the " + doll)
    return ("@ is the photo to edit. It is the opening frame of this same shot. Keep the same %s: the same face, hair, body and every garment with its colour. %s Change only the pose: %s into the pose of %s in Image 2, at exactly the same position and size as the %s.%s"
            % (who, KEEP, move, its, doll.split(" ", 1)[1], " Take %s out of the picture." % join(gone) if gone else ""))


GUIDE = "@ is only a guide for the pose. Copy nothing else from it: not the grey colour, not the smooth surface."
TRACE = "@ is the same room, empty, with the pose drawn on it as coloured lines. It is only a guide for the pose. None of the coloured lines and dots may be left in the photo."


class Script:
    """一個 cut 的提示詞。clip 是 machine 算好的時間：head 前面要剪掉幾格、keep 留幾格、length 總共生幾格。"""
    hall = True                                                   # 在攝影棚拍。主播桌、副位那張椅子、更衣室只有那裡有

    def __init__(self, film, scene, i, lib, clip, say=None, seen=None):
        """seen：這個 cut 的首幀、尾幀各是照哪張站位圖出的，圖上誰在哪裡。{"first": [...], "last": [...]}。
        某一張是 None，就是不知道圖上誰在哪（你自己傳的照片）；沒有寫那一張，就照站位和尺寸表算。"""
        self.film, self.scene, self.i, self.clip, self.seen = film, scene, i, clip, seen or {}
        place = next((p for p in lib.get("places") or [] if p.get("id") == scene.get("place")), None)
        self.photo = bool(place) and place.get("cams") is not None    # 你自己拍的空景，沒有尺寸表
        self.hall = not self.photo and scene.get("place") not in core.sets()
        self.cut, self.lib = scene["cuts"][i], lib
        self.people = {p["id"]: p for p in lib.get("people", [])}
        self.say = say or (lambda t: t)
        self.route, self.lock = self.cut.get("route", "fl"), self.cut.get("lock") is not False
        self.t0 = self.cut["in"] - clip["head"] / core.FPS
        self.t1 = self.t0 + clip["length"] / core.FPS
        self.end = self.cut["out"]
        self.ids = {}
        self.here = None                                          # 出靜圖的時候，只有那張圖裡的人要分得出誰是誰
        self.tag = None                                           # 正在寫的那張圖上，同性別的人怎麼分：{誰: "on the left"}。None 就是在寫影片，看 tags()
        self.set = None

    def cast(self):
        """要分得出誰是誰的那幾個人：靜圖看圖裡有誰，影片看整個 cut 有誰。"""
        return self.cut.get("who") or [] if self.here is None else self.here

    # ------------------------------------------------------------ 誰在畫面的哪裡
    def view(self, which):
        """這一刻誰在畫面的哪裡：{誰: {x, y, far, size, head, out, torso, body, look, pose, mark, turn}}，欄位的意思見 app/previz.js 的 PV.seen。
        站位圖自己帶著的最準。沒帶的（以前的圖、不看首幀的拍法）拿站位和尺寸表算，沒辦法算的就沒有 x。"""
        if which in self.seen:
            return {r["who"]: r for r in self.seen[which] or []}
        l = [self.guess(b) for b in self.spots(which) or [] if b.get("who")]
        for r in l:                                               # 兩個人派在同一個位置：站著的在旁邊半步，哪一邊要畫了才知道
            if r.get("mark") and sum(x.get("mark") == r["mark"] for x in l) > 1:
                r.pop("x", None)
        return {r["who"]: r for r in l}

    def guess(self, b):
        """只有站位的時候，算他大概在畫面哪裡、朝哪邊。跟 app/previz.js 的 PV.seen 差一點點沒關係，分得出左右就好。"""
        r, turn = {k: b[k] for k in ("who", "pose", "mark", "turn") if b.get(k)}, HEAD.get(b.get("pose") or "", 0)
        if self.photo or isinstance(b.get("x"), (int, float)):
            a = next((t["yaw"] for t in R["turns"] if t["key"] == (b.get("turn") or "front")), 180) - 180
            r.pop("mark", None)
            return {**r, "body": around(a), "look": around(a + turn), **({"x": b["x"], "far": 1 / (b.get("m") or 0.4)} if isinstance(b.get("x"), (int, float)) else {})}
        S = self.set = self.set or core.set_of(self.scene.get("place"))
        m, c = next((m for m in S.get("marks") or [] if m["id"] == b.get("mark")), None), next((c for c in S.get("cams") or [] if c["id"] == (self.cut.get("cam") or "A")), None)
        if not m or not c:
            return r
        tall, sat = ((self.people.get(b.get("who")) or {}).get("height") or 165) / 100, (b.get("pose") or "").startswith("sit")
        at = m["at"] if sat else m.get("up") or m["at"]           # 坐的位子站起來，人是站在椅子旁邊
        high = (m.get("z") or 0) + (tall * 0.715 + (m.get("seat") or 0.45) - 0.45 if sat else tall * 0.93)      # 高腳凳比一般椅子高 30 公分，頭也跟著高
        x, y, far = on_screen(c, [at[0], at[1], high], (self.film.get("ratio") or "9:16") == "16:9")
        if far < 0.3:                                             # 在鏡頭後面
            return r
        out = not (0 <= x <= 1 and 0 <= y <= 1)
        return {**r, "x": x, "y": y, "far": far, "head": 0 if out else 1, **({"out": True} if out else {}), "torso": 0 <= x <= 1, "body": toward(c, at, m.get("yaw") or 0), "look": toward(c, at, (m.get("yaw") or 0) + turn)}

    def tags(self):
        """同性別的人怎麼分：{誰: "on the left"}。寫靜圖的時候看那張圖。影片看開頭：都在的看誰在哪一邊，開頭只有一個就分「一開始就在的」和「後來進來的」。"""
        who, first = self.cut.get("who") or [], self.on("first")
        if self.tag is not None or len(who) < 2:
            return self.tag or {}
        at = sides_of([(w, self.view("first").get(w) or {}) for w in first])
        tag = {w: at[w][0] if w in at else "who is there from the start" if w in first and len(first) == 1 else "" if w in first else "who comes in" for w in who} if first else {}
        return {w: t for w, t in tag.items() if t and not any(tag[x] == t and self.noun(x) == self.noun(w) for x in who if x != w)}      # 兩個女的都是後來進來的：這樣分不出來，照高矮、先後講

    def shown(self, which):
        """這張圖看得到誰，最多三個。整個人都拍不到的不算。"""
        return self.on(which)[:3]

    def face_seen(self, which, w):
        """這一刻看不看得到他的臉：頭有入鏡、沒被擋住，也不是背對。"""
        r = self.view(which).get(w) or {}
        return (r.get("head") is None or r["head"] >= SEEN) and abs(r.get("look") or 0) <= BACK

    def en(self, text):
        """中文 → 英文。角色的名字先換成代號再翻，翻完換回「誰」，名字才不會被音譯，也不會變成畫面上的字。"""
        text, seen = (text or "").strip(), []
        if not text:
            return ""
        for p in sorted(self.people.values(), key=lambda p: -len(p.get("name") or "")):
            if p.get("name") and p["name"] in text:
                seen.append(p["id"])
                text = text.replace(p["name"], " PERSON%d " % len(seen))
        out = self.say(" ".join(text.split()))
        for k, pid in enumerate(seen):
            out = re.sub(r"\s*PERSON%d(?!\d)\s*" % (k + 1), " %s " % self.short(pid), out)
        return cap(re.sub(r"\s+([,.;!?，。])", r"\1", " ".join(out.split())).strip().rstrip("。."))

    def who(self, pid):
        """畫面裡的人怎麼稱呼。首尾幀拍法靠圖認人，參考圖拍法靠 <Subject N>。"""
        on = self.cut.get("who") or []
        if self.route != "fl" and pid in on:
            return "<Subject %d>" % (on.index(pid) + 1)
        return self.full(pid)

    def apart(self, pid):
        """不知道誰在哪一邊的時候，同性別、同髮型的人怎麼分：差 3 公分以上講高矮，不然照出場順序。不分的話兩個都寫「長頭髮的女生」，不知道哪張臉是誰。"""
        hair = lambda w: (self.people.get(w) or {}).get("hair") or ""
        twins = [w for w in self.cast() if self.noun(w) == self.noun(pid) and (hair(w) == hair(pid) or not hair(w) or not hair(pid))]
        if len(twins) < 2 or pid not in twins:
            return ""
        tall = [(self.people.get(w) or {}).get("height") or 0 for w in twins]
        if len(twins) == 2 and all(tall) and abs(tall[0] - tall[1]) >= 3:
            return "taller " if tall[twins.index(pid)] == max(tall) else "shorter "
        return ("first ", "second ", "third ", "other ")[min(twins.index(pid), 3)]

    def noun(self, pid):
        return "man" if (self.people.get(pid) or {}).get("sex") == "M" else "woman"

    def full(self, pid):
        """第一次提到一個人：歲數和頭髮都講。"""
        return "the " + ("" if self.tags().get(pid) else self.apart(pid)) + person(self.people.get(pid))

    def tagged(self, pid):
        """指明是哪一個：the woman on the left。只有一個人就是 the 27-year-old …。"""
        return "the %s %s" % (self.noun(pid), self.tags()[pid]) if self.tags().get(pid) else self.full(pid)

    def on(self, which):
        """這一刻（first 開頭、last 結尾）畫面裡有誰。排過站位就照站位，空的就是沒人；沒排過就是這個 cut 的人都在。
        開頭接著前一個 cut 的話，看前一個 cut 結尾有誰，因為那張圖就是他的尾幀。"""
        if self.seen.get(which) is not None:                      # 照那張圖上真的看得到誰，不是照現在的站位：圖出好之後你可能又改過站位
            return [w for w in self.cut.get("who") or [] if (self.view(which).get(w) or {}).get("size")]
        at = self.spots(which)
        return [w for w in self.cut.get("who") or [] if at is None or any(b.get("who") == w for b in at)]

    def spots(self, which):
        at, f = (self.cut.get("block") or {}).get(which), core.first_of(self.scene, self.i)
        return (f["prev"].get("block") or {}).get("last", at) if which == "first" and f["prev"] else at

    def acts(self):
        """動作一句一句拆開。整個 cut 都拍不到的人做的事不寫，不然會多畫一個人出來。"""
        out = []
        folk = list(self.people.values())
        for x in core.apart(core.called(self.cut.get("act"), folk), folk):
            said = sorted((x.index(p["name"]), -len(p["name"]), w) for w, p in self.people.items() if p.get("name") and p["name"] in x)
            if not said or said[0][2] in (self.cut.get("who") or []):          # 一句話的主角是第一個提到的人
                out.append(x)
        return [x if x[-1] in "。；！？!?;，,…」）" or i == len(out) - 1 else x + "。" for i, x in enumerate(out)]          # 接回去的時候要斷得開，不然兩個人做的事黏成一句

    def moment(self, which):
        """這一刻在做什麼。首幀只寫到還沒進來的人出現之前，尾幀不寫已經走掉的人，不然圖裡會多畫一個人。"""
        here = self.on(which)
        away = [n for n in ((self.people.get(w) or {}).get("name") for w in self.cut.get("who") or [] if w not in here) if n]
        out = []
        for x in self.acts():
            if any(n in x or (len(n) > 2 and not core.CODE.match(n) and n[-2:] in x) for n in away):           # 「林主播」在劇本裡常常只寫「主播」
                if which == "first":
                    break
                continue
            out.append(x)
        return "".join(out).strip()

    def comings(self):
        """誰是中途才進來的、誰會走掉。"""
        a, b, out = self.on("first"), self.on("last"), []
        for w in self.cut.get("who") or []:
            if w not in a:
                him = a_(person(self.people.get(w)))
                name = self.who(w) if self.route != "fl" else "another person, %s," % him if a else him      # 首幀上沒有他，不能跟已經在的那個人用一樣的叫法
                out.append("%s %s." % (cap(name), "is not in view yet and comes into the frame during the shot" + (", the head staying outside the frame" if headless(self.view("last").get(w) or {}) else "") if w in b else "is not in view yet and only passes through the frame during the shot" if self.passes(w)
                                       else "stays outside the frame; at most a hand or an arm comes into view"))
            elif w not in b:
                out.append("%s leaves the frame before the shot ends." % cap(self.short(w)))
        return out

    def passes(self, w):
        """開始和結束都看不到的人，是從畫面裡走過去，還是只伸一隻手進來：看動作裡有沒有寫他在走。"""
        name = (self.people.get(w) or {}).get("name")
        return any(name in x and re.search(r"[走跑衝晃閃擠推騎]過|經過|路過|穿過|走進|跑進|衝進|走出|跑出|衝出|進來|出去|離開", x) for x in self.acts()) if name else False

    def unseen(self, w):
        """這個人的嘴在這個 cut 從頭到尾都拍不到：不在畫面裡，或頭在畫面外。"""
        at = [self.view(k).get(w) for k, here in (("first", self.on("first")), ("last", self.on("last"))) if w in here]
        return all(r is not None and headless(r) for r in at)

    def short(self, pid):
        """第二次以後提到同一個人：畫面裡只有一個女的就說 the woman，不用每次重講一遍長相；有兩個就講是哪一邊的那個。"""
        if self.route != "fl" and pid in (self.cut.get("who") or []):
            return self.who(pid)
        if pid not in self.cast():                            # 不在畫面裡的人，不要跟畫面裡的混在一起，也不能讓他跑進來
            return "someone outside the frame"
        same = [w for w in self.cast() if self.noun(w) == self.noun(pid)]
        if len(same) < 2:
            return "the " + self.noun(pid)
        if self.tags().get(pid):
            return "the %s %s" % (self.noun(pid), self.tags()[pid])
        hair = R["hair"].get((self.people.get(pid) or {}).get("hair") or "")
        return "the %s%s%s" % (self.apart(pid), self.noun(pid), " with " + hair if hair else "")

    # ------------------------------------------------------------ 看著誰
    def partner(self, line):
        """這句是對誰講的：劇本寫了「（對小安）」就是他；沒寫的，台詞裡叫了名字的那個人；不然是上一個講話的人，沒有就下一個（跟 app/stage.js 轉頭的規則一樣）。
        回傳 (角色編號, 他是不是在場)：叫了名字、講過話、或這個 cut 裡就會出聲的，都算在場；之後才走進來的不算。沒有別人就是 (None, False)。不在選角裡的人，編號是空的。"""
        if line.get("to") and line["to"] != line.get("who"):
            return line["to"], True
        order = sorted((l for l in self.scene.get("lines") or [] if l.get("kind") == "say" and l.get("face") != "offm" and (l.get("who") or l.get("name"))), key=lambda l: l["at"])
        me = lambda l: l.get("who") or l.get("name")
        called = next((w for w, p in self.people.items() if w != line.get("who") and len(p.get("name") or "") > 1 and p["name"] in (line.get("text") or "")), None)
        if called:
            return called, True
        k = next((n for n, l in enumerate(order) if l is line or l["at"] == line["at"] and me(l) == me(line)), 0)
        for l in order[:k][::-1]:
            if me(l) != me(line):
                return l.get("who") or "", True
        l = next((l for l in order[k + 1:] if me(l) != me(line)), None)
        return (l.get("who") or "", l["at"] < self.cut["out"]) if l else (None, False)

    def eyes(self, line, here, look=0):
        """講這句話的人看哪裡 → 英文。here 是畫面裡看得到的人，look 是他的臉朝哪邊（0 正對鏡頭）。"""
        face = line.get("face") or "cam"
        if face == "cam" and self.hall and abs(look) > 25 and line.get("how") in ON_AIR:      # 從側面拍播報：她對的是棚裡那台攝影機，不是我們這台
            return "looks straight ahead into the studio camera, which is outside the frame"
        if face != "mate":
            return FACE.get(face, FACE["cam"])["en"]
        w, there = self.partner(line)
        rest = [x for x in here if x != line.get("who")]
        if w in rest:
            return "looks at " + self.short(w)
        if there:
            return "looks at someone outside the frame"
        return "looks at " + self.short(rest[0]) if len(rest) == 1 else "looks slightly away from the camera"      # 不知道在跟誰講、自言自語：至少不要盯著鏡頭

    def gazes(self, which, who):
        """這張圖裡每個人看哪裡，{誰: (一句話, 是不是看著畫面裡的人)}：開口的人看對方，聽的人也看他。看不到臉的、眼睛本來就在忙別的（低頭寫字、洗手）不寫。"""
        c, out, last = self.cut, {}, which == "last"
        said = [l for l in core.lines_in(self.scene.get("lines"), c["in"], c["out"]) if l["kind"] == "say" and l.get("face") != "offm"]      # 旁白、心裡的話：別人聽不到，不會有人在聽
        for w in who:
            r = self.view(which).get(w) or {}
            if not self.face_seen(which, w) or r.get("pose") in BUSY:
                continue
            own, others = [l for l in said if l.get("who") == w and not (l.get("face") or "cam").startswith("off")], [l for l in said if l.get("who") != w]
            if own:
                do = self.eyes(own[-1 if last else 0], who, r.get("look") or 0)
            elif others and not self.on_air(w):
                l = others[-1 if last else 0]
                do = "listens to %s, lips closed" % (self.short(l["who"]) if l.get("who") in who else "someone outside the frame")
            else:
                do = "keeps looking ahead, lips closed" if others and len(who) > 1 else ""
            if others and not own and not any(l.get("who") == w for l in self.scene.get("lines") or []):      # 整場沒講過話的人，不知道他在不在聽，只講嘴巴
                do = "keeps the lips closed"
            if do:
                out[w] = "%s %s." % (cap(self.short(w)), do), any(do == "looks at " + self.short(x) for x in who if x != w)
        return out

    def on_air(self, w):
        """他這時候是不是對著鏡頭播報：旁邊有人講話也不轉頭。看他到這個 cut 為止最後一句，還沒講過就看下一句。"""
        own = sorted((l for l in self.scene.get("lines") or [] if l.get("kind") == "say" and l.get("who") == w and l.get("face") != "offm"), key=lambda l: l["at"])
        l = next((l for l in own[::-1] if l["at"] < self.cut["out"]), own[0] if own else {})
        return (l.get("face") or "cam") == "cam" if l else False

    def speaker(self, line):
        """第一次開口時要把人講清楚，之後用同一個編號。"""
        key = line.get("who") or line.get("name") or "?"
        new = key not in self.ids
        if new:
            self.ids[key] = "S%d" % (len(self.ids) + 1)
        who = self.short(line["who"]) if line.get("who") else "a person"
        return "%s (%s)" % (who, self.ids[key]), new

    def lines(self):
        """這支影片裡聽得到的話，照時間順序寫。鎖聲音時畫面外的話後製才加，這裡不寫（勾了「也給它聽」才寫）。"""
        out = []
        for l in core.lines_in(self.scene.get("lines"), self.t0, self.t1):
            if l["at"] >= self.end - 0.05 or l["kind"] in ("fx", "room"):
                continue
            off, gone = (l.get("face") or "cam").startswith("off"), l.get("who") not in (self.cut.get("who") or [])      # gone：講話的人不在這個 cut 裡，可是沒標成畫面外
            if l["kind"] == "breath" and not (l.get("who") or l.get("name")):                                            # 劇本沒寫是誰的氣：就是旁邊那句話的人
                near = core.beside(self.scene, l) or {}
                l = {**l, "who": near.get("who"), "name": near.get("name")}
                gone = l["who"] not in (self.cut.get("who") or [])
            if l["kind"] == "breath":
                if not off and not (gone and l.get("who")):
                    act = breath(l.get("text"))["en"]
                    him = self.people.get(l.get("who"), {}).get("sex") == "M"
                    out.append("%s %s." % (cap(self.speaker(l)[0]), act.replace("her", "his") if him else act))
                continue
            if off and (l["face"] == "offm" or (self.lock and not self.cut.get("hear"))):      # 旁白、心裡的話一律後製才加，模型不用知道，嘴巴才不會動
                continue
            text, cut_a, cut_b = heard(l, self.t0, self.t1)
            if not text:
                continue
            who, new = self.speaker(l)
            if core.lead(l) and not off and not gone and l["at"] >= self.t0 - 0.05:
                out.append("%s %s, then starts speaking." % (cap(who), breath(l["lead"])["en"]))
            how = HOW.get(l.get("how") or "chat", HOW["chat"])["en"]
            mood = self.say(core.TONE + l["mood"]).replace(core.TONE, "") if l.get("mood") else ""      # 他自己形容的語氣，臉上也要看得出來
            how += ", " + mood if mood else ""
            words = "<d>[Chinese] %s%s</d>" % (text, "<cutoff>" if cut_b else "")
            away = not off and not gone and l.get("who") not in self.on("first") + self.on("last") and not self.passes(l.get("who"))      # 人在旁邊、鏡頭沒拍到他的臉
            if off or gone or away:
                out.append("%s says %s in %s: %s The lips of everyone in the frame stay closed." % (cap(who), FACE[l["face"]]["en"] if off else "from off-screen", how, words))
            else:
                at = [(self.view(k).get(l.get("who")) or {}) for k in ("first", "last")]
                face = "" if all(r.get("pose") in BUSY for r in at) or self.unseen(l.get("who")) else self.eyes(l, self.cut.get("who") or [], at[0].get("look") or at[1].get("look") or 0)
                out.append("%s %s%s in %s: %s" % (cap(who), face + (", and " if ", " in face else " and ") if face else "", "keeps speaking" if cut_a else "says", how, words))
        return out + self.quiet()

    def quiet(self):
        """有人在旁邊聽：講清楚誰的嘴不要動，不然兩張嘴會一起動。"""
        who, end = self.cut.get("who") or [], self.end
        every = [l for l in core.lines_in(self.scene.get("lines"), self.t0, self.t1) if l["kind"] == "say" and l["at"] < end - 0.05]
        said, mind = [l for l in every if l.get("face") != "offm"], [w for w in who if any(l.get("who") == w and l.get("face") == "offm" for l in every)]      # mind：這句是他心裡的話
        talk = [w for w in who if any(l.get("who") == w and not (l.get("face") or "cam").startswith("off") for l in said)]
        rest = [w for w in who if w not in talk]
        one = lambda l: "s" if len(l) == 1 else ""
        shut = lambda l: "%s and do%s not speak" % ("%s", "es" if len(l) == 1 else "") if any((self.view(k).get(w) or {}).get("pose") in CHEW for w in l for k in ("first", "last")) else "%s with the lips closed"
        still = lambda l, do: "%s %s." % (cap(join([self.short(w) for w in l])), shut(l) % do)
        if who and every and not said:                                                   # 只有旁白、心裡的話
            calm = [w for w in who if w not in mind]
            mood = next((self.say(core.TONE + l["mood"]).replace(core.TONE, "") for l in every if l.get("mood") and l.get("who") in mind), "")      # 他自己形容的語氣，嘴巴不動，臉上也要看得出來
            return [still(mind, ("is" if len(mind) == 1 else "are") + " lost in thought" + (", " + mood + "," if mood else ""))] * bool(mind) + [still(calm, "stay%s silent" % one(calm))] * bool(calm)
        if talk and rest:
            return [still(rest, "listen" + one(rest))]
        if len(talk) > 1:
            return ["Only the person who is speaking moves the lips."]
        if who and said and not talk and (self.lock and not self.cut.get("hear")):       # 只有畫面外的聲音，那句後製才加
            return [still(who, "listen%s to someone outside the frame" % one(who))]
        return []

    def body(self):
        c = self.cut
        act = self.en("".join(self.acts()))
        note = self.en(c.get("note"))
        cam = MOVE.get(c.get("move") or "still", MOVE["still"])["en"]
        return [x + "." if x and x[-1] not in ".!?" else x for x in [act, cam, note] if x] + self.lines()

    def sound(self):
        extra = [self.en(l["text"]) for l in core.lines_in(self.scene.get("lines"), self.t0, self.t1) if l["kind"] in ("fx", "room") and l.get("text")]
        return " ".join(["Quiet indoor room tone continues throughout the video."] + [x + "." for x in extra])

    def style(self):
        note = self.en((self.film.get("look") or {}).get("note"))
        return R["look"]["en"] + (" " + note + "." if note else "")

    def text(self):
        return self.first_last() if self.route == "fl" else self.reference()

    def first_last(self):
        c = self.clip
        when = (c["head"] + c["keep"]) / core.FPS
        on, off = self.on("first"), self.on("last")
        people, still = self.crowd("first", on), "the scene, with nobody in view,"
        land = "%s settle%s into the pose, position and framing established by Picture 2%s" % (cap(join([self.short(w) for w in off]) or still), "" if len(off) > 1 else "s", " and %s it until the video ends." % ("hold" if len(off) > 1 else "holds") if c["hold"] else ".")
        return "\n\n".join([
            "How the reference pictures align with the target video — Picture 1 (from Shot 1) aligns with the 0.00-second mark of the target video; "
            "Picture 2 (from Shot 1) aligns with the %.2f-second mark of the target video." % when,
            "integrated_multimodal_description: [Shot 1] %s The shot begins in the framing established by Picture 1 with %s. %s %s" % (self.style(), people, " ".join(self.comings() + self.body() + ([] if on or off or self.cut.get("who") else ["Nobody comes into the frame."])), land),
            "overall_soundscape: " + self.sound(),
            "non_diegetic_music: N/A"])

    def crowd(self, which, who):
        """這一刻畫面裡有誰。兩個人以上就從左到右講，一個一個講清楚站哪裡。"""
        at, cut = sides_of([(w, self.view(which).get(w) or {}) for w in who]), {w for w in who if headless(self.view(which).get(w) or {})}
        rest = lambda w: ", whose head stays outside the frame" if w in cut else ""          # 不講的話，拍到一半機器會把他的頭放進來
        if not at:
            return join([("the " + person(self.people.get(w), False) if w in cut and len(who) == 1 else self.full(w)) + rest(w) for w in who]) or "nobody in view"
        return "%s people in view: %s" % (COUNT[len(at)], "; ".join("%s, %s%s" % (at[w][1], a_(person(self.people.get(w), w not in cut)), rest(w)) for w in at))

    def reference(self):
        """參考圖六段。圖的順序由 pictures() 決定，跟送進引擎的順序是同一份。"""
        pics, n = self.pictures(), len(self.cut.get("who") or [])
        at = {k: "<Picture %d>" % (j + 1) for j, (k, _) in enumerate(pics)}
        define, keep = [], []
        for j, w in enumerate(self.cut.get("who") or []):
            p = self.people.get(w)
            src = [at[k] for k in ("%s:face" % w, "%s:body" % w, "%s:expr" % w) if k in at]
            define.append(" ".join(["<Subject %d> is the %s%s." % (j + 1, person(p), " in " + join(src) if src else "")] + [t for t in [traits(p or {}, self.en, "%s:body" % w in at or self.wears(w))] if t]))
            if p and "%s:body" % w not in at:                           # 身材還沒定案，或這場換了一套：沒有全身照可以看，用寫的
                define[-1] += "".join([" The body: %s." % shape(p)] * bool(shape(p)) + [" Clothes: %s." % self.en(self.wears(w)).rstrip("。.")] * bool(self.wears(w)))
            keep.append("<Subject %d> (appears in [Shot 1]): fully_preserved - the same face, age, hairstyle, build and clothing are retained." % (j + 1))
        room = ""
        if "plate" in at:
            room = "<Subject %d>" % (n + 1)
            define.append("%s is the empty room in %s, with its furniture, walls and lighting." % (room, at["plate"]))
            keep.append("%s (appears in [Shot 1]): fully_preserved - the layout, furniture, walls and lighting are retained." % room)
        for k, words in (("first", "first frame"), ("last", "last frame")):
            if k in at:
                define.append("%s is the %s of [Shot 1]." % (at[k], words))
                keep.append("%s ([Shot 1] %s): fully_preserved - its framing, pose and lighting are retained." % (at[k], words))
        kind = ["reference generation"] + (["keyframe completion"] if "first" in at or "last" in at else [])
        if self.lock:
            kind.append("audio reuse")
            define.append("<Audio 1> is the complete soundtrack of the target video, containing the spoken Chinese dialogue.")
            keep.append("<Audio 1>: fully_copy - <Audio 1> is reused 1:1 as the target video's complete final audio track.")
        where = " in " + room if room else ""
        body = self.body()
        cast, on = join(["<Subject %d>" % (j + 1) for j in range(n)]) or "the scene", self.on("first")
        seen = "%s %s visible%s. " % (join([self.who(w) for w in on]) or "Nobody", "are" if len(on) > 1 else "is", where) if n else ""
        seen += "".join(x + " " for x in self.comings())
        marks = " ".join(filter(None, [self.places()]))
        start = "The shot begins from %s. " % at["first"] if "first" in at else ""
        stop = " The shot ends on %s%s." % (at["last"], ", holding that pose" if self.clip["hold"] else "") if "last" in at else ""
        lips = " The lips follow <Audio 1> exactly, word for word." if self.lock and any("<d>" in x for x in body) else ""
        return "\n\n".join([
            "subject_definitions:\n" + "\n".join(define),
            "summary:\n[%s] The target video is one continuous shot of %s%s." % (" + ".join(kind), cast, where),
            "retention_analysis:\n" + "\n".join(keep),
            "detailed_description:\n%s\n[Shot 1] %s%s%s%s%s%s" % (self.style(), start, seen, marks + " " if marks else "", " ".join(body), lips, stop),
            "overall_soundscape: " + (self.sound() if not self.lock else "The copied ambience layer from <Audio 1> continues throughout the target video."),
            "non_diegetic_music: N/A"])

    # ------------------------------------------------------------ 出首尾幀靜圖
    def still(self, which, layout=None, before=None, real=False, most=6, room=False, edit=False, draft=None, kept=None, grey=False):
        """靜圖的提示詞和要給它看的圖。回傳 (提示詞, [圖的編號])。most 是那顆模型一次看得懂幾張，多的從最不要緊的開始拿掉，改用寫的。
        layout 是站位灰模（只抄構圖、站哪裡、多高、什麼姿勢）；real 是那張圖的背景已經是攝影棚的空景圖，只有人是灰模；before 是這個 cut 已經選好的首幀，出尾幀時照著它改，衣服和場景才不會跑。
        room 是只畫人站的地方、背景蓋回空景原圖（home/room.py），空景就不用再給它看一次。
        edit 是這顆會自己改照片（graph.STILL）：第一張就講成「要改的照片」、要改什麼先講清楚，不然它會把灰色假人照抄下來（實測過）。
        draft 是他挑好的構圖（看構圖的那顆畫的）：寫了 draft 的那幾顆照它改，只把人換成本人，不看站位灰模。
        kept 是首幀上記的：誰穿哪一套（worn 寫的）。grey 是骨架線畫不出來，退回去給它看灰色假人。"""
        c, lead = self.cut, (self.cut.get("who") or [None])[0]
        who = self.here = self.shown(which)
        side = sides_of([(w, self.view(which).get(w) or {}) for w in who])
        self.tag = {w: t[0] for w, t in side.items()}
        refs, some, base = c.get("refs") or {}, [], self.photo or real      # base：站位圖的底已經是真的房間

        def add(rank, mid, words):
            some.append((rank, mid, words))
        name = {w: self.tagged(w) for w in who}
        draft = draft if who else None
        add(0, draft, "@ is the photo to edit. Replace %s in it with the real person described below: that person's own face, hair and skin. Keep the position, size, pose, hands, clothes and the direction of the body, head and eyes exactly as they are. %s"
            % ("every person" if len(who) > 1 else "the person", KEEP))                       # 要改的那張放最前面
        there = self.on("first") if before else []
        moved = bool(edit and before and base and layout and not draft and who and all(w in there for w in who))
        was = sides_of([(w, self.view("first").get(w) or {}) for w in there])
        lines = bool(edit and base and room and layout and not (draft or grey) and who and all((self.view(which).get(w) or {}).get("bones") for w in who))      # 站位圖有帶關節：給它看骨架線，不給假人
        add(0, before, moves(len(who), [" ".join(["the", self.noun(w), *was.get(w, [])[:1]]) for w in there if w not in who], lines) if moved else "@ is the opening frame of this same shot. Keep the same people, faces, hair, clothes, room, furniture, light, lens and camera position.")
        if moved:
            add(0, Lines(layout) if lines else layout, (TRACE if lines else GUIDE) + self.spare(which, lines))
        elif who and edit and base and not draft:
            same = [w in self.on("first") for w in who] if before else [False]          # 尾幀：首幀上就有的人，衣服照首幀，下面不會再寫一次
            add(0, Lines(layout) if lines else layout, stand_in(len(who), all(self.face_seen(which, w) and (self.view(which).get(w) or {}).get("pose") not in COVERED for w in who),
                                    "of the opening frame" if all(same) else "of the opening frame or, for whoever is not in it, the clothes described below" if any(same) else "described below", lines) + self.spare(which, lines))
        elif who and not draft:
            add(0, layout, "@ is the real room with grey mannequins standing in for the people. Keep the room, its furniture, its light and the camera angle exactly as they are. Replace every mannequin with the real person described below, "
                        "at the same position, size, pose and direction, standing or sitting naturally in the room with correct contact shadows." + self.spare(which) if base else
                "@ is a grey mannequin layout. Copy its camera angle, framing, and the position, size and pose of each figure. Turn every mannequin into the real person described below and every grey surface into the real room.")
        elif not who:
            add(0, layout, "@ is the real room, empty. Keep the room, its furniture, its light and the camera angle exactly as they are." if base else
                "@ is a grey model of the empty room. Copy its camera angle and framing, and turn every grey surface into the real room.")
        about, bodies, face, two, had = [], {}, {}, {}, there      # had：首幀上已經有的人，照那張抄就好。中間才走進來的，首幀上沒有他，身體和衣服要另外給
        for w in who:
            p, r = self.people.get(w) or {}, self.view(which).get(w) or {}                    # 你指定的臉和全身是主角的，別人用自己的
            mine = refs.get("face") if w == lead else None
            face[w], (body, own) = (Head(mine) if mine else near(p)) if edit else mine or face_of(p), self.dressed(w, refs.get("body") if w == lead else None)
            body = theirs(body, p)
            if self.face_seen(which, w) and edit and r.get("pose") in COVERED:      # 手摀著臉：叫它照著那張臉畫，手就會放下來
                add(1, face[w], "@ shows the head of %s, whose face is hidden behind the hands here. Use it only for the hair, the ears and the skin. Do not uncover the face." % name[w])
            elif self.face_seen(which, w):
                bare = edit and w not in had and self.unhatted(w)
                same = " and every other detail of the face, but nothing that is worn on the head there." + bare_head(p) if bare else " and hair."
                add(1, face[w], "@ shows the face of %s. Keep this exact face, age, skin%s" % (name[w], same))
                two[w] = [len(some) - 1, same]
                for k, (mid, words) in enumerate(sides(p, name[w]) if w not in had and not edit else ()):      # 位子不夠就先拿掉這兩張。首幀上有的人照首幀，不再多給
                    add(5 + k, mid, words)
            elif not headless(r):                    # 背對鏡頭：臉給了它就會把人轉過來。只拿來看頭髮
                add(4, face[w], "@ shows the head of %s, who is seen from behind here. Use it only for the hair and the skin. Do not turn the face to the camera." % name[w])
            if w not in had and body and not own:
                add(3, body, "@ shows the body and clothes of %s. Keep this build and these clothes." % name[w])
                two[w] = two.get(w, []) + [len(some) - 1, "the whole body in these clothes"]
            elif w not in had:                       # 身材還沒定案：不拿雲端那張身體來湊，照你調的體型和挑的衣服寫。定案了、這場換一套的：全身照只看身材
                add(4, None if room else body, "@ shows the body of %s. Keep this build and height, but not these clothes." % name[w])      # 只畫人站的地方是從灰模開始畫的，體型已經在裡面。再給身材照，他身上那件的袖長、顏色會跑到這場的衣服上（實測過：西裝變短袖）
                add(3, garment(own, p), GARMENT % (" of " + name[w]) + (HANDS % ("stick figure" if lines else "mannequin") if edit and layout and not draft else ""))      # 照構圖畫的也要給：構圖上衣服的小圖案本來就糊，沒有原圖對照會畫成別的（實測過：圍裙上的標誌變成不認得的圖）
                two[w] = two.get(w, []) + [len(some) - 1, "the clothes"]
            bodies[w] = (p, body, own)
        if not before and not room and not draft:        # 站位灰模的背景如果已經是真的那個房間，空景圖最不要緊，位子不夠先拿掉它，留給臉
            add(7 if layout and base else 2, refs.get("plate"), "@ is the empty room. Keep its walls, furniture, objects and light.")
        if edit and sum(bool(m) and rank <= 3 for rank, m, _ in some) > most:                # 臉和衣服擺不下：一個人的頭和衣服拼成一張，兩樣才都看得到
            for w, l in two.items():
                if len(l) == 4 and some[l[0]][1] and some[l[2]][1]:
                    pair = Both(some[l[0]][1])
                    pair.suit, some[l[2]] = some[l[2]][1], (9, None, "")
                    some[l[0]] = (1, pair, BOTH % (name[w], l[3], l[1]) + (HANDS % ("stick figure" if lines else "mannequin") if layout and not draft else ""))
        pics, say = fewer(some, most)
        for w, (p, body, own) in bodies.items():
            mark = "" if headless(self.view(which).get(w) or {}) or edit and face[w] in pics else traits(p, self.en, w in had or body in pics or own or self.wears(w), not self.face_seen(which, w))
            if mark:
                about.append("%s: %s" % (cap(self.short(w)), mark))
            if edit and w not in had and p.get("hair") in ENDS and not headless(self.view(which).get(w) or {}):
                about.append("The hair of %s ends at %s%s." % (self.short(w), ENDS[p["hair"]], "" if draft or lines else ", exactly as long as the hair of the mannequin"))
            if w not in had and shape(p):                # 全身照、衣服圖都是他的身材了，身高和體型還是要一起寫（他 2026-12-31 講的：全身參考加數字一起餵，不要只餵臉）
                about.append("%s: %s." % (cap(self.short(w)), shape(p)))
            still_on = self.wore(w, kept) if moved else None
            if still_on:                                 # 圖上就有，再講一次：假人是灰的，只看圖它會把褲子畫成灰的
                about.append("%s wears %s." % (cap(self.short(w)), low(self.en(still_on)).rstrip("。.")))
            if w not in had and (own or not body or body not in pics):
                wear = self.wears(w) or ("" if any(x == (own or {}).get("img") and x.who is p for x in pics if isinstance(x, Fit)) else (own or {}).get("text"))
                about += ["%s wears %s." % (cap(self.short(w)), low(self.en(wear)).rstrip("。."))] if wear else []
        gaze = self.gazes(which, who)
        pose = self.posed(which, self.short, who, [w for w, g in gaze.items() if g[1]])
        up = [w for w in who if not headless(self.view(which).get(w) or {})]
        tall, sat = [(self.people.get(w) or {}).get("height") for w in up], {(self.view(which).get(w) or {}).get("pose", "").startswith("sit") for w in up}
        if len(up) > 1 and all(tall) and max(tall) - min(tall) >= 4:
            pose.append(cap(join(["%s is %d cm tall" % (self.short(w), t) for w, t in zip(up, tall)])) + ("; the height difference is clearly visible." if len(sat) == 1 else "."))      # 一個坐一個站，身高差不是這樣看的
        act = self.en(self.moment(which))
        if act:
            pose.append(("The moment this begins: %s." if which == "first" else "The moment right after this has happened: %s.") % act)
        pose += [g[0] for g in gaze.values()]
        if self.en(c.get("note")):
            pose.append("Framing: %s." % self.en(c.get("note")))
        nobody = "Nobody %sis in the picture." % ("else " if who else "") if not who or len(who) < len(c.get("who") or []) and len(self.on(which)) == len(who) else ""
        note = self.en((self.film.get("look") or {}).get("note"))
        where = "" if before or draft or layout and base or refs.get("plate") in pics else self.setting()
        roll = self.roll(which, who, side, {w: pics.index(m) + 1 for w, m in face.items() if m in pics and self.face_seen(which, w)}, "The person %s in Image 1" if draft else ("The stick figure %s" if lines else "The mannequin %s") if layout and layout in pics else "")
        self.here = self.tag = None
        look = [(TIDY if base or before or draft else PLAIN) if edit else R["look"]["still"]] + ([note + "."] if note else [])
        rest = say + roll + ([nobody] if nobody else []) + ([where] if where else []) + about + pose + [x for x in (open_desk(c, not self.hall, self.sits(which)),) if x] + ["Screens, papers and signs are blank."]
        return " ".join(rest + look if edit else look + rest), pics                          # 會自己改照片的那幾顆，要改什麼放最前面

    def roll(self, which, who, side, face, grey):
        """圖裡有誰。兩個人以上一個一個對清楚：哪一邊的是誰、他的臉在第幾張圖。grey 是給它看的那張站位圖（或構圖）上，那個人怎麼叫；沒給就空著。"""
        if not side:
            return ["In the picture: " + join([self.full(w) for w in who]) + "."] if who else []
        out = ["%s people are in the picture." % cap(COUNT[len(side)])]
        for w, (_, where) in side.items():
            him = a_(person(self.people.get(w), not headless(self.view(which).get(w) or {})))
            out.append("%s is %s." % (grey % where if grey else cap(where), "the %s in Image %d, %s" % (self.noun(w), face[w], him) if w in face else him))
        return out

    def setting(self):
        """沒有空景照片給它看的時候，這是什麼地方、什麼光，用寫的。"""
        place = "SET01" if self.hall else self.scene.get("place")
        if self.photo or place not in ROOM:
            return ""
        cam, light, at = self.cut.get("cam") or "A", self.scene.get("light") or "L1", ROOM[place]
        small = next((v for k, v in at.items() if cam in k.split()), None) or at[""]
        return "The room: %s. %s" % (small[0] if isinstance(small, tuple) else small, (small[1] if isinstance(small, tuple) else LIGHT[place]).get(light, ""))

    def faces(self, which):
        """這張圖看得到誰的臉：[人]，還有他們從左到右怎麼排（不知道就是 None）。背對鏡頭的、頭沒入鏡的不算。出好圖要比臉、把臉換回本人的時候用，見 heads.py。"""
        who = [w for w in self.shown(which) if w in self.people and self.face_seen(which, w)]
        row = sorted(((self.view(which).get(w) or {}).get("x"), w) for w in who) if all((self.view(which).get(w) or {}).get("x") is not None for w in who) else []
        return [self.people[w] for w in who], [w for _, w in row] if row and all(b[0] - a[0] >= APART for a, b in zip(row, row[1:])) else None      # 一前一後差不多在同一條線上，誰左誰右說不準

    def posed(self, which, name, who, looking=()):
        """站位板上每個人的姿勢和朝哪邊，一人一句；頭沒入鏡的多講一句。looking 是已經寫了他看著誰的人。兩個人派在同一個位置，站著的那個是在另一個旁邊半步（灰模也是這樣畫，見 app/previz.js 的 PV.aside）。"""
        l, cam = [r for r in self.view(which).values() if r["who"] in who and stance(r, self.hall)], self.cut.get("cam")
        at, by, out = {}, {}, []
        for r in sorted(l, key=lambda r: not (r.get("pose") or "").startswith("sit")):
            if r.get("mark"):
                by[r["who"]] = at.get(r["mark"])
                at.setdefault(r["mark"], r["who"])
        for r in l:
            w = r["who"]
            out.append("%s %s%s." % (cap(name(w)), stance(r, self.hall, cam, w not in looking), ", right next to " + name(by[w]) if by.get(w) else ""))
            if headless(r):
                out.append("The head of %s is %s; only %s can be seen." % (name(w), "outside the frame" if r.get("out") else "hidden behind something", "the body" if r.get("torso") else "a small part of the body"))
        return out

    def own_body(self, p):
        """身材定案的人才有全身照可以照抄。還沒定案的那張是雲端的，每個人身材都一樣，不能拿來拍。"""
        return (p.get("img") or {}).get("view_front") if p.get("local") else None

    def dressed(self, w, chosen=None):
        """這個人的全身照，和要另外給它看的衣服：(全身照, 服裝庫的那一套)。第二個是 None 就是照全身照那身穿。
        在分鏡挑了這場穿哪一套就照那套；他已經有穿著這套的定裝照，就直接用那張，不用兩張拼。
        chosen 是這個 cut 指定的全身照：指定了別張衣服狀態（外套脫到一半）就照那張，這個 cut 說了算。"""
        p, suit = self.people.get(w) or {}, suit_of(self.lib, self.scene, w)
        worn = {o.get("id"): o.get("wear") for o in p.get("outfits") or []}
        if chosen in worn:
            return chosen, None
        ready = next((i for i, x in worn.items() if suit and x == suit["id"]), None)
        if ready:
            return ready, None
        body = chosen or self.own_body(p)
        return body, suit or (None if body else outfit_of(self.lib, p))

    def worn(self, which, kept=None):
        """這張靜圖裡的人各穿服裝庫的哪一套，記在圖上。之後他換了衣服，網頁才講得出哪幾張是舊的（跟 app/data.js 的 SD.wornBy 一樣）。
        kept 是首幀上記的：尾幀的衣服照首幀抄，不是照現在挑的。首幀沒記（自己傳的）就不知道，不寫。"""
        now = {w: (suit_of(self.lib, self.scene, w) or {}).get("id") or (self.people.get(w) or {}).get("dress") or "" for w in self.on(which)}
        had = [] if kept is None else self.on("first")
        return {w: kept[w] if w in had else x for w, x in now.items() if w not in had or w in kept}

    def wears(self, w):
        """用寫的衣服：這場挑的那一套，沒挑就是選角那邊寫的。"""
        suit = suit_of(self.lib, self.scene, w)
        return (suit.get("text") or suit.get("name")) if suit else (self.people.get(w) or {}).get("wear")

    def unhatted(self, w):
        """核准的近照戴著帽子、頭飾，這場穿的那套沒有：近照上的帽子不能跟著畫進來。"""
        p = self.people.get(w) or {}
        said = lambda dress, wear: next((s.get("text") or s.get("name") or "" for s in self.lib.get("wardrobe") or [] if dress and s.get("id") == dress), wear or "")      # noqa: E731
        was, now = p.get("table") or p, suit_of(self.lib, self.scene, w)
        return bool(HAT.search(said(was.get("dress"), was.get("wear") or p.get("wear"))) and not HAT.search(said((now or p).get("id" if now else "dress"), p.get("wear"))))

    def wore(self, w, kept):
        """首幀上他穿什麼，用寫的：照首幀記的那一套，不是照現在挑的。沒記、那一套刪掉了、或這個 cut 會動到衣服（脫外套），就不講，照圖。"""
        if w not in (kept or {}) or core.GARB.search(self.cut.get("act") or "") or (self.view("last").get(w) or {}).get("pose") in DRESSING:
            return None
        if not kept[w]:
            return (self.people.get(w) or {}).get("wear")
        s = next((x for x in self.lib.get("wardrobe") or [] if x.get("id") == kept[w]), {})
        return s.get("text") or s.get("name")

    def sits(self, which):
        """這一刻有沒有人坐著。沒擺站位的，有人就當他坐著。"""
        l = [self.view(which).get(w) or {} for w in self.shown(which)]
        return any((r.get("pose") or "sit").startswith("sit") for r in l)

    def spare(self, which, lines=False):
        """副位的椅子不在空景圖裡，圖上那張是灰模，也要講。沒特別擺的話，第二個人就是坐副位（跟 app/data.js 的 SD.fitPeople 一樣）。更衣室沒有副位。"""
        cam, at = self.cut.get("cam") or "A", (self.cut.get("block") or {}).get(which)
        if not self.hall or CAMS.get(cam, {}).get("room"):
            return ""
        sat = len(self.cut.get("who") or []) > 1 if at is None else any(b.get("mark") == "seat2" and (b.get("pose") or "").startswith("sit") for b in at)
        if not sat or self.photo:
            return ""
        return " The person on the second seat sits on the same black mesh office chair as the one at the desk; that chair is not in the photo yet." if lines else (
            " The plain grey chair under the second mannequin is a stand-in as well: make it the same black mesh office chair as the one at the desk.")

    def places(self):
        """看參考圖的拍法沒有首幀可以照，站位要寫進去。"""
        on = self.on("first")
        out, side = self.posed("first", self.who, on), sides_of([(w, self.view("first").get(w) or {}) for w in on])
        if side:
            out.insert(0, cap(join(["%s is %s" % (self.who(w), t[1]) for w, t in side.items()])) + ".")
        if "plate" not in dict(self.pictures()) and self.setting():
            out.append(self.setting())
        desk = open_desk(self.cut, not self.hall, self.sits("first") or self.sits("last"))
        if out and desk:
            out.append(desk)
        return " ".join(out) if "first" not in dict(self.pictures()) else ""

    def pictures(self):
        """要給模型看的圖，照順序：[(用途, 圖的編號)]。首尾幀拍法只有兩張。"""
        c, f = self.cut, core.first_of(self.scene, self.i)
        ends = [("first", self.clip.get("first") or f["id"]), ("last", c.get("last"))]
        if self.route == "fl":
            return [x for x in ends if x[1]]
        refs, who, out = c.get("refs") or {}, c.get("who") or [], []
        for j, w in enumerate(who):
            p = self.people.get(w) or {}
            mine = {k: refs.get(k) for k in ("face", "body", "expr")} if j == 0 else {"face": face_of(p)}
            body, own = self.dressed(w, refs.get("body")) if j == 0 else self.dressed(w)
            mine["body"] = body if not own and (j or refs.get("body") or suit_of(self.lib, self.scene, w)) else None      # 這場換了衣服、又沒有穿著它的全身照：不給舊的那張，衣服用寫的
            out += [("%s:%s" % (w, k), mine[k]) for k in ("face", "body", "expr") if mine.get(k)]
        if refs.get("plate"):
            out.append(("plate", refs["plate"]))
        if self.route == "both":
            out += [x for x in ends if x[1]]
        return out[:core.L["max_refs"]]


# ------------------------------------------------------------ 選角：在本地重新出
CAST = ("A plain casting photo taken on a phone in an empty room with a light grey wall and flat, even light. An ordinary real person, not a model and not an influencer. "
        "Real skin with visible pores and small blemishes, no retouching.")
ASIS = "Real skin with visible pores, exactly as in that photo: no retouching, and no moles, dots or spots that are not already there."
STAND = "Full body from head to shoes with the feet visible, standing still with the arms relaxed at the sides, "
VIEW = {
    "anchor_head": "The head only, large in the frame: from just above the hair to just below the chin, facing the camera, neutral expression, mouth closed. The bottom edge of the picture cuts across the neck, so there are no shoulders and no clothes.",
    "view_front": STAND + "facing the camera.",
    "view_side": STAND + "in profile, facing the right of the frame.",
    "view_back": STAND + "seen from behind.",
    "face_front": "Head and shoulders, facing the camera, neutral expression, mouth closed.",
    "face_3q": "Head and shoulders, the head turned halfway to the right of the frame, neutral expression, mouth closed.",
    "face_side": "Head and shoulders in profile, facing the right of the frame, neutral expression, mouth closed.",
}


def shape(p):
    """體型寫成字。灰模已經照比例畫了還要再講，因為出圖的模型會把每個人都往同一個身材靠。"""
    out = ["%g cm tall" % p["height"]] if p.get("height") else []
    for b in core.build_of(p):
        v = (p.get("build") or {}).get(b["key"]) or 0
        say = b["en"][v > 0]
        if abs(v) > 0.4 and say:
            out.append(say.replace("@", "slightly " if abs(v) < 0.9 else "" if abs(v) < 1.5 else "very "))
    return join(out)


def fewer(some, most):
    """要給它看的圖太多就留要緊的（數字小的先留），順序不變。回傳 ([圖的編號], [說明])，說明裡的 @ 換成第幾張。"""
    seen, once = set(), []
    for x in some:
        key = (x[1], (getattr(x[1], "who", None) or {}).get("id"))          # 兩個人穿同一套：一人一張，各推成自己的身材
        if x[1] and key not in seen:
            seen.add(key)
            once.append(x)
    left = [once[k] for k in sorted(sorted(range(len(once)), key=lambda k: (once[k][0], k))[:most])]
    return [m for _, m, _ in left], [words.replace("@", "Image %d" % (k + 1)) for k, (_, _, words) in enumerate(left)]


def start_of(p, view):
    """換衣服是從他自己的哪張照片開始畫、只放開下巴以下（dress.py）：同一個角度的全身照。沒有那個角度的、還沒挑好正面就要側面背面的，回 None，整張從頭畫。"""
    if view not in ("outfit", "view_front") and not (p.get("local") and view in ("view_side", "view_back")):
        return None
    return (p.get("img") or {}).get("view_front" if view == "outfit" else view)


HAT = re.compile("(?<!連)帽|頭飾|髮箍|頭巾|髮帶|頭帶|頭紗|髮飾|耳機|耳麥")                     # 戴在頭上、跟衣服一套的。連帽外套不算
DOFF = re.compile("(摘|脫|拿|取)[下掉]|沒戴|拿在手|抱在|夾在")                      # 寫了帽子，可是不在頭上


def keeps(view, had, new):
    """從他自己的照片開始換衣服，哪裡不能動（dress.area 的 keep）。had 是照片上那身的說明，new 是要換上的：有一邊戴著帽子、頭飾，頭髮就要一起重畫，只留臉。背面沒有臉可以留。"""
    return "head" if not HAT.search(had or "") and not HAT.search(new or "") else "pose" if view == "view_back" else "face"


def bare_head(p):
    """帽子、頭飾拿掉之後，頭上該是什麼樣子。照片上看不到，要講，不然它自己編的額頭常常太高。頭髮照選角那邊選的；顏色和長短照帽子底下露出來的那些，只講「短髮」它會剃成平頭。"""
    if p.get("hair") == "bald":
        return " The head is bare: %s." % R["hair"]["bald"]
    hair = "" if p.get("hair") in ("cap", "mask") else R["hair"].get(p.get("hair") or "")
    return " The head is bare%s, with the same hair colour and hair length as the hair that shows in that photo, a natural hairline and a forehead of normal height." % (": " + hair if hair else "")


def cast(p, view, text="", layout=None, say=None, wear=None, most=6, start=None, had="", gets="", edit=False):
    """在本地重新出這個人的一個角度、一個表情或一種衣服狀態。回傳 (提示詞, [要給它看的圖])。wear 是服裝庫的那一套：只抄衣服，不抄身材和人。
    身材它是照圖抄的，灰模和字都沒有用：他的全身照和衣服圖兩張都推成他的身材（fit），畫出來才跟，只給一張只跟三成。
    雲端的全身照每個人都是一般身材，所以要推；在本地挑過的（定案）本來就對，之後又動過體型才推（theirs）。
    start 是從那張照片開始畫、只放開下巴以下（start_of）：臉和站法就是照片上的，灰模和臉都不用給它看，給了反而會被畫進去。had 是那張照片上穿的，gets 是畫完會穿的（中文說明）。
    回傳的第一張圖會寫著 keep（哪裡不能動）、strip（舊的要先塗掉什麼：suit 衣服、all 連帽子頭飾）、start（從哪張開始畫，沒寫就是這一張），night.change 照著做。
    側面、背面從他自己的側面、背面照開始，可是那張不給模型看：上面是舊衣服，看得到它就照抄，塗成灰的它就畫一套灰的。只給它看正面穿著新衣服那張。
    edit 是這顆會自己改照片（graph.STILL）：每個角度都是那個角度的照片直接給它改，什麼都不鎖，所以句子要把臉和站法一樣一樣講清楚。"""
    say, img, some = say or (lambda t: t), p.get("img") or {}, []
    hats = [x.strip() for x in re.split("[、，,；;。]", text if HAT.search(text) else gets) if HAT.search(x)] if start else []      # 畫完頭上戴著的
    hats = [] if HAT.search(text) and DOFF.search(text) else hats
    name, man, body, dress = "the " + person(p, not hats), p.get("sex") == "M", view.startswith("view_"), view == "outfit"      # 戴了帽子就不講頭髮：講了它會把帽子畫成頭髮
    own, mine = theirs(img.get("view_front"), p) if dress or body else None, p.get("local")
    new = bool(wear) if dress else body and not (own and mine and view != "view_front") and bool(wear or p.get("wear"))      # 要換衣服。定案的人出側面、背面，照正面那身穿
    head, face = face_of(p), face_of(p, ("anchor_face", "anchor_head", "face_front"))

    def add(rank, mid, words):
        some.append((rank, mid, words))
    if start:
        layout, as_front, first, off = None, not new and view in ("view_side", "view_back") and own, theirs(start, p), HAT.search(had) and not HAT.search(gets)
        first, side = [Fit(x) if type(x) is str else x for x in ((own, first) if as_front and not edit else (first, None))]
        first.keep, first.strip, first.start = keeps(view, had, gets + text), "all" if off and new else "suit" if new or as_front else "", side
        off_, on_ = " and what is worn on the head" if off else "", ", with its hat or headpiece on the head" if wear and HAT.search(gets) else ""
        same = "eep the same clothes" + (" except for the change described below" if dress else "")
        if edit:
            swap = "Take off these clothes%s and dress the person %s%s." % (off_, "in exactly the clothes of the front view" if as_front else "as described below", on_)
            bare = off and (new or as_front) or HAT.search(text) and DOFF.search(text)                              # 帽子拿掉了，底下的頭髮照片上看不到
            hair, turned = "" if bare or hats else ", hair", {"view_side": "from the side", "view_back": "from behind"}.get(view)
            add(0, first, EDIT % (name, ", seen " + turned if turned else "", (swap if new or as_front else "K%s." % same) + (bare_head(p) if bare else ""),
                                  "the same head%s, ears, neck and skin, still facing away from the camera, so the face cannot be seen" % hair if view == "view_back" else "the same face, eyebrows, eyes, nose, mouth, skin, ears%s and expression" % hair))
            if as_front:
                add(1, own, "@ is the front view: the same person already wearing the new clothes. Copy these clothes: the same garments, colours, fabric, length and shoes. Do not copy the pose.")
        elif as_front:
            add(0, first, "@ shows %s from the front. Draw the same person seen from %s: the same body, height and build, the same clothes with the same colours, fabric, length and shoes, the same background and light." % (name, "the side" if view == "view_side" else "behind"))
        else:
            add(0, first, "@ is the photo of %s to edit. Keep the same person, head, hair, hands, body, height, build, pose, direction, background and light%s." % (
                name, ", but take off these clothes%s and dress the person as described below%s" % (off_, on_) if new else ". K" + same))
    elif own:
        add(0, own, "@ shows %s from head to shoes. Keep the same body%s." % (name, ", height and build, but take off these clothes and dress the person as described below" if new else " and the same clothes" + (" except for the change described below" if dress else "")))
    if (body or new) and not start:
        add(0, layout, "@ is a grey mannequin with the exact body of this person. Copy its head-to-body ratio, shoulder width, chest, waist, hips, leg length, posture, direction and size in the frame. "
                    "Ignore the clothes of the mannequin. Do not make the body slimmer, taller or more model-like than it is.")
    for k, mid in enumerate([] if start else [head, img.get("face_side") if view == "view_side" else None] if body or dress else [face, head]):
        add(3 if k else 1, mid, "@ shows the head of %s. Keep this exact face, age, skin and hair." % name)
    for k, (mid, words) in enumerate(sides(p, name, view) if view != "view_back" and not start else ()):
        add(5 + k, mid, words)
    if wear and new:
        add(2, garment(wear, p), GARMENT % "")
    if edit and start and first.keep == "head" and (dress or view == "view_front"):      # 全身照上的臉只有六、七十點寬，照著改會變軟、變年輕。帽子要戴上或拿掉的不給：近照上戴著沒戴著會跟著抄
        add(3, near(p), "@ shows the head of the same person up close. Keep this exact face, age, skin and hair. Do not copy its framing.")
    pics, out = fewer(some, most)

    end = ["In the picture: %s. %s" % (name, STAND + ("in profile, facing the same way as the head." if view == "view_side" else "seen from behind.") if start and as_front and not edit else "The same framing and pose as Image 1." if start or dress and layout not in pics else VIEW.get("view_front" if dress else view, "Head and shoulders, facing the camera."))]
    if view == "anchor_head":                    # 手上那張太小才會請機器出：講明要清楚，不然會連糊的一起抄
        end.append("Image 1 is small and soft. The new picture is sharp, with natural skin texture, and it is unmistakably the same person.")
    if (body or dress) and shape(p):
        end.append("The body: %s." % shape(p))
    if body and (new or not own):
        now = p.get("wear") or (wear or {}).get("text")
        end.append("%s clothes: %s." % ("His" if man else "Her", say(now).rstrip("。.") if now else "exactly the ones in the clothes picture" if wear else "plain everyday clothes that fit an ordinary person"))
    if dress and wear and wear.get("text"):
        end.append("The new clothes: %s." % say(wear["text"]).rstrip("。."))
    if text:
        end.append(("The clothes right now: %s. Everything else stays the same." if dress else "The expression: %s.") % say(text).rstrip("。."))
    mark = traits(p, say, own or wear or p.get("wear"))
    if mark and not edit:                        # 直接改照片的：特徵照片上都有，再寫一次它會畫過頭（實測過：一顆小痣變成一臉黑點）
        end.append("Distinctive marks: %s" % mark)
    if p.get("age"):
        end.append("%s looks exactly %d years old, not older and not younger." % ("He" if man else "She", p["age"]))
    if hats:                                    # 夾在一長串衣服裡它常常漏掉，最後單獨再講一次
        end.append("%s is wearing this on %s head: %s." % (*(("He", "his") if man else ("She", "her")), say("、".join(hats)).rstrip("。.")))
    return " ".join((out + end + [ASIS] if edit else [CAST] + out + end) + ["Nobody else is in the picture. No text."]), pics


SEEN, BACK, APART = 0.25, 115, 0.1        # 頭看得到幾成才算有入鏡；臉轉過幾度就看不到了；左右差畫面寬的幾成才算分得出左右
COUNT = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}
ON_AIR = ("anchor", "stray", "forced")    # 對著棚裡那台攝影機講的語氣


def a_(words):
    return ("an " if re.match(r"[aeiouAEIOU]|8|18\D", words) else "a ") + words


def around(a):
    """角度收在 -179 到 180。"""
    return 180 - (180 - a) % 360


def toward(cam, at, yaw):
    """站在 at、朝 yaw 的人，從這個機位看是朝哪邊：0 正對鏡頭，90 正側面朝畫面右邊，-90 朝左邊，180 背對。跟 app/previz.js 的 PV.toward 一樣。"""
    vx, vy, fx, fy = at[0] - cam["pos"][0], at[1] - cam["pos"][1], -math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
    return round(math.degrees(math.atan2(fx * vy - fy * vx, -(fx * vx + fy * vy))))


def on_screen(cam, p, wide=False):
    """空間裡的一點在畫面哪裡：(x, y, 離鏡頭多遠)，x、y 是 0 到 1。跟 app/previz.js 的 PV.project 一樣。"""
    unit = lambda v: [x / math.sqrt(sum(y * y for y in v)) for x in v]
    dot = lambda a, b: sum(x * y for x, y in zip(a, b))
    f = unit([a - b for a, b in zip(cam["look"], cam["pos"])])
    r = unit([f[1], -f[0], 0])
    u = [r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0]]
    q = [a - b for a, b in zip(p, cam["pos"])]
    far, (w, h) = dot(q, f), (16, 9) if wide else (9, 16)
    k = cam["mm"] / 36 * max(w, h) / (far if abs(far) > 1e-6 else 1e-6)
    return 0.5 + dot(q, r) * k / w, 0.5 - dot(q, u) * k / h, far


def sides_of(l):
    """兩個人以上，誰在畫面的哪一邊。l 是 [(誰, 他在哪裡)]，回傳 {誰: (叫法, 講得更清楚的)}，從左到右；有人不知道在哪就是空的。
    叫法拿來分人（the woman on the left），另一個多講遠近，拿來對站位圖。左右差不多的不算左右，用前後分。"""
    if len(l) < 2 or any(r.get("x") is None for _, r in l):
        return {}
    lanes, out = [], {}
    for q in sorted(l, key=lambda q: q[1]["x"]):
        if lanes and q[1]["x"] - lanes[-1][-1][1]["x"] < APART:
            lanes[-1].append(q)
        else:
            lanes.append([q])
    n, far = len(lanes), [r.get("far") or 1 for _, r in l]
    names = [""] if n == 1 else ["on the left", "on the right"] if n == 2 else ["on the left", "in the middle", "on the right"] if n == 3 else ["%s from the left" % k for k in ("first", "second", "third", "fourth", "fifth", "sixth")[:n]]
    for lane, side in zip(lanes, names):
        lane = sorted(lane, key=lambda q: q[1].get("far") or 1)
        for k, (w, r) in enumerate(lane):
            if len(lane) > 1:                                     # 同一邊一前一後
                tag = where = " ".join(x for x in (side, "in the foreground" if k == 0 else "in the background" if k == len(lane) - 1 else "in the middle distance") if x)
            else:
                d, deep = r.get("far") or 1, max(far) > min(far) * 1.6
                tag, where = side, "in the foreground " + side if deep and d < min(far) * 1.25 else "further back " + side if deep and d > max(far) / 1.25 else side
            out[w] = (tag, where)
    return out


def headless(r):
    """頭沒入鏡，或整個被擋住。不知道的當作有。"""
    return r.get("head") is not None and r["head"] < SEEN


def turned(a):
    """身體朝哪邊 → 英文。跟自己拍的空景那幾個「朝哪邊」（rules.js 的 turns）講法一樣。"""
    way, n = "right" if a > 0 else "left", abs(a)
    return ("facing the camera" if n <= 25 else "turned halfway to the %s of the frame" % way if n <= 65 else "in profile, facing the %s of the frame" % way if n <= BACK
            else "seen from behind at an angle, facing the %s of the frame" % way if n <= 155 else "with the back to the camera")


def facing(r, head=True):
    """站位圖上量到的方向 → 英文。身體朝一邊、頭轉到另一邊的，分開講。head 是要不要講頭：已經寫了他看著誰，就不用再講頭轉到哪，只說這是身體的方向。"""
    if r.get("body") is None or r.get("pose") in ("lean_in",):
        return ""
    a, b = r["body"], r.get("look", r["body"])
    way, n = "right" if b > 0 else "left", abs(b)
    look = "toward the camera" if n <= 25 else "partly to the %s of the frame" % way if n <= 65 else "in profile to the %s of the frame" % way if n <= BACK else "away from the camera"
    if abs(around(b - a)) <= 20 or turned(a) == turned(b):
        return turned(a)
    return turned(a) + ", the head turned " + look if head else "the body " + turned(a)


def head(p, h):
    """把一顆頭放大重畫要說的話。h 是 heads.carve 裁下來、量好的：第 1 張是裁下來的那塊，後面 refs 是這個人核准的頭。"""
    turn, tilt, look, lips = h["turn"], h["tilt"], h["look"], {"closed": "the lips closed", "parted": "the lips slightly parted", "open": "the mouth open"}[h["lips"]]
    side, see = lambda left: "left" if left else "right", join(["Image %d" % (k + 2) for k in range(len(h["refs"]))])
    way = "facing the camera" if abs(turn) < 8 else "turned about %d degrees to the %s of the frame" % (max(10, round(abs(turn) / 5) * 5), side(turn > 0))
    eyes = "at the camera" if 0.4 <= look <= 0.6 else "past the camera to the {0} side of the frame, the irises close to the {0} corners of the eyes, not at the camera".format(side(look < 0.4))
    return ("Image 1 is an enlarged crop from a film still. Redraw only the head in Image 1 so that it is unmistakably the same %s as in %s: the same face shape and jaw line, the same eyes, eyelids and eyebrows, "
            "the same nose, the same mouth, the same skin and age, moles only where they are in %s. Keep everything else of Image 1 exactly as it is: the head at the same position and size, %s%s, the eyes looking %s, %s, %s, "
            "the same hairstyle and hair length, the same clothes, the same light, colours and background. Sharp, natural skin texture, a real photograph. No text."
            % ("man" if p.get("sex") == "M" else "woman", see, see, way, ", tilted slightly down" if tilt < -8 else ", tilted slightly up" if tilt > 8 else "", eyes, lips, "smiling" if h["smile"] else "not smiling"))


def stance(b, hall=True, cam=None, head=True):
    """站位板的一個人 → 英文：什麼姿勢、朝哪邊。朝哪邊是量出來的，不寫在姿勢裡：同一個姿勢從側面拍就不是正對鏡頭。在更衣室，桌子就是化妝台。hall：在攝影棚，別的場景也有叫同樣名字的站位。"""
    words = POSE.get(b.get("pose") or "", "")
    if hall and b.get("mark") in SIDE:
        words = words.replace("the desk", "the make-up table")
    if hall and cam == "G":                                       # 更衣室全景拍得到鏡子；化妝台那個機位就是從鏡子那邊拍的，拍不到
        words = words.replace("a mirror just outside the frame", "the mirror on the wall")
    return ", ".join(x for x in (words, facing(b, head)) if x) if words else ""


def open_desk(cut, away, sits=True):
    """主播桌底下是空的。拍得到腿的機位要講，不然模型會自己補一片板子把腿遮起來。away：不在攝影棚。sits：有沒有人坐著；沒有還講「坐著的那個人」，會多畫一個出來。"""
    cam = CAMS.get(cut.get("cam") or "A", {})
    return "" if away or not cam.get("legs") else "The desk is a thin top on an open metal frame with nothing in front of it, so %s visible under it." % ("the legs and shoes of the person sitting there are" if sits else "the floor behind it is")


# 這些姿勢，臉不是正對身體前面：多轉幾度，正的是轉向自己的左邊（app/previz.js、app/sets.js 的 hy 加 twist）。站位圖沒帶資料的時候才用
HEAD = {"sit_left": -50, "sit_right": 50, "look_l": 60, "look_r": -60, "sit_look_l": 50, "sit_look_r": -50, "sit_desk_l": 50, "sit_desk_r": -50,
        "stand_talk": 6, "jacket_b": 2, "rail_look": 60, "phone_ear": -6, "sit_chin": -10, "sit_turn": 66}
# 眼睛在忙別的：不寫看著誰
BUSY = {"sit_down", "sit_phone", "stand_phone", "sit_makeup", "sit_shoes", "sit_collar", "sit_roll", "roll", "stand_paper", "stand_rail", "stand_down", "sit_head", "jacket_a", "jacket_b", "write_board", "wash", "press", "scan", "pour",
        "cover", "sit_cover", "wipe", "sit_wipe", "reach_up", "bow", "sit_write", "sit_type", "sit_nap", "sit_eat", "eat", "sit_sip", "sit_drink", "drink", "db_curl", "sit_curl", "sit_press", "bar_grip", "lean_in"}

COVERED = {"cover", "sit_cover"}        # 臉被自己的手摀住
DRESSING = {"jacket_a", "jacket_b", "roll", "sit_roll", "sit_shoes", "sit_collar"}        # 正在弄衣服
CHEW = {"sit_eat", "eat", "sit_sip", "sit_drink", "drink", "sit_makeup"}      # 嘴巴本來就在動：在旁邊聽的時候不能寫「閉著嘴」
# 站位板的姿勢（app/previz.js 和 app/sets.js 的 POSE）換成英文。只寫姿勢，朝哪邊不寫在這裡：那要看機位在哪，見 facing()
POSE = {
    "sit": "sits with the hands resting on the thighs",
    "lean_in": "bends down from the side until the mouth is next to the other person's ear",
    "sit_phone": "sits looking down at a phone held in both hands",
    "sit_eat": "sits eating, one hand raised to the mouth",
    "stand_phone": "stands looking down at a phone held in one hand",
    "sit_read": "sits at the desk, hands resting on the script",
    "sit_down": "sits at the desk with head lowered, reading the papers on it",
    "sit_left": "sits at the desk, hands resting on the script",
    "sit_right": "sits at the desk, hands resting on the script",
    "sit_look_l": "sits with the hands resting on the thighs",
    "sit_look_r": "sits with the hands resting on the thighs",
    "sit_head": "sits with the head lowered",
    "sit_drink": "sits raising a cup to the lips",
    "sit_sip": "sits at the desk raising a cup to the lips",
    "sit_back": "sits leaning back in the chair",
    "sit_collar": "sits with head lowered, both hands at the collar undoing a clip-on microphone",
    "sit_roll": "sits rolling up a shirt sleeve",
    "stand": "stands with arms at the sides",
    "stand_desk": "stands leaning on the desk with both hands",
    "stand_paper": "stands gathering the papers with both hands",
    "stand_talk": "stands and talks with one hand slightly raised",
    "stand_down": "stands with the head lowered",
    "eat": "stands eating, one hand raised to the mouth",
    "wave": "stands beckoning with a raised hand",
    "walk": "walks across the room",
    "jacket_a": "stands with both hands on the open jacket, about to take it off",
    "jacket_b": "stands with the jacket halfway off the shoulders",
    "roll": "stands rolling up a shirt sleeve",
    "carry": "stands holding a plastic bag of boxed meals",
    "sit_makeup": "sits at the make-up table touching up face powder, looking into a mirror just outside the frame",
    "sit_shoes": "sits on a stool, bending down to put on a shoe",
    "stand_rail": "stands at the clothes rail with one hand on a hanger",
    "reach": "stands with one arm held out in front",
    "sit_reach": "sits with one arm held out in front",
    "hold": "stands holding papers in both hands in front of the chest",
    "sit_hold": "sits holding papers in both hands in front of the chest",
    "phone_up": "stands holding a phone in one hand at waist height, not looking at it",
    "sit_phone_up": "sits holding a phone in one hand in front of the lap, not looking at it",
    "cover": "stands with the face covered by both hands",
    "sit_cover": "sits bent forward with the face buried in both hands",
    "wipe": "stands wiping the eyes with one hand",
    "sit_wipe": "sits wiping the eyes with one hand",
    "mic": "stands holding a microphone near the mouth in one hand",
    "sit_mic": "sits holding a microphone near the mouth in one hand",
    "belly": "stands slightly bent with both hands pressed to the stomach",
    "sit_belly": "sits slightly bent with both hands pressed to the stomach",
    "sit_wave": "sits gesturing with one raised hand",
    "sit_arms": "sits with the arms crossed over the chest",
    "fwd": "stands leaning the upper body forward",
    "sit_fwd": "sits leaning the upper body forward",
    "slam": "stands leaning forward with one palm slammed down flat on the desk",
    "slap": "stands with one arm swung across at face height, palm open",
    # 學校、銀行、辦公室、店面才有的
    "write_board": "stands writing on the blackboard with a raised arm",
    "lean_rail": "stands leaning on the railing with both hands, looking out",
    "rail_look": "stands leaning on the railing with both hands",
    "back_rail": "stands with the back against the railing, both hands resting on it",
    "look_l": "stands with arms at the sides",
    "look_r": "stands with arms at the sides",
    "wash": "stands bent slightly over the washbasin, washing the hands",
    "press": "stands at the machine, pressing a button with one hand",
    "counter": "stands at the counter with both forearms resting on it",
    "phone_ear": "stands talking on a phone held to the ear",
    "hold_box": "stands carrying a cardboard box in both arms",
    "reach_up": "stands reaching up with both hands to something on a high shelf",
    "arms": "stands with the arms folded",
    "bow": "stands bowing in apology with the head lowered",
    "hands_up": "stands with both hands raised in the air",
    "scan": "stands at the counter scanning the barcode on a parcel with a handheld scanner",
    "pour": "stands at the coffee machine, pouring milk from a small steel jug into a cup",
    "drink": "stands raising a cup to the lips",
    "db_hang": "stands holding a dumbbell in each hand, arms down at the sides",
    "db_curl": "stands lifting a dumbbell with one bent arm, the other arm down",
    "bar_back": "stands under the barbell, the bar resting across the upper back, both hands gripping it",
    "bar_grip": "stands facing the barbell on the rack, both hands gripping the bar",
    "sit_write": "sits at the desk with the head lowered, writing by hand",
    "sit_type": "sits at the desk typing on the keyboard",
    "sit_hands": "sits with both hands resting on the table",
    "sit_desk_l": "sits with both hands resting on the table",
    "sit_desk_r": "sits with both hands resting on the table",
    "sit_chin": "sits at the desk with the chin propped on one hand",
    "sit_nap": "sits slumped over the desk, the head resting on the folded arms",
    "sit_call": "sits at the desk talking on a phone held to the ear",
    "sit_cup": "sits at the table holding a cup in both hands",
    "sit_press": "sits upright on the bench, pressing two dumbbells up at shoulder height",
    "sit_curl": "sits on the bench lifting a dumbbell with one bent arm",
    "sit_rest": "sits leaning forward and catching the breath, both hands on the knees",
    "sit_turn": "sits with the upper body turned around, talking to someone behind",
}
# 手上有事、頭轉向旁邊：代號後面多 _l、_r，跟網頁的 PV.both 同一份。做的事一樣，臉朝哪邊由 facing() 寫
for _k in ("wave", "sit_wave", "stand_desk", "counter", "reach", "sit_reach", "hold", "sit_hold", "phone_up", "sit_phone_up", "mic", "sit_mic", "belly", "sit_belly", "fwd", "sit_fwd", "slam", "slap"):
    for _e, _s in (("_l", 1), ("_r", -1)):
        POSE[_k + _e], HEAD[_k + _e] = POSE[_k], (50 if _k.startswith("sit") else 60) * _s
# 沒有空景照片的時候，每個場景是什麼地方、三種燈光是什麼樣子（specs/ 的 lights）。"" 是整個場景，前面寫機位的是裡面另外一間
ROOM = {
    "SET01": {"": "a small television news studio with dark backdrop panels, a wall screen and an anchor desk with a thin top on an open metal frame",
              "F G": ("a cramped changing room next to a television studio, with a make-up table, a mirror with light bulbs along its sides, a round stool and a clothes rail",
                      {"L1": "The bulbs beside the mirror are on.", "L2": "The bulbs beside the mirror are on.", "L3": "The bulbs beside the mirror are off and only the ceiling tube is on."})},
    "SET11": {"": "a high school classroom in Taiwan with a green blackboard, a raised teaching platform, rows of wooden desks and a line of windows",
              "C2 F G": "the open corridor outside the classrooms of a high school in Taiwan, with a railing on one side and another school building across from it"},
    "SET12": {"": "a men's washroom in a school in Taiwan, with small wall tiles, a row of washbasins under a mirror and cubicle doors"},
    "SET13": {"": "a teachers' office in a school in Taiwan, with desks pushed together, low partitions, stacks of exam papers and metal cabinets"},
    "SET21": {"": "a small bank branch in Taiwan, with a service counter, numbered windows, rows of waiting chairs and a queue ticket machine",
              "E E2": "the cash machine corner by the entrance of a small bank branch in Taiwan", "G": "the washroom of a small bank branch in Taiwan, with one washbasin and a mirror"},
    "SET31": {"": "the open office of a small company in Taiwan, with desks, low partitions, stacks of paper and a suspended ceiling",
              "A A2 A3 H": "the reception of a small company in Taiwan, with a front desk, a sofa and a low table", "B": "a lift lobby on an office floor in Taiwan",
              "E E2 F": "the small office of a manager in a company in Taiwan, with one desk and blinds on the inside window", "G": "a cramped storage room with metal shelves and cardboard boxes"},
    "SET41": {"": "a narrow parcel pick-up shop in Taiwan, with a small counter, metal shelves packed with parcels and an orange stripe on the wall",
              "E": "the covered walkway in front of a narrow parcel pick-up shop in Taiwan", "F": "the back of a narrow parcel pick-up shop in Taiwan, with parcels on the floor and a small table with a round stool"},
    "SET51": {"": "a chain coffee shop in Taiwan, with a counter, a pastry case, an espresso machine, wooden tables, a long leather bench and a dark ceiling",
              "B B2": "the inside of the counter of a coffee shop in Taiwan, with an espresso machine, grinders and shelves of paper cups", "G G2": "a narrow staff room at the back of a coffee shop in Taiwan"},
    "SET61": {"": "the free weight area of a gym in Taiwan, with a mirrored wall, dumbbell racks, black rubber flooring and a dark open ceiling", "F": "the corridor outside a gym in Taiwan"},
    "SET71": {"": "a tiny old noodle shop in Taiwan with an open front, a stainless steel food cart, folding metal tables, plastic stools, plain wall tiles and no decoration",
              "D": "the covered walkway in front of a tiny old noodle shop in Taiwan, with one folding table and plastic stools", "G": "the washing-up corner at the back of a tiny old noodle shop in Taiwan, with a double steel sink and stacks of bowls",
              "I J K": ("the cramped and very dirty toilet of a tiny old noodle shop in Taiwan, with stained wall tiles, mould in the corners and a yellowed toilet",
                        {"L1": "The lamp is off and only dim daylight comes in through a small high window.", "L2": "One cold white tube is on.", "L3": "Only one small yellow bulb is on."}),
              "I2": ("the inside of the cramped and very dirty toilet of a tiny old noodle shop in Taiwan, facing its door, with stained wall tiles and mould on the plaster",
                     {"L1": "The lamp is off and only dim daylight comes in through a small high window.", "L2": "One cold white tube is on.", "L3": "Only one small yellow bulb is on."})},
}
LIGHT = {
    "SET01": {"L1": "The studio lights are on and the ceiling lights are off, so the faces are bright and the edges of the room are dark.", "L2": "One studio light is on at half power, mixed with ordinary ceiling tubes.",
              "L3": "The studio lights are off and only one ceiling tube by the door is on."},
    "SET11": {"L1": "Daylight comes in through the windows and the ceiling tubes are on.", "L2": "The ceiling tubes are off and low evening sun throws long shadows.", "L3": "It is night, the ceiling tubes are on and the windows are black."},
    "SET12": {"L1": "Daylight from a high window mixes with ceiling tubes and glares on the tiles.", "L2": "The lights are off and only dim evening light comes in.", "L3": "It is night and only one tube at the far end is on."},
    "SET13": {"L1": "Daylight comes in through the windows and the ceiling tubes are on.", "L2": "The ceiling tubes are off, one desk lamp is on and the last daylight is in the window.", "L3": "It is night, half of the ceiling tubes and one desk lamp are on."},
    "SET21": {"L1": "The ceiling panels are on and daylight comes in from the street.", "L2": "The shutter is down, the hall lights are off and only the lights behind the counter are on.", "L3": "It is the middle of the night, the hall is dark and light spills in from the cash machines."},
    "SET31": {"L1": "The ceiling panels are on and there is daylight in the windows.", "L2": "It is night, half of the ceiling panels are on and other office buildings are lit outside.", "L3": "It is night and almost everything is dark except for the exit sign and the lift lobby."},
    "SET41": {"L1": "The tubes are on and daylight comes in through the glass front.", "L2": "It is dark outside and all the tubes in the shop are on.", "L3": "The shutter is half down, the front lights are off and only one tube at the back is on."},
    "SET51": {"L1": "Daylight comes in through the big window and the pendant lamps are on.", "L2": "It is dark outside, the lamps inside are warm yellow and the window shows reflections.", "L3": "The seats are in the dark and only the lamps over the counter are on."},
    "SET61": {"L1": "Daylight comes in from the side and the long ceiling lights are on.", "L2": "It is dark outside, the long ceiling lights are on and the window shows reflections.", "L3": "Only two rows of lights are on and half of the room is dark."},
    "SET71": {"L1": "Daylight comes in through the open front and two ceiling tubes are on.", "L2": "It is dark outside, and the ceiling tubes and the bulbs over the food cart are on.", "L3": "The shutter is partly down, and only one ceiling tube and one bulb over the food cart are on."},
}
STUDIO = core.studio()
SIDE, CAMS = {m["id"] for m in STUDIO["marks"] if m.get("room")}, {c["id"]: c for c in STUDIO["cams"]}


def cap(s):
    return s[:1].upper() + s[1:]


def low(s):
    """接在句子中間的：第一個字母改小寫。T-shirt、ID 這種本來就要大寫的不動。"""
    return s if s[1:2] == "-" or s[1:2].isupper() else s[:1].lower() + s[1:]


def join(xs):
    return ", ".join(xs[:-1]) + " and " + xs[-1] if len(xs) > 1 else (xs[0] if xs else "")


def chinese(text):
    """台詞以外還有沒有中文（表示副導沒翻到）。"""
    return bool(re.search(r"[\u3400-\u9fff]", re.sub(r"<d>.*?</d>", "", text, flags=re.S)))

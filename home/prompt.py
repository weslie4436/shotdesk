# -*- coding: utf-8 -*-
"""把一個 cut 寫成影片模型看得懂的英文提示詞。

格式照 MiniMax 官方的寫法（首尾幀三段、參考圖六段）。你寫的中文動作由本地副導翻成英文；
副導不在就照用中文，並且記在 take 上，效果不好時才知道原因。
台詞不翻，原文放在 <d>[Chinese] …</d> 裡。
"""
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


def person(p, name=False):
    """一個人的樣子：只寫實際歲數，不寫「成熟」「年輕」這種會讓模型跑掉的字。沒填年齡就只寫成年（角色全是成年人），不能替他編一個數字，臉看圖就好。"""
    if not p:
        return "a person"
    noun = "man" if p.get("sex") == "M" else "woman"
    hair = R["hair"].get(p.get("hair") or "")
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


def outfit_of(lib, p):
    """他現在穿服裝庫的哪一套。沒挑就是 None。"""
    return next((w for w in lib.get("wardrobe") or [] if w.get("id") == (p or {}).get("dress")), None) if (p or {}).get("dress") else None


def suit_of(lib, scene, who):
    """在分鏡挑的：這個人這場從頭到尾穿服裝庫的哪一套。沒挑就是 None，照選角那邊的。"""
    k = (scene.get("wear") or {}).get(who)
    return next((w for w in lib.get("wardrobe") or [] if w.get("id") == k), None) if k else None


def traits(p, say, clad=False):
    """認人的特徵，和不能變的地方。clad 是穿什麼另外講了：裡面寫到衣服的那幾句就拿掉，不然換穿別套，兩件會打架。整句翻完才拿，你寫好的英文對照才對得上。"""
    out = []
    for text in ((p.get(k) or "").strip() for k in ("marks", "keep")):
        said = say(text).strip() if text else ""
        if clad and core.garb(text):
            part = re.split(r"([；;，,、。.\n]+)", said) + [""]                   # 一句、標點、一句、標點
            said = "".join(a + b for a, b in zip(part[::2], part[1::2]) if a.strip() and not core.garb(a)).strip(" ；;，,、。.\n")
        if said:
            out.append(cap(said).rstrip("。.") + ".")
    return " ".join(out)


GARMENT = "@ is only for the clothes%s. Copy the garments, their colours, fabric, length and shoes, and whatever is worn on the head or neck. Copy nothing else from that picture: not the body shape, not the height, not the hair, not anything held in the hands, not the person."


class Script:
    """一個 cut 的提示詞。clip 是 machine 算好的時間：head 前面要剪掉幾格、keep 留幾格、length 總共生幾格。"""
    hall = True                                                   # 在攝影棚拍。主播桌、副位那張椅子、更衣室只有那裡有

    def __init__(self, film, scene, i, lib, clip, say=None):
        self.film, self.scene, self.i, self.clip = film, scene, i, clip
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

    def cast(self):
        """要分得出誰是誰的那幾個人：靜圖看圖裡有誰，影片看整個 cut 有誰。"""
        return self.cut.get("who") or [] if self.here is None else self.here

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
        """同一個 cut 裡有別人的性別和髮型跟他一樣，就多一個分得出來的字，不然兩個都寫「長頭髮的女生」，不知道哪張臉是誰。差 3 公分以上講高矮，不然照出場順序。"""
        def look(w):
            p = self.people.get(w) or {}
            return p.get("sex") == "M", p.get("hair") or ""
        twins = [w for w in self.cast() if look(w) == look(pid)]
        if len(twins) < 2 or pid not in twins:
            return ""
        tall = [(self.people.get(w) or {}).get("height") or 0 for w in twins]
        if len(twins) == 2 and all(tall) and abs(tall[0] - tall[1]) >= 3:
            return "taller " if tall[twins.index(pid)] == max(tall) else "shorter "
        return ("first ", "second ", "third ", "other ")[min(twins.index(pid), 3)]

    def full(self, pid):
        """第一次提到一個人：歲數和頭髮都講。"""
        return "the " + self.apart(pid) + person(self.people.get(pid))

    def on(self, which):
        """這一刻（first 開頭、last 結尾）畫面裡有誰。排過站位就照站位，空的就是沒人；沒排過就是這個 cut 的人都在。
        開頭接著前一個 cut 的話，看前一個 cut 結尾有誰，因為那張圖就是他的尾幀。"""
        at = self.spots(which)
        return [w for w in self.cut.get("who") or [] if at is None or any(b.get("who") == w for b in at)]

    def spots(self, which):
        at, f = (self.cut.get("block") or {}).get(which), core.first_of(self.scene, self.i)
        return (f["prev"].get("block") or {}).get("last", at) if which == "first" and f["prev"] else at

    def moment(self, which):
        """這一刻在做什麼。首幀只寫到還沒進來的人出現之前，尾幀不寫已經走掉的人，不然圖裡會多畫一個人。"""
        act, here = self.cut.get("act") or "", self.on(which)
        away = [n for n in ((self.people.get(w) or {}).get("name") for w in self.cut.get("who") or [] if w not in here) if n]
        out = []
        for x in re.split(r"(?<=[。；！？!?;\n])|(?<=[\u3400-\u9fff）」])\s+", act):
            if any(n in x or (len(n) > 2 and n[-2:] in x) for n in away):           # 「林主播」在劇本裡常常只寫「主播」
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
                out.append("%s is not in view yet and %s." % (cap(self.who(w)), "comes into the frame during the shot" if w in b else "only passes through the frame during the shot"))
            elif w not in b:
                out.append("%s leaves the frame before the shot ends." % cap(self.who(w)))
        return out

    def short(self, pid):
        """第二次以後提到同一個人：畫面裡只有一個女的就說 the woman，不用每次重講一遍長相。"""
        if self.route != "fl" and pid in (self.cut.get("who") or []):
            return self.who(pid)
        p = self.people.get(pid) or {}
        same = [w for w in self.cast() if (self.people.get(w) or {}).get("sex") == p.get("sex")]
        noun = "man" if p.get("sex") == "M" else "woman"
        if pid not in self.cast():                            # 不在畫面裡的人，不要跟畫面裡的混在一起
            return ("another " if same else "a ") + noun
        if len(same) < 2:
            return "the " + noun
        return "the %s%s with %s" % (self.apart(pid), noun, R["hair"].get(p.get("hair") or "", "short hair"))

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
            off = (l.get("face") or "cam").startswith("off")
            if l["kind"] == "breath":
                if not off:
                    act = breath(l.get("text"))["en"]
                    him = self.people.get(l.get("who"), {}).get("sex") == "M"
                    out.append("%s %s." % (cap(self.speaker(l)[0]), act.replace("her", "his") if him else act))
                continue
            if off and self.lock and not self.cut.get("hear"):
                continue
            text, cut_a, cut_b = heard(l, self.t0, self.t1)
            if not text:
                continue
            who, new = self.speaker(l)
            if core.lead(l) and not off and l["at"] >= self.t0 - 0.05:
                out.append("%s %s, then starts speaking." % (cap(who), breath(l["lead"])["en"]))
            how = HOW.get(l.get("how") or "chat", HOW["chat"])["en"]
            face = FACE.get(l.get("face") or "cam", FACE["cam"])["en"]
            words = "<d>[Chinese] %s%s</d>" % (text, "<cutoff>" if cut_b else "")
            if off:
                out.append("%s says %s in %s: %s The on-screen person's lips stay closed." % (cap(who), face, how, words))
            else:
                out.append("%s %s and %s in %s: %s" % (cap(who), face, "keeps speaking" if cut_a else "says", how, words))
        return out

    def body(self):
        c = self.cut
        act = self.en(c.get("act"))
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
        empty, on, off = "nobody in view" if self.cut.get("who") else "the scene", self.on("first"), self.on("last")
        people = join([self.full(w) for w in on]) or empty
        still = "the scene, with nobody in view," if self.cut.get("who") else "the scene"
        land = "%s settle%s into the pose, position and framing established by Picture 2%s" % (cap(join([self.short(w) for w in off]) or still), "" if len(off) > 1 else "s", " and %s it until the video ends." % ("hold" if len(off) > 1 else "holds") if c["hold"] else ".")
        return "\n\n".join([
            "How the reference pictures align with the target video — Picture 1 (from Shot 1) aligns with the 0.00-second mark of the target video; "
            "Picture 2 (from Shot 1) aligns with the %.2f-second mark of the target video." % when,
            "integrated_multimodal_description: [Shot 1] %s The shot begins in the framing established by Picture 1 with %s. %s %s" % (self.style(), people, " ".join(self.comings() + self.body()), land),
            "overall_soundscape: " + self.sound(),
            "non_diegetic_music: N/A"])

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
    def still(self, which, layout=None, before=None, real=False, most=6, room=False):
        """靜圖的提示詞和要給它看的圖。回傳 (提示詞, [圖的編號])。most 是那顆模型一次看得懂幾張，多的從最不要緊的開始拿掉，改用寫的。
        layout 是站位灰模（只抄構圖、站哪裡、多高、什麼姿勢）；real 是那張圖的背景已經是攝影棚的空景圖，只有人是灰模；before 是這個 cut 已經選好的首幀，出尾幀時照著它改，衣服和場景才不會跑。
        room 是只畫人站的地方、背景蓋回空景原圖（home/room.py），空景就不用再給它看一次。"""
        c, lead = self.cut, (self.cut.get("who") or [None])[0]
        who = self.here = self.on(which)[:3]
        refs, some = c.get("refs") or {}, []

        def add(rank, mid, words):
            some.append((rank, mid, words))
        name = {w: self.full(w) for w in who}
        add(0, before, "@ is the opening frame of this same shot. Keep the same people, faces, hair, clothes, room, furniture, light, lens and camera position.")
        add(0, layout, "@ is the real room with grey mannequins standing in for the people. Keep the room, its furniture, its light and the camera angle exactly as they are. Replace every mannequin with the real person described below, "
                    "at the same position, size, pose and direction, standing or sitting naturally in the room with correct contact shadows." + self.spare(which) if self.photo or real else
            "@ is a grey mannequin layout. Copy its camera angle, framing, and the position, size and pose of each figure. Turn every mannequin into the real person described below and every grey surface into the real room.")
        about, bodies, had = [], {}, self.on("first") if before else []      # had：首幀上已經有的人，照那張抄就好。中間才走進來的，首幀上沒有他，身體和衣服要另外給
        for w in who:
            p = self.people.get(w) or {}                    # 你指定的臉和全身是主角的，別人用自己的
            face, (body, own) = (refs.get("face") if w == lead else None) or face_of(p), self.dressed(w, refs.get("body") if w == lead else None)
            add(1, face, "@ shows the face of %s. Keep this exact face, age, skin and hair." % name[w])
            for k, (mid, words) in enumerate(sides(p, name[w]) if w not in had else ()):      # 位子不夠就先拿掉這兩張。首幀上有的人照首幀，不再多給
                add(5 + k, mid, words)
            if w not in had and body and not own:
                add(3, body, "@ shows the body and clothes of %s. Keep this build and these clothes." % name[w])
            elif w not in had:                       # 身材還沒定案：不拿雲端那張身體來湊，照你調的體型和挑的衣服寫。定案了、這場換一套的：全身照只看身材
                add(4, body, "@ shows the body of %s. Keep this build and height, but not these clothes." % name[w])
                add(3, (own or {}).get("img"), GARMENT % (" of " + name[w]))
            bodies[w] = (p, body, own)
        if not before and not room:                  # 站位灰模的背景如果已經是真的那個房間，空景圖最不要緊，位子不夠先拿掉它，留給臉
            add(7 if layout and (self.photo or real) else 2, refs.get("plate"), "@ is the empty room. Keep its walls, furniture, objects and light.")
        pics, say = fewer(some, most)
        for w, (p, body, own) in bodies.items():
            mark = traits(p, self.en, w in had or body in pics or own or self.wears(w))
            if mark:
                about.append("%s: %s" % (cap(self.short(w)), mark))
            if w not in had and (own or not body or body not in pics):
                about += ["%s: %s." % (cap(self.short(w)), shape(p))] if shape(p) and not (body and body in pics) else []
                wear = self.wears(w) or ("" if (own or {}).get("img") in pics else (own or {}).get("text"))
                about += ["%s wears %s." % (cap(self.short(w)), low(self.en(wear)).rstrip("。."))] if wear else []
        pose = self.posed(which, self.short, who)
        tall = [(self.people.get(w) or {}).get("height") for w in who]
        if len(who) > 1 and all(tall) and max(tall) - min(tall) >= 4:
            pose.append(cap(join(["%s is %d cm tall" % (self.short(w), t) for w, t in zip(who, tall)])) + "; the height difference is clearly visible.")
        act = self.en(self.moment(which))
        if act:
            pose.append(("The moment this begins: %s." if which == "first" else "The moment right after this has happened: %s.") % act)
        said = [l for l in core.lines_in(self.scene.get("lines"), c["in"], c["out"]) if l["kind"] == "say" and l.get("who") in who and not (l.get("face") or "cam").startswith("off")]
        if said:                                       # 開頭看第一句是誰、臉朝哪，結尾看最後一句
            l = said[0 if which == "first" else -1]
            pose.append("%s %s." % (cap(self.short(l["who"])), FACE.get(l.get("face") or "cam", FACE["cam"])["en"]))
        if self.en(c.get("note")):
            pose.append("Framing: %s." % self.en(c.get("note")))
        nobody = "Nobody %sis in the picture." % ("else " if who else "") if len(who) < len(c.get("who") or []) and len(self.on(which)) == len(who) else ""
        note = self.en((self.film.get("look") or {}).get("note"))
        self.here = None
        return " ".join([R["look"]["still"]] + ([note + "."] if note else []) + say + (["In the picture: " + join(list(name.values())) + "."] if name else []) + ([nobody] if nobody else []) + about + pose
                        + [x for x in (open_desk(c, not self.hall),) if x] + ["Screens, papers and signs are blank."]), pics

    def faces(self, which):
        """這張圖看得到誰的臉：[人]，還有他們從左到右怎麼排（不知道就是 None）。背對鏡頭的不算。出好圖要比臉、把臉換回本人的時候用，見 heads.py。"""
        at = {b.get("who"): b for b in self.spots(which) or []}
        who = [w for w in self.on(which)[:3] if w in self.people and at.get(w, {}).get("turn") != "back"]
        x = [(self.across(at.get(w) or {}), w) for w in who]
        row = sorted(x) if x and all(v is not None for v, _ in x) else []
        return [self.people[w] for w in who], [w for _, w in row] if row and all(b[0] - a[0] > 0.08 for a, b in zip(row, row[1:])) else None      # 一前一後差不多在同一條線上，誰左誰右說不準

    def across(self, b):
        """他在畫面上偏左還是偏右，愈右邊數字愈大。自己拍的空景寫在站位裡；照尺寸蓋的場景，拿站位點和機位算。不知道就是 None。"""
        if isinstance(b.get("x"), (int, float)):
            return b["x"]
        S = {} if self.photo else core.set_of(self.scene.get("place"))
        m, c = next((m["at"] for m in S.get("marks") or [] if m["id"] == b.get("mark")), None), next((c for c in S.get("cams") or [] if c["id"] == (self.cut.get("cam") or "A")), None)
        if not m or not c:
            return None
        (px, py), (lx, ly) = c["pos"][:2], c["look"][:2]
        far = (m[0] - px) * (lx - px) + (m[1] - py) * (ly - py)
        return ((m[0] - px) * (ly - py) - (m[1] - py) * (lx - px)) / far if far > 0 else None      # 在鏡頭後面的不算

    def posed(self, which, name, who):
        """站位板上每個人的姿勢，一人一句。兩個人派在同一個位置，站著的那個是在另一個旁邊半步（灰模也是這樣畫，見 app/previz.js 的 PV.aside）。"""
        l = [b for b in (self.cut.get("block") or {}).get(which) or [] if b.get("who") in who and stance(b, self.hall)]
        at, by = {}, {}
        for b in sorted(l, key=lambda b: not (b.get("pose") or "").startswith("sit")):
            if b.get("mark") and "x" not in b:
                by[b["who"]] = at.get(b["mark"])
                at.setdefault(b["mark"], b["who"])
        return ["%s %s%s." % (cap(name(b["who"])), stance(b, self.hall), ", right next to " + name(by[b["who"]]) if by.get(b["who"]) else "") for b in l]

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

    def spare(self, which):
        """副位的椅子不在空景圖裡，圖上那張是灰模，也要講。沒特別擺的話，第二個人就是坐副位（跟 app/data.js 的 SD.fitPeople 一樣）。更衣室沒有副位。"""
        cam, at = self.cut.get("cam") or "A", (self.cut.get("block") or {}).get(which)
        if not self.hall or CAMS.get(cam, {}).get("room"):
            return ""
        sat = len(self.cut.get("who") or []) > 1 if at is None else any(b.get("mark") == "seat2" and (b.get("pose") or "").startswith("sit") for b in at)
        return " The plain grey chair under the second mannequin is a stand-in as well: make it the same black mesh office chair as the one at the desk." if sat and not self.photo else ""

    def places(self):
        """看參考圖的拍法沒有首幀可以照，站位要寫進去。"""
        out = self.posed("first", self.who, self.cut.get("who") or [])
        if out and open_desk(self.cut, not self.hall):
            out.append(open_desk(self.cut, not self.hall))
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
        if x[1] and x[1] not in seen:
            seen.add(x[1])
            once.append(x)
    left = [once[k] for k in sorted(sorted(range(len(once)), key=lambda k: (once[k][0], k))[:most])]
    return [m for _, m, _ in left], [words.replace("@", "Image %d" % (k + 1)) for k, (_, _, words) in enumerate(left)]


def cast(p, view, text="", layout=None, say=None, wear=None, most=6):
    """在本地重新出這個人的一個角度、一個表情或一種衣服狀態。回傳 (提示詞, [要給它看的圖])。wear 是服裝庫的那一套：只抄衣服，不抄身材和人。
    雲端的全身照不拿來用：那邊每個人都往同一個身材靠，拿來參考就白調了。在本地挑過的正面，才拿去出側面和背面。"""
    say, img, some = say or (lambda t: t), p.get("img") or {}, []
    name, man, body, dress = "the " + person(p), p.get("sex") == "M", view.startswith("view_"), view == "outfit"
    own = img.get("view_front") if dress or (body and p.get("local") and view != "view_front") else None
    head, face = face_of(p), face_of(p, ("anchor_face", "anchor_head", "face_front"))

    def add(rank, mid, words):
        some.append((rank, mid, words))
    if own:
        add(0, own, "@ shows %s from head to shoes. Keep the same body%s." % (name, ", height and build, but take off these clothes and dress the person as described below" if dress and wear else " and the same clothes" + (" except for the change described below" if dress else "")))
    if body:
        add(0, layout, "@ is a grey mannequin with the exact body of this person. Copy its head-to-body ratio, shoulder width, chest, waist, hips, leg length, posture, direction and size in the frame. "
                    "Ignore the clothes of the mannequin. Do not make the body slimmer, taller or more model-like than it is.")
    for k, mid in enumerate([head, img.get("face_side") if view == "view_side" else None] if body or dress else [face, head]):
        add(3 if k else 1, mid, "@ shows the head of %s. Keep this exact face, age, skin and hair." % name)
    for k, (mid, words) in enumerate(sides(p, name, view) if view != "view_back" else ()):
        add(5 + k, mid, words)
    if wear and (dress or body and not own):
        add(2, wear.get("img"), GARMENT % "")
    pics, out = fewer(some, most)

    end = ["In the picture: %s. %s" % (name, "The same framing and pose as Image 1." if dress else VIEW.get(view, "Head and shoulders, facing the camera."))]
    if view == "anchor_head":                    # 手上那張太小才會請機器出：講明要清楚，不然會連糊的一起抄
        end.append("Image 1 is small and soft. The new picture is sharp, with natural skin texture, and it is unmistakably the same person.")
    if (body or dress) and shape(p):
        end.append("The body: %s." % shape(p))
    if body and not own:
        now = p.get("wear") or (wear or {}).get("text")
        end.append("%s clothes: %s." % ("His" if man else "Her", say(now).rstrip("。.") if now else "exactly the ones in the clothes picture" if wear else "plain everyday clothes that fit an ordinary person"))
    if dress and wear and wear.get("text"):
        end.append("The new clothes: %s." % say(wear["text"]).rstrip("。."))
    if text:
        end.append(("The clothes right now: %s. Everything else stays the same." if dress else "The expression: %s.") % say(text).rstrip("。."))
    mark = traits(p, say, own or wear or p.get("wear"))
    if mark:
        end.append("Distinctive marks: %s" % mark)
    if p.get("age"):
        end.append("%s looks exactly %d years old, not older and not younger." % ("He" if man else "She", p["age"]))
    return " ".join([CAST] + out + end + ["Nobody else is in the picture. No text."]), pics


def stance(b, hall=True):
    """站位板的一個人 → 英文。自己拍的場景多一個「朝哪邊」；在更衣室，桌子就是化妝台。hall：在攝影棚，別的場景也有叫同樣名字的站位。"""
    words, turn = POSE.get(b.get("pose") or "", ""), next((t["en"] for t in R["turns"] if t["key"] == b.get("turn")), "")
    if hall and b.get("mark") in SIDE:
        words = words.replace("at the desk facing the camera", "at the make-up table").replace("the desk", "the make-up table")
    return ", ".join(x for x in (words, turn) if x) if words else ""


def open_desk(cut, away):
    """主播桌底下是空的。拍得到腿的機位要講，不然模型會自己補一片板子把腿遮起來。away：不在攝影棚。"""
    cam = CAMS.get(cut.get("cam") or "A", {})
    return "" if away or not cam.get("legs") else "The desk is a thin top on an open metal frame with nothing in front of it, so the legs and shoes of the person sitting there are visible under it."


# 站位板的姿勢（app/previz.js 和 app/sets.js 的 POSE）換成英文。左右是畫面的左右
POSE = {
    "sit": "sits with the hands resting on the thighs",
    "lean_in": "bends down from the side until the mouth is next to the other person's ear",
    "sit_phone": "sits looking down at a phone held in both hands",
    "sit_eat": "sits eating, one hand raised to the mouth",
    "stand_phone": "stands looking down at a phone held in one hand",
    "sit_read": "sits at the desk facing the camera, hands resting on the script",
    "sit_down": "sits at the desk with head lowered, reading the script",
    "sit_left": "sits at the desk with the head turned to the left of the frame",
    "sit_right": "sits at the desk with the head turned to the right of the frame",
    "sit_sip": "sits at the desk raising a cup to the lips",
    "sit_back": "sits leaning back in the chair",
    "sit_collar": "sits with head lowered, both hands at the collar undoing a clip-on microphone",
    "sit_roll": "sits rolling up a shirt sleeve",
    "stand": "stands with arms at the sides",
    "stand_desk": "stands leaning on the desk with both hands",
    "stand_paper": "stands gathering the papers with both hands",
    "stand_talk": "stands and talks with one hand slightly raised",
    "wave": "stands beckoning with a raised hand",
    "walk": "walks across the room",
    "jacket_a": "stands with both hands on the open jacket, about to take it off",
    "jacket_b": "stands with the jacket halfway off the shoulders",
    "roll": "stands rolling up a shirt sleeve",
    "carry": "stands holding a plastic bag of boxed meals",
    "sit_makeup": "sits at the make-up table touching up face powder, looking into a mirror just outside the frame",
    "sit_shoes": "sits on a stool, bending down to put on a shoe",
    "stand_rail": "stands at the clothes rail with one hand on a hanger",
    # 學校、銀行、辦公室才有的。這裡的左右是那個人自己的左右
    "write_board": "stands writing on the blackboard with a raised arm",
    "lean_rail": "stands leaning on the railing with both hands, looking out",
    "rail_look": "stands leaning on the railing, the head turned to the person alongside",
    "back_rail": "stands with the back against the railing, both hands resting on it",
    "look_l": "stands with the head turned over the left shoulder",
    "look_r": "stands with the head turned over the right shoulder",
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
    "sit_chin": "sits at the desk with the chin propped on one hand",
    "sit_nap": "sits slumped over the desk, the head resting on the folded arms",
    "sit_call": "sits at the desk talking on a phone held to the ear",
    "sit_cup": "sits at the table holding a cup in both hands",
    "sit_press": "sits upright on the bench, pressing two dumbbells up at shoulder height",
    "sit_curl": "sits on the bench lifting a dumbbell with one bent arm",
    "sit_rest": "sits leaning forward and catching the breath, both hands on the knees",
    "sit_turn": "sits with the upper body turned around, talking to someone behind",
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

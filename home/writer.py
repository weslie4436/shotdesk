# -*- coding: utf-8 -*-
"""本地副導（Ollama 跑的 Gemma）。做兩件事：

  1. 把你隨口講的一場戲寫成劇本格式
  2. 把中文的動作翻成影片模型看得懂的英文，翻過的會記住，不會每晚重翻

它跟影片模型搶同一張顯示卡，所以整晚的翻譯一次做完就卸掉，再開始拍。
"""
import hashlib
import json
import math
import os
import re
import subprocess

import core
import craft
import machine
import models
import proc

R = core.R

SCRIPT = """你是台灣短片的副導。導演只講一個想法，剩下的你補齊：機器架在哪、畫面裡有什麼、誰從哪裡走到哪裡、台詞怎麼接、停在哪裡。寫好導演會看、會改，所以每一行都要具體，拍得出來。
導演講到的事每一件都要拍到，故事不要換掉。他沒講的你決定。

導演的品味，每一場都照做，他這次另外講的優先：
{taste}

{cast_line}只有這幾種行，一行一件事，前後不要加說明：
{lens_line}△ 動作和走位。
名字：台詞
名字（語氣，方向）：台詞
（停 1 秒）或（吸一口氣）或（嘆一口氣）

{where}

平常講話就寫「名字：台詞」，大部分的句子都是這樣，每一句都演會很假。整場只挑情緒最重的兩、三句，在名字後面加括號，從這些挑：{how}。都不像的，自己用兩到六個字寫聽起來怎樣。{air}
方向只有：轉頭向左、轉頭向右、低頭、背對、畫面外左邊、畫面外右邊。看著對方講話不用寫{straight}。
搶話、打斷別人的那句，括號裡加「打斷」。

規矩：
{lens_rule}- 動作只寫鏡頭拍得到的：手在做什麼、眼睛看哪裡、碰到什麼東西。不寫心情，不寫比喻，不寫旁白。
- 台詞是台灣人平常講話的樣子，一句不超過 25 個字，會講一半、會沒人接、會停一下再講。
- 演員的名字是代號，寫在冒號前面和動作裡。台詞裡要叫人，就叫職稱，或「欸」；叫輩分要看兩個人差幾歲。
- 話講到一半被打斷，句尾寫「……」。{scene}要演的東西直接寫進台詞：結巴寫「我……我沒有」，乾笑寫「哈哈」，忍痛就把句子拆短。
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


SEATS = """你是台灣短片的副導。人派好了，機器也架好了，現在只做一件事：替每個人分位子。不要寫劇本，不要解釋。
一個人一行，名字和位子都照抄，從這三種寫法挑一種：
名字：坐在位子
名字：站在位子
名字：從門口走到位子

- 一開始就在場的寫「坐在」或「站在」。戲到一半才從外面進來的那個，寫「從……走到……」。
- 一個位子一個人。從外面進來、走到誰旁邊的，就寫那個人的位子。
- 聽課、等候、吃東西、辦公的坐著，挑可以坐的。上課、服務、走動做事的站著。
- 同一群的人（學生、客人、同事）挑同一台機器一次拍得到的，開場才看得出誰在哪裡。
- 要傳東西、碰到彼此的，挑伸手碰得到的兩個位子。"""


REACH = 1.6      # 兩個人離這麼近（公尺），伸手就碰得到。隔一張桌子、一個櫃檯也算
ONAIR = re.compile("主播|記者|播報|新聞|連線|開播|播出|攝影棚")
LIVE = re.compile("播報|連線|開播|播出|攝影棚|唸稿|讀稿")      # 在別的地方：主播去銀行辦事不是在播報，行員更不會用播報的語氣講話
OFFAIR = re.compile("下播|播完|收播|收工|卸妝|(播報|連線|直播)(結束|完)")      # 新聞播完了，人在攝影棚也是平常講話。真的跑過：下播之後聊收視率，她還用播報腔問「是哪個時段跌最慘的？」

# 別的地方寫好的劇本貼進來，會有這幾種。認法跟 app/core.js 一樣
ASIDE = re.compile(r"^\s*(?:場景|時間|地點|人物|備註|場次|日|夜|內|外)\s*[：:]")      # 抬頭和備註，不是台詞
MIND = re.compile(r"旁白|畫外音|內心|心聲|心裡|心想|暗想|獨白|(?<![A-Za-z])(?:OS|VO)(?![A-Za-z])|(?<![A-Za-z])V\.O", re.I)      # 寫在括號裡：聽得到，嘴巴不動
NOBODY = re.compile("旁白|口白|畫外音")                       # 寫在冒號前面：沒有這個人
INNER = re.compile(r"旁白|口白|畫外音|獨白|心聲|內心話|心裡的?(?:話|聲音)|(?<![A-Za-z])(?:OS|VO)(?![A-Za-z])|(?<![A-Za-z])V\.O", re.I)      # 想法裡講到要有這種聲音。「她心裡很慌」不是
LOOSE = re.compile("[「『][^「」『』]+[」』]")                # 整行只有引號：沒寫是誰講的
# 拍片的人講的大小，這裡沒有叫這個名字的機位，就找拍起來最像的
SIZE = re.compile(r"(?:(?:臉部|手部|面部|局部|桌面)?大?特寫|中?近景|中景|中遠景|大?全景|大?遠景|半身|胸上|全身|過肩(?:鏡頭)?|反打|俯拍|俯視|空鏡(?:頭)?|建立鏡頭|側拍|E?CU|MCU|MS|MLS|LS|WS|ELS|OTS|CLOSE[- ]?UP)", re.I)
SIZES = (("特寫|近景|半身|胸上|CU$|CLOSE", "半身"), ("全景|遠景|全身|空鏡|建立|LS$|WS$", "全景|整間"), ("過肩|反打|OTS", "反打|肩後"), ("側", "側"), ("俯", "往下看"))

CLOSE = re.compile(r"\s*(?:大?特寫|E?CU|CLOSE[- ]?UP)(?=$|[，,。\s])", re.I)      # 只寫「特寫」：臉還是手，看後面寫什麼
NOHAND = re.compile("手持|對手(?![機上裡])|[歌助選新高水兇殺幫]手(?![機上裡])|分手|住手|手忙腳亂|手足無措|指[導責示望揮]|桌[前邊旁]|包[圍容括含]")      # 有「手」「桌」，可是不是在拍手和東西
HAND, FACE = re.compile("手|指|稿|紙|桌|筆|杯|鍵盤|螢幕|信封|錢|證件|袋|盒|包"), re.compile("臉|表情|眼|嘴|淚|眉|笑|哭|抬頭|低頭|看|盯|瞪|愣|[：:]")

# 平常怎麼講鏡頭：「特寫她的手」「從她後面拍」「同上」，換成拍片的人講的大小。跟 app/core.js 的 plain 一樣，表在 rules.js 的 lens
FRAMES = [(re.compile(x["say"]), x["as"]) for x in R["lens"]]
FROMWHERE = re.compile("^(從.{2,}?)(?:往.{1,3})?[拍看照](?:過去|過來|進來|進去|出去)?$")
ROLL = re.compile("^(鏡頭|機器|運鏡|慢慢|緩緩|輕輕|稍微|微微|一直)+")


def frame(x):
    return next((to for word, to in FRAMES if word.search(x)), "")


class Place:
    """這場戲在哪裡拍：機器能架在哪、每個機位拍得到哪些位置。副導只能從這裡挑，網頁才排得出來。
    place 是選角庫裡的場景，spec 是照尺寸蓋好的那份規格（自己拍的空景沒有），sees 是網頁算好的 {機位: [位置]}，
    half 是裡面看不到臉的那些（只拍得到身體或手）；tiny 是臉太小、back 是背對鏡頭的，拍得到人，看不到表情。"""

    def __init__(self, place=None, spec=None, sees=None, light="", half=None, tiny=None, back=None):
        self.name = (place or {}).get("name") or (spec or {}).get("name") or ""
        self.cams = [c for c in ((spec or {}).get("cams") if spec else (place or {}).get("cams")) or [] if c.get("name")]
        self.photo, self.light, self.marks = not spec, light, {}
        self.air = not place and not spec or (spec or {}).get("id") == "SET01" or bool(ONAIR.search(self.name))      # 在攝影棚，會有人對著鏡頭唸稿。沒說在哪就是攝影棚
        for m in (spec or {}).get("marks") or []:
            self.marks[m["id"]] = re.split("[，,]", m["name"])[0]
        self.sit = {self.marks[m["id"]] for m in (spec or {}).get("marks") or [] if m.get("sit")}
        self.room = {self.marks[m["id"]]: m.get("room") or "" for m in (spec or {}).get("marks") or []}
        self.at = {}                                # 每個位置在地上的哪裡（公尺）。同一個名字有兩個點的都記
        for m in (spec or {}).get("marks") or []:
            self.at.setdefault(self.marks[m["id"]], []).append(m.get("at"))
        self.sees, self.half, self.tiny, self.back = ({c["id"]: list(dict.fromkeys(self.marks[m] for m in (t or {}).get(c["id"]) or [] if m in self.marks)) for c in self.cams} for t in (sees, half, tiny, back))
        if not any(self.sees.values()):              # 換過場景，表對不上了：不講哪裡拍得到，也不挑這個錯
            self.sees = {}

    def cam(self, text, after=""):
        """劇本寫的機位是哪一個。寬鬆的程度跟網頁一樣（app/core.js 的 lensOf）。after 是這個鏡頭接下來那幾行。"""
        big = CLOSE.match(text)
        if big:
            hand, face = (w.search(NOHAND.sub("", text[big.end():] + after)) for w in (HAND, FACE))
            if not hand or (face and face.start() < hand.start()):
                text = "臉部特寫" + text[big.end():]
        parts, rest, moved = [x.strip() for x in re.split("[，,、；;]", text.strip().split("。")[0]) if x.strip()], [], False
        for head in parts[:2]:
            ab = re.match(r"^(?:機位|鏡位)?\s*([A-Za-z]\d?)\s*(?:機位|鏡位|機)?$", head)
            same = [c for c in self.cams if c["name"] == head or (ab and c["id"] == ab.group(1).upper())]
            held = same or sorted((c for c in self.cams if c["name"] in head), key=lambda c: -len(c["name"])) or sorted((c for c in self.cams if len(head) > 1 and head in c["name"]), key=lambda c: len(c["name"]))
            if held:
                return held[0]
            at, size = FROMWHERE.match(head), frame(head)
            for word in (at and at.group(1), size):
                like = sorted((c for c in self.cams if word and word in c["name"]), key=lambda c: len(c["name"]))
                if like:
                    return like[0]
        for x in parts if self.cams else ():                                      # 「手持，近景」：運鏡先拿掉，再看大小
            if not moved and len(x) < 9 and re.sub("^推[到向往]", "推近", ROLL.sub("", x)).startswith(tuple(w for m in R["moves"] for w in m.get("words") or [])):
                moved = True
            else:
                rest.append(x)
        for x in filter(SIZE.fullmatch, (frame(x) or x for x in rest[:2])):
            if re.fullmatch("中景|MS|MLS|中遠景", x, re.I):
                return self.cams[0]
            hit = next((name for word, name in SIZES if re.search(word, x, re.I)), None)
            like = [c for c in self.cams if hit and re.search(hit, c["name"])]
            if like:
                return like[0]
        return None

    def menu(self, told="", most=6):
        """這裡可以怎麼擺：一台機器兩張臉都看得到，兩台一來一回，或一張臉加一個背影。程式先算好，副導挑號碼就好，不會挑到拍不到人的。
        回傳 [(講給它聽的, [機位], [人能待的位置])]，跟想法有關的在前面。"""
        out, words = [], craft.pairs(told) - craft.pairs(self.name)      # 「咖啡店」整間都是，不能拿來挑
        for k, c in enumerate(self.cams if any(self.sees.values()) else ()):
            a, m = self.clear(c), re.search("跟「([^」]+)」一來一", c.get("use") or "")
            d = next((x for x in self.cams if m and x["name"] == m.group(1)), None)
            rest = [n for n in self.sees[c["id"]] if n not in a]
            if len(a) > 1:
                kind, cams, at, tip = 0, [c], a, "一台機器，兩個人的臉都看得到"
            elif d and a and self.clear(d):
                if [d, c] in [x[2] for x in out]:
                    continue
                kind, cams, at, tip = 1, [c, d], list(dict.fromkeys(a[:1] + self.clear(d)[:1])), "兩台一來一回，各拍一個人的臉"
            elif a and rest:
                kind, cams, at, tip = 2, [c], a + rest[:2], "看得到%s的臉，%s只拍到背影或身體" % (self.there(a[0]), self.there(rest[0]))
            else:
                continue
            near = 2 * len(words & craft.pairs(" ".join([c["name"] for c in cams] + at))) + len(words & craft.pairs(" ".join(c.get("use") or "" for c in cams)))
            out.append((-near, kind, cams, at, "%s（%s）：%s。人在：%s。" % ("＋".join(c["name"] for c in cams), re.split("[。，]", c.get("use") or "拍兩個人")[0], tip, "、".join(map(self.there, at)))))
        near = (self.close(words) or [x for x in out if self.gap(*x[3][:2]) <= REACH]) if craft.TOUCH.search(craft.CALM.sub("", told)) else []
        mine = lambda l: [x for x in l if any(c["name"] in told for c in x[2])]      # noqa: E731  導演直接講了機位，就照他的
        out = mine(near) or mine(out) or near or out
        return [(x[4], x[2], x[3]) for x in sorted(out, key=lambda x: x[:2])][:most]

    def gap(self, a, b):
        """這兩個位置隔幾公尺。沒有尺寸的（自己拍的空景）當作碰得到。"""
        return min((math.hypot(p[0] - q[0], p[1] - q[1]) for p in self.at.get(a) or () for q in self.at.get(b) or () if p and q), default=0)

    def close(self, words):
        """要動手的戲：兩個人站的地方伸手就碰得到，而且有一台機器兩個人都拍得清楚。再配一台看得到另一張臉的，打到那一下才切得過去。格式跟 menu 裡面的一樣。"""
        out, names = [], list(dict.fromkeys(self.marks.values()))
        face = lambda c, at: "看得到%s的臉" % "、".join(self.there(n) for n in at if n in self.clear(c))      # noqa: E731
        for a, b in ((a, b) for i, a in enumerate(names) for b in names[i + 1:] if 0.45 < self.gap(a, b) <= REACH):      # 更近的是同一張椅子，坐不下兩個人
            both = [c for c in self.cams if {a, b} <= set(self.sees.get(c["id"]) or []) - set(self.tiny[c["id"]]) and {a, b} & set(self.clear(c))]
            if not both:
                continue
            c = max(both, key=lambda c: len({a, b} & set(self.clear(c))))
            seen = [n for n in (a, b) if n in self.clear(c)]
            at = seen + [n for n in (a, b) if n not in seen]
            d = max((d for d in self.cams if d is not c and {a, b} & set(self.clear(d))), key=lambda d: (len({a, b} & set(self.clear(d)) - set(seen)), d in both), default=None)
            cams = [c, d] if d else [c]
            near = 2 * len(words & craft.pairs(" ".join([c["name"] for c in cams] + at))) + len(words & craft.pairs(" ".join(c.get("use") or "" for c in cams)))
            out.append((-near, self.gap(a, b) + (0 if d else 1), cams, at, "%s：兩個人伸手就碰得到。%s兩個人都拍得到，%s%s。人在：%s。" % (
                "＋".join(c["name"] for c in cams), c["name"], face(c, at), "；%s%s" % (d["name"], face(d, at)) if d else "", "、".join(map(self.there, at)))))
        return out

    @staticmethod
    def picked(text, menu):
        """它寫的號碼或名字是選單上哪一個。看不懂就用第一個，那個跟想法最有關。"""
        hit = [m for m in menu if all(c["name"] in (text or "") for c in m[1])]
        n = re.search(r"\d+", text or "")
        return max(hit, key=lambda m: len(m[1])) if hit else menu[int(n.group(0)) - 1] if n and 0 < int(n.group(0)) <= len(menu) else menu[0] if menu else None

    def doors(self, at):
        """人從哪裡走進來：門口、走道那種地方，不在 at 裡的。真的是門的先，有機器拍得到他進門的先（真的跑過：教室第一個找到「走道上」，老師就從教室中間冒出來）。"""
        out = [n for n in dict.fromkeys(self.marks.values()) if n not in at and re.search("門口|走道|出入口|電梯|騎樓|人行道|入口", n)]
        return sorted(out, key=lambda n: (self.room[n] != self.room.get(at[0], "") if at else 0, not re.search("門口|出入口|電梯|入口", n), not any(n in self.clear(c) for c in self.cams)))[:3]

    # ------------------------------------------------------------ 人比位子多：先替每個人分位子
    def choices(self, pick):
        """分位子的時候給它挑的。回傳 (講給它聽的, [能待的地方], [門口])：近的在前面，最多十二個；哪一台看得到臉、伸手碰得到哪裡，程式先算好。"""
        at, doors = pick[2], self.doors(pick[2])
        seen = lambda n, c: n in (self.sees.get(c["id"]) or []) and self.dim(c, n) != "看不到臉"      # noqa: E731
        rest = [n for n in dict.fromkeys(self.marks.values()) if n not in at and n not in doors and self.room[n] == self.room.get(at[0], "") and any(seen(n, c) for c in self.cams)]
        may = at + sorted(rest, key=lambda n: min(self.gap(n, a) for a in at))[:12 - len(at)]
        rows = []
        for n in may:
            good, tiny = ["「%s」" % c["name"] for c in self.cams if n in self.clear(c)][:3], ["「%s」" % c["name"] for c in self.cams if seen(n, c) and self.dim(c, n) == "臉太小"][:2]
            near = [self.there(m) for m in may if m != n and self.gap(m, n) <= REACH]
            rows.append("- %s（%s）：%s%s" % (self.there(n), "可以坐" if n in self.sit else "站著", "%s看得到臉。" % "".join(good) if good else "%s拍得到，臉很小。" % "".join(tiny) if tiny else "只拍得到背影。", "伸手碰得到%s。" % "、".join(near[:3]) if near else ""))
        wide = self.wide(may)
        return "\n".join(rows + (["「%s」一次拍得到：%s。" % (wide[0]["name"], "、".join(map(self.there, wide[1])))] if wide else []) + (["從外面進來的門口：%s。" % "、".join(map(self.there, doors))] if doors else [])), may, doors

    def wide(self, at):
        """哪一台一次拍得到最多個這些位子，臉朝著鏡頭的才算。回傳 (機位, [位子])，不到三個就不算。"""
        c, n = max(((c, [n for n in at if n in (self.sees.get(c["id"]) or []) and self.dim(c, n) in ("", "臉太小")]) for c in self.cams), key=lambda x: len(x[1]), default=(None, []))
        return (c, n) if len(n) > 2 else None

    def deal(self, text, names, may, doors, come=()):
        """它分好的位子 → {名字: (從哪裡進來, 待在哪裡)}。漏掉的、兩個人坐同一張椅子的、寫了這裡沒有的，程式挑還空著的補上。come 是中途才進來的人。"""
        word, got = re.compile("|".join(map(re.escape, sorted({*may, *doors}, key=len, reverse=True)))), {}
        for x in re.split("[；;\n]", text or ""):
            who = next((n for n in sorted(names, key=len, reverse=True) if re.match(r"[\s*\-•\d.、]*%s" % re.escape(n), x)), "")
            hit = word.findall(x)
            if who and who not in got and hit:
                got[who] = (hit[0] if len(hit) > 1 and "從" in x and hit[0] in doors else "", hit[-1])
        out = {}
        for who in names:
            way, to = got.get(who) or (doors[0] if who in come and doors else "", "")
            used = [t for w, t in out.values() if not w] + [t for n, (w, t) in got.items() if n not in out and n != who and not w]
            if not to or (not way and to in [t for w, t in out.values() if not w]):
                free = [n for n in may if n not in used] or may
                to = next((n for n in free if (n in self.sit) == (bool(out) and not way)), free[0])      # 第一個多半是主角，站著；其他人坐著
            out[who] = (way, to)
        return out

    def told(self, seats):
        """分好的位子寫成一句一句的，放在想好的那幾格裡給他看，他可以改。"""
        return "；".join("%s從%s走到%s" % (who, self.there(way), self.there(to)) if way else "%s%s%s" % (who, "坐在" if to in self.sit else "站在", self.there(to)) for who, (way, to) in seats.items())

    def cover(self, cams, seats):
        """位子分好了，機器跟著補：每個人的臉都要有一台拍得到；三個人以上再一台一次拍得到最多人的，開場交代誰在哪裡；有人從外面進來，再一台拍門口。"""
        cams, spots = list(cams), list(dict.fromkeys(to for _, to in seats.values()))
        for n in spots + [way for way, _ in seats.values() if way]:
            for good in (self.clear, lambda c: [n for n in self.sees.get(c["id"]) or [] if self.dim(c, n) == "臉太小"]):
                if any(n in good(c) for c in cams):
                    break
                more = [c for c in self.cams if n in good(c)]
                if more:
                    cams.append(max(more, key=lambda c: len(set(spots) & set(self.clear(c)))))
                    break
        wide = self.wide(spots)
        return cams + [wide[0]] if wide and wide[0] not in cams else cams

    def seated(self, text, seats, before=()):
        """每個人第一次出現那行，要看得出他在哪裡，網頁才排得出來。它忘了寫的，照分好的位子補上，寫在他看得到的劇本裡。before 是前面幾段寫過的。"""
        out, cam, done = [], None, {n for n in seats if any(n in x for x in before)}
        mark = lambda x: any(re.search(self.call(n), x) for n in {*self.marks.values()}) or re.search("旁邊|身邊|身旁|門口|走道", x)      # noqa: E731
        for x in text.splitlines():
            lens, say, add = LENS.match(x), SAY.match(x), []
            cam = (self.cam(lens.group(1)) or cam) if lens else cam
            if say and not lens and say.group(1) in seats and say.group(1) not in done and "畫面外" not in (say.group(2) or "") and not mind(say.group(2), say.group(3)):
                out.append("△ %s。" % self.first(say.group(1), seats))
                done.add(say.group(1))
            elif x.startswith("△"):
                for who in sorted((n for n in seats if n in x and n not in done), key=x.index):
                    own = re.split("[。；]|(?<=[，,])(?=%s)" % "|".join(re.escape(n) for n in seats if n != who), x[x.index(who):])[0]      # 從他的名字到下一個人之前
                    doer = re.search(r"(?:^△\s*|[，,。；、和跟與]\s*)%s" % re.escape(who), x)
                    if not doer and cam and seats[who][1] not in (self.sees.get(cam["id"]) or []):      # 只是被看到、被講到，這台又拍不到他：等他自己出現再說
                        continue
                    done.add(who)
                    if not (mark(own) or (seats[who][0] and re.search("進來|走進|衝進|進門|推門|走到", own))):
                        add.append(who)
                if len(add) == 1 and re.match(r"△\s*%s(?![和跟與、的])" % re.escape(add[0]), x):
                    x = re.sub(r"^△\s*%s[，,]?" % re.escape(add[0]), lambda m: "△ %s，" % self.first(add[0], seats), x)
                elif add:
                    x = "△ %s。%s" % ("，".join(self.first(n, seats) for n in add), x[1:].strip())
            out.append(x)
        return "\n".join(out)

    def first(self, who, seats):
        way, to = seats[who]
        return "%s從%s走進來" % (who, self.there(way)) if way else "%s%s%s" % (who, "坐在" if to in self.sit else "站在", self.there(to))

    def brief(self, pick, seats=None):
        """機位挑好了，只講那一、兩台，和人能待的地方。講太多它反而會寫錯。seats 是分好的位子：改成一台一台講拍得到誰。"""
        _, cams, at = pick
        if seats:
            wide, rows = self.wide([to for _, to in seats.values()]), []
            for c in cams:
                here = ["%s（%s%s）" % (who, self.there(to), self.dim(c, to, "，%s")) for who, (_, to) in seats.items() if to in (self.sees.get(c["id"]) or [])]
                come = [who for who, (way, _) in seats.items() if way and way in (self.sees.get(c["id"]) or []) and way not in [to for _, to in seats.values()]]
                rows.append("- %s：%s%s" % (c["name"], "拍得到 %s。" % "、".join(here) if here else "", "拍 %s 從這裡進來，進來了就換下一台，寫他走到%s。" % ("、".join(come), self.there(seats[come[0]][1])) if come and not here else ""))
                if wide and wide[0] is c:
                    rows[-1] += "一次拍得到最多人，適合開場，交代誰在哪裡。"
            stand = [to for _, to in seats.values() if to not in self.sit]
            return "\n".join(filter(None, [
                "這場在「%s」%s。機器有這幾個地方，名字照寫。誰在講話、在做事，就換到拍得到他的那一台；拍不到的人不要寫他的動作：" % (self.name, "，現在是" + self.light if self.light else "")] + rows + [
                "運鏡只有：%s。" % "、".join(m["label"] for m in R["moves"]),
                "每個人的位子分好了。第一次寫到他，就照這樣把位子寫出來：%s。" % self.told(seats),
                "沒有人叫他動，就一直待在那裡。要站到別人旁邊，就寫「小芬走到阿明旁邊」。一個畫面裡最多三個人。",
                "可以坐的只有：%s。其他地方都是站著。" % "、".join(self.there(n) for n in dict.fromkeys(to for _, to in seats.values()) if n in self.sit) if stand and len(stand) < len(seats) else ""]))
        doors, stand = self.doors(at), [n for n in at if n not in self.sit]
        return "\n".join(filter(None, [
            "這場在「%s」%s。機器架在%s，名字照寫：" % (self.name, "，現在是" + self.light if self.light else "", "這個地方，從頭到尾不換" if len(cams) < 2 else "這兩個地方，誰講重要的話就換到看得到他的那一台")] + [
            "- %s：拍得到的位置：%s。" % (c["name"], "、".join(self.there(n) + self.dim(c, n, "（%s）") for n in self.sees[c["id"]] if n in at)) for c in cams] + [
            "運鏡只有：%s。" % "、".join(m["label"] for m in R["moves"]),
            "人只能待在：%s。名字照寫，當地點用。要站到別人旁邊，就寫「小芬衝到阿明旁邊」。" % "、".join(map(self.there, at)),
            "中途才進來的人，寫「小芬從%s走到%s」。" % (self.there(doors[0]), self.there((stand or at)[-1])) if doors else "",
            "可以坐的只有：%s。其他地方都是站著。" % "、".join(self.there(n) for n in at if n in self.sit) if stand and len(stand) < len(at) else ""]))

    def say(self):
        if not self.cams:
            return "這場在「%s」。" % self.name if self.name else ""
        rows = ["這場在「%s」%s。機器只能架在這幾個地方，名字照寫：" % (self.name, "，現在是" + self.light if self.light else "")]
        for c in self.cams:
            rows.append("- %s%s%s" % (c["name"], "：" + c["use"].rstrip("。") + "。" if c.get("use") else "", "拍得到的位置：%s。" % "、".join(self.there(n) + self.dim(c, n, "（%s）") for n in self.sees[c["id"]]) if self.sees.get(c["id"]) else ""))
        rows.append("運鏡只有：%s。" % "、".join(m["label"] for m in R["moves"]))
        if self.marks:
            rows.append("人只能待在這些位置，名字照寫，當地點用：%s。走進來、換位置的時候把位置寫出來，例：%s。要站到別人旁邊，就寫「小芬衝到阿明旁邊」。要拍到這個人，就要派到這個機位拍得到的位置；拍不到的地方只能從畫面外出聲。%s%s" % (
                "、".join(map(self.there, dict.fromkeys(self.marks.values()))), "小芬從%s衝到%s" % tuple(map(self.there, self.way()[2:])),
                "有椅子可以坐的只有：%s。其他地方都是站著。" % "、".join(self.there(n) for n in dict.fromkeys(self.marks.values()) if n in self.sit) if self.sit and set(self.marks.values()) - self.sit else "",
                "寫了「看不到臉」的，在那個機位只拍得到他的身體或手，適合擋鏡頭；他要講重要的話、要有表情，就換一個看得到臉的機位。" if self.sees and any(self.half.values()) else "") + ("寫了「臉太小」「背對」的，看不到表情，適合開場、走路；講重要的話要用看得到臉的機位。" if self.sees and any(any(t.values()) for t in (self.tiny, self.back)) else ""))
        return "\n".join(rows)

    def spots(self):
        """先想故事的時候只要知道這裡是哪裡、人能待在哪。"""
        return "".join(filter(None, ["\n這場在「%s」。" % self.name if self.name else "", "人只能待在：%s。" % "、".join(map(self.there, dict.fromkeys(self.marks.values()))) if self.marks else ""]))

    @staticmethod
    def there(name):
        """「二號窗口的行員」是那個人待的地方。寫成一句話要加「的位子」，不然像是在講人。"""
        return name + "的位子" if re.search("(員|客人|訪客|警衛|另一位|的人)$", name) else name

    def call(self, name):
        """這個位置在句子裡會怎麼寫：「茶水櫃前」寫成「茶水櫃旁」「茶水櫃前面」也是那裡。旁邊本來就是另一個位置的（洗手台）不算。"""
        stem = name[:-1] if name.endswith("前") else ""
        beside = any(n.startswith((stem + "旁", stem + "邊")) for n in self.marks.values())
        return re.escape(stem) + ("前面?" if beside else "(?:前面?|旁邊?|邊)") if stem else re.escape(name)

    def stay(self, plan, at, had=()):
        """機位定了，想好的那幾格裡有人待在拍不到的地方，就搬到拍得到的。導演自己寫的格子不動，從哪裡走進來也不動。"""
        for k in ("平常", "露餡", "東西", "停", "最後"):
            for name in sorted(set(self.marks.values()) - set(at), key=len, reverse=True) if k in plan and k not in had else ():
                free = [n for n in at if n not in plan[k]] or at

                def move(m):
                    sit = next((n for n in free if n in self.sit), None) if m.group(1) else None
                    return "%s在%s" % (m.group(1) if sit else "站" if m.group(1) else "", self.there(sit or free[0]))
                plan[k] = re.sub("([坐癱窩躺]?)在\\s*%s(?:的位子)?" % self.call(name), move, plan[k])
        if "打斷" in plan and "打斷" not in had:                # 它會叫人「推開茶水櫃門進來」
            plan["打斷"] = craft.CUPBOARD.sub("從%s走進來" % self.there((self.doors(at) or ["畫面左邊"])[0]), plan["打斷"])
        return plan

    def turns(self, text, cams=(), fast=False):
        """連著兩行「鏡頭」是同一台機器，等於沒有切。照參考片段快切的，換到想好的另一台；不然後面那行拿掉。運鏡不一樣的（固定變推近）留著。"""
        out, now = [], None
        for x in text.splitlines():
            m = LENS.match(x)
            c = self.cam(m.group(1)) if m else None
            if c and now and c["id"] == now[0]["id"]:
                other = next((k for k in cams if k["id"] != c["id"]), None) if fast else None
                if other:
                    x, c = "鏡頭：" + re.sub("^" + re.escape(c["name"]), other["name"], m.group(1)), other
                elif bare(x) == bare(now[1]) or len(re.split("[，。]", m.group(1).strip("。"))) < 2:
                    continue
            out.append(x)
            now = (c, x) if c else now
        return "\n".join(out)

    def dim(self, cam, name, form="%s"):
        """在這個機位、站在那裡講話，為什麼看不到表情。看得到就是空的。"""
        why = next((w for t, w in ((self.half, "看不到臉"), (self.tiny, "臉太小"), (self.back, "背對")) if name in t[cam["id"]]), "")
        return form % why if why else ""

    def clear(self, cam):
        """這個機位看得到表情的位置。"""
        return [n for n in self.sees.get(cam["id"]) or [] if not self.dim(cam, n)]

    def face(self, cam):
        """這個機位看得到表情的位置。沒有就給看得到臉的；一個都沒有（拍手的特寫）就給拍得到的那些。"""
        seen = self.sees.get(cam["id"]) or []
        return self.clear(cam) or [n for n in seen if n not in self.half[cam["id"]]] or seen

    def way(self, pick=None):
        """示範用的：哪個機位、本來在那裡的人在哪、衝進來的人從哪裡到哪裡。從拍不到的地方，到看得到臉的地方。"""
        names = list(dict.fromkeys(self.marks.values()))
        if pick and len(pick[2]) > 1:
            return pick[1][0], pick[2][0], (self.doors(pick[2]) or [n for n in names if n not in pick[2]] or names)[0], pick[2][1]
        for c in sorted(self.cams, key=lambda c: len(self.clear(c)) < 2):      # 例子用哪個機位，它就愛用哪個：先挑兩個人都看得到表情的，不要挑全景
            near, far = self.face(c), [n for n in names if n not in (self.sees.get(c["id"]) or [])]
            to = [n for n in near[1:] if n not in self.sit] or near[1:]
            if to and far:
                return c, near[0], far[-1], to[0]
        return self.cams[0] if self.cams else None, "", names[-1] if names else "", names[0] if names else ""

    def example(self, pick=None):
        """例子用這個場景自己的機位和位置寫，它才不會抄到別的地方的名字。"""
        cam, at, *way = self.way(pick)
        sit, stand = "在" + self.there(at) if at else "坐著", "從%s衝到%s" % tuple(map(self.there, way)) if at else "衝進來"
        awkward = next(h["label"] for h in R["how"] if h["key"] == "polite")
        return "\n".join(["演員：阿明演值班的人，小芬演來找他的同事。"] + (["鏡頭：%s，手持。左邊被一疊紙箱擋掉一點。" % cam["name"]] if cam else []) + [
            "△ 阿明%s，一手拿筷子夾便當，眼睛盯著手機。" % sit, "阿明：又漲價喔……", "△ 小芬%s，手上抓著一張單子，撞到紙箱。" % stand, "小芬（急，打斷）：你電話怎麼都不接！",
            "（停 1 秒）", "△ 阿明嘴裡還有飯，筷子停在半空。", "阿明：啊？有響嗎？", "小芬：你自己看。", "阿明（%s）：哈哈，我……我手機沒電。" % awkward])


TALES = "- 演員有寫背景和個性的，照那個演：他碰到事情怎麼反應、怎麼講話、有什麼小動作；旁邊的人平常怎麼對他，演在對方的口氣和動作裡。這場碰不到的不用寫，也不要叫他自己把背景講出來。想法沒點到名的角色，先挑沒寫背景的人來演；寫了背景的，身分對得上才派他。\n"
OLDER = re.compile(r"(?:^|(?<=[，。！？、…,!?\s]))(阿姨|阿嬤|阿婆|大媽|大嬸|阿伯|阿公|伯伯|大叔|叔叔)(?=[，。！？、…,!?\s]|$)")      # 當面這樣叫人


WAYS = """You cast voice actors in Taiwan. The director tells you in Chinese what the voice should be like, or what kind of person the character is, or both. Think of %(n)d ways this one person could sound that all fit, clearly different from each other, so that the director can choose by ear.
Write %(n)d lines and nothing else. Each line: a Chinese label, then |, then one English sentence.
- The label is Traditional Chinese, at most 10 characters, and says how this one sounds.
- The English sentence starts with "%(His)s voice is" or "%(He)s" and is an instruction for the voice actor, at most 25 words: pitch, tone, pace, energy, attitude, how sentences end.
- Every line keeps what the director asked for. Only the way of doing it changes.
- No age, looks, family, places or things that happen. Never write that %(he)s sounds like a child."""


TONES = """You direct voice actors in Taiwan. In the script the director wrote, in Chinese, how one line is spoken. Turn it into one short English phrase that fits after the word "speaking".
- Say how it sounds: attitude, pace, volume, breath, what leaks out or is held back. At most 14 words, lower case, no full stop.
- Leave out high or low pitch. It is always the same person's voice.
- Keep it exactly as strong as the director wrote it: about to do something is not doing it yet.
- Keep everything the director asked for. Add nothing that happens, no names, no quotes, no he or she.
- If the words do not describe a way of speaking or a feeling at all, write only NONE."""


STORY = 600      # 一個人的背景和個性，一次讀前面這麼多字。選角頁超過會提醒，兩邊要一樣
WORLD = 800      # 這部戲的世界觀，一次讀前面這麼多字。寫戲那頁超過會提醒，兩邊要一樣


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


def setting(world):
    """導演在寫戲那頁寫的世界觀：這支片每一場都發生在裡面。放在最前面，副導先知道是什麼樣的世界，再看這一場的想法。沒寫就是空的。
    只講世界長怎樣，不管題材；每個人自己的事在選角的「背景和個性」（stories）。"""
    text = "\n".join(" ".join(x.split()) for x in (world or "").splitlines() if x.strip())[:WORLD].rstrip()
    return "這部戲的世界觀（導演寫的）：\n%s\n每一場都發生在這個世界裡。照它寫，當成大家本來就知道的事，不要在劇本裡解釋，也不要寫出跟它衝突的東西。\n\n" % text if text else ""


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
                                       "OLLAMA_MAX_LOADED_MODELS": "1", "OLLAMA_NOPRUNE": "1", "LLAMA_ARG_IMAGE_MIN_TOKENS": "280"}, wait=60)      # 最後那個：看影片的時候一張圖看細一點。不寫的話 Gemma 只用七十幾格看，會把袖子看成毛巾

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

    def lent(self, exe, system, user, wait=600, images=None):
        """借 Claude 寫（models.borrow）。不給它任何工具、不讓它讀這台的設定和檔案，只收一段話、回一段字。
        冷熱（warm）它不收，照它自己的。看影片要傳圖，這條路不做，留給家裡那顆。"""
        if images:
            raise proc.Dead("看影片要有顯示卡的那台電腦，用本地副導看。借用 Claude 的時候先不做")
        at = self.cfg.path("work", "lent")
        os.makedirs(at, exist_ok=True)      # 空資料夾：它不會順手讀到這個專案或他的東西
        cmd = [exe, "-p", "--system-prompt", system, "--tools", "", "--strict-mcp-config", "--no-session-persistence", "--disable-slash-commands", "--setting-sources", "",
               "--output-format", "json", "--model", (self.cfg.get("writer") or {}).get("borrow_model") or "sonnet"]
        try:
            p = subprocess.run(cmd, input=user.encode("utf-8"), stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=at, timeout=wait, creationflags=proc.HIDE)
        except subprocess.TimeoutExpired:
            raise proc.Dead("Claude 等了 %d 秒沒有回來" % wait) from None
        except OSError as e:
            raise proc.Dead("叫不動 Claude：%s" % e) from None
        try:
            r = json.loads(p.stdout.decode("utf-8", "replace"))
        except ValueError:
            r = {}
        if p.returncode or r.get("is_error") or not isinstance(r.get("result"), str):
            why = r.get("result") if isinstance(r.get("result"), str) else (p.stderr or p.stdout).decode("utf-8", "replace")
            raise proc.Dead("Claude 沒有寫成：%s" % (" ".join(why.split())[:200] or "沒說原因"))
        return r["result"].strip()

    def ask(self, system, user, warm=0.3, wait=600, images=None, most=1600):
        gone = models.trouble(self.cfg, "writer")
        if gone:
            raise proc.Dead(gone)
        lend = models.borrow(self.cfg)
        if lend:
            return self.lent(lend, system, user, wait, images)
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
    def script(self, idea, people=(), title="", place=None, taste=None, now="", skill=None, had=None, world=""):
        """一句想法補成一整場。now 是你已經寫好的劇本：台詞照抄，只補缺的。
        寫完自己先挑一次錯，有錯就把錯處講給它聽再寫一次，最多三次，留毛病最少的那份。改不掉的不會藏起來，網頁上會標。
        skill 是寫戲的本領（craft.py）：先想好再寫，寫完只改沒戲的那幾行。had 是你改過的那幾格。想好的會接在劇本最後面。
        world 是這部戲的世界觀，整支片共用，每一場都先給它看（setting）。"""
        cast = [p for p in people if p.get("name")]
        place, idea, now = place or Place(), named(idea.strip(), cast), named(now, cast)
        notes, now = [x.strip() for x in now.splitlines() if ASIDE.match(x)], "\n".join(x for x in now.splitlines() if x.strip() and not ASIDE.match(x))      # 抬頭和備註給它參考，不用抄。網頁會照原本的位置放回去
        air = "（播報" in now or not OFFAIR.search(idea + title) and (place.air or bool(LIVE.search(idea + title + now)))
        how = [h for h in R["how"] if h["key"] != "chat" and (air or not reads(h))]
        told = "\n".join([idea, title, now] + notes)
        names = "、".join("%s（%s）" % (p["name"], "，".join(filter(None, ["男" if p.get("sex") == "M" else "女", "%s 歲" % p["age"] if p.get("age") else "", "%s 公分" % p["height"] if p.get("height") else "", "長相代號「%s」" % p["alias"] if p.get("alias") else ""]))) for p in sorted(cast, key=lambda p: 0 if any(n in told for n in (p["name"], p.get("alias")) if n) else 2 if (p.get("story") or "").strip() else 1))      # 它多半從最前面挑：點到名的先，再來是沒寫背景的。寫了「主播」的人不會被派去當別人的同事
        tales = stories(cast, told)
        make = lambda pick=None, seats=None: SCRIPT.format(taste="\n".join("- " + x.strip() for x in (R["taste"] if taste is None else taste) if x.strip()) or "- 沒有特別的。", where=place.brief(pick, seats) if pick else place.say(), how="、".join(h["label"] for h in how), air="「播報」只有主播對著鏡頭唸稿才用。" if air else "", straight="，對著鏡頭唸稿也不用寫" if air else "",
                                               cast_line="最前面先寫一行「演員：誰演誰」，想好了再往下寫。後面" if cast else "", tale_rule=TALES if tales else "",
                                               lens_line="鏡頭：機位，運鏡。前面被什麼擋到、畫面邊邊有什麼。\n" if place.cams else "", scene="、".join(h["label"] for h in how if h.get("group") == "情境") + "，", example=place.example(pick),
                                               lens_rule="- 劇本從「鏡頭」那行開始。整場 1 到 3 個機位，換了才再寫一行「鏡頭」，一個機位至少拍 4 秒。\n" if place.cams else "")
        soft = not any("語氣" in x for x in (R["taste"] if taste is None else taste))      # 「副導的規則」裡你自己寫了語氣怎麼用，就照你的，不幫你減
        ask = setting(world) + ("導演說：\n%s\n" % idea if idea else "") + ("這場叫「%s」。\n" % title if title else "")
        if now:
            ask += "\n現在的劇本：\n%s\n\n這份是導演寫的，把它補齊，不是重寫：缺的鏡頭、走位、動作、停頓補上，動作可以寫得更具體。已經有的台詞一個字都不要改、不要加、不要刪，誰講的、先後順序都不要動。整份寫出來。\n" % now
            says = lines(now)
            more = [w for w in dict.fromkeys(w for w, _, _ in says) if cast and w != "音效" and not NOBODY.fullmatch(w) and not core.who_is(w, cast, True)]
            ask += "".join(x + "\n" for x in ("劇本裡的%s不在演員名單上，名字照寫，不要換成別人，也不要刪。" % "、".join(more) if more else "",
                                              "「旁白：」和括號裡寫 OS、心裡的話、內心的，是聽得到、嘴巴不動的聲音，整行照抄，括號也要抄。" if any(mind(h, x) or NOBODY.fullmatch(w) for w, h, x in says) else "",
                                              "「音效：」是聽得到的聲音，整行照抄，放在原本的位置。" if any(w == "音效" for w, _, _ in says) else "",
                                              "只有引號、前面沒有名字的那行，看前後是誰講的，補上名字，字不要改。" if any(LOOSE.fullmatch(x.strip()) for x in now.splitlines()) else "") if x)
        if notes:
            ask += "\n導演另外記的，給你參考，不要抄進劇本：\n%s\n" % "\n".join("- " + re.sub(r"^備註\s*[：:]\s*", "", x) for x in notes)[:800]
        if INNER.search(idea):
            ask += "\n旁白寫成「旁白：……」。心裡的話寫成「名字（OS）：……」，人在畫面裡，嘴巴不動。\n"
        if cast:
            ask += "\n演員只有這些人，用得到的才寫：%s。想法裡講到的每一個人物，都從裡面挑一個人來演，挑年紀和樣子最像的，劇本上寫他的%s，不寫角色。想法沒講到的人物不要加。人不夠的，讓那個角色只在畫面外出聲。\n" % (names, "編號（像 %s）" % next(p["name"] for p in cast if core.CODE.match(p["name"])) if any(core.CODE.match(p["name"]) for p in cast) else "名字") + tales
        if skill and not now:
            return self.play(skill, idea, ask, told, cast, place, make, air, soft, had, any("布" in x for x in (R["taste"] if taste is None else taste)))
        cards = [c for c in skill.pick(told) if not c.always] if skill else []      # 補齊的時候台詞是你寫的，不教它怎麼寫台詞
        brief, system, best, least, more = skill.brief({}, cards) if skill else "", make(), "", 1e9, ""
        for warm in (0.7, 0.6, 0.8):
            raw = self.ask(system, ask + brief + more, warm, most=2400 + 2 * len(now))
            got = kept(theirs(named(flat(clean(raw), now), cast), now, told, cast, parts(raw)), now)
            if soft:
                got = calm(got, now)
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

    def play(self, skill, idea, ask, told, cast, place, make, air, soft, had=None, hard=False):
        """照寫戲的本領寫一場：先想（誰來演、機器架哪、誰瞞著什麼、停在哪裡），再寫，寫完只改有毛病的那幾行。還是不行才整份重寫一次。
        想法裡講了要好幾分鐘的，先分段，一段一段接著寫。hard 是「副導的規則」裡有寫場景少放布。"""
        cards, names, menu = skill.pick(told), [p["name"] for p in cast], place.menu(told, 99)
        fast = any(c.fast for c in cards)                     # 照參考片段快切的，要有兩台才切得起來
        menu = ([m for m in menu if fast and len(m[1]) > 1] or menu)[:6]
        mute, example = any(map(craft.silent, cards)), [x for y in skill.sheet()[3:] for x in y] + [x for c in cards for x in c.demo + (c.pace + c.beat().splitlines() + c.write if c.pace else [])]
        heard = lambda *a, **k: self.ask(*a, **k).translate(BACK)      # 想好的那幾格他在劇本最後面看得到，漏了簡體字也要換
        plan = skill.think(heard, ask, "" if menu else place.spots(), cards, had, [m[0] for m in menu], names, idea, {p["name"]: p.get("sex") for p in cast})      # 有機位可以挑，位子就寫在機位後面，不用再整串列給它看
        pick, seats = place.picked(plan.get("機位"), menu), {}
        if plan and pick:
            seats = self.seat(heard, plan, place, pick, [n for n in names if n in plan.get("誰", "")], (had or {}).get("站位"), idea)
            if seats:
                plan["站位"] = place.told(seats)
                pick = (pick[0], place.cover(pick[1], seats), list(dict.fromkeys(n for way, to in seats.values() for n in (to, way) if n)))
            plan["機位"] = "＋".join(c["name"] for c in pick[1])
            plan = place.stay(plan, pick[2], had or ())
        system, brief, much = make(pick, seats), skill.brief(plan, cards, idea), craft.minutes(idea)
        if seats:
            system = system.replace("整場 1 到 3 個機位，換了才再寫", "機位就是上面那幾個。換了才再寫").replace("用 1 到 3 個人，不要再牽扯別人進來", "場上就這 %d 個人，不要再加別人" % len(seats))
        if fast:
            system = system.replace("換了才再寫一行「鏡頭」，一個機位至少拍 4 秒", "多久換一次照後面那段參考片段")
        here = "|".join(re.escape(x) + "(?:的位子)?" for x in sorted(place.marks.values(), key=len, reverse=True))
        example += [re.sub(here, "", x) if here else x for x in system.split("都不要抄：\n")[-1].splitlines()]      # 指示最後面那段範例也會被抄。位置的名字本來就要照寫，不算
        acts = skill.acts(heard, ask, plan, much, had, idea) if plan and much >= 1.5 else {}

        def write(brief, plan, idea, before=()):
            """寫一段，挑毛病，改到不能再好。before 是前面幾段已經寫好的。"""
            def tidy(raw):
                got = craft.tidy(theirs(named(flat(clean(raw.translate(BACK))), cast), "", told, cast, parts(raw)), names)
                got = craft.speak(got, plan, names, told)
                head = LENS.match(got)
                if got and pick and not (head and place.cam(head.group(1))):      # 第一行漏了機位，或寫了這裡沒有的：放想好的那個
                    got = "鏡頭：%s，不動。\n" % pick[1][0]["name"] + (got.split("\n", 1)[-1] if head else got)
                got = place.turns(got, pick[1] if pick else (), fast)
                got = place.seated(got, seats, before) if seats else got
                if before:                                       # 前面那幾段寫過的，不要整段再來一次
                    first, *rest = got.splitlines() or [""]
                    got = "\n".join([first] + craft.again(list(before) + rest)[len(before):]) if LENS.match(first) else "\n".join(craft.again(list(before) + [first] + rest)[len(before):])
                got = craft.prune(got, craft.faults(got, plan, (), told, mute, example, idea, names, hard), True) if got else got
                return calm(got) if soft else got

            def look(got):
                """（毛病有多重, 要改的那幾行, 講給它聽的話）"""
                at, flaws = {}, craft.faults(got, plan, (), told, mute, example, idea, names, hard)
                bad = faults(got, ask, place, cast, "", air, at, len(seats)) if got else [(1000, "沒有寫出東西。")]
                return 3 * sum(n for n, _ in bad) + sum(1 + ("還沒有拍到" in x) for _, x in flaws), sorted([(at[k], x) for k, (_, x) in enumerate(bad) if k in at] + flaws), [x for _, x in bad] + [x for _, x in flaws]

            best, least, more = "", 1e9, ""
            for warm in (0.7, 0.6):
                got = tidy(self.ask(system, ask + brief + more, warm, most=2400))
                score, todo, _ = look(got)
                if score < least:
                    best, least = got, score
                for _ in range(3) if score < 300 and todo else ():      # 300 以上是格式整個不對，逐行改沒有用
                    got = tidy(skill.mend(self.ask, best, todo))
                    score, now, _ = look(got)
                    if score >= least:                               # 越改越糟就留原本的
                        break
                    best, least, todo = got, score, now
                    if not todo:
                        break
                cut = tidy(craft.prune(best, look(best)[1])) if 0 < least < 300 else ""
                if len(cut.splitlines()) > 5 and look(cut)[0] < least:      # 它改不掉的，該刪的程式刪
                    best, least = cut, look(cut)[0]
                if least < 9:
                    break
                more = "\n你上一次寫的：\n%s\n\n這幾個地方不對，改掉，其他照舊，整份重寫一次：\n%s\n" % (best, "\n".join("- " + x for x in look(best)[2][:8])) if least < 300 else ""
            return best

        if not acts:
            best = write(brief, plan, idea)
        else:
            done = []
            for i, k in enumerate(acts):
                end, left = i == len(acts) - 1, max(0.0, much * 60 - craft.lasts("\n".join(done))) / (len(acts) - i)      # 前面寫短了，後面就多寫一點
                own = {x: plan[x] for x in plan if x != "經過" and (end or x not in ("東西", "最後"))}      # 每一段只管自己那幾件事，收尾的東西只有最後一段才要看到
                got = write(brief + craft.PART % (len(acts), craft.show(acts), k, min(32, max(10, round(left / craft.ROW))), "\n前面寫到這裡，接著往下寫，前面的不要再寫一次：\n%s" % "\n".join(done[-8:]) if done else "這是最前面。"), own, acts[k], done).splitlines()
                last = next((x for x in reversed(done) if LENS.match(x)), "")
                if got and LENS.match(got[0]) and place.cam(LENS.match(got[0]).group(1)) is place.cam((LENS.match(last) or [0, ""])[1]):      # 機器沒有換地方，就不用再寫一行鏡頭
                    got = got[1:]
                done += got
            best = "\n".join(done)
        if not best:
            raise RuntimeError("副導沒有寫出東西")
        return "\n".join(filter(None, [best, craft.notes({**plan, **acts})]))

    def seat(self, ask, plan, place, pick, who, his="", idea=""):
        """人比位子多的時候，先替每個人分位子：{名字: (從哪裡進來, 待在哪裡)}。位子夠就是空的，照以前那樣寫。
        真的跑過：教室那場五個人，只跟它講了講台和第一排兩個位子，另外兩個學生就站到黑板前面去了。his 是他自己改過的那格，照用。"""
        text = "；".join([idea] + [plan[k] for k in ("經過", "打斷") if k in plan])
        come = [n for n in who if re.search(re.escape(n) + "[^，。；]{0,8}(?:%s|推門)" % craft.COME[0].pattern, text)]
        if not his and len(who) - bool(come or craft.COME[0].search(idea)) <= len(pick[2]):
            return {}
        told, may, doors = place.choices(pick)
        if his:
            return place.deal(his, who, may, doors, come)
        say = "人：%s\n發生的事：%s\n\n位子有這些：\n%s\n" % (plan["誰"], "\n".join(plan[k] for k in ("經過", "平常", "打斷", "停", "最後") if k in plan), told)
        return place.deal(ask(SEATS, say, 0.4, most=60 + 40 * len(who)), who, may, doors, come)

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
        if text.startswith(core.TONE):
            for warm in (0.2, 0.6, 0.9):
                en = " ".join(self.ask(TONES, text[len(core.TONE):], warm, most=80).split()).strip('"“”. ')
                if en.upper() == "NONE" or (6 < len(en) < 200 and en.isascii() and not re.search(r"\b(he|she|his|her|child|kid)\b", en, re.I)):
                    en = "" if en.upper() == "NONE" else re.sub(r"^speaking\s+", "", en[0].lower() + en[1:])
                    self.store.set(self.key(text), en)
                    return en
            return text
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
        x = re.sub(r"^([^△「『“]{1,40}[：:]\s*)[「『“]([^「」『』“”]+)[」』”]$", r"\1\2", x)      # 某某：「台詞」→ 某某：台詞
        if x and not re.match(r"^(劇本|以下|場景|時間|地點|人物|好的|當然)[：:，,]?|^(演員|角色|卡司|備註)[：:]", x):
            out.append(x)
    return "\n".join(out)


def back():
    """簡體字 → 繁體字，只收台灣電腦打不出來的那些。一個對好幾個的，用最常見的那個。"""
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "simple.txt"), encoding="utf-8") as f:
        many = dict(zip("说术冲个饥卤勋苏烟证闲须铲汇毁湿炼当尝叹团尽坛历荡弥获锤钟摆签赞鉴艳", "說術衝個飢滷勳蘇煙證閒須鏟匯毀濕煉當嘗嘆團盡壇歷蕩彌獲錘鐘擺簽讚鑑艷"))
        out = {**{c: t for t, c in zip(*f.read().split("\n")[1:3])}, **many}
    return {ord(c): t for c, t in out.items() if not c.encode("cp950", "ignore")}


BACK = back()                                         # 小模型偶爾漏一個簡體字，程式換掉就好，不用叫它重寫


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


LENS = re.compile(r"^鏡頭：(.+)$", re.M)
SAY = re.compile(r"^([^：:（(△]{1,12}?)\s*(?:[（(]([^）)]*)[）)])?\s*[：:]\s*(\S.*)$")


def bare(s):
    return re.sub(r"[^\u3400-\u9fffA-Za-z0-9]", "", s)


def aims(w):
    """括號裡的這一小段不是語氣：方向、對誰講、動作、OS、停一下。"""
    return bool(AIM.search(w) or MIND.search(w) or core.deed(w))


def reads(h):
    """這個語氣是在唸稿的：播報、播報但分神。平常人講話不能用，不然聽起來像主播。"""
    return "anchor" in (h["key"], h.get("base"))


# 括號裡寫這些等於沒寫；寫方向、動作、搶話的不是語氣
FLAT, AIM = re.compile(r"(很|比較|有點)?(平淡|平常|正常|一般|自然|普通|平穩|平平)(地|的|語氣|講話|說話)?|變了|不變|無|沒有|"), re.compile("轉頭|低頭|抬頭|點頭|搖頭|轉身|起身|離開|進來|出去|揮手|聳肩|皺眉|[衝跑走][進出到過回向近開]|[站坐蹲跪]([起下在著到回]|了)|(拍|敲|指|遞|拿|放|擦|摀|抓|推)(著|起|下|開|住|向|給|桌|手|門|臉)|背對|(畫面|鏡頭)外|打斷|搶話|看著|對著|[嘆吸呼吐倒]了?[一口大長幾]*氣|呼吸|咳|清喉嚨|停(頓|.{0,4}秒)|^(?:轉頭|轉身)?(?:對(?!不)|向(?!來)|跟(?!平|往|以)|朝|[看望瞪盯][著向]|面[對向]|問|告訴)")
# 語氣有輕有重：太多的時候先留重的。沒列到的（疲累、無奈、強裝鎮定……）算輕，自己形容的算中間
BREATH = re.compile("氣|呼吸|咳|喉嚨|喘|吞口水")
HARD, FIRM = {"sob", "angry", "shock", "afraid", "plead", "loud", "ache", "threat", "pant", "jolt"}, {"rush", "whisper", "happy", "tense", "coax", "cold", "sneer", "fed"}


def flat(s, now=""):
    """副導愛在每一句的括號裡塞東西，「（平淡）」這種等於沒寫的拿掉。導演自己寫的不動。"""
    out = []
    for x in s.splitlines():
        m = SAY.match(x)
        if m and m.group(2) and x.strip() not in now:
            keep = [w for w in (re.sub("^語氣(變得)?", "", w.strip()) for w in re.split("[，,、]", m.group(2))) if not FLAT.fullmatch(w)]
            if keep != [w.strip() for w in re.split("[，,、]", m.group(2))]:
                x = "%s%s：%s" % (m.group(1), "（%s）" % "，".join(keep) if keep else "", m.group(3))
        out.append(x)
    return "\n".join(out)


def calm(s, now=""):
    """副導每一句都標語氣（量過：六場 43 句，標了 43 句），唸出來從頭用力到尾。超過六成就只留三分之一：每個人最重的那句先留，再挑重的。
    台詞一個字都不動，方向、搶話、一口氣也留著。叫它自己改的話，它會把一整句台詞順手刪掉。你自己寫的不動、不算；播報是在唸稿，也不算。"""
    his, rows, n, felt = {bare(x) for _, _, x in lines(now)}, s.splitlines(), 0, []
    kinds = sorted(R["how"], key=lambda h: not h.get("scene"))                    # 跟網頁認語氣的順序一樣：情緒、情境先，基本的在後
    for k, x in enumerate(rows):
        m = SAY.match(x)
        if not m or m.group(1) in ("鏡頭", "機位", "鏡位", "音效") or bare(m.group(3)) in his:
            continue
        n += 1
        heavy, rest = 0, []
        for w in [w.strip() for w in re.split("[，,、]", m.group(2) or "") if w.strip()]:
            h = next((h for h in kinds if any(y in w for y in h["words"])), None)
            if aims(w) or h and reads(h):
                rest.append(w)
            else:
                heavy = max(heavy, 1 if h and h["key"] not in HARD | FIRM else 3 if h and h["key"] in HARD else 2)
        if heavy:
            felt.append((heavy + bool(re.search("打斷|搶話", m.group(2))), k, m, rest))
    if n < 5 or len(felt) <= 0.6 * n:
        return s
    felt.sort(key=lambda f: f[:2], reverse=True)                                  # 一樣重的留後面那句：戲是越演越緊的
    best = [next(f for f in felt if f[2].group(1) == who) for who in dict.fromkeys(f[2].group(1) for f in felt)]
    keep = {f[1] for f in (best + [f for f in felt if f not in best])[:max(2, round(n / 3))]}
    for _, k, m, rest in felt:
        if k not in keep:
            rows[k] = "%s%s：%s" % (m.group(1), "（%s）" % "，".join(rest) if rest else "", m.group(3))
    return "\n".join(rows)


def parts(s):
    """它開頭那行「演員：誰演誰」，一段一個。這行不進劇本，可是看得出它派了誰。"""
    return [y.strip(" *") for x in s.splitlines() for m in [re.match(r"^[\s*#>-]*(?:演員|角色|卡司)\**\s*[：:]\s*(.+)$", x)] if m for y in re.split("[，,、。；;]", m.group(1)) if y.strip(" *")]


def theirs(s, now, told, cast, says=()):
    """劇本裡有人不在選角板上（助理、櫃檯小姐），副導會自己派一個演員去演，叫它「名字照寫」也沒用（真的跑過）。
    誰來演由導演挑，網頁上有選單；這裡把名字換回劇本寫的，台詞和動作一起換。導演自己點名的、一個人演兩個角色的不動。"""
    his, got = lines(now), lines(s)
    extra = [w for w in dict.fromkeys(w for w, _, _ in his) if cast and w != "音效" and not NOBODY.fullmatch(w) and not core.who_is(w, cast, True)]
    plays = {}
    for who in extra:
        only = {words(x) for w, _, x in his if w == who} - {words(x) for w, _, x in his if w != who}      # 只有他講過的話
        for w in {w for w, _, x in got if words(x) in only} & {p["name"] for p in cast}:
            plays.setdefault(w, set()).add(who)
    for w, hint, _ in got:                             # 「助理（F021）：…」
        for n in {x.strip() for x in re.split("[，,、]", hint)} & {p["name"] for p in cast} if w in extra else ():
            plays.setdefault(n, set()).add(w)
            s = re.sub(r"^%s\s*[（(]%s(?:[，,、]\s*([^）)]+))?[）)]" % (re.escape(w), re.escape(n)), lambda m: w + ("（%s）" % m.group(1) if m.group(1) else ""), s, flags=re.M)
    for x in says:                                     # 「F001演櫃檯小姐」，台詞寫櫃檯小姐，動作卻寫 F001
        y, role = core.called(x, cast), [w for w in extra if w in x]
        who, role = [p["name"] for p in cast if re.search(r"(?<![A-Za-z0-9])%s(?!\d)" % re.escape(p["name"]), y)], [w for w in role if not any(w != z and w in z for z in role)]
        if len(who) == 1 and len(role) == 1:
            plays.setdefault(who[0], set()).add(role[0])
    for actor, roles in plays.items():
        if len(roles) == 1 and actor not in told and sum(roles <= r for r in plays.values()) == 1:
            s = re.sub(r"(?<![A-Za-z0-9])%s(?!\d)" % re.escape(actor), lambda m: min(roles), s)
    return s


def acted(w, who, rows):
    """括號裡的動作，副導在前面那幾行 △ 寫過了：「（拿著平板走過來）」→「△ 某某走進畫面，拿著平板。」再放回去就做兩次。
    語氣、方向、OS、一口氣不算動作：那是這一句怎麼講，一定要留在這一句。"""
    if MIND.search(w) or BREATH.search(w) or re.search("轉頭|低頭|低著頭|背對|(畫面|鏡頭)外|對著?鏡頭|左|右|打斷|搶話|停", w) or any(y in w for h in R["how"] for y in h["words"]):
        return False
    two, walk = lambda t: {t[k:k + 2] for k in range(len(t) - 1)}, re.compile("[衝跑走][進出到過回向近開]|[過進回]來|[過出回]去")
    return any(who in x and (2 * len(two(w) & two(x)) >= len(two(w)) or walk.search(w) and walk.search(x)) for x in rows)


def halves(hint, x):
    """一句話從括號的地方切開：[(那一段前面括號裡寫的, 講出口的字)]。「（播報）北部有雨。（小聲）那是什麼？」是兩段。句尾的括號不算一段。"""
    out, note = [], hint
    for p in re.split(r"([（(][^）)]*[）)])", x):
        if p[:1] in ("（", "("):
            note = "，".join(w for w in (note, p[1:-1]) if w)
        elif bare(p):
            out.append((note, bare(p)))
            note = ""
    return out


def rejoin(s, now):
    """導演一句話講到一半換語氣（「北部有雨。（小聲）那是什麼？（播報）抱歉」），副導常常照格式拆成三行。中間沒插別的事，就換回他寫的那一句；
    插了動作（△ 她轉頭看門口）就讓它拆著，每一段的語氣照他寫的。字有少、換人講的不動，後面會挑出來。"""
    rows = s.splitlines()
    for who, hint, x in lines(now):
        his, want = halves(hint, x), words(x)
        for i in range(len(rows)) if len(his) > 1 else ():
            own, got, k = [], "", i
            while k < len(rows) and len(got) < len(want):
                m = SAY.match(rows[k])
                if m and m.group(1) != who or k == i and not m:
                    break
                if m:
                    own.append((k, words(m.group(3))))
                    got += own[-1][1]
                k += 1
            if got != want or len(own) < 2:
                continue
            between = [y for y in rows[i:k] if not SAY.match(y) and not re.fullmatch(r"[（(]?\s*停[^）)]*[）)]?", y.strip())]
            if not between:
                rows[i:k] = ["%s%s：%s" % (who, "（%s）" % hint if hint else "", x)]
            elif [w for _, w in own] == [w for _, w in his]:
                for (at, _), (note, _) in zip(own, his):
                    m = SAY.match(rows[at])
                    rows[at] = "%s%s：%s" % (who, "（%s）" % (note or m.group(2)) if note or m.group(2) else "", m.group(3))
            break
    return "\n".join(rows)


def kept(s, now):
    """導演寫好的那幾句，他自己寫在括號裡的要留著：小聲、轉頭向左、OS、講到一半停一下。副導抄台詞常常漏掉括號，漏了「OS」，心裡的話就變成講出口。
    導演寫了語氣，副導另外給的語氣就不要；只寫方向或 OS，它給的語氣可以留。"""
    mine, out, rows = {}, [], rejoin(s, now).splitlines()
    for who, hint, x in lines(now):
        mine.setdefault((who, words(x)), []).append((hint, x))
    for i, x in enumerate(rows):
        m = SAY.match(x)
        own = m and mine.get((m.group(1), words(m.group(3))))
        if own:
            hint, text = own.pop(0) if len(own) > 1 else own[0]
            cut = lambda t: [w.strip() for w in re.split("[，,、]", t or "") if w.strip()]
            near = next((k for k in range(len(out) - 1, -1, -1) if SAY.match(out[k])), -1)      # 前一句台詞之後的那幾行
            want = [w for w in cut(hint) if not acted(w, m.group(1), [y for y in out[near + 1:] if y.startswith("△")])]
            tail = re.search(r"\s*[（(]([^）)]*)[）)]\s*$", text)                      # 句尾的動作是講完才做的：副導在後面那行 △ 寫過了，就不要做兩次
            if tail and bare(text[:tail.start()]):
                then = rows[i + 1:next((k for k in range(i + 1, len(rows)) if SAY.match(rows[k]) or LENS.match(rows[k])), len(rows))]
                left = [w for w in cut(tail.group(1)) if not acted(w, m.group(1), [y for y in then if y.startswith("△")])]
                text = text[:tail.start()] + ("（%s）" % "，".join(left) if left else "")
            inside, had = re.findall(r"[（(]([^）)]*)[）)]", text), cut(m.group(2))
            got = [w for w in had if w not in inside or w in want]                # 把「（嘆氣）唉」的嘆氣搬到前面去了
            if set(want) - set(got):
                got = want + [w for w in got if w not in want and (aims(w) and not MIND.search(w) or all(map(aims, want)))]
            if bare(text) != bare(m.group(3)) and out and re.fullmatch(r"[（(][^）)]*[）)]", out[-1]) and out[-1] not in now and BREATH.search(out[-1]) and any(map(BREATH.search, inside)):
                out.pop()                                                         # 嘆氣拆成自己一行了：放回句子裡，不要嘆兩次
            if got != had or bare(text) != bare(m.group(3)):
                x = "%s%s：%s" % (m.group(1), "（%s）" % "，".join(got) if got else "", text)
        out.append(x)
    return "\n".join(out)


def mind(hint, text):
    """這句是心裡的話、旁白：括號寫在名字後面，或寫在冒號後面。"""
    return bool(MIND.search((hint or "") + "，" + "，".join(re.findall(r"[（(]([^）)]*)[）)]", text or ""))))


def lines(s):
    """劇本裡的台詞 [(誰, 括號裡寫的, 講什麼)]。「音效：」也算一句，導演寫好的要照抄。抬頭和備註不算"""
    return [m.groups(default="") for m in (SAY.match(x.strip()) for x in s.splitlines() if not ASIDE.match(x)) if m and m.group(1) not in ("鏡頭", "機位", "鏡位")]


def words(x):
    """一句裡講出口的字：括號裡的嘆氣、停頓不算。整句都在括號裡就照算。"""
    return bare(re.sub(r"[（(][^）)]*[）)]", "", x)) or bare(x)


def named(text, cast):
    """劇本裡叫人的寫法統一：用流水號的人，冒號前面和動作裡都寫號碼。台詞一個字都不動。跟 app/core.js 的 SD.callNames 一樣。"""
    out = []
    for x in (text or "").splitlines():
        m = None if re.match(r"\s*([△▲]|(鏡頭|機位|鏡位|場景|時間|地點|人物|備註|場次|日|夜|內|外)\s*[：:])", x) else re.match(r"\s*([^：:（(]{1,12}?)(\s*(?:[（(][^）)]*[）)])?\s*[：:]\s*.*)$", x)
        p = m and core.who_is(m.group(1).strip(), cast, True)
        out.append((p["name"] if core.CODE.match(p["name"]) else m.group(1).strip()) + m.group(2) if p else core.called(m.group(1), cast) + m.group(2) if m else core.called(x, cast))
    return "\n".join(out)


def upnext(rows, i):
    """第 i 行那個鏡頭，接下來拍的是什麼（最多三行，跟網頁一樣）。"""
    out = []
    for x in rows[i + 1:i + 4]:
        if LENS.match(x):
            break
        out.append(re.sub("^(?:音效|旁白|口白|畫外音)[：:]", "", x))
    return " ".join(out)


def faint(rows, place, known, told=""):
    """整場講話都看不到表情的人：臉太小，或一直背對鏡頭（真的跑過：銀行那場從頭到尾用「兩個窗口」，行員的臉只有 18 點寬、客人整場背對；15 場裡有 6 場這樣）。
    只講一句的、不知道站哪裡的不算；導演自己點名要那個機位就照他的。回傳講給副導聽的話。網頁上另外真的擺一次再算（app/stage.js 的 faint）。"""
    if not place.sees or not known:
        return []
    names = "|".join(map(re.escape, sorted(set(place.marks.values()), key=len, reverse=True)))
    go = re.compile(r"(?:到|在|回|往|向|進|坐|站|停|靠|近)[了著]?\s*(%s)" % names)
    cam, at, looks = None, {}, {}
    for i, x in enumerate(rows):
        m, say = LENS.match(x), SAY.match(x)
        if m:
            cam = place.cam(m.group(1), upnext(rows, i)) or cam
        elif say and cam and say.group(1) in known and "畫面外" not in (say.group(2) or "") and not mind(say.group(2), say.group(3)):
            looks.setdefault(say.group(1), []).append((cam, at.get(say.group(1))))
        if m or x.startswith("△"):
            for part in re.split("[，,。；;]", x) if m else [x]:      # 鏡頭那行會一次講好幾個人在哪裡
                who, to = min((n for n in known if n in part), key=part.index, default=""), go.search(part)
                if who and to:
                    at[who] = to.group(1)
    bad = {}
    for who, l in looks.items():
        why = [place.dim(c, n) if n in (place.sees.get(c["id"]) or []) else "" for c, n in l]
        if len(l) > 1 and all(why) and "看不到臉" not in why and l[0][0]["name"] not in told:
            bad[who] = (l[0][0], why[0])
    if not bad:
        return []
    cam, spot = next(iter(bad.values()))[0], {who: l[0][1] for who, l in looks.items() if l[0][1]}
    say, best = lambda c: "「鏡頭：%s，固定。」" % c["name"], None
    for c in place.cams:                             # 整場換成一個機位，講話的人臉都看得到。最多請一個站著的人換位置
        good = place.clear(c)
        off = [w for w, n in spot.items() if n not in good]
        free = [n for n in good if n not in spot.values() and n not in place.sit]
        if not off or (len(off) == 1 and free and spot[off[0]] not in place.sit):
            if best is None or len(off) < len(best[1]):
                best = (c, off, free)
    if best:
        how = "整場改用%s%s，每個人的臉都看得到。" % (say(best[0]), "，把%s改派到「%s」" % (best[1][0], place.there(best[2][0])) if best[1] else "")
    else:
        can = [(w, next((c for c in place.cams if spot.get(w) in place.clear(c)), None)) for w in bad]
        how = "留它開場就好，台詞不要多寫，在原本最重要的那幾句前面插一行換過去：%s。" % "，".join("%s講話用%s" % (w, say(c)) for w, c in can if c) if any(c for _, c in can) else "換一個看得到臉的機位。"
    return ["「%s」拍過去，%s，整場看不到表情，不行。%s" % (cam["name"], "、".join(w + ("的臉太小" if y == "臉太小" else "背對鏡頭") for w, (_, y) in bad.items()), how)]


def faults(got, ask, place, cast, now="", air=True, at=None, most=3):
    """挑錯：[(多嚴重, 講給它聽的話)]。只挑會害網頁排不出來、或跟導演講的對不上的，寫得好不好給導演看。at 給了就記下第幾個毛病在第幾行。
    most 是位子分給了幾個人，那幾個都算該在的。"""
    out, rows = [], got.splitlines()
    away = re.compile(r"△\s*(%s)[^，,。看聽]{0,4}在(畫面|鏡頭)外" % "|".join([re.escape(p["name"]) for p in cast] + ["[她他]"]))
    if not usable(got):
        out.append((100, "格式不對。只能用說好的那四種行，前後不要加說明。"))
    for w in odd(got, ask):
        ours = next((b for a, b in MAINLAND if re.search(a, w)), "")
        out.append((1, "不要用「%s」這個寫法%s。" % (w, "，台灣講「%s」" % ours if ours else "")))
        if at is not None and any(w in x for x in rows):
            at[len(out) - 1] = next(i for i, x in enumerate(rows) if w in x)
    cam, last, seen, held = None, "", set(), {}      # seen：這個機位裡已經站好的人。held：哪個位置是誰的
    if place.cams and not (rows and LENS.match(rows[0])):
        out.append((3, "第一行要是「鏡頭：機位，運鏡。」"))
    for i, x in enumerate(rows):
        m, n0 = LENS.match(x), len(out)
        if m and place.cams:
            cam, last, seen = place.cam(m.group(1), upnext(rows, i)), re.split("[，,。]", m.group(1))[0], set()
            held = {}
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
                if not re.search(r"(到|在|回|往|向|進|坐|站|停|靠|近)[了著]?\s*" + place.call(name), x):
                    continue
                if name in place.sees[cam["id"]]:
                    seen.add(who)
                    held.setdefault(name, who)
                elif who and who in seen:            # 本來在畫面裡，走到拍不到的地方，就是走出畫面，沒有錯
                    seen.discard(who)
                else:
                    can = [c["name"] for c in place.cams if name in (place.sees.get(c["id"]) or [])]
                    free = [n for n in place.face(cam) if held.get(n) in (None, "", who)]
                    near = next((w for w in held.values() if w and w != who), "")      # 位置都有人了，就站到那個人旁邊，不要兩個人疊在一起
                    out.append((2, "「%s」拍不到「%s」。%s把人派到%s。" % (cam["name"], place.there(name), "換成拍得到的機位（%s），或" % "、".join(can[:4]) if can else "", "「%s」拍得到的：%s" % (cam["name"], "、".join(map(place.there, free))) if free or not near else "%s旁邊" % near)))
                break
        if at is not None:
            at.update(dict.fromkeys(range(n0, len(out)), i))
    known, told = [p["name"] for p in cast], now + ask.split("\n演員只有")[0]
    out += [(1, x) for x in faint(rows, place, known, told)]
    his = {w for w, _, _ in lines(now)}                # 導演自己寫的名字，不在名單上也照他的。網頁會問他找誰演
    for who in dict.fromkeys(w for w, hint, _ in lines(got) if known and "畫面外" not in hint and w not in his and not any(w in n or n in w for n in known)):
        if who == "音效":
            out.append((1, "「音效：」這行不要寫。是什麼東西發出聲音，寫成動作，例：△ 手機在桌上震了一下。"))
        elif not (NOBODY.fullmatch(who) and INNER.search(told)):
            out.append((1, "「%s」不在演員名單上。從名單挑一個人來演他，寫那個人的名字；或在括號裡寫畫面外左邊、畫面外右邊，只聽到聲音。" % who))
    for n in known + [p["alias"] for p in cast if p.get("alias")]:      # 「短髮圓框眼鏡」「老清潔工」這種是選角用的代號，不會有人這樣叫人。兩三個字的多半是真的名字，不管
        said = [x for _, _, x in lines(got) if n in x and not (core.CODE.match(n) and x in now)]
        if said and (core.CODE.match(n) or len(n) > 3 and n not in told):
            out.append((1, "台詞裡不要叫「%s」，那是演員的代號。要叫人就叫職稱、輩分，或「欸」。" % n))
    ages, extra = {p["name"]: p.get("age") for p in cast}, any(who not in known and who != "音效" and not NOBODY.fullmatch(who) for who, _, _ in lines(got))
    for who, _, x in [] if extra else lines(got):    # 對面的人才 30 歲，不會有人當面叫阿姨。有名單以外的人在出聲就不管，叫的可能是他
        m, them = OLDER.search(x), [ages[n] for n in known if n != who and any(n in y for y in rows)]
        if m and them and all(them) and max(them) < 45 and m.group(1) not in told:
            out.append((1, "台詞裡叫「%s」，可是在場的人最大才 %d 歲，不會有人這樣叫。改叫職稱，或直接講事情。" % (m.group(1), max(them))))
            break
    if not air:
        for hint in dict.fromkeys(hint for _, hint, _ in lines(got) if any(w in hint for h in R["how"] if reads(h) for w in h["words"]) and hint not in now):
            out.append((1, "「%s」是主播唸稿的語氣，這裡沒有人在播報。平常講話括號不用寫，不然就從說好的語氣挑一個。" % hint))
    said, at = [(w, words(x)) for w, _, x in lines(got)], 0
    for who, _, x in lines(now):                     # 導演寫好的：字不能改、不能換人講、先後不能調
        mine = [(k, w) for k, (w, t) in enumerate(said) if words(x) and (words(x) == t or any(said[k:n] == [(w, y) for _, y in said[k:n]] and "".join(y for _, y in said[k:n]) == words(x) for n in range(k + 2, min(k + 8, len(said)) + 1)))]
        after = [k for k, w in mine if w == who and k >= at]
        if after:
            at = after[0]
        elif bare(x):
            out.append((4, "導演寫好的這句不見了或被改過，要照抄：「%s」" % x if not mine else "「%s」是%s講的，不能換人講。" % (x, who) if all(w != who for _, w in mine) else "「%s」的先後被調過，照導演原本的順序。" % x))
    for x in filter(LOOSE.fullmatch, map(str.strip, now.splitlines())):
        if words(x) not in [t for _, t in said]:
            out.append((2, "%s這句沒寫是誰講的，挑一個在場的人講，前面寫他的名字，字不要改。" % x))
    on = {p["name"] for p in cast if any(p["name"] in x for x in rows)}
    if len(on) > max(3, most) and len(on) > len({n for n in known if n in told}):
        out.append((1, "人太多，畫面裡一次放不下，留 3 個以內：%s。" % "、".join(sorted(on))))
    if len(rows) > 32 and len(rows) > 1.6 * len(now.splitlines()):
        out.append((1, "太長了，刪到 18 行以內。"))
    return out

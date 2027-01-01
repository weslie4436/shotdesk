# -*- coding: utf-8 -*-
"""寫戲的本領：讓比較小的模型也寫得出有戲的劇本。副導（writer.py）寫一場的時候多做四件事：

  1. 先派人，把導演講的每一件事換成「誰做了什麼」；再想：機器架哪、誰瞞著什麼、哪樣東西會出現兩次、停在哪裡，一格一行（skills/play/plan.md）
  2. 照想好的寫，只帶這場用得到的技巧和示範（skills/play/cards，照想法裡的字挑）
  3. 挑：導演講的事漏拍了、把心情寫出來、把秘密講破、同一個動作寫兩次、那樣東西後來不見了
  4. 只改有毛病的那幾行，其他一個字都不動

還會記得他改過什麼（learned/你改過的.txt），下一場先看過再寫。
文字都是白話，在 skills/play；他自己寫的、看影片學來的放在資料夾 learned（同一個標題就蓋過原本的）。
這裡只管戲寫得好不好、拍不拍得出來，不管是什麼題材。
"""
import os
import random
import re

HOME = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "skills", "play")
KEYS = ("誰", "經過", "機位", "站位", "玩法", "平常", "打斷", "秘密", "露餡", "東西", "講話", "停", "最後")
PARTS = tuple("第%s段" % x for x in "一 二 三 四 五 六 七 八 九 十 十一 十二".split())      # 要寫好幾分鐘的才有：先分段，再一段一段寫
ROW = 1.7                                                  # 一行平均演幾秒。拿 20 份寫好的戲用網頁排時間量的：1.4 到 2.4 秒
MARK = "備註：想好的｜"                                    # 想好的那幾格放在劇本最後面，不拍不唸，他看得到、改得到
HINT = MARK + "改這幾行，再按「照想法寫一份新的」，就照你改的重寫"
FIXES = "你改過的.txt"                                     # 他自己那個資料夾裡的。一行一個，他可以自己刪

CASTING = """你是台灣短片的副導。導演講一個想法，你先派人，再把導演講的每一件事換成「誰做了什麼」。還不要編故事。
第一行從「誰：」開始：編號演什麼人，跟另一個人是什麼關係。導演講到幾個人就派幾個人，沒講到的不要加。
接下來導演講的每一件事寫一行，照他的號碼。「她」「對方」「同事」都換成編號，寫清楚是誰做的、對誰做、手上是什麼東西。意思不能變，先後不能換，也不要多寫別的事。

例子，只學寫法：
導演講的：
1. 老闆在修錶
2. 客人來拿
3. 他放下錢就走
誰：甲演修錶的老闆，乙演來拿錶的客人，兩個人不認識。
1. 甲低著頭，用鑷子修一支手錶。
2. 乙推門進來，跟甲說要拿錶。
3. 乙把錢放在甲面前，拿著手錶走出去。"""

PLAN = """你是台灣短片的編劇。導演講一個想法，你先不要寫劇本，先把這場戲想清楚。
照下面的格子一格寫一行，每一行都從格子的名字開始，後面接冒號，寫 15 到 45 個字。只寫看得到、聽得到的事：誰、手在做什麼、什麼東西。不寫心情，不寫比喻，不要解釋。
導演講到的事一件都不能少，也不能換掉。他沒講的，你決定，要小、要具體，是這兩個人之間真的會發生的事。

玩法有這幾種：
{ways}

秘密有這幾種：
{secrets}
{menu}
格子：
{keys}
{more}
例子，只學寫法，人、東西、故事都不要抄：
{example}"""

MUST = """
導演講的這幾件事，照這個順序，每一件都要變成看得到的動作：
%s
"""

WRITE = """
這場戲已經想好了，照這個寫，不要換成別的故事，也不要再加人：
{plan}

寫的時候：
- 開頭就是「平常」，再來才有人「打斷」。
- 「秘密」不可以有人直接講出來，只從「露餡」看得出來。
- 「東西」在前四行就要看得到，最後三行再出現一次。
- 「停」那一下：先一行動作，下一行寫（停 2 秒）。
- 最後一行就是「最後」那一格，寫完就結束，不要再加。
"""

ACTS = """你是台灣短片的編劇。導演要一齣 %s 分鐘的戲，已經想好了，你把它分成 %d 段。先不要寫劇本，只寫每一段發生什麼。
一段一行，從「%s：」開始，每行 30 到 70 個字。只寫看得到、聽得到的事，不寫心情。
- 每一段只改變一件事：多一個人知道了、少一樣東西、話收不回來了。每一行最後寫「結束的時候：……」，講清楚什麼跟這一段開頭不一樣。
- 第一段就是「平常」和「打斷」。最前面先放一個看不懂、聽不懂的小東西，後面才讓人知道那是什麼。
- 一段比一段難收拾。「停」放在倒數第二段。
- 最後一段回到開頭那個樣子，可是意思變了，用「最後」那一格收。
- 同樣的事不要發生兩次。導演講的每一件事都要分到其中一段，一件都不能少。"""

PART = """
這齣戲很長，分成 %d 段寫，每一段發生什麼：
%s

現在只寫「%s」，大約 %d 行，寫到「結束的時候」那件事就停，後面那幾段不要先寫。%s
"""

PACE = """
導演要這場像參考片段「%s」。下面是那段一個鏡頭一個鏡頭怎麼走：
%s
照它的先後、快慢，突然大聲和停下來的地方也照它。一個鏡頭寫一行「鏡頭：」，下面接一、兩行動作。
每個鏡頭都換成這場的人、拿著這場的東西，做一件作用一樣的事：那段的手伸到地上，這場就寫誰從地上撿起什麼、拿來做什麼。上面的句子不要抄。
"""

ALL = """
導演要這場有參考片「%s」整支的味道。那一支分三段走：
- %s
照它的比例安排這場：哪一段慢、哪一段快，哪裡不講話，哪裡突然很大聲，最後留多久。人、東西、地方都是這場自己的，那支裡看到的不要搬過來。
"""

MEND = """你是劇本編輯。劇本裡只有前面有編號的那幾行要改，其他的已經定了，不要再寫一次。
有編號的每一行照「怎麼改」重寫，寫成「編號｜改好的整行」，一行一個，寫完就停，不要解釋。不需要的那一行就寫「編號｜刪掉」。
格式跟原本一樣：動作用「△ 」開頭，台詞是「名字：台詞」，停頓是「（停 2 秒）」。寫了「拆開」的，可以寫成好幾行，每一行前面都寫同一個編號。
用台灣人平常講話的樣子。只寫看得到、聽得到的。"""

# 動作那一行把心情講出來了：鏡頭拍不到
MOOD = re.compile("緊張|尷尬|生氣|憤怒|氣憤|難過|傷心|悲傷|害怕|恐懼|驚恐|驚訝|震驚|錯愕|無奈|開心|高興|得意|疑惑|困惑|不解|不安|焦慮|慌張|心虛|委屈|絕望|失望|感動|溫柔|堅定|複雜|若有所思|強忍|強裝|故作|壓抑|冷漠|不耐煩|不屑|輕蔑|愧疚|自責|心疼")
# 模型沒東西寫的時候愛用的。一個沒關係，好幾個就是在湊
STOCK = re.compile("指(節|關節)(發|泛)白|嘴角(抽搐|勉強|微微|扯|上揚|抽動)|(眼睛|眼眶|雙眼)[^，。]{0,4}(泛紅|微紅|發紅|紅了|是紅的|濕)|雙手(抱胸|交叉|環胸)|嘆了?一?口?氣|深吸一?口氣|愣(住|在原地|了一下)|空氣(彷彿|好像)?凝|沉默(片刻|了一下|不語)|咬(著|緊)?(下?嘴?唇|牙)|握緊拳頭|手(還)?在(發)?抖|肩膀(僵硬|一僵)|身體(一僵|僵硬|歪向)|眼神(閃躲|空洞|複雜)|頭也不(抬|回)")
CLICHE = re.compile("誰准你|別想(糊弄|騙)|以為我不知道|我受夠了|你到底(想|要)怎[樣麼]|你以為(我|你)|我們之間|結束了|你變了|別再騙我|給我一次機會|再給我|一切都會|沒事的|加油|為什麼要這樣對我|你怎麼(可以|能)這樣")
END = re.compile("轉身(離開|走|就走)|看著[^，。]{0,8}(背影|窗外|遠方|遠處)|消失在|嘆|(畫面|鏡頭)(漸|慢慢)?(切?黑|淡出|暗)|對著鏡頭(露出|擠出)")
HIT = ("巴掌|耳光|搧|揍|踢|掐|打在|打向", "推倒|推開|用力推|摔|砸|掃到|掃落|掃掉|打翻|翻倒", "扯|搶過|搶走|搶回|撞")      # 前面的比較重
HARSH = re.compile("巴掌|耳光|打|揍|踢|推|扯|搶|摔|砸|丟|撞|掐|掃|翻")      # 想法裡講到要動手
CALM = re.compile(r"打(電話|開|工|字|掃|招呼|擾|斷|包|烊|算|聽|呵欠|哈欠|瞌睡|卡|針|擊|折|扮|雷|量|破|勾|坐|球|牌|混|發|嗝|噴嚏|鼾|理|造|架嗎)|一打|撞(見|衫|期)|推開(?!他|她|對方|人家|[A-Z]\d)[^，。；]{0,6}(?:門|窗|抽屜|椅)|推(門|薦|銷|車|出|遲|測|特|敲|託|過[去來]|給|回|到[^，。；]{0,4}[前邊旁])|把(?!他|她|對方|人家|[A-Z]\d)[^，。；]{1,8}推(?!倒|翻|[向到往在進上]{0,2}[^，。；]{1,6}(?:肩|胸口|身上|臉上|肚子|腰|背上|懷))|拉(鍊|麵|肚子|開|上|下)|倒(水|茶|數|閉|楣|酒|垃圾|帶|貼|是|也)|翻(譯|書|頁|找|桌布|臉)|丟(臉|垃圾|了工作)|搶(購|答|話|眼|先|手)|掃(地|碼|描|墓|興|帚)|摔(角|跤)|踢(球|到鐵板)")      # 有那個字，可是不是在動手
KINDS = (("巴掌|耳光|搧", "巴掌|耳光|搧|掌|甩|揮"), ("打|揍", "打|揍|拳|掌|揮|搥|捶|甩"), ("踢", "踢|踹|腳"), ("推", "推"), ("扯|搶", "扯|搶|拉|奪|拽|抓"), ("摔|砸|丟", "摔|砸|丟|扔|甩"), ("撞", "撞"), ("掐", "掐|脖子"), ("掃|翻", "掃|翻|倒|散|落"))      # 導演怎麼講，劇本裡怎麼寫都算
TOUCH = re.compile("巴掌|耳光|[搧揍踢掐扯搶抱摟吻扶餵]|打|推|撞|拉[住開扯著走回]|抓[住著]|牽[手著住]|親(?![自戚友人切手眼生])|拍(?:肩|背|她|他)|壓[住在著]")      # 兩個人要碰得到才演得出來的
MANY = re.compile("一直|不停|不斷|連續|一再|好幾[次下]|[兩三四五][次下]")      # 導演講了不只一次
FIGHT = re.compile("反撲|反擊|還手|回手")
COME = re.compile("衝進|走進|闖進|進來"), re.compile("進來|進門|走進|衝進|衝到|走到|跑到|闖|推門|靠近|過來|出現")
TOLD = re.compile(r"^△\s*(.*?)[，。、]?\s*(?:(?:小聲|大聲|低聲|輕聲|淡淡|冷冷|一邊|開口)[地的]?)?(?:說聲|說了|說|喊了|喊|問|講|回|叫|唸)[^「，。]{0,6}[：:，]?\s*「([^「」]+)」[。.]?$")      # 動作那一行裡夾了一句話
SAY = re.compile(r"^([^：:（(△]{1,12}?)\s*(?:[（(]([^）)]*)[）)])?\s*[：:]\s*(\S.*)$")
LENS = ("鏡頭", "機位", "鏡位", "備註", "場景", "時間", "地點", "人物")


def bare(s):
    return re.sub(r"[^\u3400-\u9fffA-Za-z0-9]", "", s or "")


def pairs(s):
    s = bare(s)
    return {s[i:i + 2] for i in range(len(s) - 1)}


def alike(a, b):
    """兩行有多像，0 到 1。"""
    a, b = pairs(a), pairs(b)
    return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0.0


def inside(a, b):
    """a 的每個字照順序都在 b 裡：「把報表掃到地上」和「把桌上的報表掃到地上」。"""
    it = iter(b)
    return all(c in it for c in a)


def run(a, b):
    """兩句話最長有幾個字連著一樣。"""
    a, b, best = bare(a), bare(b), 0
    for i in range(len(a)):
        while i + best < len(a) and a[i:i + best + 1] in b:
            best += 1
    return best


def same(row, own):
    """這一行跟示範一樣的是哪幾個字，照原本的標點。own 要先去掉標點。"""
    return max((row[i:j] for i in range(len(row)) for j in range(i + 7, len(row) + 1) if bare(row[i:j]) in own), key=len, default="").strip("，。、：；△ ")


def said(row):
    """這一行是台詞的話：（誰, 括號, 講什麼）。"""
    m = SAY.match(row)
    return m.groups(default="") if m and m.group(1) not in LENS else None


def parts(text):
    """一份白話的說明檔 → {小標題: [每一行]}。"" 是標題和「用在」那幾行。"""
    out, at = {"": []}, ""
    for x in text.splitlines():
        if x.startswith("## "):
            at = x[3:].strip()
            out.setdefault(at, [])
        elif x.strip():
            out[at].append(x.strip())
    return out


# 只有那支影片才有的：在畫面哪一邊、糊不糊、被誰擋住、往螢幕哪邊移
ONLY = re.compile("模糊|看不(?:清|到|見)|遮(?:擋|住|蔽)|擋住|露出|重疊$|[在從到]畫面|畫面(?:中|左|右|偏|邊)|面[向朝][左右前]|從[左右]側?[向往到][左右上下]|[往向][左右]邊?移動$")
SOME = re.compile("(?:[左右前後]邊|[左右]側|中間|[^，。的]{0,4}髮)的(?:那個)?(?:人|[男女][人生子])")


def gist(w):
    """影片裡看到的那一句，只留「人在做什麼」。在畫面哪一邊、糊不糊、被誰擋住，換一個故事用不上，小模型卻會照抄：「右手從模糊狀態向下伸向地面」。"""
    who = list(dict.fromkeys(SOME.findall(w)))
    call = lambda m: ("一個人", "另一個人", "第三個人")[min(who.index(m.group(0)), 2)]
    keep = [x.strip() for x in re.split("[，；。]", re.sub("從[^，。]{1,8}狀態(?:下|中)?|直到重疊", "", w))]
    out = SOME.sub(call, "，".join(x for x in keep if len(bare(x)) > 3 and not ONLY.search(x)))
    return "一個人" + out if out and who and not re.search("個人|兩人", out) else out


def beat(pace, sec=0.0):
    """參考片段的時間線 → 一個鏡頭一行：多久、機器怎麼動、在做什麼、哪裡突然大聲、哪裡安靜。他自己改成別的寫法的，照他的。"""
    rows = [(float(m.group(1)), m.group(2).strip()) for x in pace for m in [re.match(r"^[-•*\s]*([\d.]+)\s*秒\s*[：:]\s*(.+)$", x)] if m]
    if len(rows) < len(pace) or not any(w.startswith("換鏡頭") for _, w in rows):
        return [re.sub(r"^[-•*\s]+", "", x) for x in pace]
    cuts = [0.0] + [t for t, w in rows if w.startswith("換鏡頭")]
    ends = cuts[1:] + [max([sec] + [t for t, _ in rows] + [float(x) for _, w in rows for x in re.findall(r"^到 ([\d.]+) 秒", w)])]
    out = []
    for k, (a, b) in enumerate(zip(cuts, ends)):
        here = [(t, w) for t, w in rows if a <= t < b or t == a]
        rig = next((m.group(1) for _, w in here for m in [re.match("換鏡頭（(.+?)）", w)] if m), "")
        move = [gist(re.sub(r"^到 [\d.]+ 秒[，,]\s*", "", w)) for _, w in here if re.match(r"到 [\d.]+ 秒", w)]
        move = [x for x in move if x] or [x for x in (gist(w) for _, w in here if not re.match("換鏡頭|突然很大聲|安靜下來|「|到 ", w)) if x][:1]
        loud = [(t, w) for t, w in here if w.startswith("突然很大聲")]
        when = "" if not loud else "一切過去就很大聲" if loud[0][0] - a < 0.35 and k else "很大聲就切走" if b - loud[-1][0] < 0.45 else "中間突然很大聲"
        hush = next((m.group(1) for _, w in here for m in [re.search(r"安靜(?:下來，)? ?([\d.]+) 秒", w)] if m), "")
        tell = "；".join(filter(None, move + [when, "安靜 %s 秒" % hush if hush else "", "有人講話" if any(w.startswith("「") for _, w in here) else ""]))
        out.append("第 %d 個鏡頭，%.1f 秒%s%s" % (k + 1, b - a, "，" + ("機器甩得很快" if "太快" in rig else rig.replace("，", "、")) if rig else "", "：" + tell if tell else ""))
    return out


class Card:
    """一種戲的技巧。想：填格子的時候多想什麼；寫：下筆的時候照什麼寫。"""

    def __init__(self, text, name=""):
        p = parts(text)
        head = {m.group(1): m.group(2) for x in p[""] for m in [re.match(r"(用在|不算)\s*[：:]\s*(.+)", x)] if m}
        cut = lambda s: [w.strip() for w in re.split("[、，,]", s or "") if w.strip()]
        self.title = next((x.lstrip("# ").strip() for x in p[""] if x.startswith("#")), name)
        self.words, self.never = cut(head.get("用在")), cut(head.get("不算"))
        self.always = "每一場" in self.words
        self.think, self.write, self.demo = p.get("想", []), p.get("寫", []), p.get("例子", [])
        self.pace = p.get("節奏", [])                       # 看影片學來的那種才有
        self.sec, self.cut = (float(m.group(1)) if m else 0.0 for m in (re.search(x, "".join(p.get("量到的", []))) for x in (r"長度 ([\d.]+) 秒", r"平均 ([\d.]+) 秒切一次")))
        self.whole = any(re.match("開頭這段", re.sub(r"^[-•*\s]*[\d.]+\s*秒\s*[：:]\s*", "", x)) for x in self.pace)      # 整支的味道，不是一個鏡頭一個鏡頭學
        self.fast = bool(self.pace) and (0 < self.cut < 4 if self.cut else any("換鏡頭" in x for x in self.pace))      # 切得快，要兩台機器輪流

    def beat(self):
        """這張卡的節奏，講給寫戲的聽。"""
        if not self.whole:
            return PACE % (self.title, "\n".join(beat(self.pace, self.sec)))
        rows = []
        for x in self.pace:
            a, b = (re.sub(r"^[-•*\s]*[\d.]+\s*秒\s*[：:]\s*", "", x).split("。看到：") + [""])[:2]
            what = [w for w in map(gist, b.split("；")) if w]
            rows.append(a + ("。在做的事：" + "；".join(what) if what else ""))
        return ALL % (self.title, "\n- ".join(rows))

    def fits(self, told):
        """想法裡講到幾個字是這種戲。"""
        for w in self.never:
            told = told.replace(w, "")
        return len({w for w in self.words + [self.title] if w and w in told})


class Skill:
    def __init__(self, own="", home=HOME):
        self.home, self.own = home, own                     # own：他自己的那個資料夾

    def files(self):
        out = {}
        for d in (os.path.join(self.home, "cards"), self.own):
            for f in sorted(os.listdir(d)) if d and os.path.isdir(d) else ():
                if f.endswith(".md"):
                    with open(os.path.join(d, f), encoding="utf-8-sig", errors="replace") as g:
                        c = Card(g.read(), f[:-3])
                    out[c.title] = c                        # 同一個標題，他自己的那份蓋過原本的
        return list(out.values())

    def pick(self, told, most=2):
        """這場用得到的技巧：每一場都要的，加上想法裡講到的，最多兩種。講太多小模型反而記不住。"""
        cards = self.files()
        hit = sorted((c for c in cards if not c.always and c.fits(told)), key=lambda c: (c.title not in told, -c.fits(told)))[:most]      # 他直接講到名字的先
        mute = any(silent(c) for c in hit)
        return ([] if mute else [c for c in cards if c.always]) + hit

    def sheet(self):
        with open(os.path.join(self.home, "plan.md"), encoding="utf-8-sig") as f:
            p = parts(f.read())
        return p["玩法"], p["秘密"], p["格子"], p["例子"], p.get("寫出來", [])

    # ------------------------------------------------------------ 先想
    def cast(self, ask, told, idea, names, sex=None):
        """先派人，再把導演講的每一件事換成「誰做了什麼」。跟後面的分開問，小模型才不會把誰做的搞反。問不出來就是空的。"""
        must, two, more = events(idea), re.search("兩個?人|[她他]們兩個?|兩個[男女]", idea), ""
        her = hers(must)
        tell = [x.replace("她", "她（第 %d 件的那個人）" % (her[i] + 1), 1) if her.get(i, i) != i else x for i, x in enumerate(must)]      # 她是誰先講明，不讓小模型猜
        for warm in (0.4, 0.6) if must else ():
            got = ask(CASTING, told + "\n導演講的：\n%s\n%s" % (listed(tell), more), warm, most=500)
            who = read(got, ("誰",)).get("誰", "")
            here, rows = [n for n in names if n in who], {}
            if not two or len(here) == 2:
                break
            more = "\n這場只有兩個人，「誰」只能派兩個。「她」「他」就是這兩個人裡面的一個，不是第三個人。\n"
        else:
            if not must:
                return {}
        for m in re.finditer(r"(?m)^[\s*\-]*(\d+)\s*[.、．:：]\s*(.+)$", got) if here else ():
            x = re.sub(r"[（(]第 ?\d+ ?件[^）)]*[）)]", "", m.group(2).replace("**", "")).strip()
            if any(n in x for n in here) and not any(n in x for n in names if n not in here):
                rows.setdefault(int(m.group(1)), x)
        does = [rows[i] if i in rows and not lost([x], rows[i]) else x for i, x in enumerate(must, 1)]      # 換掉了導演的意思，就用他原本那句
        for i, x in enumerate(must[:-1]) if len(here) == 2 else ():      # 「被推的那個突然反撲」：反撲的要是前一件被推的那個，派反了就兩個人對調
            hurt = struck(does[i], here)[1] if x.startswith("其中一個") and re.search("[被挨]", x) else ""
            if hurt and struck(does[i + 1], here)[0] not in (hurt, ""):
                does[i + 1] = re.sub("|".join(map(re.escape, here)), lambda m: here[1 - here.index(m.group(0))], does[i + 1])
        return right({"誰": who, "經過": "；".join("%d. %s" % (i, x.strip("。；; ")) for i, x in enumerate(does, 1))}, idea, sex or {}) if here else {}

    def think(self, ask, told, facts="", cards=(), had=None, menu=(), names=(), idea="", sex=None):
        """想法 → {格子: 一句話}。had 是他留著或改過的那幾格，照用。menu 是這裡能怎麼擺機器，names 是有哪些演員，sex 是他們是男是女。
        想不出來就是空的，副導照以前那樣直接寫。"""
        ways, secrets, cells, example, _ = self.sheet()
        plan = dict(had or {})
        if names and not {"誰", "經過"} & set(plan):
            plan.update(self.cast(ask, told, idea, names, sex))
        must = steps(plan) or events(idea)
        keys = [k for k in KEYS if k not in ("經過", "站位") and (k != "誰" or names) and (k != "機位" or menu)]      # 站位：人比位子多的時候才有，機位挑好了才分（writer.py 的 seat）
        more = [x for c in cards for x in c.think]
        system = PLAN.format(ways="\n".join(some(ways, 4, [x for c in cards for x in ways if x.strip("- ").split("：")[0] in " ".join(c.think)])), secrets="\n".join(some(secrets, 4)),
                             menu="\n機位有這幾個：\n%s\n" % "\n".join("%d. %s" % (i + 1, x) for i, x in enumerate(menu)) if menu else "",
                             keys="\n".join(x for x in cells if re.match(r"-?\s*(%s)：" % "|".join(k for k in keys if k != "誰" or k not in plan), x)), example="\n".join(x for x in example if x.split("：")[0] in keys),
                             more="這種戲還要想：\n%s\n" % "\n".join(more) if more else "")
        only = "場上只有%s，不要再加別人。" % "、".join(n for n in names if n in plan["誰"]) if "誰" in plan and not had else ""
        note = "\n人已經派好：%s\n%s\n" % (plan["誰"], only) if only else ""
        out = leaver(must, names) if not had else ""
        facts += "\n%s最後走掉了。「最後」那一格寫留下來的人，或留下來的那樣東西。\n" % out if out else ""
        for warm in (0.8, 0.7, 0.9):
            here = [n for n in names if n in plan.get("誰", "")]
            miss = [k for k in keys if k not in plan and not (plan and k in ("誰", "機位"))]      # 這兩格沒寫，程式自己補得出來，不用再問
            gone = lost(must, show(plan, "經過")) if plan and not had and not miss else []
            if gone:                                            # 九格都填了，可是導演講的那一下不見了
                miss = ["停"]
                plan.pop("停")
            if not miss:
                break
            if len(plan) > len({"誰", "經過"} & set(plan)):
                note = "\n已經想好的：\n%s\n\n只要再寫這幾格，一格一行：%s。%s\n" % (show(plan, "經過"), "、".join(miss), only + ("裡面要寫到導演講的「%s」。" % "」「".join(gone) if gone else "") + ("「最後」寫%s或那樣東西，%s已經走了。" % ("、".join(n for n in here if n != out) or "留下來的人", out) if out and "最後" in miss else ""))
            first = next((k for k in miss if k != "誰" or "誰" not in plan), "")
            got = read(ask(system, told + facts + (MUST % listed(must) if must else "") + note + "\n第一行從「%s：」開始寫，一格一行。\n" % first, warm, most=900))      # 最後一句它最聽得進去
            if "誰" in keys and "誰" not in plan:
                who = [n for n in names if any(n in v for v in got.values())]
                if who:
                    plan["誰"] = got["誰"] if any(n in got.get("誰", "") for n in names) else "、".join(who)
            here = [n for n in names if n in plan.get("誰", "")]
            plan.update({k: v for k, v in got.items() if k in miss and k != "誰" and solid(k, v, told, example) and not (here and any(n in v and n not in here for n in names)) and not (k == "最後" and out and out in v and leaver([v], names) != out)})
        if "最後" in plan and "最後" not in (had or {}) and not out and not END.search(told):      # 導演沒講要走，它又在後面接一句「然後轉身走掉」：前面已經收完了，那半句不要
            tail = re.sub("[，。；](?:隨後|然後|接著)?[^，。；「」]{0,6}(?:%s)[^，。；]*[。]?$" % END.pattern, "。", plan["最後"])
            plan["最後"] = tail if len(bare(tail)) >= 8 else plan["最後"]
        return {k: plan[k] for k in KEYS if k in plan} if len(set(plan) - {"經過", "站位"}) >= 5 else {}

    def acts(self, ask, told, plan, much, had=None, idea=""):
        """好幾分鐘的戲先分段：{第一段: 發生什麼}。had 是他留著或改過的，照用。分不出來就是空的，當一場寫。"""
        n, must = min(len(PARTS), max(2, round(much * 60 / ROW / 20))), steps(plan) or events(idea)      # 一段大約二十行，小模型一次寫得好的就這麼長
        out = {k: v for k, v in (had or {}).items() if k in PARTS}
        for warm in (0.7, 0.8) if not out else ():
            got = read(ask(ACTS % ("%g" % much, n, "：」「".join(PARTS[:n])), told + "\n已經想好的：\n%s\n" % show(plan), warm, most=600 + 120 * n), PARTS[:n])
            if len(got) > len(out) or len(got) == len(out) and lost(must, show(out)):
                out = got
            if len(out) == n and not lost(must, show(out)):
                break
        return {k: out[k] for k in PARTS if k in out} if len(out) > 1 else {}

    def brief(self, plan, cards, idea=""):
        """接在指示最後面給它看的：導演講的每一件事、想好的那幾格，加上這場用得到的技巧和示範、他以前改過的。"""
        tips, was, must, demo = [x for c in cards for x in c.write], self.fixes()[-5:], steps(plan) or events(idea) if plan else [], ["〔%s〕\n%s" % (c.title, "\n".join(c.demo)) for c in cards if c.demo]
        *_, sheet, whole = self.sheet()
        whole = whole if plan and not any(map(silent, cards)) else []      # 整場沒人講話的，不給它看有台詞的示範
        return (MUST % listed(must) if must else "") + (WRITE.format(plan=show(plan, "經過")) if plan else "\n寫的時候：\n" if tips else "") + "".join(x + "\n" for x in tips) + (
            "\n一整場的示範。這場的秘密是「%s」，從頭到尾沒有人講出來，觀眾自己看得懂。只學怎麼藏、怎麼接，人、東西、台詞都不要抄：\n%s\n" % (read("\n".join(sheet)).get("秘密", ""), "\n".join(whole)) if whole else "") + (
            "\n幾個小片段的示範，一樣只學寫法：\n%s\n" % "\n".join(demo) if demo else "") + "".join(c.beat() for c in cards if c.pace) + (
            "\n導演以前這樣改你寫的。學他怎麼改，句子不要抄：\n%s\n" % "\n".join("- " + x for x in was) if was else "")

    # ------------------------------------------------------------ 記得他改過什麼
    def fixes(self):
        try:
            with open(os.path.join(self.own, FIXES), encoding="utf-8-sig") as f:
                return [x.strip() for x in f if x.startswith("你寫")]
        except OSError:
            return []

    def remember(self, draft, now, his=""):
        """上次那份跟他現在的劇本比一比，他改了哪幾句就記下來。his 是交出去之前他自己寫的，改自己的不算。"""
        had = self.fixes() if self.own else []
        new = [x for x in learned(draft, now, his) if x not in had] if self.own else []
        if new:
            os.makedirs(self.own, exist_ok=True)
            with open(os.path.join(self.own, FIXES), "w", encoding="utf-8-sig", newline="\r\n") as f:
                f.write("副導寫的、你後來改掉的。下一場它會先看最後五行。不想讓它學的，整行刪掉就好。\n" + "".join(x + "\n" for x in (had + new)[-200:]))
        return new

    # ------------------------------------------------------------ 只改有毛病的那幾行
    def mend(self, ask, text, bad, his=()):
        """bad 是 faults 挑出來的。一次最多改六行。"""
        rows, todo = text.splitlines(), {}
        for i, how in bad:
            if 0 <= i < len(rows) and bare(rows[i]) not in his:
                todo.setdefault(i, []).append(how)
        todo = dict(sorted(todo.items())[:6])
        if not todo:
            return text
        no, new = {i: k + 1 for k, i in enumerate(todo)}, {}
        got = ask(MEND, "劇本：\n%s\n\n只改這 %d 行：\n%s\n" % ("\n".join("%d｜%s" % (no[i], x) if i in no else x for i, x in enumerate(rows)), len(no), "\n".join("%d｜%s\n怎麼改：%s" % (no[i], rows[i], "".join(h)) for i, h in todo.items())), 0.6, most=300 + 90 * len(no))
        for x in got.splitlines():
            m = re.match(r"^[\s*\-]*(\d{1,3})\s*[｜|]\s*(.+)$", x)
            if m and 0 < int(m.group(1)) <= len(no):
                new.setdefault(list(no)[int(m.group(1)) - 1], []).append(m.group(2).strip().strip("*"))
        for i in sorted(new, reverse=True):
            if re.search(r"^[（(]?刪掉[）)。]?$|[（(]刪掉[）)]", new[i][0]):
                if any("刪掉" in h for h in todo[i]):
                    del rows[i]
                continue
            lines = shape(rows[i], new[i], any("拆開" in h for h in todo[i]), any("改成動作" in h for h in todo[i]))
            if lines:
                rows[i:i + 1] = lines
        return "\n".join(rows)


MAN = re.compile("前男友|男朋友|男友|老公|丈夫|爸爸|父親|老爸|兒子|哥哥|弟弟|爺爺|阿公|外公|叔叔|伯伯|舅舅|學長|學弟|男[的生人孩同主店客][事播員人]?|先生(?!氣)")
WOMAN = re.compile("前女友|女朋友|女友|老婆|太太|妻子|媽媽|母親|老媽|女兒|姊姊|姐姐|妹妹|奶奶|阿嬤|外婆|阿姨|姑姑|學姊|學姐|學妹|女[的生人孩同主店客][事播員人]?|小姐")


PERSON = re.compile("的人|[店職服警保行]員|員工|演員|主播|助理|老闆|同事|朋友|客|導演|記者|老師|學生|護士|醫生|警察|司機|主管|經理|室友|鄰居|房東|一個是|" + MAN.pattern + "|" + WOMAN.pattern)


def hers(must):
    """每一件事裡的「她」是第幾件講到的那個人：{第幾件: 第幾件}，從 0 算。看得準的才講：明講是女的，或前面只有一個可能的人。"""
    out, seen, she = {}, [], None
    for i, x in enumerate(must):
        at = x.find("她")
        here = [] if re.search("兩個|兩人", x) else [(i, m.group(0), m.start()) for m in PERSON.finditer(x)]
        if at >= 0 and she is None:
            had = seen + [p for p in here if p[2] < at and not x.startswith("另一個")]
            women, free = {k for k, w, _ in had if WOMAN.fullmatch(w)}, {k for k, w, _ in had if not MAN.fullmatch(w)}
            she = i if not had else min(women) if len(women) == 1 else min(free) if len(free) == 1 and sum(not MAN.fullmatch(w) for _, w, _ in had) == 1 else None
        if at >= 0 and she not in (None, i):
            out[i] = she
        elif at >= 0 and she == i:
            out.setdefault(i, i)
        seen += here
    return out


def right(plan, idea, sex):
    """導演講了是男是女，它卻派錯人的（「前男友」派給女的，還改口說是前女友）：場上的人對調，不夠就換一個人來，整張表一起換。
    sex 是 {演員: M 或 F}。導演自己點了名的不動。"""
    who = (plan or {}).get("誰") or ""
    here = sorted((n for n in sex if n in who), key=who.find)
    if not here or any(n in idea for n in sex):
        return plan
    plan, want, flip = dict(plan), {}, str.maketrans("男女", "女男")
    does = {n: re.split("[，。；、\n]|" + "|".join(map(re.escape, sex)), who.split(n, 1)[1])[0] for n in here}
    for word, s in [(m.group(0), "M") for m in MAN.finditer(idea)] + [(m.group(0), "F") for m in WOMAN.finditer(idea)]:
        n = next((n for w in (word, word.translate(flip)) for n in here if n not in want and w in does[n]), None)
        if n:
            want[n] = s
            if word not in does[n]:
                plan = {k: v.replace(word.translate(flip), word) for k, v in plan.items()}
    must = events(idea)
    for j in set(hers(must).values()):                       # 「主播稿子拿反了，她硬撐著笑」的她是主播
        n = max((n for n in here if want.get(n) != "M" and run(does[n], must[j]) > 1), key=lambda n: run(does[n], must[j]), default=None)
        if n:
            want[n] = "F"
    for s, words in (("M", MAN), ("F", re.compile(WOMAN.pattern + "|她"))):      # 「兩個女同事」就要有兩個女的
        need = 2 if re.search("[兩二]個?" + ("男" if s == "M" else "女"), idea) else 1 if words.search(idea) else 0
        free = [n for n in here if n not in want and sex[n] != s]
        while free and sum(want.get(n, sex[n]) == s for n in here) < need:
            want[free.pop()] = s
    to = {n: n for n in here if want.get(n, sex[n]) == sex[n]}
    for n in here:
        if n not in to:
            to[n] = next((m for m in here + list(sex) if sex[m] == want[n] and m not in to.values()), n)
    return {k: re.sub("|".join(map(re.escape, sorted(sex, key=len, reverse=True))), lambda m: to.get(m.group(0), m.group(0)), v) for k, v in plan.items()}


def some(rows, n, first=()):
    """從一串裡面挑幾個給它選。這種戲適合的先放；每次挑的不一樣，按「照想法寫一份新的」才會看到別的。"""
    rest = [x for x in rows if x not in first]
    random.shuffle(rest)
    return list(first)[:n] + rest[:max(0, n - len(first))]


def listed(rows):
    return "\n".join("%d. %s" % (i + 1, x) for i, x in enumerate(rows))


LEAVE = re.compile("離開|離去|走掉|就走|走人|走了|走出|出去|跑掉|走向門|走到門口")


def leaver(must, names):
    """導演講的最後一件事是誰走掉。走掉的人，結尾就不會還在。"""
    x = must[-1] if must else ""
    m = LEAVE.search(x)
    for part in (re.split("[，、]", x[:m.end()])[-1], x) if m else ():
        who = min((n for n in names if n in part), key=part.index, default="")
        if who:
            return who
    return ""


LIKE = re.compile("^(?:這場|整場|想要|希望|要|就)*(?:照|像|學|參考|有)著?(?:.{1,30}(?:感覺|節奏|味道|調調|拍法|剪法|拍)|「[^」]+」(?:那段|那樣|那支|一樣)*)的?$")      # 照「雪地打鬥」的感覺


ONE = re.compile("^((?:一直|老是|不停|不斷|原本|本來|剛剛|先)*)((?:被|挨|動手|打人|推人|罵人)[^，的]{0,8})的那一?個(?=(?:人|[男女][的生人孩]?|同事|朋友|同學|學生|客人|店員)?(?:突然|忽然|終於|最後|反|就|才|卻|也|沒|不|又|還|開始|先|一把|一拳|把|站|坐|走|跑|哭|笑|轉|衝|拿|撿|爬|倒|打|推|抓|搶|咬|踢|吐|大叫|尖叫|慢慢|直接|默默|回))")


def events(idea):
    """導演講的每一件事，一件一行。只講要幾分鐘、要像哪一段影片的那一句不算，那是拍法，不是劇情。
    「一直被推的那個突然反撲」是兩件事：有一個一直被推；他突然反撲。黏在一起的話，小模型只拍得到後面那件。"""
    idea = re.sub(r"^[^，。：:]{0,8}分(?:鐘|半)[^，。：:]{0,8}[：:]", "", idea or "")
    rows = [x.strip() for x in re.split("[，。！？；,;!?\\n]", idea) if len(bare(x)) > 3 and not (len(bare(x)) < 14 and minutes(x)) and not LIKE.match(x.strip())]
    out = []
    for x in rows:
        m = ONE.match(x)
        kind = next((a for a, b in KINDS if m and re.search(a, m.group(2))), None)
        if m and not (kind and any(re.search(a, y) for y in out for a, b in KINDS if a == kind or "巴掌" in a and kind == "打|揍")):      # 前面已經講了「打了一巴掌」，「被打的那個」就不是另一件事
            out.append("其中一個" + m.group(1) + m.group(2))
        out.append(x[len(m.group(1)):] if m else x)
    return out[:8]


def struck(row, names):
    """（誰動手, 誰被動手）。「F001 推 F002」「F002 一直被 F001 推」「F001 把 F002 推倒」都是 F001 動 F002。看不出來的是空的。"""
    at = [n for _, n in sorted((row.find(n), n) for n in names if n in row)]
    if len(at) < 2:
        return ("", at[0]) if at and re.search(re.escape(at[0]) + "[^，。；]{0,6}[被挨]", row) else (at[0] if at else "", "")
    return (at[1], at[0]) if re.search(re.escape(at[0]) + "[^，。；]{0,6}[被挨]", row) else (at[0], at[1])


def steps(plan):
    """「經過」那一格：導演講的每一件事，已經換成誰做了什麼。"""
    return [re.sub(r"^\s*\d+\s*[.、．:：]\s*", "", x).strip() for x in re.split("[；;]", (plan or {}).get("經過") or "") if bare(x)]


def lost(must, text):
    """導演講的這幾件事裡，講了要動手、這裡面卻沒有的。看的是哪一種：講了巴掌，寫「手掌甩過去」也算。"""
    out = []
    for x in must:
        y = CALM.sub("", re.sub("^[^，]{1,12}的那一?個", "", x))      # 「被推的那個」是在講誰，不是又推了一次
        want = [b for a, b in KINDS if re.search(a, y)][:1]
        if want and not re.search(want[0], CALM.sub("", text or "")) or COME[0].search(x) and not COME[1].search(text or ""):
            out.append(x)
    return out


def again(rows):
    """小模型寫長了會鬼打牆，整段又抄一次：連著兩行以上都跟前面那一段幾乎一樣的，拿掉後面那段。
    開頭那幾行到結尾再來一次是故意的，留著。回傳留下來的那幾行。"""
    i = 1
    while i < len(rows):
        best = 0
        for k in range(i):
            n = 0
            while k + n < i and i + n < len(rows) and alike(rows[k + n], rows[i + n]) >= 0.85:
                n += 1
            if n > best and not (k < 3 and n < 4 and i + n >= len(rows) - 1):
                best = n
        if best > 1:
            del rows[i:i + best]
        else:
            i += 1
    return rows


def once(rows, names=()):
    """半句話前面寫過、一模一樣的，拿掉後面那次。小模型會把「手在桌子底下攥緊包包」接在每一行後面。第一個小句留著，不然不知道是誰。"""
    seen, out, who = set(), [], "|".join(map(re.escape, names)) or "(?!)"
    for x in rows:
        if x.startswith("△"):
            part = [p for p in re.split("(?<=[，；])", x) if p]
            keep = part[:1] + [p for p in part[1:] if (len(bare(p)) < 8 or bare(re.sub(who, "", p)) not in seen) and not re.match(r"\s*(第一次是|最後一次)", p)]      # 「第一次是……」是表上的說明，不是畫面
            seen |= {bare(re.sub(who, "", p)) for p in part}
            if len(keep) < len(part):
                x = "".join(keep).rstrip("，；。") + "。"
        out.append(x)
    return out


TOWARD = "(?:對著?|跟|向|朝著?|看著|盯著|指著|問|告訴|罵|叫|推給|遞給)\\s*"


def mouth(text, names):
    """引號前面講到的人裡，是誰在講話：從最靠近引號的那個小句往前找，看那一句是誰在做事。
    「F001 掃掉報表，對著 F002 說」「F001 推開 F002，大聲說」都是 F001 講的，離引號最近的那個是聽的人、被推的人。"""
    for part in reversed(re.split("[，。；、！？]", text)):
        at = [(m.start(), n) for n in names for m in re.finditer(re.escape(n), part) if not re.search(TOWARD + "$", part[:m.start()])]
        if at:
            return min(at)[1]
    return ""


def speak(text, plan, names, told=""):
    """台詞掛錯人：想好的表裡寫明是誰講的，就照表；場上只有兩個人，卻掛在沒派到的人名下，就給沒在接話的那個。"""
    here = [n for n in names if n in (plan.get("誰") or "")]
    rows, says = text.splitlines(), {}
    for v in plan.values() if here else ():
        for m in re.finditer("「([^「」]{2,})」", v):
            who = mouth(v[:m.start()], here)
            if who:
                says.setdefault(bare(m.group(1)), who)
    talk = [(i, s) for i, s in enumerate(map(said, rows)) if s]
    for k, (i, s) in enumerate(talk):
        who = says.get(bare(s[2]))
        if not who and len(here) == 2 and s[0] in names and s[0] not in here and s[0] not in told:
            near = next((t[0] for _, t in talk[k + 1:] + talk[:k][::-1] if t[0] in here), "")
            who = next(n for n in here if n != near)
        if who and who != s[0] and s[0] in names:
            rows[i] = rows[i].replace(s[0], who, 1)
    return "\n".join(rows)


GONE = "這一行刪掉"                                          # 一定要刪、不用再問它的


def prune(text, bad, sure=False):
    """改了幾輪還是改不掉、本來就講好「不然就刪掉」的那幾行，程式直接刪。sure 是只刪一定要刪的。"""
    drop = {i for i, how in bad if re.search(GONE if sure else "不然就刪掉|換不了就刪掉|已經走了|" + GONE, how)}
    return "\n".join(x for i, x in enumerate(text.splitlines()) if i not in drop)


def tidy(text, names=()):
    """動作那一行夾著的話拆出來、沒有講出半個字的台詞改成停一下、連著停兩次的合成一次、整段或半句又抄一次的拿掉。"""
    text = "\n".join(once(again([re.sub(r"^△\s*(?=(%s)\s*([（(][^）)]*[）)])?\s*[：:])" % "|".join(map(re.escape, names)), "", x) if names else x for x in text.splitlines()]), names))      # 「△ 甲：台詞」
    out, heard = [], {bare(s[2]) for s in map(said, text.splitlines()) if s}
    for x in text.splitlines():
        if re.match("△?\\s*(結束的時候|第.{1,2}段)[：:]", x):         # 分段寫的時候，它會把那一段的說明也抄進來
            continue
        if x.startswith("鏡頭"):                                  # 參考卡上的「切過去 0.1 秒，聲音就下去」，它會抄在機位後面。那不是機器怎麼擺
            x = re.sub(r"[。，；]?[^。，；：]*(?:[\d.]+\s*秒|聲音)[^。，；]*", "", x).rstrip("。，； ") + "。" if re.search(r"[^：]*：[^。，；]*[。，；].*(?:秒|聲音)", x) else x
        m, s = TOLD.match(x), said(x)
        who = mouth(m.group(1), names) if m else ""
        if who:
            act = re.sub("[，、]?(?:隨後|然後|接著|轉頭)?%s(?:%s|[他她])$" % (TOWARD, "|".join(map(re.escape, names))), "", m.group(1).strip("，。、 "))
            if len(bare(act.replace(who, ""))) > 2:
                out.append("△ %s。" % act)
            if bare(m.group(2)) not in heard:
                out.append("%s：%s" % (who, re.sub(r"(?<![。！？!?…])$", "。", m.group(2))))
            continue
        if s and not re.sub(r"[（(][^）)]*[）)]", "", s[2]).strip("….。，、！？!?　 "):
            x = "（停 1 秒）"
        if x.startswith("（停") and out and out[-1].startswith("（停"):
            out[-1] = max(out[-1], x, key=lambda t: float((re.findall(r"[\d.]+", t) or [1])[0]))
            continue
        out.append(x)
    for i in range(len(out) - 1, 0, -1):                          # 緊接著的兩行，短的那行每個字都在長的裡面：同一件事寫了兩次，留長的
        a, b = sorted((out[i - 1], out[i]), key=lambda x: len(bare(x)))
        if a.startswith("△") and b.startswith("△") and len(bare(a)) > 7 and inside(bare(a), bare(b)) and not re.search("又|再|繼續|第[二兩三]|次", b):
            out[i - 1:i + 1] = [b]
    stops = [i for i, x in enumerate(out) if x.startswith("（停")]
    for i in sorted(sorted(stops, key=lambda i: (float((re.findall(r"[\d.]+", out[i]) or [1])[0]), -i))[:max(0, len(stops) - 3)], reverse=True):      # 一直停，真正要停的那一下就不重了。留最長的三次
        del out[i]
    return "\n".join(out)


def silent(card):
    return any("不要有台詞" in x for x in card.write)


def minutes(idea):
    """導演有沒有講這齣要幾分鐘：「五分鐘的聲音戲」「拍三分半」。「她等了十分鐘」不算。沒講就是 0。"""
    n = r"(\d+(?:\.\d+)?|[一二兩三四五六七八九十])\s*分(鐘|半)"
    m = re.search(n + r"\s*(?:左右|上下|長)?\s*的?\s*(?:(?:聲音|短|廣播|動作|一齣|一場|一段)*[戲劇片]|影片|短片|一齣|一場)", idea or "") or re.search(r"(?:長度|全長|總長|片長|寫|拍|演)\s*[：:]?\s*(?:一[齣場段支])?(?:大約|大概|差不多|約)?\s*" + n, idea or "")
    if not m:
        return 0
    return ("一二三四五六七八九十".find(m.group(1).replace("兩", "二")) + 1 or float(m.group(1))) + (0.5 if m.group(2) == "半" else 0)


def lasts(text):
    """這一段大約演幾秒。跟網頁排時間的算法差不多（app/core.js 的 speakSec、actSec），拿來算後面還要寫幾行。"""
    t = 0.0
    for x in text.splitlines():
        m, rest = said(x), re.fullmatch(r"\s*[（(]停\s*([\d.]+)\s*秒[）)]\s*", x)
        if rest:
            t += float(rest.group(1))
        elif m:
            t += max(0.5, len(bare(m[2])) / 4.6 + 0.2 * len(re.findall("[，、；：]", m[2])) + 0.42 * len(re.findall("[。！？!?]|…+", m[2][:-1]))) + 0.35
        elif x.startswith("△"):
            t += min(4.0, max(0.9, 0.8 + 0.45 * len(re.findall("[，；。、]", x.strip("。")))))
    return t


def show(plan, but=""):
    return "\n".join("%s：%s" % (k, plan[k]) for k in KEYS + PARTS if k in plan and k != but)


def read(text, keys=KEYS + PARTS):
    """它填好的格子。"""
    out = {}
    for x in (text or "").splitlines():
        m = re.match(r"^[\s*#\-•\d.、]*(%s)\**\s*[：:]\s*\**(.+)$" % "|".join(keys), x)
        if m and m.group(1) not in out:
            out[m.group(1)] = re.sub(r"\*\*", "", m.group(2)).strip()
    return out


def foreign(text, told=""):
    """中文寫到一半冒出來的英文字（真的跑過：「揮動右手，slapped 在 F002 臉上」）。導演自己寫的、平常就這樣講的不算。"""
    return next((w for w in re.findall(r"(?<![A-Za-z])[a-z]{4,}(?![A-Za-z])", text) if w not in told and w not in ("line", "wifi", "email", "vlog", "logo", "model", "case")), "")


def solid(key, text, told, example=()):
    """這一格有沒有真的想：太短、整格都在講心情、抄例子的不算。"""
    if key == "機位":
        return bool(bare(text))
    if len(bare(text)) < 6 or foreign(text, told):
        return False
    if key in ("露餡", "東西", "停", "最後") and len(bare(MOOD.sub("", text))) < 8:
        return False
    own = " ".join(example)
    return run(text, own) < 8 or run(text, told) >= 8


def shape(old, new, split=False, act=False):
    """改好的那幾行格式對不對：動作還是動作，台詞還是同一個人講。不對就不換。"""
    out, talk = [], said(old)
    if old.startswith("鏡頭"):
        return [x for x in new[:1] if x.startswith("鏡頭：")]
    for x in new if split else new[:1]:
        if re.fullmatch(r"[（(][^）)]{1,14}[）)]", x):
            if split or not talk and not old.startswith("△"):
                out.append(x)
            continue
        if talk and not act:
            m = said(x) or said("%s：%s" % (talk[0], x) if not x.startswith("△") else "")
            if m and m[0] == talk[0]:
                out.append("%s%s：%s" % (m[0], "（%s）" % m[1] if m[1] else "", m[2]))
        elif not said(x):
            x = re.sub(r"^[△▲]?\s*", "", x)
            if len(bare(x)) > 3:
                out.append("△ " + x)
    return out


def noun(text):
    """「東西」那一格講的是什麼：「一把舊傘。第一次……」→ 舊傘。"""
    x = re.split("[。，,、；：（(]", text)[0]
    x = re.sub(r"^(這|那|就)?是?(他|她|[A-Z]\d+)?的?[一兩三半幾這那]?[把個張支本杯袋盒台件條雙份包瓶串疊顆塊頂枝罐碗盤根片面隻封箱鍋桶壺籃捲組束朵]?", "", x)
    return bare(x)


def shows(thing, text):
    """這樣東西有沒有出現。名字長的只要對到兩個字，一個字的（傘、筆）要剛好有那個字。"""
    if len(thing) < 2:
        return bool(thing) and thing in text
    return any(thing[i:i + 2] in text for i in range(len(thing) - 1)) or thing[-1] in text


CUPBOARD = re.compile("(?:推開|打開|拉開|從)[^，。；]{0,5}(?:櫃(?![檯台])|冰箱|抽屜)[^，。；]{0,4}?(?:[走衝跑闖]?進來|進門|[走衝]出來|推開)")      # 它會叫人從櫃子裡走進來
CLOTH = re.compile("(?:掛|晾|披|搭|鋪|疊)[著滿了在]?[^，。；]{0,6}?(工裝褲|衣服|外套|制服|圍裙|褲子|裙子|布|毯子|毛巾|圍巾|床單)|窗簾|布簾|門簾|毯子|毛巾|抹布|桌布|地毯|帆布袋|布沙發|旗子|布條")


def faults(text, plan=None, his=(), told="", mute=False, example=(), idea="", names=(), hard=False):
    """戲的毛病：[(第幾行, 怎麼改)]。只挑程式看得準的，寫得好不好還是導演看。his 是導演自己寫的那幾行（只留字），不挑。
    idea 是導演講的那一句，names 是所有演員：講到的事漏拍了、多跑出來的人，都算毛病。hard 是場景裡少放布（他的規則有寫才挑，想法裡講到的那件不算）。"""
    rows, plan, out = text.splitlines(), plan or {}, []
    mine = [i for i, x in enumerate(rows) if bare(x) not in his and not x.startswith(("鏡頭", "備註"))]
    acts, last = [i for i in mine if rows[i].startswith("△")], max(mine, default=-1)
    stock = [i for i in acts if STOCK.search(rows[i])]
    peak = next((i for w in HIT for i in reversed(acts) if re.search(w, CALM.sub("", rows[i]))), -1)      # 最重的那一下。擠在一行裡寫完就太快了
    if peak >= 0 and (len(re.findall("[，,；]", rows[peak])) < 2 or len(bare(rows[peak])) <= 24 or not told or not HARSH.search(CALM.sub("", told))):
        peak = -1
    gone = lost(steps(plan) or events(idea), "\n".join(rows[i] for i in acts)) if plan and acts else []
    if gone:                                                 # 導演講的那一下沒拍到：接在中間偏後的那個動作後面
        i = acts[min(len(acts) - 1, len(acts) * 2 // 3)]
        how = "三、四行把它拍出來：手從哪裡過來；碰到哪裡、什麼東西先動；身體往哪邊；（停 2 秒）。" if any(HARSH.search(CALM.sub("", x)) for x in gone) else "一、兩行把它拍出來，寫清楚是誰做的。"
        out.append((i, "拆開：導演講的「%s」還沒有拍到。先照抄這一行，後面接著寫%s" % ("」「".join(gone), how)))
        peak = -1
    here = [n for n in names if n in (plan.get("誰") or "")]
    for x in (steps(plan) or events(idea)) if acts and len(here) == 2 and not gone else ():
        (doer, hurt), kind = struck(x, here), next((b for a, b in KINDS if re.search(a, CALM.sub("", x))), "")
        did = [i for i in acts if doer and struck(rows[i], here)[0] == doer and re.search(kind or HARSH.pattern, CALM.sub("", rows[i]))]
        if FIGHT.search(x) and doer and not did:
            out.append((acts[min(len(acts) - 1, len(acts) * 2 // 3)], "拆開：導演講的「%s」還沒有拍到。先照抄這一行，後面接著寫三、四行：%s哪隻手、從哪裡過來；碰到對方哪裡、什麼東西先動；對方退到哪裡；（停 2 秒）。" % (x, doer)))
        elif MANY.search(x) and kind and doer and hurt and len(did) < 2:
            i = did[0] if did else next((k for a, k in zip([-1] + acts, acts) if struck(rows[k], here)[0] == hurt and HARSH.search(CALM.sub("", rows[k])) and a >= 0), acts[len(acts) // 3])
            i = i if did else acts[max(0, acts.index(i) - 1)]
            out.append((i, "拆開：導演講的是「%s」，%s。先照抄這一行，後面接著寫%s：%s%s，寫出哪隻手、碰到%s身上哪裡；%s往後退了幾步、背後撞到什麼東西。" % (x, "這裡只有一次" if did else "還沒有拍到", "兩行" if did else "三行", doer, "又來一次" if did else "先一次，再一次", hurt, hurt)))
    who = leaver(steps(plan) or events(idea), here)
    went = next((i for i in acts if i >= last // 3 and leaver([rows[i]], here) == who), -1) if who else last
    if went < 0 and acts:
        out.append((acts[-1], "拆開：最後走掉的是%s。寫成兩行：%s怎麼走出去；留下來的人做了什麼，或那樣東西還在哪裡。" % (who, who)))
    out += [(i, "%s已經走了。這一行換成留下來的人做的事，或留下來的東西。" % who) for i in mine if -1 < went < i and who in rows[i]]
    more = [n for n in names if n not in here and n not in told] if here else []
    for i in mine:
        n = next((n for n in more if n in rows[i]), None)
        if n and len(out) < 12:
            out.append((i, "%s不在這場。這件事換成%s做，換不了就刪掉。" % (n, "或".join(here))))
    for i in acts:
        m = MOOD.search(rows[i])
        if m:
            out.append((i, "「%s」拍不到。拿掉，換成他的手或眼睛正在做什麼、碰到什麼東西。" % m.group(0)))
        elif foreign(rows[i], told):
            out.append((i, "「%s」換成中文，其他照舊。" % foreign(rows[i], told)))
        elif i in stock[1:]:
            out.append((i, "「%s」太常見。換成他手上那樣東西發生什麼事。" % STOCK.search(rows[i]).group(0)))
        m = CUPBOARD.search(rows[i])
        if m:
            out.append((i, "「%s」不對，櫃子裡走不出人。改成從門口或畫面左邊走進來，其他照舊。" % m.group(0)))
        twin = next((k for k in acts if k < i and alike(rows[k], rows[i]) >= 0.62), None)
        if twin is not None and i < last - 1:
            out.append((i, "跟前面的「%s」幾乎一樣。改成接下來發生的事，要比那一次更近一步，不然就刪掉。" % rows[twin][2:22]))
        if i == peak:
            out.append((i, "拆開：這一下太快了。寫成三、四行：起手（哪隻手、從哪裡過來）；碰到（碰到哪裡、什麼先掉）；身體（頭偏哪邊、退幾步）；（停 2 秒）。"))
    seen = {}
    for i in mine:
        s = said(rows[i])
        if not s:
            continue
        who, way, x = s
        if mute:
            out.append((i, "這場沒有人講話。改成動作：%s做一件事，讓人看得懂同一個意思。" % who))
            continue
        both = pairs(x) & pairs(plan.get("秘密"))
        if both and (run(x, plan["秘密"]) >= 6 or len(both) > 2 and len(both) >= 0.5 * len(pairs(x))):
            out.append((i, "這句把秘密講出來了。改成講一件別的小事，或只講一半。"))
        elif CLICHE.search(x):
            out.append((i, "「%s」每部戲都有人講。換成一句只有這個人、在這個地方才會講的話，跟手上的東西有關。" % CLICHE.search(x).group(0).strip("，")))
        elif len(bare(x)) > 34 and not re.search("播報|唸|旁白|OS", way + who):      # 唸稿本來就長
            out.append((i, "太長了，留最要緊的那一半，十五個字以內。"))
        twin = next((k for y, k in seen.items() if min(len(y), len(bare(x))) > 4 and (y in bare(x) or bare(x) in y)), None)
        if twin is not None and (i < last - 1 or not his):
            out.append((twin if i >= last - 1 else i, "這句%s又講了一次。換一句，讓事情往前走，不然就刪掉。" % ("最後" if i >= last - 1 else "前面講過了，")))      # 最後那句留著，改前面的
        seen.setdefault(bare(x), i)
    thing = noun(plan["東西"]) if plan.get("東西") else ""
    if thing and acts:
        if not any(shows(thing, x) for x in rows):
            out.append((acts[0], "把「%s」寫進這一行：有人正拿著它、碰到它。" % thing))
        elif not any(shows(thing, x) for x in rows[-4:]) and acts[-1] >= len(rows) - 5:
            out.append((acts[-1], "結尾要再看到「%s」。寫進這一行：它在誰手上、被放到哪裡。" % thing))
    if plan.get("最後") and last >= 0:
        stock = END.search(rows[last]) and not END.search(told)
        if stock and max((alike(x, plan["最後"]) for x in rows[max(0, last - 3):last]), default=0) >= 0.3:
            out.append((last, "前面已經收完了，%s。" % GONE))
        elif stock or max(alike(x, plan["最後"]) for x in rows[max(0, last - 2):last + 1]) < 0.12:
            out.append((last, "最後一行照想好的寫：%s" % plan["最後"]))
    for i, x in enumerate(rows) if hard else ():
        m = CLOTH.search(x) if bare(x) not in his and x.startswith(("鏡頭", "△")) else None
        if m and not any(w in told for w in [m.group(0), m.group(1) or m.group(0)]):
            out.append((i, "場景裡少放布。「%s」換成硬的東西，例如紙箱、鐵架、飲水機，或直接拿掉。" % m.group(0)))
    if example:
        own = bare(" ".join(example))
        for i in mine:
            if run(rows[i], own) >= 7 and run(rows[i], told) < 7:
                out.append((i, "「%s」是照抄的。這幾個字換成這場才有的東西和動作，其他不用動。" % same(rows[i], own)))
    return sorted(set(out))


def learned(draft, now, his=""):
    """他把副導寫的哪幾句改成什麼：["你寫「……」，他改成「……」"]。整份不一樣的是他自己重寫，不算。"""
    a, b = ([x.strip() for x in t.splitlines() if x.strip() and not x.startswith(("備註", "演員"))] for t in (draft or "", now or ""))
    same = {bare(x) for x in a} & {bare(x) for x in b}
    if len(same) < 0.4 * len(a) or not a:
        return []
    import difflib
    out, clip, his = [], lambda x: re.sub(r"^△\s*", "", x)[:60], {bare(x) for x in (his or "").splitlines()}
    for op, i, j, m, n in difflib.SequenceMatcher(None, [bare(x) for x in a], [bare(x) for x in b], autojunk=False).get_opcodes():
        old, new = a[i:j], b[m:n]
        if any(bare(x) in his for x in old):
            continue
        if op == "replace" and len(old) == len(new):
            out += ["你寫「%s」，他改成「%s」。" % (clip(x), clip(y)) for x, y in zip(old, new) if bare(x) != bare(y)]
        elif op == "replace" and len(old) <= 4:
            out.append("你寫「%s」，他改成「%s」。" % ("／".join(map(clip, old)), "／".join(map(clip, new[:5]))))
        elif op == "delete" and len(old) <= 3:
            out += ["你寫「%s」，他整行刪掉。" % clip(x) for x in old if len(bare(x)) > 3]
    return out[:8]


def notes(plan):
    """想好的那幾格，放在劇本最後面給他看。"""
    return "\n".join([HINT] + [MARK + x for x in show(plan).splitlines()]) if plan else ""


def split(text):
    """（劇本, 他留著或改過的那幾格）。"""
    rows = (text or "").splitlines()
    plan = read("\n".join(x.split("｜", 1)[1] for x in rows if x.startswith(MARK)))
    return "\n".join(x for x in rows if not x.startswith(MARK)), plan


def keep(mine, last, idea):
    """他按「照想法寫一份新的」：劇本裡留著的那幾格要不要照用。一格都沒改就是想看不一樣的，重新想；有改過才照他的。"""
    was = (last or {}).get("plan") or {}
    his = {k: v for k, v in mine.items() if bare(v) != bare(was.get(k))}
    return {} if was and not his else mine if not was or bare((last or {}).get("idea")) == bare(idea) else his

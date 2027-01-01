# -*- coding: utf-8 -*-
"""主機端的共同規則：命名、長度、指紋、缺料、重跑上限。

規則表只有一份：app/rules.js。這裡的算法要和 app/core.js 一樣，tests/test_same.py 會比對。
"""
import functools
import json
import math
import os
import re
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def js_json(path):
    """讀 app/ 和 specs/ 底下那種「window.名字 = {純 JSON};」的檔。"""
    with open(path, encoding="utf-8") as f:
        s = f.read()
    return json.loads(s[s.index("{", s.index("window.")):s.rindex("}") + 1])


R = js_json(os.path.join(ROOT, "app", "rules.js"))
L = R["limits"]
TUNE = R["tune"]                # 進階設定沒改過的時候用這一組：一晚拍幾支、同樣設定最多幾支、壞掉要不要當晚補拍、加速、步數
FPS = L["fps"]
NAME = re.compile(r"^(F\d{3})(?:_(SC\d{2}))?(?:_([CL]\d{3}))?(?:_([TVSX]\d{2}|[UR][0-9a-z]{4}))?$")


def table(key):
    return {x["key"]: x for x in R[key]}


def build_of(p):
    """這個人有哪幾條體型。有的欄位只有女生有。跟網頁的 SD.buildOf 一樣。"""
    return [b for b in R["build"] if b.get("sex") in (None, p.get("sex") or "F")]


GARB, WORN = (re.compile(R["garb"][k], re.A | re.I) for k in ("is", "not"))


def garb(text):
    """這段特徵裡寫到衣服的那幾句。頭套、項鍊、蝴蝶結是認人用的，算特徵，不算衣服。跟網頁的 SD.garb 一樣。"""
    return [x for x in (y.strip() for y in re.split("[；;，,、。.\n]", text or "")) if GARB.search(x) and not WORN.search(x)]


DEEDS = {k: re.compile(v, re.I) for k, v in R["deeds"].items()}


def deed(x):
    """劇本括號裡的這一小段是動作（走進來、點點頭、把門關上），不是怎麼講。跟網頁的 SD.deed 一樣，字的表在 rules.js。"""
    hand = lambda t: DEEDS["hand"].search(t) and t != "低頭"
    return bool(not DEEDS["not"].search(x) and not re.search("^[低垂][下著了]?頭$", x)
                and (DEEDS["move"].search(x) or DEEDS["body"].search(x) or hand(x) or hand(re.sub("^[^，]{1,4}?[著地]", "", x, count=1))))


def studio():
    """攝影棚和更衣室的尺寸、機位、站位。網頁的灰模看同一份。"""
    return js_json(os.path.join(ROOT, "specs", "studio.js"))


def sets():
    """學校、銀行、辦公室那幾個很多間房的場景，照編號查。網頁的灰模看同一份。"""
    return {s["id"]: s for s in js_json(os.path.join(ROOT, "specs", "sets.js"))["sets"]}


def kinds():
    """家具的積木表，好幾個場景共用。"""
    return js_json(os.path.join(ROOT, "specs", "sets.js"))["kinds"]


@functools.lru_cache(maxsize=1)
def built():
    """照尺寸蓋好的場景有哪幾個：[(編號, 名字)]，攝影棚排第一個。"""
    return [("SET01", "小新聞棚")] + [(k, s["name"]) for k, s in sets().items() if k != "SET01"]


def with_places(lib):
    """照尺寸蓋好的場景本來就在清單裡，跟網頁的 withPlace 一樣。網頁只是補給他看，沒有存回家；主機自己也要補，
    不然他選了「高中教室」，主機查不到，就默默當成攝影棚，副導寫的機位、整支片的底聲都是錯的。"""
    l = lib["places"] = lib.get("places") or []
    have = {p.get("id") for p in l}
    new = [{"id": k, "name": name, "studio": k, "note": "", "img": {}} for k, name in built() if k not in have]
    first = new[:1] if new and new[0]["id"] == "SET01" else []
    l[:0] = first
    l += new[len(first):]
    return lib


def set_of(place):
    """這場戲在哪個照尺寸蓋好的場景。沒寫場景的就是攝影棚。自己拍的空景沒有尺寸表，先看 photo 再來問這裡。"""
    return sets().get(place) or studio()


def bed_of(place):
    """這個場景平常的聲音（底聲），跟 app/core.js 的 SD.bedOf 一樣：他選的（bed）；沒選過就照場景配，都沒有就是冷氣。none 是不要，own 是他自己錄的那段（tape）。"""
    p = place or {}
    k = p.get("bed") or R["bed_at"].get(p.get("id")) or "ac"
    return {"key": "" if k in ("none", "own") else k if any(b["key"] == k for b in R["beds"]) else "ac",
            "id": p.get("tape") or "" if k == "own" else "", "db": R["bed_db"] + (p.get("loud") or 0)}


def plate_of(place, cam, light, people=()):
    """這個機位、這種燈光的空景圖是哪一張，跟 app/data.js 的 SD.plateOf 一樣。更衣室的播出中和開播前是同一張；有人脫了外套，用外套還掛著的那張（_x）。"""
    img = (place or {}).get("img") or {}
    side = bool(next((c for c in set_of((place or {}).get("id"))["cams"] if c["id"] == cam), {}).get("room"))
    off = side and any(p.get("top") for p in people or [])
    for l in ("L1", "L2") if side and light == "L1" else (light or "L1",):
        k = "%s_%s" % (cam, l)
        if (off and img.get(k + "_x")) or img.get(k):
            return (off and img.get(k + "_x")) or img[k]
    return ""


def rnd(x):
    """和 JavaScript 的 Math.round 一樣，.5 一律往上。Python 內建的 round 會四捨六入五成雙，兩邊會對不起來。"""
    return math.floor(x + 0.5)


def full(*ids):
    return "_".join(i if isinstance(i, str) else i["id"] for i in ids)


def parse_name(s):
    m = NAME.match(s or "")
    return dict(zip(("film", "scene", "item", "version"), (g or "" for g in m.groups()))) if m else None


def frames(sec):
    """影片模型只收 17k+5 格，而且最少 124 格。往上取。"""
    n = max(L["min_frames"], min(L["max_frames"], rnd(sec * FPS)))
    while n % 17 != 5:
        n += 1
    return min(n, L["max_frames"])


def keep_frames(cut):
    """真正要留下來的格數，多生的會剪掉。"""
    return max(1, rnd((cut["out"] - cut["in"]) * FPS))


def lines_in(lines, a, b):
    hit = [l for l in lines or [] if l["at"] < b - 0.05 and l["at"] + l["dur"] > a + 0.05]
    return sorted(hit, key=lambda l: l["at"])


def lead(l):
    """開口前先做的事（現在只有嘆氣）。只有台詞才有。"""
    return l.get("lead") if l["kind"] == "say" else None


def said_text(l):
    """這句話連同開口前那聲嘆氣（lead）。算設定有沒有改過、聲音是不是舊的詞，都看這個。"""
    return ("（%s）" % l["lead"] if lead(l) else "") + (l.get("text") or "")


TONE = "語氣："                                        # 他自己形容的語氣，請副導翻的時候前面加這個，翻法跟動作不一樣


def tell_of(l):
    """這句要怎麼講：清單上的語氣，加上他自己形容的（mood）。語氣改了，聲音和片子都算舊的。跟網頁的 SD.tellOf 一樣。"""
    return (l.get("how") or "") + ("｜" + l["mood"] if l.get("mood") else "")


CODE = re.compile(r"^[FM]\d{3}$")                     # 演員的流水號：女生 F001 起、男生 M001 起
CALL = re.compile(r"(?<![A-Za-z0-9０-９播])(?<!播 )[FMＦＭ]\s?[0-9０-９]{1,5}(?![A-Za-z0-9０-９]|\s*(?:賽車|比賽|轉播|賽事|車隊|筆電|晶片|電腦|手機))", re.I)


def code_of(s):
    """f1、F01、F0001（副導真的會多寫一個 0）、全形的 Ｆ００１ → F001。不是流水號就是空的。跟 app/core.js 的 SD.codeOf 一樣。"""
    m = re.fullmatch(r"\s*([FM])\s?([0-9]{1,5})\s*", unicodedata.normalize("NFKC", str(s or "")), re.I)
    return "%s%03d" % (m.group(1).upper(), int(m.group(2))) if m and 0 < int(m.group(2)) < 1000 else ""


def called(text, people):
    """動作裡叫演員的各種寫法，都換成他的名字：f1、F01，還有別名（「值班店長」）。跟 app/core.js 的 callsIn 一樣。"""
    by = {code_of(p.get("name")): p["name"] for p in people if code_of(p.get("name"))}
    out = CALL.sub(lambda m: by.get(code_of(m.group())) or m.group(), text or "")
    also = [p for p in people if p.get("name") and len(p.get("alias") or "") > 1 and not any(p["alias"] in (q.get("name") or "") for q in people)]
    for p in sorted(also, key=lambda p: -len(p["alias"])):
        out = re.sub(re.escape(p["alias"]) + "(?!室|辦公|椅|桌|車|家|台|的位子)", lambda m, n=p["name"]: n, out)
    return out


# 後面接得了人的字：「走到 F019 旁邊」「看著 F019」。中間那個空格只是排版
ONTO = r"([到對看向給跟和與及朝往在把將從讓叫陪幫被找等瞪望拉推抱拍碰靠牽扶問訴遞離過住的同像比搶追攔擋請是見聽學繞盯喊罵捏踢抓拿用換]|[看對拉抱跟牽扶靠瞪盯望指追陪守圍等抓推摟摸]著)\s+(?=[A-Za-z0-9])|(?<=[\u3400-\u9fff])\s+(?=[A-Za-z0-9]+\s*(?:的|一[眼下把]|旁|身[邊旁上]|面前|耳|肩)|(?!%s)[A-Za-z0-9])"


def apart(text, people=()):
    """一個 cut 的動作拆成一句一句。網頁把好幾件事用空格接成一串（「F001坐下 F019走進來」）；他自己在分鏡頁打的，名字前後也會空一格，那種不能拆。空格後面不是人名的（「在播 F1」「過了 2 秒」）也不拆。"""
    names = "|".join([re.escape(p["name"]) for p in people if re.match("[A-Za-z0-9]", p.get("name") or "")] + [r"[FM]\d{3}(?!\d)"])
    return [x.strip() for x in re.split(r"(?<=[。；！？!?;\n])|(?<=[\u3400-\u9fff）」])\s+", re.sub(ONTO % ("(?:%s)" % names), lambda m: m.group(1) or "", text or "")) if x.strip()]


def who_is(name, people, whole=False):
    """劇本上冒號前面寫的是誰：名字、編號、流水號、別名，寫一半、多幾個字也認（whole：整個就是他的名字才算）。跟 app/core.js 的 whoIs 一樣。"""
    code, one, some = code_of(name), lambda f: next((p for p in people if f(p)), None), [code_of(m.group()) for m in CALL.finditer(name or "")]
    said = lambda p: p.get("name") or ""
    also = lambda p: p.get("alias") or ""
    exact = (one(lambda p: name in (said(p), p.get("id"))) or (code and one(lambda p: code_of(said(p)) == code)) or one(lambda p: also(p) == name)) if name else None
    return exact if exact or whole or not name else (one(lambda p: code_of(said(p)) in some if code_of(said(p)) else said(p) and (said(p) in name or name in said(p))) or one(lambda p: also(p) and (name in also(p) or also(p) in name))) or None


def beside(sc, l):
    """這口氣是接著哪句話的。先看後面（吸氣是為了講話），隔超過 1.5 秒才看前面；寫明是誰的，就只找他講的。"""
    say = [x for x in sc.get("lines") or [] if x["kind"] == "say" and (x.get("text") or "").strip() and (not (l.get("who") or l.get("name")) or (x.get("who") or "", x.get("name") or "") == (l.get("who") or "", l.get("name") or ""))]
    end = l["at"] + l["dur"]
    after, before = [x for x in say if x["at"] >= l["at"]], [x for x in say if x["at"] < l["at"]]
    a, b = min(after, key=lambda x: x["at"], default=None), max(before, key=lambda x: x["at"], default=None)
    if a and b and a["at"] - end > 1.5 and l["at"] - b["at"] - b["dur"] <= 1.5:
        return b
    return a or b


def moved(lines, c, shift):
    """嘴整段慢幾格，就把這個 cut 裡畫面上的人講的話往後挪幾格（負的往前）。畫面外的人不動。"""
    def mine(l):
        return l["kind"] in ("say", "breath") and not (l.get("face") or "cam").startswith("off") and c["in"] - 0.05 <= l["at"] < c["out"] - 0.05
    return [{**l, "at": round(l["at"] + shift / FPS, 3)} if shift and mine(l) else l for l in lines or []]


def takes_of(takes, scene, cut):
    return sorted((t for t in takes if t["scene"] == scene["id"] and t["cut"] == cut["id"]), key=lambda t: t["n"])


def passed(takes, scene, cut):
    return next((t for t in takes_of(takes, scene, cut) if t.get("verdict") == "pass"), None)


def source(takes, scene, cut, prev):
    """接前一支影片時用哪一支：通過的優先。勾了「不等我挑」就先拿最新拍好、你沒判不行的那支。"""
    p = passed(takes, scene, prev)
    if p or not cut.get("auto"):
        return p
    got = [t for t in takes_of(takes, scene, prev) if t.get("state") == "done" and t.get("verdict") != "fail"]
    return got[-1] if got else None


def mended(take, cut):
    """這支現在用的是不是修好的那一版。你說要用原本的，記在 cut 的 raw。"""
    return bool((take.get("fix") or {}).get("id")) and take["id"] not in (cut.get("raw") or [])


def clip_id(take, cut):
    """片子裡用的是哪個檔：修好的那支，或原來那支。"""
    return take["fix"]["id"] if mended(take, cut) else take["id"]


def qa_of(take, cut):
    """檢查結果。背景、顏色修過的，看修好之後再檢查一次的。"""
    return (mended(take, cut) and take["fix"].get("qa")) or take.get("qa")


def tail_id(take, cut):
    """這支在片子裡的最後一格。cut 後來剪短了，就是剪短後的那一格。
    背景或顏色修過的（own）接修好、還沒貼字的那份；只有貼字的接原來那支。貼上去的字不能給模型看到，它會自己亂改。"""
    n, own = rnd((cut["out"] - cut["in"]) * FPS), mended(take, cut) and take["fix"].get("own")
    clip = own or take["id"]
    return "%s_tail%d" % (clip, n) if 0 < n < (take.get("frames") or 0) else clip + "_tail" if own else take.get("tail")


def first_of(scene, i):
    """首幀從哪裡來：自己選的、前一個 cut 的尾幀靜圖、或前一支實際影片。"""
    c = scene["cuts"][i]
    p = scene["cuts"][i - 1] if i > 0 else None
    link = c.get("link", "none")
    if link == "none" or not p:
        return {"id": c.get("first"), "from": "own", "prev": None}
    if link == "still":
        return {"id": p.get("last"), "from": "still", "prev": p}
    return {"id": None, "from": link, "prev": p}


def missing(scene, i, takes):
    c, out = scene["cuts"][i], []
    said = [l for l in lines_in(scene.get("lines"), c["in"], c["out"]) if l["kind"] in ("say", "breath")]
    if any(l["kind"] == "say" and not l.get("audio") for l in said):
        out.append("聲音")
    if not (c.get("act") or "").strip() and not said:
        out.append("動作")                                  # 有人在講話就拍得成，不用另外寫動作
    if c.get("route", "fl") != "ref":
        f = first_of(scene, i)
        if f["from"] in ("take", "motion"):
            if not source(takes, scene, c, f["prev"]):
                out.append("前一個 cut 還沒拍好" if c.get("auto") else "前一個 cut 還沒通過")
        elif not f["id"]:
            out.append("前一個 cut 的尾幀" if f["from"] == "still" else "首幀")
        if not c.get("last"):
            out.append("尾幀")
    if c.get("route", "fl") != "fl" and c.get("who") and not (c.get("refs") or {}).get("face"):
        out.append("臉部參考")
    return out


def hash16(s):
    a, b = 0x811C9DC5, 0x01000193
    for x in s.encode("utf-8"):
        a = ((a ^ x) * 16777619) & 0xFFFFFFFF
        b = ((b ^ x) * 2246822519) & 0xFFFFFFFF
    return "%08x%08x" % (a, b)


def _block_text(c):
    """只看首尾幀的拍法，站位已經在圖裡了；看參考圖的拍法才會把站位寫進提示詞。"""
    if c.get("route", "fl") == "fl":
        return ""
    b = c.get("block") or {}
    return "|".join(";".join(",".join([p.get(k) or "" for k in ("who", "mark", "pose", "top")] + ([p["turn"]] if p.get("turn") else []) + (["w%d" % p["way"]] if p.get("way") is not None else [])) for p in b.get(w) or [])
                    for w in ("first", "last"))


def _where(scene):
    place = scene.get("place") or "SET01"
    return ("" if place == "SET01" else place + " ") + (scene.get("light") or "L1")


def _suits(scene, c):
    """看參考圖的拍法，衣服寫在提示詞裡，這場換了一套就是新的一輪。首尾幀拍法只看圖，圖換了才算。"""
    wear = scene.get("wear") or {}
    return "" if c.get("route", "fl") == "fl" else "".join(" %s=%s" % (w, wear[w]) for w in c.get("who") or [] if wear.get(w))


def fingerprint(film, scene, i):
    """內容指紋。提示詞、首尾幀、聲音、長度都沒變，指紋就一樣；重跑次數照它算。"""
    c, f = scene["cuts"][i], first_of(scene, i)

    def fr(t):
        return str(rnd(t * FPS))
    refs = c.get("refs") or {}
    bag = [film.get("ratio") or "", (film.get("look") or {}).get("note") or "", c.get("route", "fl"),
           "free" if c.get("lock") is False else "hear" if c.get("hear") else "lock", c.get("cam") or "", c.get("move") or "", c.get("act") or "",
           c.get("note") or "", c.get("link") or "", f["id"] or "", c.get("last") or ""]
    bag += [refs.get(r["key"]) or "" for r in R["refs"]] + list(c.get("who") or [])
    bag += [fr(c["out"] - c["in"]), _where(scene) + _suits(scene, c), _block_text(c)]
    for l in lines_in(scene.get("lines"), c["in"], c["out"]):
        bag += [l["kind"], l.get("who") or "", said_text(l), tell_of(l), (l.get("face") or "") + (">" + l["to"] if l.get("to") else ""),
                l.get("audio") or "", fr(l["at"] - c["in"]), fr(l["dur"])]
    return hash16("\x01".join(bag))


def takes_per(cut, tune=TUNE):
    """一個晚上拍幾支：這個 cut 自己有寫就照它，沒寫照進階設定。"""
    return cut.get("takes") or tune["takes"]


def limit(cut, tune=TUNE):
    """同樣的設定最多跑幾次。驗證用的 cut（all）要每一支都判才算得出比例，所以寫幾支就剛好拍幾支。"""
    n = takes_per(cut, tune)
    return n if cut.get("all") else max(tune["tries"], n)


def tries_left(takes, scene, cut, fp, tune=TUNE):
    """同樣的設定還能再跑幾次。上限寫在設定裡，不靠自覺。"""
    used = sum(1 for t in takes_of(takes, scene, cut) if t.get("fp") == fp and t.get("state") in ("done", "queued", "running"))
    return max(0, limit(cut, tune) - used)


def state(film, scene, i, takes, tune=TUNE):
    """這個 cut 現在是什麼狀態，跟 app/core.js 的 cutState 同一套（不管「排隊中」，那是網頁自己看工作單）。"""
    c, fp = scene["cuts"][i], fingerprint(film, scene, i)
    done = [t for t in takes_of(takes, scene, c) if t.get("state") == "done"]
    same = [t for t in done if t.get("fp") == fp]
    if passed(takes, scene, c) and not c.get("all"):
        return "pass"
    if any(not t.get("verdict") for t in done):
        return "review"
    if missing(scene, i, takes):
        return "short"
    if same and len(same) >= limit(c, tune):
        return "pass" if c.get("all") and any(t.get("verdict") == "pass" for t in same) else "stuck"
    return "fail" if same and not c.get("all") else "ready"


def tonight(film, takes, tune=TUNE):
    """今晚要拍的：[{scene, cut, lap, frames, model}]。每個 cut 先都有第 1 支，再輪第 2 支。"""
    out, model = [], {r["key"]: r["model"] for r in R["routes"]}
    for sc in film.get("scenes", []):
        for i, c in enumerate(sc.get("cuts", [])):
            if c.get("on") is False or (missing(sc, i, takes) if c.get("all") else state(film, sc, i, takes, tune) not in ("ready", "fail")):
                continue
            fp = fingerprint(film, sc, i)
            n = min(tries_left(takes, sc, c, fp, tune), takes_per(c, tune))
            out += [{"scene": sc["id"], "cut": c["id"], "lap": k, "frames": frames(c["out"] - c["in"]), "model": model.get(c.get("route", "fl"), ""), "fp": fp} for k in range(n)]
    return sorted(out, key=lambda x: x["lap"])


def find(film, scene_id, cut_id):
    """回傳 (場, 第幾個 cut)。找不到就 (None, -1)。"""
    for sc in film.get("scenes", []):
        if sc["id"] == scene_id:
            for i, c in enumerate(sc.get("cuts", [])):
                if c["id"] == cut_id:
                    return sc, i
    return None, -1


def order(jobs):
    """整夜的順序：先讓每個 cut 都有第 1 支，再輪第 2 支。就算天亮前跑不完，早上每個 cut 都有東西可以看。
    同一輪裡，同一種模型排在一起，少換幾次模型。"""
    rank = {"voice": 0, "still": 1, "preview": 2, "video": 3}
    return sorted(jobs, key=lambda j: (-j.get("urgent", 0), rank.get(j["kind"], 9), j.get("lap", 0), j.get("model", ""), j.get("made", 0), j.get("n", 0)))


def minutes(hhmm):
    h, m = str(hhmm).split(":")
    return int(h) * 60 + int(m)


def in_night(now_min, start, end):
    s, e = minutes(start), minutes(end)
    if s == e:
        return True
    return s <= now_min < e if s < e else (now_min >= s or now_min < e)


def left_tonight(now_min, start, end):
    """離收工還有幾分鐘；不在夜班時間就是 0。"""
    if not in_night(now_min, start, end):
        return 0
    return 1440 if minutes(start) == minutes(end) else (minutes(end) - now_min) % 1440

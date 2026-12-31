# -*- coding: utf-8 -*-
"""對照組：固定一組題目，換一顆靜圖模型、或改了餵圖的方式，就再考一次，分數放在同一頁直接比。由「比靜圖」那個檔叫起來。

題目是一包凍住的資料：人、衣服、站位圖、要出哪幾張。裡面有角色的照片，不進 GitHub，放在 shotdesk-home/exam/題目。之後選角、服裝庫怎麼改，題目都不變，分數才能比。
考的就是平常出靜圖那一套（night.do_still：寫提示詞、挑參考圖、出圖、比臉、把臉貼回去），所以程式改了餵法，分數也會跟著動。同一題每次用同一組亂數。
電腦裡抓齊的靜圖模型每一顆都考一輪。進階設定選的那一顆不會被動到，要不要換你自己按。
題目裡有一組是固定的（fixed）：每換一顆模型、每改一次餵圖的方式都考它，排最前面先考，成績頁最上面一張小表只比它。只考這一組：main.py --exam 1 --fixed --say 這輪改了什麼
比臉、貼臉的程式（heads.py）改過的話，以前考的會先照新的重比、重貼一次，不重畫，新的舊的才能放在一起比。

  題目/題目.json   name 這包叫什麼、note 看成績的人要知道的事、library 人和衣服（跟選角的資料同一個寫法）、films 要用到的戲、asks 每一題：
                   key 代號、title 考什麼、keep 要守住什麼、job 平常送去出靜圖的那張單子、most 最多給幾張圖看（不寫就看那顆模型）、fixed 固定的那一組才寫，寫這題在看什麼、
                   own 照平常換衣服那樣從他自己的照片開始畫（不寫就整張從頭畫）、answer 標準答案 [{file, say, row}]，row：all 跟全身那排放、bad 以前畫錯的樣子（失敗分類用的，也跟全身那排放）、face 跟臉放、more 再下一排
                   more 圖旁邊記的事 {圖的編號: {seen 誰在畫面的哪裡、關節在哪（網頁排站位圖時記的那份）、suit 首幀上誰穿哪一套}}。站位圖沒帶 seen，大顆的只看得到灰色假人
  題目/圖/         檔名就是圖的編號
  日期-時間-模型/   那一輪出的圖和 成績.json
  成績.html        全部放在一起比
"""
import copy
import datetime
import hashlib
import html
import itertools
import json
import os
import shutil
import statistics
import tempfile
import threading
import time
import traceback
import zipfile
from importlib.util import find_spec

from PIL import Image

import core
import engine as eng
import heads
import models
import night
import parts as kit
import proc
import prompt
import seeds
from store import Store, now
from trial import Screen, span

FAIL = (proc.Dead, eng.Refused, night.NotReady, RuntimeError, KeyError, OSError, ValueError)
PACK, SCORE, PAGE = "題目", "成績.json", "成績.html"


# ------------------------------------------------------------ 題目
def pack(folder):
    """讀一包題目，圖都要在。不對就丟 ValueError，講哪裡不對。"""
    at = os.path.join(folder, "題目.json")
    if not os.path.isfile(at):
        raise ValueError("「%s」裡面沒有 題目.json，不是題目包" % os.path.basename(os.path.normpath(folder)))
    with open(at, encoding="utf-8-sig") as f:
        d = json.load(f)
    d["pics"] = {os.path.splitext(f)[0]: os.path.join(folder, "圖", f) for f in sorted(os.listdir(os.path.join(folder, "圖"))) if f.lower().endswith(seeds.PICS)}
    lib = d["library"]
    want = [m for p in lib["people"] for m in p["img"].values()] + [w["img"] for w in lib.get("wardrobe") or []] + [q["job"]["layout"] for q in d["asks"] if q["job"].get("layout")]
    lost = [m for m in want if m not in d["pics"]] + [a["file"] for q in d["asks"] for a in q.get("answer") or [] if not os.path.isfile(os.path.join(folder, a["file"]))]
    if lost:
        raise ValueError("題目包少了 %d 張圖：%s" % (len(lost), "、".join(lost[:5])))
    d["asks"].sort(key=lambda q: not q.get("fixed"))          # 固定那組先考，考到一半停掉也比得到
    return d


def take_in(cfg, folder):
    """把拖進來的題目包放好，資料夾或壓縮檔都可以。包裡附的舊成績一起收，才有得比；已經有的那幾輪不動。"""
    if os.path.isfile(folder):
        with tempfile.TemporaryDirectory() as tmp:
            try:
                with zipfile.ZipFile(folder) as z:
                    z.extractall(tmp)
            except zipfile.BadZipFile:
                raise ValueError("「%s」不是壓縮檔，或沒有下載完整" % os.path.basename(folder)) from None
            inside = next((d for d, _, files in os.walk(tmp) if "題目.json" in files), tmp)      # 壓縮檔裡面常常多包一層資料夾
            return take_in(cfg, inside)
    pack(folder)
    top = cfg.path("data", "..", "exam")
    if os.path.abspath(folder) != os.path.abspath(os.path.join(top, PACK)):
        os.makedirs(top, exist_ok=True)
        shutil.rmtree(os.path.join(top, PACK), ignore_errors=True)
        shutil.copytree(folder, os.path.join(top, PACK), ignore=shutil.ignore_patterns("成績"))
        old = os.path.join(folder, "成績")
        for d in sorted(os.listdir(old)) if os.path.isdir(old) else []:
            if not os.path.isdir(os.path.join(top, d)):
                shutil.copytree(os.path.join(old, d), os.path.join(top, d))


def lay(store, d):
    """把題目擺進一個全新的素材庫。"""
    for mid, src in d["pics"].items():
        to = store.path("library", os.path.basename(src))
        shutil.copyfile(src, to)
        w, h = seeds.picture_size(to)
        store.add_media(mid, "layout" if "_G" in mid else "still", to, w=w, h=h, **(d.get("more") or {}).get(mid, {}))
    store.save_library(d["library"], 0)
    films = copy.deepcopy(d.get("films") or [])
    for q in d["asks"]:                      # 首尾幀的題目可以附一張挑好的構圖（draft）：能照構圖畫的那幾顆（graph.STILL 的 draft），正式的是照它畫的。每一顆都看同一張，才比得出是模型的差別
        j, film = q["job"], next((f for f in films if f["id"] == q["job"].get("film")), None)
        if q.get("draft") and film:
            sc, i = core.find(film, j["scene"], j["cut"])
            sc["cuts"][i]["last" if j.get("which") == "last" else "first"] = q["draft"]
            m = next(m for m in store.media(q["draft"]) if m["id"] == q["draft"])
            store.add_media(q["draft"], "still", store.media_path(q["draft"]), **{**(d.get("more") or {}).get(q["draft"], {}), "w": m["w"], "h": m["h"], "rough": True, "layout": j.get("layout")})
    for film in films:
        store.save_film(film, 0)


# ------------------------------------------------------------ 考一輪
class Crew(night.Night):
    cap = 0                                                   # 這一題最多給幾張圖看

    def most(self, seat="still"):
        return min(self.cap or 99, super().most(seat))

    def crowded(self, j, who):
        """平常畫不對就不畫。考試就是要看它現在畫不畫得對，照畫。"""


class Sitting:
    """一顆模型考一輪。"""

    def __init__(self, cfg, value, d, folder, make):
        self.cfg, self.d, self.folder = copy.deepcopy(cfg), d, folder
        self.cfg.file, self.cfg["models"]["still"] = "", value    # 只有這一輪用它，設定檔不動
        shutil.rmtree(os.path.join(folder, "tmp"), ignore_errors=True)      # 上次考到一半視窗被關掉，會留在這裡
        self.store = Store(os.path.join(folder, "tmp"))
        lay(self.store, d)
        self.crew = Crew(self.cfg, self.store, *(m(self.cfg, self.store) for m in make), None)

    def ask(self, q, count):
        """出一題，回傳這題的成績。"""
        job = {"id": "exam-" + q["key"], "count": count, **q["job"], "whole": not q.get("own")}      # 平常換衣服是從他自己的照片開始、臉不重畫（dress.py），考不出模型認不認得人，所以大多整張從頭畫
        self.crew.cap = q.get("most") or 0
        text, pics = self.crew.sheet(job)[:2]
        had, t = {m["id"] for m in self.store.media()}, time.time()
        for turn in (1, 2):
            try:
                self.crew.do_still(job)
                break
            except proc.Dead:                                # 記憶體不夠當掉：換省一點的設定再試一次，跟平常一樣
                self.crew.rest()
                if turn == 2 or self.crew.engine.step_down() is False:
                    raise
        took, new = time.time() - t, [m for m in self.store.media(kind="still") if m["id"] not in had]
        back = {m["face"]: m for m in new if m.get("face")}
        shots = [self.shot("%s-%d" % (q["key"], k + 1), m, back.get(m["id"])) for k, m in enumerate(m for m in new if not m.get("face"))]
        self.gauge(job, [x for s in shots for x in (s, s.get("back")) if x])
        if "--cpu" in (self.cfg["engine"].get("extra") or []):    # 沒有顯示卡的電腦上測試用：一題重開一次，不然記憶體會爆
            self.crew.rest()
        return {"key": q["key"], "lock": any(m.get("kept") for m in new), "took": round(took), "per": round(took / max(1, len(shots)), 1), "text": text, "pics": pics, "raw": prompt.chinese(text), "shots": shots}

    def own(self):
        """每個人自己核准的全身照像幾分。照片小、光不一樣，本人也不會滿分，這個數字才是「就是本人」該有的分數。"""
        out = {}
        for p in self.d["library"]["people"]:
            pic = self.store.media_path((p.get("img") or {}).get("view_front"))
            got = ((self.crew.heads.measure([pic], [p]) if pic else None) or [{}])[0].get(p["id"])
            if got:
                out[p["id"]] = got["like"]
        return out

    def shot(self, name, m, back=None):
        """一張成品搬到這一輪的資料夾，記下分數。"""
        to = name + os.path.splitext(m["path"])[1]
        shutil.copyfile(self.store.media_path(m["id"]), os.path.join(self.folder, to))
        return {"pic": to, "like": m.get("like") or {}, **{k: m[k] for k in ("why", "off", "drawn", "moved", "smooth", "used") if m.get(k)}, **({"back": self.shot(name + "b", back)} if back else {})}

    def redo(self, q, row):
        """以前考的，用現在的 heads.py 重比、重貼。機器畫的不動，出圖的模型修過的那張（頭重畫過、貼完修順）也是，只重新量。本來有分數、現在卻比不成，就丟 RuntimeError。"""
        job, n = {"id": "exam-" + q["key"], **q["job"]}, itertools.count()
        made = [(os.path.splitext(s["pic"])[0], os.path.join(self.folder, s["pic"]), {}) for s in row["shots"]]
        own = self.crew.own(self.crew.sheet(job)[1][0]) if locked(q, row) else None
        back = {m["face"]: (path, m) for _, path, m in self.crew.heads.after(made, lambda: self.crew.faces(job), lambda: "%s-again%d" % (q["key"], next(n)), own=own, calm=bool(job.get("person")))}
        if any(s["like"] and not m.get("like") for s, (_, _, m) in zip(row["shots"], made)):
            raise RuntimeError("臉比不成")
        for s, (name, _, m) in zip(row["shots"], made):
            s.pop("why", None)
            s.pop("off", None)
            had = s.pop("back", None) if own is None else s.pop("back", None) and None      # 臉是他自己照片的，以前貼過的不算
            s.update(m)
            if had and (had.get("drawn") or had.get("smooth")):
                s["back"] = had
                if name in back:
                    os.remove(back[name][0])
            elif name in back:
                path, b = back[name]
                os.replace(path, os.path.join(self.folder, name + "b.png"))
                s["back"] = {"pic": name + "b.png", "like": b["like"], **{k: b[k] for k in ("why", "moved", "used") if b.get(k)}}
        self.gauge(job, [x for s in row["shots"] for x in (s, s.get("back")) if x])

    def gauge(self, job, shots):
        """臉圓了多少，順便把臉切大張，比的時候才看得清楚。貼上去的那張核准照片不算分，跟挑圖那頁的分數才會一樣。"""
        got = self.crew.heads.measure([os.path.join(self.folder, s["pic"]) for s in shots], *self.crew.faces(job), [s.get("used") for s in shots]) or []
        for s, g in zip(shots, got):
            s["round"], s["faces"] = {n: x["round"] for n, x in g.items()}, {}
            if s.get("drawn") or s.get("smooth"):
                s["like"] = {n: x["like"] for n, x in g.items()}
            with Image.open(os.path.join(self.folder, s["pic"])) as im:
                for k, (n, x) in enumerate(g.items()):
                    a, b, w, h = x["box"]
                    x0, y0, wide, name = a + w / 2 - h * 0.65, b - h * 0.38, h * 1.3, "%s-face%d.jpg" % (os.path.splitext(s["pic"])[0], k + 1)
                    im.convert("RGB").crop([round(z) for z in (x0, y0, x0 + wide, y0 + wide * 1.25)]).resize((320, 400), Image.LANCZOS).save(os.path.join(self.folder, name), quality=90)
                    s["faces"][n] = name

    def close(self):
        self.crew.over.set()
        self.crew.rest()
        self.store.db.close()
        shutil.rmtree(os.path.join(self.folder, "tmp"), ignore_errors=True)


def version():
    """程式是哪一版，成績旁邊要寫。看不到就空的。"""
    git = os.path.join(core.ROOT, ".git")
    try:
        with open(os.path.join(git, "HEAD"), encoding="utf-8") as f:
            head = f.read().strip()
        if head.startswith("ref: "):
            with open(os.path.join(git, *head[5:].split("/")), encoding="utf-8") as f:
                head = f.read().strip()
        return head[:7]
    except OSError:
        return ""


def ruler():
    """比臉的程式是哪一版。記在成績裡，換過就知道要重量。"""
    with open(heads.__file__, "rb") as f:
        return hashlib.sha1(f.read().replace(b"\r\n", b"\n")).hexdigest()[:8]


def save(top, run):
    with open(os.path.join(top, run["at"], SCORE), "w", encoding="utf-8") as f:
        json.dump({k: v for k, v in run.items() if k != "at"}, f, ensure_ascii=False, indent=1)


def again(cfg, d, top, make, s):
    """以前考的，如果是用舊的比臉程式量的，照現在的重量一次。"""
    now_, asks = ruler(), {q["key"]: q for q in d["asks"]}
    for run in runs(top):
        if run.get("ruler") == now_ or run.get("pack") != (d.get("name") or ""):
            continue
        s.busy("比臉的程式改過了，%s 以前考的重量一次…" % run["name"])
        sit = None
        try:
            sit = Sitting(cfg, run["model"], d, os.path.join(top, run["at"]), make)
            for row in run["rows"]:
                if row.get("shots") and row["key"] in asks:
                    sit.redo(asks[row["key"]], row)
            run["own"], run["ruler"] = sit.own(), now_
            save(top, run)
            s.say("比臉的程式改過了，%s 以前考的照新的重量好了" % run["name"], "可以")
        except FAIL as e:                                    # 圖不見了、正被打開：舊的分數留著，下次再試，不要擋著這次要考的
            s.f.write(traceback.format_exc())
            s.say("%s 以前考的沒辦法重量（%s），先留著舊的分數，跟這次的不能直接比" % (run["name"], night.plain(e)), "不行")
        finally:
            if sit:
                sit.close()


# ------------------------------------------------------------ 分數
def mean(xs):
    xs = [x for x in xs if x is not None]
    return statistics.fmean(xs) if xs else None


def tally(row):
    """一題的分數，好幾張平均：face 機器畫的臉、back 換回本人之後、round 圓了多少、weak 幾張不像、fixed 裡面換回來幾張。"""
    shots = row.get("shots") or []
    own = [mean(s["like"].values()) for s in shots]
    back = [mean((s.get("back") or s)["like"].values()) for s in shots]
    return {"face": mean(own), "back": mean(back), "round": mean(v for s in shots for v in (s.get("round") or {}).values()),
            "weak": sum(x is not None and x < heads.LIMIT["like"] for x in own), "fixed": sum(bool(s.get("back")) for s in shots), "n": len(shots)}


def total(run, asks):
    """一輪的總分：每題先平均，題目一樣重。有一題沒考到，平均就不能跟別人比，不給。"""
    rows = {r["key"]: tally(r) for r in run["rows"]}
    got = [rows.get(q["key"]) or {} for q in asks]
    full = bool(got) and all(x.get("face") is not None for x in got)
    return {**{k: mean(x[k] for x in got) if full else None for k in ("face", "back", "round")}, "weak": sum(x.get("weak") or 0 for x in got), "fixed": sum(x.get("fixed") or 0 for x in got),
            "per": mean(r["per"] for r in run["rows"] if r.get("shots")), "each": {q["key"]: x.get("face") for q, x in zip(asks, got)}}


def pair(run, asks):
    """固定那一組在這一輪的分數：[(題目, 那一題的成績)]。一題都沒考過就是空的。"""
    rows = {r["key"]: r for r in run["rows"]}
    return [(q, rows.get(q["key"]) or {}) for q in asks if q.get("fixed")] if any(q.get("fixed") and q["key"] in rows for q in asks) else []


def pair_say(row):
    """一題的分數寫成「機器畫的 → 換回本人之後」。"""
    t = tally(row)
    return row["bad"] if row.get("bad") else "沒考" if not row.get("shots") else "%s → %s" % (num(t["face"]), num(t["back"])) if t["fixed"] else num(t["face"])


def runs(top):
    """考過的每一輪，舊的在前。"""
    out = []
    for d in sorted(os.listdir(top)):
        p = os.path.join(top, d, SCORE)
        if os.path.isfile(p):
            try:
                with open(p, encoding="utf-8") as f:
                    out.append({**json.load(f), "at": d})
            except ValueError:
                print("成績讀不了：" + p)
    return sorted(out, key=lambda r: r["made"])


# ------------------------------------------------------------ 成績那一頁
CSS = """
:root { color-scheme: light dark; --bg: #fdfdfc; --bar: #f2f2f0; --line: #dededa; --line2: #c3c3be; --ink: #1b1b1a; --ink2: #575754; --well: #d9d9d6; --good: #1b7340; --bad: #b83220; }
@media (prefers-color-scheme: dark) { :root { --bg: #1d1d1c; --bar: #262625; --line: #343432; --line2: #4d4d4a; --ink: #ecece9; --ink2: #b4b4af; --well: #111110; --good: #69c48b; --bad: #f28a76; } }
* { box-sizing: border-box; } body { margin: 0; padding: 24px 24px 64px; background: var(--bg); color: var(--ink); font: 400 14px/1.6 -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang TC", "Microsoft JhengHei UI", "Microsoft JhengHei", sans-serif; font-variant-numeric: tabular-nums; }
h1 { font-size: 22px; margin: 0 0 8px; } h2 { font-size: 17px; margin: 44px 0 4px; } h3 { font-size: 14px; margin: 0 0 8px; } p { margin: 0 0 12px; max-width: 52em; } small, .dim { color: var(--ink2); font-size: 13px; font-weight: 400; }
.wide { overflow-x: auto; } table { border-collapse: collapse; } th, td { text-align: right; padding: 7px 14px 7px 0; border-bottom: 1px solid var(--line); white-space: nowrap; vertical-align: top; } th { color: var(--ink2); font-weight: 400; font-size: 13px; } th:first-child, td:first-child { text-align: left; } td b { font-weight: 650; }
.strip { display: grid; grid-template-rows: repeat(5, auto); gap: 8px; justify-content: start; overflow-x: auto; padding-bottom: 12px; } .strip > * { grid-row: var(--r); grid-column: var(--c); } .strip h3 { margin-top: 0; margin-bottom: 0; } .std { position: sticky; left: 0; z-index: 1; background: var(--bg); padding-right: 16px; border-right: 1px solid var(--line2); margin-bottom: -8px; padding-bottom: 8px; display: flex; gap: 8px; } .gap { margin-left: 20px; }
figure { margin: 0; } .row { display: flex; gap: 8px; } figcaption { font-size: 13px; line-height: 1.45; width: 160px; color: var(--ink2); padding-top: 2px; } figcaption b { color: var(--ink); font-size: 14px; }
img { display: block; width: 160px; background: var(--well); border-radius: 3px; } .good { color: var(--good); } .bad { color: var(--bad); } details { max-width: 560px; } summary { cursor: pointer; color: var(--ink2); font-size: 13px; padding: 6px 0; } details p { font-size: 13px; line-height: 1.5; }
.fix td { white-space: normal; text-align: left; padding-right: 20px; } .fix th { text-align: left; white-space: normal; } .fix td:first-child { width: 190px; min-width: 128px; } .fix img, .fix figcaption { width: 104px; } .fix .row { margin-top: 6px; flex-wrap: wrap; }
@media (max-width: 719px) {      /* 手機：標準答案收成一欄寬，機器畫的才看得到 */
  body { padding: 20px 16px 48px; } td:first-child { white-space: normal; min-width: 128px; }
  .std { width: 169px; padding-right: 8px; flex-wrap: wrap; align-content: start; } .std figure { width: calc(50% - 4px); } .std figure:only-child { width: 100%; } .std img, .std figcaption { width: 100%; } .gap { margin-left: 4px; }
}
"""


def num(x, sign=False):
    return "—" if x is None else ("%+.0f%%" % x if sign else "%.0f" % (100 * x))


def page(top, d):
    """每一輪放在一起的那一頁。左邊的標準答案固定不動，右邊一輪一欄。"""
    e, all_, asks = html.escape, runs(top), d["asks"]
    day = lambda r: time.strftime("%m/%d %H:%M", time.localtime(r["made"] / 1000))
    out = ["<!DOCTYPE html><html lang=\"zh-Hant\"><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><title>對照組成績</title><style>%s</style>" % CSS,
           "<h1>對照組成績</h1><p>每一輪都是同一組題目、同一組亂數，只有模型或餵圖的方式不一樣。點圖可以看原尺寸。</p>",
           None,
           "<p class=\"dim\">臉的分數是拿這個人自己核准的照片比。本人也不會滿分，自己核准的全身照幾分，寫在每一題的標題下面；不輸那個分數，或 70 分以上，是綠字。不同的人，最像的一對 51 分。臉圓是跟本人差不多角度的照片比，正的是變圓；一張會晃 3% 左右，看平均就好。衣服、頭髮、身材、場景沒有分數，要你自己看。</p>",
           "<div class=\"wide\"><table><tr><th>模型</th><th>臉，機器畫的</th>%s<th>換回本人之後</th><th>不像幾張 → 換得回來</th><th>臉圓</th><th>一張幾秒</th></tr>" % "".join("<th title=\"%s\">%s</th>" % (e(q["title"]), e(q["key"])) for q in asks)]
    for r in all_:
        t = total(r, asks)
        out.append("<tr><td>%s<br><small>%s</small></td><td><b>%s</b></td>%s<td><b>%s</b></td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
            e(r["name"]), e("，".join(x for x in (day(r), "每題 %d 張" % r["count"], r.get("where") or "", "程式 " + r["code"] if r.get("code") else "") if x)), num(t["face"]),
            "".join("<td>%s</td>" % num(t["each"][q["key"]]) for q in asks), num(t["back"]), "%d → %d" % (t["weak"], t["fixed"]) if t["weak"] else "0", num(t["round"], True), "—" if t["per"] is None else "%.0f" % t["per"]))
    out.append("</table></div>" + ("<p class=\"dim\" style=\"margin-top: 12px\">%s</p>" % e(d["note"]) if d.get("note") else ""))
    names = {p["id"]: p["name"] for p in d["library"]["people"]}
    self_ = next((r["own"] for r in reversed(all_) if r.get("own")), {})

    def pic(src, cap, big=""):
        return "<a href=\"%s\"><img loading=\"lazy\" src=\"%s\" alt=\"\"></a><figcaption>%s</figcaption>" % (e(big or src), e(src), cap)

    def faces(s, at, say):
        """這張圖上每個人的臉，下面寫幾分。"""
        one = lambda n, v: "%s<b class=\"%s\">%s 分</b>%s" % (e(names.get(n, n)) + " " if len(s["like"]) > 1 else "", "good" if v >= min(heads.LIMIT["like"], self_.get(n, 1)) else "bad", num(v), "，表情變了" if n in (s.get("moved") or []) else "")
        pics = "".join("<div>%s</div>" % pic(at((s.get("faces") or {})[n]), (say if not k else "") + " " + one(n, v), at(s["pic"])) for k, (n, v) in enumerate(s["like"].items()) if n in (s.get("faces") or {}))
        return "<div class=\"row\">%s</div>" % pics if pics else "<figcaption>%s %s</figcaption>" % (say, "、".join(one(n, v) for n, v in s["like"].items()) or "找不到臉")
    # 沒有修的那一格寫什麼
    left = lambda q, row, s: "比他原本那張照片少 %s 分，頭那邊畫壞了" % num(max(v - s["like"].get(n, 0) for n, v in s["off"].items())) if s.get("off") else "、".join(dict.fromkeys((s.get("why") or {}).values())) or ("臉就是他自己照片上的，不用換" if locked(q, row) else "夠像，不用換" if s["like"] else "")
    ans_ = lambda q, *ks: "".join("<figure>%s</figure>" % pic("%s/%s" % (PACK, a["file"]), e(a["say"])) for k in ks for a in q.get("answer") or [] if a.get("row", "all") == k)
    out[out.index(None)] = fixed(all_, asks, day, ans_, faces, self_)
    for q in asks:
        ans = {"all": ans_(q, "all", "bad"), "face": ans_(q, "face"), "more": ans_(q, "more")}
        who = [n for n in self_ if any(n in s["like"] for r in all_ for x in r["rows"] if x["key"] == q["key"] for s in x.get("shots") or [])]
        cell = lambda tag, r, c, inside, cls="": out.append("<%s%s style=\"--r: %d; --c: %s\">%s</%s>" % (tag, " class=\"%s\"" % cls if cls else "", r, c, inside, tag))
        me = "<br>自己核准的全身照：" + "、".join("%s %s 分" % (e(names.get(n, n)), num(self_[n])) for n in who) if who else ""
        out.append("<h2>%s　%s</h2><p class=\"dim\">要守住：%s%s</p><div class=\"strip\">" % (e(q["key"]), e(q["title"]), e(q["keep"]), me))
        for r, inside in enumerate(("<h3>標準答案</h3>", ans["all"], ans["face"], ans["more"], "")):
            cell("div", r + 1, "1", inside, "std")
        col = 2
        for r in all_:
            row = next((x for x in r["rows"] if x["key"] == q["key"]), None) or {}
            shots = row.get("shots") or []
            span_ = "%d / span %d" % (col, max(1, len(shots)))
            cell("h3", 1, span_, "%s <small>%s</small>" % (e(r["name"]), day(r)), "gap")
            if not shots:
                cell("p", 2, span_, e(row.get("bad") or "這一輪沒有這一題"), "gap dim")
            at = lambda x: "%s/%s" % (r["at"], x)
            for k, s in enumerate(shots):
                b, side = s.get("back"), "" if k else "gap"
                cell("figure", 2, col + k, pic(at(s["pic"]), ""), side)
                cell("figure", 3, col + k, faces(s, at, "機器畫的"), side)
                cell("figure", 4, col + k, faces(b, at, "頭重畫過" if b.get("drawn") else "臉換回本人") if b else "<figcaption>%s</figcaption>" % e(left(q, row, s)), side)
            if shots:
                cell("details", 5, span_, "<summary>給它看了 %d 張圖，寫了什麼</summary><p>%s</p><p lang=\"en\">%s</p>" % (len(row["pics"]), e("、".join(row["pics"])), e(row["text"])), "gap")
            col += max(1, len(shots))
        out.append("</div>")
    with open(os.path.join(top, PAGE), "w", encoding="utf-8") as f:
        f.write("\n".join(out))


def locked(q, row):
    """這一題的臉是不是他自己照片上的、沒有重畫。會自己改照片的那幾顆是整張給它改，臉也是它畫的，照一般的算。以前考的沒記，照題目寫的。"""
    return row.get("lock", bool(q.get("own")))


def fixed(all_, asks, day, answers, faces, own):
    """最上面那張小表：固定的那一組，一輪一列，數字和臉放在一起。"""
    e, cols = html.escape, [q for q in asks if q.get("fixed")]
    if not cols:
        return ""
    row = lambda head, cells: "<tr><td>%s</td>%s</tr>" % (head, "".join("<td>%s</td>" % c for c in cells))
    pics = lambda *k: ["<div class=\"row\">%s</div>" % answers(q, *k) for q in cols]
    out = ["<h2>固定對照組</h2><p class=\"dim\">每換一顆模型、每改一次餵圖的方式，都先比這一組。前面的數字是機器自己畫的，箭頭後面是把臉換回本人之後。</p><div class=\"wide\"><table class=\"fix\"><tr><th></th>%s</tr>"
           % "".join("<th><b>%s　%s</b><br>看%s</th>" % (e(q["key"]), e(q["title"]), e(q["fixed"])) for q in cols), row("本人", pics("face"))]
    if any(a.get("row") == "bad" for q in cols for a in q.get("answer") or []):
        out.append(row("以前畫錯的樣子", pics("bad")))
    for r in all_:
        cells = []
        for q, x in pair(r, asks):
            at, t = lambda n: "%s/%s" % (r["at"], n), tally(x)                  # noqa: E731
            mine = [own[n] for s in x.get("shots") or [] for n in s["like"] if n in own]
            pass_ = min(mine) - heads.LIMIT["drop"] if x and locked(q, x) and mine else min([heads.LIMIT["like"], *mine])      # 從他自己的照片開始畫的，要跟那張照片差不多才算
            good = t["face"] is not None and t["face"] >= pass_
            cells.append("<b class=\"%s\">%s</b>%s" % ("good" if good else "bad" if x else "dim", e(pair_say(x)), "".join(
                "<div class=\"row\">%s%s</div>" % (faces(s, at, "機器畫的"), faces(s["back"], at, "修完") if s.get("back") else "") for s in x.get("shots") or [])))
        if cells:
            out.append(row("%s<br><small>%s</small>" % (e(r["name"]), day(r)), cells))
    return "".join(out) + "</table></div><h2>全部的題目</h2>"


# ------------------------------------------------------------ 從頭跑一次
def able(cfg):
    """電腦裡抓齊、可以考的靜圖模型：[(代號或檔名, 給人看的名字)]。"""
    row = next(r for r in models.options(cfg)["roles"] if r["key"] == "still")
    return [(x["v"], x["name"]) for x in row["list"] if x["have"]]


def start(cfg, make, more):
    """main.py --exam 後面那串：一個數字是每題出幾張，--only 後面接只考哪幾顆（逗號隔開），--fixed 只考固定的那一組，--say 後面接這輪改了什麼（寫在名字後面），剩下的是題目包。"""
    more, said = list(more), {}
    for k in ("--only", "--say"):
        if k in more:
            at = more.index(k)
            said[k] = "".join(more[at + 1:at + 2])
            del more[at:at + 2]
    rest = [x for x in more if x != "--fixed"]
    n = next((int(x) for x in rest if x.isdigit()), 4)
    return main(cfg, make, next((x for x in rest if not x.isdigit()), ""), n, [x for x in said.get("--only", "").split(",") if x], only_fixed="--fixed" in more, say=said.get("--say", ""))


def unused(path):
    """還沒有人用的資料夾：撞到就在後面加號碼，之前考的不會被蓋掉。"""
    return next(p for p in (path + ("-%d" % n if n > 1 else "") for n in range(1, 1000)) if not os.path.exists(p))


def main(cfg, make, folder="", count=4, only=(), where="", only_fixed=False, say=""):
    """make 是 (影片引擎, 聲音, 副導) 三個怎麼開。folder 是題目包，放過一次之後就不用再給。回傳 0 都考完、1 有考不成的、2 還不能考。"""
    top, stamp = cfg.path("data", "..", "exam"), datetime.datetime.now().strftime("%m%d-%H%M%S")
    log = cfg.path("logs", "exam-%s.log" % stamp)
    os.makedirs(os.path.dirname(log), exist_ok=True)
    s, bad = Screen(log), 0

    def stop(text):
        s.say(text, "不行")
        s.f.close()
        return 2
    try:
        if folder:
            take_in(cfg, folder)
        elif not os.path.isdir(os.path.join(top, PACK)):
            return stop("還沒有題目。把題目包（資料夾或 zip 都可以）用滑鼠拖到「比靜圖」這個檔案上面放開")
        d = pack(os.path.join(top, PACK))
    except (OSError, ValueError, KeyError, TypeError) as e:
        return stop("題目讀不了：%s" % night.plain(e))
    asks = [q for q in d["asks"] if q.get("fixed") or not only_fixed]
    if not asks:
        return stop("這包題目沒有固定的那一組")
    lack = [n for n, ok, p in kit.tools(cfg) if not ok and p.startswith(cfg.path("engine"))] + ["認臉的小工具"] * (not find_spec("cv2"))
    if lack:
        return stop("工具還沒裝齊（%s）。先點「2 安裝工具」" % "、".join(lack))
    if heads.Heads(cfg, None).lost():
        return stop("看臉的小模型還沒抓，沒有它打不了分數。先點「3 下載模型」")
    can = [(v, n) for v, n in able(cfg) if not only or v in only]
    if not can:
        return stop("沒有抓齊的靜圖模型可以考。先點「3 下載模型」")
    s.say("對照組：%d 題，每題 %d 張。這次考 %s。" % (len(asks), count, "、".join(n for _, n in can)))
    again(cfg, d, top, make, s)
    for value, name in can:
        s.say()
        s.say(name)
        safe = "".join(c if c.isascii() and (c.isalnum() or c in "._-") else "-" for c in os.path.splitext(value.split("/")[-1])[0])
        at = unused(os.path.join(top, "%s-%s" % (datetime.datetime.now().strftime("%Y%m%d-%H%M%S"), safe[:40])))
        run = {"at": os.path.basename(at), "made": now(), "model": value, "name": name + ("，" + say if say else ""), "pack": d.get("name") or "", "count": count, "where": where, "code": version(), "ruler": ruler(), "rows": []}
        sit = Sitting(cfg, value, d, at, make)
        try:
            run["own"] = sit.own()
            for q in asks:
                row = one(sit, q, count, s)
                bad += "bad" in row
                run["rows"].append(row)
                save(top, run)                               # 考一題存一次，中途停掉前面的也算
                page(top, d)
        except KeyboardInterrupt:
            s.say("停下來了，考過的都有存")
            return 1
        finally:
            sit.close()
    s.say()
    for r in runs(top):
        two = pair(r, d["asks"])
        if two:
            s.say("固定對照組，%s（%s）：%s" % (r["name"], time.strftime("%m/%d %H:%M", time.localtime(r["made"] / 1000)), "，".join("%s 題 %s%s" % (q["key"], pair_say(x), " 分" * bool(x.get("shots"))) for q, x in two)))
        t = total(r, d["asks"])
        if t["face"] is None:                                # 有題目沒考，沒有總分可以比
            continue
        s.say("%s（%s）：臉 %s 分，換回本人之後 %s 分，臉圓 %s，一張 %s" % (r["name"], time.strftime("%m/%d %H:%M", time.localtime(r["made"] / 1000)), num(t["face"]), num(t["back"]), num(t["round"], True), span(t["per"]) if t["per"] else "—"))
    s.say("全部放在一起比：" + os.path.join(top, PAGE))
    s.f.close()
    return 1 if bad else 0


def one(sit, q, count, s):
    """考一題，畫面最後一行一直報時間。出不來就記原因，繼續下一題。"""
    over, since = threading.Event(), time.time()

    def tick():
        while not over.wait(1):
            s.busy("%s　%s…　%s" % (q["key"], q["title"], span(time.time() - since)))
    t = threading.Thread(target=tick, daemon=True)
    t.start()
    try:
        row = sit.ask(q, count)
    except FAIL as e:
        s.f.write(traceback.format_exc())
        sit.crew.rest()
        row = {"key": q["key"], "bad": night.plain(e), "shots": []}
    finally:
        over.set()
        t.join(5)
    x = tally(row)
    s.say("%s　%s：%s" % (q["key"], q["title"], row["bad"] if "bad" in row else "臉 %s 分%s，花 %s%s" % (num(x["face"]), "，換回本人之後 %s 分" % num(x["back"]) if x["fixed"] else "", span(row["took"]), "。有句子沒翻成英文，這題不準" if row["raw"] else "")),
          "不行" if "bad" in row else "可以")
    return row

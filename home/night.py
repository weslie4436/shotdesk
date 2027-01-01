# -*- coding: utf-8 -*-
"""夜班：一次只做一件事，做完再做下一件。

小工作（寫劇本、唸台詞、出靜圖、接片）白天就會做，只要顯示卡沒有別的程式在用。
拍影片只在你設定的時間、而且你離開電腦夠久才開始；或你按了「現在就跑」。
你回來了，拍到一半的那支會拍完，然後停下來等你再離開。
"""
import datetime
import hashlib
import os
import shutil
import statistics
import threading
import time
import traceback

from PIL import Image

import bed
import body
import core
import craft
import dress
import engine as eng
import fix
import graph
import heads
import lend
import machine
import media
import models
import parts as kit
import proc
import prompt
import room
import watch
import writer
from store import now

SMALL = ("write", "watch", "voice", "still", "join")
WHAT = {"write": "寫劇本", "watch": "看你給的影片", "voice": "唸台詞", "still": "出靜圖", "join": "接片"}
NOTHING = "沒有料齊的 cut"
QUICK = {"flash": "HyperFlow", "turbo": "加速外掛"}            # 快速預覽有這兩種，先用排前面的
SPAN = {"idle": (0, 180), "takes": (1, 4), "tries": (1, 6), "steps": (8, 40)}       # 網頁送來的數字只收這個範圍


class Broken(eng.Refused):
    """素材本身有問題，重試也沒用，要你換。"""


class NotReady(Exception):
    """還少東西（多半是手機的圖還沒傳完），等一下再試。need 是缺哪一個檔。"""

    def __init__(self, say, need=""):
        super().__init__(say)
        self.need = need


class Sense:
    """看你在不在、顯示卡忙不忙。測試的時候換成假的。"""

    def __init__(self, cfg):
        self.cfg = cfg

    def idle(self):
        return machine.idle_minutes()

    def busy(self):
        use = []
        for _ in range(3):
            g = machine.pick(self.cfg["device"]["name"])
            use.append(g["use"] if g else 0)
            time.sleep(0.7)
        return statistics.median(use) > self.cfg["night"]["busy_gpu_percent"]

    def clock(self):
        return datetime.datetime.now()

    def awake(self, on):
        machine.stay_awake(on)

    def space(self, path):
        return shutil.disk_usage(path).free / 1024 ** 3


class Night:
    def __init__(self, cfg, store, engine, voices, writer, check=None, backup=None, sense=None):
        self.cfg, self.store, self.engine, self.voices, self.writer = cfg, store, engine, voices, writer
        self.check, self.backup, self.sense = check, backup, sense or Sense(cfg)
        self.heads = heads.Heads(cfg, store)
        self.bell, self.over = threading.Event(), threading.Event()
        self.run, self.force, self.paused, self.info = None, False, False, ""
        self.skip, self.bad_row, self.used, self.last_plan = set(), 0, 0, 0
        self.no_writer, self.raw, self.late = "", set(), 0
        self.lacks = {}                               # 今晚因為模型沒抓齊、沒辦法拍的：哪種拍法 → 少什麼
        self.fast_at, self.fast_is, self.off = 0, [], {}             # off：今晚跑不起來的快速預覽和原因
        self.held = ""                                # 今晚還沒開拍的原因
        self.hint = ""                                # 換了硬碟、備份還沒救回來：提醒一聲。開始拍了就不提了
        self.tonight, self.closed, self.last = None, False, ""       # 哪一晚、今晚是不是提早收了、收工時說的話
        # 上次關機或當機時做到一半的：影片重新排，小工作重做
        for j in store.jobs("running", "queued", "wait"):
            if j["kind"] == "video":
                store.drop_job(j["id"])
            elif j["state"] != "queued":
                store.patch_job(j["id"], state="queued")
        for t in store.takes():
            if t.get("state") in ("queued", "running"):
                store.patch_take(t["id"], state="error", say="拍到一半電腦關掉了")

    # ------------------------------------------------------------ 給網頁
    def settings(self):
        """幾點跑、怎麼拍。後面那幾個在網頁的「進階設定」改，沒改過就照規則表的那一組。"""
        n = self.cfg["night"]
        return {"start": n["start"], "end": n["end"], "idle": n["idle_minutes"], "fast": False, "on": True, **core.TUNE, **(self.store.get("night") or {})}

    def status(self, film=""):
        s, b = self.settings(), self.store.get("backup") or {}
        s.pop("off_at", None)
        return {"run": self.run, "info": self.info, "hint": self.hint if self.hint and not self.store.takes() else "", "night": s, "fast": self.quicks(), "still": self.pace("still"), "rough": self.pace("rough"), "saved": {"at": b.get("at", 0), "say": "" if b.get("ok", True) else b.get("say", "")}}

    def quicks(self):
        """快速預覽有哪幾種可以用，先用的排前面。都還沒抓就勾了，今晚會照正常的拍，不會整晚退件。"""
        if abs(time.time() - self.fast_at) > 60:
            self.fast_at, self.fast_is = time.time(), [k for k in QUICK if not kit.missing(self.cfg, k)]
        return self.fast_is

    def quick_one(self, s, lap):
        """這支要不要用快速預覽、用哪一種。只有第 1 輪用。你指定了哪一種就只用那種：沒抓好、或今晚跑不起來，就照正常的拍，不會自己換成另一種。"""
        have = [k for k in self.quicks() if k not in self.off] if s["fast"] and lap == 0 else []
        return next((k for k in have if not s.get("by") or k == s["by"]), "")

    def plan(self, d):
        """網頁改了哪幾項就記哪幾項，沒改過的照預設。"""
        s = dict(self.store.get("night") or {})
        for k in ("start", "end"):
            if isinstance(d.get(k), str) and len(d[k]) == 5 and d[k][2] == ":" and d[k].replace(":", "").isdigit():
                s[k] = d[k]
        for k, (low, high) in SPAN.items():
            if isinstance(d.get(k), (int, float)) and not isinstance(d[k], bool):
                s[k] = max(low, min(high, int(d[k])))
        for k in ("fast", "on", "again", "cache", "auto"):
            if isinstance(d.get(k), bool):
                s[k] = d[k]
        if d.get("by") in QUICK:
            s["by"] = d["by"]
        if d.get("mend") in ("all", "text", "off"):
            s["mend"] = d["mend"]
        s["off_at"] = None if s.get("on", True) else (s.get("off_at") or int(self.sense.clock().timestamp() * 1000))      # 跟 wake_up 看同一個鐘
        if not s.get("on", True):
            self.force = False
        elif d.get("on"):
            self.closed = False
        self.store.set("night", s)
        self.bell.set()
        return {}

    def go(self):
        s = self.settings()
        if not s["on"]:
            self.plan({"on": True})
        self.force = True
        self.bell.set()
        return {}

    def cancel(self, jid):
        j = next((x for x in self.store.jobs() if x["id"] == jid), None)
        if j and j["kind"] == "video":
            self.skip.add((j["film"], j["scene"], j["cut"], j.get("lap", 0)))
        if j and j["state"] != "running":            # 正在做的讓它做完，中途砍掉反而會卡住顯示卡
            self.store.drop_job(jid)

    # ------------------------------------------------------------ 主迴圈
    def start(self):
        self.thread = threading.Thread(target=self.loop, daemon=True, name="night")
        self.thread.start()

    def stop(self):
        self.over.set()
        self.bell.set()

    def loop(self):
        while not self.over.is_set():
            try:
                busy = self.step()
            except Exception:                         # 夜班不能因為一個沒想到的錯就整晚停掉
                traceback.print_exc()
                self.info, busy = "主機自己出錯了，等一下會再試。紀錄在 logs 資料夾", False
                self.over.wait(20)
            if not busy:
                self.bell.wait(6)
                self.bell.clear()
        self.rest()

    def step(self):
        """做一件事。有做事回 True。"""
        s = self.settings()
        self.wake_up(s)
        self.trims()
        small = [j for j in self.store.jobs("queued") if j["kind"] in SMALL and (j.get("after", 0) <= now() or (j.get("need") and self.store.media_path(j["need"])))]
        small.sort(key=lambda j: (SMALL.index(j["kind"]), self.which_still(j) != "rough", j["made"]))         # 看構圖的先出：很快就看得到，也少換幾次模型
        quiet = None
        for j in small:
            if j["kind"] != "join" and not self.force:
                quiet = self.free() if quiet is None else quiet
                if not quiet:
                    self.info = "顯示卡有別的程式在用，等它空下來再做"
                    continue
            self.small(j)
            return True
        if self.videos(s):
            return True
        if self.used and abs(time.time() - self.used) > 60 and not self.run:      # 沒事了就把模型都收掉，顯示卡還給你
            self.rest()
        if not self.run and not small and self.owed():
            self.info, was = "正在備份", self.info
            self.save()
            self.info = was
        return False

    # ------------------------------------------------------------ 備份
    def owed(self):
        """沒拍片的日子也要備份：劇本、選角、首尾幀都是你一個一個弄的。一天一次，東西有變才做，等你離開一下才做。"""
        b, t = self.store.get("backup") or {}, self.sense.clock().timestamp() * 1000

        def hours(k):
            return abs(t - b.get(k, 0)) / 3600000             # 上次的時間比現在還晚，是鐘曾經快過，也算很久了
        if not self.backup or self.store.get("seq", 0) == b.get("seq", 0) or hours("at") < 20 or hours("tried") < 1:
            return False
        return self.sense.idle() >= 5 or hours("at") > 40       # 一直沒離開也不能一直拖

    def save(self):
        """備份一次，記下結果。回傳一句話。"""
        if not self.backup:
            return ""
        seq, t = self.store.get("seq", 0), int(self.sense.clock().timestamp() * 1000)
        try:
            ok, say = self.backup()
        except Exception as e:
            traceback.print_exc()
            ok, say = False, "備份沒成功：" + plain(e)
        was = self.store.get("backup") or {}
        self.store.set("backup", {"at": t if ok else was.get("at", 0), "seq": seq if ok else was.get("seq", 0), "tried": t, "ok": ok, "say": say})
        return say

    def wake_up(self, s):
        """「先不要跑」只管一晚，那一晚過了自己恢復。順便決定要不要讓電腦醒著。"""
        t = self.sense.clock()
        if not s["on"] and s.get("off_at"):
            off = datetime.datetime.fromtimestamp(s["off_at"] / 1000)
            h, m = divmod(core.minutes(s["end"]), 60)
            end = off.replace(hour=h, minute=m, second=0, microsecond=0)
            if end <= off:
                end += datetime.timedelta(days=1)
            if t >= end:
                self.plan({"on": True})
                s["on"] = True
        if abs(time.time() - self.last_plan) > 60:           # 電腦的鐘被調回去的時候，相減會變負的，不能一直等到它追上
            self.last_plan = time.time()
            self.missed(self.store.get("alive"), t, s)
            self.store.set("alive", t.timestamp())
            self.sense.awake(bool(self.run or self.store.jobs("queued", "running") or (s["on"] and self.todo())))

    def missed(self, was, t, s):
        """主機有一段時間沒在跑（關機、睡著、被重開）。蓋到晚上拍片的時間就要說，不然早上只看到一片空白。"""
        if not was or t.timestamp() - was < 600 or not s["on"]:
            return
        a, b, was = core.minutes(s["start"]), core.minutes(s["end"]), datetime.datetime.fromtimestamp(was)
        shut = t.replace(hour=b // 60, minute=b % 60, second=0, microsecond=0)
        if shut > t:
            shut -= datetime.timedelta(days=1)
        if was >= shut or not self.todo():
            return
        if was <= shut - datetime.timedelta(minutes=(b - a) % 1440):
            self.info = "昨晚一支都沒拍：主機沒有在跑。電腦關著、睡著了，或是還沒點「啟動」"
        else:
            self.info = "昨晚 %s 起主機沒在跑，後面的沒拍。可能是 Windows 自己重開機、電腦睡著，或關機了" % was.strftime("%H:%M")
        self.last, self.held = self.info, ""

    def free(self):
        return not self.sense.busy()

    def rest(self):
        self.used = 0
        for x in (self.engine, self.voices, self.writer):
            try:
                x.stop()
            except Exception:
                traceback.print_exc()

    def only(self, who):
        """顯示卡一次只給一組模型用。"""
        self.used = time.time()
        if who != "writer" and self.writer.loaded():
            self.writer.stop()
        if who != "voice" and self.voices.loaded():
            self.voices.stop()
        if who != "engine" and self.engine.alive():
            self.engine.stop()

    # ------------------------------------------------------------ 小工作
    def small(self, j):
        self.store.patch_job(j["id"], state="running")
        self.info = "正在%s" % ("編角色的聲音" if j["kind"] == "voice" and j.get("person") else WHAT[j["kind"]])
        try:
            done = getattr(self, "do_" + j["kind"])(j)
            if done is None:
                self.store.drop_job(j["id"])
            else:                                     # 劇本要等你看過才算完
                self.store.patch_job(j["id"], state="done", result=done, done=now())
        except NotReady as e:
            n = j.get("waits", 0) + 1
            self.store.patch_job(j["id"], state="queued" if n < 40 else "failed", waits=n, after=now() + 15000, say=str(e), need=e.need)
        except lend.Away:                             # 這台沒有聲音引擎：單子留著等交出去錄（home/lend.py），錄好收進來才劃掉
            self.store.patch_job(j["id"], state="queued", after=now() + 3600000, away=True, say=lend.SENT if j.get("sent") else lend.WAIT)
        except Exception as e:
            again = isinstance(e, proc.Dead) and not j.get("again")
            if not isinstance(e, (proc.Dead, eng.Refused, RuntimeError, KeyError)):
                traceback.print_exc()
            if not isinstance(e, Broken):             # 只是那張單子的料不對，模型不用重開
                self.rest()
            self.store.patch_job(j["id"], state="queued" if again else "failed", again=True, say=plain(e))
        self.info = ""

    def film(self, fid):
        film = self.store.film(fid)[1]
        if not film:
            raise NotReady("片子還沒傳回家")
        return film, self.store.library()[1]

    def do_write(self, j):
        film, lib = self.film(j["film"])
        sc = next((s for s in film["scenes"] if s["id"] == j.get("scene")), {})
        self.able("writer")
        self.only("writer")
        pl = next((p for p in lib.get("places") or [] if p.get("id") == (sc.get("place") or "SET01")), None) or {}
        spec = None if pl.get("cams") is not None else core.set_of(pl.get("id") or "SET01")
        light = next((x for x in (spec or {}).get("states") or (spec or {}).get("lights") or [] if x.get("id") == (sc.get("light") or "L1")), {})
        where = writer.Place(pl, spec, j.get("sees"), "，".join(filter(None, [light.get("name"), (light.get("desc") or "").rstrip("。")])), j.get("half"), j.get("tiny"), j.get("back"))
        skill, key, idea = craft.Skill(self.store.path("learned")), "draft:%s/%s" % (j["film"], j.get("scene")), j.get("idea") or ""
        last, mine = self.store.get(key) or {}, craft.split(sc.get("script"))[1]
        skill.remember(last.get("text"), sc.get("script"), last.get("his"))      # 上次那份你改了哪幾句，先記下來
        text = self.writer.script(idea, lib.get("people") or [], sc.get("title") or "", place=where, taste=lib.get("taste").splitlines() if isinstance(lib.get("taste"), str) else None, now=j.get("text") or "",
                                  skill=skill, had=craft.keep(mine, last, idea), world=film.get("world") or "")
        self.store.set(key, {"idea": idea, "text": text, "plan": craft.split(text)[1] or last.get("plan") or {}, "his": j.get("text") or ""})
        return text

    def do_watch(self, j):
        """看一段影片，寫成參考卡。存進 learned，想法裡講到它的名字就會用上。"""
        path = self.store.media_path(j.get("ref"))
        if not path:
            raise NotReady("影片還沒從手機傳回來", j.get("ref"))
        self.able("writer")
        self.only("writer")

        def say(x):
            self.info = "副導在看影片，" + x
        text, _ = watch.card(self.writer.ask, path, j.get("name") or "", j.get("from"), j.get("to"), j.get("want") or "", self.cfg.path("models"), say)
        watch.save(self.store.path("learned"), text)
        return text

    def do_voice(self, j):
        if lend.away(self.cfg):
            raise lend.Away()
        if j.get("person"):                                  # 選角：編幾個聲音給他挑，不屬於哪支片
            p = next((x for x in self.store.library()[1].get("people") or [] if x["id"] == j["person"]), None)
            if p:
                want, had = (j.get("text") or "").strip(), len(self.store.media(p["id"] + "_M", "voice"))
                ways = self.ways(p, want)                     # 一個候選一種講法，他才有得挑
                self.only("voice")
                for k in range(max(1, min(6, j.get("count") or 3))):
                    self.voices.invent(p, want, had + k, ways[(had + k) % len(ways)] if ways else None)
            return
        film, lib = self.film(j["film"])
        sc = next((s for s in film["scenes"] if s["id"] == j.get("scene")), None)
        l = next((x for x in (sc or {}).get("lines", []) if x["id"] == j.get("line")), None)
        if not l:
            return
        if l["kind"] == "breath":                            # 呼吸要跟旁邊那句話一起生。劇本沒寫是誰的，就是講那句話的人
            near = core.beside(sc, l)
            l = {**l, "beside": near, "who": l.get("who") or (near or {}).get("who"), "name": l.get("name") or (near or {}).get("name")}
        p = next((x for x in lib.get("people", []) if x["id"] == l.get("who")), None)
        mine = str(j.get("like") or "")                      # 照他自己演的那段換聲音
        mood = "" if mine or not l.get("mood") else self.words(core.TONE + l["mood"])      # 先請副導翻好，再開配音
        self.only("voice")
        own, n = core.full(film, sc, l), 0
        if mine and not (mine.startswith(own + "_") and self.store.media_path(mine)):
            raise NotReady("你錄的那段還沒從手機傳回來", mine)
        start = self.store.get("last:%s_V" % own, 0)
        again = sum(m.get("of") == mine for m in self.store.media(own + "_V", "voice")) if mine else 0
        for x, more in self.voices.alike(l, p, self.store.media_path(mine), again) if mine else self.voices.line(l, p, start, mood.replace(core.TONE, "")):
            mid = self.store.next_media(own, "V")
            path = os.path.join(self.store.scene_dir(film["id"], sc["id"], "sound"), mid + ".wav")
            media.save(path, x, 24000)
            n += 1
            self.store.add_media(mid, "voice", path, type="audio/wav", size=os.path.getsize(path), dur=round(len(x) / 24000, 2), text=core.said_text(l), how=l.get("how") or "", **({"mood": l["mood"]} if l.get("mood") else {}), **more, **({"of": mine} if mine else {}))
        if not n:
            raise RuntimeError("唸出來是空的，換個寫法再試")

    def words(self, text):
        """翻譯：翻過的直接用，沒翻過就請副導翻。副導不在、或怎麼翻都不對，就照用中文，同一晚不再試。"""
        got = self.known(text)
        if got is not None or self.no_writer or text in self.raw:
            return text if got is None else got
        try:
            self.only("writer")
            out = self.writer.english(text)
        except (proc.Dead, OSError) as e:
            self.no_writer, out = plain(e), text
        if out == text:
            self.raw.add(text)
        return out

    def ways(self, p, want):
        """他寫的「想要怎樣的聲音」、背景和個性，請副導拆成幾種不一樣的講法。都沒寫、或副導不在，就是空的。"""
        story = (p.get("story") or "").strip()
        if not (want or story) or self.no_writer:
            return []
        try:
            self.only("writer")
            return self.writer.ways(want, story, p.get("sex") == "M")
        except (proc.Dead, OSError) as e:
            self.no_writer = plain(e)
            return []

    def quick(self, text):
        """引擎已經開著的時候用：只拿翻過的，不把副導叫起來搶顯示卡。"""
        got = self.known(text)
        return text if got is None else got

    def known(self, text):
        """已經有的翻譯。你給的那份英文對照先用，再來才是副導翻過的。"""
        return (self.store.library()[1].get("words") or {}).get((text or "").strip()) or self.writer.known(text)

    def first_id(self, film, sc, i):
        """這個 cut 的首幀是哪張圖。接前一支影片的，就是那支的最後一格。回傳 (圖, 前一支)。"""
        f = core.first_of(sc, i)
        if f["from"] in ("own", "still"):
            return f["id"], None
        p = core.source(self.store.takes(film["id"], sc["id"]), sc, sc["cuts"][i], f["prev"])
        return self.tail(p, f["prev"]) if p else None, p

    def tail(self, p, cut):
        """前一支留在片子裡的最後一格。那個 cut 後來剪短的話，從影片裡把那一格拿出來，不能從剪掉的地方接。"""
        mid, src = core.tail_id(p, cut), self.clean(p, cut)
        if mid == p.get("tail") or not src:
            return p.get("tail")
        if not self.store.media_path(mid):
            n, out = int(mid.rsplit("_tail", 1)[1] or p["frames"]), os.path.join(os.path.dirname(src), mid + ".png")
            media.frame(src, n - 1, out)
            with Image.open(out) as im:
                w, h = im.size
            self.store.add_media(mid, "tail", out, type="image/png", w=w, h=h, size=os.path.getsize(out))
        return mid

    def clean(self, p, cut):
        """這支接給下一個 cut 的樣子：背景或顏色修過的，是修好、還沒貼字的那份；沒修過、或你說要用原本的，就是原來那支。"""
        src = self.store.media_path(p["id"])
        own = src and core.mended(p, cut) and p["fix"].get("own")
        return next((f for f in (os.path.join(os.path.dirname(src), own + x) for x in (".bare.mp4", ".mp4")) if os.path.isfile(f)), src) if own else src

    def moved(self, p, tail, cut):
        """前一支留在片子裡的最後 22 格，連動作一起接的時候用。"""
        src = self.clean(p, cut)
        if not src or not tail:
            return ""
        stem, n = tail.rsplit("_tail", 1)
        out = os.path.join(os.path.dirname(src), "%s.move%s.mp4" % (stem, n))
        if n and not os.path.isfile(out):             # 剪短過
            media.piece(src, max(0, int(n) - core.L["tail_frames"]), int(n), out)
        return out if os.path.isfile(out) else ""

    def trims(self):
        """你把拍好的 cut 剪短了，後面要接著拍的 cut 開頭那格就要換。先做好，網頁上才看得到。"""
        for film in self.store.each():
            takes = None
            for sc in film.get("scenes") or []:
                for i, c in enumerate(sc.get("cuts") or []):
                    if i and c.get("link") in ("take", "motion"):
                        takes = self.store.takes(film["id"]) if takes is None else takes
                        p = core.source(takes, sc, c, sc["cuts"][i - 1])
                        if p:
                            self.tail(p, sc["cuts"][i - 1])

    def able(self, *seats):
        """那幾個位子的模型都在才往下做。少了就講清楚，不會自己拿別顆頂替。"""
        for k in seats:
            gone = models.trouble(self.cfg, k)
            if gone:
                raise Broken(gone)

    @staticmethod
    def which_still(j):
        """這張單子用哪個位子的靜圖模型：看構圖的，還是正式的。選角一律用正式的。"""
        return "rough" if j.get("rough") and not j.get("person") else "still"

    def do_still(self, j):
        seat = self.which_still(j)
        self.able(seat)
        self.no_writer = ""
        sheet = self.sheet(j)
        if not sheet:
            return
        if self.writer.loaded():                      # 副導已經開著，後面排隊的也一起翻完，不然每張單子都要把兩個模型輪流開關一次
            for q in self.store.jobs("queued"):
                if q["kind"] == "still" and q["id"] != j["id"]:
                    try:
                        self.sheet(q)
                    except Exception:                 # 那張單子有問題，輪到它的時候會講
                        pass
        text, pics, size, owner, folder, more = sheet
        use, more = models.names(self.cfg, seat=seat), {**more, **({"rough": True} if seat == "rough" else {})}
        self.only("engine")
        self.engine.start()
        began = time.time()
        refs, slack = self.copies(pics)
        first = next((x for x in pics[:1] if j.get("which") == "last" and x != j.get("layout")), None)      # 尾幀改的是挑好的那張首幀
        lines = any(isinstance(x, prompt.Lines) for x in pics)
        area = self.room(j, size, use, first, lines)
        if lines and not area:                        # 站位圖跟空景對不起來，骨架線沒地方畫：退回去看灰色假人，整張畫
            text, pics, size, owner, folder, more = self.sheet({**j, "grey": True})
            refs, slack = self.copies(pics)
        if area and area.get("look"):                 # 給它看的站位圖換成骨架線那張；人太小、放大那一塊來畫的，站位圖和首幀都換成同一塊
            refs = [area["look"] if x == j["layout"] else area.get("first", r) if x == first else r for r, x in zip(refs, pics)]
        if more.get("kept"):                          # 選角換衣服：從他自己的照片開始畫，只放開下巴以下
            area, lost = self.change(pics, refs, size, use)
            slack += [x for x in lost if x not in slack]
            if area and area.get("ref"):              # 舊帽子拿掉了的那張，給模型看的也換成它
                refs[0] = area["ref"]
            if not area:                              # 照片上認不出他站在哪裡：整張從頭畫
                text, pics, size, owner, folder, more = self.casting({**j, "whole": True})
                refs, slack = self.copies(pics)
        elif pics and getattr(pics[0], "keep", None):    # 會自己改照片的那幾顆：整張照片直接給它改，不塗、不鎖。臉也是它畫的，所以畫完照樣比臉、換回本人
            refs[0] = dress.wide(os.path.join(self.engine.work, "input", refs[0]), graph.canvas(size, self.kind()["step"]), os.path.join(self.engine.work, "input")) or refs[0]
        more = {**more, **({"slack": slack} if slack else {})}
        seed = int(hashlib.sha1(j["id"].encode()).hexdigest()[:8], 16)
        os.makedirs(folder, exist_ok=True)
        order, size = graph.still(use, {"prompt": text, "size": size, "refs": refs, "seed": seed, "count": max(1, min(8, j.get("count") or 4)), "prefix": "still", "room": area})

        def keep(mid, path, note):
            self.store.add_media(mid, "still", path, type="image/png", size=os.path.getsize(path), w=size[0], h=size[1], seed=seed, model=use["still"]["model"], **more, **note)
        made = []
        for f in self.engine.run(order):
            mid = self.store.next_media(owner, "S")
            path = os.path.join(folder, mid + ".png")
            shutil.move(f, path)
            if more.get("kept"):
                dress.level([path], os.path.join(self.engine.work, "input"), area)
            keep(mid, path, {})
            made.append((mid, path, {}))
        extra = [] if seat == "rough" else self.heads.after(made, lambda: self.faces(j), lambda: self.store.next_media(owner, "S"), lambda h: self.redraw(h, use, seed), self.own(pics[0]) if more.get("kept") else None, bool(j.get("person")))       # 臉不像的多放一張修過的；出什麼問題，上面那幾張都已經收好了。看構圖的不比臉也不補，要的就是快
        for x in [m for m in made if m[2]] + extra:
            keep(*x)
        if made:
            self.pace(seat, (time.time() - began) / 60 / len(made))      # 佇列那頁算「今晚幾點拍完」用

    def copies(self, pics, name="s"):
        """要給模型看的圖放進引擎。模型照圖抄身材，所以衣服圖和他的全身照先推成這個人的身材；認臉的近照先裁到只剩頭。回傳 (檔名, 誰的沒推成)。"""
        refs = [self.picture(x, "%s%d.png" % (name, k)) for k, x in enumerate(pics)]
        suits = [(r, self.picture(x.suit, "suit_" + r), x.suit) for r, x in zip(refs, pics) if isinstance(x, prompt.Both)]      # 一個人一張的：頭和衣服各自弄好，最後才拼
        self.heads.only([os.path.join(self.engine.work, "input", r) for r, x in zip(refs, pics) if isinstance(x, prompt.Head)])
        copied = [(r, x) for r, x in [*zip(refs, pics), *(s[1:] for s in suits)] if getattr(x, "who", None)]
        done = body.fit([{"pic": os.path.join(self.engine.work, "input", r), "who": x.who, "base": x.base, "head": x.head, "view": x.view} for r, x in copied])
        for head, suit, _ in suits:
            room.beside(*(os.path.join(self.engine.work, "input", r) for r in (head, suit)))
        return refs, list(dict.fromkeys(x.who["id"] for (_, x), ok in zip(copied, done) if ok is False))

    def change(self, pics, refs, size, use):
        """換衣服要用的四張圖（dress.py）。第一張是他自己的照片，第二張是衣服；出側面、背面的時候第一張是穿著新衣服的正面，從哪張開始寫在 start。
        回傳 (四張圖的檔名, 誰的沒推成)。"""
        at, x, lost = lambda r: os.path.join(self.engine.work, "input", r), pics[0], []                # noqa: E731
        own, suit = refs[0], refs[1] if len(refs) > 1 else None
        if x.start:
            suit, ((own,), lost) = own, self.copies([x.start], "own")
        return dress.area(at(own), graph.canvas(size, graph.STILL[use["still"]["like"]]["step"]), at(""), suit and at(suit), self.cfg.path("models", "check"), x.keep, not x.start, x.strip), lost

    def own(self, first):
        """換衣服是從他自己的哪張照片開始畫的，分數拿那張來比（heads.after）。first 是給模型看的第一張圖。要戴上帽子的不比：額頭蓋住，分數本來就會掉。"""
        return "" if first.keep == "face" and first.strip != "all" else self.store.media_path(first.start or first)

    def redraw(self, h, use, seed):
        """一顆頭（heads.carve 裁好放大的），請同一顆模型照核准的照片重畫，或只輕輕修一遍（light）。回傳畫好的圖在哪。
        做到一半他開始用電腦，就不重畫了：原本那幾張已經可以挑。"""
        if not self.force and not self.free():
            raise proc.Dead("顯示卡有別的程式在用，頭就不重畫了")
        who, h = next(p for p in self.store.library()[1].get("people") or [] if p["id"] == h["id"]), {**h, "refs": h["refs"][:self.most() - 1]}
        refs = [self.engine.put(x, "head%d.png" % k) for k, x in enumerate([h["base"]] + h["refs"])]
        room = {"base": refs[0], "room": refs[0], "mask": self.engine.put(h["mask"], "head_mask.png"), "soft": self.engine.put(h["soft"], "head_soft.png")}
        order, _ = graph.still(use, {"prompt": prompt.head(who, h), "size": h["size"], "refs": refs, "seed": seed, "count": 1, "prefix": "head", "room": room, "light": h.get("light")})
        return next(iter(self.engine.run(order)))

    def plate(self, j):
        """只畫人站的地方的話，背景要用哪張空景。背景不是真的空景、空景不在或跟站位圖對不上、或這個 cut 會動到桌上的東西（尾幀），就回 None，整張畫。"""
        if not j.get("layout") or not j.get("real"):
            return None
        film, lib = self.film(j["film"])
        sc, i = core.find(film, j.get("scene"), j.get("cut"))
        c, which = sc["cuts"][i], "last" if j.get("which") == "last" else "first"
        if which == "last" and fix.TOUCH.search(c.get("act") or ""):
            return None
        pl = next((p for p in lib.get("places") or [] if p.get("id") == (sc.get("place") or "SET01")), {})
        plate = (c.get("refs") or {}).get("plate") or core.plate_of(pl, c.get("cam") or "", sc.get("light") or "L1", (c.get("block") or {}).get("first"))
        a, b = self.store.media_path(j["layout"]), plate and self.store.media_path(plate)
        return plate if a and b and room.match(a, b) else None

    def draft(self, j):
        """他挑好的那張構圖：正式的照它畫，只把人換成本人（只有 graph.STILL 寫了 draft 的那幾顆）。還沒挑、挑的不是構圖、挑完又改了站位或機位的，就沒有。"""
        if self.which_still(j) == "rough" or not self.kind().get("draft"):
            return None
        film = self.film(j["film"])[0]
        sc, i = core.find(film, j.get("scene"), j.get("cut"))
        mid = sc and (sc["cuts"][i].get("last") if j.get("which") == "last" else core.first_of(sc, i)["id"])
        m = next((m for m in self.store.media(mid) if m["id"] == mid), {}) if mid else {}
        return mid if m.get("rough") and m.get("layout") and m["layout"] == j.get("layout") and self.store.media_path(mid) else None

    def room(self, j, size, use, first=None, lines=False):
        """只畫人站的地方要用的那幾張圖。不能這樣畫就回 None。會自己改照片的那幾顆，人那一塊從雜訊畫起（fresh），從灰模開始它會把假人留在圖上；有他挑好的構圖就從那張開始。"""
        plate, kind = self.plate(j), graph.STILL[use["still"]["like"]]
        draft = self.draft(j) if plate else None
        there = sorted(self.seen(j["layout"]) or [], key=lambda r: -(r.get("far") or 0)) if lines else []
        bones, front = [r["bones"] for r in there if r.get("bones")], [b for r in there for b in r.get("front") or []]      # 給它看骨架線，不給灰色假人
        made = plate and room.make(self.store.media_path(j["layout"]), self.store.media_path(plate), graph.canvas(size, kind["step"]), os.path.join(self.engine.work, "input"), draft and self.store.media_path(draft), kind.get("small", 0), first and self.store.media_path(first), bones, front)
        return {**made, "fresh": bool(kind.get("edit") and not draft)} if made else None

    def seen(self, mid):
        """這張圖上誰在畫面的哪裡。站位圖自己帶著，照它出的靜圖也記了一份；你自己傳的照片沒有，回 None。"""
        return next((m.get("seen") for m in self.store.media(mid) if m["id"] == mid), None) if mid else None

    def looks(self, film, sc, i):
        """拍影片的時候，頭尾兩張圖上誰在哪裡。接前一支影片的，那支結束的樣子就是前一個 cut 的尾幀。只看參考圖的拍法沒有首尾幀，照站位算。"""
        c, f = sc["cuts"][i], core.first_of(sc, i)
        return {} if c.get("route") == "ref" else {"first": self.seen(f["id"] or (f["prev"] or {}).get("last")), "last": self.seen(c.get("last"))}

    def faces(self, j):
        """這張圖看得到誰的臉、從左到右怎麼排。"""
        lib = self.store.library()[1]
        if j.get("person"):
            return [p for p in lib.get("people") or [] if p["id"] == j["person"] and j.get("view") != "view_back"], None
        film = self.film(j["film"])[0]
        sc, i = core.find(film, j.get("scene"), j.get("cut"))
        which, at = "last" if j.get("which") == "last" else "first", self.seen(j.get("layout"))
        return prompt.Script(film, sc, i, lib, graph.clip(sc, i), seen={which: at} if at else None).faces(which)

    def pace(self, seat, took=None):
        """那個位子的靜圖模型，出一張大約幾分鐘。看構圖的不補臉，所以就算兩格放同一顆，也分開記。"""
        return self.store.still_pace(("rough " if seat == "rough" else "") + str(self.cfg.fresh().get(seat) or ""), took)

    def kind(self, seat="still"):
        """這個位子那顆靜圖模型怎麼用（graph.STILL）。"""
        return graph.STILL.get(models.names(self.cfg, seat=seat)["still"]["like"], {})

    def most(self, seat="still"):
        """這顆靜圖模型一次看得懂幾張參考圖。"""
        return self.kind(seat).get("most", 6)

    def crowded(self, j, who):
        """有的靜圖模型看灰色假人的時候，一次只畫得對一個人（graph.STILL 的 alone）。這一格有兩個以上就不要白畫，講清楚怎麼辦。看骨架線的不會走到這裡。"""
        seat = self.which_still(j)
        if len(who) > 1 and self.kind(seat).get("alone"):
            name = models.pick(self.cfg, seat)["name"]
            if self.plate(j) and not j.get("grey"):
                raise Broken("這一格有 %d 個人，站位圖是舊的，沒有記手腳在哪，%s 會畫錯人，所以沒有畫。把網頁重新整理，這一格再出一次就好" % (len(who), name))
            raise Broken("這一格有 %d 個人，%s 一次只畫得對一個人（考過），所以沒有畫。到進階設定把「%s」換一顆再出，或拆成一個人一個 cut" % (len(who), name, models.role(models.table(), seat)["name"]))

    def sheet(self, j):
        """一張出圖的單子要寫什麼字、給哪幾張圖看、多大、放哪裡。那個 cut 或那個人已經不在就回 None。"""
        if j.get("person"):
            return self.casting(j)
        film, lib = self.film(j["film"])
        sc, i = core.find(film, j.get("scene"), j.get("cut"))
        if sc is None:
            return None
        which = "last" if j.get("which") == "last" else "first"
        before = self.first_id(film, sc, i)[0] if which == "last" else None
        was = next((m for m in self.store.media(before) if m["id"] == before), {}) if before else {}
        if was.get("rough") and self.which_still(j) != "rough":                    # 首幀手上只有構圖那張：臉不算數，正式的尾幀不要照著它畫
            before = None
        before, at = before if before and self.store.media_path(before) else None, self.seen(j.get("layout"))
        s = prompt.Script(film, sc, i, lib, graph.clip(sc, i), say=self.words, seen={**({"first": self.seen(before)} if before else {}), **({which: at} if at else {})})
        there = s.on("first") if before else []                                    # 尾幀是改挑好的那張首幀，人本來就在上面，不算
        kept = was.get("suit") or {} if before else None
        text, pics = s.still(which, layout=j.get("layout"), before=before, real=bool(j.get("real")), most=self.most(self.which_still(j)), room=bool(self.plate(j)), edit=self.kind(self.which_still(j)).get("edit"), draft=self.draft(j), kept=kept, grey=bool(j.get("grey")))
        if any(w not in there for w in s.shown(which)) and not any(isinstance(x, prompt.Lines) for x in pics):      # 看骨架線的，兩個人也畫得對
            self.crowded(j, s.shown(which))
        w, h = core.R["sizes"][film.get("ratio") or "9:16"]
        return text, pics, (800, 1440) if h > w else (1440, 800), core.full(film, sc, sc["cuts"][i]), self.store.scene_dir(film["id"], sc["id"], "stills"), {"which": which, "suit": s.worn(which, kept), "place": sc.get("place") or "SET01", **({"seen": at} if at else {}), **({"layout": j["layout"]} if j.get("layout") else {})}      # 照哪張站位圖畫的：之後要照這張構圖出正式的，才知道站位有沒有改過

    def worn(self, mid, p):
        """那張照片上穿的是服裝庫的哪一套。機器出的圖記在圖上，匯入的就是表格裡原本那套。不是服裝庫的就是 None。"""
        m = next((x for x in self.store.media(mid) if x["id"] == mid), {}) if mid else {}
        return m["worn"] if m.get("worn") else (p.get("table") or p).get("dress")

    def casting(self, j):
        """選角：照他的臉（頭部錨點、正面、半側）和你調的體型，在本地重新出這個人。出好放進他的資料夾，換不換上去由你點。
        他有這個角度的全身照，就從那張開始畫、只換下巴以下（more 的 kept，哪裡沒有動）；單子寫了 whole 就不要這樣，整張從頭畫。
        會自己改照片的那幾顆（graph.STILL 的 edit）一樣從那張照片來，可是整張給它改，沒有哪裡是鎖著的，所以不記 kept。"""
        p = next((x for x in self.store.library()[1].get("people") or [] if x["id"] == j["person"]), None)
        if not p:
            return None
        view, img = j.get("view") or "view_front", p.get("img") or {}
        if view == "outfit" and not img.get("view_front"):
            raise Broken("要先有全身正面，才出得了衣服狀態")
        if not any(img.get(k) for k in ("anchor_head", "anchor_face", "face_front")):
            raise Broken("還沒有頭部錨點，出來會是另一個人")
        lib = self.store.library()[1]
        wear = next((w for w in lib.get("wardrobe") or [] if w["id"] == j["wear"]), None) if j.get("wear") else prompt.outfit_of(lib, p)
        put, start = wear if view != "outfit" or j.get("wear") else None, prompt.start_of(p, view)
        start = None if j.get("whole") or not self.store.media_path(start) else start
        same = view == "outfit" and not put or p.get("local") and view in ("view_side", "view_back")     # 只寫一句的、定案的人出側面背面：穿的就是正面那張那身
        was, now = self.worn(start, p), self.worn(img.get("view_front"), p) if same else (put or {}).get("id")
        tell = lambda k: next((w.get("text") or w["name"] for w in lib.get("wardrobe") or [] if w["id"] == k), p.get("wear") or "")      # noqa: E731
        free = bool(start and self.kind().get("edit"))
        text, pics = prompt.cast(p, view, j.get("text") or "", layout=j.get("layout"), say=self.words, wear=put, most=self.most(), start=start, had=tell(was), gets=tell(now), edit=free)
        more = {"view": view, "label": j.get("text") or (wear["name"] if j.get("wear") and wear else ""), **({"kept": pics[0].keep} if start and not free else {}),
                **({"build": {k: v for k, v in (p.get("build") or {}).items() if v}, **({"worn": now} if now else {})} if view == "outfit" or view.startswith("view_") else {})}      # 照哪個身材畫的、穿哪一套：之後他動了體型、換了衣服，才知道從哪裡改起
        return text, pics, (880, 1184), p["id"], self.store.path("library", p["id"]), {**more, "wear": j["wear"]} if j.get("wear") else more

    def picture(self, mid, name, size=None):
        """素材圖放進引擎。size 有給就裁成剛好那個大小，沒給就只轉正、縮到夠用。"""
        src = self.store.media_path(mid)
        if not src:
            raise NotReady("圖還沒從手機傳回來（%s）" % mid, mid)
        to = os.path.join(self.engine.work, "input", name)
        try:
            if size:
                media.fit(src, to, size)
            else:
                media.small(src, to, 1536)
        except (OSError, SyntaxError, ValueError) as e:      # 傳到一半壞掉，或不是真的圖片
            print("圖打不開", src, e)
            raise Broken("這張圖打不開，重傳一次或換一張（%s）" % mid) from None
        return name

    # ------------------------------------------------------------ 影片：什麼時候拍、拍哪支
    def todo(self):
        out, tune = [], self.settings()
        for film in self.store.each():
            if film["id"] != "F000":
                out += [{"film": film["id"], **x} for x in core.tonight(film, self.store.takes(film["id"]), tune)]
        return out

    def fresh(self):
        """今晚還排得進來的。排過的、你拿掉的、剛才出錯而且沒改過的不算。"""
        have, out = {(j["film"], j["scene"], j["cut"], j.get("lap", 0)) for j in self.store.jobs() if j["kind"] == "video"}, []
        for n, x in enumerate(self.todo()):
            k = (x["film"], x["scene"], x["cut"], x["lap"])
            if k not in have and k not in self.skip and k[:3] + (x["fp"],) not in self.skip:
                out.append((n, x))
        return out

    def hold(self, say, why, shot):
        """時間到了但還不能拍：網頁上說在等什麼。早上才發現一支都沒拍的話，why 就是原因。"""
        if self.run:
            self.info = say
        elif shot and (self.closed or not self.fresh()):      # 今晚收工了，你早起用電腦，成績那句不要蓋掉
            self.info = self.last
        elif not self.todo():
            self.info, self.held = NOTHING + "，今晚沒有要拍的", "" if shot else NOTHING
        else:
            self.info, self.held = say, "" if shot else why

    def fill(self):
        """把今晚要拍的排進工作單。"""
        for n, x in self.fresh():
            self.store.add_job(x["film"], "video", n=n, **{a: x[a] for a in ("scene", "cut", "lap", "frames", "model")})
        return [j for j in self.store.jobs("queued") if j["kind"] == "video"]

    def videos(self, s):
        t = self.sense.clock()
        inside = self.force or (s["on"] and core.in_night(t.hour * 60 + t.minute, s["start"], s["end"]))
        if not inside:
            if self.run:
                self.finish(self.closing() + "。時間到了，沒拍完的下一晚接著拍" if s["on"] else "先停了，今晚不拍")
            elif self.held and s["on"]:               # 整晚都沒等到機會，早上要講得出為什麼
                self.info = self.last = "昨晚一支都沒拍：" + self.held
            self.held = ""
            return False
        day = (t - datetime.timedelta(minutes=core.minutes(s["start"]))).date()
        wait, shot = s["idle"], day == self.tonight and bool(self.last)      # shot：今晚已經收工過一次
        if not self.force:
            idle = self.sense.idle()
            if (self.run and not self.paused and wait and idle < 1) or ((not self.run or self.paused) and idle < wait):
                self.paused = bool(self.run)
                self.hold(("你在用電腦，先停在這裡。離開 %d 分鐘後接著拍" if self.run else "時間到了，等你離開電腦 %d 分鐘就開始") % wait, "你一直在用電腦", shot)
                if self.run and self.used:
                    self.rest()
                return False
            if not self.engine_on() and not self.free():
                self.hold("顯示卡有別的程式在用，等它空下來就開始", "顯示卡一直有別的程式在用", shot)
                return False
        self.paused = False
        self.lacks = {k: x for k in ("fl", "ref") for x in [models.trouble(self.cfg, k) or models.trouble(self.cfg, "encoder")] if x}
        if not self.run:
            if day != self.tonight or self.force:         # 新的一晚（或你按了現在就跑），昨晚拿掉的、出錯的都重新來
                self.tonight, self.closed, self.last, self.skip, self.raw, self.off = day, False, "", set(), set(), {}
                for j in self.store.jobs("failed"):
                    if j["kind"] == "video":
                        self.store.drop_job(j["id"])
            if self.closed:
                return False
            self.bad_row, self.no_writer, self.late = 0, "", 0
            if not self.fill():
                self.info, self.force, self.held = self.last or NOTHING + "，今晚沒有要拍的", False, "" if self.last else NOTHING
                return False
            jobs = [j for j in self.store.jobs("queued") if j["kind"] == "video"]
            if all(self.seat(j) in self.lacks for j in jobs):      # 一支都拍不成，就不要開工
                why = self.lacks[self.seat(jobs[0])]
                self.info, self.force, self.held = why + "。今晚先不拍", False, why
                return False
            if self.sense.space(self.store.root) < 5:
                self.info, self.force, self.held = "硬碟剩不到 5 GB，先不拍", False, "硬碟剩不到 5 GB"
                return False
            self.held = ""
            self.run = {"since": now()}
            self.prepare()
        jobs, soon = [j for j in self.store.jobs("queued") if j["kind"] == "video"], set()
        if not jobs:                                  # 跑的時候你又補了料，一起拍
            jobs = self.fill()
        for j in core.order(jobs):
            if self.seat(j) in self.lacks:            # 這種拍法的模型沒抓齊，別種照拍
                self.skip.add((j["film"], j["scene"], j["cut"], j.get("lap", 0)))
                self.store.patch_job(j["id"], state="failed", say=self.lacks[self.seat(j)])
                continue
            if self.early(j):                         # 要接的那支還沒弄好，先拍別的
                soon.add(j["id"])
                continue
            try:
                if self.video(j, s):
                    self.late = 0
                    return True
            except NotReady as e:
                self.store.patch_job(j["id"], state="wait", say=str(e), need=e.need)
            except Exception as e:                    # 這一支有問題就跳過這一支，不要卡住整晚
                traceback.print_exc()
                return self.broke(j, None, plain(e))
        if any(j["id"] not in soon for j in self.fill()):      # 排好之後你又補齊了別的 cut
            return True
        if soon:
            self.info = "前一支在檢查和修，弄好就接著拍"
            self.over.wait(1)
            return True
        wait = [j for j in self.store.jobs("wait") if j["kind"] == "video"]
        for j in wait:                                # 圖到了就接著拍
            if not j.get("need") or self.store.media_path(j["need"]):
                self.store.patch_job(j["id"], state="queued")
                self.late = 0
                return True
        if wait:
            self.late = self.late or time.time()
            if abs(time.time() - self.late) < 900:
                self.info = "等圖從手機傳回家（%d 支）。手機要開著這一頁才會傳" % len(wait)
                return False
        if self.check and self.check.busy():          # 最後幾支還在檢查，明顯壞掉的要補拍
            self.info = "拍完了，正在檢查最後幾支"
            self.over.wait(1)
            return True
        self.finish(self.closing() + ("，%d 支的圖一直沒傳回家" % len(wait) if wait else ""))
        return False

    def early(self, j):
        """接前一支影片拍的：那支還在檢查、還在修，或壞掉了正要補拍，就先等一下。不然會接到壞的，一路壞下去。"""
        film = self.store.film(j["film"])[1]
        sc, i = core.find(film, j["scene"], j["cut"]) if self.check and film else (None, -1)
        if sc is None or sc["cuts"][i].get("route", "fl") == "ref" or core.first_of(sc, i)["from"] not in ("take", "motion"):
            return False
        p = core.source(self.store.takes(j["film"], j["scene"]), sc, sc["cuts"][i], sc["cuts"][i - 1])
        return bool(p) and (not self.check.settled(p["id"]) or p.get("verdict") != "pass" and any(o["kind"] == "video" and o.get("again") == p["id"] for o in self.store.jobs("queued")))

    def engine_on(self):
        return self.engine.alive()

    def closing(self):
        n = [t for f in self.store.films() for t in self.store.takes(f["id"]) if t["made"] >= self.run["since"]]
        good = sum(1 for t in n if t["state"] == "done")
        lack = [j for j in self.store.jobs("failed") if j["kind"] == "video" and j.get("say") in self.lacks.values()]
        return "拍了 %d 支%s%s" % (good, "，%d 支機器出錯" % (len(n) - good) if len(n) > good else "", "，%d 支沒拍（%s）" % (len(lack), lack[0]["say"]) if lack else "")

    def seat(self, j):
        """這支用的是哪個位子的模型。"""
        return "ref" if j.get("model") == "ref2va" else "fl"

    def prepare(self):
        """開拍前先把所有中文動作翻好，翻完就把副導卸掉。"""
        need, self.no_writer = [], ""
        for j in self.store.jobs("queued"):
            if j["kind"] != "video":
                continue
            film, lib = self.film(j["film"])
            sc, i = core.find(film, j["scene"], j["cut"])
            if sc is not None:
                prompt.Script(film, sc, i, lib, graph.clip(sc, i), say=lambda t: need.append(t) or t).text()
        need = [t for t in dict.fromkeys(need) if t and self.writer.known(t) is None]
        for k, t in enumerate(need):
            self.info = "副導在把動作寫成英文（%d／%d）" % (k + 1, len(need))
            self.words(t)
            if self.no_writer or self.over.is_set():
                break
        self.writer.stop()

    def finish(self, say):
        self.info = "收工，正在備份"
        self.rest()
        for j in self.store.jobs("queued", "running", "wait"):
            if j["kind"] == "video":
                self.store.drop_job(j["id"])
        note = self.save()
        self.run, self.force, self.paused = None, False, False
        off = "，".join("快速預覽的 %s 跑不起來（%s）" % (QUICK[k], why) for k, why in self.off.items())
        self.info = self.last = "。".join(x for x in (say, off and off + "，今晚改照正常的拍", note) if x)

    # ------------------------------------------------------------ 拍一支
    def wanted(self, film, sc, i, takes, j, tune):
        """排進去之後你可能又改過、或已經挑好了，開拍前再問一次。"""
        c = sc["cuts"][i] if sc is not None else {}
        if sc is None or c.get("on") is False:
            return False
        plan = j.get("again") or j.get("lap", 0) < core.takes_per(c, tune)
        return bool(plan and core.state(film, sc, i, takes, tune) not in ("pass", "short") and core.tries_left(takes, sc, c, core.fingerprint(film, sc, i), tune))

    def video(self, j, s):
        """拍一支。回 False 表示這支不用拍了。"""
        s = {**self.settings(), **s}
        film, lib = self.film(j["film"])
        sc, i = core.find(film, j["scene"], j["cut"])
        takes = self.store.takes(j["film"], j["scene"])
        if not self.wanted(film, sc, i, takes, j, s):
            self.store.drop_job(j["id"])
            return False
        c, fp, fast = sc["cuts"][i], core.fingerprint(film, sc, i), self.quick_one(s, j.get("lap", 0))
        self.info = "正在準備 %s %s" % (sc["id"], c["id"])
        prompt.Script(film, sc, i, lib, graph.clip(sc, i), say=self.words).text()       # 還沒翻過的先翻，引擎開了就不再叫副導
        self.only("engine")
        self.store.patch_job(j["id"], state="running", progress=0, left=0)
        began, first, level, t = time.time(), [0], self.store.get("memory_level", 0), None
        seed = int(hashlib.sha1(("%s|%s|%s|%d" % (film["id"], sc["id"], c["id"], now())).encode()).hexdigest()[:12], 16)

        def on(p):
            first[0] = first[0] or time.time()
            spent = time.time() - first[0]
            self.store.patch_job(j["id"], progress=round(p, 3), left=round(spent / p * (1 - p) / 60 + 0.7, 1) if p > 0.05 else 0)

        def lost(say):
            for k in tried:                           # 照正常的拍也一樣壞，那是這個 cut 的問題，不是快速預覽的，下一支照樣用
                self.off.pop(k, None)
            return self.broke(j, t, say, fp)
        go, tried = 0, []
        while True:
            first[0] = 0
            try:
                self.engine.start()                   # 開引擎會清掉上一輪的半成品，所以素材每次都重新放
                shot, clip, src = self.shot(film, sc, i, lib, seed, fast, s)
                use = models.names(self.cfg)
                by = (use[fast] if fast == "flash" else use)["fl" if shot["route"] == "fl" else "ref"]
                if t:                                 # 換了一種拍法再試，記的也要跟著換
                    self.store.patch_take(t["id"], fast=fast, model=by)
                t = t or self.store.new_take(film["id"], sc["id"], c["id"], state="running", fp=fp, lap=j.get("lap", 0), seed=seed, route=shot["route"], frames=clip["keep"], head=clip["head"],
                                             prompt=shot["prompt"], fast=fast, zh=prompt.chinese(shot["prompt"]), again=j.get("again") or "", model=by, reader=use["encoder"], where=fix.spot_of(sc, c, lib), **src)
                self.store.patch_job(j["id"], take=t["id"])
                self.info = "正在拍 %s %s 第 %d 支" % (sc["id"], c["id"], t["n"])
                files = self.engine.run(graph.video(use, shot), on=on)
                break
            except (eng.Refused, proc.Dead) as e:
                dead = isinstance(e, proc.Dead)
                if dead:
                    self.engine.stop()
                if fast and not isinstance(e, Broken) and not self.over.is_set():
                    # 快速預覽只是加分，不能為了它賠掉整晚：當一次或被退件一次，今晚就不再用，這支改照正常的拍，記憶體設定也不動
                    self.off[fast] = plain(e)
                    tried.append(fast)
                    if s.get("only"):                 # 試跑是要看它行不行，不要換別種頂替
                        return self.broke(j, t, plain(e))
                    fast = self.quick_one(s, j.get("lap", 0))
                    continue
                if not dead:
                    return lost(("" if isinstance(e, Broken) else "引擎不收：") + str(e))
                go += 1
                if go == 3 or self.over.is_set():
                    if level != self.store.get("memory_level", 0):
                        self.store.set("memory_level", level)      # 換省記憶體也沒救，表示不是記憶體的問題，換回來
                    return lost("連當 %d 次：%s" % (go, plain(e)))
                self.engine.step_down()
                self.info = "引擎當了，換一種記憶體設定再試一次"
        try:
            self.keep(film, sc, i, t, clip, files, time.time() - began)
        except (RuntimeError, OSError) as e:
            return self.broke(j, t, plain(e), fp)
        self.bad_row = 0
        self.store.drop_job(j["id"])
        if self.check:
            self.check.add(t["id"], self.again)
        return True

    def broke(self, j, t, say, fp=""):
        """這支沒拍成。理由寫在 take 上；連 take 都還沒有就寫在工作單上。同一個 cut 沒改過就別再試，會壞在同一個地方。"""
        print("沒拍成", t["id"] if t else "%s %s" % (j["scene"], j["cut"]), say)
        if t:
            self.store.patch_take(t["id"], state="error", say=say, made=now())
            self.store.drop_job(j["id"])
        else:
            self.store.patch_job(j["id"], state="failed", say=say)
        if fp:
            self.skip.add((j["film"], j["scene"], j["cut"], fp))
            for o in self.store.jobs("queued"):
                if o["kind"] == "video" and (o["film"], o["scene"], o["cut"]) == (j["film"], j["scene"], j["cut"]):
                    self.store.drop_job(o["id"])
        self.bad_row += 1
        if self.bad_row >= 3:                         # 連續壞三個就別燒整晚了。改好之後按「現在就跑」，或等明晚
            self.closed = True
            self.finish("連續 3 個 cut 都出錯，先停下來。最後一次的原因：" + say)
        return True

    def again(self, tid):
        """檢查說明顯壞掉：同一晚補拍一支，次數上限照算。你在進階設定關掉就不補。"""
        t, tune = self.store.take(tid), self.settings()
        film = self.store.film(t["film"])[1] if t else None
        sc, i = core.find(film, t["scene"], t["cut"]) if film else (None, -1)
        if sc is None or not self.run or not tune["again"]:
            return
        fp = core.fingerprint(film, sc, i)
        if fp == t.get("fp") and core.tries_left(self.store.takes(t["film"], t["scene"], t["cut"]), sc, sc["cuts"][i], fp, tune) > \
                sum(1 for j in self.store.jobs("queued", "running") if j["kind"] == "video" and (j["scene"], j["cut"]) == (t["scene"], t["cut"])):
            self.store.add_job(t["film"], "video", scene=t["scene"], cut=t["cut"], lap=t.get("lap", 0) + 1, frames=core.frames(t["frames"] / core.FPS), again=tid,
                               model=next((r["model"] for r in core.R["routes"] if r["key"] == sc["cuts"][i].get("route", "fl")), ""))
            self.bell.set()

    def shot(self, film, sc, i, lib, seed, fast, tune):
        """準備一支片的所有素材，放進引擎的資料夾。回傳 (工作單, 怎麼剪, 接的是哪一支)。"""
        c, put, motion = sc["cuts"][i], self.picture, None
        size, route = tuple(core.R["sizes"][film.get("ratio") or "9:16"]), c.get("route", "fl")
        first, prev = self.first_id(film, sc, i)
        if prev and c.get("link") == "motion" and route != "ref":
            move = self.moved(prev, first, sc["cuts"][i - 1])
            if not move:
                raise Broken("前一支的動作檔不見了，把前一個 cut 重拍一支就會有")
            motion = self.engine.put(move, "motion.mp4")
        clip = graph.clip(sc, i, first)
        s = prompt.Script(film, sc, i, lib, clip, say=self.quick, seen=self.looks(film, sc, i))
        pics = s.pictures()
        shot = {"route": route, "prompt": s.text(), "size": size, "length": clip["length"], "pin": clip["head"] + clip["keep"] - 1, "motion": motion, "fast": fast,
                "seed": seed, "prefix": "take",
                "steps": tune["steps"], "sampler": self.cfg["video"]["sampler"], "cache": tune["cache"] and not fast}
        if route != "ref":
            shot["first"] = put(first, "first.png", size)
            shot["last"] = put(c["last"], "last.png", size)
        if route != "fl":
            shot["refs"] = [shot[k] if k in ("first", "last") else put(mid, "ref%d.png" % k2) for k2, (k, mid) in enumerate(pics)]
        if c.get("lock") is not False:
            a = c["in"] - clip["head"] / core.FPS
            lines = [l for l in sc.get("lines") or [] if l["at"] < c["out"] - 0.05]      # 切點之後才開始的話不放
            self.audio_ready(lines, a, a + clip["length"] / core.FPS)
            x = media.mix(lines, a, a + clip["length"] / core.FPS, self.store.media_path, dry=True, hear=bool(c.get("hear")))
            path = os.path.join(self.engine.work, "input", "voice.wav")
            media.save(path + ".tmp", x)
            media.ff("-f", "wav", "-i", path + ".tmp", "-ar", 32000, "-ac", 2, path)
            proc.wipe(path + ".tmp")
            shot["audio"] = "voice.wav"
        return shot, clip, {"src": prev["id"], "first": first} if prev and route != "ref" else {"src": "", "first": first or ""}

    def audio_ready(self, lines, a, b):
        for l in core.lines_in(lines, a, b):
            if l.get("audio") and not self.store.media_path(l["audio"]):
                raise NotReady("聲音還沒從手機傳回來（%s）" % l["audio"], l["audio"])

    def keep(self, film, sc, i, t, clip, files, took):
        """剪掉多生的、配上聲音、存成一支片，順便留下最後一格和最後 0.9 秒給下一個 cut 接。"""
        c = sc["cuts"][i]
        pngs = [f for f in files if f.endswith(".png")]
        if len(pngs) < clip["head"] + clip["keep"]:
            raise RuntimeError("引擎只給了 %d 格，應該要 %d 格" % (len(pngs), clip["length"]))
        use = pngs[clip["head"]:clip["head"] + clip["keep"]]
        folder = self.store.scene_dir(film["id"], sc["id"], "takes")
        wav, out = os.path.join(self.store.path("tmp"), t["id"] + ".wav"), os.path.join(folder, t["id"] + ".mp4")
        own = [f for f in files if not f.endswith(".png")]
        if c.get("lock") is False and own:
            x = media.load(own[0], ch=2)
            a = round(clip["head"] / core.FPS * media.SR)
            x = x[a:a + round(clip["keep"] / core.FPS * media.SR)]
        else:
            x = media.mix(sc.get("lines"), c["in"], c["in"] + clip["keep"] / core.FPS, self.store.media_path)
        media.save(wav, x)
        media.encode(use, wav, out)
        media.encode(use[-core.L["tail_frames"]:], None, out.replace(".mp4", ".move.mp4"), exact=True)
        proc.wipe(wav)
        tail = os.path.join(folder, t["id"] + "_tail.png")
        shutil.copyfile(use[-1], tail)
        w, h = core.R["sizes"][film.get("ratio") or "9:16"]
        self.store.add_media(t["id"] + "_tail", "tail", tail, type="image/png", w=w, h=h, size=os.path.getsize(tail))
        self.store.add_media(t["id"], "video", out, type="video/mp4", w=w, h=h, dur=round(len(use) / core.FPS, 2), size=os.path.getsize(out))
        for f in files:
            if os.path.isfile(f):
                proc.wipe(f)
        where = t.get("where")
        try:
            where = where and fix.hold(self.store, self.store.library()[1], where)
        except OSError as e:                          # 留不下來就算了，片子要緊
            print("空景沒留到一份：%s" % e)
        self.store.patch_take(t["id"], state="done", took=round(took), frames=len(use), gen=clip["length"], tail=t["id"] + "_tail", made=now(), **({"where": where} if where else {}))

    # ------------------------------------------------------------ 接成一支
    def do_join(self, j):
        """通過的照順序接起來。還沒通過的 cut 先用首幀靜圖頂著，讓你先看節奏。
        ref：網頁的「看分鏡」畫好的畫面（一張一張的 JPG 接在一起），聲音照配，畫面整段用它。用完就丟，那是暫放的。"""
        board = self.store.media_path(j.get("ref"))
        if j.get("ref") and not board:
            raise NotReady("分鏡的畫面還沒傳回來", j["ref"])
        try:
            self.join(j, board)
        except NotReady:                                     # 聲音還在路上，等一下會再接一次：畫面留著
            board = None
            raise
        finally:
            if board:
                self.store.drop_media(j["ref"])
                proc.wipe(board)

    def join(self, j, board=None):
        film, _ = self.film(j["film"])
        scenes = [s for s in film["scenes"] if s.get("cuts") and (not j.get("scene") or s["id"] == j["scene"])]
        size = tuple(core.R["sizes"][film.get("ratio") or "9:16"])
        parts, sounds, hole, soft, beds, bare, places = [], [], [], set(), [], [], self.store.library()[1].get("places") or []
        for sc in scenes:
            takes, t0, t1 = self.store.takes(film["id"], sc["id"]), sc["cuts"][0]["in"], sc["cuts"][-1]["out"]
            own, said = [], sc.get("lines") or []
            if board:
                self.audio_ready(said, t0, t1)               # 手機錄的還沒傳回來就等，不要少一句又不講
                parts.append((board, max(1, core.rnd(t1 * core.FPS) - core.rnd(t0 * core.FPS))))
            for i, c in enumerate([] if board else sc["cuts"]):
                n, t = core.rnd(c["out"] * core.FPS) - core.rnd(c["in"] * core.FPS), core.passed(takes, sc, c)
                p = (self.store.media_path(core.clip_id(t, c)) or self.store.media_path(t["id"])) if t else None
                if p and t.get("shift"):
                    said = core.moved(said, c, t["shift"])
                if p and c.get("lock") is False:
                    own.append((c, p))
                if not p:
                    hole.append("%s %s" % (sc["id"], c["id"]))
                    p = self.store.media_path(self.first_id(film, sc, i)[0]) or self.store.media_path(c.get("last")) or self.grey(size)
                parts.append((p, max(1, n)))
            # 沒鎖聲音的 cut 用影片自己的聲音，那段時間裡我們的台詞就不要再疊上去。旁白、心裡的話影片裡不會有，照疊
            lines = [l for l in said if l.get("face") == "offm" or not any(c["in"] - 0.05 <= l["at"] and l["at"] + l["dur"] <= c["out"] + 0.05 for c, _ in own)]
            x = media.mix(lines, t0, t1, self.store.media_path)
            for c, p in own:
                y, at = media.load(p, ch=2), round((c["in"] - t0) * media.SR)
                x[at:at + len(y)] += y[:max(0, len(x) - at)]
            sounds.append(x)
            b = core.bed_of(next((p for p in places if p.get("id") == sc.get("place")), places[0] if places else {"id": "SET01"}))
            if b["id"] and not self.store.media_path(b["id"]):
                bare.append(sc["id"])                        # 他自己錄的還在手機上，沒傳回來：先不鋪，講出來
            if beds and beds[-1][0] == b:                    # 前後兩場在同一個地方，底聲不要斷
                beds[-1][1] += len(x)
            else:
                beds.append([b, len(x)])
            soft |= {l["audio"] for l in sc.get("lines") or [] if l.get("audio")}
        if not parts:
            raise RuntimeError("還沒有 cut 可以接")
        mid = self.store.next_media(film["id"] if not j.get("scene") else core.full(film, scenes[0]), "X")
        folder = self.store.path("films", film["id"], "out")
        os.makedirs(folder, exist_ok=True)
        wav, out = self.store.path("tmp", mid + ".wav"), os.path.join(folder, mid + ".mp4")
        x = media.np.concatenate(sounds)
        up = media.lift(x)                                   # 照講話的大小調，要在鋪底聲之前量
        media.save(wav, x + self.beds(beds, 0 if up else 7))
        media.join(parts, wav, out, size, up)
        proc.wipe(wav)
        held = {m["id"] for m in self.store.media(film["id"] + "_", "voice") if m.get("nc")}
        self.store.add_media(mid, "film", out, type="video/mp4", size=os.path.getsize(out), w=size[0], h=size[1], dur=round(sum(n for _, n in parts) / core.FPS, 1), hole=hole, nc=len(held & soft), **({"bare": bare} if bare else {}), **({"board": True} if board else {}))

    def beds(self, rows, more):
        """整支片的底聲。rows：[[哪一種（core.bed_of）, 幾格]]，換地方的時候淡出淡入 0.05 秒，才不會「啪」一聲。more：整支沒人講話的片不會調大聲，底聲自己補那幾 dB。"""
        out = []
        for k, (b, n) in enumerate(rows):
            path = self.store.media_path(b["id"]) if b["id"] else None
            x = bed.make(b["key"], n, b["db"] + more, media.load(path, ch=2) if path else None, seed=7 + k) if b["key"] or path else media.np.zeros((n, 2), "float32")
            s = min(n // 2, media.SR // 20)
            up = media.np.linspace(0, 1, s, dtype="float32")[:, None]
            x[:s] *= up
            x[n - s:] *= up[::-1]
            out.append(x)
        return media.np.concatenate(out)

    def grey(self, size):
        from PIL import Image
        p = self.store.path("tmp", "grey.png")
        Image.new("RGB", size, (96, 96, 96)).save(p)
        return p


def plain(e):
    """把錯誤變成一句看得懂的話。"""
    s = str(e).strip() or type(e).__name__
    if isinstance(e, KeyError):
        s = str(e.args[0])
    if isinstance(e, OSError) and getattr(e, "errno", None) == 28:
        s = "硬碟滿了"
    return s[:400]

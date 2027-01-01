# -*- coding: utf-8 -*-
"""代錄：這台沒有聲音引擎（沒有顯示卡的舊電腦）的時候，把排著的聲音單子打成一包，交給有引擎的機器照同一套程式錄，錄好再收回來。

這台自己的 home/config.json 寫 "voice": {"borrow": "cloud"} 才會走這條路，預設是關的。三步：
  python home/lend.py out <資料夾>               這台：把還沒交出去的聲音單子包成 order_….zip（加 --again：交出去還沒回來的也再包一次）
  python home/lend.py do <order_….zip> <資料夾>  有引擎的機器：照單子錄，包成 back_…_01.zip、_02.zip …
  python home/lend.py in <back_….zip> …           這台：聲音收進資料夾、記上清單，單子劃掉

錄的那台開一個只有這幾張單子的小資料庫，跑的是 night.py 同一個 do_voice，所以語氣、種子、耳朵檢查都跟家裡自己錄一樣。
要叫副導的兩件事（把語氣翻成英文、把「想要怎樣的聲音」拆成幾種講法）這台出單的時候先做好帶過去，錄的那台不叫副導。
包裡有他的台詞和角色的聲音，不能進 GitHub，只走他自己的私人空間。
"""
import glob
import json
import os
import re
import shutil
import sys
import tempfile
import time
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config  # noqa: E402
import core  # noqa: E402
import proc  # noqa: E402
from store import Store  # noqa: E402

WAIT, SENT = "這台沒有聲音引擎，等交給雲端錄", "交給雲端錄了，錄好會送回來"
PART = 3000000                                        # 回來的一包最多這麼大：私人空間一次拿不了太大的檔
CHUNK = 3500000                                       # 主機自己收送（home/post.py）的時候，比這個大的檔切成幾塊傳，到了再接回來
NUM = re.compile(r"^(.+)_([A-Z])(\d+)$")


class Away(Exception):
    """這張單子這台做不了，要交出去錄。不算失敗，也不算等太久。"""


def away(cfg):
    return (cfg.get("voice") or {}).get("borrow") == "cloud"


def own(j):
    return "%s_%s_%s" % (j["film"], j.get("scene"), j.get("line"))


# ------------------------------------------------------------ 這台：出單
def out(cfg, store, to, writer=None, again=False):
    """把還沒交出去的聲音單子包起來。回傳 (包在哪, 幾張)，沒有單子回 (None, 0)。

    帶去的只有這幾張單子用得到的：那幾場戲、那幾個人、他們的參考錄音、號碼編到第幾號。"""
    jobs = [j for j in store.jobs("queued") if j["kind"] == "voice" and (again or not j.get("sent"))]
    lib = store.library()[1] or {}
    people, films, used, kv, need, en, order = {}, {}, {}, {}, {}, {}, []

    def use(pid):
        p = next((x for x in lib.get("people") or [] if x["id"] == pid), None)
        if p and pid not in people:
            people[pid] = p
            kv["last:%s_M" % pid] = store.get("last:%s_M" % pid, 0)
            for m in store.media(pid + "_M", "voice") + [m for k in (p.get("voice") or {}).values() if k for m in store.media(k, "voice") if m["id"] == k]:
                need[m["id"]] = m
        return p

    for j in jobs:
        j = dict(j)
        if j.get("person"):
            p = use(j["person"])
            if not p:                                 # 人已經不在了：家裡自己錄也是直接劃掉
                store.drop_job(j["id"])
                continue
            if writer:                                # 「想要怎樣的聲音」先請副導拆好，錄的那台照用
                try:
                    j["ways"] = writer.ways((j.get("text") or "").strip(), (p.get("story") or "").strip(), p.get("sex") == "M")
                except (proc.Dead, OSError):
                    pass
        else:
            film = films.get(j["film"]) or store.film(j["film"])[1]
            sc = next((s for s in (film or {}).get("scenes", []) if s["id"] == j.get("scene")), None)
            l = next((x for x in (sc or {}).get("lines", []) if x["id"] == j.get("line")), None)
            if not l:                                 # 那句已經刪掉了
                store.drop_job(j["id"])
                continue
            mine = str(j.get("like") or "")
            if mine:                                  # 照他自己演的那段換聲音：那段要一起帶去，還沒傳回來就下次再交
                m = next((m for m in store.media(mine, "voice") if m["id"] == mine), None)
                if not m or not store.media_path(mine):
                    continue
                need[mine] = m
            films[j["film"]] = film
            used.setdefault(j["film"], set()).add(sc["id"])
            use(l.get("who") or (core.beside(sc, l) or {}).get("who") if l["kind"] == "breath" else l.get("who"))
            kv["last:%s_V" % own(j)] = store.get("last:%s_V" % own(j), 0)
            text = core.TONE + (l.get("mood") or "")
            if l.get("mood") and not mine and writer and not (lib.get("words") or {}).get(text.strip()):
                try:                                  # 他自己形容的語氣先翻成英文
                    got = writer.english(text)
                    if got != text:
                        en[text] = got
                except (proc.Dead, OSError):
                    pass
        order.append(j)
    if not order:
        return None, 0
    oid = time.strftime("%Y%m%d_%H%M%S")
    o = {"v": 1, "id": oid, "jobs": order, "kv": kv, "en": en,
         "films": {k: {**f, "scenes": [s for s in f["scenes"] if s["id"] in used[k]]} for k, f in films.items()},
         "library": {"v": lib.get("v", 1), "people": list(people.values()), "words": lib.get("words") or {}},
         "media": [{**{k: v for k, v in m.items() if k != "path"}, "file": bool(store.media_path(m["id"]))} for m in need.values()]}
    os.makedirs(to, exist_ok=True)
    path = os.path.join(to, "order_%s.zip" % oid)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("order.json", json.dumps(o, ensure_ascii=False))
        for m in o["media"]:
            if m["file"]:
                z.write(store.media_path(m["id"]), "media/%s.wav" % m["id"])
    for j in order:
        store.patch_job(j["id"], sent=oid, away=True, say=SENT)
    return path, len(order)


# ------------------------------------------------------------ 有引擎的機器：照單子錄
def do(cfg, pack, to, make=None, say=print):
    """照單子錄。一張錄完存一張，中途斷了再跑一次會從沒錄的接下去。引擎開不起來就整個停下來，不會把每一張都記成失敗。回傳回來的那幾包。"""
    import engine
    import night
    import voice
    import writer
    with zipfile.ZipFile(pack) as z:
        o = json.loads(z.read("order.json").decode("utf-8"))
        keep, root = os.path.join(to, "back_" + o["id"]), tempfile.mkdtemp(prefix="lend_")
        os.makedirs(keep, exist_ok=True)
        store = Store(os.path.join(root, "data"))
        store.save_library(o["library"], store.library()[0])
        for f in o["films"].values():
            store.save_film(f, store.film(f["id"])[0])
        for m in o["media"]:
            path = store.path("lend", m["id"] + ".wav")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            if m.get("file"):
                with open(path, "wb") as f:
                    f.write(z.read("media/%s.wav" % m["id"]))
            store.add_media(m["id"], m["kind"], path, **{k: v for k, v in m.items() if k not in ("id", "kind", "file")})
    for k, v in o["kv"].items():
        store.set(k, v)
    crew = night.Night(cfg, store, *(m(cfg, store) for m in make or (engine.Engine, voice.Voices, writer.Writer)))
    crew.no_writer = "代錄的機器不叫副導"
    for text, got in o["en"].items():
        store.set(crew.writer.key(text), got)
    try:
        for n, j in enumerate(o["jobs"], 1):
            file = os.path.join(keep, j["id"] + ".json")
            if os.path.isfile(file):
                continue
            seen, t, r = {m["id"] for m in store.media()}, time.time(), {"id": j["id"], "media": []}
            crew.ways = (lambda p, want, w=j["ways"]: w) if j.get("ways") is not None else (lambda p, want: [])
            try:
                crew.do_voice(j)
            except proc.Dead:
                raise
            except Exception as e:
                r["say"] = night.plain(e)
            for m in store.media():
                p = store.media_path(m["id"])
                if m["id"] not in seen and p:
                    shutil.copy(p, os.path.join(keep, m["id"] + ".wav"))
                    r["media"].append({k: v for k, v in m.items() if k != "path"})
            with open(file, "w", encoding="utf-8") as f:
                json.dump(r, f, ensure_ascii=False)
            say("%d/%d %s：%s，%d 秒" % (n, len(o["jobs"]), j.get("person") or own(j), r.get("say") or "%d 段" % len(r["media"]), time.time() - t))
    finally:
        for x in (crew.voices, crew.writer):
            if x.loaded():
                x.stop()
        store.db.close()
        shutil.rmtree(root, ignore_errors=True)
    return parcel(keep, o["id"], to)


def parcel(keep, oid, to):
    """結果分裝成幾包，一包不超過 PART。一張單子的東西不拆開。"""
    packs, cur, size = [], [], 0

    def flush():
        path = os.path.join(to, "back_%s_%02d.zip" % (oid, len(packs) + 1))
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("back.json", json.dumps({"v": 1, "id": oid, "jobs": cur}, ensure_ascii=False))
            for r in cur:
                for m in r["media"]:
                    z.write(os.path.join(keep, m["id"] + ".wav"), m["id"] + ".wav")
        packs.append(path)
    for file in sorted(glob.glob(os.path.join(keep, "*.json"))):
        with open(file, encoding="utf-8") as f:
            r = json.load(f)
        n = sum(os.path.getsize(os.path.join(keep, m["id"] + ".wav")) for m in r["media"])
        if cur and size + n > PART:
            flush()
            cur, size = [], 0
        cur, size = cur + [r], size + n
    if cur:
        flush()
    return packs


# ------------------------------------------------------------ 兩頭都用：太大的檔切塊傳
def cut(path, most=0):
    """太大的檔切成幾塊，放在旁邊（檔名後面加 .001、.002 …）。不用切就是它自己。回傳每一塊在哪。"""
    most = most or CHUNK
    if os.path.getsize(path) <= most:
        return [path]
    out = []
    with open(path, "rb") as f:
        for part in iter(lambda: f.read(most), b""):
            out.append("%s.%03d" % (path, len(out) + 1))
            with open(out[-1], "wb") as g:
                g.write(part)
    return out


def glue(parts, to):
    """幾塊照順序接回一個檔。只有一塊、而且就是它自己，就不動。"""
    parts = list(parts)
    if parts != [to]:
        with open(to + ".part", "wb") as g:
            for p in parts:
                with open(p, "rb") as f:
                    shutil.copyfileobj(f, g)
        os.replace(to + ".part", to)
    return to


# ------------------------------------------------------------ 這台：收件
def into(cfg, store, packs, say=print):
    """把錄好的收進來，號碼照這台的往下編。單子已經不在的（他取消了）就不收。回傳 (收了幾段, 幾張沒錄成)。"""
    got = bad = 0
    live = {j["id"]: j for j in store.jobs() if j["kind"] == "voice"}
    for pack in packs:
        with zipfile.ZipFile(pack) as z:
            for r in json.loads(z.read("back.json").decode("utf-8"))["jobs"]:
                j = live.pop(r["id"], None)
                if not j:
                    continue
                for m in r["media"]:
                    owner, letter = NUM.match(m["id"]).group(1, 2)
                    mid = store.next_media(owner, letter)
                    path = os.path.join(store.scene_dir(j["film"], j["scene"], "sound"), mid + ".wav") if owner == own(j) else store.path("library", owner, mid + ".wav")
                    os.makedirs(os.path.dirname(path), exist_ok=True)
                    with open(path, "wb") as f:
                        f.write(z.read(m["id"] + ".wav"))
                    store.add_media(mid, m["kind"], path, **{k: v for k, v in m.items() if k not in ("id", "kind", "made")})
                    got += 1
                if r.get("say") and not any(j.get("person") or NUM.match(m["id"]).group(1) == own(j) for m in r["media"]):
                    store.patch_job(j["id"], state="failed", say=r["say"])
                    bad += 1
                    say("%s 沒錄成：%s" % (j.get("person") or own(j), r["say"]))
                else:
                    store.drop_job(j["id"])
    return got, bad


def main(do_="", *more):
    cfg = config.load()
    if do_ == "out" and more:
        import writer
        store = Store(cfg.path("data"))
        path, n = out(cfg, store, more[0], writer.Writer(cfg, store), "--again" in more)
        print("包好了，%d 張單子：%s" % (n, path) if path else "沒有要交出去的聲音單子")
    elif do_ == "do" and len(more) == 2:
        try:
            packs = do(cfg, *more, say=lambda s: print(s, flush=True))      # 放背景跑、印到檔案裡也馬上看得到進度
        except proc.Dead as e:
            print("聲音引擎開不起來，先修好再跑一次（錄好的會留著）：%s" % e)
            return 1
        print("錄好了，%d 包：" % len(packs))
        for p in packs:
            print(p)
    elif do_ == "in" and more:
        got, bad = into(cfg, Store(cfg.path("data")), more)
        print("收進來 %d 段聲音%s" % (got, "，%d 張沒錄成" % bad if bad else ""))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))

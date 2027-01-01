# -*- coding: utf-8 -*-
"""每個位子用哪一顆模型。你選，這裡只負責找檔案、講清楚少什麼，不會自己換成別顆。

有哪些位子、能選哪幾顆：setup/models.json。你選了什麼：home/config.json 的 models。「3 下載模型」、主機、網頁的進階設定看的都是這兩份。
一個位子可以寫：
  清單上的代號              klein4
  自己放的檔名              xxx.safetensors，放在 models 底下那個位子的資料夾
  Hugging Face 的檔案網址    「3 下載模型」會照著抓，檔名就是網址最後一段
  副導寫 Ollama 的名字       gemma4:12b、hf.co/作者/模型:Q4_K_M

「3 下載模型」（setup/models.ps1）要知道的事也都來問這裡，規則才只有一份，回答是一行 JSON：
  python models.py show               清單，給人看的
  python models.py take 你打的字       代號、網址、名字：看得出給哪個位子就換上去，看不出來就回要問什麼
  python models.py choose 位子 哪一顆   換一顆
  python models.py need 代號 代號       要抓哪些檔：一定要的、你選的、再加這幾組
  python models.py only 代號 代號       只要這幾組
"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))      # 引擎附的 Python 不會自己去看這個資料夾

import fnmatch                   # noqa: E402
import glob                      # noqa: E402
import json                      # noqa: E402
import re                        # noqa: E402
import shutil                    # noqa: E402
import struct                    # noqa: E402
import subprocess                # noqa: E402
import time                      # noqa: E402
import urllib.error              # noqa: E402
import urllib.parse              # noqa: E402
import urllib.request            # noqa: E402

import config                    # noqa: E402
import core                      # noqa: E402
import proc                      # noqa: E402
import tunnel                    # noqa: E402

HUB = re.compile(r"^https?://(?:www\.)?(?:huggingface\.co|hf\.co)/([\w.-]+/[\w.-]+)(?:/(?:blob|resolve|raw)/([^/?#]+)/([^?#]+))?")
NAME = re.compile(r"^[\w.-]+(?:/[\w.-]+){0,3}:[\w.-]+$")
FILE = re.compile(r'^[^\\/:*?"<>|\r\n]{1,180}\.safetensors$', re.I)


class Bad(ValueError):
    """填的東西不能用。內容就是講給人聽的話。"""


def table():
    with open(os.path.join(core.ROOT, "setup", "models.json"), encoding="utf-8") as f:
        return json.load(f)


# ------------------------------------------------------------ 檔案在不在、是哪一種
def base(f):
    """這個檔放在硬碟上叫什麼。"""
    return f.get("name") or (f.get("path") or f.get("url") or f.get("match") or "").split("/")[-1]


def folder(cfg, f):
    return cfg.path(f["place"], *[x for x in [f.get("to")] if x])


def where(cfg, f):
    return os.path.join(folder(cfg, f), base(f))


def there(cfg, f):
    """這個檔在不在。抓到一半的（.part）不算。"""
    if f.get("ollama"):
        name, _, tag = f["ollama"].partition(":")
        at = name.split("/")
        at = ["*", "library"] + at if len(at) == 1 else ["*"] + at if len(at) == 2 else at
        return bool(glob.glob(cfg.path("models", "ollama", "manifests*", *[x if x == "*" else glob.escape(x) for x in at], glob.escape(tag))))
    if f.get("match"):
        d = folder(cfg, f)
        return os.path.isdir(d) and bool(fnmatch.filter(os.listdir(d), base(f)))
    return os.path.isfile(where(cfg, f))


def installed(cfg):
    """本地副導已經抓好的有哪幾顆，用 Ollama 的叫法。"""
    out = set()
    for p in glob.glob(cfg.path("models", "ollama", "manifests*", "*", "*", "*", "*")):
        host, who, name, tag = p.replace("\\", "/").split("/")[-4:]
        full = "/".join((host, who, name)) if host not in ("ollama.com", "registry.ollama.ai") else name if who == "library" else who + "/" + name
        out.add(full + ":" + tag)
    return sorted(out)


STILLS = ("rough", "still")       # 兩個位子都是靜圖模型：先看構圖的、正式的。能坐的一樣，認檔案的方法也一樣


def alike(text, t):
    """檔頭那段文字像哪一種：看裡面有哪些零件，引擎也是這樣認的。回傳位子和清單的代號，例如 {"klein9"}、{"fl", "ref"}。"""
    return {x["key"] for x in t["roles"] + t["sets"] if x.get("looks") and text and all(re.search(r, text) for r in x["looks"])}


_seen = {}


def kinds(path, t=None):
    """硬碟上這個檔像哪一種。只讀檔頭，不會把整個檔讀進來。"""
    try:
        s = os.stat(path)
        k = (path, s.st_size, s.st_mtime_ns)
        if k not in _seen:
            with open(path, "rb") as f:
                n = struct.unpack("<Q", f.read(8))[0]
                text = f.read(n).decode("utf-8", "replace") if 2 <= n <= min(1 << 27, s.st_size - 8) else ""
            _seen[k] = alike(text, t or table())
        return _seen[k]
    except (OSError, struct.error):
        return set()


def link(f):
    return "%s/%s/resolve/%s/%s" % (os.environ.get("HF_ENDPOINT") or "https://huggingface.co", f["repo"], urllib.parse.quote(f.get("rev") or "main", safe=""), urllib.parse.quote(f["path"]))


def far(f, t):
    """還沒抓的檔像哪一種：只跟 Hugging Face 要最前面那一小段，不用等抓完二十 GB 才發現不能用。要登入或連不上就看不到，回 None。"""
    def part(a, b):
        with urllib.request.urlopen(urllib.request.Request(link(f), headers={"Range": "bytes=%d-%d" % (a, b)}), timeout=20, context=tunnel.trust()) as r:
            if r.status == 200:                                # 不理我們只要一段，從頭給：自己跳過前面的
                r.read(a)
            return r.read(b - a + 1)
    try:
        n = struct.unpack("<Q", part(0, 7))[0]
        return alike(part(8, 7 + n).decode("utf-8", "replace") if 2 <= n <= 1 << 25 else "", t)
    except urllib.error.HTTPError as e:
        e.close()
        if e.code == 404:
            raise Bad("Hugging Face 上沒有這個檔，網址再貼一次") from None
    except (OSError, ValueError, struct.error):
        pass
    return None


# ------------------------------------------------------------ 這個位子現在是哪一顆
def role(t, key):
    return next((r for r in t["roles"] if r["key"] == key), None)


def fits(t, key, code):
    """清單上的這一組能不能坐這個位子。能就回那一組。"""
    return next((s for s in t["sets"] if s["key"] == code and key in s.get("for", [])), None)


def parts_of(t, key, code):
    """這一組在這個位子要用到的檔。影片模型一組有兩個，首尾幀和參考圖各用各的。"""
    return [f for f in t["files"] if f["set"] == code and f.get("as") not in {"fl", "ref"} - {key}]


def own(t, r, value):
    """清單上沒有的：自己放的檔、網址，或 Ollama 的名字。寫成跟清單一樣的一行。認不出來就回 None。"""
    if r["own"] == "ollama":
        return {"set": "", "ollama": value, "what": value, "gb": 0} if NAME.match(value) else None
    f, m = {"set": "", "as": "model", "place": "models", "to": r["to"], "gb": 0}, HUB.match(value)
    if m and m[3]:
        f.update(repo=m[1], rev=urllib.parse.unquote(m[2]), path=urllib.parse.unquote(m[3]))
        if base(f) in {base(x) for x in t["files"]}:           # 跟清單上的檔同名，存的時候前面加作者，不然會互相蓋掉
            f["name"] = m[1].split("/")[0] + "-" + base(f)
    else:
        f["path"] = value
    f["what"] = base(f)
    return f if FILE.match(base(f)) else None


def pick(cfg, key, t=None, value=None):
    """這個位子現在是哪一顆：{key, value, name 給人看的名字, set 清單代號（自己的就是空的）, files 要用到的檔, like 照哪一組的做法跑, bad 填錯了}。給 value 就是問「換成那一顆的話」。"""
    t = t or table()
    r, value = role(t, key), str(cfg.fresh().get(key) or "") if value is None else value
    s = fits(t, key, value)
    if s:
        return {"key": key, "value": value, "name": s["name"], "set": value, "files": parts_of(t, key, value), "like": value, "bad": ""}
    f = own(t, r, value)
    out = {"key": key, "value": value, "name": f["what"] if f else value, "set": "", "files": [f] if f else [], "like": "", "bad": "" if f else "「%s」不在清單上，也不是檔名" % value if value else "還沒選"}
    if f and key in STILLS and there(cfg, f):               # 讀取器和解圖的零件要配同一家的，看檔頭才知道是哪一家
        out["like"] = next((s["key"] for s in t["sets"] if fits(t, key, s["key"]) and s["key"] in kinds(where(cfg, f), t)), "")
        out["files"] += [x for x in t["files"] if out["like"] and x["set"] == out["like"] and x.get("as") != "model"]
        out["bad"] = "" if out["like"] else stranger(t, base(f))
    return out


def stranger(t, name):
    return "看不出 %s 是哪一家的靜圖模型。接得上的有 %s，用它們改出來的也可以" % (name, "、".join(s["name"] for s in t["sets"] if fits(t, "still", s["key"])))


def borrow(cfg):
    """這台沒有顯示卡、跑不動本地副導的時候，借 Claude 來寫：這台自己的 home/config.json 寫 "writer": {"borrow": "claude"}。
    沒這樣設定回空字串（照平常用本地模型）；有設定就回 claude 那支程式在哪，找不到回 None。
    規矩、技巧、檢查都還是這個專案的同一套，只有寫的人換了。用的是 Claude Code 的登入，算他帳號的用量。"""
    w = cfg.get("writer") or {}
    if w.get("borrow") != "claude":
        return ""
    return next((p for p in (w.get("claude"), shutil.which("claude"), os.path.expanduser("~/.local/bin/claude")) if p and os.path.isfile(p)), None)


def trouble(cfg, key, t=None):
    """這個位子現在能不能用。能用回空字串，不能用就講少什麼、去哪裡弄。"""
    if key == "writer" and borrow(cfg) != "":
        return "" if borrow(cfg) else "副導：這台設定成借用 Claude，可是找不到 claude 這支程式。先裝好 Claude Code 並登入"
    t = t or table()
    p, name = pick(cfg, key, t), role(t, key)["name"]
    if p["bad"]:
        return "%s：%s。到進階設定換一顆" % (name, p["bad"])
    gone = [f for f in p["files"] if not there(cfg, f)]
    if not gone:
        return ""
    if not p["set"] and gone[0] is p["files"][0] and not gone[0].get("repo") and not gone[0].get("ollama"):
        return "%s：找不到你指定的 %s，它要放在 %s" % (name, base(gone[0]), folder(cfg, gone[0]))
    return "%s選的是 %s，還沒抓齊。在電腦上點「3 下載模型」，或到進階設定抓" % (name, p["name"])


def names(cfg, t=None, seat="still"):
    """給引擎的檔名，graph.video 和 graph.still 用的就是這一份。seat 是這次的靜圖要用哪個位子的：看構圖的，還是正式的。"""
    t = t or table()

    def part(code, kind):
        return next((base(f) for f in t["files"] if f["set"] == code and f.get("as") == kind), "")

    def main(key):
        p = pick(cfg, key, t)
        return base(p["files"][0]) if p["files"] else ""
    like = pick(cfg, seat, t)["like"]
    return {"fl": main("fl"), "ref": main("ref"), "encoder": main("encoder"), "video_vae": part("video", "video_vae"), "audio_vae": part("video", "audio_vae"),
            "turbo": {k: part("turbo", k) for k in ("fl", "ref")}, "flash": {k: part("flash", k) for k in ("fl", "ref")},
            "still": {"like": next((s["like"] for s in t["sets"] if s["key"] == like), ""), "model": main(seat), "encoder": part(like, "reader"), "vae": part(like, "vae"), "lora": part(like, "lora")}}


def writer(cfg):
    """要跟 Ollama 講哪個名字。"""
    p = pick(cfg, "writer")
    return p["files"][0]["ollama"] if p["files"] else p["value"]


# ------------------------------------------------------------ 給網頁：看有哪些、換一顆
def options(cfg):
    """進階設定的「模型」那一塊要的全部東西。"""
    t, out = table(), []
    known, lic = {base(f) for f in t["files"]}, t["licenses"]

    def row(value, name, files, why="", mine=False):
        files = [{**f, "gb": os.path.getsize(where(cfg, f)) / 1e9} if not f["gb"] and not f.get("ollama") and there(cfg, f) else f for f in files]
        return {"v": value, "name": name, "why": why, "own": mine, "gb": round(sum(f["gb"] for f in files), 1), "lack": round(sum(f["gb"] for f in files if not there(cfg, f)), 1),
                "have": bool(files) and all(there(cfg, f) for f in files), "login": any(f.get("login") for f in files),
                "by": list(dict.fromkeys(f["by"] for f in files if f.get("by"))), "pages": list(dict.fromkeys(f.get("repo") or f.get("ollama") for f in files if f.get("repo") or f.get("ollama"))),
                "lic": ["%s：%s" % (lic[k]["name"], lic[k]["say"]) for k in dict.fromkeys(f["lic"] for f in files if f.get("lic"))]}
    for r in t["roles"]:
        key, now = r["key"], pick(cfg, r["key"], t)
        rows = [row(s["key"], s["name"], parts_of(t, key, s["key"]), s["why"]) for s in t["sets"] if fits(t, key, s["key"])]
        if r["own"] == "ollama":
            mine = [x for x in installed(cfg) if x not in {f.get("ollama") for f in t["files"]}]
        else:
            d = cfg.path("models", r["to"])
            like = {key} if key not in STILLS else {s["key"] for s in t["sets"] if fits(t, key, s["key"])}
            mine = [x for x in (sorted(os.listdir(d)) if os.path.isdir(d) else []) if x not in known and FILE.match(x) and like & kinds(os.path.join(d, x), t)]
        rows += [row(x, x, pick(cfg, key, t, x)["files"], "你自己放的", True) for x in mine]
        if not now["set"] and now["value"]:                    # 你指定的那一顆：還沒抓的網址、認不出來的、打錯的，都要看得到
            f = now["files"][0] if now["files"] else None
            same = next((x for x in rows if f and x["own"] and x["v"] in (now["value"], base(f))), None)
            if same:                                           # 網址抓好了，就是資料夾裡那一個
                same["v"] = now["value"]
            else:
                rows.append(row(now["value"], now["name"], now["files"], "你自己指定的", True))
        note = ""
        if not now["set"] and key not in STILLS and r["own"] == "file" and now["files"] and there(cfg, now["files"][0]) and key not in kinds(where(cfg, now["files"][0]), t):
            note = "這個檔看起來不像 H3 的%s，引擎可能不收。先用「試跑」試一次" % ("文字讀取器" if key == "encoder" else "影片模型")
        if key == "writer" and borrow(cfg) != "":
            note = "這台沒有顯示卡，副導借用 Claude 來寫，算你 Claude 帳號的用量。下面選的那一顆，要等有顯示卡的電腦才會用到"
        out.append({"key": key, "name": r["name"], "why": r["why"], "own": r["own"], "to": cfg.path("models", r["to"]) if r.get("to") else "", "now": now["value"], "say": trouble(cfg, key, t), "note": note, "list": rows})
    at = cfg.path("models")
    while not os.path.isdir(at) and os.path.dirname(at) != at:
        at = os.path.dirname(at)
    later = [row(s["key"], s["name"], [f for f in t["files"] if f["set"] == s["key"]], s["why"]) for s in t["sets"] if s["when"] == "later"]
    return {"roles": out, "later": later, "free": round(shutil.disk_usage(at).free / 1e9), "get": download(cfg)}


def tidy(cfg, key, text, t=None):
    """你選的或貼上來的，整理成設定檔要寫的樣子。不能用就丟 Bad，講為什麼。"""
    t = t or table()
    r, v = role(t, key), str(text or "").strip().strip('"').strip()
    if not r:
        raise Bad("沒有這個位子")
    if not v:
        raise Bad("還沒填")
    s = next((s for s in t["sets"] if s["key"] == v), None)
    if s:
        if not fits(t, key, v):
            raise Bad("「%s」不是給這個位子用的" % s["name"])
        return v

    def listed(same):
        """貼的剛好就是清單上那一顆，就記代號：它要配的零件才會一起抓。"""
        return next((s["key"] for s in t["sets"] if fits(t, key, s["key"]) for f in parts_of(t, key, s["key"])[:1] if same(f)), None)
    hub = HUB.match(v)
    if r["own"] == "ollama":
        v = re.sub(r"^ollama\s+(?:run|pull)\s+|^https?://(?:www\.)?ollama\.com/(?:library/)?", "", v).rstrip("/")
        if hub:
            v = "hf.co/" + hub[1] + (":" + urllib.parse.unquote(hub[3]).split("/")[-1] if hub[3] else "")
        v += "" if ":" in v else ":latest"
        if not NAME.match(v):
            raise Bad("看不懂這個名字。照 Ollama 網站上的寫，像 gemma4:12b")
        return listed(lambda f: f.get("ollama") == v) or v
    at = cfg.path("models", r["to"])
    if v.lower().split("?")[0].endswith(".gguf"):
        raise Bad("引擎讀不了 .gguf，要找同一顆的 .safetensors 檔")
    if hub:
        f = own(t, r, v)
        if not hub[3]:
            raise Bad("這是整個專案的頁面。點進 Files，打開那個 .safetensors 檔，貼那一頁的網址")
        if not f:
            raise Bad("這個網址不是 .safetensors 檔")
        code = listed(lambda x: (x.get("repo"), x.get("path")) == (f["repo"], f["path"]))
        if code:
            return code
        k = far(f, t)
        if key in STILLS and k is not None and not any(fits(t, key, x) for x in k):
            raise Bad(stranger(t, base(f)))
        return "https://huggingface.co/%s/resolve/%s/%s" % (hub[1], hub[2], hub[3])
    if re.match(r"^https?://", v):
        raise Bad("只認得 Hugging Face 的檔案網址。別的地方抓的，先把檔案放進 %s，再填檔名" % at)
    v = re.split(r"[\\/]", v)[-1]
    if not FILE.match(v):
        raise Bad("要填 .safetensors 的檔名，或 Hugging Face 上那個檔的網址")
    code = listed(lambda f: base(f) == v)
    if code:
        return code
    if not os.path.isfile(os.path.join(at, v)):
        raise Bad("資料夾裡沒有 %s。先把檔案放進 %s" % (v, at))
    if key in STILLS and not any(fits(t, key, k) for k in kinds(os.path.join(at, v), t)):
        raise Bad(stranger(t, v))
    return v


def choose(cfg, key, text):
    """換一顆：寫進 home/config.json，馬上算數，不用重開。"""
    v = tidy(cfg, key, text)
    try:
        config.put(cfg, "models", {key: v})
    except ValueError as e:
        raise Bad(str(e)) from None


# ------------------------------------------------------------ 從網頁叫電腦去抓
_getting = None


def download(cfg):
    """現在有沒有在抓、抓到哪。從網頁按的、在電腦上點的，都看得到。"""
    p, d, age = cfg.path("logs", "download.json"), {}, 1e9
    try:
        with open(p, encoding="utf-8-sig") as f:
            d = json.load(f)
        age = abs(time.time() - os.path.getmtime(p))
    except (OSError, ValueError):
        pass
    if (_getting is not None and _getting.poll() is None) or age < 20:
        return {"on": True, **({k: d.get(k) for k in ("name", "got", "bytes", "speed")} if age < 60 else {})}
    if _getting is None:
        return {"on": False}
    return {"on": False, "say": "都抓好了" if _getting.returncode == 0 else why(cfg)}


def why(cfg):
    """上一次下載留下的紀錄裡，不行的那幾句。"""
    logs = sorted(glob.glob(cfg.path("logs", "models-*.log")), key=os.path.getmtime)
    if logs:
        with open(logs[-1], encoding="utf-8-sig", errors="replace") as f:
            bad = [x.split("[不行] ", 1)[1].strip() for x in f if "[不行] " in x]
        if bad:
            return "。".join(dict.fromkeys(x.rstrip("。") for x in bad[-2:]))
    return "沒有抓成，到電腦上點「3 下載模型」看是什麼問題"


def fetch(cfg, sets=()):
    """在背景跑「3 下載模型」，沒有視窗。sets 有寫就只抓那幾組（快速預覽那種要用才抓的），沒寫就抓一定要的和你選好的那幾顆。"""
    global _getting
    if any(k not in {s["key"] for s in table()["sets"]} for k in sets):
        raise Bad("清單上沒有這一組")
    if download(cfg)["on"]:
        raise Bad("已經在抓了")
    try:
        _getting = subprocess.Popen(["powershell.exe" if proc.WIN else os.environ.get("PWSH", "pwsh"), "-NoLogo", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File",
                                     os.path.join(core.ROOT, "setup", "models.ps1"), "-Yes", *(["-Set", ",".join(sets)] if sets else [])], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=proc.HIDE)
    except OSError as e:
        raise Bad("下載程式開不起來（%s）" % e) from None


# ------------------------------------------------------------ 給「3 下載模型」用的
def shown(cfg):
    """清單，一行一組。你選的那幾顆前面有星號。"""
    t, out = table(), []

    def line(mark, s, files):
        n = sum(there(cfg, f) for f in files)
        return "  %s%-7s%6.1f GB　%s%s" % (mark, s["key"], sum(f["gb"] for f in files), s["name"], "　已經有了" if n == len(files) else "　有 %d／%d 個檔" % (n, len(files)) if n else "　要先登入來源網頁" if any(f.get("login") for f in files) else "")

    def rows(when):
        return [line(" ", s, [f for f in t["files"] if f["set"] == s["key"]]) for s in t["sets"] if s["when"] == when]
    out += ["【一定要】"] + rows("must") + ["", "【每個位子用哪一顆】星號是你現在選的，要換就打別顆的代號"]
    for r in t["roles"]:
        now = pick(cfg, r["key"], t)
        out.append("  " + r["name"])
        out += ["  " + line("*" if s["key"] == now["value"] else " ", s, parts_of(t, r["key"], s["key"])) for s in t["sets"] if fits(t, r["key"], s["key"])]
        if not now["set"]:
            out.append("    *%s%s" % (now["name"], "　" + trouble(cfg, r["key"], t).split("：", 1)[-1] if now["bad"] else "　已經有了" if not trouble(cfg, r["key"], t) else "　還沒抓齊"))
    return out + ["", "【要的時候再抓】打代號"] + rows("later")


def need(cfg, more=(), only=False):
    """要抓哪些檔：一定要的、你每個位子選的，再加上 more 那幾組。only 就只要 more。兩組共用的檔只列一次。回傳 {files, sets, bad}。"""
    t, bad, out, had = table(), [], [], set()
    codes = [] if only else [s["key"] for s in t["sets"] if s["when"] == "must"]
    codes += [c for c in more if c not in codes]
    files = [f for f in t["files"] if f["set"] in codes]
    for r in [] if only else t["roles"]:
        p = pick(cfg, r["key"], t)
        codes += [p["set"]] if p["set"] and p["set"] not in codes else []
        files += p["files"]
        if p["bad"]:
            bad.append("%s：%s" % (r["name"], p["bad"]))
        elif not p["set"] and not any(p["files"][0].get(k) for k in ("repo", "ollama")) and not there(cfg, p["files"][0]):
            bad.append(trouble(cfg, r["key"], t))
    for f in files:
        k = f.get("ollama") or where(cfg, f)
        if k in had or not any(f.get(x) for x in ("ollama", "url", "repo")):       # 你自己放的檔沒有地方可以抓
            continue
        had.add(k)
        out.append({"key": k, "what": f["what"], "gb": f["gb"], "have": there(cfg, f), "to": "" if f.get("ollama") else folder(cfg, f), "name": "" if f.get("ollama") or f.get("match") else base(f), "rev": f.get("rev") or "main",
                    **{x: f.get(x) or "" for x in ("ollama", "url", "repo", "path", "match", "sha256")}, "bytes": f.get("bytes") or 0})
    return {"files": out, "sets": codes, "bad": bad}


def take(cfg, text):
    """在「3 下載模型」打的字：代號、檔案網址、檔名、Ollama 的名字，可以一次好幾個。
    回傳 {sets 要加抓的, say 換了什麼, ask 看不出要放哪個位子的, bad 看不懂的}。"""
    t, out = table(), {"sets": [], "say": [], "ask": [], "bad": []}
    seats = {r["key"]: r["name"] for r in t["roles"]}

    def swap(keys, value):
        for k in keys:
            choose(cfg, k, value)
        out["say"].append("%s換成 %s" % ("、".join(seats[k] for k in keys), pick(cfg, keys[0], t)["name"]))
    for w in re.split(r"[,，\s]+", re.sub(r"\bollama\s+(?:run|pull)\s+", "", text.strip())):
        s = next((s for s in t["sets"] if s["key"] == w.lower()), None)
        try:
            if not w:
                continue
            if s and set(STILLS) & set(s.get("for") or ()):    # 同一顆可以拿來看構圖，也可以拿來出正式的：要放哪一格問你
                out["ask"].append({"text": w, "seats": [{"key": k, "name": seats[k]} for k in s["for"]]})
            elif s and s.get("for"):
                swap(s["for"], s["key"])
            elif s:
                out["sets"].append(s["key"])
            elif re.search(r"^[^/]+\.gguf$", w, re.I):
                raise Bad("引擎讀不了 .gguf，要找同一顆的 .safetensors 檔。是要給副導用的，就貼它在 Hugging Face 的網址")
            elif not re.search(r"[:/\\]|\.safetensors$", w):
                raise Bad("沒有「%s」這一組，有的是 %s" % (w, "、".join(s["key"] for s in t["sets"])))
            else:
                can = seats_for(cfg, w, t)
                if len(can) == 1:
                    swap(can, w)
                else:
                    out["ask"].append({"text": w, "seats": [{"key": k, "name": seats[k]} for k in can]})
        except Bad as e:
            out["bad"].append(str(e))
    return out


def seats_for(cfg, w, t):
    """清單上沒有的這一顆，可以放哪幾個位子。都不行就丟 Bad，講第一個原因。"""
    hub = HUB.match(w)
    if not re.search(r"\.safetensors(\?|$)", w) and not (hub and not hub[3]):
        tidy(cfg, "writer", w, t)
        return ["writer"]
    ok, said, like = [], [], set()
    for r in t["roles"]:
        if r["own"] == "file":
            try:
                v = tidy(cfg, r["key"], w, t)
            except Bad as e:
                said.append(str(e))
                continue
            if fits(t, r["key"], v):                           # 貼的就是清單上、給這個位子的那個檔
                return list(STILLS) if r["key"] in STILLS else [r["key"]]
            f = own(t, r, v)
            like |= (far(f, t) if f.get("repo") else kinds(where(cfg, f), t)) or set()
            ok.append(r["key"])
    if not ok:
        raise Bad(said[0])
    still = any(fits(t, "still", k) for k in like)
    return [k for k in ok if (k in STILLS if still else k in like)] or ok


def main(do="", *more):
    cfg = config.load()
    if do == "show":
        out = {"lines": shown(cfg)}
    elif do == "take":
        out = take(cfg, " ".join(more))
    elif do == "choose" and len(more) == 2:
        try:
            choose(cfg, *more)
            out = {"say": "%s換成 %s" % (role(table(), more[0])["name"], pick(cfg, more[0])["name"]), "bad": ""}
        except Bad as e:
            out = {"say": "", "bad": str(e)}
    elif do in ("need", "only"):
        codes = [s["key"] for s in table()["sets"]]
        bad = [x for x in more if x not in codes]
        out = {"files": [], "sets": [], "bad": ["沒有「%s」這一組，有的是 %s" % (bad[0], "、".join(codes))]} if bad else need(cfg, more, do == "only")
    else:
        print(__doc__)
        return 2
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))

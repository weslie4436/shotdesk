# -*- coding: utf-8 -*-
"""雲端代錄的工人跑的那一個指令。誰叫它、整條路怎麼走：setup/lend_cloud.md、knowledge/lend.md。

  python3 setup/lend_cloud.py <next.json> <order_….zip>      那一包被切成幾塊（….zip.001、.002）的話，每一塊都接在後面

第一次跑會在背景開始做：對檢查碼 → 裝 Python 套件 → 裝聲音引擎和模型（setup/voice_linux.py）→ 照單子錄（home/lend.py 的 do）→ 寫一張結果單。
然後在前面等，邊等邊印進度，最多等 5 分鐘就回來（工具一個指令最多只能跑 10 分鐘）。印出來的最後一段只會是這三種：

  === 還在錄 ===      同一個指令原樣再跑一次，會接著等，不會重錄（背景那支中途不見了會自己再開，從沒錄的接下去，最多開 3 次）
  === 可以交了 ===    最後一行是 publish_files 要的 files
  === 沒錄成 ===      最後一行也是 files：一張寫著原因的結果單（加上已經錄好的），一樣要交回去，主機才知道不用再等

東西都放在 out/lend/<單號>/（out/ 不會進 git）。單子和聲音是他的台詞和角色的聲音，不能 commit，也不能放到信箱頁以外的地方。
雲端那台是同一場重複用的（主機每一趟都叫同一場）：裝好的引擎和模型留著，下一趟不用重裝；前幾趟的 out/lend/<單號>/ 會在下一趟開始的時候清掉。
"""
import ctypes.util
import glob
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "home"))
WAIT = 300                                            # 在前面最多等這麼久（秒）。2027-01-01 實測雲端的工具一個指令跑 200 秒沒問題，上限是 10 分鐘，取中間
PAUSE = 20                                            # 引擎開不起來，隔這麼久再試一次（秒）
ID = re.compile(r"^\d{8}_\d{6}$")
PIP = (("sherpa_onnx", ("sherpa-onnx", "sherpa-onnx-core")), ("pypinyin", ("pypinyin",)), ("numpy", ("numpy",)), ("PIL", ("pillow",)))


class Stop(Exception):
    """錄不下去，原因講得出來。"""


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for part in iter(lambda: f.read(1 << 20), b""):
            h.update(part)
    return h.hexdigest()


def read(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def write(path, doc):
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False)
    os.replace(path + ".tmp", path)


def alive(pid):
    try:
        os.kill(int(pid), 0)
        return True
    except (OSError, ValueError, TypeError):
        return False


def folder(oid):
    return os.path.join(ROOT, "out", "lend", oid)


def say(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ------------------------------------------------------------ 背景那一半：真的在做事
def sh(cmd, what, wait=1800):
    """跑一個指令，印出來的字接到紀錄裡。沒成功就停，講最後幾行。"""
    p = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=ROOT, timeout=wait)
    text = p.stdout.decode("utf-8", "replace")
    for row in text.splitlines()[-400:]:
        print("   ", row, flush=True)
    if p.returncode:
        raise Stop("%s沒成功：%s" % (what, " / ".join(x.strip() for x in text.splitlines() if x.strip())[-300:] or "沒說原因"))


def pins():
    with open(os.path.join(ROOT, "setup", "tools.json"), encoding="utf-8") as f:
        return {x["name"]: x["ver"] for x in json.load(f)["python"]}


def python_parts():
    """少哪個套件就裝哪個，版本照 setup/tools.json。"""
    ver = pins()
    lack = [n + ("==" + ver[n] if n in ver else "") for mod, names in PIP if importlib.util.find_spec(mod) is None for n in names]
    if not lack:
        return
    say("裝 Python 套件", " ".join(lack))
    try:
        sh([sys.executable, "-m", "pip", "install", "--quiet", *lack], "裝 Python 套件")
    except Stop:                                      # 系統自帶的 Python 不給裝：這台是用完就丟的機器，可以硬裝
        sh([sys.executable, "-m", "pip", "install", "--quiet", "--break-system-packages", *lack], "裝 Python 套件")


def system_parts():
    """表演聲音引擎一開就要找 libvulkan；聽唸錯字要 ffmpeg。沒有就試著裝（只會在 Linux 做）。"""
    lack = [n for n, have in (("libvulkan1", ctypes.util.find_library("vulkan")), ("ffmpeg", shutil.which("ffmpeg"))) if not have]
    if not lack or not sys.platform.startswith("linux"):
        return
    say("裝系統套件", " ".join(lack))
    sudo = [] if os.geteuid() == 0 else ["sudo"]
    sh(sudo + ["apt-get", "install", "-y", "--no-install-recommends", *lack], "裝 " + "、".join(lack))


def record(want, pack, at):
    """回傳 (回來的那幾包, 引擎中途開不起來的原因)。"""
    if os.path.getsize(pack) != want.get("size") or digest(pack) != want.get("sha256"):
        raise Stop("單子在路上壞了（大小或檢查碼對不上），這一趟沒有錄")
    python_parts()
    system_parts()
    say("裝聲音引擎和模型（第一次大約 3 分鐘）")
    sh([sys.executable, "-X", "utf8", os.path.join(ROOT, "setup", "voice_linux.py")], "裝聲音引擎和模型")
    import config
    import lend
    import proc
    cfg, why = config.load(), ""
    say("開始錄")
    for k in (1, 2):                                  # 引擎開不起來再試一次；還是不行，已經錄好的照樣交回去
        try:
            return lend.do(cfg, pack, at, say=say), ""
        except proc.Dead as e:
            why = str(e)
            say("聲音引擎開不起來：%s" % why)
            if k == 1:
                time.sleep(PAUSE)
    keep = os.path.join(at, "back_" + want["id"])
    return (lend.parcel(keep, want["id"], at) if glob.glob(os.path.join(keep, "*.json")) else []), "聲音引擎開不起來：" + why


def bill(at, oid, packs, why=""):
    """結果單：回來哪幾包（大小、檢查碼、太大的切成哪幾塊）、錄了幾張幾段、哪幾張沒錄成。主機照這張對過才收。"""
    import lend
    rows = [read(f) or {} for f in sorted(glob.glob(os.path.join(at, "back_" + oid, "*.json")))]
    return {"v": 1, "id": oid, "ok": not why, "say": why, "jobs": len(rows), "parts": sum(len(r.get("media") or []) for r in rows),
            "bad": [{"id": r.get("id"), "say": r["say"]} for r in rows if r.get("say")],
            "packs": [{"name": os.path.basename(p), "size": os.path.getsize(p), "sha256": digest(p), "files": [os.path.basename(x) for x in lend.cut(p)]} for p in packs]}


def work(nxt, pack):
    want = read(nxt) or {}
    oid, t0 = str(want.get("id") or ""), time.time()
    at = folder(oid)
    state = os.path.join(at, "state.json")
    write(state, {"state": "running", "pid": os.getpid(), "since": t0})
    try:
        done = bill(at, oid, *record(want, pack, at))
    except Stop as e:
        done = bill(at, oid, [], str(e))
    except Exception as e:                            # 沒想到的錯也要交一張結果單回去，不然主機會一直等到逾時
        traceback.print_exc()
        done = bill(at, oid, [], "雲端那台自己出錯了：%s" % ("%s: %s" % (type(e).__name__, e))[:200])
    done["took"] = int(time.time() - t0)
    write(os.path.join(at, "done_%s.json" % oid), done)
    write(state, {"state": "done" if done["ok"] else "failed", "pid": os.getpid(), "since": t0})
    say("結束：%s" % ("錄好了" if done["ok"] else done["say"]))
    return 0


# ------------------------------------------------------------ 前面那一半：開工、等、講結果
def begin(nxt, pack, at):
    """還沒開始、或做到一半背景那支不見了，就開（再開一次會從沒錄的接下去）。同時跑兩次這個指令也只會開一支。
    回傳剛開的那一支；本來就在跑、或已經做完，回 None；開過 3 次還是做不完就不再開，回 False。"""
    state, lock, count = os.path.join(at, "state.json"), os.path.join(at, "lock"), os.path.join(at, "starts.json")
    st = read(state)
    if st and (st["state"] != "running" or alive(st.get("pid"))):
        return None
    if not st and os.path.isfile(lock) and time.time() - os.path.getmtime(lock) < 30:
        return None                                   # 另一個剛開，還沒寫下狀態
    n = read(count, 0)
    if n >= 3:
        return False
    write(count, n + 1)
    with open(lock, "w", encoding="ascii") as f:
        f.write(str(os.getpid()))
    if st:
        os.remove(state)                              # 舊的狀態先拿掉，等新的那支自己寫
    with open(os.path.join(at, "log.txt"), "ab") as out:
        return subprocess.Popen([sys.executable, "-X", "utf8", os.path.abspath(__file__), "--work", nxt, pack], stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                                cwd=ROOT, start_new_session=True)


def give_up(at, oid, why):
    """背景那支沒辦法自己寫結果單的時候，前面這支替它寫一張（已經錄好的一起包），主機才知道不用再等。"""
    import lend
    keep = os.path.join(at, "back_" + oid)
    packs = lend.parcel(keep, oid, at) if glob.glob(os.path.join(keep, "*.json")) else []
    write(os.path.join(at, "done_%s.json" % oid), {**bill(at, oid, packs, why), "took": 0})
    write(os.path.join(at, "state.json"), {"state": "failed", "pid": 0, "since": time.time()})
    return tell(at, oid, {"state": "failed"})


def tell(at, oid, st):
    done = read(os.path.join(at, "done_%s.json" % oid)) or {}
    files = [{"as": "back/" + f, "path": os.path.join(at, f)} for p in done.get("packs") or [] for f in p.get("files") or [p["name"]]]
    files.append({"as": "back/done_%s.json" % oid, "path": os.path.join(at, "done_%s.json" % oid)})
    mins = max(1, round((done.get("took") or 0) / 60))
    if st["state"] == "done":
        print("=== 可以交了 ===")
        print("錄了 %d 張單子、%d 段聲音，%d 張沒錄成，花了 %d 分鐘。" % (done.get("jobs", 0), done.get("parts", 0), len(done.get("bad") or []), mins))
    else:
        print("=== 沒錄成 ===")
        print("原因：%s（已經錄好 %d 張，一起交回去）" % (done.get("say") or "沒說原因", done.get("jobs", 0)))
    print("publish_files 的 files 用下面這一行，整行照抄：")
    print(json.dumps(files, ensure_ascii=False))
    return 0 if st["state"] == "done" else 1


def show(at):
    """把紀錄裡還沒印過的印出來。印到哪裡記在旁邊，下一次跑這個指令接著印，不會整份重印。"""
    mark = os.path.join(at, "seen")
    seen = read(mark, 0)
    try:
        with open(os.path.join(at, "log.txt"), "rb") as f:
            f.seek(seen)
            new = f.read()
    except OSError:
        return
    if new:
        sys.stdout.write(new.decode("utf-8", "replace"))
        sys.stdout.flush()
        write(mark, seen + len(new))


def main(nxt="", *packs):
    if nxt == "--work":
        return work(*packs)
    if not (nxt and packs and os.path.isfile(nxt) and all(os.path.isfile(p) for p in packs)):
        print(__doc__)
        return 2
    nxt, want = os.path.abspath(nxt), read(nxt) or {}
    oid = str(want.get("id") or "")
    if not ID.match(oid):
        print("=== 沒錄成 ===\nnext.json 裡的單號不對：%r。沒有東西可以交，照實回報就好。" % oid)
        return 1
    at = folder(oid)
    os.makedirs(at, exist_ok=True)
    for d in glob.glob(os.path.join(os.path.dirname(at), "*")):      # 這台會被重複使用：前幾趟留下的單子和聲音已經交回去了，不留在這裡
        if os.path.isdir(d) and os.path.basename(d) != oid:
            shutil.rmtree(d, ignore_errors=True)
    pack = os.path.join(at, "order_%s.zip" % oid)
    if not os.path.isfile(pack):                      # 照 next.json 寫的順序，把拿到的那幾塊接回一包
        import lend
        have, order = {os.path.basename(p): os.path.abspath(p) for p in packs}, [os.path.basename(f) for f in want.get("files") or []]
        if not order:
            return give_up(at, oid, "next.json 沒寫是哪一包，這一趟沒有錄")
        if any(n not in have for n in order):
            return give_up(at, oid, "單子沒有拿齊（少了 %s），這一趟沒有錄" % "、".join(n for n in order if n not in have))
        lend.glue([have[n] for n in order], pack)
    state, t0, child, born = os.path.join(at, "state.json"), time.time(), None, time.time()
    while True:
        st = read(state)
        if not st or st["state"] == "running":
            mine = bool(child) and child.poll() is not None            # 我開的那支結束了（自己開的要這樣問，不然它死了也還掛在名單上）
            if mine:
                try:
                    os.remove(os.path.join(at, "lock"))
                except OSError:
                    pass
            if child is None or mine or (st and not alive(st.get("pid"))):
                new = begin(nxt, pack, at)
                if new is False:
                    show(at)
                    return give_up(at, oid, "雲端那台錄到一半一直被中斷，試了 3 次都沒錄完")
                if new is not None:
                    child, born = new, time.time()
                elif child is None:
                    child = False                     # 別的那一次開的：只等，不用問它
            st = read(state)
        show(at)
        if st and st["state"] != "running":
            return tell(at, oid, st)
        if not st and time.time() - born > 90 and not (child and child.poll() is not None):
            return give_up(at, oid, "雲端那台的錄音程式開不起來")
        if time.time() - t0 > WAIT:
            print("=== 還在錄 ===\n同一個指令原樣再跑一次，會接著等。")
            return 3
        time.sleep(2)


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))

# -*- coding: utf-8 -*-
"""給代錄的機器用（Linux x64，沒有顯示卡也可以）：把兩顆聲音引擎、聲音模型、耳朵裝到這個專案預設的位置，設定成只用處理器。

  python setup/voice_linux.py          抓還沒有的（大約 4.6 GB），裝好
  python setup/voice_linux.py --list   只列出要抓什麼、放哪裡，不抓

版本和網址照 setup/tools.json、setup/models.json 那一份，只是把 Windows 的壓縮檔換成同一版的 Linux 檔。
裝好以後：python home/lend.py do <order_….zip> <資料夾>
Python 套件自己裝：pip install numpy pillow sherpa-onnx pypinyin（版本看 setup/tools.json 的 python）。
"""
import fnmatch
import hashlib
import json
import os
import shutil
import sys
import tarfile
import tempfile
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "home"))

import config  # noqa: E402
import models  # noqa: E402

# 引擎：哪一個工具、Windows 檔名的尾巴換成什麼、裝好以後要有哪個檔
TOOLS = (("codec.cpp", "windows-x64-vulkan.zip", "linux-x64-cpu.tar.gz", "codec", "bin/tts-server"),
         ("Breeze-TTS-2.cpp", "windows-x64-vulkan.zip", "linux-x64-vulkan.tar.gz", "acting", "breeze-server"))      # 這顆只出 vulkan 版，沒有顯示卡要先裝 libvulkan1，跑的時候加 --cpu（設定寫 voice.cpu 就會加）
HF = os.environ.get("HF_ENDPOINT") or "https://huggingface.co"


def get(url, path, sha=""):
    """抓到 path。已經有就不抓。先抓成 .part，抓完才改名，斷掉不會留一個壞檔。"""
    if os.path.isfile(path) and os.path.getsize(path):
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    h = hashlib.sha256()
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "shotdesk-setup"}), timeout=60) as r, open(path + ".part", "wb") as f:
        for part in iter(lambda: r.read(1 << 20), b""):
            f.write(part)
            h.update(part)
    if sha and h.hexdigest() != sha.lower():
        os.remove(path + ".part")
        raise SystemExit("檢查碼不對，沒有裝：%s" % url)
    os.replace(path + ".part", path)


def wanted(cfg):
    """要抓的模型檔 [(網址, 放哪, 檢查碼)]。兩顆聲音模型，加上耳朵那兩個檔。"""
    out = []
    for f in models.need(cfg, ["voice", "acting", "check"], True)["files"]:
        if os.path.basename(f["to"]) not in ("breezy", "acting", "ear"):
            continue
        if f["url"]:
            out.append((f["url"], os.path.join(f["to"], f["name"]), f.get("sha256") or ""))
        elif f["match"]:                              # 一組檔：問 Hugging Face 那個資料夾裡有哪些
            with urllib.request.urlopen("%s/api/models/%s/tree/%s?recursive=1" % (HF, f["repo"], urllib.parse.quote(f["rev"], safe="")), timeout=60) as r:
                for x in json.loads(r.read().decode("utf-8")):
                    if x.get("type") == "file" and fnmatch.fnmatch(os.path.basename(x["path"]), f["match"]):
                        out.append((models.link({**f, "path": x["path"]}), os.path.join(f["to"], os.path.basename(x["path"])), ""))
        else:
            out.append((models.link(f), os.path.join(f["to"], f["name"]), f.get("sha256") or ""))
    return out


def engines(cfg):
    """要裝的引擎 [(網址, 裝到哪個資料夾, 裝好要有的檔)]。"""
    with open(os.path.join(ROOT, "setup", "tools.json"), encoding="utf-8") as f:
        tools = json.load(f)["tools"]
    out = []
    for name, win, linux, to, proof in TOOLS:
        t = next(x for x in tools if name in x["name"])
        if not t["url"].endswith(win):
            raise SystemExit("setup/tools.json 裡 %s 的檔名跟這支程式想的不一樣，先對一下" % name)
        out.append((t["url"][:-len(win)] + linux, cfg.path("tools", to), proof))
    return out


def install(url, to, proof):
    if os.path.isfile(os.path.join(to, proof)):
        return
    tmp = tempfile.mkdtemp()
    try:
        get(url, os.path.join(tmp, "a.tar.gz"))
        with tarfile.open(os.path.join(tmp, "a.tar.gz")) as z:
            z.extractall(os.path.join(tmp, "x"))
        hit = next((d for d, _, _ in os.walk(os.path.join(tmp, "x")) if os.path.isfile(os.path.join(d, proof))), None)
        if not hit:
            raise SystemExit("壓縮檔裡找不到 %s：%s" % (proof, url))
        shutil.rmtree(to, ignore_errors=True)
        os.makedirs(os.path.dirname(to), exist_ok=True)
        shutil.move(hit, to)
        os.chmod(os.path.join(to, proof), 0o755)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    cfg, dry = config.load(), "--list" in sys.argv
    for url, to, proof in engines(cfg):
        print("引擎", url, "→", os.path.join(to, proof), flush=True)
        if not dry:
            install(url, to, proof)
    for url, path, sha in wanted(cfg):
        print("模型", url, "→", path, flush=True)
        if not dry:
            get(url, path, sha)
    if not dry:
        try:
            with open(cfg.file, encoding="utf-8-sig") as f:
                mine = json.load(f)
        except (OSError, ValueError):
            mine = {}
        mine["voice"] = {**(mine.get("voice") or {}), "cpu": True}
        mine["voice"].pop("borrow", None)            # 這台是負責錄的，不能再往外交
        with open(cfg.file, "w", encoding="utf-8") as f:
            json.dump(mine, f, ensure_ascii=False, indent=2)
        print("裝好了。設定寫在", cfg.file)
    return 0


if __name__ == "__main__":
    sys.exit(main())

# -*- coding: utf-8 -*-
"""東西齊不齊。照 setup/tools.json 和 setup/models.json 兩張清單對：安裝和檢查看同一份，不會兩邊講不一樣。"""
import fnmatch
import glob
import json
import os
from importlib import metadata

import core
import machine
import proc


def table(name):
    with open(os.path.join(core.ROOT, "setup", name), encoding="utf-8") as f:
        return json.load(f)


def _exe(p):
    """清單寫的是 Windows 的檔名。在別的系統測試時，程式沒有 .exe。"""
    return p if proc.WIN or not p.endswith(".exe") else p[:-4]


def tools(cfg):
    """[(名稱, 在不在, 該在哪)]。解壓縮程式只有安裝時用，不算。"""
    rows = []
    for t in table("tools.json")["tools"]:
        if t["key"] != "unzip":
            p = _exe(cfg.path(t["place"], *[x for x in (t.get("to") or "", t.get("proof") or "") if x]))
            rows.append((t["name"], os.path.isfile(p), p))
    p = _exe(cfg.path("engine", "python_embeded", "python.exe"))
    return rows + [("引擎自己帶的 Python", os.path.isfile(p), p)]


def packages():
    """[(拿來做什麼, 裝了沒, 名字)]。主機自己用的小工具，跟引擎裝在同一套 Python 裡。"""
    def there(name):
        try:
            return bool(metadata.version(name))
        except metadata.PackageNotFoundError:
            return False
    return [(k["why"], there(k["name"]), k["name"]) for k in table("tools.json")["python"]]


def missing(cfg, key):
    """這一組模型缺哪幾個檔。抓到一半的（.part）不算有。"""
    out = []
    for f in table("models.json")["files"]:
        if f["set"] != key:
            continue
        if f.get("ollama"):
            name, tag = f["ollama"].split(":")
            ok = glob.glob(cfg.path("models", "ollama", "manifests*", "*", "library", name, tag))
        else:
            folder, want = cfg.path(f["place"], *[x for x in [f.get("to")] if x]), (f.get("path") or f.get("url") or f.get("match")).split("/")[-1]
            ok = os.path.isdir(folder) and fnmatch.filter(os.listdir(folder), want)
        if not ok:
            out.append(f["what"] + ("（%s GB）" % f["gb"] if f["gb"] >= 0.1 else ""))
    for n in table("tools.json").get("nodes") or []:          # 有的模型要多裝一個引擎外掛才跑得動，裝完才會有這個檔
        if n["set"] == key and not os.path.isfile(cfg.path("work", "custom_nodes", n["name"], "installed-version.txt")):
            out.append("引擎外掛 " + n["name"])
    return out


def models(cfg):
    """[(哪一組, 缺的檔)]，只看一定要的那幾組。"""
    return [(s["name"], missing(cfg, s["key"])) for s in table("models.json")["sets"] if s["when"] == "must"]


def report(cfg):
    """全部看一遍。回傳 [(名稱, 好不好, 一句話, 哪一類)]，哪一類是 tool、model 或 machine。"""
    rows = [(n, ok, "" if ok else "找不到 " + p, "tool") for n, ok, p in tools(cfg)]
    rows += [(n, ok, "" if ok else "還沒裝 " + p, "tool") for n, ok, p in packages()]
    rows += [("模型：" + n, not gone, "缺 " + "、".join(gone) if gone else "", "model") for n, gone in models(cfg)]
    name, ram = cfg["device"]["name"], machine.memory()["total"]
    g = machine.pick(name)
    rows.append(("顯示卡", bool(g), "%s，%.0f GB" % (g["name"], g["total"]) if g else "找不到名字有「%s」的顯示卡" % name, "machine"))
    rows.append(("記憶體", ram > 28, "%.0f GB" % ram, "machine"))
    return rows

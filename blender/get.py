"""把 stuff.json 列的材質照片抓下來。全部是 CC0，可以商用，不用標出處。

  python get.py --to 材質資料夾                            攝影棚
  python get.py --to 材質資料夾 --list stuff_sets.json     再加學校、銀行、辦公室

版本是固定的，每個檔案都對檢查碼，對不上就不留。已經有的不重抓，斷掉再跑一次就好。
"""
import argparse
import hashlib
import json
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))


def listing(path=None):
    """清單 → [(網址, 存在哪, 大小, 檢查碼)]"""
    with open(path or os.path.join(HERE, "stuff.json"), encoding="utf-8") as f:
        d = json.load(f)
    return [(d["from"].format(repo=s["repo"], commit=d["commits"][s["repo"]], path=x["path"]), s["name"] + "/" + x["as"], x["bytes"], x["sha256"]) for s in d["stuff"] for x in s["files"]]


def good(path, size, sha):
    if not os.path.isfile(path) or os.path.getsize(path) != size:
        return False
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest() == sha


def fetch(job, to):
    url, name, size, sha = job
    path = os.path.join(to, *name.split("/"))
    if good(path, size, sha):
        return "有了"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    why = ""
    for k in range(4):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                data = r.read(size + 1)
            if len(data) != size or hashlib.sha256(data).hexdigest() != sha:
                why = "內容跟清單對不上"
                continue
            with open(path + ".part", "wb") as f:
                f.write(data)
            os.replace(path + ".part", path)
            return "抓好"
        except OSError as e:
            why = str(e)
            time.sleep(2 ** k)
    return "失敗：%s（%s）" % (name, why)


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument("--to", required=True)
    a.add_argument("--list", default=None, help="別的清單。學校、銀行、辦公室用 stuff_sets.json")
    A = a.parse_args(argv)
    jobs = listing(os.path.join(HERE, A.list) if A.list else None)
    print("材質 %d 個檔案，共 %.0f MB" % (len(jobs), sum(j[2] for j in jobs) / 1e6), flush=True)
    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(lambda j: fetch(j, A.to), jobs))
    bad = [g for g in got if g.startswith("失敗")]
    print("新抓 %d 個，本來就有 %d 個" % (got.count("抓好"), got.count("有了")))
    for b in bad:
        print(b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

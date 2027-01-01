# -*- coding: utf-8 -*-
"""副導寫戲的考試：固定幾句想法，用設定裡那顆模型真的寫一場。每一問、它每一答都記下來。
改了程式，拿記下來的回答重走一遍就好，不用再等模型；也看得出是它沒寫，還是它寫對了、程式看不懂丟掉。

會用到顯示卡：主機先停掉，他在用電腦或玩遊戲的時候不要跑。

    python home/tests/try_play.py                          有哪些題目
    python home/tests/try_play.py slap                     寫一場
    python home/tests/try_play.py slap --model qwen3.5:9b  這一次換一顆寫，不改設定
    python home/tests/try_play.py slap --again             不叫模型，拿上次的回答用現在的程式重走

存在主機資料夾的 logs/tries/題目_模型：play.txt 是定稿，asked.json 是每一問每一答。
機位表在 places.json，場景的機位或站位改過，先跑 node home/tests/places.js 重算。"""
import json
import os
import random
import re
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import config
import core
import craft
import models
import writer
from store import Store

# 考試用的假人，不是他選角庫裡的
CAST = [{"name": "F001", "sex": "F", "age": 30, "height": 166}, {"name": "F002", "sex": "F", "age": 27, "height": 160}, {"name": "F003", "sex": "F", "age": 23, "height": 158},
        {"name": "M001", "sex": "M", "age": 45, "height": 170}, {"name": "M002", "sex": "M", "age": 28, "height": 176}]
CARDS = os.path.join(HERE, "cards")      # 兩張參考卡，小模型看開源動畫寫的：Sintel 的打鬥、Caminandes 3 的預告（都是 Blender 基金會，CC BY）
# 題目：（在哪裡, 想法, 寫出來看什麼）。寫得怎樣，拿 plays.md 那幾份對
IDEAS = {
    "news": ("SET01", "主播播到一半，發現稿子拿反了，她硬撐著笑，助理衝進來要換稿子。", "稿子反了拍得到；助理真的衝進來；主播一直撐著沒講破"),
    "slap": ("SET31", "兩個女同事在辦公室吵架，一個打了另一個一巴掌，桌上的東西都被掃到地上。", "打之前有理由；那一下有起手、碰到、退開、停兩秒；打人的和被打的沒有弄反"),
    "push": ("SET31", "兩個女同事在辦公室搶一個紙箱，一直被推的那個突然反撲。", "反撲之前，看得到她至少被推兩次；反撲的是一直被推的那個"),
    "parcel": ("SET41", "超商店員在找包裹，前男友衝進來要拿回寄給她的東西，兩個人搶同一個箱子。", "前男友派的是男生；兩個人的手都在同一個箱子上"),
    "tea": ("SET31", "加班到很晚，她在茶水間泡麵，同事走進來說了一句話，她就不吃了。", "那句話講完她就不吃了；沒有人解釋為什麼"),
    "quiet": ("SET51", "整場沒有人講話。一個女生在咖啡店等人，等的人來了，她把東西推過去就走。", "一句台詞都沒有；推東西、走掉的都是等人的那個"),
    "pudding": ("SET31", "整場沒有人講話。辦公室冰箱只剩最後一個布丁，兩個同事都想拿，每次快拿到就出事。", "一句台詞都沒有；至少出事兩三次，一次比一次糟"),
    "fight": ("SET31", "兩個女同事在辦公室搶一個紙箱，一直被推的那個突然反撲。照「雪地打鬥」的感覺。", "切得比 push 那題快，兩台機器輪著切；反撲之前至少被推兩次；卡片上的句子沒有照抄進來"),
    "llama": ("SET31", "整場沒有人講話。辦公室冰箱只剩最後一個布丁，兩個同事都想拿，每次快拿到就出事。照「駱馬」的味道。", "一句台詞都沒有；前面慢、後面快；卡片上的動物和雪地沒有跑進來"),
    "long": ("SET51", "一段三分鐘的戲：兩個很久沒見的朋友在咖啡店碰面，一個是來借錢的，另一個以為她是來還東西的。", "大約演 150 到 200 秒；誰弄錯了要到後面才知道；中間沒有整段重複"),
}


class Live(writer.Writer):
    """真的問，順便全部記下來。"""
    rows = ()

    def ask(self, system, user, warm=0.3, wait=600, images=None, most=1600):
        t = time.time()
        got = super().ask(system, user, warm, 1800, images, most)
        self.rows = [*self.rows, {"sec": round(time.time() - t), "system": system, "user": user, "got": got}]
        print("第 %d 問，%d 秒" % (len(self.rows), self.rows[-1]["sec"]), flush=True)
        return got


class Again(writer.Writer):
    """不叫模型：照順序拿上次的回答。問的話只要有一個字不一樣，後面就不能算。"""
    rows, n = (), 0

    def ask(self, system, user, warm=0.3, wait=600, images=None, most=1600):
        if self.n >= len(self.rows):
            raise SystemExit("上次只問了 %d 次，現在的程式還要再問。要真的跑一次才知道：\n%s" % (len(self.rows), user[-700:]))
        row, self.n = self.rows[self.n], self.n + 1
        if (system, user) != (row["system"], row["user"]):
            raise SystemExit("第 %d 問跟上次問的不一樣了，後面的回答不能算，要真的跑一次。現在要問的：\n%s" % (self.n, user[-700:]))
        return row["got"]


def play(w, key, own="", seed=0):
    """（定稿, 大約演幾秒）。「玩法」和「秘密」的選單每次隨機抽幾個給它挑，seed 一樣就抽到一樣的。"""
    at, idea, _ = IDEAS[key]
    random.seed(seed)
    with open(os.path.join(HERE, "places.json"), encoding="utf-8") as f:
        see = json.load(f)[at]                          # 每一台機器拍得到哪些位置，平常是網頁算好送過來的
    spec = core.set_of(at)
    text = w.script(idea, CAST, place=writer.Place({"id": at, "name": spec["name"]}, spec, see["sees"], "", see["half"], see["tiny"], see["back"]), skill=craft.Skill(own))
    return text, craft.lasts("\n".join(x for x in text.splitlines() if not x.startswith("備註")))


def main(args):
    key, more = args[0] if args else "", args[1:]
    if key not in IDEAS:
        print("\n".join("%-8s %s" % (k, x) for k, (_, x, _) in IDEAS.items()))
        return
    cfg = config.load()
    if "--model" in more:
        cfg["models"]["writer"] = more[more.index("--model") + 1]
    box = cfg.path("logs", "tries", "%s_%s" % (key, re.sub(r"[^\w.]+", "-", models.writer(cfg))))
    os.makedirs(box, exist_ok=True)
    note = os.path.join(box, "asked.json")
    with tempfile.TemporaryDirectory(dir=box) as tmp:
        store = Store(tmp)
        w, seed = (Again if "--again" in more else Live)(cfg, store), int(time.time())
        try:
            if "--again" in more:
                if not os.path.isfile(note):
                    raise SystemExit("這一題還沒有真的跑過，沒有回答可以重走")
                with open(note, encoding="utf-8") as f:
                    had = json.load(f)
                w.rows, seed = had["rows"], had["seed"]
            text, sec = play(w, key, CARDS if "照「" in IDEAS[key][1] else cfg.path("data", "learned"), seed)
            with open(os.path.join(box, "play.txt"), "w", encoding="utf-8") as f:
                f.write(text + "\n")
            print("%s\n\n看什麼：%s\n大約演 %d 秒，%s。存在 %s" % (text, IDEAS[key][2], sec, "拿上次的回答重走" if "--again" in more else "問了 %d 次，共 %d 秒" % (len(w.rows), sum(r["sec"] for r in w.rows)), box))
        finally:
            if "--again" not in more:
                with open(note, "w", encoding="utf-8") as f:
                    json.dump({"seed": seed, "rows": list(w.rows)}, f, ensure_ascii=False, indent=1)
                w.stop()
            store.db.close()


if __name__ == "__main__":
    main(sys.argv[1:])

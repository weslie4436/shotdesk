# -*- coding: utf-8 -*-
"""耳朵：機器唸完，先自己聽一遍跟稿子對。漏字、多字、咬字糊掉的版本，不用他一段一段挑出來。

聽寫的是 SenseVoice（阿里開源），只用處理器。只比「音」：
  不比字        稿子是繁體，它寫出來是簡體，同音字也會寫錯
  不比聲調      它聽不準
  台灣腔不分的  ㄓㄗ、ㄔㄘ、ㄕㄙ、ㄣㄥ 當一樣
  破音字        任一個唸法對上就算對
  語助詞        嗯、啊、欸多一個少一個不算
它自己也會聽岔一個音，所以只拿來排先後，不會把哪一段丟掉。字都對，不代表演得自然，那個只有人聽得出來。

跟 qa.py 一樣另外開一個程式跑：這顆萬一當掉，主機不會跟著倒。
餵 {"models": 資料夾, "items": [{"wav": 路徑, "text": 稿子}], "split": {"text": 整句, "wavs": [一小段一小段]}}，結果印在最後一行。
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

FILES = ("model.int8.onnx", "tokens.txt")
FILL = set("啊呃欸诶誒嗯哦喔噢哎唉哈嘿呵嗨哼唔咦耶")
TAIWAN = {"垃": "le", "圾": "se", "和": "han", "液": "yi", "堤": "ti"}      # 字典沒收的台灣唸法


def plain(text):
    """要對的字：標點、英文、語助詞都不算。"""
    return [c for c in re.findall("[\u3400-\u9fff]", text or "") if c not in FILL]


def flat(p):
    """台灣腔不分的寫成同一個。"""
    return re.sub(r"(?<=[ie])ng$", "n", re.sub(r"^([zcs])h", r"\1", p.lower()))


def sounds(text):
    """每個字可能的唸法。"""
    from pypinyin import Style, pinyin
    return [{flat(p) for p in pinyin(c, style=Style.NORMAL, heteronym=True)[0]} | ({TAIWAN[c]} if c in TAIWAN else set()) for c in plain(text)]


def match(a, b):
    """兩串音對齊，差最少的那種排法。回傳 [(a 的第幾個, b 的第幾個, 一不一樣)]，少的那邊是 None。"""
    d = [[i + j if not i or not j else 0 for j in range(len(b) + 1)] for i in range(len(a) + 1)]
    off = [[0 if x & y else 1 for y in b] for x in a]
    for i in range(len(a)):
        for j in range(len(b)):
            d[i + 1][j + 1] = min(d[i][j] + off[i][j], d[i][j + 1] + 1, d[i + 1][j] + 1)
    i, j, out = len(a), len(b), []
    while i or j:
        if i and j and d[i][j] == d[i - 1][j - 1] + off[i - 1][j - 1]:
            i, j = i - 1, j - 1
            out.append((i, j, not off[i][j]))
        elif i and d[i][j] == d[i - 1][j] + 1:
            i -= 1
            out.append((i, None, False))
        else:
            j -= 1
            out.append((None, j, False))
    return out[::-1]


def compare(text, heard):
    """稿子跟聽到的對一遍。miss：第幾個字沒聽到或聽成別的；more：第幾個字後面多唸了東西（-1 是一開頭）。"""
    miss, more, last = [], [], -1
    for i, j, same in match(sounds(text), sounds(heard)):
        last = last if i is None else i
        if j is None or i is not None and not same:
            miss.append(i)
        elif i is None:
            more.append(last)
    return {"miss": miss, "more": more, "heard": heard}


def share(text, heard):
    """整句的字，照每一小段聽到什麼分下去。heard 是每一小段聽到的話。"""
    a, b = sounds(text), [(k, s) for k, h in enumerate(heard) for s in sounds(h)]
    out, now = ["" for _ in heard], 0
    for i, j, _ in match(a, [s for _, s in b]):
        now = now if j is None else b[j][0]
        if i is not None:
            out[now] += plain(text)[i]
    return out


def main():
    import media
    import sherpa_onnx
    job = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    ear = sherpa_onnx.OfflineRecognizer.from_sense_voice(*[os.path.join(job["models"], f) for f in FILES], num_threads=2, use_itn=False, language="zh")

    def hear(path):
        s = ear.create_stream()
        s.accept_waveform(16000, media.load(path, 16000)[:, 0])
        ear.decode_stream(s)
        return s.result.text
    out = {"rows": [compare(it["text"], hear(it["wav"])) for it in job["items"]]}
    if job.get("split"):
        out["share"] = share(job["split"]["text"], [hear(p) for p in job["split"]["wavs"]])
    print("\n" + json.dumps(out))


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""耳朵：機器唸完，先自己聽一遍跟稿子對。漏字、多字、咬字糊掉的版本，不用他一段一段挑出來。

聽寫的是 SenseVoice（阿里開源），只用處理器。只比「音」：
  不比字        稿子是繁體，它寫出來是簡體，同音字也會寫錯
  聲調另外記    它聽不太準，不算錯。可是音一樣、字變成別的聲調（「民眾」聽成「名鐘」），多半真的唸歪了，記在 tone，拿來決定要不要再唸一次
  台灣腔不分的  ㄓㄗ、ㄔㄘ、ㄕㄙ、ㄣㄥ 當一樣
  破音字        任一個唸法對上就算對
  語助詞        嗯、啊、欸多一個少一個不算。啦、了當一樣：「啦」它有一半寫成「了」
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
TAIWAN = {"垃": "le", "圾": "se", "和": "han", "液": "yi", "堤": "ti", "姊": "jie", "攜": "xi", "剎": "cha", "艘": "sao", "酵": "xiao", "蝸": "gua", "說": "shui"}      # 字典沒收的台灣唸法


# 一個字兩種唸法，表演聲音常常挑錯的：前後文對得上，就換成只有一種唸法的同音字（他聽出來的：「還給我」唸成「孩給我」）
READ = [(re.compile(a), b) for a, b in (
    ("還(?=給|錢|書|債|清|款|車|人情|東西|不還|來(?:$|[。！？啊啦喔吧])|[你妳我他她它]們?(?!們|是|在|有|沒|要|會|能|可以|好|真|不|說|敢|以為|想|知道|覺得|[這那怎]麼|就|行我素))"
     "|(?<=.)還(?=$|[。！？]|[了啊啦喔嗎吧](?:$|[。，！？…]))|(?<=[要不沒會該再候])還(?=，)|(?<=[歸償退奉討交返生])還(?!是)|(?<=先)還(?=再)", "環"),)]


def spell(text):
    """只給機器唸、給耳朵對的寫法，一個字換一個字。稿子和畫面上的字都不動。"""
    for a, b in READ:
        text = a.sub(b, text or "")
    return text


def plain(text):
    """要對的字：標點、英文、語助詞都不算。"""
    return [c for c in re.findall("[\u3400-\u9fff]", text or "") if c not in FILL]


def flat(p):
    """台灣腔不分的寫成同一個。"""
    return re.sub(r"(?<=[ie])ng$", "n", re.sub(r"^([zcs])h", r"\1", p.lower()))


def sounds(text):
    """每個字可能的唸法。"""
    from pypinyin import Style, pinyin
    return [{flat(p) for p in pinyin(c, style=Style.NORMAL, heteronym=True)[0]} | ({flat(TAIWAN[c])} if c in TAIWAN else set()) | ({"la", "le"} if c in "啦了" else set()) for c in plain(text)]


def tones(c):
    """每個字可能的唸法，連聲調。"""
    from pypinyin import Style, pinyin
    return {flat(p.rstrip("12345")) + (p[-1] if p[-1] in "12345" else "5") for p in pinyin(c, style=Style.TONE3, heteronym=True)[0]}


def slip(a, b, then):
    """音一樣，聲調是不是不同。then 是聽到的下一個字：兩個三聲連著，前面那個本來就唸成二聲（好雨、豪雨聽起來一樣）。輕聲不管。"""
    x, y = tones(a), tones(b)
    if a in TAIWAN or x & y or any(t[-1] == "5" for t in x | y):
        return False
    third = bool(then) and any(t[-1] == "3" for t in tones(then))
    return not (third and any({p[-1], q[-1]} == {"2", "3"} for p in x for q in y))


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
    """稿子跟聽到的對一遍。miss：第幾個字沒聽到或聽成別的；more：第幾個字後面多唸了東西（-1 是一開頭）；tone：音對，聲調像別的字。"""
    text = spell(text)                                      # 「還給我」要聽到「環」，聽到「孩」就是唸錯
    miss, more, tone, last, a, b = [], [], [], -1, plain(text), plain(heard)
    for i, j, same in match(sounds(text), sounds(heard)):
        last = last if i is None else i
        if j is None or i is not None and not same:
            miss.append(i)
        elif i is None:
            more.append(last)
        elif slip(a[i], b[j], (b[j + 1:] or [""])[0]):
            tone.append(i)
    return {"miss": miss, "more": more, "tone": tone, "heard": heard}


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

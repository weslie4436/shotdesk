# -*- coding: utf-8 -*-
"""你自己演的那段，換成角色的聲音之後，字要對。

引擎換一次，常常多唸或糊掉一兩個字，每次壞的地方不一樣。但是每次換出來，長度和停頓都跟你演的一樣。
所以在停頓的地方切開，換幾次，一小段一小段挑字最準的，照原本的時間拼回去。接縫都在沒聲音的地方。
"""
import numpy as np

import ear

SR = 24000
STEP = SR // 100


def level(x):
    """每 0.01 秒多大聲（dB）。"""
    m = len(x) // STEP
    return 20 * np.log10(np.maximum(np.sqrt((x[:m * STEP].reshape(m, STEP) ** 2).mean(1)), 1e-6))


def seams(x, least=0.2, short=0.9):
    """在哪裡切：0.2 秒以上的停頓，切在中間。單位是 0.01 秒。太短的那段跟後面黏在一起，不然耳朵聽不準。"""
    e = level(x)
    loud, floor = np.percentile(e, 95), np.percentile(e, 5)
    quiet = e < min(loud - 18, max(loud - 32, floor + 6))      # 手機錄的有底噪，照它自己最安靜的地方算
    d = np.flatnonzero(np.diff(np.r_[0, quiet.astype(int), 0]))
    mid = [(a + b) // 2 for a, b in zip(d[::2], d[1::2]) if (b - a) * 0.01 >= least and a > 0 and b < len(e)]
    out = [0]
    for m in mid:
        if (m - out[-1]) * 0.01 >= short and (len(e) - m) * 0.01 >= 0.3:
            out.append(m)
    return out + [len(e)]


def cut(y, at):
    """照 at 把 y 切開。換過的停頓可能差一點點，前後 0.1 秒內找最安靜的那一格下刀。"""
    e = np.convolve(np.pad(level(y), 1, mode="edge"), np.ones(3) / 3, "valid")
    ks = [0]
    for m in at[1:-1]:
        a, b = max(ks[-1] + 1, min(m - 10, len(e) - 2)), max(ks[-1] + 2, min(m + 11, len(e) - 1))
        ks.append(a + int(np.argmin(e[a:b])))
    ks = [k * STEP for k in ks] + [len(y)]
    return [y[a:b] for a, b in zip(ks, ks[1:])]


def join(parts):
    """接起來。每段頭尾 0.008 秒淡進淡出，不會有喀的一聲。"""
    n, out = SR // 125, []
    for i, p in enumerate(parts):
        p, k = p.copy(), min(n, len(p) // 2)
        if i and k:
            p[:k] *= np.linspace(0, 1, k)
        if i < len(parts) - 1 and k:
            p[-k:] *= np.linspace(1, 0, k)
        out.append(p)
    return np.concatenate(out)


def wrong(row):
    return len(row["miss"]) + len(row["more"])


def names(text, row):
    """不對的是哪幾個字，照順序、不重複。多唸的算在它前面那個字。"""
    chars = ear.plain(text)
    return list(dict.fromkeys(chars[max(0, i)] for i in sorted(row["miss"] + row["more"]))) if chars else []


def slips(text, row):
    """音對、聲調像別的字：「民眾」唸成「名鐘」。只拿來決定要不要再唸一次，不跟他報錯，因為耳朵聽聲調沒那麼準。"""
    chars = ear.plain(text)
    return list(dict.fromkeys(chars[i] for i in row.get("tone") or []))


def best(x, text, make, listen, tries=6):
    """x 是你演的那段，make(k) 是換第 k 次，listen 是耳朵。字都對就停，最多換 tries 次。

    回傳 (聲音, 還是不對的字)。耳朵沒裝就只換一次，不對的字回 None。"""
    at = seams(x)
    whole, bits, bad, top, own = [], [], [], None, None

    def keep(y, row):
        nonlocal top
        if top is None or wrong(row) < wrong(top[1]):
            top = (y, row)
        return not wrong(row)
    for k in range(tries):
        y = make(k)
        if y is None or not len(y):
            continue
        got = listen([(y, text)], (text, cut(x, at)) if own is None and len(at) > 2 else None)
        if got is None:
            return (y, None) if top is None else (top[0], names(text, top[1]))
        own = own or got.get("share")
        if keep(y, got["rows"][0]):
            break
        if not own or abs(len(y) - len(x)) > len(x) * 0.08:              # 整段沒有停頓；或這次換出來長短不對，切了會對不上
            continue
        whole.append(y)
        bits.append(cut(y, at))
        got = listen(list(zip(bits[-1], own)))
        bad.append([wrong(r) for r in got["rows"]] if got else [9] * len(own))
        done = False
        for _ in range(3 if len(whole) > 1 else 0):                      # 拼起來再整句聽一次。還有錯，就把那一段換成別次的
            base = min(range(len(whole)), key=lambda i: sum(bad[i]))
            use = [min(range(len(whole)), key=lambda i: (bad[i][p], i != base)) for p in range(len(own))]
            if len(set(use)) == 1:
                break
            y = join([bits[i][p] for p, i in enumerate(use)])
            got = listen([(y, text)])
            if not got or keep(y, got["rows"][0]):
                done = True
                break
            ends = np.cumsum([len(s) for s in own])
            for c in {int(np.searchsorted(ends, max(0, i), side="right")) for i in got["rows"][0]["miss"] + got["rows"][0]["more"]}:
                bad[use[min(c, len(own) - 1)]][min(c, len(own) - 1)] += 1
        if done:
            break
    return (None, None) if top is None else (top[0], names(text, top[1]))

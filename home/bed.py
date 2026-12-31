# -*- coding: utf-8 -*-
"""底聲：一個地方平常就有的聲音（冷氣、風扇、雨）。接整支片的時候鋪在最底下，不然台詞一停就完全沒聲音，聽起來很假。
每一種是照真的錄音量出來的曲線（rules.js 的 beds：從 50 Hz 起，每三分之一個八度多大聲），用亂數做。要多長就做多長，不會聽到同一段重複。
網頁試聽看同一張表（app/sound.js 的 S.wave）。他自己錄的也可以，太短就頭尾疊起來一直接下去。"""
import numpy as np

import core
from media import SR

KIND = {b["key"]: b for b in core.R["beds"]}
LOW, STEP = 50, 3                            # 曲線第一點是 50 Hz，一個八度三點
BLOCK, SEAM = 60 * SR, SR                    # 一次做一分鐘，兩塊之間疊一秒


def ear(f):
    """耳朵對每個頻率多敏感（A 加權）。大小聲照這個對，不然低沉的量起來很大聲，聽起來卻沒有。"""
    q = np.maximum(f, 1.0) ** 2
    return 12194 ** 2 * q * q / ((q + 20.6 ** 2) * np.sqrt((q + 107.7 ** 2) * (q + 737.9 ** 2)) * (q + 12194 ** 2)) * 1.2589


def heard(x):
    """聽起來多大聲（dB）。取每半秒的中位數，偶爾碰一下的聲音不算進去。"""
    y = np.stack([np.fft.irfft(np.fft.rfft(c) * ear(np.fft.rfftfreq(len(c), 1 / SR)), len(c)) for c in x.T], 1)
    n = min(SR // 2, len(y))
    r = (y[:len(y) // n * n].reshape(-1, n * y.shape[1]) ** 2).mean(1) if n else np.zeros(1)
    return 10 * np.log10(np.median(r) + 1e-20)


def noise(b, n, rng):
    """沒有接縫的一塊，兩個聲道，聽起來剛好 0 dB。左右不完全一樣，才不會像悶在正中間。"""
    f = np.fft.rfftfreq(n, 1 / SR)
    amp = 10 ** (np.interp(STEP * np.log2(np.maximum(f, 1) / LOW), range(len(b["curve"])), b["curve"]) / 20) * np.minimum(1, f / LOW) ** 2
    amp *= n / 2 / np.sqrt(((amp * ear(f)) ** 2).sum())
    one, two = (np.fft.irfft(amp * (rng.standard_normal(len(f)) + 1j * rng.standard_normal(len(f))), n) for _ in "ab")
    return np.stack([one * 0.82 + two * 0.57, one * 0.82 - two * 0.57], 1)


def seams(piece, n, seam):
    """一塊一塊接成 n 格長，接的地方疊起來，一個淡出一個淡入（用平方的比例，中間才不會變小聲）。piece(k) 給第 k 塊。"""
    out, at, k = np.zeros((n, 2)), 0, 0
    while at < n:
        y = piece(k).copy()
        s = min(seam, len(y) // 3)
        up = np.sin(np.linspace(0, np.pi / 2, s))[:, None]
        if k:
            y[:s] *= up
        y[len(y) - s:] *= up[::-1]
        m = min(len(y), n - at)
        out[at:at + m] += y[:m]
        at, k = at + len(y) - s, k + 1
    return out


def make(key, n, db, own=None, seed=7):
    """n 格長的底聲，立體聲。key 是 rules.js 的哪一種；own 是他自己錄的（格數, 2），給了就用它。"""
    if own is not None:
        cut = min(len(own) // 10, SR // 4)            # 頭尾是按錄音鍵的聲音
        own = own[cut:len(own) - cut]
        x = own[:n] if len(own) >= n else seams(lambda k: own, n, 2 * SR)
        return (x * 10 ** ((db - heard(own)) / 20)).astype(np.float32)
    b, rng = KIND[key], np.random.default_rng(seed)
    size = min(BLOCK + SEAM, n + SR)
    x = seams(lambda k: noise(b, size, rng), n, SEAM)
    t = np.arange(n) / SR
    for hz, lv in b["hum"]:                           # 馬達的嗡嗡聲在 60 的倍數（台灣的電是 60 Hz）；電風扇多一個扇葉轉的聲音（220、440）
        for c in (0, 1):
            x[:, c] += 10 ** (lv / 20) * 2 ** 0.5 * np.cos(2 * np.pi * (hz * t + rng.random()))
    wide, sec = b["sway"]                             # 真的機器會忽大忽小一點點，車聲會一陣一陣
    w = np.hanning(int(sec * 16) + 3)
    e = np.convolve(rng.standard_normal(n * 8 // SR + len(w) + 2), w / np.sqrt((w ** 2).sum()), "valid")
    e = np.interp(t * 8, range(len(e)), e)
    x *= 10 ** ((db + wide * (e - e.mean())) / 20)[:, None]
    return x.astype(np.float32)

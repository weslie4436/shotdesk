# -*- coding: utf-8 -*-
"""嘴有沒有跟上聲音。用大家公認量對嘴的小模型 SyncNet（牛津大學，MIT），只用處理器。

它看連續 5 格的嘴、聽同一小段聲音，算兩者差多遠；聲音前後挪動，差最少的位置就是嘴慢了幾格。
分數（conf）是「對準時」比「沒對準時」好多少：真人講話通常 3 以上，1 以下等於沒關係。
"""
import math

import numpy as np

SR = 16000


def mfcc(x):
    """聲音 → 每 0.01 秒 13 個數字。算法跟訓練時用的 python_speech_features 預設值一樣。"""
    from scipy.fft import dct
    x = np.append(x[0], x[1:] - 0.97 * x[:-1])
    n = 1 + max(0, math.ceil((len(x) - 400) / 160))
    x = np.pad(x, (0, max(0, (n - 1) * 160 + 400 - len(x))))
    p = np.abs(np.fft.rfft(x[np.arange(400) + 160 * np.arange(n)[:, None]], 512)) ** 2 / 512
    mel = np.linspace(0, 2595 * math.log10(1 + SR / 2 / 700), 28)
    b = np.floor(513 * 700 * (10 ** (mel / 2595) - 1) / SR).astype(int)
    bank = np.zeros((26, 257))
    for j in range(26):
        for i in range(b[j], b[j + 1]):
            bank[j, i] = (i - b[j]) / (b[j + 1] - b[j])
        for i in range(b[j + 1], b[j + 2]):
            bank[j, i] = (b[j + 2] - i) / (b[j + 2] - b[j + 1])
    tiny = np.finfo(float).eps
    f = dct(np.log(np.maximum(p @ bank.T, tiny)), type=2, axis=1, norm="ortho")[:, :13] * (1 + 11 * np.sin(np.pi * np.arange(13) / 22))
    f[:, 0] = np.log(np.maximum(p.sum(1), tiny))
    return f.T.astype(np.float32)


def net(path):
    import torch
    from torch import nn

    def block(kind, norm, *a, **k):
        return [kind(*a, **k), norm(a[1]), nn.ReLU()]

    def tail():
        return nn.Sequential(nn.Linear(512, 512), nn.BatchNorm1d(512), nn.ReLU(), nn.Linear(512, 1024))
    c2, c3 = lambda *a, **k: block(nn.Conv2d, nn.BatchNorm2d, *a, **k), lambda *a, **k: block(nn.Conv3d, nn.BatchNorm3d, *a, **k)
    m = nn.Module()
    m.netcnnaud = nn.Sequential(*c2(1, 64, 3, padding=1), nn.MaxPool2d(1, 1), *c2(64, 192, 3, padding=1), nn.MaxPool2d(3, (1, 2)), *c2(192, 384, 3, padding=1), *c2(384, 256, 3, padding=1), *c2(256, 256, 3, padding=1),
                                nn.MaxPool2d(3, 2), *c2(256, 512, (5, 4)))
    m.netcnnlip = nn.Sequential(*c3(3, 96, (5, 7, 7), stride=(1, 2, 2)), nn.MaxPool3d((1, 3, 3), (1, 2, 2)), *c3(96, 256, (1, 5, 5), stride=(1, 2, 2), padding=(0, 1, 1)), nn.MaxPool3d((1, 3, 3), (1, 2, 2), (0, 1, 1)),
                                *c3(256, 256, (1, 3, 3), padding=(0, 1, 1)), *c3(256, 256, (1, 3, 3), padding=(0, 1, 1)), *c3(256, 256, (1, 3, 3), padding=(0, 1, 1)), nn.MaxPool3d((1, 3, 3), (1, 2, 2)), *c3(256, 512, (1, 6, 6)))
    m.netfcaud, m.netfclip = tail(), tail()
    m.load_state_dict(torch.load(path, map_location="cpu", weights_only=True))
    return m.eval()


def crops(cv, frames, track):
    """臉的下半部，224×224。位置先抹平，不要跟著偵測一格一格抖。"""
    from scipy.signal import medfilt
    ks, n = sorted(track), len(frames)
    side = lambda f: max(f[2], f[3]) / 2
    raw = np.array([(track[k][0] + track[k][2] / 2, track[k][1] + track[k][3] / 2, side(track[k])) for k in ks])
    x, y, s = (medfilt(np.interp(range(n), ks, raw[:, c]), 13 if n > 13 else 1) for c in range(3))
    x[:6], y[:6], s[:6], x[-6:], y[-6:], s[-6:] = x[6], y[6], s[6], x[-7], y[-7], s[-7]      # 中值濾波在頭尾會補 0
    out = []
    for k in range(n):
        half = 1.4 * s[k]
        # 中心往下 0.4 個臉半徑，左右上下各 1.4 倍
        m = np.float32([[112 / half, 0, 112 - x[k] * 112 / half], [0, 112 / half, 112 - (y[k] + 0.4 * s[k]) * 112 / half]])
        out.append(cv.warpAffine(frames[k], m, (224, 224), flags=cv.INTER_AREA if half > 112 else cv.INTER_LINEAR, borderValue=(110, 110, 110)))
    return np.stack(out)


def measure(path, faces, sound, fps, reach=15):
    """faces：224×224 的臉，一格一張。sound：同一段聲音，16000 Hz，-1～1。
    回傳 {"lag": 嘴比聲音慢幾格, "conf": 分數, "dist": 差多遠}。"""
    import torch
    from scipy.signal import resample
    # 模型是用每秒 25 格學的。不補格，改把聲音一起加快一點點，嘴型一格都不動
    x = resample(sound, round(len(sound) * fps / 25)) * 32767
    f = torch.from_numpy(mfcc(x))
    v = torch.from_numpy(np.ascontiguousarray(faces.transpose(3, 0, 1, 2))).float()
    m, n = net(path), min(len(faces), f.shape[1] // 4) - 5
    if n < 12:
        return None
    a, b = [], []
    with torch.inference_mode():
        for i in range(0, n, 12):
            ks = range(i, min(n, i + 12))
            a.append(m.netfclip(m.netcnnlip(torch.stack([v[:, k:k + 5] for k in ks])).flatten(1)))
            b.append(m.netfcaud(m.netcnnaud(torch.stack([f[None, :, k * 4:k * 4 + 20] for k in ks])).flatten(1)))
        a, b = torch.cat(a), torch.cat(b)
        far = []
        for lag in range(-reach, reach + 1):                    # lag > 0：嘴在第 k 格，配的是第 k-lag 格的聲音
            i, j = max(0, lag), min(n, n + lag)
            far.append(float(torch.linalg.vector_norm(a[i:j] - b[i - lag:j - lag] + 1e-6, dim=1).mean()) if j - i > 8 else 99.0)
    far = np.array(far)
    k = int(far.argmin())
    return {"lag": k - reach, "conf": round(float(np.median(far[far < 90]) - far[k]), 2), "dist": round(float(far[k]), 2)}

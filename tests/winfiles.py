# -*- coding: utf-8 -*-
"""Windows 腳本的檔案格式。python tests/winfiles.py fix 會改好，不加 fix 只檢查。

PowerShell 5.1 讀沒有開頭記號的檔案會把中文當亂碼；.cmd 的內容只能用英文，換行也要是 Windows 的。
"""
import glob
import os
import sys

HERE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "setup")
BOM = b"\xef\xbb\xbf"


def wanted(path):
    with open(path, "rb") as f:
        raw = f.read()
    body = raw[3:] if raw.startswith(BOM) else raw
    body = body.replace(b"\r\n", b"\n").rstrip(b"\n") + b"\n"
    return raw, (BOM if path.endswith(".ps1") else b"") + body.replace(b"\n", b"\r\n")


def problems(fix=False):
    out = []
    for path in sorted(glob.glob(os.path.join(HERE, "*.ps1")) + glob.glob(os.path.join(HERE, "*.cmd"))):
        raw, want = wanted(path)
        if path.endswith(".cmd") and any(b > 127 for b in raw):
            out.append("%s 的內容有英文以外的字" % os.path.basename(path))
        if raw != want:
            if fix:
                with open(path, "wb") as f:
                    f.write(want)
            else:
                out.append("%s 的編碼或換行不對" % os.path.basename(path))
    return out


if __name__ == "__main__":
    bad = problems("fix" in sys.argv[1:])
    print("\n".join(bad) or "格式都對")
    sys.exit(1 if bad else 0)

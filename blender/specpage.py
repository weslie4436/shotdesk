"""把場景規格頁（docs/sets.html）做成可以單獨打開的一份，放上他的私人網頁給他看：路徑改掉，連回專案的連結拿掉。

    python specpage.py --out 頁

改過 specs/sets.js、app/sets.js 或 docs/sets.html 就重做一次。不用 Blender。
"""
import argparse
import os
import re
import shutil
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
CODE = ("app/previz.js", "specs/sets.js", "app/sets.js")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--out", required=True)
    a = a.parse_args()
    with open(os.path.join(ROOT, "docs", "sets.html"), encoding="utf-8") as f:
        t = f.read()
    for was, now in [('做法在<a href="skeleton.html#set">專案骨架</a>', "做法寫在說明頁的「專案骨架」")] + [('src="../%s"' % f, 'src="%s"' % f) for f in CODE]:
        if t.count(was) != 1:
            sys.exit("docs/sets.html 改過了，找不到要換掉的這一段，這支也要跟著改：%s" % was)
        t = t.replace(was, now)
    t = re.sub(r"<script>/\* 從主畫面的圖示打開的沒有上一頁.*?</script>\n?", "", t, flags=re.S)
    left = re.findall(r'(?:href|src)="(?!https?:|#|doc\.css|%s)([^"]+)"' % "|".join(CODE), t)
    if left:
        sys.exit("還有連回專案的連結，單獨打開會是壞的：%s" % "、".join(left))
    for f in CODE:
        os.makedirs(os.path.join(a.out, os.path.dirname(f)), exist_ok=True)
        shutil.copyfile(os.path.join(ROOT, f), os.path.join(a.out, f))
    shutil.copyfile(os.path.join(ROOT, "docs", "doc.css"), os.path.join(a.out, "doc.css"))
    with open(os.path.join(a.out, "index.html"), "w", encoding="utf-8") as f:
        f.write(t)
    print("好了，放在 %s" % a.out)


if __name__ == "__main__":
    main()

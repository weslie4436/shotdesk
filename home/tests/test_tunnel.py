# -*- coding: utf-8 -*-
"""對外通道：新網址要推上 GitHub 的 config.js，而且只多那一筆，這台資料夾裡的東西一樣都不能動。用一個假的 GitHub（本機的空倉庫）和假的 cloudflared 跑。"""
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import proc  # noqa: E402
import tunnel  # noqa: E402


def read(*path):
    with open(os.path.join(*path), encoding="utf-8") as f:
        return f.read()


A, B = "https://one-two.trycloudflare.com", "https://three-four.trycloudflare.com"


@unittest.skipUnless(shutil.which("git"), "這台電腦還沒裝 Git")
class PublishTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.hub, self.pc, self.other = (os.path.join(self.tmp.name, n) for n in ("hub.git", "pc", "other"))
        # 不要吃到這台電腦自己的 git 設定；也順便驗沒設定過名字的情況
        self.was = {k: os.environ.get(k) for k in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL", "EMAIL")}
        for k in self.was:
            os.environ.pop(k, None)
        os.environ["GIT_CONFIG_GLOBAL"] = os.environ["GIT_CONFIG_SYSTEM"] = os.devnull
        self.run_git(None, "init", "-q", "--bare", self.hub)
        self.run_git(self.hub, "symbolic-ref", "HEAD", "refs/heads/main")          # 舊版 Git 沒有 init -b
        self.run_git(None, "clone", "-q", self.hub, self.other)
        self.write(self.other, "config.js", tunnel.CONFIG % "")
        self.write(self.other, "app.js", "1")
        self.save(self.other, "開頭")
        self.run_git(None, "clone", "-q", "-b", "main", self.hub, self.pc)

    def tearDown(self):
        for k, v in self.was.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v
        self.tmp.cleanup()

    def run_git(self, cwd, *a):
        p = subprocess.run(["git"] + list(a), cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertEqual(p.returncode, 0, p.stdout.decode("utf-8", "replace"))
        return p.stdout.decode("utf-8").strip()

    def write(self, where, name, text):
        with open(os.path.join(where, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)

    def save(self, where, say):
        self.run_git(where, "add", "-A")
        self.run_git(where, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", say)
        self.run_git(where, "push", "-q", "origin", "HEAD:main")

    def online(self, name="config.js"):
        return self.run_git(self.hub, "show", "main:" + name)

    def mess(self, branch=""):
        """把這台弄成工作到一半的樣子：存了還沒推的、放進暫存區的、改到一半的、收進 stash 的、還沒加進來的，各一個。"""
        if branch:
            self.run_git(self.pc, "checkout", "-q", "-b", branch)
        me = ["-c", "user.name=t", "-c", "user.email=t@t"]
        self.write(self.pc, "app.js", "收起來的")
        self.run_git(self.pc, *me, "stash", "push", "-q")
        self.write(self.pc, "mine.js", "還沒推")
        self.run_git(self.pc, "add", "mine.js")
        self.run_git(self.pc, *me, "commit", "-q", "-m", "還沒推的")
        self.write(self.pc, "staged.js", "放好了")
        self.run_git(self.pc, "add", "staged.js")
        self.write(self.pc, "app.js", "改到一半")
        self.write(self.pc, "key.txt", "secret")

    def look(self):
        """這台現在的樣子：每個檔、暫存區、每個分支、stash。推完要一模一樣。"""
        files = {n: read(self.pc, n) for n in sorted(os.listdir(self.pc)) if n != ".git"}
        with open(os.path.join(self.pc, ".git", "index"), "rb") as f:
            index = f.read()
        return files, index, self.run_git(self.pc, "for-each-ref", "refs/heads", "refs/stash"), self.run_git(self.pc, "symbolic-ref", "HEAD"), self.run_git(self.pc, "status", "--porcelain")

    def added(self, since):
        """GitHub 上從 since 之後多了什麼：[(說明, 動到的檔)]。"""
        rows = self.run_git(self.hub, "log", "--reverse", "--format=%x01%s", "--name-only", since + "..main").split("\x01")[1:]
        return [(r.split("\n")[0], [x for x in r.split("\n")[1:] if x]) for r in rows]

    def test_only_the_address_goes_up(self):
        """只能多「換網址」那一筆。其他存了還沒推的不能跟著上去，這台的東西也一樣都不能動。"""
        self.mess()
        was, tip = self.look(), self.run_git(self.hub, "rev-parse", "main")
        self.assertEqual(tunnel.publish(self.pc, A), (True, "通道開好了，新網址也推上去了"))
        self.assertEqual(self.added(tip), [("更新主機網址", ["config.js"])])
        self.assertEqual(self.run_git(self.hub, "rev-parse", "main~1"), tip)
        self.assertIn('window.VAULT_ORIGIN = "%s";' % A, self.online())
        self.assertEqual(self.run_git(self.hub, "ls-tree", "--name-only", "main").split(), ["app.js", "config.js"])
        self.assertEqual(self.look(), was)
        self.assertNotIn("t@t", self.run_git(self.hub, "log", "-1", "--format=%ae %ce", "main"), "自動推的那筆不要寫你的信箱")
        self.assertEqual(tunnel.publish(self.pc, A), (True, "通道開好了，GitHub 上的網址也是新的"))
        self.assertEqual(len(self.added(tip)), 1, "網址沒變就不要多一筆紀錄")
        self.assertTrue(tunnel.publish(self.pc, B)[0])
        self.assertEqual(([x[1] for x in self.added(tip)], self.look()), ([["config.js"]] * 2, was))

    def test_working_on_another_branch(self):
        """你切到別的分支在試東西，網址還是要推到網頁在看的那個分支，試的東西不能跟著上去。"""
        self.mess("idea")
        was, tip = self.look(), self.run_git(self.hub, "rev-parse", "main")
        self.assertTrue(tunnel.publish(self.pc, A)[0])
        self.assertEqual((self.added(tip), self.look()), ([("更新主機網址", ["config.js"])], was))
        self.assertEqual(self.run_git(self.hub, "for-each-ref", "--format=%(refname)"), "refs/heads/main")

    def test_someone_pushed_first(self):
        """雲端這邊先推了新版網頁，家裡的網址要接在後面。就算剛好在同一秒推，也是再看一次、接在後面，不能蓋掉。"""
        self.write(self.other, "app.js", "2")
        self.save(self.other, "新版")
        self.mess()
        was = self.look()
        self.assertTrue(tunnel.publish(self.pc, B)[0])
        self.assertEqual((B in self.online(), self.online("app.js")), (True, "2"))
        real, n = tunnel.there, []

        def late(root):
            got = real(root)
            if not n:
                self.run_git(self.other, "pull", "-q", "--rebase", "origin", "main")
                self.write(self.other, "app.js", "3")
                self.save(self.other, "剛好搶先")
            n.append(1)
            return got
        with mock.patch.object(tunnel, "there", late):
            self.assertTrue(tunnel.publish(self.pc, A)[0])
        self.assertEqual((len(n), A in self.online(), self.online("app.js"), self.look()), (2, True, "3", was))

    def test_address_typed_by_hand(self):
        """你自己填了別的網址（例如買了網域），不能被自動蓋掉。"""
        self.write(self.other, "config.js", tunnel.CONFIG % "https://typed-by-hand.example.com")
        self.save(self.other, "手動改")
        ok, say = tunnel.publish(self.pc, A)
        self.assertEqual((ok, "你自己的網址" in say), (False, True))
        self.assertIn("typed-by-hand", self.online())

    def test_the_rest_of_the_file_stays(self):
        """config.js 裡你加的字、Windows 的換行都留著，只換網址。"""
        text = "// 我的備註\r\n" + (tunnel.CONFIG % B).replace("\n", "\r\n") + "window.X = 1;\r\n"
        self.write(self.other, "config.js", text)
        self.save(self.other, "加備註")
        self.assertTrue(tunnel.publish(self.pc, A)[0])
        self.run_git(self.other, "pull", "-q", "origin", "main")
        with open(os.path.join(self.other, "config.js"), "rb") as f:
            self.assertEqual(f.read().decode("utf-8"), text.replace(B, A))
        self.write(self.other, "config.js", "window.OTHER = 1;\n")
        self.save(self.other, "拿掉那一行")
        self.assertIn("要人看一下", tunnel.publish(self.pc, B)[1])

    def test_cannot_reach_github(self):
        self.mess()
        was = self.look()
        self.run_git(self.pc, "remote", "set-url", "origin", os.path.join(self.tmp.name, "gone.git"))
        with mock.patch.object(tunnel.time, "sleep"):
            ok, say = tunnel.publish(self.pc, A)
        self.assertEqual((ok, "推不上去" in say, self.look()), (False, True, was))

    def test_not_a_repo_yet(self):
        d = os.path.join(self.tmp.name, "plain")
        os.makedirs(d)
        ok, say = tunnel.publish(d, A)
        self.assertEqual((ok, "還沒接上 GitHub" in say, os.listdir(d)), (True, True, []))
        self.assertEqual(tunnel.where(d, A), A + "/")                          # 還沒有網頁，手機先開通道的網址

    def test_which_page_the_phone_opens(self):
        """網頁真的開著才給 GitHub 的網址，不然給通道的。"""
        asked, answer = [], [200]

        class Page:
            def __init__(self, url):
                asked.append(url)
                if answer[0] != 200:
                    raise OSError("404")
                self.status = 200

            def __enter__(self):
                return self

            def __exit__(self, *a):
                pass
        with mock.patch.object(tunnel.urllib.request, "urlopen", lambda url, **k: Page(url)):
            for remote, want in (("https://github.com/Someone/shotdesk.git", "https://someone.github.io/shotdesk/"), ("git@github.com:Someone/shotdesk.git", "https://someone.github.io/shotdesk/"),
                                 ("https://github.com/Someone/someone.github.io", "https://someone.github.io/"), ("https://example.com/a/b.git", A + "/")):
                self.run_git(self.pc, "remote", "set-url", "origin", remote)
                self.assertEqual(tunnel.where(self.pc, A), want)
            answer[0] = 404
            self.run_git(self.pc, "remote", "set-url", "origin", "https://github.com/Someone/shotdesk.git")
            self.assertEqual(tunnel.where(self.pc, A), A + "/")
        self.assertEqual(asked[0], "https://someone.github.io/shotdesk/config.js")


# 照 cloudflared 2026.12.2 原始碼（quick_tunnel.go、logger/create.go）印出來的樣子：時間、INF、框起來的網址
BANNER = """T = '2026-12-29T13:55:02Z INF '
print(T + 'Requesting new quick Tunnel on trycloudflare.com...')
print(T + '+' + '-' * 90 + '+')
print(T + '|  Your quick Tunnel has been created! Visit it at (it may take some time to be reachable):  |')
print(T + '|  https://word-%d.trycloudflare.com' % n + ' ' * 40 + '|')
print(T + '+' + '-' * 90 + '+', flush=True)
"""


class LoopTest(unittest.TestCase):
    def loop(self, d, body, secs, want=2):
        """拿一小段程式假裝是 cloudflared。回傳 (出現過的網址, 通道, 開了幾次)。"""
        fake = os.path.join(d, "fake.py")
        with open(fake, "w", encoding="utf-8") as f:
            f.write("import os, time\np = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'n')\n"
                    "n = os.path.getsize(p) if os.path.exists(p) else 0\nopen(p, 'a').write('x')\n" + body)
        cfg = type("C", (dict,), {"path": lambda self, *p: os.path.join(d, *p)})({"server": {"host": "127.0.0.1", "port": 1}})
        os.makedirs(os.path.join(d, "logs"))
        t = tunnel.Tunnel(cfg, d)
        t.server = proc.Server("對外通道", [sys.executable, fake], t.log)
        t.works = lambda url: True
        real, t.over.wait = t.over.wait, lambda s=None: real(0.1)
        t.start()
        seen, end = set(), time.time() + secs
        try:
            while time.time() < end and len(seen) < want:
                if t.url:
                    seen.add(t.url)
                time.sleep(0.05)
        finally:
            t.stop()
            for x in threading.enumerate():              # 它可能還在推網址。Windows 上有程式站在資料夾裡，資料夾就刪不掉
                if x.name == "tunnel":
                    x.join(30)
        self.assertFalse(t.server.alive())
        return sorted(seen), t, os.path.getsize(os.path.join(d, "n"))

    def test_new_address_after_the_tunnel_dies(self):
        """通道自己斷掉會重開，新網址要再公布一次。"""
        with tempfile.TemporaryDirectory() as d:
            seen, t, _ = self.loop(d, BANNER + "time.sleep(1.5 if n == 0 else 60)\n", 20)
            self.assertEqual(seen, ["https://word-0.trycloudflare.com", "https://word-1.trycloudflare.com"])
            self.assertIn("word-1", t.page())                              # 手機直接開通道的網址時，拿到的是現在這個
            self.assertFalse(os.path.exists(os.path.join(d, "config.js")), "資料夾裡的檔不能動")
            self.assertIn((t.mood, t.site), (("ok", "https://word-0.trycloudflare.com/"), ("ok", "https://word-1.trycloudflare.com/")))

    def test_a_stranger_cannot_swap_the_address(self):
        """外人打進來的網址也會出現在紀錄裡。他故意寫成自己的通道網址，也不能被當成新網址公布出去。"""
        before = "2026-12-29T13:55:00Z ERR x https://evil-zero.trycloudflare.com |"
        after = ["2026-12-29T13:56:00Z ERR  error=x dest=https://word-0.trycloudflare.com/https://evil-one.trycloudflare.com event=0 type=http",
                 "2026-12-29T13:56:01Z ERR dest=https://word-0.trycloudflare.com/ INF |  https://evil-two.trycloudflare.com  |",
                 "2026-12-29T13:56:02Z INF |  https://evil-three.trycloudflare.com  |"]      # 就算真的做得出一模一樣的一行，也只認最早的那個
        with tempfile.TemporaryDirectory() as d:
            seen, t, _ = self.loop(d, "print(%r, flush=True)\n" % before + BANNER + "print(%r, flush=True)\ntime.sleep(60)\n" % "\n".join(after), 3)
            self.assertEqual(seen, ["https://word-0.trycloudflare.com"])
            self.assertNotIn("evil", t.page())

    def test_keeps_trying_after_something_odd(self):
        """防毒擋、檔案被鎖、網路出怪事，都不能讓這條線默默死掉。"""
        for trouble in (OSError(225, "virus"), PermissionError(13, "locked"), ValueError("怪事")):
            with tempfile.TemporaryDirectory() as d, mock.patch.object(tunnel, "publish", side_effect=[trouble] + [(True, "好了")] * 9), mock.patch.object(tunnel.traceback, "print_exc"):
                seen, t, _ = self.loop(d, BANNER + "time.sleep(60)\n", 3, want=9)
                self.assertEqual((seen, t.mood), (["https://word-0.trycloudflare.com"], "ok"), trouble)

    def test_tries_again_when_github_was_down(self):
        """網址沒推成功，手機就找不到家。通道沒換網址也要隔一陣子再推一次。"""
        with tempfile.TemporaryDirectory() as d, mock.patch.object(tunnel, "AGAIN", 0), mock.patch.object(tunnel, "publish", side_effect=[(False, "推不上去")] * 2 + [(True, "好了")] * 9) as p:
            seen, t, _ = self.loop(d, BANNER + "time.sleep(60)\n", 3, want=9)
            self.assertEqual((seen, t.mood, p.call_count), (["https://word-0.trycloudflare.com"], "ok", 3))

    def test_does_not_hammer_when_it_cannot_start(self):
        """一開就死（沒網路、被限流）：越隔越久才再試，畫面上講得出來。"""
        with tempfile.TemporaryDirectory() as d:
            seen, t, times = self.loop(d, "raise SystemExit(1)\n", 3)
            self.assertEqual((seen, t.say, t.mood, t.site), ([], "通道開不起來，等一下會再試", "warn", ""))
            self.assertLessEqual(times, 2)


if __name__ == "__main__":
    unittest.main()

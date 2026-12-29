# -*- coding: utf-8 -*-
"""只有 Windows 會踩到的地方：檔案被別人開著、記憶體不夠的講法不同、一行指令塞不下。用假的錯誤在任何電腦上都測得到。"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import engine  # noqa: E402
import proc  # noqa: E402

try:
    from PIL import Image
    import media
    FF = subprocess.run([media.tool("ffmpeg"), "-version"], stdout=subprocess.PIPE).stdout.decode()
    NEW = int((re.search(r"version n?(\d+)", FF) or ["", "0"])[1])
except Exception:                                     # 沒裝剪接工具的電腦就跳過那一項
    NEW = 0


class FileTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.a, self.b = (os.path.join(self.tmp.name, n) for n in "ab")
        for p in (self.a, self.b):
            with open(p, "w") as f:
                f.write(p[-1])

    def test_swap_waits_for_a_busy_file(self):
        real, n = os.replace, []

        def busy(a, b):
            n.append(1)
            if len(n) < 4:
                raise PermissionError(13, "used by another process")
            return real(a, b)
        with mock.patch.object(proc.os, "replace", busy), mock.patch.object(proc.time, "sleep"):
            proc.swap(self.a, self.b)
        with open(self.b) as f:
            self.assertEqual((f.read(), len(n), os.path.exists(self.a)), ("a", 4, False))

    def test_swap_gives_up_without_losing_anything(self):
        with mock.patch.object(proc.os, "replace", side_effect=PermissionError(13, "x")), mock.patch.object(proc.time, "sleep"):
            with self.assertRaises(OSError):
                proc.swap(self.a, self.b)
        self.assertTrue(os.path.exists(self.a) and os.path.exists(self.b))

    def test_wipe_never_complains(self):
        proc.wipe(os.path.join(self.tmp.name, "沒有這個"))
        with mock.patch.object(proc.os, "remove", side_effect=PermissionError(13, "x")):
            proc.wipe(self.a)
        proc.wipe(self.a)
        self.assertFalse(os.path.exists(self.a))

    def test_program_blocked_by_antivirus_is_reported(self):
        s = proc.Server("對外通道", [sys.executable, "-c", "pass"], os.path.join(self.tmp.name, "logs", "x.log"))
        with mock.patch.object(proc.subprocess, "Popen", side_effect=OSError(225, "virus")):
            with self.assertRaises(proc.Dead) as e:
                s.start()
        self.assertIn("對外通道開不起來", str(e.exception))


class MemoryTest(unittest.TestCase):
    def test_every_way_of_saying_out_of_memory(self):
        """記憶體不夠要換省記憶體設定重來，不能當成「這張工作單做不出來」跳過去。"""
        e = engine.Engine.__new__(engine.Engine)
        for kind, text in (("torch.OutOfMemoryError", "Allocation on device 0 would exceed allowed memory. (out of memory)"), ("RuntimeError", "CUDA out of memory. Tried to allocate 2.00 GiB"),
                           ("MemoryError", ""), ("RuntimeError", "[enforce fail at alloc_cpu.cpp:121] data. DefaultCPUAllocator: not enough memory: you tried to allocate 52428800 bytes."),
                           ("safetensors_rust.SafetensorError", "The paging file is too small for this operation to complete. (os error 1455)"), ("OSError", "[WinError 1455] 頁面檔太小，無法完成操作。"),
                           ("RuntimeError", "bad allocation failed")):
            with self.assertRaises(proc.Dead, msg=text):
                e.oops({"node_type": "UNETLoader", "exception_type": kind, "exception_message": text})
        for kind, text in (("ValueError", "too many values to unpack"), ("RuntimeError", "shape mismatch 14550"), ("KeyError", "memory_level")):
            with self.assertRaises(engine.Refused, msg=text):
                e.oops({"node_type": "KSampler", "exception_type": kind, "exception_message": text})


@unittest.skipUnless(NEW >= 7, "要第 7 版以後的剪接工具，安裝腳本裝的那一版可以")
class LongFilmTest(unittest.TestCase):
    def test_more_cuts_than_one_command_can_hold(self):
        """一百多個 cut 的長片：剪接清單超過 Windows 一行指令的長度，也要接得起來，格數一格不差。"""
        with tempfile.TemporaryDirectory() as d:
            pics = []
            for k in range(6):
                pics.append(os.path.join(d, "p%d.png" % k))
                Image.new("RGB", (96, 160), (40 * k, 90, 200 - 30 * k)).save(pics[-1])
            clip = media.encode(pics * 4, None, os.path.join(d, "clip.mp4"))
            parts, seen = [(clip, 5) if k % 3 else (pics[k % 6], 4) for k in range(150)], []
            wav = os.path.join(d, "s.wav")
            media.save(wav, media.np.zeros((media.SR * 40, 2), media.np.float32))
            real = subprocess.run
            with mock.patch.object(media.subprocess, "run", lambda c, **k: seen.append(sum(len(x) + 3 for x in c)) or real(c, **k)):
                out = media.join(parts, wav, os.path.join(d, "all.mp4"), (96, 160))
            self.assertEqual(media.count(out), sum(n for _, n in parts))
            self.assertLess(max(seen), 32000)
            self.assertFalse(os.path.exists(out + ".txt"))


if __name__ == "__main__":
    unittest.main()

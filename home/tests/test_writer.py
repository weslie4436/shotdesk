# -*- coding: utf-8 -*-
"""副導寫出來的東西要先檢查：格式、亂碼、簡體字、中國用詞。不用真的模型。"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
import writer
from store import Store

GOOD = "△ 女主播把稿子對齊，抬頭看鏡頭。\n女主播（播報）：各位觀眾晚安。\n導播（畫面外左邊，急）：稿子反了。"


class Fake(writer.Writer):
    def __init__(self, root, answers):
        super().__init__(config.load(), Store(root))
        self.answers, self.asked = list(answers), 0

    def ask(self, system, user, warm=0.3, wait=600, images=None):
        self.asked += 1
        return self.answers.pop(0)


class Check(unittest.TestCase):
    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        self.addCleanup(self.box.cleanup)

    def go(self, *answers):
        w = Fake(self.box.name, answers)
        self.addCleanup(w.store.db.close)
        return w

    def test_first_good_one_is_used(self):
        w = self.go(GOOD, "不該問到這裡")
        self.assertEqual((w.script("稿子拿反"), w.asked), (GOOD, 1))

    def test_rewrites_when_something_is_off(self):
        for dirty in (GOOD.replace("對齊", "fij ёр 對齊"), GOOD.replace("觀眾", "观众"), GOOD.replace("反了", "反了，我破防了"), "好的，這是一個關於主播的故事。"):
            w = self.go(dirty, GOOD)
            self.assertEqual((w.script("稿子拿反"), w.asked), (GOOD, 2), dirty)

    def test_keeps_the_least_bad(self):
        one = GOOD.replace("對齊", "ёр 對齊")
        w = self.go(GOOD.replace("對齊", "ёр abc 對齊"), one, "聽不懂。")
        self.assertEqual((w.script("稿子拿反"), w.asked), (one, 3))

    def test_normal_words_are_fine(self):
        self.assertEqual(writer.odd("△ 她用 iPhone 傳 LINE，比 OK。\n導播：NG！垃圾ㄌㄜˋㄙㄜˋ拿去丟，便當囉，唉唷，汙漬還在。", "她用 iphone 傳訊息"), [])
        self.assertEqual(writer.odd("這段視頻很長", "他說這段視頻很長"), [])          # 導演自己講的就照寫

    def test_nothing_at_all(self):
        with self.assertRaises(RuntimeError):
            self.go("", "", "").script("稿子拿反")

    def test_english_has_no_other_letters(self):
        w = self.go("She looks at the ёр left.", "She looks 左邊.", "She looks to the left. A café is behind her.")
        self.assertEqual((w.english("她看左邊，後面是咖啡店"), w.asked), ("She looks to the left. A café is behind her.", 3))
        self.assertEqual((w.english("她看左邊，後面是咖啡店"), w.asked), ("She looks to the left. A café is behind her.", 3))      # 翻過的記住了


if __name__ == "__main__":
    unittest.main()

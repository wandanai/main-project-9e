"""T10: "นโยบาย" ลอย ๆ ยังหมายถึงเรื่องเดิม; นโยบายที่บอกชื่อคือเปลี่ยนเรื่อง"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import ask

HISTORY = (("สมัครเรียนต้องทำยังไง", "ตอบ"),)


class PolicyFollowUp(unittest.TestCase):
    def test_unnamed_policy_keeps_the_previous_subject(self):
        for q in ("แล้วมีนโยบายรับไหม", "แล้วนโยบายการรับล่ะ", "แล้วมีนโยบายช่วยเหลือไหม", "แล้วนโยบายล่ะ"):
            self.assertEqual(ask.retrieval_question(q, HISTORY), f"{HISTORY[0][0]} {q}", q)

    def test_named_policy_or_new_subject_is_searched_alone(self):
        for q in ("แล้วนโยบาย IT ล่ะ", "แล้วนโยบายไอทีล่ะ", "แล้วนโยบายด้านเทคโนโลยีสารสนเทศล่ะ",
                  "แล้วนโยบายความเป็นส่วนตัวล่ะ", "แล้ว กยศ ล่ะ", "แล้วที่จอดรถล่ะ"):
            self.assertEqual(ask.retrieval_question(q, HISTORY), q, q)


if __name__ == "__main__":
    unittest.main()

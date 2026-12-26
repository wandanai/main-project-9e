"""หลักฐานของคำถามต่อเนื่อง (T1)"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import ask
import relevance

DORM = {"url": "https://school.example/dorm", "text": "หอพักนักเรียนของวิทยาลัย"}
APPLY_DOC = {"url": "https://school.example/apply", "text": "สมัครเรียน ใช้เอกสารประกอบ"}
TUITION = {"url": "https://school.example/fee", "text": "ค่าใช้จ่ายการเรียน"}


def evidence(previous, question, chunk):
    history = [(previous, "ตอบ")]
    search = ask.retrieval_question(question, history)
    return relevance.is_relevant(ask.evidence_question(question, search), chunk)


class FollowUpEvidence(unittest.TestCase):
    def test_current_topic_is_enough(self):
        self.assertTrue(evidence("สมัครเรียนต้องทำยังไง", "แล้วหอพักล่ะ", DORM))
        self.assertFalse(evidence("สมัครเรียนต้องทำยังไง", "แล้วหอพักล่ะ", APPLY_DOC))

    def test_bare_follow_up_keeps_previous_topic(self):
        self.assertTrue(evidence("สมัครเรียนต้องทำยังไง", "แล้วต้องใช้เอกสารอะไร", APPLY_DOC))
        self.assertFalse(evidence("สมัครเรียนต้องทำยังไง", "แล้วต้องใช้เอกสารอะไร", DORM))

    def test_all_current_topics_must_match(self):
        self.assertFalse(evidence("สมัครเรียนต้องทำยังไง", "แล้วหอพักกับชมรมล่ะ", DORM))
        both = {**DORM, "text": "หอพัก และชมรม"}
        self.assertTrue(evidence("สมัครเรียนต้องทำยังไง", "แล้วหอพักกับชมรมล่ะ", both))

    def test_cost_follow_up_keeps_its_subject(self):
        """ค่าใช้จ่ายเป็นคุณลักษณะของเรื่องเดิม: ค่าเรียนต้องไม่ถูกใช้ตอบค่าหอพัก"""
        self.assertFalse(evidence("หอพักอยู่ที่ไหน", "แล้วค่าใช้จ่ายล่ะ", TUITION))
        self.assertTrue(evidence("หอพักอยู่ที่ไหน", "แล้วค่าใช้จ่ายล่ะ", {**DORM, "text": "ค่าใช้จ่ายหอพัก"}))

    def test_bare_apply_follow_up_keeps_its_subject(self):
        """"สมัคร" ลอย ๆ คือการกระทำกับเรื่องเดิม: ขั้นตอนสมัครเรียนต้องไม่ถูกใช้ตอบเรื่องสมัครหอพัก"""
        admission = {"url": "https://school.example/apply", "text": "ขั้นตอนสมัครเรียน"}
        self.assertFalse(evidence("หอพักอยู่ที่ไหน", "แล้วสมัครยังไง", admission))
        self.assertTrue(evidence("หอพักอยู่ที่ไหน", "แล้วสมัครเรียนยังไง", admission))


if __name__ == "__main__":
    unittest.main()

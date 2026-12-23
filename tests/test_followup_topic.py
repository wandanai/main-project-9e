"""ถามต่อหลายรอบต้องไม่หลุดหัวข้อ และคำตอบโมเดลที่ถูกทิ้งต้องใช้ลิงก์ที่ตรวจแล้วแทน"""
import unittest
from unittest import mock

import ask
import rag_common as rc

CFG = rc.load_rag_config()
ADMISSION = [("สมัครเรียนยังไง", "x"), ("ใช้เอกสารอะไรบ้าง", "x")]


def done(question, history=None, index=None):
    return list(ask.answer_events(CFG, index, question, history=history, log_enabled=False))[-1][1]


class FollowUp(unittest.TestCase):
    def test_search_keeps_topic_across_turns(self):
        self.assertEqual(ask.retrieval_question("หมดเขตเมื่อไหร่", ADMISSION), "สมัครเรียนยังไง หมดเขตเมื่อไหร่")

    def test_offline_answer_stays_on_topic(self):
        for q in ("ใช้เอกสารอะไรบ้าง", "หมดเขตวันไหน", "รับกี่คน"):
            with self.subTest(q=q):
                self.assertIn("admission.vec.go.th", done(q, ADMISSION)["text"])

    def test_no_history_is_not_guessed(self):
        self.assertNotIn("admission.vec.go.th", done("หมดเขตเมื่อไหร่")["text"])

    def test_new_topic_is_not_overridden(self):
        self.assertIsNone(ask.topic_anchor("จอดรถที่ไหน", ADMISSION))
        self.assertEqual(done("จอดรถที่ไหน", ADMISSION)["kind"], "facts-parking")


class RejectedAnswer(unittest.TestCase):
    def test_rejected_model_answer_falls_back_to_checked_link(self):
        chunk = {"url": "https://admission.vec.go.th/", "label": "สมัครเรียน", "text": "สมัครเรียน ปวช ปวส", "system": "admission"}
        with mock.patch.object(ask, "retrieve_hits", return_value=[(0.9, chunk)]), \
                mock.patch.object(rc, "chat_stream", side_effect=lambda *a: iter([("text", "你好"), ("done", {})])):
            result = done("สมัครเรียนยังไง", index={})
        self.assertEqual(result["kind"], "rejected")
        self.assertIn("admission.vec.go.th", result["text"])
        self.assertNotIn("你", result["text"])
        self.assertEqual(result["sources"], [])


if __name__ == "__main__":
    unittest.main()

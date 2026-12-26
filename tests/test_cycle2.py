"""งานรอบ 2: T5 คำถามต่อที่เปลี่ยนเรื่อง, T6 จำกัดท่อนต่อหัวข้อ"""
import sys
import unittest
from array import array
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import ask
import rag_common as rc


class TopicChange(unittest.TestCase):
    HISTORY = [("สมัครเรียนต้องทำยังไง", "ตอบ")]

    def search(self, question):
        return ask.retrieval_question(question, self.HISTORY)

    def test_new_subject_is_searched_alone(self):
        for q in ("แล้วที่จอดรถล่ะ", "แล้วผู้อำนวยการชื่ออะไร", "แล้วคำร้องใน ศธ.02 มีอะไรบ้าง", "แล้วช่องทางร้องเรียนล่ะ",
                  "แล้วรายงาน SAR ล่ะ", "แล้ว กยศ ล่ะ", "แล้วห้องสมุดออนไลน์ล่ะ"):
            self.assertEqual(self.search(q), q)

    def test_attribute_of_previous_subject_keeps_context(self):
        for q in ("แล้วต้องใช้เอกสารอะไร", "แล้วมีคู่มือเมนูไหม", "แล้วสอบเข้าวันไหน", "แล้วถ้าลืมรหัสล่ะ",
                  "แล้วค่าใช้จ่ายล่ะ", "แล้วสมัครยังไง", "แล้วหัวหน้าชื่ออะไร", "แล้วเบอร์โทรล่ะ",
                  "แล้วอยู่ตึกไหน", "แล้วรับกี่คน",
                  "แล้วปลอดภัยไหม", "แล้วกี่โมง", "แล้วมีแอร์ไหม", "แล้วใน RMS ล่ะ", "แล้วถ้าไม่ขึ้นล่ะ"):
            self.assertEqual(self.search(q), f"{self.HISTORY[0][0]} {q}", q)


def _index(chunks):
    return {"meta": {"dim": 1}, "chunks": chunks, "vectors": array("f", [0.0]) * len(chunks)}


class PerTopicCap(unittest.TestCase):
    def found(self, kind, labels):
        chunks = [{"url": "https://a/", "label": label, "text": f"หอพัก {i}", "kind": kind}
                  for i, label in enumerate(labels)]
        cfg = {"school_name": "x", "top_k": 5}
        return ask.retrieve_hits(cfg, _index(chunks), "หอพัก", embed=lambda _c, t: [[0.0]] * len(t))

    def test_knowledge_is_capped_per_topic(self):
        self.assertEqual(len(self.found("knowledge", ["ก", "ก", "ก", "ข", "ค"])), 4)

    def test_web_pages_stay_capped_per_url(self):
        self.assertEqual(len(self.found("web", ["ก", "ข", "ค", "ง"])), 2)


if __name__ == "__main__":
    unittest.main()

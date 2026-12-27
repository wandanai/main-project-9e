"""งานรอบ 2: T5 คำถามต่อที่เปลี่ยนเรื่อง, T6 จำกัดท่อนต่อหัวข้อ"""
import sys
import unittest
from array import array
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import ask
import relevance


class TopicChange(unittest.TestCase):
    HISTORY = (("สมัครเรียนต้องทำยังไง", "ตอบ"),)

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

class InternshipPlace(unittest.TestCase):
    """T7: ถามหาที่ฝึกงานต้องไม่ได้ขั้นตอนเมนู"""

    def test_asking_where_to_intern_is_unconfirmed(self):
        for q in ("ฝึกงานที่ไหนได้บ้าง", "บริษัทไหนรับฝึกงาน", "มีสถานประกอบการฝึกงานแนะนำไหม"):
            text, kind = ask.direct_navigation_answer(q)
            self.assertEqual(kind, "unverified", q)
            self.assertNotIn("std2018", text)

    def test_request_form_still_gets_the_menu(self):
        for q in ("ยื่นคำร้องฝึกงานยังไง", "ยื่นคำร้องฝึกงานที่ไหน", "ฝึกงาน ศธ.02 เมนูไหน",
                  "ดูผลการฝึกงานที่ไหน", "บันทึกการฝึกงานส่งที่ไหน", "สมุดฝึกงานรับที่ไหน"):
            self.assertEqual(ask.direct_navigation_answer(q)[1], "std02-navigation", q)


class AmountEvidence(unittest.TestCase):
    """T8: ถามจำนวน หลักฐานต้องมีจำนวนหน่วยนั้นจริง"""

    def relevant(self, question, text):
        return relevance.is_relevant(question, {"url": "u", "text": text})

    def test_money_and_hours_need_a_number(self):
        for question, without, with_number in (
            ("ค่าเทอมกี่บาท", "ค่าเทอมสอบถามงานการเงิน", "ค่าเทอม ๑,๕๐๐ บาท"),
            ("ฝึกงานต้องฝึกกี่ชั่วโมง", "คำร้องขอฝึกงาน", "ฝึกงาน 320 ชั่วโมง"),
            ("เรียนทวิภาคีได้เงินเดือนเท่าไร", "งานทวิภาคี", "ทวิภาคี เบี้ยเลี้ยง 200 บาท"),
        ):
            self.assertFalse(self.relevant(question, without), question)
            self.assertTrue(self.relevant(question, with_number), question)

    def test_free_of_charge_counts_as_an_answer(self):
        self.assertTrue(self.relevant("ค่าสมัครกี่บาท", "สมัครเรียนฟรี"))

    def test_non_amount_questions_are_unchanged(self):
        self.assertTrue(self.relevant("ค่าเทอมจ่ายที่ไหน", "ค่าเทอมชำระที่งานการเงิน"))


if __name__ == "__main__":
    unittest.main()

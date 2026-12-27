import unittest

import eval as ev
import guard
import relevance


def chunk(text):
    return {"url": "https://example.invalid/x", "label": "สมัครเรียน", "text": text}


class CountEvidenceTest(unittest.TestCase):
    """ข้อความจำลองสำหรับทดสอบ ไม่ใช่ข้อมูลของวิทยาลัย"""

    def test_count_needs_a_number_of_that_unit(self):
        for question in ("สมัครเรียนรับกี่คน", "สมัครเรียนใช้เวลากี่วัน"):
            self.assertFalse(relevance.is_relevant(question, chunk("สมัครเรียน ตรวจประกาศ")), question)

    def test_number_with_unit_is_evidence(self):
        self.assertTrue(relevance.is_relevant("สมัครเรียนรับกี่คน", chunk("สมัครเรียน รับ ๔๐ คน")))
        self.assertTrue(relevance.is_relevant("สมัครเรียนใช้เวลากี่วัน", chunk("สมัครเรียน ใช้เวลา 3 วันทำการ")))

    def test_other_how_many_questions_unchanged(self):
        self.assertTrue(relevance.is_relevant("สมัครเรียนได้กี่วิธี", chunk("สมัครเรียนได้ตามประกาศ")))

    def test_follow_up_does_not_inherit_the_count(self):
        evidence = chunk("ชมรมหุ่นยนต์ ตั้งอยู่ที่อาคาร 3 สมัครเรียน")
        combined = "ชมรมหุ่นยนต์มีกี่คน แล้วอยู่ที่ไหน"
        self.assertTrue(relevance.is_relevant(combined, evidence, current="แล้วอยู่ที่ไหน"))

    def test_bare_count_follow_up_still_needs_a_number(self):
        combined = "สมัครเรียนได้ที่ไหน แล้วรับกี่คน"
        self.assertFalse(relevance.is_relevant(combined, chunk("สมัครเรียน ตรวจประกาศ"), current="แล้วรับกี่คน"))

    def test_other_official_wordings(self):
        for question, text in (("สมัครเรียนรับกี่คน", "สมัครเรียน จำนวน 40 ราย"),
                               ("สมัครเรียนรับกี่คน", "สมัครเรียน จำนวน ๒๕ ท่าน"),
                               ("สมัครเรียนรับกี่คน", "สมัครเรียน จำนวนรับ (คน) สาขา 40"),
                               ("สมัครเรียนได้กี่วัน", "สมัครเรียน ภายใน 1 เดือน"),
                               ("สมัครเรียนได้กี่วัน", "สมัครเรียน วันจันทร์ถึงวันศุกร์")):
            self.assertTrue(relevance.is_relevant(question, chunk(text)), text)


class StandardRefusalScoringTest(unittest.TestCase):
    CASE = {"q": "คำถาม", "expect_unsure": True, "must_any": ["ยังไม่มีคู่มือ"],
            "source_contains": "example.invalid"}

    def test_standard_refusal_passes_an_unsure_case(self):
        urls = ["https://example.invalid/x"]
        self.assertEqual(ev.evaluate_rag_answer(self.CASE, guard.cannot_confirm_text(), urls), [])

    def test_missing_source_still_fails(self):
        self.assertTrue(ev.evaluate_rag_answer(self.CASE, guard.cannot_confirm_text(), []))

    def test_forbidden_phrase_still_fails(self):
        case = {**self.CASE, "must_not": ["แผนก"]}
        self.assertTrue(ev.evaluate_rag_answer(case, guard.cannot_confirm_text(), []))

    def test_answerable_case_still_fails_on_refusal(self):
        case = {**self.CASE, "expect_unsure": False}
        self.assertTrue(ev.evaluate_rag_answer(case, guard.cannot_confirm_text(), []))

    def test_other_wording_still_needs_phrase_and_source(self):
        self.assertTrue(ev.evaluate_rag_answer(self.CASE, "ไม่พบข้อมูลครับ", []))


if __name__ == "__main__":
    unittest.main()

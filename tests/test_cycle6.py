import json
import unittest
from pathlib import Path

import ask
import eval as ev
import rag_common as rc

ROOT = Path(__file__).resolve().parent.parent


def route(question):
    """ชนิดคำตอบตรง หรือ "rag" ถ้าต้องค้นและใช้โมเดล"""
    for kind, value in ask.answer_events(rc.load_rag_config(), {}, question, log_enabled=False):
        if kind == "status":
            return "rag", ""
        if kind == "done":
            return value["kind"], value["text"]


class RmsManualTest(unittest.TestCase):
    def test_menu_and_manual_questions_get_the_confirmed_answer(self):
        for q in ("มีคู่มือยืนยันเมนูภายใน RMS และขั้นตอนใช้งานแต่ละเมนูหรือยัง", "มีคู่มือ RMS ไหม",
                  "เมนูใน RMS มีอะไรบ้าง", "RMS ใช้งานยังไง"):
            kind, text = route(q)
            self.assertEqual(kind, "rms-manual", q)
            self.assertIn("ยังไม่มีคู่มือ", text)
            self.assertIn("https://rms.technicnan.ac.th/?p=login", text)

    def test_other_rms_questions_keep_their_route(self):
        for q in ("ทางเข้า RMS คือลิงก์อะไร", "ดูผลการเรียนใน RMS ยังไง", "เข้าสู่ระบบ RMS ยังไง"):
            self.assertNotEqual(route(q)[0], "rms-manual", q)


class RequestDetailsTest(unittest.TestCase):
    def test_unconfirmed_details_point_to_std02(self):
        for q in ("จากข้อมูลที่มี ระบบคำร้อง Online ต้องแนบเอกสารอะไร ใช้เวลากี่วัน และมีค่าธรรมเนียมหรือไม่",
                  "ระบบคำร้องออนไลน์ใช้เวลากี่วัน", "คำร้อง Online เสียค่าธรรมเนียมไหม"):
            kind, text = route(q)
            self.assertEqual(kind, "std02-request-details", q)
            self.assertIn("ยังไม่มีคู่มือยืนยัน", text)
            self.assertIn("https://std2018.vec.go.th/", text)

    def test_paper_forms_are_not_captured(self):
        for q in ("คำร้องลาพักการเรียนใช้เอกสารอะไร", "ยื่นคำร้องฝึกงานยังไง"):
            self.assertNotEqual(route(q)[0], "std02-request-details", q)


class PartialUnsureScoringTest(unittest.TestCase):
    def test_correct_answer_with_a_caveat_passes(self):
        cases = json.loads((ROOT / "tests" / "rag_questions.json").read_text(encoding="utf-8"))
        case = next(c for c in cases if "ร่วมกันไหม" in c["q"])
        result = ev.run_rag_case(rc.load_rag_config(), {}, case)
        self.assertEqual(result["problems"], [])

    def test_full_refusal_still_fails(self):
        import guard
        case = {"q": "คำถาม", "must_any": ["ก"], "allow_caveat": True}
        self.assertTrue(ev.evaluate_rag_answer(case, guard.cannot_confirm_text(), []))


if __name__ == "__main__":
    unittest.main()

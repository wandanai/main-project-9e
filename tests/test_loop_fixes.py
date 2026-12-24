"""บั๊กที่ทำซ้ำได้จากรอบตรวจหลัง audit 2026-12-23 (ไม่ใช้ Ollama/ไฟล์ตั้งค่า)"""
import json
import tempfile
import unittest
from pathlib import Path

import ask
import rag_common as rc

CFG = {"school_name": "วิทยาลัยเทคนิคน่าน", "chat_model": "x", "no_answer_text": "-",
       "num_ctx": 4096, "min_score": 0.36, "top_k": 4}


def run(q):
    return list(ask.answer_events(CFG, None, q, log_enabled=False))[-1][1]


class LoopFixTests(unittest.TestCase):
    def kinds(self, kind, *questions):
        for q in questions:
            with self.subTest(q):
                done = run(q)
                self.assertEqual(done["kind"], kind, done["text"])

    def test_short_fee_question_is_about_rates(self):
        self.kinds("facts-fees", "ค่าเทอม", "ค่าเทอมครับ", "ครับ แล้วค่าเทอมล่ะ", "ค่าเรียน",
                   "ค่าธรรมเนียม", "ค่าหน่วยกิต")

    def test_fee_payment_is_unverified(self):
        self.kinds("unverified", "จ่ายค่าเทอมยังไง", "ค่าเทอมจ่ายที่ไหน")

    def test_own_fee_record_still_goes_to_menu(self):
        self.kinds("std02-navigation", "ดูค่าเทอมได้ที่ไหน", "เช็กค่าเทอมค้าง", "ข้อมูลการเงิน")

    def test_any_general_fee_question_is_not_the_personal_menu(self):
        self.kinds("facts-fees", "ค่าเทอมแพงไหม", "ค่าเทอมฟรีไหม")
        self.kinds("unverified", "ผ่อนค่าเทอมได้ไหม", "จ่ายค่าเทอมผ่านธนาคารได้ไหม", "ค่าเทอมต้องจ่ายเมื่อไหร่")
        self.kinds("facts-loan", "กยศ ค่าเทอม")
        self.kinds("facts-parking", "ค่าธรรมเนียมจอดรถ")
        self.kinds("std02-navigation", "ค่าเทอมของฉัน", "ค่าเทอมอยู่เมนูไหน", "ค่าธรรมเนียมคำร้องขอพักการเรียน",
                   "ค่าธรรมเนียมใบรับรองผลการเรียน")

    def test_every_finance_faq_still_opens_the_menu(self):
        for q, intent in ask.FAST_FAQ_INDEX.items():
            # พิมพ์ชื่อค่าใช้จ่ายโดด ๆ ตอบเรื่องอัตรา (ครอบคลุมใน test_short_fee_question_is_about_rates)
            if intent[1] == "ข้อมูลการเงิน" and q not in ("ค่าเทอม", "ค่าเล่าเรียน"):
                with self.subTest(q):
                    self.assertEqual(run(q)["kind"], "std02-navigation")

    def test_questions_found_by_replaying_the_log(self):
        self.kinds("facts-admission", "วิธีสมัครเียน")
        self.kinds("unverified", "ไปเรียนกี่โมง", "เข้าเรียนกี่โมง", "เลิกเรียนกี่โมง")
        self.kinds("guide-ask", "มีไรน่าเรียน", "ถามว่ามันมีไรน่าเรียน", "มีอะไรน่าเรียนบ้าง")
        self.kinds("facts-department", "มีแผนกไรเกี่ยวกับคอม", "มีแผนกอะไรเกี่ยวกับไฟฟ้า", "แผนกคอมมีไรน่าเรียนบ้าง")
        self.kinds("facts-departments", "มีทั้งหมดกี่แผนก")

    def test_thanks_only_when_nothing_else_is_asked(self):
        self.kinds("thanks", "ขอบคุณ", "ขอบคุณมากครับ", "ขอบคุณนะคะ 🙏", "thank you",
                   "ขอบคุณสำหรับข้อมูลครับ", "ขอบคุณที่ช่วยครับ", "thanks a lot", "ขอบคุณมากครับอาจารย์", "ขอบคุณครับครู")
        self.kinds("facts-fees", "ขอบคุณครับ แล้วค่าเทอมล่ะ")
        self.assertNotEqual(run("ขอบคุณ ขอเบอร์โทร")["kind"], "thanks")

    def test_thousands_separator(self):
        self.assertIn("= 3000", run("1,000+2,000")["text"])
        self.assertNotEqual(run("1,2+3")["kind"], "arithmetic")

    def test_loan_abbreviation_alone(self):
        self.kinds("facts-loan", "กยศ", "กยศ.")

    def test_more_password_phrasings_are_redacted(self):
        for text in ("รหัสผ่านเป็น abc123", "รหัสคือ abc123", "pass: abc123"):
            self.assertNotIn("abc123", rc.redact_sensitive_text(text), text)
        for text in ("รหัสผ่านเป็นอะไร", "รหัสวิชาคือ 20000", "รหัส: 20000-1101", "รหัสคือรหัสอะไร", "compass: north"):
            self.assertEqual(rc.redact_sensitive_text(text), text)

    def config(self, **extra):
        cfg = {"school_name": "x", "ollama_url": "http://localhost:11434", "embed_model": "e",
               "chat_model": "c", "num_ctx": 4096, "chunk_chars": 800, "overlap_lines": 2,
               "top_k": 4, "candidate_k": 20, "min_score": 0.36, "temperature": 0.1,
               "repeat_penalty": 1.1, "max_answer_tokens": 512, "no_answer_text": "-", **extra}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "c.json"
            path.write_text(json.dumps(cfg), encoding="utf-8")
            return rc.load_rag_config(path)

    def test_index_settings_are_validated(self):
        self.config(dup_min_pages=3, dup_min_line_chars=20, min_page_chars=0)
        for bad in ({"dup_min_pages": "3"}, {"dup_min_pages": 0}, {"dup_min_line_chars": -1},
                    {"min_page_chars": True}):
            with self.subTest(bad), self.assertRaises(rc.OllamaError):
                self.config(**bad)
        with self.assertRaises(rc.OllamaError):
            rc.prepare_pages([], self.config())


if __name__ == "__main__":
    unittest.main()

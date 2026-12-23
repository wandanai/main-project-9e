"""บั๊กจากการยิงคำถามชุดใหญ่: ตัวกรองภาษาจีน การจัดเส้นทาง และความเป็นส่วนตัว"""
import unittest

import ask
import guard
import rag_common as rc

CFG = rc.load_rag_config()
ZH = "คำตอบ 你可以查看"


def kind(question):
    return list(ask.answer_events(CFG, None, question, log_enabled=False))[-1][1]["kind"]


class ForeignScript(unittest.TestCase):
    def test_filter_stays_on(self):
        for q in ("ใส่กางเกงจีนส์ได้ไหม", "แผนกไหนมีสอนภาษาจีน", "มีทัศนศึกษาที่ญี่ปุ่นไหม", "ค่าเทอมเท่าไหร่"):
            self.assertTrue(guard.has_foreign_script(ZH, q), q)

    def test_translation_request_is_allowed(self):
        for q in ("แปลคำว่าสวัสดีเป็นภาษาจีน", "ภาษาญี่ปุ่นคำว่าครูพูดว่าอะไร", "你好 แปลว่าอะไร"):
            self.assertFalse(guard.has_foreign_script(ZH, q), q)


class Routing(unittest.TestCase):
    def test_cases(self):
        cases = {
            "ขอเบอร์เพื่อน": "privacy-refusal",
            "เบอร์โทรวิทยาลัย": "facts-contact",
            "มีบัญชีไหม": "facts-department",
            "เกรดดูไง": "std02-navigation",
            "ขอ transcript": "std02-navigation",
            "ใบรับรองการเป็นนักศึกษาขอยังไง": "std02-navigation",
            "อายุ 25 สมัครได้ไหม": "facts-admission",
            "สมัครออนไลน์ได้ปะ": "facts-admission",
            "วิลัยอยู่ไหน": "facts-contact",
            "แผนกไรดี": "guide-ask",
            "ผ่อนผันทหาร": "unverified",
            "ของหายติดต่อใคร": "unverified",
            "กี่หน่วยกิตถึงจบ": "unverified",
        }
        for q, expected in cases.items():
            with self.subTest(q=q):
                self.assertEqual(kind(q), expected)

    def test_duration_question_says_menu_does_not_answer_it(self):
        text, _ = ask.direct_navigation_answer("ฝึกงานกี่เดือน")
        self.assertTrue(text.startswith("ข้อมูลที่มียืนยันได้แค่ทางเข้าเมนู"))


if __name__ == "__main__":
    unittest.main()

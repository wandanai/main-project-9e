"""รอบ 7: T12 ลิงก์นโยบาย IT, T13 คำถามบัญชีร่วม RMS / ศธ.02"""
import unittest
from pathlib import Path

import ask
import rag_common as rc
import school_facts as sf

ROOT = Path(__file__).resolve().parent.parent


class ItPolicyLink(unittest.TestCase):
    def test_answer_points_to_the_home_page_and_keeps_the_list(self):
        text, kind = sf.school_fact_answer("นโยบาย IT ของวิทยาลัยมีอะไรบ้าง")
        self.assertEqual(kind, "facts-it_policy")
        self.assertNotIn("file/IT", text)
        self.assertIn(sf.BASE, text)
        for policy in sf.IT_POLICIES:
            self.assertIn(policy, text)

    def test_knowledge_has_no_folder_link(self):
        for path in (ROOT / "knowledge").glob("*.md"):
            self.assertNotIn("file/IT", path.read_text(encoding="utf-8"), path.name)


def route(question):
    for kind, value in ask.answer_events(rc.load_rag_config(), {}, question, log_enabled=False):
        if kind == "status":
            return "rag", ""
        if kind == "done":
            return value["kind"], value["text"]


class SharedAccount(unittest.TestCase):
    def test_shared_account_wordings_get_the_confirmed_answer(self):
        for q in ("RMS กับ ศธ.02 ใช้รหัสเดียวกันไหม", "บัญชี RMS กับ ศธ.02 บัญชีเดียวกันได้ไหม",
                  "password RMS กับ ศธ.02 เหมือนกันไหม", "ล็อกอิน RMS กับ ศธ.02 ใช้ไอดีเดียวกันหรือเปล่า",
                  "ยูส RMS กับ std2018 ตัวเดียวกันรึเปล่า", "รหัสผ่านเข้า ศธ.02 กับ RMS ใช้ชุดเดียวกันไหมครับ",
                  "rms กับ std02 ใช้ user เดียวกันป่าว", "RMS กับ ศธ.02 รหัสคนละอันไหม"):
            kind, text = route(q)
            self.assertEqual(kind, "system-comparison", q)
            self.assertIn("รหัสหรือบัญชีเดียวกันได้หรือไม่ ยังยืนยันไม่ได้", text, q)

    def test_other_questions_keep_their_route(self):
        for question, expected in (
            ("ลืมรหัส RMS กับ ศธ.02 อันเดียวกันต้องทำยังไง", "forgot-password"),  # T16: ไม่ให้โมเดลแต่งขั้นตอน
            ("เข้าสู่ระบบ ศธ.02 ยังไง", "std02-login"),
            ("เข้าสู่ระบบ RMS ยังไง", "rms-login"),
            ("ดูเกรดใน ศธ.02 ยังไง", "std02-navigation"),
        ):
            self.assertEqual(route(question)[0], expected, question)


if __name__ == "__main__":
    unittest.main()

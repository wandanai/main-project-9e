"""T12: คำตอบนโยบาย IT ไม่ส่งลิงก์โฟลเดอร์ที่เปิดไม่ได้"""
import unittest
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()

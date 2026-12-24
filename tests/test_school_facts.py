import unittest

import ask
import eval as evaluator
import rag_common as rc
import school_facts as sf
from build_knowledge import TARGET


class SchoolFactsTests(unittest.TestCase):
    def test_eval_set_passes_fully(self):
        failed = [(q, p) for q, p in evaluator.run() if p]
        self.assertEqual(failed, [])

    def test_directory_file_is_in_sync_with_school_facts(self):
        self.assertEqual(TARGET.read_text(encoding="utf-8"), sf.render_directory_markdown())

    def test_directory_is_loaded_into_the_knowledge_index_with_trusted_emails(self):
        chunks, used, skipped = rc.load_knowledge_chunks({"knowledge_chunk_chars": 1200})
        self.assertIn("school_site_directory.md", used)
        joined = "\n".join(c["text"] for c in chunks)
        self.assertIn("Saraban@technicnan.ac.th", joined)  # โดเมนโรงเรียนต้องไม่ถูกปกปิด
        self.assertIn("0-5471-9552", joined)
        self.assertEqual([s for s in skipped if "school_site" in s[0]], [])

    def test_every_department_and_work_unit_has_a_page_link_in_directory(self):
        text = sf.render_directory_markdown()
        self.assertEqual(len(sf.DEPARTMENTS), 18)
        self.assertEqual(sum(len(w) for _, w in sf.DIVISIONS), 25)
        for name, sid, _ in sf.DEPARTMENTS:
            self.assertIn(f"id_subdep={sid}&", text, name)
        for _, works in sf.DIVISIONS:
            for name, sid in works:
                self.assertIn(f"id_subdep={sid}&", text, name)

    def test_unknown_facts_are_not_invented(self):
        for q in ("เวลาเปิดทำการกี่โมง", "ค่าเทอมเท่าไหร่", "เบอร์งานทะเบียน"):
            text, _ = sf.school_fact_answer(q)
            self.assertIn("ไม่ได้ระบุ", text, q)
        text, _ = sf.school_fact_answer("เบอร์โทรวิทยาลัย")
        self.assertNotIn("0-5471-9553", text)

    def test_pointer_routes_yield_to_retrieval_when_evidence_exists(self):
        self.assertIsNone(sf.school_fact_answer("รับสมัครเมื่อไร", include_pointers=False)[0])
        self.assertIsNotNone(sf.school_fact_answer("รับสมัครเมื่อไร", include_pointers=True)[0])

    def test_conduct_certificate_is_not_routed_to_std02_menu(self):
        self.assertEqual(ask.direct_navigation_answer("ขอใบรับรองความประพฤติ"), (None, None))
        self.assertEqual(ask.direct_navigation_answer("ค่าเทอมเท่าไหร่"), (None, None))


if __name__ == "__main__":
    unittest.main()

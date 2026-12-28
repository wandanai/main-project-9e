import json
import unittest
from pathlib import Path
from unittest import mock

import ask
import eval as ev
import guard
import rag_common as rc

ROOT = Path(__file__).resolve().parent.parent
EVIDENCE = "https://rms.technicnan.ac.th/?p=login"


class LinkFilterCaseTest(unittest.TestCase):
    def test_capital_letters_do_not_bypass_the_filter(self):
        for link in ("HTTPS://evil.example/login", "Https://evil.example", "WWW.evil.example"):
            text, removed = guard.verify_answer("ดูที่ " + link, EVIDENCE, 1)
            self.assertNotIn("evil", text, link)
            self.assertEqual(len(removed), 1, link)

    def test_verified_link_survives_in_any_scheme_and_host_case(self):
        link = "HTTPS://RMS.technicnan.ac.th/?p=login"
        self.assertEqual(guard.verify_answer(link, EVIDENCE, 1)[0], link)

    def test_path_stays_case_sensitive(self):
        self.assertTrue(guard.verify_answer("https://rms.technicnan.ac.th/?P=LOGIN", EVIDENCE, 1)[1])


class RmsComparisonTest(unittest.TestCase):
    def test_shared_menu_question_is_answered_without_the_model(self):
        cfg = rc.load_rag_config()
        question = "เว็บวิทยาลัยมีทางเข้า RMS อะไรบ้าง และ RMS ใช้เมนูของ ศธ.02 ร่วมกันไหม"
        events = list(ask.answer_events(cfg, {}, question, log_enabled=False))
        self.assertEqual(events[-1][1]["kind"], "system-comparison")
        self.assertIn("rms.technicnan.ac.th", events[-1][1]["text"])


class KnowledgeWordingTest(unittest.TestCase):
    def test_rms_knowledge_has_no_instructions_for_the_bot(self):
        text = (ROOT / "knowledge" / "rms_portal.md").read_text(encoding="utf-8")
        for phrase in ("วิธีตอบเมื่อ", "ให้บอกตรง"):
            self.assertNotIn(phrase, text)


class RagScoringTest(unittest.TestCase):
    def test_any_of_group_in_must_all(self):
        case = {"q": "คำถาม", "must_all": [["2 วิธี", "สองวิธี"]]}
        self.assertEqual(ev.evaluate_rag_answer(case, "มีสองวิธี", []), [])
        self.assertTrue(ev.evaluate_rag_answer(case, "มีสามวิธี", []))

    def test_direct_answer_is_scored_without_the_model(self):
        cases = json.loads((ROOT / "tests" / "rag_questions.json").read_text(encoding="utf-8"))
        case = next(c for c in cases if "V.L. Cloud" in c["q"])
        with mock.patch.object(rc, "chat_stream") as model, mock.patch.object(ask, "retrieve_hits") as search:
            result = ev.run_rag_case(rc.load_rag_config(), {}, case)
        self.assertEqual(result["problems"], [])
        self.assertFalse(result["called_model"])
        model.assert_not_called()
        search.assert_not_called()


if __name__ == "__main__":
    unittest.main()

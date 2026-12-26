"""ตัววัดการค้นคืน (T2): ชุดคำถามตรงกับท่อนจริง และไม่เรียกเครือข่าย"""
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import eval as evaluator
import rag_common as rc

CFG = rc.load_rag_config()
CASES = json.loads((Path(__file__).parent / "retrieval_questions.json").read_text(encoding="utf-8"))
CHUNKS = rc.load_knowledge_chunks(CFG)[0]  # เฉพาะ knowledge/ ที่อยู่ใน Git ผลจึงเท่ากันทุกเครื่อง


class QuestionSet(unittest.TestCase):
    def test_size_and_mix(self):
        self.assertGreaterEqual(len(CASES), 30)
        self.assertGreaterEqual(sum(c["expect_unsure"] for c in CASES), 10)
        self.assertGreaterEqual(sum(bool(c.get("history")) for c in CASES), 5)

    def test_every_answerable_case_points_at_a_real_chunk(self):
        for case in CASES:
            if not case["expect_unsure"]:
                self.assertTrue(case["source_contains"], case["q"])
                self.assertTrue(any(evaluator._is_source(case, c) for c in CHUNKS), case["q"])


class Metrics(unittest.TestCase):
    def test_lexical_run_is_offline(self):
        with mock.patch("requests.post", side_effect=AssertionError("ห้ามเรียกเครือข่าย")):
            summary, rows = evaluator.run_retrieval(CASES, CFG, evaluator.lexical_index(CHUNKS), lexical=True)
        self.assertEqual(len(rows), len(CASES))
        self.assertLessEqual(summary["hit@1"], summary["hit@5"])
        self.assertLessEqual(summary["usable"], summary["answerable"])

    def test_known_ranking_and_filter_cut(self):
        chunks = [{"url": "https://a/", "text": "หอพัก หอพัก"}, {"url": "https://b/", "text": "เรื่องอื่น ชมรม"}]
        cases = [{"q": "หอพัก", "source_contains": "a/", "expect_unsure": False},
                 {"q": "มีชมรมไหม", "source_contains": "a/", "expect_unsure": False}]
        summary, rows = evaluator.run_retrieval(cases, CFG, evaluator.lexical_index(chunks), lexical=True)
        self.assertEqual([r["rank"] for r in rows], [1, 2])
        self.assertEqual([r["cut"] for r in rows], [False, True])
        self.assertEqual((summary["hit@1"], summary["hit@5"], summary["mrr"], summary["cut_by_filter"]),
                         (0.5, 1.0, 0.75, 1))


if __name__ == "__main__":
    unittest.main()

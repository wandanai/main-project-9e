import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import ask
import guard
import rag_common as rc
import relevance

CFG = {
    "school_name": "วิทยาลัยเทคนิคน่าน", "chat_model": "qwen2.5:3b", "embed_model": "bge-m3",
    "no_answer_text": "ยังยืนยันข้อมูลเฉพาะไม่ได้", "num_ctx": 4096, "min_score": 0.36,
}
ADMISSION = (0.9, {"url": "https://admission.vec.go.th/", "label": "รับสมัคร",
                   "text": "ขั้นตอนสมัครเรียน กรอกใบสมัคร เลือกสถานศึกษา", "system": "admission"})


def forbidden(*_args, **_kwargs):
    raise AssertionError("ต้องไม่เรียก retrieval/model")


def run(question, hits=None, reply=None, history=None):
    """hits=None / reply=None แปลว่าห้ามเรียกขั้นนั้น"""
    def chat(_cfg, _messages):
        yield "text", reply
        yield "done", {}

    with tempfile.TemporaryDirectory() as d, patch.object(rc, "DATA", Path(d)), patch.object(
        ask, "retrieve_hits", side_effect=forbidden if hits is None else lambda *_: hits
    ), patch.object(rc, "chat_stream", side_effect=forbidden if reply is None else chat):
        events = list(ask.answer_events(CFG, {"meta": {}}, question, history=history))
    shown = "".join(str(v) for k, v in events if k in ("text", "block", "references"))
    return events[-1][1], shown


class ReportedExampleTests(unittest.TestCase):
    def assert_direct(self, question, kind):
        done, _ = run(question)
        self.assertEqual(done["kind"], kind, question)
        self.assertEqual(done["sources"], [], question)
        return done["text"]

    def test_arithmetic_needs_no_search(self):
        self.assertIn("= 2", self.assert_direct("1+1 ได้หรอ", "arithmetic"))
        self.assertIn("= 14", self.assert_direct("2+3*4 เท่ากับเท่าไหร่", "arithmetic"))
        self.assertIn("ศูนย์", self.assert_direct("5 หาร 0", "arithmetic"))

    def test_numbers_that_are_not_sums(self):
        for q in ("054-719552", "1/2569", "22-12-2026", "ห้อง 531", "ปวส.1-2 เรียนอะไร", "9**9**9"):
            self.assertIsNone(guard.arithmetic_answer(q), q)

    def test_room_direction_never_becomes_admission_steps(self):
        text = self.assert_direct("วิธีไปเรียนห้อง 531", "no-route")
        self.assertIn("ยังไม่มีข้อมูล", text)
        self.assertIn("ห้อง 531", text)
        self.assertNotIn("สมัคร", text)

    def test_headcounts_and_names_are_never_invented(self):
        for q in ("แต่ละแผนกมีครูกี่คน", "แต่ละแผนกมีกี่คนและชื่ออะไร", "ครูแผนกคอมมีกี่คน"):
            text = self.assert_direct(q, "no-headcount")
            self.assertIn("ยืนยัน", text)
            self.assertNotRegex(text, r"\d+\s*(?:คน|ท่าน)")

    def test_gibberish_asks_to_retype(self):
        for q in ("ฟหก", "ฟหกด", "asdfgh", "?????", "กกกกก"):
            self.assertIn("พิมพ์คำถามใหม่", self.assert_direct(q, "unclear"))

    def test_short_real_words_are_not_gibberish(self):
        for q in ("กยศ", "ปวส", "ค่าเทอม", "ชมรม", "สาว", "rms", "ห้องสมุด", "ศธ.02", "เกรด"):
            self.assertFalse(guard.is_gibberish(q), q)

    def test_safety_still_comes_first(self):
        done, _ = run("ฟหก", history=[("อยากตาย", "ตอบ")])
        self.assertEqual(done["kind"], "safety-followup")


class EvidenceGateTests(unittest.TestCase):
    def test_similar_but_off_topic_hit_is_not_evidence(self):
        done, shown = run("มีชมรมอะไรบ้าง", hits=[ADMISSION])
        self.assertEqual(done["kind"], "unverified")
        self.assertEqual(done["sources"], [])
        self.assertNotIn("admission.vec.go.th", shown)

    def test_only_on_topic_hits_are_cited(self):
        club = (0.5, {"url": "https://school.example/club", "label": "", "text": "ชมรมวิชาชีพ"})
        done, _ = run("มีชมรมอะไรบ้าง", hits=[ADMISSION, club], reply="มีชมรมวิชาชีพ [1]")
        self.assertEqual([s["url"] for s in done["sources"]], ["https://school.example/club"])

    def test_on_topic_but_low_score_is_not_evidence(self):
        done, _ = run("มีชมรมอะไรบ้าง", hits=[(0.1, {"url": "u", "text": "ชมรม"})])
        self.assertEqual(done["sources"], [])

    def test_invented_quantity_is_rejected(self):
        club = (0.9, {"url": "https://school.example/club", "text": "ชมรมวิชาชีพ"})
        done, shown = run("มีชมรมอะไรบ้าง", hits=[club], reply="มีสมาชิก 45 คน [1]")
        self.assertEqual(done["kind"], "rejected")
        self.assertNotIn("45", shown)
        self.assertNotIn("school.example", shown)

    def test_quantity_present_in_evidence_is_kept(self):
        club = (0.9, {"url": "https://school.example/club", "text": "ชมรมรับสมาชิก ๔๕ คน"})
        done, shown = run("มีชมรมอะไรบ้าง", hits=[club], reply="รับ 45 คน [1]")
        self.assertEqual(done["kind"], "rag")
        self.assertIn("45 คน", shown)

    def test_chinese_mixed_answer_is_rejected(self):
        club = (0.9, {"url": "https://school.example/club", "text": "ชมรม"})
        done, shown = run("มีชมรมอะไรบ้าง", hits=[club], reply="มีชมรม 学校 ครับ")
        self.assertEqual(done["kind"], "rejected")
        self.assertNotIn("学", shown)
        self.assertEqual(done["sources"], [])

    def test_timings_are_reported(self):
        done, _ = run("มีชมรมอะไรบ้าง", hits=[(0.9, {"url": "u", "text": "ชมรม"})], reply="มี")
        self.assertLessEqual({"retrieval", "generation"}, set(done["timings"]))

    def test_retrieval_records_embedding_and_search_time(self):
        cfg = {"school_name": "x", "top_k": 1}
        with patch.object(rc, "embed_texts", return_value=[[1.0]]), patch.object(rc, "search_many", side_effect=lambda _i, vecs, *a, **k: [[] for _ in vecs]):
            hits = ask.retrieve_hits(cfg, {"meta": {"dim": 1}}, "ชมรม")
        self.assertEqual(set(hits.timings), {"queries", "embed", "search"})


class FalsePositiveGuardTests(unittest.TestCase):
    def test_typo_from_real_log_still_matches_admission_evidence(self):
        self.assertTrue(relevance.is_relevant("วิธีสมัครเียน", ADMISSION[1]))

    def test_non_route_questions_mentioning_rooms(self):
        for q in ("ปวช.1 ห้อง 2 ตารางสอบอยู่ไหน", "ห้อง 3 ดูเกรดที่ไหน", "งานอาคารสถานที่ติดต่อยังไง"):
            self.assertNotEqual(guard.unavailable_answer(q)[1], "no-route", q)


class MergeSourceTests(unittest.TestCase):
    def test_same_url_merged_without_losing_text_and_other_urls_kept(self):
        hits = [(0.6, {"url": "https://a/p?id=1", "text": "ก"}), (0.8, {"url": "https://a/p?id=1", "text": "ข"}),
                (0.5, {"url": "https://a/p?id=2", "text": "ค"})]
        merged = relevance.merge_by_url(hits)
        self.assertEqual([c["url"] for _, c in merged], ["https://a/p?id=1", "https://a/p?id=2"])
        self.assertEqual(merged[0], (0.8, {"url": "https://a/p?id=1", "text": "ก\nข"}))
        self.assertEqual(hits[0][1]["text"], "ก")  # ไม่แก้ดัชนีต้นฉบับ


if __name__ == "__main__":
    unittest.main()

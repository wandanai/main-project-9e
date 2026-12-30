import io
import random
import tempfile
import unittest
from array import array
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import ask
import rag_common as rc

CFG = {
    "school_name": "วิทยาลัยเทคนิคน่าน",
    "chat_model": "qwen2.5:3b",
    "embed_model": "bge-m3",
    "no_answer_text": "ยังยืนยันข้อมูลเฉพาะไม่ได้",
    "num_ctx": 4096,
    "min_score": 0.36,
}


class ConversationMemoryTests(unittest.TestCase):
    def test_clean_history_keeps_recent_turns_and_drops_source_lists(self):
        raw = [(f"คำถาม {i}", f"คำตอบ {i}\n\n{ask.SOURCES_MARKER}\n[1] https://x.test") for i in range(6)]
        cleaned = ask.clean_history(raw)
        self.assertEqual(len(cleaned), ask.HISTORY_TURNS)
        self.assertEqual(cleaned[-1], ("คำถาม 5", "คำตอบ 5"))
        self.assertNotIn("https://x.test", cleaned[-1][1])

    def test_clean_history_ignores_malformed_items_and_truncates(self):
        cleaned = ask.clean_history([None, ("q",), (1, 2), ("ถาม", "ก" * 5000), ("", "ว่าง")])
        self.assertEqual(len(cleaned), 1)
        self.assertEqual(len(cleaned[0][1]), ask.HISTORY_ANSWER_CHARS)

    def test_short_follow_up_borrows_the_previous_question_for_retrieval(self):
        history = [("ล็อกอิน RMS ยังไง", "เปิดที่ https://rms.technicnan.ac.th/")]
        combined = ask.retrieval_question("แล้วถ้าลืมรหัสล่ะ", history)
        self.assertIn("RMS", combined)
        self.assertIn("ลืมรหัส", combined)

    def test_standalone_or_first_question_is_left_unchanged(self):
        history = [("ล็อกอิน RMS ยังไง", "คำตอบ")]
        long_q = "ช่วยอธิบายขั้นตอนการสมัครเรียนระดับ ปวส สำหรับผู้ที่จบ ปวช มาแล้วอย่างละเอียดทุกขั้นตอน"
        self.assertEqual(ask.retrieval_question(long_q, history), long_q)
        self.assertEqual(ask.retrieval_question("แล้วถ้าลืมรหัสล่ะ", []), "แล้วถ้าลืมรหัสล่ะ")

    def test_history_goes_between_system_prompt_and_final_question(self):
        msgs = ask.build_messages(CFG, [], "แล้วเรื่องค่าเทอมล่ะ", history=[("ถามก่อนหน้า", "ตอบก่อนหน้า")])
        self.assertEqual([m["role"] for m in msgs], ["system", "user", "user"])
        self.assertIn("ถามก่อนหน้า", msgs[1]["content"])
        self.assertIn("แล้วเรื่องค่าเทอมล่ะ", msgs[2]["content"])
        self.assertIn("คำถามก่อนหน้าเป็นเพียงบริบท", msgs[0]["content"])

    def test_build_messages_without_history_matches_old_shape(self):
        msgs = ask.build_messages(CFG, [], "คำถาม")
        self.assertEqual([m["role"] for m in msgs], ["system", "user"])
        self.assertNotIn("assistant", [m["role"] for m in msgs])

    def test_follow_up_retrieval_uses_combined_question(self):
        seen = {}

        def fake_retrieve(_cfg, _index, question):
            seen["q"] = question
            return []

        def fake_chat(_cfg, _messages):
            yield "text", "ครับ"
            yield "done", {}

        with tempfile.TemporaryDirectory() as d, patch.object(rc, "DATA", Path(d)), patch.object(
            ask, "retrieve_hits", side_effect=fake_retrieve
        ), patch.object(ask.rc, "chat_stream", side_effect=fake_chat):
            list(ask.answer_events(CFG, {"meta": {}}, "แล้วถ้าใช้บนมือถือไม่ได้ล่ะ", history=[("ล็อกอิน RMS ยังไง", "ตอบ")]))
        self.assertIn("RMS", seen["q"])


class EventGeneratorTests(unittest.TestCase):
    def test_direct_route_emits_block_then_done_and_cli_output_matches(self):
        with tempfile.TemporaryDirectory() as d, patch.object(rc, "DATA", Path(d)):
            kinds = [k for k, _ in ask.answer_events(CFG, None, "ดูผลการเรียนอยู่ตรงไหน")]
            out = io.StringIO()
            with redirect_stdout(out):
                text = ask.answer(CFG, None, "ดูผลการเรียนอยู่ตรงไหน")
        self.assertEqual(kinds, ["block", "done"])
        self.assertEqual(out.getvalue().strip(), text.strip())

    def test_supported_answer_emits_structured_sources(self):
        hits = [(0.7, {"url": "https://school.example/a", "label": "รับสมัคร", "text": "x", "system": "general"})]

        def fake_chat(_cfg, _messages):
            yield "text", "ตอบ [1]"
            yield "done", {}

        with tempfile.TemporaryDirectory() as d, patch.object(rc, "DATA", Path(d)), patch.object(
            ask, "retrieve_hits", return_value=hits
        ), patch.object(ask.rc, "chat_stream", side_effect=fake_chat):
            events = list(ask.answer_events(CFG, {"meta": {}}, "รับสมัครเมื่อไร"))
        sources = next(v for k, v in events if k == "sources")
        self.assertEqual(sources[0]["url"], "https://school.example/a")
        self.assertEqual(events[-1][1]["kind"], "rag")


class SearchEquivalenceTests(unittest.TestCase):
    def test_numpy_and_pure_python_rank_identically(self):
        if rc._np is None:
            self.skipTest("ไม่มี numpy")
        rng = random.Random(7)
        dim, count = 16, 60
        vectors, chunks = array("f"), []
        for i in range(count):
            vec = rc.normalize([rng.uniform(-1, 1) for _ in range(dim)])
            vectors.extend(vec)
            chunks.append({"url": f"https://s.test/{i}", "text": f"หน้า {i} สมัครเรียน", "kind": "web"})
        query = rc.normalize([rng.uniform(-1, 1) for _ in range(dim)])
        index = {"meta": {"dim": dim, "count": count}, "vectors": vectors, "chunks": chunks}

        fast = rc.search(index, query, 5, "สมัครเรียน")
        with patch.object(rc, "_np", None):
            slow = rc.search(index, query, 5, "สมัครเรียน")
        self.assertEqual([c["url"] for _, c in fast], [c["url"] for _, c in slow])
        for (a, _), (b, _) in zip(fast, slow):
            self.assertAlmostEqual(a, b, places=5)


if __name__ == "__main__":
    unittest.main()

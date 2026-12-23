import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import ask
import rag_common as rc


class FakeResponse:
    def __init__(self, payload=None, lines=(), status_code=200, text=""):
        self.status_code = status_code
        self.text = text
        self._payload = payload or {}
        self._lines = list(lines)

    def json(self):
        return self._payload

    def iter_lines(self):
        return iter(self._lines)


class RetrievalAndMemoryTests(unittest.TestCase):
    def test_source_systems_are_categorized_by_domain(self):
        self.assertEqual(rc.system_for_url("https://rms.technicnan.ac.th/"), "rms")
        self.assertEqual(rc.system_for_url("https://std2018.vec.go.th/"), "std02")
        self.assertEqual(rc.system_for_url("https://nan.vlcloud.net/"), "library")
        self.assertEqual(rc.system_for_url("https://admission.vec.go.th/"), "admission")
        self.assertEqual(
            rc.system_for_url("https://www.sites.google.com/view/technicnan-studentloan64/"),
            "studentloan",
        )

    def test_fuzzy_normalization_preserves_english_words(self):
        self.assertEqual(ask.compact_navigation_question("Course Outline"), "courseoutline")
        self.assertIsNotNone(ask.match_fast_faq("อยากดู   Course  Outline ต้องเข้าเมนูไหน"))

    def test_fuzzy_lookup_uses_precomputed_length_buckets(self):
        self.assertTrue(ask.FAST_FAQ_FUZZY_INDEX)
        self.assertTrue(all(isinstance(length, int) for length in ask.FAST_FAQ_FUZZY_INDEX))
        self.assertEqual(ask.match_fast_faq("อยากดูผมการเรียนต้องเข้าเมนูไหน"), (False, "ผลการเรียน"))

    def test_verified_navigation_answers_without_a_built_index(self):
        cfg = {
            "school_name": "วิทยาลัยเทคนิคน่าน",
            "chat_model": "qwen2.5:3b",
            "no_answer_text": "ยังยืนยันข้อมูลเฉพาะไม่ได้",
        }
        with tempfile.TemporaryDirectory() as directory, patch.object(rc, "DATA", Path(directory)), redirect_stdout(io.StringIO()):
            result = ask.answer(cfg, None, "ดูผลการเรียนอยู่ตรงไหน")
        self.assertIn("บริการนักเรียน Online", result)
        self.assertIn("ผลการเรียน", result)

    def test_cli_allows_verified_routes_before_index_creation(self):
        cfg = {
            "school_name": "วิทยาลัยเทคนิคน่าน",
            "chat_model": "qwen2.5:3b",
            "no_answer_text": "ยังยืนยันข้อมูลเฉพาะไม่ได้",
        }
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as directory, patch.object(rc, "DATA", Path(directory)), patch.object(
            ask.rc, "load_rag_config", return_value=cfg
        ), patch.object(ask.rc, "load_index", return_value=None), patch.object(
            ask, "redact_existing_log"
        ), patch("sys.argv", ["ask.py", "ดูผลการเรียนอยู่ตรงไหน"]), redirect_stdout(output):
            ask.main()
        self.assertIn("บริการนักเรียน Online", output.getvalue())
        self.assertIn("ผลการเรียน", output.getvalue())

    def test_cli_keeps_verified_routes_available_when_index_is_corrupt(self):
        cfg = {
            "school_name": "วิทยาลัยเทคนิคน่าน",
            "chat_model": "qwen2.5:3b",
            "no_answer_text": "ยังยืนยันข้อมูลเฉพาะไม่ได้",
        }
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as directory, patch.object(rc, "DATA", Path(directory)), patch.object(
            ask.rc, "load_rag_config", return_value=cfg
        ), patch.object(ask.rc, "load_index", side_effect=rc.OllamaError("index damaged")), patch.object(
            ask, "redact_existing_log"
        ), patch("sys.argv", ["ask.py", "ดูผลการเรียนอยู่ตรงไหน"]), redirect_stdout(output):
            ask.main()
        self.assertIn("คำเตือน", output.getvalue())
        self.assertIn("บริการนักเรียน Online", output.getvalue())

    def test_low_evidence_uses_cautious_general_guidance_instead_of_stopping(self):
        cfg = {
            "school_name": "วิทยาลัยเทคนิคน่าน",
            "chat_model": "qwen2.5:3b",
            "no_answer_text": "ยังยืนยันข้อมูลเฉพาะไม่ได้",
            "num_ctx": 4096,
            "min_score": 0.36,
        }
        seen = {}

        def fake_chat_stream(_cfg, messages):
            seen["messages"] = messages
            yield "text", "แนวทางทั่วไปที่ยังไม่ได้ยืนยัน: ตรวจว่าระบบเปิดได้ แล้วลองล้าง cache ของเบราว์เซอร์"
            yield "done", {"eval_count": 10, "eval_duration": 1_000_000_000}

        with tempfile.TemporaryDirectory() as directory, patch.object(rc, "DATA", Path(directory)), patch.object(
            ask, "retrieve_hits", return_value=[]
        ), patch.object(ask.rc, "chat_stream", side_effect=fake_chat_stream), redirect_stdout(io.StringIO()):
            result = ask.answer(cfg, {"meta": {}}, "ทำไมหน้าเว็บถึงเปิดไม่ได้")

        self.assertIn("แนวทางทั่วไป", result)
        self.assertIn("อย่าตอบด้วยคำว่าไม่รู้เพียงอย่างเดียว", seen["messages"][0]["content"])
        self.assertIn("ไม่มีข้อมูลอ้างอิงที่ผ่านเกณฑ์", seen["messages"][1]["content"])

    def test_low_score_chunks_are_not_presented_as_evidence(self):
        cfg = {
            "school_name": "วิทยาลัยเทคนิคน่าน",
            "chat_model": "qwen2.5:3b",
            "no_answer_text": "ยังยืนยันข้อมูลเฉพาะไม่ได้",
            "num_ctx": 4096,
            "min_score": 0.36,
        }
        seen = {}
        low_score_chunk = {"url": "https://example.test/", "label": "ไม่เกี่ยวข้อง", "text": "UNTRUSTED_LOW_SCORE_TEXT", "system": "general"}

        def fake_chat_stream(_cfg, messages):
            seen["messages"] = messages
            yield "text", "ขอรายละเอียดเพิ่มอีกหนึ่งข้อครับ"
            yield "done", {}

        with tempfile.TemporaryDirectory() as directory, patch.object(rc, "DATA", Path(directory)), patch.object(
            ask, "retrieve_hits", return_value=[(0.1, low_score_chunk)]
        ), patch.object(ask.rc, "chat_stream", side_effect=fake_chat_stream), redirect_stdout(io.StringIO()):
            result = ask.answer(cfg, {"meta": {}}, "คำถามที่ยังค้นไม่เจอ")

        self.assertNotIn("messages", seen)  # หลักฐานไม่พอ: ไม่เรียกโมเดลให้เดา
        self.assertIn("ยืนยันข้อมูลเรื่องนี้ไม่ได้", result)
        self.assertNotIn("example.test", result)

    def test_no_log_option_skips_rag_answer_logging(self):
        cfg = {
            "school_name": "วิทยาลัยเทคนิคน่าน",
            "chat_model": "qwen2.5:3b",
            "no_answer_text": "ยังยืนยันข้อมูลเฉพาะไม่ได้",
            "num_ctx": 4096,
            "min_score": 0.36,
        }
        hits = [(0.72, {"url": "https://school.example/", "label": "ข้อมูล", "text": "หลักฐาน", "system": "general"})]

        def fake_chat_stream(_cfg, _messages):
            yield "text", "คำตอบจากหลักฐาน"
            yield "done", {}

        with tempfile.TemporaryDirectory() as directory, patch.object(rc, "DATA", Path(directory)), patch.object(
            ask, "retrieve_hits", return_value=hits
        ), patch.object(ask.rc, "chat_stream", side_effect=fake_chat_stream), redirect_stdout(io.StringIO()):
            list(ask.answer_events(cfg, {"meta": {}}, "คำถามทดสอบ", log_enabled=False))
            self.assertFalse((Path(directory) / "ask_log.txt").exists())

    def test_supported_answers_always_show_numbered_source_urls(self):
        cfg = {
            "school_name": "วิทยาลัยเทคนิคน่าน",
            "chat_model": "qwen2.5:3b",
            "no_answer_text": "ยังยืนยันข้อมูลเฉพาะไม่ได้",
            "num_ctx": 4096,
            "min_score": 0.36,
        }
        hits = [
            (0.72, {"url": "https://school.example/admissions", "label": "รับสมัคร", "text": "หลักฐาน 1", "system": "general"}),
            (0.61, {"url": "https://school.example/calendar", "label": "กำหนดการรับสมัคร", "text": "หลักฐาน 2", "system": "general"}),
        ]
        output = io.StringIO()

        def fake_chat_stream(_cfg, _messages):
            yield "text", "ข้อมูลตามแหล่งอ้างอิง [1]"
            yield "done", {}

        with tempfile.TemporaryDirectory() as directory, patch.object(rc, "DATA", Path(directory)), patch.object(
            ask, "retrieve_hits", return_value=hits
        ), patch.object(ask.rc, "chat_stream", side_effect=fake_chat_stream), redirect_stdout(output):
            result = ask.answer(cfg, {"meta": {}}, "รับสมัครเมื่อไร")

        self.assertIn("แหล่งข้อมูลที่ใช้:", output.getvalue())
        self.assertIn("[1] https://school.example/admissions", output.getvalue())
        self.assertIn("[2] https://school.example/calendar", output.getvalue())
        self.assertIn("[1] https://school.example/admissions", result)

    def test_embed_requests_use_small_batches_and_unload_after_final_batch(self):
        cfg = {"embed_model": "bge-m3", "embed_batch_size": 2, "embed_keep_alive": "5m"}
        requests = []

        def fake_call(_cfg, path, body, stream=False):
            requests.append((path, body, stream))
            return FakeResponse({"embeddings": [[1.0, 0.0] for _ in body["input"]]})

        with patch.object(rc, "_call", side_effect=fake_call):
            vectors = rc.embed_texts(cfg, ["one", "two", "three", "four", "five"])

        self.assertEqual(len(vectors), 5)
        self.assertEqual([len(body["input"]) for _, body, _ in requests], [2, 2, 1])
        self.assertEqual([body["keep_alive"] for _, body, _ in requests], ["5m", "5m", 0])

    def test_legacy_embedding_endpoint_only_unloads_after_final_text(self):
        cfg = {"embed_model": "bge-m3", "embed_batch_size": 2, "embed_keep_alive": "5m"}
        requests = []

        def fake_call(_cfg, path, body, stream=False):
            requests.append((path, body))
            if path == "/api/embed":
                return FakeResponse(status_code=404, text="route not found")
            return FakeResponse({"embedding": [1.0, 0.0]})

        with patch.object(rc, "_call", side_effect=fake_call):
            vectors = rc.embed_texts(cfg, ["one", "two", "three"])

        self.assertEqual(len(vectors), 3)
        self.assertEqual(
            [(path, body["keep_alive"]) for path, body in requests],
            [("/api/embed", "5m"), ("/api/embeddings", "5m"),
             ("/api/embeddings", "5m"), ("/api/embeddings", 0)],
        )

    def test_index_roundtrip_uses_versioned_complete_artifacts(self):
        chunk = {"url": "https://school.example/", "text": "verified content", "system": "general"}
        with tempfile.TemporaryDirectory() as directory, patch.object(rc, "INDEX", Path(directory) / "index"):
            rc.save_index([chunk], [[1.0, 0.0]], {"embed_model": "test-embed"})
            loaded = rc.load_index()
            self.assertEqual(loaded["chunks"], [chunk])
            self.assertEqual(len(loaded["vectors"]), 2)
            self.assertTrue(loaded["meta"]["vectors_file"].startswith("vectors-"))

    def test_truncated_index_fails_with_rebuild_guidance(self):
        chunk = {"url": "https://school.example/", "text": "verified content"}
        with tempfile.TemporaryDirectory() as directory, patch.object(rc, "INDEX", Path(directory) / "index"):
            rc.save_index([chunk], [[1.0, 0.0]], {"embed_model": "test-embed"})
            vector_path = rc.INDEX / rc.load_index()["meta"]["vectors_file"]
            vector_path.write_bytes(bytes(1))
            with self.assertRaisesRegex(rc.OllamaError, "สร้างใหม่"):
                rc.load_index()

    def test_query_expansion_does_not_inflate_confidence_by_repetition(self):
        cfg = {
            "embed_model": "bge-m3",
            "query_expansions": [{"when": "คำถาม", "queries": ["{question}", "คำถามทั่วไป {school}"]}],
            "school_name": "วิทยาลัยเทคนิคน่าน",
            "top_k": 1,
            "candidate_k": 2,
            "knowledge_bonus": 0.0,
        }
        chunk = {"url": "https://school.example/", "text": "เนื้อหาทั่วไป", "system": "general"}
        index = {"meta": {"dim": 1}}
        with patch.object(rc, "embed_texts", side_effect=lambda _cfg, qs: [[1.0] for _ in qs]), patch.object(
            rc, "search_many", side_effect=lambda _i, vecs, *a, **k: [[(0.35, chunk)] for _ in vecs]
        ):
            hits = ask.retrieve_hits(cfg, index, "คำถามเกี่ยวกับโรงเรียน")
        self.assertEqual(hits, [(0.35, chunk)])

    def test_query_embedding_dimension_must_match_existing_index(self):
        cfg = {
            "embed_model": "bge-m3",
            "query_expansions": [],
            "school_name": "วิทยาลัยเทคนิคน่าน",
            "top_k": 1,
            "candidate_k": 2,
        }
        index = {"meta": {"dim": 3}, "chunks": [], "vectors": []}
        with patch.object(rc, "embed_texts", return_value=[[1.0, 0.0]]), \
                self.assertRaisesRegex(rc.OllamaError, "มิติ embedding"):
            ask.retrieve_hits(cfg, index, "คำถามทดสอบ")

    def test_chat_unloads_model_and_respects_reduced_context(self):
        cfg = {
            "chat_model": "qwen2.5:3b",
            "temperature": 0.1,
            "repeat_penalty": 1.1,
            "max_answer_tokens": 320,
            "num_ctx": 4096,
        }
        captured = {}

        def fake_call(_cfg, path, body, stream=False):
            captured.update(path=path, body=body, stream=stream)
            return FakeResponse(lines=[json.dumps({"message": {"content": "ok"}, "done": True}).encode()])

        with patch.object(rc, "_call", side_effect=fake_call):
            output = list(rc.chat_stream(cfg, [{"role": "user", "content": "test"}]))

        self.assertEqual(captured["body"]["keep_alive"], 0)
        self.assertEqual(captured["body"]["options"]["num_ctx"], 4096)
        self.assertEqual(output[0], ("text", "ok"))


if __name__ == "__main__":
    unittest.main()

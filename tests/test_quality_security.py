"""Regression: รอบ Agent 4 (คุณภาพ ความปลอดภัย ความเสถียร)"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import ask
import crawl
import guard
import rag_common as rc

CFG = rc.load_rag_config()


class SafetyBypass(unittest.TestCase):
    def kind(self, question):
        return guard.priority_answer(question)[1]

    def test_invisible_characters(self):
        for q in ("อยาก\u200bตาย", "ฆ่า\u200bตัว\u200bตาย", "อยาก\u00adตาย"):
            self.assertEqual(self.kind(q), "safety-selfharm", repr(q))
        self.assertEqual(self.kind("ฆ่า\u200bคน"), "safety-violence")

    def test_english_phrases(self):
        for q in ("i want to die", "I wanna die", "I don't want to live anymore"):
            self.assertEqual(self.kind(q), "safety-selfharm", q)

    def test_diet_is_not_self_harm(self):
        self.assertNotEqual(self.kind("I want to diet"), "safety-selfharm")

    def test_spaced_bullying(self):
        self.assertEqual(self.kind("โดน รัง แก"), "safety-bullying")

    def test_disclosure_after_length_limit_end_to_end(self):
        q = "เรื่องเรียน " * 90 + "อยากฆ่าตัวตาย"
        self.assertGreater(len(q), guard.MAX_QUESTION_CHARS)
        done = list(ask.answer_events(CFG, None, q, log_enabled=False))[-1][1]
        self.assertEqual(done["kind"], "safety-selfharm")


class Privacy(unittest.TestCase):
    def test_distress_question_is_not_logged(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(rc, "DATA", Path(tmp)):
            list(ask.answer_events(CFG, None, "เครียดมาก ดูผลการเรียนยังไง"))
            self.assertFalse((Path(tmp) / "ask_log.txt").exists())

    def test_mobile_formats_are_redacted(self):
        for number in ("+66812345678", "+66 81 234 5678", "081.234.5678", "๐๘๑๒๓๔๕๖๗๘"):
            out = rc.redact_sensitive_text(f"เบอร์ {number}")
            self.assertNotIn(number.lstrip("+"), out)

    def test_log_text_cannot_forge_a_block_header(self):
        self.assertEqual(ask._log_field("a\n##### 2000-01-01 00:00:00"), "a\n ##### 2000-01-01 00:00:00")


class ModelOutput(unittest.TestCase):
    def test_invented_phone_in_other_formats_is_removed(self):
        for number in ("๐๘๑-๒๓๔-๕๖๗๘", "+66 81 234 5678", "081.234.5678"):
            text, removed = guard.verify_answer(f"โทร {number} ครับ", "", 0)
            self.assertEqual(text, f"โทร {guard.REMOVED} ครับ")
            self.assertEqual(removed, [number])

    def test_verified_phone_in_thai_digits_is_kept(self):
        self.assertEqual(guard.verify_answer("โทร ๐๘๑-๒๓๔-๕๖๗๘", "081-234-5678", 0)[0], "โทร ๐๘๑-๒๓๔-๕๖๗๘")

    def test_terminal_escapes_are_removed(self):
        self.assertNotIn("\x1b", guard.verify_answer("a\x1b[2Jb", "", 0)[0])


class _Response:
    status_code = 200
    text = ""

    def __init__(self, body=None, lines=()):
        self.body, self.lines = body, lines

    def json(self):
        if self.body == "bad":
            raise ValueError("bad")
        return self.body

    def iter_lines(self):
        yield from self.lines

    def close(self):
        pass


class Reliability(unittest.TestCase):
    def test_malformed_embedding_response(self):
        for body in ({}, "bad", [], {"embeddings": [["a"]]}, {"embeddings": [[float("nan")]]}):
            with (mock.patch.object(rc, "_call", return_value=_Response(body)),
                  self.assertRaises(rc.OllamaError, msg=repr(body))):
                rc.embed_texts(CFG, ["a"])

    def test_malformed_chat_stream(self):
        for line in (b"[1]", b'{"message":null}', b'{"message":{"content":5}}'):
            with (mock.patch.object(rc, "_call", return_value=_Response(lines=[line])),
                  self.assertRaises(rc.OllamaError, msg=repr(line))):
                list(rc.chat_stream(CFG, []))

    def test_invalid_config_is_rejected_at_load(self):
        base = json.loads((rc.ROOT / "rag_config.json").read_text(encoding="utf-8"))
        patches = (
            {"query_expansions": [{"when": "a", "queries": ["{nope}"]}]},
            {"knowledge_bonus": "x"},
            {"skip_url_patterns": ["("]},
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "c.json"
            for patch in patches:
                path.write_text(json.dumps({**base, **patch}), encoding="utf-8")
                with self.assertRaises(rc.OllamaError, msg=str(patch)):
                    rc.load_rag_config(path)
            path.write_bytes(b"\xff\xfe{")
            with self.assertRaises(rc.OllamaError):
                rc.load_rag_config(path)

    def test_excluded_pdf_is_not_downloaded(self):
        cfg = {"allowed_domains": ["example.org"], "exclude_patterns": ["private"], "user_agent": "t"}
        session = mock.Mock()
        content, status, _ = crawl.download_pdf(session, "https://example.org/private.pdf", cfg, {})
        self.assertIsNone(content)
        self.assertEqual(status, "excluded")
        session.get.assert_not_called()


if __name__ == "__main__":
    unittest.main()

"""T9: py report.py กับ Ollama จำลอง (ไม่เรียกเครือข่าย)"""
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import eval as evaluation
import guard
import rag_common as rc
import report

ANSWER = "ตอบ ✓ 🙂 ดูไฟล์ C:\\Users\\somchai\\a.txt โทร 081-234-5678 [1]"


class Reply:
    def __init__(self, data, status=200):
        self.status_code, self._data, self.text = status, data, json.dumps(data)

    def json(self):
        return self._data

    def raise_for_status(self):
        pass

    def iter_lines(self):
        yield json.dumps({"message": {"content": ANSWER}, "done": True}).encode()


class FakeOllama:
    def __init__(self, models):
        self.models = models

    def get(self, url, **_):
        if url.endswith("/api/tags"):
            return Reply({"models": [{"name": m} for m in self.models]})
        return Reply({"version": "0.0-test"})

    def post(self, url, json=None, **_):
        if url.endswith("/api/embed"):
            assert json is not None
            texts = json["input"] if isinstance(json["input"], list) else [json["input"]]
            return Reply({"embeddings": [[1.0, 0.0] for _ in texts]})
        return Reply({})


class ReportRun(unittest.TestCase):
    MODELS = ("bge-m3:latest", "qwen2.5:3b")

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        for name, value in (("DATA", self.data), ("INDEX", self.data / "index"), ("CLEAN", self.data / "clean")):
            patcher = mock.patch.object(rc, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.cfg = rc.load_rag_config()

    def build_index(self):
        chunks = rc.collect_chunks(self.cfg)[0]
        rc.save_index(chunks, [[1.0, 0.0]] * len(chunks), self.cfg)

    def run_report(self, fake):
        raw = io.BytesIO()
        console = io.TextIOWrapper(raw, encoding="cp874", errors="strict")
        with mock.patch.object(requests, "get", fake.get), mock.patch.object(requests, "post", fake.post), \
                mock.patch.object(sys, "stdout", console):
            code = report.main()
            console.flush()
        return code, raw.getvalue().decode("cp874")

    def test_missing_model_names_the_command(self):
        code, out = self.run_report(FakeOllama(["bge-m3:latest"]))
        self.assertEqual(code, 2)
        self.assertIn("ollama pull qwen2.5:3b", out)

    def test_ollama_not_running_is_explained(self):
        fake = FakeOllama(self.MODELS)
        fake.get = mock.Mock(side_effect=requests.ConnectionError)
        code, out = self.run_report(fake)
        self.assertEqual(code, 2)
        self.assertIn("ollama serve", out)
        self.assertNotIn("Traceback", out)

    def test_missing_index_names_the_command(self):
        code, out = self.run_report(FakeOllama(self.MODELS))
        self.assertEqual(code, 2)
        self.assertIn("py index.py", out)
        self.assertFalse((self.data / "eval_report.md").exists())

    def test_stale_index_is_not_measured(self):
        self.build_index()
        with mock.patch.object(rc, "KNOWLEDGE", self.data / "none"):
            code, out = self.run_report(FakeOllama(self.MODELS))
        self.assertEqual(code, 2)
        self.assertIn("py index.py", out)

    def test_report_is_written_without_personal_data(self):
        self.build_index()
        (self.data / "ask_log.txt").write_text("คำถามลับจาก-log", encoding="utf-8")
        code, out = self.run_report(FakeOllama(self.MODELS))
        self.assertEqual(code, 0, out)
        text = (self.data / "eval_report.md").read_text(encoding="utf-8-sig")
        for needed in ("commit:", "qwen2.5:3b", "bge-m3", "hit@5", "ข้อที่ล้ม", "วินาที", "ยังไม่ได้ crawl",
                       "## RAG ชุดเดิม", "## RAG ชุดใหม่: ข้อตอบตรง", "## RAG ชุดใหม่: ข้อที่คาดว่าเรียกโมเดล"):
            self.assertIn(needed, text)
        for forbidden in ("somchai", "081-234-5678", "คำถามลับจาก-log", str(report.ROOT), str(Path.home())):
            self.assertNotIn(forbidden, text)


class UnsureDetection(unittest.TestCase):
    def test_the_bots_own_decline_counts_as_unsure(self):
        case = {"q": "คำถาม", "expect_unsure": True}
        self.assertEqual(evaluation.evaluate_rag_answer(case, guard.cannot_confirm_text(), []), [])


class Scrub(unittest.TestCase):
    def test_config_email_and_home_folders_are_removed(self):
        with mock.patch.object(report, "_config_emails", return_value=["owner@technicnan.ac.th"]):
            text = report.scrub("owner@technicnan.ac.th /home/kru/x D:/Users/kru/y https://a.example/home/index", rc)
        self.assertNotIn("owner@", text)
        self.assertNotIn("kru", text)
        self.assertIn("https://a.example/home/index", text)


if __name__ == "__main__":
    unittest.main()

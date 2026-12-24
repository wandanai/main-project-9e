import json
import tempfile
import unittest
from pathlib import Path

import rag_common as rc


class RagConfigValidationTests(unittest.TestCase):
    def setUp(self):
        self.cfg = rc.load_rag_config()

    def _load_temp(self, cfg):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rag_config.json"
            path.write_text(json.dumps(cfg), encoding="utf-8")
            return rc.load_rag_config(path)

    def test_shipped_config_passes_validation(self):
        self.assertEqual(self.cfg["embed_model"], "bge-m3")

    def test_rejects_missing_required_fields(self):
        cfg = dict(self.cfg)
        cfg.pop("chat_model")
        with self.assertRaises(rc.OllamaError):
            self._load_temp(cfg)

    def test_rejects_invalid_ollama_endpoint(self):
        cfg = dict(self.cfg)
        cfg["ollama_url"] = "file:///etc/passwd"
        with self.assertRaises(rc.OllamaError):
            self._load_temp(cfg)

    def test_rejects_candidate_pool_smaller_than_top_k(self):
        cfg = dict(self.cfg)
        cfg["candidate_k"] = cfg["top_k"] - 1
        with self.assertRaises(rc.OllamaError):
            self._load_temp(cfg)

    def test_normalizes_trailing_slash_on_ollama_url(self):
        cfg = dict(self.cfg)
        cfg["ollama_url"] = "http://localhost:11434/"
        self.assertEqual(self._load_temp(cfg)["ollama_url"], "http://localhost:11434")

    def test_rejects_invalid_context_budget(self):
        cfg = dict(self.cfg)
        cfg["max_context_chars"] = 10
        with self.assertRaises(rc.OllamaError):
            self._load_temp(cfg)

    def test_rejects_invalid_query_expansion_regex(self):
        cfg = dict(self.cfg)
        cfg["query_expansions"] = [{"when": "[", "queries": ["{question}"]}]
        with self.assertRaises(rc.OllamaError):
            self._load_temp(cfg)


if __name__ == "__main__":
    unittest.main()

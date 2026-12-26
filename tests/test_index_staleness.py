"""ตรวจดัชนีล้าสมัย (T3)"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import rag_common as rc

CFG = rc.load_rag_config()


class Staleness(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.knowledge, self.clean = root / "knowledge", root / "clean"
        self.knowledge.mkdir()
        self.clean.mkdir()
        (self.knowledge / "a.md").write_text("# หัวข้อ\nเนื้อหาเดิม", encoding="utf-8")
        for name, value in (("KNOWLEDGE", self.knowledge), ("CLEAN", self.clean), ("INDEX", root / "index")):
            patcher = mock.patch.object(rc, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        chunks = rc.collect_chunks(CFG)[0]
        rc.save_index(chunks, [[1.0, 0.0]] * len(chunks), CFG)

    def warning(self, cfg=CFG):
        return rc.index_staleness(rc.load_index()["meta"], cfg)

    def test_matching_index_has_no_warning(self):
        self.assertIsNone(self.warning())

    def test_changed_knowledge(self):
        (self.knowledge / "a.md").write_text("# หัวข้อ\nเนื้อหาใหม่", encoding="utf-8")
        self.assertIn("py index.py", self.warning())

    def test_new_crawled_page(self):
        page = {"url": "https://school.example/", "text": "ข้อความหน้าเว็บใหม่ " * 5}
        (self.clean / "p.json").write_text(json.dumps(page), encoding="utf-8")
        self.assertIn("py index.py", self.warning())

    def test_changed_chunk_settings(self):
        self.assertIn("ตัดท่อน", self.warning({**CFG, "chunk_chars": CFG["chunk_chars"] + 1}))

    def test_index_without_fingerprint_still_loads_with_warning(self):
        path = rc.INDEX / "meta.json"
        meta = json.loads(path.read_text(encoding="utf-8"))
        del meta["fingerprint"], meta["chunking"]
        path.write_text(json.dumps(meta), encoding="utf-8")
        self.assertIn("รุ่นเก่า", self.warning())

    def test_unreadable_source_warns_instead_of_crashing(self):
        (self.clean / "bad.json").write_text("{", encoding="utf-8")
        self.assertIn("ตรวจไม่ได้", self.warning())


if __name__ == "__main__":
    unittest.main()

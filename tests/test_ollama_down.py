import unittest
from unittest import mock

import ask
import rag_common as rc


class OllamaDownTest(unittest.TestCase):
    def test_retrieval_failure_gives_fallback_instead_of_error(self):
        cfg = rc.load_rag_config()
        with mock.patch.object(ask, "retrieve_hits", side_effect=rc.OllamaError("ต่อไม่ได้")):
            events = list(ask.answer_events(cfg, {"meta": {}}, "วิทยาลัยเปิดรับสมัครวันไหน", log_enabled=False))
        done = events[-1]
        self.assertEqual(done[0], "done")
        self.assertIn("ระบบค้นข้อมูลยังไม่พร้อม", done[1]["text"])
        self.assertEqual(done[1]["sources"], [])


if __name__ == "__main__":
    unittest.main()

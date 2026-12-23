"""measure.py ต้องสรุปผลได้ถูก โดยใช้โมเดลและดัชนีจำลอง"""
import unittest
from unittest import mock

import ask
import measure
import rag_common as rc

CFG = rc.load_rag_config()


class Measure(unittest.TestCase):
    def test_report_records_route_tokens_and_overflow(self):
        chunk = {"url": "https://x.test/a", "label": "ชมรม", "text": "ชมรมของวิทยาลัย", "system": "general"}

        def fake_chat(cfg, messages):
            yield "text", "มีข้อมูลชมรมครับ [1]"
            yield "done", {"prompt_eval_count": 4000}

        with mock.patch.object(ask, "retrieve_hits", return_value=[(0.9, chunk)]), \
                mock.patch.object(rc, "chat_stream", fake_chat):
            rows = measure.run(CFG, {}, ["มีชมรมอะไรบ้าง"])
            self.assertIs(rc.chat_stream, fake_chat)  # คืนค่าเดิมหลังวัด
        self.assertEqual((rows[0]["kind"], rows[0]["tokens"], rows[0]["foreign"]), ("rag", 4000, False))
        text = measure.report(CFG, rows, "ปกติ")
        self.assertIn("ใกล้ล้น (>= 3616 tokens): 1", text)
        self.assertIn("https://x.test/a", text)


if __name__ == "__main__":
    unittest.main()

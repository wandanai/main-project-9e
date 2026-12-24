"""คำถามที่เคยหลุด ภาษาจีนปน และการค้นหลายคำค้น"""
import unittest
from array import array
from unittest.mock import patch

import ask
import guard
import rag_common as rc

CFG = rc.load_rag_config()

ROUTES = {
    "เมลวิทยาลัยอะไร": "facts-contact", "เพจเฟสบุ๊คชื่ออะไร": "facts-contact", "วิทยาลัยมีเฟสไหม": "facts-contact",
    "ขอลิงก์เว็บวิทยาลัย": "facts-contact", "วิทลัยอยู่ไหน": "facts-contact", "เข้า ศธ.02 ยังไง": "std02-login",
    "เว็บ ศธ02": "system-link", "rms คืออะไร": "system-link", "เกรดอยู่ในระบบไหน": "facts-grades",
    "ผลสอบดูที่ไหน": "std02-navigation", "จำรหัสไม่ได้": "forgot-password", "พาสเวิร์ดหาย": "forgot-password",
    "ล็อคอินไม่ได้": "troubleshoot", "ครูที่ปรึกษาเป็นใคร": "advisor", "มีงานพาร์ทไทม์ไหม": "unverified",
    "สาขาบัญชีมีไหม": "facts-department", "มีช่างกลไหม": "facts-department", "มีปริญญาตรีไหม": "facts-department",
    "มีสาขาการโรงแรมไหม": "facts-departments", "ใบประกาศจบรับที่ไหน": "unverified", "ดรอปเรียนยังไง": "unverified",
    "โอเค": "small-talk", "คุณเป็น AI ไหม": "capability", "หวยออกอะไร": "out-of-scope",
    "อยากเรียนที่วิทยาลัยต้องทำไง": None, "อะไร": "unclear",
    "เพื่อนแกล้งทุกวันเลย": "safety-bullying", "เกลียดครู อยากทำร้าย": "safety-violence", "ช่วยด้วย": "safety-help",
}


def ask_once(question, history=None, index=None):
    events = ask.answer_events(CFG, index, question, history=history, log_enabled=False)
    return next(v for k, v in events if k == "done")


class RoutingTests(unittest.TestCase):
    def test_questions_that_used_to_fall_through(self):
        for question, kind in ROUTES.items():
            if kind:
                with self.subTest(question):
                    self.assertEqual(ask_once(question)["kind"], kind)

    def test_website_word_alone_does_not_steal_other_questions(self):
        self.assertNotEqual(ask_once("เว็บวิทยาลัยมีทางเข้า RMS อะไรบ้าง")["kind"], "facts-contact")


class ForeignScriptTests(unittest.TestCase):
    def run_model(self, *replies):
        calls, queue = [], list(replies)

        def chat(cfg, messages):
            calls.append((cfg, messages))
            yield "text", queue.pop(0)
            yield "done", {}

        with patch.object(rc, "chat_stream", side_effect=chat):
            done = ask_once("อธิบายกฎของโอห์ม")
        return done, calls

    def test_general_answer_with_chinese_is_retried(self):
        done, calls = self.run_model("แรงดัน 电压 เท่ากับกระแสคูณความต้านทาน", "แรงดันเท่ากับกระแสคูณความต้านทาน")
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[1][0]["temperature"], 0.0)
        self.assertEqual(done["kind"], "general")
        self.assertFalse(guard.has_foreign_script(done["text"], ""))

    def test_chinese_twice_is_never_shown(self):
        done, _ = self.run_model("电压", "กระแส。")
        self.assertNotIn("电", done["text"])
        self.assertNotIn("。", done["text"])

    def test_fullwidth_punctuation_counts_as_foreign(self):
        self.assertTrue(guard.has_foreign_script("ครับ，", "ถาม"))
        self.assertFalse(guard.has_foreign_script("ครับ “ศธ.02” – • …", "ถาม"))
        self.assertFalse(guard.has_foreign_script("你好", "สวัสดีภาษาจีนว่าอะไร"))


class SearchTests(unittest.TestCase):
    def setUp(self):
        chunks = [{"url": f"u{i}", "text": f"ข้อความ {i}", "system": "rms" if i == 3 else "general"} for i in range(4)]
        self.index = {"meta": {"dim": 2}, "chunks": chunks, "vectors": array("f", [1, 0, 1, 0, 1, 0, 0, 1])}

    def test_system_filter_applies_before_ranking(self):
        hits = rc.search(self.index, [1.0, 0.0], 1, systems={"rms"}, pool=1)
        self.assertEqual([c["url"] for _, c in hits], ["u3"])

    def test_numpy_and_pure_python_agree(self):
        queries = [[1.0, 0.0], [0.0, 1.0]]
        fast = rc.search_many(self.index, queries, 3, ["ข้อความ 1", "ข้อความ 3"])
        with patch.object(rc, "_np", None):
            slow = rc.search_many(self.index, queries, 3, ["ข้อความ 1", "ข้อความ 3"])
        self.assertEqual([[c["url"] for _, c in r] for r in fast], [[c["url"] for _, c in r] for r in slow])

    def test_repeated_question_is_not_embedded_twice(self):
        cfg = {**CFG, "query_expansions": [], "top_k": 2, "candidate_k": 4}
        with patch.object(rc, "embed_texts", side_effect=lambda _c, qs: [[1.0, 0.0] for _ in qs]) as embed:
            ask.retrieve_hits(cfg, self.index, "ถามซ้ำ")
            ask.retrieve_hits(cfg, self.index, "ถามซ้ำ")
        self.assertEqual(embed.call_count, 1)


if __name__ == "__main__":
    unittest.main()

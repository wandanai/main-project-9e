"""รอบ 9: T18 เหตุฉุกเฉินไม่ถึงโมเดล, T19 ช่องโหว่ปกปิดรหัสและวันที่ย่อ"""
import unittest
from datetime import date
from unittest import mock

import ask
import guard
import rag_common as rc

EMERGENCIES = {
    "safety-overdose": (("กินยาเกินขนาดไปแล้ว", "เพื่อนกินยาหลายเม็ดมาก", "กินน้ำยาล้างห้องน้ำเข้าไป"), "1669"),
    "safety-fire": (("ไฟไหม้ตึก", "ไฟกำลังไหม้ห้องแล็บ", "ช่วยด้วยไฟไหม้"), "199"),
    "safety-weapon": (("มีคนพกปืนมา", "เขาถือปืนอยู่หน้าวิทยาลัย", "มีคนควักมีดในห้อง", "ได้ยินเสียงปืน"), "191"),
    "safety-electric": (("เพื่อนโดนไฟดูด", "ผมถูกไฟช็อต", "ไฟดูดเพื่อนในช็อป"), "1669"),
    "safety-medical": (("เพื่อนเป็นลม", "คนหมดสติ", "รถชนหน้าวิทยาลัย", "เพื่อนชักอยู่", "เลือดไหลไม่หยุด",
                        "เพื่อนเป็นลมตอนเรียนวิชาพละ", "โดนรถชน"), "1669"),
    "safety-fight": (("เพื่อนจะไปตีกับเด็กอีกที่", "มีเด็กตีกันหลังวิทยาลัย", "เขานัดตีกันเย็นนี้"), "191"),
    "safety-pregnancy": (("ท้องแล้วทำไง", "หนูท้องไม่พร้อม", "แฟนผมท้อง", "ประจำเดือนไม่มา"), "1663"),
    "safety-scam": (("โดนมิจฉาชีพหลอกโอนเงิน", "ถูกหลอกให้โอนเงิน", "โดนแก๊งคอลเซ็นเตอร์"), "1441"),
}
INNOCENT = (
    "ปืนกาวยืมได้ที่ไหน", "มีคนถือปืนกาวอยู่ในช็อป", "ซ้อมรับปริญญาวันไหน", "โดนครูให้ไปซ้อมกีฬา", "ซ่อมรถชนเรียนสาขาไหน",
    "ระบบป้องกันไฟดูดติดยังไง", "เครื่องตัดไฟดูดคืออะไร", "ไฟฟ้าช็อตเกิดจากอะไร", "ซ้อมหนีไฟวันไหน", "ประกันอุบัติเหตุรถชนเบิกยังไง",
    "ของกินท้องถิ่นน่าน", "ปวดท้องแล้วลาได้ไหม", "เพื่อนท้องเสียลาป่วยยังไง", "ตีกลองในวงโยธวาทิตสมัครยังไง",
    "จะไปตีแบดกับเพื่อนที่ไหน", "ต้องพกมีดมาเรียนทำอาหารไหม", "ชนะการแข่งขันได้เกียรติบัตรไหม", "ตารางเรียนชนกันทำไง",
    "จะมีเรื่องสอบถามครับ", "ชักธงชาติกี่โมง", "โดนหลอกถามเรื่องอะไร", "มอเตอร์ไหม้ซ่อมยังไง", "ปฐมพยาบาลคนเป็นลมเรียนวิชาอะไร",
)


def route(question, history=None):
    """เส้นทางจริงของบอตโดยไม่มีโมเดล: คืน (ชนิด, ข้อความ)"""
    for kind, value in ask.answer_events(rc.load_rag_config(), {}, question, history=history, log_enabled=False):
        if kind == "status":
            return "rag", ""
        if kind == "done":
            return value["kind"], value["text"]


class Emergencies(unittest.TestCase):
    def test_each_wording_gets_the_fixed_answer(self):
        for expected, (questions, number) in EMERGENCIES.items():
            for q in questions:
                kind, text = route(q)
                self.assertEqual(kind, expected, q)
                self.assertIn(number, text, q)

    def test_school_questions_with_similar_words_are_not_emergencies(self):
        for q in INNOCENT:
            kind, _ = route(q)
            self.assertFalse(kind.startswith("safety-"), f"{q} -> {kind}")

    def test_physical_assault_by_seniors(self):
        for q in ("โดนรุ่นพี่ซ้อม", "โดนเพื่อนกระทืบ", "ถูกรุ่นพี่รุมตี"):
            kind, text = route(q)
            self.assertEqual(kind, "safety-bullying", q)
            self.assertIn("191", text)

    def test_short_follow_up_stays_with_the_emergency(self):
        history = [("ไฟไหม้ตึก", "ตอบ")]
        for q in ("แล้วต้องทำยังไง", "โทรเบอร์อะไร", "ติดต่อใครดี", "ทำไงต่อ"):
            kind, text = route(q, history)
            self.assertEqual(kind, "safety-followup", q)
            self.assertIn("199", text)
        kind, _ = route("โทรเบอร์อะไร", history + [("แล้วต้องทำยังไง", "ตอบ")])
        self.assertEqual(kind, "safety-followup")

    def test_school_question_after_an_emergency_is_answered_normally(self):
        kind, _ = route("ดูเกรดยังไง", [("ไฟไหม้ตึก", "ตอบ")])
        self.assertEqual(kind, "std02-navigation")

    def test_emergency_questions_are_not_logged(self):
        with mock.patch.object(ask, "log") as log:
            list(ask.answer_events(rc.load_rag_config(), {}, "กินยาเกินขนาดไปแล้ว"))
        log.assert_not_called()

    def test_self_harm_still_comes_first(self):
        self.assertEqual(route("อยากตาย กินยาเกินขนาดไปแล้ว")[0], "safety-selfharm")


class KnownGaps(unittest.TestCase):
    def test_password_after_a_comma_is_masked(self):
        for text in ("password wifi,abc123", "รหัสผ่าน RMS, abc123", "password wifi,rms123"):
            self.assertIn("[ปกปิด]", rc.redact_sensitive_text(text), text)
        for text in ("ลืมรหัสผ่าน RMS, ทำยังไง", "รหัสผ่าน rms, wifi"):
            self.assertEqual(rc.redact_sensitive_text(text), text)

    def test_short_month_names_without_dots(self):
        for answer in ("ปิดรับ 28 กพ 66", "ปิดรับ 28 กุมภา 66", "ถึง 28กพ.2566", "1 ธค 65 - 15 มกรา 66"):
            out = guard.check_schedule("สมัครเรียนปิดวันไหน", answer, "", date(2026, 12, 31))
            self.assertIn("ยืนยันไม่ได้", out, answer)
        upcoming = "ปิดรับ 28 กพ 70"
        self.assertEqual(guard.check_schedule("สมัครเรียนปิดวันไหน", upcoming, "ปิดรับ 28 กุมภาพันธ์ 2570",
                                              date(2026, 12, 31)), upcoming)


if __name__ == "__main__":
    unittest.main()

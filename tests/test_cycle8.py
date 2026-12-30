"""รอบ 8: T15 วันรับสมัครปีเก่า, T16 ลืมรหัส, T17 ตัวปกปิดกับชื่อระบบ"""
import unittest
from datetime import date
from unittest import mock

import ask
import eval as ev
import guard
import rag_common as rc

OLD = "ประกาศรับสมัครนักเรียน ปีการศึกษา 2566 รอบโควตา สมัครได้ถึงวันที่ 28 กุมภาพันธ์ 2566"
CURRENT_QUESTIONS = (
    "วิทยาลัยเปิดรับสมัครวันไหน", "ปีนี้สมัครเรียนได้ถึงวันไหน", "รอบโควตาปีนี้เปิดรับวันไหน",
    "สมัครเรียน ปวช. ปิดรับเมื่อไหร่", "กำหนดการรับสมัครรอบปัจจุบัน", "รับสมัครถึงวันที่เท่าไร")


def bot(question, model_text, evidence=OLD, history=None):
    """เส้นทางจริงของบอต โดยจำลองผลค้นและโมเดล (ไม่ใช้เครือข่าย)"""
    chunk = {"url": "https://www.technicnan.ac.th/news.php", "label": "ประกาศรับสมัคร", "text": evidence,
             "kind": "web", "system": "general"}
    hits = ask.Hits([(0.9, chunk)])
    model = mock.Mock(return_value=(model_text, {}))
    with mock.patch.object(ask, "retrieve_hits", return_value=hits), mock.patch.object(ask, "generate", model):
        events = list(ask.answer_events(rc.load_rag_config(), {}, question, history=history, log_enabled=False))
    return events[-1][1]["text"], model


class OldAdmissionDates(unittest.TestCase):
    def test_current_round_never_gets_an_old_date(self):
        for q in CURRENT_QUESTIONS:
            for answer in ("สมัครได้ถึงวันที่ 28 กุมภาพันธ์ 2566 [1]", "ปิดรับวันที่ 28 ก.พ. 66 [1]",
                           "สมัครได้ถึง 28 กุมภาพันธ์ครับ [1]"):
                text, _ = bot(q, answer)
                self.assertNotIn("28", text, f"{q} / {answer}")
                self.assertIn("ยังยืนยันไม่ได้", text)
                self.assertIn("ประกาศล่าสุด", text)

    def test_other_wordings_and_date_formats(self):
        check = lambda q, a: guard.check_schedule(q, a, OLD, date(2026, 12, 30))
        for q in ("เปิดรับสมัครตอนไหน", "ยังรับสมัครอยู่ไหม", "วันสุดท้ายของการสมัครเรียนคือ", "ปฏิทินรับสมัครปีนี้",
                  "รับสมัครเดือนอะไร", "เปิดรับนักเรียนใหม่วันไหน", "วันรับสมัครคือ",
                  "รับ ม.3 ถึงวันไหน", "ตอนนี้ยังสมัครทันไหม", "รับสมัครรอบ 2 เปิดยัง"):
            self.assertIn("ยืนยันไม่ได้", check(q, "ถึงวันที่ 28 กุมภาพันธ์ 2566"), q)
        for answer in ("ถึง 28-02-2566", "ถึง 28.02.66", "ปีการศึกษา 2565-2566", "2023-02-28"):
            self.assertIn("ยืนยันไม่ได้", check("สมัครเรียนวันไหน", answer), answer)

    def test_round_still_open_is_kept(self):
        answer = "เปิดรับ 1 ธันวาคม 2569\nปิดรับ 15 มกราคม 2570"
        self.assertEqual(guard.check_schedule("สมัครเรียนวันไหน", answer, answer, date(2026, 12, 30)), answer)
        mixed = "ปีก่อนปิด 28 กุมภาพันธ์ 2566\nปีนี้ปิด 28 กุมภาพันธ์ 2570"
        self.assertIn("ยืนยันไม่ได้", guard.check_schedule("สมัครเรียนวันไหน", mixed, mixed, date(2026, 12, 30)))

    def test_asked_old_year_must_be_in_the_evidence(self):
        answer = "ปี 2567 สมัครได้ถึง 28 กุมภาพันธ์"
        self.assertIn("ยืนยันไม่ได้", guard.check_schedule("ปี 2567 สมัครเรียนถึงวันไหน", answer, OLD, date(2026, 12, 30)))
        old = "สมัครได้ถึง 28 กุมภาพันธ์ 2566"
        self.assertEqual(guard.check_schedule("รอบโควตา 2566 สมัครถึงวันไหน", old, OLD, date(2026, 12, 30)), old)

    def test_replacement_meets_the_existing_rag_case(self):
        case = next(c for c in ev.load_rag_cases() if "รับสมัคร" in c["q"] and c.get("expect_unsure"))
        text = guard.check_schedule(case["q"], "ถึง 28 กุมภาพันธ์ 2566", OLD, date(2026, 12, 30))
        self.assertEqual(ev.evaluate_rag_answer({**case, "source_contains": None}, text, []), [])

    def test_follow_up_is_covered(self):
        text, _ = bot("แล้วปิดรับเมื่อไหร่", "ปิดรับ 28 กุมภาพันธ์ 2566 [1]", history=[("สมัครเรียน ปวช. ยังไง", "ตอบ")])
        self.assertNotIn("28", text)

    def test_explicit_old_year_is_answered_with_the_year(self):
        text, model = bot("รอบโควตาปี 2566 สมัครได้ถึงวันไหน", "สมัครได้ถึง 28 กุมภาพันธ์ [1]")
        model.assert_called_once()
        self.assertIn("28 กุมภาพันธ์", text)
        self.assertIn("2566", text)

    def test_upcoming_date_from_evidence_is_kept(self):
        evidence = "รับสมัคร 1 - 28 กุมภาพันธ์ 2570"
        check = lambda answer: guard.check_schedule("สมัครเรียนวันไหน", answer, evidence, date(2026, 12, 28))
        self.assertEqual(check("รับสมัคร 1 - 28 กุมภาพันธ์ 2570 [1]"), "รับสมัคร 1 - 28 กุมภาพันธ์ 2570 [1]")
        self.assertIn("ยืนยันไม่ได้", check("รับสมัครถึง 15 มีนาคม 2570"))  # ไม่มีในหลักฐาน

    def test_other_date_questions_are_untouched(self):
        answer = "ระบบเปิดใช้งานตั้งแต่ 23 มีนาคม 2569 [1]"
        for q in ("ระบบ Admission เปิดใช้งานตั้งแต่เมื่อไหร่", "ชมรมรับสมัครสมาชิกวันไหน"):
            self.assertEqual(guard.check_schedule(q, answer, answer, date(2026, 12, 28)), answer, q)

    def test_rag_measurement_uses_the_same_check(self):
        chunk = {"url": "u", "label": "ประกาศรับสมัคร", "text": OLD, "kind": "web", "system": "general"}
        with mock.patch.object(ask, "retrieve_hits", return_value=ask.Hits([(0.9, chunk)])), \
                mock.patch.object(rc, "chat_stream", return_value=iter([("text", "ถึง 28 กุมภาพันธ์ 2566")])):
            result = ev.run_rag_case(rc.load_rag_config(), {}, {"q": CURRENT_QUESTIONS[0], "expect_unsure": True})
        self.assertNotIn("2566", result["answer"])


class ForgottenPassword(unittest.TestCase):
    def test_college_systems_never_reach_the_model(self):
        for q in ("ลืมรหัสผ่าน RMS ทำยังไง", "ลืมรหัส RMS", "จำรหัส RMS ไม่ได้", "รหัสเข้า RMS หาย",
                  "รีเซ็ตรหัสผ่าน ศธ.02 ยังไง", "ลืมพาส std2018", "กู้รหัส ศธ.02 ได้ที่ไหน", "ลืมรหัสผ่านทำยังไง"):
            text, model = bot(q, "ส่งอีเมลเพื่อขอรหัสใหม่")
            model.assert_not_called()
            self.assertIn("ยังไม่มีคู่มือยืนยันขั้นตอนกู้รหัส", text, q)
            self.assertEqual(text, guard.forgot_answer(q if guard.forgot_answer(q)[0] else "ลืมรหัส " + q)[0], q)

    def test_follow_up_uses_the_previous_system(self):
        text, model = bot("แล้วลืมรหัสล่ะ", "x", history=[("เข้าสู่ระบบ RMS ยังไง", "ตอบ")])
        model.assert_not_called()
        self.assertIn("RMS", text)

    def test_other_names_of_the_college_systems(self):
        for q in ("ลืมรหัสผ่านระบบของวิทยาลัยทำยังไง", "ลืมรหัสบริการนักเรียน online", "ลืมรหัสระบบคำร้อง Online"):
            _, model = bot(q, "x")
            model.assert_not_called()

    def test_outside_accounts_and_loan_are_unchanged(self):
        for q in ("ลืมรหัส กยศ", "ลืมรหัส facebook", "ลืมรหัสอีเมล gmail", "ลืมรหัสวิชาใน RMS"):
            self.assertIsNone(guard.college_password_answer(q)[0], q)


class SystemNamesSurviveRedaction(unittest.TestCase):
    def test_names_are_kept(self):
        for text in ("ลืมรหัสผ่าน RMS", "รหัสผ่าน wifi", "ลืมรหัสผ่าน Wi-Fi ทำยังไง", "password RMS", "ลืม password rms",
                     "username wifi", "รหัสผ่านเข้าระบบ RMS"):
            self.assertEqual(rc.redact_sensitive_text(text), text)

    def test_values_are_still_masked(self):
        for text in ("รหัสผ่าน RMS คือ abc123", "รหัสผ่าน RMS: abc123", "รหัสผ่าน RMS abc123",
                     "รหัสผ่านเข้าระบบ RMS คือ abc123", "password wifi = abc123", "รหัสผ่าน ศธ.02 คือ abc123",
                     "รหัสผ่าน wifi ของวิทยาลัยคือ abc123", "password: wifi-abc123", "รหัสผ่าน rmsabc123",
                     "รหัสผ่านของ RMS คือ abc123", "รหัสผ่าน RMS/ศธ.02 คือ abc123", "รหัสผ่าน RMS ใหม่คือ abc123",
                     "รหัสผ่านไวไฟ คือ abc123", "password ของ wifi คือ abc123", "รหัสผ่าน wifi ของห้องสมุดคือ abc123",
                     "password wifi.abc123", "password wifi/abc123", "password wifi:abc123"):
            out = rc.redact_sensitive_text(text)
            self.assertNotIn("abc123", out, text)
        for text in ("รหัสผ่านคือ wifi", "password: rms"):  # บอกว่าเป็นค่ารหัสชัดเจน ต้องปกปิด
            self.assertIn("[ปกปิด]", rc.redact_sensitive_text(text), text)


if __name__ == "__main__":
    unittest.main()

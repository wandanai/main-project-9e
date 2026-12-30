"""รอบ 8 (ตรวจโดย Agent 3): สำนวนลืมรหัสที่ยังถึงโมเดล, คำถามต่อเรื่องอื่นถูกแทนคำตอบ, ถาม "ตอนนี้สมัครได้ไหม" """
import unittest
from datetime import date

import guard

TODAY = date(2026, 12, 30)
OLD = "ประกาศรับสมัคร ปีการศึกษา 2566 สมัครได้ถึงวันที่ 28 กุมภาพันธ์ 2566"


class ForgottenPasswordWithoutSystemName(unittest.TestCase):
    def test_generic_wordings_get_the_checked_answer(self):
        for q in ("ลืมรหัสผ่านต้องติดต่อใคร", "ลืมรหัสผ่านติดต่อที่ไหน", "ผมลืมรหัสเข้าระบบ", "ลืมรหัสเข้าดูเกรด",
                  "ลืมรหัสดูผลการเรียนทำไง", "ลืมรหัสล็อกอิน", "ลืมรหัสผ่านค่ะ ช่วยด้วย", "ลืมรหัสอาร์เอ็มเอส",
                  "ลืมยูสเซอร์ RMS"):
            self.assertEqual(guard.college_password_answer(q)[1], "forgot-password", q)

    def test_other_accounts_and_codes_stay_out(self):
        for q in ("ลืมรหัส wifi", "ลืมรหัสนักศึกษา", "ลืมรหัสตู้ล็อกเกอร์", "ลืมรหัส ATM", "ลืมรหัสเข้าระบบ admission",
                  "ลืมรหัสเข้าระบบห้องสมุด"):
            self.assertIsNone(guard.college_password_answer(q)[0], q)


class ScheduleCheckScope(unittest.TestCase):
    def test_follow_up_on_another_subject_is_left_alone(self):
        answer = "ใช้สำเนาทะเบียนบ้าน ตามระเบียบ พ.ศ. 2562 [1]"
        for q in ("แล้วต้องใช้เอกสารอะไร", "แล้วที่จอดรถอยู่ไหน", "แล้วค่าสมัครเท่าไหร่"):
            out = guard.check_schedule(q, answer, answer, TODAY, context=f"สมัครเรียนปิดวันไหน {q}")
            self.assertEqual(out, answer, q)

    def test_elliptical_follow_up_is_still_checked(self):
        for q in ("แล้ว ปวส. ล่ะ", "แล้วรอบโควตาล่ะ", "แล้วปิดตอนไหน"):
            out = guard.check_schedule(q, "ถึง 28 กุมภาพันธ์ 2566", OLD, TODAY, context=f"สมัครเรียนปิดวันไหน {q}")
            self.assertIn("ยืนยันไม่ได้", out, q)

    def test_asking_whether_one_can_apply_now(self):
        for q in ("ตอนนี้สมัครเรียนได้ไหม", "สมัครเรียนช่วงนี้ได้มั้ย", "เปิดรับสมัครวันแรกคือวันอะไร"):
            self.assertIn("ยืนยันไม่ได้", guard.check_schedule(q, "ได้ ถึง 28 กุมภาพันธ์ 2566", OLD, TODAY), q)

    def test_document_question_about_now_is_not_a_date_question(self):
        answer = "ใช้สำเนาทะเบียนบ้าน ตามระเบียบ พ.ศ. 2562 [1]"
        q = "ตอนนี้สมัครเรียนต้องใช้เอกสารอะไร"
        self.assertEqual(guard.check_schedule(q, answer, answer, TODAY), answer)


if __name__ == "__main__":
    unittest.main()

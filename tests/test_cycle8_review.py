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


class SecondReview(unittest.TestCase):
    """สำนวนจากการตรวจซ้ำรอบที่สอง"""

    def test_casual_and_polite_forgot_wordings(self):
        for q in ("ลืมรหัสผ่านทำไงคับ", "ลืมรหัสอ่ะ ทำไง", "จำรหัสผ่านไม่ได้อะ", "ขอรีเซ็ตรหัสผ่านหน่อยครับ",
                  "อาจารย์ครับ ผมลืมรหัสผ่าน", "ลืมรหัสผ่านต้องไปหาใคร", "ลืมรหัสเข้าเว็บวิทยาลัย", "รหัสผ่านหาย ทำไงดี",
                  "ลืมรหัสผ่านติดต่อแผนกไหน", "สวัสดีครับ ลืมรหัสผ่านครับ", "ลืมรหัส ศธ.02 ออนไลน์",
                  "ลืมรหัสเข้าระบบออนไลน์ของวิทยาลัย", "ลืมรหัส ต้องทำอะไรบ้าง"):
            self.assertEqual(guard.college_password_answer(q)[1], "forgot-password", q)

    def test_other_services_do_not_get_the_college_answer(self):
        for q in ("ลืมรหัสล็อกอินไอจี", "ลืมรหัสเข้าระบบเกม", "ลืมรหัสล็อกอินแอปธนาคาร", "ลืมรหัส login Microsoft Teams",
                  "ลืมรหัสเข้าสู่ระบบ Google Classroom", "ลืมรหัสเข้าระบบแอปเป๋าตัง", "ลืมรหัสเข้าระบบ TCAS",
                  "ลืมรหัสมือถือ", "ลืมรหัสบัตร", "ลืมรหัสเครื่องคอม", "ลืมรหัสซิม"):
            self.assertIsNone(guard.college_password_answer(q)[0], q)

    def test_online_is_not_read_as_line(self):
        for previous in ("เช็กผลการเรียนออนไลน์ยังไง", "สมัครเรียนออนไลน์ยังไง"):
            text, _ = guard.college_password_answer("ลืมรหัสทำไง", [(previous, "ตอบ")])
            self.assertNotIn("บริการภายนอก", text, previous)

    def test_can_one_still_apply(self):
        for q in ("ยังสมัครได้ไหม", "สมัครเรียนได้อยู่ไหมครับ", "ตอนนี้สมัครเรียนได้ยัง", "หมดเวลาสมัครหรือยัง",
                  "สมัครได้ยัง", "เปิดให้สมัครหรือยัง", "ตอนนี้สมัครเรียนได้ปะ", "ตอนนี้สมัคร ปวส. ได้ไหม"):
            out = guard.check_schedule(q, "ได้ครับ 1 ธันวาคม 2565 - 15 มกราคม 2566", OLD, TODAY)
            self.assertIn("ยืนยันไม่ได้", out, q)

    def test_qualification_and_how_to_questions_are_kept(self):
        answer = "ได้ครับ หลักสูตร ปวส. พุทธศักราช 2567 รับผู้จบ ม.6 [1]"
        for q in ("ตอนนี้สมัคร ปวส. ใช้วุฒิ ม.6 ได้ไหม", "ตอนนี้รับผู้จบ ม.6 เข้า ปวส. ได้หรือเปล่า", "สมัครได้ยังไง"):
            self.assertEqual(guard.check_schedule(q, answer, answer, TODAY), answer, q)

    def test_follow_up_about_rounds_is_checked(self):
        for q in ("แล้วมีรอบอะไรบ้าง", "แล้ว ปวส. มีกี่รอบ อะไรบ้าง"):
            out = guard.check_schedule(q, "1 ธันวาคม 2565 - 15 มกราคม 2566", OLD, TODAY, context=f"สมัครเรียนเปิดวันไหน {q}")
            self.assertIn("ยืนยันไม่ได้", out, q)


if __name__ == "__main__":
    unittest.main()

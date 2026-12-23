import unittest

from ask import FAST_FAQ_INDEX, direct_navigation_answer, normalize_navigation_question


class NavigationAnswerTests(unittest.TestCase):
    def answer(self, question):
        return direct_navigation_answer(question)[0]

    def test_each_student_service_returns_step_by_step_instructions(self):
        questions = [
            ("ดูผลการเรียนตรงไหน", "ผลการเรียน"),
            ("ตารางเรียนกับผลลงทะเบียนอยู่ตรงไหน", "ตารางเรียน/ผลการลงทะเบียนเรียนรายวิชา"),
            ("Course Outline หาได้จากหน้าไหน", "หัวข้อ/รายการสอน (Course Outline)"),
            ("ดูแผนการเรียนกดอะไร", "แผนการเรียน"),
            ("เช็กวิชาที่ยังไม่ผ่านจากเมนูไหน", "รายวิชาที่ยังไม่ผ่านทั้งหมด"),
            ("เมนูตรวจสอบรายวิชาตามแผนการเรียนชื่ออะไร", "ตรวจสอบรายวิชาตามแผนการเรียน"),
            ("สรุปเวลาเรียนรายวิชาอยู่ตรงไหน", "สรุปเวลาเรียนตามรายวิชาที่ลงทะเบียน"),
            ("มีรายชื่อนักเรียนในกลุ่มเดียวกันไหม", "รายชื่อนักเรียนที่อยู่กลุ่มเดียวกัน"),
            ("ข้อมูลการเงินอยู่ตรงไหน", "ข้อมูลการเงิน"),
            ("มีเมนูถามตอบไหม", "ถาม - ตอบ"),
        ]
        for question, item in questions:
            with self.subTest(question=question):
                text = self.answer(question)
                self.assertIn("ขั้นตอนที่ 1:", text)
                self.assertIn("ขั้นตอนที่ 2:", text)
                self.assertIn("ขั้นตอนที่ 3:", text)
                self.assertIn("ขั้นตอนที่ 4:", text)
                self.assertIn("หลังเข้าสู่ระบบ", text)
                self.assertIn("เจ้าหน้าที่งานทะเบียน", text)
                self.assertIn(item, text)
                if item == "ผลการเรียน":
                    # เว็บวิทยาลัยมีทางดูผลผ่าน RMS ด้วย ต้องบอกแต่ระบุว่าเป็นคนละระบบ
                    self.assertIn("คนละเว็บกับ ศธ.02", text)
                    self.assertIn("https://rms.technicnan.ac.th/?p=login", text)
                    self.assertNotIn("http://", text)
                else:
                    self.assertNotIn("RMS", text)

    def test_specific_planned_course_route_wins_over_general_study_plan(self):
        text = self.answer("เมนูตรวจสอบรายวิชาตามแผนการเรียนชื่อว่าอะไร")
        self.assertIn("ตรวจสอบรายวิชาตามแผนการเรียน", text)
        self.assertNotIn("ขั้นตอนที่ 3: เลือก “แผนการเรียน”", text)

    def test_generated_fast_faq_has_over_one_thousand_phrasings(self):
        self.assertGreaterEqual(len(FAST_FAQ_INDEX), 1000)

    def test_fuzzy_match_recovers_a_single_character_typo(self):
        text = self.answer("อยากดูผมการเรียนต้องเข้าเมนูไหน")
        self.assertIn("ผลการเรียน", text)
        self.assertIn("ขั้นตอนที่ 1:", text)

    def test_common_spelling_variants_are_normalized(self):
        variants = [
            ("ศธ 02 เช็คเกรด", "ศธ.02 เช็กเกรด"),
            ("ผลกานเรียน", "ผลการเรียน"),
            ("ตารางเรยน", "ตารางเรียน"),
            ("คำรองขอใบรับรอง", "คำร้องขอใบรับรอง"),
        ]
        for source, expected in variants:
            with self.subTest(source=source):
                self.assertIn(expected, normalize_navigation_question(source))
        self.assertIn("ผลการเรียน", self.answer("ผลกานเรียน"))

    def test_all_request_forms_route_to_the_correct_request_menu(self):
        requests = [
            ("เปลี่ยนข้อมูลประวัติ", "คำร้องขอเปลี่ยนข้อมูลประวัติ"),
            ("ขอใบรับรองสถานภาพ", "คำร้องขอใบรับรองสถานภาพการเป็นนักเรียน/ใบรับรองผลการเรียน"),
            ("ขอแก้ไขผลการเรียน", "คำร้องขอแก้ไขผลการเรียน"),
            ("ขอพักการเรียน", "คำร้องขอพักการเรียน/รักษาสภาพ/ขอกลับเข้าเรียน"),
            ("ลงทะเบียนเพิ่มรายวิชา", "คำขอลงทะเบียนเพิ่มเติมตามรายวิชาที่สถานศึกษาเปิดสอน"),
            ("ถอนรายวิชา", "คำร้องขอถอนลงทะเบียนรายวิชา"),
            ("ขอฝึกงาน", "คำร้องขอฝึกงาน/ฝึกประสบการณ์วิชาชีพ"),
            ("ขอสำเร็จการศึกษา", "แบบคำขอสำเร็จการศึกษา"),
            ("สมุดประเมินผลรายวิชา", "สมุดประเมินผลรายวิชา"),
        ]
        for question, form_name in requests:
            with self.subTest(question=question):
                text = self.answer(question)
                self.assertIn("ระบบคำร้อง Online", text)
                self.assertIn(form_name, text)
                self.assertIn("ขั้นตอนที่ 1:", text)
                self.assertIn("เจ้าหน้าที่งานทะเบียน", text)
                self.assertIn("ไม่ได้ยืนยันเอกสารแนบหรือขั้นตอนอนุมัติ", text)

    def test_request_form_uses_request_menu(self):
        text = self.answer("ขอแก้ไขผลการเรียนใช้คำร้องอะไร")
        self.assertIn("ระบบคำร้อง Online", text)
        self.assertIn("คำร้องขอแก้ไขผลการเรียน", text)

    def test_login_faq_uses_only_confirmed_entry_instructions(self):
        text = self.answer("จะล็อกอิน ศธ 02 ยังไง")
        self.assertIn("https://std2018.vec.go.th/", text)
        self.assertIn("เลือกทางเข้านักเรียน", text)
        self.assertIn("เลือกประเภทผู้ใช้", text)
        self.assertIn("ThaID/EduID", text)
        self.assertIn("เจ้าหน้าที่งานทะเบียน", text)
        self.assertNotIn("ชื่อ-สกุล", text)

    def test_rms_is_not_mapped_to_std02_without_disclosure(self):
        text = self.answer("RMS มีเมนูดูผลการเรียนไหม")
        self.assertIn("อยู่ใน ศธ.02 Online ไม่ใช่ RMS", text)
        self.assertIn("สองระบบนี้เป็นคนละเว็บไซต์กัน", text)

    def test_location_is_not_invented_when_source_does_not_confirm_it(self):
        text = self.answer("เมนูผลการเรียนอยู่ตรงไหน ทางซ้ายหรือขวา")
        self.assertIn("ไม่ยืนยันตำแหน่งของปุ่มบนจอ", text)
        self.assertNotIn("ปุ่มอยู่ทางซ้าย", text)
        self.assertNotIn("ปุ่มอยู่ทางขวา", text)
        self.assertNotIn("ทางซ้าย", text)
        self.assertNotIn("ทางขวา", text)

    def test_contact_answers_use_real_school_phone_not_a_denial(self):
        text = self.answer("ล็อกอิน ศธ.02 ไม่ได้ ติดต่อใคร")
        self.assertIn("0-5471-9552", text)
        self.assertNotIn("ไม่ได้ระบุเบอร์โทร", text)

    def test_negated_service_does_not_override_the_actual_question(self):
        self.assertEqual(
            direct_navigation_answer("ไม่อยากดูผลการเรียน อยากรู้วันสอบ"),
            (None, None),
        )
        self.assertEqual(direct_navigation_answer("ไม่อยากดูผลการเรียน"), (None, None))

    def test_unrelated_question_falls_through_to_retrieval(self):
        self.assertEqual(direct_navigation_answer("วันนี้อากาศเป็นอย่างไร"), (None, None))


if __name__ == "__main__":
    unittest.main()

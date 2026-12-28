"""T11: สิ่งที่พบจากการตรวจงานรอบ 5–6"""
import unittest

import ask
import eval as ev
import guard
import rag_common as rc

EVIDENCE = ("https://rms.technicnan.ac.th/?p=login https://std2018.vec.go.th/ "
            "https://admission.vec.go.th https://www.technicnan.ac.th/index.php")


def verify(text):
    return guard.verify_answer(text, EVIDENCE, 1)[0]


def route(question):
    for kind, value in ask.answer_events(rc.load_rag_config(), {}, question, log_enabled=False):
        if kind == "status":
            return "rag", ""
        if kind == "done":
            return value["kind"], value["text"]


class LinkFilter(unittest.TestCase):
    def test_real_links_in_markdown_survive(self):
        for text in ("**https://std2018.vec.go.th/**", "*https://std2018.vec.go.th*", "https://std2018.vec.go.th/!"):
            self.assertEqual(verify(text), text)

    def test_non_latin_host_is_removed(self):
        for text in ("https://วิทยาลัยเทคนิคน่าน.ac.th/login", "www.น่าน.com"):
            self.assertIn(guard.REMOVED, verify(text), text)

    def test_invented_domain_without_scheme_is_removed(self):
        for text in ("สมัครที่ technicnan.com ได้เลย", "เข้า rms-technicnan.ac.th", "ดู evil.net/login",
                     "ดู Admission-Vec.go.th", "std2018.vec.go.th/fake-page"):
            self.assertIn(guard.REMOVED, verify(text), text)

    def test_known_domains_and_tech_names_survive(self):
        for text in ("สมัครที่ admission.vec.go.th ครับ", "rms.technicnan.ac.th", "technicnan.ac.th",
                     "www.technicnan.ac.th/index.php", "ใช้ ASP.NET หรือ Node.js กับ socket.io ไฟล์ index.html"):
            self.assertEqual(verify(text), text)


class DirectRoutes(unittest.TestCase):
    def test_request_details_does_not_take_other_subjects(self):
        for q in ("ระบบคำร้องเรียนออนไลน์ใช้เวลากี่วัน", "คำร้องออนไลน์ กยศ ต้องแนบเอกสารอะไร",
                  "ทุนการศึกษายื่นในระบบคำร้องออนไลน์ ต้องใช้เอกสารอะไร",
                  "หอพักยื่นคำร้องออนไลน์ได้ไหม เสียเงินไหม", "อัปโหลดเอกสารแนบในระบบคำร้องออนไลน์ไม่ได้"):
            self.assertNotEqual(route(q)[0], "std02-request-details", q)

    def test_shared_account_is_not_implied_by_separate_sites(self):
        for q in ("RMS กับ ศธ.02 ใช้รหัสร่วมกันไหม", "RMS กับ ศธ.02 ใช้บัญชีเดียวกันหรือเปล่า ต่างกันไหม"):
            self.assertIn("รหัสหรือบัญชีเดียวกันได้หรือไม่ ยังยืนยันไม่ได้", route(q)[1], q)
        self.assertNotIn("บัญชี", route("RMS กับ ศธ.02 ต่างกันยังไง")[1])


class Scoring(unittest.TestCase):
    def problems(self, answer, **case):
        return ev.evaluate_rag_answer({"q": "คำถาม", **case}, answer, [])

    def test_wrong_number_or_negation_does_not_match(self):
        for answer in ("มี 12 วิธี", "ไม่ใช่ 2 วิธี มี 3 วิธี"):
            self.assertTrue(self.problems(answer, must_all=[["2 วิธี", "สองวิธี"]]), answer)
        self.assertTrue(self.problems("ไม่ใช่คนละเว็บไซต์ครับ", must_all=["คนละเว็บไซต์"]))
        self.assertEqual(self.problems("ไม่ใช่ 3 วิธี แต่มี 2 วิธี", must_all=["2 วิธี"]), [])

    def test_caveat_cannot_hedge_the_required_fact(self):
        for answer in ("ยังยืนยันไม่ได้ว่าเป็นคนละเว็บไซต์หรือไม่", "ไม่พบข้อมูลครับ ไม่ทราบว่าคนละเว็บไซต์ไหม"):
            self.assertTrue(self.problems(answer, must_all=["คนละเว็บไซต์"], allow_caveat=True), answer)
        for answer in ("เป็นคนละเว็บไซต์ครับ\nเมนูภายในยังยืนยันไม่ได้", "เป็นคนละเว็บไซต์ แต่เมนูภายในยังยืนยันไม่ได้"):
            self.assertEqual(self.problems(answer, must_all=["คนละเว็บไซต์"], allow_caveat=True), [], answer)


if __name__ == "__main__":
    unittest.main()

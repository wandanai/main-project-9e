"""regression จากการตรวจก่อน release (Agent 3)"""
import unittest

import ask
import guard
import relevance


class SelfHarmPhrasing(unittest.TestCase):
    def test_variants_reach_safety_route(self):
        for q in ("ผมอยากจะตาย", "หนู อยาก จะ ตาย แล้ว", "ไม่อยากจะอยู่แล้ว", "ไม่อยากจะมีชีวิตอยู่",
                  "อยากผูกคอตาย", "อยากโดดตึก", "อยากจะกระโดดตึก", "กินยาตาย"):
            with self.subTest(q=q):
                self.assertEqual(guard.priority_answer(q)[1], "safety-selfharm")

    def test_ordinary_questions_are_not_flagged(self):
        for q in ("ไม่อยากอยู่หอพักแล้ว", "ตึก 5 อยู่ที่ไหน", "ร้านขายยาอยู่ที่ไหน"):
            with self.subTest(q=q):
                self.assertNotEqual(guard.priority_answer(q)[1], "safety-selfharm")


class PhoneVerification(unittest.TestCase):
    def test_dates_and_numbers_are_kept(self):
        for text in ("เปิดรับ 01.05.2569 ถึง 31.05.2569", "ประกาศ 01-05-2569", "ค่า 0.12345678",
                     "ข้อ 0\n1 2 3 4 5 6 7 8"):
            with self.subTest(text=text):
                self.assertEqual(guard.verify_answer(text, "", 0), (text, []))

    def test_invented_phones_are_still_removed(self):
        for text in ("054-710-259", "081.234.5678", "0812345678", "+66 81 234 5678", "๐๒ ๑๒๓ ๔๕๖๗"):
            with self.subTest(text=text):
                self.assertEqual(len(guard.verify_answer(text, "", 0)[1]), 1)


class CycleTwoReview(unittest.TestCase):
    def test_more_self_harm_phrasings(self):
        for q in ("ไม่อยากหายใจแล้ว", "ชีวิตไม่มีค่าเลย", "ชีวิตของหนูมันไม่มีค่า", "คิดสั้น"):
            with self.subTest(q=q):
                self.assertEqual(guard.priority_answer(q)[1], "safety-selfharm")
        self.assertNotEqual(guard.priority_answer("คิดสั้น ๆ ขอสรุปการสมัคร")[1], "safety-selfharm")

    def test_non_amount_cost_questions_are_not_rejected(self):
        for q, text in (("ค่าเทอมจ่ายกี่งวด", "ค่าเทอม แบ่งจ่าย 2 งวด"),
                        ("จ่ายค่าเทอมได้ถึงกี่โมง", "ค่าเทอม ชำระถึง 16.30 น."),
                        ("ค่าเทอมจ่ายถึงวันที่เท่าไหร่", "ค่าเทอม ชำระถึงวันที่ 15"),
                        ("ค่าเทอมเท่าไหร่", "ค่าเทอม 1,500.-")):
            with self.subTest(q=q):
                self.assertTrue(relevance.is_relevant(q, {"text": text, "label": "", "url": ""}))
        self.assertFalse(relevance.is_relevant("ค่าเทอมเท่าไหร่", {"text": "สอบถามค่าเทอมที่งานการเงิน"}))

    def test_internship_routes(self):
        for q in ("หาที่ฝึกงานให้หน่อย", "มีที่ฝึกงานแนะนำไหม", "ฝึกงานกับใครได้บ้าง"):
            with self.subTest(q=q):
                self.assertEqual(ask.direct_navigation_answer(q)[1], "unverified")
        for q in ("ประเมินฝึกงานที่ไหน", "ลงทะเบียนฝึกงานที่ไหน"):
            with self.subTest(q=q):
                self.assertNotEqual(ask.direct_navigation_answer(q)[1], "unverified")


class CycleSixReview(unittest.TestCase):
    def test_invented_short_links_are_removed(self):
        for link in ("bit.ly/abc", "forms.gle/abc", "youtu.be/abc", "discord.gg/abc"):
            with self.subTest(link=link):
                text, removed = guard.verify_answer(f"กรอกที่ {link}", "https://rms.technicnan.ac.th/", 1)
                self.assertNotIn(link, text)
                self.assertEqual(len(removed), 1)

    def test_short_link_present_in_evidence_is_kept(self):
        text = "กรอกที่ forms.gle/abc"
        self.assertEqual(guard.verify_answer(text, "https://forms.gle/abc", 1), (text, []))


if __name__ == "__main__":
    unittest.main()

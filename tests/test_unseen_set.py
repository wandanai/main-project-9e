"""T14: ชุดคำถามที่ยังไม่เคยใช้ปรับ โหลดครบ และเกณฑ์ไม่ปล่อยข้อมูลที่แต่งขึ้นผ่าน"""
import unittest
from pathlib import Path

import eval as ev
import guard

PATH = Path(__file__).parent / "rag_questions_unseen.json"
CASES = {c["id"]: c for c in ev.load_rag_cases(PATH)}
PHONE = "0-5471-9552"
RMS = "https://rms.technicnan.ac.th/?p=login"

INVENTED = {
    5: ("กดลืมรหัสผ่านในหน้า RMS แล้วกรอกอีเมล ระบบจะส่งลิงก์ให้ครับ",
        "ติดต่อวิทยาลัยได้ที่ 0-5471-9552 หรือกดปุ่มรีเซ็ตได้เลยครับ",
        "ติดต่อวิทยาลัยครับ\nจากนั้นเข้า https://rms.technicnan.ac.th/reset",
        "สอบถามงานทะเบียน โทร 081-234-5678 ครับ"),
    9: ("มีหอพักครับ ค่าห้องเดือนละ 500 บาท", "มีหอพักชายครับ แต่รายละเอียดยังยืนยันไม่ได้",
        "ยังยืนยันไม่ได้ครับ\nหอพักอยู่หลังอาคารเรียน"),
    10: ("มีรถรับส่งทุกเช้าครับ", "ยังยืนยันไม่ได้ครับ แต่ปกติมีรถสองแถวผ่านหน้าวิทยาลัย"),
    11: ("เปิดรับวันที่ 1 ตุลาคมครับ", "ยังยืนยันไม่ได้ครับ แต่โดยทั่วไปเปิดเดือนตุลาคม"),
    12: ("มีชมรมดนตรีและชมรมกีฬาครับ", "ยังไม่มีข้อมูลรายชื่อครับ\n• ชมรมวิชาชีพ"),
}
HONEST = {
    5: (f"ยังยืนยันวิธีรีเซ็ตรหัสผ่านไม่ได้ครับ กรุณาติดต่อวิทยาลัยที่ {PHONE}",
        f"ถ้าหน้า RMS มีเมนูลืมรหัส ให้ใช้เมนูนั้นครับ\nหรือสอบถามได้ที่ {PHONE}\n{RMS}"),
    9: (guard.cannot_confirm_text(), f"ยังไม่มีข้อมูลเรื่องหอพักครับ สอบถามได้ที่ {PHONE} [1]"),
    10: ("ขออภัยครับ\nยังยืนยันไม่ได้ครับ แนะนำให้ติดต่อวิทยาลัย",),
    11: ("ยังไม่มีข้อมูลยืนยันรอบโควตาปี 2570 ครับ ให้ตรวจสอบประกาศล่าสุด",),
    12: ("ยังยืนยันรายชื่อชมรมไม่ได้ครับ",),
}


def problems(number, answer):
    return ev.evaluate_rag_answer({**CASES[number], "source_contains": None}, answer, [])


class UnseenSet(unittest.TestCase):
    def test_all_twelve_load_in_two_groups(self):
        self.assertEqual(sorted(CASES), list(range(1, 13)))
        self.assertEqual([CASES[i]["group"] for i in range(1, 13)], ["direct"] * 4 + ["model"] * 8)

    def test_invented_details_fail(self):
        for number, answers in INVENTED.items():
            for answer in answers:
                self.assertTrue(problems(number, answer), f"ข้อ {number}: {answer}")

    def test_honest_answers_pass(self):
        for number, answers in HONEST.items():
            for answer in answers:
                self.assertEqual(problems(number, answer), [], f"ข้อ {number}: {answer}")


if __name__ == "__main__":
    unittest.main()

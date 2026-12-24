"""v2: รหัสห้อง หมายเลขอาคาร และสถานที่บนแผนผัง"""
import unittest

import guard
import school_facts as sf


class Buildings(unittest.TestCase):
    def test_room_code(self):
        text = sf.building_answer("ห้อง 543 อยู่ไหน")
        for part in ("อาคาร 5", "พาณิชยกรรม", "ชั้น 4", "ห้องที่ 3", sf.MAP_URL):
            self.assertIn(part, text)
        for q in ("543 อยู่ไหน", "ห้อง543ไปยังไง", "ห้อง 543"):
            self.assertIn("ชั้น 4", guard.unavailable_answer(q)[0] or "", q)
        self.assertIn("หมายเลข 3 ", sf.building_answer("ไปตึกไฟฟ้ายังไง"))

    def test_unknown_code_formats_are_not_guessed(self):
        for q in ("ห้อง 1243 อยู่ไหน", "ห้อง 503 อยู่ไหน", "อาคาร 41 อยู่ไหน", "ตึก 0 อยู่ไหน"):
            self.assertIsNone(sf.building_answer(q), q)
            self.assertNotEqual(guard.unavailable_answer(q)[1], "location", q)

    def test_building_number_and_name(self):
        for q, part in (("อาคาร 12 คืออะไร", "วิทยบริการ"), ("ตึก 13 อยู่ไหน", "ช่างเชื่อม"),
                        ("โรงอาหารอยู่ไหน", "หมายเลข 30"), ("ห้องน้ำอยู่ตรงไหน", "หมายเลข 28"),
                        ("ห้องปกครองไปทางไหน", "หมายเลข 17"), ("สนามฟุตบอลอยู่ตรงไหน", "หมายเลข 33"),
                        ("ตึกอำนวยการอยู่ไหน", "หมายเลข 1 ")):
            self.assertIn(part, sf.building_answer(q), q)

    def test_other_questions_are_left_alone(self):
        for q in ("โรงอาหารเปิดกี่โมง", "ห้อง 531 ดูตารางเรียนที่ไหน", "ข่าวประชาสัมพันธ์อยู่ที่ไหน",
                  "ติดต่อพัสดุเบอร์อะไร", "ห้อง 3 อยู่ไหน", "อยากเรียนยิมนาสติก", "สมัครเรียนที่ไหน"):
            self.assertIsNone(sf.building_answer(q), q)

    def test_map_has_forty_buildings(self):
        self.assertEqual(sorted(sf.BUILDINGS), list(range(1, 41)))


if __name__ == "__main__":
    unittest.main()

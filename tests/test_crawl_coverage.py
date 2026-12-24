import json
import unittest
from datetime import date

import crawl
import school_facts as sf

CFG = crawl.ROOT / "config.example.json"
SAMPLE_HR = """หน้าที่ของแผนกวิชาช่างยนต์
1. วางแผนการจัดการเรียนการสอน
2. นิเทศการสอนของครูในแผนก
ลำดับ ชื่อ-สกุล ตำแหน่ง
1 นายสมชาย ใจดี หัวหน้าแผนกวิชา
2 นางสาวสมหญิง รักเรียน ครูผู้สอน
3 ครูอัตราจ้าง
โทร 0-5471-9552"""


class CrawlCoverageTests(unittest.TestCase):
    def setUp(self):
        self.cfg = crawl.load_config(CFG)

    def test_page_limits_were_raised_but_politeness_kept(self):
        self.assertEqual(self.cfg["max_pages"], 1000)
        self.assertGreaterEqual(self.cfg["delay_seconds"], 2.0)
        self.assertEqual(self.cfg["pdf_mode"], "hinted")

    def test_only_known_department_and_work_pages_are_opened(self):
        ids = {sid for _, w in sf.DIVISIONS for _, sid in w} | {sid for _, sid, _ in sf.DEPARTMENTS}
        for sid in ids:
            url = f"https://www.technicnan.ac.th/HR_detail.php?id_subdep={sid}&name_dep=x"
            self.assertIsNone(crawl.matched_exclusion(url, self.cfg), url)
        for url in (
            "https://www.technicnan.ac.th/HR_detail.php?id_subdep=9999&name_dep=x",
            "https://www.technicnan.ac.th/HR_detail.php?id_subdep=47x&name_dep=x",
            "https://www.technicnan.ac.th/IS_human.php",
            "https://www.technicnan.ac.th/HR_detail.php?id_subdep=47&login=1",
        ):
            self.assertIsNotNone(crawl.matched_exclusion(url, self.cfg), url)

    def test_staff_names_are_dropped_but_duties_are_kept(self):
        text = crawl.drop_staff_lines(SAMPLE_HR)
        for gone in ("สมชาย", "สมหญิง", "หัวหน้าแผนกวิชา", "ครูอัตราจ้าง", "ชื่อ-สกุล"):
            self.assertNotIn(gone, text)
        self.assertIn("วางแผนการจัดการเรียนการสอน", text)
        self.assertIn("นิเทศการสอนของครูในแผนก", text)
        self.assertIn("0-5471-9552", text)

    def test_core_pages_are_crawled_before_news(self):
        core = crawl.crawl_priority("https://www.technicnan.ac.th/IS_history.php")
        news = crawl.crawl_priority("https://www.technicnan.ac.th/total_new.php?type_d=1")
        self.assertLess(core, news)

    def test_crawler_refuses_placeholder_email(self):
        with self.assertRaises(SystemExit):
            crawl.check_user_agent({"user_agent": "X/1.0 (contact: YOUR_EMAIL)"})
        crawl.check_user_agent({"user_agent": "X/1.0 (contact: me@example.com)"})

    def test_template_has_no_real_school_mailbox(self):
        self.assertNotIn("technicnan.ac.th", json.loads(CFG.read_text(encoding="utf-8"))["user_agent"])

    def test_staleness_warning_logic(self):
        self.assertFalse(sf.is_stale(date.fromisoformat(sf.CHECKED_ON)))
        self.assertTrue(sf.is_stale(date(2099, 1, 1)))


if __name__ == "__main__":
    unittest.main()

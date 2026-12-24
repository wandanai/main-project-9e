import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

import crawl
import index
import rag_common


class Response:
    def __init__(self, status_code, headers=None, content=b"", url=""):
        self.status_code = status_code
        self.headers = headers or {}
        self.content = content
        self.url = url

    def iter_content(self, chunk_size=65536):
        if self.content:
            yield self.content

    def close(self):
        pass


class Session:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return self.responses.pop(0)


class CrawlerSafetyTests(unittest.TestCase):
    def test_personal_data_is_redacted_but_generic_instructions_remain(self):
        text, count = crawl.mask_personal(
            "Contact x@gmail.com; ID 1-2345-67890-12-3; password:secret; Enter your password."
        )
        self.assertGreaterEqual(count, 3)
        self.assertNotIn("x@gmail.com", text)
        self.assertNotIn("1-2345-67890-12-3", text)
        self.assertNotIn("secret", text)
        self.assertIn("Enter your password", text)

    def test_url_allowlist_uses_host_boundaries_and_removes_secrets(self):
        cfg = {"allowed_domains": ["technicnan.ac.th", "rms.technicnan.ac.th"]}
        self.assertTrue(crawl.in_allowed_domain("https://rms.technicnan.ac.th/", cfg))
        self.assertFalse(crawl.in_allowed_domain("https://technicnan.ac.th.attacker.example/", cfg))
        safe = crawl.sanitize_url("https://user:pass@rms.technicnan.ac.th/?token=abc&view=public")
        self.assertNotIn("user", safe)
        self.assertNotIn("pass", safe)
        self.assertNotIn("abc", safe)
        self.assertIn("view=public", safe)

    def test_robots_failure_stops_page_request(self):
        cfg = {
            "allowed_domains": ["school.example"],
            "exclude_patterns": [],
            "user_agent": "SchoolInfoBot/1.0 contact@example.org",
            "timeout_seconds": 2,
            "max_html_bytes": 10000,
            "max_redirects": 3,
        }
        session = Session([])
        with patch.object(crawl, "robots_allows", return_value=False):
            _, _, error = crawl.fetch(session, "https://school.example/", cfg, {})
        self.assertEqual(error, "robots.txt ไม่อนุญาตหรืออ่านไม่ได้")
        self.assertEqual(session.calls, [])

    def test_robots_http_error_is_not_treated_as_permission(self):
        class ForbiddenRobots:
            def set_url(self, url):
                self.url = url
                self.err = None

            def read(self):
                self.err = HTTPError(self.url, 403, "Forbidden", {}, None)

            def can_fetch(self, user_agent, url):
                return True

        with patch.object(crawl, "RobotFileParser", ForbiddenRobots):
            allowed = crawl.robots_allows(
                "https://school.example/", {"user_agent": "TestBot/1.0"}, {}
            )
        self.assertFalse(allowed)

    def test_redirect_outside_allowlist_is_not_followed(self):
        cfg = {
            "allowed_domains": ["school.example"],
            "exclude_patterns": [],
            "user_agent": "SchoolInfoBot/1.0 contact@example.org",
            "timeout_seconds": 2,
            "max_html_bytes": 10000,
            "max_redirects": 3,
        }
        session = Session([Response(302, {"Location": "https://outside.example/page"})])
        with patch.object(crawl, "robots_allows", return_value=True):
            _, _, error = crawl.fetch(session, "https://school.example/", cfg, {})
        self.assertIsNotNone(error)
        self.assertEqual(len(session.calls), 1)

    def test_config_sidecar_adds_sources_without_replacing_user_settings(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            base = {
                "user_agent": "KeepThis/1.0 contact@example.org",
                "start_urls": ["https://base.example/"],
                "allowed_domains": ["base.example"],
                "exclude_patterns": ["/logout"],
                "max_pages": 20,
                "max_depth": 1,
                "delay_seconds": 0.5,
            }
            addition = {
                "start_urls": ["https://new.example/"],
                "allowed_domains": ["new.example"],
                "allowed_path_prefixes": {"www.sites.google.com": ["/view/school/"]},
                "exclude_patterns": ["/signout"],
                "crawl_limits": {
                    "max_pages": 100,
                    "max_depth": 3,
                    "delay_seconds": 1.2,
                    "max_requests": 200,
                },
            }
            (root / "config.json").write_text(json.dumps(base), encoding="utf-8")
            (root / "config.sources.json").write_text(json.dumps(addition), encoding="utf-8")
            merged = crawl.load_config(root / "config.json")
        self.assertEqual(merged["user_agent"], base["user_agent"])
        self.assertEqual(set(merged["allowed_domains"]), {"base.example", "new.example"})
        self.assertEqual(
            merged["allowed_path_prefixes"]["www.sites.google.com"], ["/view/school/"]
        )
        self.assertEqual(set(merged["start_urls"]), {"https://base.example/", "https://new.example/"})
        self.assertEqual(merged["max_pages"], 100)
        self.assertEqual(merged["max_depth"], 3)
        self.assertEqual(merged["max_requests"], 200)

    def test_crawl_config_template_requires_a_real_contact_before_crawling(self):
        example_path = crawl.ROOT / "config.example.json"
        cfg = json.loads(example_path.read_text(encoding="utf-8"))
        self.assertIn("YOUR_EMAIL", cfg["user_agent"])
        self.assertEqual(cfg["max_pages"], 1000)
        self.assertEqual(cfg["delay_seconds"], 2.0)

    def test_shipped_crawl_config_covers_public_linked_services_only(self):
        cfg = crawl.load_config(crawl.ROOT / "config.example.json")
        self.assertEqual(
            set(cfg["allowed_domains"]),
            {
                "www.technicnan.ac.th", "technicnan.ac.th", "nan.vlcloud.net",
                "std2018.vec.go.th", "admission.vec.go.th", "rms.technicnan.ac.th",
                "ivers.vec.go.th", "www.sites.google.com",
            },
        )
        self.assertEqual(cfg["start_urls"], ["https://www.technicnan.ac.th/"])
        self.assertEqual(cfg["pdf_mode"], "hinted")
        self.assertTrue(crawl.in_allowed_domain("https://admission.vec.go.th/", cfg))
        self.assertTrue(crawl.in_allowed_domain("https://nan.vlcloud.net/", cfg))
        self.assertTrue(
            crawl.in_allowed_domain(
                "https://www.sites.google.com/view/technicnan-studentloan64/guide", cfg
            )
        )
        self.assertFalse(
            crawl.in_allowed_domain("https://www.sites.google.com/view/another-site/", cfg)
        )
        for url in (
            "https://www.technicnan.ac.th/HR_detail.php?id_subdep=9999",  # ไม่อยู่ในรายการแผนก/งานที่อนุญาต
            "https://www.technicnan.ac.th/IS_human.php",
            "https://www.technicnan.ac.th/IS_student.php",
            "https://www.technicnan.ac.th/IS_typehuman.php",
            "https://www.technicnan.ac.th/IS_doc.php",
            "https://www.technicnan.ac.th/ST_form.php",
            "https://www.technicnan.ac.th/ST_table.php?type_stu=1",
            "https://www.technicnan.ac.th/detail_pic.php?id_pic=1",
            "https://www.technicnan.ac.th/total_pic.php",
            "https://www.technicnan.ac.th/question.php",
            "https://www.technicnan.ac.th/appeal.php",
            "https://rms.technicnan.ac.th/?p=login",
            "https://ivers.vec.go.th/web/Login.htm?mode=index",
            "https://std2018.vec.go.th/web/Index.htm?mode=index",
            "https://admission.vec.go.th/student/results",
        ):
            self.assertIsNotNone(crawl.matched_exclusion(url, cfg), url)
        self.assertIsNone(
            crawl.matched_exclusion("https://www.technicnan.ac.th/IS_history.php", cfg)
        )

    def test_clean_uses_only_manifest_pages_and_makes_no_network_requests(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = root / "data"
            raw = data / "raw"
            pdf = data / "pdf"
            clean = data / "clean"
            for folder in (raw, pdf, clean):
                folder.mkdir(parents=True)
            current = {
                "url": "https://school.example/current",
                "title": "Current page",
                "text": "CURRENT_MARKER\nCurrent public information from the manifest is long enough to represent a real page. It describes the public school service, the source page, and the information available to visitors. This content is deliberately included in the current crawl manifest so the cleaner must retain it while ignoring files that are not listed.",
                "depth": 0,
            }
            stale = {
                "url": "https://school.example/stale",
                "title": "Old page",
                "text": "STALE_MARKER\nThis page is not in the current manifest.",
                "depth": 0,
            }
            (raw / "current.json").write_text(json.dumps(current), encoding="utf-8")
            (raw / "stale.json").write_text(json.dumps(stale), encoding="utf-8")
            manifest = {
                "pages": [{"url": current["url"], "file": "current.json", "depth": 0}],
                "files": [],
            }
            (data / "index.json").write_text(json.dumps(manifest), encoding="utf-8")
            cfg = {"allowed_domains": ["school.example"], "boilerplate_ratio": 0.75}
            with patch.object(crawl, "DATA", data), patch.object(crawl, "RAW", raw), patch.object(
                crawl, "PDF_DIR", pdf
            ), patch.object(crawl, "CLEAN", clean), patch.object(
                crawl.requests.Session, "get", side_effect=AssertionError("clean must stay offline")
            ):
                crawl.cmd_clean(cfg)
            all_pages = (clean / "all_pages.txt").read_text(encoding="utf-8")
        self.assertIn("CURRENT_MARKER", all_pages)
        self.assertNotIn("STALE_MARKER", all_pages)

    def test_rag_log_redaction_masks_credentials_and_url_tokens(self):
        text = rag_common.redact_sensitive_text(
            "email person@example.com; password:secret; https://site.example/?token=abc"
        )
        self.assertNotIn("person@example.com", text)
        self.assertNotIn("secret", text)
        self.assertNotIn("abc", text)

    def test_dry_index_reports_no_eligible_chunks_without_indexing(self):
        with patch.object(index.rc, "load_pages", return_value=[{"url": "https://school.example/", "text": "x"}]), patch.object(
            index.rc, "load_knowledge_chunks", return_value=([], [], [])
        ), patch("sys.argv", ["index.py", "--dry"]), self.assertRaises(SystemExit) as error:
            index.main()
        self.assertEqual(error.exception.code, 1)


if __name__ == "__main__":
    unittest.main()

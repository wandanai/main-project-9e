import http.client
import importlib.util
import json
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_dev_server():
    spec = importlib.util.spec_from_file_location("web_dev_server", ROOT / "web" / "dev_server.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


dev_server = _load_dev_server()


class WebDevServerContractTests(unittest.TestCase):
    """ตรวจเซิร์ฟเวอร์สำหรับหน้าเว็บตามสัญญาใน docs/WEB_UI.md (ไม่ต้องเปิด Ollama/ดัชนี)"""

    @classmethod
    def setUpClass(cls):
        cls._orig_log_message = dev_server.Handler.log_message
        dev_server.Handler.log_message = lambda self, format, *args: None
        cls.server = dev_server.create_server("127.0.0.1", 0, log_enabled=False)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)
        dev_server.Handler.log_message = cls._orig_log_message

    def request(self, method, path, body=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        try:
            headers = {}
            payload = None
            if body is not None:
                payload = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode("utf-8")
                headers["Content-Type"] = "application/json"
            conn.request(method, path, body=payload, headers=headers)
            response = conn.getresponse()
            data = response.read()
            return response.status, {key.lower(): value for key, value in response.getheaders()}, data
        finally:
            conn.close()

    def ask(self, payload):
        status, headers, data = self.request("POST", "/api/ask", payload)
        self.assertIn("application/json", headers["content-type"])
        return status, json.loads(data.decode("utf-8"))

    def test_health_matches_contract(self):
        status, headers, data = self.request("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertIn("application/json", headers["content-type"])
        body = json.loads(data.decode("utf-8"))
        self.assertIn(body["status"], ("ok", "degraded"))
        self.assertEqual(body["checked_on"], dev_server.sf.CHECKED_ON)
        self.assertIsInstance(body["stale"], bool)
        if body["status"] == "degraded":
            self.assertTrue(body.get("note"))
        else:
            self.assertNotIn("note", body)

    def test_ask_answers_confirmed_question_without_model(self):
        status, body = self.ask({"question": "ลืมรหัส RMS ทำยังไง", "history": []})
        self.assertEqual(status, 200)
        self.assertEqual(body["kind"], "forgot-password")
        self.assertIn("งานทะเบียน", body["answer"])
        self.assertEqual(body["sources"], [])
        self.assertNotIn(dev_server.ask.SOURCES_MARKER, body["answer"])
        self.assertIsInstance(body["secs"], (int, float))

    def test_ask_reads_three_digit_room_code(self):
        status, body = self.ask({"question": "ห้อง 543 อยู่ที่ไหน"})
        self.assertEqual(status, 200)
        self.assertEqual(body["kind"], "location")
        self.assertIn("อาคาร 5", body["answer"])

    def test_ask_rejects_invalid_payloads(self):
        cases = [
            ("question ว่าง", {"question": "   "}),
            ("ไม่มี question", {}),
            ("question ไม่ใช่ข้อความ", {"question": 123}),
            ("history ผิดรูปแบบ", {"question": "ห้อง 543 อยู่ที่ไหน", "history": [["ถาม"]]}),
            ("history ไม่ใช่รายการ", {"question": "ห้อง 543 อยู่ที่ไหน", "history": "เมื่อกี้"}),
            ("history ยาวเกินกำหนด", {"question": "ห้อง 543 อยู่ที่ไหน", "history": [["ถาม", "ตอบ"]] * 9}),
            ("question ยาวเกิน", {"question": "ก" * (dev_server.guard.MAX_QUESTION_CHARS + 1)}),
            ("ไม่ใช่ object", ["ห้อง 543 อยู่ที่ไหน"]),
        ]
        for label, payload in cases:
            with self.subTest(label):
                status, body = self.ask(payload)
                self.assertEqual(status, 400)
                self.assertEqual(body["error"], "invalid_request")
                self.assertTrue(body["message"])

    def test_ask_rejects_non_json_body(self):
        status, headers, data = self.request("POST", "/api/ask", body=b"not json")
        self.assertEqual(status, 400)
        self.assertIn("application/json", headers["content-type"])
        self.assertEqual(json.loads(data.decode("utf-8"))["error"], "invalid_request")

    def test_unknown_api_path_returns_json_404(self):
        status, headers, data = self.request("GET", "/api/unknown")
        self.assertEqual(status, 404)
        self.assertIn("application/json", headers["content-type"])
        self.assertEqual(json.loads(data.decode("utf-8"))["error"], "not_found")

    def test_static_page_and_security_headers(self):
        status, headers, data = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers["content-type"])
        self.assertIn("ผู้ช่วยตอบคำถาม", data.decode("utf-8"))
        self.assertEqual(headers["x-content-type-options"], "nosniff")
        self.assertEqual(headers["referrer-policy"], "strict-origin-when-cross-origin")
        self.assertIn("default-src 'self'", headers["content-security-policy"])

    def test_static_assets_have_explicit_content_types(self):
        for path, expected in (
            ("/styles.css", "text/css"),
            ("/js/app.js", "text/javascript"),
            ("/js/config.js", "text/javascript"),
            ("/fonts/plex-sans-thai-400-thai.woff2", "font/woff2"),
        ):
            with self.subTest(path):
                status, headers, _ = self.request("GET", path)
                self.assertEqual(status, 200)
                self.assertIn(expected, headers["content-type"])

    def test_cannot_read_files_outside_web_directory(self):
        for path in ("/../ask.py", "/../rag_config.json", "/..%2fask.py"):
            with self.subTest(path):
                status, headers, data = self.request("GET", path)
                self.assertNotEqual(status, 200)
                self.assertNotIn(b"def answer_events", data)
                self.assertNotIn(b"ollama_url", data)


if __name__ == "__main__":
    unittest.main()

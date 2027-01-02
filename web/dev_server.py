#!/usr/bin/env python3
"""เซิร์ฟเวอร์สำหรับพัฒนา/พรีวิวหน้าเว็บผู้ช่วยตอบคำถาม (ไม่ใช่เซิร์ฟเวอร์สำหรับเปิดสู่อินเทอร์เน็ต)

รันจากโฟลเดอร์โปรเจกต์:
    py web/dev_server.py                 # http://127.0.0.1:8080
    py web/dev_server.py --port 9000 --host 0.0.0.0 --no-log

ทำสองอย่างด้วยไลบรารีมาตรฐานล้วน (ไม่ต้องติดตั้งเพิ่ม):
  1) เสิร์ฟไฟล์หน้าเว็บใน web/ (index.html, styles.css, js/, fonts/)
  2) เปิด /api/health และ /api/ask ตามสัญญาใน docs/WEB_UI.md
     โดยเรียก ask.answer_events ตัวเดียวกับ CLI คำตอบจากข้อเท็จจริงที่ยืนยันไว้จึงใช้ได้แม้ไม่ได้เปิด Ollama
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import traceback
import urllib.error
import urllib.request
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import ask  # noqa: E402
import guard  # noqa: E402
import rag_common as rc  # noqa: E402
import school_facts as sf  # noqa: E402

MAX_BODY_BYTES = 64 * 1024
MAX_HISTORY_ITEMS = 8
OLLAMA_TIMEOUT_SECS = 1.5

# ต้องตั้งเป็นส่วนหัว HTTP ที่เซิร์ฟเวอร์ ไม่ใช่ <meta> (และ CSP ต้องครอบ connect-src ของ apiBase ถ้าแยกโฮสต์)
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "X-Frame-Options": "SAMEORIGIN",
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
        "font-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'self'"
    ),
}


def invalid(message):
    return {"error": "invalid_request", "message": message}


class Assistant:
    """โหลดการตั้งค่า/ดัชนีครั้งเดียว แล้วตอบทีละคำถามผ่าน ask.answer_events ตามสัญญา API"""

    def __init__(self, log_enabled=True):
        self.log_enabled = log_enabled
        self._lock = threading.Lock()
        self._loaded = False
        self._cfg = None
        self._index = None

    def _load(self):
        if self._loaded:
            return
        self._loaded = True
        try:
            self._cfg = rc.load_rag_config(None)
        except rc.OllamaError:
            self._cfg = None
            return
        try:
            index = rc.load_index()
        except rc.OllamaError:
            index = None
        if index is not None and index["meta"]["embed_model"] != self._cfg["embed_model"]:
            index = None
        self._index = index

    def _model_online(self):
        url = str(self._cfg.get("ollama_url", "")).rstrip("/") + "/api/tags"
        try:
            with urllib.request.urlopen(url, timeout=OLLAMA_TIMEOUT_SECS) as response:
                return response.status == 200
        except (urllib.error.URLError, OSError, ValueError):
            return False

    def health(self):
        self._load()
        if self._cfg is None:
            return HTTPStatus.SERVICE_UNAVAILABLE, {
                "error": "unavailable",
                "message": "ระบบยังโหลดการตั้งค่าไม่ได้ (ตรวจสอบ rag_config.json)",
            }
        index_loaded = self._index is not None
        model_online = self._model_online()
        notes = []
        if not index_loaded:
            notes.append("ยังไม่มีดัชนีค้นเว็บ (รัน py index.py)")
        if not model_online:
            notes.append("ยังติดต่อ Ollama ไม่ได้ คำตอบจากข้อมูลที่ยืนยันไว้ยังใช้ได้ แต่การค้นด้วยโมเดลจะใช้ไม่ได้")
        body = {
            "status": "ok" if not notes else "degraded",
            "school": self._cfg.get("school_name", ""),
            "checked_on": sf.CHECKED_ON,
            "stale": sf.is_stale(),
            "model_online": model_online,
            "index_loaded": index_loaded,
        }
        if notes:
            body["note"] = " · ".join(notes)
        return HTTPStatus.OK, body

    def ask(self, payload):
        if not isinstance(payload, dict):
            return HTTPStatus.BAD_REQUEST, invalid("ต้องส่ง JSON object")
        question = payload.get("question")
        if not isinstance(question, str) or not question.strip():
            return HTTPStatus.BAD_REQUEST, invalid("ต้องมีคำถาม (question)")
        question = question.strip()
        if len(question) > guard.MAX_QUESTION_CHARS:
            return HTTPStatus.BAD_REQUEST, invalid(f"คำถามยาวเกิน {guard.MAX_QUESTION_CHARS} ตัวอักษร")
        history = payload.get("history") or []
        if not isinstance(history, list) or len(history) > MAX_HISTORY_ITEMS:
            return HTTPStatus.BAD_REQUEST, invalid(f"history ต้องเป็นรายการคำถาม-คำตอบ ไม่เกิน {MAX_HISTORY_ITEMS} รอบ")
        clean = []
        for item in history:
            if (
                not isinstance(item, (list, tuple))
                or len(item) != 2
                or not all(isinstance(part, str) for part in item)
            ):
                return HTTPStatus.BAD_REQUEST, invalid("history แต่ละรายการต้องเป็น [คำถาม, คำตอบ]")
            clean.append((item[0], item[1]))

        self._load()
        if self._cfg is None:
            return HTTPStatus.SERVICE_UNAVAILABLE, {
                "error": "unavailable",
                "message": "ระบบยังโหลดการตั้งค่าไม่ได้ ลองใหม่อีกครั้ง",
            }

        with self._lock:  # ตอบทีละคำถาม: Ollama บนการ์ดจอเดียวไม่ควรรับหลายคำถามพร้อมกัน
            done = None
            for kind, value in ask.answer_events(
                self._cfg, self._index, question, show=False, history=clean, log_enabled=self.log_enabled
            ):
                if kind == "done":
                    done = value
        if not done:
            return HTTPStatus.INTERNAL_SERVER_ERROR, {
                "error": "internal",
                "message": "ขออภัย ตอบคำถามนี้ไม่สำเร็จ ลองใหม่อีกครั้ง",
            }

        text = str(done.get("text") or "")
        references = "\n\n" + ask.SOURCES_MARKER
        if references in text:
            text = text.split(references, 1)[0].rstrip()
        sources = []
        for position, source in enumerate(done.get("sources") or [], 1):
            if not isinstance(source, dict):
                continue
            try:
                score = round(float(source.get("score", 0.0)), 2)
            except (TypeError, ValueError):
                score = 0.0
            sources.append(
                {
                    "n": int(source.get("n", position)),
                    "url": str(source.get("url", "")),
                    "label": str(source.get("label", "")),
                    "score": score,
                }
            )
        body = {
            "answer": text,
            "kind": str(done.get("kind") or ""),
            "sources": sources,
            "secs": round(float(done.get("secs") or 0.0), 2),
        }
        return HTTPStatus.OK, body


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".html": "text/html; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".js": "text/javascript; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".woff2": "font/woff2",
        ".svg": "image/svg+xml",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB_DIR), **kwargs)

    def end_headers(self):
        for name, value in SECURITY_HEADERS.items():
            self.send_header(name, value)
        # หน้าเว็บแก้ไขบ่อยระหว่างพัฒนา: ให้เบราว์เซอร์ตรวจไฟล์ใหม่ทุกครั้งแทนการใช้แคชเดิม
        if (self.path or "").split("?", 1)[0].lower().endswith((".html", ".css", ".js")):
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def _send_json(self, status, payload):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/api/health":
            status, payload = self.server.assistant.health()
            self._send_json(status, payload)
            return
        if path.startswith("/api/"):
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found", "message": "ไม่พบ API นี้"})
            return
        super().do_GET()

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        if path != "/api/ask":
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found", "message": "ไม่พบ API นี้"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = -1
        if length < 0 or length > MAX_BODY_BYTES:
            self.close_connection = True
            self._send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, invalid("ข้อความที่ส่งใหญ่เกินกำหนด"))
            return
        raw = self.rfile.read(length) if length else b""
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(HTTPStatus.BAD_REQUEST, invalid("เนื้อหาต้องเป็น JSON"))
            return
        try:
            status, body = self.server.assistant.ask(payload)
        except Exception:  # ไม่ส่งรายละเอียดภายในถึงผู้ใช้
            traceback.print_exc(file=sys.stderr)
            status, body = HTTPStatus.INTERNAL_SERVER_ERROR, {
                "error": "internal",
                "message": "ขออภัย ตอบคำถามนี้ไม่สำเร็จ ลองใหม่อีกครั้ง",
            }
        self._send_json(status, body)

    def log_message(self, format, *args):
        sys.stderr.write("[web] %s - %s\n" % (self.address_string(), format % args))


def create_server(host="127.0.0.1", port=8080, log_enabled=True):
    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    server.assistant = Assistant(log_enabled=log_enabled)
    return server


def main(argv=None):
    parser = argparse.ArgumentParser(description="รันเซิร์ฟเวอร์หน้าเว็บผู้ช่วยตอบคำถาม (สำหรับพัฒนา/พรีวิว)")
    parser.add_argument("--host", default="127.0.0.1", help="ที่อยู่ที่ให้เซิร์ฟเวอร์รอรับ (ค่าเริ่มต้น 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8080, help="พอร์ต (ค่าเริ่มต้น 8080)")
    parser.add_argument("--no-log", action="store_true", help="ไม่บันทึกคำถาม/คำตอบลง data/ask_log.txt")
    args = parser.parse_args(argv)
    server = create_server(args.host, args.port, log_enabled=not args.no_log)
    print(f"หน้าเว็บพร้อมที่ http://{args.host}:{args.port}/  (Ctrl+C เพื่อหยุด)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

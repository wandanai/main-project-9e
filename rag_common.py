"""ตัวช่วยที่ index.py และ ask.py ใช้ร่วมกัน (ไม่ต้องติดตั้งไลบรารีเพิ่ม)

ส่วนประกอบ:
  1) โหลดข้อมูลหน้าเว็บที่ทำความสะอาดแล้ว (data/clean) และตัดบรรทัดที่ซ้ำข้ามหลายหน้า
  2) ตัดข้อความเป็นท่อน (chunk)
  3) เรียก Ollama: แปลงเป็นเวกเตอร์ (embedding) และถามตอบ (chat)
  4) ค้นท่อนที่ใกล้คำถามที่สุดด้วย cosine similarity
"""
import hashlib
import json
import logging
import math
import os
import re
import uuid
from array import array
from collections import Counter
from collections.abc import Iterator
from operator import mul
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import requests

_np: Any = None
try:  # ไม่บังคับ: ถ้ามี numpy การค้นหาจะเร็วขึ้นมาก ถ้าไม่มีก็ใช้โค้ด Python ล้วนเหมือนเดิม
    import numpy
    _np = numpy
except ImportError:  # pragma: no cover - ขึ้นกับเครื่อง
    pass

ROOT = Path(__file__).parent
DATA = ROOT / "data"
CLEAN = DATA / "clean"
INDEX = DATA / "index"
KNOWLEDGE = ROOT / "knowledge"

CONNECT_MSG = (
    "เชื่อมต่อ Ollama ไม่ได้ ตรวจว่า Ollama เปิดอยู่ (ไอคอนในถาดระบบ) "
    "หรือเปิด http://localhost:11434 ในเบราว์เซอร์ ควรขึ้นว่า Ollama is running"
)


class OllamaError(Exception):
    """ข้อผิดพลาดจากการเรียก Ollama (ข้อความอ่านเข้าใจได้)"""


# ------------------------------------------------------------------ ตั้งค่า
def load_rag_config(path=None):
    """Load and validate runtime settings before any network/model operation."""
    p = Path(path) if path else ROOT / "rag_config.json"
    try:
        cfg = json.loads(p.read_text(encoding="utf-8"))
    except OSError as exc:
        raise OllamaError(f"อ่านไฟล์ตั้งค่าไม่ได้: {p} ({exc.__class__.__name__})") from exc
    except UnicodeDecodeError as exc:
        raise OllamaError(f"ไฟล์ตั้งค่าต้องเข้ารหัสแบบ UTF-8: {p}") from exc
    except json.JSONDecodeError as exc:
        raise OllamaError(f"ไฟล์ตั้งค่า JSON ไม่ถูกต้อง: {p} บรรทัด {exc.lineno}") from exc
    if not isinstance(cfg, dict):
        raise OllamaError("ไฟล์ rag_config.json ต้องเป็น JSON object")

    required = (
        "school_name", "ollama_url", "embed_model", "chat_model", "num_ctx",
        "chunk_chars", "overlap_lines", "top_k", "candidate_k", "min_score",
        "temperature", "repeat_penalty", "max_answer_tokens", "no_answer_text",
    )
    missing = [key for key in required if key not in cfg]
    if missing:
        raise OllamaError("ขาดค่าตั้งค่าที่จำเป็น: " + ", ".join(missing))

    endpoint = urlparse(str(cfg["ollama_url"]))
    if endpoint.scheme not in ("http", "https") or not endpoint.hostname or endpoint.username or endpoint.password:
        raise OllamaError("ollama_url ต้องเป็น HTTP(S) URL ที่มี hostname และไม่มี username/password")
    cfg["ollama_url"] = str(cfg["ollama_url"]).rstrip("/")
    for key in ("school_name", "embed_model", "chat_model", "no_answer_text"):
        if not isinstance(cfg[key], str) or not cfg[key].strip():
            raise OllamaError(f"ค่า {key} ต้องเป็นข้อความที่ไม่ว่าง")

    def bounded_int(key, minimum, maximum):
        value = cfg[key]
        if not isinstance(value, int) or isinstance(value, bool) or not minimum <= value <= maximum:
            raise OllamaError(f"ค่า {key} ต้องเป็นจำนวนเต็มระหว่าง {minimum} ถึง {maximum}")

    bounded_int("num_ctx", 512, 131072)
    bounded_int("chunk_chars", 100, 10000)
    bounded_int("overlap_lines", 0, 100)
    bounded_int("top_k", 1, 20)
    bounded_int("candidate_k", 1, 1000)
    bounded_int("max_answer_tokens", 16, 32768)
    if cfg["candidate_k"] < cfg["top_k"]:
        raise OllamaError("candidate_k ต้องไม่น้อยกว่า top_k")
    for key, low, high in (("min_score", 0.0, 1.0), ("temperature", 0.0, 2.0), ("repeat_penalty", 0.1, 3.0)):
        value = cfg[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
            raise OllamaError(f"ค่า {key} ต้องอยู่ระหว่าง {low} ถึง {high}")
    # ค่าที่ index.py ใช้ตอนเตรียมหน้าเว็บ: ask.py ไม่ต้องใช้ จึงตรวจเมื่อมีระบุ
    for key, low, high in (("dup_min_pages", 1, 1000000), ("dup_min_line_chars", 0, 10000), ("min_page_chars", 0, 100000)):
        if key in cfg:
            bounded_int(key, low, high)
    batch = cfg.get("embed_batch_size", 4)
    if not isinstance(batch, int) or isinstance(batch, bool) or not 1 <= batch <= 64:
        raise OllamaError("ค่า embed_batch_size ต้องเป็นจำนวนเต็มระหว่าง 1 ถึง 64")
    context_chars = cfg.get("max_context_chars", 4200)
    if not isinstance(context_chars, int) or isinstance(context_chars, bool) or not 1200 <= context_chars <= 20000:
        raise OllamaError("ค่า max_context_chars ต้องเป็นจำนวนเต็มระหว่าง 1200 ถึง 20000")
    eval_accuracy = cfg.get("rag_eval_min_accuracy", 0.95)
    if isinstance(eval_accuracy, bool) or not isinstance(eval_accuracy, (int, float)) or not 0.5 <= eval_accuracy <= 1.0:
        raise OllamaError("ค่า rag_eval_min_accuracy ต้องอยู่ระหว่าง 0.5 ถึง 1.0")
    expansions = cfg.get("query_expansions", [])
    if not isinstance(expansions, list):
        raise OllamaError("query_expansions ต้องเป็นรายการ")
    for i, rule in enumerate(expansions):
        if not isinstance(rule, dict) or not isinstance(rule.get("when"), str) or not isinstance(rule.get("queries"), list):
            raise OllamaError(f"query_expansions รายการที่ {i + 1} มีรูปแบบไม่ถูกต้อง")
        try:
            re.compile(rule["when"], re.IGNORECASE)
        except re.error as exc:
            raise OllamaError(f"รูปแบบ regex ใน query_expansions รายการที่ {i + 1} ไม่ถูกต้อง") from exc
        if any(not isinstance(query, str) for query in rule["queries"]):
            raise OllamaError(f"queries ใน query_expansions รายการที่ {i + 1} ต้องเป็นข้อความ")
        try:
            for query in rule["queries"]:
                query.format(question="", school="")
        except (KeyError, IndexError, ValueError, AttributeError) as exc:
            raise OllamaError(f"query_expansions รายการที่ {i + 1} ใช้ได้เฉพาะ {{question}} และ {{school}}") from exc
    bonus = cfg.get("knowledge_bonus", 0.0)
    if isinstance(bonus, bool) or not isinstance(bonus, (int, float)) or not 0.0 <= bonus <= 1.0:
        raise OllamaError("ค่า knowledge_bonus ต้องอยู่ระหว่าง 0.0 ถึง 1.0")
    if "knowledge_chunk_chars" in cfg:
        bounded_int("knowledge_chunk_chars", 100, 10000)
    patterns = cfg.get("skip_url_patterns", [])
    try:
        if not isinstance(patterns, list):
            raise TypeError
        for pattern in patterns:
            re.compile(pattern)
    except (TypeError, re.error) as exc:
        raise OllamaError("skip_url_patterns ต้องเป็นรายการ regex ที่ถูกต้อง") from exc
    return cfg


# ------------------------------------------------------------------ โหลดและเตรียมหน้า
def redact_sensitive_text(text):
    """Mask common credentials and identifiers in knowledge files and local QA logs."""
    email_re = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
    id_re = re.compile(r"(?<!\d)\d(?:[-\s]?\d){12}(?!\d)")
    # ชื่อระบบหลังคำว่ารหัสผ่านไม่ใช่ค่ารหัส; ถ้ามีค่าติดมา (abc, ./abc) ถือว่าทั้งก้อนเป็นค่าและต้องปิด
    name = (r"(?:rms|wi-?fi|ไวไฟ|ศธ\.?\s*0?2|std\s*\.?\s*(?:2018|02)|e-?mail|อีเมล|gmail|facebook|เฟ[ซส](?:บุ๊[กค])?|"
            r"line|ไลน์|vlcloud|ivers|admission)")
    value_char = r"[A-Za-z0-9!@#$%^&*_\-]"
    system = rf"{name}(?:\s*(?:/|,|และ|กับ|หรือ)\s*{name})*(?!{value_char})(?![./]{value_char})"
    credential_re = re.compile(
        r"((?:รหัสผ่าน|password|passwd|พาสเวิร์ด|username|ชื่อผู้ใช้|รหัส(?=\s*(?:คือ|[:=])(?!\s*\d{5}-\d{4})\s*[A-Za-z0-9!@#$%^&*_\-])|(?<![a-z])(?:pass|pw)(?=\s*[:=])|พาส(?!เวิร์ด))"
        rf"(?:(?:\s*ของ)?\s*(?:เข้า)?(?:\s*ระบบ)?\s*{system}"
        r"(?:\s*(?:ของ)?\s*(?:วิทยาลัย(?:เทคนิคน่าน)?|โรงเรียน|ห้องสมุด))?(?:\s*(?:ใหม่|เก่า|เดิม))?)?"
        r"(?:\s*(?:ของ)?\s*(?:ฉัน|ผม|หนู|เรา))?"
        r"\s*(?:(?:คือ|is|[:=])\s*|เป็น\s*(?=[A-Za-z0-9!@#$%^&*_\-]{3,})|\s+"
        rf"(?!{system})(?=[A-Za-z0-9!@#$%^&*_\-]{{3,}})))([^\s,;]+)", re.IGNORECASE
    )
    comma_re = re.compile(  # "password wifi,abc123" : ค่าหลังจุลภาคที่มีตัวเลขปนคือค่ารหัส
        rf"((?:รหัสผ่าน|password|passwd|พาสเวิร์ด)(?:\s*ของ)?\s*(?:เข้า)?(?:\s*ระบบ)?\s*{system}\s*,\s*)"
        rf"(?!{system})((?=[A-Za-z!@#$%^&*_\-]*\d)[A-Za-z0-9!@#$%^&*_\-]{{4,}})", re.IGNORECASE)
    mobile_re = re.compile(r"(?<!\d)(?:\+66[-.\s]?|[0๐])[689๖๘๙]\d[-.\s]?\d{3}[-.\s]?\d{4}(?!\d)")
    student_id_re = re.compile(r"(?<![\d./=_-])\d{10,11}(?![\d./_-])")
    secret_query_re = re.compile(r"([?&](?:token|session|auth|password|passwd|csrf|secret|ticket|code|email|username|student|phone|national.?id)=[^&#\s]+)", re.IGNORECASE)
    own_code_re = re.compile(  # "รหัส rms ของหนู 1234" / "รหัส rms 1234"
        r"(รหัส(?:\s*(?:ผ่าน|เข้า))?(?:\s*(?:rms|ศธ\.?\s*02|wi-?fi))?(?:\s*(?:ของ)?\s*(?:ฉัน|ผม|หนู|เรา))?"
        r"\s*(?:คือ|เป็น)?\s*)((?=[A-Za-z!@#$%^&*_\-]*\d)[A-Za-z0-9!@#$%^&*_\-]{4,})(?![A-Za-z0-9])", re.IGNORECASE)
    trusted_domains = ("technicnan.ac.th", "vec.go.th")
    out = []
    for line in text.splitlines():
        line = credential_re.sub(r"\1[ปกปิด]", line)
        line = own_code_re.sub(r"\1[ปกปิด]", line)
        line = comma_re.sub(r"\1[ปกปิด]", line)
        line = secret_query_re.sub(lambda match: match.group(0).split("=", 1)[0] + "=[ปกปิด]", line)
        line = id_re.sub("[เลขระบุตัวบุคคล]", line)
        line = mobile_re.sub("[เบอร์ส่วนตัว]", line)
        line = student_id_re.sub("[เลขระบุตัวบุคคล]", line)
        def replace_email(match):
            domain = match.group(0).rsplit("@", 1)[-1].lower()
            if any(domain == trusted or domain.endswith("." + trusted) for trusted in trusted_domains):
                return match.group(0)
            return "[อีเมลส่วนตัว]"
        out.append(email_re.sub(replace_email, line))
    return "\n".join(out)


def load_pages():
    """อ่านหน้าที่ทำความสะอาดแล้วและข้อมูลส่วนกลางแยกตามโดเมน"""
    pages = []
    for f in sorted(CLEAN.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        if not d.get("url"):
            continue
        pages.append({
            "url": d["url"], "depth": d.get("depth", 0), "text": d.get("text", ""),
            "source_url": d.get("source_url", ""), "kind": d.get("kind", "web"),
        })
    pages.sort(key=lambda p: (p["depth"], p["url"]))

    site_info_files = sorted(CLEAN.glob("_site_info_*.txt"))
    for info in site_info_files:
        host = info.stem[len("_site_info_"):].replace("_", ".")
        text = info.read_text(encoding="utf-8").strip()
        if not text:
            continue
        same_host = [p for p in pages if (urlparse(p["url"]).hostname or "").lower() == host.lower()]
        source_url = f"https://{host}/"
        if same_host:
            u = urlparse(same_host[0]["url"])
            source_url = f"{u.scheme}://{u.netloc}/"
        pages.insert(0, {
            "url": source_url, "depth": -1, "kind": "site_info",
            "text": f"ข้อมูลทั่วไปของเว็บไซต์ {host} (ที่อยู่ ติดต่อ เมนู)\n{text}",
        })

    legacy = CLEAN / "_site_info.txt"
    if not site_info_files and pages and legacy.exists():
        text = legacy.read_text(encoding="utf-8").strip()
        if text:
            u = urlparse(pages[0]["url"])
            pages.insert(0, {
                "url": f"{u.scheme}://{u.netloc}/", "depth": -1, "kind": "site_info",
                "text": "ข้อมูลทั่วไปของเว็บไซต์ (ที่อยู่ ติดต่อ เมนู)\n" + text,
            })
    return pages


def prepare_pages(pages, cfg):
    """ตัดบรรทัดซ้ำภายในแต่ละโดเมน โดยไม่ให้เว็บหนึ่งกลบเนื้อหาอีกเว็บ"""
    missing = [key for key in ("dup_min_pages", "dup_min_line_chars", "min_page_chars") if key not in cfg]
    if missing:
        raise OllamaError("ขาดค่าตั้งค่าที่จำเป็นสำหรับสร้างดัชนี: " + ", ".join(missing))
    min_pages, min_chars = cfg["dup_min_pages"], cfg["dup_min_line_chars"]
    freq_by_host = {}
    def host_key(url):
        return (urlparse(url).hostname or url).lower()
    for page in pages:
        host = host_key(page["url"])
        freq_by_host.setdefault(host, Counter()).update(
            {line.strip() for line in page["text"].splitlines() if line.strip()}
        )

    stats = {"pages_in": len(pages), "dup_lines_dropped": 0, "chars_before": 0, "chars_after": 0,
             "skipped": []}
    kept_first, docs = set(), []
    skip_res = [re.compile(x, re.IGNORECASE) for x in cfg.get("skip_url_patterns", [])]
    for page in pages:
        if any(rule.search(page["url"]) for rule in skip_res):
            stats["skipped"].append((page["url"], "ตรงกับ skip_url_patterns"))
            continue
        host = host_key(page["url"])
        freq = freq_by_host[host]
        lines = [line.strip() for line in page["text"].splitlines() if line.strip()]
        stats["chars_before"] += sum(len(line) + 1 for line in lines)
        out = []
        for line in lines:
            key = (host, line)
            if len(line) >= min_chars and freq[line] >= min_pages:
                if key in kept_first:
                    stats["dup_lines_dropped"] += 1
                    continue
                kept_first.add(key)
            out.append(line)
        text = "\n".join(out)
        if len(text) < cfg["min_page_chars"]:
            stats["skipped"].append((page["url"], f"เนื้อหาเหลือน้อย ({len(text)} ตัวอักษร)"))
            continue
        stats["chars_after"] += len(text)
        docs.append({"url": page["url"], "lines": out, "kind": page.get("kind", "web")})
    stats["pages_used"] = len(docs)
    return docs, stats


# ------------------------------------------------------------------ ตัดท่อน
def chunk_lines(lines, target, overlap):
    chunks, cur, size, new = [], [], 0, 0
    for ln in lines:
        parts = [ln[i:i + target] for i in range(0, len(ln), target)] if len(ln) > target * 1.5 else [ln]
        for part in parts:
            if cur and new > 0 and size + len(part) > target:
                chunks.append("\n".join(cur))
                cur = cur[-overlap:] if overlap else []
                size, new = sum(len(x) + 1 for x in cur), 0
            cur.append(part)
            size += len(part) + 1
            new += 1
    if cur and new > 0:
        chunks.append("\n".join(cur))
    return chunks


def system_for_url(url):
    host = (urlparse(url).hostname or "").lower().removeprefix("www.")
    if host == "rms.technicnan.ac.th":
        return "rms"
    if host in {"std2018.vec.go.th", "student.vec.go.th"}:
        return "std02"
    if host == "nan.vlcloud.net":
        return "library"
    if host == "admission.vec.go.th":
        return "admission"
    if host == "sites.google.com":
        return "studentloan"
    return "general"


def build_chunks(docs, cfg):
    """สร้างท่อนโดย deduplicate ภายในแหล่งเดียวกัน ไม่ตัดแหล่งอ้างอิงข้ามเว็บไซต์"""
    out, seen = [], set()
    for d in docs:
        lines = d["lines"]
        if not lines:
            continue
        label = lines[0][:70]
        header = " / ".join(lines[:4])[:160]
        host = (urlparse(d["url"]).hostname or d["url"]).lower()
        for i, ch in enumerate(chunk_lines(lines, cfg["chunk_chars"], cfg["overlap_lines"])):
            text = ch if i == 0 else f"{header}\n{ch}"
            key = (host, re.sub(r"\s+", "", text))
            if key in seen:
                continue
            seen.add(key)
            out.append({
                "url": d["url"], "label": label, "text": text,
                "kind": d.get("kind", "web"), "system": system_for_url(d["url"]),
            })
    return out


# ------------------------------------------------------------------ โฟลเดอร์ความรู้ (knowledge/)
PLACEHOLDER = re.compile(r"\[(ใส่|กรอก|TODO)[^\]]*\]")
SOURCE_LINE = re.compile(r"^(แหล่งที่มา|source)\s*[:：]\s*(.+)$", re.IGNORECASE)
SYSTEM_LINE = re.compile(r"^ระบบ\s*[:：]\s*(rms|std02|library|admission|studentloan)$", re.IGNORECASE)


def _read_pdf_file(path):
    try:
        from pypdf import PdfReader
    except ImportError:
        return None
    try:
        return "\n".join((p.extract_text() or "") for p in PdfReader(str(path)).pages)
    except Exception:  # pypdf โยนข้อผิดพลาดได้หลายชนิด: ไฟล์เสียหนึ่งไฟล์ต้องไม่ทำให้ทั้งชุดล้ม
        logging.getLogger(__name__).warning("อ่าน PDF ไม่ได้: %s", path.name, exc_info=True)
        return None


def load_knowledge_chunks(cfg):
    """อ่านไฟล์ .md/.txt/.pdf ใน knowledge/ (ที่คนเขียนหรือตรวจสอบเอง) แล้วตัดเป็นท่อนตามหัวข้อ

    กติกาความปลอดภัย:
      - ไฟล์ที่ชื่อขึ้นต้นด้วย _ ถือเป็นแม่แบบ/คู่มือ ไม่นำเข้า
      - ไฟล์ที่ยังมีช่อง [ใส่...] / [กรอก...] / [TODO...] ค้างอยู่ จะไม่นำเข้า (กันเอาแม่แบบที่ยังไม่กรอกไปตอบ)
      - บรรทัด 'แหล่งที่มา: ...' ในไฟล์จะถูกใช้เป็นแหล่งอ้างอิงที่ผู้ใช้เห็น
    คืน (chunks, ไฟล์ที่ใช้, [(ไฟล์ที่ข้าม, เหตุผล)])
    """
    chunks, used, skipped = [], [], []
    if not KNOWLEDGE.exists():
        return chunks, used, skipped
    size = cfg.get("knowledge_chunk_chars", 1200)
    for path in sorted(KNOWLEDGE.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in (".md", ".txt", ".pdf"):
            continue
        rel = path.relative_to(KNOWLEDGE).as_posix()
        if path.name.startswith("_"):
            skipped.append((rel, "ชื่อไฟล์ขึ้นต้นด้วย _ (แม่แบบ/คู่มือ)"))
            continue
        if path.suffix.lower() == ".pdf":
            text = _read_pdf_file(path)
            if not text or not text.strip():
                skipped.append((rel, "อ่านข้อความจาก PDF ไม่ได้ (รูปสแกน หรือยังไม่ได้ติดตั้ง pypdf)"))
                continue
        else:
            text = path.read_text(encoding="utf-8-sig", errors="replace")
        text = redact_sensitive_text(text)
        if PLACEHOLDER.search(text):
            skipped.append((rel, "ยังมีช่อง [ใส่...] ที่ยังไม่ได้กรอก"))
            continue

        lines = [ln.rstrip() for ln in text.splitlines()]
        source, title, system = f"knowledge/{rel}", path.stem, "general"
        for ln in lines:
            source_match = SOURCE_LINE.match(ln.strip())
            system_match = SYSTEM_LINE.match(ln.strip())
            if source_match:
                source = source_match.group(2).strip()
            if system_match:
                system = system_match.group(1).lower()
        for ln in lines:
            if ln.lstrip().startswith("#"):
                title = ln.lstrip("# ").strip() or title
                break

        sections, heading, body = [], title, []
        for ln in lines:
            if ln.lstrip().startswith("#"):
                if any(x.strip() for x in body):
                    sections.append((heading, body))
                heading, body = ln.lstrip("# ").strip() or title, []
            elif ln.strip() and not SOURCE_LINE.match(ln.strip()) and not SYSTEM_LINE.match(ln.strip()):
                body.append(ln.strip())
        if any(x.strip() for x in body):
            sections.append((heading, body))

        n0 = len(chunks)
        for heading, body in sections:
            for part in chunk_lines(body, size, 2):
                tag = title if heading == title else f"{title} › {heading}"
                chunks.append({
                    "url": source, "label": tag[:70], "text": f"[{tag}]\n{part}",
                    "kind": "knowledge", "system": system,
                })
        if len(chunks) > n0:
            used.append(rel)
        else:
            skipped.append((rel, "ไม่มีเนื้อหา"))
    return chunks, used, skipped


def collect_chunks(cfg):
    """ท่อนทั้งหมดที่ดัชนีควรมีจากข้อมูลปัจจุบัน คืน (ท่อน, สถิติหน้าเว็บ, ไฟล์ความรู้ที่ใช้, ท่อนความรู้, ที่ข้าม)"""
    pages = load_pages()
    k_chunks, k_used, k_skipped = load_knowledge_chunks(cfg)
    docs, stats = prepare_pages(pages, cfg)
    return build_chunks(docs, cfg) + k_chunks, stats, k_used, k_chunks, k_skipped


_CHUNKING_KEYS = ("chunk_chars", "overlap_lines", "min_page_chars", "dup_min_pages", "dup_min_line_chars",
                  "knowledge_chunk_chars", "skip_url_patterns")


def _chunking_settings(cfg):
    return {key: cfg.get(key) for key in _CHUNKING_KEYS}


def chunk_fingerprint(chunks):
    """ลายนิ้วมือของเนื้อหาท่อน (ไม่ขึ้นกับเวลาแก้ไฟล์หรือเวลาที่ crawl)"""
    data = [[c.get(key, "") for key in ("url", "label", "text", "kind", "system")] for c in chunks]
    return hashlib.sha256(json.dumps(data, ensure_ascii=False).encode("utf-8", errors="replace")).hexdigest()


def index_staleness(meta, cfg):
    """คืนข้อความเตือนถ้าดัชนีอาจไม่ตรงกับข้อมูลปัจจุบัน หรือ None"""
    rebuild = "กรุณารัน py index.py เพื่อสร้างดัชนีใหม่"
    if not meta.get("fingerprint"):
        return f"ดัชนีรุ่นเก่าไม่มีข้อมูลสำหรับตรวจความล้าสมัย {rebuild}"
    if meta.get("chunking") != _chunking_settings(cfg):
        return f"ค่าตัดท่อนเปลี่ยนหลังสร้างดัชนี {rebuild}"
    try:
        current = chunk_fingerprint(collect_chunks(cfg)[0])
    except (OllamaError, OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        return f"ตรวจไม่ได้ว่าดัชนีตรงกับข้อมูลปัจจุบันหรือไม่ ({exc.__class__.__name__})"
    if current != meta["fingerprint"]:
        return f"ข้อมูลใน knowledge/ หรือ data/clean เปลี่ยนหลังสร้างดัชนี {rebuild}"
    return None


# ------------------------------------------------------------------ เรียก Ollama
def _call(cfg, path, body, stream=False):
    try:
        return requests.post(cfg["ollama_url"] + path, json=body, timeout=600, stream=stream)
    except requests.ConnectionError:
        raise OllamaError(CONNECT_MSG)
    except requests.Timeout:
        raise OllamaError("Ollama ตอบช้าเกินกำหนด (ลองโมเดลที่เล็กลง หรือลด num_ctx)")
    except requests.RequestException as e:
        raise OllamaError(f"เรียก Ollama ไม่สำเร็จ: {e.__class__.__name__}")


def _model_missing(r):
    return r.status_code == 404 and "model" in r.text.lower()


def _vectors_from(response, key):
    """อ่านเวกเตอร์จากคำตอบ Ollama; รูปแบบผิดต้องกลายเป็น OllamaError ไม่ใช่ล้มทั้งโปรแกรม"""
    try:
        value = response.json()[key]
        rows = value if key == "embeddings" else [value]
        if not isinstance(rows, list) or any(
            not isinstance(row, list) or any(type(x) not in (int, float) or not math.isfinite(x) for x in row)
            for row in rows
        ):
            raise TypeError("ไม่ใช่เวกเตอร์ตัวเลข")
    except (ValueError, KeyError, TypeError) as exc:
        raise OllamaError("Ollama ส่งข้อมูลผิดรูปแบบ กรุณาลองใหม่") from exc
    return rows


def embed_texts(cfg, texts, progress=None):
    model, vecs, legacy = cfg["embed_model"], [], False
    step = max(1, min(int(cfg.get("embed_batch_size", 4)), 64))
    for i in range(0, len(texts), step):
        batch = texts[i:i + step]
        final_batch = i + len(batch) >= len(texts)
        keep_alive = 0 if final_batch and cfg.get("unload_embed_after_use", True) else cfg.get("embed_keep_alive", "5m")
        if not legacy:
            r = _call(cfg, "/api/embed", {"model": model, "input": batch, "keep_alive": keep_alive})
            if _model_missing(r):
                raise OllamaError(f"ยังไม่ได้โหลดโมเดล {model} -> ollama pull {model}")
            if r.status_code == 200:
                vecs += _vectors_from(r, "embeddings")
            elif r.status_code == 404:
                legacy = True  # Ollama รุ่นเก่าไม่มี /api/embed
            else:
                raise OllamaError(f"Ollama ตอบ HTTP {r.status_code}: {r.text[:200]}")
        if legacy:
            for position, text in enumerate(batch):
                item_keep_alive = keep_alive
                if final_batch and cfg.get("unload_embed_after_use", True) and position < len(batch) - 1:
                    item_keep_alive = cfg.get("embed_keep_alive", "5m")
                r = _call(cfg, "/api/embeddings", {"model": model, "prompt": text, "keep_alive": item_keep_alive})
                if _model_missing(r):
                    raise OllamaError(f"ยังไม่ได้โหลดโมเดล {model} -> ollama pull {model}")
                if r.status_code != 200:
                    raise OllamaError(f"Ollama ตอบ HTTP {r.status_code}: {r.text[:200]}")
                vecs += _vectors_from(r, "embedding")
        if progress:
            progress(min(i + step, len(texts)), len(texts))
    if len(vecs) != len(texts) or any(not vector for vector in vecs):
        raise OllamaError("Ollama ส่งจำนวนเวกเตอร์ไม่ตรงกับข้อความที่ส่ง กรุณาลองสร้างดัชนีใหม่")
    dimensions = {len(vector) for vector in vecs}
    if len(dimensions) != 1:
        raise OllamaError("เวกเตอร์ embedding มีมิติไม่ตรงกัน กรุณาตรวจรุ่น Ollama/โมเดลแล้วสร้างดัชนีใหม่")
    return vecs


def normalize(v):
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def chat_stream(cfg, messages) -> Iterator[tuple[str, Any]]:
    """ส่งข้อความทีละส่วน: ('text', ข้อความ) ... แล้วปิดด้วย ('done', สถิติ)"""
    body = {
        "model": cfg["chat_model"],
        "messages": messages,
        "stream": True,
        "keep_alive": cfg.get("chat_keep_alive", 0),
        "options": {
            "temperature": cfg["temperature"],
            "repeat_penalty": cfg["repeat_penalty"],
            "num_predict": cfg["max_answer_tokens"],
            "num_ctx": cfg["num_ctx"],
        },
    }
    r = _call(cfg, "/api/chat", body, stream=True)
    if _model_missing(r):
        raise OllamaError(f"ยังไม่ได้โหลดโมเดล {cfg['chat_model']} -> ollama pull {cfg['chat_model']}")
    if r.status_code != 200:
        raise OllamaError(f"Ollama ตอบ HTTP {r.status_code}: {r.text[:200]}")
    stats = {}
    def lines():
        try:
            yield from r.iter_lines()
        except requests.RequestException as e:
            raise OllamaError(f"การเชื่อมต่อ Ollama หลุดระหว่างตอบ: {e.__class__.__name__}")
        finally:  # หยุดอ่านกลางคัน -> ปิดการเชื่อมต่อ Ollama จะหยุดสร้างคำตอบ
            close = getattr(r, "close", None)
            if close:
                close()

    for line in lines():
        if not line:
            continue
        try:
            d = json.loads(line)
        except ValueError:
            raise OllamaError("Ollama ส่งข้อมูลผิดรูปแบบ กรุณาลองใหม่")
        if not isinstance(d, dict):
            raise OllamaError("Ollama ส่งข้อมูลผิดรูปแบบ กรุณาลองใหม่")
        if "error" in d:
            raise OllamaError(str(d["error"])[:200])
        message = d.get("message", {})
        piece = message.get("content", "") if isinstance(message, dict) else None
        if not isinstance(piece, str):
            raise OllamaError("Ollama ส่งข้อมูลผิดรูปแบบ กรุณาลองใหม่")
        if piece:
            yield "text", piece
        if d.get("done"):
            stats = d
    yield "done", stats


# ------------------------------------------------------------------ เก็บ/โหลดดัชนี และค้น
def _write_atomic(path, writer, mode="w", encoding: str | None = "utf-8"):
    temporary = path.with_name(f"{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        with temporary.open(mode, encoding=encoding if "b" not in mode else None) as f:
            writer(f)
            f.flush()
            os.fsync(f.fileno())
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def save_index(chunks, vectors, cfg):
    if not chunks or len(chunks) != len(vectors):
        raise ValueError("จำนวนท่อนข้อความและเวกเตอร์ต้องตรงกันและห้ามว่าง")
    dimensions = {len(vector) for vector in vectors}
    if len(dimensions) != 1 or not dimensions.pop():
        raise ValueError("เวกเตอร์ต้องมีมิติเดียวกันและห้ามว่าง")
    if any(not isinstance(chunk, dict) or not isinstance(chunk.get("url"), str)
           or not isinstance(chunk.get("text"), str) for chunk in chunks):
        raise ValueError("ข้อมูลท่อนข้อความไม่ครบ url/text")

    INDEX.mkdir(parents=True, exist_ok=True)
    dim = len(vectors[0])
    flat = array("f")
    for vector in vectors:
        flat.extend(vector)
    generation = uuid.uuid4().hex
    vector_name = f"vectors-{generation}.f32"
    chunks_name = f"chunks-{generation}.json"
    _write_atomic(INDEX / vector_name, flat.tofile, mode="wb", encoding=None)
    _write_atomic(
        INDEX / chunks_name,
        lambda f: json.dump(chunks, f, ensure_ascii=False),
    )
    meta = {
        "embed_model": cfg["embed_model"], "dim": dim, "count": len(chunks),
        "vectors_file": vector_name, "chunks_file": chunks_name,
        "fingerprint": chunk_fingerprint(chunks), "chunking": _chunking_settings(cfg),
    }
    _write_atomic(
        INDEX / "meta.json",
        lambda f: json.dump(meta, f, ensure_ascii=False, indent=1),
    )
    for pattern, keep in (("vectors-*.f32", vector_name), ("chunks-*.json", chunks_name)):
        for old_file in INDEX.glob(pattern):
            if old_file.name != keep:
                old_file.unlink(missing_ok=True)
    for legacy_name in ("vectors.f32", "chunks.json"):
        (INDEX / legacy_name).unlink(missing_ok=True)


def load_index():
    meta_path = INDEX / "meta.json"
    if not meta_path.exists():
        return None
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if not isinstance(meta, dict):
            raise TypeError("metadata ต้องเป็น object")
        count, dim = meta.get("count"), meta.get("dim")
        if (not isinstance(count, int) or isinstance(count, bool) or count < 1
                or not isinstance(dim, int) or isinstance(dim, bool) or dim < 1
                or not isinstance(meta.get("embed_model"), str) or not meta["embed_model"]):
            raise ValueError("metadata มี count/dim/embed_model ไม่ถูกต้อง")

        def artifact_path(key, legacy):
            filename = meta.get(key, legacy)
            if not isinstance(filename, str) or Path(filename).name != filename:
                raise ValueError(f"ชื่อไฟล์ {key} ไม่ถูกต้อง")
            return INDEX / filename

        chunks_path = artifact_path("chunks_file", "chunks.json")
        vectors_path = artifact_path("vectors_file", "vectors.f32")
        chunks = json.loads(chunks_path.read_text(encoding="utf-8"))
        if (not isinstance(chunks, list) or len(chunks) != count
                or any(not isinstance(chunk, dict) or not isinstance(chunk.get("url"), str)
                       or not isinstance(chunk.get("text"), str) for chunk in chunks)):
            raise ValueError("จำนวนหรือรูปแบบ chunks ไม่ตรงกับ metadata")
        expected_bytes = count * dim * array("f").itemsize
        if vectors_path.stat().st_size != expected_bytes:
            raise ValueError("ขนาดไฟล์เวกเตอร์ไม่ตรงกับ metadata")
        vecs = array("f")
        with vectors_path.open("rb") as f:
            vecs.fromfile(f, count * dim)
        if len(vecs) != count * dim:
            raise ValueError("จำนวนเวกเตอร์ไม่ตรงกับ metadata")
        return {"meta": meta, "chunks": chunks, "vectors": vecs}
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError, EOFError, OverflowError) as exc:
        raise OllamaError(
            "ดัชนีค้นหาเสียหายหรือไม่ครบ กรุณารัน py index.py เพื่อสร้างใหม่ "
            f"(สาเหตุ: {exc.__class__.__name__})"
        ) from exc


def _search_ngrams(text):
    """สร้าง n-gram ภาษาไทยแบบไม่ต้องพึ่ง tokenizer เพื่อทน typo และคำติดกัน"""
    text = re.sub(r"[^\wก-๙]+", "", text.lower())
    if len(text) < 2:
        return {text} if text else set()
    return {text[i:i + n] for n in (2, 3, 4) for i in range(max(0, len(text) - n + 1))}


def _ranked_positions(index, qvecs, bonus, allowed, pool):
    """คืน [[(ตำแหน่งท่อน, คะแนน semantic), ...] ต่อคำถาม] เรียงตามคะแนน+โบนัส เฉพาะ `pool` อันดับแรก

    numpy: คูณเมทริกซ์ครั้งเดียวสำหรับทุกคำถาม (ดัชนีใหญ่และคำค้นหลายข้อก็ไม่ช้า)
    """
    dim, vecs, chunks = index["meta"]["dim"], index["vectors"], index["chunks"]
    if not chunks or not allowed:
        return [[] for _ in qvecs]
    if _np is not None:
        matrix = index.get("_np_matrix")
        if matrix is None:
            matrix = index["_np_matrix"] = _np.frombuffer(vecs, dtype=_np.float32).reshape(-1, dim)
        positions = _np.asarray(allowed)
        rows = matrix if len(allowed) == len(chunks) else matrix[positions]
        scores = rows @ _np.asarray(qvecs, dtype=_np.float32).T
        extra = _np.asarray([bonus[i] for i in allowed], dtype=_np.float32)
        out = []
        for column in range(scores.shape[1]):
            top = _np.argsort(-(scores[:, column] + extra), kind="stable")[:pool]
            out.append([(int(positions[i]), float(scores[i, column])) for i in top])
        return out
    out = []
    for qvec in qvecs:
        scored = [(i, sum(map(mul, vecs[i * dim:(i + 1) * dim], qvec))) for i in allowed]
        scored.sort(key=lambda x: -(x[1] + bonus[x[0]]))
        out.append(scored[:pool])
    return out


def source_key(chunk):
    """หน่วยที่จำกัด 2 ท่อน: knowledge/ นับต่อหัวข้อ (ไฟล์เดียวมีหลายเรื่องใช้ URL เดียว) หน้าเว็บนับต่อ URL"""
    if chunk.get("kind") == "knowledge":
        return chunk["url"], chunk.get("label", "")
    return chunk["url"], ""


def search_many(index, qvecs, k, queries, knowledge_bonus=0.0, pool=80, systems=None):
    """ค้นแบบผสม semantic + คำที่ตรงกัน สำหรับหลายคำค้นพร้อมกัน

    1) กรองระบบ (`systems`) ก่อนจัดอันดับ เพื่อไม่ให้ท่อนของระบบอื่นกินที่จนเหลือผลว่าง
    2) คิดคะแนน semantic   3) ปรับด้วยคำที่ตรงกันเฉพาะ `pool` ท่อนบนสุด (n-gram ของท่อนคิดครั้งเดียวแล้วจำไว้)
    4) ท่อนจาก knowledge/ ได้โบนัสเล็กน้อย   5) จำกัดไม่เกิน 2 ท่อนต่อแหล่ง (ดู source_key)
    """
    chunks = index["chunks"]
    bonus = [knowledge_bonus if c.get("kind") == "knowledge" else 0.0 for c in chunks]
    allowed = [i for i, c in enumerate(chunks) if not systems or c.get("system", "general") in systems]
    grams = index.setdefault("_ngrams", {})
    results = []
    for query, ranked in zip(queries, _ranked_positions(index, qvecs, bonus, allowed, pool)):
        qset = _search_ngrams(query)
        scored = []
        for i, semantic in ranked:
            if qset:
                own = grams.get(i)
                if own is None:
                    own = grams[i] = _search_ngrams(chunks[i]["text"])
                lex = len(qset & own) / len(qset)
            else:
                lex = 0.0
            scored.append((semantic * 0.8 + lex * 0.2 + bonus[i], chunks[i]))
        scored.sort(key=lambda x: -x[0])
        selected, per_url = [], Counter()
        for score, chunk in scored:
            if per_url[source_key(chunk)] >= 2:
                continue
            selected.append((score, chunk))
            per_url[source_key(chunk)] += 1
            if len(selected) == k:
                break
        results.append(selected)
    return results


def search(index, qvec, k, query="", knowledge_bonus=0.0, pool=80, systems=None):
    """ค้นหนึ่งคำค้น (ดู search_many)"""
    return search_many(index, [qvec], k, [query], knowledge_bonus, pool, systems)[0]


def warmup(cfg):
    """โหลดโมเดลทั้งสองเข้าหน่วยความจำล่วงหน้า เพื่อไม่ให้คำถามแรกต้องรอ; ล้มเหลวได้โดยไม่กระทบการใช้งาน"""
    try:
        if cfg.get("chat_keep_alive", 0) not in (0, "0"):
            _call(cfg, "/api/chat", {"model": cfg["chat_model"], "messages": [], "stream": False,
                                     "keep_alive": cfg["chat_keep_alive"], "options": {"num_ctx": cfg["num_ctx"]}})
        if not cfg.get("unload_embed_after_use", True):
            _call(cfg, "/api/embed", {"model": cfg["embed_model"], "input": "สวัสดี",
                                      "keep_alive": cfg.get("embed_keep_alive", "5m")})
    except OllamaError:
        pass

#!/usr/bin/env python3
"""ขั้นที่ 1: ดึงข้อความจากหน้าเว็บของโรงเรียนมาเก็บเป็นไฟล์ (ยังไม่ใช้ Ollama)

คำสั่ง:
  python crawl.py list    ดูว่าจะดึงอะไรบ้าง (ดึงแค่หน้าเริ่มต้น ไม่บันทึกอะไร)
  python crawl.py run     ดึงทุกหน้าตามที่ตั้งไว้ แล้วเก็บลง data/raw/
  python crawl.py pdf     โหลดและอ่านข้อความจาก PDF ที่เจอตอน run (เก็บแคชใน data/pdf/ รันซ้ำเพื่อทำต่อ)
  python crawl.py clean   ทำความสะอาดทุกอย่าง (ออฟไลน์ ไม่เรียกเน็ต) ซ่อนอีเมลส่วนตัว รวม PDF ที่เก็บไว้

หลักการสำคัญ:
  - ดึงเฉพาะโดเมนที่ระบุใน config.json และข้ามหน้าที่ตรงกับ exclude_patterns
  - เคารพ robots.txt และหน่วงเวลาระหว่างหน้า ไม่ให้เซิร์ฟเวอร์โรงเรียนหนัก
  - run จดลิงก์ไฟล์ใน data/index.json; คำสั่ง pdf ดาวน์โหลดเฉพาะ PDF ใน allowlist ทีละรอบและเคารพ robots.txt
"""
import argparse
import hashlib
import heapq
import io
import itertools
import json
import logging
import re
import sys
import time
import warnings
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urldefrag, urlencode, urljoin, urlparse, urlunsplit
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

warnings.filterwarnings("ignore", message="Some characters could not be decoded")

ROOT = Path(__file__).parent
DATA = ROOT / "data"
RAW = DATA / "raw"
CLEAN = DATA / "clean"

# ปกป้องข้อมูลรับรอง/ข้อมูลระบุตัวบุคคลก่อนเขียนลงดิสก์ แต่คงคำแนะนำทั่วไปไว้
EMAIL_ADDRESS = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
THAI_ID_NUMBER = re.compile(r"(?<!\d)\d(?:[-\s]?\d){12}(?!\d)")
CREDENTIAL_VALUE = re.compile(
    r"((?:รหัสผ่าน|password|passwd|พาสเวิร์ด|username|ชื่อผู้ใช้)\s*(?:(?:คือ|is|[:=])\s*|\s+))([^\s,;]+)", re.IGNORECASE
)
SENSITIVE_QUERY_KEY = re.compile(
    r"token|session|auth|password|passwd|csrf|secret|ticket|code|email|username|student|phone|national.?id|birth|dob|address", re.IGNORECASE
)
TRUSTED_EMAIL_DOMAINS = ("technicnan.ac.th", "vec.go.th")


def mask_personal(text):
    kept, masked = [], 0
    for line in text.splitlines():
        line, secret_count = CREDENTIAL_VALUE.subn(r"\1[ปกปิด]", line)
        masked += secret_count
        line, id_count = THAI_ID_NUMBER.subn("[เลขระบุตัวบุคคล]", line)
        masked += id_count
        def replace_email(match):
            nonlocal masked
            address = match.group(0)
            domain = address.rsplit("@", 1)[-1].lower()
            if any(domain == trusted or domain.endswith("." + trusted) for trusted in TRUSTED_EMAIL_DOMAINS):
                return address
            masked += 1
            return "[อีเมลส่วนตัว]"
        line = EMAIL_ADDRESS.sub(replace_email, line)
        kept.append(line)
    return "\n".join(kept), masked


def sanitize_url(url):
    """ลบ fragment, credentials ใน URL และพารามิเตอร์ที่อาจเป็น token ก่อนเก็บ URL"""
    parts = urlparse(urldefrag(url)[0])
    host = parts.hostname or ""
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    try:
        if parts.port:
            host += f":{parts.port}"
    except ValueError:
        return ""
    safe_query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
                  if not SENSITIVE_QUERY_KEY.search(k)]
    return urlunsplit((parts.scheme, host, parts.path, urlencode(safe_query, doseq=True), ""))


FILE_EXT = re.compile(
    r"\.(pdf|docx?|xlsx?|pptx?|zip|rar|7z|jpe?g|png|gif|webp|svg|bmp|mp4|mp3|avi|mov|wmv)$",
    re.IGNORECASE,
)


# ---------------------------------------------------------------- ตั้งค่า
def load_config(path):
    """Load the user's config and merge config.sources.json without replacing their user_agent."""
    config_path = Path(path)
    cfg = json.loads(config_path.read_text(encoding="utf-8"))
    additions_path = config_path.with_name("config.sources.json")
    if not additions_path.exists():
        return cfg

    additions = json.loads(additions_path.read_text(encoding="utf-8"))
    for key in ("start_urls", "allowed_domains", "exclude_patterns", "allow_patterns", "public_seed_urls"):
        existing = cfg.get(key, [])
        cfg[key] = list(dict.fromkeys([*existing, *additions.get(key, [])]))
    path_prefixes = cfg.get("allowed_path_prefixes", {})
    for host, prefixes in additions.get("allowed_path_prefixes", {}).items():
        path_prefixes[host] = list(dict.fromkeys([*path_prefixes.get(host, []), *prefixes]))
    cfg["allowed_path_prefixes"] = path_prefixes
    cfg.setdefault("start_urls", [])
    cfg.setdefault("allowed_domains", [])
    cfg.setdefault("exclude_patterns", [])

    for key, value in additions.get("crawl_limits", {}).items():
        if key in ("max_pages", "max_depth", "delay_seconds"):
            cfg[key] = max(cfg.get(key, value), value)
        else:
            cfg.setdefault(key, value)
    cfg["pdf_mode"] = additions.get("pdf_mode", cfg.get("pdf_mode", "all"))
    return cfg


STAFF_NAME = re.compile(
    r"(?:นาย|นางสาว|นาง|น\.ส\.|ว่าที่[ก-๙.]*|ดร\.|ผศ\.|รศ\.)\s*[ก-๛]+\s+[ก-๛]+"
)
STAFF_POSITION_ONLY = re.compile(
    r"^\s*\d*\s*(?:หัวหน้าแผนกวิชา|ครูผู้ช่วย|ครูอัตราจ้าง|ครูพิเศษสอน|ครูผู้สอน|พนักงานราชการ|ลูกจ้าง[ก-๛]*|ครู)\s*$"
)
STAFF_HEADER = re.compile(r"ลำดับ\s*ชื่อ|ชื่อ\s*-?\s*สกุล")


def drop_staff_lines(text):
    """หน้าแผนก/งานมีตารางรายชื่อบุคลากร: ตัดบรรทัดที่มีชื่อ-สกุลหรือเป็นตำแหน่งล้วน เหลือเฉพาะหน้าที่/รายละเอียดงาน"""
    kept = [
        line for line in text.splitlines()
        if not (STAFF_NAME.search(line) or STAFF_POSITION_ONLY.match(line) or STAFF_HEADER.search(line))
    ]
    return "\n".join(kept)


def check_user_agent(cfg):
    if "YOUR_EMAIL" in cfg["user_agent"]:
        print("ก่อนรัน: เปิด config.json แล้วแก้ YOUR_EMAIL ใน user_agent เป็นอีเมลของคุณ")
        print("(เพื่อให้ผู้ดูแลเว็บรู้ว่าใครเป็นคนดึง และติดต่อกลับได้ถ้ามีปัญหา)")
        sys.exit(1)


# ---------------------------------------------------------------- ตัวช่วยเรื่อง URL
def url_key(url):
    """คีย์หน้าเว็บที่ตัด fragment และ secret query parameters ออกแล้ว"""
    p = urlparse(sanitize_url(url))
    return ((p.hostname or "").lower(), p.path or "/", p.query)


def in_allowed_domain(url, cfg):
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower().rstrip(".")
    domain_allowed = any(
        host.endswith(entry.lower().rstrip(".")[1:])
        if entry.lower().startswith("*.")
        else host == entry.lower().rstrip(".")
        for entry in cfg.get("allowed_domains", [])
    )
    if not domain_allowed:
        return False

    prefixes = cfg.get("allowed_path_prefixes", {}).get(host, [])
    if not prefixes:
        return True
    path = parsed.path or "/"
    return any(
        path == prefix.rstrip("/") or path.startswith(prefix.rstrip("/") + "/")
        for prefix in prefixes
    )


def matched_exclusion(url, cfg):
    # allow_patterns ยกเว้นให้เฉพาะ URL ที่ตรงเต็มรูปแบบ (เช่น หน้าแผนก/งานที่รู้ id แน่นอน)
    # และต้องไม่ใช่ URL ที่ติด login/ผลการเรียน ฯลฯ ซึ่งตรวจแยกด้วยรูปแบบอื่นด้านล่าง
    allowed = any(re.search(p, url) for p in cfg.get("allow_patterns", []))
    for pat in cfg.get("exclude_patterns", []):
        if allowed and "HR_detail" in pat:
            continue
        if re.search(pat, url, re.IGNORECASE):
            return pat
    return None


def classify_links(links, cfg):
    """แยกลิงก์เป็น: ควรดึง / ถูกยกเว้น / ไฟล์ / ภายนอก (ไม่ซ้ำกัน)"""
    to_crawl, excluded, files, external = {}, {}, {}, set()
    for url, text in links:
        if urlparse(url).scheme not in ("http", "https"):
            continue
        if not in_allowed_domain(url, cfg):
            external.add(url)
            continue
        pat = matched_exclusion(url, cfg)
        if pat:
            excluded[url] = pat
            continue
        if FILE_EXT.search(urlparse(url).path):
            files[url] = text
            continue
        to_crawl.setdefault(url_key(url), url)
    return to_crawl, excluded, files, external


# ---------------------------------------------------------------- robots.txt
def get_robots(url, cache):
    p = urlparse(url)
    base = f"{p.scheme}://{p.netloc}"
    if base not in cache:
        rp = RobotFileParser()
        rp.set_url(base + "/robots.txt")
        try:
            rp.read()
            error = getattr(rp, "err", None)
            if error is not None:
                if getattr(error, "code", None) == 404:
                    rp.parse([])  # ไม่มีไฟล์ robots.txt = ไม่มีข้อห้ามตามมาตรฐาน
                else:
                    rp = False  # 401/403/5xx/เครือข่ายผิดพลาด: fail closed
        except Exception:
            logging.getLogger(__name__).debug("อ่าน robots.txt ไม่ได้: %s", base, exc_info=True)
            rp = False  # อ่าน robots.txt ไม่ได้ ให้หยุดไว้ก่อน ไม่ตีความว่าอนุญาต
        cache[base] = rp
    return cache[base]


def robots_allows(url, cfg, cache):
    rp = get_robots(url, cache)
    return bool(rp and rp.can_fetch(cfg["user_agent"], url))


# ---------------------------------------------------------------- ดึงและแยกข้อความ
def make_session(cfg):
    s = requests.Session()
    s.headers["User-Agent"] = cfg["user_agent"]
    s.headers["Accept-Language"] = "th,en;q=0.8"
    return s


def fetch(session, url, cfg, robots=None):
    """ดึง HTML เฉพาะโดเมนที่อนุญาต และตรวจ robots/ขอบเขตใหม่ทุกครั้งที่ redirect"""
    robots = robots if robots is not None else {}
    public_seeds = {sanitize_url(u) for u in cfg.get("public_seed_urls", [])}
    current = sanitize_url(url)
    max_redirects = cfg.get("max_redirects", 5)
    max_bytes = cfg.get("max_html_bytes", 5_000_000)

    for _ in range(max_redirects + 1):
        if (not current or urlparse(current).scheme not in ("http", "https")
                or not in_allowed_domain(current, cfg)):
            return None, None, "URL ไม่ใช่ HTTP(S) ใน allowed_domains"
        if matched_exclusion(current, cfg) and current not in public_seeds:
            return None, None, "URL อยู่ใน exclude_patterns"
        if not robots_allows(current, cfg, robots):
            return None, None, "robots.txt ไม่อนุญาตหรืออ่านไม่ได้"
        try:
            r = session.get(
                current,
                timeout=cfg.get("timeout_seconds", 20),
                stream=True,
                allow_redirects=False,
            )
        except requests.RequestException as e:
            return None, None, f"เชื่อมต่อไม่ได้ ({e.__class__.__name__})"

        try:
            if r.status_code in (301, 302, 303, 307, 308):
                location = r.headers.get("Location")
                if not location:
                    return None, None, "redirect ไม่มี Location"
                current = sanitize_url(urljoin(current, location))
                continue
            if r.status_code != 200:
                return None, None, f"HTTP {r.status_code}"
            final_url = sanitize_url(getattr(r, "url", "") or current)
            if not in_allowed_domain(final_url, cfg):
                return None, None, "redirected_off_domain"
            if matched_exclusion(final_url, cfg) and final_url not in public_seeds:
                return None, None, "redirect ไปยัง URL ที่ถูกยกเว้น"
            ctype = r.headers.get("Content-Type", "").lower()
            if "html" not in ctype:
                return None, None, f"ไม่ใช่ HTML ({ctype or 'ไม่ทราบชนิด'})"
            try:
                if int(r.headers.get("Content-Length", "0") or 0) > max_bytes:
                    return None, None, "หน้าเว็บใหญ่เกินกำหนด"
            except ValueError:
                pass
            body = bytearray()
            for part in r.iter_content(chunk_size=64 * 1024):
                body.extend(part)
                if len(body) > max_bytes:
                    return None, None, "หน้าเว็บใหญ่เกินกำหนด"
            m = re.search(r"charset=([\w-]+)", ctype)
            return bytes(body), (m.group(1) if m else None), None
        finally:
            r.close()
    return None, None, "redirect มากเกินกำหนด"


def extract(content, encoding, base_url, cfg=None):
    """คืน (title, text, links[(url, ข้อความลิงก์)]) โดยไม่เก็บ token หรือข้อมูลส่วนตัว"""
    cfg = cfg or {}
    soup = BeautifulSoup(content, "html.parser", from_encoding=encoding)

    links = []
    max_links = cfg.get("max_links_per_page", 1500)
    for tag in soup.find_all(["a", "iframe", "frame"]):
        href = str(tag.get("href") or tag.get("src") or "").strip()
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
            continue
        target = sanitize_url(urljoin(base_url, href))
        if target and urlparse(target).scheme in ("http", "https"):
            label = tag.get_text(" ", strip=True) or tag.get("title", "")
            label, _ = mask_personal(label)
            links.append((target, label))
        if len(links) >= max_links:
            break

    title = soup.title.get_text(strip=True) if soup.title else ""
    title, _ = mask_personal(title)
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    lines = []
    for raw in soup.get_text("\n").splitlines():
        line = re.sub(r"\s+", " ", raw).strip()
        if line and (not lines or lines[-1] != line):
            lines.append(line)
    text, _ = mask_personal("\n".join(lines))
    return title, text, links


def page_filename(url):
    return hashlib.sha1(url.encode("utf-8")).hexdigest()[:10] + ".json"


# ---------------------------------------------------------------- PDF
PDF_DIR = DATA / "pdf"
# PDF ที่ชื่อ/ข้อความลิงก์เข้าข่ายนี้จะถูกโหลดก่อน
PDF_PRIORITY_HINT = re.compile(
    r"รับสมัคร|สมัครเรียน|สมัครเข้าศึกษา|เข้าศึกษาต่อ|โควตา|รับนักเรียน|ปฏิทิน|ระเบียบ|คู่มือ|ขั้นตอน", re.IGNORECASE
)


def pdf_cache_path(url):
    return PDF_DIR / (hashlib.sha1(url.encode("utf-8")).hexdigest()[:10] + ".json")


def pdf_candidates(cfg):
    """เลือก PDF จาก manifest รอบ crawl ล่าสุดเท่านั้น และเฉพาะโดเมนที่อนุญาต"""
    manifest = DATA / "index.json"
    if not manifest.exists():
        return []
    index = json.loads(manifest.read_text(encoding="utf-8"))
    raw_pages = {}
    for item in index.get("pages", []):
        fname = Path(item.get("file", "")).name
        path = RAW / fname
        if fname and path.exists():
            d = json.loads(path.read_text(encoding="utf-8"))
            raw_pages[sanitize_url(d.get("url", ""))] = d
    out, seen = [], set()
    for item in index.get("files", []):
        url = sanitize_url(item.get("url", ""))
        if not url or url in seen or not urlparse(url).path.lower().endswith(".pdf") or not in_allowed_domain(url, cfg):
            continue
        seen.add(url)
        source_url = sanitize_url(item.get("found_on", ""))
        src = raw_pages.get(source_url, {})
        label = item.get("text") or url.rsplit("/", 1)[-1]
        label, _ = mask_personal(label)
        out.append({
            "url": url,
            "label": label,
            "source_url": source_url,
            "depth": src.get("depth", 0) + 1,
            "hinted": bool(PDF_PRIORITY_HINT.search(label + " " + url)),
        })
    if cfg.get("pdf_mode", "all") == "hinted":
        out = [c for c in out if c["hinted"]]
    out.sort(key=lambda c: not c["hinted"])
    return out


def download_pdf(session, url, cfg, robots, byte_budget=None):
    """คืน (bytes หรือ None, สถานะ, จำนวนไบต์ที่อ่าน) พร้อมตรวจ robots ทุก redirect"""
    max_bytes = min(cfg.get("max_pdf_bytes", 15_000_000), byte_budget or cfg.get("max_pdf_bytes", 15_000_000))
    current = sanitize_url(url)
    for _ in range(cfg.get("max_redirects", 5) + 1):
        if (not current or urlparse(current).scheme not in ("http", "https")
                or not in_allowed_domain(current, cfg)):
            return None, "off_domain", 0
        if matched_exclusion(current, cfg):  # รวมปลายทาง redirect เหมือนการดึง HTML
            return None, "excluded", 0
        if not robots_allows(current, cfg, robots):
            return None, "robots", 0
        try:
            r = session.get(current, timeout=cfg.get("timeout_seconds", 20), stream=True, allow_redirects=False)
        except requests.RequestException as e:
            return None, f"error:{e.__class__.__name__}", 0
        try:
            if r.status_code in (301, 302, 303, 307, 308):
                location = r.headers.get("Location")
                if not location:
                    return None, "redirect_missing_location", 0
                current = sanitize_url(urljoin(current, location))
                continue
            if r.status_code != 200:
                return None, f"http_{r.status_code}", 0
            final_url = sanitize_url(getattr(r, "url", "") or current)
            if not in_allowed_domain(final_url, cfg):
                return None, "redirected_off_domain", 0
            try:
                if int(r.headers.get("Content-Length", "0") or 0) > max_bytes:
                    return None, "too_large", 0
            except ValueError:
                pass
            buf = bytearray()
            for part in r.iter_content(chunk_size=64 * 1024):
                buf.extend(part)
                if len(buf) > max_bytes:
                    return None, "too_large", len(buf)
            if b"%PDF" not in buf[:1024]:
                return None, "not_pdf", len(buf)
            return bytes(buf), "ok", len(buf)
        finally:
            r.close()
    return None, "too_many_redirects", 0


def pdf_to_text(content, cfg):
    """คืน (ข้อความ, สถานะ, จำนวนหน้าทั้งหมด) สถานะ: ok / no_text (น่าจะเป็นรูปสแกน) / garbled / encrypted"""
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(content))
    if reader.is_encrypted:
        return "", "encrypted", 0
    total, limit, parts = len(reader.pages), cfg.get("max_pdf_pages", 40), []
    for i, page in enumerate(reader.pages):
        if i >= limit:
            break
        t = (page.extract_text() or "").strip()
        if t:
            parts.append(t)
    text, _ = mask_personal("\n\n".join(parts).strip())
    if not text:
        return "", "no_text", total
    if text.count("(cid:") > 5 or text.count("\ufffd") > max(5, len(text) // 50):
        return text, "garbled", total
    return text, "ok", total


def cmd_pdf(cfg, force=False):
    check_user_agent(cfg)
    try:
        import pypdf  # noqa: F401
    except ImportError:
        print("ยังไม่ได้ติดตั้ง pypdf -> รัน: py -m pip install -r requirements.txt")
        return
    cands = pdf_candidates(cfg)
    if not cands:
        print("ไม่พบ PDF ในรายการไฟล์ (data/index.json) -- รัน py crawl.py run ก่อน")
        return

    PDF_DIR.mkdir(parents=True, exist_ok=True)
    limit = cfg.get("max_pdfs", cfg.get("max_admission_pdfs", 120))
    todo, cached = [], 0
    for c in cands:
        p = pdf_cache_path(c["url"])
        if p.exists() and not force:
            st = json.loads(p.read_text(encoding="utf-8")).get("status", "")
            if not (st.startswith(("error", "http_5"))):  # พลาดจากเน็ต/เซิร์ฟเวอร์ ลองใหม่ได้
                cached += 1
                continue
        todo.append(c)
    print(f"พบ PDF {len(cands)} ไฟล์ | เก็บไว้แล้ว {cached} | รอบนี้จะโหลด {min(len(todo), limit)} ไฟล์ "
          f"(สูงสุด {limit} ไฟล์/รอบ รันซ้ำเพื่อโหลดส่วนที่เหลือ)")
    todo = todo[:limit]

    session, robots, counts = make_session(cfg), {}, Counter()
    byte_cap = cfg.get("max_total_pdf_bytes", 250_000_000)
    bytes_downloaded = 0
    try:
        for i, c in enumerate(todo, 1):
            if bytes_downloaded >= byte_cap:
                print(f"ถึงเพดานดาวน์โหลด PDF {byte_cap:,} ไบต์/รอบแล้ว; รันซ้ำเพื่อทำต่อ")
                break
            content, status, bytes_read = download_pdf(
                session, c["url"], cfg, robots, byte_cap - bytes_downloaded
            )
            bytes_downloaded += bytes_read
            text, total = "", 0
            if content is not None:
                try:
                    text, status, total = pdf_to_text(content, cfg)
                except Exception as e:  # PDF เสียหนึ่งไฟล์ต้องไม่ทำให้ทั้งรอบล้ม
                    logging.getLogger(__name__).debug("แปลง PDF ไม่ได้: %s", c["url"], exc_info=True)
                    status = f"error:{e.__class__.__name__}"
            rec = {
                "url": c["url"], "title": c["label"], "source_url": c["source_url"], "depth": c["depth"],
                "status": status, "pages_total": total, "text": text,
                "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
            pdf_cache_path(c["url"]).write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
            counts[status.split(":")[0]] += 1
            print(f"[{i:3}/{len(todo)}] {status:18} {len(text):6} ตัวอักษร  {c['label'][:50]}")
            time.sleep(cfg.get("delay_seconds", 1))
    except KeyboardInterrupt:
        print("\nหยุดโดยผู้ใช้ (เก็บเท่าที่โหลดแล้ว รันซ้ำเพื่อทำต่อ)")

    allst = Counter(json.loads(f.read_text(encoding="utf-8")).get("status", "?").split(":")[0]
                    for f in PDF_DIR.glob("*.json"))
    print("\nสรุป PDF ที่เก็บไว้ทั้งหมด:", dict(allst))
    if allst.get("no_text"):
        print(f"  no_text {allst['no_text']} ไฟล์ = น่าจะเป็นรูปสแกน อ่านข้อความไม่ได้ (ต้องใช้ OCR ซึ่งยังไม่ได้ทำ)")
    if allst.get("garbled"):
        print(f"  garbled {allst['garbled']} ไฟล์ = ถอดตัวอักษรไทยไม่ได้ จะไม่ถูกนำเข้า")
    print("ต่อไป: py crawl.py clean")


def load_pdf_docs(allowed_urls=None):
    docs, seen = [], set()
    allowed_urls = {sanitize_url(u) for u in allowed_urls} if allowed_urls is not None else None
    if PDF_DIR.exists():
        for f in sorted(PDF_DIR.glob("*.json")):
            d = json.loads(f.read_text(encoding="utf-8"))
            url = sanitize_url(d.get("url", ""))
            if (d.get("status") == "ok" and d.get("text") and url not in seen
                    and (allowed_urls is None or url in allowed_urls)):
                d["url"] = url
                seen.add(url)
                docs.append(d)
    return docs


# ---------------------------------------------------------------- คำสั่ง: list
def cmd_list(cfg):
    check_user_agent(cfg)
    session, robots, all_links = make_session(cfg), {}, []
    public_seeds = {sanitize_url(u) for u in cfg.get("public_seed_urls", [])}
    for original in cfg.get("start_urls", []):
        url = sanitize_url(original)
        if not url or not in_allowed_domain(url, cfg):
            print(f"ข้าม seed ที่ไม่อยู่ใน allowed_domains: {original}")
            continue
        if matched_exclusion(url, cfg) and url not in public_seeds:
            print(f"ข้าม seed ที่อยู่ใน exclude_patterns: {url}")
            continue
        content, enc, err = fetch(session, url, cfg, robots)
        if err:
            print(f"ดึง {url} ไม่ได้: {err} (ลองตรวจ robots.txt, allowlist และเครือข่าย)")
            continue
        title, text, links = extract(content, enc, url, cfg)
        print(f"หน้าเริ่มต้น: {url}\n  ชื่อหน้า: {title}\n  ข้อความ: {len(text)} ตัวอักษร, ลิงก์: {len(links)}")
        all_links.extend(links)

    to_crawl, excluded, files, external = classify_links(all_links, cfg)
    print("\nสรุปลิงก์ที่เจอ (ไม่ซ้ำกัน)")
    print(f"  จะดึง (HTML ใน allowlist): {len(to_crawl)}")
    print(f"  ถูกยกเว้นตาม exclude_patterns: {len(excluded)}")
    print(f"  ไฟล์ (PDF/Office/รูป/สื่อ): {len(files)}")
    print(f"  ลิงก์ภายนอก (บันทึกไว้แต่ไม่เข้าไป): {len(external)}")

    def show(title, items):
        if items:
            print(f"\n{title}")
            for x in items[:12]:
                print("  ", x)
            if len(items) > 12:
                print(f"   ... และอีก {len(items) - 12}")

    show("ตัวอย่างหน้าที่จะดึง:", list(to_crawl.values()))
    show("ถูกยกเว้น:", [f"{u}   <- {p}" for u, p in excluded.items()])
    show("ไฟล์:", list(files))
    show("ลิงก์ภายนอกที่ต้องอนุมัติใน config.sources.json:", sorted(external))
    print(f"\nเพดาน: {cfg['max_pages']} หน้า, ลึก {cfg['max_depth']} ชั้น, "
          f"หน่วงอย่างน้อย {cfg['delay_seconds']} วินาที/หน้า")


# ---------------------------------------------------------------- ลำดับการเก็บและสถานะข้อมูล
CORE_PAGE_PATTERN = re.compile(
    r"(?:history|about|director|contact|curricul|course|academic|admission|studentloan|"
    r"vlcloud|library|guide|manual|sar|policy|service)",
    re.IGNORECASE,
)
LOW_PRIORITY_PAGE_PATTERN = re.compile(
    r"(?:news|notice|announce|total_new|new_detail|activity|gallery|article|photo|picture)",
    re.IGNORECASE,
)


def crawl_priority(url):
    """จัดกลุ่มหน้าเนื้อหาหลักก่อนข่าว โดยยังรักษาลำดับความลึกของ BFS"""
    parts = urlparse(url)
    path_query = f"{parts.path}?{parts.query}"
    if LOW_PRIORITY_PAGE_PATTERN.search(path_query):
        return 2
    if CORE_PAGE_PATTERN.search(path_query):
        return 0
    return 1


def cmd_status(cfg):
    """รายงานความสดของ manifest ในเครื่องโดยไม่เชื่อมต่อเครือข่าย"""
    manifest = DATA / "index.json"
    if not manifest.exists():
        print("ยังไม่มีข้อมูล crawl ใน data/index.json; คำสั่งนี้ไม่เรียกเว็บไซต์")
        return
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
        created = datetime.fromisoformat(data["created_at"])
        if created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError):
        print("อ่านวันเวลาของ crawl ไม่ได้; ตรวจ data/index.json ก่อนสร้างดัชนีใหม่")
        return
    age_days = max(0, int((datetime.now(timezone.utc) - created).total_seconds() // 86400))
    refresh_after = max(1, int(cfg.get("refresh_after_days", 30)))
    print(f"Crawl ล่าสุด: {created.isoformat(timespec='seconds')}")
    print(f"อายุข้อมูล: {age_days} วัน | เก็บไว้ {len(data.get('pages', []))} หน้า")
    if age_days >= refresh_after:
        print(f"ข้อมูลเกินเกณฑ์ {refresh_after} วันแล้ว ควรตรวจประกาศและ crawl ใหม่ตามรอบที่อนุมัติ")
    else:
        print(f"ยังไม่ถึงรอบตรวจซ้ำ {refresh_after} วัน")
    print("คำสั่ง status ทำงานออฟไลน์ ไม่ได้ตรวจว่าเว็บไซต์มีข้อมูลใหม่หรือไม่")


# ---------------------------------------------------------------- คำสั่ง: run
def cmd_run(cfg):
    check_user_agent(cfg)
    RAW.mkdir(parents=True, exist_ok=True)
    session, robots = make_session(cfg), {}
    public_seeds = {sanitize_url(u) for u in cfg.get("public_seed_urls", [])}
    queue, seen = [], set()
    sequence = itertools.count()
    skipped, pages, files = [], [], {}
    external, text_hashes, too_deep = {}, set(), 0
    limits = set()
    max_pages = cfg.get("max_pages", 500)
    max_depth = cfg.get("max_depth", 4)
    max_requests = cfg.get("max_requests", max_pages * 3)
    per_domain_cap = cfg.get("max_requests_per_domain", max_pages)
    queue_cap = cfg.get("max_queue_urls", 10_000)
    request_count, domain_counts, queue_dropped = 0, Counter(), 0

    for original in cfg.get("start_urls", []):
        url = sanitize_url(original)
        if (not url or urlparse(url).scheme not in ("http", "https")
                or not in_allowed_domain(url, cfg)):
            skipped.append({"url": url, "reason": "seed ไม่ใช่ HTTP(S) หรือไม่อยู่ใน allowed_domains"})
            continue
        if matched_exclusion(url, cfg) and url not in public_seeds:
            skipped.append({"url": url, "reason": "seed อยู่ใน exclude_patterns"})
            continue
        key = url_key(url)
        if key not in seen:
            seen.add(key)
            heapq.heappush(queue, (0, crawl_priority(url), next(sequence), url))

    try:
        while queue and len(pages) < max_pages:
            if request_count >= max_requests:
                limits.add("max_requests")
                break
            depth, _priority, _order, url = heapq.heappop(queue)
            host = (urlparse(url).hostname or "").lower()
            if domain_counts[host] >= per_domain_cap:
                skipped.append({"url": url, "reason": "ถึง max_requests_per_domain"})
                limits.add(f"domain:{host}")
                continue
            domain_counts[host] += 1
            request_count += 1

            content, enc, err = fetch(session, url, cfg, robots)
            if err:
                skipped.append({"url": url, "reason": err})
                print(f"  ข้าม {url}: {err}")
                time.sleep(cfg.get("delay_seconds", 1))
                continue

            title, text, links = extract(content, enc, url, cfg)
            bad = text.count("\ufffd")
            digest = (host, hashlib.sha1(text.encode("utf-8")).hexdigest())
            if digest in text_hashes:
                skipped.append({"url": url, "reason": "เนื้อหาซ้ำในโดเมนเดียวกัน"})
            else:
                text_hashes.add(digest)
                fname = page_filename(url)
                record = {
                    "url": url,
                    "title": title,
                    "text": text,
                    "depth": depth,
                    "bad_chars": bad,
                    "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                }
                (RAW / fname).write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
                pages.append({"url": url, "title": title, "file": fname, "chars": len(text), "depth": depth, "bad_chars": bad})
                warn = f"  [อักขระเพี้ยน {bad}]" if bad else ""
                print(f"[{len(pages):3}/{max_pages}] ชั้น {depth} {len(text):6} ตัวอักษร  {title[:40]}  {url}{warn}")

            to_crawl, excluded, page_files, ext = classify_links(links, cfg)
            for u in ext:
                if u in external or len(external) < cfg.get("max_external_links", 20_000):
                    external.setdefault(u, url)
                else:
                    limits.add("max_external_links")
            for u, pat in excluded.items():
                skipped.append({"url": u, "reason": f"exclude: {pat}"})
            for u, label in page_files.items():
                if u in files or len(files) < cfg.get("max_file_links", 20_000):
                    files.setdefault(u, {"text": label, "found_on": url})
                else:
                    limits.add("max_file_links")
            for key, next_url in to_crawl.items():
                if key in seen:
                    continue
                seen.add(key)
                if depth + 1 > max_depth:
                    too_deep += 1
                elif len(queue) >= queue_cap:
                    queue_dropped += 1
                    limits.add("max_queue_urls")
                else:
                    heapq.heappush(
                        queue,
                        (depth + 1, crawl_priority(next_url), next(sequence), next_url),
                    )
            time.sleep(cfg.get("delay_seconds", 1))
    except KeyboardInterrupt:
        print("\nหยุดโดยผู้ใช้ (บันทึกเท่าที่ดึงได้แล้ว)")
    finally:
        external_rows = [{"url": u, "found_on": source} for u, source in sorted(external.items())]
        index = {
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "pages": pages,
            "skipped": skipped,
            "files": [{"url": u, **v} for u, v in files.items()],
            "external_links": external_rows,
            "external_count": len(external_rows),
            "domain_request_counts": dict(domain_counts),
            "request_count": request_count,
            "request_limit": max_requests,
            "limits_reached": sorted(limits),
            "too_deep_count": too_deep,
            "queue_dropped_count": queue_dropped,
            "left_in_queue": len(queue),
        }
        DATA.mkdir(exist_ok=True)
        (DATA / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
        (DATA / "external_links.json").write_text(json.dumps(external_rows, ensure_ascii=False, indent=1), encoding="utf-8")

    bad_pages = [p for p in pages if p.get("bad_chars")]
    if bad_pages:
        print(f"\nมี {len(bad_pages)} หน้าที่มีอักขระอ่านไม่ได้ (รวม {sum(p['bad_chars'] for p in bad_pages)} ตัว) -- ดูในรายงานหลังรัน clean")
    print(f"\nเสร็จ: เก็บ {len(pages)} หน้า, ข้าม {len(skipped)}, ไฟล์ที่จดไว้ {len(files)}, "
          f"ลิงก์ภายนอกที่ยังไม่ดึง {len(external)}")
    print(f"จำนวนคำขอ {request_count}/{max_requests} | โดเมน: {dict(domain_counts)} | "
          f"คิวค้าง {len(queue)} | เกินความลึก {too_deep} | คิวเกินเพดาน {queue_dropped}")
    if limits:
        print("เพดานที่ทำงาน: " + ", ".join(sorted(limits)))
    if external:
        print("ลิงก์ภายนอกถูกบันทึกใน data/external_links.json เท่านั้น; เพิ่มโดเมนที่อนุมัติใน config.sources.json ก่อนจึงจะ crawl ได้")
    print("ต่อไป: python crawl.py pdf แล้ว python crawl.py clean")


# ---------------------------------------------------------------- คำสั่ง: clean
def clear_clean_files():
    if CLEAN.exists():
        for old in CLEAN.iterdir():
            if old.is_file() or old.is_symlink():
                old.unlink()


def sanitize_cached_records():
    """Redact PII and secret URL parameters from older local crawl caches without network access."""
    for directory in (RAW, PDF_DIR):
        if not directory.exists():
            continue
        for path in directory.glob("*.json"):
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
                for key in ("url", "source_url", "found_on"):
                    if record.get(key):
                        record[key] = sanitize_url(record[key])
                for key in ("title", "text"):
                    if isinstance(record.get(key), str):
                        record[key], _ = mask_personal(record[key])
                path.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
            except (OSError, ValueError, TypeError):
                continue

    manifest = DATA / "index.json"
    if manifest.exists():
        try:
            index = json.loads(manifest.read_text(encoding="utf-8"))
            for group in ("pages", "files", "external_links", "skipped"):
                for record in index.get(group, []):
                    if not isinstance(record, dict):
                        continue
                    for key in ("url", "source_url", "found_on"):
                        if record.get(key):
                            record[key] = sanitize_url(record[key])
            manifest.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
        except (OSError, ValueError, TypeError):
            pass


def cmd_clean(cfg):
    sanitize_cached_records()
    manifest = DATA / "index.json"
    if not manifest.exists():
        clear_clean_files()
        print("ยังไม่มี data/index.json -- รัน python crawl.py run ก่อน")
        return
    index = json.loads(manifest.read_text(encoding="utf-8"))
    pairs = []
    for item in index.get("pages", []):
        fname = Path(item.get("file", "")).name
        path = RAW / fname
        if not fname or not path.exists():
            continue
        page = json.loads(path.read_text(encoding="utf-8"))
        if (sanitize_url(page.get("url", "")) != sanitize_url(item.get("url", ""))
                or not in_allowed_domain(page.get("url", ""), cfg)):
            continue
        pairs.append((path, page))
    pairs.sort(key=lambda fp: (fp[1].get("depth", 0), fp[1].get("url", "")))
    if not pairs:
        clear_clean_files()
        print("ไม่มีหน้าที่ดึงได้ใน manifest รอบล่าสุด; ล้างข้อมูล clean เก่าเพื่อไม่ให้ตอบจากข้อมูลค้าง")
        return

    pages = [p for _, p in pairs]
    by_host = defaultdict(list)
    for p in pages:
        by_host[(urlparse(p["url"]).hostname or "unknown").lower()].append(p)
    boiler_by_host, removed = {}, Counter()
    ratio = cfg.get("boilerplate_ratio", 0.7)
    for host, host_pages in by_host.items():
        if len(host_pages) < 5:
            boiler_by_host[host] = set()
            continue
        freq = Counter()
        for p in host_pages:
            freq.update(set(p.get("text", "").splitlines()))
        boiler = {line for line, count in freq.items() if count / len(host_pages) >= ratio}
        boiler_by_host[host] = boiler
        removed.update({line: count for line, count in freq.items() if line in boiler})

    CLEAN.mkdir(parents=True, exist_ok=True)
    clear_clean_files()

    masked_total, report, combined, nearly_empty = 0, [], [], []
    site_info_count = 0
    for host, host_pages in by_host.items():
        boiler = boiler_by_host.get(host, set())
        if not boiler:
            continue
        site_lines = list(dict.fromkeys(
            line for p in host_pages for line in p.get("text", "").splitlines() if line in boiler
        ))
        site_text, count = mask_personal("\n".join(site_lines))
        masked_total += count
        if not site_text:
            continue
        safe_host = re.sub(r"[^a-zA-Z0-9_-]", "_", host)
        (CLEAN / f"_site_info_{safe_host}.txt").write_text(site_text, encoding="utf-8")
        site_info_count += len(site_lines)
        combined.append(f"=== ข้อมูลส่วนกลางของ {host} (เก็บไว้ครั้งเดียว) ===\n{site_text}\n")
        if len(by_host) == 1:
            (CLEAN / "_site_info.txt").write_text(site_text, encoding="utf-8")

    for raw_file, page in pairs:
        host = (urlparse(page["url"]).hostname or "unknown").lower()
        before = len(page.get("text", ""))
        kept = [line for line in page.get("text", "").splitlines()
                if line not in boiler_by_host.get(host, set())]
        joined = "\n".join(kept)
        if re.search(r"HR_detail\.php", page.get("url", ""), re.IGNORECASE):
            joined = drop_staff_lines(joined)
        page["text"], count = mask_personal(joined)
        masked_total += count
        page["title"], count = mask_personal(page.get("title", ""))
        masked_total += count
        page["url"] = sanitize_url(page.get("url", ""))
        (CLEAN / raw_file.name).write_text(json.dumps(page, ensure_ascii=False, indent=1), encoding="utf-8")
        report.append(f"{before:6} -> {len(page['text']):6}  {page.get('title', '')[:40]}  {page['url']}")
        combined.append(f"=== {page.get('title', '')} | {page['url']} ===\n{page['text']}\n")
        if len(page["text"]) < 80:
            nearly_empty.append(page["url"])

    current_pdf_urls = {
        sanitize_url(f.get("url", "")) for f in index.get("files", [])
        if urlparse(f.get("url", "")).path.lower().endswith(".pdf") and in_allowed_domain(f.get("url", ""), cfg)
    }
    pdf_docs = load_pdf_docs(current_pdf_urls)
    for pdf in pdf_docs:
        text, count = mask_personal(pdf["text"])
        masked_total += count
        title, count = mask_personal(pdf.get("title", ""))
        masked_total += count
        source_url = sanitize_url(pdf.get("source_url", ""))
        rec = {
            "url": sanitize_url(pdf["url"]), "title": title, "depth": pdf.get("depth", 1),
            "source_url": source_url,
            "text": f"เอกสาร PDF: {title}\nพบลิงก์ที่หน้า: {source_url}\n{text}",
        }
        fname = "pdf_" + hashlib.sha1(rec["url"].encode("utf-8")).hexdigest()[:10] + ".json"
        (CLEAN / fname).write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        report.append(f"PDF -> {len(rec['text']):6}  {title[:40]}  {rec['url']}")
        combined.append(f"=== {title} | {rec['url']} ===\n{rec['text']}\n")

    (CLEAN / "all_pages.txt").write_text("\n".join(combined), encoding="utf-8")
    bad_list = [(p["text"].count("\ufffd"), p["url"]) for p in pages if "\ufffd" in p["text"]]
    lines = [f"หน้าทั้งหมด {len(pages)} จาก {len(by_host)} โดเมน",
             f"บรรทัดส่วนกลางที่ย้ายออก (คำนวณแยกโดเมน): {len(removed)}", "",
             "ตัวอย่างบรรทัดที่ย้ายออก (ตรวจว่ามีเนื้อหาสำคัญหรือไม่):"]
    lines += [f"  {mask_personal(ln[:80])[0]}" for ln, _ in removed.most_common(25)]
    lines += ["", "ก่อน -> หลัง (ตัวอักษร):"] + report
    if nearly_empty:
        lines += ["", "หน้าที่เกือบว่างหลังทำความสะอาด (อาจโหลดด้วย JavaScript, เป็นรูป, หรือเป็นหน้ารวมลิงก์):"]
        lines += [f"  {url}" for url in nearly_empty]
    if bad_list:
        lines += ["", "หน้าที่ยังมีอักขระอ่านไม่ได้ (�):"]
        lines += [f"  {count:4} ตัว  {url}" for count, url in sorted(bad_list, reverse=True)]
    (DATA / "clean_report.txt").write_text("\n".join(lines), encoding="utf-8")

    print("\n".join(lines[:4]))
    print("\nรายงานเต็ม: data/clean_report.txt")
    print("อ่านทุกหน้ารวมกัน: data/clean/all_pages.txt")
    print(f"หน้าที่มีอักขระอ่านไม่ได้: {len(bad_list)} หน้า")
    print(f"PDF ที่นำเข้าจาก manifest รอบล่าสุด: {len(pdf_docs)} ไฟล์")
    print(f"ปกปิดข้อมูลส่วนตัว/ข้อมูลรับรอง {masked_total} รายการ | บรรทัดส่วนกลาง {site_info_count} บรรทัด")
    if nearly_empty:
        print(f"หน้าเกือบว่าง: {len(nearly_empty)} หน้า (ดูในรายงาน)")


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="ดึงข้อความจากเว็บโรงเรียนเก็บเป็นไฟล์")
    ap.add_argument("command", choices=["list", "run", "pdf", "clean", "status"])
    ap.add_argument("--force", action="store_true", help="(pdf) โหลดใหม่แม้เคยเก็บแล้ว")
    ap.add_argument("--config", default=str(ROOT / "config.json"))
    args = ap.parse_args()
    cfg = load_config(args.config)
    if args.command == "pdf":
        cmd_pdf(cfg, args.force)
    else:
        {"list": cmd_list, "run": cmd_run, "clean": cmd_clean, "status": cmd_status}[args.command](cfg)


if __name__ == "__main__":
    main()

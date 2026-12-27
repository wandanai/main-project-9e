"""ตรวจว่าผลค้นเป็น "หลักฐานเรื่องเดียวกับคำถาม" จริง และรวมแหล่งที่ URL ซ้ำ — กฎล้วน ไม่เรียกโมเดล

คะแนน embedding บอกแค่ว่าข้อความคล้ายกัน จึงต้องผ่านการตรวจหัวข้อ/คำสำคัญเพิ่มอีกชั้น
ยอมตอบ "ยังยืนยันไม่ได้" ดีกว่าเอาข้อความคนละเรื่องมาเป็นหลักฐาน
"""
import re

# (คำที่บอกหัวข้อในคำถาม, คำที่หลักฐานต้องมี) — คำถามตรงหลายหัวข้อ หลักฐานต้องตรงทุกหัวข้อ
_COST = r"ค่าเทอม|ค่าเล่าเรียน|ค่าธรรมเนียม|ค่าใช้จ่าย|ค่าลงทะเบียน|ค่าบำรุง"
_ATTRIBUTE = re.compile(rf"{_COST}|(?<!รับ)สมัคร(?!เรียน)")
_TOPICS = tuple((re.compile(q, re.IGNORECASE), re.compile(e, re.IGNORECASE)) for q, e in (
    (r"สมัคร(?!งาน|สมาชิก)|เข้าศึกษา|โควตา|admission",
     r"สมัคร|โควตา|เข้าศึกษา|รับนักเรียน|admission"),
    (_COST, _COST),
    (r"กยศ|กู้ยืม", r"กยศ|กู้ยืม"),
    (r"ทุนการศึกษา|ขอทุน", r"ทุน"),
    (r"ห้องสมุด|ยืมหนังสือ|คืนหนังสือ|library|vlcloud", r"ห้องสมุด|library|vlcloud"),
    (r"ชมรม", r"ชมรม"),
    (r"หอพัก", r"หอพัก"),
    (r"เครื่องแบบ|ชุดนักเรียน|ชุดนักศึกษา|แต่งกาย", r"เครื่องแบบ|ชุดนักเรียน|ชุดนักศึกษา|แต่งกาย"),
    (r"ฝึกงาน|ฝึกประสบการณ์|ฝึกอาชีพ", r"ฝึกงาน|ฝึกประสบการณ์|ฝึกอาชีพ"),
    (r"ทวิภาคี", r"ทวิภาคี"),
    (r"ผลการเรียน|เกรด", r"ผลการเรียน|เกรด"),
    (r"ศธ\s*\.?\s*0?2|std\s*\.?\s*2018", r"ศธ\s*\.?\s*0?2|std\s*\.?\s*(?:2018|02)"),
    (r"(?<![a-z])rms(?![a-z])", r"(?<![a-z])rms(?![a-z])|ระบบบริหารสถานศึกษา"),
    (r"ตารางเรียน", r"ตารางเรียน"),
))
# คำถามทั่วไป/คำลงท้ายที่ไม่บอกเรื่อง ตัดออกก่อนหาคำสำคัญ
_FILLER = re.compile(
    r"วิทยาลัย(?:เทคนิค)?(?:น่าน)?|โรงเรียน|นักเรียน|นักศึกษา|เกี่ยวกับ|อย่างไร|ยังไง|อะไร|บ้าง|ที่ไหน|ตรงไหน|"
    r"เมื่อไหร่|เมื่อไร|เท่าไหร่|เท่าไร|หรือเปล่า|หรือไม่|ไหม|มั้ย|หรอ|เหรอ|ครับ|ค่ะ|คะ|ช่วย|บอก|หน่อย|อยาก|ทราบ|"
    r"ล่ะ|ด้วย|เรื่อง|ข้อมูล|ขั้นตอน|วิธี|ต้อง|แสดง|สามารถ|ทำ|ได้|มี|คือ|ขอ|รู้|ของ|ที่|การ|และ|หรือ|แล้ว|จะ|ใน|กี่|ดู"
)
_MIN_COVERAGE = 0.6


def _grams(text):
    return {text[i:i + 3] for i in range(len(text) - 2)} or {text}


def keywords(question):
    """คำสำคัญของคำถาม (ไม่ใช้ตัวตัดคำ: แยกตรงคำทั่วไป/ช่องว่าง)"""
    parts = re.split(r"[^0-9a-zก-๙]+", _FILLER.sub(" ", question.lower()))
    return [p for p in parts if len(p) >= (2 if p.isascii() else 3)]


def has_topic(question):
    return any(asked.search(question) for asked, _ in _TOPICS)


def has_subject(question):
    """มีหัวข้อที่เป็น "เรื่อง" ของตัวเอง; ค่าใช้จ่ายหรือ "สมัคร" ลอย ๆ ไม่นับ เพราะต้องรู้ว่าของเรื่องอะไร"""
    return has_topic(_ATTRIBUTE.sub(" ", question))


# เรื่องในคลังความรู้ที่ไม่ได้อยู่ใน _TOPICS: เอ่ยถึงเมื่อไรคือเปลี่ยนเรื่อง
# "นโยบาย" ลอย ๆ ("มีนโยบายรับไหม") ถามเรื่องเดิม จึงนับเป็นเรื่องใหม่เฉพาะเมื่อบอกว่านโยบายอะไร
_NAMED_POLICY = (r"นโยบาย\s*(?:ด้าน\s*)?(?:(?<![a-z])it(?![a-z])|ไอที|เทคโนโลยีสารสนเทศ|ความเป็นส่วนตัว|"
                 r"คุ้มครองข้อมูล|คุกกี้|ความปลอดภัย|เครือข่าย|สำรองข้อมูล|อีเมล)")
_OTHER_SUBJECTS = re.compile(
    rf"จอดรถ|ผู้อำนวยการ|ร้องเรียน|(?<![a-z])sar(?![a-z])|{_NAMED_POLICY}|ข่าว|จัดซื้อ|วิสัยทัศน์|พันธกิจ|แผนผัง", re.IGNORECASE)
_SYSTEM_ONLY = re.compile(  # "แล้วใน RMS ล่ะ" ถามเรื่องเดิมในอีกระบบ
    r"^(?:แล้ว|ถ้า|ส่วน)?\s*(?:ใน|ของ|ผ่าน|ทาง)?\s*(?:ระบบ)?\s*(?:rms|ศธ\s*\.?\s*0?2)(?:\s*online)?\s*"
    r"(?:ล่ะ|ละ)?\s*(?:ครับ|คะ|ค่ะ)?[\s?]*$", re.IGNORECASE)


def names_new_subject(question):
    """คำถามต่อบอกเรื่องใหม่ที่รู้จักชัดเจน จึงไม่ต้องพ่วงคำถามก่อนหน้าไปค้น; ไม่แน่ใจให้คงบริบทไว้"""
    q = question.strip()
    if _SYSTEM_ONLY.search(q):
        return False
    return has_subject(q) or bool(_OTHER_SUBJECTS.search(q))


# ถามจำนวน -> หลักฐานต้องมีตัวเลขหน่วยนั้น (หรือบอกว่าฟรี) ไม่ใช่แค่พูดถึงเรื่องเดียวกัน
_AMOUNTS = tuple((re.compile(asked), re.compile(need)) for asked, need in (
    (rf"กี่\s*บาท|เงินเดือน|เบี้ยเลี้ยง|ราคา|(?:{_COST}|ค่าสมัคร|ค่าชุด).{{0,20}}(?<!วันที่)(?<!วันที่ )เท่าไ",
     r"\d[\d,]*\s*(?:บาท|\.-)|ฟรี|ไม่มีค่า|ไม่เสียค่า"),
    (r"กี่\s*ชั่วโมง|กี่\s*ชม", r"\d\s*(?:ชั่วโมง|ชม)"),
    (r"กี่\s*คน", r"\d\s*(?:คน|ราย|ท่าน|ที่นั่ง|อัตรา)|\(คน\)[^\n]*\d"),
    (r"กี่\s*วัน(?!ไหน)", r"\d\s*(?:วัน(?!ที่)|สัปดาห์|เดือน)|วันจันทร์\s*(?:ถึง|-|–)"),
))
# คำถามปัจจุบันถามตัวเลขอยู่หรือไม่ (คำถามต่อแบบ "แล้วอยู่ที่ไหน" ต้องไม่รับเงื่อนไขตัวเลขจากคำถามก่อน)
_ASKS_QUANTITY = re.compile(r"กี่|เท่าไ|ราคา|เงินเดือน|เบี้ยเลี้ยง")


def _missing_amount(question, current, numbers):
    """ถามตัวเลขแต่หลักฐานไม่มีตัวเลขหน่วยนั้น; ถ้าคำถามปัจจุบันบอกหน่วยเองให้ยึดคำถามปัจจุบัน"""
    if not _ASKS_QUANTITY.search(current):
        return False
    source = current if any(asked.search(current) for asked, _ in _AMOUNTS) else question
    return any(asked.search(source) and not need.search(numbers) for asked, need in _AMOUNTS)


_THAI_DIGITS = str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789")


def is_relevant(question, chunk, current=None):
    evidence = f"{chunk.get('label', '')}\n{chunk.get('text', '')}\n{chunk.get('url', '')}".lower()
    numbers = evidence.translate(_THAI_DIGITS)
    if _missing_amount(question, question if current is None else current, numbers):
        return False
    topics = [need for asked, need in _TOPICS if asked.search(question)]
    if topics:
        return all(need.search(evidence) for need in topics)
    words = keywords(question)
    if not words:
        return False
    compact = re.sub(r"\s+", "", evidence)
    grams = set().union(*(_grams(w) for w in words))
    return sum(g in compact for g in grams) / len(grams) >= _MIN_COVERAGE


def relevant_hits(question, hits, min_score, current=None):
    return [(s, c) for s, c in hits if s >= min_score and is_relevant(question, c, current)]


def merge_by_url(hits):
    """รวมท่อนที่ URL ตรงกันทุกตัวอักษรเป็นแหล่งเดียว เก็บข้อความครบ; URL ต่างกันแม้นิดเดียวถือเป็นคนละแหล่ง"""
    merged = {}
    for score, chunk in hits:
        url = chunk.get("url", "")
        if url not in merged:
            merged[url] = (score, dict(chunk))
            continue
        best, kept = merged[url]
        if chunk.get("text", "") not in kept.get("text", ""):
            kept["text"] = f"{kept.get('text', '')}\n{chunk.get('text', '')}"
        merged[url] = (max(best, score), kept)
    return list(merged.values())

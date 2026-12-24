"""ชั้นแยกเจตนา: สถานที่ในวิทยาลัย และแนะแนวเลือกแผนก — กฎล้วน ไม่เรียกโมเดล

ข้อเท็จจริงทั้งหมดมาจาก school_facts.py; บรรทัด "ข้อสังเกตทั่วไป" เป็นคำแนะนำ ไม่ใช่หลักสูตรของวิทยาลัย
"""
import re

import school_facts as sf

_NAMES = {sid: name for name, sid, _ in sf.DEPARTMENTS}
_SHORT = {47: ("ยนต์",), 43: ("ไฟฟ้า", "ช่างไฟ"), 46: ("ช่างอิเล็ก",), 45: ("ช่างเชื่อม",), 44: ("กลึง", "กล"),
          34: ("บัญชี",), 31: ("ตลาด",), 57: ("อาหาร", "คหกรรม"), 50: ("คอม",), 49: ("โยธา",)}
_FIT = {
    31: "ชอบคุยกับคน คิดแคมเปญ และการขาย", 33: "ละเอียด ชอบจัดระบบเอกสารและประสานงาน",
    34: "ชอบตัวเลขและความละเอียด", 35: "ชอบคอมพิวเตอร์และระบบข้อมูล", 43: "ชอบวงจรไฟฟ้าและงานติดตั้ง",
    44: "ชอบงานเครื่องจักรและความแม่นยำ", 45: "ชอบงานโลหะและทำชิ้นงาน", 46: "ชอบซ่อมและประกอบวงจร",
    47: "ชอบเครื่องยนต์และการซ่อมรถ", 49: "ชอบงานก่อสร้างและอ่านแบบ", 50: "ชอบประกอบ ซ่อม และเขียนโปรแกรมคอมพิวเตอร์",
    55: "ชอบกลไก ไฟฟ้า และโปรแกรมควบคุมรวมกัน", 57: "ชอบทำอาหารและเรื่องโภชนาการ",
    59: "สนใจรถไฟฟ้าและระบบแบตเตอรี่", 60: "ชอบธุรกิจและสื่อออนไลน์",
}
_INTERESTS = (
    (r"รถยนต์ไฟฟ้า|รถไฟฟ้า|\bev\b", (59, 47)), (r"ซ่อมรถ|เครื่องยนต์|มอไซ|ชอบรถ", (47, 59)),
    (r"คอม|โปรแกรม|เกม|เว็บ", (50, 35, 60)), (r"หุ่นยนต์", (55,)), (r"ไฟฟ้า|เดินสายไฟ", (43, 46)),
    (r"ทำอาหาร|ขนม", (57,)), (r"ตัวเลข|คิดเลข", (34,)), (r"ขายของ|ค้าขาย", (31, 60)),
    (r"สร้างบ้าน|เขียนแบบ", (49,)), (r"เชื่อมเหล็ก|งานโลหะ", (45, 44)),
)
_TECH = (43, 44, 45, 46, 47, 49, 50, 55, 59)

_OTHER_TOPIC = re.compile(
    r"ค่าเทอม|ค่าเล่าเรียน|ค่าธรรมเนียม|ตาราง|ผลการเรียน|เกรด|ฟอร์ม|กยศ|ครู|อาจารย์|บุคลากร|หัวหน้า|"
    r"ศธ|rms|ระบบคำร้อง|เมนู|ล็อกอิน|รหัส|ฝึกงาน.*คำร้อง|คำร้อง|จอดรถ|เปิดกี่โมง|ปิดกี่โมง|ฝ่าย|นโยบาย|ฝึกงาน|ชมรม|ข่าว|กิจกรรม|ทุน|หอพัก|สอบ|เบอร์|ติดต่อ|ใบ(?:ลา|รับรอง)")
_GUIDE_CUE = re.compile(
    r"มีไร|มีอะไร|น่าสนใจ|เรียนอะไร|เรียนไร|เรียนเกี่ยว|เรียนยังไง|ดีไหม|ดีมั้ย|เป็นยังไง|จบ(?:แล้ว|ไป)|อาชีพ|สาขา|"
    r"อยากเรียน|สนใจ|ปวช|ปวส|ปริญญา|สมัคร|แนะนำ|คืออะไร|เปิดสอน|ต่างกัน|เปรียบเทียบ|เหมาะ|เรียน.*อะไร|ควรเรียน")
_UNDECIDED = re.compile(
    r"(?:แผนก|สาขา)ไหนดี|เลือก(?:เรียน)?\s*(?:แผนก|สาขา)|ไม่รู้.*(?:เรียน|เลือก)|เรียนอะไรดี|ควรเรียน|แนะนำ(?:แผนก|สาขา)|(?:ไร|อะไร)น่าเรียน")
_WHERE = re.compile(r"อยู่(?:ตรง|ที่|ชั้น|ตึก|อาคาร)?ไหน|ตรงไหน|ทางไหน|ไปยังไง|ตึกไหน|อาคารไหน|ชั้นไหน|อยู่(?:ตรง|ที่)ใด|ทางไป")


def departments_in(text):
    """คืน id แผนกที่ถูกกล่าวถึง (ชื่อเต็มหรือคำเรียกสั้นหลัง 'ช่าง/แผนก')"""
    q = re.sub(r"[\s\-_.]", "", text.lower())
    found = []
    for name, sid, keys in sf.DEPARTMENTS:
        words = [name.replace("แผนกวิชา", ""), *keys]
        words += [p + s for s in _SHORT.get(sid, ()) for p in ("ช่าง", "แผนก", "สาขา")]
        hits = [(q.index(w), len(w)) for w in (re.sub(r"\s", "", w.lower()) for w in words) if w in q]
        if hits:
            found.append((*max(hits, key=lambda h: h[1]), sid))
    # ตัดคำที่เป็นส่วนย่อยของอีกแผนก เช่น "คอมพิวเตอร์" ใน "ดิจิทัล"
    asked = re.fullmatch(r"(?:มี|เปิดสอน|สนใจ|อยากเรียน)(บัญชี|อิเล็ก|การตลาด)(?:ไหม|มั้ย|บ้าง)?(?:ครับ|คะ|ค่ะ)?", q)
    if asked and not found:
        return [{"บัญชี": 34, "อิเล็ก": 46, "การตลาด": 31}[asked[1]]]
    return [sid for start, size, sid in sorted(found)
            if not any(s2 <= start and start + size <= s2 + n2 and n2 > size for s2, n2, _ in found)]


def _card(sid, level=None):
    name, p = _NAMES[sid], sf.PROGRAMS.get(sid, {})
    lines = [name]
    levels = [k for k in ("ปวช.", "ปวส.", "ทล.บ.") if k in p and (not level or k == level)]
    lines += [f"• {k} สาขา{p[k]}" for k in levels]
    if not levels:
        lines.append(f"• ยังไม่พบข้อมูลสาขา{'ระดับ ' + level if level else ''}ของแผนกนี้ในเอกสารที่ตรวจ")
    if "award" in p:
        lines.append(f"• ผลงาน: {p['award']}")
    if sid in _FIT:
        lines.append(f"• ข้อสังเกตทั่วไป (ไม่ใช่หลักสูตรของวิทยาลัย): น่าจะเหมาะกับคนที่{_FIT[sid]}")
    lines.append(f"• หน้าแผนก: {p.get('site') or sf.hr_url(sid, sf.DEPT_DIVISION)}")
    return "\n".join(lines)


def _guide(sids, question, level):
    parts = [_card(s, level) for s in sids[:3]]
    if len(sids) == 1 and sids[0] == 50 and not re.search(r"เทคโนโลยีคอมพิวเตอร์", question):
        parts.append("ถ้า “คอม” หมายถึงงานระบบข้อมูลหรือธุรกิจออนไลน์ ยังมีแผนกเทคโนโลยีสารสนเทศ และเทคโนโลยีธุรกิจดิจิทัล")
    tail = ["ยังไม่มีข้อมูลยืนยันเรื่องรายวิชา อาชีพหลังจบ ค่าใช้จ่าย และจำนวนรับ"]
    if re.search(r"สมัคร", question):
        tail.append(f"สมัครเรียน: {sf.STUDENT_LINKS['admission']} กำหนดการดูที่ {sf.OTHER_LINKS['news_all']}")
    tail.append("จบ ม.3 หรือ ปวช. มา และชอบทำอะไรครับ" if not level else "สนใจงานด้านไหนเป็นพิเศษครับ")
    if any(sid in sf.PROGRAMS for sid in sids):
        tail.append(sf.PLAN_NOTE)
    return "\n\n".join(parts) + "\n\n" + "\n".join(tail)


def _level(question):
    if re.search(r"ปวส|จบ\s*ปวช", question):
        return "ปวส."
    if re.search(r"ปวช|จบ\s*ม\.?\s*3", question):
        return "ปวช."
    if re.search(r"ปริญญา|ทล\.?บ", question):
        return "ทล.บ."
    return None


def _location(q, sids):
    if not _WHERE.search(q) or re.search(r"เมนู|ระบบ|ศธ|rms|ตาราง|ผลการเรียน|เกรด|ฟอร์ม|จอดรถ", q, re.IGNORECASE):
        return None, None
    if re.search(r"ห้องสมุด", q):
        return (f"ห้องสมุดอยู่{sf.LIBRARY_PLACE}ครับ\nตอนนี้คุณอยู่ตรงไหน ถ้าหาไม่เจอให้ถามเจ้าหน้าที่ใกล้จุดนั้น\n"
                f"{sf.PLAN_NOTE}"), "location"
    if not sids or re.search(r"(?:ห้อง|ตึก|อาคาร)\s*(?:ที่\s*)?\d", q):
        return None, None
    name = _NAMES[sids[0]]
    building = sf.PROGRAMS.get(sids[0], {}).get("building")
    if not building:
        return (f"ยังไม่มีข้อมูลตำแหน่งของ{name}ครับ ถามครูหรือเจ้าหน้าที่ใกล้จุดที่คุณอยู่โดยแจ้งชื่อแผนกได้เลย"), "no-route"
    room = " ส่วนห้องพักครูอยู่ห้องไหนในอาคารยังไม่ยืนยัน" if "ห้องพัก" in q else ""
    return (f"{name}: {building}ครับ{room}\nยังไม่มีเส้นทางเดินในอาคาร ตอนนี้คุณอยู่ตรงไหนครับ\n{sf.PLAN_NOTE}"), "location"


def answer(question, history=None):
    """คืน (ข้อความ, ชนิด) หรือ (None, None) เมื่อไม่ใช่เรื่องของชั้นนี้"""
    q = (question or "").strip()
    if not q or re.search(r"กี่\s*(?:แผนก|สาขา)", q):  # ถามจำนวน: ให้รายการแผนก
        return None, None
    if re.search(r"อาคารวิทยบริการ", q):
        return f"อาคารวิทยบริการคือ{sf.LIBRARY_PLACE.split(' (')[0]} ห้องสมุดอยู่ชั้นบนครับ\n{sf.PLAN_NOTE}", "location"
    sids = departments_in(q)
    if not sids and re.search(r"ปริญญาตรี|ป\.?\s*ตรี|ทล\.?\s*บ", q) and not re.search(r"สมัคร|ค่า|ทุน|จบ", q):
        rows = "\n".join(f"• {_NAMES[s]}: {p['ทล.บ.']}" for s, p in sf.PROGRAMS.items() if "ทล.บ." in p)
        return f"สาขาระดับปริญญาตรี (ทล.บ.) ที่พบในเอกสารครับ\n{rows}\n\n{sf.PLAN_NOTE}", "facts-department"
    text, kind = _location(q, sids)
    if text:
        return text, kind
    talked = next((d for _, a in reversed((history or [])[-2:]) if (d := departments_in(a.split("\n")[0]))), [])  # คำตอบก่อนหน้าขึ้นต้นด้วยชื่อแผนก
    if talked and not sids and re.fullmatch(r"(?:แล้ว)?(?:แผนกนี้)?(?:อยู่)?(?:ที่)?(?:ตึก|อาคาร|ตรง|ชั้น)ไหน(?:ครับ|คะ|ค่ะ)?", q.replace(" ", "")):
        return _location(q, talked)
    if re.search(r"ค่าเทอม|ค่าเล่าเรียน", q) and (sids or _level(q) or talked):
        return sf.fees_text(), "facts-fees"  # ผู้สมัครถามค่าเรียนของแผนก ไม่ใช่เมนูข้อมูลการเงินส่วนตัว
    if _OTHER_TOPIC.search(q):
        return None, None
    previous = history[-1][0] if history else ""
    interest = next((ids for pattern, ids in _INTERESTS if re.search(pattern, q, re.IGNORECASE)), None)
    guiding = bool(previous) and bool(talked or _GUIDE_CUE.search(previous) or _UNDECIDED.search(previous) or departments_in(previous))

    if not sids and interest and (guiding and re.search(r"ชอบ|สนใจ|อยาก|ถนัด", q)
                                  or re.search(r"(?:ชอบ|สนใจ|ถนัด).*(?:เรียน|แผนก|สาขา)", q)
                                  or re.search(r"อยาก(?:จะ)?เรียน", q)
                                  or re.search(r"(?:แผนก|สาขา).{0,8}เกี่ยวกับ", q)
                                  or (guiding and re.match(r"ชอบ|สนใจ|ถนัด", q))):
        return _guide(list(interest), q, _level(q) or _level(previous)), "facts-department"
    if not sids and guiding and len(q) < 40 and re.search(r"ปวช|ปวส|ปริญญา|อาชีพ|จบแล้ว|เรียนอะไร|สมัคร(?:ยังไง|ที่ไหน)|จบ\s*ม", q):
        sids = talked or departments_in(previous)
    bare = len(re.sub(r"แผนก|วิชา|สาขา|ช่าง|ครับ|ค่ะ|คะ|ล่ะ|\s", "", q)) <= 16  # พิมพ์แค่ชื่อแผนก
    if sids and (_GUIDE_CUE.search(q) or guiding or bare) and not _WHERE.search(q):
        return _guide(sids, q, _level(q)), "facts-department"
    if not sids and re.search(r"(?:แผนก|สาขา)ช่าง|ช่าง(?:มีไร|มีอะไร|อะไรบ้าง)", q):
        names = "\n".join(f"• {_NAMES[s]} — {_FIT[s]}" for s in _TECH)
        return (f"กลุ่มช่างและเทคโนโลยีมีตัวเลือกเหล่านี้ครับ (คำอธิบายท้ายชื่อเป็นข้อสังเกตทั่วไป)\n{names}\n\n"
                "ชอบงานแบบไหน และจบ ม.3 หรือ ปวช. มาครับ"), "facts-department"
    if not sids and _UNDECIDED.search(q):
        return ("ช่วยเลือกได้ครับ ขอรู้สองอย่าง: จบ ม.3 หรือ ปวช. มา และชอบทำอะไร "
                "(เช่น ซ่อมรถ คอมพิวเตอร์ งานไฟฟ้า ตัวเลข ค้าขาย ทำอาหาร)"), "guide-ask"
    return None, None

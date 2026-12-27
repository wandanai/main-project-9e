"""ข้อเท็จจริงของวิทยาลัยเทคนิคน่านที่ตรวจจากเว็บไซต์ทางการ (www.technicnan.ac.th)

เป็นแหล่งข้อมูลเดียว (single source of truth) ของ:
  1) คำตอบตรง (ไม่ต้องใช้ LLM) ผ่าน school_fact_answer()
  2) ไฟล์ knowledge/school_site_directory.md ที่สร้างด้วย build_knowledge.py (ให้ RAG ใช้ด้วย)

สถานะข้อมูล: คัดจากเว็บเมื่อ CHECKED_ON โดยอ่านจากหน้าเว็บ ยังไม่ผ่านการยืนยันจากเจ้าหน้าที่วิทยาลัย
เมื่อเว็บเปลี่ยน ให้แก้ที่ไฟล์นี้แล้วรัน `py build_knowledge.py`
"""
import re
from urllib.parse import quote

BASE = "https://www.technicnan.ac.th/"
CHECKED_ON = "2026-12-18"
OWNER = "ยังไม่ได้ระบุ — ผู้รับผิดชอบโครงการต้องกำหนดผู้ตรวจข้อมูลและรอบทบทวน"
STALE_AFTER_DAYS = 90


def days_since_checked(today=None):
    from datetime import date, datetime
    today = today or datetime.now().astimezone().date()
    return (today - date.fromisoformat(CHECKED_ON)).days


def is_stale(today=None):
    return days_since_checked(today) > STALE_AFTER_DAYS
STATUS_NOTE = (
    f"ข้อมูลนี้คัดจากเว็บไซต์วิทยาลัยเมื่อ {CHECKED_ON} ยังไม่ผ่านการยืนยันจากเจ้าหน้าที่ "
    "หากข้อมูลสำคัญ ควรโทรสอบถามวิทยาลัยอีกครั้ง"
)

CONTACT = {
    "name": "วิทยาลัยเทคนิคน่าน (สังกัดสถาบันการอาชีวศึกษาภาคเหนือ 2)",
    "address": "เลขที่ 2 ถ.รอบกำแพงเมืองทิศตะวันตก ต.ในเวียง อ.เมือง จ.น่าน 55000",
    "phone": "0-5471-9552",
    "fax": "0-5471-9551",
    "email": "Saraban@technicnan.ac.th",
    "webmaster_email": "admin@technicnan.ac.th",
    "webmaster_phone": "0-5471-9552 ต่อ 150",
    "web": "www.technicnan.ac.th",
    # สองเพจ: ผู้ดูแลโครงการแจ้ง 2026-12-27
    "facebook": "https://www.facebook.com/NANNTC01 และ https://www.facebook.com/NanTechnicalCollege (ผู้ดูแลโครงการแจ้ง 2026-12-27)",
    "map_page": BASE + "IS_his4.php",
}

DIRECTOR = "นายพูลศักดิ์ ศรีวรมย์ (ผู้อำนวยการ ตามหน้าคณะผู้บริหารบนเว็บ: " + BASE + "IS_director.php)"


def hr_url(sub_id, dept):
    return f"{BASE}HR_detail.php?id_subdep={sub_id}&name_dep={quote(dept)}"


# (ฝ่าย, [(ชื่องาน, id)])
DIVISIONS = [
    ("ฝ่ายกิจการนักเรียน นักศึกษา", [
        ("งานกิจกรรมนักเรียน นักศึกษา", 18),
        ("งานสวัสดิการนักเรียน นักศึกษา", 22),
        ("งานโครงการพิเศษและการบริการชุมชน", 23),
        ("งานปกครองและงานปลอดภัยนักเรียนนักศึกษา", 61),
        ("งานครูที่ปรึกษาและการแนะแนว", 63),
    ]),
    ("ฝ่ายบริหารทรัพยากร", [
        ("งานบริหารงานทั่วไป", 5),
        ("งานบริหารและพัฒนาทรัพยากรบุคคล", 6),
        ("งานการบัญชี", 8),
        ("งานพัสดุ", 9),
        ("งานอาคารสถานที่", 10),
        ("งานทะเบียน", 11),
        ("งานการเงิน", 52),
        ("งานสำนักงานอาชีวศึกษาจังหวัด", 67),
    ]),
    ("ฝ่ายยุทธศาสตร์และแผนงาน", [
        ("งานพัฒนายุทธศาสตร์ แผนงาน และงบประมาณ", 25),
        ("งานศูนย์ดิจิทัลและสื่อสารองค์กร", 26),
        ("งานส่งเสริมการวิจัย นวัตกรรม และสิ่งประดิษฐ์", 28),
        ("งานมาตรฐานและการประกันคุณภาพการศึกษา", 29),
        ("งานส่งเสริมธุรกิจและการเป็นผู้ประกอบการ", 58),
        ("งานติดตามและประเมินผลการอาชีวศึกษา", 65),
    ]),
    ("ฝ่ายวิชาการ", [
        ("งานพัฒนาหลักสูตรและการเรียนการรู้", 14),
        ("งานวิทยบริการและเทคโนโลยีการศึกษา", 17),
        ("งานอาชีวศึกษาระบบทวิภาคีและความร่วมมือ", 24),
        ("งานวัดผลและประเมินผล", 38),
        ("งานพัฒนาหลักสูตรสายเทคโนโลยีหรือสายปฏิบัติการ", 53),
        ("งานการศึกษาพิเศษและความเสมอภาคทางการศึกษา", 64),
    ]),
]

# (ชื่อแผนกตามเว็บ, id, คำค้นที่ผู้ใช้อาจพิมพ์)
DEPARTMENTS = [
    ("แผนกวิชาการตลาด", 31, ("การตลาด",)),
    ("แผนกวิชาการจัดการสำนักงาน", 33, ("จัดการสำนักงาน", "เลขา")),
    ("แผนกวิชาการบัญชี", 34, ("การบัญชี", "แผนกบัญชี", "แผนกวิชาการบัญชี")),
    ("แผนกวิชาเทคโนโลยีสารสนเทศ", 35, ("เทคโนโลยีสารสนเทศ", "ไอที", "แผนก it")),
    ("แผนกวิชาสามัญสัมพันธ์", 36, ("สามัญสัมพันธ์", "วิชาสามัญ")),
    ("แผนกวิชาช่างไฟฟ้ากำลัง", 43, ("ไฟฟ้ากำลัง", "ช่างไฟ")),
    ("แผนกวิชาช่างกลโรงงาน", 44, ("ช่างกลโรงงาน", "กลโรงงาน")),
    ("แผนกวิชาช่างเชื่อมโลหะ", 45, ("เชื่อมโลหะ", "ช่างเชื่อม")),
    ("แผนกวิชาช่างอิเล็กทรอนิกส์", 46, ("อิเล็กทรอนิกส์",)),
    ("แผนกวิชาช่างยนต์", 47, ("ช่างยนต์",)),
    ("แผนกวิชาช่างก่อสร้าง", 49, ("ช่างก่อสร้าง", "ก่อสร้าง")),
    ("แผนกวิชาเทคโนโลยีคอมพิวเตอร์", 50, ("เทคโนโลยีคอมพิวเตอร์", "คอมพิวเตอร์", "แผนกคอม", "ช่างคอม")),
    ("แผนกวิชาเมคคาทรอนิกส์และหุ่นยนต์", 55, ("เมคคาทรอนิกส์", "เมคคา", "หุ่นยนต์", "mechatronics")),
    ("แผนกวิชาเทคนิคพื้นฐาน", 56, ("เทคนิคพื้นฐาน",)),
    ("แผนกวิชาอาหารและโภชนาการ", 57, ("อาหารและโภชนาการ", "โภชนาการ")),
    ("แผนกวิชาเทคนิคยานยนต์ไฟฟ้า", 59, ("ยานยนต์ไฟฟ้า", "รถยนต์ไฟฟ้า", "แผนกev", "ช่างev")),
    ("แผนกวิชาเทคโนโลยีธุรกิจดิจิทัล", 60, ("ธุรกิจดิจิทัล", "ดิจิทัล")),
    ("แผนกวิชาเทคนิคอุตสาหกรรม", 68, ("เทคนิคอุตสาหกรรม",)),
]
DEPT_DIVISION = "ฝ่ายวิชาการ"

STUDENT_LINKS = {
    "timetable_student": [
        ("ตารางเรียน ภาคเรียนที่ 1", BASE + "ST_table.php?type_stu=1"),
        ("ตารางเรียน ภาคเรียนที่ 2", BASE + "ST_table.php?type_stu=2"),
        ("ตารางเรียน ภาคฤดูร้อน", BASE + "ST_table.php?type_stu=s"),
    ],
    "timetable_teacher": [
        ("ตารางสอน ภาคเรียนที่ 1", BASE + "ST_tablekru.php?type_learn=1"),
        ("ตารางสอน ภาคเรียนที่ 2", BASE + "ST_tablekru.php?type_learn=2"),
    ],
    "student_forms_page": BASE + "ST_form.php",
    "student_forms": [
        ("รายละเอียดการมอบตัว ภาคเรียนที่ 1 ปีการศึกษา 2565", BASE + "data/175.pdf"),
        ("ฟอร์มคำร้องทั่วไป", BASE + "data/91.pdf"),
        ("ฟอร์มขอลาพัก", BASE + "data/90.pdf"),
        ("ฟอร์มขอกลับเข้าเรียน", BASE + "data/89.pdf"),
        ("ใบลานักเรียน นักศึกษา", BASE + "data/99.pdf"),
        ("ใบรับรองความประพฤติ", BASE + "data/88.pdf"),
        ("ใบมอบตัว", BASE + "data/174.pdf"),
        ("แบบฟอร์มขอเรียนออนไลน์", BASE + "data/172.pdf"),
    ],
    "staff_forms_page": BASE + "IS_doc.php",
    "advisors_pdf": BASE + "file/" + quote("ครูที่ปรึกษา.pdf"),
    "student_list": BASE + "ST_name.php",
    "graduates": BASE + "student_out.php",
    "buildings": BASE + "IS_place.php",
    "grades_rms": "https://rms.technicnan.ac.th/?p=login",
    "rms_main": "https://rms.technicnan.ac.th/?p=login",
    "std02": "https://std2018.vec.go.th/",
    "elibrary": "http://nan.vlcloud.net/",
    "loan_site": "https://www.sites.google.com/view/technicnan-studentloan64/",
    "loan_ktb": "https://www.e-studentloan.ktb.co.th/STUDENT/jsp/ESLLand.jsp",
    "ivers": "https://ivers.vec.go.th/web/Login.htm?mode=index",
    "admission": "https://admission.vec.go.th/",
    "idplan": "https://idplan.ovec.go.th/idplan/login/",
}

OTHER_LINKS = {
    "complaint": BASE + "appeal.php",
    "question": BASE + "question.php",
    "ita": BASE + "ITA.php",
    "news_all": BASE + "total_new.php?type_d=1",
    "announce_all": BASE + "total_new.php?type_d=3",
    "procure_all": BASE + "total_new.php?type_d=5",
    "photos": BASE + "total_pic.php",
    "magazine": BASE + "total_magazine.php",
    "works": BASE + "total_doc.php",
    "sar": [
        ("SAR 2568", "https://drive.google.com/file/d/1aEG1WVwbKQk0lH6cxM6PUBUv3Q7c1nhz/view?usp=sharing"),
        ("SAR 2567", "https://drive.google.com/file/d/1ObuLICJzHSVFOCr0nskJPIkYSDs0ZaYs/view?usp=sharing"),
        ("SAR 2566", BASE + "data/284.pdf"),
        ("SAR 2565", BASE + "data/243.pdf"),
        ("SAR 2564", BASE + "data/228.pdf"),
    ],
    "history": BASE + "IS_his.php",
    "vision": BASE + "IS_his1.php",
    "motto": BASE + "IS_his2.php",
    "anthem": BASE + "IS_his3.php",
    "logo": BASE + "logo.php",
    "structure": BASE + "IS_struc.php",
    "director": BASE + "IS_director.php",
    "uniform": BASE + "IS_his5.php",
    "law": BASE + "IS_his6.php",
    "staff": BASE + "IS_human.php",
    "finance": BASE + "IS_finance.php",
    "students_info": BASE + "IS_student.php",
    "equipment": BASE + "IS_suppile.php",
    "awards": BASE + "IS_reward.php",
    "labor": BASE + "IS_labor.php",
    "it_policy_dir": BASE + "file/IT/",
    "curriculum_pws_2557": "https://bit.ly/3iMtIGn",
    "curriculum_pws_2563": "https://bit.ly/3gGYy1h",
    "curriculum_page": hr_url(14, "ฝ่ายวิชาการ"),
    "assessment_page": hr_url(38, "ฝ่ายวิชาการ"),
}

IT_POLICIES = [
    "แนวนโยบาย IT", "การตรวจจับการบุกรุก", "เครือข่ายและเครื่องคอมพิวเตอร์แม่ข่าย",
    "การควบคุมการเข้าถึงระบบ", "สำรองข้อมูล (Backup Policy)", "เครือข่ายไร้สาย (Wireless Policy)",
    "จดหมายอิเล็กทรอนิกส์ (E-mail Policy)", "ไฟร์วอลล์ (Firewall Policy)", "นโยบายการสร้างความตระหนัก",
]


# ------------------------------------------------------------ ข้อมูลที่ผู้ดูแลโครงการแจ้ง (ไม่ใช่เว็บทางการ)
PARKING = {
    "text": "จอดรถภายในวิทยาลัยได้ บริเวณข้างสนามหญ้าและสนามบาส",
    "source": "ผู้ดูแลโครงการแจ้ง", "date": "2026-12-23",
}

# ------------------------------------------------------------ แผนผังอาคารและรหัสห้อง
MAP_URL = ("https://sites.google.com/technicnan.ac.th/webapp-sartechnicnan/"
           "%E0%B8%82%E0%B8%AD%E0%B8%A1%E0%B8%A5%E0%B8%9E%E0%B8%99%E0%B8%90%E0%B8%B2%E0%B8%99/"
           "%E0%B8%82%E0%B8%AD%E0%B8%A1%E0%B8%A5%E0%B8%94%E0%B8%B2%E0%B8%99%E0%B8%AD%E0%B8%B2%E0%B8%84%E0%B8%B2%E0%B8%A3%E0%B8%AA%E0%B8%96%E0%B8%B2%E0%B8%99%E0%B8%97/"
           "%E0%B9%81%E0%B8%9C%E0%B8%99%E0%B8%9C%E0%B8%87%E0%B8%82%E0%B8%AD%E0%B8%87%E0%B8%A7%E0%B8%97%E0%B8%A2%E0%B8%B2%E0%B8%A5%E0%B8%A2")
MAP_NOTE = f"ดูรูปแผนผังวิทยาลัย (ตรวจเมื่อ 2026-12-24): {MAP_URL}"
BUILDINGS = dict(enumerate((
    "อาคารอำนวยการ", "อาคารวิทยาศาสตร์", "อาคารไฟฟ้า", "อาคารการท่องเที่ยวและการโรงแรม", "อาคารพาณิชยกรรม",
    "อาคารสามัญ", "อาคารคหกรรมศาสตร์", "อาคารเรียนและปฏิบัติการช่างกลโรงงาน", "อาคารเรียนและปฏิบัติการอิเล็กทรอนิกส์",
    "โรงฝึกงานช่างก่อสร้าง", "โรงฝึกงานช่างยนต์", "อาคารวิทยบริการ", "โรงฝึกงานช่างเชื่อม", "ป้อมยาม",
    "อาคารประชาสัมพันธ์", "ศาลาที่พัก", "ห้องปกครอง", "ห้องนอนครูเวร", "โรงพิมพ์ซิลค์สกรีน", "บ้านพักผู้อำนวยการ",
    "บ้านพักครู", "สนามพักผ่อน สนามเด็กเล่น", "อาคารศิริราชสมบัติครบรอบ 60 ปี", "พระวิษณุกรรม", "เสาธง",
    "พระพุทธรูป", "สวนหย่อม", "ห้องน้ำนักเรียน นักศึกษา", "โรงฝึกงานและปฏิบัติการสายไฟ", "โรงอาหารและหอประชุมวิษณุรักษ์",
    "อาคารเทคนิคปฏิบัติการ (Fix it Center)", "บริเวณที่จอดรถ", "สนามฟุตบอล", "โรงยิม", "อาคารสมาคมครูและผู้ปกครอง",
    "ป้ายประชาสัมพันธ์", "อาคารสถาบันการอาชีวศึกษาภาคเหนือ", "อาคารพัสดุ", "ศาลาที่พัก", "เทคนิคมินิมาร์ท"), start=1))
_PLACE_NAMES = (
    (r"โรงอาหาร|หอประชุม", 30), (r"ห้องน้ำ", 28), (r"ห้องปกครอง", 17), (r"สนามฟุตบอล|สนามบอล", 33),
    (r"โรงยิม|ยิม(?!นาส)", 34), (r"พัสดุ", 38), (r"มินิมาร์ท", 40), (r"fix\s*it", 31), (r"ป้อมยาม", 14),
    (r"เสาธง", 25), (r"พระวิษณุ", 24), (r"(?:อาคาร|ตึก)อำนวยการ", 1), (r"(?:อาคาร|ตึก)ประชาสัมพันธ์", 15),
    (r"(?:อาคาร|ตึก)วิทยาศาสตร์", 2), (r"(?:อาคาร|ตึก)สามัญ", 6), (r"สมาคมครู", 35), (r"(?:อาคาร|ตึก)ไฟฟ้า", 3), (r"(?:อาคาร|ตึก)(?:การ)?ท่องเที่ยว|(?:อาคาร|ตึก)(?:การ)?โรงแรม", 4),
    (r"(?:อาคาร|ตึก)(?:พา[ณน]ิช|บัญชี)", 5), (r"(?:อาคาร|ตึก)คหกรรม", 7), (r"(?:อาคาร|ตึก)(?:ช่าง)?กลโรงงาน", 8),
    (r"(?:อาคาร|ตึก)(?:ช่าง)?อิเล็ก", 9),
)
_ASK_WHERE = re.compile(r"ไป|อยู่|ทาง|ตรงไหน|ที่ไหน|ตึกไหน|อาคารไหน|ชั้นไหน|หาไม่เจอ|เลขอะไร|คือ(?:อะไร|ตึก|อาคาร)", re.I)
_NOT_PLACE = re.compile(r"ตาราง|ผลการเรียน|เกรด|รายชื่อ|เมนู|ศธ|std|rms|ระบบ|ออนไลน์|เปิดกี่|ปิดกี่|กี่โมง|ติดต่อ|เบอร์", re.I)
_ROOM = re.compile(r"ห้อง(?:เรียน)?\s*(?:ที่\s*|เลข\s*)?(\d{3,4})(?![\d/-])")
_BARE_ROOM = re.compile(r"^(\d{3})\s*(?=อยู่|ไป|ตึกไหน|อาคารไหน|ชั้นไหน|คือห้อง)")
_BUILDING_NO = re.compile(r"(?:อาคาร|ตึก)\s*(?:ที่\s*|หมายเลข\s*|เลข\s*)?(\d{1,2})(?![\d/-])")


def building_answer(question):
    """คืนข้อความบอกอาคาร/ห้อง หรือ None เมื่อไม่ใช่คำถามสถานที่ที่มีข้อมูล"""
    q = (question or "").strip()
    if _NOT_PLACE.search(q):
        return None
    room = _ROOM.search(q) or _BARE_ROOM.match(q)
    if room:
        code = room[1]
        if len(code) == 3 and "0" not in code:
            building, floor, order = map(int, code)
            return (f"ห้อง {code}: อาคาร {building} ({BUILDINGS[building]}) ชั้น {floor} ห้องที่ {order} นับจากซ้ายไปขวาครับ\n"
                    f"(อ่านจากรหัสห้องตามที่ผู้ดูแลโครงการแจ้ง)\n{MAP_NOTE}")
        return None
    if not _ASK_WHERE.search(q):
        return None
    number = _BUILDING_NO.search(q)
    if number:
        n = int(number[1])
    else:
        n = next((i for pattern, i in _PLACE_NAMES if re.search(pattern, q, re.I)), None)
    if n not in BUILDINGS:
        return None
    return (f"{BUILDINGS[n]} คือหมายเลข {n} บนแผนผังวิทยาลัยครับ\n"
            f"ยังไม่มีเส้นทางเดินจากจุดที่คุณอยู่ ให้เทียบตำแหน่งจากรูปแผนผัง\n{MAP_NOTE}")


def buildings_text():
    return "\n".join(f"• {n}. {name}" for n, name in BUILDINGS.items()) + "\n" + MAP_NOTE


# ------------------------------------------------------------ หลักสูตรและอาคาร จากแผนพัฒนาสถานศึกษา
PLAN_URL = "https://technicnan.ac.th/data/227.pdf"
PLAN_NOTE = (
    f"ที่มา: แผนพัฒนาสถานศึกษา พ.ศ. 2565–2569 (จัดทำ ก.ค. 2565, เปิดอ่าน 2026-12-23) {PLAN_URL} "
    "ชื่อสาขาและการใช้อาคารอาจเปลี่ยนแล้ว"
)
_WORKSHOP = "อาคารโรงฝึกงาน 10–11 และอาคารโรงฝึกงาน 4 ชั้น (ใช้ร่วมช่างยนต์/ช่างก่อสร้าง)"
# id แผนก -> สาขาตามระดับ / อาคาร / ผลงานที่เอกสารระบุ  (การจับคู่สาขา ปวส. กับแผนกเทียบจากชื่อสาขา)
PROGRAMS = {
    31: {"ปวช.": "การตลาด", "ปวส.": "การตลาด", "building": "อาคาร 5 (ชั้น 2)"},
    33: {"ปวช.": "การเลขานุการ", "ปวส.": "การจัดการสำนักงาน", "building": "อาคาร 5 (ชั้น 3)",
         "award": "พิมพ์ดีดภาษาอังกฤษด้วยคอมพิวเตอร์ ปวช. ชนะเลิศเหรียญทองระดับชาติ ปีการศึกษา 2563"},
    34: {"ปวช.": "การบัญชี", "ปวส.": "การบัญชี", "ทล.บ.": "การบัญชี", "building": "อาคาร 5 (ชั้น 1–2)"},
    43: {"ปวช.": "ช่างไฟฟ้ากำลัง", "ปวส.": "ไฟฟ้า (งานไฟฟ้ากำลัง)", "ทล.บ.": "เทคโนโลยีไฟฟ้า", "building": "อาคาร 3"},
    44: {"ปวช.": "ช่างกลโรงงาน (เครื่องมือกล)", "ปวส.": "เทคนิคการผลิต (เครื่องมือกล)", "building": "อาคาร 8 (ชั้น 1 และ 3)"},
    45: {"ปวช.": "ช่างเชื่อมโลหะ", "ปวส.": "เทคนิคโลหะ (ตรวจสอบและทดสอบงานเชื่อม)", "building": "อาคาร 13 (โรงฝึกงานช่างเชื่อม ตามแผนผังบนเว็บ)"},
    46: {"ปวช.": "ช่างอิเล็กทรอนิกส์", "ปวส.": "อิเล็กทรอนิกส์ (อิเล็กทรอนิกส์อุตสาหกรรม)", "building": "อาคาร 9"},
    47: {"ปวช.": "ช่างยนต์ (งานยานยนต์)", "ปวส.": "เทคนิคเครื่องกล (เทคนิคยานยนต์)", "building": _WORKSHOP},
    49: {"ปวช.": "ช่างก่อสร้าง", "ปวส.": "ก่อสร้าง", "ทล.บ.": "เทคโนโลยีการก่อสร้าง", "building": _WORKSHOP},
    50: {"ปวช.": "ช่างเทคนิคคอมพิวเตอร์", "ปวส.": "เทคโนโลยีคอมพิวเตอร์ (คอมพิวเตอร์ฮาร์ดแวร์)",
         "award": "พัฒนามัลติมีเดียแบบหลายมิติ รองชนะเลิศอันดับ 2 ระดับภาคเหนือ ปีการศึกษา 2563"},
    55: {"ปวช.": "แมคคาทรอนิกส์", "site": "https://sites.google.com/view/nanrobot"},
    56: {"building": "อาคาร 8 (ชั้น 2 และ 4)",
         "award": "ทักษะงานฝึกฝีมือ ปวช. รองชนะเลิศอันดับ 1 ระดับภาคเหนือ ปีการศึกษา 2563"},
    36: {"building": "อาคาร 6"},
    57: {"ปวช.": "อาหารและโภชนาการ", "ปวส.": "อาหารและโภชนาการ", "building": "อาคาร 7 (ชั้น 1)"},
    59: {"ปวส.": "ยานยนต์ไฟฟ้า (อยู่ในตารางแผนรับปี 2565)"},
    60: {"ปวส.": "เทคโนโลยีธุรกิจดิจิทัล"},
}
LIBRARY_PLACE = "อาคาร 12 (อาคารวิทยบริการ) ชั้นบน"


def parking_text():
    return f"{PARKING['text']}ครับ\n(ข้อมูลจาก{PARKING['source']} {PARKING['date']})"


def hours_text(question):
    """ตอบเฉพาะเรื่องเวลาเปิด ไม่แนบข้อมูลติดต่อทั้งชุด"""
    rest = re.sub(r"เปิด|ปิด|กี่โมง|เวลา|ทำการ|ตอนไหน|เมื่อไหร่|เมื่อไร|วันไหน|บ้าง|ครับ|ค่ะ|คะ|ไหม|มั้ย|ถึง|และ|วัน|เสาร์|อาทิตย์|[?\s]", "", question)
    if not rest or re.search(r"วิทยาลัย|โรงเรียน|สำนักงาน|ราชการ|งาน", rest):
        return f"แหล่งข้อมูลที่ตรวจไม่ได้ระบุเวลาทำการครับ สอบถามได้ที่ {CONTACT['phone']}"
    extra = f" ห้องสมุดออนไลน์: {STUDENT_LINKS['elibrary']}" if "สมุด" in rest else ""
    name = rest[:30]
    return (f"ยังไม่มีข้อมูลเวลาเปิด–ปิดของ{name}ครับ "
            f"ถามครูที่ปรึกษาหรือผู้ดูแล{name}ได้โดยตรง" + extra)


# ------------------------------------------------------------ ตัวสร้างข้อความ
def _links(items):
    return "\n".join(f"• {t}: {u}" for t, u in items)


def contact_text():
    c = CONTACT
    return (
        f"ช่องทางติดต่อ {c['name']} ตามเว็บไซต์ทางการ:\n"
        f"• ที่อยู่: {c['address']}\n"
        f"• โทรศัพท์: {c['phone']} (โทรสาร {c['fax']})\n"
        f"• อีเมลสารบรรณ: {c['email']}\n"
        f"• เว็บไซต์: {c['web']}\n"
        f"• Facebook: {c['facebook']}\n"
        f"• แผนที่/ที่ตั้ง: {c['map_page']}\n"
        f"• ผู้ดูแลเว็บ: {c['webmaster_email']} โทร {c['webmaster_phone']}\n"
        "เว็บไม่ได้ระบุเบอร์ตรงของแต่ละงาน (เช่น งานทะเบียน) ให้โทรเบอร์กลางแล้วขอต่อแผนกที่ต้องการ "
        "และเว็บไม่ได้ระบุเวลาทำการ จึงยังบอกเวลาไม่ได้ครับ"
    )


def contact_answer(question):
    """ให้เฉพาะช่องทางที่ถาม; ถามกว้าง ๆ จึงให้รายการหลัก"""
    c = CONTACT
    parts = []
    if re.search(r"เบอร์|โทร", question):
        parts.append(f"โทรศัพท์: {c['phone']} (เว็บไม่ได้ระบุเบอร์ตรงของแต่ละงาน ให้ขอต่อจากเบอร์กลาง)")
    if re.search(r"เมล(?!็|อน)|e-?mail", question, re.IGNORECASE):
        parts.append(f"อีเมลสารบรรณ: {c['email']}")
    if re.search(r"(?:มี|ขอ|แอด)\s*(?:ไลน์|line)", question, re.IGNORECASE):
        parts.append("ข้อมูลที่ตรวจไม่มีบัญชี LINE ของวิทยาลัยครับ ติดต่อทางอื่นได้ที่")
        parts.append(f"โทรศัพท์: {c['phone']}")
    if re.search(r"เฟซ|facebook|\bfb\b|เพจ|(?:มี|ขอ|แอด)\s*(?:ไลน์|line)", question, re.IGNORECASE):
        parts.append(f"Facebook: {c['facebook']}")
    if re.search(r"เว็บ", question):
        parts.append(f"เว็บไซต์: {c['web']}")
    if re.search(r"ที่อยู่|ที่ตั้ง|แผนที่|map|อยู่ที่|อยู่ตรงไหน|อยู่ไหน|เดินทาง|ไปยังไง|ทางไป|ไปเทคนิคน่าน", question, re.IGNORECASE):
        parts.append(f"ที่อยู่: {c['address']}\nแผนที่: {c['map_page']}")
    if not parts:
        parts = [f"โทรศัพท์: {c['phone']}", f"อีเมลสารบรรณ: {c['email']}", f"Facebook: {c['facebook']}",
                 f"ที่อยู่: {c['address']}"]
    return "\n".join(parts)


def divisions_text():
    lines = ["โครงสร้างหน่วยงานภายในตามเว็บวิทยาลัย:"]
    for div, works in DIVISIONS:
        lines.append(f"\n{div}")
        for name, sid in works:
            lines.append(f"• {name}: {hr_url(sid, div)}")
    lines.append(
        "\nหมายเหตุ: หน้าช่องทางร้องเรียนบนเว็บใช้ชื่อฝ่ายต่างจากเมนูเล็กน้อย "
        "(เช่น ฝ่ายพัฒนากิจการนักเรียนนักศึกษา, ฝ่ายแผนงานและความร่วมมือ) ชื่อทางการล่าสุดควรยืนยันกับวิทยาลัยครับ"
    )
    return "\n".join(lines)


def departments_text():
    lines = [f"แผนกวิชาที่แสดงในเว็บวิทยาลัย ({len(DEPARTMENTS)} แผนก):"]
    for name, sid, _ in DEPARTMENTS:
        lines.append(f"• {name}: {hr_url(sid, DEPT_DIVISION)}")
    lines.append(
        "เว็บที่ตรวจยืนยันได้แค่ชื่อแผนกและหน้าของแผนก ยังไม่ได้ยืนยันว่าแต่ละแผนกเปิดระดับ ปวช./ปวส. สาขาใด "
        "หรือรับสมัครปีนี้หรือไม่ ให้ดูหน้าแผนกหรือสอบถามวิทยาลัยครับ"
    )
    return "\n".join(lines)


def department_text(name, sid):
    return (
        f"{name}\n• หน้าแผนกบนเว็บวิทยาลัย: {hr_url(sid, DEPT_DIVISION)}\n"
        "เว็บที่ตรวจยืนยันได้แค่ชื่อแผนกและหน้าแผนก ยังไม่ได้ยืนยันหลักสูตร ระดับ ปวช./ปวส. หรือการรับสมัครของปีนี้ "
        f"ถ้าต้องการยืนยัน โทร {CONTACT['phone']} ครับ"
    )


def forms_text():
    s = STUDENT_LINKS
    return (
        "แบบฟอร์มสำหรับนักเรียน นักศึกษา (หน้ารวม: " + s["student_forms_page"] + "):\n"
        + _links(s["student_forms"])
        + "\nแบบฟอร์มราชการภายในสำหรับครู-บุคลากร: " + s["staff_forms_page"]
        + "\nส่วนคำร้องออนไลน์ (ขอใบรับรอง แก้ผลการเรียน ฯลฯ) อยู่ในเมนู “ระบบคำร้อง Online” ของ ศธ.02 Online: " + s["std02"]
        + "\nไฟล์ใบมอบตัว/รายละเอียดมอบตัวบนเว็บระบุปีการศึกษา 2565 ซึ่งอาจเป็นฉบับเก่า ควรตรวจกับวิทยาลัยก่อนใช้ครับ"
    )


def timetable_text():
    s = STUDENT_LINKS
    return (
        "ตารางเรียน/ตารางสอนบนเว็บวิทยาลัย:\n"
        "นักเรียน-นักศึกษา\n" + _links(s["timetable_student"])
        + "\nครู-บุคลากร\n" + _links(s["timetable_teacher"])
        + "\nอีกทางคือ ศธ.02 Online > บริการนักเรียน Online > ตารางเรียน/ผลการลงทะเบียนเรียนรายวิชา: " + s["std02"]
    )


def grades_text():
    s = STUDENT_LINKS
    return (
        "เว็บวิทยาลัยมีทางดูผลการเรียนอย่างน้อย 2 ทาง (คนละระบบ):\n"
        f"1) ลิงก์ “ตรวจสอบผลการเรียน” ในเมนูนักเรียน (ระบบ RMS): {s['grades_rms']}\n"
        f"2) ศธ.02 Online > บริการนักเรียน Online > ผลการเรียน: {s['std02']}\n"
        "ไม่มีข้อมูลยืนยันว่าห้องเรียน/ระดับใดต้องใช้ทางไหน ถ้าไม่แน่ใจให้ถามครูที่ปรึกษาหรืองานทะเบียน "
        f"(โทร {CONTACT['phone']}) ครับ อย่าส่งรหัสผ่านหรือเลขประจำตัวในแชต"
    )


def rms_text():
    return (
        "ระบบ RMS ตามเว็บวิทยาลัย:\n"
        f"• หน้าเข้าสู่ระบบ RMS (ใช้ตรวจสอบผลการเรียนได้): {STUDENT_LINKS['rms_main']}\n"
        "RMS เป็นคนละเว็บไซต์กับ ศธ.02 Online ส่วนลิงก์ RMS2016 สำหรับผู้ปกครองและครูเป็นที่อยู่ IP แบบไม่เข้ารหัส "
        "จึงไม่แสดง ให้เข้าผ่านเว็บวิทยาลัยหรือยืนยันทางเข้ากับวิทยาลัยก่อนกรอกรหัส "
        "เมนูภายใน RMS ยังไม่มีคู่มือยืนยัน ถ้าเข้าไม่ได้ให้ติดต่อวิทยาลัย "
        f"โทร {CONTACT['phone']} (ไม่มีเบอร์เฉพาะผู้ดูแล RMS ในข้อมูลที่ตรวจ)"
    )


def loan_text():
    s = STUDENT_LINKS
    return (
        "เรื่อง กยศ. ตามเว็บวิทยาลัย:\n"
        f"• หน้าข้อมูล กยศ. ของวิทยาลัย: {s['loan_site']}\n"
        f"• ระบบ กยศ. ของธนาคารกรุงไทย (ข้อมูลผู้กู้ยืม): {s['loan_ktb']}\n"
        "ไม่มีรายละเอียดกำหนดการหรือคุณสมบัติในข้อมูลที่ตรวจ ให้ดูหน้าข้างต้นหรือโทรสอบถามครับ"
    )


def library_text():
    return (
        f"ห้องสมุดออนไลน์ (e-Library / V.L. Cloud) ตามเว็บวิทยาลัย: {STUDENT_LINKS['elibrary']}\n"
        "เว็บไม่ได้ระบุวิธีสมัครสมาชิก ยืม-คืน หรือเวลาเปิดห้องสมุด จึงยังยืนยันไม่ได้ครับ"
    )


def admission_text():
    return (
        f"การสมัครเรียนใหม่: เว็บวิทยาลัยมีลิงก์ “สมัครเรียนนักศึกษาใหม่” ไปที่ {STUDENT_LINKS['admission']}\n"
        "กำหนดการรับสมัคร คุณสมบัติ และเอกสารเปลี่ยนทุกปี ข้อมูลที่ตรวจไม่ได้ยืนยันรายละเอียดเหล่านี้ "
        f"ให้ดูข่าวประชาสัมพันธ์ {OTHER_LINKS['news_all']} หรือโทร {CONTACT['phone']} ครับ"
    )


def complaint_text():
    o = OTHER_LINKS
    return (
        "ช่องทางที่เว็บวิทยาลัยมี:\n"
        f"• ช่องทางการร้องเรียน: {o['complaint']} (ให้เลือกฝ่ายงานที่ต้องการร้องเรียนในหน้านั้น)\n"
        f"• ถาม-ตอบ/ข้อเสนอแนะ: {o['question']}\n"
        f"• ITA/ข้อมูลสาธารณะ: {o['ita']}\n"
        f"หรือโทร {CONTACT['phone']} / อีเมล {CONTACT['email']} ขั้นตอนและระยะเวลาดำเนินการเว็บไม่ได้ระบุครับ"
    )


def quality_text():
    return "รายงานผลการประเมินตนเอง (SAR) ที่เว็บวิทยาลัยมี:\n" + _links(OTHER_LINKS["sar"])


def it_policy_text():
    return (
        "นโยบาย IT ที่เว็บวิทยาลัยเผยแพร่เป็น PDF (โฟลเดอร์ " + OTHER_LINKS["it_policy_dir"] + "):\n"
        + "\n".join(f"• {p}" for p in IT_POLICIES)
        + "\nลิงก์ไฟล์แต่ละฉบับอยู่ในหน้าแรกของเว็บวิทยาลัยครับ"
    )


def news_text():
    o = OTHER_LINKS
    return (
        "ข่าวและประกาศอัปเดตบ่อย ผมไม่ได้ตรวจสดจึงไม่สรุปรายการล่าสุดให้ ดูได้ที่:\n"
        f"• ข่าวประชาสัมพันธ์ทั้งหมด: {o['news_all']}\n"
        f"• ประกาศ/คำสั่ง: {o['announce_all']}\n"
        f"• จัดซื้อจัดจ้าง: {o['procure_all']}\n"
        f"• ข่าวกิจกรรม/ภาพ: {o['photos']}"
    )


def about_text():
    o = OTHER_LINKS
    return (
        "ข้อมูลทั่วไปของวิทยาลัยตามเว็บ:\n"
        f"• ประวัติ: {o['history']}\n• วิสัยทัศน์และพันธกิจ: {o['vision']}\n"
        f"• คำขวัญและปรัชญา: {o['motto']}\n• แผนภูมิการบริหารงาน: {o['structure']}\n"
        f"• ทำเนียบผู้บริหาร: {o['director']}\n• ข้อมูลบุคลากร: {o['staff']}\n"
        f"• การแต่งกาย: {o['uniform']}\n• อาคารสถานที่: {STUDENT_LINKS['buildings']}\n"
        "ผมไม่ได้คัดเนื้อหาแต่ละหน้ามาไว้ในชุดความรู้ จึงให้ลิงก์ไปอ่านต้นฉบับ (ถ้าสร้างดัชนีเว็บด้วย crawl แล้ว ระบบจะค้นเนื้อหาให้ได้)"
    )


def director_text():
    return f"ผู้อำนวยการ: {DIRECTOR}\nชื่อตำแหน่งอาจเปลี่ยน ควรตรวจหน้าต้นฉบับครับ"


def curriculum_text():
    o = OTHER_LINKS
    return (
        "ข้อมูลหลักสูตรตามเว็บวิทยาลัย:\n"
        f"• งานพัฒนาหลักสูตรและการเรียนการรู้: {o['curriculum_page']}\n"
        f"• หลักสูตร ปวส. พ.ศ. 2557: {o['curriculum_pws_2557']}\n"
        f"• หลักสูตร ปวส. พ.ศ. 2563: {o['curriculum_pws_2563']}\n"
        "หลักสูตร ปวช./ปวส. พ.ศ. 2567 มีลิงก์ที่ bsq.vec.go.th ในหน้าแรกของเว็บวิทยาลัย"
    )


def student_services_text():
    s = STUDENT_LINKS
    return (
        "บริการสารสนเทศสำหรับนักเรียน-นักศึกษาในเว็บวิทยาลัย:\n"
        + _links(s["timetable_student"])
        + f"\n• รายชื่อนักเรียน-นักศึกษา: {s['student_list']}"
        + f"\n• ข้อมูลครูที่ปรึกษา (PDF): {s['advisors_pdf']}"
        + f"\n• แบบฟอร์มนักศึกษา: {s['student_forms_page']}"
        + f"\n• ตรวจสอบผลการเรียน (RMS): {s['grades_rms']}"
        + f"\n• ศธ.02 Online: {s['std02']}"
        + f"\n• ข้อมูลผู้กู้ยืม กยศ.: {s['loan_ktb']}"
        + f"\n• e-Library: {s['elibrary']}"
    )


# ------------------------------------------------------------ ตัวจับคำถาม
_DIVISION_ALIASES = {
    "ฝ่ายวิชาการ": ("ฝ่ายวิชาการ",),
    "ฝ่ายกิจการนักเรียน นักศึกษา": ("ฝ่ายกิจการ", "กิจการนักเรียน", "กิจการนักศึกษา"),
    "ฝ่ายบริหารทรัพยากร": ("ฝ่ายบริหารทรัพยากร", "บริหารทรัพยากร"),
    "ฝ่ายยุทธศาสตร์และแผนงาน": ("ยุทธศาสตร์", "ฝ่ายแผนงาน"),
}


def _compact(text):
    return re.sub(r"[\s\-_.]", "", text.lower())


def find_department(question):
    q = _compact(question)
    best = None
    for name, sid, keys in DEPARTMENTS:
        for key in (name.replace("แผนกวิชา", ""), *keys):
            k = _compact(key)
            if len(k) >= 3 and k in q and (best is None or len(k) > best[0]):
                best = (len(k), name, sid)
    return (best[1], best[2]) if best else None


_WORK_ALIASES = {  # คำเรียกสั้น ๆ -> id งาน (ต้องมีคำว่า "งาน" นำหน้า ยกเว้นแนะแนว)
    "งานแนะแนว": 63, "แนะแนว": 63, "งานปกครอง": 61, "ฝ่ายปกครอง": 61, "งานกิจกรรม": 18, "งานสวัสดิการ": 22,
    "งานบุคลากร": 6, "งานบุคคล": 6, "งานบัญชี": 8, "งานวิจัย": 28, "งานประกันคุณภาพ": 29,
    "งานแผนงาน": 25, "งานดิจิทัล": 26, "งานทวิภาคี": 24, "งานวิทยบริการ": 17,
}
FEE_PATTERN = re.compile(r"(ค่าเทอม|ค่าเล่าเรียน|ค่าธรรมเนียม|ค่าใช้จ่าย|ค่าลงทะเบียน|ค่าบำรุง).*(เท่าไหร่|เท่าไร|กี่บาท|อัตรา|ราคา)|(เท่าไหร่|เท่าไร|กี่บาท).*(ค่าเทอม|ค่าเล่าเรียน|ค่าธรรมเนียม)", re.IGNORECASE)

# คำถามเรื่องค่าเรียนถือว่าถามเรื่องอัตรา/การจ่าย เว้นแต่มีคำที่บอกว่าจะเปิดดูรายการของตัวเองหรือเป็นเรื่องอื่น
_FEE_WORD = re.compile(r"ค่าเทอม|ค่าเล่าเรียน|ค่าเรียน(?!รู้)|ค่าธรรมเนียม|ค่าหน่วยกิต")
_NOT_A_RATE_QUESTION = re.compile(
    r"ดู|เช็[กค]|ตรวจ|ค้าง|ยอด|ของ(?:ฉัน|ผม|หนู|เรา)|ข้อมูล|ใบเสร็จ|เมนู|หน้า|กด|เลือก|ระบบ|บริการนักเรียน|ศธ|std|"
    r"เข้า(?!เรียน|ศึกษา)|เปิด(?!เทอม|รับ)|อยู่(?:ตรง|ที่)?ไหน|ทางไป|ทางลัด|เส้นทาง|"
    r"คำร้อง|คำขอ|ใบรับรอง|พักการ|ถอน|เปลี่ยน|แก้|ผลการเรียน|ตาราง|กยศ|กู้|จอด|สมัคร|หอพัก|คำแนะนำ", re.IGNORECASE)
_PAYMENT = re.compile(r"จ่าย|ชำระ|ผ่อน")


def is_general_fee_question(question):
    return bool(_FEE_WORD.search(question)) and not _NOT_A_RATE_QUESTION.search(question)


def fees_text():
    return (
        "เว็บวิทยาลัยที่ตรวจไม่ได้ระบุอัตราค่าเทอม/ค่าธรรมเนียม จึงยังบอกตัวเลขไม่ได้ครับ "
        "(เมนู “ข้อมูลการเงิน” ใน ศธ.02 Online แสดงข้อมูลของนักเรียนคนนั้นเอง ไม่ใช่ตารางอัตรา) "
        f"สอบถามงานการเงินโดยโทร {CONTACT['phone']} หรือดูประกาศรับสมัคร/ข่าวประชาสัมพันธ์: {OTHER_LINKS['news_all']}"
    )


def find_work_unit(question):
    q = _compact(question)
    best = None
    for alias, sid in _WORK_ALIASES.items():
        if _compact(alias) in q:
            for div, works in DIVISIONS:
                for name, wid in works:
                    if wid == sid and (best is None or len(alias) > best[0]):
                        best = (len(alias), div, name, wid)
    for div, works in DIVISIONS:
        for name, sid in works:
            core = _compact(name.replace("งาน", "", 1))
            if len(core) >= 4 and core in q and (best is None or len(core) > best[0]):
                best = (len(core), div, name, sid)
    if best:
        _, div, name, sid = best
        return (
            f"{name} ({div})\n• หน้าของงานบนเว็บวิทยาลัย: {hr_url(sid, div)}\n"
            "ข้อมูลที่ตรวจยืนยันได้คือชื่องานและลิงก์หน้าเว็บ ไม่มีเบอร์ตรงของงาน "
            f"โทรเบอร์กลาง {CONTACT['phone']} แล้วขอต่องานนี้ครับ"
        )
    return None


R = re.IGNORECASE
HOURS_PATTERN = re.compile(r"(?:เปิด|ปิด)(?:ทำการ)?\s*(?:กี่โมง|ตอนไหน|เวลา)|เวลา(?:เปิด|ปิด|ทำการ)|กี่โมง(?:เปิด|ปิด)")


def _parking_answer(q):
    text = parking_text()
    if re.search(r"กี่ช่อง|กี่คัน|กี่โมง|ค่าจอด|เสียเงิน|ฟรี|ค้างคืน|มอ(?:เตอร์)?ไซ|จักรยาน", q):
        text += "\nข้อมูลที่แจ้งไม่ได้ระบุเรื่องจำนวนช่อง เวลา ค่าจอด หรือประเภทรถครับ"
    elif re.search(r"ทางไป|ไปยังไง|ไปทางไหน|เข้าทางไหน", q):
        text += "\nยังไม่มีข้อมูลเส้นทางหรือจุดเข้าครับ ตอนนี้คุณอยู่ตรงไหน จะได้บอกว่าควรถามใคร"
    return text


_ROUTES = [
    # (ชื่อ, regex, ฟังก์ชันตอบ)
    ("contact", re.compile(r"เบอร์|โทร(?!ษ|ศัพท์)|โทรศัพท์(?:ของ)?วิทยาลัย|อีเมล|email|e-mail|ที่อยู่|ที่ตั้ง|แผนที่|google\s*map|เฟซบุ๊ก|เฟซบุค|(?<!สมัคร)(?<!สมัคร )(?:เฟซบุ๊ก|เฟซบุค|facebook|\bfb\b)|ติดต่อวิทยาลัย|ติดต่อสารบรรณ|สารบรรณ|เมล(?!็|อน)|(?:ลิงก์|ขอ)\s*เว็บ(?:ไซต์)?(?:ของ)?วิทยาลัย|เว็บ(?:ไซต์)?(?:ของ)?วิทยาลัย\s*(?:คือ|อะไร|ครับ|ค่ะ|คะ|$)|เพจ|(?:มี|ขอ|แอด)\s*(?:ไลน์|line)|วิทยาลัย(?:นี้)?(?:ตั้ง)?อยู่(?:ตรง|ที่)?\s*ไหน|ไปเทคนิคน่าน|วิทยาลัยอยู่ที่|อยู่ตรงไหน.*วิทยาลัย|(?:เดินทาง|ทางไป|ไป).{0,6}วิทยาลัย", R), contact_text),
    ("director", re.compile(r"ผู้อำนวยการ|ผอ(?!ม)|ผู้บริหาร", R), director_text),
    ("complaint", re.compile(r"ร้องเรียน|ร้องทุกข์|ข้อเสนอแนะ|\bita\b|ข้อมูลสาธารณะ|ถาม-?ตอบ(?:กับ)?วิทยาลัย", R), complaint_text),
    ("quality", re.compile(r"\bsar\b|ประเมินตนเอง|ประกันคุณภาพ", R), quality_text),
    ("it_policy", re.compile(r"นโยบาย\s*it|นโยบายไอที|firewall|ไฟร์วอลล์|backup policy|wireless policy|นโยบายความปลอดภัย", R), it_policy_text),
    ("forms", re.compile(r"แบบฟอร์ม|ฟอร์ม|ใบลา(?!ภ)|ใบรับรองความประพฤติ|ใบมอบตัว|มอบตัว|ลาพัก|ดาวน์โหลดเอกสาร", R), forms_text),
    ("timetable", re.compile(r"ตารางเรียน|ตารางสอน", R), timetable_text),
    ("loan", re.compile(r"กยศ|กู้ยืม|เงินกู้|student\s*loan", R), loan_text),
    ("library", re.compile(r"ห้องสมุด|(?:ยืม|คืน)(?:คืน)?หนังสือ|vlcloud|v\.?l\.? ?cloud|e-?library", R), library_text),
    ("admission", re.compile(r"สมัครเรียน|จะสมัคร(?!งาน|สมาชิก)|สมัครออนไลน์|อายุ.{0,10}สมัคร(?!งาน)|(?:กศน|ม\.?\s*[36]|ปวช).{0,10}สมัครได้|สมัครต้อง|อยากเรียน.*สมัคร|รับสมัคร|เรียนต่อ|เข้าศึกษาต่อ|นักศึกษาใหม่|นักเรียนใหม่|ม\.?3.*ปวช|โควตา|อยาก(?:จะ)?(?:เข้า|มา)เรียนที่(?:นี่|วิทยาลัย)|จบ\s*ม\.?\s*[36].{0,15}(?:สมัคร|เรียน)|admission", R), admission_text),
    ("curriculum", re.compile(r"หลักสูตร", R), curriculum_text),
    ("news", re.compile(r"ข่าว|(?<!ใบ)ประกาศ|จัดซื้อ|จัดจ้าง|รับสมัครงาน|ประกวดราคา", R), news_text),
    ("divisions", re.compile(r"(?:มี|กี่|ทั้งหมด|รายการ).*ฝ่าย|กี่งาน|(?:มีงาน|งาน)(?:อะไร|ไหน)บ้าง|หน่วยงานภายใน|โครงสร้าง|แผนภูมิ", R), divisions_text),
    ("departments", re.compile(r"(?:มี|กี่|ทั้งหมด|รายการ|เปิดสอน).*(?:แผนก|สาขา)|แผนกวิชา.*(?:อะไร|ไหนบ้าง)", R), departments_text),
    ("about", re.compile(r"ประวัติ|สีประจำ|ก่อตั้ง|วิสัยทัศน์|พันธกิจ|คำขวัญ|ปรัชญา|ตราสัญลักษณ์|เพลงประจำ|การแต่งกาย|ชุดนักเรียน|อาคารเรียน", R), about_text),
    ("student_services", re.compile(r"บริการ(?:สำหรับ)?นักเรียน|บริการสารสนเทศ|เมนูนักเรียน", R), student_services_text),
]


POINTER_ROUTES = {"admission", "news", "about", "curriculum"}  # ลิงก์ชี้ทาง: ให้ผลค้นเว็บ (RAG) ตอบก่อนถ้ามีหลักฐาน


def _note(today=None):
    if is_stale(today):
        return STATUS_NOTE + f"\n⚠ ข้อมูลชุดนี้ไม่ได้ตรวจซ้ำเกิน {STALE_AFTER_DAYS} วันแล้ว โปรดยืนยันกับวิทยาลัยก่อนใช้"
    return STATUS_NOTE


def school_fact_answer(question, include_pointers=True):
    """คืน (ข้อความ, ชนิด) หรือ (None, None) ถ้าไม่มีข้อเท็จจริงตรงที่ตรวจไว้ — ไม่เดาและไม่เรียก LLM"""
    q = question.strip()
    if not q:
        return None, None
    if FEE_PATTERN.search(q) or (is_general_fee_question(q) and not _PAYMENT.search(q)):
        return fees_text() + "\n\n" + _note(), "facts-fees"
    for name, pattern, fn in _ROUTES[:1]:  # ติดต่อ/เบอร์ ต้องมาก่อน
        if pattern.search(q) and not re.search(r"ลืม|รหัสผ่าน", q):
            return contact_answer(q) + "\n\n" + _note(), "facts-" + name
    if re.search(r"จอดรถ(?!ไฟ)|ที่จอด|ลานจอด|จอดมอ(?:เตอร์)?ไซ|parking", q, R):
        return _parking_answer(q), "facts-parking"
    if HOURS_PATTERN.search(q) and not re.search(r"เทอม|ภาคเรียน|สมัคร|ลงทะเบียน|สอบ|ระบบ", q):
        return hours_text(q), "facts-hours"
    unit = find_work_unit(q)
    if unit:
        if re.search(r"อยู่(?:ตึก|อาคาร|ชั้น|ตรง|ที่)?ไหน|ตรงไหน", q):
            unit = "ยังไม่มีข้อมูลตำแหน่งห้องของงานนี้ครับ\n" + unit
        return unit + "\n\n" + _note(), "facts-work-unit"
    for name, pattern, fn in _ROUTES:
        if name == "it_policy" and pattern.search(q):  # "นโยบายไอที" ไม่ใช่แผนกไอที
            return fn() + "\n\n" + _note(), "facts-" + name
    dept = find_department(q)
    if dept and not re.search(r"กี่\s*(?:แผนก|สาขา)|สมัคร|ค่าเทอม|ค่าเล่าเรียน|รับกี่|เปิดรับ|ชมรม|ชุมนุม|ทุน|กิจกรรม|ข่าว|ฝึกงาน", q):
        return department_text(*dept) + "\n\n" + _note(), "facts-department"
    asked = re.search(r"มี(?:แผนก|สาขา)(?:วิชา)?\s*([ก-๙a-zA-Z ]{2,30}?)\s*(?:ไหม|มั้ย|หรือเปล่า|รึเปล่า|หรือไม่)", q)
    if asked and not re.search(r"อะไร|ไหน|กี่|บ้าง|ช่าง|คอม|ที่|เปิด", asked[1]):
        return (f"ในรายชื่อแผนกจากเว็บที่ตรวจ ไม่พบแผนกที่ตรงกับ “{asked[1].strip()}” ครับ\n\n"
                + departments_text() + "\n\n" + _note()), "facts-departments"
    for name, pattern, fn in _ROUTES[1:]:
        if name in POINTER_ROUTES and not include_pointers:
            continue
        if pattern.search(q):
            return fn() + "\n\n" + _note(), "facts-" + name
    return None, None


def programs_markdown():
    lines = [PLAN_NOTE]
    for name, sid, _ in DEPARTMENTS:
        p = PROGRAMS.get(sid)
        if p:
            items = [f"{k} {p[k]}" for k in ("ปวช.", "ปวส.", "ทล.บ.") if k in p]
            if "building" in p:
                items.append("สถานที่: " + p["building"])
            lines.append(f"• {name}: " + "; ".join(items))
    return "\n".join(lines)


def render_directory_markdown():
    """เนื้อหาไฟล์ knowledge/school_site_directory.md (สร้างจากข้อมูลในไฟล์นี้)"""
    parts = [
        "# ไดเรกทอรีเว็บไซต์วิทยาลัยเทคนิคน่าน",
        f"แหล่งที่มา: {BASE}main_index.php",
        f"สถานะ: คัดจากเว็บเมื่อ {CHECKED_ON} ยังไม่ผ่านการยืนยันจากเจ้าหน้าที่ (สร้างอัตโนมัติจาก school_facts.py)",
        f"ผู้รับผิดชอบข้อมูล: {OWNER}",
        "",
        "## ช่องทางติดต่อและที่ตั้ง", contact_text(), "",
        "## ผู้อำนวยการ", director_text(), "",
        "## ฝ่ายและงานภายใน", divisions_text(), "",
        "## แผนกวิชา", departments_text(), "",
        "## แบบฟอร์ม", forms_text(), "",
        "## ตารางเรียนและตารางสอน", timetable_text(), "",
        "## ดูผลการเรียน", grades_text(), "",
        "## บริการนักเรียน-นักศึกษาบนเว็บ", student_services_text(), "",
        "## กยศ.", loan_text(), "",
        "## ห้องสมุด", library_text(), "",
        "## สมัครเรียน", admission_text(), "",
        "## ที่จอดรถ", parking_text(), "",
        "## หมายเลขอาคารบนแผนผัง", buildings_text(), "",
        "## หลักสูตรรายแผนกและอาคาร", programs_markdown(), "",
        "## หลักสูตร", curriculum_text(), "",
        "## ร้องเรียน ถาม-ตอบ ITA", complaint_text(), "",
        "## SAR และการประกันคุณภาพ", quality_text(), "",
        "## นโยบาย IT", it_policy_text(), "",
        "## ข่าว ประกาศ จัดซื้อจัดจ้าง", news_text(), "",
        "## ข้อมูลทั่วไปของวิทยาลัย", about_text(), "",
    ]
    return "\n".join(parts) + "\n"

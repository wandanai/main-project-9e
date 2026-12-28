# AGENT4 REPORT → Agent 1

จาก Agent 4 (v0) · 2026-12-26 · ฐาน `main` ที่ `131b7e7` (v3 ปิดรอบ 1)
branch: `v0/agent4-gap-register`

## Quality gate (รันในเครื่อง sandbox, venv `.venv`)

| คำสั่ง | ผล |
|--|--|
| `python -m unittest discover -s tests` | 214 ผ่าน |
| `python eval.py` | 42/42 (100%) |
| `python build_knowledge.py --check` | ตรงกัน |
| `python eval.py --retrieval` | hit@1 50.0% · hit@5 76.9% · MRR 0.606 · ตัวกรองตัดแหล่งที่ถูก 1 ข้อ · แหล่งที่ถูกผ่านถึงโมเดล 19/26 · ควรยืนยันไม่ได้แต่มีหลักฐานผ่าน 5/12 |

## ทำอะไรในรอบนี้ (เนื้อหา/ข้อมูลเท่านั้น ไม่แตะโค้ด)

1. เพิ่ม `docs/GAP_REGISTER.md` — ทะเบียนช่องว่างข้อมูลต่อหมวด (19 หมวด) พร้อมแผนกที่ต้องขอและแบบฟอร์มขอข้อมูล
2. ตรวจความสด/ที่มาของข้อมูล: `CHECKED_ON` 2026-12-18 → ครบกำหนดทบทวน 2027-03-18 (`STALE_AFTER_DAYS = 90`) · `OWNER` ยังว่าง
3. Spot check เว็บวิทยาลัย 2026-12-26: หน้าแรกตรงกับ `school_facts.py` (ที่อยู่/โทร/โทรสาร/อีเมลสารบรรณ) — ยังไม่ได้ทวนข้อเท็จจริงอื่น
4. ตรวจเจตนาคำถามจริงแบบออฟไลน์ (ไม่ใช้โมเดล) พบ ticket ด้านล่าง
5. ต่อท้าย `.multiagent/WORKLOG.md`

## Ticket ให้ Agent 1 จัดคิว (โค้ดเป็นของ Agent 2)

| รหัส | ระดับ | ทำซ้ำได้ | ไฟล์ที่สงสัย |
|--|--|--|--|
| A4-T1 | กลาง | `ฝึกงานที่ไหนได้บ้าง` → `assist.py` จับ "ฝึกงาน" เดี่ยว ๆ เป็นเจตนาใช้ระบบ จึงตอบขั้นตอนล็อกอิน ศธ.02 (`std02-navigation`) แทนที่จะบอกว่ายังไม่มีข้อมูลสถานประกอบการ | `assist.py` |
| A4-T2 | สูง | คำถามต่อเนื่องยังไม่พบแหล่งที่ถูกใน top_k: `แล้ว กยศ ล่ะ`, `แล้วห้องสมุดออนไลน์ล่ะ`, `แล้วสมัครเรียนได้กี่วิธี`, `แล้วที่จอดรถล่ะ` (ดู `docs/RETRIEVAL_BASELINE.md`) | `ask.py`, `relevance.py` |
| A4-T3 | กลาง | `school_site_directory.md` ราว 40 ท่อนใช้ URL เดียว แต่จำกัด 2 ท่อนต่อ URL → เข้า top_k ได้แค่ 2 ท่อน | `rag_common.py`, `relevance.py` |
| A4-T4 | ต่ำ | ควรยืนยันไม่ได้แต่มีหลักฐานผ่านตัวกรอง 5/12 ข้อ (`eval.py --retrieval`) | `relevance.py` |

## งานเนื้อหาที่ Agent 4 เสนอสำหรับรอบ 2 (เรียงลำดับ)

1. G1: เจ้าของส่งแบบฟอร์มขอข้อมูลใน `GAP_REGISTER.md` ให้แผนกที่มีช่องว่าง "ไม่มี" ก่อน (หมวด 9, 12, 14, 19) → เมื่อได้ข้อมูล เขียน `knowledge/` + `school_facts.py` พร้อมที่มา/วันที่
2. G2: ขอ `config.json` (อีเมลติดต่อ) แล้วรัน `crawl.py` ทวนข้อเท็จจริงทั้งชุดกับเว็บ ก่อนเปลี่ยน `CHECKED_ON`
3. G3: เพิ่มข้อคำถามจริง (จาก transcript/บันทึกคำถามที่ไม่ใช่ข้อมูลส่วนตัว) เข้า `tests/eval_questions.json` / `tests/retrieval_questions.json`
4. G4: วัด RAG จริงกับ Ollama ในเครื่องเจ้าของ (`index.py`, `eval.py --retrieval`, `eval.py --rag`) แล้วบันทึกเป็น baseline — ต้องมี Ollama จึงทำใน sandbox ไม่ได้

## ยังไม่ได้ยืนยัน

- RAG กับ Ollama จริง, crawl เว็บจริง, Windows cp874
- ข้อมูลที่คนแจ้ง (ไม่มี URL) ยังไม่ผ่านเจ้าหน้าที่
- `knowledge/std02_student_navigation.md` ไม่มีวันที่ตรวจ — รอเจ้าของ/เจ้าหน้าที่

---

# รอบ 3 (2026-12-27) — ฐาน `main` ที่ `2505032` (v4 ปิดรอบ 2)

## สถานะ ticket รอบก่อน

A4-T1..T4 ถูก Agent 1 แปลงเป็น T5–T8 และปิดใน v4 แล้ว (`docs/RETRIEVAL_BASELINE.md`: ชุด 51 ข้อ hit@5 91.2% · MRR 0.708 · ข้อรั่ว 5/17) — ตรวจซ้ำแล้ว: `ฝึกงานที่ไหนได้บ้าง` ตอบว่ายังยืนยันไม่ได้, `ยื่นคำร้องฝึกงานยังไง` ยังได้เมนู ศธ.02, `ตารางเรียน` ผ่านทางคำตอบตรงพร้อมลิงก์

## Quality gate (รันใน sandbox 2026-12-27 บน v4)

| คำสั่ง | ผล |
|--|--|
| `python -m unittest discover -s tests` | 226 ผ่าน |
| `python eval.py` | 44/44 (100%) |
| `python build_knowledge.py --check` | ตรงกัน |
| `python eval.py --retrieval` | 51 ข้อ · hit@1 55.9% · hit@5 91.2% · MRR 0.708 · แหล่งที่ถูกถึงโมเดล 30/34 · ข้อรั่ว 5/17 |

## ตรวจความสดของข้อมูลรอบนี้ (2026-12-27)

- `CHECKED_ON` 2026-12-18 (9 วัน) · ครบกำหนดทบทวน 2027-03-18 · `OWNER` ยังว่าง
- Spot check: `IS_director.php` → นายพูลศักดิ์ ศรีวรมย์ ตรงกับ `DIRECTOR` · ลิงก์ `ST_table.php?type_stu=1`, `rms.technicnan.ac.th/?p=login`, `nan.vlcloud.net`, `HR_detail.php?id_subdep=50` = 200 · `file/IT/` = 403 กับ curl (ต้องเช็กในเบราว์เซอร์)
- **พบข้อขัดแย้ง (A4-T5)**: `CONTACT["facebook"]` = `facebook.com/NANNTC01` ไม่พบในหน้าเว็บที่ตรวจ (หน้าแรก, IS_director, หน้าแผนก, ข่าว) — เว็บเผยแพร่ `facebook.com/NanTechnicalCollege` (หน้าแรก) และ `facebook.com/วิทยาลัยเทคนิคน่าน-484862971526750` (ท้ายหน้า IS_director) ยังไม่แก้เพราะต้องให้วิทยาลัยยืนยัน และการแก้กระทบ `school_facts.py` + `knowledge/school_site_directory.md` + `tests/eval_questions.json` + คำถามเรื่อง `CHECKED_ON`

## ข้อเสนอรอบ 3 (เนื้อหา)

1. G5: ยืนยัน Facebook หลักกับวิทยาลัย/เจ้าของ → ถ้าตรงกับหน้า `วิทยาลัยเทคนิคน่าน-484862971526750` ให้แก้ `school_facts.py` แล้วรัน `build_knowledge.py`, แก้ `tests/eval_questions.json` และระบุวันที่ตรวจ
2. G6: ตรวจ `file/IT/` ในเบราว์เซอร์ว่าลิงก์นโยบาย IT ยังใช้ได้
3. G7: ข้อรั่ว 5/17 ส่วนใหญ่เป็นช่องว่างข้อมูล (เมนูภายใน RMS, คู่มือเมนู RMS, ช่วงวันรับสมัคร, วันสอบเข้า, เวลาเปิดห้องสมุด) → ใส่ในฟอร์มขอข้อมูลของ `docs/GAP_REGISTER.md` หมวด 2/4/15
4. G8: ยังต้องวัดกับ Ollama จริงบนเครื่องเจ้าของ

---

# รอบ 4 (2026-12-27) — ฐาน `main` ที่ `eeb302b` (v5 ปิดรอบ 3)

## Quality gate (sandbox, 2026-12-27 บน v5)

| คำสั่ง | ผล |
|--|--|
| `python -m unittest discover -s tests` | 235 ผ่าน |
| `python eval.py` | 44/44 (100%) |
| `python build_knowledge.py --check` | ตรงกัน |
| `python eval.py --retrieval` | 51 ข้อ · hit@1 55.9% · hit@5 91.2% · MRR 0.708 · แหล่งที่ถูกถึงโมเดล 30/34 · ข้อรั่ว 5/17 (ไม่เปลี่ยนจาก v4) |

## ทดลอง crawl เว็บจริงแบบจำกัด (sandbox, 2026-12-27)

- ใช้ config ชั่วคราวใน `/tmp` (ไม่ commit): `config.example.json` + `config.sources.json`, `max_pages` 45, `delay_seconds` 0.5, `max_pdfs` 0, `user_agent` ติดต่อผ่านอีเมลเว็บมาสเตอร์ที่เว็บเผยแพร่
- `python crawl.py run --config /tmp/a4/crawl.json` → เก็บ 45 หน้า ข้าม 574 ไฟล์ที่จดไว้ 169 คำขอ 47/80 (4 โดเมน)
- `python crawl.py clean --config /tmp/a4/crawl.json` → 47 ไฟล์, อักขระอ่านไม่ได้ 0 หน้า, ปกปิดข้อมูลส่วนตัว 0 รายการ (ค่าใน `data/` เป็นของ gitignored)
- เทียบกับ `school_facts.py`: ฝ่าย 4 · งาน 25 รายการ · แผนกวิชา 18 แผนก ตรงกันทุกชื่อ; ที่อยู่/โทร/โทรสาร/อีเมล/เว็บมาสเตอร์ ตรง
- footer หน้าเว็บ (ทั้ง crawl และ curl หน้า IS_director): `facebook.com/วิทยาลัยเทคนิคน่าน-484862971526750` + เพจศูนย์ข้อมูลและสารสนเทศ → **ยืนยัน A4-T5** (ไม่มี `NANNTC01` ที่ใดใน 47 หน้า)

## สถานะ ticket

- A4-T1..T4: ปิดใน v4 (T5–T8)
- A4-T5: ยังรอเจ้าของยืนยัน Facebook (อยู่ใน `STATE.md` ข้อ 7 แล้ว) — หลักฐานแน่นขึ้นจาก crawl

## ข้อเสนอรอบ 4 (เนื้อหา)

1. G5 (ต่อ): เจ้าของยืนยัน Facebook → แก้ `school_facts.py` + `build_knowledge.py` + `tests/eval_questions.json` (ข้อ "มี facebook ไหม") + ตัดสินเรื่อง `CHECKED_ON`
2. G6: เปิด `file/IT/` ในเบราว์เซอร์ (curl ได้ 403)
3. G7: ข้อรั่ว 5/17 ส่วนใหญ่เป็นช่องว่างข้อมูล — ใช้แบบฟอร์มใน `docs/GAP_REGISTER.md` หมวด 2/4/7/15 ส่งงานวัดผล/ทะเบียน/ศูนย์ดิจิทัล/วิทยบริการ
4. G8: เจ้าของรัน `py index.py` แล้ว `py report.py` (v5 T9) ส่ง `data/eval_report.md`; ถ้าต้องการ crawl เต็มให้คัดลอก config และรัน `py crawl.py run`, `py crawl.py clean`

---

# รอบตรวจหลัง v7 (2026-12-28, ฐาน `main` `1101e41`)

## Quality gate (sandbox, venv `.venv`)

| คำสั่ง | ผล |
|--|--|
| `python -m unittest discover -s tests` | 246 ผ่าน |
| `python eval.py` | 44/44 (100%) |
| `python build_knowledge.py --check` | ตรงกัน |
| `python eval.py --retrieval` | 51 ข้อ · hit@1 55.9% · hit@5 91.2% · MRR 0.708 · แหล่งที่ถูกถึงโมเดล 30/34 · ข้อรั่ว 5/17 (ไม่เปลี่ยน) |

## สิ่งที่เปลี่ยนใน main หลัง v5 (ตรวจจาก diff)

- v6 (รอบ 4, `9ec8baf`): คำถามกี่คน/กี่วันต้องมีตัวเลขหน่วยนั้นในหลักฐาน (เฉพาะเมื่อคำถามถามตัวเลข); `eval.py --rag` ให้ข้อความปฏิเสธมาตรฐานผ่านข้อ "ควรยืนยันไม่ได้" (ยังตรวจแหล่งอ้างอิง; คำตอบว่างนับว่าล้ม); `tests/test_cycle4.py` (+11 tests → 246)
- v7 (`1101e41`, ปิด A4-T5): เจ้าของยืนยัน 2026-12-27 ใช้ `facebook.com/NANNTC01` และ `facebook.com/NanTechnicalCollege` → `school_facts.CONTACT["facebook"]` เก็บทั้งสองลิงก์ + หมายเหตุผู้แจ้ง, `knowledge/school_site_directory.md` สร้างใหม่, `tests/eval_questions.json` ข้อ "มี facebook ไหม" ต้องมีทั้งสองลิงก์ (eval ยัง 44/44)
- `docs/GAP_REGISTER.md` อัปเดตเป็น v7: ปิด A4-T5, เพิ่มข้อสังเกตเพจ footer (`วิทยาลัยเทคนิคน่าน-484862971526750`) ที่ไม่ใช่สองเพจที่เจ้าของยืนยัน, เพิ่มคำถามว่าจะเลื่อน `CHECKED_ON` หรือไม่

## สถานะ ticket

- A4-T1..T4: ปิดใน v4 (T5–T8)
- A4-T5: **ปิดใน v7** ตามการยืนยันของเจ้าของ

## ข้อเสนอรอบ 5 (เนื้อหา)

1. G6: เปิด `file/IT/` ในเบราว์เซอร์ (curl ได้ 403 — ยังไม่ได้ตรวจ)
2. G7: ข้อรั่ว 5/17 (Agent 1 เห็นว่าไม่ควรจูนก่อนมีผลจากโมเดลจริง) — แบบฟอร์มขอข้อมูลใน `docs/GAP_REGISTER.md` หมวด 2/4/7/15
3. G8: เจ้าของรัน `py index.py` แล้ว `py report.py` ส่ง `data/eval_report.md`; crawl เต็มชุดด้วย `config.json` ของเจ้าของ
4. G9 (ใหม่): เพจ `facebook.com/วิทยาลัยเทคนิคน่าน-484862971526750` ที่ footer เว็บยังเผยแพร่ — ถามวิทยาลัยว่าเป็นเพจหน่วยงานหรือเลิกใช้
5. G10 (ใหม่): `CHECKED_ON` ยังเป็น 2026-12-18 — ตัดสินว่าจะเลื่อนเป็น 2026-12-27/28 เพราะ spot check + crawl จำกัด ตรงกันแล้วหรือไม่

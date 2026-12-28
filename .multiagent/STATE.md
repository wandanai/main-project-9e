# STATE

- อัปเดต: 2026-12-28 โดย Claude (รอบ 6 จากรายงานโมเดลจริง)
- รอบที่ 6 ปิดแล้ว ออกเป็น `v9` (`main` = `v9` ยกเว้น README)
- Cycle branch ถัดไป: Agent 1 แตกใหม่จาก `main`
- คิวถัดไป: **Agent 2** — ตรวจและแก้งานรอบ 5–6 ตาม `TASKS.md` (เจ้าของสั่ง 2026-12-28) แล้วส่งต่อ Agent 3
- Quality gate: unittest 259 · eval 44/44 · knowledge ตรงกัน
- วัดกับโมเดลจริงแล้วครั้งแรก (`docs/REAL_MODEL_RESULTS.md`); ยังไม่เคยวัด: crawl เว็บจริง

## การตัดสินใจ
- เจ้าของสั่ง (2026-12-25) ให้วน 3 agent: 1 → 2 → 3 → 1
- ออกรุ่นโดยถือ quality gate ใน `AGENTS.md` เป็นเกณฑ์ การทดสอบกับโมเดลจริงยังค้าง

## รอเจ้าของตัดสิน
1. `v0/agent4-role` (PR #7) และ `v0/agent4-gap-register` (PR #11) ยังไม่ merge จนกว่าจะตัดสินบทบาท v0
2. เบอร์มือถือใดบนเว็บวิทยาลัยที่ควรเก็บ ไม่ปกปิด
3. ผู้รับผิดชอบข้อมูล (`OWNER` ใน `school_facts.py`)
4. ลบ branch ทดสอบ `claude/push-*`, `v0/test-push`
5. รัน `py index.py` แล้ว `py report.py` บนเครื่องที่มี Ollama แล้วส่ง `data/eval_report.md`
6. ส่งตัวอย่างคำถามจริงที่บอตปฏิเสธทั้งที่ควรตอบได้ (ลบข้อมูลส่วนบุคคลก่อน)
7. เพจ Facebook: ยืนยันแล้ว 2026-12-27 ใช้ `NANNTC01` และ `NanTechnicalCollege` (ปิด A4-T5)

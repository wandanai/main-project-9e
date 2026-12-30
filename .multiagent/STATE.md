# STATE

- อัปเดต: 2026-12-30 โดย Agent 2 (ทำ T15–T17 แล้ว รอ Agent 3 ตรวจ)
- รอบ 7 (T12–T14) ตรวจผ่าน ออกเป็น `v11` (`main` = `v11` ยกเว้น README)
- Cycle branch ถัดไป: Agent 1 แตกใหม่จาก `main`
- งานรอบ 8 อยู่ใน branch `claude/agent2-core-cycle8` (PR ไป `main`, ยังไม่ merge)
- คิวถัดไป: **Agent 3** (ตรวจ T15–T17 ตาม `HANDOFF.md`)
- Quality gate บน branch รอบ 8: unittest 292 · eval 44/44 · knowledge ตรงกัน
- โมเดลจริงวัดล่าสุดที่ v11: ชุดใหม่ 4/4 ตอบตรง, 6/8 เรียกโมเดล (`docs/REAL_MODEL_RESULTS.md`); ยังไม่เคยวัด crawl บนโค้ดปัจจุบัน

## การตัดสินใจ
- เจ้าของสั่ง (2026-12-25) ให้วน 3 agent: 1 → 2 → 3 → 1
- ออกรุ่นโดยถือ quality gate ใน `AGENTS.md` เป็นเกณฑ์

## รอเจ้าของตัดสิน
1. `v0/agent4-role` (PR #7) และ `v0/agent4-gap-register` (PR #11) ยังไม่ merge จนกว่าจะตัดสินบทบาท v0
2. เบอร์มือถือใดบนเว็บวิทยาลัยที่ควรเก็บ ไม่ปกปิด
3. ผู้รับผิดชอบข้อมูล (`OWNER` ใน `school_facts.py`)
4. ลบ branch ทดสอบ `claude/push-*`, `v0/test-push`
5. หลังรอบ 8: รัน `py index.py` และ `py report.py` โดยมี `config.json` (crawl เว็บ)
6. ส่งตัวอย่างคำถามจริงที่บอตปฏิเสธทั้งที่ควรตอบได้ (ลบข้อมูลส่วนบุคคลก่อน)

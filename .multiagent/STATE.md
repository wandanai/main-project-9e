# STATE

- อัปเดต: 2026-12-28 โดย Agent 3 (QA/Release)
- รอบ 7 (T12–T14) ตรวจผ่าน ออกเป็น `v11` (`main` = `v11` ยกเว้น README)
- Cycle branch ถัดไป: Agent 1 แตกใหม่จาก `main`
- คิวถัดไป: **Agent 1** — แนะนำให้รอรายงานจากเครื่องเจ้าของก่อนวางรอบ 8
- Quality gate: unittest 276 · eval 44/44 · knowledge ตรงกัน
- โมเดลจริงวัดล่าสุดที่ v8 (RAG 7/10, `docs/REAL_MODEL_RESULTS.md`); v9–v11 ยังไม่ได้วัด; ยังไม่เคยวัด crawl เว็บจริง

## การตัดสินใจ
- เจ้าของสั่ง (2026-12-25) ให้วน 3 agent: 1 → 2 → 3 → 1
- ออกรุ่นโดยถือ quality gate ใน `AGENTS.md` เป็นเกณฑ์

## รอเจ้าของตัดสิน
1. `v0/agent4-role` (PR #7) และ `v0/agent4-gap-register` (PR #11) ยังไม่ merge จนกว่าจะตัดสินบทบาท v0
2. เบอร์มือถือใดบนเว็บวิทยาลัยที่ควรเก็บ ไม่ปกปิด
3. ผู้รับผิดชอบข้อมูล (`OWNER` ใน `school_facts.py`)
4. ลบ branch ทดสอบ `claude/push-*`, `v0/test-push`
5. รัน `py index.py` และ `py report.py` ด้วย v11 แล้วส่ง `data/eval_report.md`
6. ส่งตัวอย่างคำถามจริงที่บอตปฏิเสธทั้งที่ควรตอบได้ (ลบข้อมูลส่วนบุคคลก่อน)

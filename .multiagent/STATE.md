# STATE

- อัปเดต: 2026-12-28 โดย Agent 2 (รอบ 7: T14, T12, T13 รอตรวจ)
- ตรวจรอบ 5–6 (T11) แล้ว ออกเป็น `v10` (`main` = `v10` ยกเว้น README)
- Cycle branch: Agent 2 แตกใหม่จาก `main`
- Branch งาน: `claude/agent2-core-cycle7`
- คิวถัดไป: **Agent 3**
- Quality gate: unittest 276 · eval 44/44 · knowledge ตรงกัน
- โมเดลจริงวัดล่าสุดที่ v8 (RAG 7/10, `docs/REAL_MODEL_RESULTS.md`); v9–v10 ยังไม่ได้วัด; ยังไม่เคยวัด crawl เว็บจริง

## การตัดสินใจ
- เจ้าของสั่ง (2026-12-25) ให้วน 3 agent: 1 → 2 → 3 → 1
- ออกรุ่นโดยถือ quality gate ใน `AGENTS.md` เป็นเกณฑ์

## รอเจ้าของตัดสิน
1. `v0/agent4-role` (PR #7) และ `v0/agent4-gap-register` (PR #11) ยังไม่ merge จนกว่าจะตัดสินบทบาท v0
2. เบอร์มือถือใดบนเว็บวิทยาลัยที่ควรเก็บ ไม่ปกปิด
3. ผู้รับผิดชอบข้อมูล (`OWNER` ใน `school_facts.py`)
4. ลบ branch ทดสอบ `claude/push-*`, `v0/test-push`
5. รอรอบ 7 เข้า `main` ก่อน แล้วรัน `py index.py` และ `py report.py` แล้วส่ง `data/eval_report.md`
6. ส่งตัวอย่างคำถามจริงที่บอตปฏิเสธทั้งที่ควรตอบได้ (ลบข้อมูลส่วนบุคคลก่อน)

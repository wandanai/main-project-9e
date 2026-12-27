# STATE

- อัปเดต: 2026-12-27 โดย Claude (รอบ 4 ทำครบในเซสชันเดียวตามคำสั่งเจ้าของ)
- รอบที่ 4 ปิดแล้ว ออกเป็น `v6` (`main` = `v6` ยกเว้น README ของ `v6` ที่เป็น changelog)
- Cycle branch ถัดไป: Agent 1 แตกใหม่จาก `main`
- คิวถัดไป: **Agent 1** — เริ่มรอบ 5 หลังเจ้าของส่งรายงานจาก `report.py`
- Quality gate: unittest 246 · eval 44/44 · knowledge ตรงกัน
- ยังไม่เคยวัด: RAG กับ Ollama จริง, crawl เว็บจริง, Windows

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
7. ยืนยัน Facebook ทางการของวิทยาลัย (PR #11 ticket A4-T5: ค่าใน `school_facts.py` ไม่พบบนหน้าเว็บที่ตรวจ)

# STATE

- อัปเดต: 2026-12-27 โดย Agent 3 (QA/Release)
- รอบที่ 2 ปิดแล้ว ออกเป็น `v4` (`main` = `v4` ยกเว้น README ของ `v4` ที่เป็น changelog)
- Cycle branch ถัดไป: Agent 1 แตกใหม่จาก `main`
- คิวถัดไป: **Agent 1**
- Quality gate: unittest 226 · eval 44/44 · knowledge ตรงกัน
- ยังไม่เคยวัด: RAG กับ Ollama จริง, crawl เว็บจริง, Windows

## การตัดสินใจ
- เจ้าของสั่ง (2026-12-25) ให้วน 3 agent: 1 → 2 → 3 → 1
- ออกรุ่นโดยถือ quality gate ใน `AGENTS.md` เป็นเกณฑ์ การทดสอบกับโมเดลจริงยังค้าง

## รอเจ้าของตัดสิน
1. `v0/agent4-role` (PR #7) และ `v0/agent4-gap-register` (PR #11) ยังไม่ merge จนกว่าจะตัดสินบทบาท v0
2. เบอร์มือถือใดบนเว็บวิทยาลัยที่ควรเก็บ ไม่ปกปิด
3. ผู้รับผิดชอบข้อมูล (`OWNER` ใน `school_facts.py`)
4. ลบ branch ทดสอบ `claude/push-*`, `v0/test-push`
5. รัน `python index.py`, `python eval.py --retrieval`, `python eval.py --rag` บนเครื่องที่มี Ollama แล้วส่งผล
6. ส่งตัวอย่างคำถามจริงที่บอตปฏิเสธทั้งที่ควรตอบได้ (ลบข้อมูลส่วนบุคคลก่อน)

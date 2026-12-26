# STATE

- อัปเดต: 2026-12-26 โดย Agent 3 (QA/Release)
- รอบที่ 1 ปิดแล้ว ออกเป็น `v3` (`main` = `v3` ยกเว้น README ของ `v3` ที่เป็น changelog)
- Cycle branch ถัดไป: Agent 1 แตกใหม่จาก `main`
- คิวถัดไป: **Agent 1**
- Quality gate: unittest 214 · eval 42/42 · knowledge ตรงกัน
- ยังไม่เคยวัด: RAG กับ Ollama จริง, crawl เว็บจริง, Windows

## การตัดสินใจ
- เจ้าของสั่ง (2026-12-25) ให้วน 3 agent: 1 → 2 → 3 → 1
- ออก `v3` โดยถือ quality gate ใน `AGENTS.md` เป็นเกณฑ์ การทดสอบกับโมเดลจริงยังค้าง

## รอเจ้าของตัดสิน
1. `v0/agent4-role` (PR #7) เพิ่ม v0 เป็น Agent 4 ขัดกับวง 3 agent
2. เบอร์มือถือใดบนเว็บวิทยาลัยที่ควรเก็บ ไม่ปกปิด
3. ผู้รับผิดชอบข้อมูล (`OWNER` ใน `school_facts.py`)
4. ลบ branch ทดสอบ `claude/push-*`, `v0/test-push` (เซสชันลบเองไม่ได้)

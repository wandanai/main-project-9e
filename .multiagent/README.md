# ระบบ Multi-Agent

- ไฟล์ทั้งหมดอยู่ในโฟลเดอร์นี้: `STATE.md` (สถานะ/คิว) · `TASKS.md` (งานและเกณฑ์รับ) · `HANDOFF.md` (ส่งต่อ) · `WORKLOG.md` (ประวัติ เพิ่มต่อท้ายเท่านั้น)
- กติกาโปรเจกต์: `AGENTS.md` (ถ้าขัดกับไฟล์นี้ ให้ยึด `AGENTS.md`)
- ลำดับ: **Agent 1 (วางแผน) → Agent 2 (พัฒนา) → Agent 3 (QA/release) → Agent 1** ดู "คิวถัดไป" ใน `STATE.md`; ยังไม่ถึงคิวให้รายงานแล้วหยุด
- แต่ละ agent ใช้ branch ของตัวเอง แตกจาก cycle branch ที่ระบุใน `STATE.md` และรวมงานผ่าน pull request
- ห้าม merge เข้า `main` จนกว่า Agent 3 ตรวจผ่าน
- Quality gate: `python -m unittest discover -s tests` · `python eval.py` · `python build_knowledge.py --check`

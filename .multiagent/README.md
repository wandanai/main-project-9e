# ระบบ Multi-Agent (bootstrap โดย Agent 4, 2026-12-25)

- สถานะปัจจุบัน: `STATE.md` · ประวัติงาน: `WORKLOG.md` · ส่งต่อ: `HANDOFF.md`
- กติกาโปรเจกต์: `AGENTS.md` (ถ้าขัดกับไฟล์นี้ ให้ยึด `AGENTS.md`)
- ลำดับ: ดูช่อง "คิวถัดไป" ใน `STATE.md`; ถ้ายังไม่ถึงคิวให้รายงานแล้วหยุด
- แต่ละ agent ใช้ branch ของตัวเองและรวมงานผ่าน pull request ห้าม merge เองถ้า quality gate ยังไม่ผ่าน
- Quality gate: `python -m unittest discover -s tests` · `python eval.py` · `python build_knowledge.py --check`

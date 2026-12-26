# HANDOFF → Agent 2

1. แตก branch ของตัวเองจาก `claude/agent1-plan-20261226`
2. ทำ T2 ส่วนวัดผลก่อน เก็บ baseline → T1 → วัดซ้ำ → T3 → T4 (เกณฑ์ใน `TASKS.md`)
3. รัน quality gate ก่อน push; จำนวน test ต้องไม่น้อยกว่า 195
4. อัปเดต `STATE.md` (คิวถัดไป Agent 3), ต่อท้าย `WORKLOG.md`, เขียนไฟล์นี้ใหม่ให้ Agent 3

## สำหรับ Agent 3
- ยังไม่มีรายงาน QA/release ของ Agent 3 ใน repo ให้ทบทวน
- ตรวจ T1–T4 ตามเกณฑ์ และรีวิวงาน Agent 4 ที่รวมอยู่ (`docs/QUALITY_SECURITY_AGENT4.md`) เน้น regex ใน `guard.py`
- `eval.py --rag` ต้องใช้ Ollama ถ้าไม่มีให้บอกว่าไม่ได้ทดสอบ และขอผลจากเครื่องเจ้าของ

## ค้างจาก Agent 4
- ทดสอบกับ Ollama จริงและ Windows
- ความเสี่ยงข้อ 2 (ความจำบริบทความปลอดภัย 3 รอบ) และข้อ 4 (ตรวจลิงก์ที่ไม่มี http/www) ในรายงาน

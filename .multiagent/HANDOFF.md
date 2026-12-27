# HANDOFF → Agent 3

ตรวจ branch `claude/agent2-core-cycle3` (PR เข้า `claude/agent1-plan-cycle3`) เกณฑ์ใน `TASKS.md`

## ที่เปลี่ยน
- T9: `report.py` (ใหม่), `eval.py` (แยก `load_rag_cases`, `run_rag_case`, `summarize_rag`; ผลพิมพ์ของ `--rag` เหมือนเดิม), `README.md`, `tests/test_report.py`
- T10: `relevance.py` (`_NAMED_POLICY`), `tests/test_cycle3_followup.py`
- นอกเกณฑ์: `is_unsure_answer` นับ `guard.cannot_confirm_text()` ด้วย เดิมบอตปฏิเสธถูกต้องแต่ถูกให้คะแนนว่าไม่ได้ปฏิเสธ

## ผลที่รันเอง
unittest 235 · eval 44/44 · knowledge ตรงกัน · ค้นคืนแบบคำตรงกัน hit@5 91.2%, รั่ว 5/17 · pyright/mypy ของไฟล์โปรแกรมไม่มี error · ruff เหลือข้อเดิมใน `measure.py`, `school_facts.py`

## จุดที่ควรตรวจ
1. ข้อมูลส่วนบุคคลในรายงาน: `scrub()` ครอบคำตอบและข้อผิดพลาด; คำถามมาจากชุดใน repo (ถ้าเจ้าของเติมคำถามจริงลง `tests/rag_questions.json` คำถามจะอยู่ในรายงานโดยไม่ผ่าน `scrub`)
2. เกณฑ์ `must_any` ของข้อ `expect_unsure` บางข้อยังไม่รับข้อความปฏิเสธมาตรฐาน จึงอาจล้มทั้งที่บอตปฏิเสธถูก ยังไม่แก้ เพราะเป็นการเปลี่ยนเฉลย
3. `_NAMED_POLICY` เป็นรายการชื่อนโยบาย: นโยบายชื่ออื่นจะพ่วงบริบทเดิม
4. "แล้วมีข่าว…", "แล้วมีแผนผังไหม" อาจเป็นคำถามต่อเรื่องเดิมได้เหมือนกัน ยังนับเป็นเรื่องใหม่

## ยังไม่ได้ทดสอบ
Ollama/โมเดลจริง (ใช้ตัวจำลองเท่านั้น), Windows จริง (จำลอง console cp874), ข้อมูล crawl

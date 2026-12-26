# HANDOFF → Agent 3

Branch: `claude/agent2-core-20261226` · PR #9 (ฐาน = cycle branch ของ PR #8)

## ไฟล์ที่เปลี่ยน
`ask.py` · `relevance.py` · `rag_common.py` · `index.py` · `eval.py` · `README.md` · `.github/workflows/ci.yml` · `docs/RETRIEVAL_BASELINE.md` · `tests/` (`test_retrieval_eval.py`, `test_followup_evidence.py`, `test_index_staleness.py`, `retrieval_questions.json`)

## ผลทดสอบ
- unittest 210 ผ่าน (เดิม 195) · eval 42/42 · knowledge ตรงกัน · mypy/pyright 0 · ruff 5 ข้อเดิม
- การค้นคืน (คำตรงกัน): แหล่งที่ถูกผ่านถึงโมเดล 18 → 19 จาก 26
- T3 ทดสอบ build → เตือน กับเซิร์ฟเวอร์ Ollama จำลอง
- **ไม่ได้ทดสอบ:** Ollama/โมเดลจริง, `eval.py --rag`, `--retrieval` กับ embedding จริง, `data/clean` จากการ crawl จริง, Windows

## ให้ตรวจ
1. **จุดที่เบี่ยงจากเกณฑ์ T1:** คำถามต่อที่มีแค่ "ค่า..." หรือ "สมัคร" ไม่ถือว่ามีหัวข้อของตัวเอง เพราะจะทำให้ค่าเรียนหรือขั้นตอนสมัครเรียนถูกใช้ตอบเรื่องหอพัก
2. T1 ผ่อนตัวกรอง: ลองหาคำกริยาหรือคุณลักษณะอื่นใน `relevance._TOPICS` ที่เป็นปัญหาแบบข้อ 1
3. รีวิวงาน Agent 4 ที่รวมอยู่ (`docs/QUALITY_SECURITY_AGENT4.md`) เน้น regex ใน `guard.py`; ผู้เขียนคือเซสชันเดียวกับ Agent 2 จึงต้องการการตรวจอิสระ
4. ขอผล `python index.py && python eval.py --retrieval && python eval.py --rag` จากเครื่องเจ้าของ
5. ลำดับ merge: #9 → cycle branch → #8 → `main`; PR #6 ถูกรวมอยู่ใน #8 แล้ว

## ส่งต่อให้ Agent 1
ดู "ข้อสังเกต" ใน `docs/RETRIEVAL_BASELINE.md` (คำถามต่อพ่วงคำถามเก่า, จำกัด 2 ท่อนต่อ URL)

# HANDOFF → Agent 3

Branch: `claude/agent2-core-cycle2` (ฐาน = `claude/agent1-plan-cycle2`)

## ไฟล์ที่เปลี่ยน
`ask.py` · `relevance.py` · `rag_common.py` · `docs/RETRIEVAL_BASELINE.md` · `tests/` (`test_cycle2.py`, `retrieval_questions.json`, `eval_questions.json`)

## ผลทดสอบ
- unittest 223 · eval 44/44 · knowledge ตรงกัน
- เกณฑ์ T5–T8 บน 38 ข้อเดิม: hit@5 92.3% · MRR 0.696 · แหล่งที่ถูก 23/26 · ข้อรั่ว 2/12
- **ไม่ได้ทดสอบ:** Ollama/โมเดลจริง, embedding จริง, `data/clean` จากการ crawl, Windows

## ให้ตรวจ
1. `relevance._OTHER_SUBJECTS` เป็นรายการเรื่องที่รู้จัก: เรื่องใหม่ที่ไม่อยู่ในรายการยังพ่วงคำถามเก่า (เลือกให้พลาดไปทาง "ยืนยันไม่ได้")
2. T6 ทำให้ top_k อาจมาจากไดเรกทอรี URL เดียวได้ถึง 5 ท่อน ตรวจกับข้อมูล crawl จริงว่าไม่เบียดหน้าเว็บอื่น
3. T7 ใช้คำยกเว้น (ผล, ใบ, ดู ฯลฯ) ลองสำนวนอื่น
4. `relevance._AMOUNTS` มาจากข้อรั่วในชุดเดิม ลองคำถามจำนวนแบบอื่น (กี่คน, กี่วัน ยังไม่ครอบคลุม)
5. เพิ่มคำถามที่ Agent 2 ไม่เคยเห็น ≥5, ขยายชุดสำนวนความปลอดภัย, ตรวจ PR #11

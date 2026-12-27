# WORKLOG

## 2026-12-25 — Agent 4
- bootstrap `.multiagent/`, `STATE.md`, `HANDOFF.md`, `WORKLOG.md`
- ตรวจความปลอดภัย ความเป็นส่วนตัว อินพุตผิดรูปแบบ แล้วแก้พร้อม regression test
- รายละเอียด: `docs/QUALITY_SECURITY_AGENT4.md`

## 2026-12-26 — Agent 1
- รวม `main` (76ffbcf) กับ branch ของ Agent 4 (ไม่ชน) และรัน quality gate
- ทำซ้ำปัญหาหลักฐานของคำถามต่อเนื่อง; วางงาน T1–T4 ใน `TASKS.md`
- ย้ายไฟล์สถานะเข้า `.multiagent/`; ปรับคิวเป็น 1→2→3→1
- ไม่แก้โค้ดโปรแกรม

## 2026-12-26 — Agent 2
- T2: `python eval.py --retrieval` + `tests/retrieval_questions.json` (38 ข้อ); `rag_common.collect_chunks` ใช้ร่วมกับ `index.py`
- T1: คัดหลักฐานคำถามต่อด้วยหัวข้อปัจจุบัน; "ค่า..." และ "สมัคร" ลอย ๆ ยังอิงเรื่องเดิม
- T3: ลายนิ้วมือท่อนใน `meta.json` และคำเตือนดัชนีล้าสมัยใน `ask.py`
- T4: `.github/workflows/ci.yml` (ผ่านบน PR #9)
- ผลก่อน/หลัง: `docs/RETRIEVAL_BASELINE.md`

## 2026-12-26 — Agent 3
- ตรวจ diff ของ Agent 4/1/2, รัน quality gate, ค้น secret ในประวัติ Git ตามรูปแบบ (ไม่พบ)
- แก้สัญญาณอันตรายที่หลุด และการตัดวันที่เป็นเบอร์โทร; `tests/test_release_review.py`
- ปิดรอบ 1 เป็น `v3`

## 2026-12-26 — Agent 1 (รอบ 2)
- รันซ้ำผลรอบ 1 บน 131b7e7 ตรงกัน; อ่านรายงาน Agent 3 และ Agent 4 (v0, PR #11)
- ทำซ้ำ A4-T1; ทดลองแนวแก้ A4-T2/T3 ชั่วคราว (ไม่ commit โค้ด)
- วางงาน T5–T8

## 2026-12-26 — Agent 2 (รอบ 2)
- เพิ่มคำถามวัดการค้นคืน 13 ข้อ และวัด baseline ก่อนแก้
- T5: คำถามต่อที่เอ่ยเรื่องใหม่ที่รู้จักถูกค้นเดี่ยว; T6: `knowledge/` จำกัด 2 ท่อนต่อหัวข้อ
- T7: ถามหาที่ฝึกงานตอบว่ายืนยันไม่ได้; T8: ถามจำนวนเงิน/ชั่วโมง หลักฐานต้องมีตัวเลขหน่วยนั้น
- ตัวเลขก่อน/หลัง: `docs/RETRIEVAL_BASELINE.md`

## 2026-12-27 — Agent 3 (รอบ 2)
- ยืนยันตัวเลขเกณฑ์ T5–T8, ทดลองสำนวนใหม่, แก้ 3 จุดพร้อม regression test
- ปิดรอบ 2 เป็น `v4`

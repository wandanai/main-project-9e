# ผู้ช่วยวิทยาลัยเทคนิคน่าน
 
ผู้ช่วยถามตอบภาษาไทยแบบพิมพ์ในหน้าต่างคำสั่ง (CLI) ตอบจากข้อมูลเว็บวิทยาลัยและคู่มือใน `knowledge/` ทำงานบนเครื่องตัวเองด้วย [Ollama](https://ollama.com)

> ยังเป็นรุ่นทดลอง ยังไม่มีหน้าเว็บ และยังไม่ได้วัดความแม่นของการค้นและโมเดลกับคำถามจริง

## ความสามารถ
- ถามต่อเนื่องได้ (จำคำถามก่อนหน้าสูงสุด 3 รอบ)
- ข้อเท็จจริงและเมนูที่ยืนยันไว้ตอบได้ทันทีโดยไม่ใช้โมเดล
- ค้นจากเว็บและคู่มือด้วย hybrid RAG พร้อมแสดง URL แหล่งอ้างอิง
- ถ้า Ollama ปิดอยู่ จะตอบด้วยลิงก์หรือข้อความสำรองแทน
- มีคำตอบด้านความปลอดภัยของนักเรียน รวมการถูกล่วงละเมิด และรูป/คลิปถูกเผยแพร่หรือถูกขู่
- ไม่ให้ข้อมูลของบุคคลที่ระบุชื่อ, ไม่บันทึกคำถามด้านความปลอดภัยและความเป็นส่วนตัวลง log และปกปิดข้อมูลส่วนบุคคลใน log

## เริ่มใช้งาน
ต้องมี Python และ Ollama (บน Windows ใช้ `py` แทน `python`)

```
pip install -r requirements.txt
ollama pull bge-m3
ollama pull qwen2.5:3b
```

คัดลอก `config.example.json` เป็น `config.json` แล้วเปลี่ยน `YOUR_EMAIL` เป็นอีเมลติดต่อของคุณ จากนั้นดึงข้อมูลและสร้างดัชนี

```
python crawl.py run
python crawl.py clean
python build_knowledge.py
python index.py
```

## ถามคำถาม
```
python ask.py                          # ถามต่อเนื่อง (พิมพ์ new เริ่มหัวข้อใหม่, exit ออก)
python ask.py "ดูผลการเรียนได้ที่ไหน"      # ถามครั้งเดียว
python ask.py --show                   # แสดงหลักฐานที่ค้นเจอและเวลา
python ask.py --no-log                 # ไม่บันทึกคำถามรอบนี้
python ask.py --clear-log              # ลบ log
```

## ตรวจสอบ
```
python -m unittest discover -s tests
python eval.py                   # คำตอบตรง ไม่ต้องเปิด Ollama
python eval.py --rag             # ส่วนค้นและโมเดล ต้องเปิด Ollama
python build_knowledge.py --check
python measure.py                # วัดเวลาและเส้นทาง
```

## โครงสร้าง
| ไฟล์ | หน้าที่ |
|--|--|
| `ask.py` | โปรแกรมถามตอบ |
| `assist.py`, `guard.py` | แยกเจตนาคำถาม และคำตอบด้านความปลอดภัย |
| `school_facts.py` | ข้อเท็จจริงของวิทยาลัย (แก้ที่นี่ แล้วรัน `build_knowledge.py`) |
| `crawl.py`, `index.py` | ดึงข้อมูลเว็บและสร้างดัชนี |
| `rag_common.py`, `relevance.py` | การค้นและคัดหลักฐาน |
| `rag_config.json` | ตั้งค่าโมเดลและการค้น |
| `config.sources.json` | รายการแหล่งเว็บที่ดึง |
| `knowledge/` | คู่มือและข้อมูลอ้างอิง |
| `docs/` | บันทึกการตรวจระบบและข้อมูลที่ยังขาด |

## การ์ดจอ 6GB
ค่าใน `rag_config.json` ให้โมเดลค้างในหน่วยความจำ 30 นาที ตรวจด้วย `ollama ps` ถ้าโมเดลไม่ขึ้น `100% GPU` ให้ตั้ง `OLLAMA_FLASH_ATTENTION=1` และ `OLLAMA_KV_CACHE_TYPE=q8_0` แล้วเปิด Ollama ใหม่

## การทำงานร่วมกัน
Claude ดูแลและแก้ไขโค้ด ส่วน v0 เป็นที่ปรึกษา กติกาอยู่ใน `AGENTS.md`

รีโปนี้ผูกกับ [โปรเจกต์ v0](https://v0.app/chat/projects/prj_b7YK0t0xLpwybWNjBtefbNBSn8Pt) และ merge เข้า `main` จะสั่ง deploy อัตโนมัติ

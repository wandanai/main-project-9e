# หน้าเว็บผู้ช่วยตอบคำถาม (ไม่ต้องล็อกอิน)

หน้าเว็บแชตสำหรับผู้ช่วยวิทยาลัยเทคนิคน่าน อยู่ที่ `web/` เป็น HTML/CSS/JS ล้วน
ไม่มี build step ไม่มี dependency ใหม่ ไม่มีระบบบัญชี/ล็อกอิน และไม่เก็บประวัติแชตในเบราว์เซอร์

- **ส่วนหน้า (หน้าเว็บ)** ทำเสร็จในชุดนี้: `web/index.html`, `web/styles.css`, `web/js/*`, `web/fonts/*`
- **ส่วนหลัง (API)** ใช้สัญญาด้านล่าง — ระหว่างพัฒนามี `web/dev_server.py` ทำตามสัญญาให้แล้ว
  โดยเรียก `ask.answer_events` ตัวเดียวกับ CLI (Claude ต่อยอด/แทนที่ด้วยเซิร์ฟเวอร์จริงได้)

## เปิดดูในเครื่อง

```bash
pip install -r requirements.txt
py web/dev_server.py                 # http://127.0.0.1:8080  (macOS/Linux ใช้ python)
py web/dev_server.py --port 9000     # เปลี่ยนพอร์ต
py web/dev_server.py --host 0.0.0.0  # ให้เครื่องอื่นในวงแลนเข้าได้ (ควรอยู่หลัง reverse proxy + HTTPS)
py web/dev_server.py --no-log        # ไม่บันทึกคำถาม/คำตอบลง data/ask_log.txt
```

ค่าเริ่มต้นรับเฉพาะ `127.0.0.1` ถ้าเปิด `--host 0.0.0.0` ต้องมีด่านหน้า (reverse proxy + HTTPS + rate limit)
เพราะ `/api/ask` เรียกโมเดลได้และเป็นจุดที่ทำให้เครื่องทำงานหนักได้

ถ้าไม่มี Ollama/ดัชนี หน้าเว็บยังใช้ได้: คำตอบจากข้อเท็จจริงที่ยืนยันไว้ (เช่น รหัสห้อง ลืมรหัส RMS
ติดต่อวิทยาลัย) ยังตอบได้ หัวเรื่องจะขึ้น "โหมดจำกัด" พร้อมคำอธิบาย

## ไฟล์

| ไฟล์ | หน้าที่ |
|--|--|
| `web/index.html` | โครงหน้าเว็บ (semantic HTML, ภาษาไทย, ไม่มี inline script/style) |
| `web/styles.css` | โทเคนสี/ฟอนต์/ระยะ และทุกคอมโพเนนต์ (navy + safety amber บนกระดาษตารางแปลน) |
| `web/js/config.js` | ตั้งค่าหน้าเว็บ: `apiBase`, คำถามตัวอย่าง, เวลารอ, จำนวนรอบ history |
| `web/js/api.js` | เรียก `/api/health`, `/api/ask` (timeout, ยกเลิก, แปลง error เป็นข้อความไทย) |
| `web/js/format.js` | แปลง kind เป็นป้ายกำกับ, จัดรูปแบบคำตอบ (ย่อหน้า/ข้อย่อย/ลิงก์/อ้างอิงแหล่งที่มา) |
| `web/js/app.js` | สถานะแชต ช่องพิมพ์ ปุ่มยกเลิก เริ่มหัวข้อใหม่ ปุ่มลองอีกครั้ง |
| `web/fonts/` | IBM Plex Sans Thai / IBM Plex Mono (SIL OFL 1.1) ฝังไว้ให้ใช้ได้แบบออฟไลน์ |
| `web/dev_server.py` | เซิร์ฟเวอร์สำหรับพัฒนา/พรีวิว: เสิร์ฟไฟล์หน้าเว็บ + `/api/health` + `/api/ask` |

## สัญญา API (สำหรับระบบหลังบ้าน)

### `GET /api/health`

ตอบ `200` เป็น JSON:

```json
{
  "status": "ok",
  "school": "วิทยาลัยเทคนิคน่าน",
  "checked_on": "2026-12-18",
  "stale": false,
  "model_online": true,
  "index_loaded": true,
  "note": "ความหมายเพิ่มเติมเมื่อ status เป็น degraded"
}
```

| field | ชนิด | ความหมาย |
|--|--|--|
| `status` | `"ok"` \| `"degraded"` | `ok` = ใช้ได้ครบ · `degraded` = ยังตอบข้อเท็จจริงได้ แต่ค้นด้วยโมเดล/ดัชนีไม่พร้อม |
| `school` | string | ชื่อวิทยาลัย (ไม่บังคับ) |
| `checked_on` | `"YYYY-MM-DD"` | วันที่ตรวจข้อมูลล่าสุด (หน้าเว็บแปลงเป็น พ.ศ.) |
| `stale` | bool | เกินรอบทบทวนแล้ว (ไม่บังคับ) |
| `note` | string | คำอธิบายภาษาไทยเมื่อ `degraded` |

ถ้าตอบไม่ได้ (เช่น อ่านการตั้งค่าไม่ได้) ให้ตอบ `503` ด้วยรูปแบบ error ด้านล่าง

### `POST /api/ask`

คำขอ:

```json
{
  "question": "ลืมรหัส RMS ทำยังไง",
  "history": [["ห้อง 543 อยู่ที่ไหน", "ห้อง 543: อาคาร 5 (อาคารพาณิชย์) ชั้น 4 ห้องที่ 3"]]
}
```

| field | ชนิด | กติกา |
|--|--|--|
| `question` | string | ต้องมี หลัง trim ยาวไม่เกิน `guard.MAX_QUESTION_CHARS` (1000) |
| `history` | list ของ `[คำถาม, คำตอบ]` | ไม่บังคับ · สูงสุด 8 รอบ · หน้าเว็บส่ง 3 รอบล่าสุด (`ask.HISTORY_TURNS`) |

คำตอบ `200`:

```json
{
  "answer": "ผมรีเซ็ตรหัสผ่าน RMS ให้ไม่ได้ และยังไม่มีคู่มือยืนยันขั้นตอนกู้รหัสครับ\n• ติดต่องานทะเบียนหรือครูที่ปรึกษา พร้อมบัตรประจำตัวนักเรียน/นักศึกษา\n• โทรเบอร์กลาง 0-5471-9552 แล้วขอต่องานทะเบียน\nอย่าส่งรหัสผ่านหรือเลขบัตรประชาชนให้ใครทางแชตครับ",
  "kind": "forgot-password",
  "sources": [],
  "secs": 0.31
}
```

| field | ชนิด | ความหมาย |
|--|--|--|
| `answer` | string | ข้อความที่จะแสดง **ต้องตัดบล็อก `ask.SOURCES_MARKER` ("แหล่งข้อมูลที่ใช้:") ออกแล้ว** |
| `kind` | string | `kind` จากเหตุการณ์ `done` ของ `ask.answer_events` (ใช้เลือกป้าย เช่น `facts-*` `rag` `safety-*` `low-evidence`) |
| `sources` | list ของ `{n, url, label, score}` | แหล่งที่มาที่ใช้ตอบ · `url` ต้องเป็น `http`/`https` เท่านั้น (หน้าเว็บทิ้งลิงก์อื่น) |
| `secs` | number | เวลาตอบ (วินาที) ไม่บังคับ |

ป้ายที่หน้าเว็บแสดง (ดู `web/js/format.js` → `KIND_RULES`): `safety-*` = ความปลอดภัย,
`privacy-*` = ความเป็นส่วนตัว, `rag` = ค้นจากเว็บและคู่มือ,
`rejected|low-evidence|unverified|unclear|empty|no-index|no-route|no-headcount|ollama-down` = ยังยืนยันไม่ได้,
`general` = ความรู้ทั่วไป, `small-talk|clock|greeting|thanks|arithmetic` = สนทนาทั่วไป,
นอกจากนั้น (เช่น `facts-*`, `location`, `*-login`, `*-navigation`, `forgot-password`) = จากข้อมูลที่ยืนยันไว้

error (`4xx`/`5xx`):

```json
{"error": "invalid_request", "message": "คำถามยาวเกิน 1000 ตัวอักษร"}
```

| HTTP | `error` | เมื่อไหร่ |
|--|--|--|
| 400 | `invalid_request` | JSON ผิดรูป / ขาด `question` / ยาวเกิน / `history` ผิดรูปแบบ |
| 413 | `invalid_request` | body ใหญ่เกินกำหนด |
| 503 | `unavailable` | ระบบยังโหลดการตั้งค่า/ยังไม่พร้อม (ข้อความ `message` ถูกแสดงให้ผู้ใช้ตรง ๆ) |
| 500 | `internal` | ข้อผิดพลาดอื่น — ห้ามใส่รายละเอียดภายในใน `message` (ให้ลง log ฝั่งเซิร์ฟเวอร์) |

### ข้อกำหนดฝั่งหลังบ้าน

- เรียก `ask.answer_events(cfg, index, question, show=False, history=history, log_enabled=...)` เท่านั้น
  เพื่อให้กฎความปลอดภัย คำตอบด้านความเป็นส่วนตัว และการไม่บันทึกคำถามอ่อนไหวทำงานเหมือน CLI — ไม่เขียนเส้นทางตอบคำถามใหม่
- ตัดบล็อกแหล่งข้อมูล (`ask.SOURCES_MARKER`) ออกจาก `answer` แล้วส่ง `sources` แยก
- ตอบทีละคำถาม (เช่นใช้ lock) เพราะ Ollama อยู่บนการ์ดจอเดียว — ถ้าจะรองรับหลายคนพร้อมกันให้ทำคิว
- จำกัดขนาด body (ตัวอย่างใน `dev_server.py`: 64 KB) และตรวจชนิด/ความยาวทุกช่องก่อนเรียก `ask`
- ต้องตั้ง HTTP header เหล่านี้ที่เซิร์ฟเวอร์ (ไม่ใช่ `<meta>` ในหน้าเว็บ):
  `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`,
  `X-Frame-Options: SAMEORIGIN` และ CSP เช่นเดียวกับใน `dev_server.py`
- ถ้าแยกโดเมนหน้าเว็บกับ API: เพิ่ม origin ของ API ใน CSP `connect-src` และตั้ง CORS ให้จำกัดเฉพาะ origin ของหน้าเว็บ
- ควรมี rate limit ต่อ IP ก่อนเปิดสู่สาธารณะ (หน้าเว็บไม่มีระบบล็อกอิน)

## สิ่งที่ยังไม่ได้ทำ

- ยังไม่ได้ทดสอบหน้าเว็บกับ Ollama + ดัชนีที่ crawl จริง (ในสภาพแวดล้อมที่สร้างหน้านี้ไม่มี Ollama และไม่มีดัชนี)
  จึงยังไม่เคยเห็นผลของคำตอบโหมด `rag` (ป้าย "ค้นจากเว็บและคู่มือ" + การ์ดแหล่งที่มา) กับข้อมูลจริง
- ยังไม่มี streaming (รอคำตอบเป็นก้อนเดียว มีปุ่ม "ยกเลิก" ระหว่างรอ) และยังไม่มี rate limit ใน `dev_server.py`
- ยังไม่ได้ทดสอบด้วยโปรแกรมอ่านหน้าจอจริง (ใช้ `role="log"`, `aria-live`, label ครบแล้ว)

## ปรับแต่งหน้าเว็บ

แก้ `web/js/config.js` โดยไม่ต้อง build:

- `apiBase` — ที่อยู่ API ถ้าแยกโฮสต์ (ค่าเริ่มต้น `""` = เซิร์ฟเวอร์เดียวกับหน้าเว็บ)
- `suggestions` — คำถามตัวอย่าง (ควรเป็นคำถามที่ระบบตอบได้จริง)
- `askTimeoutMs` — เวลารอคำตอบสูงสุด (ค่าเริ่มต้น 120 วินาที)
- `maxQuestionChars`, `maxHistoryTurns` — ต้องตรงกับ `guard.MAX_QUESTION_CHARS` และ `ask.HISTORY_TURNS`

สี/ฟอนต์/ระยะทั้งหมดอยู่ในโทเคนต้น `web/styles.css` (`:root`) ส่วนไฟล์ฟอนต์อยู่ใน `web/fonts/` (SIL OFL 1.1)

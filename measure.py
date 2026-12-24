#!/usr/bin/env python3
"""วัดความเร็วและเส้นทางคำตอบบนเครื่องจริง (ต้องเปิด Ollama และสร้างดัชนีแล้ว)

  py measure.py                      ใช้ชุดคำถามตั้งต้น
  py measure.py questions.txt        ใช้คำถามของคุณ (บรรทัดละข้อ)
  py measure.py --no-expansion       ปิดการขยายคำค้น เพื่อเทียบก่อน/หลัง

ผลอยู่ใน data/measure_*.md  ไม่บันทึกลง ask_log
"""
import argparse
import statistics
import sys
import time
from pathlib import Path

import ask
import guard
import rag_common as rc

QUESTIONS = [
    "สมัครเรียนต้องเตรียมอะไรบ้าง", "ค่าสมัครเรียนเท่าไหร่", "ห้องสมุดยืมหนังสือได้กี่เล่ม", "กยศ ต้องใช้เอกสารอะไร",
    "มีทุนการศึกษาอะไรบ้าง", "เปิดเทอมวันไหน", "แต่งกายวันศุกร์ยังไง", "ฝึกงานต้องทำยังไง",
    "เทียบโอนหน่วยกิตได้ไหม", "มีชมรมอะไรบ้าง", "ประวัติวิทยาลัย", "สีประจำวิทยาลัยคือสีอะไร",
    "เรียนทวิภาคีได้เงินไหม", "แผนกช่างยนต์มีผลงานอะไร", "ข่าวรับสมัครล่าสุด", "อาคารวิทยบริการอยู่ไหน",
    "ติดต่อฝ่ายวิชาการยังไง", "ขอใบรับรองผลการเรียนใช้เวลากี่วัน", "จบ ปวส. เรียนต่อที่นี่ได้ไหม", "มีรถรับส่งไหม",
]


def run(cfg, index, questions):
    stats = {}
    original = rc.chat_stream

    def recording(c, messages):
        for kind, value in original(c, messages):
            if kind != "text":
                stats.update(value)
            yield kind, value

    rc.chat_stream = recording
    rows = []
    try:
        for question in questions:
            stats.clear()
            index.pop("_query_vectors", None)  # วัดเวลา embedding จริงทุกข้อ
            started = time.perf_counter()
            done = list(ask.answer_events(cfg, index, question, log_enabled=False))[-1][1]
            timings = done.get("timings", {})
            rows.append({
                "q": question, "kind": done["kind"], "total": time.perf_counter() - started,
                "embed": timings.get("embed"), "search": timings.get("search"), "gen": timings.get("generation"),
                "queries": timings.get("queries"), "tokens": stats.get("prompt_eval_count"),
                "foreign": guard.has_foreign_script(done["text"], question),
                "answer": done["text"].split(ask.SOURCES_MARKER)[0].strip(),
                "urls": [s["url"] for s in done["sources"]],
            })
    finally:
        rc.chat_stream = original
    return rows


def report(cfg, rows, label):
    def cell(value):
        return "-" if value is None else f"{value:.2f}" if isinstance(value, float) else str(value)

    def median(key):
        values = [r[key] for r in rows if r[key] is not None]
        return cell(float(statistics.median(values))) if values else "-"

    limit = cfg["num_ctx"] - cfg["max_answer_tokens"]
    over = [r["q"] for r in rows if (r["tokens"] or 0) >= limit]
    kinds = {}
    for r in rows:
        kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
    lines = [
        f"# ผลวัด ({label}) | {cfg['chat_model']} | num_ctx {cfg['num_ctx']}", "",
        f"- จำนวนข้อ: {len(rows)} | เส้นทาง: " + ", ".join(f"{k} {v}" for k, v in sorted(kinds.items())),
        f"- ค่ากลาง (วินาที): รวม {median('total')}, embedding {median('embed')}, จัดอันดับ {median('search')}, "
        f"สร้างคำตอบ {median('gen')}",
        f"- ข้อที่มีอักษรต่างภาษาหลุด: {sum(r['foreign'] for r in rows)}",
        f"- ข้อที่ prompt ใกล้ล้น (>= {limit} tokens): {len(over)}" + (f" ({'; '.join(over)})" if over else ""), "",
        "| คำถาม | เส้นทาง | รวม | embed | ค้น | ตอบ | คำค้น | tokens |", "|" + "---|" * 8,
    ]
    for r in rows:
        lines.append("| " + " | ".join(cell(r[k]) for k in
                     ("q", "kind", "total", "embed", "search", "gen", "queries", "tokens")) + " |")
    lines += ["", "## คำตอบ (ตรวจความถูกต้องด้วยคน)"]
    for r in rows:
        lines += ["", f"### {r['q']}", r["answer"], *r["urls"]]
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description="วัดความเร็วและเส้นทางคำตอบ")
    ap.add_argument("file", nargs="?", help="ไฟล์คำถาม บรรทัดละข้อ")
    ap.add_argument("--no-expansion", action="store_true", help="ปิด query_expansions")
    args = ap.parse_args()
    try:
        cfg = rc.load_rag_config()
        index = rc.load_index()
        if index is None:
            sys.exit("ยังไม่มีดัชนี รัน py index.py ก่อน")
        if args.no_expansion:
            cfg["query_expansions"] = []
        questions = QUESTIONS
        if args.file:
            questions = [q.strip() for q in Path(args.file).read_text(encoding="utf-8-sig").splitlines() if q.strip()]
        if not questions:
            sys.exit("ไฟล์คำถามว่าง")
        rc.warmup(cfg)
        rows = run(cfg, index, questions)
    except (rc.OllamaError, OSError) as exc:
        sys.exit(f"ผิดพลาด: {exc}")
    label = "ไม่ขยายคำค้น" if args.no_expansion else "ปกติ"
    rc.DATA.mkdir(exist_ok=True)
    path = rc.DATA / f"measure_{'noexp' if args.no_expansion else 'base'}_{time.strftime('%Y%m%d_%H%M%S')}.md"
    path.write_text(rc.redact_sensitive_text(report(cfg, rows, label)), encoding="utf-8")
    print("บันทึกผลที่", path)


if __name__ == "__main__":
    main()

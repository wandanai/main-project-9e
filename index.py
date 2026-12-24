#!/usr/bin/env python3
"""สร้างดัชนีค้นหาจากข้อมูลที่ทำความสะอาดแล้ว (data/clean)

ใช้:
  py index.py --dry    ดูสถิติและตัวอย่างท่อนข้อความ (ยังไม่ใช้ Ollama ไม่เขียนอะไร)
  py index.py          สร้างดัชนีจริง (ต้องเปิด Ollama และ ollama pull bge-m3 ไว้ก่อน)
"""
import argparse
import sys
import time

import rag_common as rc


def main():
    ap = argparse.ArgumentParser(description="สร้างดัชนีค้นหา")
    ap.add_argument("--dry", action="store_true", help="แค่ดูสถิติ ไม่เรียก Ollama")
    ap.add_argument("--config", default=None, help="ไฟล์ตั้งค่า (ค่าเริ่มต้น rag_config.json)")
    args = ap.parse_args()
    try:
        cfg = rc.load_rag_config(args.config)
    except rc.OllamaError as e:
        print("ผิดพลาด:", e)
        sys.exit(1)

    pages = rc.load_pages()
    k_chunks, k_used, k_skipped = rc.load_knowledge_chunks(cfg)
    if not pages and not k_chunks:
        print("ยังไม่มีข้อมูลใน data/clean และ knowledge/ -- รัน py crawl.py run + clean หรือเพิ่มไฟล์ใน knowledge/")
        sys.exit(1)

    docs, st = rc.prepare_pages(pages, cfg)
    chunks = rc.build_chunks(docs, cfg) + k_chunks
    if not chunks:
        print("ไม่มีท่อนข้อความที่ผ่านเกณฑ์ จึงสร้างดัชนีไม่ได้ ตรวจ data/clean_report.txt และ min_page_chars")
        sys.exit(1)

    saved = st["chars_before"] - st["chars_after"]
    print(f"หน้าทั้งหมด {st['pages_in']} -> ใช้ {st['pages_used']} หน้า (ข้าม {len(st['skipped'])})")
    print(f"บรรทัดซ้ำข้ามหน้าที่ตัดออก: {st['dup_lines_dropped']} บรรทัด")
    print(f"ข้อความ {st['chars_before']:,} -> {st['chars_after']:,} ตัวอักษร (ลดลง {saved:,})")
    avg = sum(len(c["text"]) for c in chunks) // max(1, len(chunks))
    print(f"ท่อนข้อความ: {len(chunks)} ท่อน (ยาวเฉลี่ย {avg} ตัวอักษร)")
    print(f"ความรู้ที่เขียน/ตรวจสอบเอง (knowledge/): ใช้ {len(k_used)} ไฟล์ -> {len(k_chunks)} ท่อน")
    for rel, why in k_skipped:
        print(f"   ไม่นำเข้า knowledge/{rel}  [{why}]")
    for url, why in st["skipped"][:8]:
        print(f"   ข้าม {url}  [{why}]")
    if len(st["skipped"]) > 8:
        print(f"   ... และอีก {len(st['skipped']) - 8} หน้า")

    if args.dry:
        print("\n--- ตัวอย่างท่อน (ท่อนที่ 1, กลาง, ท้าย) ---")
        for i in sorted({0, len(chunks) // 2, len(chunks) - 1}):
            c = chunks[i]
            print(f"\n[{i}] {c['url']}\n{c['text'][:400]}")
        print("\n(โหมด --dry: ไม่ได้สร้างดัชนี ถ้าพอใจ รัน py index.py)")
        return

    print(f"\nแปลงเป็นเวกเตอร์ด้วย {cfg['embed_model']} ... (ครั้งแรกอาจช้า รอสักครู่)")
    t0 = time.time()

    def progress(done, total):
        print(f"\r  {done}/{total} ท่อน", end="", flush=True)

    try:
        vecs = rc.embed_texts(cfg, [c["text"] for c in chunks], progress)
    except rc.OllamaError as e:
        print("\nผิดพลาด:", e)
        sys.exit(1)
    vecs = [rc.normalize(v) for v in vecs]
    rc.save_index(chunks, vecs, cfg)
    print(f"\nเสร็จใน {time.time() - t0:.0f} วินาที: {len(chunks)} ท่อน, {len(vecs[0])} มิติ -> data/index/")
    print("ต่อไป: py ask.py")


if __name__ == "__main__":
    main()

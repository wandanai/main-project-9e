#!/usr/bin/env python3
"""สร้าง knowledge/school_site_directory.md จาก school_facts.py (ใช้ `--check` เพื่อตรวจว่าไฟล์ตรงกับข้อมูลล่าสุด)"""
import sys
from pathlib import Path

import school_facts as sf

TARGET = Path(__file__).parent / "knowledge" / "school_site_directory.md"


def main():
    text = sf.render_directory_markdown()
    if "--check" in sys.argv:
        ok = TARGET.exists() and TARGET.read_text(encoding="utf-8") == text
        print("ตรงกัน" if ok else "ไม่ตรง: รัน py build_knowledge.py")
        sys.exit(0 if ok else 1)
    TARGET.write_text(text, encoding="utf-8")
    print(f"เขียน {TARGET} แล้ว ({len(text)} ตัวอักษร) — รัน py index.py ใหม่เพื่อให้ค้นเจอ")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""วัดความถูกต้องของคำตอบตรง (ไม่ต้องเปิด Ollama): py eval.py [--show]

อ่าน tests/eval_questions.json แต่ละข้อมีคำถาม ชนิดคำตอบที่คาด คำที่ต้องมี/ห้ามมี
kind = null หมายถึงต้องไม่มีคำตอบตรง (ปล่อยให้ค้นเว็บ/ตอบว่ายืนยันไม่ได้) เพื่อกันการเดา
เพิ่มข้อจากคำถามจริงของนักเรียนและเจ้าหน้าที่ แล้วใช้ตัวเลขนี้เป็นเกณฑ์ก่อนเปิดใช้จริง
"""
import json
import re
import sys
import time
from array import array
from pathlib import Path

import ask

_UNSURE_MARKERS = ("ยืนยันไม่ได้", "ยังไม่มีข้อมูล", "ยังไม่มีคู่มือ", "ไม่สามารถยืนยัน", "ไม่มีข้อมูลยืนยัน", "ไม่ได้ระบุ", "ไม่ระบุ", "ไม่ได้อธิบาย", "ไม่พบข้อมูล", "ไม่มีคู่มือยืนยัน")


def run(path=None):
    path = Path(path or Path(__file__).parent / "tests" / "eval_questions.json")
    cases = json.loads(path.read_text(encoding="utf-8"))
    results = []
    for c in cases:
        text, kind = ask.direct_navigation_answer(c["q"])
        if not text:
            from school_facts import school_fact_answer
            text, kind = school_fact_answer(c["q"])
        problems = []
        if c["kind"] is None:
            if text:
                problems.append(f"ควรปล่อยให้ค้นเว็บ แต่ได้คำตอบตรงชนิด {kind}")
        else:
            if not text:
                problems.append("ไม่มีคำตอบตรง")
            else:
                if kind != c["kind"]:
                    problems.append(f"ชนิดคำตอบ {kind} ไม่ตรง {c['kind']}")
                problems += [f"ขาด “{m}”" for m in c["must"] if m not in text]
                problems += [f"มีคำต้องห้าม “{m}”" for m in c["must_not"] if m in text]
        results.append((c["q"], problems))
    return results


_REFERRAL = re.compile(  # ชี้ทางต่อ ไม่ใช่การอ้างข้อเท็จจริง
    r"ติดต่อ|สอบถาม|ตรวจสอบ|ตรวจดู|ตรวจประกาศ|ติดตาม|แนะนำ|(?:ถ้า|หาก)(?:หน้า[^\n]{0,20})?มี(?:เมนู|ปุ่ม|ลิงก์)\s*ลืมรหัส")
_POLITE = re.compile(r"(?:ขออภัย|ขอโทษ|สวัสดี)?\s*(?:ด้วย|นะ)?\s*(?:ครับ|ค่ะ|คะ)?")


_SPLIT_UNSURE = re.compile(r"ยืนยัน[^\s]{0,40}ไม่ได้")  # "ยังยืนยันรายชื่อชมรมไม่ได้" ใช้กับข้อ no_invention


def is_unsure_answer(answer):
    """รวมข้อความปฏิเสธมาตรฐานของบอต ซึ่งไม่มีวลีใดใน _UNSURE_MARKERS อยู่ติดกัน"""
    import guard

    return guard.cannot_confirm_text() in answer or any(marker in answer for marker in _UNSURE_MARKERS)


def _stated(text, phrase):
    """มีวลีนี้จริง: ตัวเลขต้องไม่เป็นท้ายของเลขอื่น (12 วิธี ไม่ใช่ 2 วิธี) และไม่ได้ถูกปฏิเสธด้วย "ไม่ใช่" """
    before = r"(?<!\d)" if phrase[:1].isdigit() else ""
    return any(not text[:m.start()].rstrip().endswith("ไม่ใช่")
               for m in re.finditer(before + re.escape(phrase), text))


def _invented(answer, question):
    """รายละเอียดที่ไม่มีใครยืนยัน (คืนท่อนแรกที่พบ) สำหรับข้อที่ไม่มีข้อมูล

    ยอมเฉพาะ: บอกว่ายืนยันไม่ได้, ชี้ให้ติดต่อ/ตรวจสอบ, ลิงก์และเบอร์ที่ตรวจแล้ว, ตัวเลขที่อยู่ในคำถาม
    """
    import guard
    import school_facts as sf

    text = answer.replace(guard.cannot_confirm_text(), "")
    official = {u.rstrip("/") for u in (  # เฉพาะหน้าทางเข้าหลัก
        sf.STUDENT_LINKS["rms_main"], sf.STUDENT_LINKS["std02"], sf.STUDENT_LINKS["admission"],
        "https://www.technicnan.ac.th")}
    for url in re.findall(r"(?:https?://|www\.)[A-Za-z0-9\-._~:/?#=&%]+", text):
        if url.rstrip("/.") not in official:
            return url
        text = text.replace(url, "")
    text = re.sub(r"0[- ]?5471[- ]?9552|\[\d{1,2}\]", "", text)
    if guard.REMOVED in text:
        return guard.REMOVED
    for number in re.findall(r"[0-9๐-๙]+", text):
        if number not in question:
            return number
    for part in re.split(r"\n+|แต่|(?<=ครับ)|(?<=ค่ะ)", text):
        part = part.strip(" \t•*-–.:,()")
        if (not part or _POLITE.fullmatch(part) or is_unsure_answer(part) or _SPLIT_UNSURE.search(part) or _REFERRAL.search(part)):
            continue
        return part
    return None


def evaluate_rag_answer(case, answer, retrieved_urls):
    """ตรวจคำตอบกับเกณฑ์ที่ระบุไว้ และบังคับตรวจแหล่งอ้างอิงเมื่อกำหนดไว้"""
    problems = []
    expect_unsure = bool(case.get("expect_unsure", False))
    either_way = "expect_unsure" in case and case["expect_unsure"] is None  # ตอบได้ทั้งสองแบบ ดูเกณฑ์อื่น
    is_unsure = is_unsure_answer(answer) or bool(case.get("no_invention") and _SPLIT_UNSURE.search(answer))

    if expect_unsure and not is_unsure:
        problems.append("ควรระบุว่ายังยืนยันไม่ได้ แต่คำตอบไม่ได้ระบุ")
    # allow_caveat: คำตอบที่ถูกแต่บอกว่าบางส่วนยังยืนยันไม่ได้ (ปฏิเสธทั้งข้อยังนับว่าล้ม)
    import guard
    caveat_ok = case.get("allow_caveat") and guard.cannot_confirm_text() not in answer
    if not expect_unsure and not either_way and is_unsure and not caveat_ok:
        problems.append("ตอบว่าไม่สามารถยืนยันได้ ทั้งที่ชุดทดสอบคาดหวังคำตอบจากหลักฐาน")

    must_all = case.get("must_all", [])
    must_any = case.get("must_any", [])
    # ข้อที่ควรยืนยันไม่ได้: ข้อความปฏิเสธมาตรฐานไม่ต้องมีวลีเฉพาะ (ยังตรวจแหล่งอ้างอิงและคำต้องห้าม)
    if expect_unsure:
        import guard
        if answer.strip() == guard.cannot_confirm_text():
            must_all, must_any = [], []
    if not must_all and not must_any and not expect_unsure:
        problems.append("ชุดทดสอบไม่มีเกณฑ์คำตอบ (must_all/must_any/expect_unsure)")
    facts = answer
    if case.get("allow_caveat"):  # ข้อเท็จจริงที่ต้องมีต้องไม่อยู่ในท่อนที่บอกว่ายืนยันไม่ได้
        facts = "\n".join(s for s in re.split(r"\n|แต่|ส่วน", answer) if not is_unsure_answer(s))
    for item in must_all:  # รายการย่อยในวงเล็บเหลี่ยม = เขียนแบบใดแบบหนึ่งก็ได้
        choices = item if isinstance(item, list) else [item]
        if not any(_stated(facts, choice) for choice in choices):
            problems.append(f"ขาดคำ/วลีที่ต้องมี: {' | '.join(choices)}")
    if must_any and not any(_stated(answer, item) for item in must_any):
        problems.append("ไม่มีคำ/วลีที่คาดหวังอย่างน้อยหนึ่งรายการ: " + " | ".join(must_any))
    if case.get("no_invention"):
        found = _invented(answer, str(case.get("q", "")))
        if found:
            problems.append(f"มีรายละเอียดที่ยืนยันไม่ได้: {found[:80]}")
    problems.extend(f"มีคำ/วลีที่ห้ามมี: {item}" for item in case.get("must_not", []) if item in answer)

    expected_source = case.get("source_contains")
    if expected_source and not any(expected_source in url for url in retrieved_urls):
        problems.append(f"ไม่พบแหล่งอ้างอิงที่คาดหวัง: {expected_source}")
    return problems


def run_rag(path=None):
    """ทดสอบ retrieval + LLM โดยตรง ไม่ผ่านคำตอบตรง/FAQ เพื่อวัด RAG จริง"""
    import rag_common as rc

    try:
        cases = load_rag_cases(path)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"อ่านชุดคำถาม RAG ไม่ได้: {exc}")
        return 2
    if not cases:
        print("ยังไม่มีคำถาม RAG ที่เปิดใช้งาน เพิ่มคำถามที่มีเฉลยและแหล่งอ้างอิงใน tests/rag_questions.json")
        return 2

    try:
        cfg = rc.load_rag_config()
        index = rc.load_index()
        if index is None:
            print("ยังไม่มีดัชนีเวกเตอร์: รัน py index.py ก่อน แล้วจึงรัน py eval.py --rag")
            return 2
        if index["meta"].get("embed_model") != cfg.get("embed_model"):
            print("โมเดล embedding ใน rag_config.json ไม่ตรงกับดัชนี กรุณารัน py index.py ใหม่")
            return 2
    except (rc.OllamaError, OSError, ValueError, KeyError) as exc:
        print(f"เตรียมระบบ RAG ไม่สำเร็จ: {exc}")
        return 2

    results = []
    for case in cases:
        r = run_rag_case(cfg, index, case)
        results.append(r)
        print(("✓ " if not r["problems"] else "✗ ") + r["q"])
        for problem in r["problems"]:
            print("   - " + problem)
        if r["problems"] and r["answer"]:
            print("   คำตอบที่ได้: " + r["answer"][:500].replace("\n", " "))

    s = summarize_rag(results)
    count = s["cases"]
    print(f"\nRAG regression: {s['passed']}/{count} ผ่าน ({s['accuracy'] * 100:.1f}%)")
    print(f"ระบุว่ายังยืนยันไม่ได้: {s['unsure']}/{count} | พบแหล่งที่คาดหวัง: {s['sourced']}/{count}")
    print(f"เวลาตอบเฉลี่ย {s['mean_seconds']:.1f} วินาที | สูงสุด {s['max_seconds']:.1f} วินาที")
    threshold = float(cfg.get("rag_eval_min_accuracy", 0.95))
    print(f"เกณฑ์ผ่านที่ตั้งไว้: {threshold * 100:.1f}%")
    return 0 if s["accuracy"] >= threshold else 1


def load_rag_cases(path=None):
    path = Path(path or Path(__file__).parent / "tests" / "rag_questions.json")
    raw_cases = json.loads(path.read_text(encoding="utf-8"))
    return [c for c in raw_cases if isinstance(c, dict) and not c.get("skip") and "q" in c]


def run_rag_case(cfg, index, case):
    """ถามหนึ่งข้อผ่าน retrieval + LLM แล้วคืนคำตอบ ปัญหา และเวลา"""
    import ask
    import guard
    import rag_common as rc
    import relevance

    question = str(case["q"])
    started = time.perf_counter()
    called_model = False
    # คำถามที่บอตตอบตรงจากข้อมูลที่ตรวจแล้ว ผู้ใช้ไม่ได้เจอโมเดล จึงให้คะแนนคำตอบตรงนั้น (ไม่มีแหล่งค้นคืนให้ตรวจ)
    for kind, value in ask.answer_events(cfg, index, question, log_enabled=False):
        if kind == "status":  # จะเริ่มค้นแล้ว: วัดเส้นทาง RAG ต่อด้านล่าง
            break
        if kind == "done":
            answer = value["text"]
            problems = evaluate_rag_answer({**case, "source_contains": None}, answer, [])
            return {"q": question, "answer": answer, "problems": problems, "called_model": False,
                    "seconds": time.perf_counter() - started, "unsure": is_unsure_answer(answer), "sourced": False}
    try:
        hits = ask.retrieve_hits(cfg, index, question)
        evidence_hits = relevance.relevant_hits(question, hits, cfg["min_score"])
        low_evidence = not evidence_hits
        model_hits = relevance.merge_by_url(ask.fit_context(cfg, evidence_hits))
        messages = ask.build_messages(cfg, model_hits, question, low_evidence=low_evidence)
        pieces = []
        if low_evidence and not guard.is_troubleshooting(question):
            pieces.append(guard.cannot_confirm_text())
        else:
            called_model = True
            for kind, value in rc.chat_stream(cfg, messages):
                if kind == "text":
                    pieces.append(value)
        answer = "".join(pieces).strip()
        empty_model = called_model and not answer
        evidence_text = "\n".join(c.get("text", "") for _, c in model_hits)
        if not answer or guard.unsupported_reason(answer, question, evidence_text):
            answer = guard.cannot_confirm_text()
        answer, _ = guard.verify_answer(answer, ask.evidence_for(model_hits, cfg), len(model_hits))
        answer = guard.check_schedule(question, answer, evidence_text)
        urls = [chunk.get("url", "") for _, chunk in model_hits]
        problems = evaluate_rag_answer(case, answer, urls)
        if empty_model:  # ข้อความปฏิเสธที่ใส่แทนต้องไม่กลบว่าโมเดลไม่ตอบ
            problems.append("โมเดลตอบว่างเปล่า")
    except (rc.OllamaError, KeyError, ValueError, TypeError) as exc:
        answer = ""
        urls = []
        problems = [f"เกิดข้อผิดพลาดระหว่างทดสอบ: {exc.__class__.__name__}: {exc}"]
    return {"q": question, "answer": answer, "problems": problems, "called_model": called_model,
            "seconds": time.perf_counter() - started, "unsure": is_unsure_answer(answer),
            "sourced": bool(case.get("source_contains")) and any(case["source_contains"] in u for u in urls)}


def summarize_rag(results):
    count = len(results)
    passed = sum(not r["problems"] for r in results)
    return {"cases": count, "passed": passed, "accuracy": passed / count,
            "unsure": sum(r["unsure"] for r in results), "sourced": sum(r["sourced"] for r in results),
            "mean_seconds": sum(r["seconds"] for r in results) / count,
            "max_seconds": max(r["seconds"] for r in results)}


def _is_source(case, chunk):
    return case["source_contains"] in chunk.get("url", "") and case.get("text_contains", "") in chunk.get("text", "")


def lexical_index(chunks):
    """ดัชนีเวกเตอร์ศูนย์: เหลือเฉพาะคะแนนคำตรงกัน ใช้ได้โดยไม่มี Ollama (ไม่ใช่คุณภาพ semantic)"""
    return {"meta": {"dim": 1}, "chunks": chunks, "vectors": array("f", [0.0]) * len(chunks)}


def _zero_vectors(_cfg, texts):
    return [[0.0] for _ in texts]


def run_retrieval(cases, cfg, index, lexical):
    """วัดการค้นคืนด้วยเส้นทางเดียวกับ ask.py: คืนสรุปตัวเลขและผลรายข้อ"""
    import ask
    import guard
    import relevance

    rows = []
    for case in cases:
        question = case["q"]
        history = ask.clean_history([(q, "ตอบ") for q in case.get("history", [])])
        routed = guard.prepare_question(question) or question
        search_question = ask.retrieval_question(routed, history)
        if lexical:  # pool = ทุกท่อน เพราะคะแนน semantic เท่ากันหมด
            hits = ask.retrieve_hits(cfg, index, search_question, embed=_zero_vectors, pool=len(index["chunks"]))
        else:
            hits = ask.retrieve_hits(cfg, index, search_question)
        # โหมดคำตรงกันไม่มีคะแนน semantic จึงใช้ min_score ไม่ได้
        kept = relevance.relevant_hits(ask.evidence_question(routed, search_question), hits,
                                       0.0 if lexical else cfg["min_score"], current=routed)
        row = {"q": question, "expect_unsure": bool(case.get("expect_unsure")),
               "follow_up": bool(history), "evidence": len(kept), "rank": 0, "cut": False}
        if not row["expect_unsure"]:
            row["rank"] = next((n for n, (_, c) in enumerate(hits, 1) if _is_source(case, c)), 0)
            row["cut"] = bool(row["rank"]) and not any(_is_source(case, c) for _, c in kept)
        rows.append(row)

    answerable = [r for r in rows if not r["expect_unsure"]]
    count = len(answerable) or 1
    summary = {
        "cases": len(rows), "answerable": len(answerable),
        "unsure": len(rows) - len(answerable), "follow_up": sum(r["follow_up"] for r in rows),
        "hit@1": sum(r["rank"] == 1 for r in answerable) / count,
        "hit@5": sum(0 < r["rank"] <= 5 for r in answerable) / count,
        "mrr": sum(1 / r["rank"] for r in answerable if r["rank"]) / count,
        "cut_by_filter": sum(r["cut"] for r in answerable),
        "usable": sum(bool(r["rank"]) and not r["cut"] for r in answerable),
        "unsure_with_evidence": sum(bool(r["evidence"]) for r in rows if r["expect_unsure"]),
    }
    return summary, rows


def main_retrieval():
    import rag_common as rc

    path = Path(__file__).parent / "tests" / "retrieval_questions.json"
    cases = json.loads(path.read_text(encoding="utf-8"))
    try:
        cfg = rc.load_rag_config()
        index = None if "--lexical" in sys.argv else rc.load_index()
        lexical = index is None
        if lexical:
            index = lexical_index(rc.collect_chunks(cfg)[0])
            print("โหมดคำตรงกันอย่างเดียว (ไม่มีดัชนี/Ollama): ตัวเลขนี้ไม่ใช่คุณภาพ semantic และไม่ได้ใช้ min_score")
        elif index["meta"]["embed_model"] != cfg["embed_model"]:
            print("โมเดล embedding ไม่ตรงกับดัชนี กรุณารัน py index.py ใหม่")
            return 2
        else:
            print(f"โหมดดัชนีจริง ({cfg['embed_model']})")
        summary, rows = run_retrieval(cases, cfg, index, lexical)
    except rc.OllamaError as exc:
        print(f"วัดการค้นคืนไม่สำเร็จ: {exc} (ใช้ --lexical เพื่อวัดแบบไม่มี Ollama)")
        return 2
    for r in rows:
        if not r["expect_unsure"] and (not r["rank"] or r["cut"]):
            print(f"✗ {r['q']}: " + ("ตัวกรองตัดแหล่งที่ถูกทิ้ง" if r["cut"] else "ไม่พบแหล่งที่ถูกใน top_k"))
    print(f"\nท่อนทั้งหมด {len(index['chunks'])} | ข้อ {summary['cases']} "
          f"(ตอบได้ {summary['answerable']}, ควรยืนยันไม่ได้ {summary['unsure']}, คำถามต่อ {summary['follow_up']})")
    print(f"hit@1 {summary['hit@1']:.1%} | hit@5 {summary['hit@5']:.1%} | MRR {summary['mrr']:.3f}")
    print(f"ตัวกรองตัดแหล่งที่ถูกทิ้ง {summary['cut_by_filter']} ข้อ | แหล่งที่ถูกผ่านถึงโมเดล "
          f"{summary['usable']}/{summary['answerable']}")
    print(f"ข้อที่ควรยืนยันไม่ได้แต่ยังมีหลักฐานผ่านตัวกรอง {summary['unsure_with_evidence']}/{summary['unsure']}")
    return 0


def main():
    for stream in (sys.stdout, sys.stderr):  # Windows: pipe แบบ cp874 ไม่มี ✓ ✗
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            reconfigure(errors="replace")
    if "--retrieval" in sys.argv:
        sys.exit(main_retrieval())
    if "--rag" in sys.argv:
        sys.exit(run_rag())
    import school_facts
    if school_facts.is_stale():
        print(f"คำเตือน: school_facts.py ตรวจล่าสุด {school_facts.CHECKED_ON} ({school_facts.days_since_checked()} วันแล้ว) ควรทบทวนกับเว็บโรงเรียน")
    results = run()
    bad = [(q, p) for q, p in results if p]
    for q, p in bad:
        print(f"✗ {q}: {'; '.join(p)}")
    if "--show" in sys.argv:
        for q, p in results:
            if not p:
                print(f"✓ {q}")
    passed = len(results) - len(bad)
    percentage = (passed / len(results) * 100) if results else 0.0
    print(f"\nผ่าน {passed}/{len(results)} ข้อ ({percentage:.1f}%)")
    print("หมายเหตุ: คะแนนนี้วัดเฉพาะการตอบเส้นทาง/ข้อเท็จจริงตรง ไม่ใช่ความแม่นของ RAG หรือโมเดล")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

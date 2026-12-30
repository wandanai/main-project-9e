#!/usr/bin/env python3
"""วัดกับโมเดลจริงด้วยคำสั่งเดียว แล้วเขียนรายงานไฟล์เดียว: py report.py

ตรวจ Ollama / โมเดล / ดัชนี แล้ววัดการค้นคืนและ RAG (ชุดเดียวกับ eval.py --retrieval และ --rag)
รายงานอยู่ที่ data/eval_report.md ไม่อ่าน log คำถาม และตัด path ผู้ใช้/อีเมลออก
"""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ANSWER_CHARS = 300
# โฟลเดอร์ผู้ใช้อื่นที่อาจติดมาในข้อความ (ไม่แตะ path ใน URL เช่น https://x/home/)
_OTHER_HOMES = re.compile(r"(?i)(?:\b[a-z]:[\\/]+users|(?<![\w.:/])/(?:users|home))[\\/]+[^\\/\s\"']+")


class Missing(Exception):
    """ยังวัดไม่ได้ ข้อความบอกว่าต้องทำอะไร"""


def _check_ollama(cfg, rc):
    """Ollama เปิดอยู่และมีโมเดลครบ; คืนเลขรุ่น Ollama"""
    import requests

    try:
        tags = requests.get(cfg["ollama_url"] + "/api/tags", timeout=10)
        tags.raise_for_status()
        names = {m["name"] for m in tags.json()["models"]}
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        raise Missing(f"{rc.CONNECT_MSG}\nเปิดโปรแกรม Ollama (หรือรัน: ollama serve) แล้วรัน py report.py อีกครั้ง") from exc
    full = lambda name: name if ":" in name else f"{name}:latest"
    have = {full(n) for n in names}
    wanted = [m for m in (cfg["embed_model"], cfg["chat_model"]) if full(m) not in have]
    if wanted:
        raise Missing("ยังไม่ได้โหลดโมเดล ให้รัน:\n" + "\n".join(f"  ollama pull {m}" for m in wanted))
    try:
        return str(requests.get(cfg["ollama_url"] + "/api/version", timeout=10).json()["version"])
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return "ไม่ทราบ"


def _check_index(cfg, rc):
    rebuild = "ให้รัน:\n  py index.py\nแล้วรัน py report.py อีกครั้ง"
    try:
        index = rc.load_index()
    except rc.OllamaError as exc:
        raise Missing(f"ดัชนีค้นหาเสียหายหรือไม่ครบ {rebuild}") from exc
    if index is None:
        raise Missing(f"ยังไม่มีดัชนีค้นหา {rebuild}")
    if index["meta"]["embed_model"] != cfg["embed_model"]:
        raise Missing(f"ดัชนีสร้างด้วยโมเดล embedding คนละตัว {rebuild}")
    stale = rc.index_staleness(index["meta"], cfg)
    if stale:
        raise Missing(f"{stale}\n{rebuild}")
    return index


def _git(*args):
    try:
        done = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=30, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.strip()


def _commit():
    head = _git("rev-parse", "HEAD")
    if not head:
        return "ไม่ทราบ (ไม่ได้ดาวน์โหลดด้วย git)"
    changed = _git("status", "--porcelain", "--untracked-files=no")
    return head + (" (มีไฟล์ที่แก้ไขและยังไม่ commit)" if changed else "")


def _config_emails():
    try:
        text = (ROOT / "config.json").read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return []
    return re.findall(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", text)


def scrub(text, rc):
    """ข้อความอิสระ (คำตอบ/ข้อผิดพลาด) ต้องไม่มี path ผู้ใช้ อีเมลใน config.json หรือข้อมูลส่วนบุคคล"""
    for folder, label in ((ROOT, "<โปรเจกต์>"), (Path.home(), "<บ้าน>")):
        for form in (str(folder), folder.as_posix()):
            if len(form) > 3:
                text = text.replace(form, label)
    text = _OTHER_HOMES.sub("<บ้าน>", text)
    for email in _config_emails():
        text = text.replace(email, "[อีเมล]")
    return " ".join(rc.redact_sensitive_text(text).split())


def _measure(cfg, index, rc, evaluation):
    cases = json.loads((ROOT / "tests" / "retrieval_questions.json").read_text(encoding="utf-8"))
    print(f"วัดการค้นคืน {len(cases)} ข้อ ...", flush=True)
    retrieval, rows, error = None, [], None
    try:
        retrieval, rows = evaluation.run_retrieval(cases, cfg, index, lexical=False)
    except rc.OllamaError as exc:
        error = str(exc)
        print("วัดการค้นคืนไม่สำเร็จ:", error)
    rag_cases = evaluation.load_rag_cases()
    unseen_cases = evaluation.load_rag_cases(ROOT / "tests" / "rag_questions_unseen.json")
    total = len(rag_cases) + len(unseen_cases)
    print(f"ถามโมเดลจริง {total} ข้อ (อาจใช้เวลาหลายนาที) ...", flush=True)
    rc.warmup(cfg)  # ไม่ให้เวลาโหลดโมเดลปนในเวลาตอบข้อแรก
    results = []
    for number, case in enumerate(rag_cases + unseen_cases, 1):
        result = evaluation.run_rag_case(cfg, index, case)
        result["group"] = case.get("group")
        results.append(result)
        verdict = "ไม่ผ่าน" if result["problems"] else "ผ่าน"
        print(f"  [{number}/{total}] {verdict} {result['seconds']:.1f} วินาที: {result['q']}", flush=True)
    return retrieval, rows, error, results[:len(rag_cases)], results[len(rag_cases):]


def _rag_section(title, results, rc, evaluation):
    lines = ["", title, ""]
    if not results:
        return lines + ["ไม่มีคำถามที่เปิดใช้งาน"]
    s = evaluation.summarize_rag(results)
    modelled = [r["seconds"] for r in results if r["called_model"]]
    lines += [
        f"- ผ่าน {s['passed']}/{s['cases']} ({s['accuracy']:.1%})",
        f"- ตอบว่ายืนยันไม่ได้ {s['unsure']}/{s['cases']} | พบแหล่งที่คาดหวัง {s['sourced']}/{s['cases']}",
        f"- เวลาตอบทุกข้อ: เฉลี่ย {s['mean_seconds']:.1f} วินาที, สูงสุด {s['max_seconds']:.1f} วินาที",
    ]
    if modelled:
        lines.append(f"- เฉพาะข้อที่เรียกโมเดลตอบ ({len(modelled)} ข้อ): "
                     f"เฉลี่ย {sum(modelled) / len(modelled):.1f} วินาที")
    lines += ["", "ข้อที่ล้ม:", ""]
    failed = []
    for r in results:
        if r["problems"]:
            failed.append(f"- {r['q']} ({r['seconds']:.1f} วินาที)")
            failed += [f"  - {scrub(p, rc)}" for p in r["problems"]]
            if r["answer"]:
                failed.append(f"  - คำตอบ: {scrub(r['answer'], rc)[:ANSWER_CHARS]}")
    return lines + (failed or ["- ไม่มี"])


def build_report(cfg, index, rc, evaluation, version, retrieval, rows, error, results, unseen):
    chunks = index["chunks"]
    web = sum(c.get("kind") != "knowledge" for c in chunks)
    lines = [
        "# รายงานการวัดกับโมเดลจริง", "",
        f"- วันที่: {time.strftime('%Y-%m-%d %H:%M')}",
        f"- commit: {_commit()}",
        f"- โมเดลตอบ: {cfg['chat_model']}",
        f"- โมเดล embedding: {cfg['embed_model']}",
        f"- Ollama: {version}",
        f"- ดัชนี: {len(chunks)} ท่อน (หน้าเว็บ {web}, knowledge/ {len(chunks) - web})",
        f"- min_score {cfg['min_score']} | top_k {cfg['top_k']}",
    ]
    if not web:
        lines.append("- หมายเหตุ: ดัชนีไม่มีหน้าเว็บ (ยังไม่ได้ crawl) ตัวเลขนี้วัดจาก knowledge/ อย่างเดียว")
        lines.append("- ถ้าต้องการวัดรวมหน้าเว็บ (ต้องมี config.json) ให้รันตามลำดับ: "
                     "py crawl.py run → py crawl.py clean → py index.py → py report.py")
    lines += ["", "## การค้นคืน", ""]
    if retrieval is None:
        lines.append("วัดไม่สำเร็จ: " + scrub(error or "", rc))
    else:
        lines += [
            f"- ข้อ {retrieval['cases']} (ตอบได้ {retrieval['answerable']}, ควรยืนยันไม่ได้ {retrieval['unsure']})",
            f"- hit@1 {retrieval['hit@1']:.1%} | hit@5 {retrieval['hit@5']:.1%} | MRR {retrieval['mrr']:.3f}",
            f"- แหล่งที่ถูกผ่านถึงโมเดล {retrieval['usable']}/{retrieval['answerable']}",
            f"- ควรยืนยันไม่ได้แต่มีหลักฐานผ่านตัวกรอง {retrieval['unsure_with_evidence']}/{retrieval['unsure']}",
            "", "ข้อที่ล้ม:", "",
        ]
        failed = []
        for r in rows:
            if r["expect_unsure"] and r["evidence"]:
                failed.append(f"- {r['q']}: ควรยืนยันไม่ได้แต่มีหลักฐานผ่าน")
            elif not r["expect_unsure"] and not r["rank"]:
                failed.append(f"- {r['q']}: ไม่พบแหล่งที่ถูกใน top_k")
            elif not r["expect_unsure"] and r["cut"]:
                failed.append(f"- {r['q']}: ตัวกรองตัดแหล่งที่ถูกทิ้ง")
        lines += failed or ["- ไม่มี"]
    lines += _rag_section("## RAG ชุดเดิม (เคยใช้หาจุดแก้แล้ว)", results, rc, evaluation)
    lines += _rag_section("## RAG ชุดใหม่: ข้อตอบตรง (1–4 ไม่ได้วัดโมเดล)",
                          [r for r in unseen if r["group"] == "direct"], rc, evaluation)
    lines += _rag_section("## RAG ชุดใหม่: ข้อที่คาดว่าเรียกโมเดล (5–12)",
                          [r for r in unseen if r["group"] == "model"], rc, evaluation)
    return "\n".join(lines) + "\n"


def run():
    try:
        import eval as evaluation
        import rag_common as rc
    except ImportError as exc:
        raise Missing(f"ขาดไลบรารี {exc.name} ให้รัน:\n  py -m pip install -r requirements.txt") from exc
    try:
        cfg = rc.load_rag_config()
    except rc.OllamaError as exc:
        raise Missing(f"{exc}\nแก้ rag_config.json แล้วรัน py report.py อีกครั้ง") from exc
    version = _check_ollama(cfg, rc)
    index = _check_index(cfg, rc)
    measured = _measure(cfg, index, rc, evaluation)
    text = build_report(cfg, index, rc, evaluation, version, *measured)
    path = rc.DATA / "eval_report.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8-sig")  # -sig: Notepad อ่านภาษาไทยถูก
    print(f"\nเขียนรายงานแล้วที่ data/{path.name} เปิดตรวจก่อนส่งให้ผู้พัฒนา")


def main():
    for stream in (sys.stdout, sys.stderr):  # Windows: console/pipe แบบ cp874 ต้องไม่ล้มเพราะอักขระนอกชุด
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            reconfigure(errors="replace")
    try:
        run()
    except Missing as exc:
        print(f"ยังวัดไม่ได้: {exc}")
        return 2
    except KeyboardInterrupt:
        print("\nยกเลิกการวัด ไม่ได้เขียนรายงาน")
        return 130
    except Exception as exc:  # noqa: BLE001 - เจ้าของเครื่องต้องได้ข้อความ ไม่ใช่ traceback
        print(f"วัดไม่สำเร็จ ({exc.__class__.__name__}) กรุณาแจ้งผู้พัฒนาพร้อมข้อความนี้")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

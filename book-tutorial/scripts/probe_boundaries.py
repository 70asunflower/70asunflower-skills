# -*- coding: utf-8 -*-
"""Boundary probe: locate each planned leaf's first/last section heading page.

Usage:
    python probe_boundaries.py [--work DIR] [--window 3] [--write] [--verbose]

Reads <work>/book.json (page_offset), <work>/plan.json and <work>/chapters/full.txt.
For each doc in plan:
  * probe patterns default to section numbers parsed from doc["num"] (e.g. "1.1-1.2" -> 1.1, 1.2),
    matched at a line start; or use doc["probe"] = ["regex", ...] when titles/numbers differ.
  * heading pages are searched within the planned PDF window +/- window pages.
  * status OK / CHECK / WARN is printed; --write stores doc["probe_result"] into plan.json.

This script only diagnoses drift; adjust p1/p2 (textbook pages) in plan.json by hand after checking.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from pagemap import to_pdf, to_printed  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

PAGE_RE = re.compile(r"\n?<<<PDFPAGE (\d+)>>>\n")


def load_pages(work):
    path = os.path.join(work, "chapters", "full.txt")
    if not os.path.isfile(path):
        raise SystemExit("找不到 %s，请先运行 split_pdf.py" % path)
    parts = PAGE_RE.split(open(path, encoding="utf-8").read())
    return {int(parts[i]): parts[i + 1] for i in range(1, len(parts), 2)}


def doc_patterns(doc):
    explicit = doc.get("probe")
    if isinstance(explicit, str):
        explicit = [explicit]
    if explicit:
        return [(p, re.compile(p, re.MULTILINE)) for p in explicit]
    nums = re.findall(r"\d+(?:\.\d+)+[a-z]?", str(doc.get("num", "")))
    # de-dup keep order
    nums = list(dict.fromkeys(nums))
    out = []
    for n in nums:
        out.append((n, re.compile(r"^[ \t]*" + re.escape(n) + r"(?=[\s.:：]|$)", re.MULTILINE)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="work")
    ap.add_argument("--window", type=int, default=3, help="pages searched before/after planned range")
    ap.add_argument("--write", action="store_true", help="write probe_result back to plan.json")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()

    work = os.path.abspath(args.work)
    book = json.load(open(os.path.join(work, "book.json"), encoding="utf-8"))
    offset = int(book.get("page_offset", 0))
    plan_path = os.path.join(work, "plan.json")
    plan = json.load(open(plan_path, encoding="utf-8"))
    pages = load_pages(work)
    max_pdf = max(pages) if pages else 0
    toc = []
    toc_path = os.path.join(work, "chapters", "toc.json")
    if os.path.isfile(toc_path):
        toc = json.load(open(toc_path, encoding="utf-8")) or []

    ok = check = warn = 0
    for entry in plan:
        container = entry.get("container", "")
        for doc in entry.get("docs", []):
            key = doc.get("key", "")
            p1, p2 = int(doc.get("p1", 0)), int(doc.get("p2", 0))
            if not p1 or not p2:
                print("[SKIP] %-7s 缺少 p1/p2" % key)
                warn += 1
                continue
            pdf_start, pdf_end = to_pdf(book, p1), to_pdf(book, p2)
            lo = max(1, pdf_start - args.window)
            hi = min(max_pdf, pdf_end + args.window) if max_pdf else pdf_end + args.window
            pats = doc_patterns(doc)
            if not pats:
                print("[WARN] %-7s 无法从 num=%r 提取节号；请给 doc.probe（正则列表）" % (key, doc.get("num")))
                warn += 1
                continue
            found = []
            for label, pat in pats:
                hit = None
                for pg in range(lo, hi + 1):
                    if pat.search(pages.get(pg, "")):
                        hit = pg
                        break
                found.append((label, hit))
            start_label, start_pg = found[0]
            end_label, end_pg = found[-1]
            if start_pg is None or end_pg is None:
                missing = [l for l, p in found if p is None]
                hint = ""
                near = [e for e in toc if e.get("level", 1) >= 2 and lo <= int(e.get("pdf_page", 0)) <= hi][:3]
                if near:
                    hint = "｜TOC 候选: " + "; ".join("%s@p%d" % (e["title"][:36], e["pdf_page"]) for e in near)
                print("[WARN] %-7s 未在 PDF p%d–%d 找到标题 %s（可在 plan 填 doc.probe 正则，直接抄正文/目录标题）%s"
                      % (key, lo, hi, ",".join(missing), hint))
                warn += 1
                if args.write:
                    doc["probe_result"] = {"status": "warn", "missing": missing, "pdf_window": [lo, hi]}
                continue
            issues = []
            if not (pdf_start <= start_pg <= pdf_start + 1):
                issues.append("start PDF p%d vs planned p%d" % (start_pg, pdf_start))
            if not (pdf_start <= end_pg <= pdf_end):
                issues.append("end PDF p%d vs planned p%d–p%d" % (end_pg, pdf_start, pdf_end))
            status = "CHECK" if issues else "OK"
            if status == "OK":
                ok += 1
            else:
                check += 1
            tail = ("  <-- " + "; ".join(issues)) if issues else ""
            print("[%s] %-7s %s｜首节 %s @PDF p%d（教材 p%d）｜末节 %s @PDF p%d（教材 p%d）｜计划 PDF p%d–%d%s"
                  % (status, key, container, start_label, start_pg, to_printed(book, start_pg),
                     end_label, end_pg, to_printed(book, end_pg), pdf_start, pdf_end, tail))
            if args.verbose and issues:
                print("       提示：用 excerpt.py %d %d 查看边界页，确认后手动改 plan.json 的 p1/p2。"
                      % (p1 - 1, p2 + 1))
            if args.write:
                doc["probe_result"] = {
                    "status": status.lower(),
                    "start_label": start_label, "start_pdf": start_pg,
                    "end_label": end_label, "end_pdf": end_pg,
                    "planned_pdf": [pdf_start, pdf_end],
                    "issues": issues,
                }
    print("summary: ok=%d check=%d warn=%d" % (ok, check, warn))
    if args.write:
        tmp = plan_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(plan, f, ensure_ascii=False, indent=1)
        os.replace(tmp, plan_path)
        print("wrote probe_result to", plan_path)


if __name__ == "__main__":
    main()
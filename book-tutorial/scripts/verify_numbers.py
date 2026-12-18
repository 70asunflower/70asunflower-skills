# -*- coding: utf-8 -*-
"""Programmatic numeric-claim check: leaf docs vs textbook source pages.

Usage:
    python verify_numbers.py [--work DIR] [--json report.json] [--window 1]
                             [--show-docs 15] [--per-doc 12]

Reads <work>/book.json (page_offset, optional units_extra), plan.json, docs/<key>.md,
and chapters/full.txt. For each doc, source = pages of its planned range (p1..p2,
or actual_p1/actual_p2 if present) +/- window PDF pages, normalized (no spaces,
commas removed, x/× unified).

Classification of each distinct number+unit token in the doc body (excluding 核实记录):
  strict : normalized token appears verbatim in the source window
  weak   : for ratios (×/倍/%) the bare numeric core appears in source (rounding/qualifier variance)
  miss   : everything else -> goes to a manual adjudication list

IMPORTANT: a miss is NOT automatically an error. Derived arithmetic in worked examples or
the book's own simplified/rounded figures legitimately fail a literal match. Adjudicate
each miss as: 原文命中(归一化) / 派生计算 / 原书简化口径 / 已改 / 标缺口.

Exit code is 0 even with misses (this script is a triage list, not a gate).
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from pagemap import to_pdf  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

PAGE_RE = re.compile(r"\n?<<<PDFPAGE (\d+)>>>\n")
DEFAULT_UNITS = (
    r"(?:TB/s|GB/s|MB/s|KB/s|Gb/s|Gbps|TFLOPS|PFLOPS|EFLOPS|FLOPS|GB|MB|KB|TB|"
    r"ms|µs|μs|us|ns|°C|GHz|MHz|W|kW|V|A|nm|%|×|倍|bit|字节|堆栈|线程|核|卡|张|颗|层|个|万|亿|台|节点|步)"
)


def norm(s):
    s = s.replace(",", "").replace("，", "").lower()
    for a, b in (("×", "x"), ("µ", "u"), ("μ", "u"), ("–", "-"), ("—", "-"), ("−", "-")):
        s = s.replace(a, b)
    return re.sub(r"\s+", "", s)


def load_pages(work):
    path = os.path.join(work, "chapters", "full.txt")
    if not os.path.isfile(path):
        raise SystemExit("找不到 %s，请先运行 split_pdf.py" % path)
    parts = PAGE_RE.split(open(path, encoding="utf-8").read())
    return {int(parts[i]): parts[i + 1] for i in range(1, len(parts), 2)}


def strip_tail(text):
    # drop the 核实记录 block so self-referential numbers are not counted
    text = re.split(r"(?m)^\s*核实记录[:：]", text)[0]
    return text.split("核实记录：")[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="work")
    ap.add_argument("--json", help="write structured report to this path")
    ap.add_argument("--window", type=int, default=1, help="extra PDF pages on each side of the range")
    ap.add_argument("--show-docs", type=int, default=15)
    ap.add_argument("--per-doc", type=int, default=12)
    args = ap.parse_args()

    work = os.path.abspath(args.work)
    book = json.load(open(os.path.join(work, "book.json"), encoding="utf-8"))
    offset = int(book.get("page_offset", 0))
    plan = json.load(open(os.path.join(work, "plan.json"), encoding="utf-8"))
    pages = load_pages(work)
    max_pdf = max(pages) if pages else 0

    extra = book.get("units_extra") or []
    units = DEFAULT_UNITS
    if extra:
        units = "(?:" + "|".join(re.escape(u) for u in extra) + "|" + units[3:]
    unit_pat = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s?(" + units + ")", re.I)
    big_pat = re.compile(r"\d{1,3}(?:,\d{3})+")
    # Chinese measure words / scale words: report separately, not counted as factual claims
    QUANT = {"个", "张", "颗", "步", "节点", "核", "线程", "卡", "台", "层",
             "位", "次", "条", "块", "行", "字", "万", "亿"}

    stats, missing_docs = [], []
    for e in plan:
        for d in e.get("docs", []):
            key = d["key"]
            md_path = os.path.join(work, "docs", key + ".md")
            if not os.path.isfile(md_path):
                missing_docs.append(key)
                continue
            text = open(md_path, encoding="utf-8").read()
            body = strip_tail(text)
            p1 = int(d.get("actual_p1") or d.get("p1") or 0)
            p2 = int(d.get("actual_p2") or d.get("p2") or 0)
            lo = max(1, to_pdf(book, p1) - args.window)
            hi = min(max_pdf, to_pdf(book, p2) + args.window) if max_pdf else to_pdf(book, p2) + args.window
            source = norm(" ".join(pages.get(pg, "") for pg in range(lo, hi + 1)))
            pairs = [(m.group(0).strip(), m.group(2)) for m in unit_pat.finditer(body)]
            pairs += [(m.group(0).strip(), "") for m in big_pat.finditer(body)]
            seen = set()
            uniq = []
            for tok, unit in pairs:
                if tok in seen:
                    continue
                seen.add(tok)
                uniq.append((tok, norm(unit) in QUANT))
            claims = [(tok, is_q) for tok, is_q in uniq if not is_q]
            quant = sum(1 for _, is_q in uniq if is_q)
            strict, weak, miss = 0, 0, []
            for tok, _ in claims:
                n = norm(tok)
                if n in source:
                    strict += 1
                    continue
                num = re.sub(r"[^\d.]", "", n)
                is_ratio = n.endswith(("倍", "%", "x"))
                if is_ratio and num and num in source:
                    weak += 1
                    continue
                miss.append(tok)
            stats.append({"key": key, "claims": len(claims), "strict": strict,
                          "weak": weak, "miss": miss, "miss_count": len(miss),
                          "quant_tokens": quant, "pdf_range": [lo, hi]})

    total = sum(s["claims"] for s in stats)
    H = sum(s["strict"] for s in stats)
    W = sum(s["weak"] for s in stats)
    M = sum(s["miss_count"] for s in stats)
    Q = sum(s["quant_tokens"] for s in stats)
    rate = 100.0 * (H + W) / max(1, total)
    print("docs %d (missing files %d), claims %d, strict_hit %d, weak_hit %d, miss %d, hit_rate %.1f%%"
          % (len(stats), len(missing_docs), total, H, W, M, rate))
    print("quant_tokens %d (个/张/颗/节点/线程/万/亿 等量词，单独计数、不纳入 miss)" % Q)
    if missing_docs:
        print("missing docs:", ", ".join(missing_docs[:20]))
    print("NOTE: strict+weak=%.1f%% 是自动命中；miss 只是待裁定清单，需逐条判断："
          "原文命中(归一化)/派生计算/原书简化口径/已改/标缺口。" % rate)
    with_miss = sorted([s for s in stats if s["miss"]], key=lambda s: -len(s["miss"]))
    print("docs with miss: %d" % len(with_miss))
    for s in with_miss[:args.show_docs]:
        print(" ", s["key"], len(s["miss"]), s["miss"][:args.per_doc])
    if args.json:
        report = {
            "docs": len(stats), "claims": total, "strict_hit": H, "weak_hit": W, "miss": M,
            "quant_tokens": Q, "hit_rate_pct": round(rate, 1),
            "note": "miss 为待人工裁定清单，非自动错误",
            "details": [{k: (v[:200] if k == "miss" else v) for k, v in s.items()} for s in stats],
        }
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=1)
        print("wrote", args.json)


if __name__ == "__main__":
    main()
# -*- coding: utf-8 -*-
"""Print source text for a textbook page range, or locate a regex in the PDF.

Usage:
    python excerpt.py <p1> <p2> [--work DIR] [--pdf-pages] [--max N]
    python excerpt.py --find "regex" [--work DIR] [--ignore-case] [--limit N]

``p1`` / ``p2`` are textbook (printed) pages by default; ``book.json`` supplies
``page_offset`` so that ``pdf_page = textbook_page + page_offset``.
``--pdf-pages`` treats the arguments as PDF pages instead.

Inputs: <work>/book.json and <work>/chapters/full.txt (from split_pdf.py).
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


def load_work(work):
    work = os.path.abspath(work)
    book_path = os.path.join(work, "book.json")
    book = {}
    if os.path.isfile(book_path):
        with open(book_path, encoding="utf-8") as f:
            book = json.load(f)
    full_path = os.path.join(work, "chapters", "full.txt")
    if not os.path.isfile(full_path):
        raise SystemExit("找不到 %s，请先运行 split_pdf.py" % full_path)
    raw = open(full_path, encoding="utf-8").read()
    parts = PAGE_RE.split(raw)
    pages = {}
    for i in range(1, len(parts), 2):
        pages[int(parts[i])] = parts[i + 1]
    offset = int(book.get("page_offset", 0))
    return work, book, pages, offset


def cmd_range(args, book, pages, offset):
    out = []
    for page in range(args.p1, args.p2 + 1):
        pdf_page = page if args.pdf_pages else to_pdf(book, page)
        label = page
        out.append("\n<<<p%d>>>\n%s" % (label, pages.get(pdf_page, "")))
    text = "".join(out)
    if args.max and len(text) > args.max:
        text = text[:args.max] + "\n...[truncated]"
    sys.stdout.write(text)
    if not text.strip():
        sys.stderr.write("\n[excerpt] 该范围没有文本；检查 page_offset 或使用 --pdf-pages。\n")


def cmd_find(args, book, pages, offset):
    flags = re.MULTILINE | (re.I if args.ignore_case else 0)
    try:
        pat = re.compile(args.find, flags)
    except re.error as exc:
        raise SystemExit("正则无效: %s" % exc)
    hits = 0
    for pdf_page in sorted(pages):
        text = pages[pdf_page]
        m = pat.search(text)
        if not m:
            continue
        hits += 1
        line = ""
        for ln in text[max(0, m.start() - 120):m.end() + 80].splitlines():
            if pat.search(ln):
                line = ln.strip()
                break
        book_page = to_printed(book, pdf_page)
        sys.stdout.write("PDF p%-4d | 教材 p%-4d | %s\n" % (pdf_page, book_page, line[:120]))
        if hits >= args.limit:
            sys.stdout.write("...（达到 --limit %d，先显示前 %d 条）\n" % (args.limit, args.limit))
            break
    sys.stdout.write("hits: %d page(s)\n" % hits)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("p1", nargs="?", type=int)
    ap.add_argument("p2", nargs="?", type=int)
    ap.add_argument("--work", default="work")
    ap.add_argument("--pdf-pages", action="store_true")
    ap.add_argument("--max", type=int, default=0)
    ap.add_argument("--find", help="regex searched per PDF page; prints PDF/教材 page numbers")
    ap.add_argument("--ignore-case", action="store_true")
    ap.add_argument("--limit", type=int, default=80)
    args = ap.parse_args()
    work, book, pages, offset = load_work(args.work)
    if args.find:
        cmd_find(args, book, pages, offset)
        return
    if args.p1 is None or args.p2 is None:
        ap.error("给 <p1> <p2>，或使用 --find <regex>")
    cmd_range(args, book, pages, offset)


if __name__ == "__main__":
    main()
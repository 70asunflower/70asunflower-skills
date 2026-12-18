# -*- coding: utf-8 -*-
"""Extract a PDF into page-marked text + outline for the book-tutorial workflow.

Usage:
    python split_pdf.py <pdf> <work_dir> [--start N] [--end N]

Outputs:
    <work_dir>/chapters/full.txt    pages separated by lines ``<<<PDFPAGE N>>>`` (1-based)
    <work_dir>/chapters/toc.json   [{"level":1,"title":"...","pdf_page":12}, ...]

Requires PyMuPDF (``pip install pymupdf``). Read-only on the source PDF.
"""
import argparse
import json
import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("work_dir")
    ap.add_argument("--start", type=int, default=1, help="first PDF page, 1-based inclusive")
    ap.add_argument("--end", type=int, default=0, help="last PDF page, 1-based inclusive (default: last)")
    args = ap.parse_args()

    try:
        import pymupdf as fitz  # PyMuPDF >= 1.24
    except ImportError:
        try:
            import fitz  # older PyMuPDF
        except ImportError:
            raise SystemExit("缺少 PyMuPDF：请先 pip install pymupdf")

    doc = fitz.open(args.pdf)
    total = doc.page_count
    start = max(1, args.start)
    end = min(total, args.end or total)
    if start > end:
        raise SystemExit("页码范围无效: start=%d end=%d (PDF 共 %d 页)" % (start, end, total))

    chap_dir = os.path.join(args.work_dir, "chapters")
    os.makedirs(chap_dir, exist_ok=True)
    out_path = os.path.join(chap_dir, "full.txt")
    chunks = []
    for pno in range(start, end + 1):
        text = doc.load_page(pno - 1).get_text("text") or ""
        chunks.append("\n<<<PDFPAGE %d>>>\n%s" % (pno, text.strip()))
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("".join(chunks).lstrip("\n"))

    toc_rows = []
    for item in doc.get_toc(simple=True) or []:
        level, title, page = item[0], item[1], item[2]
        toc_rows.append({"level": level, "title": title, "pdf_page": page})
    toc_path = os.path.join(chap_dir, "toc.json")
    with open(toc_path, "w", encoding="utf-8") as f:
        json.dump(toc_rows, f, ensure_ascii=False, indent=1)

    print("PDF pages: %d (extracted %d-%d)" % (total, start, end))
    print("text :", out_path, "(%.1f KB)" % (os.path.getsize(out_path) / 1024.0))
    print("toc  :", toc_path, "(%d entries)" % len(toc_rows))
    doc.close()


if __name__ == "__main__":
    main()
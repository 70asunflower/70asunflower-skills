#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert_figures.py
Render vector PDF figures to high-DPI PNG previews.

Single-page PDF -> <name>.png
Multi-page PDF  -> <name>_p1.png, <name>_p2.png, ...
"""

import os
import sys
import argparse

try:
    import pymupdf
except ImportError:
    print("[ERROR] PyMuPDF is not installed. Please run `pip install pymupdf`.")
    sys.exit(1)


def convert_pdf(pdf_path, dpi=300):
    if not os.path.exists(pdf_path):
        print(f"[ERROR] Source PDF not found: {pdf_path}")
        return False
    doc = pymupdf.open(pdf_path)
    base = os.path.splitext(pdf_path)[0]
    try:
        for index, page in enumerate(doc, start=1):
            suffix = "" if doc.page_count == 1 else f"_p{index}"
            png_path = f"{base}{suffix}.png"
            pix = page.get_pixmap(dpi=dpi)
            pix.save(png_path)
            print(f"[OK] {pdf_path} page {index}/{doc.page_count} -> {png_path} "
                  f"({pix.width}x{pix.height} px @ {dpi} DPI)")
    finally:
        doc.close()
    return True


def main():
    parser = argparse.ArgumentParser(
        description="Render PDF vector figures to PNG previews at the given DPI."
    )
    parser.add_argument("pdf_files", nargs="*", default=[], help="Input PDF file paths")
    parser.add_argument("-d", "--dir", "--input-dir", default=None, help="Directory containing PDF figures")
    parser.add_argument("--dpi", type=int, default=300, help="Output DPI resolution (default: 300)")
    args = parser.parse_args()

    files = list(args.pdf_files)
    if args.dir:
        if os.path.isdir(args.dir):
            files.extend(
                os.path.join(args.dir, name)
                for name in sorted(os.listdir(args.dir))
                if name.lower().endswith(".pdf")
            )
        else:
            print(f"[ERROR] Directory not found: {args.dir}")
            return 2

    if not files:
        parser.print_help()
        return 2

    ok = all(convert_pdf(pdf, dpi=args.dpi) for pdf in files)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
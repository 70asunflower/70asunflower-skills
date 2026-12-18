# -*- coding: utf-8 -*-
"""Printed (textbook) page <-> PDF page mapping.

``book.json`` normally gives a constant ``page_offset`` (pdf = printed + offset).
Some PDFs drop blank pages at chapter breaks, so the offset shifts by a page or
two across the book. When ``book.json`` carries ``page_map`` — a list of
``[printed_start, pdf_start]`` anchors sorted by printed page — the mapping is
piecewise-linear between anchors and ``page_offset`` is ignored.
"""


def _anchors(book):
    pm = (book or {}).get("page_map")
    if not pm:
        return None
    anchors = []
    for a in pm:
        if isinstance(a, dict):
            anchors.append((int(a["printed"]), int(a["pdf"])))
        else:
            anchors.append((int(a[0]), int(a[1])))
    anchors.sort()
    return anchors or None


def to_pdf(book, printed):
    """Printed (textbook) page -> PDF page (1-based)."""
    anchors = _anchors(book)
    printed = int(printed)
    if not anchors:
        return printed + int((book or {}).get("page_offset", 0))
    base_p, base_pdf = anchors[0]
    for p, pdf in anchors:
        if p <= printed:
            base_p, base_pdf = p, pdf
        else:
            break
    return printed + (base_pdf - base_p)


def to_printed(book, pdf_page):
    """PDF page -> printed (textbook) page."""
    anchors = _anchors(book)
    pdf_page = int(pdf_page)
    if not anchors:
        return pdf_page - int((book or {}).get("page_offset", 0))
    base_p, base_pdf = anchors[0]
    for p, pdf in anchors:
        if pdf <= pdf_page:
            base_p, base_pdf = p, pdf
        else:
            break
    return pdf_page - (base_pdf - base_p)

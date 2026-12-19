#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""精读教程配图：列图注候选 / 按图注裁出原文图 / 上传单张图片到思源 assets。

用法：
    python figures.py --work work --list 54 56
    python figures.py --work work --get "图\\s*4-14" --key c04d1
    python figures.py --work work --get "图 4-14" --page 54 --rect 90,519,544,915
    python figures.py --work work --upload work/figures/c04d1_fig4-14.jpg

数据源（book.json 的 pdf / pages_dir，可用 --pdf / --pages-dir 覆盖）：
    pages_dir  解析版 pages 目录（PaddleOCR-VL：pages/pNNNN/imgs + blocks.jsonl）→ 直接取裁图
    pdf        数字版 PDF（有文本层）→ 按图注文字定位，裁图注上方的图区并渲染 PNG
    --page N --rect x0,y0,x1,y1   PDF 坐标（pt）手工框选；--pdf-pages 时页码按 PDF 页算

产出：work/figures/<key>_fig<X-Y>.jpg|png，并打印一行 markdown 图注片段（需人工核对后再写进 docs/）。
"""
import argparse
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from pagemap import to_pdf, to_printed  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

CAP_HEAD_RE = re.compile(r"^\s*(图|Fig(?:ure)?\.?)\s*[0-9]")
FIG_NO_RE = re.compile(r"(?:图|Fig(?:ure)?\.?)\s*([0-9A-Za-z]+[-–—.][0-9]+)")


def figure_no(text):
    m = FIG_NO_RE.search(text or "")
    return m.group(1).replace("–", "-").replace("—", "-") if m else None


def load_book(work):
    p = os.path.join(work, "book.json")
    if os.path.isfile(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return {}


def resolve_path(work, val):
    if not val:
        return ""
    return val if os.path.isabs(val) else os.path.join(work, val)


# ---------------------------------------------------------------- 解析版 backend

def find_blocks_jsonl(pages_dir):
    for cand in (os.path.join(pages_dir, "blocks.jsonl"),
                 os.path.join(os.path.dirname(os.path.abspath(pages_dir)), "blocks.jsonl")):
        if os.path.isfile(cand):
            return cand
    return None


def load_blocks(pages_dir):
    p = find_blocks_jsonl(pages_dir)
    if not p:
        return []
    rows = []
    with open(p, encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if not ln:
                continue
            try:
                rows.append(json.loads(ln))
            except ValueError:
                pass
    return rows


def _bbox(b):
    bb = b.get("bbox") or []
    return [float(x) for x in bb[:4]] if len(bb) >= 4 else [0.0, 0.0, 0.0, 0.0]


def _gap(a, b):
    ax0, ay0, ax1, ay1 = _bbox(a)
    bx0, by0, bx1, by1 = _bbox(b)
    dy = max(0.0, ay0 - by1, by0 - ay1)
    dx = max(0.0, ax0 - bx1, bx0 - ax1)
    return dy + 0.25 * dx


def nearest_figure_block(page_blocks, title_blk):
    cands = [b for b in page_blocks if b.get("label") in ("image", "chart")]
    if not cands:
        return None
    return min(cands, key=lambda b: _gap(title_blk, b))


def img_file_for(pages_dir, page, blk):
    if not blk:
        return None
    x0, y0, x1, y1 = [int(round(v)) for v in _bbox(blk)]
    label = blk.get("label") or "image"
    d = os.path.join(pages_dir, "p%04d" % int(page), "imgs")
    if not os.path.isdir(d):
        return None
    stem = "img_in_%s_box_%d_%d_%d_%d" % (label, x0, y0, x1, y1)
    for ext in (".jpg", ".jpeg", ".png", ".webp"):
        p = os.path.join(d, stem + ext)
        if os.path.isfile(p):
            return p
    for name in sorted(os.listdir(d)):
        if name.startswith("img_in_") and all(str(v) in name for v in (x0, y0, x1, y1)):
            return os.path.join(d, name)
    return None


def list_parsed(rows, pages_dir, pdf_lo, pdf_hi, book):
    by_page = {}
    for r in rows:
        try:
            pg = int(r.get("page"))
        except (TypeError, ValueError):
            continue
        if pdf_lo <= pg <= pdf_hi:
            by_page.setdefault(pg, []).append(r)
    hits = 0
    for pg in sorted(by_page):
        pb = by_page[pg]
        titles = [b for b in pb if b.get("label") == "figure_title"
                  and CAP_HEAD_RE.match((b.get("content") or "").strip())]
        for t in titles:
            fig = nearest_figure_block(pb, t)
            f = img_file_for(pages_dir, pg, fig)
            cap = re.sub(r"\s+", " ", (t.get("content") or "").strip())[:64]
            tail = os.path.basename(f) if f else "(未找到图块，用 --page --rect 手工裁)"
            print("教材 p%-4d | PDF p%-4d | %s | %s" % (to_printed(book, pg), pg, cap, tail))
            hits += 1
    print("hits: %d figure caption(s)" % hits)
    return hits


# ---------------------------------------------------------------- PDF backend

def load_pdf(path):
    try:
        import pymupdf as fitz
    except ImportError:
        try:
            import fitz
        except ImportError:
            raise SystemExit("缺少 PyMuPDF：请先 pip install pymupdf")
    return fitz, fitz.open(path)


def page_lines(page):
    out = []
    for b in page.get_text("dict").get("blocks", []):
        if b.get("type") != 0:
            continue
        for l in b.get("lines", []):
            txt = "".join(s.get("text", "") for s in l.get("spans", [])).strip()
            if txt:
                out.append(txt)
    return out


def list_pdf(doc, pdf_lo, pdf_hi, book):
    hits, chars = 0, 0
    for pdf_page in range(max(1, pdf_lo), min(doc.page_count, pdf_hi) + 1):
        page = doc.load_page(pdf_page - 1)
        chars += len((page.get_text("text") or "").strip())
        for txt in page_lines(page):
            if CAP_HEAD_RE.match(txt):
                print("教材 p%-4d | PDF p%-4d | %s"
                      % (to_printed(book, pdf_page), pdf_page, re.sub(r"\s+", " ", txt)[:64]))
                hits += 1
    if chars < 200:
        print("提示：这几页几乎没有文本层（扫描版 PDF）——改用解析版 pages_dir，或 --page N --rect x0,y0,x1,y1 手工框选")
    print("hits: %d caption(s)" % hits)
    return hits


def figure_clip(fitz, page, cap, max_h=440.0):
    """图注 cap 上方的图区：图片/矢量块的并集；找不到就用上一段正文块的底边当上沿。"""
    pr = page.rect
    rects = []
    try:
        for info in page.get_image_info():
            r = fitz.Rect(info["bbox"])
            if r.width > 24 and r.height > 24:
                rects.append(r)
    except Exception:
        pass
    try:
        for dr in page.get_drawings():
            r = fitz.Rect(dr["rect"])
            if r.width > 24 and r.height > 24:
                rects.append(r)
    except Exception:
        pass
    band_top = max(pr.y0, cap.y0 - max_h)
    cand = [r for r in rects if r.y1 <= cap.y0 + 4 and r.y0 >= band_top
            and r.x1 > cap.x0 - 60 and r.x0 < cap.x1 + 60]
    if cand:
        u = fitz.Rect(cand[0])
        for r in cand[1:]:
            u |= r
        u = fitz.Rect(u.x0 - 4, u.y0 - 4, u.x1 + 4, u.y1 + 4) & pr
        if u.width > 24 and u.height > 24:
            return u
    blocks = [fitz.Rect(b[:4]) for b in page.get_text("blocks") if len(b) > 6 and b[6] == 0]
    above = [b for b in blocks if b.y1 <= cap.y0 - 2]
    top = max([b.y1 for b in above], default=band_top)
    xs0 = [b.x0 for b in blocks if b.width > 40]
    xs1 = [b.x1 for b in blocks if b.width > 40]
    x0 = min(xs0) if xs0 else pr.x0 + 30
    x1 = max(xs1) if xs1 else pr.x1 - 30
    u = fitz.Rect(x0 - 2, top + 2, x1 + 2, cap.y0 - 2) & pr
    if u.height < 24:
        u = fitz.Rect(pr.x0 + 30, band_top, pr.x1 - 30, cap.y0 - 2)
    return u


# ---------------------------------------------------------------- shared

def out_path(work, key, num, ext):
    d = os.path.join(work, "figures")
    os.makedirs(d, exist_ok=True)
    stem = ("%s_fig%s" % (key, num)) if key else ("fig%s" % num)
    stem = re.sub(r"[^0-9A-Za-z_\-.]+", "_", stem)
    return os.path.join(d, stem + ext)


def emit(cap, tp, out, args, note=""):
    num = figure_no(cap) or figure_no(args.get or "") or "X-Y"
    base = os.path.basename(out)
    print("saved: %s%s" % (out, (" (%s)" % note) if note else ""))
    if cap:
        print("![%s（教材 p%s）](figures/%s)" % (cap, tp if tp is not None else "N", base))
    else:
        print("![图 %s 原书图注（教材 p%s）](figures/%s)   ← 把图注补全" % (num, tp if tp is not None else "N", base))


def get_parsed(rows, pages_dir, work, pat, args, book):
    hits = [r for r in rows if r.get("label") == "figure_title" and pat.search(r.get("content") or "")]
    if not hits:
        return False
    hits.sort(key=lambda r: (r.get("page") or 0, r.get("block_id") or 0))
    t = hits[0]
    pg = int(t.get("page") or 0)
    pb = [r for r in rows if r.get("page") == pg]
    f = img_file_for(pages_dir, pg, nearest_figure_block(pb, t))
    if not f:
        print("找到图注但该页没有可用裁图：page %d「%s」" % (pg, (t.get("content") or "")[:50]))
        return False
    cap = re.sub(r"\s+", " ", (t.get("content") or "").strip())
    ext = os.path.splitext(f)[1].lower() or ".jpg"
    out = out_path(work, args.key, figure_no(cap) or "x", ext)
    shutil.copyfile(f, out)
    emit(cap, to_printed(book, pg), out, args)
    return True


def get_pdf(fitz, doc, work, pat, args, book):
    if args.rect:
        if args.page is None:
            raise SystemExit("--rect 需要配 --page（教材页；加了 --pdf-pages 则是 PDF 页）")
        pdf_page = args.page if args.pdf_pages else to_pdf(book, args.page)
        if not (1 <= pdf_page <= doc.page_count):
            raise SystemExit("页码超出范围：PDF 共 %d 页" % doc.page_count)
        page = doc.load_page(pdf_page - 1)
        clip = fitz.Rect(*args.rect) & page.rect
        num = figure_no(args.get or "") or "X-Y"
        out = out_path(work, args.key, num, ".png")
        pix = page.get_pixmap(clip=clip, matrix=fitz.Matrix(args.zoom, args.zoom))
        pix.save(out)
        emit(args.caption or "", args.page, out, args, note="%dx%d px" % (pix.width, pix.height))
        return True
    cands = []
    for pno in range(doc.page_count):
        page = doc.load_page(pno)
        for b in page.get_text("dict").get("blocks", []):
            if b.get("type") != 0:
                continue
            text = "\n".join("".join(s["text"] for s in l.get("spans", []))
                             for l in b.get("lines", [])).strip()
            if text and CAP_HEAD_RE.match(text) and pat.search(text):
                cands.append((pno, page, fitz.Rect(b["bbox"]), re.sub(r"\s+", " ", text)))
    if not cands:
        return False
    pno, page, cap, text = cands[0]
    clip = figure_clip(fitz, page, cap)
    num = figure_no(text) or figure_no(args.get or "") or "x"
    out = out_path(work, args.key, num, ".png")
    pix = page.get_pixmap(clip=clip, matrix=fitz.Matrix(args.zoom, args.zoom))
    pix.save(out)
    emit(text, to_printed(book, pno + 1), out, args, note="%dx%d px" % (pix.width, pix.height))
    return True


def cmd_upload(path):
    from siyuan_conn import load_kernel, upload_asset
    if not os.path.isfile(path):
        raise SystemExit("找不到文件：%s" % path)
    base, token, _ = load_kernel()
    print(upload_asset(base, token, path))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="work")
    ap.add_argument("--list", nargs=2, type=int, metavar=("P1", "P2"), help="列教材页 P1–P2 的图注候选")
    ap.add_argument("--get", metavar="REGEX", help="按图注文字（正则）裁出图片")
    ap.add_argument("--key", help="篇 key（如 c04d1），用于输出文件名 figures/<key>_figX-Y")
    ap.add_argument("--page", type=int, help="配合 --rect：教材页（加 --pdf-pages 则为 PDF 页）")
    ap.add_argument("--rect", help="手工框选图区（PDF pt）：x0,y0,x1,y1")
    ap.add_argument("--caption", help="配合 --rect：图注文字（写进打印的 markdown 片段）")
    ap.add_argument("--zoom", type=float, default=2.2, help="PDF 渲染放大倍数（默认 2.2）")
    ap.add_argument("--pdf-pages", action="store_true", help="--list/--page 的页码按 PDF 页算")
    ap.add_argument("--pdf", help="覆盖 book.json 的 pdf 路径")
    ap.add_argument("--pages-dir", help="覆盖 book.json 的 pages_dir 路径")
    ap.add_argument("--source", choices=("auto", "pages", "pdf"), default="auto")
    ap.add_argument("--upload", help="上传单张图片到思源 assets，打印 assets/… 链接")
    args = ap.parse_args()

    if args.upload:
        return cmd_upload(args.upload)
    if args.rect:
        try:
            args.rect = [float(x) for x in str(args.rect).split(",")]
            if len(args.rect) != 4:
                raise ValueError
        except ValueError:
            ap.error("--rect 格式：x0,y0,x1,y1")

    work = os.path.abspath(args.work)
    book = load_book(work)
    pgbook = {"page_offset": 0} if args.pdf_pages else book
    pdf_path = resolve_path(work, args.pdf or book.get("pdf") or "")
    pages_dir = resolve_path(work, args.pages_dir or book.get("pages_dir") or "")
    if pdf_path and not os.path.isfile(pdf_path):
        if args.pdf or args.source == "pdf":
            raise SystemExit("PDF 不存在：%s" % pdf_path)
        pdf_path = ""
    if pages_dir and not os.path.isdir(pages_dir):
        if args.pages_dir or args.source == "pages":
            raise SystemExit("pages_dir 不存在：%s" % pages_dir)
        pages_dir = ""
    has_pages = bool(pages_dir and find_blocks_jsonl(pages_dir))
    use_pages = args.source == "pages" or (args.source == "auto" and has_pages)

    if args.list:
        p1, p2 = args.list
        if args.pdf_pages:
            lo, hi = p1, p2
        else:
            lo, hi = to_pdf(pgbook, p1), to_pdf(pgbook, p2)
        if use_pages:
            rows = load_blocks(pages_dir)
            list_parsed(rows, pages_dir, lo, hi, pgbook)
        elif pdf_path:
            fitz, doc = load_pdf(pdf_path)
            list_pdf(doc, lo, hi, pgbook)
        else:
            raise SystemExit("book.json 里没有 pdf 或 pages_dir；用 --pdf / --pages-dir 指定")

    if args.get:
        pat = re.compile(args.get)
        done = False
        if use_pages:
            rows = load_blocks(pages_dir)
            done = get_parsed(rows, pages_dir, work, pat, args, pgbook)
            if not done:
                print("解析版 blocks 里没找到匹配的 figure_title：%s（改试 PDF 或 --page --rect）" % args.get)
        if not done and pdf_path:
            fitz, doc = load_pdf(pdf_path)
            done = get_pdf(fitz, doc, work, pat, args, pgbook)
            if not done:
                print("PDF 里也没找到匹配的图注：%s（先 --list 看候选，或用 --page --rect 手工框选）" % args.get)
        elif not done and args.rect:
            raise SystemExit("--rect 需要 PDF；book.json 没有 pdf，用 --pdf 指定")
        if not done:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
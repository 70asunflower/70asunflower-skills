# -*- coding: utf-8 -*-
"""Generate the parent index (reading guide + container/leaf links) from plan/state.

Usage:
    python make_index.py [--work DIR] [--dry-run] [--allow-missing]

Inputs: <work>/book.json, plan.json, state.json, summaries.json, chapters/full.txt optional.
Deletes a placeholder paragraph block exactly equal to `（索引整理中）` or containing
`<!-- 索引占位 -->`, then appends the index to the parent doc. If the parent already
contains `## 章节索引`, it stops without writing (prevents duplicate indexes).
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from siyuan_conn import load_kernel  # noqa: E402
from pagemap import to_pdf  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
INDEX_HEADER = "## 章节索引（按建议阅读顺序）"


def load_json(path, default):
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return default


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="work")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--allow-missing", action="store_true", help="skip un-pushed containers/docs instead of aborting")
    args = ap.parse_args()

    work = os.path.abspath(args.work)
    book = load_json(os.path.join(work, "book.json"), {})
    plan = load_json(os.path.join(work, "plan.json"), [])
    state = load_json(os.path.join(work, "state.json"), {})
    pid = state.get("parent_id")
    if not pid:
        raise SystemExit("state.json 缺少 parent_id，请先 push 至少一章")
    offset = int(book.get("page_offset", 0))
    chapters = state.get("chapters", {})
    docs_state = state.get("docs", {})

    missing = []
    for e in plan:
        ch = str(e.get("ch"))
        if ch not in chapters:
            missing.append("container ch=" + ch)
        for d in e.get("docs", []):
            if d["key"] not in docs_state:
                missing.append(d["key"])
    if missing:
        msg = "state.json 缺少 %d 个 id: %s" % (len(missing), ", ".join(missing[:12]))
        if not args.allow_missing:
            raise SystemExit(msg + "（补推或加 --allow-missing）")
        print("WARN:", msg)

    base, token, call = load_kernel()
    kids = call(base, token, "/api/block/getChildBlocks", {"id": pid}) or []
    if any(INDEX_HEADER in (b.get("markdown") or "") for b in kids):
        print("parent 已有章节索引，跳过（如需重建请手动删除旧索引块后再跑）")
        return
    for b in kids:
        md = (b.get("markdown") or "").strip()
        if (b.get("type") == "p" and md == "（索引整理中）") or "<!-- 索引占位 -->" in md:
            if args.dry_run:
                print("[dry-run] would delete placeholder block", b["id"])
            else:
                call(base, token, "/api/block/deleteBlock", {"id": b["id"]})
                print("deleted placeholder", b["id"])

    total_docs = 0
    guide = book.get("reading_guide")
    if not guide:
        pages = []
        for e in plan:
            for d in e.get("docs", []):
                if "p1" in d and "p2" in d:
                    pages += [int(d["p1"]), int(d["p2"])]
        n_ch = len(plan)
        total = sum(len(e.get("docs", [])) for e in plan)
        span = ""
        if pages:
            if book.get("page_map"):
                span = "教材 p%d–%d（PDF p%d–%d）。" % (
                    min(pages), max(pages), to_pdf(book, min(pages)), to_pdf(book, max(pages)))
            else:
                span = "教材 p%d–%d（PDF p%d–%d，教材页 = PDF 页 − %d）。" % (
                    min(pages), max(pages), min(pages) + offset, max(pages) + offset, offset)
        guide = ("全书分为 %d 个章节容器，共 %d 篇精读。%s每篇固定八段体例：%s；"
                 "每章先读容器页（总述 + 篇目链接与一句话摘要），再按顺序逐篇精读。"
                 % (n_ch, total, span,
                    "`本篇要解决什么问题` → `核心知识` → `直觉解释（为什么）` → `例题` → `即学即测` → `易错提醒` → `本篇小结` → `核实记录`"))

    lines = ["## 怎么读这套精读", "", guide, "", INDEX_HEADER, ""]
    for e in plan:
        ch = str(e.get("ch"))
        cid = chapters.get(ch)
        if not cid:
            continue
        dids = [d["key"] for d in e.get("docs", [])]
        ps = []
        for d in e.get("docs", []):
            if "p1" in d and "p2" in d:
                ps += [int(d["p1"]), int(d["p2"])]
        p_txt = "｜教材 p%d–%d（PDF p%d–%d）" % (
            min(ps), max(ps), to_pdf(book, min(ps)), to_pdf(book, max(ps))) if ps else ""
        lines.append("- ((%s \"%s\"))｜%d 篇%s" % (cid, e["container"], len(dids), p_txt))
        for d in e.get("docs", []):
            did = docs_state.get(d["key"])
            if did:
                lines.append("  - ((%s \"%s\"))" % (did, d["name"]))
                total_docs += 1
    lines.append("")
    lines.append("全书 %d 个容器、%d 篇精读已全部写入；引用块编号即思源文档 id，可直接点击跳转。"
                 % (sum(1 for e in plan if str(e.get("ch")) in chapters), total_docs))
    md = "\n".join(lines)
    if args.dry_run:
        print("[dry-run] index preview (%d chars):" % len(md))
        print(md[:1200])
        return
    res = call(base, token, "/api/block/appendBlock", {"parentID": pid, "dataType": "markdown", "data": md})
    print("appended index to parent", pid, str(res)[:160])
    print("parent children now:")
    for b in call(base, token, "/api/block/getChildBlocks", {"id": pid}) or []:
        print("  ", b.get("type"), (b.get("markdown") or "")[:80].replace("\n", " "))


if __name__ == "__main__":
    main()
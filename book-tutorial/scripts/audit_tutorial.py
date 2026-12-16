#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""精读教程体例体检（只读，不改任何块）。

用法：
    python audit_tutorial.py --parent <父文档id>     # 扫父文档下全部子文档
    python audit_tutorial.py --ids id1,id2,id3       # 指定若干篇

检查每篇：八要素是否齐（problem / intuition / example / quiz / pitfall / summary / 核实记录）、
本篇小结是否紧跟表格、有无连续重复 `---`、核实记录是否在结尾。
有缺项退出码 1。
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))

ELEMS = [
    ("problem", "## 本篇要解决什么问题"),
    ("intuition", "### 直觉解释"),
    ("example", "### 例题"),
    ("quiz", "### 即学即测"),
    ("pitfall", "### 易错提醒"),
    ("summary", "## 本篇小结"),
]


def _load():
    """优先复用 siyuan-kernel-ops/scripts/sy.py；找不到时读环境变量 SIYUAN_URL/SIYUAN_TOKEN。"""
    for cand in (
        os.path.join(HERE, "..", "..", "siyuan-kernel-ops", "scripts"),
        os.path.join(HERE, "..", "siyuan-kernel-ops", "scripts"),
    ):
        if os.path.isfile(os.path.join(cand, "sy.py")):
            sys.path.insert(0, os.path.abspath(cand))
            from sy import connect, call  # type: ignore

            base, token = connect()
            return base, token, call

    base = os.environ.get("SIYUAN_URL", "http://127.0.0.1:6806").rstrip("/")
    token = os.environ.get("SIYUAN_TOKEN", "")

    def call(b, t, path, payload=None):
        body = json.dumps(payload or {}, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(b + path, data=body, method="POST")
        req.add_header("Authorization", "Token " + t)
        req.add_header("Content-Type", "application/json; charset=utf-8")
        with urllib.request.urlopen(req, timeout=30) as resp:
            out = json.loads(resp.read().decode("utf-8"))
        if out.get("code") != 0:
            raise RuntimeError("%s: %s" % (path, out.get("msg")))
        return out.get("data")

    return base, token, call


def child_docs(call, base, token, parent):
    info = call(base, token, "/api/block/getBlockInfo", {"id": parent}) or {}
    path = info.get("path") or ""
    box = info.get("box") or ""
    prefix = path[:-3] if path.endswith(".sy") else path
    stmt = (
        "select id, hpath, content from blocks where type='d' and box='%s' "
        "and path like '%s/%%' limit 500"
        % (box.replace("'", "''"), prefix.replace("'", "''"))
    )
    rows = call(base, token, "/api/query/sql", {"stmt": stmt}) or []
    return [(r["id"], r.get("hpath") or r.get("content") or r["id"]) for r in rows]


def audit_doc(bs):
    issues = []
    md = [(b.get("markdown") or "").strip() for b in bs]

    summ_idx = next((i for i, m in enumerate(md) if m.startswith("## 本篇小结")), -1)
    for key, prefix in ELEMS:
        if not any(m.startswith(prefix) for m in md):
            issues.append("缺 " + key)
    if summ_idx >= 0:
        nxt = bs[summ_idx + 1] if summ_idx + 1 < len(bs) else None
        if not nxt or nxt["type"] != "t":
            issues.append("本篇小结后没有表格")
        for key, prefix in ELEMS:
            if key == "summary":
                continue
            idx = next((i for i, m in enumerate(md) if m.startswith(prefix)), -1)
            if idx > summ_idx:
                issues.append("%s 在小结之后" % key)
    for i in range(1, len(bs)):
        if bs[i]["type"] == "tb" and bs[i - 1]["type"] == "tb":
            issues.append("连续重复 ---")
            break
    tail = md[-2:] if len(md) >= 2 else md
    if not any("核实记录" in m for m in md):
        issues.append("缺 核实记录")
    elif not any("核实记录" in m for m in tail):
        issues.append("核实记录不在结尾")
    return issues


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--parent", help="父文档 id：扫它下面全部子文档")
    ap.add_argument("--ids", help="逗号分隔的文档 id")
    args = ap.parse_args()
    if not args.parent and not args.ids:
        ap.error("给 --parent 或 --ids")

    base, token, call = _load()
    if args.ids:
        docs = [(x.strip(), x.strip()) for x in args.ids.split(",") if x.strip()]
    else:
        docs = child_docs(call, base, token, args.parent)

    # 父文档扫描会同时列出容器文档（有子文档）与占位篇：容器跳过，占位篇只提示
    hp = {d[1] for d in docs}
    containers = {d[1] for d in docs if any(o != d[1] and o.startswith(d[1] + "/") for o in hp)}
    bad = skipped = 0
    for did, label in docs:
        if label in containers:
            skipped += 1
            continue
        bs = call(base, token, "/api/block/getChildBlocks", {"id": did}) or []
        md_all = " ".join((b.get("markdown") or "") for b in bs)
        if "占位" in md_all and not any(
            (b.get("markdown") or "").strip().startswith("## 本篇小结") for b in bs
        ):
            skipped += 1
            print("SKIP %s %s :: 占位篇" % (did, label))
            continue
        issues = audit_doc(bs)
        if issues:
            bad += 1
            print("FAIL %s %s :: %s" % (did, label, "; ".join(issues)))
    print("total %d, audited %d, skipped %d, issues %d" % (len(docs), len(docs) - skipped, skipped, bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
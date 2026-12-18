#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""精读教程体例体检（只读，不改任何块）。

用法：
    python audit_tutorial.py --parent <父文档id> [--check-index] [--strict]
    python audit_tutorial.py --ids id1,id2,id3 [--strict]
    python audit_tutorial.py --dir work/docs [--strict]      # 离线体检本地 md

检查每篇：
  封面引用块（覆盖 + 教材页码）、八要素齐全、【每个 ## 小节】都有 ### 核心知识、
  要素顺序（问题/直觉/例题/即学即测/易错都在小结之前）、小结后紧跟两列表格、
  无连续重复 `---`、核实记录在结尾（后面最多跟一个「下一篇」块）。
警告级（--strict 时算失败）：超长段落（默认 >1200 字）、疑似 ASCII 公式（^ 或 √）、
  排版格式（有序列表 `1.` 点后缺空格、段落里夹 `$$…$$`、段落内多问未分段、标题跳级）、
  配图（图片缺图注 alt、本地 md 里图片文件不存在、线上图片链接不是 assets/…）。
--check-index：额外检查父文档是否链接了全部容器与叶子文档。
--dir：不连思源，直接按同一套规则体检本地 work/docs/*.md（写入前先跑）。

退出码：有 issues（或 --strict 下有 warnings）时为 1。
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from siyuan_conn import load_kernel  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ELEMS = [
    ("problem", "本篇要解决什么问题"),
    ("intuition", "直觉解释"),
    ("example", "例题"),
    ("quiz", "即学即测"),
    ("pitfall", "易错提醒"),
    ("summary", "本篇小结"),
]

IMG_RE = re.compile(r'!\[([^\]]*)\]\(([^)\s]+)(?:\s+"[^"]*")?\)')


def img_warnings(md, img_base=None):
    """配图告警：缺图注 / 本地图片文件不存在（--dir）/ 线上链接不是 assets/…。"""
    no_alt, bad_src, missing = 0, 0, []
    for m in md:
        for alt, src in IMG_RE.findall(m or ""):
            if not alt.strip():
                no_alt += 1
            if src.startswith(("assets/", "http://", "https://", "data:")):
                continue
            if img_base is not None:
                if not any(os.path.isfile(os.path.join(b, src)) for b in img_base):
                    missing.append(src)
            else:
                bad_src += 1
    out = []
    if no_alt:
        out.append("配图：%d 张图缺图注（alt 应为「图 X-Y 原书图注（教材 p.N）」）" % no_alt)
    if missing:
        out.append("配图：本地图片文件不存在 %d 张（%s）" % (len(missing), "、".join(missing[:3])))
    if bad_src:
        out.append("配图：%d 处图片链接不是 assets/…（本地路径在思源里打不开）" % bad_src)
    return out


def typo_warnings(bs, md):
    """排版格式告警：思源渲染出来会走样的写法（见 SKILL.md「排版格式」）。"""
    list_blocks, dollar_blocks, qmerge_blocks = [], [], []
    for i, (b, m) in enumerate(zip(bs, md)):
        if b.get("type") != "p":
            continue
        if re.search(r"(?m)^\s*\d{1,2}\.(?!\d)\S", m):
            list_blocks.append(i + 1)  # `1.` 后缺空格不会解析成列表，整组题并成一个段落块
        if "$$" in m:
            dollar_blocks.append(i + 1)  # 独立公式必须单独成块，不要塞在段落里
        if "\n" in m and re.search(r"(?m)^（\d+）", m):
            qmerge_blocks.append(i + 1)  # 段落内多行（1）（2）分问没有分段
    out = []
    if list_blocks:
        out.append("排版：有序列表「1.」点后缺空格 %d 处（块 %s），未渲染成列表"
                   % (len(list_blocks), _blk_refs(list_blocks)))
    if dollar_blocks:
        out.append("排版：段落里夹着 $$ 公式 %d 处（块 %s），应单独成块"
                   % (len(dollar_blocks), _blk_refs(dollar_blocks)))
    if qmerge_blocks:
        out.append("排版：段落内（1）（2）分问未分段 %d 处（块 %s）"
                   % (len(qmerge_blocks), _blk_refs(qmerge_blocks)))
    lvls = [lv for lv, _ in (heading(x) for x in md) if lv]
    for a, c in zip(lvls, lvls[1:]):
        if c > a + 1:
            out.append("排版：标题跳级（h%d → h%d）" % (a, c))
            break
    return out


def _blk_refs(nums):
    head = ",".join("#%d" % n for n in nums[:6])
    return head + (" 等" if len(nums) > 6 else "")


def md_to_blocks(text):
    """本地 md -> 与 getChildBlocks 同形的 [{type, markdown}]，供 --dir 离线体检。"""
    lines = text.replace("\r\n", "\n").split("\n")
    blocks, i = [], 0
    while i < len(lines):
        s = lines[i].strip()
        if not s:
            i += 1
            continue
        if s.startswith("```"):
            buf = [lines[i]]
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            if i < len(lines):
                buf.append(lines[i])
                i += 1
            blocks.append({"type": "c", "markdown": "\n".join(buf)})
            continue
        if re.match(r"^#{1,6}\s", s):
            blocks.append({"type": "h", "markdown": s})
            i += 1
            continue
        if s.startswith("$$"):
            buf = [lines[i]]
            i += 1
            if s == "$$" or not s.endswith("$$"):
                while i < len(lines):
                    buf.append(lines[i])
                    done = lines[i].strip().endswith("$$")
                    i += 1
                    if done:
                        break
            blocks.append({"type": "m", "markdown": "\n".join(buf)})
            continue
        if re.match(r"^-{3,}\s*$", s) or re.match(r"^\*{3,}\s*$", s):
            blocks.append({"type": "tb", "markdown": "---"})
            i += 1
            continue
        if s.startswith("|"):
            buf = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                buf.append(lines[i].strip())
                i += 1
            blocks.append({"type": "t", "markdown": "\n".join(buf)})
            continue
        if s.startswith(">"):
            buf = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                buf.append(lines[i].strip())
                i += 1
            blocks.append({"type": "b", "markdown": "\n".join(buf)})
            continue
        buf = [lines[i]]
        i += 1
        while i < len(lines):
            t = lines[i].strip()
            if (not t or re.match(r"^#{1,6}\s", t) or re.match(r"^-{3,}\s*$", t)
                    or t.startswith("|") or t.startswith("```") or t.startswith(">")):
                break
            buf.append(lines[i])
            i += 1
        blocks.append({"type": "p", "markdown": "\n".join(buf).strip()})
    return blocks


def heading(md):
    """Return (level, normalized_text) if the block is a markdown heading, else (None, None)."""
    first = (md or "").strip().split("\n", 1)[0].strip()
    m = re.match(r"^(#{1,6})\s*(.*?)\s*#*\s*$", first)
    if not m:
        return None, None
    return len(m.group(1)), re.sub(r"\s+", " ", m.group(2)).strip()


def audit_doc(bs, max_block_chars=1200, img_base=None):
    issues, warnings = [], []
    md = [(b.get("markdown") or "").strip() for b in bs]
    heads = [heading(m) for m in md]

    # 1. cover blockquote
    first = next((i for i, m in enumerate(md) if m), None)
    cover_ok = False
    if first is not None:
        m0 = md[first]
        if (bs[first].get("type") == "b" or m0.startswith(">")) and "覆盖" in m0 and "教材页码" in m0:
            cover_ok = True
    if not cover_ok:
        issues.append("缺封面引用块（> 覆盖… + 教材页码…）")

    # 2. required headings
    def idx_of(prefix):
        for i, (lv, tx) in enumerate(heads):
            if tx and tx.startswith(prefix):
                return i
        return -1

    for key, prefix in ELEMS:
        if idx_of(prefix) < 0:
            issues.append("缺 " + key)
    core_idx = idx_of("核心知识")
    if core_idx < 0:
        issues.append("缺 核心知识")

    # 3. section headings and their 核心知识
    summ_idx = idx_of("本篇小结")
    problem_idx = idx_of("本篇要解决什么问题")
    section_idxs = []
    for i, (lv, tx) in enumerate(heads):
        if lv == 2 and tx and not tx.startswith("本篇要解决什么问题") and not tx.startswith("本篇小结"):
            section_idxs.append(i)
    if not section_idxs:
        issues.append("缺 ## X.Y 小节标题")
    for si in section_idxs:
        nxt = next((j for j, (lv, tx) in enumerate(heads) if j > si and lv == 2), len(bs))
        has_core = any(heads[j][0] == 3 and heads[j][1] and heads[j][1].startswith("核心知识")
                       for j in range(si + 1, nxt))
        if not has_core:
            issues.append("小节「%s」缺 ### 核心知识" % (heads[si][1] or "")[:24])

    # 4. order
    if problem_idx >= 0 and section_idxs and problem_idx > section_idxs[0]:
        issues.append("本篇要解决什么问题不在第一个小节之前")
    if summ_idx >= 0:
        for key, prefix in ELEMS:
            if key == "summary":
                continue
            idx = idx_of(prefix)
            if idx > summ_idx:
                issues.append("%s 在小结之后" % key)
        nxt = bs[summ_idx + 1] if summ_idx + 1 < len(bs) else None
        nxt_md = (nxt.get("markdown") or "").strip() if nxt else ""
        is_table = bool(nxt) and (nxt.get("type") == "t" or nxt_md.startswith("|"))
        if not is_table:
            issues.append("本篇小结后没有表格")
        else:
            first_row = next((ln for ln in nxt_md.splitlines() if ln.strip().startswith("|")), "")
            cells = [c for c in first_row.strip().strip("|").split("|")]
            if len(cells) != 2:
                issues.append("本篇小结不是两列表格（检测到 %d 列）" % len(cells))

    # 5. duplicate ---
    dup = False
    for i in range(1, len(bs)):
        a = (bs[i - 1].get("type") == "tb") or md[i - 1] == "---"
        b = (bs[i].get("type") == "tb") or md[i] == "---"
        if a and b:
            dup = True
            break
    if not dup:
        for m in md:
            if re.search(r"(?m)^---\s*$\s*(?:\n^---\s*$)+", m):
                dup = True
                break
    if dup:
        issues.append("连续重复 ---")

    # 6. 核实记录 at end (optional trailing 下一篇 block allowed)
    rec_idx = [i for i, m in enumerate(md) if "核实记录" in m]
    if not rec_idx:
        issues.append("缺 核实记录")
    else:
        last = rec_idx[-1]
        trailing = [m for m in md[last + 1:] if m]
        bad_tail = [m for m in trailing if "下一篇" not in m.split("\n", 1)[0]]
        if bad_tail:
            issues.append("核实记录不在结尾")

    # warnings: 一段挤成一坨 / ASCII formulas (ignore $...$ LaTeX and `code`)
    max_seen = 0
    for b, m in zip(bs, md):
        if b.get("type") == "p" and "核实记录" not in m:  # 核实记录 是收尾台账，不按正文长段告警
            plain = re.sub(r"\*\*|\*", "", m)
            max_seen = max(max_seen, len(plain))
    if max_seen > max_block_chars:
        warnings.append("存在超长段落（最长 %d 字 > %d）" % (max_seen, max_block_chars))
    for i, m in enumerate(md):
        stripped = re.sub(r"\$\$.*?\$\$", "", m, flags=re.S)
        stripped = re.sub(r"\$[^$\n]*\$", "", stripped)
        stripped = re.sub(r"`[^`\n]*`", "", stripped)
        if re.search(r"\d\s*\^\s*\d", stripped) or "√" in stripped:
            warnings.append("疑似 ASCII 公式（^/√），请改 LaTeX（块 #%d）" % (i + 1))
            break
    warnings.extend(typo_warnings(bs, md))
    warnings.extend(img_warnings(md, img_base))
    return issues, warnings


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


def run_dir(args):
    """离线体检一个 docs 目录（不连思源）。"""
    import glob
    files = sorted(glob.glob(os.path.join(args.dir, "*.md")))
    if not files:
        raise SystemExit("目录下没有 .md：%s" % args.dir)
    bad = total_warn = 0
    # 图片链接相对 work/ 写（figures/…）：work 是 docs 的上一级；也兼容直接相对 docs 的写法
    img_base = [os.path.dirname(os.path.abspath(args.dir)), os.path.abspath(args.dir)]
    for path in files:
        key = os.path.splitext(os.path.basename(path))[0]
        text = open(path, encoding="utf-8").read()
        issues, warnings = audit_doc(md_to_blocks(text), args.max_block_chars, img_base=img_base)
        if warnings:
            total_warn += len(warnings)
            print("WARN %s :: %s" % (key, "; ".join(warnings)))
        if issues:
            bad += 1
            print("FAIL %s :: %s" % (key, "; ".join(issues)))
    print("total %d, issues %d, warnings %d" % (len(files), bad, total_warn))
    return 1 if (bad or (args.strict and total_warn)) else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--parent", help="父文档 id：扫它下面全部子文档")
    ap.add_argument("--ids", help="逗号分隔的文档 id")
    ap.add_argument("--dir", help="本地 docs 目录：离线体检 *.md（不连思源）")
    ap.add_argument("--strict", action="store_true", help="警告也按失败计")
    ap.add_argument("--check-index", action="store_true", help="父文档模式下检查索引是否链接全部容器/叶子")
    ap.add_argument("--max-block-chars", type=int, default=1200)
    args = ap.parse_args()
    if args.dir:
        return run_dir(args)
    if not args.parent and not args.ids:
        ap.error("给 --parent、--ids 或 --dir")

    base, token, call = load_kernel()
    if args.ids:
        docs = [(x.strip(), x.strip()) for x in args.ids.split(",") if x.strip()]
    else:
        docs = child_docs(call, base, token, args.parent)

    # 容器文档（有子文档）跳过；占位篇只跳过带显式占位标记或 ≤2 块的占位文档
    hp = {d[1] for d in docs}
    containers = {d[1] for d in docs if any(o != d[1] and o.startswith(d[1] + "/") for o in hp)}
    bad = warn_docs = skipped = total_warn = 0
    for did, label in docs:
        if label in containers:
            skipped += 1
            continue
        bs = call(base, token, "/api/block/getChildBlocks", {"id": did}) or []
        md_all = " ".join((b.get("markdown") or "") for b in bs)
        has_summary = any(heading((b.get("markdown") or ""))[1] == "本篇小结" for b in bs)
        is_placeholder = ("【占位】" in md_all or "<!-- 占位 -->" in md_all
                          or ("占位" in md_all and not has_summary and len(bs) <= 2))
        if is_placeholder:
            skipped += 1
            print("SKIP %s %s :: 占位篇" % (did, label))
            continue
        issues, warnings = audit_doc(bs, args.max_block_chars)
        if warnings:
            warn_docs += 1
            total_warn += len(warnings)
            print("WARN %s %s :: %s" % (did, label, "; ".join(warnings)))
        if issues:
            bad += 1
            print("FAIL %s %s :: %s" % (did, label, "; ".join(issues)))

    index_issues = 0
    if args.parent and args.check_index:
        parent_md = "\n".join((b.get("markdown") or "")
                              for b in (call(base, token, "/api/block/getChildBlocks", {"id": args.parent}) or []))
        container_names = {d[1] for d in docs if d[1] in containers}
        leaf_docs = [(i, hp) for i, hp in docs if hp not in containers]
        missing_refs = [i for i, _ in leaf_docs if i not in parent_md]
        by_hp = {hp_: i for i, hp_ in docs}
        miss_cont = [by_hp[hp_] for hp_ in container_names if by_hp.get(hp_) and by_hp[hp_] not in parent_md]
        if missing_refs:
            index_issues = len(missing_refs)
            print("FAIL parent-index :: 父文档缺少 %d 个叶子引用（前几个：%s）"
                  % (len(missing_refs), missing_refs[:6]))
        else:
            print("parent-index OK: %d/%d containers, %d/%d leaves referenced"
                  % (len(container_names) - len(miss_cont), len(container_names),
                     len(leaf_docs), len(leaf_docs)))
        if miss_cont:
            print("WARN parent-index :: %d 个含子文档的容器未在父文档引用（可能是新增容器或路径自动生成层）：%s"
                  % (len(miss_cont), miss_cont[:6]))

    total_issues = bad + index_issues
    print("total %d, audited %d, skipped %d, issues %d, warnings %d"
          % (len(docs), len(docs) - skipped, skipped, total_issues, total_warn))
    if total_issues or (args.strict and total_warn):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
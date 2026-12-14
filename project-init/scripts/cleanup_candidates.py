#!/usr/bin/env python3
"""cleanup_candidates.py — 清理候选只读清单（本脚本永不删除、永不写文件）

用法：
  python cleanup_candidates.py <目录>
  python cleanup_candidates.py <目录> --keep-backups 1

输出分两组：
  A 高置信：时间戳备份、版本副本、旧 PDF、被更高版本取代的生成脚本
  B 需人工判断：同名的旧 .md/.html、带日期的素材图目录

判定依据只有文件名、mtime 和体积，不做内容推断。清单交给用户确认，
确认后的删除按全局硬规则走回收站，不能由本脚本代劳。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from _common import ensure_utf8_stdio, in_releases, iter_entries

ensure_utf8_stdio()

BAK = re.compile(r"(?:\.bak(?:_\d{8}(?:_\d{4})?)?|~)$", re.I)
VER = re.compile(r"(?:[_-](?:v(\d+)|final|final\d+|最终|副本|copy))+$", re.I)
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp"}


def ver_of(name: str) -> int:
    m = VER.search(name)
    if not m:
        return 0
    digit = m.group(1)
    if digit:
        return int(digit)
    return 999  # final / 最终 / copy 当成最高版


def chain_of(path: Path) -> str:
    stem = path.stem
    # 去掉版本号与分片后缀，把 v2/v3/.../final 归到同一链条
    stem = re.sub(r"(?:[_-]?(?:v\d+|final\d*|最终|副本|copy)(?:[_-]?part\d+)?)+$", "", stem, flags=re.I)
    return stem.lower()


def rows_for(files: list[Path], reason: str, group: str) -> list[dict]:
    out = []
    for f in files:
        st = f.stat()
        out.append(
            {
                "path": str(f),
                "kb": st.st_size / 1024,
                "mtime": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
                "reason": reason,
                "group": group,
            }
        )
    return out


def collect(root: Path, keep_backups: int) -> list[dict]:
    # 跳过 .git / node_modules / .venv / __pycache__ / _trash 等隐藏与依赖目录，且豁免 releases/ 快照区
    files = [p for p in iter_entries(root) if not in_releases(p, root)]
    rows: list[dict] = []

    # A1 时间戳备份：按目录分组，保留最近 keep_backups 份
    by_dir: dict[Path, list[Path]] = defaultdict(list)
    for f in files:
        if BAK.search(f.name):
            by_dir[f.parent].append(f)
    for _d, fs in by_dir.items():
        fs.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        rows += rows_for(fs[keep_backups:], "时间戳备份（同目录已有更新的正式文件）", "A 高置信")

    # A2 版本副本：同目录同主链同扩展名（含无版本号基线文件，例如 报告.md + 报告_v2.md）
    chains: dict[tuple[Path, str, str], list[Path]] = defaultdict(list)
    for f in files:
        if BAK.search(f.name) or f.name.endswith(".log.md"):
            continue
        chains[(f.parent, chain_of(f), f.suffix.lower())].append(f)
    for (_d, _c, _ext), fs in chains.items():
        if len(fs) < 2 or not any(VER.search(p.stem) for p in fs):
            continue
        has_unversioned = any(not VER.search(p.stem) for p in fs)
        if not has_unversioned:
            fs.sort(key=lambda p: (ver_of(p.stem), p.stat().st_mtime))
            rows += rows_for(fs[:-1], f"版本副本：同链条已被 {fs[-1].name} 取代", "A 高置信")
        else:
            fs.sort(key=lambda p: p.stat().st_mtime)
            newest = fs[-1]
            for old in fs[:-1]:
                if VER.search(old.stem):
                    rows += rows_for([old], f"旧版本副本（同链条已有更新的 {newest.name}）", "A 高置信")
                else:
                    rows += rows_for([old], f"无版本号基线早于版本副本 {newest.name}（请确认是否应合并回原名）", "B 需判断")

    # A3 旧 PDF：仅在同一版本链内比较，绝不误伤同目录下不同主题的独立 PDF
    pdfs: dict[tuple[Path, str], list[Path]] = defaultdict(list)
    for f in files:
        if f.suffix.lower() == ".pdf" and not BAK.search(f.name):
            pdfs[(f.parent, chain_of(f))].append(f)
    for (_d, _c), fs in pdfs.items():
        if len(fs) < 2:
            continue
        fs.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        rows += rows_for(fs[1:], f"同链条存在更新的 PDF 导出（保留 {fs[0].name}）", "A 高置信")

    # A4 生成脚本版本链：v2/v3/... 保留最高版；无版本号的按 v1 计
    py_chains: dict[tuple[Path, str], list[Path]] = defaultdict(list)
    for f in files:
        if f.suffix.lower() != ".py" or BAK.search(f.name):
            continue
        if re.search(r"[_-]?part\d+$", f.stem, re.I):
            continue  # 分片留待整体判断
        py_chains[(f.parent, chain_of(f))].append(f)
    for (_d, _c), fs in py_chains.items():
        if len(fs) < 2 or not any(VER.search(p.stem) for p in fs):
            continue
        fs.sort(key=lambda p: (ver_of(p.stem), p.stat().st_mtime))
        rows += rows_for(fs[:-1], f"生成脚本旧版本（同链条保留 {fs[-1].name}）", "A 高置信")

    # B1 同名旧文档：.md 与 .html 同 stem，保留新的（跳过 .log.md 与 memory/）
    docs: dict[tuple[Path, str], list[Path]] = defaultdict(list)
    for f in files:
        if f.name.endswith(".log.md") or "memory" in f.relative_to(root).parts[:-1]:
            continue
        if f.suffix.lower() in {".md", ".html", ".htm"} and not BAK.search(f.name):
            docs[(f.parent, f.stem.lower())].append(f)
    for (_d, _s), fs in docs.items():
        if len(fs) < 2:
            continue
        fs.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        rows += rows_for(fs[1:], "同 stem 的旧讲稿/文档（需确认是否有独立内容）", "B 需判断")

    # B2 素材图目录：目录名含 images，且全目录早于根目录最新导出物
    exports = [f for f in files if f.parent == root and f.suffix.lower() in {".html", ".pdf", ".pptx"}]
    newest_export = max((f.stat().st_mtime for f in exports), default=0)
    for d in {f.parent for f in files}:
        if d == root or "image" not in d.name.lower():
            continue
        imgs = [f for f in d.iterdir() if f.is_file() and f.suffix.lower() in IMAGE_EXTS]
        if imgs and max(f.stat().st_mtime for f in imgs) < newest_export:
            rows += rows_for(imgs, "素材图早于最新导出物（可能已被内嵌/替换）", "B 需判断")

    # 去重并排序
    seen, uniq = set(), []
    for r in rows:
        if r["path"] in seen:
            continue
        seen.add(r["path"])
        uniq.append(r)
    uniq.sort(key=lambda r: (r["group"], r["path"]))
    return uniq


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="只读列出清理候选，绝不删除文件")
    ap.add_argument("directory", help="要巡检的目录")
    ap.add_argument("--keep-backups", type=int, default=1, help="每目录保留几份最新备份，默认 1")
    ap.add_argument("--json", action="store_true", help="以 JSON 格式输出候选清单")
    a = ap.parse_args(argv)
    root = Path(a.directory).expanduser().resolve()
    if not root.is_dir():
        msg = f"不是目录：{root}"
        if a.json:
            print(json.dumps({"ok": False, "error": msg}, ensure_ascii=False, indent=2))
        else:
            print(msg, file=sys.stderr)
        return 1

    rows = collect(root, max(0, a.keep_backups))
    if a.json:
        out_rows = [
            {**r, "relpath": Path(r["path"]).relative_to(root).as_posix(), "kb": round(r["kb"], 2)}
            for r in rows
        ]
        print(json.dumps({
            "ok": True,
            "root": str(root),
            "total": len(out_rows),
            "total_kb": round(sum(r["kb"] for r in rows), 2),
            "candidates": out_rows,
        }, ensure_ascii=False, indent=2))
        return 0

    if not rows:
        print("没有发现清理候选。")
        return 0

    for group in ("A 高置信", "B 需判断"):
        subset = [r for r in rows if r["group"] == group]
        if not subset:
            continue
        mb = sum(r["kb"] for r in subset) / 1024
        print(f"\n## {group}（{len(subset)} 个文件，{mb:.1f} MB）\n")
        print("| 文件 | 大小 | 修改时间 | 判定依据 |")
        print("|---|---:|---|---|")
        for r in subset:
            name = Path(r["path"]).relative_to(root)
            print(f"| {name} | {r['kb']:.0f} KB | {r['mtime']} | {r['reason']} |")

    total_mb = sum(r["kb"] for r in rows) / 1024
    print(f"\n合计 {len(rows)} 个文件 / {total_mb:.1f} MB。")
    print("本脚本只列不删。确认后按回收站硬规则逐批删除，并核对回收站条目增加。")
    return 0


if __name__ == "__main__":
    sys.exit(main())

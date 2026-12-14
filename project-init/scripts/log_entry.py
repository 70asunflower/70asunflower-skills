#!/usr/bin/env python3
"""log_entry.py — 三层留痕与交接恢复点的结构化追加工具（只追加，绝不覆盖旧日志）。

用法:
    python log_entry.py <项目目录> --file docs/方案.md --model "Gemini 4 Neon" --title "修订" --summary "..." --reason "..."
    python log_entry.py <项目目录> --daily --model "Gemini 4 Neon" --title "阶段收工" --summary "..." --reason "..."
    python log_entry.py <项目目录> --decision "改用 SQLite" --reason "单机零运维" --model "Gemini 4 Neon"
    python log_entry.py <项目目录> --handoff --stage "完成接口开发" --next "补单测" --verify "pytest"
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from _common import MEMORY_TPL, ensure_utf8_stdio, find_companion_log

ensure_utf8_stdio()


def append_entry(path: Path, title: str, model: str, summary: str, reason: str,
                 extra: list[tuple[str, str]] | None = None) -> Path:
    """按标准格式向下追加一条带非空「模型：」的日志条目，永不覆盖旧记录。"""
    if not model.strip():
        raise ValueError("写入日志必须提供非空 --model（模型官方名，不确定写 未知）")
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [
        f"## {stamp} — {title.strip() or '更新'}",
        f"- 模型：{model.strip()}",
        f"- 摘要：{summary.strip()}",
        f"- 原因：{reason.strip()}",
    ]
    for k, v in extra or []:
        if v.strip():
            lines.append(f"- {k}：{v.strip()}")
    block = "\n".join(lines) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        cur = path.read_text(encoding="utf-8", errors="replace")
        sep = "" if not cur else ("\n" if cur.endswith("\n") else "\n\n")
        path.write_text(cur + sep + block, encoding="utf-8", newline="\n")
    else:
        path.write_text(block, encoding="utf-8", newline="\n")
    return path


def _ensure_memory(root: Path, model: str) -> Path:
    mem = root / "memory" / "MEMORY.md"
    if not mem.exists():
        mem.parent.mkdir(parents=True, exist_ok=True)
        today = datetime.now().strftime("%Y-%m-%d")
        mem.write_text(
            MEMORY_TPL.format(name=root.name, today=today, profile="custom", model=model or "未声明"),
            encoding="utf-8", newline="\n",
        )
    return mem


def append_decision(root: Path, decision: str, reason: str, model: str) -> Path:
    """向 memory/MEMORY.md 的「## 关键决策」表格追加一行。"""
    if not model.strip():
        raise ValueError("记录决策必须提供非空 --model")
    mem = _ensure_memory(root, model)
    text = mem.read_text(encoding="utf-8", errors="replace")
    today = datetime.now().strftime("%Y-%m-%d")
    clean = lambda s: s.replace("|", "\\|").replace("\n", " ").strip()
    row = f"| {today} | {clean(decision)} | {clean(reason)} | {clean(model)} |"
    m = re.search(r"^##\s*关键决策\s*$", text, re.M)
    if not m:
        sep = "" if text.endswith("\n") else "\n"
        addon = f"{sep}\n## 关键决策\n\n| 日期 | 决策 | 理由 | 模型 |\n|------|------|------|------|\n{row}\n"
        mem.write_text(text + addon, encoding="utf-8", newline="\n")
        return mem
    nxt = re.search(r"^##\s+", text[m.end():], re.M)
    sec_end = m.end() + nxt.start() if nxt else len(text)
    section = text[m.start():sec_end].rstrip()
    if "| 日期 |" not in section:
        section += "\n\n| 日期 | 决策 | 理由 | 模型 |\n|------|------|------|------|"
    new_text = text[:m.start()] + section + "\n" + row + "\n\n" + text[sec_end:].lstrip("\n")
    mem.write_text(new_text.rstrip() + "\n", encoding="utf-8", newline="\n")
    return mem


def update_handoff(root: Path, stage: str | None = None, checkpoint: str | None = None,
                   verify: str | None = None, next_step: str | None = None) -> Path:
    """就地更新 memory/MEMORY.md 的「## 当前状态与恢复点」段，便于下个会话 30 秒恢复上下文。"""
    mem = _ensure_memory(root, "未知")
    text = mem.read_text(encoding="utf-8", errors="replace")
    fields = [
        ("当前阶段", stage),
        ("最近健康检查点", checkpoint),
        ("核心验证命令", verify),
        ("未闭环事项", next_step),
    ]
    m = re.search(r"^##\s*当前状态与恢复点\s*$", text, re.M)
    if not m:
        body = "\n".join(f"- {k}：{v or '（待补充）'}" for k, v in fields)
        block = f"## 当前状态与恢复点\n\n{body}\n\n"
        m_dec = re.search(r"^##\s*关键决策\s*$", text, re.M)
        if m_dec:
            new_text = text[:m_dec.start()] + block + text[m_dec.start():]
        else:
            new_text = text.rstrip() + "\n\n" + block
        mem.write_text(new_text, encoding="utf-8", newline="\n")
        return mem

    nxt = re.search(r"^##\s+", text[m.end():], re.M)
    sec_end = m.end() + nxt.start() if nxt else len(text)
    section = text[m.start():sec_end]
    for key, val in fields:
        if val is None:
            continue
        pat = re.compile(rf"^(-\s*{re.escape(key)}[：:]).*$", re.M)
        if pat.search(section):
            section = pat.sub(lambda mm: f"{mm.group(1)}{val.strip()}", section, count=1)
        else:
            section = section.rstrip() + f"\n- {key}：{val.strip()}\n"
    new_text = text[:m.start()] + section.rstrip() + "\n\n" + text[sec_end:].lstrip("\n")
    mem.write_text(new_text.rstrip() + "\n", encoding="utf-8", newline="\n")
    return mem


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="三层留痕与恢复点结构化写入（只追加、不覆盖）")
    ap.add_argument("target", nargs="?", default=".", help="项目根目录")
    ap.add_argument("--model", default="", help="当前 agent 模型官方名（写日志与决策必填）")
    ap.add_argument("--file", dest="files", action="append", default=[],
                    help="为指定正式文件追加同名 .log.md（可重复指定）")
    ap.add_argument("--use-fullname", action="store_true",
                    help="新建逐文件日志时用 <全名>.log.md（同目录同主名多扩展名场景）")
    ap.add_argument("--daily", action="store_true", help="同时追加到当日项目日日志 memory/<YYYY-MM-DD>.md")
    ap.add_argument("--title", default="更新", help="日志条目标题")
    ap.add_argument("--summary", default="", help="改动摘要")
    ap.add_argument("--reason", default="", help="改动原因")
    ap.add_argument("--decision", default="", help="向 MEMORY.md 关键决策表追加一条决策")
    ap.add_argument("--handoff", action="store_true", help="更新 MEMORY.md「当前状态与恢复点」")
    ap.add_argument("--stage", default=None, help="恢复点：当前阶段")
    ap.add_argument("--checkpoint", default=None, help="恢复点：最近健康检查点（tag/commit）")
    ap.add_argument("--verify", default=None, help="恢复点：核心验证命令")
    ap.add_argument("--next", dest="next_step", default=None, help="恢复点：未闭环事项/下一步")
    ap.add_argument("--json", action="store_true", help="以 JSON 输出写入结果")
    args = ap.parse_args(argv)

    root = Path(args.target).expanduser().resolve()
    if not root.is_dir():
        msg = f"项目目录不存在: {root}"
        print(json.dumps({"ok": False, "error": msg}, ensure_ascii=False) if args.json else f"[错误] {msg}",
              file=sys.stderr if not args.json else sys.stdout)
        return 1

    if not (args.files or args.daily or args.decision or args.handoff):
        ap.error("请至少指定 --file / --daily / --decision / --handoff 之一")

    written: list[str] = []
    try:
        for rel in args.files:
            f = (root / rel).resolve()
            lg = find_companion_log(f)
            if lg is None:
                lg = f.parent / ((f.name if args.use_fullname else f.stem) + ".log.md")
            append_entry(lg, args.title, args.model, args.summary or f"更新 {f.name}", args.reason or "常规迭代")
            written.append(lg.relative_to(root).as_posix() if lg.is_relative_to(root) else str(lg))
        if args.daily:
            today = datetime.now().strftime("%Y-%m-%d")
            dlog = root / "memory" / f"{today}.md"
            append_entry(dlog, args.title, args.model, args.summary or args.title, args.reason or "会话留痕")
            written.append(f"memory/{today}.md")
        if args.decision:
            mem = append_decision(root, args.decision, args.reason or "项目决策", args.model)
            written.append(mem.relative_to(root).as_posix())
        if args.handoff:
            mem = update_handoff(root, stage=args.stage, checkpoint=args.checkpoint,
                                 verify=args.verify, next_step=args.next_step)
            rel_mem = mem.relative_to(root).as_posix()
            if rel_mem not in written:
                written.append(rel_mem)
    except (ValueError, OSError) as exc:
        if args.json:
            print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        else:
            print(f"[错误] {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps({"ok": True, "root": str(root), "written": written}, ensure_ascii=False, indent=2))
    else:
        print("已写入: " + ", ".join(written))
    return 0


if __name__ == "__main__":
    sys.exit(main())

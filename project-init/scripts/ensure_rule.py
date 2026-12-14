#!/usr/bin/env python3
"""把「新建项目必须走 project-init」这条规则写进各 agent 的全局记忆（幂等）。

规则正文的唯一来源是同目录上级的 assets/global-rule.md；本脚本只负责把它
按标记区块写进每个 agent 的全局指令/记忆文件，已有同内容则跳过，内容变了则就地替换。

用法:
    python ensure_rule.py            # 只检查，报告哪些 agent 已登记、哪些没登记
    python ensure_rule.py --apply    # 写入/刷新标记区块
    python ensure_rule.py --apply --only claude,codex
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from _common import SKILL_DIR, ensure_utf8_stdio

ensure_utf8_stdio()
RULE_SRC = SKILL_DIR / "assets" / "global-rule.md"

BEGIN = "<!-- BEGIN project-init-rule -->"
END = "<!-- END project-init-rule -->"

HOME = Path.home()


def targets() -> list[tuple[str, Path]]:
    """各 agent 的全局指令/记忆文件。只列存在的 agent 目录，避免凭空造文件。"""
    out: list[tuple[str, Path]] = []
    cands = [
        ("claude", HOME / ".claude", "CLAUDE.md"),
        ("codex", HOME / ".codex", "AGENTS.md"),
        ("zcode", HOME / ".zcode", "AGENTS.md"),
        ("gemini", HOME / ".gemini", "GEMINI.md"),
        ("dsh", HOME / ".dsh", "AGENTS.md"),
        ("qoder", HOME / ".qoder-cn", "AGENTS.md"),
        ("qoder-intl", HOME / ".qoder", "AGENTS.md"),
        # 注意：故意不写 ~/.agents/AGENTS.md——豆包仅读项目级 AGENTS.md，
        # 而 dsh 会串联读 ~/.dsh/AGENTS.md 与 ~/.agents/AGENTS.md，两处都写会造成规则重复注入。
    ]
    for name, base, fn in cands:
        if base.is_dir():
            out.append((name, base / fn))
    # WorkBuddy 国内/海外版：用户级记忆在 user-*-personal/MEMORY.md，旧版回退根 MEMORY.md
    for wb_name, wb_dir in (("workbuddy", HOME / ".workbuddy"), ("workbuddy-ai", HOME / ".workbuddy-ai")):
        if not wb_dir.is_dir():
            continue
        hits = sorted(wb_dir.glob("user-*/MEMORY.md"))
        if hits:
            for p in hits:
                out.append((wb_name, p))
        elif (wb_dir / "MEMORY.md").exists():
            out.append((wb_name, wb_dir / "MEMORY.md"))
    return out


def rule_block() -> str:
    body = RULE_SRC.read_text(encoding="utf-8").strip() if RULE_SRC.exists() else ""
    if not body:
        raise SystemExit(f"[错误] 规则源文件缺失或为空: {RULE_SRC}")
    return f"{BEGIN}\n{body}\n{END}\n"


def current_block(text: str) -> str | None:
    i = text.find(BEGIN)
    if i < 0:
        return None
    j = text.find(END, i + len(BEGIN))
    if j < 0:
        return None
    return text[i:j + len(END)] + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="把新建项目规则写进各 agent 全局记忆（幂等）")
    ap.add_argument("--apply", action="store_true", help="实际写入（默认只检查）")
    ap.add_argument("--only", default="", help="只处理指定 agent，逗号分隔")
    ap.add_argument("--json", action="store_true", help="以 JSON 格式输出结果")
    args = ap.parse_args(argv)

    block = rule_block()
    want = {a.strip() for a in args.only.split(",") if a.strip()}
    rows = [(n, p) for n, p in targets() if not want or n in want]
    if not rows:
        if args.json:
            print(json.dumps({"ok": False, "error": "没找到任何 agent 全局文件"}, ensure_ascii=False, indent=2))
        else:
            print("[错误] 没找到任何 agent 全局文件（--only 过滤后为空）")
        return 1

    added, updated, ok = [], [], []
    for name, path in rows:
        text = path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""
        cur = current_block(text)
        if cur is not None and cur.strip() == block.strip():
            ok.append(name)
            continue
        if not args.apply:
            (updated if cur is not None else added).append(name)
            continue
        if cur is not None:
            i = text.find(BEGIN)
            j = text.find(END, i + len(BEGIN))
            new = text[:i] + block + text[j + len(END):].lstrip("\n")
            action = "刷新"
        else:
            sep = "" if not text else ("\n" if text.endswith("\n") else "\n\n")
            new = text + sep + ("\n" if text.strip() else "") + block
            action = "写入"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(new, encoding="utf-8", newline="\n")
        if not args.json:
            print(f"  [{action}] {name}: {path}")
        (updated if cur is not None else added).append(name)

    if args.json:
        print(json.dumps({
            "ok": True,
            "applied": bool(args.apply),
            "added": added,
            "updated": updated,
            "up_to_date": ok,
        }, ensure_ascii=False, indent=2))
        return 0

    if args.apply:
        print(f"\n完成：新写入 {len(added)} 个、刷新 {len(updated)} 个、已是最新 {len(ok)} 个")
    else:
        print(f"检查：待写入 {len(added)} 个（{', '.join(added) or '无'}）、"
              f"待刷新 {len(updated)} 个（{', '.join(updated) or '无'}）、已登记 {len(ok)} 个（{', '.join(ok) or '无'}）")
        if added or updated:
            print("加 --apply 写入。")
    return 0


if __name__ == "__main__":
    sys.exit(main())

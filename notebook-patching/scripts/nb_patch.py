#!/usr/bin/env python3
"""Safe Jupyter Notebook (.ipynb) inspector, cell patcher, and headless syntax checker.

Avoids inline shell quoting, PowerShell `$var` expansion, and Windows GBK encoding errors.

Usage:
    python scripts/nb_patch.py ls      <notebook.ipynb>
    python scripts/nb_patch.py show    <notebook.ipynb> --cell <idx>
    python scripts/nb_patch.py replace <notebook.ipynb> --cell <idx> --file <content.txt> [--expect <substr>]
    python scripts/nb_patch.py check   <notebook.ipynb>
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass


def load_nb(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def save_nb(path: Path, nb: dict) -> None:
    path.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def to_source_lines(text: str) -> list[str]:
    if not text:
        return []
    text = text.replace("\r\n", "\n")
    lines = [ln + "\n" for ln in text.split("\n")]
    if not text.endswith("\n"):
        lines[-1] = lines[-1][:-1]
    else:
        lines.pop()
    return lines


def cmd_ls(path: Path) -> int:
    nb = load_nb(path)
    for idx, cell in enumerate(nb.get("cells", [])):
        src = "".join(cell.get("source", []))
        first = src.strip().splitlines()[0] if src.strip() else "(empty)"
        print(f"Cell {idx:3d} [{cell.get('cell_type','?'):8s}] ({len(src):5d} chars): {first[:72]}")
    return 0


def cmd_show(path: Path, idx: int) -> int:
    nb = load_nb(path)
    cells = nb.get("cells", [])
    if not (0 <= idx < len(cells)):
        print(f"Error: cell index {idx} out of range [0, {len(cells)})", file=sys.stderr)
        return 1
    cell = cells[idx]
    print(f"=== Cell {idx} [{cell.get('cell_type')}] ===")
    print("".join(cell.get("source", "")))
    return 0


def cmd_replace(path: Path, idx: int, content_file: Path, expect: str | None) -> int:
    nb = load_nb(path)
    cells = nb.get("cells", [])
    if not (0 <= idx < len(cells)):
        print(f"Error: cell index {idx} out of range [0, {len(cells)})", file=sys.stderr)
        return 1
    old_text = "".join(cells[idx].get("source", []))
    if expect and expect not in old_text:
        print(f"Error: --expect substring {expect!r} not found in Cell {idx}. Aborted.", file=sys.stderr)
        return 2
    new_text = content_file.read_text(encoding="utf-8")
    cells[idx]["source"] = to_source_lines(new_text)
    save_nb(path, nb)
    print(f"OK: updated Cell {idx} [{cells[idx].get('cell_type')}] in {path} ({len(old_text)} -> {len(new_text)} chars)")
    return 0


def cmd_check(path: Path) -> int:
    nb = load_nb(path)
    errors = 0
    code_cells = 0
    for idx, cell in enumerate(nb.get("cells", [])):
        if cell.get("cell_type") == "code":
            code_cells += 1
            src = "".join(cell.get("source", []))
            # Skip IPython magics / shell escapes line-by-line before AST compile
            cleaned = "\n".join(
                ("" if ln.lstrip().startswith(("%", "!")) else ln)
                for ln in src.splitlines()
            )
            try:
                compile(cleaned, f"cell_{idx}", "exec")
            except SyntaxError as exc:
                errors += 1
                print(f"FAIL Cell {idx}: line {exc.lineno}: {exc.msg}", file=sys.stderr)
    if errors:
        return 1
    print(f"OK: {code_cells} code cells syntax valid in {path}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Safe .ipynb cell inspector, patcher & syntax checker")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_ls = sub.add_parser("ls")
    p_ls.add_argument("notebook", type=Path)

    p_show = sub.add_parser("show")
    p_show.add_argument("notebook", type=Path)
    p_show.add_argument("--cell", type=int, required=True)

    p_rep = sub.add_parser("replace")
    p_rep.add_argument("notebook", type=Path)
    p_rep.add_argument("--cell", type=int, required=True)
    p_rep.add_argument("--file", type=Path, required=True)
    p_rep.add_argument("--expect", default=None, help="Guard substring expected in current cell")

    p_chk = sub.add_parser("check")
    p_chk.add_argument("notebook", type=Path)

    args = ap.parse_args()
    if args.cmd == "ls":
        return cmd_ls(args.notebook)
    if args.cmd == "show":
        return cmd_show(args.notebook, args.cell)
    if args.cmd == "replace":
        return cmd_replace(args.notebook, args.cell, args.file, args.expect)
    if args.cmd == "check":
        return cmd_check(args.notebook)
    return 2


if __name__ == "__main__":
    sys.exit(main())

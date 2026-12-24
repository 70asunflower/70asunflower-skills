# -*- coding: utf-8 -*-
"""project-init 内部共享模块（仅用 Python 标准库）。

集中维护版本号、目录/扩展名常量、AGENTS.md 解析、git 调用、日志配对与模板片段，
避免 init_project.py / check_project.py / log_entry.py / checkpoint.py 之间漂移。
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

VERSION = "2.2.1"
SKILL_DIR = Path(__file__).resolve().parent.parent

SKIP_DIRS = {
    "node_modules", ".venv", "venv", "__pycache__", "dist", "build",
    ".git", ".idea", ".vscode", ".cursor", ".junie", ".github", "_trash",
}

UNTRACKED_DIRS = {"tmp", "temp", "inbox", "_trash"}

DOC_EXTS = {
    ".md", ".docx", ".doc", ".pdf", ".pptx", ".ppt",
    ".xlsx", ".xls", ".epub", ".tex", ".bib", ".txt",
}

CODE_EXTS = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".c", ".h", ".cpp", ".hpp", ".cc",
    ".cs", ".go", ".rs", ".rb", ".php", ".swift", ".kt", ".scala", ".lua", ".r",
    ".sh", ".ps1", ".bat", ".sql", ".ipynb", ".vue", ".dart", ".m", ".mjs", ".cjs",
}

TMP_EXTS = {
    ".zip", ".rar", ".7z", ".tar", ".gz", ".csv", ".tsv", ".log", ".parquet",
    ".db", ".sqlite", ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".mp4", ".mov", ".wav", ".mp3",
}

# 原件与媒体快照：不可编辑，不单独配逐文件 .log.md
ORIGINAL_EXTS = {
    ".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg",
    ".mp4", ".mov", ".mkv", ".mp3", ".wav", ".m4a", ".zip", ".7z", ".tar", ".gz",
    ".ico", ".woff", ".woff2", ".ttf", ".otf",
}

# 代码/工程里无需单配 .log.md 的样板或机器生成文件
LOG_EXEMPT_NAMES = {".gitkeep", "__init__.py", "py.typed", "conftest.py"}
LOG_EXEMPT_SUFFIXES = (".d.ts", ".js.map", ".css.map", ".min.js", ".min.css", ".lock")

LOG_DATE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})\.md$")

# 与 init_project.py 和 check_project.py --fix 共用的唯一项目记忆模板
MEMORY_TPL = """# {name} — 项目记忆

> 长期记忆：项目是什么、当前状态与恢复点、关键决策、约定与坑。日常改动记在 `memory/<日期>.md` 与各文件 `.log.md`，不要把流水账写这里。
> 过时条目直接删掉，历史保存在 git 中。

## 项目是什么

（待补充：给谁用、解决什么问题、边界是什么。）

## 当前状态与恢复点

- 当前阶段：初始化完成，待开工
- 最近健康检查点：（执行 `checkpoint.py save` 后自动记录，或填 commit/tag）
- 核心验证命令：（待补充，如 `pytest` / `npm test`）
- 未闭环事项：（待补充）

## 关键决策

| 日期 | 决策 | 理由 | 模型 |
|------|------|------|------|
| {today} | 采用 `{profile}` 结构预设 | 项目初始化时的判断，后续可改本节与 AGENTS.md 结构表 | {model} |

## 约定与坑

（踩过的坑、必须遵守的隐式约定。没有就留空。）
"""

# 与 init_project.py 和 check_project.py --fix 共用的唯一 README 模板
README_TPL = """# {name}

> 一句话说明本项目是什么、给谁用、解决什么问题。

## 快速开始

（待补充：环境依赖、安装与运行方式；文档项目可写阅读顺序。）

## 目录与文档

- 协作规范与目录职责：[AGENTS.md](AGENTS.md)（第 1 节是结构的唯一来源）
- 项目长期记忆与恢复点：`memory/MEMORY.md`
- 当日工作日志：`memory/<YYYY-MM-DD>.md`

## 协作约定

任何 AI Agent 与协作者开始工作前，必须阅读 [AGENTS.md](AGENTS.md) 并遵守；每个正式文件旁都有同名 `.log.md`，记录修改模型、摘要与原因。
"""

# 轻量、跨平台、零外部依赖的 pre-commit 机械安全门禁（仅拦截高置信风险，误报极低）
HOOK_MARKER = "# project-init-hook"
PRE_COMMIT_HOOK = """#!/bin/sh
# project-init-hook v2.2.1
# Mechanical safety gate: blocks secret files, leaked private keys, force-added temp dirs,
# oversized binaries (>30MB), and hard duplicate/placeholder filenames.
# Bypass intentionally via: git commit --no-verify

set -u
MAX_BYTES=31457280

FILES=$(git -c core.quotepath=false diff --cached --name-only --diff-filter=ACM)
[ -z "$FILES" ] && exit 0

printf '%s\\n' "$FILES" | {
  ERR=0
  while IFS= read -r f; do
    [ -z "$f" ] && continue
    base=$(basename "$f")

    # 1. Secret files (allow .env.example / .env.sample / .env.template)
    case "$base" in
      .env.example|.env.sample|.env.template) ;;
      .env|.env.*|*.pem|*.key|id_rsa|id_ed25519)
        echo "[project-init hook] BLOCK secret file staged: $f" >&2
        ERR=1
        ;;
    esac

    # 2. Force-added temp/trash directories
    case "$f" in
      tmp/*|temp/*|inbox/*|_trash/*)
        echo "[project-init hook] BLOCK untracked temp dir file staged: $f" >&2
        ERR=1
        ;;
    esac

    # 3. Oversized staged blob (>30 MB)
    size=$(git cat-file -s ":0:$f" 2>/dev/null || echo 0)
    if [ "$size" -gt "$MAX_BYTES" ] 2>/dev/null; then
      mb=$((size / 1048576))
      echo "[project-init hook] BLOCK oversized file (${mb}MB > 30MB): $f" >&2
      ERR=1
    fi

    # 4. Hard duplicate/placeholder names outside releases/ and tests/
    case "$f" in
      */releases/*|releases/*|*/tests/*|tests/*) ;;
      *)
        if printf '%s' "$base" | grep -Eq '(\\([0-9]+\\)|（[0-9]+）|^(新建|未命名|untitled|doc[0-9]+|file[0-9]+|aaa+|123+))'; then
          echo "[project-init hook] BLOCK placeholder/duplicate filename: $f" >&2
          ERR=1
        fi
        ;;
    esac

    # 5. High-confidence leaked secrets in added lines (skip review reports & tests)
    case "$f" in
      *审查报告.md|*/tests/*|tests/*|*test_*) ;;
      *)
        if git diff --cached -U0 -- "$f" 2>/dev/null | grep -Eq '^\\+.*(-----BEGIN (RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{36})'; then
          echo "[project-init hook] BLOCK high-confidence secret pattern in: $f" >&2
          ERR=1
        fi
        ;;
    esac
  done
  exit "$ERR"
}

if [ $? -ne 0 ]; then
  echo "[project-init hook] Commit blocked by safety gate. Fix above or use --no-verify if intentional." >&2
  exit 1
fi
exit 0
"""


def ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            if stream and hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def run_git(repo: Path, *args: str, author: str | None = None) -> tuple[int, str]:
    cmd = ["git", "-c", "core.quotepath=false"]
    if author:
        cmd += ["-c", f"user.name={author}"]
    cmd += list(args)
    p = subprocess.run(
        cmd, cwd=repo, capture_output=True, text=True,
        encoding="utf-8", errors="replace",
    )
    return p.returncode, (p.stdout + p.stderr).strip()


def iter_entries(base: Path):
    """遍历目录产出文件（跳过 SKIP_DIRS 与隐藏目录）。"""
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for fn in filenames:
            yield Path(dirpath) / fn


def parse_header(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for key in ("项目名称", "项目类型", "技术栈", "规范版本"):
        m = re.search(rf"^-\s*{key}[：:]\s*(.+)$", text, re.M)
        if m:
            out[key] = m.group(1).strip()
    return out


def parse_structure(text: str) -> list[tuple[str, str, str]] | None:
    """解析 AGENTS.md 的 structure 区块；返回 [(路径, 职责, 入库)]，无区块返回 None（1.x 老规范）。"""
    m = re.search(r"<!--\s*structure:begin\s*-->(.*?)<!--\s*structure:end\s*-->", text, re.S)
    if not m:
        return None
    rows: list[tuple[str, str, str]] = []
    for line in m.group(1).splitlines():
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if len(cells) < 3 or all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
            continue
        path = cells[0].strip("`").strip()
        if not path or path in ("路径", "位置"):
            continue
        rows.append((path, cells[1], cells[2]))
    return rows


def in_releases(f: Path, root: Path) -> bool:
    try:
        return "releases" in f.relative_to(root).parts[:-1]
    except ValueError:
        return False


def is_review_report(f: Path, root: Path) -> bool:
    """project-review 产出的审查报告本身豁免 AI 痕迹与敏感词示例引用误报。"""
    try:
        rel = f.relative_to(root).as_posix()
    except ValueError:
        return False
    return rel in ("docs/审查报告.md", "审查报告.md")


def is_log_exempt(f: Path) -> bool:
    """判断是否豁免逐文件 .log.md（原件快照、样板空文件、机器生成产物）。"""
    if f.name.startswith(".") or f.name.endswith(".log.md"):
        return True
    if f.name in LOG_EXEMPT_NAMES:
        return True
    low = f.name.lower()
    if any(low.endswith(sfx) for sfx in LOG_EXEMPT_SUFFIXES):
        return True
    return f.suffix.lower() in ORIGINAL_EXTS


def find_companion_log(f: Path) -> Path | None:
    """查找正式文件的同名日志：优先 <主名>.log.md，同时兼容 <全名>.log.md（用于同目录同主名多扩展名）。"""
    p1 = f.parent / (f.stem + ".log.md")
    if p1.exists():
        return p1
    p2 = f.parent / (f.name + ".log.md")
    if p2.exists():
        return p2
    return None


def default_log_path(f: Path) -> Path:
    return f.parent / (f.stem + ".log.md")


def is_code_dir(d: Path, root: Path) -> bool:
    try:
        top = d.relative_to(root).parts[0].lower()
    except (ValueError, IndexError):
        return False
    return top in ("code", "src", "scripts", "lib", "pkg", "cmd", "app", "tests")

#!/usr/bin/env python3
"""project-init: 给项目立底线（git + 安全门禁 + 规范 + 三层留痕 + 恢复点），结构按 profile 声明。

用法:
    python init_project.py [目标目录] [选项]                建立底线（默认 profile=minimal）
    python init_project.py [目标目录] --adopt [--apply]     接管已有项目：补底线 + 输出/执行迁移建议
    python init_project.py [目标目录] --upgrade             规范模板升级：保留自定义章节，diff 写入 tmp/
    python init_project.py [目标目录] --install-hook        单独为已有 git 项目安装/更新 pre-commit 安全门禁

选项:
    --profile NAME  minimal(默认) | docs | software   目录结构预设
    --dirs "a:用途"                                   追加自定义顶层目录（可反复给）
    --type DESC     项目类型：软件 | 文档 | 混合（默认由 profile 推断，含「软件」才启用开发流程）
    --model ID      当前 agent 的模型官方名，写入首条日志与首次提交署名（强烈建议传）
    --name NAME     项目名，默认取目录名
    --stack DESC    技术栈，写入 AGENTS.md
    --for SPEC      agent 入口：none(默认，按需由各 agent 自建) | all | claude,gemini,...
    --no-hook       跳过 .git/hooks/pre-commit 安全门禁安装
    --force         覆盖已存在的规范文件 / 自定义 hook
    --no-git        跳过 git init（违反底线，仅极特殊场景）
    --json          以结构化 JSON 输出执行结果
    -v, --version   输出规范模板版本
"""
from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import shutil
import stat
import sys
import tempfile
from datetime import datetime
from pathlib import Path

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from _common import (
    CODE_EXTS,
    DOC_EXTS,
    HOOK_MARKER,
    MEMORY_TPL,
    PRE_COMMIT_HOOK,
    README_TPL,
    SKILL_DIR,
    SKIP_DIRS,
    TMP_EXTS,
    UNTRACKED_DIRS,
    VERSION,
    ensure_utf8_stdio,
    iter_entries,
    parse_structure,
    run_git,
)

ensure_utf8_stdio()

TEMPLATE = SKILL_DIR / "assets" / "AGENTS.template.md"
SOFTWARE_TPL_DIR = SKILL_DIR / "assets" / "software"
SECTION_SOFTWARE = SKILL_DIR / "assets" / "sections" / "software.md"
SECTION_PLAIN = SKILL_DIR / "assets" / "sections" / "plain.md"

PROFILES: dict[str, dict] = {
    "minimal": {"type": "文档", "dirs": []},
    "docs": {"type": "文档", "dirs": [
        ("docs/", "正式文档与交付物", "是"),
        ("tmp/", "临时区：一次性脚本、草稿、原始数据、中间输出", "否"),
    ]},
    "software": {"type": "软件", "dirs": [
        ("docs/", "正式文档：顶层文档、功能文档、交付快照", "是"),
        ("code/", "项目正式代码与测试", "是"),
        ("tmp/", "临时区：一次性脚本、草稿、原始数据、中间输出", "否"),
    ]},
}
MEMORY_ROW = ("memory/", "项目记忆与日志：MEMORY.md（含恢复点）+ 当日日志", "是")
README_ROW = ("README.md", "项目入口说明：是什么、怎么用、指向规范与记忆", "是")

POINTER_BODY = (
    "# 项目规范入口\n\n"
    "开始本项目任何工作前，先完整阅读项目根目录的 `AGENTS.md`——"
    "它是本项目全部协作规范的唯一来源，必须严格遵守。\n"
)
ADAPTERS: dict[str, dict[str, str]] = {
    "claude": {
        "path": "CLAUDE.md",
        "body": "# 项目规范入口\n\n@AGENTS.md\n\n> 上一行是 Claude Code 的导入语法。若未生效，请完整阅读 AGENTS.md 并严格遵守。\n",
    },
    "gemini": {"path": "GEMINI.md", "body": POINTER_BODY},
    "qwen": {"path": "QWEN.md", "body": POINTER_BODY},
    "cursor": {
        "path": ".cursor/rules/project-rules.mdc",
        "body": "---\nalwaysApply: true\n---\n\n" + POINTER_BODY,
    },
    "windsurf": {"path": ".windsurfrules", "body": POINTER_BODY},
    "cline": {"path": ".clinerules", "body": POINTER_BODY},
    "copilot": {"path": ".github/copilot-instructions.md", "body": POINTER_BODY},
}

KEEP_ROOT = {
    "AGENTS.md", "CLAUDE.md", "GEMINI.md", "QWEN.md", "MEMORY.md", "README.md",
    ".gitignore", ".gitattributes", ".editorconfig", ".env", ".env.example",
    "Makefile", "Dockerfile", "docker-compose.yml", "docker-compose.yaml",
    "package.json", "package-lock.json", "pnpm-lock.yaml", "yarn.lock",
    "pyproject.toml", "setup.py", "setup.cfg", "requirements.txt", "requirements-dev.txt",
    "poetry.lock", "uv.lock", "Pipfile", "Pipfile.lock", "environment.yml", "MANIFEST.in",
}
KEEP_PREFIX = ("README", "LICENSE", "CHANGELOG")

STANDARD_SECTION_NUMS = {"0", "1", "2", "3", "4", "5", "6", "7"}


def with_readme_row(rows: list[tuple[str, str, str]]) -> list[tuple[str, str, str]]:
    """确保结构表登记 README.md（新项目与升级的老项目都补上）。"""
    if any(p.rstrip("/") == "README.md" for p, _, _ in rows):
        return rows
    return [README_ROW] + list(rows)


def gitignore_text(untracked: list[str]) -> str:
    head = ""
    if untracked:
        head = "# 临时区不入库（随时可清空）\n" + "".join(f"{d}/\n" for d in untracked)
    return head + """# 本地可恢复回收暂存区
_trash/
# 密钥与凭据（严禁入库）
.env
.env.*
!.env.example
*.pem
*.key
# 操作系统垃圾
Thumbs.db
desktop.ini
.DS_Store
# Office 锁文件
~$*
# 常见运行产物
__pycache__/
*.pyc
.venv/
node_modules/
dist/
build/
"""


def ensure_gitignore(root: Path, untracked: list[str], force: bool) -> str:
    """新建或幂等补齐关键安全忽略项（.env / *.pem / *.key / _trash/ / 声明的临时区）。"""
    gi = root / ".gitignore"
    if not gi.exists() or force:
        gi.write_text(gitignore_text(untracked), encoding="utf-8", newline="\n")
        return "created"
    cur = gi.read_text(encoding="utf-8", errors="replace")
    existing = {ln.strip() for ln in cur.splitlines()}
    required = [f"{d}/" for d in untracked] + ["_trash/", ".env", ".env.*", "!.env.example", "*.pem", "*.key"]
    missing = [pat for pat in required if pat not in existing]
    if not missing:
        return "skipped"
    sep = "" if not cur or cur.endswith("\n") else "\n"
    addon = f"{sep}\n# project-init safety\n" + "\n".join(missing) + "\n"
    gi.write_text(cur + addon, encoding="utf-8", newline="\n")
    return "updated"


def install_hook(root: Path, force: bool = False) -> str:
    """安装或更新 .git/hooks/pre-commit 轻量安全门禁；不覆盖非本工具管理的自定义 hook。"""
    git_dir = root / ".git"
    if not git_dir.is_dir():
        return "no-git"
    hooks_dir = git_dir / "hooks"
    hooks_dir.mkdir(parents=True, exist_ok=True)
    hook = hooks_dir / "pre-commit"
    if hook.exists():
        cur = hook.read_text(encoding="utf-8", errors="replace")
        if HOOK_MARKER not in cur and not force:
            return "preserved-custom"
        if cur == PRE_COMMIT_HOOK:
            return "up-to-date"
        status = "updated"
    else:
        status = "installed"
    hook.write_bytes(PRE_COMMIT_HOOK.encode("utf-8"))
    try:
        mode = hook.stat().st_mode
        os.chmod(hook, mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    except OSError:
        pass
    return status


def parse_structure_rows(text: str) -> list[tuple[str, str, str]] | None:
    return parse_structure(text)


def render_template(project_name: str, ptype: str, stack: str,
                    rows: list[tuple[str, str, str]]) -> str:
    tpl = TEMPLATE.read_text(encoding="utf-8") if TEMPLATE.exists() else \
        "# 项目协作规范\n\n（模板缺失，请补全 assets/AGENTS.template.md）\n"
    table = "\n".join(f"| `{p}` | {u} | {t} |" for p, u, t in rows)
    sec = SECTION_SOFTWARE if "软件" in ptype else SECTION_PLAIN
    software_section = sec.read_text(encoding="utf-8").rstrip() if sec.exists() else "## 5. 开发流程\n\n（缺失）\n"
    return (tpl.replace("{{PROJECT_NAME}}", project_name)
               .replace("{{PROJECT_TYPE}}", ptype)
               .replace("{{TECH_STACK}}", stack)
               .replace("{{VERSION}}", VERSION)
               .replace("{{STRUCTURE_ROWS}}", table)
               .replace("{{SOFTWARE_SECTION}}", software_section))


def extract_custom_sections(text: str) -> list[tuple[str, str]]:
    """提取原 AGENTS.md 中除标准 0..7 节以外的项目自定义 `## ` 章节，升级时予以保留。"""
    lines = text.splitlines()
    starts: list[tuple[int, str]] = []
    for idx, ln in enumerate(lines):
        if ln.startswith("## "):
            starts.append((idx, ln[3:].strip()))
    custom: list[tuple[str, str]] = []
    for k, (st, heading) in enumerate(starts):
        end = starts[k + 1][0] if k + 1 < len(starts) else len(lines)
        m_num = re.match(r"^(\d+)\b", heading)
        if m_num and m_num.group(1) in STANDARD_SECTION_NUMS:
            continue
        body_lines = lines[st:end]
        # 去掉末尾的全局分隔线与页脚声明（新模板自带）
        while body_lines and (body_lines[-1].strip() in ("", "---") or body_lines[-1].strip().startswith("*本规范由")):
            body_lines.pop()
        if body_lines:
            custom.append((heading, "\n".join(body_lines)))
    return custom


def adopt_plan(root: Path, rows: list[tuple[str, str, str]]) -> list[dict]:
    """对根目录散落文件给出迁移建议：落到结构表声明的目录，或标「需人工判断」。"""
    dirs = [p.rstrip("/") for p, _, _ in rows if p.endswith("/")]
    doc_dir = next((d for d in dirs if d in ("docs", "doc", "文档")), None)
    code_dir = next((d for d in dirs if d in ("code", "src")), None)
    tmp_dir = next((d for d in dirs if d in ("tmp", "temp")), None)
    plan: list[dict] = []
    for entry in sorted(root.iterdir()):
        nm = entry.name
        if entry.is_dir():
            if nm in dirs or nm.startswith(".") or nm in SKIP_DIRS:
                continue
            n = sum(1 for _ in iter_entries(entry))
            plan.append({"path": nm + "/", "dest": "?", "reason": f"未知目录（含 {n} 个文件），归属需人工判断"})
            continue
        if nm.startswith(".") or nm in KEEP_ROOT or nm.startswith(KEEP_PREFIX):
            continue
        ext = entry.suffix.lower()
        if ext in DOC_EXTS and doc_dir:
            plan.append({"path": nm, "dest": doc_dir + "/", "reason": "文档类扩展名"})
        elif ext in CODE_EXTS and code_dir:
            plan.append({"path": nm, "dest": code_dir + "/", "reason": "代码类扩展名"})
        elif ext in TMP_EXTS and tmp_dir:
            plan.append({"path": nm, "dest": tmp_dir + "/", "reason": "数据/媒体/临时产物"})
        else:
            plan.append({"path": nm, "dest": "?", "reason": "无法判断（或结构表未声明对应目录），需人工分类"})
    return plan


def apply_plan(root: Path, plan: list[dict]) -> tuple[list[str], list[str]]:
    actions: list[str] = []
    problems: list[str] = []
    for item in plan:
        if item["dest"] == "?":
            continue
        src = root / item["path"]
        if not src.is_file():
            continue
        dest_dir = root / item["dest"]
        dest_dir.mkdir(exist_ok=True)
        target = dest_dir / src.name
        if target.exists():
            problems.append(f"目标已存在，跳过: {item['dest']}{src.name}")
            continue
        if (root / ".git").is_dir():
            rc, _ = run_git(root, "mv", str(src), str(target))
            if rc == 0:
                actions.append(f"{src.name} -> {item['dest']}")
                continue
        shutil.move(str(src), str(target))
        actions.append(f"{src.name} -> {item['dest']}")
    return actions, problems


def print_adopt_report(root: Path, plan: list[dict], applied: bool) -> tuple[list[str], list[str]]:
    print("\n=== 接管分析 ===")
    for it in plan:
        label = "需人工判断" if it["dest"] == "?" else f"建议 {it['dest']}"
        print(f"  {label:12s} {it['path']:42s} {it['reason']}")
    if not plan:
        print("  未发现需要迁移的散落文件")
    if applied:
        actions, problems = apply_plan(root, plan)
        print(f"\n=== 已移动 {len(actions)} 项 ===")
        for a in actions:
            print("  " + a)
        for p in problems:
            print("  [跳过] " + p)
        print("提醒: 移动后先 git status 核对，显式指定路径提交（禁止 git add -A），并在当日日志记一笔迁移。")
        return actions, problems
    print("\n以上仅为建议，未移动任何文件。确认后加 --apply 执行（只动结构表声明过的目录，「需人工判断」项不动）。")
    return [], []


def do_upgrade(root: Path, as_json: bool = False) -> int:
    agents = root / "AGENTS.md"
    if not agents.exists():
        msg = f"{root} 下没有 AGENTS.md，无规范可升级（如需初始化请去掉 --upgrade）"
        if as_json:
            print(json.dumps({"ok": False, "error": msg}, ensure_ascii=False, indent=2))
        else:
            print(f"[升级] {msg}")
        return 1
    cur = agents.read_text(encoding="utf-8", errors="replace")

    def field(pat: str, default: str) -> str:
        m = re.search(pat, cur, re.M)
        v = m.group(1).strip() if m else ""
        return v if v and not v.startswith("（") else default

    name = field(r"^-\s*项目名称[：:]\s*(.+)$", root.name)
    stack = field(r"^-\s*技术栈[：:]\s*(.+)$", "（未填写；可编辑本行或用 --stack 指定）")
    ptype = field(r"^-\s*项目类型[：:]\s*(.+)$", "")
    mver = re.search(r"规范版本[：:]\s*(\S+)", cur)
    curver = mver.group(1) if mver else "未知"

    rows = parse_structure_rows(cur)
    if rows is None:  # 1.x：按实际存在的经典目录推断
        rows = [MEMORY_ROW]
        for d, u, t in PROFILES["software"]["dirs"]:
            if (root / d.rstrip("/")).is_dir():
                rows.append((d, u, t))
        if not ptype:
            ptype = "软件"
    if not ptype:
        ptype = "软件" if any(p.startswith(("code/", "src/")) for p, _, _ in rows) else "文档"
    rows = with_readme_row(rows)

    new = render_template(name, ptype, stack, rows)
    custom_sections = extract_custom_sections(cur)
    if custom_sections:
        extra_blob = "\n\n".join(body for _, body in custom_sections)
        footer_idx = new.rfind("\n---\n")
        if footer_idx >= 0:
            new = new[:footer_idx] + "\n\n" + extra_blob + new[footer_idx:]
        else:
            new = new.rstrip() + "\n\n" + extra_blob + "\n"

    if cur == new:
        if as_json:
            print(json.dumps({
                "ok": True, "status": "up-to-date",
                "current_version": curver, "target_version": VERSION,
            }, ensure_ascii=False, indent=2))
        else:
            print(f"[升级] 已是最新规范版本 {VERSION}，无需操作")
        return 0

    diff = list(difflib.unified_diff(
        cur.splitlines(), new.splitlines(),
        fromfile=f"AGENTS.md（当前 {curver}）",
        tofile=f"AGENTS.md（新模板 {VERSION}）", lineterm="",
    ))
    tmp_declared = any(p.rstrip("/") == "tmp" for p, _, _ in rows)
    if tmp_declared:
        out = root / "tmp" / "AGENTS.new.md"
    else:
        out = Path(tempfile.gettempdir()) / f"{root.name}-AGENTS.new.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(new, encoding="utf-8", newline="\n")

    if as_json:
        print(json.dumps({
            "ok": True,
            "status": "diff-generated",
            "current_version": curver,
            "target_version": VERSION,
            "output_path": str(out),
            "preserved_custom_sections": [h for h, _ in custom_sections],
            "diff_lines": len(diff),
        }, ensure_ascii=False, indent=2))
        return 0

    print("\n".join(diff[:200]))
    if len(diff) > 200:
        print(f"…（diff 共 {len(diff)} 行，已截断，完整新模板见 {out}）")
    print(f"\n[升级] 当前版本 {curver} → 新模板 {VERSION}")
    if custom_sections:
        print(f"[升级] 已自动保留 {len(custom_sections)} 个项目自定义章节: "
              + ", ".join(h for h, _ in custom_sections))
    print(f"[升级] 新模板已写入 {out}；逐段核对后手动合并到 AGENTS.md"
          "（规范文件修改须经所有者确认），合并后清理该临时文件并提交。")
    if curver != "未知" and not curver.startswith(VERSION[:2]):
        print("[升级] 要点：结构表取代固定目录；新增 memory/MEMORY.md（含恢复点）；"
              "每个正式文件须配 .log.md 且条目带非空「模型：」；支持 pre-commit 安全门禁与 checkpoint 检查点。"
              "合并后可用 check_project.py --fix 补建缺失文件，用 init_project.py --install-hook 安装安全门禁。")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="项目初始化/接管/升级：立底线（git + 安全门禁 + 规范 + 三层留痕 + 恢复点）")
    ap.add_argument("-v", "--version", action="version", version=f"project-init {VERSION}")
    ap.add_argument("target", nargs="?", default=".", help="目标项目目录，默认当前目录")
    ap.add_argument("--profile", default=None, choices=sorted(PROFILES),
                    help="结构预设（默认 minimal；--adopt 时默认 software）")
    ap.add_argument("--dirs", action="append", default=[], metavar="NAME[:用途]",
                    help="追加自定义顶层目录，可反复给，如 --dirs 'assets:图片素材'")
    ap.add_argument("--type", dest="ptype", default=None, help="项目类型：软件 | 文档 | 混合")
    ap.add_argument("--model", default=None, help="当前 agent 的模型官方名，写入首条日志与首次提交署名")
    ap.add_argument("--name", default=None, help="项目名，默认取目录名")
    ap.add_argument("--stack", default=None, help="技术栈描述，写入 AGENTS.md")
    ap.add_argument("--for", dest="agents", default="none",
                    help="none(默认，由各 agent 按需自建) | all | claude,gemini,qwen,cursor,windsurf,cline,copilot")
    ap.add_argument("--adopt", action="store_true", help="接管已有项目：补底线并输出迁移建议")
    ap.add_argument("--apply", action="store_true", help="与 --adopt 连用：执行无争议的文件移动")
    ap.add_argument("--upgrade", action="store_true", help="比对规范模板版本，生成 diff 与新模板")
    ap.add_argument("--install-hook", action="store_true", help="仅安装或刷新 .git/hooks/pre-commit 安全门禁")
    ap.add_argument("--no-hook", action="store_true", help="初始化/接管时跳过 pre-commit 安全门禁安装")
    ap.add_argument("--force", action="store_true", help="覆盖已存在的规范文件或自定义 hook")
    ap.add_argument("--no-git", action="store_true", help="跳过 git 初始化（违反底线，仅极特殊场景）")
    ap.add_argument("--json", action="store_true", help="以 JSON 格式输出结果")
    args = ap.parse_args(argv)

    root = Path(args.target).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)

    if args.install_hook:
        status = install_hook(root, force=args.force)
        if args.json:
            print(json.dumps({"ok": status != "no-git", "root": str(root), "hook": status},
                             ensure_ascii=False, indent=2))
        else:
            print(f"[hook] {root}: {status}")
        return 0 if status != "no-git" else 1

    if args.upgrade:
        return do_upgrade(root, as_json=args.json)

    quiet = args.json

    def info(msg: str) -> None:
        if not quiet:
            print(msg)

    profile = args.profile or ("software" if args.adopt else "minimal")
    preset = PROFILES[profile]
    rows: list[tuple[str, str, str]] = with_readme_row([MEMORY_ROW] + list(preset["dirs"]))
    existing_dir_keys = {p.rstrip("/") for p, _, _ in rows}
    for spec in args.dirs:
        nm, _, purpose = spec.partition(":")
        nm = nm.strip().rstrip("/")
        if not nm or nm in existing_dir_keys:
            continue
        existing_dir_keys.add(nm)
        tracked = "否" if nm in UNTRACKED_DIRS else "是"
        rows.append((nm + "/", purpose.strip() or "（待补充职责）", tracked))
    dirs = [p.rstrip("/") for p, _, _ in rows if p.endswith("/")]
    untracked_dirs = [p.rstrip("/") for p, _, t in rows if p.endswith("/") and t == "否"]

    ptype = args.ptype or preset["type"]
    project_name = args.name or root.name
    stack = args.stack or "（未填写；可编辑本行或用 --stack 指定）"
    model = (args.model or "").strip()
    now = datetime.now()
    today = now.strftime("%Y-%m-%d")
    stamp = now.strftime("%Y-%m-%d %H:%M")
    who = model or "未声明（初始化脚本未收到 --model）"
    created: list[str] = []
    created_paths: list[str] = []
    skipped: list[str] = []
    had_preexisting = any(root.iterdir())

    def write(rel: str, content: str, label: str, log_purpose: str = "") -> None:
        f = root / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        if f.exists() and not args.force:
            skipped.append(label)
        else:
            f.write_text(content, encoding="utf-8", newline="\n")
            created.append(label)
            created_paths.append(rel)
        if not log_purpose:
            return
        lg = f.parent / (f.stem + ".log.md")
        if lg.exists():
            return
        lg.write_text(
            f"## {stamp} — 创建\n- 模型：{who}\n- 摘要：{log_purpose}\n- 原因：项目初始化\n",
            encoding="utf-8", newline="\n",
        )
        lg_rel = lg.relative_to(root).as_posix()
        created.append(lg_rel)
        created_paths.append(lg_rel)

    # 1) 底线：git
    new_repo = False
    if args.no_git:
        info("[git] 已按 --no-git 跳过——这违反规范底线，仅限极特殊场景")
    elif (root / ".git").exists():
        info("[git] 已是 git 仓库，跳过 init")
    else:
        rc, out = run_git(root, "init", "-b", "main")
        if rc != 0:
            rc, out = run_git(root, "init")
        info(f"[git] init: {out.splitlines()[0] if out else 'done'}")
        new_repo = True

    # 1.5) 机械安全门禁：pre-commit hook
    hook_status = "skipped"
    if not args.no_git and not args.no_hook:
        hook_status = install_hook(root, force=args.force)
        info(f"[hook] pre-commit 安全门禁: {hook_status}")

    # 2) 结构目录
    for d in dirs:
        (root / d).mkdir(exist_ok=True)
    if "docs" in dirs:
        (root / "docs" / "assets").mkdir(exist_ok=True)
        write("docs/assets/.gitkeep", "", "docs/assets/")
        write("docs/.gitkeep", "", "docs/")
    if "code" in dirs:
        write("code/.gitkeep", "", "code/")
    info(f"[目录] {', '.join(d + '/' for d in dirs)} 就绪（profile={profile}）")

    # 3) .gitignore（新建或幂等补齐安全忽略项）
    gi_status = ensure_gitignore(root, untracked_dirs, force=args.force)
    if gi_status in ("created", "updated"):
        created.append(".gitignore" + ("（补齐安全忽略项）" if gi_status == "updated" else ""))
        created_paths.append(".gitignore")
    else:
        skipped.append(".gitignore")

    # 4) AGENTS.md —— 唯一规范来源
    write("AGENTS.md", render_template(project_name, ptype, stack, rows), "AGENTS.md")

    # 5) 底线：项目长期记忆（含恢复点）+ 项目日日志
    write(
        "memory/MEMORY.md",
        MEMORY_TPL.format(name=project_name, today=today, profile=profile, model=model or "未声明"),
        "memory/MEMORY.md",
    )
    write(
        f"memory/{today}.md",
        f"## {stamp} — 项目初始化\n"
        f"- 模型：{who}\n"
        f"- 摘要：建立 git 仓库、pre-commit 安全门禁（{hook_status}）、AGENTS.md（v{VERSION}）、"
        f"项目记忆与日日志；结构 profile={profile}（{', '.join(d + '/' for d in dirs) or '仅根目录'}）\n"
        f"- 原因：项目初始化\n",
        f"memory/{today}.md",
    )

    # 6) 程序项目脚手架（仅 software 预设）；正式文件一律配同名 .log.md
    if profile == "software":
        for nm in ("PRD.md", "Design.md", "TDD.md", "开发进度.md"):
            tpl = SOFTWARE_TPL_DIR / nm
            content = tpl.read_text(encoding="utf-8") if tpl.exists() else \
                f"# {nm}\n\n（模板缺失，请补全 skill 的 assets/software/{nm}）\n"
            purpose = {
                "PRD.md": "产品需求文档：做什么、为什么做",
                "Design.md": "设计文档：整体怎么做",
                "TDD.md": "技术设计文档：选型、架构、测试策略",
                "开发进度.md": "开发进度台账：功能状态、缺陷记录、审核结论",
            }.get(nm, "顶层文档")
            write(f"docs/{nm}", content, f"docs/{nm}", log_purpose=purpose)
        (root / "docs" / "features").mkdir(exist_ok=True)
        write("docs/features/.gitkeep", "", "docs/features/")
        info("[软件] docs/ 顶层文档（PRD/Design/TDD/开发进度）与 features/ 就绪（均已配 .log.md）")

    # 7) agent 入口：默认按需自建
    sel = args.agents.strip().lower()
    if sel == "none":
        info("[入口] 未预建 agent 入口文件（按需自建，对照表见 AGENTS.md 第 7 节）")
    else:
        chosen = list(ADAPTERS) if sel == "all" else [a.strip() for a in sel.split(",") if a.strip()]
        unknown = [a for a in chosen if a not in ADAPTERS]
        if unknown:
            info(f"[警告] 未知的 agent: {', '.join(unknown)}（可选: {', '.join(ADAPTERS)}）")
        for a in chosen:
            if a in ADAPTERS:
                write(ADAPTERS[a]["path"], ADAPTERS[a]["body"], a)

    # 8) README（根目录入口说明；已存在则保留，--force 才覆盖）
    write("README.md", README_TPL.format(name=project_name), "README.md")

    # 8.5) 空的入库自定义目录补 .gitkeep
    for p, _, t in rows:
        if not p.endswith("/") or t != "是":
            continue
        base = root / p.rstrip("/")
        if base.is_dir() and not any(base.iterdir()):
            write(f"{p.rstrip('/')}/.gitkeep", "", p)

    # 9) 接管分析
    if args.adopt:
        plan = adopt_plan(root, rows)
        if args.json:
            moved, problems = apply_plan(root, plan) if args.apply else ([], [])
            print(json.dumps({
                "ok": True,
                "mode": "adopt",
                "project": project_name,
                "type": ptype,
                "profile": profile,
                "version": VERSION,
                "root": str(root),
                "hook": hook_status,
                "created": created,
                "skipped": skipped,
                "adopt_plan": plan,
                "applied": bool(args.apply),
                "moved": moved,
                "problems": problems,
            }, ensure_ascii=False, indent=2))
            return 0
        print_adopt_report(root, plan, args.apply)
        return 0

    # 10) 首次提交（显式路径添加，绝不 git add -A；临时用模型名署名）
    git_commit = "skipped"
    if new_repo:
        _, uname = run_git(root, "config", "user.name")
        _, mail = run_git(root, "config", "user.email")
        if had_preexisting:
            git_commit = "skipped-preexisting"
            info("[git] 目录原有文件，跳过自动首提（迁移确认后显式路径提交）")
        elif not mail.strip() or not (uname.strip() or model):
            git_commit = "skipped-no-identity"
            info("[git] 未配置 user.email（或缺少 user.name/--model），跳过首次提交")
        else:
            unique_paths = list(dict.fromkeys(created_paths))
            rc_add, out_add = run_git(root, "add", "--", *unique_paths)
            if rc_add != 0:
                git_commit = f"add-failed: {out_add}"
                info(f"[git] 暂存失败: {out_add}")
            else:
                rc, out = run_git(
                    root, "commit", "-m", "chore: 项目初始化（git + 规范 + 安全门禁 + 三层留痕）",
                    author=model or None,
                )
                git_commit = "ok" if rc == 0 else f"failed: {out.splitlines()[0] if out else rc}"
                info(f"[git] 首次提交: {'完成' if rc == 0 else '失败：' + (out.splitlines()[0] if out else str(rc))}")

    if args.json:
        print(json.dumps({
            "ok": True,
            "mode": "init",
            "project": project_name,
            "type": ptype,
            "profile": profile,
            "version": VERSION,
            "root": str(root),
            "hook": hook_status,
            "git_commit": git_commit,
            "created": created,
            "skipped": skipped,
        }, ensure_ascii=False, indent=2))
        return 0

    # 11) 汇总与下一步衔接
    print("\n=== 初始化完成 ===")
    print(f"项目: {project_name}    类型: {ptype}    profile: {profile}    规范版本: {VERSION}")
    print(f"目录: {root}")
    if created:
        print("已创建: " + ", ".join(created))
    if skipped:
        print("已存在而跳过（--force 可覆盖）: " + ", ".join(skipped))
    if not model:
        print("提醒: 未传 --model，日志条目记为「未声明」。开工时把模型官方名补进日志条目。")
    print("下一步: 1) 用 project-review 跑一次基线审查并把起始分记入当日日日志；"
          "2) 重大改动前用 checkpoint.py save 留检查点；3) 收工前跑 check_project.py 确认 0 错误。")
    return 0


if __name__ == "__main__":
    sys.exit(main())

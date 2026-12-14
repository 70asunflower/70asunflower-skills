#!/usr/bin/env python3
"""checkpoint.py — Agent 项目的安全检查点与非破坏性恢复工具。

用法:
    python checkpoint.py save    <项目目录> --msg "完成登录接口" --model "Gemini 4 Neon"
    python checkpoint.py list    <项目目录> [--json]
    python checkpoint.py restore <项目目录> <tag|commit> [--apply] [--branch] [--stash] [--model "..."]

安全原则:
    - save 默认要求工作区干净且巡检 0 错误，确保检查点 100% 可复现；
    - restore 默认仅做只读预演（dry-run）；加 --apply 时先自动创建备份分支
      backup/before-restore-<时间戳>，绝不执行破坏性的 git reset --hard。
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

from _common import ensure_utf8_stdio, run_git
import check_project
import log_entry

ensure_utf8_stdio()


def _slugify(text: str) -> str:
    s = re.sub(r"[^\w\u4e00-\u9fff-]+", "-", text.strip()).strip("-")
    return (s[:24] or "snap").lower()


def _err(msg: str, as_json: bool) -> int:
    if as_json:
        print(json.dumps({"ok": False, "error": msg}, ensure_ascii=False, indent=2))
    else:
        print(f"[错误] {msg}", file=sys.stderr)
    return 1


def cmd_save(args) -> int:
    root = Path(args.target).expanduser().resolve()
    if not (root / ".git").is_dir():
        return _err(f"不是 git 仓库，无法创建检查点: {root}", args.json)
    rc_head, head = run_git(root, "rev-parse", "--short", "HEAD")
    if rc_head != 0:
        return _err("仓库尚无任何提交，请先完成首次提交再创建检查点", args.json)

    _, status = run_git(root, "status", "--porcelain")
    dirty_lines = [ln for ln in status.splitlines() if ln.strip()]
    if dirty_lines and not args.allow_dirty:
        return _err(
            f"工作区有 {len(dirty_lines)} 项未提交改动；请先提交再建检查点（确保可精确复现），或传 --allow-dirty",
            args.json,
        )

    findings = check_project.run_project_check(root)
    errors = [f for f in findings if f["level"] == "E"]
    if errors and not args.allow_errors:
        return _err(
            f"巡检存在 {len(errors)} 个 E 级违规（首个：{errors[0]['kind']} {errors[0]['file']}）；"
            "请先修复再建健康检查点，或传 --allow-errors",
            args.json,
        )

    model = (args.model or "").strip()
    if not model:
        return _err("创建检查点必须提供非空 --model（模型官方名）", args.json)

    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    slug = _slugify(args.slug or args.msg)
    tag = f"ckpt/{stamp}-{slug}"
    rc_ex, _ = run_git(root, "rev-parse", "--verify", f"refs/tags/{tag}")
    if rc_ex == 0:
        tag = f"ckpt/{datetime.now().strftime('%Y%m%d-%H%M%S')}-{slug}"

    tag_msg = f"{args.msg.strip()}\n\nModel: {model}\nErrors: {len(errors)}"
    rc_tag, out_tag = run_git(root, "tag", "-a", tag, "-m", tag_msg, author=model)
    if rc_tag != 0:
        return _err(f"创建标签失败: {out_tag}", args.json)

    today = datetime.now().strftime("%Y-%m-%d")
    log_entry.append_entry(
        root / "memory" / f"{today}.md",
        f"检查点 {tag}",
        model,
        f"创建安全检查点 `{tag}`（commit `{head}`）：{args.msg.strip()}",
        "留存可恢复里程碑",
        extra=[("检查状态", f"E={len(errors)} / 总计={len(findings)}")],
    )
    log_entry.update_handoff(root, checkpoint=f"`{tag}`（commit `{head}`，{args.msg.strip()}）")

    payload = {
        "ok": True,
        "tag": tag,
        "commit": head,
        "message": args.msg.strip(),
        "model": model,
        "errors": len(errors),
        "dirty": bool(dirty_lines),
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"已创建检查点: {tag} -> commit {head}")
        print(f"已同步更新 memory/MEMORY.md 恢复点与 memory/{today}.md")
    return 0


def cmd_list(args) -> int:
    root = Path(args.target).expanduser().resolve()
    if not (root / ".git").is_dir():
        return _err(f"不是 git 仓库: {root}", args.json)
    fmt = "%(refname:short)%09%(objectname:short)%09%(creatordate:short)%09%(taggername)%09%(contents:subject)"
    rc, out = run_git(root, "for-each-ref", "--sort=-creatordate", f"--format={fmt}", "refs/tags/ckpt/*")
    if rc != 0:
        return _err(f"读取检查点失败: {out}", args.json)
    items = []
    for ln in out.splitlines():
        if not ln.strip():
            continue
        parts = ln.split("\t")
        tag = parts[0]
        _, target_sha = run_git(root, "rev-parse", "--short", f"{tag}^{{commit}}")
        items.append({
            "tag": tag,
            "commit": target_sha or (parts[1] if len(parts) > 1 else ""),
            "date": parts[2] if len(parts) > 2 else "",
            "author": parts[3] if len(parts) > 3 else "",
            "subject": parts[4] if len(parts) > 4 else "",
        })
    if args.json:
        print(json.dumps({"ok": True, "root": str(root), "count": len(items), "checkpoints": items},
                         ensure_ascii=False, indent=2))
        return 0
    if not items:
        print("尚无检查点（用 checkpoint.py save 创建）。")
        return 0
    for it in items:
        print(f"  {it['tag']:<34} {it['commit']:<9} {it['date']}  [{it['author'] or '-'}]  {it['subject']}")
    return 0


def cmd_restore(args) -> int:
    root = Path(args.target).expanduser().resolve()
    if not (root / ".git").is_dir():
        return _err(f"不是 git 仓库: {root}", args.json)

    ref = args.ref
    rc_v, target_sha = run_git(root, "rev-parse", "--short", f"{ref}^{{commit}}")
    if rc_v != 0:
        return _err(f"找不到目标检查点或提交: {ref}", args.json)
    _, cur_sha = run_git(root, "rev-parse", "--short", "HEAD")
    _, diff_stat = run_git(root, "diff", "--stat", "HEAD", f"{ref}^{{commit}}")
    _, status = run_git(root, "status", "--porcelain")
    dirty = [ln for ln in status.splitlines() if ln.strip()]

    if not args.apply:
        payload = {
            "ok": True,
            "dry_run": True,
            "current_commit": cur_sha,
            "target_ref": ref,
            "target_commit": target_sha,
            "working_tree_dirty": len(dirty),
            "diff_stat": diff_stat,
        }
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print(f"[预演] 当前 HEAD={cur_sha} -> 目标 {ref} ({target_sha})，未修改任何文件")
            if dirty:
                print(f"[提示] 当前工作区有 {len(dirty)} 项未提交改动（--apply 时需先提交或加 --stash）")
            print(diff_stat or "（与当前 HEAD 无已跟踪文件差异）")
            print("\n确认后加 --apply 执行非破坏性恢复（会自动先建 backup/before-restore-* 备份分支）。")
        return 0

    if dirty and not args.stash:
        return _err(
            f"工作区有 {len(dirty)} 项未提交改动，拒绝覆盖。请先提交或加 --stash 自动暂存后再恢复。",
            args.json,
        )

    stashed = False
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    if dirty and args.stash:
        rc_st, out_st = run_git(root, "stash", "push", "-u", "-m", f"project-init-before-restore-{ts}")
        if rc_st != 0:
            return _err(f"自动 stash 失败: {out_st}", args.json)
        stashed = True

    backup_branch = f"backup/before-restore-{ts}"
    rc_bk, out_bk = run_git(root, "branch", backup_branch, "HEAD")
    if rc_bk != 0:
        return _err(f"创建安全备份分支失败，已中止恢复: {out_bk}", args.json)

    if args.branch:
        restore_branch = f"restore/{_slugify(ref)}-{ts}"
        rc_co, out_co = run_git(root, "checkout", "-b", restore_branch, f"{ref}^{{commit}}")
        if rc_co != 0:
            return _err(f"切出恢复分支失败: {out_co}", args.json)
        mode_desc = f"已切出新分支 {restore_branch}（原 HEAD 已备份至 {backup_branch}）"
    else:
        restore_branch = None
        rc_co, out_co = run_git(root, "checkout", f"{ref}^{{commit}}", "--", ".")
        if rc_co != 0:
            return _err(f"恢复工作区文件失败: {out_co}", args.json)
        mode_desc = f"已将跟踪文件恢复至 {ref} ({target_sha})（未破坏历史，原 HEAD 已备份至 {backup_branch}）"

    model = (args.model or "").strip() or "未知"
    today = datetime.now().strftime("%Y-%m-%d")
    log_entry.append_entry(
        root / "memory" / f"{today}.md",
        f"恢复检查点 {ref}",
        model,
        f"从 `{ref}`（`{target_sha}`）执行非破坏性恢复；原 `HEAD`（`{cur_sha}`）已备份至分支 `{backup_branch}`",
        "回退至安全检查点",
    )

    payload = {
        "ok": True,
        "dry_run": False,
        "target_ref": ref,
        "target_commit": target_sha,
        "previous_commit": cur_sha,
        "backup_branch": backup_branch,
        "restore_branch": restore_branch,
        "stashed": stashed,
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(mode_desc)
        if stashed:
            print("未提交改动已保存至 git stash，可用 git stash list 查看。")
        print(f"已记录至 memory/{today}.md；确认无误后显式提交本次恢复。")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="安全检查点与非破坏性恢复（save / list / restore）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    ps = sub.add_parser("save", help="在干净且健康的提交上创建 ckpt/* 检查点标签")
    ps.add_argument("target", nargs="?", default=".", help="项目目录")
    ps.add_argument("--msg", required=True, help="里程碑说明")
    ps.add_argument("--model", required=True, help="当前模型官方名")
    ps.add_argument("--slug", default="", help="可选标签短名（默认由 --msg 生成）")
    ps.add_argument("--allow-dirty", action="store_true", help="允许工作区有未提交改动（不推荐）")
    ps.add_argument("--allow-errors", action="store_true", help="允许存在巡检 E 级错误时打标签（不推荐）")
    ps.add_argument("--json", action="store_true")
    ps.set_defaults(fn=cmd_save)

    pl = sub.add_parser("list", help="列出全部 ckpt/* 安全检查点")
    pl.add_argument("target", nargs="?", default=".", help="项目目录")
    pl.add_argument("--json", action="store_true")
    pl.set_defaults(fn=cmd_list)

    pr = sub.add_parser("restore", help="从检查点非破坏性恢复（默认预演，加 --apply 执行）")
    pr.add_argument("target", nargs="?", default=".", help="项目目录")
    pr.add_argument("ref", help="目标检查点标签或 commit SHA")
    pr.add_argument("--apply", action="store_true", help="实际执行恢复（自动先建备份分支）")
    pr.add_argument("--branch", action="store_true", help="切出新恢复分支而非在当前分支恢复文件")
    pr.add_argument("--stash", action="store_true", help="恢复前自动 stash 未提交改动")
    pr.add_argument("--model", default="", help="记录恢复日志的模型名")
    pr.add_argument("--json", action="store_true")
    pr.set_defaults(fn=cmd_restore)

    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())

# -*- coding: utf-8 -*-
"""Automated test suite for project-init (zero external dependencies).

Run: python -B tests/test_project_init.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
SCRIPTS = SKILL_DIR / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import check_project
import cleanup_candidates
import ensure_rule
from _common import VERSION, run_git


def _run(script: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-B", str(SCRIPTS / script), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
    )


class TestInitAndCheck(unittest.TestCase):
    def test_minimal_and_software_init_pass_check_with_zero_errors(self):
        with tempfile.TemporaryDirectory() as td:
            p_min = Path(td) / "pi-min"
            r = _run("init_project.py", str(p_min), "--model", "TestModel-1", "--json")
            self.assertEqual(r.returncode, 0, r.stderr)
            meta = json.loads(r.stdout)
            self.assertTrue(meta["ok"])
            self.assertEqual(meta["version"], VERSION)
            self.assertIn(meta["hook"], ("installed", "updated"))
            self.assertIn(".env", (p_min / ".gitignore").read_text(encoding="utf-8"))
            self.assertIn("当前状态与恢复点", (p_min / "memory" / "MEMORY.md").read_text(encoding="utf-8"))

            rc = _run("check_project.py", str(p_min), "--json")
            self.assertEqual(rc.returncode, 0, rc.stdout)
            findings = json.loads(rc.stdout)
            self.assertEqual([f for f in findings if f["level"] in ("E", "W")], [])

            p_sw = Path(td) / "pi-sw"
            rs = _run("init_project.py", str(p_sw), "--profile", "software",
                      "--dirs", "assets:图片素材", "--model", "TestModel-1", "--json")
            self.assertEqual(rs.returncode, 0, rs.stderr)
            for doc in ("PRD.md", "Design.md", "TDD.md", "开发进度.md"):
                self.assertTrue((p_sw / "docs" / doc).exists())
                self.assertTrue((p_sw / "docs" / (Path(doc).stem + ".log.md")).exists())
            rc2 = _run("check_project.py", str(p_sw), "--json")
            self.assertEqual(rc2.returncode, 0, rc2.stdout)

    def test_readme_is_baseline_generated_and_fixable(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "readme-proj"
            r = _run("init_project.py", str(p), "--model", "TestModel-1", "--json")
            self.assertEqual(r.returncode, 0, r.stderr)
            readme = p / "README.md"
            self.assertTrue(readme.exists())
            text = readme.read_text(encoding="utf-8")
            self.assertIn("# readme-proj", text)
            self.assertIn("[AGENTS.md](AGENTS.md)", text)
            agents = (p / "AGENTS.md").read_text(encoding="utf-8")
            self.assertIn("| `README.md` |", agents)

            readme.unlink()
            res = check_project.run_project_check(p)
            self.assertIn("缺 README", {f["kind"] for f in res if f["level"] == "W"})
            rf = _run("check_project.py", str(p), "--fix", "--model", "TestModel-1", "--json")
            self.assertEqual(rf.returncode, 0, rf.stdout + rf.stderr)
            data = json.loads(rf.stdout)
            self.assertIn("补建 README.md", data["fix_actions"])
            self.assertTrue(readme.exists())
            self.assertNotIn("缺 README", {f["kind"] for f in data["findings"]})

            p2 = Path(td) / "adopt-readme"
            p2.mkdir()
            (p2 / "notes.md").write_text("# Notes\n", encoding="utf-8")
            ra = _run("init_project.py", str(p2), "--adopt", "--model", "TestModel-1", "--json")
            self.assertEqual(ra.returncode, 0, ra.stderr)
            self.assertTrue((p2 / "README.md").exists())

    def test_check_accuracy_code_vs_doc_review_exempt_and_empty_model(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "acc"
            _run("init_project.py", str(p), "--profile", "software", "--model", "TestModel-1")

            # Valid code filenames with v2 / copy / new must NOT trigger versionish E
            (p / "code" / "api_v2.py").write_text("x = 1\n", encoding="utf-8")
            (p / "code" / "api_v2.log.md").write_text("## 2026-12-14 10:00 — 创建\n- 模型：TestModel-1\n", encoding="utf-8")
            (p / "code" / "deep_copy.py").write_text("y = 2\n", encoding="utf-8")
            (p / "code" / "deep_copy.py.log.md").write_text("## 2026-12-14 10:00 — 创建\n- 模型：TestModel-1\n", encoding="utf-8")
            # __init__.py should be exempt from companion log
            (p / "code" / "__init__.py").write_text("", encoding="utf-8")
            # docs/审查报告.md quoting AI phrase must be exempt
            (p / "docs" / "审查报告.md").write_text("# 审查报告\n命中「作为一个AI」\n", encoding="utf-8")
            (p / "docs" / "审查报告.log.md").write_text("## 2026-12-14 10:00 — 创建\n- 模型：TestModel-1\n", encoding="utf-8")

            res = check_project.run_project_check(p)
            errs = [f for f in res if f["level"] == "E"]
            self.assertEqual(errs, [], f"unexpected E findings: {errs}")

            # Now inject real violations: placeholder content, trailing comment AI, empty model, doc _v2
            (p / "docs" / "报告_v2.md").write_text("此处省略一万字\n", encoding="utf-8")
            (p / "docs" / "报告_v2.log.md").write_text("## 2026-12-14 10:00 — 创建\n- 模型：\n", encoding="utf-8")
            (p / "code" / "api_v2.py").write_text("x = 1  # 希望对您有帮助\n", encoding="utf-8")

            res2 = check_project.run_project_check(p)
            kinds = {(f["level"], f["kind"]) for f in res2}
            self.assertIn(("E", "版本副本增殖"), kinds)
            self.assertIn(("E", "占位残留"), kinds)
            self.assertIn(("E", "日志缺模型"), kinds)
            self.assertIn(("E", "注释AI痕迹"), kinds)

    def test_fix_preserves_existing_log_and_valid_json_and_status_alignment(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "fixme"
            _run("init_project.py", str(p), "--profile", "software", "--model", "TestModel-1")
            # Keep PRD.log.md with history, remove PRD.md, add an in-progress feature row
            old_hist = "## 2026-01-01 09:00 — 历史条目\n- 模型：OldModel\n- 摘要：旧记录\n"
            (p / "docs" / "PRD.log.md").write_text(old_hist, encoding="utf-8")
            (p / "docs" / "PRD.md").unlink()
            prog = p / "docs" / "开发进度.md"
            prog.write_text(
                prog.read_text(encoding="utf-8").replace(
                    "| 1 | （示例）用户登录 | 待办 | docs/features/用户登录.md | — | — | 尚未开发 |",
                    "| 1 | 登录模块 | 开发中 | docs/features/登录模块.md | — | — | 开发中 |",
                ),
                encoding="utf-8",
            )
            r = _run("check_project.py", str(p), "--fix", "--model", "TestModel-1", "--json")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            data = json.loads(r.stdout)  # MUST be valid JSON even with --fix!
            self.assertIn("fix_actions", data)
            self.assertIn("findings", data)
            self.assertEqual([f for f in data["findings"] if f["level"] == "E"], [])
            # Old PRD.log.md history must be preserved, not overwritten
            prd_log = (p / "docs" / "PRD.log.md").read_text(encoding="utf-8")
            self.assertIn("OldModel", prd_log)
            self.assertIn("TestModel-1", prd_log)
            # Feature doc created with matching status 开发中
            self.assertIn("- 状态：开发中", (p / "docs" / "features" / "登录模块.md").read_text(encoding="utf-8"))


class TestCleanupAndEnsureRule(unittest.TestCase):
    def test_cleanup_skips_git_and_unrelated_pdfs(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            (p / ".git").mkdir()
            (p / ".git" / "packed.bak").write_text("x", encoding="utf-8")
            (p / "node_modules").mkdir()
            (p / "node_modules" / "pkg_v2.js").write_text("x", encoding="utf-8")
            # Two UNRELATED PDFs must NOT be flagged as replacing each other
            (p / "paper_alpha.pdf").write_text("a", encoding="utf-8")
            time.sleep(0.02)
            (p / "paper_beta.pdf").write_text("b", encoding="utf-8")
            # Same-chain versioned PDFs SHOULD be flagged
            (p / "report_v1.pdf").write_text("1", encoding="utf-8")
            time.sleep(0.02)
            (p / "report_v2.pdf").write_text("2", encoding="utf-8")
            # Baseline + versioned doc pair
            (p / "spec.md").write_text("base", encoding="utf-8")
            time.sleep(0.02)
            (p / "spec_v2.md").write_text("v2", encoding="utf-8")

            rows = cleanup_candidates.collect(p, keep_backups=1)
            names = {Path(r["path"]).name for r in rows}
            self.assertNotIn("packed.bak", names)
            self.assertNotIn("pkg_v2.js", names)
            self.assertNotIn("paper_alpha.pdf", names)
            self.assertNotIn("paper_beta.pdf", names)
            self.assertIn("report_v1.pdf", names)
            self.assertIn("spec.md", names)
            r_json = _run("cleanup_candidates.py", str(p), "--json")
            self.assertEqual(r_json.returncode, 0)
            self.assertTrue(json.loads(r_json.stdout)["ok"])

    def test_ensure_rule_malformed_marker_order_safe(self):
        malformed = f"{ensure_rule.END}\nsome text\n{ensure_rule.BEGIN}\n"
        self.assertIsNone(ensure_rule.current_block(malformed))
        valid = f"head\n{ensure_rule.BEGIN}\nbody\n{ensure_rule.END}\ntail\n"
        self.assertIsNotNone(ensure_rule.current_block(valid))


class TestHookUpgradeLogAndCheckpoint(unittest.TestCase):
    def test_pre_commit_hook_blocks_secret_and_temp_files(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "hooked"
            _run("init_project.py", str(p), "--profile", "docs", "--model", "TestModel-1")
            # Ensure git identity exists for commit test
            run_git(p, "config", "user.email", "test@example.com")
            run_git(p, "config", "user.name", "Tester")

            # Attempt to force-stage .env -> must be blocked by pre-commit hook!
            (p / ".env").write_text("SECRET=123\n", encoding="utf-8")
            run_git(p, "add", "-f", ".env")
            rc, out = run_git(p, "commit", "-m", "test: add env")
            self.assertNotEqual(rc, 0, f"hook should block .env commit: {out}")
            self.assertIn("BLOCK", out)
            run_git(p, "reset", "HEAD", ".env")

            # Attempt to force-stage tmp/junk.txt -> must be blocked!
            (p / "tmp" / "junk.txt").write_text("temp\n", encoding="utf-8")
            run_git(p, "add", "-f", "tmp/junk.txt")
            rc2, out2 = run_git(p, "commit", "-m", "test: add tmp")
            self.assertNotEqual(rc2, 0, f"hook should block tmp/ commit: {out2}")
            run_git(p, "reset", "HEAD", "tmp/junk.txt")

    def test_upgrade_preserves_custom_sections_and_adopt_updates_gitignore(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "adopt-upg"
            p.mkdir()
            (p / ".gitignore").write_text("*.pyc\n", encoding="utf-8")
            (p / "notes.md").write_text("# Notes\n", encoding="utf-8")
            r = _run("init_project.py", str(p), "--adopt", "--model", "TestModel-1", "--json")
            self.assertEqual(r.returncode, 0, r.stderr)
            gi = (p / ".gitignore").read_text(encoding="utf-8")
            self.assertIn("*.pyc", gi)
            self.assertIn(".env", gi)
            self.assertIn("tmp/", gi)

            # Simulate an older version + custom section 8 in AGENTS.md
            agents = p / "AGENTS.md"
            old_text = agents.read_text(encoding="utf-8").replace(VERSION, "2.0.0")
            old_text = old_text.replace("\n---\n", "\n## 8. 领域自定义约定\n\n必须保留这段业务规则。\n\n---\n")
            agents.write_text(old_text, encoding="utf-8")

            ru = _run("init_project.py", str(p), "--upgrade", "--json")
            self.assertEqual(ru.returncode, 0, ru.stderr)
            uinfo = json.loads(ru.stdout)
            self.assertEqual(uinfo["status"], "diff-generated")
            self.assertIn("8. 领域自定义约定", uinfo["preserved_custom_sections"])
            new_tpl = Path(uinfo["output_path"]).read_text(encoding="utf-8")
            self.assertIn("必须保留这段业务规则。", new_tpl)

    def test_log_entry_and_checkpoint_non_destructive_restore(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "ckpt-proj"
            _run("init_project.py", str(p), "--profile", "docs", "--model", "TestModel-1")
            run_git(p, "config", "user.email", "test@example.com")
            run_git(p, "config", "user.name", "Tester")
            # Ensure initial commit exists even on machines without global git config
            rc_h, _ = run_git(p, "rev-parse", "--verify", "HEAD")
            if rc_h != 0:
                run_git(p, "add", "AGENTS.md", "README.md", ".gitignore", "memory", "docs")
                run_git(p, "commit", "-m", "chore: init")

            # Add formal doc + use log_entry.py for file log, daily log, decision & handoff
            doc = p / "docs" / "方案.md"
            doc.write_text("# 方案\n\n第一版内容。\n", encoding="utf-8")
            rl = _run(
                "log_entry.py", str(p),
                "--file", "docs/方案.md", "--daily",
                "--decision", "采用单文件脚本", "--handoff",
                "--stage", "方案 v1 完成", "--verify", "python -B tests/test.py",
                "--next", "进入评审",
                "--model", "TestModel-1", "--title", "创建方案",
                "--summary", "写完初稿", "--reason", "立项", "--json",
            )
            self.assertEqual(rl.returncode, 0, rl.stdout + rl.stderr)
            self.assertTrue(json.loads(rl.stdout)["ok"])
            self.assertTrue((p / "docs" / "方案.log.md").exists())
            mem = (p / "memory" / "MEMORY.md").read_text(encoding="utf-8")
            self.assertIn("采用单文件脚本", mem)
            self.assertIn("方案 v1 完成", mem)

            run_git(p, "add", "docs/方案.md", "docs/方案.log.md", "memory")
            rc_c, out_c = run_git(p, "commit", "-m", "docs: add plan")
            self.assertEqual(rc_c, 0, out_c)

            # Save checkpoint 1
            rs = _run("checkpoint.py", "save", str(p), "--msg", "方案初稿定版",
                      "--slug", "plan-v1", "--model", "TestModel-1", "--json")
            self.assertEqual(rs.returncode, 0, rs.stdout + rs.stderr)
            sdata = json.loads(rs.stdout)
            tag = sdata["tag"]
            self.assertTrue(tag.startswith("ckpt/"))

            # Commit memory update from save, then make a "bad" edit and commit it
            run_git(p, "add", "memory")
            run_git(p, "commit", "-m", "docs: record checkpoint")
            doc.write_text("# 方案\n\n被改坏的内容。\n", encoding="utf-8")
            run_git(p, "add", "docs/方案.md")
            run_git(p, "commit", "-m", "docs: bad edit")

            # List checkpoints
            rlist = _run("checkpoint.py", "list", str(p), "--json")
            self.assertEqual(rlist.returncode, 0)
            self.assertEqual(json.loads(rlist.stdout)["count"], 1)

            # Dry-run restore must NOT touch the file
            rdry = _run("checkpoint.py", "restore", str(p), tag, "--json")
            self.assertEqual(rdry.returncode, 0, rdry.stdout)
            self.assertTrue(json.loads(rdry.stdout)["dry_run"])
            self.assertIn("被改坏的内容", doc.read_text(encoding="utf-8"))

            # Real restore --apply must restore file AND create backup/before-restore-* branch!
            rdo = _run("checkpoint.py", "restore", str(p), tag, "--apply",
                       "--model", "TestModel-1", "--json")
            self.assertEqual(rdo.returncode, 0, rdo.stdout + rdo.stderr)
            rdata = json.loads(rdo.stdout)
            self.assertTrue(rdata["ok"])
            self.assertTrue(rdata["backup_branch"].startswith("backup/before-restore-"))
            self.assertIn("第一版内容", doc.read_text(encoding="utf-8"))
            # Verify backup branch actually exists in git and preserves the pre-restore commit!
            rc_bk, _ = run_git(p, "rev-parse", "--verify", rdata["backup_branch"])
            self.assertEqual(rc_bk, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)

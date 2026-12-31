#!/usr/bin/env python3
"""verifiable-experiment 自动化验证与反篡改测试（仅标准库）。"""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_DIR / "assets"))
sys.path.insert(0, str(SKILL_DIR / "scripts"))

import compare_overhead  # noqa: E402
import evidence  # noqa: E402
import verify_run_template as verifier  # noqa: E402


def _make_valid_l2_run(root: Path, nonce: str = "ctrl-nonce-001", source: str = "measured") -> Path:
    cfg_a = root / "cfg_a" / "exp.toml"
    cfg_b = root / "cfg_b" / "exp.toml"
    cfg_a.parent.mkdir(parents=True, exist_ok=True)
    cfg_b.parent.mkdir(parents=True, exist_ok=True)
    cfg_a.write_text("[exp]\nmode='a'\n", encoding="utf-8")
    cfg_b.write_text("[exp]\nmode='b'\n", encoding="utf-8")

    rec = evidence.RunRecorder(
        root / "runs",
        config_paths=[cfg_a, cfg_b],
        telemetry_level=2,
        nonce=nonce,
        source=source,
    )
    for i in range(3):
        with rec.measure("trials", {"step": i}):
            time.sleep(0.002)
    rec.flush()
    rows = verifier.load_jsonl(rec.dir / "raw" / "trials.jsonl")
    mean_ms = round(sum(r["duration_ms"] for r in rows) / len(rows), 6)
    output_text = "deterministic-output-ok"
    result_obj = {
        "requested": {"use_cache": True, "dtype": "fp16"},
        "effective": {"use_cache": True, "dtype": "fp16"},
        "trials_count": len(rows),
        "trials_mean_ms": mean_ms,
        "output_text": output_text,
        "output_sha256": hashlib.sha256(output_text.encode("utf-8")).hexdigest(),
    }
    rec.finalize(result_obj=result_obj, status={"ok": True, "exit_code": 0})
    return rec.dir


def _check_map(report: dict) -> dict:
    return {c["name"]: c for c in report["checks"]}


class VerifiableExperimentTests(unittest.TestCase):
    def test_valid_l2_run_and_verify_json_checksum_idempotence(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = _make_valid_l2_run(Path(tmp), nonce="abc123")
            self.assertTrue((run_dir / "raw" / "env.json").exists())
            self.assertTrue((run_dir / "config" / "exp.toml").exists())
            self.assertTrue((run_dir / "config" / "1_exp.toml").exists())

            report = verifier.verify_run(run_dir, expected_nonce="abc123")
            self.assertTrue(report["ok"], report)
            self.assertTrue((run_dir / "verify.json").exists())

            # 生成 verify.json 后再次重算 checksums，不能把 verify.json 算进去导致下次核查失败
            evidence.write_checksums(run_dir)
            sums_text = (run_dir / "checksums.sha256").read_text(encoding="utf-8")
            self.assertNotIn("verify.json", sums_text)
            report2 = verifier.verify_run(run_dir, expected_nonce="abc123")
            self.assertTrue(report2["ok"], report2)

    def test_exception_capture_and_buffer_drop_detection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "runs"
            with self.assertRaises(RuntimeError):
                with evidence.RunRecorder(root, telemetry_level=2, nonce="err1", max_buffer_events=2) as rec:
                    for i in range(4):
                        rec.event("trials", {"duration_ms": 1.0 + i})
                    raise RuntimeError("boom")
            run_dir = next(root.iterdir())
            manifest = verifier.load_json(run_dir / "manifest.json")
            status = verifier.load_json(run_dir / "status.json")
            self.assertEqual(manifest["dropped_events"], 2)
            self.assertFalse(status["ok"])
            self.assertEqual(status["exit_code"], 1)
            self.assertIn("RuntimeError", status["traceback"])

            report = verifier.verify_run(run_dir, expected_nonce="err1")
            checks = _check_map(report)
            self.assertFalse(report["ok"])
            self.assertFalse(checks["timing"]["ok"])
            self.assertFalse(checks["execution_trace"]["ok"])

    def test_tamper_integrity_unlisted_and_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = _make_valid_l2_run(Path(tmp))
            result_path = run_dir / "result.json"
            orig = result_path.read_text(encoding="utf-8")

            # 1) 改动 1 字节
            result_path.write_text(orig + " ", encoding="utf-8")
            self.assertFalse(_check_map(verifier.verify_run(run_dir))["integrity"]["ok"])
            result_path.write_text(orig, encoding="utf-8")

            # 2) 私自塞入未登记文件
            extra = run_dir / "raw" / "sneaky.txt"
            extra.write_text("hi", encoding="utf-8")
            self.assertFalse(_check_map(verifier.verify_run(run_dir))["integrity"]["ok"])
            extra.unlink()

            # 3) checksums 路径穿越
            sums = run_dir / "checksums.sha256"
            sums.write_text(sums.read_text(encoding="utf-8") + "0" * 64 + "  ../escape.txt\n", encoding="utf-8")
            self.assertFalse(_check_map(verifier.verify_run(run_dir))["integrity"]["ok"])

    def test_tamper_nonce_and_middle_event_splicing(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = _make_valid_l2_run(Path(tmp), nonce="n-ok")
            # 控制端 nonce 不匹配
            self.assertFalse(_check_map(verifier.verify_run(run_dir, expected_nonce="n-other"))["nonce"]["ok"])

            # 仅去掉中间一条事件的 nonce（模拟拼接旧日志）并重算 checksums
            trials_path = run_dir / "raw" / "trials.jsonl"
            rows = verifier.load_jsonl(trials_path)
            rows[1].pop("nonce", None)
            trials_path.write_text(
                "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8"
            )
            evidence.write_checksums(run_dir)
            report = verifier.verify_run(run_dir, expected_nonce="n-ok")
            self.assertFalse(_check_map(report)["nonce"]["ok"])

    def test_tamper_timing_monotonic_and_window(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = _make_valid_l2_run(Path(tmp))
            trials_path = run_dir / "raw" / "trials.jsonl"
            rows = verifier.load_jsonl(trials_path)

            # 调换前两条单调时间戳
            rows[0]["ts_mono_ns"], rows[1]["ts_mono_ns"] = rows[1]["ts_mono_ns"], rows[0]["ts_mono_ns"]
            trials_path.write_text(
                "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8"
            )
            evidence.write_checksums(run_dir)
            self.assertFalse(_check_map(verifier.verify_run(run_dir))["timing"]["ok"])

            # 恢复单调但把 ts_epoch 移出运行窗口 60 秒
            rows[0]["ts_mono_ns"], rows[1]["ts_mono_ns"] = rows[1]["ts_mono_ns"], rows[0]["ts_mono_ns"]
            rows[2]["ts_epoch"] += 60.0
            trials_path.write_text(
                "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8"
            )
            evidence.write_checksums(run_dir)
            self.assertFalse(_check_map(verifier.verify_run(run_dir))["timing"]["ok"])

    def test_tamper_source_config_output_and_recompute(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            mock_dir = _make_valid_l2_run(base / "m", source="mock")
            self.assertFalse(_check_map(verifier.verify_run(mock_dir))["source"]["ok"])
            self.assertTrue(verifier.verify_run(mock_dir, allow_non_measured=True)["ok"])

            run_dir = _make_valid_l2_run(base / "r")
            res_path = run_dir / "result.json"
            res = verifier.load_json(res_path)
            res["effective"]["use_cache"] = False
            res["output_text"] = "tampered-text"
            res["trials_mean_ms"] = res["trials_mean_ms"] * 1.5 + 5.0
            res_path.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
            evidence.write_checksums(run_dir)
            checks = _check_map(verifier.verify_run(run_dir))
            self.assertFalse(checks["config_compliance"]["ok"])
            self.assertFalse(checks["output_consistency"]["ok"])
            self.assertFalse(checks["recompute"]["ok"])

    def test_compare_overhead_pass_fail_and_non_measured_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs_root = Path(tmp) / "runs"
            for idx, req_s in enumerate((1.000, 1.002, 0.998)):
                rec = evidence.RunRecorder(runs_root, run_id=f"l0-{idx}", telemetry_level=0)
                rec.finalize(result_obj={"samples": [{"request_s": req_s}, {"request_s": req_s + 0.001}]},
                             status={"ok": True, "duration_s": 2.0})
            for idx, req_s in enumerate((1.003, 1.004, 1.002)):
                rec = evidence.RunRecorder(runs_root, run_id=f"l2-ok-{idx}", telemetry_level=2)
                rec.finalize(result_obj={"samples": [{"request_s": req_s}, {"request_s": req_s + 0.001}]},
                             status={"ok": True, "duration_s": 2.005})

            dirs = compare_overhead.discover_run_dirs([], runs_root)
            rep_ok = compare_overhead.compare_runs(dirs, metrics=["request_s"])
            self.assertTrue(rep_ok["ok"], rep_ok)
            self.assertIn("PASS", compare_overhead.render_markdown(rep_ok))

            # 加入高开销 L2 目录（+5%，+50ms）应判定 FAIL
            slow_root = Path(tmp) / "slow"
            for idx, req_s in enumerate((1.000, 1.001)):
                rec = evidence.RunRecorder(slow_root, run_id=f"l0-{idx}", telemetry_level=0)
                rec.finalize(result_obj={"samples": [{"request_s": req_s}]})
            for idx, req_s in enumerate((1.050, 1.055)):
                rec = evidence.RunRecorder(slow_root, run_id=f"l2-slow-{idx}", telemetry_level=2)
                rec.finalize(result_obj={"samples": [{"request_s": req_s}]})
            rep_fail = compare_overhead.compare_runs(
                compare_overhead.discover_run_dirs([], slow_root), metrics=["request_s"]
            )
            self.assertFalse(rep_fail["ok"])

            # 混入 mock 运行默认应被拒绝
            rec_mock = evidence.RunRecorder(runs_root, run_id="l2-mock", telemetry_level=2, source="mock")
            rec_mock.finalize(result_obj={"samples": [{"request_s": 1.0}]})
            rep_mock = compare_overhead.compare_runs(
                compare_overhead.discover_run_dirs([], runs_root), metrics=["request_s"]
            )
            self.assertFalse(rep_mock["ok"])
            self.assertEqual(len(rep_mock["non_measured"]), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)

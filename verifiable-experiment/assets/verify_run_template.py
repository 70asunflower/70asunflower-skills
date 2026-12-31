#!/usr/bin/env python3
"""可检验实验的核查脚本模板（仅标准库）。

复制到项目后，在 recompute() 与 reported() 里接入本项目的重算口径。
用法：
    python verify_run.py <run_dir> [--tolerance 0.01]
退出码：0 全部通过；1 存在失败项。结果写入 <run_dir>/verify.json。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import sys
import time
from pathlib import Path


def _ensure_utf8():
    for stream in (sys.stdout, sys.stderr):
        try:
            if stream and hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_obj(obj):
    raw = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def load_json(path):
    with open(path, "r", encoding="utf-8") as stream:
        return json.load(stream)


def load_jsonl(path):
    rows = []
    path = Path(path)
    if not path.exists():
        return rows
    with open(path, "r", encoding="utf-8") as stream:
        for line in stream:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def check_integrity(run_dir, manifest=None):
    sums = run_dir / "checksums.sha256"
    if not sums.exists():
        return ["缺少 checksums.sha256"]
    errors, listed = [], {}
    if manifest and manifest.get("run_id") and manifest.get("run_id") != run_dir.name:
        errors.append("manifest.run_id(%s) 与目录名(%s) 不一致" % (manifest.get("run_id"), run_dir.name))
    run_root = run_dir.resolve()
    for lineno, line in enumerate(sums.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        if "  " not in line:
            errors.append("checksums.sha256 第 %d 行格式损坏" % lineno)
            continue
        digest, rel = line.split("  ", 1)
        rel_path = Path(rel)
        if rel_path.is_absolute() or ".." in rel_path.parts:
            errors.append("checksums.sha256 含非法路径 %s" % rel)
            continue
        listed[rel] = digest.strip()
    for rel, digest in listed.items():
        path = (run_dir / rel).resolve()
        if not path.is_relative_to(run_root):
            errors.append("越界路径 %s" % rel)
        elif not path.exists():
            errors.append("缺少文件 %s" % rel)
        elif sha256_file(path) != digest:
            errors.append("哈希不符 %s" % rel)
    for path in sorted(p for p in run_dir.rglob("*") if p.is_file()):
        rel = path.relative_to(run_dir).as_posix()
        if rel not in ("checksums.sha256", "verify.json") and rel not in listed:
            errors.append("未登记文件 %s" % rel)
    return errors


def check_source(manifest, allow_non_measured=False):
    source = manifest.get("source", "measured")
    if source != "measured" and not allow_non_measured:
        return ["source=%r 非实测数据（mock/synthetic 不得进入实测归档）" % (source,)]
    return []


def check_nonce(manifest, events, expected_nonce=None):
    nonce = manifest.get("nonce")
    if not nonce:
        return ["manifest 缺少 nonce"]
    errors = []
    if expected_nonce and nonce != expected_nonce:
        errors.append("manifest.nonce 与控制端下发 --expected-nonce 不一致")
    non_empty = [(name, rows) for name, rows in events.items() if rows]
    if not non_empty:
        return errors + ["没有事件可用于核对 nonce"]
    for name, rows in non_empty:
        ordered = sorted(rows, key=lambda r: r.get("ts_mono_ns", 0))
        bad = sum(1 for r in ordered if r.get("nonce") != nonce)
        if bad:
            errors.append("%s 有 %d/%d 条事件缺失或错配 nonce" % (name, bad, len(ordered)))
    return errors


def check_timing(manifest, events):
    errors = []
    started = manifest.get("started_epoch")
    ended = manifest.get("ended_epoch")
    created_mono = manifest.get("created_mono_ns")
    if started is not None and ended is not None and ended < started:
        errors.append("ended_epoch 早于 started_epoch")
    dropped = int(manifest.get("dropped_events") or 0)
    if dropped > 0:
        errors.append("事件缓冲溢出丢弃 %d 条（dropped_events > 0）" % dropped)
    for name, rows in events.items():
        mono = [r["ts_mono_ns"] for r in rows if "ts_mono_ns" in r]
        if mono != sorted(mono):
            errors.append("%s 的 ts_mono_ns 非递增" % name)
        if created_mono is not None and mono and min(mono) < created_mono:
            errors.append("%s 存在早于 created_mono_ns 的事件" % name)
        offsets = [
            r["ts_epoch"] * 1e9 - r["ts_mono_ns"]
            for r in rows if "ts_epoch" in r and "ts_mono_ns" in r
        ]
        if offsets and max(offsets) - min(offsets) > 1e9:
            errors.append("%s 的 epoch 与 mono 锚点漂移超过 1 s" % name)
        if started is not None and ended is not None:
            outside = sum(
                1 for r in rows
                if "ts_epoch" in r and (r["ts_epoch"] < started - 2.0 or r["ts_epoch"] > ended + 2.0)
            )
            if outside:
                errors.append("%s 有 %d 条事件落在运行窗口 [started_epoch, ended_epoch] 之外" % (name, outside))
    return errors


def check_execution_trace(run_dir, manifest, status, events, level):
    errors = []
    env = manifest.get("env") or {}
    if not env.get("hostname"):
        errors.append("manifest.env 缺少 hostname")
    raw_env_path = run_dir / "raw" / "env.json"
    if raw_env_path.exists():
        raw_env = load_json(raw_env_path)
        if raw_env.get("hostname") != env.get("hostname"):
            errors.append("raw/env.json 与 manifest.env 的 hostname 不一致")
        if raw_env.get("boot_id") != env.get("boot_id"):
            errors.append("raw/env.json 与 manifest.env 的 boot_id 不一致")
    if status is not None:
        if not status.get("ok"):
            errors.append("status.ok 为假: %s" % (status.get("error") or "unknown"))
        if status.get("exit_code") not in (None, 0):
            errors.append("status.exit_code 非零: %s" % status.get("exit_code"))
        if level >= 2 and not status.get("pid") and not (manifest.get("executor") or {}).get("pid"):
            errors.append("缺少执行进程 PID 记录")
    res_rows = events.get("resources") or []
    if len(res_rows) >= 2:
        gpu_vals = [r.get("gpu_util_pct") for r in res_rows if r.get("gpu_util_pct") is not None]
        if gpu_vals and env.get("gpu_list") and max(gpu_vals) <= 0:
            errors.append("存在 GPU 但资源采样 gpu_util_pct 全为 0（疑似未真实执行）")
    return errors


def check_config_compliance(result):
    errors = []
    req = result.get("requested")
    eff = result.get("effective")
    if isinstance(req, dict) and isinstance(eff, dict):
        for key, want in req.items():
            if key in eff and eff[key] != want:
                errors.append("配置偏离 %s: requested=%r effective=%r" % (key, want, eff[key]))
    return errors


def check_output_consistency(result, events):
    errors = []
    if isinstance(result.get("output_text"), str) and isinstance(result.get("output_sha256"), str):
        actual = hashlib.sha256(result["output_text"].encode("utf-8")).hexdigest()
        if actual != result["output_sha256"]:
            errors.append("output_text 哈希与 output_sha256 不符")
    if events.get("tokens") and isinstance(result.get("generated_tokens"), int):
        if len(events["tokens"]) != result["generated_tokens"]:
            errors.append("tokens.jsonl 条数(%d) != result.generated_tokens(%d)"
                          % (len(events["tokens"]), result["generated_tokens"]))
    return errors


def recompute(run_dir, manifest, events):
    """从原始事件重算指标。复制后按项目口径补充，例如 TTFT、TPOT、每层均值。"""
    out = {}
    if events.get("client_calls"):
        out["client_calls"] = len(events["client_calls"])
    if events.get("server_calls"):
        out["server_calls"] = len(events["server_calls"])
        values = [r["compute_ms"] for r in events["server_calls"] if "compute_ms" in r]
        if values:
            out["mean_compute_ms"] = round(statistics.mean(values), 6)
    if events.get("tokens"):
        out["generated_tokens"] = len(events["tokens"])
    if events.get("resources"):
        out["resource_samples"] = len(events["resources"])
    # 通用实验口径：支持任意含 duration_ms 的事件流（如 trials / steps / requests）
    for stream_name, rows in events.items():
        durs = [r["duration_ms"] for r in rows if isinstance(r.get("duration_ms"), (int, float))]
        if durs:
            out[stream_name + "_count"] = len(durs)
            out[stream_name + "_mean_ms"] = round(statistics.mean(durs), 6)
    return out


def reported(result):
    """从 result.json 提取对应口径。复制后按项目字段补充。"""
    out = {}
    if isinstance(result.get("generated_tokens"), int):
        out["generated_tokens"] = result["generated_tokens"]
    if isinstance(result.get("samples"), list):
        out["requests"] = len(result["samples"])
    sampling = result.get("resource_sampling") or {}
    if isinstance(sampling.get("samples"), list):
        out["resource_samples"] = len(sampling["samples"])
    stats = result.get("stats") or {}
    for key in ("generated_tokens", "request_s", "model_s", "tpot_s"):
        if isinstance(stats.get(key), dict) and stats[key].get("mean") is not None:
            out[key + "_mean"] = stats[key]["mean"]
    # 通用实验口径透传：若 result.json 顶层或 metrics 中有与 recompute 同名的数字字段
    metrics = result.get("metrics") if isinstance(result.get("metrics"), dict) else {}
    for src in (result, metrics):
        for k, v in src.items():
            if isinstance(v, (int, float)) and not isinstance(v, bool) and k not in out:
                out[k] = v
    return out


def compare(recomputed, expected, tolerance):
    errors, compared = [], {}
    for key, value in recomputed.items():
        if key not in expected:
            continue
        target = expected[key]
        compared[key] = {"recomputed": value, "reported": target}
        if isinstance(value, (int, float)) and isinstance(target, (int, float)):
            limit = max(abs(target) * tolerance, 1e-6)
            if abs(value - target) > limit:
                errors.append("%s 重算=%s 报告=%s 超出容差" % (key, value, target))
        elif value != target:
            errors.append("%s 重算=%s 报告=%s 不一致" % (key, value, target))
    return errors, compared


def verify_run(run_dir, tolerance=0.01, expected_nonce=None, allow_non_measured=False, write_report=True):
    run_dir = Path(run_dir)
    checks = []

    def add(name, errors, detail=""):
        checks.append({"name": name, "ok": not errors, "detail": "; ".join(errors) if errors else detail})

    manifest_path = run_dir / "manifest.json"
    if not manifest_path.exists():
        return {"ok": False, "error": "缺少 manifest.json: %s" % run_dir, "checks": []}
    manifest = load_json(manifest_path)
    level = int(manifest.get("telemetry_level", 0))

    add("integrity", check_integrity(run_dir, manifest))
    add("source", check_source(manifest, allow_non_measured=allow_non_measured),
        str(manifest.get("source", "measured")))

    events = {}
    if (run_dir / "raw").is_dir():
        for path in sorted((run_dir / "raw").glob("*.jsonl")):
            events[path.stem] = load_jsonl(path)

    if level >= 2:
        add("nonce", check_nonce(manifest, events, expected_nonce=expected_nonce))
        add("timing", check_timing(manifest, events))
        if not any(events.values()):
            add("events", ["L2 级别没有任何事件流"])
        else:
            add("events", [], "事件流 %d 条" % sum(len(v) for v in events.values()))
    else:
        if expected_nonce and manifest.get("nonce") != expected_nonce:
            add("nonce", ["manifest.nonce 与 --expected-nonce 不一致"])
        else:
            add("nonce", [], "级别 %d 不要求事件级 nonce" % level)
        add("timing", [], "级别 %d 不要求" % level)

    result_path = run_dir / "result.json"
    result = load_json(result_path) if result_path.exists() else {}
    add("result", [] if result else ["缺少 result.json"], "result.json 存在")

    status_path = run_dir / "status.json"
    status = load_json(status_path) if status_path.exists() else None
    add("execution_trace", check_execution_trace(run_dir, manifest, status, events, level), "痕迹自洽")
    add("config_compliance", check_config_compliance(result), "配置一致")
    add("output_consistency", check_output_consistency(result, events), "输出一致")

    rec = recompute(run_dir, manifest, events)
    rep = reported(result)
    errors, compared = compare(rec, rep, tolerance)
    if level >= 2 and not compared:
        errors.append("没有可对比的重算指标，请在 recompute()/reported() 接入项目口径")
    add("recompute", errors, "对比指标 %d 项" % len(compared))

    ok = all(item["ok"] for item in checks)
    report = {
        "ok": ok,
        "run_id": manifest.get("run_id"),
        "telemetry_level": level,
        "source": manifest.get("source", "measured"),
        "verified_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "checks": checks,
        "recomputed": rec,
        "reported": rep,
        "compared": compared,
    }
    report["digest"] = sha256_obj({"checks": checks, "recomputed": rec, "reported": rep})
    if write_report:
        with open(run_dir / "verify.json", "w", encoding="utf-8", newline="\n") as out:
            json.dump(report, out, ensure_ascii=False, indent=2)
    return report


def main(argv=None):
    _ensure_utf8()
    ap = argparse.ArgumentParser(description="核查一次可检验实验运行目录（生成 verify.json）")
    ap.add_argument("run_dir", help="运行归档目录（含 manifest.json / checksums.sha256）")
    ap.add_argument("--tolerance", type=float, default=0.01, help="重算相对容差（默认 0.01 = 1%%）")
    ap.add_argument("--expected-nonce", default=None, help="控制端下发的预期 nonce（防整体伪造）")
    ap.add_argument("--allow-non-measured", action="store_true", help="允许校验 source=mock/synthetic 运行")
    ap.add_argument("--json", action="store_true", help="以 JSON 格式输出核查报告")
    args = ap.parse_args(argv)

    report = verify_run(
        args.run_dir,
        tolerance=args.tolerance,
        expected_nonce=args.expected_nonce,
        allow_non_measured=args.allow_non_measured,
    )
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report.get("ok") else 1
    if "error" in report:
        print(report["error"], file=sys.stderr)
        return 1
    for item in report["checks"]:
        print("[%s] %s %s" % ("PASS" if item["ok"] else "FAIL", item["name"], item["detail"]))
    print("digest:", report["digest"])
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

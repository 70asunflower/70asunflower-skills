#!/usr/bin/env python3
"""可检验实验的核查脚本模板（仅标准库）。

复制到项目后，在 recompute() 与 reported() 里接入本项目的重算口径。
用法：
    python verify_run.py <run_dir> [--tolerance 0.01]
退出码：0 全部通过；1 存在失败项。结果写入 <run_dir>/verify.json。
"""
from __future__ import annotations

import hashlib
import json
import statistics
import sys
import time
from pathlib import Path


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


def check_integrity(run_dir):
    sums = run_dir / "checksums.sha256"
    if not sums.exists():
        return ["缺少 checksums.sha256"]
    errors, listed = [], {}
    for line in sums.read_text(encoding="utf-8").splitlines():
        if line.strip():
            digest, rel = line.split("  ", 1)
            listed[rel] = digest
    for rel, digest in listed.items():
        path = run_dir / rel
        if not path.exists():
            errors.append("缺少文件 %s" % rel)
        elif sha256_file(path) != digest:
            errors.append("哈希不符 %s" % rel)
    for path in sorted(p for p in run_dir.rglob("*") if p.is_file()):
        rel = path.relative_to(run_dir).as_posix()
        if rel not in ("checksums.sha256", "verify.json") and rel not in listed:
            errors.append("未登记文件 %s" % rel)
    return errors


def check_nonce(manifest, events):
    nonce = manifest.get("nonce")
    if not nonce:
        return ["manifest 缺少 nonce"]
    rows = [row for rows in events.values() for row in rows]
    if not rows:
        return ["没有事件可用于核对 nonce"]
    first, last = rows[0], rows[-1]
    errors = []
    if nonce not in json.dumps(first, ensure_ascii=False):
        errors.append("首个事件不含 nonce")
    if nonce not in json.dumps(last, ensure_ascii=False):
        errors.append("末个事件不含 nonce")
    return errors


def check_timing(events):
    errors = []
    for name, rows in events.items():
        mono = [r["ts_mono_ns"] for r in rows if "ts_mono_ns" in r]
        if mono != sorted(mono):
            errors.append("%s 的 ts_mono_ns 非递增" % name)
        offsets = [
            r["ts_epoch"] * 1e9 - r["ts_mono_ns"]
            for r in rows if "ts_epoch" in r and "ts_mono_ns" in r
        ]
        if offsets and max(offsets) - min(offsets) > 1e9:
            errors.append("%s 的 epoch 与 mono 锚点漂移超过 1 s" % name)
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


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        print(__doc__)
        return 2
    run_dir = Path(argv[0])
    tolerance = 0.01
    if "--tolerance" in argv:
        tolerance = float(argv[argv.index("--tolerance") + 1])
    checks = []

    def add(name, errors, detail=""):
        checks.append({"name": name, "ok": not errors, "detail": "; ".join(errors) if errors else detail})

    manifest_path = run_dir / "manifest.json"
    if not manifest_path.exists():
        print("缺少 manifest.json: %s" % run_dir)
        return 1
    manifest = load_json(manifest_path)
    level = int(manifest.get("telemetry_level", 0))

    add("integrity", check_integrity(run_dir))
    streams = {}
    for path in sorted((run_dir / "raw").glob("*.jsonl")) if (run_dir / "raw").is_dir() else []:
        streams[path.stem] = load_jsonl(path)
    events = streams
    if level >= 2:
        add("nonce", check_nonce(manifest, events))
        add("timing", check_timing(events))
        if not any(events.values()):
            add("events", ["L2 级别没有任何事件流"])
        else:
            add("events", [], "事件流 %d 条" % sum(len(v) for v in events.values()))
    else:
        add("nonce", [], "级别 %d 不要求" % level)
        add("timing", [], "级别 %d 不要求" % level)

    result_path = run_dir / "result.json"
    result = load_json(result_path) if result_path.exists() else {}
    if not result:
        add("result", ["缺少 result.json"])
    else:
        add("result", [], "result.json 存在")
    status_path = run_dir / "status.json"
    if status_path.exists():
        status = load_json(status_path)
        add("status", [] if status.get("ok") else ["status.ok 为假"], str(status.get("error") or "ok"))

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
        "verified_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "checks": checks,
        "recomputed": rec,
        "reported": rep,
        "compared": compared,
    }
    report["digest"] = sha256_obj({"checks": checks, "recomputed": rec, "reported": rep})
    with open(run_dir / "verify.json", "w", encoding="utf-8", newline="\n") as out:
        json.dump(report, out, ensure_ascii=False, indent=2)
    for item in checks:
        print("[%s] %s %s" % ("PASS" if item["ok"] else "FAIL", item["name"], item["detail"]))
    print("digest:", report["digest"])
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""日志开销对照分析脚本（仅标准库）。

按 manifest.telemetry_level 分组汇总同一实验的 L0–L3 运行目录，
计算各指标的中位数、P95、样本标准差及目标级别相对基线的差异，
用于落盘“日志不干扰性能”的对照证据。

用法：
    python scripts/compare_overhead.py --runs-dir logs/runs --metric request_s
    python scripts/compare_overhead.py run_l0_1 run_l2_1 --target-level 2 --json
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from pathlib import Path


def _ensure_utf8():
    for stream in (sys.stdout, sys.stderr):
        try:
            if stream and hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def _load_json(path):
    with open(path, "r", encoding="utf-8") as stream:
        return json.load(stream)


def _is_num(val):
    return isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val)


def _percentile(values, pct):
    ordered = sorted(values)
    if not ordered:
        return None
    if len(ordered) == 1:
        return float(ordered[0])
    pos = (len(ordered) - 1) * (pct / 100.0)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return float(ordered[lo])
    return float(ordered[lo] + (ordered[hi] - ordered[lo]) * (pos - lo))


def _delta_to_ms(metric, delta):
    low = metric.lower()
    if low.endswith("_ms"):
        return delta
    if low.endswith("_us"):
        return delta / 1000.0
    if low.endswith("_s"):
        return delta * 1000.0
    return None


def discover_run_dirs(run_paths, runs_dir=None):
    found, seen = [], set()
    candidates = [Path(p) for p in run_paths]
    if runs_dir:
        base = Path(runs_dir)
        if base.is_dir():
            if (base / "manifest.json").exists():
                candidates.append(base)
            else:
                candidates.extend(sorted(p for p in base.iterdir() if p.is_dir()))
    for path in candidates:
        resolved = path.resolve()
        if resolved in seen or not (resolved / "manifest.json").exists():
            continue
        seen.add(resolved)
        found.append(resolved)
    return found


def extract_run_metrics(run_dir, warmup=0):
    manifest = _load_json(run_dir / "manifest.json")
    result_path = run_dir / "result.json"
    result = _load_json(result_path) if result_path.exists() else {}
    status_path = run_dir / "status.json"
    status = _load_json(status_path) if status_path.exists() else {}

    series = {}
    samples = result.get("samples")
    if isinstance(samples, list):
        for row in samples[max(0, warmup):]:
            if not isinstance(row, dict):
                continue
            for key, val in row.items():
                if _is_num(val):
                    series.setdefault(key, []).append(float(val))

    stats = result.get("stats")
    if isinstance(stats, dict):
        for key, item in stats.items():
            if key not in series and isinstance(item, dict) and _is_num(item.get("mean")):
                series[key] = [float(item["mean"])]

    metrics = result.get("metrics") if isinstance(result.get("metrics"), dict) else {}
    for src in (metrics, result):
        for key, val in src.items():
            if key not in series and _is_num(val):
                series[key] = [float(val)]

    if "wall_s" not in series:
        if _is_num(status.get("duration_s")):
            series["wall_s"] = [float(status["duration_s"])]
        elif _is_num(manifest.get("started_epoch")) and _is_num(manifest.get("ended_epoch")):
            series["wall_s"] = [max(0.0, float(manifest["ended_epoch"]) - float(manifest["started_epoch"]))]

    return {
        "run_id": manifest.get("run_id", run_dir.name),
        "level": int(manifest.get("telemetry_level", 0)),
        "source": str(manifest.get("source", "measured")),
        "series": series,
    }


def summarize_values(values):
    return {
        "n": len(values),
        "median": round(statistics.median(values), 6),
        "mean": round(statistics.mean(values), 6),
        "p95": round(_percentile(values, 95), 6),
        "stdev": round(statistics.stdev(values), 6) if len(values) >= 2 else 0.0,
    }


def compare_runs(run_dirs, metrics=None, baseline_level=0, target_level=2,
                 warmup=0, max_pct=1.0, max_ms=10.0, allow_non_measured=False):
    grouped = {}
    run_counts = {}
    non_measured = []
    for run_dir in run_dirs:
        info = extract_run_metrics(Path(run_dir), warmup=warmup)
        if info["source"] != "measured" and not allow_non_measured:
            non_measured.append({"run_id": info["run_id"], "source": info["source"]})
            continue
        lvl = info["level"]
        run_counts[lvl] = run_counts.get(lvl, 0) + 1
        lvl_map = grouped.setdefault(lvl, {})
        for key, vals in info["series"].items():
            lvl_map.setdefault(key, []).extend(vals)

    errors = []
    if non_measured:
        errors.append("发现 %d 个非实测运行（mock/synthetic），已拒绝纳入对照" % len(non_measured))
    if baseline_level not in grouped:
        errors.append("缺少基线级别 L%d 的运行目录" % baseline_level)
    if target_level not in grouped:
        errors.append("缺少目标级别 L%d 的运行目录" % target_level)

    if metrics:
        chosen = list(dict.fromkeys(metrics))
    else:
        base_keys = set(grouped.get(baseline_level, {}).keys())
        tgt_keys = set(grouped.get(target_level, {}).keys())
        chosen = sorted(base_keys & tgt_keys)
        if len(chosen) > 1 and "wall_s" in chosen:
            chosen = [k for k in chosen if k != "wall_s"] + ["wall_s"]

    if not errors and not chosen:
        errors.append("L%d 与 L%d 之间没有可对比的共同数值指标" % (baseline_level, target_level))

    levels_summary = {}
    for lvl in sorted(grouped):
        levels_summary["L%d" % lvl] = {
            "runs": run_counts[lvl],
            "metrics": {k: summarize_values(v) for k, v in sorted(grouped[lvl].items()) if k in chosen},
        }

    comparisons = []
    for metric in chosen:
        base_vals = grouped.get(baseline_level, {}).get(metric) or []
        tgt_vals = grouped.get(target_level, {}).get(metric) or []
        if not base_vals or not tgt_vals:
            comparisons.append({"metric": metric, "ok": False, "detail": "基线或目标级别缺少样本"})
            continue
        b_stat = summarize_values(base_vals)
        t_stat = summarize_values(tgt_vals)
        delta = t_stat["median"] - b_stat["median"]
        delta_pct = (delta / b_stat["median"] * 100.0) if abs(b_stat["median"]) > 1e-12 else (0.0 if abs(delta) <= 1e-12 else float("inf"))
        delta_ms = _delta_to_ms(metric, delta)
        pct_ok = (max_pct <= 0) or (abs(delta_pct) <= max_pct)
        ms_ok = (max_ms <= 0) or (delta_ms is None) or (abs(delta_ms) <= max_ms)
        ok = pct_ok and ms_ok
        comparisons.append({
            "metric": metric,
            "baseline_median": b_stat["median"],
            "target_median": t_stat["median"],
            "baseline_p95": b_stat["p95"],
            "target_p95": t_stat["p95"],
            "baseline_stdev": b_stat["stdev"],
            "target_stdev": t_stat["stdev"],
            "delta": round(delta, 6),
            "delta_pct": round(delta_pct, 4) if math.isfinite(delta_pct) else None,
            "delta_ms": round(delta_ms, 4) if delta_ms is not None else None,
            "within_stdev": abs(delta) <= max(b_stat["stdev"], t_stat["stdev"]),
            "ok": ok,
        })

    overall_ok = (not errors) and bool(comparisons) and all(c["ok"] for c in comparisons)
    return {
        "ok": overall_ok,
        "baseline_level": baseline_level,
        "target_level": target_level,
        "thresholds": {"max_pct": max_pct, "max_ms": max_ms},
        "errors": errors,
        "non_measured": non_measured,
        "levels": levels_summary,
        "comparisons": comparisons,
    }


def render_markdown(report):
    b_lvl, t_lvl = report["baseline_level"], report["target_level"]
    lines = [
        "## 日志开销对照报告（L%d vs L%d）" % (t_lvl, b_lvl),
        "",
        "- 结论：**%s**" % ("PASS" if report["ok"] else "FAIL"),
        "- 阈值：`abs(delta_pct) <= %s%%` 且 `abs(delta_ms) <= %s ms`（非时间字段仅判百分比）"
        % (report["thresholds"]["max_pct"], report["thresholds"]["max_ms"]),
    ]
    if report["errors"]:
        lines.append("- 错误：" + "；".join(report["errors"]))
    if report["comparisons"]:
        lines.extend([
            "",
            "| 指标 | L%d 中位数 | L%d 中位数 | 差值 (%%) | 差值 (ms) | L%d P95 | L%d P95 | 判定 |"
            % (b_lvl, t_lvl, b_lvl, t_lvl),
            "|---|---:|---:|---:|---:|---:|---:|---|",
        ])
        for row in report["comparisons"]:
            if "detail" in row:
                lines.append("| %s | - | - | - | - | - | - | FAIL (%s) |" % (row["metric"], row["detail"]))
                continue
            pct_s = "inf" if row["delta_pct"] is None else ("%+.3f%%" % row["delta_pct"])
            ms_s = "-" if row["delta_ms"] is None else ("%+.3f" % row["delta_ms"])
            lines.append(
                "| %s | %.6g | %.6g | %s | %s | %.6g | %.6g | %s |"
                % (
                    row["metric"],
                    row["baseline_median"],
                    row["target_median"],
                    pct_s,
                    ms_s,
                    row["baseline_p95"],
                    row["target_p95"],
                    "PASS" if row["ok"] else "FAIL",
                )
            )
    return "\n".join(lines) + "\n"


def main(argv=None):
    _ensure_utf8()
    ap = argparse.ArgumentParser(description="对比不同遥测级别（默认 L2 vs L0）的日志开销")
    ap.add_argument("runs", nargs="*", help="运行归档目录列表")
    ap.add_argument("--runs-dir", default=None, help="包含多个运行子目录的根目录")
    ap.add_argument("--metric", action="append", default=None, help="指定要对比的指标名（可重复）")
    ap.add_argument("--baseline-level", type=int, default=0, help="基线遥测级别（默认 0）")
    ap.add_argument("--target-level", type=int, default=2, help="目标审计级别（默认 2）")
    ap.add_argument("--warmup", type=int, default=0, help="每个运行目录丢弃前 N 条 samples 预热样本")
    ap.add_argument("--max-pct", type=float, default=1.0, help="允许的最大中位数相对差异百分比（<=0 不限）")
    ap.add_argument("--max-ms", type=float, default=10.0, help="允许的最大中位数毫秒差异（<=0 不限）")
    ap.add_argument("--allow-non-measured", action="store_true", help="允许纳入 source=mock/synthetic 运行")
    ap.add_argument("--json", action="store_true", help="输出 JSON 格式")
    ap.add_argument("--out", default=None, help="把报告写入指定文件")
    args = ap.parse_args(argv)

    run_dirs = discover_run_dirs(args.runs, args.runs_dir)
    report = compare_runs(
        run_dirs,
        metrics=args.metric,
        baseline_level=args.baseline_level,
        target_level=args.target_level,
        warmup=args.warmup,
        max_pct=args.max_pct,
        max_ms=args.max_ms,
        allow_non_measured=args.allow_non_measured,
    )
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n" if args.json else render_markdown(report)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8", newline="\n")
    sys.stdout.write(text)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

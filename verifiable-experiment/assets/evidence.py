#!/usr/bin/env python3
"""可检验实验的记录器模板（仅标准库）。

复制到项目后，按需修改 collect_env() 里的设备命令与配置路径。
用法：
    from evidence import RunRecorder

    rec = RunRecorder("logs/runs", config_paths=["config/experiment.toml"],
                      file_paths=["engine.py"], telemetry_level=2)
    rec.event("client_calls", {"layer": 0, "grpc_ms": 1.2, "request_bytes": 1024})
    rec.flush()
    rec.finalize(result_path="logs/last_result.json", status={"ok": True})

约定：
- 事件先在内存缓冲，调用 flush() 或 finalize() 时才写 JSONL；
  推理代码应只在计时区外调用 flush()。
- 每次运行一个独立目录，只追加，不覆盖。
- 校验和清单不包含 checksums.sha256 与 verify.json 自身。
"""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import json
import os
import platform
import secrets
import socket
import subprocess
import sys
import threading
import time
import traceback
import uuid
from pathlib import Path

VALID_SOURCES = ("measured", "mock", "synthetic")
CHECKSUM_EXCLUDE = {"checksums.sha256", "verify.json"}


def _ensure_utf8():
    for stream in (sys.stdout, sys.stderr):
        try:
            if stream and hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def resolve_telemetry_level(cli_level=None, config_level=None, default=2):
    """按优先级解析遥测级别：命令行 > 环境变量 EXP_TELEMETRY_LEVEL > 配置文件 > 默认值。"""
    if cli_level is not None:
        return int(cli_level)
    env_val = os.environ.get("EXP_TELEMETRY_LEVEL")
    if env_val is not None and env_val.strip() != "":
        return int(env_val.strip())
    if config_level is not None:
        return int(config_level)
    return int(default)


def generate_nonce(nbytes=12):
    return secrets.token_hex(nbytes)


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_obj(obj):
    raw = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _run(cmd, timeout=3):
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def git_state(repo=None):
    repo = str(repo or Path.cwd())
    commit = _run(["git", "-C", repo, "rev-parse", "HEAD"])
    branch = _run(["git", "-C", repo, "rev-parse", "--abbrev-ref", "HEAD"])
    status = _run(["git", "-C", repo, "-c", "core.quotepath=false", "status", "--porcelain"])
    diff = _run(["git", "-C", repo, "diff", "HEAD"], timeout=10)
    lines = status.splitlines() if status else []
    untracked = sum(1 for ln in lines if ln.startswith("?? "))
    return {
        "commit": commit,
        "branch": branch,
        "dirty": bool(lines),
        "status_lines": len(lines),
        "untracked_count": untracked,
        "diff_sha256": hashlib.sha256((diff or "").encode("utf-8")).hexdigest() if lines else None,
    }


def collect_env():
    env = {
        "hostname": socket.gethostname(),
        "os_name": platform.system(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "cpu_count": os.cpu_count(),
        "python": platform.python_version(),
        "pid": os.getpid(),
        "cwd": str(Path.cwd()),
        "boot_id": None,
        "gpu_list": _run(["nvidia-smi", "-L"]),
        "nvm_oom_count": None,
    }
    if os.name != "nt":
        try:
            env["boot_id"] = Path("/proc/sys/kernel/random/boot_id").read_text(encoding="utf-8").strip()
        except OSError:
            pass
    try:
        import torch

        env["torch"] = torch.__version__
        env["cuda"] = getattr(torch.version, "cuda", None)
        env["cuda_available"] = bool(torch.cuda.is_available())
    except Exception:
        pass
    if os.name != "nt":
        dmesg = _run(["dmesg"], timeout=5)
        if dmesg is not None:
            env["nvm_oom_count"] = sum(
                1 for line in dmesg.splitlines() if "NVRM" in line and "Out of memory" in line
            )
    return env


class RunRecorder:
    def __init__(self, root, run_id=None, config_paths=(), file_paths=(),
                 telemetry_level=None, repo=None, nonce=None, source="measured",
                 max_buffer_events=100_000):
        if source not in VALID_SOURCES:
            raise ValueError("source 必须是 %s 之一，收到: %r" % (VALID_SOURCES, source))
        self.level = resolve_telemetry_level(cli_level=telemetry_level, default=2)
        self.run_id = run_id or "%s-%s" % (time.strftime("%Y%m%d-%H%M%S"), uuid.uuid4().hex[:8])
        self.dir = Path(root) / self.run_id
        (self.dir / "config").mkdir(parents=True, exist_ok=True)
        (self.dir / "raw").mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._buffers = {}
        self._buffered_count = 0
        self._max_buffer = int(max_buffer_events)
        self.dropped_events = 0
        self._closed = False
        now_epoch = time.time()
        now_mono = time.perf_counter_ns()
        env_info = collect_env() if self.level >= 2 else {
            "hostname": socket.gethostname(),
            "pid": os.getpid(),
        }
        self.manifest = {
            "schema": "experiment.evidence.v2",
            "run_id": self.run_id,
            "source": source,
            "nonce": nonce or os.environ.get("EXP_RUN_NONCE") or os.environ.get("RUN_NONCE"),
            "telemetry_level": self.level,
            "created_epoch": now_epoch,
            "created_mono_ns": now_mono,
            "started_epoch": now_epoch,
            "ended_epoch": None,
            "ended_mono_ns": None,
            "dropped_events": 0,
            "executor": {"pid": os.getpid(), "argv": list(sys.argv)},
            "git": git_state(repo),
            "config_hashes": {},
            "file_hashes": {},
            "missing_or_not_recorded": [],
            "env": env_info,
        }
        used_cfg_names = set()
        for idx, item in enumerate(config_paths):
            path = Path(item)
            if path.exists():
                self.manifest["config_hashes"][str(path)] = sha256_file(path)
                if self.level >= 2:
                    dest_name = path.name
                    if dest_name in used_cfg_names:
                        dest_name = "%d_%s" % (idx, path.name)
                    used_cfg_names.add(dest_name)
                    (self.dir / "config" / dest_name).write_bytes(path.read_bytes())
        for item in file_paths:
            path = Path(item)
            if path.exists():
                self.manifest["file_hashes"][str(path)] = sha256_file(path)
        if self.level >= 2:
            with open(self.dir / "raw" / "env.json", "w", encoding="utf-8", newline="\n") as out:
                json.dump(env_info, out, ensure_ascii=False, indent=2)
        self._write_manifest()

    def record_missing(self, field, reason):
        self.manifest["missing_or_not_recorded"].append({"field": str(field), "reason": str(reason)})

    def event(self, stream, payload):
        """在计时区外或内存缓冲阶段记录单条事件；绝不在此处执行磁盘 I/O。"""
        if self.level < 1:
            return
        ts_mono_ns = time.perf_counter_ns()
        ts_epoch = time.time()
        row = dict(payload)
        row.setdefault("run_id", self.run_id)
        if self.manifest.get("nonce"):
            row.setdefault("nonce", self.manifest["nonce"])
        row.setdefault("ts_epoch", ts_epoch)
        row.setdefault("ts_mono_ns", ts_mono_ns)
        with self._lock:
            if self._max_buffer > 0 and self._buffered_count >= self._max_buffer:
                self.dropped_events += 1
                return
            self._buffers.setdefault(stream, []).append(row)
            self._buffered_count += 1

    @contextmanager
    def measure(self, stream, payload=None):
        """计时区安全辅助：仅取单调时钟并在退出块后把耗时写入内存缓冲，零 I/O。"""
        t0 = time.perf_counter_ns()
        err = None
        try:
            yield
        except Exception as exc:
            err = repr(exc)
            raise
        finally:
            t1 = time.perf_counter_ns()
            if self.level >= 1:
                row = dict(payload or {})
                row["duration_ms"] = round((t1 - t0) / 1e6, 6)
                row["ts_mono_ns"] = t1
                row["ok"] = err is None
                if err is not None:
                    row["error"] = err
                self.event(stream, row)

    def flush(self):
        with self._lock:
            buffers, self._buffers = self._buffers, {}
            self._buffered_count = 0
        for stream, rows in buffers.items():
            if not rows:
                continue
            path = self.dir / "raw" / (stream + ".jsonl")
            with open(path, "a", encoding="utf-8", newline="\n") as stream_out:
                for row in rows:
                    stream_out.write(json.dumps(row, ensure_ascii=False) + "\n")

    def _write_manifest(self):
        with open(self.dir / "manifest.json", "w", encoding="utf-8", newline="\n") as out:
            json.dump(self.manifest, out, ensure_ascii=False, indent=2)

    def finalize(self, result_path=None, result_obj=None, status=None):
        if self._closed:
            return self.dir
        self.flush()
        ended_epoch = time.time()
        ended_mono = time.perf_counter_ns()
        self.manifest["ended_epoch"] = ended_epoch
        self.manifest["ended_mono_ns"] = ended_mono
        self.manifest["dropped_events"] = self.dropped_events
        if result_obj is not None:
            with open(self.dir / "result.json", "w", encoding="utf-8", newline="\n") as out:
                json.dump(result_obj, out, ensure_ascii=False, indent=2)
        elif result_path:
            source = Path(result_path)
            if source.exists():
                (self.dir / "result.json").write_bytes(source.read_bytes())
        if status is not None:
            st = dict(status)
            st.setdefault("pid", os.getpid())
            st.setdefault("duration_s", round((ended_mono - self.manifest["created_mono_ns"]) / 1e9, 6))
            with open(self.dir / "status.json", "w", encoding="utf-8", newline="\n") as out:
                json.dump(st, out, ensure_ascii=False, indent=2)
        self._write_manifest()
        write_checksums(self.dir)
        self._closed = True
        return self.dir

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if not self._closed:
            st = {
                "ok": exc is None,
                "exit_code": 0 if exc is None else 1,
                "error": None if exc is None else repr(exc),
                "traceback": None if exc is None else "".join(traceback.format_exception(exc_type, exc, tb)),
            }
            self.finalize(status=st)
        return False


def write_checksums(run_dir):
    run_dir = Path(run_dir)
    target = run_dir / "checksums.sha256"
    lines = []
    for path in sorted(p for p in run_dir.rglob("*") if p.is_file()):
        rel = path.relative_to(run_dir).as_posix()
        if rel in CHECKSUM_EXCLUDE:
            continue
        lines.append("%s  %s" % (sha256_file(path), rel))
    target.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return target


def main(argv=None):
    _ensure_utf8()
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) >= 2 and argv[0] == "checksums":
        print(write_checksums(argv[1]))
        return 0
    if argv and argv[0] == "nonce":
        print(generate_nonce())
        return 0
    print(__doc__)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

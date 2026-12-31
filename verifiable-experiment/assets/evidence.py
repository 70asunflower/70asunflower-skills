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

import hashlib
import json
import os
import platform
import socket
import subprocess
import sys
import threading
import time
import uuid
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


def _run(cmd, timeout=3):
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def git_state(repo=None):
    repo = str(repo or Path(__file__).resolve().parent)
    commit = _run(["git", "-C", repo, "rev-parse", "HEAD"])
    branch = _run(["git", "-C", repo, "rev-parse", "--abbrev-ref", "HEAD"])
    status = _run(["git", "-C", repo, "status", "--porcelain"])
    diff = _run(["git", "-C", repo, "diff", "HEAD"], timeout=10)
    return {
        "commit": commit,
        "branch": branch,
        "dirty": bool(status),
        "status_lines": len(status.splitlines()) if status else 0,
        "diff_sha256": hashlib.sha256((diff or "").encode("utf-8")).hexdigest() if status else None,
    }


def collect_env():
    env = {
        "hostname": socket.gethostname(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "boot_id": None,
        "gpu_list": _run(["nvidia-smi", "-L"]),
        "nvm_oom_count": None,
    }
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
    dmesg = _run(["dmesg"], timeout=5)
    if dmesg is not None:
        env["nvm_oom_count"] = sum(
            1 for line in dmesg.splitlines() if "NVRM" in line and "Out of memory" in line
        )
    return env


class RunRecorder:
    def __init__(self, root, run_id=None, config_paths=(), file_paths=(),
                 telemetry_level=2, repo=None, nonce=None):
        self.level = int(telemetry_level)
        self.run_id = run_id or "%s-%s" % (time.strftime("%Y%m%d-%H%M%S"), uuid.uuid4().hex[:8])
        self.dir = Path(root) / self.run_id
        (self.dir / "config").mkdir(parents=True, exist_ok=True)
        (self.dir / "raw").mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._buffers = {}
        self._closed = False
        self.manifest = {
            "schema": "experiment.evidence.v1",
            "run_id": self.run_id,
            "nonce": nonce or os.environ.get("GEOPIX_RUN_NONCE"),
            "telemetry_level": self.level,
            "created_epoch": time.time(),
            "created_mono_ns": time.perf_counter_ns(),
            "started_epoch": time.time(),
            "ended_epoch": None,
            "git": git_state(repo),
            "config_hashes": {},
            "file_hashes": {},
            "env": collect_env() if self.level >= 2 else {"hostname": socket.gethostname()},
        }
        for item in config_paths:
            path = Path(item)
            if path.exists():
                self.manifest["config_hashes"][str(path)] = sha256_file(path)
                if self.level >= 2:
                    (self.dir / "config" / path.name).write_bytes(path.read_bytes())
        for item in file_paths:
            path = Path(item)
            if path.exists():
                self.manifest["file_hashes"][str(path)] = sha256_file(path)
        self._write_manifest()

    def event(self, stream, payload):
        if self.level < 1:
            return
        row = dict(payload)
        row.setdefault("run_id", self.run_id)
        if self.manifest.get("nonce"):
            row.setdefault("nonce", self.manifest["nonce"])
        row.setdefault("ts_epoch", time.time())
        row.setdefault("ts_mono_ns", time.perf_counter_ns())
        with self._lock:
            self._buffers.setdefault(stream, []).append(row)

    def flush(self):
        with self._lock:
            buffers, self._buffers = self._buffers, {}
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

    def finalize(self, result_path=None, status=None):
        if self._closed:
            return self.dir
        self.flush()
        self.manifest["ended_epoch"] = time.time()
        if result_path:
            source = Path(result_path)
            if source.exists():
                (self.dir / "result.json").write_bytes(source.read_bytes())
        if status is not None:
            with open(self.dir / "status.json", "w", encoding="utf-8", newline="\n") as out:
                json.dump(status, out, ensure_ascii=False, indent=2)
        self._write_manifest()
        write_checksums(self.dir)
        self._closed = True
        return self.dir

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.finalize(status={"ok": exc is None, "error": None if exc is None else repr(exc)})
        return False


def write_checksums(run_dir):
    run_dir = Path(run_dir)
    target = run_dir / "checksums.sha256"
    lines = []
    for path in sorted(p for p in run_dir.rglob("*") if p.is_file() and p != target):
        rel = path.relative_to(run_dir).as_posix()
        lines.append("%s  %s" % (sha256_file(path), rel))
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) >= 2 and argv[0] == "checksums":
        print(write_checksums(argv[1]))
        return 0
    print(__doc__)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# -*- coding: utf-8 -*-
"""SiYuan kernel connection helper for book-tutorial scripts.

Order: SIYUAN_KERNEL_OPS_SCRIPTS env -> sibling ``siyuan-kernel-ops/scripts/sy.py``
-> ``~/.agents/skills/siyuan-kernel-ops/scripts`` -> env ``SIYUAN_URL`` / ``SIYUAN_TOKEN``.
"""
import json
import os
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))


def _sy_scripts_dir():
    cands = []
    env = os.environ.get("SIYUAN_KERNEL_OPS_SCRIPTS", "").strip()
    if env:
        cands.append(env)
    cands.extend([
        os.path.join(HERE, "..", "..", "siyuan-kernel-ops", "scripts"),
        os.path.join(HERE, "..", "siyuan-kernel-ops", "scripts"),
        os.path.join(os.path.expanduser("~"), ".agents", "skills", "siyuan-kernel-ops", "scripts"),
    ])
    for cand in cands:
        cand = os.path.abspath(cand)
        if os.path.isfile(os.path.join(cand, "sy.py")):
            return cand
    return None


def _fallback_call(base, token, path, payload=None, timeout=30):
    body = json.dumps(payload or {}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(base + path, data=body, method="POST")
    req.add_header("Authorization", "Token " + token)
    req.add_header("Content-Type", "application/json; charset=utf-8")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            out = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError("SiYuan HTTP %s at %s" % (exc.code, path)) from exc
    if out.get("code") != 0:
        raise RuntimeError("SiYuan API error at %s: %s" % (path, out.get("msg")))
    return out.get("data")


def load_kernel():
    """Return (base, token, call). Raises RuntimeError with actionable hints."""
    scripts_dir = _sy_scripts_dir()
    if scripts_dir:
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        try:
            from sy import connect, call  # type: ignore
            base, token = connect()
            return base, token, call
        except Exception as exc:  # sy.py exists but kernel/auth failed -> try env fallback
            sy_error = exc
    else:
        sy_error = None
    base = os.environ.get("SIYUAN_URL", "http://127.0.0.1:6806").rstrip("/")
    token = os.environ.get("SIYUAN_TOKEN", "").strip()
    if token:
        try:
            _fallback_call(base, token, "/api/notebook/lsNotebooks", {}, 5)
            return base, token, _fallback_call
        except Exception as exc:
            raise RuntimeError("SiYuan connection failed: %s (sy.py: %s)" % (exc, sy_error))
    if sy_error:
        raise RuntimeError("SiYuan connection failed: %s" % sy_error)
    raise RuntimeError(
        "No SiYuan kernel found: install siyuan-kernel-ops next to this skill, "
        "or set SIYUAN_URL and SIYUAN_TOKEN."
    )
# -*- coding: utf-8 -*-
"""Whole-doc surgery pipeline for SiYuan — the tested implementation of
SKILL.md Q1 (Fix A), Q2 (zero-width set), Q12/Q13, Q20, Q29.

Pipeline: export baseline -> GUARD (refuse to drop live content) ->
ZWSP-tolerant substring replacement (assert exactly-one hit each) ->
Fix A whole-doc replace (delete children, assert empty, updateBlock once)
-> fresh-export dual-marker verification (mine + the user's content).

Import-use (needs scripts/sy.py next to it):

    import sys; sys.path.insert(0, r"<skill dir>/scripts")
    from sy import connect, call
    from siyuan_surgery import (export_body, replace_pairs, fix_a_replace,
                                preflight_guard, baseline_snapshot,
                                verify_markers)
    base, token = connect()
    snap = baseline_snapshot(base, token, DOC_ID, r"<dir outside data/>")
    md = export_body(export_content(base, token, DOC_ID))   # live, right now
    new = replace_pairs(md, [(old, new), ...])
    fix_a_replace(base, token, DOC_ID, new)                 # guard runs inside
    verify_markers(base, token, DOC_ID, mine=[...], theirs=[...])

`fix_a_replace` refuses to write when the payload would drop live content
unless the caller passes allow_loss=True after the user approved that loss.
"""

import hashlib
import re
import time
from datetime import datetime
from pathlib import Path

# Q2: full zero-width / invisible set to strip before comparing content.
ZW_CHARS = ("\u200b\u200c\u200d\u200e\u200f\u202a\u202b\u202c\u202d\u202e"
            "\u2060\u2061\u2062\u2063\u2064\ufeff\u061c\u034f")
ZW_CLASS = "[" + re.escape(ZW_CHARS) + "]"

# Q29: a live line at least this long counts as meaningful prose that must not
# vanish without an explicit decision.
SIG_MIN_CHARS = 30
SHRINK_LIMIT = 0.05


class ContentLossError(RuntimeError):
    """Q29: the intended payload would delete live content."""

    def __init__(self, report):
        self.report = report
        super().__init__(format_loss_report(report))


def strip_zw(s):
    return re.sub(ZW_CLASS, "", s)


def zx(old):
    """Regex matching `old` with optional invisible chars between any two
    characters (Lute's inline-node guards in exported markdown, Q11)."""
    sep = "(?:" + ZW_CLASS + ")*"
    return sep.join(re.escape(ch) for ch in old)


def normalize_md(s):
    """Comparable form: no invisible chars, no CRLF, one space per gap,
    no empty lines. Applied to both sides of every comparison."""
    if not s:
        return ""
    s = strip_zw(s).replace("\r\n", "\n").replace("\r", "\n")
    out = []
    for ln in s.split("\n"):
        ln = re.sub(r"[ \t]+", " ", ln).strip()
        if ln:
            out.append(ln)
    return "\n".join(out)


def _asset_refs(text):
    """Asset names referenced by markdown/HTML links, lowercased."""
    return {m.lower() for m in re.findall(r"assets/([^)\"'\\\s]+)", text or "")}


def _block_refs(text):
    """Block ids referenced either as `((id "text"))` marks or siyuan:// URLs."""
    return set(re.findall(r"(?:siyuan://blocks/|\(\(\s*)(\d{14}-[0-9a-z]{7})",
                          text or ""))


def _counts(text):
    return {
        "chars": len(text),
        "lines": text.count("\n") + 1 if text else 0,
        "headings": len(re.findall(r"(?m)^#{1,6} ", text)),
        "assets": len(_asset_refs(text)),
        "block_refs": len(_block_refs(text)),
        "callouts": len(re.findall(r"(?m)^> \[!", text)),
        "images": len(re.findall(r"!\[", text)),
    }


def loss_report(live_md, new_md, protected=()):
    """Q29: what would disappear if `new_md` replaced `live_md`.

    Both sides are normalised first. Returns a dict:
      ok            — True when nothing meaningful is lost
      lost_lines    — live prose lines (>= SIG_MIN_CHARS) absent from new
      lost_assets   — asset names referenced live but not in the payload
      lost_refs     — block ids referenced live but not in the payload
      missing_protected — caller-pinned strings that did not survive
      counts        — live vs new counters, and the char delta ratio
      reasons       — short human-readable causes (empty when ok)
    """
    live, new = normalize_md(live_md), normalize_md(new_md)
    live_lines = [ln for ln in live.split("\n") if len(ln) >= SIG_MIN_CHARS]
    lost_lines = [ln for ln in live_lines if ln not in new]
    l_assets, n_assets = _asset_refs(live), _asset_refs(new)
    l_refs, n_refs = _block_refs(live), _block_refs(new)
    lost_assets = sorted(l_assets - n_assets)
    lost_refs = sorted(l_refs - n_refs)
    missing_protected = [p for p in protected if strip_zw(p) not in new]
    lc, nc = _counts(live), _counts(new)
    delta = (nc["chars"] - lc["chars"]) / lc["chars"] if lc["chars"] else 0.0

    reasons = []
    if lost_lines:
        reasons.append(f"{len(lost_lines)} live paragraph(s) missing")
    if lost_assets:
        reasons.append(f"{len(lost_assets)} asset link(s) missing")
    if lost_refs:
        reasons.append(f"{len(lost_refs)} block reference(s) missing")
    if missing_protected:
        reasons.append(f"{len(missing_protected)} pinned marker(s) missing")
    if lc["chars"] > 200 and delta < -SHRINK_LIMIT:
        reasons.append(f"body shrank {delta:.1%}")

    return {
        "ok": not reasons,
        "lost_lines": lost_lines,
        "lost_assets": lost_assets,
        "lost_refs": lost_refs,
        "missing_protected": missing_protected,
        "counts": {"live": lc, "new": nc, "delta_ratio": round(delta, 4)},
        "reasons": reasons,
    }


def format_loss_report(report):
    c = report["counts"]
    lines = ["REFUSED — this write would delete live content (Q29)."]
    for r in report["reasons"]:
        lines.append(f"  - {r}")
    lines.append(f"  chars: {c['live']['chars']} -> {c['new']['chars']} "
                 f"({c['delta_ratio']:+.1%}), headings: "
                 f"{c['live']['headings']} -> {c['new']['headings']}, "
                 f"assets: {c['live']['assets']} -> {c['new']['assets']}, "
                 f"block refs: {c['live']['block_refs']} -> {c['new']['block_refs']}")
    for ln in report["lost_lines"][:8]:
        lines.append(f"  lost: {ln[:90]}")
    if len(report["lost_lines"]) > 8:
        lines.append(f"  ... {len(report['lost_lines']) - 8} more")
    for a in report["lost_assets"][:5]:
        lines.append(f"  lost asset: {a}")
    for p in report["missing_protected"][:5]:
        lines.append(f"  lost marker: {p[:60]}")
    lines.append("Take the base from a fresh exportMdContent, merge the user's "
                 "edits, or get an explicit OK and retry with allow_loss=True.")
    return "\n".join(lines)


def export_content(base, token, doc_id):
    """Fresh export of the whole doc as markdown (frontmatter included)."""
    from sy import call
    return call(base, token, "/api/export/exportMdContent", {"id": doc_id})["content"]


def export_body(raw, drop_h1=True):
    """Strip export decorations: YAML frontmatter and the auto-generated
    leading `# Title` line (the block tree has neither)."""
    body = raw
    if body.startswith("---\n"):
        end = body.find("\n---", 4)
        if end != -1:
            body = body[body.find("\n", end + 1) + 1:]
    body = body.lstrip("\n")
    if drop_h1 and body.startswith("# "):
        body = body[body.find("\n") + 1:]
    return body.lstrip("\n")


def baseline_snapshot(base, token, doc_id, out_dir, note=""):
    """Q29: keep the pre-write copy outside `data/`, with a hash.

    Returns {path, sha256, chars, blocks}. Write the same dict into your
    journal so a later session can prove which version it started from.
    """
    from sy import call
    raw = export_content(base, token, doc_id)
    body = normalize_md(export_body(raw))
    d = Path(out_dir)
    d.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = d / f"{doc_id}-{stamp}.md"
    path.write_text(body, encoding="utf-8", newline="\n")
    kids = call(base, token, "/api/block/getChildBlocks", {"id": doc_id})
    return {
        "path": str(path),
        "sha256": hashlib.sha256(body.encode("utf-8")).hexdigest()[:16],
        "chars": len(body),
        "blocks": len(kids),
        "note": note,
    }


def preflight_guard(base, token, doc_id, new_md, protected=(), live_md=None):
    """Q29 gate: compare the payload against the LIVE body right before writing.

    Must be called before any delete. `live_md` lets the caller reuse an export
    taken seconds earlier; otherwise it exports now.
    """
    live = live_md if live_md is not None else export_body(
        export_content(base, token, doc_id))
    return loss_report(live, new_md, protected=protected)


def replace_pairs(md, pairs):
    """Apply literal (old, new) replacements, each asserted to hit exactly
    once. Returns the new text; raises with a per-pair report on failure —
    nothing is written to SiYuan by this function."""
    failed = []
    for i, (old, new) in enumerate(pairs):
        md2, n = re.subn(zx(old), lambda _m, _n=new: _n, md)
        if n == 1:
            md = md2
        else:
            failed.append((i, n, old[:60]))
    if failed:
        report = "\n".join(f"  #{i} hits={n}: {head}" for i, n, head in failed)
        raise RuntimeError(f"{len(failed)}/{len(pairs)} pairs failed "
                           f"(0 = not found, >1 = ambiguous):\n{report}")
    return md


def _is_drained(kids):
    """Q13/Q19: after deleting all children SiYuan regenerates exactly one
    zero-length `p` as a placeholder — that (or truly empty) is drained."""
    if not kids:
        return True
    return (len(kids) == 1 and kids[0].get("type") == "p"
            and not (kids[0].get("markdown") or "").strip())


def fix_a_replace(base, token, doc_id, md, max_rounds=5, confirm_children=None,
                  allow_loss=False, protected=(), live_md=None):
    """Q1 Fix A, hardened per Q13 and Q29: GUARD first (refuse to drop live
    content unless allow_loss), then delete every child, re-read until the doc
    is drained (empty, or SiYuan's regenerated placeholder `p`), only then
    updateBlock ONCE with the full new markdown. Non-empty survivors beyond
    the placeholder raise. `confirm_children(doc_id)` is an optional
    pre-flight check; `protected` pins strings that must survive.
    Returns the pre-write child count.
    """
    from sy import call

    if not allow_loss:
        report = preflight_guard(base, token, doc_id, md,
                                 protected=protected, live_md=live_md)
        if not report["ok"]:
            raise ContentLossError(report)

    def children():
        return call(base, token, "/api/block/getChildBlocks", {"id": doc_id})

    if confirm_children is not None:
        confirm_children(doc_id)
    before = len(children())
    for _round in range(max_rounds):
        kids = children()
        if _is_drained(kids):
            break
        for b in kids:
            call(base, token, "/api/block/deleteBlock", {"id": b["id"]})
        time.sleep(0.5)
    else:
        survivors = [(b["id"], b.get("type"), (b.get("markdown") or "")[:40])
                     for b in children() if not _is_drained([b])]
        raise RuntimeError(f"children not drained after {max_rounds} delete "
                           f"rounds (Q13): {survivors}")
    call(base, token, "/api/block/updateBlock",
         {"id": doc_id, "dataType": "markdown", "data": md})
    return before


def verify_markers(base, token, doc_id, mine, theirs=None, before=None):
    """Q20/Q29 dual-marker check on a FRESH export, invisible chars stripped.
    `before` = a counts dict from loss_report; when given, also assert assets,
    block refs and headings did not decrease. Returns dict with the missing
    lists — all empty and `count_ok` True means verified."""
    t = strip_zw(export_content(base, token, doc_id))
    out = {
        "missing_mine": [m for m in mine if m not in t],
        "missing_theirs": [m for m in (theirs or []) if m not in t],
        "note_count": t.count("> [!NOTE]"),
        "chars": len(t),
        "count_ok": True,
        "count_problems": [],
    }
    if before:
        now = _counts(normalize_md(t))
        for key in ("assets", "block_refs", "headings"):
            if now[key] < before.get(key, 0):
                out["count_ok"] = False
                out["count_problems"].append(f"{key} {before.get(key)} -> {now[key]}")
    return out


def structure_report(base, token, doc_id):
    """Q22: structure-level check after a whole-doc write. Content-marker and
    heading-count assertions can PASS on a broken doc (unparsed raw-markdown
    p blocks contain the same `## ` lines), so also assert the block-type
    histogram and that no `p` block starts with raw markdown (table rule /
    heading / fence). Returns dict: total, types, leaks, leak_samples."""
    import re
    from collections import Counter
    from sy import call
    kids = call(base, token, "/api/block/getChildBlocks", {"id": doc_id})
    hist = Counter(b["type"] for b in kids)
    leak = [b for b in kids if b.get("type") == "p"
            and re.search(r"(?m)^(?:\| ?-{3,}|#{1,3} |```)", (b.get("markdown") or ""))]
    return {"total": len(kids), "types": dict(hist), "leaks": len(leak),
            "leak_samples": [(b["id"], (b.get("markdown") or "")[:40]) for b in leak[:3]]}
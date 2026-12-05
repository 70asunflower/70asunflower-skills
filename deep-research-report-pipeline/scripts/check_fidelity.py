#!/usr/bin/env python3
"""Research report fidelity & hygiene checker (v_old -> v_new, or single-file scan).

Usage:
    python scripts/check_fidelity.py report.md                    # single-file hygiene scan
    python scripts/check_fidelity.py old.md new.md                # full fidelity diff + hygiene scan
"""
from __future__ import annotations

import collections
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

URL_RE = re.compile(r"https?://[^\s\)\]>\"']+")
REF_LINE_RE = re.compile(r"^\s*(?:\[\d+\]|\d+\.)\s+", re.M)
NUM_UNIT_RE = re.compile(
    r"(?<!\w)\d+(?:\.\d+)?\s*(?:%|‰|ms|us|µs|ns|s|min|h|Hz|kHz|MHz|GHz|B|KB|MB|GB|TB|"
    r"bps|Mbps|Gbps|W|mW|kW|V|mV|A|mA|K|°C|mm|cm|m|km|g|kg|rad|krad|Gy|µGy|MeV|GeV|USD|CNY|元|万元|亿元|倍)\b"
)
EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]")
CLICHE_RE = re.compile(r"赋能|抓手|闭环|打通|助力|奠定坚实基础|不言而喻|毋庸置疑|值得一提的是|总而言之")
COLLOQUIAL_RE = re.compile(r"连坐|兜底|其实|说白了|搞定|拉满|天花板|贼快")


def extract_metrics(text: str) -> dict:
    urls = URL_RE.findall(text)
    nums = collections.Counter(re.sub(r"\s+", "", m) for m in NUM_UNIT_RE.findall(text))
    dash_lines = sum(1 for ln in text.splitlines() if "——" in ln)
    return {
        "chars": len(text),
        "lines": len(text.splitlines()),
        "url_set": set(urls),
        "url_count": len(urls),
        "ref_lines": len(REF_LINE_RE.findall(text)),
        "num_units": nums,
        "dash_lines": dash_lines,
        "emojis": len(EMOJI_RE.findall(text)),
        "cliches": collections.Counter(CLICHE_RE.findall(text)),
        "colloquials": collections.Counter(COLLOQUIAL_RE.findall(text)),
    }


def main(argv: list[str]) -> int:
    if len(argv) not in (2, 3):
        print("Usage: check_fidelity.py <report.md> [new_report.md]", file=sys.stderr)
        return 2

    if len(argv) == 2:
        p = Path(argv[1])
        m = extract_metrics(p.read_text(encoding="utf-8"))
        print(f"File: {p} ({m['lines']} lines, {m['chars']} chars)")
        print(f"URLs: {m['url_count']} ({len(m['url_set'])} unique) | Ref lines: {m['ref_lines']}")
        print(f"Hygiene: dash_lines={m['dash_lines']}, emojis={m['emojis']}, "
              f"cliches={dict(m['cliches'])}, colloquials={dict(m['colloquials'])}")
        return 0

    p_old, p_new = Path(argv[1]), Path(argv[2])
    m1 = extract_metrics(p_old.read_text(encoding="utf-8"))
    m2 = extract_metrics(p_new.read_text(encoding="utf-8"))

    issues = 0
    lost_urls = sorted(m1["url_set"] - m2["url_set"])
    added_urls = sorted(m2["url_set"] - m1["url_set"])
    if lost_urls or added_urls:
        issues += 1
        print(f"[DIFF] URLs: lost={len(lost_urls)}, added={len(added_urls)}")
        for u in lost_urls[:10]:
            print(f"  - {u}")
        for u in added_urls[:10]:
            print(f"  + {u}")

    if m1["url_count"] != m2["url_count"]:
        issues += 1
        print(f"[DIFF] Total URL occurrences: {m1['url_count']} -> {m2['url_count']}")

    if m1["ref_lines"] != m2["ref_lines"]:
        issues += 1
        print(f"[DIFF] Reference line count: {m1['ref_lines']} -> {m2['ref_lines']}")

    lost_nums = m1["num_units"] - m2["num_units"]
    added_nums = m2["num_units"] - m1["num_units"]
    if lost_nums or added_nums:
        issues += 1
        print(f"[DIFF] Number+unit tokens: lost={dict(lost_nums)}, added={dict(added_nums)}")

    print(f"New file hygiene: dash_lines={m2['dash_lines']}, emojis={m2['emojis']}, "
          f"cliches={dict(m2['cliches'])}, colloquials={dict(m2['colloquials'])}")
    print("RESULT:", "PASS (0 fidelity diffs)" if issues == 0 else f"REVIEW ({issues} fidelity diff categories)")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

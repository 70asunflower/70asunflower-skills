# -*- coding: utf-8 -*-
"""Automated test suite for layoutfix (edit / probe / CLI / tune HTTP server).

Run from anywhere with zero third-party test dependencies:
    python -B tests/test_layoutfix.py
"""
from __future__ import annotations

import json
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import edit
import layoutfix
import probe
import tune

DEMO_ALL = ROOT / "demo" / "test_all_features.svg"


def _write(path: Path, content: str) -> Path:
    path.write_bytes(content.encode("utf-8"))
    return path


def _cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-B", str(ROOT / "layoutfix.py"), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _http_json(url: str, payload: dict | None = None) -> dict:
    if payload is None:
        req = urllib.request.Request(url, method="GET")
    else:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            url, data=data, method="POST",
            headers={"Content-Type": "application/json"},
        )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


class TestEditCore(unittest.TestCase):
    def test_lf_preserved_and_stroke_width_untouched(self):
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100">\n'
            '  <rect x="10" y="10" stroke-width="2" width="80" height="40" fill="#eee"/>\n'
            "</svg>\n"
        )
        with tempfile.TemporaryDirectory() as td:
            p = _write(Path(td) / "a.svg", svg)
            edit.set_values(p, "rect:0", {"width": 120})
            after = p.read_bytes()
            self.assertNotIn(b"\r\n", after)
            text = after.decode("utf-8")
            self.assertIn('stroke-width="2"', text)
            self.assertIn('width="120"', text)
            edit.undo_last(p)
            self.assertEqual(p.read_bytes(), svg.encode("utf-8"))

    def test_single_quotes_and_nan_zero_guards(self):
        svg = "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 200 100'>\n<rect x='10' y='20' width='50' height='30'/>\n</svg>\n"
        with tempfile.TemporaryDirectory() as td:
            p = _write(Path(td) / "sq.svg", svg)
            with self.assertRaises(ValueError):
                edit.move(p, "rect:0", float("nan"), 0.0)
            with self.assertRaises(RuntimeError):
                edit.move(p, "rect:0", 0.0, 0.0)
            edit.move(p, "rect:0", 5.0, -2.5)
            self.assertIn("x='15'", edit.read_raw(p))
            self.assertIn("y='17.5'", edit.read_raw(p))
            edit.undo_last(p)
            self.assertEqual(p.read_bytes(), svg.encode("utf-8"))

    def test_inventory_does_not_bleed_across_text_tags(self):
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100">\n'
            '  <text id="t1" x="10" y="20">A</text>\n'
            '  <text id="t2" x="10" y="50"><tspan>First</tspan><tspan dy="14">Second</tspan></text>\n'
            "</svg>\n"
        )
        items = edit.inventory(svg)
        self.assertEqual(items[0]["eid"], "text:0")
        self.assertEqual(items[0]["hint"], "A")
        self.assertEqual(items[0]["gid"], "t1")
        self.assertEqual(items[1]["hint"], "FirstSecond")

    def test_namespace_prefixed_text_region(self):
        svg = (
            '<svg:svg xmlns:svg="http://www.w3.org/2000/svg" viewBox="0 0 200 100">\n'
            '  <svg:text x="10" y="30" font-size="14">Old</svg:text>\n'
            "</svg:svg>\n"
        )
        with tempfile.TemporaryDirectory() as td:
            p = _write(Path(td) / "ns.svg", svg)
            edit.set_text(p, "text:0", "Line 1\nLine 2")
            raw = edit.read_raw(p)
            self.assertIn("<tspan", raw)
            self.assertIn("</svg:text>", raw)
            edit.undo_last(p)
            self.assertEqual(p.read_bytes(), svg.encode("utf-8"))

    def test_per_element_address_parity(self):
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300">\n'
            '  <defs><marker id="m"><path d="M0 0 L6 3 L0 6 Z"/></marker></defs>\n'
            '  <rect x="0" y="0" width="400" height="300" fill="#fff"/>\n'
            '  <g id="grp">\n'
            '    <rect x="20" y="20" width="80" height="40" fill="#eef"/>\n'
            '    <text x="30" y="45" font-size="12">Alpha</text>\n'
            '  </g>\n'
            '  <line x1="100" y1="40" x2="180" y2="40" stroke="#000"/>\n'
            '  <polyline points="20,100 80,100 80,150" fill="none" stroke="#000"/>\n'
            '  <path d="M 100 100 L 180 120" fill="none" stroke="#000"/>\n'
            '  <circle cx="240" cy="60" r="20" fill="#ccc"/>\n'
            '  <ellipse cx="300" cy="60" rx="25" ry="15" fill="#ddd"/>\n'
            '  <polygon points="220,140 260,140 240,180" fill="#eee"/>\n'
            "</svg>\n"
        )
        orig_tags = [t["text"] for t in edit.iter_tags(svg) if not t["closing"] and t["name"] in edit.MOVABLE]
        inv = edit.inventory(svg)
        self.assertEqual(len(inv), len(orig_tags))
        for idx, el in enumerate(inv):
            moved = edit.apply_move(svg, el["eid"], 5.0, 0.0)
            new_tags = [t["text"] for t in edit.iter_tags(moved) if not t["closing"] and t["name"] in edit.MOVABLE]
            diffs = [i for i, (a, b) in enumerate(zip(orig_tags, new_tags)) if a != b]
            self.assertEqual(diffs, [idx], f"eid {el['eid']} changed wrong tags: {diffs}")


class TestEditRoundTripAndFixes(unittest.TestCase):
    SAMPLE = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200">\n'
        '  <rect id="r1" x="20" y="20" width="100" height="50" fill="#eef"/>\n'
        '  <text id="t1" x="30" y="50" font-size="14">Keep Me</text>\n'
        '  <rect id="r2" x="200" y="20" width="100" height="50" fill="#fee"/>\n'
        '  <text id="t2" x="210" y="50" font-size="14" transform="rotate(15)">Rotated</text>\n'
        "</svg>\n"
    )

    def test_rotated_transform_prepend_and_undo(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write(Path(td) / "tf.svg", self.SAMPLE)
            edit.move(p, "text:1", 10.0, -5.0)
            raw = edit.read_raw(p)
            self.assertIn('transform="translate(10,-5) rotate(15)"', raw)
            edit.undo_last(p)
            self.assertEqual(p.read_bytes(), self.SAMPLE.encode("utf-8"))

    def test_group_non_adjacent_preserves_middle_sibling_and_ungroup_keeps_children(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write(Path(td) / "grp.svg", self.SAMPLE)
            # Group r1 (rect:0) and r2 (rect:1) with t1 (text:0) in between
            op = edit.group_elements(p, ["rect:0", "rect:1"])
            grouped = edit.read_raw(p)
            self.assertIn("Keep Me", grouped)
            self.assertIn('id="r1"', grouped)
            self.assertIn('id="r2"', grouped)
            self.assertIn('<g data-ffgroup="1">', grouped)

            # Now ungroup the newly created group: ALL children must survive!
            edit.ungroup_element(p, op["id"])
            ungrouped = edit.read_raw(p)
            self.assertNotIn('<g data-ffgroup="1">', ungrouped)
            self.assertIn('id="r1"', ungrouped)
            self.assertIn('id="r2"', ungrouped)
            self.assertIn("Keep Me", ungrouped)

            # Undo ungroup -> back to grouped; redo -> back to ungrouped
            last = edit.undo_last(p)
            self.assertEqual(edit.read_raw(p), grouped)
            self.assertEqual(edit.redo_op(edit.read_raw(p), last), ungrouped)

            # Undo group -> exact original bytes!
            edit.undo_last(p)
            self.assertEqual(p.read_bytes(), self.SAMPLE.encode("utf-8"))

    def test_ungroup_rejects_transformed_g(self):
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100">\n'
            '  <g transform="translate(10,20)"><rect x="0" y="0" width="50" height="30"/></g>\n'
            "</svg>\n"
        )
        with tempfile.TemporaryDirectory() as td:
            p = _write(Path(td) / "gtf.svg", svg)
            with self.assertRaises(ValueError):
                edit.ungroup_element(p, "g:0")

    def test_paste_different_tag_with_offset_and_undo(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write(Path(td) / "paste.svg", self.SAMPLE)
            # Paste a <text> right after a <rect> with dx/dy offset
            op = edit.paste_element(p, '<text x="10" y="20">Pasted</text>', "rect:0", dx=12, dy=8)
            raw = edit.read_raw(p)
            self.assertIn('<text x="22" y="28">Pasted</text>', raw)
            self.assertEqual(op["new"], "text:0")
            edit.undo_last(p)
            self.assertEqual(p.read_bytes(), self.SAMPLE.encode("utf-8"))

    def test_tree_view_hidden_toggle(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write(Path(td) / "vis.svg", self.SAMPLE)
            edit.move_multi(p, [{"id": "rect:0", "set": {"visibility": "hidden"}}])
            tv = edit.tree_view(edit.read_raw(p))
            r0 = next(n for n in tv if n["eid"] == "rect:0")
            self.assertTrue(r0["hidden"])
            edit.move_multi(p, [{"id": "rect:0", "set": {"visibility": "visible"}}])
            tv2 = edit.tree_view(edit.read_raw(p))
            r0b = next(n for n in tv2 if n["eid"] == "rect:0")
            self.assertFalse(r0b["hidden"])
            edit.undo_last(p)
            edit.undo_last(p)
            self.assertEqual(p.read_bytes(), self.SAMPLE.encode("utf-8"))

    def test_clean_ops_merges_distinct_set_attrs_without_losing_from(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write(Path(td) / "clean.svg", self.SAMPLE)
            edit.set_values(p, "rect:0", {"width": 150})
            edit.set_values(p, "rect:0", {"height": 80})
            st = edit.clean_ops(p)
            self.assertEqual(st["before"], 2)
            self.assertEqual(st["after"], 1)
            ops = edit.read_ops(p)
            self.assertEqual(ops[0]["to"], {"width": 150, "height": 80})
            self.assertEqual(ops[0]["from"], {"width": "100", "height": "50"})
            edit.undo_last(p)
            self.assertEqual(p.read_bytes(), self.SAMPLE.encode("utf-8"))


class TestProbeGeometry(unittest.TestCase):
    def test_demo_all_features_detects_all_8_categories_with_ids(self):
        rep = probe.run(DEMO_ALL, preflight=True)
        by_code: dict[str, list[dict]] = {}
        for v in rep["violations"]:
            by_code.setdefault(v["code"], []).append(v)

        expected_codes = {
            "text_overlap", "text_occluded", "text_out_of_canvas",
            "arrow_dangling", "arrow_penetrating", "label_offcenter",
            "text_line_collision", "font_too_small",
        }
        self.assertTrue(expected_codes.issubset(by_code.keys()),
                        f"missing codes: {expected_codes - set(by_code.keys())}")
        # text_occluded must report text + occluding rect eids & ffids
        occ = by_code["text_occluded"][0]
        self.assertIn("t-occluded", occ["eids"])
        self.assertIn("rect-cover", occ["eids"])
        self.assertGreaterEqual(len(occ["ffids"]), 2)
        # text_line_collision must include connector ffid
        coll = by_code["text_line_collision"][0]
        self.assertEqual(len(coll["ffids"]), 2)
        # font_too_small deduplicated to 1 entry for the single line t-tiny
        self.assertEqual(len(by_code["font_too_small"]), 1)

    def test_css_class_fill_and_inline_style_anchor(self):
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200" width="400" height="200">\n'
            '  <style>.card { fill: #eef4ff; stroke: #2255aa; }</style>\n'
            '  <rect id="card1" class="card" x="50" y="40" width="240" height="90"/>\n'
            '  <text id="lbl1" x="120" y="90" style="text-anchor:middle;font-size:14px">Offcenter</text>\n'
            "</svg>\n"
        )
        with tempfile.TemporaryDirectory() as td:
            p = _write(Path(td) / "css.svg", svg)
            rep = probe.run(p)
            codes = [v["code"] for v in rep["violations"]]
            self.assertIn("label_offcenter", codes)

    def test_defs_marker_ignored_and_mhv_path_parsed(self):
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 240" width="400" height="240">\n'
            '  <defs><marker id="arr" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="6" markerHeight="6">'
            '<path d="M0,0 L10,5 L0,10 Z" fill="#333"/></marker></defs>\n'
            '  <text id="corner" x="2" y="14" font-size="12">TopLeft</text>\n'
            '  <rect id="b1" x="20" y="60" width="100" height="60" fill="#eef"/>\n'
            '  <path id="p1" d="M 120 90 H 220 V 180" fill="none" stroke="#333" marker-end="url(#arr)"/>\n'
            "</svg>\n"
        )
        with tempfile.TemporaryDirectory() as td:
            p = _write(Path(td) / "mhv.svg", svg)
            rep = probe.run(p)
            codes = [v["code"] for v in rep["violations"]]
            self.assertNotIn("text_line_collision", codes)
            self.assertIn("arrow_dangling", codes)

    def test_translate_transform_resolves_dangling_arrow(self):
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200" width="400" height="200">\n'
            '  <defs><marker id="arr" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="6" markerHeight="6">'
            '<path d="M0,0 L10,5 L0,10 Z" fill="#333"/></marker></defs>\n'
            '  <rect id="b1" x="20" y="60" width="100" height="60" fill="#eef"/>\n'
            '  <rect id="b2" x="240" y="60" width="100" height="60" fill="#eef"/>\n'
            '  <polyline id="arr1" points="120,90 200,90" fill="none" stroke="#333" marker-end="url(#arr)"/>\n'
            "</svg>\n"
        )
        with tempfile.TemporaryDirectory() as td:
            p = _write(Path(td) / "move_arr.svg", svg)
            self.assertIn("arrow_dangling", [v["code"] for v in probe.run(p)["violations"]])
            # Move b2 left by 40 via transform or move arrow via polyline + shorten gap:
            # Move b2 left by 40 so x=200 touches polyline end (200, 90)
            edit.move(p, "rect:1", -40.0, 0.0)
            self.assertNotIn("arrow_dangling", [v["code"] for v in probe.run(p)["violations"]])
            # Undo, then translate a <g>-wrapped rect instead to verify transform parsing
            edit.undo_last(p)
            edit.set_values(p, "rect:1", {"transform": "translate(-40, 0)"})
            self.assertNotIn("arrow_dangling", [v["code"] for v in probe.run(p)["violations"]])

    def test_scaled_viewbox_normalization(self):
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 600" width="400" height="300">\n'
            '  <text id="t1" x="200" y="200" font-size="24" fill="#111">Scaled Bus Signal</text>\n'
            '  <line id="l1" x1="150" y1="192" x2="450" y2="192" stroke="#d00" stroke-width="3"/>\n'
            "</svg>\n"
        )
        with tempfile.TemporaryDirectory() as td:
            p = _write(Path(td) / "scaled.svg", svg)
            rep = probe.run(p)
            self.assertEqual(rep["canvas"], {"w": 800.0, "h": 600.0})
            codes = [v["code"] for v in rep["violations"]]
            self.assertIn("text_line_collision", codes)
            coll = next(v for v in rep["violations"] if v["code"] == "text_line_collision")
            # Region must be in viewBox coordinates (~200), not halved (~100)
            self.assertGreater(coll["region"][0], 180.0)

    def test_print_spec_exact_6pt_threshold(self):
        # At CSS 96dpi: 7.33px = 5.5pt (< 6.0pt, warn); 8.67px = 6.5pt (>= 6.0pt, pass)
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 120" width="400" height="120">\n'
            '  <text id="small55" x="20" y="40" font-size="7.33">Five Point Five</text>\n'
            '  <text id="ok65" x="20" y="80" font-size="8.67">Six Point Five</text>\n'
            "</svg>\n"
        )
        with tempfile.TemporaryDirectory() as td:
            p = _write(Path(td) / "pt.svg", svg)
            rep = probe.run(p, preflight=True)
            smalls = [v for v in rep["violations"] if v["code"] == "font_too_small"]
            self.assertEqual(len(smalls), 1)
            self.assertEqual(smalls[0]["eids"], ["small55"])

    def test_pdf_overlap_and_preflight(self):
        import pymupdf
        with tempfile.TemporaryDirectory() as td:
            pdf_path = Path(td) / "fig.pdf"
            doc = pymupdf.open()
            page = doc.new_page(width=300, height=150)
            page.insert_text((30, 50), "Overlap Left Text", fontsize=12)
            page.insert_text((55, 51), "Overlap Right Text", fontsize=12)
            page.insert_text((30, 100), "Tiny PDF Footnote", fontsize=4.5)
            doc.save(str(pdf_path))
            doc.close()

            rep = probe.run(pdf_path, preflight=True)
            codes = {v["code"] for v in rep["violations"]}
            self.assertIn("text_overlap", codes)
            self.assertIn("font_too_small", codes)
            self.assertEqual(rep["counts"]["errors"], 1)


class TestCLIAndReplay(unittest.TestCase):
    def test_version_and_batch_check(self):
        v = _cli("--version")
        self.assertEqual(v.returncode, 0)
        self.assertIn(layoutfix.VERSION, v.stdout)

        with tempfile.TemporaryDirectory() as td:
            clean_svg = _write(
                Path(td) / "clean.svg",
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 120" width="300" height="120">\n'
                '  <rect x="20" y="20" width="260" height="80" fill="#eef"/>\n'
                '  <text x="150" y="65" font-size="14" text-anchor="middle">Clean Label</text>\n'
                "</svg>\n",
            )
            bad_svg = _write(Path(td) / "bad.svg", DEMO_ALL.read_bytes().decode("utf-8"))
            r = _cli("check", str(td), "--json", "--strict")
            self.assertEqual(r.returncode, 7, r.stderr)
            data = json.loads(r.stdout)
            self.assertEqual(data["summary"]["total"], 2)
            self.assertEqual(data["summary"]["failed_files"], 1)
            self.assertEqual(clean_svg.exists(), True)
            self.assertEqual(bad_svg.exists(), True)

    def test_fix_set_set_text_order_ops_undo_cli(self):
        with tempfile.TemporaryDirectory() as td:
            fig = _write(Path(td) / "fig.svg", DEMO_ALL.read_bytes().decode("utf-8"))
            orig_bytes = fig.read_bytes()

            # 1) fix --dry then real fix centers lbl-offcenter
            r_dry = _cli("fix", str(fig), "--dry", "--json")
            self.assertEqual(r_dry.returncode, 0, r_dry.stderr)
            self.assertEqual(len(json.loads(r_dry.stdout)["planned"]), 1)
            self.assertEqual(fig.read_bytes(), orig_bytes)

            r_fix = _cli("fix", str(fig), "--json")
            self.assertEqual(r_fix.returncode, 0, r_fix.stderr)
            fix_res = json.loads(r_fix.stdout)
            self.assertEqual(len(fix_res["applied"]), 1)
            self.assertLess(fix_res["after"]["warns"], fix_res["before"]["warns"])

            # 2) set width on box-a (rect:0)
            r_set = _cli("set", str(fig), "--id", "rect:0", "width=210", "--json")
            self.assertEqual(r_set.returncode, 0, r_set.stderr)
            self.assertIn('width="210"', edit.read_raw(fig))

            # 3) set-text with \n -> tspan + expect guard
            r_bad = _cli("set-text", str(fig), "--id", "text:5", "--text", "X", "--expect", "WRONG")
            self.assertEqual(r_bad.returncode, 1)
            r_txt = _cli("set-text", str(fig), "--id", "text:5", "--text", "LineA\\nLineB",
                         "--expect", "核心总线", "--json")
            self.assertEqual(r_txt.returncode, 0, r_txt.stderr)
            self.assertIn("<tspan", edit.read_raw(fig))

            # 4) order front on occluded text (text:7) clears text_occluded
            r_ord = _cli("order", str(fig), "--id", "text:7", "front", "--expect", "被遮盖", "--json")
            self.assertEqual(r_ord.returncode, 0, r_ord.stderr)
            after_ord = probe.run(fig)
            self.assertNotIn("text_occluded", [v["code"] for v in after_ord["violations"]])

            # 5) add a move_multi & group/ungroup op, then verify `ops` prints ALL kinds without crashing
            edit.move_multi(fig, [{"id": "rect:0", "dx": 2, "dy": 0}, {"id": "rect:1", "dx": 2, "dy": 0}])
            r_ops = _cli("ops", str(fig))
            self.assertEqual(r_ops.returncode, 0, r_ops.stderr)
            self.assertIn("multi", r_ops.stdout)
            self.assertIn("set_text", r_ops.stdout)
            self.assertIn("order", r_ops.stdout)

            # 6) ls --json & layers --json
            r_ls = _cli("ls", str(fig), "--json")
            self.assertEqual(r_ls.returncode, 0, r_ls.stderr)
            self.assertGreater(json.loads(r_ls.stdout)["count"], 5)
            r_lay = _cli("layers", str(fig), "--json")
            self.assertEqual(r_lay.returncode, 0, r_lay.stderr)
            self.assertGreater(json.loads(r_lay.stdout)["nodes"], 5)

            # 7) undo all 5 ops -> byte-exact original!
            r_undo = _cli("undo", str(fig), "-n", "5", "--json")
            self.assertEqual(r_undo.returncode, 0, r_undo.stderr)
            self.assertEqual(json.loads(r_undo.stdout)["count"], 5)
            self.assertEqual(fig.read_bytes(), orig_bytes)

    def test_replay_with_shifted_indices_and_undo_byte_exact(self):
        v1_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200">\n'
            '  <text id="a" x="20" y="40" font-size="14">Alpha Channel</text>\n'
            '  <text id="b" x="20" y="90" font-size="14">Beta Register</text>\n'
            '  <text id="c" x="20" y="140" font-size="14">Gamma Output</text>\n'
            "</svg>\n"
        )
        # Regenerated v2 inserts a brand new <text> at top, shifting every text:N by +1!
        v2_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200">\n'
            '  <text id="hdr" x="20" y="18" font-size="16">New Header</text>\n'
            '  <text id="a" x="20" y="40" font-size="14">Alpha Channel</text>\n'
            '  <text id="b" x="20" y="90" font-size="14">Beta Register</text>\n'
            '  <text id="c" x="20" y="140" font-size="14">Gamma Output</text>\n'
            "</svg>\n"
        )
        with tempfile.TemporaryDirectory() as td:
            p1 = _write(Path(td) / "v1.svg", v1_svg)
            p2 = _write(Path(td) / "v2.svg", v2_svg)

            edit.move(p1, "text:0", 10.0, 0.0)
            edit.set_text(p1, "text:1", "Beta\nUpdated")
            edit.move_multi(p1, [{"id": "text:2", "dx": 0.0, "dy": -6.0}])

            r_dry = _cli("replay", str(p2), str(edit.log_path(p1)), "--dry", "--json")
            self.assertEqual(r_dry.returncode, 0, r_dry.stderr)
            dry_data = json.loads(r_dry.stdout)
            self.assertEqual(dry_data["planned"], 3)
            # Every remapped id must be shifted by +1 (text:1, text:2, text:3)
            self.assertEqual([act["id"] for act in dry_data["actions"]], ["text:1", "text:2", "text:3"])

            r_run = _cli("replay", str(p2), str(edit.log_path(p1)), "--json")
            self.assertEqual(r_run.returncode, 0, r_run.stderr)
            self.assertEqual(json.loads(r_run.stdout)["applied"], 3)

            raw2 = edit.read_raw(p2)
            self.assertIn('id="hdr" x="20"', raw2)
            self.assertIn('id="a" x="30"', raw2)
            self.assertIn("Updated", raw2)
            self.assertIn('id="c" x="20" y="134"', raw2)

            # Undo all 3 replayed ops on v2 must restore v2 byte-for-byte!
            for _ in range(3):
                edit.undo_last(p2)
            self.assertEqual(p2.read_bytes(), v2_svg.encode("utf-8"))


class TestTuneServer(unittest.TestCase):
    def test_http_endpoints_end_to_end(self):
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200" width="400" height="200">\n'
            '  <rect id="r1" x="20" y="20" width="100" height="50" fill="#eef"/>\n'
            '  <text id="t1" x="30" y="50" font-size="14">Server Text</text>\n'
            '  <rect id="r2" x="200" y="20" width="100" height="50" fill="#fee"/>\n'
            "</svg>\n"
        )
        with tempfile.TemporaryDirectory() as td:
            fig = _write(Path(td) / "srv.svg", svg)
            orig = fig.read_bytes()
            port = _free_port()
            th = threading.Thread(
                target=tune.serve,
                kwargs={"fig": fig, "port": port, "open_browser": False, "idle_minutes": 0.0},
                daemon=True,
            )
            th.start()
            base = f"http://127.0.0.1:{port}"
            for _ in range(40):
                try:
                    ping = _http_json(f"{base}/ping")
                    if ping.get("ok"):
                        break
                except Exception:
                    time.sleep(0.05)
            else:
                self.fail("tune server failed to start")

            try:
                st0 = _http_json(f"{base}/state")
                self.assertEqual(st0["counts"]["text"], 1)

                # Apply move + set + set_text + group + ungroup
                self.assertTrue(_http_json(f"{base}/apply", {"id": "text:0", "dx": 8, "dy": -4})["ok"])
                self.assertTrue(_http_json(f"{base}/set", {"id": "rect:0", "attrs": {"width": 130}})["ok"])
                self.assertTrue(_http_json(f"{base}/set_text", {"id": "text:0", "text": "Line 1\nLine 2"})["ok"])
                grp = _http_json(f"{base}/group", {"eids": ["rect:0", "rect:1"]})
                self.assertTrue(grp["ok"])
                self.assertTrue(_http_json(f"{base}/ungroup", {"id": grp["new"]})["ok"])

                st1 = _http_json(f"{base}/state")
                self.assertIn("text:0", st1["touched"])
                self.assertIn("rect:0", st1["touched"])

                # Undo all 5 ops -> exact original bytes
                for _ in range(5):
                    self.assertTrue(_http_json(f"{base}/undo", {})["ok"])
                self.assertEqual(fig.read_bytes(), orig)

                # Redo 1 op -> text moved
                self.assertTrue(_http_json(f"{base}/redo", {})["ok"])
                self.assertIn('x="38"', edit.read_raw(fig))
            finally:
                try:
                    _http_json(f"{base}/shutdown", {})
                except Exception:
                    pass
                th.join(timeout=5)


if __name__ == "__main__":
    unittest.main(verbosity=2)

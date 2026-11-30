#!/usr/bin/env python3
"""deck.py — 改既有 PPTX 的安全封装（paper-slides 配套脚本）

解决的问题（都是实测踩过的）：
  1. editor 的 file_id 会随预览面板重开失效 —— 本脚本每次现查，不缓存。
  2. slide_set_text 会清掉 run 级样式 —— set 子命令自动沿用原样式再重设。
  3. 改文案前不知道会不会折行 —— width 子命令按 Helvetica(Arial 度量兼容) 算行宽，
     不需要 PIL / Chrome / node。

用法（--pptx 可省略，默认取最近一次用过的那份，见 last 文件）：
  python deck.py id    --pptx DECK.pptx
  python deck.py check --pptx DECK.pptx
  python deck.py dump  --pptx DECK.pptx --page 10
  python deck.py notes --pptx DECK.pptx --page 10
  python deck.py set   --pptx DECK.pptx --page 10 --shape 000187 --text "New label"
  python deck.py width --text "Independent, complete reset path" --px 215 --size 18

约定：page 从 0 开始（与 editor 一致）；对用户说“第 10 页”时记得减 1。
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

# ---------------------------------------------------------------- edsdk 定位

PKG = Path.home() / ".workbuddy/plugins/cache/workbuddy-builtin/workbuddy-pptx"


def find_edsdk() -> Path:
    env = os.environ.get("PPTX_EDSDK")
    if env:
        p = Path(env)
        if p.is_file():
            return p
        sys.exit(f"PPTX_EDSDK 指向的文件不存在：{p}")
    cands = [p for p in PKG.glob("*/skills/workbuddy-pptx/scripts/edsdk.py") if p.is_file()]
    if not cands:
        sys.exit(
            "找不到 pptx editor 的 edsdk.py。\n"
            f"预期位置：{PKG}\\<版本>\\skills\\workbuddy-pptx\\scripts\\edsdk.py\n"
            "装好 workbuddy-pptx 后重试，或用环境变量 PPTX_EDSDK 指定。"
        )
    cands.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return cands[0]


class Editor:
    def __init__(self) -> None:
        self.edsdk = find_edsdk()
        self.cwd = self.edsdk.parent.parent  # skills/workbuddy-pptx

    def call(self, tool: str, params: dict, tolerant: bool = False) -> dict:
        payload = json.dumps(params, ensure_ascii=False)
        r = subprocess.run(
            [sys.executable, str(self.edsdk), "call", tool, "--json", payload],
            cwd=str(self.cwd),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        out = (r.stdout or "").strip()
        if r.returncode != 0:
            msg = (r.stderr or out or "未知错误").strip().splitlines()[-1]
            raise RuntimeError(f"{tool} 失败：{msg}")
        try:
            return json.loads(out)
        except json.JSONDecodeError:
            if tolerant:
                return {"_raw": out}
            raise RuntimeError(f"{tool} 返回非 JSON：{out[:200]}")

    # ------------------------------------------------------------ file_id

    def resolve(self, pptx: str) -> str:
        path = str(Path(pptx).resolve())
        fid = self._from_pool(path)
        if fid:
            return fid
        try:
            self.call("open_file", {"file_path": path, "open_with_existing": True}, tolerant=True)
        except RuntimeError as e:
            sys.exit(f"打开失败：{e}")
        for _ in range(20):
            time.sleep(0.5)
            fid = self._from_pool(path)
            if fid and self._pages(fid):
                return fid
        sys.exit(
            "editor 没有给出可用的 file_id。\n"
            "常见原因：文件被 PowerPoint 独占打开，或编辑器还在加载。\n"
            "先关掉 PowerPoint 里的该文件，再重试。"
        )

    def _from_pool(self, path: str) -> str | None:
        try:
            st = self.call("get_pool_status", {"file_path": path})
        except RuntimeError:
            return None
        for ed in st.get("open_editors", []):
            if Path(ed.get("file_path", "")).resolve() == Path(path).resolve():
                return ed.get("file_id")
        return None

    def _pages(self, fid: str) -> int:
        try:
            info = self.call("slide_get_info", {"file_id": fid})
        except RuntimeError:
            return 0
        return int(info.get("slide_count") or 0)


# ---------------------------------------------------------------- 子命令

def cmd_id(ed: Editor, a) -> None:
    fid = ed.resolve(a.pptx)
    info = ed.call("slide_get_info", {"file_id": fid})
    print(f"file_id  : {fid}")
    print(f"页数      : {info['slide_count']}   未保存: {info['is_dirty']}")
    if fid == str(Path(a.pptx).resolve()):
        print("提示      : 当前用路径当 id，可用但不算稳定；后续调用仍走本脚本即可")


def cmd_check(ed: Editor, a) -> None:
    fid = ed.resolve(a.pptx)
    info = ed.call("slide_get_info", {"file_id": fid})
    bad = []
    print(f"页数 {info['slide_count']}  未保存 {info['is_dirty']}  version {info.get('version')}")
    for i in range(int(info["slide_count"])):
        try:
            pg = ed.call("slide_get_page_info", {"file_id": fid, "page_index": i})
        except RuntimeError as e:
            bad.append((i + 1, str(e)))
            continue
        print(f"  p{i + 1:02d}  shapes={pg['shape_count']}")
    if bad:
        print("异常页：", bad)
        sys.exit(1)


def cmd_dump(ed: Editor, a) -> None:
    fid = ed.resolve(a.pptx)
    pg = ed.call("slide_get_page_info", {"file_id": fid, "page_index": a.page})
    print(f"page_index={a.page}（第 {a.page + 1} 页）  shapes={pg['shape_count']}")
    for sh in pg["shapes"]:
        txt = (sh.get("text") or "").replace("\r", " / ").strip()
        box = f"[{sh.get('x', 0):.0f},{sh.get('y', 0):.0f} {sh.get('w', 0):.0f}x{sh.get('h', 0):.0f}]"
        print(f"  {sh['id']:<8} {box:<28} {txt[:90]!r}")


def cmd_notes(ed: Editor, a) -> None:
    fid = ed.resolve(a.pptx)
    txt = ed.call("slide_get_notes_text", {"file_id": fid, "page_index": a.page}).get("text", "")
    for i, line in enumerate(txt.split("\r")):
        print(f"{i:>2} | {line}")


def cmd_set(ed: Editor, a) -> None:
    fid = ed.resolve(a.pptx)
    old = ed.call("slide_get_text", {"file_id": fid, "page_index": a.page, "shape_id": a.shape})
    runs = old.get("runs") or [{}]
    r0 = runs[0]
    style = {
        "bold": a.bold if a.bold is not None else r0.get("bold"),
        "color": a.color or r0.get("color"),
        "font_size": a.size if a.size is not None else r0.get("font_size"),
        "font_name": a.font or r0.get("font_name"),
    }
    style = {k: v for k, v in style.items() if v is not None}
    if not style:
        print("警告：读不到原样式，改完可能掉字号/颜色，建议显式传 --size/--color/--bold")

    ed.call("slide_set_text", {"file_id": fid, "page_index": a.page, "shape_id": a.shape, "text": a.text})
    if style:
        ed.call(
            "slide_set_text_property",
            {"file_id": fid, "page_index": a.page, "shape_id": a.shape, "index": 0, "count": -1, **style},
        )
    back = ed.call("slide_get_text", {"file_id": fid, "page_index": a.page, "shape_id": a.shape})
    got = back.get("text", "").rstrip("\r")
    if got != a.text:
        sys.exit(f"读回不一致：\n  期望 {a.text!r}\n  实际 {got!r}")
    b = (back.get("runs") or [{}])[0]
    print(f"OK  {a.shape}  {got!r}")
    print(f"    样式 {b.get('font_size')}pt bold={b.get('bold')} {b.get('color')} {b.get('font_name')}")
    if not a.no_save:
        res = ed.call("save_file", {"file_id": fid}, tolerant=True)
        print("    已保存" if "_raw" in res else "    已保存")


# ------------------------------------------------- Helvetica 宽度（Arial 兼容）

_W = {
    " ": 278, "!": 278, '"': 355, "#": 556, "$": 556, "%": 889, "&": 667, "'": 191,
    "(": 333, ")": 333, "*": 389, "+": 584, ",": 278, "-": 333, ".": 278, "/": 278,
    ":": 278, ";": 278, "<": 584, "=": 584, ">": 584, "?": 556, "@": 1015,
    "A": 667, "B": 667, "C": 722, "D": 722, "E": 667, "F": 611, "G": 778, "H": 722,
    "I": 278, "J": 500, "K": 667, "L": 556, "M": 833, "N": 722, "O": 778, "P": 667,
    "Q": 778, "R": 722, "S": 667, "T": 611, "U": 722, "V": 667, "W": 944, "X": 667,
    "Y": 667, "Z": 611, "[": 278, "\\": 278, "]": 278, "^": 469, "_": 556, "`": 333,
    "a": 556, "b": 556, "c": 500, "d": 556, "e": 556, "f": 278, "g": 556, "h": 556,
    "i": 222, "j": 222, "k": 500, "l": 222, "m": 833, "n": 556, "o": 556, "p": 556,
    "q": 556, "r": 333, "s": 500, "t": 278, "u": 556, "v": 500, "w": 722, "x": 500,
    "y": 500, "z": 500, "{": 334, "|": 260, "}": 334, "~": 584, "\u2014": 1000,
    "\u2013": 556, "\u2019": 191, "\u201c": 333, "\u201d": 333,
}
_DEFAULT = 556


def _em(text: str) -> int:
    return sum(_W.get(ch, _DEFAULT) for ch in text)


def wrap_lines(text: str, px: float, pt: float) -> list[str]:
    size_px = pt * 96 / 72
    def width(s: str) -> float:
        return _em(s) / 1000 * size_px
    lines, cur = [], ""
    for w in text.split():
        trial = (cur + " " + w).strip()
        if width(trial) <= px or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def cmd_width(ed: Editor | None, a) -> None:
    lines = wrap_lines(a.text, a.px, a.size)
    size_px = a.size * 96 / 72
    print(f"{a.px:g}px 宽 / {a.size:g}pt Arial（≈{size_px:.0f}px 字高）→ {len(lines)} 行")
    for i, l in enumerate(lines, 1):
        print(f"  {i}. {_em(l) / 1000 * size_px:5.0f}px  {l}")
    limit = a.max_lines
    if limit and len(lines) > limit:
        print(f"⚠ 超过 {limit} 行：按 {a.h}px 高的文本框（行高≈1.2em）会溢出，换词或降字号")
        sys.exit(2)
    print("OK 放得下")


# ---------------------------------------------------------------- 入口

DEFAULT_PPTX_FILE = Path(tempfile.gettempdir()) / "paper-slides-last-deck.txt"


def remember(pptx: str) -> None:
    try:
        DEFAULT_PPTX_FILE.write_text(str(Path(pptx).resolve()), encoding="utf-8")
    except OSError:
        pass


def main() -> None:
    ap = argparse.ArgumentParser(description="改既有 PPTX 的安全封装（file_id 重查 / 保留样式 / 行宽预算）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name, fn, help_text, need_pptx=True, need_page=False):
        p = sub.add_parser(name, help=help_text)
        if need_pptx:
            p.add_argument("--pptx", help="deck 路径（省略则用上次的）")
        if need_page:
            p.add_argument("--page", type=int, default=0, help="page_index，从 0 起")
        p.set_defaults(func=fn)

    add("id", cmd_id, "查当前可用 file_id")
    add("check", cmd_check, "页数 / 未保存状态 / 每页形状数")
    add("dump", cmd_dump, "打印某页所有形状的 id、位置、文本", need_page=True)
    add("notes", cmd_notes, "打印某页 notes 各行（带行号）", need_page=True)
    p_set = sub.add_parser("set", help="替换形状文本并保留原样式")
    p_set.add_argument("--pptx", help="deck 路径")
    p_set.add_argument("--page", type=int, required=True, help="page_index，从 0 起")
    p_set.add_argument("--shape", required=True, help="形状 id，如 000187")
    p_set.add_argument("--text", required=True)
    p_set.add_argument("--size", type=float, help="字号 pt；省略则沿用原值")
    p_set.add_argument("--color", help="6 位十六进制，如 0C2340")
    p_set.add_argument("--font", help="字体名，如 Arial")
    p_set.add_argument("--bold", dest="bold", action="store_true", default=None)
    p_set.add_argument("--no-bold", dest="bold", action="store_false")
    p_set.add_argument("--no-save", action="store_true", help="只改不存盘")
    p_set.set_defaults(func=cmd_set)

    p_w = sub.add_parser("width", help="算折行与行宽（Helvetica 度量，Arial 兼容）")
    p_w.add_argument("--text", required=True)
    p_w.add_argument("--px", type=float, default=215, help="文本框可用宽度 px，默认 215")
    p_w.add_argument("--size", type=float, default=18, help="字号 pt，默认 18")
    p_w.add_argument("--max-lines", type=int, default=2, help="最多允许几行，默认 2；0 不检查")
    p_w.add_argument("--h", type=float, default=70, help="文本框高度 px，用于溢出提示")
    p_w.set_defaults(func=cmd_width)

    a = ap.parse_args()

    if a.cmd == "width":
        cmd_width(None, a)
        return

    pptx = a.pptx or (DEFAULT_PPTX_FILE.read_text(encoding="utf-8").strip() if DEFAULT_PPTX_FILE.exists() else None)
    if not pptx:
        sys.exit("请给 --pptx（第一次用必须给）")
    if not Path(pptx).is_file():
        sys.exit(f"文件不存在：{pptx}")
    remember(pptx)

    ed = Editor()
    try:
        a.func(ed, a)
    except RuntimeError as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()

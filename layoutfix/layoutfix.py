# -*- coding: utf-8 -*-
"""layoutfix — 论文/示意图的几何体检与人工微调。

    layoutfix check    fig.svg [more...]   体检（支持多文件/目录、--json/--strict/--preflight）
    layoutfix fix      fig.svg [--dry]     一键应用确定性自动修复（如居中标签对齐）
    layoutfix tune     fig.svg             浏览器里拖动，改完立刻存盘 + 记清单
    layoutfix nudge    fig.svg --id text:3 --dx -1.2 --dy 0    命令行位移（agent 用）
    layoutfix set      fig.svg --id rect:1 width=300 height=90 命令行改属性
    layoutfix set-text fig.svg --id text:4 --text "A\\nB"       命令行改文字与换行
    layoutfix order    fig.svg --id text:4 front               命令行调图层顺序
    layoutfix undo     fig.svg [-n 1]                          撤销最近 N 条改动
    layoutfix ops      fig.svg [--json]                        查看已落地的改动清单
    layoutfix clean    fig.svg [--json]                        清理清单：剔零位移、合并碎片
    layoutfix replay   new.svg old.nudge.jsonl [--dry]         把旧清单套到重绘的新图上
    layoutfix ls       fig.svg [--json]                        列出可拖元素
    layoutfix layers   fig.svg [--json]                        图层结构报告（生成端自查）

坐标一律以图自身单位计算，同时折算成毫米（默认按 96dpi，可用 --width-mm 声明成品宽度）。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

VERSION = "1.2.0"

if sys.platform == "win32":
    try:
        if sys.stdout and hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if sys.stderr and hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# 允许从任意工作目录通过绝对路径直接调用 layoutfix.py
_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import edit
import probe

NUMERIC_ATTRS = {
    "x", "y", "width", "height", "cx", "cy", "r", "rx", "ry",
    "x1", "y1", "x2", "y2", "font-size", "stroke-width", "opacity",
    "fill-opacity", "stroke-opacity", "letter-spacing",
}


def _safe_print(text: str) -> None:
    try:
        print(text)
    except UnicodeEncodeError:
        safe = text.replace("✓", "[OK]").replace("✗", "[X]").replace("·", "*").replace("⚠", "[!]")
        enc = sys.stdout.encoding or "ascii"
        print(safe.encode(enc, errors="replace").decode(enc))


def _print_json(obj) -> None:
    _safe_print(json.dumps(obj, ensure_ascii=False, indent=2))


def _expand_targets(raw_targets: list[str]) -> list[Path]:
    out: list[Path] = []
    for item in raw_targets:
        p = Path(item)
        if not p.exists():
            raise FileNotFoundError(f"文件或目录不存在: {p}")
        if p.is_dir():
            found = sorted(
                f for f in p.iterdir()
                if f.is_file() and f.suffix.lower() in (".svg", ".pdf")
            )
            if not found:
                raise FileNotFoundError(f"目录中没有 .svg/.pdf 文件: {p}")
            out.extend(found)
        else:
            out.append(p)
    return out


def cmd_check(a) -> int:
    try:
        targets = _expand_targets(a.files)
    except FileNotFoundError as exc:
        print(f"✗ {exc}", file=sys.stderr)
        return 2

    if len(targets) == 1 and not Path(a.files[0]).is_dir():
        rep = probe.run(targets[0], a.width_mm, preflight=a.preflight)
        if a.json:
            _print_json(rep)
        else:
            _safe_print(probe.render(rep))
        return 7 if (a.strict and rep["counts"]["errors"]) else 0

    reports = [probe.run(p, a.width_mm, preflight=a.preflight) for p in targets]
    summary = {
        "total": len(reports),
        "errors": sum(r["counts"]["errors"] for r in reports),
        "warns": sum(r["counts"]["warns"] for r in reports),
        "violations": sum(r["counts"]["violations"] for r in reports),
        "failed_files": sum(1 for r in reports if r["counts"]["errors"] > 0),
    }
    if a.json:
        _print_json({"files": reports, "summary": summary})
    else:
        chunks = [probe.render(r) for r in reports]
        chunks.append(
            f"总计 {summary['total']} 张图 · {summary['errors']} 处错误 / "
            f"{summary['warns']} 处警告（{summary['failed_files']} 张含错误）"
        )
        _safe_print("\n\n".join(chunks))
    return 7 if (a.strict and summary["errors"] > 0) else 0


def cmd_fix(a) -> int:
    """自动应用 probe 给出的确定性微调建议（例如居中标签一键对齐）。"""
    fig = Path(a.file)
    if not fig.exists():
        raise FileNotFoundError(f"文件不存在: {fig}")
    before = probe.run(fig, a.width_mm)
    planned = []
    for v in before["violations"]:
        fx = v.get("fix")
        if not fx or fx.get("op") != "move" or not fx.get("ffid"):
            continue
        planned.append({
            "code": v["code"],
            "msg": v["msg"],
            "id": fx["ffid"],
            "dx": float(fx.get("dx") or 0),
            "dy": float(fx.get("dy") or 0),
        })

    if a.dry or not planned:
        if a.json:
            _print_json({
                "file": str(fig), "dry": bool(a.dry),
                "planned": planned, "applied": [],
                "before": before["counts"], "after": before["counts"],
            })
        elif not planned:
            _safe_print(f"{fig.name}: 没有可自动修复的项（当前 {before['counts']['errors']} 处错误 / {before['counts']['warns']} 处警告）")
        else:
            _safe_print(f"{fig.name}: 计划自动修复 {len(planned)} 项（--dry 未写盘）：")
            for p in planned:
                _safe_print(f"  [{p['code']}] {p['id']} dx={p['dx']:+.3f} dy={p['dy']:+.3f} — {p['msg']}")
        return 0

    applied = []
    for p in planned:
        op = edit.move(fig, p["id"], p["dx"], p["dy"], note=f"auto-fix:{p['code']}")
        applied.append({"code": p["code"], "op": op})
    after = probe.run(fig, a.width_mm)
    if a.json:
        _print_json({
            "file": str(fig), "dry": False, "applied": applied,
            "before": before["counts"], "after": after["counts"],
            "log": str(edit.log_path(fig)),
        })
    else:
        _safe_print(
            f"已自动修复 {len(applied)} 项 → {fig.name} "
            f"（违例 {before['counts']['violations']} → {after['counts']['violations']}）"
        )
        _safe_print(f"清单已追加: {edit.log_path(fig)}")
    return 0


def cmd_tune(a) -> int:
    import tune
    tune.serve(Path(a.file), port=a.port, open_browser=not a.no_browser,
               idle_minutes=a.idle_exit)
    return 0


def cmd_nudge(a) -> int:
    fig = Path(a.file)
    raw = edit.read_raw(fig)
    who = edit.describe(raw, a.id)     # 改前先记下这个编号指着谁
    op = edit.move(fig, a.id, a.dx, a.dy, note=a.note or "cli",
                   expect=a.expect)
    k = probe.run(fig)["unit_mm"]
    if a.json:
        _print_json({"target": who, "op": op, "unit_mm": k, "log": str(edit.log_path(fig))})
        return 0
    _safe_print(f"已移动 {who}  dx={op['dx']} dy={op['dy']} 单位"
                f"（≈ {op['dx'] * k:+.1f} / {op['dy'] * k:+.1f} mm）")
    _safe_print(f"清单已追加: {edit.log_path(fig)}")
    return 0


def _parse_attr_pairs(pairs: list[str]) -> dict:
    attrs = {}
    for item in pairs:
        if "=" not in item:
            raise ValueError(f"属性参数必须为 key=value 格式，收到: {item!r}")
        k, _, v = item.partition("=")
        k = k.strip()
        if not k:
            raise ValueError(f"属性名不能为空: {item!r}")
        if v == "" or v.lower() == "null":
            attrs[k] = None
        elif k in NUMERIC_ATTRS:
            try:
                attrs[k] = float(v)
            except ValueError:
                attrs[k] = v
        else:
            attrs[k] = v
    return attrs


def cmd_set(a) -> int:
    fig = Path(a.file)
    attrs = _parse_attr_pairs(a.attrs)
    raw = edit.read_raw(fig)
    who = edit.describe(raw, a.id)
    op = edit.set_values(fig, a.id, attrs, expect=a.expect)
    if a.json:
        _print_json({"target": who, "op": op, "log": str(edit.log_path(fig))})
        return 0
    kv = " ".join(f"{k}={v}" for k, v in attrs.items())
    _safe_print(f"已修改 {who}  {kv}")
    _safe_print(f"清单已追加: {edit.log_path(fig)}")
    return 0


def cmd_set_text(a) -> int:
    fig = Path(a.file)
    text = a.text if a.raw else a.text.replace("\\n", "\n")
    raw = edit.read_raw(fig)
    who = edit.describe(raw, a.id)
    op = edit.set_text(fig, a.id, text, expect=a.expect)
    if a.json:
        _print_json({"target": who, "op": op, "log": str(edit.log_path(fig))})
        return 0
    preview = text.replace("\n", " ↵ ")
    _safe_print(f"已改字 {who} → 「{preview}」")
    _safe_print(f"清单已追加: {edit.log_path(fig)}")
    return 0


def cmd_order(a) -> int:
    fig = Path(a.file)
    raw = edit.read_raw(fig)
    who = edit.describe(raw, a.id)
    op = edit.set_order(fig, a.id, a.mode, expect=a.expect)
    if a.json:
        _print_json({"target": who, "op": op, "log": str(edit.log_path(fig))})
        return 0
    _safe_print(f"已调图层 {who} ({a.mode}) → 新编号 {op.get('eid_after') or '?'}")
    _safe_print("提示：图层变动后全图编号可能前后移，后续改动请重新 ls 或带 --expect。")
    _safe_print(f"清单已追加: {edit.log_path(fig)}")
    return 0


def cmd_undo(a) -> int:
    fig = Path(a.file)
    undone = []
    for _ in range(max(1, a.count)):
        op = edit.undo_last(fig)
        if op is None:
            break
        undone.append(op)
    if a.json:
        _print_json({"file": str(fig), "undone": undone, "count": len(undone)})
        return 0
    if not undone:
        _safe_print("（没有可撤销的改动）")
        return 0
    for op in undone:
        _safe_print(f"已撤销 [{op.get('op', 'move')}] {op.get('id', '-')}")
    return 0


def _format_op_line(o: dict, k: float) -> str:
    kind = o.get("op") or "move"
    oid = str(o.get("id") or "-")
    at = o.get("at", "")
    if kind == "set":
        kv = " ".join(f"{ak}={av}" for ak, av in (o.get("to") or {}).items())
        return f"{oid:<14}{'set':<11}{kv:<28}  {at}"
    if kind == "set_text":
        preview = str(o.get("to") or "").replace("\n", " ↵ ")
        if len(preview) > 26:
            preview = preview[:25] + "…"
        return f"{oid:<14}{'set_text':<11}{preview:<28}  {at}"
    if kind == "move_multi":
        items = o.get("items") or o.get("moves") or []
        detail = f"{len(items)} 项（首项 {oid}）"
        return f"{oid:<14}{'multi':<11}{detail:<28}  {at}"
    if kind == "order":
        detail = f"{o.get('mode', '?')} {o.get('from')}→{o.get('to')} ({o.get('eid_after') or '?'})"
        return f"{oid:<14}{'order':<11}{detail:<28}  {at}"
    if kind == "add":
        detail = f"after {o.get('after_eid', '?')} → {o.get('new', '?')}"
        return f"{oid:<14}{'add':<11}{detail:<28}  {at}"
    if kind in ("group", "ungroup"):
        eids = o.get("eids") or []
        detail = f"{len(eids)} 项组合" if kind == "group" else "拆组"
        return f"{oid:<14}{kind:<11}{detail:<28}  {at}"
    dx, dy = float(o.get("dx") or 0), float(o.get("dy") or 0)
    return (f"{oid:<14}{dx:>9.2f}{dy:>9.2f}"
            f"{dx * k:>9.1f}/{dy * k:<8.1f}  {at}")


def cmd_ops(a) -> int:
    fig = Path(a.file)
    ops = edit.read_ops(fig)
    if a.json:
        _print_json({"file": str(fig), "count": len(ops), "ops": ops})
        return 0
    if not ops:
        _safe_print("（还没有改动）")
        return 0
    k = probe.run(fig)["unit_mm"]
    for o in ops:
        _safe_print(_format_op_line(o, k))
    return 0


def cmd_clean(a) -> int:
    fig = Path(a.file)
    st = edit.clean_ops(fig)
    if a.json:
        _print_json({"file": str(fig), **st})
        return 0
    _safe_print(f"清单已清理：{st['before']} 条 → {st['after']} 条"
                f"（合并 {st['merged']}，剔除零位移 {st['removed']}）")
    _safe_print(f"图文件未动：{fig}")
    return 0


def _label_from_old_region(old_region: str | None) -> str | None:
    if not old_region:
        return None
    txt = re.sub(r"\s+", " ", re.sub(r"<[^>]*>", "", old_region)).strip()
    return txt[:16] or None


def cmd_replay(a) -> int:
    """把旧清单里的人工调整套到重新生成的图上。

    编号是位置序号，重新生成后必然漂移——靠 label（文字前 16 字）做内容锚点
    映射到新图；映射不上的 op 跳过并列出（不猜）。结构 op（add/group/ungroup/order）
    不重放。默认 --dry 只打印计划；确认后去掉 --dry 落盘并按新图原值记录清单（保证可撤销）。
    """
    new_fig, old_log = Path(a.file), Path(a.log)
    if not new_fig.exists():
        raise FileNotFoundError(f"目标图不存在: {new_fig}")
    log_file = old_log if str(old_log).endswith(".jsonl") else edit.log_path(old_log)
    if not log_file.exists():
        raise FileNotFoundError(f"旧清单不存在: {log_file}")

    ops = edit.read_ops(log_file)
    raw = edit.read_raw(new_fig)
    texts = [(el["eid"], el["hint"])
             for el in edit.inventory(raw)
             if el["tag"] == "text"]

    def resolve(eid: str, label: str | None) -> str | None:
        if label:
            hits = [e for e, txt in texts if txt.startswith(label)]
            if len(hits) == 1:
                return hits[0]
        return eid if edit._tree_node(raw, eid) else None

    planned, skipped = [], []
    for op in ops:
        kind = op.get("op") or "move"
        if kind in ("add", "group", "ungroup", "order"):
            skipped.append({"op": kind, "id": op.get("id"), "reason": "结构 op 不重放"})
            continue
        if kind == "move_multi":
            raw_items = op.get("items") or op.get("moves") or []
            items2 = []
            for idx_it, it in enumerate(raw_items):
                it_label = it.get("label") or (op.get("label") if idx_it == 0 else None)
                nid = resolve(it["id"], it_label)
                if nid:
                    it2 = {"id": nid}
                    if "dx" in it or "dy" in it:
                        it2["dx"] = float(it.get("dx") or 0)
                        it2["dy"] = float(it.get("dy") or 0)
                    if it.get("set"):
                        it2["set"] = dict(it["set"])
                    items2.append(it2)
                else:
                    skipped.append({"op": kind, "id": it["id"], "reason": f"{it['id']} 映射不上"})
            if items2:
                planned.append({"op": "move_multi", "id": items2[0]["id"], "items": items2,
                                "note": op.get("note") or "replay"})
            continue

        if kind == "set_text":
            label = op.get("label") or _label_from_old_region(op.get("from"))
        else:
            label = op.get("label")
        nid = resolve(op["id"], label)
        if not nid:
            skipped.append({"op": kind, "id": op.get("id"), "reason": f"{op.get('id')} 映射不上"})
            continue
        planned.append({**op, "op": kind, "id": nid})

    if a.dry or not planned:
        if a.json:
            _print_json({
                "file": str(new_fig), "log": str(log_file), "dry": bool(a.dry),
                "total": len(ops), "planned": len(planned), "skipped": skipped,
                "actions": [{"op": p["op"], "id": p["id"]} for p in planned],
            })
            return 0
        _safe_print(f"旧清单 {len(ops)} 条 → 可重放 {len(planned)}，跳过 {len(skipped)}")
        for s in skipped:
            _safe_print(f"  跳过: [{s['op']}] {s['id']} — {s['reason']}")
        if a.dry:
            for op in planned:
                _safe_print(f"  计划: {op['op']} {op['id']} {op.get('label') or (op.get('to') or '')}")
        else:
            _safe_print("没有可应用的改动，未写盘")
        return 0

    applied_ops = []
    for op in planned:
        kind = op["op"]
        try:
            if kind == "set":
                res = edit.set_values(new_fig, op["id"], op.get("to") or {})
            elif kind == "set_text":
                res = edit.set_text(new_fig, op["id"], str(op.get("to") or ""))
            elif kind == "move_multi":
                res = edit.move_multi(new_fig, op["items"], note=op.get("note") or "replay")
            else:
                res = edit.move(new_fig, op["id"],
                                float(op.get("dx") or 0), float(op.get("dy") or 0),
                                note=op.get("note") or "replay")
            applied_ops.append(res)
        except RuntimeError as exc:
            # 例如目标图已经与该改动一致（净变化为 0），记入 skipped 而不是中断整批重放
            skipped.append({"op": kind, "id": op.get("id"), "reason": str(exc)})

    if a.json:
        _print_json({
            "file": str(new_fig), "log": str(log_file), "dry": False,
            "total": len(ops), "applied": len(applied_ops), "skipped": skipped,
            "out_log": str(edit.log_path(new_fig)),
        })
        return 0
    _safe_print(f"旧清单 {len(ops)} 条 → 已套用 {len(applied_ops)}，跳过 {len(skipped)}")
    for s in skipped:
        _safe_print(f"  跳过: [{s['op']}] {s['id']} — {s['reason']}")
    _safe_print(f"已写入 {new_fig}，新清单同步落盘：{edit.log_path(new_fig)}")
    return 0


def cmd_layers(a) -> int:
    """图层结构报告：给「生成端」自查用——组太多/太深/没名字，图层树就没法读。"""
    fig = Path(a.file)
    raw = edit.read_raw(fig)
    tree = edit.tree_view(raw)

    stats = {"top": len(tree), "nodes": 0, "depth": 0, "gid": 0}

    def walk(nodes, d):
        if nodes:
            stats["depth"] = max(stats["depth"], d)
        for n in nodes:
            stats["nodes"] += 1
            if n.get("gid"):
                stats["gid"] += 1
            walk(n.get("kids") or [], d + 1)

    walk(tree, 1)
    texts = raw.count("<text")
    paths = raw.count("<path")
    top_named = sum(1 for n in tree if n.get("gid"))

    warnings = []
    if texts == 0 and paths > 20:
        warnings.append("文字已转路径（0 个 <text>）——check 对文字全盲、也无法就地编辑；matplotlib 生成请设 svg.fonttype='none'（PDF 用 pdf.fonttype=42）")
    if stats["gid"] == 0 and stats["nodes"] > 40:
        warnings.append("全部节点无语义 id——图层树只能显示 text:N。生成端建议给关键 artist 设 set_gid('box-xxx' / 'label-xxx' / 'arrow-xxx')")
    if stats["top"] > 25:
        warnings.append(f"顶层对象 {stats['top']} 个偏多——按逻辑单元归组（一盒/一组）后再交付")

    if a.json:
        _print_json({
            "file": str(fig),
            "top": stats["top"],
            "nodes": stats["nodes"],
            "depth": stats["depth"],
            "named": stats["gid"],
            "top_named": top_named,
            "texts": texts,
            "paths": paths,
            "warnings": warnings,
        })
        return 0

    _safe_print(f"{fig.name}  图层结构报告")
    _safe_print(f"  顶层对象 {stats['top']} · 节点总数 {stats['nodes']} · 最大嵌套 {stats['depth']} 层")
    _safe_print(f"  语义命名(id) {stats['gid']}/{stats['nodes']} · <text> {texts} · <path> {paths}")
    _safe_print(f"  顶层有名字 {top_named}/{stats['top']}")
    for w in warnings:
        _safe_print(f"  ⚠ {w}")
    return 0


def cmd_ls(a) -> int:
    fig = Path(a.file)
    # 必须按字节读：read_text 在 Windows 会把 \r\n 折成 \n，
    # 而 inventory 是靠字节偏移切内容的，一折就切错位置。
    items = edit.inventory(edit.read_raw(fig))
    if a.json:
        _print_json({"file": str(fig), "count": len(items), "elements": items})
        return 0
    for el in items:
        gid = f" #{el['gid']}" if el.get("gid") else ""
        lock = " [locked]" if el.get("locked") else ""
        _safe_print(f"{el['eid']:<14}{el['tag']:<9}{el['hint']}{gid}{lock}")
    _safe_print("\n编号是位置序号（第 N 个 <text>）。图层置顶/上移会让全图编号前后移，"
                "\n动过图层就要重新 ls；改动时带 --expect 几个字最稳。")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="layoutfix", description="示意图几何体检与微调")
    ap.add_argument("-v", "--version", action="version", version=f"layoutfix {VERSION}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("check", help="几何体检（支持单图、多图或目录）")
    p.add_argument("files", nargs="+", help="一个或多个 SVG/PDF 文件或目录")
    p.add_argument("--json", action="store_true")
    p.add_argument("--strict", action="store_true")
    p.add_argument("--preflight", action="store_true", help="印刷合规预检（字号门禁等）")
    p.add_argument("--width-mm", type=float, default=None)
    p.set_defaults(fn=cmd_check)

    p = sub.add_parser("fix", help="一键应用确定性自动修复建议（如居中标签对齐）")
    p.add_argument("file")
    p.add_argument("--dry", action="store_true", help="仅预览修复计划，不写盘")
    p.add_argument("--json", action="store_true")
    p.add_argument("--width-mm", type=float, default=None)
    p.set_defaults(fn=cmd_fix)

    p = sub.add_parser("tune", help="浏览器拖动界面")
    p.add_argument("file")
    p.add_argument("--port", type=int, default=8770)
    p.add_argument("--no-browser", action="store_true")
    p.add_argument("--idle-exit", type=float, default=0.0, dest="idle_exit",
                   help="空闲 N 分钟自动关闭服务（0=不自动）；页面开着即不算空闲")
    p.set_defaults(fn=cmd_tune)

    p = sub.add_parser("nudge", help="命令行位移一个元素")
    p.add_argument("file")
    p.add_argument("--id", required=True, help="元素句柄，如 text:3（用 ls 查）")
    p.add_argument("--dx", type=float, default=0.0)
    p.add_argument("--dy", type=float, default=0.0)
    p.add_argument("--expect", default=None,
                   help="目标内容里的几个字，对不上就拒绝改（防编号漂移改错元素）")
    p.add_argument("--note", default="")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_nudge)

    p = sub.add_parser("set", help="命令行修改元素属性（样式写内联 style，几何写呈现属性）")
    p.add_argument("file")
    p.add_argument("--id", required=True, help="元素句柄，如 rect:1 / text:3")
    p.add_argument("attrs", nargs="+", help="一个或多个 key=value（空值或 null 表示删除）")
    p.add_argument("--expect", default=None, help="文本目标内容守卫")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_set)

    p = sub.add_parser("set-text", help="命令行修改文字内容（支持 \\n 换行转 tspan）")
    p.add_argument("file")
    p.add_argument("--id", required=True, help="文本元素句柄，如 text:4")
    p.add_argument("--text", required=True, help="新文字内容（\\n 自动折为多行 tspan）")
    p.add_argument("--raw", action="store_true", help="保留字面 \\n，不转义为换行")
    p.add_argument("--expect", default=None, help="原文字内容守卫")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_set_text)

    p = sub.add_parser("order", help="命令行调整元素图层顺序")
    p.add_argument("file")
    p.add_argument("--id", required=True, help="元素句柄，如 text:4")
    p.add_argument("mode", choices=("front", "back", "forward", "backward"),
                   help="置顶 / 置底 / 上移一层 / 下移一层")
    p.add_argument("--expect", default=None, help="文本目标内容守卫")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_order)

    p = sub.add_parser("undo", help="撤销最近 N 次改动（字节级还原）")
    p.add_argument("file")
    p.add_argument("-n", "--count", type=int, default=1, help="撤销步数（默认 1）")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_undo)

    p = sub.add_parser("ops", help="查看改动清单")
    p.add_argument("file")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_ops)

    p = sub.add_parser("clean", help="清理改动清单（剔零位移、合并碎片）")
    p.add_argument("file")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_clean)

    p = sub.add_parser("ls", help="列出可拖元素")
    p.add_argument("file")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_ls)

    p = sub.add_parser("layers", help="图层结构报告（生成端自查）")
    p.add_argument("file")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_layers)

    p = sub.add_parser("replay", help="把旧清单的人工调整套到重新生成的图上")
    p.add_argument("file", help="重新生成的新图")
    p.add_argument("log", help="旧图的 .nudge.jsonl 清单（或旧图路径）")
    p.add_argument("--dry", action="store_true", help="只打印映射计划，不写盘")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_replay)

    a = ap.parse_args(argv)
    try:
        return a.fn(a)
    except (ValueError, KeyError, RuntimeError, OSError) as exc:
        # agent 读的是这一行，不是 traceback：说清哪一步不行、怎么补救。
        msg = f"✗ {exc}"
        try:
            print(msg, file=sys.stderr)
        except UnicodeEncodeError:
            print(f"[X] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

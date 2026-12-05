"""Unified record entry — dispatch by type to create Notion blocks."""
import os
import sys
import json
import time
import argparse

sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.path.dirname(__file__))

# Core (generic, portable)
from core.blocks import (
    build_paragraph, build_callout, build_divider,
    build_heading, build_quote_block, build_bullet, build_numbered, build_toggle,
    TYPE_CONFIG,
)
from core.dispatch import (
    check_need_day_separator, build_blocks_for_type, parse_format_line,
    set_api_funcs,
)
from core import backup as _backup

# Client (connects to user-specific Notion config)
from notion_client import (
    api_request, append_blocks, append_to_block,
    get_children as _get_children_fn,
    get_last_callout_block, delete_last_block,
    upload_file as _upload_file_fn,
    set_active_page,
)

# Wire up API funcs for dispatch module
set_api_funcs(_upload_file_fn, _get_children_fn)


PENDING_CONTENT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".pending_content.txt")
PENDING_IMAGE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".pending_image.jpg")
PENDING_TTL_SECONDS = 3600  # leftover staging content older than this is archived


# ---- Local backup helpers (Notion is a copy, never the only copy) ----

def _page_label(page_name):
    return page_name or "默认页"


def _clear_pending_file():
    """Remove the staging file — only call once the outcome is known."""
    try:
        if os.path.exists(PENDING_CONTENT_FILE):
            os.remove(PENDING_CONTENT_FILE)
    except Exception:
        pass


def _read_pending(stale_kind="idea"):
    """Read the staging file, archiving leftovers that are too old to be current.

    A run killed mid-request leaves the file behind (that is the point: the
    content survives). But a stale file must never be silently attached to a
    later message, so anything older than PENDING_TTL is moved to failed/.
    """
    if not os.path.exists(PENDING_CONTENT_FILE):
        return None
    try:
        age = time.time() - os.path.getmtime(PENDING_CONTENT_FILE)
        if age > PENDING_TTL_SECONDS:
            with open(PENDING_CONTENT_FILE, "r", encoding="utf-8") as f:
                stale = f.read().strip()
            if stale:
                _backup.failed(stale, stale_kind, label="残留待同步",
                               error=f"超过 {PENDING_TTL_SECONDS // 60} 分钟未同步")
            _clear_pending_file()
            return None
        with open(PENDING_CONTENT_FILE, "r", encoding="utf-8") as f:
            return f.read().strip()
    except Exception:
        return None


def _commit(blocks, content, kind, label, page_name, ok_msg="OK|已记录到 Notion ✅"):
    """Append to Notion, then mirror the exact content into the local backup.

    On failure the raw content goes to <backup>/failed/ so nothing is lost.
    Returns True when the Notion append succeeded.
    """
    page = _page_label(page_name)
    if append_blocks(blocks, silent=True):
        _backup.text(content, kind, label=label, page=page)
        print(ok_msg)
        return True
    raw = _backup.failed(content, kind, label=label, page=page)
    print(f"ERROR| 同步到 Notion 失败，内容已备份到本地：{raw}")
    return False


# ---- Command handlers ----

def cmd_record(args):
    set_active_page(args.page)
    cfg = TYPE_CONFIG.get(args.type, TYPE_CONFIG["idea"])
    if args.file_path:
        with open(args.file_path, "r", encoding="utf-8") as f:
            full_content = f.read().strip()
    elif args.stdin_content:
        full_content = sys.stdin.read().strip()
    elif args.content:
        full_content = " ".join(args.content)
    elif os.path.exists(PENDING_CONTENT_FILE):
        # Keep the staging file until the append outcome is known — a killed or
        # failed run must never silently lose the content.
        full_content = _read_pending(args.type) or ""
    else:
        full_content = ""
    if not full_content.strip():
        _clear_pending_file()
        print("OK|没有内容可记录")
        return
    blocks = []

    if check_need_day_separator():
        blocks.append(build_divider())

    callout_types = {"idea", "diary", "note", "question", "quote"}

    if args.type in callout_types:
        blocks.extend(build_blocks_for_type(args.type, full_content))
    else:
        lines = full_content.split("\n")
        content_lines = []
        for line in lines:
            fmt_block = parse_format_line(line)
            if fmt_block is not None:
                if content_lines:
                    content_text = "\n".join(content_lines)
                    blocks.extend(build_blocks_for_type(args.type, content_text))
                    content_lines = []
                blocks.append(fmt_block)
            else:
                content_lines.append(line)

        if content_lines:
            blocks.extend(build_blocks_for_type(args.type, "\n".join(content_lines)))

    if not blocks:
        _clear_pending_file()
        print("OK|没有内容可记录")
        return

    type_label = cfg["label"]
    if args.type in ("todo", "done"):
        count = len([b for b in blocks if b.get("type") == "to_do"])
        ok_msg = f"OK|已记录到 Notion，共 {count} 条{type_label}"
    else:
        ok_msg = f"OK|已记录到 Notion，共 {len(blocks)} 条 ✅"

    _commit(blocks, full_content, args.type, type_label, args.page, ok_msg=ok_msg)
    _clear_pending_file()


def cmd_heading(args):
    set_active_page(args.page)
    text = " ".join(args.content)
    _commit([build_heading(args.level, text)], text,
            "heading", f"H{args.level} 标题", args.page)


def cmd_divider(args):
    set_active_page(args.page)
    append_blocks([build_divider()], silent=True)
    print("OK|已记录到 Notion ✅")


def cmd_list(args):
    set_active_page(args.page)
    builder = build_bullet if args.kind == "bullet" else build_numbered
    blocks = [builder(text) for text in args.content]
    label = "列表" if args.kind == "bullet" else "编号列表"
    _commit(blocks, "\n".join(f"- {t}" for t in args.content),
            "list", label, args.page)


def cmd_toggle(args):
    set_active_page(args.page)
    if args.content:
        data = json.loads(" ".join(args.content))
    else:
        try:
            data = json.loads(sys.stdin.read())
        except Exception:
            print("ERROR| 无效的 toggle 数据")
            return
    blocks = [build_toggle(data["title"], data.get("children"))]
    _commit(blocks, data["title"], "toggle", "折叠块", args.page)


def cmd_image(args):
    """Upload an image and append to Notion page, then mirror it to the local backup."""
    set_active_page(args.page)
    path = " ".join(args.path).strip()
    blocks = []

    if check_need_day_separator():
        blocks.append(build_divider())

    # Resolve caption: --caption argument takes priority, fall back to
    # .pending_content.txt for long captions (avoids shell escaping issues).
    caption = args.caption
    if caption is None:
        caption = _read_pending("image")

    # Build image block using build_blocks_for_type which handles upload
    image_blocks = build_blocks_for_type("image", path, image_caption=caption)

    if not image_blocks:
        # Upload/path failed — keep the file itself, not just a note about it.
        saved = _backup.image(path, page=_page_label(args.page), caption=caption,
                              status="⚠️ 未同步")
        _clear_pending_file()
        print(f"ERROR| 图片未能同步，文件已本地留存：{saved}")
        return

    blocks.extend(image_blocks)

    if not append_blocks(blocks, silent=True):
        saved = _backup.image(path, page=_page_label(args.page), caption=caption,
                              status="⚠️ 未同步")
        _clear_pending_file()
        print(f"ERROR| 图片同步失败，文件已本地留存：{saved}")
        return

    _clear_pending_file()
    saved = _backup.image(path, page=_page_label(args.page), caption=caption)
    msg = "OK|已记录图片到 Notion ✅"
    if saved and saved.startswith("images/"):
        msg += f"（已备份 {saved}）"
    print(msg)


def cmd_caption(args):
    """Append caption content as gray paragraphs inside the last callout block."""
    set_active_page(args.page)
    if args.file_path:
        with open(args.file_path, "r", encoding="utf-8") as f:
            content = f.read().strip()
    elif args.stdin_content:
        content = sys.stdin.read().strip()
    elif args.content:
        content = " ".join(args.content).strip()
    elif os.path.exists(PENDING_CONTENT_FILE):
        content = _read_pending("caption") or ""
    else:
        content = ""

    if not content:
        _clear_pending_file()
        print("OK|没有内容可追加")
        return

    last_callout = get_last_callout_block()
    if not last_callout:
        _clear_pending_file()
        print("ERROR| Notion 页面上没有记录，无法追加")
        return

    block_id = last_callout["id"]
    paragraphs = [p.strip() for p in content.split("\n") if p.strip()]
    children = [build_paragraph(p, color="gray") for p in paragraphs]

    if append_to_block(block_id, children, silent=True):
        _backup.text(content, "caption", label="补充", page=_page_label(args.page))
        _clear_pending_file()
        print("OK|已追加到上一条记录 ✅")
    else:
        raw = _backup.failed(content, "caption", label="补充", page=_page_label(args.page))
        _clear_pending_file()
        print(f"ERROR| 追加失败，内容已备份到本地：{raw}")


def cmd_undo(args):
    set_active_page(args.page)
    delete_last_block()


# ---- Main ----

def main():
    parser = argparse.ArgumentParser(description="Unified Notion record entry")
    sub = parser.add_subparsers(dest="command")

    # record command
    p = sub.add_parser("record")
    p.add_argument("--type", required=True)
    p.add_argument("--page", default=None, help="Target page name from pages.json (e.g., 'lifeos')")
    p.add_argument("--stdin-content", action="store_true", dest="stdin_content",
                   help="Read content from stdin instead of args (avoids shell variable expansion)")
    p.add_argument("--file", dest="file_path", default=None,
                   help="Read content from file (avoids shell encoding issues)")
    p.add_argument("content", nargs="*")
    p.set_defaults(func=cmd_record)

    # heading command
    p = sub.add_parser("heading")
    p.add_argument("--page", default=None, help="Target page name from pages.json")
    p.add_argument("--level", type=int, default=2)
    p.add_argument("content", nargs="+")
    p.set_defaults(func=cmd_heading)

    # divider command
    p = sub.add_parser("divider")
    p.add_argument("--page", default=None, help="Target page name from pages.json")
    p.set_defaults(func=cmd_divider)

    # list command
    p = sub.add_parser("list")
    p.add_argument("--page", default=None, help="Target page name from pages.json")
    p.add_argument("--kind", choices=["bullet", "number"], default="bullet")
    p.add_argument("content", nargs="+")
    p.set_defaults(func=cmd_list)

    # toggle command
    p = sub.add_parser("toggle")
    p.add_argument("--page", default=None, help="Target page name from pages.json")
    p.add_argument("content", nargs="*")
    p.set_defaults(func=cmd_toggle)

    # image command
    p = sub.add_parser("image")
    p.add_argument("--page", default=None, help="Target page name from pages.json")
    p.add_argument("--caption", default=None, help="Optional caption for the image")
    p.add_argument("path", nargs="+", help="Local file path or URL of the image")
    p.set_defaults(func=cmd_image)

    # caption command — append to last callout
    p = sub.add_parser("caption")
    p.add_argument("--page", default=None, help="Target page name from pages.json")
    p.add_argument("--stdin-content", action="store_true", dest="stdin_content",
                   help="Read content from stdin")
    p.add_argument("--file", dest="file_path", default=None,
                   help="Read content from file")
    p.add_argument("content", nargs="*", help="Content to append")
    p.set_defaults(func=cmd_caption)

    # undo command
    p = sub.add_parser("undo")
    p.add_argument("--page", default=None, help="Target page name from pages.json")
    p.set_defaults(func=cmd_undo)

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        return

    try:
        args.func(args)
    except Exception as e:
        print(f"ERROR| 操作失败: {e}")


if __name__ == "__main__":
    main()

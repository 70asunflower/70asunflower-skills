# -*- coding: utf-8 -*-
"""Push one chapter (container + leaf docs + link list) to SiYuan, resumable.

Usage:
    python push.py [--work DIR] [--dry-run] <ch>

Files read from <work>:
    book.json       {notebook_id, parent_title, [parent_intro], ...}
    plan.json       [{ch, container, docs: [{key, name, ...}]}, ...] (ch int; appendix = 0)
    state.json      {parent_id, chapters: {"<ch>": id}, docs: {key: id}}  (created/updated)
    summaries.json  {key: "one-line summary"} (optional)
    containers/c{ch:02d}.md   container intro markdown (optional)
    docs/<key>.md             leaf markdown

Idempotent: existing parent/container/doc ids in state are skipped; only a missing
link list is appended to the container. state.json is written atomically after each create.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from siyuan_conn import load_kernel, upload_asset  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def load_json(path, default):
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return default


def save_json(path, data):
    tmp = path + ".tmp"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def path_seg(text):
    """createDocWithMd splits path on '/', so replace it with fullwidth '／' in each segment."""
    return str(text).replace("/", "／").strip()


IMAGE_RE = re.compile(r'!\[([^\]]*)\]\(([^)\s]+)(?:\s+"[^"]*")?\)')


def upload_local_images(md, work, kernel):
    """Upload images referenced as local files (e.g. figures/x.png) to SiYuan assets and rewrite links."""
    def repl(m):
        alt, target = m.group(1), m.group(2)
        if target.startswith(("assets/", "http://", "https://", "data:")):
            return m.group(0)
        path = os.path.normpath(os.path.join(work, target))
        if not os.path.isfile(path):
            raise SystemExit("图片不存在：%s（md 链接 %s）" % (path, target))
        asset = kernel.upload(path)
        print("  uploaded %s -> %s" % (target, asset))
        return "![%s](%s)" % (alt, asset)
    return IMAGE_RE.sub(repl, md)


class Kernel:
    def __init__(self, base, token, call):
        self.base, self.token, self.call = base, token, call

    def upload(self, path):
        return upload_asset(self.base, self.token, path)

    def create_doc(self, notebook, path, md):
        return self.call(self.base, self.token, "/api/filetree/createDocWithMd",
                         {"notebook": notebook, "path": path, "markdown": md})

    def children(self, doc_id):
        return self.call(self.base, self.token, "/api/block/getChildBlocks", {"id": doc_id}) or []

    def append(self, doc_id, md):
        return self.call(self.base, self.token, "/api/block/appendBlock",
                         {"parentID": doc_id, "dataType": "markdown", "data": md})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ch", help="chapter number from plan.json (appendix uses 0)")
    ap.add_argument("--work", default="work")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    work = os.path.abspath(args.work)
    book = load_json(os.path.join(work, "book.json"), None)
    if not book or not book.get("notebook_id") or not book.get("parent_title"):
        raise SystemExit("book.json 需包含 notebook_id 与 parent_title")
    plan = load_json(os.path.join(work, "plan.json"), [])
    entries = [e for e in plan if str(e.get("ch")) == str(args.ch)]
    if not entries:
        raise SystemExit("plan.json 中找不到 ch=%s" % args.ch)
    entry = entries[0]
    state_path = os.path.join(work, "state.json")
    state = load_json(state_path, {"parent_id": None, "chapters": {}, "docs": {}})
    state.setdefault("parent_id", None)
    state.setdefault("chapters", {})
    state.setdefault("docs", {})
    summaries = load_json(os.path.join(work, "summaries.json"), {})
    notebook = book["notebook_id"]
    parent_title = path_seg(book["parent_title"])
    container_name = path_seg(entry["container"])
    ch_key = str(entry.get("ch"))
    kernel = None if args.dry_run else Kernel(*load_kernel())

    # 1. parent doc
    if not state["parent_id"]:
        if args.dry_run:
            print("[dry-run] would create parent /%s" % parent_title)
        else:
            pid = kernel.create_doc(notebook, "/" + parent_title, book.get("parent_intro", ""))
            state["parent_id"] = pid
            save_json(state_path, state)
            print("created parent", pid, parent_title)
    if args.dry_run and not state["parent_id"]:
        print("[dry-run] (assume parent exists)")

    # 2. container doc
    cid = state["chapters"].get(ch_key)
    intro_path = os.path.join(work, "containers", "c%02d.md" % int(entry["ch"]))
    intro = open(intro_path, encoding="utf-8").read().strip() if os.path.isfile(intro_path) else "本章精读篇目如下。"
    if not cid:
        if args.dry_run:
            print("[dry-run] would create container /%s/%s (%d chars intro)" % (parent_title, container_name, len(intro)))
        else:
            cid = kernel.create_doc(notebook, "/%s/%s" % (parent_title, container_name), intro)
            state["chapters"][ch_key] = cid
            save_json(state_path, state)
            print("created container", cid, container_name)
    else:
        print("container exists", cid, container_name)

    # 3. leaf docs
    for d in entry["docs"]:
        key = d["key"]
        if key in state["docs"]:
            print("  skip (exists)", key, state["docs"][key])
            continue
        md_path = os.path.join(work, "docs", key + ".md")
        if not os.path.isfile(md_path):
            print("  MISSING file", key, md_path)
            continue
        if args.dry_run:
            print("  [dry-run] would create leaf %s: %s" % (key, d["name"]))
            state["docs"].setdefault(key, "(new:" + key + ")")
            continue
        md = open(md_path, encoding="utf-8").read().strip()
        md = upload_local_images(md, work, kernel)
        did = kernel.create_doc(notebook, "/%s/%s/%s" % (parent_title, container_name, path_seg(d["name"])), md)
        state["docs"][key] = did
        save_json(state_path, state)
        print("  created", key, did)

    # 4. link list on container (append missing links only)
    lines = []
    for d in entry["docs"]:
        did = state["docs"].get(d["key"])
        if not did:
            continue
        s = summaries.get(d["key"], "")
        line = '- ((%s "%s"))：%s' % (did, d["name"], s) if s else '- ((%s "%s"))' % (did, d["name"])
        lines.append((did, line))
    if not lines:
        print("  no linked leaves yet")
        return
    if args.dry_run:
        print("  [dry-run] would check/append %d link line(s) to container" % len(lines))
        return
    kids = kernel.children(cid)
    existing = "\n".join((b.get("markdown") or "") for b in kids)
    missing = [line for did, line in lines if did not in existing]
    if missing:
        res = kernel.append(cid, "\n".join(missing))
        print("  appended link lines:", len(missing), str(res)[:160])
    else:
        print("  link list already present")
    print("done. container children:")
    for b in kernel.children(cid):
        print("   ", b.get("type"), (b.get("markdown") or "")[:90].replace("\n", " "))


if __name__ == "__main__":
    main()
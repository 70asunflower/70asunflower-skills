#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sync_mirror_and_pack.py
Mirror a manuscript tree and build a clean submission zip.

Default file set (auto-collected):
  - *.tex / *.bib / *.cls / *.bst anywhere in the tree
  - figure assets (pdf/png/eps/jpg/jpeg/svg) under figures/
Compiler junk (*.aux, *.log, *.out, *.bbl, *.blg, *.synctex.gz, ...) is never included.
Use --files to override the auto selection.
"""

import argparse
import os
import shutil
import sys
import zipfile

JUNK_SUFFIXES = (
    ".aux", ".log", ".out", ".toc", ".fls", ".fdb_latexmk", ".blg", ".bbl",
    ".nav", ".snm", ".vrb", ".synctex.gz",
)
SOURCE_EXTS = {".tex", ".bib", ".cls", ".bst"}
FIGURE_EXTS = {".pdf", ".png", ".eps", ".jpg", ".jpeg", ".svg"}


def is_junk(name):
    return name.startswith(".") or name.lower().endswith(JUNK_SUFFIXES)


def collect(src):
    files = []
    for root, dirs, names in os.walk(src):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        for name in sorted(names):
            if is_junk(name):
                continue
            path = os.path.join(root, name)
            rel = os.path.relpath(path, src).replace("\\", "/")
            ext = os.path.splitext(name)[1].lower()
            if ext in SOURCE_EXTS:
                files.append(rel)
            elif ext in FIGURE_EXTS and rel.startswith("figures/"):
                files.append(rel)
    return files


def expand_explicit(src, items):
    files = []
    for item in items:
        path = os.path.join(src, item)
        if os.path.isdir(path):
            for root, _, names in os.walk(path):
                for name in names:
                    if not is_junk(name):
                        rel = os.path.relpath(os.path.join(root, name), src)
                        files.append(rel.replace("\\", "/"))
        elif os.path.isfile(path):
            files.append(os.path.relpath(path, src).replace("\\", "/"))
        else:
            print(f"[!] Skipped (not found): {item}")
    return sorted(set(files))


def mirror_files(src, mirror, files):
    for rel in files:
        dst = os.path.join(mirror, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(os.path.join(src, rel), dst)
    print(f"[OK] Mirrored {len(files)} files -> {mirror}")


def pack_zip(src, out_path, files):
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in files:
            zf.write(os.path.join(src, rel), arcname=rel)
    print(f"[OK] Packaged {len(files)} files -> {out_path} ({os.path.getsize(out_path)} bytes)")


def main():
    parser = argparse.ArgumentParser(
        description="Mirror manuscript files and build a clean submission zip."
    )
    parser.add_argument("--src", default=".", help="Manuscript working directory (default: .)")
    parser.add_argument("--mirror", default=None, help="Optional second directory to mirror the same files into")
    parser.add_argument("--out", default="submission.zip", help="Output zip path (default: submission.zip under --src)")
    parser.add_argument("--files", nargs="*", default=None,
                        help="Explicit files/directories to include; overrides auto-collection")
    args = parser.parse_args()

    src = os.path.abspath(args.src)
    if not os.path.isdir(src):
        print(f"[ERROR] Source directory not found: {src}")
        return 2

    files = expand_explicit(src, args.files) if args.files else collect(src)
    if not files:
        print("[ERROR] No files to package. Check --src or pass --files.")
        return 2

    if args.mirror:
        mirror_files(src, os.path.abspath(args.mirror), files)

    out_path = args.out if os.path.isabs(args.out) else os.path.join(src, args.out)
    pack_zip(src, out_path, files)
    return 0


if __name__ == "__main__":
    sys.exit(main())
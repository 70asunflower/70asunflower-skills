"""Local backup for everything pushed to Notion — Notion is a copy, never the only copy.

Layout (root from NOTION_BACKUP_DIR, default `P:/my_project/notion-backup`
— deliberately a non-C: drive so a Windows reset cannot wipe it):

    <root>/内容备份.md    append-only log: one section per sync (time, type, page, text)
    <root>/images/        every uploaded image, renamed to its upload timestamp
    <root>/failed/        raw content that never reached Notion (kept for retry)

Rules:
- Text/backup entries are only written AFTER Notion confirms the append, so the
  document holds exactly what really exists online; failures go to `failed/`
  and are still logged in the same markdown file with a ⚠️ marker.
- Nothing is ever pruned automatically — this is the safety net.
"""
import os
import shutil
from datetime import datetime

DEFAULT_ROOT = "P:/my_project/notion-backup"
ENV_NAME = "NOTION_BACKUP_DIR"
_ENV_FILE_CANDIDATES = [
    "P:/my_project/.notion_env",
]

MD_NAME = "内容备份.md"

_MD_HEADER = """# Notion 同步内容备份

每次成功同步到 Notion 的内容都会在此追加一条记录（只增不减）。
图片另存于同目录 `images/` 下，文件名即上传时间。
同步失败的内容带 ⚠️ 标记，原文同时存入 `failed/`。

---
"""


# ---------- config ----------

def _env_value(name):
    """Env var → P:/my_project/.notion_env. Empty string if unset."""
    val = os.environ.get(name, "").strip()
    if val:
        return val
    for path in _ENV_FILE_CANDIDATES:
        if not os.path.exists(path):
            continue
        try:
            with open(path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    if k.strip() == name:
                        return v.strip().strip('"').strip("'")
        except Exception:
            pass
    return ""


def root_dir():
    return _env_value(ENV_NAME) or DEFAULT_ROOT


def md_path():
    return os.path.join(root_dir(), MD_NAME)


def images_dir():
    return os.path.join(root_dir(), "images")


def failed_dir():
    return os.path.join(root_dir(), "failed")


# ---------- helpers ----------

def _stamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _file_stamp():
    return datetime.now().strftime("%Y-%m-%d_%H-%M-%S")


def _ensure(path):
    os.makedirs(path, exist_ok=True)


def _write_md(section):
    """Append one section to the backup document (never rewrites old content).

    Returns the document path on success, None on failure — a backup problem
    must never break the Notion sync itself.
    """
    path = md_path()
    try:
        _ensure(root_dir())
        new_file = not os.path.exists(path)
        with open(path, "a", encoding="utf-8") as f:
            if new_file:
                f.write(_MD_HEADER + "\n")
            f.write(section)
        return path
    except Exception:
        return None


def _header(ts, label, page, status=None):
    head = f"## {ts} · {label}"
    if page:
        head += f" · 页面 {page}"
    if status:
        head += f" · {status}"
    return head


# ---------- public API ----------

def text(content, kind, label=None, page=None, status=None):
    """Log synced text. Returns the markdown path (or None when content is empty)."""
    content = (content or "").strip()
    if not content:
        return None
    ts = _stamp()
    section = f"{_header(ts, label or kind, page, status)}\n\n{content}\n\n---\n\n"
    return _write_md(section)


def image(src, kind="image", label="图片", page=None, caption=None, status=None):
    """Copy a local image into `images/` renamed to its upload timestamp.

    `status` marks the entry (e.g. "⚠️ 未同步") when the upload failed but the
    file still has to be kept.

    Returns the path of the backed-up copy (relative path string saved in the
    document), or None if `src` is not a readable local file (URLs are only
    logged, not copied).
    """
    ts = _stamp()
    lines = [f"- 来源：{src}"]

    saved_rel = None
    if src and os.path.isfile(src):
        ext = os.path.splitext(src)[1].lower()
        base = _file_stamp()
        name = base + ext
        i = 2
        while os.path.exists(os.path.join(images_dir(), name)):
            name = f"{base}_{i}{ext}"
            i += 1
        dest = os.path.join(images_dir(), name)
        try:
            _ensure(images_dir())
            shutil.copy2(src, dest)
            saved_rel = f"images/{name}"
            lines.append(f"- 备份：{saved_rel}")
        except Exception as e:  # never let a copy failure break the sync
            lines.append(f"- 备份失败：{e}")
    else:
        lines.append("- 备份：外链图片，未复制文件")

    if caption:
        lines.append(f"- 说明：{caption}")

    section = f"{_header(ts, label, page, status)}\n\n" + "\n".join(lines) + "\n\n---\n\n"
    _write_md(section)
    return saved_rel or src


def failed(content, kind, label=None, page=None, error=None):
    """Back up content that never reached Notion: raw file + ⚠️ entry in the doc.

    Returns the raw file path so the caller can tell the user where it went.
    """
    content = (content or "").strip()
    if not content:
        return None
    ts = _stamp()
    base = f"{_file_stamp()}_{kind}"
    name = base + ".txt"
    i = 2
    while os.path.exists(os.path.join(failed_dir(), name)):
        name = f"{base}_{i}.txt"
        i += 1
    raw = os.path.join(failed_dir(), name)
    try:
        _ensure(failed_dir())
        with open(raw, "w", encoding="utf-8") as f:
            f.write(f"# 未同步到 Notion\n# 时间：{ts}\n# 类型：{kind}\n")
            if page:
                f.write(f"# 页面：{page}\n")
            if error:
                f.write(f"# 错误：{error}\n")
            f.write("\n" + content + "\n")
    except Exception:
        raw = None  # still log the content in the markdown below

    status = f"⚠️ 未同步，原文见 failed/{name}" if raw else "⚠️ 未同步"
    section = f"{_header(ts, label or kind, page, status)}\n\n{content}\n\n---\n\n"
    _write_md(section)
    return raw

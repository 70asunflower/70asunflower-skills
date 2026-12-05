"""Notion API wrapper - shared client for all record operations."""
import os
import re
import sys
import json
import urllib.request
import urllib.error
from datetime import datetime, timezone

sys.stdout.reconfigure(encoding='utf-8')

# Pending batch storage
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BATCH_FILE = os.path.join(SCRIPT_DIR, ".pending_batch.json")
PAGES_CONFIG_FILE = os.path.join(SCRIPT_DIR, "user", "pages.json")
BATCH_TTL_SECONDS = 300  # 5 minutes

# Non-C drive .env fallback (survives system resets that wipe C:)
_ENV_FILE_CANDIDATES = [
    "P:/my_project/.notion_env",
    os.path.join(SCRIPT_DIR, ".notion_env"),
]

def _load_env_file():
    """Load KEY=VALUE pairs from the first existing .notion_env candidate."""
    env = {}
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
                    env[k.strip()] = v.strip().strip('"').strip("'")
        except Exception:
            pass
        break  # only load the first found file
    return env

_ENV_FILE = _load_env_file()

def _get_env(name):
    """Get env var, falling back to Windows registry, then non-C drive .env file."""
    val = os.environ.get(name, "")
    if val:
        return val
    if sys.platform == "win32":
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Environment",
                0,
                winreg.KEY_READ,
            )
            val, _ = winreg.QueryValueEx(key, name)
            winreg.CloseKey(key)
            return val or ""
        except Exception:
            pass
    return _ENV_FILE.get(name, "")

API_KEY = _get_env("NOTION_API_KEY")
PAGE_ID = _get_env("NOTION_PARENT_PAGE_ID")
BASE_URL = "https://api.notion.com/v1"

# Active page (can be switched via set_active_page)
_active_page_id = PAGE_ID

def load_pages_config():
    """Load named pages from pages.json config file."""
    if not os.path.exists(PAGES_CONFIG_FILE):
        return {}
    try:
        with open(PAGES_CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data
    except Exception:
        return {}

def set_active_page(page_name):
    """Set the active Notion page by name from pages.json.
    
    Args:
        page_name: Name key in pages.json (e.g., 'lifeos')
    
    Returns:
        The resolved page_id string.
    """
    global _active_page_id
    if page_name:
        pages = load_pages_config()
        if page_name in pages:
            _active_page_id = pages[page_name]["page_id"]
            return _active_page_id
        else:
            print(f"WARN|未找到页面 '{page_name}'，使用默认页面")
    _active_page_id = PAGE_ID
    return _active_page_id

HEADERS_TEMPLATE = {
    "Authorization": "",
    "Content-Type": "application/json",
    "Notion-Version": "2022-06-28",
}


def get_headers():
    headers = HEADERS_TEMPLATE.copy()
    headers["Authorization"] = f"Bearer {API_KEY}"
    return headers


def api_request(method, path, body=None):
    """Make a single API request with retry on rate limit."""
    headers = get_headers()
    url = f"{BASE_URL}/{path}"

    for attempt in range(3):
        try:
            data = json.dumps(body).encode() if body else None
            req = urllib.request.Request(url, data=data, headers=headers, method=method)
            resp = urllib.request.urlopen(req)
            return json.loads(resp.read())
        except urllib.error.HTTPError as e:
            if e.code == 429:
                import time
                time.sleep(1.5 * (attempt + 1))
                continue
            error_body = e.read().decode()
            try:
                err_data = json.loads(error_body)
                message = err_data.get("message", str(e))
            except Exception:
                message = str(e)
            return {"error": True, "code": e.code, "message": message}
        except Exception as e:
            import time
            if attempt < 2:
                time.sleep(1)
                continue
            return {"error": True, "message": str(e)}

    return {"error": True, "message": "Rate limited after retries"}


def append_blocks(children, silent=False):
    """Append a list of blocks to the page.

    Returns:
        True if Notion confirmed the append, False otherwise (callers use this
        to decide whether to back the content up locally).
    """
    if not children:
        print("OK|没有内容可追加")
        return False
    result = api_request("PATCH", f"blocks/{_active_page_id}/children", {"children": children})
    if result.get("error"):
        _emit_error(result)
        return False
    results_list = result.get("results", children)
    block_count = len(results_list)

    # Save block IDs for batch undo
    block_ids = [b["id"] for b in results_list]
    _save_pending_batch(block_ids)

    if not silent:
        print(f"OK|已记录到 Notion，共 {block_count} 个 blocks")
    return True


def get_children(page_id=None, start_cursor=None, page_size=100, silent=False):
    """Read page children blocks."""
    pid = page_id or _active_page_id
    params = f"page_size={page_size}"
    if start_cursor:
        params += f"&start_cursor={start_cursor}"
    result = api_request("GET", f"blocks/{pid}/children?{params}")
    if result.get("error"):
        if not silent:
            _emit_error(result)
        return None
    return result


def delete_last_block():
    """Delete the last block(s) on the page.

    If there is a pending batch (within BATCH_TTL_SECONDS), delete all blocks
    in that batch. Otherwise paginate to the actual last block and delete it.
    """
    # Check for pending batch first
    pending = _load_pending_batch()
    if pending:
        block_ids = pending["block_ids"]
        deleted = 0
        for bid in reversed(block_ids):  # Delete in reverse order (last first)
            result = api_request("DELETE", f"blocks/{bid}")
            if result.get("error"):
                _emit_error(result)
                # Continue deleting remaining blocks even if one fails
            else:
                deleted += 1
        _clear_pending_batch()
        print(f"OK| 已撤回最后一批记录，共 {deleted} 条")
        return

    # No pending batch, delete single last block
    cursor = None
    last_block = None
    while True:
        params = f"page_size=100"
        if cursor:
            params += f"&start_cursor={cursor}"
        data = api_request("GET", f"blocks/{_active_page_id}/children?{params}")
        if data.get("error") or "results" not in data or not data["results"]:
            break
        last_block = data["results"][-1]
        if data.get("has_more") and data.get("next_cursor"):
            cursor = data["next_cursor"]
        else:
            break

    if not last_block:
        print("OK| 没有可撤回的记录")
        return

    block_id = last_block["id"]
    result = api_request("DELETE", f"blocks/{block_id}")
    if result.get("error"):
        _emit_error(result)
        return
    print("OK| 已撤回最后一条记录")


def _save_pending_batch(block_ids):
    """Save pending batch block IDs to file."""
    batch = {
        "block_ids": block_ids,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    try:
        with open(BATCH_FILE, "w", encoding="utf-8") as f:
            json.dump(batch, f, ensure_ascii=False, indent=2)
    except Exception:
        pass  # Non-critical, don't fail the main operation


def _load_pending_batch():
    """Load pending batch if it exists and is not expired."""
    if not os.path.exists(BATCH_FILE):
        return None
    try:
        with open(BATCH_FILE, "r", encoding="utf-8") as f:
            batch = json.load(f)
        ts = datetime.fromisoformat(batch["timestamp"])
        now = datetime.now(timezone.utc)
        age = (now - ts).total_seconds()
        if age > BATCH_TTL_SECONDS:
            _clear_pending_batch()
            return None
        return batch
    except Exception:
        return None


def _clear_pending_batch():
    """Clear the pending batch file."""
    try:
        if os.path.exists(BATCH_FILE):
            os.remove(BATCH_FILE)
    except Exception:
        pass


def check_config():
    """Verify API key and page access."""
    if not API_KEY:
        return {"ok": False, "code": "CONFIG", "message": "NOTION_API_KEY 未配置"}
    if not PAGE_ID:
        return {"ok": False, "code": "CONFIG", "message": "NOTION_PARENT_PAGE_ID 未配置"}

    result = api_request("GET", f"blocks/{PAGE_ID}/children?page_size=1")
    if result.get("error"):
        code = result.get("code", 0)
        msg = result.get("message", "")
        if code == 401 or "Unauthorized" in msg:
            return {"ok": False, "code": "AUTH", "message": "API Key 无效或页面未授权"}
        if code == 404 or "Not Found" in msg:
            return {"ok": False, "code": "AUTH", "message": "页面不存在或 Integration 未授权"}
        return {"ok": False, "code": "UNKNOWN", "message": msg}
    return {"ok": True, "message": ""}


UPLOAD_ENDPOINT = "https://api.notion.com/v1/file_uploads"
UPLOAD_API_VERSION = "2025-09-03"
UPLOAD_MAX_BYTES = 5242880  # Notion single-part upload limit (5 MB)


def _upload_headers(has_json_body=True):
    """Headers for the File Upload API (needs a newer Notion-Version)."""
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Notion-Version": UPLOAD_API_VERSION,
    }
    if has_json_body:
        headers["Content-Type"] = "application/json"
    return headers


def _ascii_filename(name):
    """ASCII-safe filename for the multipart part, keeping the extension.

    The real (possibly non-ASCII) name is already sent in the create-upload
    JSON, so only this header needs to stay ASCII-clean.
    """
    stem, ext = os.path.splitext(name)
    safe_stem = re.sub(r"[^A-Za-z0-9._-]", "_", stem) or "file"
    return safe_stem + re.sub(r"[^A-Za-z0-9.]", "", ext)


def upload_file(file_path):
    """Upload a local file to Notion via the File Upload API (stdlib only).

    Two steps, no third-party dependency:
      1. POST /v1/file_uploads            -> file_upload id + upload_url
      2. POST <upload_url> (multipart)    -> the file bytes

    The returned file_upload ID is used by image/file blocks with
    type "file_upload".

    Args:
        file_path: Absolute path to a local file.

    Returns:
        The Notion file_upload ID string on success, None on failure.
    """
    import mimetypes
    import time
    import uuid

    if not API_KEY:
        print("ERROR|AUTH")
        return None

    if not os.path.isfile(file_path):
        print(f"ERROR| 文件不存在: {file_path}")
        return None

    file_size = os.path.getsize(file_path)
    if file_size > UPLOAD_MAX_BYTES:
        print(
            f"ERROR| 文件 {file_size / 1024 / 1024:.1f}MB 超过 Notion 单次上传上限 "
            f"{UPLOAD_MAX_BYTES / 1024 / 1024:.0f}MB"
        )
        return None

    file_name = os.path.basename(file_path)
    mime_type = mimetypes.guess_type(file_path)[0] or "application/octet-stream"

    # Step 1: create the upload session.
    try:
        req = urllib.request.Request(
            UPLOAD_ENDPOINT,
            data=json.dumps({"filename": file_name, "content_type": mime_type}).encode(),
            headers=_upload_headers(),
            method="POST",
        )
        with urllib.request.urlopen(req) as resp:
            created = json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")[:200]
        print(f"ERROR| 上传初始化失败: HTTP {e.code} {detail}")
        return None
    except Exception as e:
        print(f"ERROR| 上传初始化失败: {e}")
        return None

    file_id = created.get("id")
    if not file_id:
        print("ERROR| 上传初始化未返回 file_id")
        return None
    send_url = created.get("upload_url") or f"{UPLOAD_ENDPOINT}/{file_id}/send"

    # Step 2: send the bytes as multipart/form-data (single part named "file").
    boundary = "----NotionUpload" + uuid.uuid4().hex
    with open(file_path, "rb") as f:
        payload = f.read()
    body = b"".join(
        [
            f"--{boundary}\r\n".encode(),
            (
                'Content-Disposition: form-data; name="file"; filename="'
                f'{_ascii_filename(file_name)}"\r\n'
            ).encode(),
            f"Content-Type: {mime_type}\r\n\r\n".encode(),
            payload,
            f"\r\n--{boundary}--\r\n".encode(),
        ]
    )
    headers = _upload_headers(has_json_body=False)
    headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"

    try:
        req = urllib.request.Request(send_url, data=body, headers=headers, method="POST")
        with urllib.request.urlopen(req) as resp:
            resp.read()
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")[:200]
        print(f"ERROR| 图片上传失败: HTTP {e.code} {detail}")
        return None
    except Exception as e:
        print(f"ERROR| 图片上传失败: {e}")
        return None

    # Small delay to avoid rate limits on rapid successive uploads.
    time.sleep(0.5)
    return file_id


def get_last_callout_block():
    """Find the last callout block on the page by paginating through all children."""
    cursor = None
    last_callout = None
    while True:
        params = "page_size=100"
        if cursor:
            params += f"&start_cursor={cursor}"
        data = api_request("GET", f"blocks/{_active_page_id}/children?{params}")
        if data.get("error") or "results" not in data or not data["results"]:
            break
        for block in data["results"]:
            if block.get("type") == "callout":
                last_callout = block
        if data.get("has_more") and data.get("next_cursor"):
            cursor = data["next_cursor"]
        else:
            break
    return last_callout


def append_to_block(block_id, children, silent=False):
    """Append children to a specific block (not the page). Returns True on success."""
    if not children:
        print("OK|没有内容可追加")
        return False
    result = api_request("PATCH", f"blocks/{block_id}/children", {"children": children})
    if result.get("error"):
        _emit_error(result)
        return False
    if not silent:
        print(f"OK|已追加到 Notion，共 {len(children)} 段")
    return True


def update_block_caption(block_id, block_type, caption_text, silent=False):
    """Update the caption field of a block (callout, image, bookmark, etc.).

    Uses the Notion API PATCH /v1/blocks/{block_id} to set the caption rich_text.
    """
    from core.blocks import split_rich_text
    body = {
        block_type: {
            "caption": split_rich_text(caption_text)
        }
    }
    result = api_request("PATCH", f"blocks/{block_id}", body)
    if result.get("error"):
        _emit_error(result)
        return
    if not silent:
        print(f"OK|已更新 caption")


def _emit_error(result):
    """Emit a friendly error message based on the error code."""
    msg = result.get("message", "")
    code = result.get("code", 0)
    if code == 401 or "Unauthorized" in msg:
        print("ERROR|AUTH")
    elif code == 404 or "Could not find" in msg:
        print("ERROR|AUTH")
    elif code == 429:
        print("ERROR|RATE_LIMIT")
    else:
        print("ERROR|NETWORK")


if __name__ == "__main__":
    result = check_config()
    if not result["ok"]:
        print(f"ERROR|{result['code']}")
    else:
        print("OK|配置检查通过")

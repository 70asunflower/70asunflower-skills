"""Self-check for the local backup layer — no Notion writes, no network.

Run after touching record.py / notion_client.py / core/backup.py:

    python scripts/selftest.py

Each case runs in a throwaway directory (NOTION_BACKUP_DIR is overridden), so
the real 内容备份.md is never polluted. Exits 1 if any case fails.
"""
import os
import re
import sys
import time
import base64
import shutil
import tempfile
import argparse

sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

TMP = tempfile.mkdtemp(prefix="notion-selftest-")
os.environ["NOTION_BACKUP_DIR"] = TMP

from core import backup            # noqa: E402  (env must be set first)
from core import dispatch          # noqa: E402
import record                      # noqa: E402

# Keep every case offline: no day-separator lookup, no real append.
dispatch._get_children = lambda *a, **kw: None
record.append_blocks = lambda blocks, silent=False: True

RESULTS = []

PNG_1X1 = ("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8"
           "AAAwAB/wD/1wAAAABJRU5ErkJggg==")


def make_png():
    """Write a 1x1 PNG into the temp dir — no fixture file lives in the repo."""
    path = os.path.join(TMP, "fixture.png")
    with open(path, "wb") as f:
        f.write(base64.b64decode(PNG_1X1))
    return path


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail))


def _raises(fn):
    try:
        fn()
        return False
    except Exception:
        return True
    print(("PASS  " if cond else "FAIL  ") + name + (f"  [{detail}]" if detail and not cond else ""))


def read_md():
    p = backup.md_path()
    return open(p, encoding="utf-8").read() if os.path.exists(p) else ""


def main():
    # 1. text backup creates the document with its header
    backup.text("正文一行", "diary", label="日记", page="默认页")
    md = read_md()
    check("text 写入且含表头", "Notion 同步内容备份" in md and "正文一行" in md)
    check("text 记录含类型与页面", "· 日记 · 页面 默认页" in md)

    # 2. image is copied into images/ renamed to the upload timestamp
    src = make_png()
    saved = backup.image(src, page="lifeos", caption="说明")
    ok_name = bool(re.fullmatch(r"images/\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}\.png", saved or ""))
    check("image 改名为上传时间", ok_name, saved)
    check("image 文件确实落盘", os.path.isfile(os.path.join(backup.root_dir(), saved or "")))

    # 3. failure is logged with ⚠️ and keeps the raw text
    raw = backup.failed("没同步上的内容", "idea", label="想法")
    check("failed 写原文", bool(raw) and os.path.isfile(raw))
    check("failed 在文档里标 ⚠️", "⚠️ 未同步" in read_md())

    # 4. record: success → md gains the entry, staging file cleared
    open(record.PENDING_CONTENT_FILE, "w", encoding="utf-8").write("已同步的日记")
    record.cmd_record(argparse.Namespace(type="diary", page=None, content=[],
                                         file_path=None, stdin_content=False))
    check("成功后内容进备份", "已同步的日记" in read_md())
    check("成功后清空 pending", not os.path.exists(record.PENDING_CONTENT_FILE))

    # 5. record: append failure → failed/ gets a raw copy
    before = set(os.listdir(backup.failed_dir()))
    record.append_blocks = lambda blocks, silent=False: False
    open(record.PENDING_CONTENT_FILE, "w", encoding="utf-8").write("会失败的内容")
    record.cmd_record(argparse.Namespace(type="idea", page=None, content=[],
                                         file_path=None, stdin_content=False))
    after = set(os.listdir(backup.failed_dir()))
    check("失败内容落 failed/", len(after - before) == 1)
    check("失败后也清空 pending", not os.path.exists(record.PENDING_CONTENT_FILE))

    # 6. stale staging file (>1h) is archived, not silently synced
    open(record.PENDING_CONTENT_FILE, "w", encoding="utf-8").write("一小时前的残留")
    old = time.time() - 7200
    os.utime(record.PENDING_CONTENT_FILE, (old, old))
    before = set(os.listdir(backup.failed_dir()))
    record.append_blocks = lambda blocks, silent=False: True
    record.cmd_record(argparse.Namespace(type="idea", page=None, content=[],
                                         file_path=None, stdin_content=False))
    check("过期残留归档 failed/", len(set(os.listdir(backup.failed_dir())) - before) == 1)
    sections = read_md().split("\n## ")[1:]
    clean = [s for s in sections if "⚠️" not in s.split("\n", 1)[0]]
    check("过期残留不当作正常记录", all("一小时前的残留" not in s for s in clean))
    check("过期残留仍可在文档里查到", "一小时前的残留" in read_md())

    # 7. empty content never creates an empty block
    n_before = len(read_md())
    record.cmd_record(argparse.Namespace(type="diary", page=None, content=[],
                                         file_path=None, stdin_content=False))
    check("空内容不产生记录", len(read_md()) == n_before)

    # 8. failed image upload still keeps the file itself
    n_imgs = len(os.listdir(backup.images_dir())) if os.path.isdir(backup.images_dir()) else 0
    dispatch._upload_file = lambda p: None            # simulate upload failure, offline
    record.cmd_image(argparse.Namespace(page=None, caption="传不上去", path=[src]))
    imgs_after = os.listdir(backup.images_dir()) if os.path.isdir(backup.images_dir()) else []
    check("图片上传失败仍留存原件", len(imgs_after) == n_imgs + 1)
    sections = read_md().split("\n## ")[1:]
    check("失败图片条目标 ⚠️", any("⚠️ 未同步" in s.split("\n", 1)[0] and "传不上去" in s
                                 for s in sections))

    # ---- os_batch: field mapping is pure, so it can be checked offline ----
    import os_batch

    rev = {"week_id": "2026-W49", "start": "2026-11-30", "end": "2026-12-06",
           "scores": {"Earning": 3, "Body": 2},
           "exp": {"Earning": "出差开会"}, "reflect": {"Earning": "完整走完流程"},
           "biggest_win": "被外部团队接触", "next_week_top3": "1) 列作品清单",
           "overall_satisfaction": "OK", "exp_success": "Worked",
           "agent_summary": "近一个月最好的一周"}
    props = os_batch.build_weekly(rev)
    check("os_batch 周报字段映射完整",
          props["Score_Earning"]["number"] == 3
          and props["Exp_Earning"]["rich_text"][0]["text"]["content"] == "出差开会"
          and props["Reflect_Earning"]["rich_text"][0]["text"]["content"] == "完整走完流程"
          and props["DateRange"]["date"]["end"] == "2026-12-06"
          and props["Status"]["select"]["name"] == "Completed")

    check("os_batch 未知桶 key 报错",
          _raises(lambda: os_batch.build_weekly({"week_id": "x", "start": "a", "end": "b",
                                                "scores": {"Unknown": 3}})))
    check("os_batch 未知桶名报错",
          _raises(lambda: os_batch.build_daily(
              {"date": "2026-01-01", "content": "x", "bucket": "不存在的桶"}, 1)))

    per = os_batch.build_periodic(
        {"title": "2026-11 月度复盘", "review_type": "Monthly",
         "start": "2026-11-01", "end": "2026-11-30",
         "top_buckets": "赚钱 2.25", "key_insights": "睡眠是上游变量"},
        ["fake-week-page-id"])
    check("os_batch 月报字段与关联",
          per["ReviewType"]["select"]["name"] == "Monthly"
          and len(per["WeeklyReviews"]["relation"]) == 1
          and per["KeyInsights"]["rich_text"][0]["text"]["content"] == "睡眠是上游变量"
          and "Avg_Earning" not in per)  # rollup 不手写

    idea = os_batch.build_idea({"title": "做个自动分类工具", "source": "Spontaneous",
                                "urgency": "Now", "bucket": "学习"})
    check("os_batch 灵感字段映射",
          idea["IdeaStatus"]["select"]["name"] == "Collected"
          and idea["Urgency"]["select"]["name"] == "Now"
          and idea["Source"]["select"]["name"] == "Spontaneous"
          and len(idea["Bucket"]["relation"]) == 1)

    failed = [r for r in RESULTS if not r[1]]
    print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} 通过 | 备份根 {backup.root_dir()}")
    return 1 if failed else 0


if __name__ == "__main__":
    try:
        code = main()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    sys.exit(code)

"""Batch-write extracted diary events into the 8+1 Life OS databases.

Usage:
    python scripts/os_batch.py data.json --dry-run    # 只核对，不写
    python scripts/os_batch.py data.json              # 真正写入

Input JSON schema — see references/lifeos-update.md 附录 A.

Design: the AI does the judgment (which event, which bucket, what score) and
writes JSON; this script does the mechanical part (dedupe, enum mapping,
property building, POST). Nothing here guesses content.
"""
import os
import sys
import json

sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from user.lifeos.client import (
    load_config, resolve_bucket, create_page, update_page, query_database,
    build_title, build_rich_text, build_date, build_select, build_relation,
    build_number,
)
from notion_client import api_request

BUCKETS = ["Earning", "Learning", "Body", "Family", "Social",
           "Spiritual", "Service", "Play", "Adventure"]

# Every page this script creates is appended here so the batch stays reversible.
WRITE_LOG = os.environ.get(
    "NOTION_OS_LOG",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), ".os_write_log.jsonl"))

# Remembers how far diaries have been folded into OS, so a daily run never re-scans.
STATE_FILE = os.environ.get(
    "NOTION_OS_STATE",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), ".os_state.json"))


def _save_state(dates):
    if not dates:
        return
    try:
        prev = {}
        if os.path.exists(STATE_FILE):
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                prev = json.load(f)
        last = max(list(dates) + [prev.get("last_processed") or ""])
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump({"last_processed": last,
                       "total_daily_log": (prev.get("total_daily_log") or 0) + len(dates)},
                      f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def _log_write(kind, page_id, label):
    try:
        with open(WRITE_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps({"kind": kind, "id": page_id, "label": label,
                                "at": __import__("datetime").datetime.now().isoformat(timespec="seconds")},
                               ensure_ascii=False) + "\n")
    except Exception:
        pass
ENERGY = {"h": "High", "high": "High", "m": "Medium", "medium": "Medium",
          "l": "Low", "low": "Low", "High": "High", "Medium": "Medium", "Low": "Low"}
MOOD = {"great": "Great", "good": "Good", "neutral": "Neutral",
        "low": "Low", "terrible": "Terrible"}


def _title_text(page_props, name):
    arr = page_props.get(name, {}).get("title") or []
    return "".join(x.get("plain_text", "") for x in arr)


def _date_text(page_props, name):
    d = page_props.get(name, {}).get("date") or {}
    return (d.get("start") or "")[:10]


def existing_daily(database_id, date_str):
    """Return {content: page_id} for one date."""
    rows = query_database(database_id, filter_dict={
        "property": "Date", "date": {"equals": date_str}})
    return {_title_text(r["properties"], "Content").strip(): r["id"] for r in rows}


def existing_weekly(database_id):
    rows = query_database(database_id)
    return {_title_text(r["properties"], "WeekID").strip(): r["id"] for r in rows}


def build_daily(props, index):
    config = load_config()
    out = {
        "Content": build_title(props["content"]),
        "Date": build_date(props["date"]),
    }
    bucket = props.get("bucket")
    if bucket:
        bid, short = resolve_bucket(bucket)
        if bid:
            out["Bucket"] = build_relation([bid])
        else:
            raise ValueError("第 %d 条桶名无法识别: %s（可用: %s）"
                             % (index, bucket, ", ".join(config["bucket_page_ids"])))
    if props.get("energy"):
        val = ENERGY.get(str(props["energy"]).lower())
        if val:
            out["Energy"] = build_select(val)
    if props.get("mood"):
        val = MOOD.get(str(props["mood"]).lower())
        if val:
            out["Mood"] = build_select(val)
    if props.get("duration"):
        out["Duration_min"] = build_number(int(props["duration"]))
    if props.get("notes"):
        out["Notes"] = build_rich_text(props["notes"])
    return out


def build_weekly(rev):
    props = {
        "WeekID": build_title(rev["week_id"]),
        "DateRange": {"date": {"start": rev["start"], "end": rev["end"]}},
        "Status": build_select(rev.get("status", "Completed")),
    }
    for key, val in (rev.get("scores") or {}).items():
        if key not in BUCKETS:
            raise ValueError("未知桶 key: %s" % key)
        if val is not None:
            props["Score_%s" % key] = build_number(int(val))
    for field, key_prefix in (("exp", "Exp_"), ("reflect", "Reflect_")):
        for key, val in (rev.get(field) or {}).items():
            if key not in BUCKETS:
                raise ValueError("未知桶 key: %s" % key)
            if val:
                props[key_prefix + key] = build_rich_text(val)
    simple = {
        "biggest_win": "BiggestWin", "biggest_regret": "BiggestRegret",
        "next_week_top3": "NextWeekTop3", "agent_summary": "AgentSummary",
        "agent_suggestions": "AgentSuggestions",
    }
    for src, dest in simple.items():
        if rev.get(src):
            props[dest] = build_rich_text(rev[src])
    if rev.get("overall_satisfaction"):
        props["OverallSatisfaction"] = build_select(rev["overall_satisfaction"])
    if rev.get("exp_success"):
        props["ExpSuccess"] = build_select(rev["exp_success"])
    return props


def revert_log():
    """Archive every page recorded in the write log (整批回滚)."""
    if not os.path.exists(WRITE_LOG):
        print("OK|没有写入日志，无需回滚")
        return
    rows = []
    with open(WRITE_LOG, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    done = 0
    for r in rows:
        res = api_request("PATCH", "pages/%s" % r["id"], {"archived": True})
        if not res.get("error"):
            done += 1
    os.replace(WRITE_LOG, WRITE_LOG + ".reverted")
    print("OK|已归档 %d/%d 条，日志改名为 %s.reverted" % (done, len(rows), os.path.basename(WRITE_LOG)))


def build_periodic(rev, week_ids):
    """Periodic Review 的属性；Avg_* 是 rollup，由关联的周报自动算。"""
    props = {
        "Title": build_title(rev["title"]),
        "ReviewType": build_select(rev.get("review_type", "Monthly")),
        "DateRange": {"date": {"start": rev["start"], "end": rev["end"]}},
        "Status": build_select(rev.get("status", "Completed")),
    }
    if week_ids:
        props["WeeklyReviews"] = build_relation(week_ids)
    mine = {
        "top_buckets": "TopBuckets", "weak_buckets": "WeakBuckets",
        "key_insights": "KeyInsights", "next_period_focus": "NextPeriodFocus",
        "agent_analysis": "AgentAnalysis", "adventure_review": "AdventureReview",
    }
    for src, dest in mine.items():
        if rev.get(src):
            props[dest] = build_rich_text(rev[src])
    return props


def build_idea(item):
    props = {
        "Idea": build_title(item["title"]),
        "IdeaStatus": build_select(item.get("status", "Collected")),
    }
    bucket = item.get("bucket")
    if bucket:
        bid, _ = resolve_bucket(bucket)
        if bid:
            props["Bucket"] = build_relation([bid])
        else:
            raise ValueError("灵感桶名无法识别: %s" % bucket)
    if item.get("source"):
        props["Source"] = build_select(item["source"])
    if item.get("urgency"):
        props["Urgency"] = build_select(item["urgency"])
    return props


def existing_periodic(database_id):
    rows = query_database(database_id)
    return {_title_text(r["properties"], "Title").strip(): r["id"] for r in rows}


def existing_ideas(database_id):
    rows = query_database(database_id)
    return {_title_text(r["properties"], "Idea").strip(): r["id"] for r in rows}


def week_id_map(database_id):
    rows = query_database(database_id)
    return {_title_text(r["properties"], "WeekID").strip(): r["id"] for r in rows}


def main():
    if "--revert" in sys.argv:
        revert_log()
        return
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in sys.argv
    if not args:
        print("ERROR|用法: python os_batch.py data.json [--dry-run]")
        return
    path = args[0]
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    config = load_config()
    daily_db = config["databases"]["daily_log"]
    weekly_db = config["databases"]["weekly_review"]

    created_daily, skipped_daily = 0, []
    created_weekly, updated_weekly = 0, []
    written_dates = []

    # cache existing content per date to avoid one query per row
    date_cache = {}

    for i, item in enumerate(data.get("daily_log") or [], 1):
        date_str = item["date"]
        if date_str not in date_cache:
            date_cache[date_str] = existing_daily(daily_db, date_str)
        content = item["content"].strip()
        if content in date_cache[date_str]:
            skipped_daily.append("%s %s" % (date_str, content))
            continue
        props = build_daily(item, i)
        if dry:
            print("  [dry] daily %s | %s | %s" % (
                date_str, content, item.get("bucket", "-")))
            created_daily += 1
            continue
        page_id = create_page(daily_db, props)
        if page_id:
            created_daily += 1
            date_cache[date_str][content] = page_id
            written_dates.append(date_str)
            _log_write("daily_log", page_id, "%s %s" % (date_str, content))
        else:
            print("ERROR|写入失败: %s %s" % (date_str, content))

    existing_w = existing_weekly(weekly_db)
    for rev in data.get("weekly_review") or []:
        props = build_weekly(rev)
        wid = rev["week_id"]
        if wid in existing_w:
            if dry:
                print("  [dry] weekly UPDATE %s" % wid)
            elif update_page(existing_w[wid], props):
                updated_weekly.append(wid)
            continue
        if dry:
            print("  [dry] weekly CREATE %s (%s~%s)" % (wid, rev["start"], rev["end"]))
            created_weekly += 1
            continue
        page_id = create_page(weekly_db, props)
        if page_id:
            created_weekly += 1
            _log_write("weekly_review", page_id, wid)

    # ---- Periodic Review（月 / 季 / 年）----
    created_periodic, updated_periodic, skipped_periodic = 0, [], []
    periodic_rows = data.get("periodic_review") or []
    if periodic_rows:
        periodic_db = config["databases"]["periodic_review"]
        existing_p = existing_periodic(periodic_db)
        wmap = week_id_map(weekly_db)
        for rev in periodic_rows:
            missing = [w for w in (rev.get("week_ids") or []) if w not in wmap]
            if missing:
                print("WARN| %s 缺失周报，已跳过关联: %s" % (rev["title"], ", ".join(missing)))
            week_ids = [wmap[w] for w in (rev.get("week_ids") or []) if w in wmap]
            props = build_periodic(rev, week_ids)
            title = rev["title"].strip()
            if title in existing_p:
                if dry:
                    print("  [dry] periodic UPDATE %s" % title)
                elif update_page(existing_p[title], props):
                    updated_periodic.append(title)
                continue
            if dry:
                print("  [dry] periodic CREATE %s (%s~%s, 关联 %d 周)"
                      % (title, rev["start"], rev["end"], len(week_ids)))
                created_periodic += 1
                continue
            page_id = create_page(periodic_db, props)
            if page_id:
                created_periodic += 1
                _log_write("periodic_review", page_id, title)

    # ---- Idea Inbox（灵感回填）----
    created_ideas, skipped_ideas = 0, []
    idea_rows = data.get("ideas") or []
    if idea_rows:
        ideas_db = config["databases"]["ideas"]
        existing_i = existing_ideas(ideas_db)
        for item in idea_rows:
            title = item["title"].strip()
            if title in existing_i:
                skipped_ideas.append(title)
                continue
            props = build_idea(item)
            if dry:
                created_ideas += 1
                continue
            page_id = create_page(ideas_db, props)
            if page_id:
                created_ideas += 1
                existing_i[title] = page_id
                _log_write("ideas", page_id, title)

    if dry:
        print("OK|[dry-run] 将写入 Daily Log %d 条，Weekly Review %d 条，"
              "Periodic Review %d 条，Idea %d 条；跳过重复 %d+%d 条"
              % (created_daily, created_weekly, created_periodic, created_ideas,
                 len(skipped_daily), len(skipped_ideas)))
        for s in skipped_daily:
            print("   skip: %s" % s)
        return

    print("OK|Daily Log 新增 %d 条、跳过 %d；Weekly Review 新增 %d、更新 %d；"
          "Periodic Review 新增 %d、更新 %d；Idea 新增 %d、跳过 %d"
          % (created_daily, len(skipped_daily), created_weekly, len(updated_weekly),
             created_periodic, len(updated_periodic), created_ideas, len(skipped_ideas)))
    _save_state(written_dates)


if __name__ == "__main__":
    main()

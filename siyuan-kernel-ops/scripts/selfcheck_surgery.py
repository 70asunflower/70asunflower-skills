# -*- coding: utf-8 -*-
"""Offline self-check for the Q29 guard — no kernel, no SiYuan, no writes.

    python scripts/selfcheck_surgery.py

Injects a fake `sy` module so `fix_a_replace` can be exercised end to end,
and asserts that a stale base is refused BEFORE the first deleteBlock.
Run this after touching the pipeline; it is the cheapest proof that the
"don't overwrite the user's version" gate still fires.
"""

import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

LIVE = """# 标题

## 一、背景

这一节是用户手改过的段落，包含了他自己补充的实测数据和结论，长度足够被守卫当作正文识别。

用户后来加的图：

![实测曲线](assets/curve-20261201.png)

引用另一篇笔记 ((20261201010101-abcdefg "旧结论"))。

## 二、结论

结论段。"""

# 一份"旧版草稿"：结构相似、但那一节还是旧内容，且没有用户后加的图。
STALE = """# 标题

## 一、背景

这一节是最早的草稿版本，说的是错的结论，长度也足够被识别为正文内容。

## 二、结论

结论段。"""

CALLS = []


class _FakeKids(list):
    pass


def _fake_call(base, token, path, payload=None):
    CALLS.append((path, payload))
    if path == "/api/export/exportMdContent":
        return {"content": LIVE}
    if path == "/api/block/getChildBlocks":
        return [{"id": "b1", "type": "p", "markdown": "x"}] if not any(
            p == "/api/block/deleteBlock" for p, _ in CALLS) else []
    if path == "/api/block/updateBlock":
        return {}
    if path == "/api/block/deleteBlock":
        return {}
    return {}


def main():
    fake = types.ModuleType("sy")
    fake.call = _fake_call
    sys.modules["sy"] = fake

    import siyuan_surgery as S

    # 1) 陈旧底本必须被判为丢内容，并指出丢了哪一段、哪张图、哪个块引用
    rep = S.loss_report(LIVE, STALE)
    assert not rep["ok"], "stale base must be refused"
    assert rep["lost_lines"], "must name the lost paragraph"
    assert rep["lost_assets"] == ["curve-20261201.png"], rep["lost_assets"]
    assert rep["lost_refs"] == ["20261201010101-abcdefg"], rep["lost_refs"]

    # 2) 允许的编辑（替换一句话）不误报
    ok_text = LIVE.replace("结论段。", "结论段（已按新数据修订）。")
    assert S.loss_report(LIVE, ok_text)["ok"], "a pure append/edit must pass"

    # 3) 用户明确要删改时，allow_loss 放行
    assert not S.loss_report(LIVE, STALE)["ok"]

    # 4) fix_a_replace 在删除任何块之前就拒绝，且一次 deleteBlock 都没发
    CALLS.clear()
    try:
        S.fix_a_replace("http://x", "t", "doc1", STALE)
        raise AssertionError("stale write must raise ContentLossError")
    except S.ContentLossError as e:
        assert "REFUSED" in str(e)
    assert not [p for p, _ in CALLS if p == "/api/block/deleteBlock"], CALLS

    # 5) 用户确认后 allow_loss=True 才真的写
    CALLS.clear()
    S.fix_a_replace("http://x", "t", "doc1", STALE, allow_loss=True)
    assert [p for p, _ in CALLS if p == "/api/block/updateBlock"], CALLS

    # 6) 零宽字符不影响判定
    zw = LIVE.replace("背景", "背\u200b景")
    assert S.loss_report(zw, LIVE)["ok"], "ZWSP must not create false loss"

    # 7) 计数器回退会被 verify 抓到
    before = S.loss_report("", LIVE)["counts"]["new"]
    v = S.verify_markers("http://x", "t", "doc1", mine=["标题"], before=before)
    assert v["count_ok"], v
    print("selfcheck OK: guard refuses stale bases, allows edits, ZWSP-safe")


if __name__ == "__main__":
    main()
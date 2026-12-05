---
name: strict-docx-audit
description: "Word (.docx) 交付前 12 项严格质量闸（默认适配中文工程文档 A4 / GB/T 7714）。Triggers: Word审查, docx质检, 严格审查Word, 检查Word排版, 交付前查docx, strict docx audit. Checks bullet font, list numbering, superscript citations, source fidelity, heading hierarchy, tables, quote fonts, TOC/header/footer, page layout, eastAsia integrity, and empty paragraphs."
agent_created: true
---

# strict-docx-audit — docx 严格审查

对任意 `.docx` 执行 12 项交付前终检并输出统一通过/失败报告（纯 `python-docx`，无 Office/Word 依赖）。所有页面尺寸、边距、字体与阈值常量均集中在 `scripts/strict_audit.py` 顶部，可按需调整。

## When to use

- `md2docx-formal` 的 `convert_doc.py` 转换完成之后
- 源 Markdown 改稿重转之后
- 任何 `.docx` 正式对外交付之前

## 与 md2docx-formal 的分工（质检规则单一真相源）

本技能是 docx 质检规则的**唯一真相源**（12 项交付终检 + 阈值常量）；`md2docx-formal/scripts/audit_docx.py` 仅作转换侧单项调试快检。两套代码不合并，口径以本技能为准；检查 [5]（内容保真）会自动定位 `md2docx-formal` 下的 `verify_fidelity.py`（未安装时优雅跳过）。

## Mandatory execution protocol

1. **一次跑完 12 项全检**，不跳过、不凭目测放行：
   ```bash
   python scripts/strict_audit.py OUTPUT.docx [--source SOURCE.md] [--skip-fidelity] [--strict]
   ```
   - 退出码 `0` = 全部 ❌ 阻断项通过；退出码 `1` = 存在阻断项失败（`--strict` 下 ⚠ 同样阻断）。
   - 提供 `--source` 时开启 [5] 内容保真硬门禁（覆盖率 `< 100%` 即失败）。
2. **通读全部 12 项输出**，不要只看末尾汇总行。
3. **存在任何 ❌ 时**：逐项说明失败检查、根因与修法，**全部解决并重跑退出码 0 后方可交付**。

## 12 检查全览

| # | 检查 | 类型 | 检测什么 | 可调常量 |
|---|---|---|---|---|
| [1] | Bullet 字体 | ❌ 阻断 | Symbol 字体 → `•` 变方框 □ | — |
| [2] | List Number 段落 | ❌ 阻断 | Word 内置自动编号残留 → 跨列表续号 | — |
| [3] | 有序列表编号 | ⚠ 信息 | 每组编号是否从 1 开始（跨小节续号可正常） | — |
| [4] | 引用上标 | ❌ 阻断 | GB/T 7714：正文 `[n]` 上标 / 参考文献平体 | — |
| [5] | 内容保真 | ❌ 阻断 | 委托 `verify_fidelity` 逐块比对，`<100%` 即失败 | — |
| [6] | 标题层级 | ❌ 阻断 | `numPr` 双重编号 + H1–H5 统计 | — |
| [7] | 表格审计 | ⚠ 信息 | 表头加粗率 / 空单元格 | `TABLE_HEADER_BOLD_RATIO`, `TABLE_EMPTY_CELL_RATIO` |
| [8] | 引用块字体 | ⚠ 信息 | Quote 段字体一致性 | `EXPECTED_QUOTE_FONT` |
| [9] | TOC / 页眉页脚 | ⚠ 信息 | TOC 域 + `PAGE`/`NUMPAGES` 域 | — |
| [10] | 页面布局 | ⚠ 信息 | 纸张尺寸 / 页边距（设为 `None` 可跳过） | `PAGE_W/H_CM`, `MARGIN_*_CM` |
| [11] | 中文字体完整性 | ❌ 阻断 | 显式清空 `eastAsia`（跳过正常继承段落样式的 run） | — |
| [12] | 空段落 | ⚠ 信息 | 连续空段数 ≥ 阈值 | `EMPTY_PARAGRAPH_THRESHOLD` |

## Pipeline integration

```text
源 .md ──▶ convert_doc.py ──▶ .docx ──▶ strict_audit.py --source SOURCE.md
                                            ├─ 退出码 0 → 交付
                                            └─ 退出码 1 → 修复转换器 → 重转 → 重审
```

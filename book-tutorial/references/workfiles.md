# 工作目录清单与示例

`work/` 下的文件与目录：

| 路径 | 用途 |
|---|---|
| `book.json` | 书名/笔记本/父标题/页码 offset/版次/主辅源；`figures.py` 读其中的 `pdf` 或 `pages_dir` |
| `plan.json` | 切分方案（唯一结构真源） |
| `state.json` | 思源 doc id（`parent_id`、`chapters`、`docs`）——由 `push.py` 原子更新，勿手改 |
| `summaries.json` | `{key: 一句话摘要}`，用于容器链接列表 |
| `chapters/full.txt` | `split_pdf.py` 输出，页间以 `<<<PDFPAGE N>>>` 分隔 |
| `chapters/toc.json` | 原书目录（level / title / pdf_page） |
| `docs/<key>.md` | 叶子篇成稿源文件（写入前先落盘） |
| `containers/c<ch:02d>.md` | 容器总述 |
| `figures/<key>_fig<X-Y>.png` | 关键图裁片（`figures.py --get` 产出，见 `figures.md`） |

## book.json 示例

```json
{
  "title": "AI Systems Performance Engineering",
  "notebook_id": "思源笔记本 id",
  "parent_title": "AI 系统性能工程 · 精读",
  "page_offset": 28,
  "edition": "O'Reilly 2025-11 第1版，ISBN …",
  "total_pages": 1092,
  "source_primary": "本地 PDF",
  "source_aux": ["ima:AI infra"],
  "pdf": "D:/MyData/ebooks/AI Systems Performance Engineering/AI Systems Performance Engineering.pdf",
  "pages_dir": "",
  "reading_guide": "（可选）覆盖默认父文档导读段",
  "units_extra": ["（可选）额外数值单位正则，如 %|°C"]
}
```

- `page_offset`：PDF 页 = 教材页 + offset（等价于 教材页 = PDF 页 − offset）。
- `page_map`（可选）：PDF 删过空白页、offset 分段漂移时用，写 `[[教材页起点, PDF页起点], …]` 锚点表（按教材页升序）；有它时脚本忽略 `page_offset`，按锚点分段换算（`scripts/pagemap.py`）。
- `pdf`：数字版 PDF 路径（有文本层，`figures.py` 按图注文字裁图）。扫描版 PDF 无文本层，改用 `pages_dir` 或 `--page` + `--rect`。
- `pages_dir`：解析版 pages 目录（PaddleOCR-VL 的 `pages/`；同级或上级有 `blocks.jsonl`，每页 `imgs/` 存裁图）。
- `reading_guide` / `units_extra` 可选；`units_extra` 给 `verify_numbers.py` 补数值单位正则。

## plan.json 示例

列表顺序 = 建议阅读顺序；`ch` 用整数，附录容器用 `0`。

```json
[
  {
    "ch": 1,
    "container": "第1章 引言与 AI 系统总览",
    "docs": [
      {
        "key": "c01d1",
        "num": "1.1-1.2",
        "name": "1.1-1.2 AI 系统性能工程师 与 DeepSeek 的 680B 参数模型",
        "p1": 3,
        "p2": 13,
        "probe": ["^1\\.1\\s", "^1\\.2\\s"]
      }
    ]
  }
]
```

- `p1` / `p2` 是**教材页码**；边界改动后手动更新。
- `probe` 可选：正文标题字面带 `num` 节号时可省略；标题不带编号或译文不同时填正则列表（逐条在计划页 ±window 内找首/末节标题）。
- `probe_result` 由 `probe_boundaries.py --write` 自动写入，不要手写。

## state.json 结构

```json
{"parent_id": "...", "chapters": {"1": "docid", "0": "docid"}, "docs": {"c01d1": "docid"}}
```
---
name: notebook-patching
description: "Safely edit Jupyter Notebooks (.ipynb) open in IDE via scripts/nb_patch.py (avoids PowerShell $, GBK, and buffer-overwrite traps). Triggers: 改 ipynb, 修改 notebook, Jupyter 单元格, Notebook 被覆盖, 编辑 notebook 报错."
---

# notebook-patching：Jupyter Notebook 安全修改指南

修改 `.ipynb` 常见的三个坑：① 文本替换工具禁止直改 `.ipynb`；② 终端 `python -c` 遇到引号冲突、PowerShell 吞噬 LaTeX `$Q`/`$K`/`$V`、Windows GBK 报错；③ VS Code 处于编辑态时不会热重载磁盘改动，Auto-Save 会把旧内存写回磁盘造成静默回滚。

## 黄金原则

1. **优先调用内置脚本 `scripts/nb_patch.py`**（纯标准库，强制 UTF-8、`indent=1`、`ensure_ascii=False`、自动规范 `\n` 结尾字符串列表），不要在终端拼 `python -c`。
2. **新单元格正文落临时文件再喂 `--file`**：用原生文件写入工具写到系统临时目录（如 `%TEMP%\cell_new.txt`），彻底绕开 PowerShell `$` 展开与引号转义，不污染项目工作区、不触发 IDE 弹窗。
3. **带 `--expect` 防改错单元格**：替换前指定旧单元格里的特征子串，索引偏移时直接拒改。
4. **无阻塞语法校验**：对含 Plotly `fig.show()` 等交互绘图的 Notebook 绝不在无头终端整本执行，用 `nb_patch.py check` 静态编译所有代码单元格（自动跳过 `%`/`!` magic 行）。
5. **交付后提醒重载**：提醒用户在 IDE 按 `Ctrl+Shift+P` 执行 `File: Revert File` 或重开该标签页，防止 Auto-Save 覆写磁盘改动。
6. **SVG/图表质量门指针**：Notebook 中若嵌有 SVG 图表，排版与几何断言归 `visual-diagrams` 与 `layoutfix`（`check --strict`），本技能不重复细则。

## 标准四步流水线

```powershell
# 1. 列出所有单元格索引与首行（不盲猜索引）
python -X utf8 "<本技能目录>\scripts\nb_patch.py" ls path/to/notebook.ipynb

# 2. 查看目标单元格全文
python -X utf8 "<本技能目录>\scripts\nb_patch.py" show path/to/notebook.ipynb --cell 3

# 3. 用原生 Write 工具把新正文写入 %TEMP%\cell_new.txt，然后安全替换（带守卫）
python -X utf8 "<本技能目录>\scripts\nb_patch.py" replace path/to/notebook.ipynb --cell 3 --file "$env:TEMP\cell_new.txt" --expect "旧标题关键词"

# 4. 无阻塞静态语法验证
python -X utf8 "<本技能目录>\scripts\nb_patch.py" check path/to/notebook.ipynb
```

如需同时批量改多个单元格或增删单元格，把独立补丁脚本写进系统临时目录后用 `python -X utf8` 执行；清理临时文件遵循全局回收站规则（或留系统 `%TEMP%` 统一回收，避免永久 `Remove-Item`）。

## 交付提醒话术

落盘并校验通过后简报改动点（不要把整段长代码再贴一遍），附一句重载提醒：

> 修改已写入磁盘（核心改动：…）。如 IDE 当前打开着该 Notebook，请执行 `Ctrl+Shift+P` → `File: Revert File` 或重开标签页以加载最新磁盘内容，避免自动保存覆盖。

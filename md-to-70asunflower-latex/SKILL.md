---
name: md-to-70asunflower-latex
description: "Convert Markdown articles or long manuals to 70asunflower-style LaTeX (Overleaf/XeLaTeX) with tables, code, math, boxes, and 2-pass build check. Triggers: md转latex, markdown转latex, 转成LaTeX, Overleaf, 技术手册排版, 70asunflower."
---

# Markdown 转 70asunflower LaTeX 文档

把 Markdown 技术文章转换成 70asunflower 风格 `.tex` 项目，适配 Overleaf 与本地 **XeLaTeX** 编译。

## 文件结构

```text
md-to-70asunflower-latex/
├── SKILL.md
├── assets/
│   ├── 70asunflower_blog_template.tex
│   ├── compile.bat / compile.sh / latexmkrc
├── references/
│   ├── conversion_rules.md       # 元素转换细则
│   ├── latex_escape_rules.md     # 特殊字符转义规则
│   ├── long_document_rules.md    # 长文档分Part/长表/分页
│   └── quality_check_rules.md    # 静态与编译核验完整指标
└── examples/
    ├── short_blog.md / long_manual.md / expected_project_structure.txt
```

## 输出项目结构

```text
project/
├── main.tex                     # 主文档（或文章名.tex）
├── source.md                    # 原始 Markdown 副本
├── compile.bat / compile.sh / latexmkrc   # 直接从 assets/ 复制
├── STATIC_CHECK_REPORT.txt      # 静态与编译核验报告
├── README.md                    # 顶部必须写明「目录为空 = 只编译了一遍，请编译两遍」
└── assets/                      # 图片等资源（可选）
```

## 转换流程（7 步）

1. **读取元信息**：优先级 `YAML frontmatter` → 首个 `#` 标题 → 开头 blockquote → 首段 → 默认（`author: 70asunflower`，`date: 当前年月`，`tags: 技术博客`）。
2. **选择模式**：
   - `short_blog`：`#` → `\section`，`##` → `\subsection`，`###` → `\subsubsection`。
   - `long_technical_manual`（长手册默认）：篇章/Chapter/Part → `partcard` 或 `\section`，往下依次映射 `\subsection` / `\subsubsection` / `\paragraph`，启用 `tabularx` / `longtable` / `ragged2e` / `xurl` / `needspace` / `fvextra` / `\sloppy`（详规见 `references/long_document_rules.md`）。
3. **跳过手写目录**：跳过 Markdown 的 `## 目录` 锚点列表，统一用单个 `\tableofcontents` 自动生成；**不要手写额外“目录”大标题**（防重复目录）。
4. **转换正文元素**：按 `references/conversion_rules.md` 映射到模板命令与环境（见下表）。
5. **执行转义与公式规范**：
   - 普通文本与表格转义 `_ % & # $ { } ~ ^ \`（代码块与公式块除外，详见 `references/latex_escape_rules.md`）。
   - **公式识别**：短 `text` 块无中文、含 `=`/`≈`/`≤`/`≥` 与数学运算（`^`/`×`/`/`/`round`/`clamp`）时转 `mathbox`；纯赋值配置（`lr = 0.001`）、伪代码（`y = f(x)`）或路径/命令行保留为 `codebox[Text]`，宁可漏转勿误转。
   - **数学变量下划线**：用 `\mathrm{identifier\_name}` 或 `x_{\mathrm{name}}`，**严禁 `\\_`**（`\\` 在数学模式会强制换行拆断变量名）。
6. **目录、编号与页眉规范**：
   - 默认 `\setcounter{tocdepth}{3}`、`\setcounter{secnumdepth}{0}`，配合普通标题 `\section{...}` / `\subsection{...}` / `\subsubsection{...}`（保留源文档自带编号、自动进目录并更新页眉，避免大量 `\section* + \addcontentsline`）；仅在用户要求自动编号时调回 `secnumdepth`。
   - 确需 `\section*` 时手动补 `\markboth{标题}{}`；页眉固定用 `\fancyhead[R]{\small\color{Primary}\leftmark}`，**禁用 `\thesection \leftmark`**（否则出现 `0 目录`）。
7. **结构与编译核验（必须执行）**：
   - 静态核验生成 `STATIC_CHECK_REPORT.txt`（覆盖环境配对、花括号平衡、残留围栏/锚点/乱码、单 `\tableofcontents`、`secnumdepth=0`、无 `\thesection` 页眉、无 `\\_` 公式、编译脚本齐全——完整指标见 `references/quality_check_rules.md`）。
   - 本地有 `xelatex` 时至少连续编译两遍，检查 `.toc` 非空且含 `\contentsline`、PDF 目录页有条目、无 `0 目录` 页眉与断裂公式；无 `xelatex` 时在报告中明确写 `compile_verification: skipped_no_xelatex`，不得宣称编译通过。

## 模板速查

- **命令**：`\keyword{}`（蓝粗关键词）、`\concept{}`（紫概念）、`\highlight{}`（橙底高亮）、`\codeinline{}`（行内代码）、`\dtype{}`（FP16/INT8）、`\method{}`（GPTQ/AWQ）。
- **环境**：`covercard`、`abstractcard`、`mathbox`、`codebox`（内用 `lstlisting`，禁 `verbatim`）、`tipbox`、`warnbox`、`quotebox`、`partcard`、`keypointsbox`、`interviewbox`。
- **字体族**：中文正文 Noto Serif CJK SC（回退 FandolSong），中文黑体 Noto Sans CJK SC（回退 FandolHei），西文 TeX Gyre Termes / Heros，代码 Latin Modern Mono。
- **封面布局**：`\sunflowerwatermark[100]{2.5}` 单独成行居中，下方依次分行放日期、作者、3–5 个标签，不挤在同一水平行。
- **结尾页脚**：只保留 `\textcolor{gray!60}{\small$\star$ 70asunflower \quad $\heartsuit$ 感谢阅读，欢迎交流}`，不加额外宣传语。

## 编译说明（铁律：至少编译两遍）

`\tableofcontents` 第一遍写 `.toc`（PDF 目录空白属正常），第二遍才渲染目录与页码。「目录空白 / 页码全 0」几乎全是只编了一遍所致。交付项目必带 `assets/` 中的 `compile.bat` / `compile.sh` / `latexmkrc`：

- **Overleaf**：Compiler 选 **XeLaTeX** → Recompile 两次（仍空则 Clear cached files 重编；超长文若超时改本地）。
- **Linux / macOS**：`bash compile.sh`（有 `latexmk` 用 `latexmk`，否则连跑 3 遍 `xelatex`）。
- **Windows / MiKTeX**：运行 `compile.bat`（便携版若不在 PATH，从 MiKTeX 控制台或 TeXworks 选 XeLaTeX 排版两次）。

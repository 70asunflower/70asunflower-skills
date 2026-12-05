---
name: layoutfix
description: 给已有 SVG/PDF 图做几何体检和人工微调——把「看着不对」变成可断言的清单，再让人拖两下修掉。当用户说"字压图、文字重叠、文字被挡住了、箭头没接上、标签没居中、超出画布、这张图看着别扭、帮我看看这张图有什么问题、交付前检查一遍、把某个元素挪一下、改图里的文字、文字换行、把箭头接到框上"时使用。适用于论文插图、架构图、流程图、幻灯片导出的 PDF 等任何矢量图；不适用于从零画图（那是 paper-figures 等绘图技能的事），也不适用于位图。
---

# layoutfix：矢量图的版面体检与微调

## 它解决什么

AI 画的示意图常见四类毛病：字压线、文字被盖住、箭头停在半空没接上、标签在框里没居中。
这些用截图看不出来（3px 的重叠在整图里几乎不可见），人也说不清差多少。

layoutfix 不算像素，算**几何**：直接读 SVG/PDF 的矢量数据，输出「哪两个元素、重叠几毫米、差在哪」。

```
$ python <本技能目录>/layoutfix.py check fig.svg
fig.svg  文字 19 · 形状 6 · 箭头 4
  ✗ 2 处错误 / 0 处警告
    ✗ [text_overlap] 文字重叠 17.6×0.8mm「3.3V CMOS」×「CAN0_DIN G39」   (t-cmos,t-can)
```

## 命令

工具位于本技能目录（各 runtime 的 `skills/layoutfix/`，junction 到主库 `layoutfix/`），**可在任意工作目录通过绝对路径直接调用**（无需先 `cd`）：

```bash
LF="python -B <本技能目录>/layoutfix.py"   # 本机装了 pymupdf 的 Python 3.10+

$LF check    fig.svg [fig2.svg | figs/] [--json] [--strict] [--preflight] [--width-mm 160]
$LF fix      fig.svg [--dry] [--json]                        # 一键应用确定性自动修复（如居中标签对齐）
$LF tune     fig.svg [--port 8770] [--idle-exit 15]          # 本地拖动界面（顶栏下拉切换同目录 svg）
$LF nudge    fig.svg --id text:4 --dy -4 [--expect "旧词"]   # 命令行位移（agent 用）
$LF set      fig.svg --id rect:1 width=300 height=90         # 命令行改属性（样式写内联 style，空值/null 删除）
$LF set-text fig.svg --id text:4 --text "第一行\n第二行" --expect "旧词"  # 命令行改文字与 tspan 换行
$LF order    fig.svg --id text:7 front [--expect "被遮盖"]   # 命令行调图层顺序（front/back/forward/backward）
$LF undo     fig.svg [-n 1] [--json]                         # 撤销最近 N 步改动（字节级还原）
$LF ops      fig.svg [--json]                                # 查看已落地的改动清单（支持全部 op 类型）
$LF clean    fig.svg [--json]                                # 清理清单：剔零位移、合并同元素连续碎片
$LF replay   new.svg old.svg.nudge.jsonl [--dry] [--json]    # 按内容锚点把旧清单套到重绘的新图上
$LF ls       fig.svg [--json]                                # 列出可拖元素（含 gid 与 locked 标记）
$LF layers   fig.svg [--json]                                # 图层结构报告（生成端自查）
$LF --version                                                # 查看版本号（v1.2.0）
```

依赖：Python 3.10+ 与 `pymupdf`。零前端依赖、无构建步骤。`check` 传入多个文件或目录时自动批量体检，`--strict` 只要任一文件含 error 即返回退出码 7。

> **`text:4` 是位置序号，不是身份证。** 图层置顶/上移会让全图编号前后移，
> 拿着旧编号改不会报错，只会静默改到另一行字上。规则：**动过图层就重新 `ls`**；
> 批量改动（`nudge` / `set` / `set-text` / `order`）每条都带 `--expect "目标里的几个字"`，
> 对不上它会拒绝并告诉你那个编号现在指着什么。界面没这个坑——`refresh()` 每次重新取带编号的副本。

## 检查项

| code | 含义 | 判据 |
|---|---|---|
| `text_overlap` | 文字两两重叠 | 重叠高度 > 字号 12%，且面积占比 > 4% |
| `text_occluded` | 文字被后画的不透明形状盖住 | 按绘制顺序（`seqno`）判断，覆盖 > 8%，同时回报文字与遮挡框 `eid`/`ffid` |
| `text_out_of_canvas` | 文字超出画布被裁掉 | 渲染后会**整段消失**，截图看不出来（支持非零 `viewBox` 原点与缩放归一化） |
| `text_line_collision` | 连线折线横穿文字 | 穿越文字核心区 > 0.4 × 字号（支持 `line`/`polyline`/`path` 的 `M/L/H/V/C/Q`） |
| `arrow_dangling` | 箭头只接上了一头 | 两端都不挨框 = 图例箭头，跳过；已支持 `transform="translate(...)"` 与 `<defs>` 跳过 |
| `arrow_penetrating` | 箭头穿入框体内部 | 端点深入实心框内部 > 1.8mm |
| `label_offcenter` | 居中标签偏离容器中心 | 偏差 > 1.2mm（兼容 CSS 类填色与内联 `style="text-anchor:middle"`，`fix` 与界面均支持一键居中） |
| `font_too_small` | 印刷字号过小（`--preflight`） | 折算成品物理字号 < 6.0pt（按视觉行去重） |

## 三条硬约定（改代码前必读）

1. **存盘只改目标元素，其余字节一个不动。** 字节级读写（`read_bytes`/`write_bytes`），
   属性名正则用 `(?<![\w:.-])`，否则 `\bwidth` 会命中 `stroke-width`。
2. **改文件 + 写清单两者一致。** 每次改动同时写 `<图>.nudge.jsonl`（含文本内容锚点 `label`），agent 读尾部几行就知道动了什么，重绘图后可用 `replay` 自动套回。
3. **撤销必须字节级还原。** `from` 存的是字符串形式的旧值（含 `null`），连续 undo/redo 后文件与原图逐字节相同。

样式类属性（字号/字体/填充/对齐/显隐 `visibility` 等）写内联 `style`——CSS 规则优先级高于呈现属性，
图里只要有 `<style>` 块用类定义了 `font-size`，写 `font-size="15"` 就是无效的。

## 界面只管版面

`tune` 打开的面板有：**位置、宽高、字号、对齐、图层（含隐藏/显示、组合/解组、原位再制）**，外加三件 Word 式的：
**图内文字编辑**（双击文字，直接在图上打字，浮层所见即所得）、**折行宽度**
（拖文字右下角手柄，文字按宽度实时重排——CJK 按字折、拉丁按词、超长 URL 硬切）
和**箭头端点**（选中线段出现两个圆点手柄，拖端点自动吸到框边/中心/格点，
悬空箭头一拖就接上）。多行都落在 tspan 上，行距沿用图里已有节奏。

颜色 / 字体 / 加粗**故意不给界面入口**——那是设计决定，归 agent。人在界面上调一个颜色，
就会和整张图的视觉体系脱节。`edit.py` 与 CLI `set` 照样支持这些属性，只是不暴露给人点。
增删元素也不做——内容结构归 agent，人在既有元素上调数值。

## 和其他技能的分工

- **从零画图** → `paper-figures`（论文数据图 / PPT / Origin）或 `visual-diagrams`（信息卡 / 示意图 / 架构图 / 工程框图）
- **画完检查版面** → 本技能 `check`（含目录批量门禁与 `fix` 一键居中）
- **要看渲染效果** → `paper-figures/scripts/preview.py`（SVG/PDF 直出 PNG）
  或 `snap`（HTML 海报、演示页）
- **只截违例区域**：`check --json` 里的 `region`（已统一为 `viewBox` 坐标）直接喂 `preview.py --clip`

## 文档与回归测试

- `README.md` — 用法、17 条实现坑、已知边界、谁决定什么
- `DESIGN.md` — 架构、模块契约、阈值、测试矩阵、扩展指南
- `tests/test_layoutfix.py` — 零依赖自动化回归套件（`python -B <本技能目录>/tests/test_layoutfix.py`）

改内部实现前读 `DESIGN.md`，改完必须跑通 `tests/test_layoutfix.py`；只调参或加检查项看 `README.md` 的坑列表。

# 关键图：从原文主源取图放进教程

## 放哪些图

- 每节 0–2 张、整篇 1–4 张：只放理解核心知识必需的图——架构框图、结构示意、时序/波形、状态机、关键曲线、版图。
- 不放：装饰性照片、整页截图、与正文无关的图、一句话就能说清的小图。
- 正文提到图时用原书图号（「如图 4-14 所示」）；核实记录写明收录了哪几张图（图号 + 教材页）。

## 从哪取图

- 只从主源取原图（PDF 或解析版裁图）；不凭记忆重画，不用 AI 生成图冒充原书图，不伪造图注。
- 取不到图（只有 ima/RAG 或纸质书）：正文写一行 `> 原书图 X-Y（p.N）：一句话内容（未收录插图）`，核实记录注明。
- 确实要自绘示意图：图注写「本篇自绘示意图（非原书图）」，核实记录说明；不能与原书图号混用。

`figures.py` 支持两种数据源（`book.json` 的 `pdf` / `pages_dir`，也可命令行 `--pdf` / `--pages-dir` 覆盖）：

```powershell
python "$S\figures.py" --work work --list 54 56                    # 列教材 p54–56 的图注候选
python "$S\figures.py" --work work --get "图\s*4-14" --key c04d1   # 裁出 → work/figures/c04d1_fig4-14.jpg
python "$S\figures.py" --work work --get "图 2-3" --page 30 --rect 80,180,540,420   # 手工框选（PDF pt）
python "$S\figures.py" --work work --upload work/figures/c04d1_fig4-14.jpg           # 上传到思源 assets
```

- 解析版（`pages_dir`，PaddleOCR-VL）：按 `figure_title` 块找最近的 `image`/`chart` 块，复制 `pages/pNNNN/imgs/` 里的裁图。
- 数字版 PDF（有文本层）：按图注文字定位 caption，把图注上方的图区（图片/矢量块并集）渲染成 PNG；`--rect` 单位为 PDF pt；加 `--pdf-pages` 时 `--page` / `--list` 的页码按 PDF 页算。
- 扫描版 PDF（无文本层）：`--list` 会提示没有文本层；改用 `pages_dir`，或用阅读器看准页后 `--page` + `--rect`（pt 坐标 = 像素 × 72 / dpi）。
- 裁完用 Read 打开图片看一遍：裁歪、缺字、太小 → 调 `--rect` 或 `--zoom` 重裁，直到完整可读。
- **多面板图**：解析版常把一张图拆成多个 `image`（以及 `table`）块，`--get` 只取最近的一块。补裁：从图注块沿 block_id 往回收集连续的 `image`/`chart`/`figure_title`（子标签 a)、b)…）块——遇长段 `text` 停，短标签文本别停；邻近 `table` 只在图注写明表格时才并入（否则会吞邻表）；把并集 bbox 按 `res.json` 的 width/height 换算 PDF pt，再 `page.get_pixmap(clip=…, matrix=2.4)` 渲染，最后用缩略总览图对一遍全表。
- 附录图号带字母（`Fig. A.1`）：`--get` 正则写 `Fig\.\s*A\.1(?!\d)`；末尾 `(?!\d)` 防 `14.1` 撞 `14.10`。

## 写进 markdown

```markdown
![图 4-14 闪存存储单元的结构（教材 p54）](figures/c04d1_fig4-14.jpg)
```

- 图片独占一行，前后空行，放在引用它的段落之后（通常在 `### 核心知识` 对应要点下面）。
- 方括号里的 alt 必须写成 `图 X-Y 原书图注（教材 p.N）`——思源会把 alt 显示为图下方的图注。
- 路径写相对 `work/` 的 `figures/<key>_figX-Y.png`；`push.py` 推送新篇时自动上传到思源 assets 并改写为 `assets/…`，不要手写 `assets/…`（那是上传后的样子）。
- 一张图只放一次；同一图号被多篇引用时写「见图 X-Y（见 X.Y-X.Z 篇）」，不重复贴图。

## 给已有文档补图（块级，不整篇重写）

1. 先 `exportMdContent` / `getChildBlocks` 读现场，确认插入位置那一块的 id，以及文档里是否已有这张图。
2. `figures.py --upload <图片>` 上传，得到 `assets/…` 链接。
3. `insertBlock`（`nextID` = 引用段之后那一块的 id，`dataType: "markdown"`）插入 `![图 X-Y …](assets/…)`，独占一块；插完 `getChildBlocks` 回读确认块序与图注。
4. 只做这一块的插入，不整篇重写（见 `siyuan-kernel-ops` §0 铁律）。
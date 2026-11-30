---
name: paper-slides
description: "国际学术会议（IEEE/ACM/CCF/顶刊）汇报 PPT 与逐词讲稿端到端技能：事实闭环零脑补、去 AI 蓝绿配色、粗体标签+3-7 词结论、大会级大字号、满版网格卡片、python-pptx 生成、PowerPoint COM 无头质检渲染、编辑器往返改稿（file_id/样式重置/宽度预算）、notes 与 HTML 提词器双向同步、字数时长记账、A4 打印 PDF。Triggers: 会议汇报, 会议PPT, 学术PPT, 论文PPT, 答辩PPT, 做汇报PPT, 改PPT, 讲稿, 提词器, conference slides, oral presentation."
metadata:
  version: "1.3.0"
  last_updated: "2026-11-30"
  status: active
  related_skills:
    - paper
    - paper-figures
    - paper-review
    - visual-diagrams
---

# paper-slides — 国际学术会议汇报 PPT 与逐词讲稿制作

各类国际高水平会议（IEEE、ACM、USENIX、CCF）及期刊口头汇报的幻灯片、逐词讲稿、提词器与打印稿。
论文系列：读 `paper-reading` → 写 `paper` → 图 `paper-figures` → 审 `paper-review` → 汇报 `paper-slides`（本技能）。

---

## 一、七大底层铁律

### 1.1 事实闭环与零脑补
- 背景、星座名、任务代号、发射日程、合作机构、基金编号，**只能来自论文原文或用户提供的材料**，禁止用预训练记忆补全。
- 原文只写 "future in-orbit validation"，幻灯片只能写 In-Orbit Flight Demonstration，不得冠以具体卫星名或计划代号。
- 未在论文署名或致谢出现的合作方、发射场、载荷，一律不写。
- 拿不准的数字标「待核实」，不要四舍五入后当原始值用。

### 1.2 反 AI 配色
一条铁律：**纯白底 + 牛津深蓝 + 炭黑/石板灰，零渐变、零荧光、零暗黑风**。具体色值只在 §二 维护，别处不再重复。

### 1.3 极端文字压缩
- 正文要点只写 `• 粗体标签: 3~7 词结论`，不出现超过一行的叙述句。
- 因果链、实验细节、审稿人可能追问的辩护，全部放进 speaker notes 与讲稿。
- **同组并列短标签必须同构**：要么统一「修饰语 + 名词」（`Independent, complete reset path` / `Radiation-hardened design`），要么统一动词句（`Add … / Harden … / Use …`）；不要混用「一个设计、一个过程、一类器件」三种层级。

### 1.4 大会级大字号
- 主标题 `20~22pt` 粗体，一行；卡片标题 `13~14pt` 粗体；正文 `12~14pt`。
- 指标大数 `18~32pt` + `10pt` 说明；表头 `10.5~11pt`，数据行 `9.5~10pt`。
- 卡片内短标签 `16~18pt`：配 `70px` 高文本框时**最多 2 行**，超过就换词或降字号。

### 1.5 满版网格与学术图标
- 16:9（`13.333"×7.50"`）；顶部指标徽章栏 → 中部双/三栏卡片 → 底部结论条，不留空洞。
- 卡片底色 `#F8FAFC` + `0.75pt #CBD5E1` 细边；每块配 0.32~0.38" 单色学术图标。

### 1.6 语速对齐的逐词讲稿
- **按实测语速记账，不用母语速率估非母语报告**：非母语技术报告实测约 `100~110 词/分钟`（母语才 125~135）。
- 换算：`词数 ÷ 语速 × 60 = 秒`。示例：`45 秒槽位 ≈ 78 词`；`8 分钟 ≈ 800±40 词`。
- 交付三件套：PPTX speaker notes（含页标题/时间/词数/`[Transition]`）、单文件 HTML 提词器（计时器 + 可编辑）、可打印 PDF。

### 1.7 封面规范
- 纯白底、零装饰；双翼机构 Logo **严格底边对齐**（宽高比不同时按基线逆推 `top`，§3.6）。
- 主标题水平居中、`40~44pt` 粗体，垂直 50~55% 黄金带；不加色块衬底/描边/发光。
- 底部一行极简落款（会议、日期、汇报人），`16~18pt` 弱化灰。

---

## 二、配色与字号速查

```python
BG_CANVAS        = RGBColor(255, 255, 255)   # #FFFFFF 纯白底
CARD_BG          = RGBColor(248, 250, 252)   # #F8FAFC 卡片
CARD_BG_WHITE    = RGBColor(255, 255, 255)   # #FFFFFF 子卡片
ROW_ALT_BG       = RGBColor(241, 245, 249)   # #F1F5F9 表格斑马纹
CARD_BORDER      = RGBColor(203, 213, 225)   # #CBD5E1 0.75pt 细边
COLOR_TITLE      = RGBColor(12, 35, 64)      # #0C2340 牛津深蓝
COLOR_TEXT_BOLD  = RGBColor(17, 24, 39)      # #111827 炭黑
COLOR_TEXT_BODY  = RGBColor(55, 65, 81)      # #374151 石板灰
COLOR_TEXT_MUTED = RGBColor(75, 85, 99)      # #4B5563 弱化说明
COLOR_FOOTER     = RGBColor(107, 114, 128)   # #6B7280 页脚
COLOR_FAIL_RED   = RGBColor(153, 27, 27)     # #991B1B 失效/死锁（克制使用）
COLOR_WARN_OCHRE = RGBColor(180, 83, 9)      # #B45309 前兆突变
```

| 位置 | 字号 | 备注 |
|---|---|---|
| 主标题 | 20~22pt | 粗体、一行 |
| 卡片标题 | 13~14pt | 粗体 |
| 正文要点 | 12~14pt | 一行一条 |
| 卡片短标签 | 16~18pt | 最多 2 行（70px 框） |
| 指标大数 | 18~32pt | 配 10pt 说明 |
| 表头 / 数据 | 10.5~11 / 9.5~10pt | 内边距必须收紧 |
| 页脚 / 页码 | 9~10pt | `#6B7280` |

---

## 三、生成与修改

### 3.1 表格高度溢出
PowerPoint 单元格默认上下内边距 `0.05"`，多行表会向下压盖图表。必须显式收紧：
```python
tf_c.margin_top = Inches(0.01); tf_c.margin_bottom = Inches(0.01)
tf_c.margin_left = Inches(0.03); tf_c.margin_right = Inches(0.03)
```

### 3.2 Caption 折行压页脚
说明文字用图表自身宽度（如 `4.3"`）时，超过约 45 字符会折两行并穿过页脚线。放宽并关掉自动换行：
```python
c_w = max(width, 4.8); c_l = left - (c_w - width) / 2
cap = slide.shapes.add_textbox(Inches(c_l), Inches(top + height + 0.04), Inches(c_w), Inches(0.25))
cap.text_frame.word_wrap = False
cap.text_frame.paragraphs[0].font.size = Pt(8.5) if len(text) > 45 else Pt(9.5)
```

### 3.3 改既有 deck：`scripts/deck.py`
手动敲 editor 命令容易出错，四条规则已经封进脚本（`page` 从 0 起，对用户说「第 10 页」要减 1）：
```bash
python scripts/deck.py id    --pptx DECK.pptx            # 现查 file_id，失效会自动重开
python scripts/deck.py check --pptx DECK.pptx            # 页数 / 未保存 / 每页形状数
python scripts/deck.py dump  --pptx DECK.pptx --page 9   # 形状 id、坐标、文本（读回校验）
python scripts/deck.py notes --pptx DECK.pptx --page 9   # notes 逐行带行号
python scripts/deck.py set   --pptx DECK.pptx --page 9 --shape 000187 --text "New label"
python scripts/deck.py width --text "Independent, complete reset path" --px 215 --size 18
```
- `set` 自动沿用原 run 样式（`slide_set_text` 会清字号/粗体/颜色，脚本改用 `slide_set_text_property` 补回）、读回比对、存盘；超 2 行会由 `width` 提前拦下（退出码 2）。
- `width` 用 Helvetica 度量（Arial 兼容）算折行，不需要 PIL/Chrome，与实测宽度一致（140/211px）。
- 仍然要守两条：**先备份** `cp -p deck.pptx deck.pptx.bak_YYYYMMDD_HHMM`；`file_id` 报 `page_index N out of range [0, 0)` 时是旧 id 失效，别改参数硬试。

### 3.4 改一页要同步的六处
1. 页内面板/卡片标题是否还概括得住新内容（内容一变，标题常常就过期：架构图换成三条措施后仍叫 "…Out-of-Band Supervisor" 就是错的）。
2. speaker notes 正文与该页 `~N words`。
3. HTML 提词器对应 `script-en` 段落 + 中文段 + 提示。
4. 页脚标签 `SLIDE [nn / 总页数]`，以及 HTML `figcaption` 的 `Slide n / N`、正文「N 页」。
5. 时间/词数表（单页 + 合计 + 表头「全文约 N 词」）。
6. 讲稿是否覆盖了页面**所有**并列项（原稿只讲 3 条措施中的 1 条 → 听众会等后两条）。

新增页优先复用文件末尾已有的空白页，不要插页——插入会打乱既有页码与 HTML 映射。

### 3.5 COM 无头导出 PNG
```powershell
Stop-Process -Name POWERPNT -Force -ErrorAction SilentlyContinue
$pp = New-Object -ComObject PowerPoint.Application
$pres = $pp.Presentations.Open($path, msoTrue, msoFalse, msoFalse)   # ReadOnly
for ($i=1; $i -le $pres.Slides.Count; $i++) {
  $pres.Slides.Item($i).Export("$out\slide-{0:D2}.png" -f $i, "PNG", 1280, 720)
}
$pres.Close(); $pp.Quit()
Stop-Process -Name POWERPNT -Force -ErrorAction SilentlyContinue
```
导出后回填 HTML：base64 内嵌 → 解码后与 PNG 比 md5，逐张确认，别只看文件大小。

### 3.6 异构 Logo 底边对齐
```python
target_bottom = Inches(3.0)   # 统一基线
logo_l = slide.shapes.add_picture(p_left,  Inches(0.6), target_bottom - h_l, width=w_l, height=h_l)
logo_r = slide.shapes.add_picture(p_right, Inches(13.333 - 0.6) - w_r, target_bottom - h_r, width=w_r, height=h_r)
```

---

## 四、讲稿、提词器与导出

### 4.1 讲稿写法
- **数字全部写成英文读法**（`six point two eight watts`、`forty-eight mega-electron-volts`），不留阿拉伯数字；单位读全称，不用 `M-E-V`、`GFLOPS` 这类逐字母写法。
- 一句一意，长句拆短；每页词数 ≤ 槽位秒数 ÷ 60 × 语速。
- 讲稿可以比幻灯片多信息，但不能多**结论**：幻灯片没画的结论，讲稿里也不许出现。
- 论文只论证了其中一条时，讲稿要点明（`Only the first is proven here.`），别把通用建议说成实验结论。

### 4.2 notes ↔ HTML 双向同步
哪边是源，先判断再动手：
- 用户在 PowerPoint 里改过 notes → **notes 为准**，把正文段落写回 HTML。
- 只搬正文：跳过 `[SLIDE …]`、`[时间 | 时长 | ~N words]`、`[Transition]`、`[Q&A PREP]` 段。
- **断句不要照搬**：`there will be a seconds of warning`、`...replacing is needed .` 这类半句，补全后必须逐条列出 before/after 让用户确认。
- Q&A 先逐条比对，多数情况下无需改动，别顺手重写。
- 同步完整页后要复核：页数、图注、词数表、中文段是否还自洽。

### 4.3 字数与时长记账
- 任何一处改稿都要重算：单页词数 → 合计 → 表头「全文约 N 词」→ 时间表 → notes 的 `~N words` → 换算分钟数。
- 词数规则固定：`[A-Za-z0-9]+(['-][A-Za-z0-9]+)*`，连字符词算一个。
- 数字与旧文案冲突时（讲稿 `six point two` vs 图与 Q&A `6.28`），**以原始测量值为准并全局统一**，不要只改一处留下两个版本。

### 4.4 HTML → A4 打印 PDF
Playwright + 本机 Chrome：`page.pdf({format:'A4', printBackground:true, displayHeaderFooter:true})`，先注入 `@page` 边距与打印字号，隐藏计时条/导航/编辑条。
**关键坑**：只给容器写 `break-inside: avoid` 无效，16:9 截图仍会被页底切开，必须追加
```css
img, figure, .slide-figure { break-inside: avoid !important; page-break-inside: avoid !important; }
h3 { break-after: avoid !important; }
```
导出后抽查首页、中间页、末页，确认无切图、无重叠，并核对页脚 `页码/总页数`。

---

## 五、10~12 页学术会议范式（8~12 分钟）

- **1 Title**：题名 + 双翼 Logo 底对齐 + 汇报人/日期；不放假 3D/星空图。
- **2 Background**：应用场景 → 算力/带宽矛盾 → 本文问题。
- **3 Research Gap**：已有工作局限 vs 本文突破，3 个研究问题。
- **4 Hardware & Beam**：器件爆炸图 + 粒子输运（如 NIST PSTAR）表/曲线。
- **5 Facility & Telemetry**：束流参数、遥测拓扑、现场照片。
- **6 Timeline**：功率曲线 + 级联失效时序表。
- **7 Signatures**：母线稳定性、异常平台、物理边界约束条。
- **8 Elimination**：自顶向下排除树 + 法医矩阵。
- **9 Mechanism**：拓扑图 + 4 步死锁循环 + 判据。
- **10 Hardening**：失败教训 → 3 条并列加固措施（标签同构，§1.3）。
- **11 Summary**：3~4 项贡献 + 原文提到的 future work（不得虚构）。
- **12 Conclusion / Thank you**：结论卡 + 资助 + Q&A 引导；单独成页时前面正文页收束，不重复 Thank you。

---

## 六、交付自检

- [ ] 事实闭环：无脑补星座、计划代号、课题编号、未提及合作方。
- [ ] 配色纯净：白底 + 深蓝 + 灰，无青蓝/荧光/渐变/暗黑。
- [ ] 文字极简：每条一行；并列短标签同构；面板标题与内容匹配。
- [ ] 字号达标：正文 ≥12pt，标题 ≥20pt，卡片标签 2 行内。
- [ ] 无重叠：表格不压图，Caption 不压页脚。
- [ ] 页码一致：页脚 `nn / N`、图注 `Slide n / N`、正文「N 页」三处一致。
- [ ] 讲稿闭环：覆盖页面每个并列项；数字全英文读法；词数表与正文一致。
- [ ] notes / HTML / PDF 三份同源，改完都重算过词数。
- [ ] 全量 PNG 渲染逐页核对；打印 PDF 抽查无切图。
- [ ] 交付前留 `.bak_时间戳` 备份，并报告改了哪些页、哪些数字。

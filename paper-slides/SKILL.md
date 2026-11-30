---
name: paper-slides
description: "国际学术会议（IEEE/ACM/CCF/顶刊）汇报 PPT 与逐词讲稿端到端技能：事实闭环零脑补、白底深蓝反 AI 视觉、内容页零装饰图标、结论加因果的页面语言、大会级大字号、python-pptx 生成、COM 无头渲染质检、既有 deck 安全改稿（样式继承、表格、坐标容差、锁文件）、notes 与 HTML 提词器双向同步、数字读音化、字数时长记账、A4 打印 PDF。Triggers: 会议汇报, 会议PPT, 学术PPT, 论文PPT, 答辩PPT, 做汇报PPT, 改PPT, 讲稿, 提词器, conference slides, oral presentation."
metadata:
  version: "1.4.0"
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

## 一、八条底层铁律

### 1.1 事实闭环与零脑补
- 背景、星座名、任务代号、发射日程、合作机构、基金编号，**只能来自论文原文或用户提供的材料**，禁止用预训练记忆补全。
- 陈述分三档：论文声称 / 合理推断 / 计划与愿景。**正文只讲第一档**；推断须标明 `we infer`；计划只能进 future work，且必须有原文依据。
- 原文只写 "future in-orbit validation"，幻灯片只能写 In-Orbit Flight Demonstration，不得冠以具体卫星名或计划代号。
- 未在论文署名或致谢出现的合作方、发射场、载荷，一律不写。
- 拿不准的数字标「待核实」，不要四舍五入后当原始值用。
- 完稿后对 PPT、Markdown、HTML 三份产物做**反向检索**：论文未出现的轮次、阈值、温度、飞行计划、机构名，命中即删（典型：`15 runs`、`500 ms`、`<54°C`、天算飞行）。

### 1.2 反 AI 视觉
- 一条铁律：**纯白底 + 牛津深蓝 + 炭黑/石板灰，零渐变、零荧光、零暗黑风**。具体色值只在 §二 维护。
- **内容页零装饰图标**：面板标题、列表行、统计卡、步骤卡、架构框、联系块都不配图标。图标是「AI 味」的第一来源。
- 封面最多保留 3 个参数图标；参数卡一旦删除，图标一起删，不留孤图。
- 删图标后把被占位的文字左移到卡片内边距，补齐空洞；同时检查页内左对齐是否被带偏。

### 1.3 压缩 ≠ 删信息：两种页面语言
- **解释页**（背景、机理、时间线）：每页一条结论 + 1~2 句因果支撑，短句但完整，不堆标签。
- **并列页**（措施、贡献、参数）：`粗体标签: 3~7 词`，同组必须同构——统一「修饰语 + 名词」或统一动词句，不混层级。
- 用户说「字太多」：先删重复、修饰和可推断内容，**不删因果**；用户接着说「把论文讲清楚」：把因果补回正文，细节移入 notes。禁止机械截短成电报体。
- 因果链、实验细节、审稿人可能追问的辩护，全部放进 speaker notes 与讲稿。

### 1.4 大会级大字号
- 主标题 `20~22pt` 粗体，一行；卡片标题 `13~14pt` 粗体；正文 `12~14pt`。
- 指标大数 `18~32pt` + `10pt` 说明；表头 `10.5~11pt`，数据行 `9.5~10pt`。
- 卡片内短标签 `16~18pt`：配 `70px` 高文本框时**最多 2 行**，超过就换词或降字号。
- 留白页批量放大正文（如 12→14pt、14→16pt）时，**排除图示标注与结论框**：标尺等图示注记固定 10pt，结论框单独设 13pt，否则一起放大就横向溢出。

### 1.5 满版网格
- 16:9（`13.333"×7.50"`）；顶部指标徽章栏 → 中部双/三栏卡片 → 底部结论条，不留空洞。
- 卡片底色 `#F8FAFC` + `0.75pt #CBD5E1` 细边。
- 层次靠字号、留白、分隔线与数字排版建立；**不靠图标和装饰**。留白多的页优先放大正文，而不是加图标。

### 1.6 语速对齐的逐词讲稿
- **按实测语速记账**：非母语技术报告 `90~110 词/分钟`；本用户偏慢，约 `95~105`。先让讲者读 1 分钟样本再定。
- 换算：`词数 ÷ 语速 × 60 = 秒`。示例：`45 秒槽位 ≈ 70~80 词`；`8 分钟 ≈ 760~840 词`。
- **数字读音化会让词数上涨约 10~15%**，改完必须重算整张时间表。
- 交付三件套：PPTX speaker notes（含页标题/时间/词数/`[Transition]`）、单文件 HTML 提词器（计时器 + 可编辑）、可打印 PDF。

### 1.7 封面规范
- 纯白底、零装饰；双翼机构 Logo **严格底边对齐**（宽高比不同时按基线逆推 `top`，§3.7）。
- 主标题水平居中、`40~44pt` 粗体，垂直 50~55% 黄金带；不加色块衬底/描边/发光。
- 内容只保留：标题 + 一句研究范围（不含数字）+ 一句核心贡献 + 作者/单位。**不列试验参数卡、不放算力指标**。
- 贡献句可用两段式：`This is a report of …` + 加粗 `Hardening lesson: …`；两段都居中，第二段不要以小写词起行。
- 页脚只放会议名 + **完整论文标题**；是否保留作者署名由用户决定，不默认截短大写简称。

### 1.8 贡献页
- 总结页的贡献必须对应论文声明的贡献（如系统级表征、新失效模式、跨层归因、加固要求），**不是试验参数**（`4 nm`、`1–3 年`、`6.28 W`）。
- 参数只作为 13pt 说明或证据，放在贡献卡下方，不占标题位。
- 四项贡献可用整页 2×2 大卡；说明控制在 2 行内，贴底就降字号或删字。
- future work 只写论文原文提到的内容，不虚构飞行、探测或合作计划。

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
| 图示标注 | 10pt | 固定，不随正文批量放大 |
| 页脚 / 页码 | 9~10pt | `#6B7280` |

---

## 三、生成与修改

### 3.1 表格
PowerPoint 单元格默认上下内边距 `0.05"`，多行表会向下压盖图表。必须显式收紧，并复算列宽：
```python
tf_c.margin_top = Inches(0.01); tf_c.margin_bottom = Inches(0.01)
tf_c.margin_left = Inches(0.03); tf_c.margin_right = Inches(0.03)
```
- **不要用 `cell.text = ...` 改单元格**：它会重置字号与行高，把表格撑爆并压到图上。只改 run 文本，保留原字号与行高。
- 改完列宽后按内容重分配（如 `128/70/136/170 px`），表头被挤成两行就再加宽该列，最后用 COM 导出确认。

### 3.2 Caption 折行压页脚
说明文字用图表自身宽度（如 `4.3"`）时，超过约 45 字符会折两行并穿过页脚线。放宽并关掉自动换行：
```python
c_w = max(width, 4.8); c_l = left - (c_w - width) / 2
cap = slide.shapes.add_textbox(Inches(c_l), Inches(top + height + 0.04), Inches(c_w), Inches(0.25))
cap.text_frame.word_wrap = False
cap.text_frame.paragraphs[0].font.size = Pt(8.5) if len(text) > 45 else Pt(9.5)
```

### 3.3 小样先行与批量改造
改既有 deck 先在第 2 页做单页小样，读回 run 的字号/加粗/颜色确认样式继承，再批量。批量阶段的六个坑：
- **文本匹配不到**：先 `dump` 出实际文本；文本含换行或 run 被拆分时，字面量替换必然漏。
- **坐标匹配不到**：96 DPI 取整（如 `76.8 px`），严格相等会漏；用 `±2 px` 容差 + 排序。圆角卡片常带空文本框，不能只按文本找形状。
- **布局被批量移动弄乱**：清空该区域重建（如 2×2 卡片），不要在错位上继续打补丁。
- **notes 局部替换会坏**：曾把备注改成乱码、丢数字（`0.053 W/min`、`742.6/745.0 mA`）。备注按整页重写，改完读回。
- **文件被 PowerPoint 占用**：存在 `~$` 锁或保存被拒时不要强写；等用户关闭或等 COM 收尾后重试。
- **控制台乱码**：GBK 终端把破折号显示成乱码不代表文件损坏；导出 UTF-8 文本核对实际内容。

### 3.4 改既有 deck：`scripts/deck.py`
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

### 3.5 改一页要同步的八处
1. 页内面板/卡片标题是否还概括得住新内容（内容一变，标题常常就过期：架构图换成三条措施后仍叫 "…Out-of-Band Supervisor" 就是错的）。
2. speaker notes 正文与该页 `~N words`。
3. HTML 提词器对应 `script-en` 段落 + 中文段 + 提示。
4. HTML 的「本页画面」：页面改了而 HTML 只更新口播，提词器就会与画面脱节。
5. 页脚标签 `SLIDE [nn / 总页数]`，以及 HTML `figcaption` 的 `Slide n / N`、正文「N 页」。
6. 时间/词数表（单页 + 合计 + 表头「全文约 N 词」）。
7. 讲稿是否覆盖了页面**所有**并列项（原稿只讲 3 条措施中的 1 条 → 听众会等后两条）。
8. 改到数字时，同步发音表与关键数字核对表（见 §4.1、§5 讲稿结构）。

批量改完做一次**断言检索**：论文未出现的词应为 0，旧页数/旧词数/旧结论也应搜不到。

### 3.6 合并与删页
- 合并两页：保留信息更全的一页，把被删页的有用内容改成底部横条或整页 2×2 卡片；删页后同步页脚计数、HTML 页数、`figcaption`、时间表与讲稿页面标题。
- 新增页优先复用文件末尾已有的空白页，不要插页——插入会打乱既有页码与 HTML 映射。

### 3.7 COM 无头导出 PNG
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

### 3.8 异构 Logo 底边对齐
```python
target_bottom = Inches(3.0)   # 统一基线
logo_l = slide.shapes.add_picture(p_left,  Inches(0.6), target_bottom - h_l, width=w_l, height=h_l)
logo_r = slide.shapes.add_picture(p_right, Inches(13.333 - 0.6) - w_r, target_bottom - h_r, width=w_r, height=h_r)
```

---

## 四、讲稿、提词器与导出

### 4.1 讲稿写法
- **数字写成可照读形式**：科学计数法、长数字、单位缩写、变量名全部读音化（`1×10⁷` → `one times ten to the seventh`，`534 s` → `five hundred thirty-four seconds`）；简单的小数/整数（`6.28 W`、`28 V`、`2.4 s`）可保留数字。
- **缩写按字母读就用连字符**：`S-E-F-I`、`P-M-I-C`、`M-E-V`；有通行读音就用通行的（`COTS` → `cots`）；普通单位读全称（`watts`、`volts`、`seconds`）。不要写 `GFLOPS` 这类无法照读的紧凑形式，写 `gigaflops`。
- **读音化禁止四舍五入**：`1471.8 mA` 读 `one thousand four hundred seventy-one point eight`，不是 `…seventy-two`；数值以论文原始测量为准，全局只留一个版本。
- **生僻词换口语**：`phenomenology` → `what we observed`，`forensics` → `ruling out causes`，`sequencer` → `power-control chip`，`decoupling` → `capacitors`，`avionics` → `satellite electronics`，`in-band/out-of-band` → `inside the module` / `independent supervisor`。
- 一句一意，长句拆短；每页词数 ≤ 槽位秒数 ÷ 60 × 语速。
- 讲稿可以比幻灯片多信息，但不能多**结论**：幻灯片没画的结论，讲稿里也不许出现。
- 论文只论证了其中一条时，讲稿要点明（`Only the first is proven here.`），别把通用建议说成实验结论。

### 4.2 notes ↔ HTML 双向同步
哪边是源，先判断再动手：
- 用户在 PowerPoint 里改过 notes → **notes 为准**，把正文段落写回 HTML。
- 只搬正文：跳过 `[SLIDE …]`、`[时间 | 时长 | ~N words]`、`[Transition]`、`[Q&A PREP]` 段。
- **断句不要照搬**：`there will be a seconds of warning`、`...replacing is needed .` 这类半句，补全后必须逐条列出 before/after 让用户确认。
- Q&A 先逐条比对，多数情况下无需改动，别顺手重写。
- 「本页画面」也要同步：它记录该页实际可见的要点，PPT 改了而它没改，提词器就会误导。
- 同步完整页后要复核：页数、图注、词数表、中文段是否还自洽。

### 4.3 单文件 HTML 提词器
- 每页导出 PNG 以 base64 内嵌（11 页约 2.1 MB），单文件可移动/分享；每页标题加锚点，顶部放 1..N 快速跳转条。
- 英文讲稿段落设为 `contenteditable`，编辑时显示边框；输入尝试存 `localStorage`，并提供「导出修改后的 HTML」「清除本机修改」按钮——自动保存不可靠时，导出是兜底。
- 在英文段落里按空格不应触发计时器快捷键（先判断事件目标是否可编辑）。
- 每页附「本页画面」段与中文对照；提词器不渲染幻灯片版式，版式以 PPTX 为准，但内容必须与 PPT 一致。

### 4.4 字数与时长记账
- 任何一处改稿都要重算：单页词数 → 合计 → 表头「全文约 N 词」→ 时间表 → notes 的 `~N words` → 换算分钟数。
- 词数规则固定：`[A-Za-z0-9]+(['-][A-Za-z0-9]+)*`，连字符词算一个。
- **数字读音化后词数会上涨**（约 10~15%），必须重算；按实测语速重排每页秒数。
- 时间表每页写「这一页只讲一件事」，并给**控时点**（如 `07:10 必须进入总结页`）与落后/超前时的删减顺序。
- 数字与旧文案冲突时（讲稿 `six point two` vs 图与 Q&A `6.28`），**以原始测量值为准并全局统一**，不要只改一处留下两个版本。

### 4.5 HTML → A4 打印 PDF
Playwright + 本机 Chrome：`page.pdf({format:'A4', printBackground:true, displayHeaderFooter:true})`，先注入 `@page` 边距与打印字号，隐藏计时条/导航/编辑条。
**关键坑**：只给容器写 `break-inside: avoid` 无效，16:9 截图仍会被页底切开，必须追加
```css
img, figure, .slide-figure { break-inside: avoid !important; page-break-inside: avoid !important; }
h3 { break-after: avoid !important; }
```
导出后抽查首页、中间页、末页，确认无切图、无重叠，并核对页脚 `页码/总页数`。

---

## 五、10~12 页学术会议范式（8~12 分钟）

- **1 Title**：题名 + 双翼 Logo 底对齐 + 一句研究范围 + 一句核心贡献 + 汇报人/日期；不列参数卡，不放假 3D/星空图。
- **2 Background**：应用场景 → 算力/带宽矛盾 → 本文问题。
- **3 Research Gap**：已有工作局限 vs 本文突破，3 个研究问题（建议按「容差 / 失效路径 / 可恢复性」组织）。
- **4 Hardware & Beam**：器件爆炸图 + 粒子输运（如 NIST PSTAR）表/曲线；口播讲「性能强 → 集成度高 → 辐射下故障点更多」，不逐项念规格。
- **5 Facility & Telemetry**：束流参数、遥测拓扑、现场照片。
- **6 Timeline**：功率曲线 + 级联失效时序表。
- **7 Signatures**：母线稳定性、异常平台、物理边界约束条。
- **8 Elimination**：自顶向下排除树 + 法医矩阵。
- **9 Mechanism**：拓扑图 + 4 步死锁循环 + 判据；末尾加一句架构结论（如「这不是计算崩溃，而是供电/复位架构失效」），把器件事件提升为航电结论。
- **10 Hardening**：失败教训 → 3 条并列加固措施（标签同构，§1.3）。
- **11 Summary**：整页 2×2 四条论文贡献 + 原文提到的 future work（不得虚构）；参数只作 13pt 证据说明。
- **12 Conclusion / Thank you**：结论卡 + 资助 + Q&A 引导；单独成页时前面正文页收束，不重复 Thank you。

讲稿结构建议：时间分配表（页/内容/起止/时长/词数/「这一页只讲一件事」）→ 逐页英文口语稿 + 中文对照 + 提示 → 2 分钟问答预案（8 条左右）→ 控时应急 → 发音与术语表 → 关键数字核对表。

---

## 六、交付自检

- [ ] 事实闭环：无脑补星座、计划代号、课题编号、未提及合作方；论文未出现的轮次/阈值/温度/飞行计划检索为 0。
- [ ] 视觉纯净：白底 + 深蓝 + 灰，无青蓝/荧光/渐变/暗黑；**内容页零装饰图标，封面无参数卡**。
- [ ] 文字得当：解释页一条结论 + 因果支撑，并列页标签同构；没有机械截短成电报体。
- [ ] 字号达标：正文 ≥12pt，标题 ≥20pt，卡片标签 2 行内；批量放大未带跑图示标注。
- [ ] 无重叠：表格不压图，Caption 不压页脚；表格未被 `cell.text` 重置撑爆。
- [ ] 贡献页：四条贡献对应论文贡献，试验参数只作证据；future work 全部有原文依据。
- [ ] 页码一致：页脚 `nn / N`、图注 `Slide n / N`、正文「N 页」三处一致。
- [ ] 讲稿闭环：覆盖页面每个并列项；数字全读音化且无四舍五入；词数表与正文一致。
- [ ] 提词器：每页嵌图、英文可编辑、可导出、本页画面与 PPT 一致。
- [ ] notes / HTML / PDF 三份同源，改完都重算过词数。
- [ ] 全量 PNG 渲染逐页核对；打印 PDF 抽查无切图。
- [ ] 交付前留 `.bak_时间戳` 备份，并报告改了哪些页、哪些数字。

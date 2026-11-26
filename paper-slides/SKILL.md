---
name: paper-slides
description: "国际学术会议（IEEE/ACM/CCF/顶刊）汇报 PPT 与逐词讲稿端到端制作技能：严格事实闭环（零脑补星座/发射计划/未提及实体）、去 AI 蓝绿配色（牛津深蓝+纯白+炭黑+石板灰）、极端文字提炼（粗体标签+3-7词结论）、大会级大字号（正文12-14pt）、满版网格卡片与单色学术图标、python-pptx 参数化生成、PowerPoint COM 无头全量高清质检渲染、精准对齐时长的逐词讲稿与交互式 HTML 提词器。Triggers: 会议汇报, 会议PPT, 学术PPT, 论文PPT, 答辩PPT, 做汇报PPT, conference slides, presentation deck, oral presentation, 8分钟汇报."
metadata:
  version: "1.2.0"
  last_updated: "2026-11-26"
  status: active
  related_skills:
    - paper
    - paper-figures
    - paper-review
    - visual-diagrams
---

# paper-slides — 国际学术会议汇报 PPT 与逐词讲稿制作

本技能适用于各类国际高水平学术会议（IEEE、ACM、USENIX、CCF 等）及学术期刊口头汇报的 PPT 演示文稿生成与英文/中文演讲讲稿撰写。

论文系列：读 `paper-reading` → 写 `paper` → 图 `paper-figures` → 审 `paper-review` → 汇报 `paper-slides`（本技能）。

---

## 一、七大底层铁律（Core Iron Rules）

### 1.1 事实闭环与零脑补铁律（Zero Fabrication & Strict Grounding）
- **事实边界绝对封闭**：PPT 与讲稿中的所有研究背景、卫星型号、星座名称、任务代号、发射日程、实验机构、基金课题编号等，**必须 100% 严格来源于给定论文或用户指定的输入资料**。严禁借助模型预训练记忆无中生有、过度推演或「好心脑补」（例如：原文未提及具体星座，严禁脑补「天算星座」或虚构发射计划）。
- **材料未提一律泛化陈述**：
  - 原文仅说 "future in-orbit validation"，PPT 与讲稿只能陈述 "In-Orbit Flight Demonstration" 或 "Future Orbital Validation"，严禁擅自冠以任何具体卫星名字或计划代号；
  - 原文未列基金编号时，只列写论文首页声明的资助来源名称，绝不编造代码；
  - 严禁擅自虚构未在论文署名中的合作联盟、发射场或测试载荷。

### 1.2 顶会学者风反 AI 配色（Anti-AI Palette）
- **画布**：纯白底色 `#FFFFFF`（`RGB(255, 255, 255)`），坚决杜绝发光渐变、黑客暗黑风或泛灰背景。
- **主标题与结构强调**：牛津深蓝 `#0C2340`（`RGB(12, 35, 64)`，经典、沉稳、学术权威感）。
- **粗体关键词标签**：深炭黑 `#111827`（`RGB(17, 24, 39)`，最高对比度）。
- **正文要点说明**：中性高对比石板灰 `#374151`（`RGB(55, 65, 81)`）。
- **元信息/页码/页脚**：弱化灰 `#6B7280`（`RGB(107, 114, 128)`）。
- **异常/失效强调（极度克制）**：仅限单一学术深绯红 `#991B1B`（`RGB(153, 27, 27)`），严禁荧光红、荧光绿、青蓝、霓虹紫等 AI 味色彩。

### 1.3 极端文字压缩铁律（Radical Text Pruning）
- **定位**：幻灯片是讲者的**视觉背景**，不是供观众静读的论文。观众在听讲时无法兼顾长句阅读。
- **句式铁律**：正文要点严格遵守 **`• 【粗体关键词标签】: 【3~7 词精炼论断】`**，严禁出现超过 1 行的叙述句。
- **分工边界**：详细背景、因果推导、实验细节与学术辩护**100% 写入演讲讲稿与 Speaker Notes**，由讲者口述，绝不堆在 PPT 上。

### 1.4 大会级大字号排版（Conference-Scale Typography）
- **幻灯片主标题**：`Pt(20)` ~ `Pt(22)` 粗体（牛津深蓝，控制在 1 行内，绝不折行挤压下方卡片）。
- **卡片/分栏标题**：`Pt(13)` ~ `Pt(14)` 粗体。
- **正文列表要点**：`Pt(12)` ~ `Pt(14)`（后排清晰可见，彻底告别 8~10pt 微缩字）。
- **指标大数徽章**：`Pt(18)` ~ `Pt(32)` 粗体大数 + `Pt(10)` 说明标签。
- **表格单元格**：表头 `Pt(10.5)` ~ `Pt(11)` 粗体白字；数据行 `Pt(9.5)` ~ `Pt(10)`，并强制收紧上下内边距。

### 1.5 网格化满版布局与学术矢量图标（Canvas Balance）
- **16:9 宽屏黄金画幅**：宽度 `13.333"`，高度 `7.50"`。
- **满版卡片网格**：
  - 顶部指标徽章栏（Metric Badges）：4 枚均匀分布（如 `y=1.45"`, `w=2.80"`, `h=1.05"`）。
  - 中部双栏/三栏卡片（Card Panels）：浅灰白卡片底色 `#F8FAFC` 配细边框 `#CBD5E1`。
  - 底部结论/分界条（Verdict/Clamp Bar）：固定在底端，充实版面。
- **单色学术矢量图标**：在指标、分段与卡片左上角配备单色 0.32"~0.38" 高清学术图标（卫星、芯片、辐射、死锁、时序、电源、检核勾叉等），锚定视觉动线。

### 1.6 语速对齐的逐词口述讲稿（Verbatim Oral Script）
- **国际会议英文语速**：标准口述语速为 **125 ~ 135 词/分钟**（8分钟报告总词数控制在 1000 ~ 1080 词；12分钟报告控制在 1500 ~ 1600 词）。
- **双轨讲稿交付**：
  1. 通过 `slide.notes_slide.notes_text_frame.text` 将逐页提示词注入 PPTX 内部。
  2. 交付单文件交互式 HTML 提词器（带秒级计时器、幻灯片联动、排练模式）。

### 1.7 科研院所/双联机构封面铁律（Title Slide Canonical Standards）
学术交流与科研院所研讨会的封面必须坚持「**极简、庄重、对称、零装饰**」，严禁套用商业宣传片式的星空渐变、假 3D 渲染图或芯片电路发光特效。

1. **画布背景**：坚守 100% 纯白底色（`#FFFFFF`），保持最高学术严谨度与打印/投影通用性。
2. **顶部双翼机构标（Dual-Wing Logos）**：
   - 主办/牵头方置于左上角，联合/交流方置于右上角；
   - **底边基线对齐（Baseline Alignment）**：两机构 Logo 宽高比往往差异悬殊（如垂直堆叠方标 vs 横版长条标），严禁机械垂直居中对齐，**必须统一对齐底边**，避免右侧悬空或左侧下沉；
   - 上边距预留 8%~12%，左右两端预留 3%~5% 安全边距。
3. **中央中轴主标题（Centered Grand Title）**：
   - 位于画面垂直 50%~55% 黄金分割带，水平严格居中；
   - 字号 `Pt(40)` ~ `Pt(44)` 思源黑体/微软雅黑粗体，纯炭黑 `#111827` 或牛津深蓝 `#0C2340`；
   - 标题凝练有力度，坚决不加色块底衬、描边、外发光或浮夸下划线。
4. **底部极简落款（Centered Meta Footer）**：
   - 会议日期/汇报人置于画面底部（垂直 80%~85%），水平严格居中；
   - `Pt(16)` ~ `Pt(18)` 弱化灰（`#4B5563`）或深炭黑，纯文本排版，不堆砌多余彩色小图标。

---

## 二、标准配色与字号速查表

```python
# 调色盘（纯正学术风，杜绝 AI 绿/青蓝）
BG_CANVAS        = RGBColor(255, 255, 255)   # #FFFFFF 纯白底色
CARD_BG          = RGBColor(248, 250, 252)   # #F8FAFC 卡片底色 (Slate-50)
CARD_BG_WHITE    = RGBColor(255, 255, 255)   # #FFFFFF 内部子卡片
ROW_ALT_BG       = RGBColor(241, 245, 249)   # #F1F5F9 表格斑马纹
CARD_BORDER      = RGBColor(203, 213, 225)   # #CBD5E1 0.75pt 细边框
COLOR_TITLE      = RGBColor(12, 35, 64)      # #0C2340 牛津深蓝 (Oxford Navy)
COLOR_TEXT_BOLD  = RGBColor(17, 24, 39)      # #111827 纯炭黑 (Charcoal)
COLOR_TEXT_BODY  = RGBColor(55, 65, 81)      # #374151 石板灰 (Slate)
COLOR_TEXT_MUTED = RGBColor(75, 85, 99)      # #4B5563 弱化说明 (Muted)
COLOR_FOOTER     = RGBColor(107, 114, 128)   # #6B7280 页脚元信息
COLOR_FAIL_RED   = RGBColor(153, 27, 27)     # #991B1B 深绯红 (失效/死锁专用)
COLOR_WARN_OCHRE = RGBColor(180, 83, 9)      # #B45309 暖赭琥珀 (前兆突变专用)
```

---

## 三、python-pptx 结构化组件与避坑实践

### 3.1 表格高度溢出陷阱与解决
PowerPoint 表格单元格默认 `margin_top = margin_bottom = 0.05"`，多行表格极易向下扩张并压盖下方图表。
**必须显式紧缩内边距**：
```python
tf_c.margin_top = Inches(0.01)
tf_c.margin_bottom = Inches(0.01)
tf_c.margin_left = Inches(0.03)
tf_c.margin_right = Inches(0.03)
```

### 3.2 图表 Caption 换行覆盖 Footer 陷阱与解决
图表下方的文字说明若使用图表自身宽度（如 `4.3"`），长字符串（>45字符）会自动折成 2 行，第二行会穿过页脚横线（`y=7.05"`）。
**解决方案**：
```python
c_w = max(width, 4.8)
c_l = left - (c_w - width) / 2
cap_box = slide.shapes.add_textbox(Inches(c_l), Inches(top + height + 0.04), Inches(c_w), Inches(0.25))
tf_c.word_wrap = False
p_c.font.size = Pt(8.5) if len(caption_text) > 45 else Pt(9.5)
```

### 3.3 Windows 下 PowerPoint COM 句柄占用防范
使用 COM 无头导出 PNG 质检时，若前次运行残留进程会导致文件被锁。
**标准运行序**：
```powershell
Stop-Process -Name POWERPNT -Force -ErrorAction SilentlyContinue
python generate_deck.py
python export_pngs.py
Stop-Process -Name POWERPNT -Force -ErrorAction SilentlyContinue
```

### 3.4 异构 Logo 顶部双翼底边对齐计算
当两方机构 Logo 高宽比差异悬殊时，以统一的底边基线 `target_bottom` 逆推各 Logo 的 `top` 坐标：
```python
# 设定统一底边基线（如距离顶部 3.0 英寸）
target_bottom = Inches(3.0)
# 左侧方标
logo_left = slide.shapes.add_picture(path_left, Inches(0.6), target_bottom - h_left, width=w_left, height=h_left)
# 右侧细长标（严格底对齐，杜绝悬空）
logo_right = slide.shapes.add_picture(path_right, Inches(13.333 - 0.6) - w_right, target_bottom - h_right, width=w_right, height=h_right)
```

---

## 四、标准 10~12 页学术会议 PPT 架构范式（8~12 分钟）

- **Slide 1: Title & Key Metadata**（研讨会/论文标题、双翼机构标底对齐、汇报人/日期极简居中；严禁套用虚构科技插图）
- **Slide 2: Background & The Compute Gap**（应用场景驱动、1000× 算力墙矛盾、核心研究问题）
- **Slide 3: Research Gap & Objectives**（现有工作局限 vs 本文整机级突破、3 大核心科研问题）
- **Slide 4: Hardware Assembly & Radiation Transport**（被测器件 CAD 爆炸图 + NIST PSTAR 粒子阻截分析表/曲线）
- **Slide 5: Experimental Facility & Telemetry**（回旋加速器束流参数 + 30m 隔离遥测拓扑 + 真实束流实验照片）
- **Slide 6: Dynamic Timeline & Cascading Failure**（毫秒级同步输入功率曲线 + 四阶段级联时序表格）
- **Slide 7: Electrical Signatures & Anomaly Plateau**（28V 母线稳定性、低功耗异常平台、物理边界约束条）
- **Slide 8: Multi-Tier Forensic Elimination Matrix**（系统级自顶向下排除决策树 + 8 层软硬件法医矩阵）
- **Slide 9: Root-Cause Mechanism & Deadlock Loop**（PDN 电源拓扑图 + 4 步死锁循环卡片 + 硬件死锁最终判据）
- **Slide 10: Avionics Hardening & OOB Mitigation**（传统看门狗失效教训 + 带外独立微控制器切电架构与决策流）
- **Slide 11: Summary of Contributions & Future Roadmap**（4 项科学工程贡献 + 原文提及的未来规划；未提及具体星座/卫星名严禁擅自虚构）
- **Slide 12: Conclusion & Acknowledgments**（3 项核心结论卡 + 原文明确资助来源 + 讲者/通讯作者联系方式与 Q&A 引导）

---

## 五、交付自检清单（Quality Gate）

- [ ] **事实闭环**：无任何脑补的星座名、发射计划、课题编号或未经论文提及的合作方。
- [ ] **色彩纯净**：无青蓝、荧光绿、紫粉渐变，无大面积纯黑背景。
- [ ] **文字极简**：无超过 1 行的长句，全部以加粗标签（Bold Tag）+ 精炼结论呈现。
- [ ] **大字号**：正文不低于 12pt，标题不低于 20pt，数据大数不低于 18pt。
- [ ] **版面饱满**：零空洞死白，网格卡片搭配矢量学术图标。
- [ ] **无组件重叠**：表格未压盖图表，图表 Caption 未压盖 Footer 标尺。
- [ ] **封面庄重规范**：双翼 Logo 严格底边对齐、主标题居中大字重（40~44pt）、底部极简落款、零 AI 浮夸背景插图。
- [ ] **全量渲染质检**：已导出全量 1080P PNG 并逐页人工/工具比对核对无误。
- [ ] **讲稿完整注入**：PPTX 内部已注入 Speaker Notes，外部已配齐逐词讲稿与交互提词器。

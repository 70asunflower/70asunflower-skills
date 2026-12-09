# 学术与工程汇报高质感视觉文法与组件库

## Contents
- [一、双轨视觉体系与反 AI 边界](#一双轨视觉体系与反-ai-边界)
- [二、消灭视觉荒漠：元素密度底线与补图法](#二消灭视觉荒漠元素密度底线与补图法)
- [三、七种高分页面拓扑（一页一版式）](#三七种高分页面拓扑一页一版式)
- [四、三色聚光灯、图表规范与可信度细节](#四三色聚光灯图表规范与可信度细节)
- [五、python-pptx 视觉原语代码片段](#五python-pptx-视觉原语代码片段)

---

## 一、双轨视觉体系与反 AI 边界

去 AI 味不等于退化成「黑白文字 + 极细灰线」的性冷淡素描。按汇报场合选择视觉轨道，两条轨道共同守住「容器装真证据、一页一拓扑、零花哨装饰」底线：

| 维度 | A 轨 · 院所/工科答辩高质感风（中文开题/中期/答辩首选） | B 轨 · 国际顶会极简编辑风（IEEE/ACM 远距大礼堂） |
|---|---|---|
| **顶底压舱** | 粗主色标题 + 渐变实体顶杠 + 实心深色底带反白页码 | 左竖色条标题 + `0.75pt` 细灰线 + 轻量页脚 |
| **首眼导语** | 顶部全宽浅边框 `➢` 结论条（≤2 行，砖红标 2–3 关键词） | 标题即结论句（Assertion Title），无额外横幅 |
| **区块容器** | **骑缝深色圆角胶囊标题 + 细蓝灰白底框**（聚拢不闷） | 无框大留白 + 细分隔线 / 单侧色杠浅底块 |
| **流程动势** | 三层渐变人字箭头 `>>>`、弧形循环箭头、底梯形收束带 | 精简细箭头与网格对齐 |
| **适用距离** | 中小会议室 / 屏幕共享 / 纸质评审并看（信息密度高） | 大礼堂远程投影（字号与对比度优先） |

**共同禁区**：禁止彩色渐变大块填底卡片、禁止无语义装饰 emoji/图标、禁止连续多页套用“核心论点横幅 + 01/02/03 纯文字卡”模具、禁止正文区多色乱标（红紫绿橙齐上）。

---

## 二、消灭视觉荒漠：元素密度底线与补图法

- **视觉面积底线**：除目录与纯致谢页外，每页至少 **≥50% 有效版面由可视化元素承载**，杜绝整页或半页“纯黑字白底要点墙”。
- **没有完整实验结果（如开题/方案页）时的 6 种高信号视觉资产**：
  1. **实景与硬件实拍**：测试平台照片、3D 模型/器件渲染、真实卫星/数据切片（附框选或语义注记）。
  2. **真实工程演进时间轴**：按年份挂真实系统/任务节点，每节点严格统一 `缩略图 + 3 行固定字段`。
  3. **剪刀差双曲线 / 3 行硬件硬算账卡**：用大号对比数字直击痛点（如 `1000×` vs `50×`，或 `成本 RMB/TFLOPS · 能效 TFLOPS/W · 重量 g` 3 行硬对照）。
  4. **架构图内嵌真实数据缩略图**：输入/输出节点不画写着 “Input” 的空白框，直接贴真实输入图、中间特征图、结果图，并在融合节点直标极简核心公式（如 `z + λs - g`）与支路变量名。
  5. **缩小原图必配 Z 轴结论便签**：嵌入论文复杂原图或热力图时，图内英文小字投影不可读，必须在焦点处叠放一块**浅黄微阴影便签**（如 `仅 2% 专家有效激活`），立出层次并一秒指明看点。
  6. **创新点与总结页配微缩图锚点**：每条创新点/模块旁附对应章节架构或实验微缩图，靠视觉记忆替代纯文字复述。

---

## 三、七种高分页面拓扑（一页一拓扑）

1. **双页递进立题（宏观需求 → 技术必然）**：
   - 第 1 页用冷暖对立色分区——左侧暖橙胶囊「痛点（拓扑小图 + 2×2 短词卡）」`→` 右侧墨绿胶囊「价值（左大右双叠不对称宫格配实景图与场景链注脚）」。
   - 第 2 页用「真实演进时间轴」+「底部剪刀差趋势对比 → 粗箭头推出技术范式」。
2. **挑战漏斗闭环（跨页因果咬合）**：
   - 上方 3 栏实证容器（分别装对比矩阵、真实数据集表+分布直方图、真实干扰切片，文字压缩为 1–2 行配角）`→` 底部因果桥（浅黄胶囊写「引入手段」→ 灰框写「伴生待解难题」）`→` 全宽浅蓝梯形研究定位条。**桥上每个节点与后续创新点页一一认领**。
3. **全景论文框架地图**：
   - 左竖栏（绪论）`→` 中区（顶层理论支撑条 + 并列双柱各含缩略图与 2 条高亮贡献 + 汇流箭头指向底部融合对比 `单一节点 ×3 → 协同 ✓3`）`→` 右竖栏（总结与展望）。
4. **左理右证双通道（硬核方法/算法页）**：
   - 物理/模型页：左/上放照射几何或结构示意图 + 清晰公式，右/下配实测 vs 仿真或分部件对比网格（U 型箭头导流）。
   - 算法页：左 40% 严谨伪代码（含关键超参）`→` 右 60% 多行分步视觉演变矩阵（原图 → 掩膜示意 → 处理效果 → 最终结果）。大礼堂远距投影时将伪代码凝练至 8–12 行并用浅色底条高亮核心 2 步。
5. **系统工程四连击**：
   - 左栏「参数/资源账本表」+ 中区弧形循环箭头串联「发现现象（热力图+浅黄便签）→ 设计框架 → 半实物平台实拍」+ 右栏产出/验证锚点 + 底结论带。
6. **定性全类 + 双定量聚光灯结果页**：
   - 上半区虚线框展示**全类别**定性对齐/对比样本（拒绝挑拣）；下半区左折线 + 右分组柱状图**共用最右侧唯一垂直图例**，省画布且跨图图例顺序完全一致。
7. **三列微缩图创新映射 & Q&A 停屏尾页**：
   - 创新页：`左列针对问题 → 中列创新点（右配对应微缩图）→ 右列预期成效`，用正交连线建立映射。
   - 尾页：除独立纯致谢版式外，答辩 Q&A 停留时间长时可选「3–4 列摘要立牌（特色 / 内容 / 已有成果或基础 / 可行性）+ 底部致谢语」，在问答阶段持续锚定亮点。

---

## 四、三色聚光灯、图表规范与可信度细节

- **严格三色聚光灯**：骨架主色（院所深蓝 `#1E5B94` / 机构品牌色）+ 深炭灰正文/灰化基线 + **唯一强调色砖红 `#C00000`**。砖红只做三件事：
  1. 导语条、结论带与正文要点内 **2–3 处最核心短语/大数字行内加粗标红**（让评委 2 秒扫完要点）；
  2. 跨阶段架构中最核心耦合箭头（如红色虚线 `初始化`）；
  3. 定量图表中的「本文方法」。
- **图表聚光灯铁律**：所有对比基线一律降为**浅灰细虚线（折线图）或低饱和莫兰迪色（柱状图）**；仅「本文方法」用粗实心砖红线/砖红柱 + 红字数值标签。
- **边框线型语义**：极细蓝灰实线框（`#94B0C7`, `0.75pt`）标功能分区；虚线框专门标「案例展示区 / 子网络边界」；底部收束带仅在视觉流终点位于底部（漏斗/U 型流水线）时按需使用，不机械每页重复。
- **学术可信度**：定性案例全类列齐；定量图表对表现偏弱或低于基线的类别**如实绘制并标数值**，不截断坐标轴、不隐藏短板。

---

## 五、python-pptx 视觉原语代码片段

```python
from pptx.util import Inches, Pt
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.dml.color import RGBColor

NAVY = RGBColor(0x1F, 0x4E, 0x79)
BORDER = RGBColor(0x94, 0xB0, 0xC7)
CRIMSON = RGBColor(0xC0, 0x00, 0x00)
CHARCOAL = RGBColor(0x1F, 0x29, 0x37)
NOTE_BG = RGBColor(0xFF, 0xF2, 0xCC)

def straddle_panel(slide, x, y, w, h, title, pill_w=2.6, pill_color=NAVY, dashed=False):
    """骑缝深色圆角胶囊 + 细线纯白底容器"""
    box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y + 0.16), Inches(w), Inches(h - 0.16))
    box.adjustments[0] = 0.03
    box.fill.solid(); box.fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    box.line.color.rgb = BORDER; box.line.width = Pt(0.85)
    if dashed:
        box.line.dash_style = 4  # MSO_LINE.DASH
    pill = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x + (w - pill_w)/2), Inches(y), Inches(pill_w), Inches(0.34))
    pill.adjustments[0] = 0.45
    pill.fill.solid(); pill.fill.fore_color.rgb = pill_color; pill.line.fill.background()
    p = pill.text_frame.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.add_run(); r.text = title; r.font.bold = True; r.font.size = Pt(12); r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    return box

def add_inline_highlights(paragraph, segments, base_pt=12.5, base_color=CHARCOAL, hi_color=CRIMSON):
    """行内关键词高对比标色：segments = [(text, is_highlight), ...]"""
    for txt, hi in segments:
        r = paragraph.add_run(); r.text = txt; r.font.size = Pt(base_pt)
        r.font.bold = bool(hi); r.font.color.rgb = hi_color if hi else base_color

def callout_note(slide, x, y, w, h, text):
    """叠于缩略图/热力图上的浅黄 Z 轴结论便签"""
    s = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    s.adjustments[0] = 0.12
    s.fill.solid(); s.fill.fore_color.rgb = NOTE_BG
    s.line.color.rgb = RGBColor(0xD9, 0xB3, 0x43); s.line.width = Pt(0.75)
    p = s.text_frame.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.add_run(); r.text = text; r.font.bold = True; r.font.size = Pt(11); r.font.color.rgb = CRIMSON
    return s
```

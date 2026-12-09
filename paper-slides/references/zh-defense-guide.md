# 中文开题 / 学位答辩范式与实战代码参考

面向 15–20 分钟中文硕士/博士开题及学位答辩，补足 `SKILL.md` 国际会议范式外的结构、排版代码与审计细则。

## 一、15–16 页中文开题答辩结构范式

按「立题依据 → 现状缺口 → 架构与研究内容 → 路线、实验与创新 → 基础、进度与总结」组织，不照搬会议论文的“结果/消融归因”套路：

1. **封面**：机构主色与官方校徽、两行主标题、依托说明、无框四列汇报人/导师条（不放参数卡）。
2. **汇报目录（按需可选）**：四列无框目录树 + 页码范围；**严禁出现分秒估算、规定时长或缓冲备注**。
3. **选题背景与问题提出（可拆 2 页递进）**：先用「冷暖对立痛点→价值」与「真实演进时间轴 + 剪刀差大数」立宏观必然，再用「3 栏实证容器 → 因果桥 → 研究定位」漏斗钉死具体瓶颈（桥上节点与后续各研究内容/创新点一一认领）。
4. **国内外现状（一）**：真实工程/卫星/系统演进时间轴（每节点统一缩略图 + 3 行固定字段）或剪刀差双曲线对比。
5. **国内外现状（二）**：学术三线对比表（各技术脉络优势与局限）→ 下三栏实证凝练研究缺口。
6. **研究目标与总体架构**：全景框架地图（左绪论/支撑 → 中分层核心架构配缩略图 → 右研究目标与意义），复杂缩略图叠加浅黄中文结论便签。
7–10. **核心研究内容（3–4 页）**：一页一拓扑且视觉占比 ≥50%——交替混排「左公式/精简伪代码 ↔ 右渐进效果图」「硬件成本/能效/重量 3 行硬算账卡 + 架构图」「数据账本 → 现象便签 → 框架 → 实拍验证」「上时序/机制图下两栏对照」，每条要点行内砖红标出 2–3 核心词。
11. **技术路线与关键问题**：左竖向路线闭环图 + 右关键问题与解决思路对照 + 开源复用可行性。
12. **实验设计与条件可行性**：左实验室硬件实拍/3D 渲染与软件底座 + 右两阶段验证、基线三线表与评价指标（已有结果时上全类定性样本 + 下双定量灰基线/红本文共用图例）。
13. **核心创新点与预期目标**：三列映射「左针对问题 → 中创新点（右配对应章节微缩图）→ 右预期成效」或「已有局限 vs 本课题创新」对照表。
14. **研究基础与进度安排**：上已完成工作（配关键图表/论文产出锚点）+ 下甘特图/阶段时间轴与延期降级预案（禁止做成纯文字大白框）。
15. **全文总结**：正文版式四步闭环 + 核心价值/工程保障/最终交付，**不提前出现致谢语**。
16. **尾页（二选一）**：独立极简致谢页（呼应封面品牌带，零冗余套话），或答辩 Q&A 停屏专用的「3–4 列摘要立牌（特色 / 内容 / 基础或成果 / 可行性）+ 底部致谢语」。

> 参考文献附录按用户需要保留或删除；删页后同步页脚 `nn / N`、提词器 `Slide n / N` 与控时锚点页码。

## 二、去 AI 味实操代码片段

### 2.1 PowerPoint 学术三线表（绕过 table style 吞边框坑）
先清掉所有单元格 `a:lnL/R/T/B`（设为 `<a:noFill/>`），再在表外叠画三条显式水平线：
```python
total_w, total_h = sum(col_ws), sum(row_hs)
hline(slide, x, y, total_w, color=DARK_RULE, lw=1.5)             # 顶线
hline(slide, x, y + row_hs[0], total_w, color=RULE, lw=0.85)     # 栏目线
hline(slide, x, y + total_h, total_w, color=DARK_RULE, lw=1.5)   # 底线
```

### 2.2 原文插图无损提取与等比贴图
- 用 `zipfile.ZipFile(docx_path)` 直接提取 `word/media/` 原图，白边裁剪后按空白列切分宽拼图（如 `(a)/(b)` 并排图）。
- 贴图一律按真实宽高比缩放，禁止强行给定宽高导致拉伸：
```python
def fit_pic(slide, path, x, y, max_w, max_h):
    with Image.open(path) as im:
        ratio = im.width / im.height
    w, h = (max_w, max_w / ratio) if (max_w / ratio) <= max_h else (max_h * ratio, max_h)
    return slide.shapes.add_picture(path, Inches(x + (max_w - w)/2), Inches(y + (max_h - h)/2), Inches(w), Inches(h))
```

### 2.3 Caption 防折行、异构 Logo 底对齐与独立 COM 导出
```python
# Caption 防压页脚：放宽并关掉自动换行
c_w = max(width, 4.8); c_l = left - (c_w - width) / 2
cap = slide.shapes.add_textbox(Inches(c_l), Inches(top + height + 0.04), Inches(c_w), Inches(0.25))
cap.text_frame.word_wrap = False
cap.text_frame.paragraphs[0].font.size = Pt(8.5) if len(text) > 45 else Pt(9.5)

# 异构 Logo 底边对齐（按基线逆推 top）
logo_l = slide.shapes.add_picture(p_l, Inches(0.6), Inches(3.0) - h_l, width=w_l, height=h_l)
logo_r = slide.shapes.add_picture(p_r, Inches(12.733) - w_r, Inches(3.0) - h_r, width=w_r, height=h_r)

# 独立 PowerPoint COM 实例只读导出（严禁 Stop-Process POWERPNT）
pp = win32.DispatchEx("PowerPoint.Application")
pres = pp.Presentations.Open(str(Path(path).resolve()), WithWindow=False, ReadOnly=True)
try:
    for i in range(1, pres.Slides.Count + 1):
        pres.Slides.Item(i).Export(str(Path(out) / f"slide-{i:02d}.png"), "PNG", 1280, 720)
finally:
    pres.Close(); pp.Quit()
```

## 三、中文语速、绝对化词替换与正文审计清单

- **语速与字数**：中文自然答辩按 **`190–215 字/分钟`（默认 `210`）** 记账，计数公式 `len(re.findall(r"[\u4e00-\u9fff]", s)) + len(re.findall(r"[A-Za-z0-9]+(?:['-][A-Za-z0-9]+)*", s))`。压缩时长只删画面已写明的重复列举，不得砍残核心句主谓宾与目的链。
- **绝对化词降噪对照**：`彻底避开` → `规避`；`全面验证` → `对比评估`；`消除跨尺度偏差` → `提升扩展评估可信度`；`完全聚焦` → `可集中于`；`兜底` → `支撑续算/应对`；`死守` → `确保`；`极易/极大` → `易/计算密集`。
- **正文（不含 notes）反向审计高危词**：`规定 .* 分钟`、`突发缓冲`、`约 .* min`、`引自开题报告`、`与正文一致`、`严格对应`、旧页数、旧称谓、旧导师名及上述绝对化词，命中必须为 `0`。
- **终稿纯文本错别字与大小写扫雷**：逐页导出纯文本排查常见误写（如 `跟据`→`根据`、重复“的”字）与英文缩写大小写规范（如 `IEE`→`IEEE`、`YoLo`→`YOLO`、`Gpu`→`GPU`）。

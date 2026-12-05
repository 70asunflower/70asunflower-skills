---
name: visual-diagrams
description: "把内容做成图或动画，按输出路由五条路径。Triggers: 做一张图, 信息卡, 长图, 示意图, 流程图, 架构图, 工程框图, 系统组成框图, 画框图, 做个动画, 分步动画, 过程演示, 可视化, 配图. 覆盖①信息卡/长图(HTML+Playwright) ②手写SVG ③技术架构图(fireworks) ④分步交互动画(纯DOM) ⑤印刷级工程框图(Python+resvg_py)。"
---

# visual-diagrams：把内容做成图

## 先选路径

| 要什么 | 走哪条 | 关键特征 |
|---|---|---|
| **信息卡 / 长图海报**（文章要点、对比、清单） | ① HTML + CSS | 排版驱动，深色杂志风，导出 PNG |
| **示意图 / 流程图 / 电路图**（每个元素都要精确控制） | ② 手写 SVG | 几何驱动，可交互，插进思源文档 |
| **技术架构图 / 系统图**（要现成风格库） | ③ fireworks | 调用外部库，12 种风格一键切换 |
| **过程 / 机制**（先后顺序、状态流转，静态图讲不清"动"） | ④ 分步动画 | 时序驱动，可播放可逐步，嵌进页面 |
| **工程框图**（系统组成 / 供配电 / 互联 / 时序，进正式文档） | ⑤ Python 手写 SVG 脚本 | 白底印刷风，SVG + PNG 双份，自带布局检查 |

判断口径：**内容为主、版式为辅 → ①**；**结构为主、要精确到坐标 → ②**；**要好看且不想调细节 → ③**；**讲"先后/流转"，读者需要看过程 → ④**；**工程文档的正式插图、要反复修改重出 → ⑤**。

## 路径 ①：信息卡与长图

用 HTML/CSS 排版，Playwright 截图成 PNG。适合"把一篇文章/一段话变成一张能发出去的图"。

```bash
python scripts/screenshot.py card.html -o card.png --viewport 900x1200 --scale 2
```

- 设计规范（字体层级、深色配色变量、卡片框架、移动端适配、布局模式）见
  `references/infographic-design.md`
- 先输出一句分析「信息密度 高/中/低 → 采用 X 栏布局」，再出 HTML

## 路径 ②：手写 SVG 示意图

自己画 SVG，Chrome 渲染成 PNG，上传思源 assets 后插图。

```bash
python scripts/build_mini.py <图名>        # 生成骨架
scripts/shoot.bat <svg> <png>              # 无头 Chrome 渲染
python scripts/upload_swap_asset.py <png>  # 上传思源并替换引用
```

- 完整五步流程（绘制 → 渲染 → 上传 → 插图 → 校验刷新）与 MOSFET 电路符号语法见
  `references/svg-pipeline.md`
- 画完先自检：文字不压线、箭头接到框、标签居中——这些交给 `layoutfix` 技能断言，别靠截图看

## 路径 ③：技术架构图（fireworks）

调用 `fireworks-tech-graph` 技能（第三方，位于同级 `vendor/fireworks-tech-graph/`，由 skillsync 分发到各 agent 的 `skills/fireworks-tech-graph/`）生成架构图、数据流、时序图、C4、云部署等。

- 12 种风格清单、Windows 渲染命令模板、样式选择见 `references/fireworks-styles.md`
- 风格与构图质量契约以 `fireworks-tech-graph` 技能内的 `references/` 为唯一真相源；本目录的 `references/composition-quality-contract.md`、`references/style-1-flat-icon.md` 仅为无外包时的便携备份（上游更新时以 `fireworks-tech-graph` 为准）
- 导出 PNG 用 `scripts/png_export.js`

## 路径 ④：分步过程动画

讲机制、时序、状态流转（调度循环、捕获/回放、握手、内存池分配这类"先后"内容）——静态 SVG 表达不了"动"，做成无库的 HTML 交互动画：可整播、可逐步、可嵌入任意页面或教程。

- 四件套骨架（排程器/状态机/剧本书法）、动效配方、硬规则、两个实测坑、交付自检，见
  `references/step-animation.md`——动笔前先通读，骨架直接抄改
- 嵌入现成页面（教程页等）前，先读该页 AGENTS.md / 项目记忆：样式块位置、命名空间、换行符约定

## 路径 ⑤：工程框图（Python 手写 SVG）

系统组成、供配电、互联、管理逻辑、上下电时序、流程这类印刷级技术插图（合同附件、设计说明）：单个 Python 脚本手写 SVG，一次出全部图，交付 SVG + 3 倍 PNG。

- 管线、线型语义表、框锚点与跨线断口、布局检查闸门见 `references/engineering-block-diagrams.md`
- 可运行骨架：`references/engineering-block-diagram-skeleton.py`（`python 骨架.py <输出目录>`，退出码即问题数），复制后改 KINDS 与图函数
- 铁律：改图只改脚本重出，不手改 SVG / PNG；PNG 渲染需 `pip install resvg_py`

## 通用约定

- **配色简约朴素（铁律，杜绝 AI 风格）**：
  - **杜绝 AI 典型配色**：不用紫色渐变、蓝紫渐变、霓虹发光、毛玻璃（glassmorphism）、高饱和撞色、emoji 装饰——这些是 AI 生成内容的视觉签名，一眼就能看出"机器做的"
  - **亮色模式**：白/浅灰底 + 深灰文字 + **一个**低饱和强调色（如墨绿、藏蓝、砖红、赭石——选一个与主题匹配的），全图只用这三层颜色，不叠加渐变
  - **暗色模式**：深灰底（`#1e1e2e` 或 `#161616`，不用纯黑） + 浅灰文字（`#d4d4d4`） + 同一个低饱和强调色（亮度调高一档），边框用 `#3a3a4a`，卡片底色用 `#252535`；同样只三层颜色，不渐变不发光
  - **线条与形状克制**：直角或小圆角（≤4px），边框用细实线，不投影不发光不加装饰性图标
  - **排版干净**：标题用粗体不用大字号+彩色，正文统一字号统一颜色，强调靠粗体或底纹不靠变色
  - **测试法**：出图后自问「这张图像不像人手画的笔记/教科书插图？」——如果像"AI 帮你生成的海报"，推倒重做
- **紧凑构图与留白极小化（铁律）**：
  - **杜绝占地过大**：图是嵌入正文或笔记阅读的，四边留白必须极小化，严禁预留几十乃至上百像素的大空洞；
  - **画布边界紧咬（Tight BBox）**：SVG 的 `viewBox` 与渲染窗口尺寸（`window-size`）必须与最外层有效内容外包围盒精确咬合，四周安全贴边间距严格控制在 **8px ～ 16px**；
  - **HTML 截图紧裁**：HTML/CSS 信息卡容器外边距与 padding 压缩至紧凑级（`padding: 16px ~ 24px`），截图必须精准对准卡片节点，严禁全视口截出大片底板；
  - **纵向紧凑与信息饱满**：多卡片优先采用 2~3 栏网格横向排布，卡片内部采用“标题+载荷+属性”饱满充实，杜绝大框装小字或纵向拖沓。
- **命名**：kebab-case，英文优先，同一批图前缀一致（`fig-`、`card-`、`arch-`）
- **导出**：PNG 至少 2 倍图；要印刷或放大时给 SVG/PDF 而非位图
- **校验**：矢量图交付前跑 `layoutfix check --strict`，查字压图、超画布、箭头悬空
- **入库思源**：图片走 assets 上传再引用，不要用外链

## 与 paper-figures 的边界

本技能做的是**通用图解与过程动画**（信息卡、流程示意、架构图、机制演示）。
**论文里的数据图、多子图拼版、Graphical Abstract、学术海报**归 `paper-figures` 技能，
那边有期刊版面预设和色盲质检，别在这里重复造。

## 自检

**静态图**（路径 ①②③⑤）出图后按序确认：

1. 文字有没有压到线或框上（`layoutfix check`）
2. **留白极小化目检**：检查图片四边是否已紧致裁切（外边距 ≤ 16px）？下方或右侧是否有大片无效空白？一旦空白占比超过 15%，立即收紧 viewBox 或窗口尺寸重截。
3. 文件名与目录符合命名约定；插进文档后引用路径对不对

**动画**（路径 ④）按 `references/step-animation.md` 末尾的交付自检执行：三档 headless 体检、逐步骤截图、中途切步无残渣。

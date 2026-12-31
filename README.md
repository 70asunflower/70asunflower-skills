# 70asunflower skills

> 把做过的事、踩过的坑、验证过的流程，写成 agent 能直接调用的技能。
> 一份内容，十个 agent 共用——不复制，不漂移。

![skills](https://img.shields.io/badge/skills-36-7cc4ff?style=flat-square)
![agents](https://img.shields.io/badge/agents-10-8b7cff?style=flat-square)
![license](https://img.shields.io/badge/license-MIT-3f9d6b?style=flat-square)
![last commit](https://img.shields.io/github/last-commit/70asunflower/70asunflower-skills?style=flat-square&color=ffb454&label=last%20commit)

![架构](./.github/assets/architecture.svg)

## 先看这几个

这些技能里，最能说明这套东西怎么用的是这六个：

| 技能 | 它解决什么 |
|---|---|
| [agent-skills-sync](./agent-skills-sync/) | 十个 agent 共享同一份技能，靠目录联结而不是复制。这个仓库的地基 |
| [project-init](./project-init/) | 新建项目第一件事：立 git、立规范、立留痕，而不是先建目录写文件 |
| [project-review](./project-review/) | 给项目打分：六维审查、透明扣分、按优先级给修复清单 |
| [layoutfix](./layoutfix/) | 查矢量图里字压图、文字被盖、箭头悬空；还能起个界面用鼠标拖，改动落成可重放的清单 |
| [snap](./snap/) | 一条命令截图/体检/像素对比/批量验收，零依赖自包含。交付前确认页面真的没坏 |
| [paper](./paper/) | 工程论文写作的六个可执行模式：audit / rewrite / causal-chain / forensic / cite-lint / budget-control |

## 为什么是「一份文件」而不是「每个 agent 一份」

技能本身是内容，真正的设计在**怎么分发给多个 agent**：

| 做法 | 后果 |
|---|---|
| 每个 agent 目录各放一份副本 | 改了一处忘另一处，两周后六份内容各不相同，还分不清哪份是对的 |
| 一个仓库 + 目录联结（junction） | 只有一份文件，改哪里都是改这一份 |

由此推出三条硬规矩：

1. **不复制、不另存、不"先备份一份"**——副本会立刻漂移，旧版本靠 git 历史取回
2. **新增技能建在仓库里** `<skill>/SKILL.md`，不在 agent 目录下新建真实目录（会脱离仓库）
3. **删技能必须同步清理联结**——主库删了目录，各 agent 里那条 junction 变成指向空路径的空壳，不报错但行为不可预期

一次删 7 个技能会在 6 个 agent 目录里留下 42 条断链。所以 `doctor` 不返回「问题数: 0」就不算做完。

第三方技能是例外：**按渠道各自保留、不入库**。它们渠道参数不同，不是版本差异。

## 怎么用

最简单的用法是复制单个技能目录：

```bash
cp -r project-init ~/.claude/skills/
```

想长期用、且装了多个 agent，就按 [`agent-skills-sync`](./agent-skills-sync/) 的做法把目录挂成联结，改一处全部生效。

各 agent 的技能目录：

- WorkBuddy：`~/.workbuddy/skills/`
- Claude Code：`~/.claude/skills/`
- Codex：`~/.codex/skills/`
- ZCode：`~/.zcode/skills/`
- Gemini CLI：`~/.gemini/config/skills/`
- Antigravity：`~/.gemini/config/skills.json`（原生声明式直挂主库，避开 Windows Junction 限制）
- dsh：`~/.dsh/skills/`
- Qoder（国内 / 国际版）：`~/.qoder-cn/skills/`、`~/.qoder/skills/`
- 豆包（DoubaoWork）：`~/.agents/skills/`（项目级另有 `<项目>/.agents/skills/`；**别用** workspace 下的 `.skills` 与 `.user_skills`，前者是云端技能包托管目录，后者会被上传成副本）

技能由 agent 按描述自动触发，不需要记命令——每个 `SKILL.md` 开头的 `description` 就是触发条件。

## 自建与第三方分开放（多根）

自建技能入本仓库版本控制；从别处下载的第三方技能不该混进来，也不该被 `git add -A` 顺手提交。做法是把它们放到**同级目录**，由 `skillsync.py` 一并分发：

```
skills/
  hub/       本仓库，自建技能，git 管理
  vendor/    第三方技能，不属本仓库，只分发
```

在 `~/.agents/skillsync.json` 里声明根目录，`hub` 始终排第一（同名技能以 hub 为准，重名会提示并忽略后来者）：

```json
{
  "hub": "<skills>/hub",
  "roots": ["<skills>/hub", "<skills>/vendor"]
}
```

之后 `status` / `link` / `doctor` 都会同时看这两个根，junction 分别指向各自所在的根，agent 侧完全无感——它看到的仍是一层平铺的技能目录。`gitignore` 命令只管 `hub`，`vendor` 根本不进仓库，也就不需要排除名单了。

## 全部 35 个技能

按用途分组。标 `personal` 的绑了个人路径 / 账号 / 登录态，别人装了要改配置；
其余可以直接拿去用（个别技能含本机解释器路径，按需改一行）。

### 论文系列 — 读、写、图、审、汇报

一条论文流水线，按阶段调用。`paper-reading` 在 vendor，其余四个在 hub，统一 `paper-*` 命名。

| 技能 | 说明 |
|---|---|
| [paper](./paper/) | 写：六个可执行模式（audit / rewrite / causal-chain / forensic / cite-lint / budget-control）+ 写作与改稿轨道 + 十项铁律 + 反模式库 + 参考文献核查包（原件/题录/支撑性判定）+ IEEE 模板 + 引用升序与投稿打包脚本 |
| [paper-review](./paper-review/) | 审：投稿前审阅单轨——本机编译环境、LaTeX 静态健康、句级审阅、术语与引用核对、图表与陈述强度一致性；写作与改稿归 paper |
| [paper-figures](./paper-figures/) | 图：学术图表统一入口——matplotlib 投稿矢量图 / Origin 可编辑直通 / python-pptx 示意图三条管线；含期刊海报与图文摘要模板、色盲安全检查、视觉一致性校验 |
| [paper-slides](./paper-slides/) | 汇报：国际学术会议与中文硕博答辩 PPT 与逐词讲稿全流程——双轨高质感视觉文法（院所高密度风/顶会极简风）、≥50% 视觉元素密度、三色聚光灯、原生原图与三线表、中英双轨语速、python-pptx 模块化生成与无头 COM 渲染质检闭环 |
| [deep-research-report-pipeline](./deep-research-report-pipeline/) | 调研：工程决策类深度调研报告流水线——全网调研 → 分章撰写 → 独立审稿（数字比对 + 独立重算）→ 跨章对齐 → 语言优化 → 整合交付 |

### 图与视觉 — 把内容做成图、检查图有没有毛病

| 技能 | 说明 |
|---|---|
| [visual-diagrams](./visual-diagrams/) | 把内容做成图：信息卡长图（HTML/CSS + Playwright）、示意图流程图（手写 SVG → Chrome → 思源）、技术架构图（调用外部 fireworks 风格库）。按输出类型路由，含命名/导出/校验约定；论文数据图与海报归 paper-figures |
| [snap](./snap/) | 零依赖自包含页面截图/体检/像素对比/基线校验/批量验收 CLI（v1.3.0）：无头 Chrome 一条命令截图（整页/元素/区域/高清/`--wait-for`/`--json`），`--audit` 程序化检坏图溢出裁切，`--diff`/`--check` 视觉回归，`--batch` 单浏览器多任务批跑；agent 确认页面渲染效果首选 |
| [layoutfix](./layoutfix/) | 矢量图版面体检与微调（v1.2.0）：查字压图/遮挡/超画布/连线穿字/箭头悬空穿透/标签偏心/印刷小字号（支持批量目录门禁与 `fix` 一键居中）；命令行 `nudge`/`set`/`set-text`/`order`/`undo`/`replay` + `tune` 拖拽界面，改动落成可重放的字节级 delta 清单 |
| [code-video](./code-video/) | 用代码出片：单文件确定性 HTML 动画（画面只由时间 t 决定）→ Playwright 逐帧截图 → ffmpeg 合成 MP4，配 edge-tts 中文旁白（先旁白后画面，实测时长反推时间码）与关键帧质检闭环；科普/叙事/动态图形/MV 走这条，静态图归 visual-diagrams，产品宣传片归 video-shotcraft |

### 文档与写作 — 格式转换、排版规范、教程生成

| 技能 | 说明 |
|---|---|
| [md-to-70asunflower-latex](./md-to-70asunflower-latex/) | 将 Markdown 技术博客转换为 70asunflower 风格的 LaTeX 文档，适配 Overleaf XeLaTeX 编译 |
| [md2docx-formal](./md2docx-formal/) | 将 Markdown 中文工程文档转换为规范排版的 Word（A4、篇/章/节标题层级、1.5 倍行距、自动目录、页眉页脚、GB/T 7714 引用上标），并支持源文档一致性审查 |
| [strict-docx-audit](./strict-docx-audit/) | docx 转换后的质量闸：12 项结构与排版检查 |
| [doc-plain-zh](./doc-plain-zh/) | 中文文档可读性转换：拗口 → 通顺，只改表达、不改逻辑与事实，保持书面正式 |
| [weekreport](./weekreport/) | 零散工作要点 → 周报正文：结论先行 + 产出必须具名 + 六条「让产出可见」的结构规则（放弃写成决策、旧目标闭环、下周可验收、累计进度）+ 周报特有的九种 AI 味清单 + 扩充只扩表达不扩事实；通用去 AI 味归 humanizer-zh，含六个场景的前后对照 |
| [first-shot](./first-shot/) | 技术全景学习文档，深度研究后成文：摸知识地形（事实/机制/设计/实践/生态各「可说的是什么」）→ 权威一手来源建证据清单 → 按地形定结构与行文 → 逐章成文 → 全量核查 → 交付思源；不限字数、拆解不类比、形态目标导向不定模板；学习文档质量红线与核查清单的属主 |

### 笔记与知识库 — 思源 / Notion 的读写、排版与备份

| 技能 | 说明 |
|---|---|
| [siyuan-kernel-ops](./siyuan-kernel-ops/) | 通过思源内核 HTTP API 安全检索/读写/批量处理笔记库，含端口漂移、上传、索引滞后等坑位手册 |
| [siyuan-backup-sync](./siyuan-backup-sync/) | `personal` · 思源笔记数据仓库的 Git 备份/同步工作流，含本机仓库与远端配置 |
| [siyuan-markdown-formula-formatter](./siyuan-markdown-formula-formatter/) | 思源专用 Markdown/LaTeX 公式排版规范，彻底解决公式渲染失败 |
| [book-tutorial](./book-tutorial/) | `personal` · 书籍「精读教程」流水线：确认原文源与页码口径（PDF 主源 / ima 等辅源，主辅协议）→ 1–4 节切篇 + 边界探针 → 八段固定体例（本篇要解决什么问题/核心知识/直觉解释/例题/即学即测/易错提醒/本篇小结/核实记录）→ 关键图从主源取图入正文（figures.py，push.py 自动上传到 assets）→ 思源块级就地写入不覆盖手写笔记 → 排版格式与体例体检（audit_tutorial.py）+ 数值核验 |
| [notion-im-helper](./notion-im-helper/) | `personal` · 通过 IM 向 Notion 添加内容（支持闪念速记、待办、图文与 8+1 Life OS），含个人页映射配置 |

### 工程与项目 — 项目脚手架、代码修改、CAD、工具链维护

| 技能 | 说明 |
|---|---|
| [agent-skills-sync](./agent-skills-sync/) | 多 agent（WorkBuddy/Claude/Codex/ZCode/Gemini/dsh/Qoder/豆包）共享用户级技能的单一真相源：junction 分发、状态矩阵、漂移分类与冲突保护 |
| [project-init](./project-init/) | 项目底线与恢复体系（v2.2.0）：git + 轻量 pre-commit 安全门禁 + AGENTS.md + 三层留痕（含恢复点、`log_entry.py` 一键记日志）+ `checkpoint.py` 检查点与非破坏性恢复 + `check_project.py` 巡检/--fix + `cleanup_candidates.py` 只读清理清单 |
| [project-review](./project-review/) | 项目六维审查评分 + 审计报告，与 project-init 互补 |
| [verifiable-experiment](./verifiable-experiment/) | 把刚设计完的实验改造成可检验、可复算、防伪造的记录：按命题与计时区间设计 L0–L3 可开关日志/监控（零 I/O `measure()` 采集）、`experiment.evidence.v2` 运行目录与哈希清单、全链路反篡改 `verify_run`（`--expected-nonce` / 来源校验 / 重算比对）及 `scripts/compare_overhead.py` 日志开销对照工具 |
| [notebook-patching](./notebook-patching/) | Jupyter Notebook (.ipynb) 与 IDE 打开状态下的受限文件快速安全修改工作流，规避内联转义与 Auto-Save 内存覆盖冲突 |
| [3d-printing-cad-design](./3d-printing-cad-design/) | 3D 打印机械 CAD 全流程：build123d / CadQuery 参数化建模、水密性网格校验、STEP→GLB 离线预览、制造交付打包 |
| [m5stack-dev-assistant](./m5stack-dev-assistant/) | M5Stack（默认 M5StickS3）开发全流程五合一：环境初始化 / 编译 / 烧录 / 串口监视 / 恢复默认程序，按意图路由到子流程；环境扫描、FQBN、下载模式与失败即停纪律各留一份；整理自市场插件同名五技能 |
| [feishu-bot-config](./feishu-bot-config/) | 飞书机器人配置管理工具，自动化添加、管理和排查飞书机器人集成 |

### 个人工作流 — 绑了个人路径 / 账号 / 登录态，别人装了要改

| 技能 | 说明 |
|---|---|
| [investment-analysis](./investment-analysis/) | `personal` · 个人投资分析方法论与操作规程（林奇六分类 + 预测档案系统），含个人工作区路径 |
| [captain-resource](./captain-resource/) | `personal` · 资源入库助手，将 URL/文章/工具等添加到 ai-learning-journey、embodied-ai-learning、ic-chip-design-learning 三个学习仓库 |
| [xhs-pipeline](./xhs-pipeline/) | `personal` · 小红书信息收集流水线（profile 驱动：搜索/抓取/审读/合并入库），依赖本机浏览器登录态 |
| [trek-mcp-ops](./trek-mcp-ops/) | `personal` · 自部署 TREK 旅行规划器（Docker + 内置 MCP 135 工具）的启停/建行程/排障手册，含本机端口与代理配置 |
| [csdn-publish-mcp](./csdn-publish-mcp/) | `personal` · 自建 MCP 服务器：playwright-core 接管专属 Chrome 配置档，把本地 Markdown 连图存成 CSDN 草稿（图走官方图床），与官方「CSDN 同步助手」的反方向互补 |
| [multi-publish-mcp](./multi-publish-mcp/) | `personal` · 多平台草稿 MCP（适配器逆向自「CSDN 同步助手」扩展）：知乎草稿已实现，公众号/小红书/抖音端点已提取待实现；复用 csdn-publish-mcp 的自动化 Chrome 登录态 |
| [lulu-companion](./lulu-companion/) | `personal` · 桌面水豚「噜噜」伴侣的本机 HTTP API：开工/完成/失败/等确认时发短消息、切换动作与记忆；依赖 `127.0.0.1:7778` 与本地 token |
| [makeit](./makeit/) | `personal` · 想法变实物编排器：可行性头脑风暴 → 全网找类似方案 → 定路线（闸门A）→ 3D CAD 示意图 → 淘宝实搜 BOM 三档总价（闸门B）→ first-shot 原理文档交付思源；真实性铁律（实抓链接价格、可行性三档标注、做不如买），方法论各归属主技能只留指针 |

## 维护本仓库

以下命令都在仓库根目录执行。

```bash
python scripts/skillsync.py status          # 每个 agent 每个技能的链接状态矩阵
python scripts/skillsync.py doctor          # 断链 / 链式嵌套 / 主库含链接；应为「问题数: 0」
python scripts/skillsync.py scan            # 多副本漂移报告
python scripts/skillsync.py prune           # 清理断链（默认 dry-run，加 --apply 才删）
python scripts/lint_skills.py               # 技能规范检查（frontmatter / 描述长度 / 引用 / BOM）
python scripts/check_consistency.py         # README 与技能目录双向一致
```

| 做什么 | 动手 | 收尾（缺一步都算没做完） |
|---|---|---|
| **改**已有技能 | 直接编辑 | `lint_skills.py` 无 error |
| **加**新技能 | 建 `<skill>/SKILL.md` + 在 README 加一行 | `link --apply` → `doctor` 回 0 |
| **删**技能 | `git rm -r <skill>` + 从 README 删行 | `prune --apply` → `doctor` 回 0 |

提交时 `.git/hooks/pre-commit` 会自动跑**一致性 + 技能规范 + 结构**三道闸门，有 error 直接拒绝。

技能怎么写、提交怎么署名、维护时该删什么，统一记在 [`AGENTS.md`](./AGENTS.md)——那是唯一权威源，
改完跑 `python scripts/skillsync.py rules --apply` 分发到各 agent 的全局指令文件。

`scripts/sync_zcode_skills.py` 已废弃并内置拒绝执行的保护——旧逻辑是「先删除仓库目录、再从
agent 目录复制」，在 junction 布局下方向相反，会把仓库内容覆盖掉。

## 外部技能

除上表收录的自制技能外，本机还统一管理着一批外部技能——包括 `humanizer-zh`（去 AI 味润色，MIT，来自 op7418/Humanizer-zh）、`kimi-webbridge`（浏览器接管）、`mcporter`（MCP 调度）、`fireworks-tech-graph`（SVG 图形）等。它们放在同级 `vendor/` 目录（见上文「自建与第三方分开放」），以相同的 junction 方式分发到各 agent，但不属于本仓库，也不进版本控制。

其中 `humanizer-zh` 已被定为**写长文时的固定动作**：报告、方案、论文、正式文档、README、汇报材料等长文本，产出草稿后过一遍该技能再交付。

早期做法是把第三方目录放在仓库根、靠 `.gitignore` 标记区块排除；那种布局下「新技能」与「第三方」只能靠名单区分，容易误判。迁到 `vendor/` 后，物理位置即分类，`.gitignore` 区块只作为历史兼容保留。

## 许可

[MIT](./LICENSE) © 2026 70asunflower

拿去用、改、商用都行，保留版权声明即可。标了 `personal` 的技能绑了个人路径、账号或登录态，
直接跑会失败——按里面的说明改成你自己的就能用。

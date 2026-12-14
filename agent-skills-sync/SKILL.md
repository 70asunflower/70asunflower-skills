---
name: agent-skills-sync
description: 管理本机多个 AI agent（WorkBuddy 国内版/海外版 / Claude Code / Codex / ZCode / Gemini CLI / Antigravity / DeepSeek Harness / Qoder / 豆包 DoubaoWork）共享用户级技能的单一真相源。当用户问「技能怎么同步到所有 agent」「新建/修改/重构/删除技能」「写个 skill」「这个技能该放哪」「加一个技能到所有 agent」「某个 agent 里看不到技能」「junction 链路断了」，或需要维护、规范检查、诊断/修复技能目录结构时使用。改动任何技能前必读。
agent_created: true
---

# 多 Agent 技能同步

本机所有 agent 的用户级 skills 目录，通过 Windows 目录联结（junction）指向同一个仓库。**仓库是唯一真相源**：改仓库里的文件，所有 agent 立即生效，不需要任何同步命令。

一页式机制总览与各 agent 接入状态在总目录 `D:\Projects\agent\skills\README.md`（本机文档，不入库）；本文件讲操作细节与设计理由。

## 架构

```
D:\Projects\agent\skills\
        ├── hub\       ← 唯一真相源（git 仓库，自建技能）
        └── vendor\    ← 第三方技能（.gitignore 排除，不入库、不 lint）
                │
        ├── ~/.workbuddy/skills/<skill>      ← junction（国内版）
        ├── ~/.workbuddy-ai/skills/<skill>   ← junction（海外版，独立配置目录）
        ├── ~/.claude/skills/<skill>         ← junction
        ├── ~/.codex/skills/<skill>          ← junction
        ├── ~/.zcode/skills/<skill>          ← junction
        ├── ~/.gemini/config/skills/<skill>  ← junction (Gemini CLI)
        ├── ~/.dsh/skills/<skill>            ← junction
        ├── ~/.qoder{,-cn}/skills/<skill>    ← junction (Qoder 国际版/国内版)
        ├── ~/.agents/skills/<skill>         ← junction (豆包 DoubaoWork)
        └── ~/.gemini/config/skills.json     ← Antigravity 官方原生直挂主库
```

豆包还有两个**项目级**技能根 `<项目>/.agents/skills`、`<项目>/.doubaowork/skills`，只该放"只属于这个项目"的技能，用户级技能库仍走 `~/.agents/skills`。

**WorkBuddy 国内版与海外版是两个独立安装**，配置目录分别是 `~/.workbuddy` 和 `~/.workbuddy-ai`（程序在 `D:\Software\WorkBuddy` 与 `D:\Software\New folder\WorkBuddyAI`），技能目录互不相通，必须各自纳入 `agents` 配置。

第三方技能（Kimi/Wind 官方、Academic pack、FBSir 等）同样落在该仓库，但由 `.gitignore` 的 `skillsync` 标记区块排除，不入公开仓库、不参与 README 校验。

## 为什么这样设计（改动前必读）

所有决策都收敛到同一件事：**消除副本**。技能不能有副本，所以用链接；规则不能有副本，所以用分发；`.gitignore` 与 README 的一致性靠标记区块，不靠人工核对。

起点不是「同步做得不够好」。复制模式靠「记得同步」维持，而人会忘、脚本会漏——实测 79 份真实副本、29 个技能存了多份，能完全对上的只有 5 个。这是模式问题，不是执行问题。所以选的是**共享**而非**同步器**：不是让同步更可靠，而是让「同步」这个动作不存在。

| 判断 | 选了什么 | 选反了的代价 |
|---|---|---|
| 主库 | 用已有的 `70asunflower-skills`，不另建目录 | 公开仓库→第三方必须隔离；在 D 盘→C 盘重置不丢；已按 public/personal 分过类→「什么该入库」有现成标准。另建目录这些约束一个都不存在 |
| 链接粒度 | 逐技能 junction | 整目录链接省事，但每个 agent 被迫看到全部技能、agent 自己装的会混进主库、没法按 agent 过滤 |
| 冲突 | 隔离待人工定夺，不强行合并 | 取「最全的一份」可能覆盖某个 agent 里更新的改动；隔离才让首次迁移安全落地 |

**边界**：一台机器、用户级技能、你能控制所有 agent 的目录布局。多机、团队、项目级技能都要换方案。

**当前状态（2026-11-25）**：workbuddy / workbuddy-ai / codex / zcode / dsh / qoder / qoder-intl / 豆包 / claude / gemini 十渠道全 junction（74/74，claude 与 gemini 2026-11-25 接入）；antigravity 走声明式直挂。`skillsync.py doctor` 问题数 0。junction 拓扑与权属细则见主记忆 `skills-junction-architecture`。

## 命令

工具在仓库内 `scripts/skillsync.py`，配置在 `~/.agents/skillsync.json`。

```bash
python scripts/skillsync.py status        # 每个 agent 每个技能的状态矩阵
python scripts/skillsync.py scan          # 多份副本的漂移分类报告
python scripts/skillsync.py doctor        # 断链、链式嵌套、主库含链接；豁免项不计入问题数
python scripts/skillsync.py adopt         # 收编散落副本进仓库（默认 dry-run）
python scripts/skillsync.py link          # 把仓库技能分发到各 agent（默认 dry-run；--ensure 顺带建缺失的 agent 目录，需 --apply）
python scripts/skillsync.py gitignore     # 刷新 .gitignore 第三方区块（只减不增）
python scripts/skillsync.py prune         # 清理断链：技能删了、junction 还在（默认 dry-run）
python scripts/skillsync.py rules         # 公共底线(AGENTS.md) + 分 agent 适配(rules/<agent>.md) 分层分发（默认 dry-run）

python scripts/lint_skills.py             # 技能规范检查（只查自建技能，--all 连第三方；--strict 警告也失败）
python scripts/check_consistency.py       # README 与目录双向一致
```

**分层与过滤（避免机械同步）**：
- **规则分层**：`hub/AGENTS.md` 只放跨 agent 公共底线；各 agent 专属约束放 `hub/rules/<agent>.md`（如 `antigravity.md` 单独写入本地插件 `~/.gemini/config/plugins/antigravity-local-rules/rules/AGENTS.md`，与 `~/.gemini/GEMINI.md` 隔离不污染 Gemini CLI；`workbuddy.md` 专管 Low IL 沙箱删除检查）。
- **技能归属过滤**：在 `~/.agents/skillsync.json` 中用 `skill_only_agents`（白名单，如 WorkBuddy 专属技能）与 `exclude`（单 agent 黑名单）声明；`link --apply` 自动同步 Antigravity `skills.json` 的 `exclude` 并摘除无关 agent 上被排除的 junction。

安全约定：`adopt` / `link` / `prune` 默认只预演，加 `--apply` 才动文件；源目录只移动到 `_skillsync_backup/<时间戳>/`，绝不删除。

## 维护原则：更新即重构，禁止末尾追加

技能每次触发都会整篇读进上下文，篇幅直接等于成本：

- **默认动作是重构，不是新增**：新知识先判断归属——替换旧条目 / 合并进既有条目，确实开了新主题才新增。
- **每次更新都要能回答「删了什么」**：删掉版本变更日志、升级叙事、事故经过（只留规则）、跨技能重复规则、对执行无帮助的日期与出处。
- **同一规则只在一个技能里维护**，其余技能留一行指针，避免多处漂移。
- **瘦身顺序**：删叙事与日志 → 跨技能去重 → 最后再把代码抽到 `scripts/`。
- **长技能（>300 行）**优先把细节拆到 `references/` 或 `scripts/`，正文只留判断规则、症状索引与指针。

## 日常流程

**强制收尾三步**：任何技能改动（新增 / 删除 / 改名 / 改 frontmatter）做完，必须依次跑完下面三步，**`doctor` 不归零不算完成**：

```bash
python scripts/skillsync.py link --apply    # 新增技能补链接
python scripts/skillsync.py prune --apply   # 已删技能清断链
python scripts/skillsync.py doctor          # 必须回到「问题数: 0」
# 校验通过并显式路径提交后，同步 git push 推送远端（远端领先时先无冲突 pull --rebase）
```

**改技能**：直接编辑仓库里的文件，保存即生效，无需任何命令（若改了 frontmatter 仍跑收尾三步）。

**加技能**：

> **不要用内置 `skill-creator` 的默认路径**（`~/.codebuddy/skills/`）——该目录不在任何 agent 的扫描范围内，建了没人看得见。技能一律建在 `<主库>/<skill-name>/`，再用 `link --apply` 分发。

1. 在仓库建 `<skill>/SKILL.md`（frontmatter 必须有 `name` 与 `description`，`name` 与目录名一致）
2. 进了 README 表格（CI 强制双向校验）
3. `python scripts/skillsync.py link --apply` 分发到各 agent
4. **Antigravity 侧**：因 `~/.gemini/config/skills.json` 已直挂主库根目录，主库新增技能重载窗口或新开会话即可自动识别；若新增技能未建在主库（放置在外部独立目录），必须同步加到 `~/.gemini/config/skills.json` 的 `entries` 列表中。
5. 提交并 `git push`（`.git/hooks/pre-commit` 会自动跑一致性与结构闸门，见下节）

**删技能**：`git rm -r <skill>` → `link --apply` + `prune --apply` → `doctor` 回到 0。

主库把目录删了，各 agent 目录里那条 junction 就变成**空壳**——指向不存在的路径，
不报错，但 agent 会看到一个行为不可预期的技能条目。一次删 7 个技能会在 6 个 agent
目录里留下 42 条断链，`doctor` 只会逐条报，不会告诉你「删干净了没有」。

**还要 grep 旧名字**：别的技能正文里可能写着「画图 → 某某技能」，删了/改名了就成死指针，
而 `lint` 的 E6 只查路径、不查技能名，抓不到。删完跑一遍：

```bash
grep -rn "<旧技能名>" --include=SKILL.md .
```

改完再 `lint_skills.py`。

**从某 agent 目录吸收新技能**：`python scripts/skillsync.py adopt --only <skill> --apply`。

## 技能规范与提交闸门

规范的**唯一可执行定义**是 `scripts/lint_skills.py`，提交闸门会自动运行，有 error 直接拒绝提交：

- **三条硬要求（error）**：
  - `frontmatter`：`---` 开头、有 `name` 且与目录名一致、有 `description`
  - `description` 80–600 字：只写「做什么 + 何时用」，写长会被截断且费 token
  - 引用必须存在：正文引用的 `scripts/` 或 `references/` 下文件必须真实存在；有 `scripts/` 目录就必须在正文说明用法
- **六条建议（warning）**：
  - `SKILL.md` 超 300 行拆分到 `references/` 或 `scripts/`；目录不留 `__pycache__` / `.DS_Store`
  - description 或正文写明「何时用」（`Triggers:` 或「何时使用」段）
  - `references/` 和 `templates/` 每个文件都要在正文提到；`references` 保持一层深度（不互相嵌套内链）
  - 超过 100 行的参考文件顶部放 `## Contents`；人工核查全文术语一致

约定破了问题会立刻回来，所以把检查挂在提交上，而不是靠事后 `scan` 发现。`scripts/precommit.py` 装在 `.git/hooks/pre-commit`：

- `check_consistency.py` 失败 → **拒绝**（README 与目录必须双向一致）
- `lint_skills.py` 有 error → **拒绝**（frontmatter / description 80–600 字 / 正文引用断链 / BOM）
- 报出**新增**链式 junction → **拒绝**（baseline 的 `intentional` 是设计上不共享的第三方技能，`chained` 是待修欠账、目标为空）
- 真实副本数上涨 → 只**警告**（归集要人工判断，不该堵住提交）

判定原则是**只拦新增问题，不为历史欠账买单**——否则归集前的 76 份副本和 9 项链式会让任何提交都过不去。

```bash
cp scripts/git-hooks/pre-commit .git/hooks/pre-commit && chmod +x .git/hooks/pre-commit
python scripts/precommit.py --update-baseline   # 修好欠账后刷新豁免清单（只允许变短）
git commit --no-verify                          # 临时跳过
```

## 已知坑位

**Antigravity Windows 扫描机制**：Antigravity 底层在 Windows 下通过标准 `io/fs` 扫描，会跳过 `~/.gemini/config/skills/` 内部的二级 Junction 目录。因此 Antigravity 统一采用原生声明式配置 `~/.gemini/config/skills.json` 直接挂载主库真实路径，绕过子目录 Junction 限制。

**WorkBuddy 的指令通道不是 `AGENTS.md`**：它读的是用户级记忆文件——国内版与海外版均为 `~/.workbuddy{,-ai}/user-<id>-personal/MEMORY.md`，由 `rules --apply` 按通配展开写入同一个规则区块。

**Claude Code 的技能清单有预算上限，超了会被截断**：清单按上下文窗口的百分比分配字符预算
（`skillListingBudgetFraction` 默认 `0.01`，另有单条上限 `skillListingMaxDescChars` 默认 1536）。
注意预算是**按整个上下文池算的，不是按 `CLAUDE_CODE_MAX_CONTEXT_TOKENS` 那个数**：
本机设了 1M，但实测截断点在 **24.6k 字符**，反推池子约 2.5M。74 个技能描述合计 2.7 万字符，刚好压线。
症状是列表里靠后的技能**只剩名字没有描述**（本次从 video-shotcraft / visual-diagrams 起全被截）。
这不是技能坏了：frontmatter 逐个 YAML 解析 74/74 通过，`lint_skills.py` 也是 0 error。
正确处理是调 `~/.claude/settings.json` 的两个值（本机设为 `1536` 与 `0.04`，余量到约 10 万字符），
**不要去改技能描述、也不要删技能**来迁就它。

**dsh 的两条通道**：技能读 `~/.dsh/skills`（rank 400，junction 热生效，新增技能下一轮对话即可见）；规则读 `~/.dsh/AGENTS.md`。**不要同时写 `~/.agents/AGENTS.md`**——dsh 的全局指令链是 `~/.dsh/AGENTS.md` → `~/.agents/AGENTS.md` → 项目链，两处都写等于区块重复注入。

**豆包（DoubaoWork）三个同名目录只有一个能用**：用户级技能根是 `~/.agents/skills`（应用启动时按 `<根>/<子目录>` 收集，日志 `[agent_skill] local skills collection completed dir_count=N`，N 与目录数一一对应）。同一台机器上还有 `…\agent_mode\workspace\.skills`（云端技能包托管，会被远端清单对账清理）和 `.user_skills`（本地 USER 技能，会被当成待上传技能推到云端）——**往这两个里面挂 junction 等于制造副本，别用**。项目级 `<项目>/.agents/skills`、`<项目>/.doubaowork/skills` 可用，但只放本项目专属技能。

**豆包没有用户级指令文件**：它只读项目级 `<项目>/AGENTS.md`（`[ai.skill] readAgentsMd projectDir=…`，上限 `agents_md_max_read_bytes=131072`，128 KB）。所以它不在 `DEFAULT_RULE_TARGETS` 里（那里面都是机器级路径，写进公开仓库就成了别人的路径），改用本机 `~/.agents/skillsync.json` 的 `rules_targets` 覆盖：

```json
"rules_targets": { "doubao": ["D:\\Projects\\agent\\doubao\\AGENTS.md"] }
```

多项目就加路径（列表），或写通配 `D:\\Projects\\agent\\*\\AGENTS.md`——注意通配会把文件写进匹配到的**每个项目**。`rules --apply` 会把配置表和默认表合并，覆盖同名项、不影响其它 agent。

**豆包技能清单更新要重开会话**：日志是启动时打的，挂完新技能不重启看不到变化。想确认接入，别只看 `status` 有没有 doubao 列，去看 `dir_count` 是否等于 `~/.agents/skills` 下的目录数。

**`.gitignore` 区块只减不增**：早期按「目录存在但 git 未跟踪」自动判定第三方技能，结果把
自己新建的技能也一起扫了进去——从此进不了 git，而且没有任何提示（实测 31 个被排除的目录里
混着 8 个自建技能）。现在只保留已有条目、已跟踪的自动移出，新出现的一律不加，要排除得显式
`gitignore --add <name>`。判定第三方不能只看「未跟踪」，那和「刚建的」无法区分。

**断链判定不能用 `exists()`**：断链本身 `exists()` 就是 `False`，分不清「没有这个链接」和
「链接坏了」。要用 `is_link()` + `link_target()` + 目标存在性判断，删除用 `os.rmdir()`
（只摘重解析点，不递归、不碰目标）。

**链式链接**：junction 指向另一个 agent 的目录（如 workbuddy→zcode→codex）会造成三层套娃，中间一层挪动全断。所有链接必须直接指向仓库。`doctor` 会把这类问题列出，但 baseline 里 `intentional` 的会标成「已豁免」且不计入问题数——它和提交闸门读同一份基线，两边不会给出相反结论。

**冲突保护**：若某 agent 目录的真实副本与仓库正文（SKILL.md 去掉 frontmatter 后）不同，`link` 会自动隔离该技能，既不分发也不回链——因为分发会把仓库版本塞给别的 agent，回链会丢掉 agent 侧的改动。这类必须人工定夺。

**归集已有的真实副本**（`link` 会跳过它们，得手工做）：先比对 mtime——副本早于主库 = 主库更新，可安全替换；再把副本移进 `_skillsync_backup/<时间戳>/<agent>/`，原位 `mklink /J` 指向主库。**判断 junction 是否合规不能只看 `os.path.isjunction()` 或 `os.path.realpath()`**：链式 junction（`workbuddy → zcode → 主库`）前者也为 `True`、后者会解析到底掩盖两跳，必须比对 `os.readlink()` 的**直接目标**；另 `os.path.islink()` 对 junction 返回 `False`，`find -name SKILL.md` 也不跟随 junction（需直接测试目标 `SKILL.md` 可读）。

**漂移多是渠道差异，不是内容冲突**：zcode 的 skillhub 会往 frontmatter 注入 `display_name`/`visibility`/`metadata`，Claude 侧多 `locales/zh-CN.json`，还有完整仓库 vs 精简发布版之差（`fixtures`/`tests`/`__pycache__`）。`scan` 按「正文是否相同」分类，正文相同即可安全合并。

**旧脚本已废弃**：`scripts/sync_zcode_skills.py` 是单向复制（先 rmtree 仓库目录再 copytree），在 junction 布局下方向相反会覆盖仓库，已内置拒绝执行的硬保护。

**跨盘 junction**：仓库在 D 盘、agent 目录在 C 盘，属正常用法，已实测可读。D 盘不可用时 agent 会扫不到技能。

**link 静默跳过目录不存在的 agent**：在 `skillsync.json` 里注册了 agent ≠ 已接入——skills 目录
不存在时 `link` 不报错、不建目录，直接跳过，只有 `status` 末尾一行「未安装」能看出来
（zcode 就这样漏接过）。新增 agent 三步：登记 `agents` → `mkdir <skills 目录>` →
`link --apply`；或一步 `link --ensure --apply`。验证接入与否看 `status` 矩阵里有没有该列，
别看 link 的退出码。

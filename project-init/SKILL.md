---
name: project-init
description: 项目初始化、约束门禁、三层留痕与安全恢复器（v2.2.0）。当用户说“项目初始化、建个新项目、立规矩、生成 AGENTS.md、接管旧项目、整理项目、规范升级、检查项目、项目是不是乱了、记一条日志、建检查点、回滚恢复”时使用，即使没明说“初始化”；agent 进入已初始化项目收工前也可触发自检。围绕「记录、约束、可恢复性」立底线：git 管理与轻量 pre-commit 安全门禁、AGENTS.md 唯一规范来源、三层留痕（含非空模型名与交接恢复点）、正式产出无 AI 痕迹、禁止永久删除与非破坏性检查点恢复。支持 minimal/docs/software 预设、adopt 接管、upgrade 保自定义升级、check 巡检与 --fix、log_entry 结构化记日志、checkpoint 检查点与恢复、cleanup_candidates 只读清理清单。
---

# project-init —— 记录、约束与可恢复性

给 agent 开发的项目装上底线与机械门禁，其余结构让项目自己长。

| 支柱 | 底线与落地物 |
|------|--------------|
| **约束** | `git init` + 安全 `.gitignore`（默认拦截 `.env`/`*.pem`/`*.key`/`_trash/`）+ 轻量自包含 `.git/hooks/pre-commit`（拦截密钥文件、私钥片段、强加临时区、>30MB 大文件、硬伤副本名）+ `AGENTS.md`（唯一规范来源，v2.2.0） |
| **记录** | 三层留痕：`memory/MEMORY.md`（项目记忆 + **当前状态与恢复点**）、`memory/<日期>.md`（项目日日志）、每个正式文件同名 `.log.md`（兼容 `<主名>.log.md` 与 `<全名>.log.md`）；每条须带**非空 `模型：`**；提供 `log_entry.py` 一键追加 |
| **质量** | 正式产出与代码注释（含行尾注释）无 AI 痕迹、无 emoji、无正文修订历史、无占位残留（`lorem ipsum`/`此处省略`/`待补充完整`） |
| **可恢复性** | 禁止永久删除与 `git reset --hard` / `git add -A`；提供 `checkpoint.py` 打 `ckpt/*` 检查点并在恢复前自动创建 `backup/before-restore-*` 备份分支 |

**不立**的部分：目录结构（项目在结构表自己声明）、要不要建 PRD/Design/TDD（只有 `software` 预设才要）、agent 入口文件（谁用谁建）。

## 何时必须触发（硬规则，不靠用户开口）

只要出现下列动作，**第一件事是跑本 skill，不要先建目录、先写文件**：

- 新建项目 / 新建仓库 / 「帮我起个项目」/ 在空目录开工
- 接管、整理、规范化一个已有项目
- 用户问「项目是不是乱了 / 有没有 AI 痕迹 / 建个检查点 / 恢复到上一版」

跑完**立即用 `project-review` 跑一次基线审查**，把起始分数记进当日日日志，此后阶段性复查。

## 首次使用：把触发规则写进全局记忆

```bash
python -B "<本skill>/scripts/ensure_rule.py"          # 先看哪些 agent 没登记（支持 --json）
python -B "<本skill>/scripts/ensure_rule.py" --apply  # 幂等写入（覆盖本机各用户级 agent，故意跳过 ~/.agents 防 dsh 重复注入）
```

规则正文唯一来源是 `assets/global-rule.md`；跑完告知用户「已把新建项目规则写进 N 个 agent 的全局记忆」。

## 结构预设

| profile | 建的目录 | 适用 |
|---------|----------|------|
| `minimal`（默认） | 仅 `memory/` | 笔记、调研、单文件小工具、还没定型的项目 |
| `docs` | `memory/ docs/（含 docs/assets/） tmp/` | 文档/报告/论文/方案类项目 |
| `software` | `memory/ docs/（含 assets/、features/） code/ tmp/` + PRD/Design/TDD/开发进度 | 正经写代码的项目 |

可反复 `--dirs "assets:图片素材"` 追加顶层目录；拿不准就用 `minimal`。

## 用法（纯 Python 标准库，建议加 `-B`）

### 场景一：新项目初始化 / 安装安全门禁

```bash
python -B "<本skill>/scripts/init_project.py" "<项目目录>" --model "<模型官方名>"
#   --profile minimal|docs|software   结构预设
#   --dirs "a:用途"                   追加顶层目录（可反复）
#   --type 软件|文档|混合              含「软件」启用开发流程
#   --stack "Python 3.12 + FastAPI"   技术栈写入 AGENTS.md
#   --for none|all|claude,cursor      agent 入口（默认 none，按需自建）
#   --no-hook / --install-hook        跳过或单独安装/更新 pre-commit 安全门禁
#   --json / --force / --no-git / -v
```

首次提交按本次创建的显式路径 `git add -- <paths>`（绝不 `git add -A`），临时用 `--model` 署名。

### 场景二：接管已有项目 / 规范模板升级

```bash
python -B "<本skill>/scripts/init_project.py" "<目录>" --adopt --model "..."         # 补底线+安全 .gitignore+出迁移建议
python -B "<本skill>/scripts/init_project.py" "<目录>" --adopt --apply --model "..." # 执行无争议移动（需人工项不动）
python -B "<本skill>/scripts/init_project.py" "<目录>" --upgrade [--json]            # 比对 diff 写 tmp/，自动保留自定义章节
```

### 场景三：结构化留痕与交接恢复点（`log_entry.py`）

避免手改漏填 `模型：` 或写乱格式，**只追加绝不覆盖旧日志**：

```bash
python -B "<本skill>/scripts/log_entry.py" "<目录>" --file code/auth.py --daily --model "<模型>" \
  --title "修复鉴权" --summary "补齐过期校验" --reason "回归缺陷"
python -B "<本skill>/scripts/log_entry.py" "<目录>" --decision "改用 SQLite" --reason "单机零运维" --model "<模型>"
python -B "<本skill>/scripts/log_entry.py" "<目录>" --handoff --stage "接口完成" --verify "pytest" --next "补单测"
```

### 场景四：安全检查点与非破坏性恢复（`checkpoint.py`）

重大重构前留检查点，改坏时一键安全回退：

```bash
python -B "<本skill>/scripts/checkpoint.py" save "<目录>" --msg "完成登录接口" --model "<模型>"
python -B "<本skill>/scripts/checkpoint.py" list "<目录>" [--json]
python -B "<本skill>/scripts/checkpoint.py" restore "<目录>" <ckpt-tag>          # 默认只读预演，打印 diff 统计
python -B "<本skill>/scripts/checkpoint.py" restore "<目录>" <ckpt-tag> --apply  # 自动先建 backup/before-restore-* 分支再恢复
```

`save` 默认要求工作区干净且巡检 0E，并在 `memory/MEMORY.md` 同步更新「最近健康检查点」；`restore --apply` 绝不执行 `git reset --hard`（加 `--branch` 可切独立恢复分支，加 `--stash` 自动暂存未提交改动）。

### 场景五：巡检与无争议修复（`check_project.py`）

```bash
python -B "<本skill>/scripts/check_project.py" "<目录>" [--json]
python -B "<本skill>/scripts/check_project.py" "<目录>" --fix --model "<模型>" [--json]
python -B "<本skill>/scripts/check_project.py" --scan "<工作区根>" --depth 2 [--json]
```

- **[E] 底线级**：非 git 仓库；缺 `AGENTS.md` / `MEMORY.md` / 项目日日志；日志缺 `模型：` 或留空；正式文件缺同名 `.log.md`（豁免原件快照、`__init__.py`、`*.d.ts`/`*.map`/`*.lock`）；版本副本增殖（`code/` 仅拦 `_bak`/`_backup`/`_副本`/`_最终` 等，不误伤 `api_v2.py`）；命名硬伤；AI 痕迹 / 占位残留 / emoji；密钥文件入库；台账与功能文档状态不一致。有 E 退出码 1。
- **[W/I] 建议与提示**：目录/根条目未登记、文件名含日期、`模型：` 写「未声明」、缺顶层文档、非 UTF-8、未入库临时区被 git 跟踪、日日志过期、未安装 pre-commit 门禁。豁免 `docs/审查报告.md`。
- **`--fix`**：补目录、`MEMORY.md`、当日日志、缺失 `.log.md`、顶层文档与功能文档骨架（已有日志只追加绝不覆盖；骨架状态对 `开发中`/`待测试` 自动对齐台账；`--fix --json` 输出合法单 JSON 对象）。

### 场景六：清理候选（只列不删）

```bash
python -B "<本skill>/scripts/cleanup_candidates.py" "<目录>" [--keep-backups 1] [--json]
```

自动跳过 `.git/`、`node_modules/`、`.venv/`、`docs/releases/`；旧 PDF 与版本副本仅在同一主链内比较，不误伤不同主题文件。清单经用户确认后按回收站硬规则分批删除。

## 初始化之后（触发本 skill 的 agent 必做）

1. 读项目内生成的 `AGENTS.md` 全文，本会话严格遵守。
2. 按需建自己的薄入口（对照 `AGENTS.md` 第 7 节，只建自己那一个）。
3. 立即用 `project-review` 跑一次基线审查，并将起始分通过 `log_entry.py --daily` 记入当日日日志。
4. 向用户简报：所选 profile、建了哪些目录与安全门禁、当前哪些占位待补。

## 自定义与回归测试

- 共享常量与门禁脚本：`scripts/_common.py`；规范正文：`assets/AGENTS.template.md`；全局规则：`assets/global-rule.md`。
- 自动化测试套件：`python -B "<本skill>/tests/test_project_init.py"`（8 项端到端回归，覆盖初始化、巡检准确度、`--fix --json`、`pre-commit` 拦截、`--adopt`/`--upgrade`、`log_entry`、`checkpoint` 非破坏性恢复、`cleanup_candidates`、`ensure_rule`）。

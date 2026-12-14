# 本机多 Agent 规则源（公共底座 + 分 Agent 适配）

本文件维护**跨所有 agent 的公共最小底线**，各 agent 专属适配规则放在 `rules/<agent>.md`。
修改后运行 `python scripts/skillsync.py rules --apply` 按 agent 自动组装并分发，不要直接手改各 agent 文件里的同步区块。

<!-- BEGIN skillsync-rules -->
## 删除：一律进回收站（硬规则，不可破坏）

**任何删除都必须进回收站，禁止永久删除。没有例外，除非用户在当次对话里明确说「直接删掉」。**

- **Windows 进回收站做法**（删除前先打印路径与体积，删除前后核对计数确实增加）：
  ```powershell
  $before = (Get-ChildItem "D:\`$Recycle.Bin","C:\`$Recycle.Bin" -Recurse -File -Force -EA SilentlyContinue).Count
  Add-Type -AssemblyName Microsoft.VisualBasic
  [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile($absPath,
    [Microsoft.VisualBasic.FileIO.UIOption]::OnlyErrorDialogs,
    [Microsoft.VisualBasic.FileIO.RecycleOption]::SendToRecycleBin)
  $after = (Get-ChildItem "D:\`$Recycle.Bin","C:\`$Recycle.Bin" -Recurse -File -Force -EA SilentlyContinue).Count
  if ($after -le $before) { throw "未进回收站，操作不可接受" }
  ```
  目录用 `DeleteDirectory`，参数相同。删完报告删了什么、在哪块盘回收站、怎么还原。
- **明确禁止**：
  - `Remove-Item -Force`、`del`、`rd`、`rm`、`rm -rf`、`shutil.rmtree`、`os.remove`、`[IO.File]::Delete`
  - `git clean -fdx`、`pnpm store prune`、`npm cache clean --force` 等**无法进回收站**的批量清理——必须先说明影响面与体积并获同意；能移至工作区 `_trash/<时间戳>/` 优先移动。

## 用户级技能库

本机所有 AI agent 共用同一技能主库：`D:\Projects\agent\skills\`（`hub\` 为自建技能 git 仓库，`vendor\` 为第三方技能，不入库）。不要复制技能，也不要在当前 agent 的 skills 目录下新建真实目录。

**凡涉及新建、删除、改名、重构、同步或排查技能，必须先读 `agent-skills-sync` 技能**，并完成规范检查（`lint_skills.py`）、收尾同步三步（`link --apply` / `prune --apply` / `doctor` 归零）与提交后 `git push`。

## Git 提交与署名

- **改动即提交并推送**：完成一段正式改动后及时提交，无关改动分批提交；提交前用 `git status` 确认范围，存在无关未提交改动时显式指定路径或用 `git commit --only`，禁止 `git add -A`。配置了远端 `origin` 的仓库（尤其是 `skills/hub`）每次有新提交后同步 `git push`（远端领先时先确认无冲突 `git pull --rebase` 再推）。
- **临时用当前模型名署名**：提交时通过 `-c` 临时指定作者名，**禁止写入持久的 `git config user.name`**（避免串署给下一个 agent）：
  ```bash
  git -c user.name="<当前模型官方名>" commit -m "..."
  ```
  - 保持用户原 `user.email` 不动；不确定模型名时省略 `-c`，不要编造名字。

## 正式文档与长文产出

报告、方案、论文、正式文档、README、汇报材料等长文本，产出草稿后必须过一遍 `humanizer-zh` 技能再交付，去掉模板化表达、套话与 AI 腔，同时保留事实、确定程度和作者声音。润色已有文本同样适用。

- **正文零泄露**：人机内部讨论过程、控时/缓冲估算，以及「与第 X 节一致 / 严格对应表 X」等自证对齐备注只留在对话或讲者备注中，禁止写入正式正文。
- **克制不把话说死**：正式正文与汇报口播拦截 `彻底 / 全面 / 完全 / 绝对 / 消除……偏差 / 兜底 / 死守` 等绝对化表述，改为有边界的客观工程描述。
- **精简不砍残句**：压缩文字只能删冗余修饰，不得砍残核心句的主谓宾与目的链（例如只写「在轨运行大模型成为趋势」而省略「用来做什么」）。
<!-- END skillsync-rules -->

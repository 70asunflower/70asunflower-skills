# 本机技能库使用规则

本文件是**唯一权威源**。修改这里，然后运行 `python scripts/skillsync.py rules --apply`
把下面标记区块的内容分发到各 agent 的全局指令文件。

不要直接去改各 agent 的 `CLAUDE.md` / `AGENTS.md` / `GEMINI.md` 里的同名区块——下次分发会被覆盖。

<!-- BEGIN skillsync-rules -->
## 删除：一律进回收站（硬规则，不可破坏）

**任何删除都必须进回收站，禁止永久删除。没有例外，除非用户在当次对话里明确说「直接删掉」。**

### 为什么不能只写 `SendToRecycleBin`

Windows 要求 **Medium 及以上完整性级别**才能写 `$Recycle.Bin`。被沙箱（Low IL，`S-1-16-4096`）限制的进程调用
`[Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile(..., SendToRecycleBin)` 或 Shell 的 `delete` 动词时，
系统**拒绝移动后静默降级为永久删除，并且返回成功**。实测：沙箱下删除，回收站文件数不变，文件已消失且不可恢复。

### 正确做法（三步，缺一不可）

1. **先确认完整性级别**，Low 就直接停下，不要删：
   ```powershell
   whoami /groups | Select-String "Mandatory Label"   # Low = 不能安全删除
   ```
2. **用全盘访问执行删除**（沙箱下无法进回收站），并核对回收站确实多出条目：
   ```powershell
   $before = (Get-ChildItem "D:\`$Recycle.Bin","C:\`$Recycle.Bin" -Recurse -File -Force -EA SilentlyContinue).Count
   Add-Type -AssemblyName Microsoft.VisualBasic
   [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile($absPath,
     [Microsoft.VisualBasic.FileIO.UIOption]::OnlyErrorDialogs,
     [Microsoft.VisualBasic.FileIO.RecycleOption]::SendToRecycleBin)
   $after = (Get-ChildItem "D:\`$Recycle.Bin","C:\`$Recycle.Bin" -Recurse -File -Force -EA SilentlyContinue).Count
   if ($after -le $before) { 报错：未进回收站，操作不可接受 }
   ```
   目录用 `DeleteDirectory`，参数相同。
3. **报告可恢复性**：删完告诉用户删了什么、在哪块盘的回收站、怎么还原。

### 明确禁止

- `Remove-Item -Force`、`del`、`rd`、`rm`、`rm -rf`、`shutil.rmtree`、`os.remove`、`[IO.File]::Delete`
- `git clean -fdx`、`pnpm store prune`、`npm cache clean --force` 这类**无法进回收站**的批量清理——
  必须先跟用户说明影响面与体积，得到同意才执行；能改为「移动到工作区 `_trash/<时间戳>/`」的优先那样做。
- 删除前不打路径和体积、删除后不核对结果，就直接说「已清理」。

## 用户级技能库

本机所有 AI agent 的用户级技能共用同一主库：`D:\Projects\agent\skills\`（`hub\` 为自建技能 git 仓库，`vendor\` 为第三方技能，不入库）。各 agent 目录均为指向主库的链接或直挂，不要复制技能，也不要在当前 agent 的 skills 目录下新建真实目录。

**凡涉及新建、删除、改名、重构、同步或排查技能，必须先读 `agent-skills-sync` 技能**，并遵循其重构原则、规范检查（`lint_skills.py`）与收尾同步三步（`link --apply` / `prune --apply` / `doctor` 归零）。

## Git 提交与署名

- **改动即提交**：完成一段正式改动后及时提交，无关改动分批提交；提交前用 `git status` 确认范围。
- **临时用当前模型名署名**：提交时通过 `-c` 临时指定作者名，**禁止写入持久的 `git config user.name`**（避免串署给下一个 agent）：
  ```bash
  git -c user.name="<当前模型官方名>" commit -m "..."
  ```
  - 保持用户原 `user.email` 不动；不确定自己叫什么时省略 `-c`，不要编造名字。

## 写长文

报告、方案、论文、正式文档、README、汇报材料等长文本，产出草稿后必须过一遍 `humanizer-zh` 技能再交付，去掉模板化表达、套话与 AI 腔，同时保留事实、确定程度和作者声音。润色已有文本同样适用。
<!-- END skillsync-rules -->

## Antigravity 专属规则

### 大文件与长内容：分小步写入（防长流断连）

本机经本地代理调用模型，单次流式输出过长（>60 秒或数千 tokens）易触发 `tls: bad record MAC` / 连接中断，导致整步回滚并陷入重试死循环。

- **拆分阈值**：预计单次写入超过 ~150–200 行代码或 ~2000 字长文本时，**禁止一次性在一个 `write_file` 里输出完**，也不要在同一轮并发多个大 `write_file`。
- **拆写做法**：
  - **多模块拆分**（首选）：按功能或章节拆成多个小文件（如分片模块 + 轻量汇总入口），每轮只写 1 个小文件，写完即落盘。
  - **分段追加**：必须单文件时，先写骨架，再用 `write_file`（`Append: true`）或 `edit_file` 分批补齐。
  - **增量复用**：已有旧版脚本/文档时，优先复制后做小范围 `edit_file`，避免整文件重写。
- **断流自救**：同一写入步骤因流中断重试失败一次后，**必须立即拆小块重写**，禁止原样重复大输出。

### 技能与规则机制

- Antigravity 技能由 `~/.gemini/config/skills.json` 原生直挂主库并通过 `exclude` 过滤非本端技能（Windows 下不扫描子目录 junction）；新增或修改跨 agent 技能后仍须按 `agent-skills-sync` 跑同步收尾。
- 全局规则受单文件 24 KB 与总规则 20,000 tokens 预算约束；公共规则在 `~/.gemini/GEMINI.md`，本专属规则通过 `~/.gemini/config/plugins/antigravity-local-rules/` 隔离加载（不污染 Gemini CLI）。

# OS Sync — 8+1 Life OS 管道细则

消息以 `os `（不区分大小写）开头时进入本管道，同步到结构化 Notion 数据库。**与 Page Sync 严格互斥，绝不串线**（无 `os ` 前缀一律走 Page Sync，即使内容很短）。

## Contents

- Command Routing
- Attribute Syntax
- Content vs Notes
- Smart Inference
- Multi-Event Split & Case Rules
- AI Execution Flow
- Diary → OS Update（见 `lifeos-update.md`）

---

## Command Routing

直接调用 `python scripts/os_entry.py "<完整 os 消息>"`（**不需要** `.pending_content.txt`）：

| 触发 | 命令 | 目标数据库 | 说明 |
|---|---|---|---|
| `os l` / `os log` / `os 记录` | 活动记录 | Daily Log | 记录做了什么，可带属性 |
| `os i` / `os idea` / `os 灵感` | 灵感捕捉 | Idea Inbox | 快速捕捉想法 |
| `os h` / `os habit` / `os 打卡` | 习惯打卡 | Habit Log | 标记习惯完成 |
| `os hs` / `os streaks` | 查看 streak | Habits | 更新并显示连续天数 |
| `os 今天` | 今日摘要 | Daily Log | 查看今日活动 |
| `os 本周` | 本周汇总 | Daily Log | 近 7 天活动 |
| `os 桶 @身体` | 桶查询 | Daily Log | 某桶近 14 天记录 |
| `os 灵感列表` | 灵感列表 | Idea Inbox | 查看未处理灵感 |
| `os 周报` / `os wr` | 周回顾 | Weekly Review | Agent 生成周报 |
| `os 月报` / `os mr` | 月复盘 | Periodic Review | Agent 生成月报 |
| 「更新 OS」/「整理日记到 OS」 | 日记回填 | Daily Log + Weekly Review | 读 `lifeos-update.md`，落库用 `os_batch.py` |

---

## Attribute Syntax

空格分隔，由 `scripts/os_parser.py` 解析（桶名支持中英文如 `@身体` = `@Body`，不区分大小写）：

| 属性 | 语法 | 示例 |
|---|---|---|
| 桶 | `@桶名` | `@身体` `@Learning` |
| 能量 | `energy:h/m/l` | `energy:h` (高/中/低) |
| 心情 | `mood:great/good/neutral/low/terrible` | `mood:good` |
| 时长 | `duration:N` | `duration:30` (分钟) |
| 来源 | `source:xxx` | `source:ai` `source:book` |
| 紧急度 | `urgency:now/thisweek/later` | `urgency:now` |
| 备注 | `note:xxx` / `备注:xxx` | `note:天气不错` |

---

## Content vs Notes

- **Content（标题）**：一句话「做了什么」（如「写作 320 字」「晨跑 5 公里」）。
- **Notes（备注）**：感受、细节与对不上枚举选项的原话（如「状态不错，挺有成就感」）。

示例：`os l 写作320字，状态不错挺有成就感 @学习 energy:h` → Content `写作320字`，Notes `状态不错，挺有成就感`。

---

## Smart Inference

消息未显式给属性时按关键词推断；匹配不到桶就留空，绝不替用户建新桶：

- **Energy**：累/没劲/困 → `energy:l`；一般/还行/正常 → `energy:m`；精神好/精力充沛/有干劲 → `energy:h`。
- **Mood**：开心/有成就感/爽 → `mood:good` 或 `great`；一般/还行 → `mood:neutral`；烦/难受/焦虑/低能量 → `mood:low` 或 `terrible`。
- **Bucket**：跑步/健身/运动/饮食/睡眠 → `@身体`；读书/上课/论文/学习/课程 → `@学习`；工作/项目/写代码/开会/赚钱 → `@赚钱`；家人/父母/视频通话 → `@家庭`；朋友/聚会/社交 → `@社交`；冥想/日记/独处/正念 → `@精神`；开源/帮助/指导/公益 → `@服务`；游戏/旅行/玩/放松 → `@玩乐`。

---

## Multi-Event Split & Case Rules

- **多事件拆分**：一条 `os ` 消息含多件事时，拆成多条 `os l` 分别调用 `os_entry.py`。
- **Notion API 精确大小写**：`Energy` = `High/Medium/Low`；`Mood` = `Great/Good/Neutral/Low/Terrible`；Daily Log 属性名 `Content, Date, Energy, Duration_min, Bucket, Adventure, Mood, Notes`。
- **禁写字段**：公式/rollup 字段（`OverallScore`、`TotalCompletions`、`Avg_*`）与 `Place` 跳过不写。

---

## AI Execution Flow

1. 确认消息以 `os ` 开头（否则停下，交回 Page Sync）。
2. 无显式属性时推断 bucket / energy / mood / duration，拆开 Content 与 Notes。
3. 执行 `python scripts/os_entry.py "<补全后的完整 os 消息>"`。
4. 按 `OK|` / `INFO|` / `ERROR|` 协议回报用户。

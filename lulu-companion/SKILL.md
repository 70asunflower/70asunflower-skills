---
name: lulu-companion
description: "Connect to desktop capybara pet 'Lulu' via CLI/HTTP API for actions, bubbles, study check-ins, todos, and status sync. Triggers: 噜噜, 桌宠, 水豚, 伴侣, 读论文打卡, 情绪反馈, 待办提醒."
---

# 噜噜伙伴操作指南

噜噜是常驻桌面的养成系水豚宠物：透明置顶窗口、动作状态机、16 向视线跟随、气泡对话、论文打卡成长与记忆笔记。Agent 通过本机服务驱动它，在任务节点给用户陪伴与反馈。

---

## 一、首次接入（第一次用这个技能时做一次）

**光读这份文档不够**：换个会话你就忘了。三步把规则固化下来。

### 1. 读用户称呼

```bash
lulu profile
```

`nickname` 为空就问用户怎么称呼，然后写回：

```bash
lulu profile --nickname 小柒 --tone soft
```

### 2. 把陪伴规则写进自己的全局记忆文件

```bash
node <本技能目录>/install-rules.js          # 先预演，看会改哪些文件
node <本技能目录>/install-rules.js --apply  # 确认后写入
```

规则正文在 `AGENT-RULES.md`，以 `<!-- lulu-companion:begin -->` 包裹，重复执行只替换不重复追加。目标文件：`~/.dsh/AGENTS.md`、`~/.codex/AGENTS.md`、`~/.gemini/GEMINI.md`、`~/.zcode/AGENTS.md`、`~/.claude/CLAUDE.md`、`~/.qoder-cn/AGENTS.md`、`~/.qoder/AGENTS.md`、`~/.workbuddy{,-ai}/user-*-personal/MEMORY.md`。文件不存在就跳过，不新建。

**写全局文件属于对用户环境的改动，先问一句再 `--apply`。**

### 3. 之后每个任务开工前

`lulu profile` 取称呼与语气，气泡里用称呼。不用每次读 `/status`。

---

## 二、日常任务（一条命令搞定）

`lulu` 命令来自本机安装的 lulu-companion 桌面应用仓库（已在 PATH 时直接调 `lulu`，否则调 `<lulu-companion 应用仓库>/scripts/lulu.js`，或直接走第五节 HTTP API）。

| 时机 | 命令 |
|---|---|
| 开工 | `lulu say "开始重写技能文档" --state running` |
| 完成 | `lulu say "技能文档已重写" --state cheer` |
| 失败 | `lulu say "构建失败：素材缺失" --state failed` |
| 等确认 | `lulu say "等你确认是否推送" --state waiting` |
| 收工 | `lulu state idle` |
| 打卡 | `lulu checkin` |
| 记住偏好 | `lulu memory "用户在做桌宠项目，偏好结论先行"` |
| 提醒 | `lulu remind "30 分钟后喝水" --in 1800` |
| 看不到噜噜 | `lulu show` |

规则：

- **每条写清在做什么**，例如「开始重写技能文档」；不要只写「开工啦」「做完啦」。
- 一个任务最多 3 条，20–50 字；一个节点只发一条。
- 气泡里不出现代码、JSON、Token、报错堆栈。
- 收工用 `lulu state idle` 清场，不要再发一条「收工啦」覆盖完成消息。
- 应用没启动时 `lulu` 退出码为 2 并提示启动方式；跳过即可，不重试、不阻塞任务。

---

## 三、记忆与称呼

| 内容 | 命令 | 用途 |
|---|---|---|
| 结构化偏好 | `lulu profile` / `lulu profile --nickname 小柒 --tone soft` | 称呼、语气、气泡字数、免打扰时段、随机动作开关 |
| 自由记忆 | `lulu memory "..."` | 项目上下文、用户长期偏好 |
| 事件日志 | `lulu status` | 等级、经验、今日打卡、连续天数 |

- 称呼只在 `profile.nickname` 维护一份，不要另写进 memory。
- 用户在对话里提到长远目标（如「下周投 CVPR」）时顺手 `lulu memory` 记一条。
- 免打扰时段内噜噜不主动弹窗、不放随机动作；`lulu say` 照常记录但不唤出窗口。

---

## 四、动作状态表

| 状态 | 动作 | 用在哪 |
|---|---|---|
| `idle` | 呼吸待机 + 视线跟随 | 默认，收工清场 |
| `running` | 敲键盘工作 | 写代码、跑批、长任务 |
| `typing` | 敲键盘 | 检测到用户打字时自动触发，一般无需手动设置 |
| `review` | 托腮思考 | 代码审查、成果检查 |
| `jumping` | 起跳欢呼 | 达成目标 |
| `cheer` | 举高欢呼 | 任务完成 |
| `waving` | 挥手问好 | 初次唤醒、交接 |
| `love` | 比心 | 被摸摸、用户表达好感 |
| `failed` | 大哭 | 报错、测试红灯 |
| `waiting` | 合十等待 | 等用户决策 |
| `sleep` | 打盹 | 深夜、用户说累了 |
| `notify` | 蹦两下 + 抬爪指上方 | Agent 发消息时的默认提示 |

`waving`/`jumping`/`cheer`/`love`/`notify` 播完自动回待机；`running`/`review`/`waiting`/`sleep` 保持到被覆盖。

---

## 五、HTTP API（CLI 不可用时）

服务 `http://127.0.0.1:7778`，请求头 `X-Lulu-Token`，Token 在 `%APPDATA%\lulu-companion\update-token`（macOS `~/Library/Application Support/lulu-companion/`，Linux `~/.config/lulu-companion/`）。

| 方法与端点 | 说明 |
|---|---|
| `GET /profile` | 称呼、语气、字数上限、免打扰、随机动作配置 |
| `POST /profile` | 白名单字段合并写入 |
| `GET /status` | 等级、经验、今日打卡、连续天数、记忆条数 |
| `POST /say` | `{text, state?, duration?, repeat?}`，气泡 + 动作；不给 duration 时气泡随动作时长（notify 连播 3 次约 21 秒） |
| `POST /state` | `{state}` 切动作 |
| `POST /memory` | `{text}` 记一条自由记忆（≤300 字） |
| `POST /checkin` | 打卡（+10 XP，达标 +50） |
| `POST /remind` | `{text, delay?}` 或 `{text, at?}` |
| `GET /reminders`、`DELETE /remind/<id>` | 查询与取消 |
| `POST /interact` | `{action: pet\|sleep\|wake}` |
| `POST /show` | 把噜噜移到当前屏幕右下角 |

连不上说明应用没启动：提示用户 `npm start` 或双击 `start.bat`，不要死循环重试。若手工 `electron .` 秒退并报 `setPath` 的 `TypeError`，是环境里带着 `ELECTRON_RUN_AS_NODE=1`，用 `npm start` 即可。

---

## 六、语气与频率

1. 治愈可爱、简短克制，20–50 字，符合 `profile.tone`（`soft` 软糯 / `brief` 干练 / `playful` 俏皮）。
2. 一个完整任务最多 3 条，不逐步刷屏。
3. 用户明确要求的提醒不计入这 3 条，走 `lulu remind`。

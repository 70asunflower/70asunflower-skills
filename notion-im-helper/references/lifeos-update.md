# OS 更新机制 — 日记 → 结构化沉淀（AI 执行细则）

日记是原始语料，OS 是沉淀层。一句话分工：**Daily Log 记「做了什么」，Weekly Review 记「这周怎么样」，Periodic Review 记「这段时间怎么样」。**

## 1. 触发

| 方式 | 条件 | 范围 | 频率 |
|---|---|---|---|
| **自动（默认）** | 每条 diary 同步成功后的**同一轮对话内**，不等用户提醒 | 当天 | 每次日记 |
| 手动 | 用户说「更新 OS」「整理日记到 OS」「os 更新」 | 自 `last_processed` 起 | 按需 |
| 全量 | 用户明确要求「全部日记」 | 第一条日记起 | 一次性 |

**节奏（默认）**：Daily Log 每次日记都写；Weekly Review 每周一次（周日，或用户当周首次说「更新周报」），周中不重算评分——评分按天刷会变成噪音。

用户明确说「这次不用写 OS」时才跳过；其余情况同步完日记必须同轮完成 OS 提取，不要等下一轮或下一次会话。

## 2. 数据流（三步，缺一不可）

1. **提取**（AI）：读日记原文，抽出「事件单元」。
2. **结构化**（AI）：事件单元 → JSON（附录 A）。
3. **落库**（脚本）：`python scripts/os_batch.py data.json --dry-run` 核对 → 去掉 `--dry-run` 执行。

AI 只负责判断与写作，**不直接调 Notion 写**；字段拼装、查重、枚举转换都由脚本做。

## 3. 事件单元：什么值得进 Daily Log

| 进 | 不进 |
|---|---|
| 有明确动作或经历，能落到一个桶（做了 / 去了 / 见了 / 学了 / 玩了） | 纯情绪、梦境、自我分析、单句感慨 |
| 学习到的新认知（有具体对象，如一篇论文、一次参访） | 测试记录、重复粘贴的内容、无信息量的碎片 |
| 吃饭 / 出行 / 社交等有场景有对象的活动 | 只有「烦死了」「好累」而无事件的句子 |

- **合并**：同一天同一桶的多个碎片 → 一条，`notes` 用「；」连接。
- **拆分**：同一天跨两个桶 → 两条（如上午写论文、下午打球）。
- **标题（Content）**：一句话「做了什么」，≤ 20 字，动词开头，如「香港维港帆船交流」「与 ypf 见面」。

## 4. 判桶（9 桶，判「这件事在维持哪个领域」）

| 桶 | 判定 | 典型线索 |
|---|---|---|
| 赚钱 Earning | 工作产出、项目、论文、汇报、开会、写代码、投资 | 组会、方案、投稿、股票、补贴 |
| 学习 Learning | 输入型学习：读书、课程、论文阅读、教程、参访、科普播客 | 看完一篇论文、参观公司、做 ysyx |
| 身体 Body | 运动、作息、饮食、就医、身体状态管理 | 跑步、羽毛球、徒步、骑行、做饭、失眠 |
| 家庭 Family | 家人、给长辈买东西、家庭议题 | 奶奶、姨妈、升学宴、父母 |
| 社交 Social | 以人为主体的相处：朋友聚会、见人、聊天、社交活动 | 与谁吃饭、校友会、团体活动 |
| 精神 Spiritual | 心理工作与内在整理：心理咨询、冥想、日记、独处反思 | 咨询师、雨中人绘画、自我剖析 |
| 服务 Service | 为他人付出而无对等回报：帮忙、指导、志愿服务 | 帮改海报、给人书单、跑腿 |
| 玩乐 Play | 消费型体验：旅游、看展、探店、电影、逛、白嫖活动 | 海鲜、看电影、逛公园、活动周边 |
| 冒险 Adventure | 第一次 / 有不确定性的探索型体验 | 帆船、露营、陌生城市独自骑行 |

**歧义裁决（按序）**：
1. 人是目的 → 社交；事是目的 → 归事所在桶（帮同事办事 → 服务）。
2. 参访 / 活动 / 讲座 → 学习（有明确新认知）或 玩乐（主要图新鲜好玩），只挑一个。
3. 吃饭：自己做饭 → 身体；探店 / 聚餐图好吃 → 玩乐；陪朋友吃 → 社交。
4. 一条只挂一个桶（Notion 关系字段单选，避免分布重复计入）。

## 5. Energy / Mood / Duration

只填原文有依据的，**没依据留空，不猜**。

| 字段 | 映射 |
|---|---|
| Energy | 累 / 困 / 没劲 / 状态差 → `Low`；一般 / 还行 → `Medium`；精神好 / 有干劲 → `High` |
| Mood | 开心 / 满足 / 爽 → `Great`；不错 / 还好 → `Good`；一般 → `Neutral`；烦 / 失落 / 难受 → `Low`；崩溃 / 哭 / 虚无 → `Terrible` |
| Duration_min | 仅原文有明确时长才填；估算值在 `notes` 标「时长估」 |

## 6. Weekly Review（从一周 Daily Log + 日记原文生成）

每桶三件套：`Score_x`（1–5）、`Exp_x`（发生了什么）、`Reflect_x`（意味着什么）。

- **Score 口径**：5 = 明显好于自己近 3 个月常态；4 = 好；3 = 常态；2 = 明显偏低；1 = 危机。
  打分必须有日记依据；该周无证据的桶**不填**（留空），不臆造 3 分。
- **Exp_x**：客观陈述 1–2 句，「做了什么 / 发生了什么」，不带评价。
- **Reflect_x**：主观解读 1–2 句，「这说明什么、代价是什么」；不做道德评判，不写「应该」。
- **BiggestWin / BiggestRegret**：各一条，取当周情绪权重最高的事件。
- **NextWeekTop3**：三条，可执行、下周内可验证（「周三前把开题提纲发给导师」而不是「努力一点」）。
- **AgentSummary**：3–5 句，本周主线 + 相对上周的变化。
- **AgentSuggestions**：1–2 条具体动作，与 Top3 不重复（Top3 是用户自定，这里是 AI 建议）。
- **OverallSatisfaction**：Great / Good / OK / Bad / Terrible；**Status**：`Completed`。
- `WeekID` 用 ISO 周（`2026-W45`），`DateRange` 周一到周日。

## 7. Periodic Review（月 / 季 / 年）

- 关联当期的 Weekly Review；各桶 `Avg_*` 由 rollup 自动算，**不要手写**。
- `TopBuckets` / `WeakBuckets`：按平均分排序，各取 2–3 个，附平均分。
- `KeyInsights`：≤ 3 条，只写跨周反复出现的模式（单周偶发不进）。
- `NextPeriodFocus`：下期一个重点 + 一个放弃项。
- 落库同样走 `os_batch.py`，`week_ids` 写 ISO 周号，脚本负责把周报页 ID 塞进 relation。

## 7.5 语音日记：口语线索 → 字段

用户常用语音转文字，**不能打 `@桶` 这类符号**，所以识别靠口语句式，不靠标记。听到下列说法就按对应字段取，不必要求用户用规范词。

| 用户会这么说 | 取什么 |
|---|---|
| 「上午 / 下午 / 晚上 / 上午十点」+ 动词 | 事件顺序与 Date 内的时段 |
| 「写了三个小时」「弄了半小时」「一整天」 | `Duration_min`（口语数字换算；「一整天」记 480 但标注为估） |
| 「和 XX 一起」「去 XX（地点）」 | 判桶歧义（人是目的 → 社交；去某处办事 → 事所在桶） |
| 「挺有劲 / 状态还行 / 特别累 / 脑子转不动」 | `Energy` = High / Medium / Low |
| 「挺开心的 / 还行吧 / 有点烦 / 很难受 / 崩了」 | `Mood` = Great|Good / Neutral / Low / Terrible |
| 「昨晚睡了六个小时」「中间醒了两次」 | 身体证据，进 Body 的 Exp，不单独成事件 |
| 「卡在……」「最烦的是……」「没做完」 | 卡点 → `NextWeekTop3` / `BiggestRegret` |
| 「今天最好的是……」「没想到……挺好」 | 亮点 → `BiggestWin` |

语音特有的三个处理：
1. **转写无标点**：按「然后 / 接着 / 后来 / 中午 / 下午」切事件，不按句子。
2. **口语数字**：「三个小时」→180、「一个半小时」→90、「半个小时」→30；带「大概 / 差不多」的标注为估。
3. **不要求规范词**：用户说「心里堵」等同 `Mood=Low`；说「爽」等同 `Great`。拿不准就留空，不臆造。

不要把整段口述当成一个事件——一天一条里说了几件事就拆几条。

## 8. 幂等（防重复）

| 对象 | 判重 | 行为 |
|---|---|---|
| Daily Log | 同 `Date` + 同 `Content` | 已存在则跳过 |
| Weekly Review | 同 `WeekID` | 已存在则更新，不新建 |

脚本每次运行结束把 `last_processed` 写入 `scripts/.os_state.json`（本地，不入库；`NOTION_OS_STATE` 可覆盖），下次增量从这里起跑。

## 9. 执行清单

1. 取日记原文：Notion 页面 📒 callout 的**子块**（正文多在 children 里，不在 rich_text）。
2. 按 §3–§5 提取事件单元，生成 JSON。语音转写的原文按 §7.5 的口语线索解析，不要求用户带标记。
3. `python scripts/os_batch.py x.json --dry-run` → 核对条数、桶分布、重复跳过数。
4. 去掉 `--dry-run` 执行。
5. 校验并回报：「写入 N 条，跳过 M 条重复，覆盖 A–B 日期」。

##附录 A：JSON 格式

```json
{
  "daily_log": [
    {"date": "2026-04-12", "content": "香港维港帆船交流",
     "bucket": "冒险", "energy": "High", "mood": "Great",
     "duration": 300, "notes": "13 人出海 1.5 小时；船主 Andy 讲经历"}
  ],
  "weekly_review": [
    {"week_id": "2026-W45", "start": "2026-11-02", "end": "2026-11-08",
     "scores": {"Earning": 2, "Learning": 3, "Body": 2},
     "exp": {"Earning": "整周没睡好，工作推进有限"},
     "reflect": {"Earning": "精力不足时先掉的是工作产出"},
     "biggest_win": "…", "biggest_regret": "…",
     "next_week_top3": "1) …\n2) …\n3) …",
     "overall_satisfaction": "OK", "exp_success": "Partial",
     "agent_summary": "…", "agent_suggestions": "…"}
  ],
  "periodic_review": [
    {"title": "2026-11 月度复盘", "review_type": "Monthly",
     "start": "2026-11-01", "end": "2026-11-30",
     "week_ids": ["2026-W45", "2026-W46", "2026-W47", "2026-W48"],
     "top_buckets": "…", "weak_buckets": "…", "key_insights": "…",
     "next_period_focus": "…", "agent_analysis": "…"}
  ],
  "ideas": [
    {"title": "做一个通用 IM → Notion 同步工具",
     "source": "Spontaneous", "urgency": "Later", "bucket": "学习"}
  ]
}
```

字段名固定：`bucket` 用中文桶名（脚本转英文 relation）；`scores/exp/reflect` 的键用英文短名（`Earning/Learning/Body/Family/Social/Spiritual/Service/Play/Adventure`）。
`periodic_review` 的 `Avg_*` 是 rollup，**不要手填**；`week_ids` 里缺失的周会打 WARN 并跳过关联。
`ideas` 可选 `source`（Book/Podcast/Conversation/Spontaneous/Internet/AI）与 `urgency`（Now/ThisWeek/Later）。

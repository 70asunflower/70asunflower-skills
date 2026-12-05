---
name: feishu-bot-config
description: 飞书（Lark）机器人与 OpenClaw agent 集成配置与排障工具。Triggers: 飞书机器人, 配飞书, 飞书配置, 飞书连不上, 飞书配对, OpenClaw 飞书, Feishu bot, Lark bot, channel bindings. Supports adding bots securely (via env var, auto-backup openclaw.json), listing bindings, and troubleshooting connectivity.
---

# Feishu Bot Configuration Management

管理 OpenClaw 的飞书（Lark）机器人接入、账号绑定与连通性排查。

## Workflow

### Adding a New Feishu Bot

**安全要求**：不要把 `app_secret` 写成命令行明文位置参数（会落入 shell 历史与会话日志），通过环境变量 `FEISHU_APP_SECRET` 或交互输入传递。脚本写入前会自动备份 `~/.openclaw/openclaw.json.bak.<时间戳>`，且重复执行对 `bindings` 幂等：

```powershell
$env:FEISHU_APP_SECRET = "<app_secret>"
python scripts/add_feishu_bot.py <agent_name> <app_id>
Remove-Item Env:FEISHU_APP_SECRET
```

脚本执行三步：
1. 在 `~/.openclaw/workspace-<agent_name>/.env` 写入 `FEISHU_APP_ID` / `FEISHU_APP_SECRET`
2. 在 `~/.openclaw/openclaw.json` 的 `channels.feishu.accounts` 注册账号
3. 在 `bindings` 添加路由绑定（已存在则跳过）

完成后提醒用户执行剩余人工步骤：
1. 重启网关：`openclaw gateway restart`
2. 在飞书向机器人发消息获取配对码
3. 审批配对：`openclaw pairing approve feishu <CODE>`

### Listing Configured Bots

```bash
python scripts/list_feishu_bots.py
```

读取 `~/.openclaw/openclaw.json`，展示每个机器人的 App ID、默认 agent 及路由绑定是否完整。

### Troubleshooting

机器人无响应时，先跑 `scripts/list_feishu_bots.py` 快速定位缺失项：

| Symptom | Likely cause | Fix |
|---|---|---|
| 机器人无响应 | 缺 `channels.feishu.accounts` 配置 | 用 `add_feishu_bot.py` 补全或按清单手配 |
| 机器人无响应 | 缺 `bindings` 路由 | 用 `add_feishu_bot.py` 补全路由 |
| 机器人无响应 | 修改后未重启 Gateway | `openclaw gateway restart` |
| 提示需要配对 | 用户尚未审批通过 | `openclaw pairing approve feishu <CODE>` |
| 鉴权失败 | App Secret 有误或已重置 | 检查 `~/.openclaw/workspace-<agent>/.env` 与 `openclaw.json` |

完整手工核查清单见 `references/checklist.md`；如改坏配置，可从自动生成的 `openclaw.json.bak.<时间戳>` 恢复。

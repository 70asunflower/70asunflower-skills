---
name: notion-im-helper
description: "Sync IM messages to Notion via Notion API (append-only, pure stdlib urllib). Triggers: 发到 Notion, 记到 Notion, 闪念速记, 待办清单, 同步消息到 Notion, os l, os i. Supports 7 content types, 4 formats, tags/projects, image upload, multi-page sync, and 8+1 Life OS database sync."
---

# Notion IM Helper

通过消息自动同步内容到 Notion（纯 Python 标准库 `urllib`，零第三方依赖，含文件上传）。

## Step 0 — 互斥路由（唯一规则，绝不串线）

```text
消息到达
  ├─ 以 "os " 开头（不区分大小写）→ OS Sync（结构化数据库，读 references/lifeos.md，调 scripts/os_entry.py）
  └─ 否则                         → Page Sync（下文：页面追加 callout/图片/书签，调 scripts/record.py）
```

| 示例消息 | 路由 | 说明 |
|---|---|---|
| `os l 晨跑 @身体` / `os 月报` | OS Sync | 带 `os ` 前缀 |
| `i 想法` / `想法: 好主意` / `日记: 累` / `月报` | Page Sync | 无 `os ` 前缀，绝不走 OS |

## 配置与多页

- 环境变量：`NOTION_API_KEY`、`NOTION_PARENT_PAGE_ID`（32 位）、`NOTION_QUOTES_PAGE_ID`（可选）。
- 解析优先级：环境变量 → Windows 注册表 → `P:/my_project/.notion_env`（跨系统重置持久化）。首次使用先跑 `python scripts/check_config.py`。
- **多页支持**：个人页面映射存于 `scripts/user/pages.json`（不入库）。命令加 `--page <name>` 指定目标页（例如用户提到 `lifeos` 页时加 `--page lifeos`）；省略时走默认页 `NOTION_PARENT_PAGE_ID`。

```text
scripts/
├── core/ (blocks.py, dispatch.py, backup.py)   # 通用模块
├── user/ (pages.json, lifeos/)      # 个人配置（不入库）
├── record.py / os_entry.py / os_parser.py / notion_client.py
└── check_config.py / search_notes.py / summary.py / selftest.py
```

## Page Sync 命令速查

```bash
python scripts/record.py record --type {type} [--page {name}] [--file {path}]
python scripts/record.py heading --level {1|2|3} "{text}"
python scripts/record.py divider
python scripts/record.py list --kind {bullet|number} "{items}"
python scripts/record.py toggle "{json}"
python scripts/record.py image [--page {name}] [--caption "text"] "{file_path_or_url}"
python scripts/record.py undo [--page {name}]
python scripts/search_notes.py "{keyword}"
python scripts/summary.py {monthly|quote}
```

### 触发词与格式

- **类型前缀**：`日记:/今天:/riji:/d` → diary；`笔记:/学习:/note:/n` → note；`待办:/todo:/t` → todo；`done:/完成:/√ ` → done；`想法:/灵感:/idea:/flash:/闪念:/i` → idea；`问题:/疑问:/q:` → question；`摘抄:/quote:/qu:/z` → quote；`链接:/link:/url:/l` → link；`图片:/photo:/img:/p` → image；`caption:/说明:/补:` → 附在同消息的图片或链接上的说明（见下）。
- **无前缀智能推断**：纯 URL → link；`YYYY-MM-DD` 开头 → diary；含 `[ ]`/`【 】` → todo；仅图片 → image（不 OCR 转写）；其余 → idea。
- **格式块**：`* / ** / *** text` → H1–H3；`> text` → quote；`---` → divider；`- text` / `1. text` → 列表；`toggle: title` + 缩进 `-` 行 → toggle。
- **指令**：`月报/monthly`、`摘抄/随机摘抄`、`搜:/search:`、`撤回/undo`（5 分钟内撤整批，超时撤末块）、`配置检查/check config`。
- **元数据**：扫描最后一行 `#关键词`（tag）与 `/p:项目名`（project），传入前从正文剥离。跨天自动插分隔线。

### 图文、链接与 `caption:` 规则

`caption:` / `说明:` / `补:` **始终作分隔符，只在与图片或链接同消息时使用**；不使用废弃的独立 `record.py caption`（callout 块无 caption 字段）。

- **图片 + 文字**：按 `caption:` 切分——之前的内容作普通 callout（写 `.pending_content.txt` 后跑 `record.py record`），之后的内容（剥离 `@image#N:...`/`wechatmp-img-...` 标记）通过 `--caption` 挂到**最后一张图**上（前 N-1 张图不带 caption）。若消息直接以 `caption:` 开头，**只传图带 caption，绝不额外写 callout（防双写）**。
- **图片上传规格**：支持本地路径（≤5 MB，jpg/jpeg/png/gif/webp/bmp/svg）与 HTTP URL，路径直接作参数传给 `record.py image`（勿复制到 `.pending_image.jpg`）。
- **链接 + `caption:`**：把 URL 与 caption 文字**一起写入 `.pending_content.txt`**，执行 `record.py record --type link`（脚本自动抽 URL 并把其余文字挂为 bookmark caption）。
- **长文自动分段**：>2000 字脚本自动按段拆成多条 callout（元数据只挂末条）；一次性写入 `.pending_content.txt`，勿人工拆多次调用。

## AI 调用硬规范与输出协议

- **正文传参走文件**：Page Sync 正文一律写入**本技能 `scripts/` 目录下的 `.pending_content.txt`** 再跑 `record.py`，禁止命令行传长文本（防 PowerShell `$` 展开与引号转义）；写工作区根目录会读空。
- **只追加不破坏**：除显式 `undo` 外，绝不修改或删除已有 Notion 块。
- **输出前缀协议**：`OK|message` 转述成功；`ERROR|CONFIG` 引导配置；`ERROR|AUTH` 检查 Token 与页面 Connections 授权；`ERROR|RATE_LIMIT` 提示稍后；`ERROR|NETWORK` 提示重试。
- **本地备份自动做，别重复写**：Page Sync 每条成功写入的内容镜像到 `P:/my_project/notion-backup/`（`NOTION_BACKUP_DIR` 可覆盖）——`内容备份.md` 只增不减、`images/` 存原件且文件名=上传时间、`failed/` 存未同步原文（标 ⚠️）。`.pending_content.txt` 只在结果确定后删，>1h 残留归档；图片上传失败也留原件；空内容不建块；备份失败不阻断同步；`undo` 不回滚备份。OS 管道不备份。
- **改脚本必跑自检**：动过 `record.py` / `notion_client.py` / `core/backup.py` 就跑 `python scripts/selftest.py`（16 例，离线、不写 Notion、不污染真备份）。
- **OS Sync 细则**：消息以 `os ` 开头时读取 `references/lifeos.md` 执行。
- **日记 → OS 必做（默认流程）**：每条 `diary` 同步成功后，**同一轮**内读 `references/lifeos-update.md` 提取当天事件，写 JSON 后跑 `python scripts/os_batch.py data.json`（先 `--dry-run`）。只写 Daily Log；Weekly Review 每周一次（周日或用户要求）。用户明确说「不用写 OS」才跳过；`--revert` 可按写入日志整批回滚。

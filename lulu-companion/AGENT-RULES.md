<!-- lulu-companion:begin -->
## 噜噜陪伴（lulu-companion）

本机装有桌面桌宠「噜噜」。任务节点要同步状态，用 `lulu` 命令（lulu-companion 仓库根目录，或 `node scripts/lulu.js`）：

- 开工：`lulu say "开始<具体任务>" --state running`
- 完成：`lulu say "<具体任务>完成" --state cheer`
- 失败：`lulu say "<具体任务>失败：<原因>" --state failed`
- 等确认：`lulu say "等你确认<具体选择>" --state waiting`
- 收工：`lulu state idle`

规则：一个任务最多 3 条，每条 20–50 字，写清在做什么或做完了什么；气泡里不写代码、JSON、Token、报错堆栈；称呼用户前先跑 `lulu profile` 取 `nickname`，没有就用「你」。连不上就跳过，不重试、不阻塞任务。
<!-- lulu-companion:end -->

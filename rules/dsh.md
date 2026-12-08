## dsh 专属：指令链避免重复注入

dsh 按 `~/.dsh/AGENTS.md` → `~/.agents/AGENTS.md` 顺序加载全局规则；规则同步仅写入 `~/.dsh/AGENTS.md`，切勿在 `~/.agents/AGENTS.md` 重复放置本规则块。

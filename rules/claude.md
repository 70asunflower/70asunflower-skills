## Claude Code 专属：技能清单预算

Claude Code 按上下文池比例分配技能描述字符预算；若技能清单靠后条目描述被截断，调整 `~/.claude/settings.json` 中的 `skillListingBudgetFraction` / `skillListingMaxDescChars`，**不要**为了迁就截断去删技能或裁剪 `SKILL.md` 描述。

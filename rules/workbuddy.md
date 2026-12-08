## WorkBuddy 沙箱专属：删除前必须查完整性级别（Low IL 硬坑）

Windows 要求 **Medium 及以上完整性级别**才能写 `$Recycle.Bin`。WorkBuddy 沙箱进程处于 **Low IL（`S-1-16-4096`）**，调用 `SendToRecycleBin` 或 Shell `delete` 动词时，系统会**拒绝移入回收站并静默降级为永久删除，且返回成功**。

执行任何删除前，**第一步必须先确认完整性级别**：
```powershell
whoami /groups | Select-String "S-1-16-|Mandatory Label"   # 出现 Low / S-1-16-4096 就立刻停下，禁止删除
```
若处于 Low IL，必须切换到全盘访问模式后再执行 `SendToRecycleBin`，并核对回收站条目数递增。

# snap

零依赖、自包含的页面截图 / 体检 / 对比 / 基线校验 / 批量验收 CLI（v1.3.0）：驱动本机 Chrome / Edge 无头渲染，一条命令产出确定性产物。适用于 HTML 海报、演示页、前端界面等展示类项目的视觉核对与交付门禁。

## 用法

```bash
# 通过技能入口或全局 snap 命令调用
node scripts/run.mjs <url|file.html> [options]          # 截图（加 --json 输出结构化摘要）
node scripts/run.mjs <url|file.html> --audit --strict   # 体检门禁（命中缺陷退出码 7）
node scripts/run.mjs <url|file.html> --check --full     # 基线校验（超出容差退出码 8）
node scripts/run.mjs --diff <a.png> <b.png> [options]   # 像素对比 + 连通域 regions
node scripts/run.mjs --batch <jobs.json> [options]      # 批量：单浏览器会话执行多任务
node scripts/run.mjs --version                          # 查看版本号
```

详细选项、批量清单格式、退出码语义与排障指南见 [SKILL.md](./SKILL.md)。

## 运行要求与目录

- 运行要求：Node.js 22+（使用内置 WebSocket，零 npm 依赖）与本机 Google Chrome 或 Microsoft Edge（非常规安装路径可设 `CHROME` 环境变量）。
- 回归测试：`node tests/run-tests.mjs`（46 项集成用例，临时产物写入系统临时目录并自动清理）。

| 路径 | 用途 |
|---|---|
| `scripts/snap.mjs` | 工具主实现（唯一真相源，单文件零依赖） |
| `scripts/run.mjs` / `scripts/snap.cmd` | 跨平台自包含包装入口（支持 `SNAP_SCRIPT` 环境变量覆盖） |
| `tests/run-tests.mjs` | 46 项端到端集成测试 |
| `SKILL.md` | Agent 触发说明与完整命令手册 |

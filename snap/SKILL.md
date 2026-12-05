---
name: snap
description: 用本机 snap CLI 截图/体检/像素对比/批量验收页面渲染效果，确认展示类项目的视觉质量（零依赖、自包含、已实测验收）。当用户要"截图看看效果、看某个位置/某张图做得怎么样、检查页面/海报/演示页/网页效果对不对、交付前检查一遍、改版前后对比、视觉回归、批量截多断点多主题、截整页长图/元素图/高清图"时使用；HTML 海报、演示页、前端界面等展示项目迭代中确认视觉效果一律首选本技能，替代起浏览器编排截图。需要登录态的页面、需要点击填表交互、或桌面应用画面时不适用。
---

# snap：页面截图 / 体检 / 对比 / 基线校验 / 批量验收

## 工具位置与要求

- **单一真相源与自包含入口**：本技能目录即 `snap` 的唯一真相源，内置 `scripts/snap.mjs`（v1.3.0）及跨平台包装入口 `scripts/run.mjs`、`scripts/snap.cmd`，无任何 npm 依赖（Node 22+ 内置 WebSocket 直连 Chrome/Edge CDP）；全局 `snap` 命令（`~/.local/bin/snap.cmd`）亦指向此文件，或直接执行 `node <skill>/scripts/run.mjs ...`（可用 `SNAP_SCRIPT` 环境变量覆盖脚本路径）
- **运行要求**：PATH 中有 Node.js 22+ 与本机 Google Chrome 或 Microsoft Edge（Windows 无 Chrome 时自动回退 Edge；非默认路径可通过 `CHROME` 环境变量指定可执行文件）
- **版本与回归测试**：`snap --version`（或 `-v`）查看当前版本号；改动 `scripts/snap.mjs` 后运行 `node <skill>/tests/run-tests.mjs`（46 项集成用例），并同步 `paper-figures/scripts/snap/snap.mjs` 随附副本

## 何时用 / 何时不用

| 场景 | 方案 |
|------|------|
| 看 HTML 海报/演示页/网页的渲染效果、检查某个位置的图 | 本技能（截图，动态渲染加 `--wait-for <css>`） |
| 交付前确认无坏图/溢出/文字裁切/控制台报错，并作为门禁拦截 | 本技能（`--audit --strict`，命中退出码 7） |
| 改版前后确认改动范围、视觉回归 | 本技能（`--diff`，看 `regions`） |
| 一条命令做「截图 → 比基线 → 退出码」 | 本技能（`--check`，超出容差退出码 8） |
| 多页面 / 多视口 / 亮暗双主题批量截断或体检 | 本技能（`--batch <jobs.json>`，复用单次浏览器冷启动） |
| 需要登录态的真实页面 | `kimi-webbridge` / `browser-skill`（本技能每次用全新临时 profile，无登录态） |
| 需要点击、填表、滚动等交互 | `kimi-webbridge` / `browser-skill` / `agent-browser` |
| 运行中的桌面应用（Electron 客户端自身、独立 Win32 窗口） | 宿主窗口截屏或客户端内部端点（如 Electron `capturePage()`）；snap 专用于 HTML/Web 离线或服务渲染，不附加至桌面外部进程 |
| SVG 图交付思源 | `visual-diagrams`（其渲染环节与本工具同原理） |

## 五种模式

示例假设当前项目根目录有 `poster.html`；输出建议放项目 `tmp/`（或 git 忽略目录），避免产物混入正式文件。

### 1. 截图

```bash
snap poster.html --selector ".hero" --pad 16 --scale 2 -o tmp/hero.png
snap poster.html --wait-for ".chart-ready" --json -o tmp/chart.png
```

| 选项 | 作用 | 默认 |
|------|------|------|
| `--selector <css>` | 只截第一个匹配元素，"看某个位置"的主力 | 整个视口 |
| `--pad N` | 元素/区域截图向外扩展 N 像素（保留卡片阴影与呼吸感） | 0 |
| `--full` | 整页长图 | 视口 |
| `--clip x,y,w,h` | 页面坐标区域截图 | 视口 |
| `--vw N --vh N` | 视口尺寸 | 1280x800 |
| `--scale N` | 高清倍率 | 1 |
| `--color-scheme dark\|light\|auto` | 固定 `prefers-color-scheme`；auto 跟随系统 | auto |
| `--dark` | 等价于 `--color-scheme dark` | false |
| `--media <type>` | 仿真媒体类型（`screen` 或 `print`） | 默认 |
| `--ignore <css>` | 截取前把命中元素涂成纯色（可重复），动态内容回归必用 | 无 |
| `--wait-for <css>` | 等待目标选择器出现在 DOM 后再就绪截取（超时退出码 5） | 无 |
| `--wait-timeout N` | `--wait-for` 超时毫秒数 | 15000 |
| `--wait N` | 字体图片就绪后追加等待毫秒数，动画/延迟绘制可加 `--wait 500` | 0 |
| `--json` | stdout 输出结构化 JSON（`path`/`width`/`height`/`bytes`/`target`/`loadMs`） | false |
| `-o <路径>` | 输出文件 | `./snap-<时间戳>.png` |

输入支持 http(s) URL 与本地 HTML（file:// 直接加载，无需起服务）；不可达 URL 或浏览器错误页会直接以退出码 4 失败，不再静默截出错误页。

**系统主题是暗色时必须显式指定** `--color-scheme light`，否则浅色版式截不出来——无头 Chrome 默认跟随系统主题。

### 2. 体检（不产图，零图片 token）

```bash
snap poster.html --audit
snap poster.html --audit --strict          # 有缺陷即退出码 7，可做 CI 门禁
snap poster.html --audit --a11y            # 追加对比度/字号/alt/点击区检查
```

stdout 输出 JSON 报告：`brokenImages`（坏图，含 `status`/`naturalWidth`）、`overflow`（横向溢出元素）、`clippedText`（被裁切文字）、`consoleErrors`（控制台错误、未捕获异常、HTTP ≥400 与解析出真实 URL 的 `network.failed`）、`fontsReady`、`loadMs`、`counts`（真实总数）、`truncated`（是否因 8 条上限被截断）、`verdict`（`status`/`failed`/`gateFailed`）。`--a11y` 追加 `lowContrast`/`tinyText`/`missingAlt`/`smallTapTarget`。

判定"效果对不对"先跑体检，程序可断言的问题不花截图成本；需要审美判断时再截图。

### 3. 像素对比（视觉回归）

```bash
snap --diff v1.png v2.png -o tmp/diff.png
snap --diff v1.png v2.png --align bottom -o tmp/diff.png   # 高度不一致时
```

输出差异统计 JSON（差异像素数、占比、并集外接框 `bbox`）与红色标记差异图。关键字段：

- `regions[]`：差异按连通域聚类后的区域（最多 20 块，含 `width`/`height`/`diffPixels`），用于判断"改了几处、分别在哪"；`regionCount` 为真实区域数。**分散改动看 `regions`，不要只看 `bbox`**——bbox 是并集，多处改动会糊成一大块。
- `--threshold N` 控制单通道容差（默认 16，吸收抗锯齿抖动）。
- 尺寸不一致默认拒绝（退出码 6）；`--align top|bottom|min` 改为按公共区域比较并在 `aligned` 中标注裁剪信息（`bottom` 适合顶部插入/页脚回归，`top`/`min` 适合底部增高）。
- `--region-gap N` 控制区域合并间距（默认 12）。

### 4. 基线校验（一条命令的回归闭环）

```bash
snap poster.html --check --full                      # 首次自动建基线；之后比对，差异超容差退出码 8
snap poster.html --check --full --align bottom       # 页面高度变化时按公共区域比对
snap poster.html --check --full --update-baseline    # 确认改动后更新基线
```

基线按「输入 + 视口 + 倍率 + 主题 + 媒体 + 整页 + 选择器 + 区域 + 忽略项」派生键，存于 `.snap/baseline/`（`--baseline-dir` 可改）。变更时把本次截图与差异图落在同目录（`<key>.current.png` / `<key>.diff.png`）供复核；透传 `--align` 并在 JSON 中输出 `aligned`。**基线键含输入文件路径，重命名文件视为新基线。**

### 5. 批量验收（单次冷启动跑多组任务）

```bash
snap --batch tmp/jobs.json -o tmp/batch-summary.json
snap --batch tmp/jobs.json --fail-fast               # 首个失败即止
```

`jobs.json` 支持顶层任务数组 `[...]` 或 `{ "baseDir": ".", "failFast": false, "defaults": { ... }, "jobs": [ ... ] }`，每项任务可使用 `mode`（`screenshot` / `audit` / `check`，默认 `screenshot`）及所有单页选项（兼容 camelCase 与 kebab-case）：

```json
{
  "defaults": { "input": "poster.html", "scale": 2 },
  "jobs": [
    { "id": "desktop-light", "vw": 1280, "vh": 800, "color-scheme": "light", "output": "tmp/desktop-light.png" },
    { "id": "desktop-dark",  "vw": 1280, "vh": 800, "color-scheme": "dark",  "output": "tmp/desktop-dark.png" },
    { "id": "mobile-audit",  "mode": "audit", "vw": 390, "vh": 844, "strict": true }
  ]
}
```

整批任务只启动一次 Chrome，但逐项独立建/关标签页并清空 CDP 事件缓冲，避免跨任务错误串扰。stdout 输出 `{ total, completed, passed, failed, durationMs, results[] }`，退出码取首个非零任务的退出码（全通过为 0）。CLI 显式参数可覆写 `defaults`（如 `snap --batch jobs.json --update-baseline`），`-o` 仅保存汇总 JSON，不会覆盖单任务截图路径。

## agent 工作流闭环

1. 写/改 HTML 后跑截图或 `--batch` 命令，单次约 1.5–2 秒（其中浏览器冷启动约 1.6 秒，多图批量复用同一浏览器可大幅摊薄），结束即关闭进程无残留；
2. 用 Read 工具读取生成的 PNG，图片进入视觉通道即可判断效果——这一步就是"看一眼"；
3. 输出约定：进度消息走 stderr，最终结果（保存路径行或 JSON）走 stdout，脚本可据此编排；
4. 退出码：0 成功；1 运行错误；2 用法或输入错误；3 未找到 Chrome；4 页面加载失败；5 选择器未命中或 `--wait-for` 超时；6 尺寸不一致；7 体检门禁命中；8 基线差异超限。

## 故障排查

- `Google Chrome not found`：设 `CHROME` 环境变量指向 chrome.exe 完整路径；
- `Node.js 22+ is required`：升级 Node 至 22 及以上（依赖内置 WebSocket）；
- 浅色版式截出来是暗的：系统在暗色模式，加 `--color-scheme light`；
- 异步图表/组件还没挂出来就截了：用 `--wait-for ".ready-selector"` 精准等待（比盲加 `--wait` 更稳更快），需要动画收尾再补 `--wait 300`；
- 动态内容（时间戳、canvas、随机图）导致回归永远有差异：用 `--ignore <css>` 涂平该区域；
- 改了一行字就报尺寸不一致：加 `--align bottom`（或 `top`），`--diff` 与 `--check` 均支持；
- 整页大图 diff 偏慢：改用 `--clip` 区域截图后再对比；
- 截图宽度比视口小 15px：不会发生，滚动条已内置隐藏（`--hide-scrollbars`）。

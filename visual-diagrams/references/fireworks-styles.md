# 技术架构图：fireworks 风格库

本参考用于对接第三方技能 [`fireworks-tech-graph`](https://github.com/yizhiyanhua-ai/fireworks-tech-graph)（各 agent 的 `skills/fireworks-tech-graph/` 经 junction 指向共享库 `vendor/fireworks-tech-graph/`），解决 Windows 下渲染运行时差异与调用方式。

## 运行时要点（Windows）

| 能力 | 运行时 | 说明 |
|---|---|---|
| SVG 生成 / 校验 | Python 3.10+ | 直调 `scripts/validate_svg.py` |
| PNG 导出 | Node + puppeteer-core + 系统 Chrome/Edge | 用本技能 `scripts/png_export.js` |
| GIF 动画 | Node `svg2gif.js` + ffmpeg（可选） | 先跑 `fireworks.py doctor` 探测 |
| HTML 交互导出 | Python `export-interactive-html.py` | 零额外依赖 |

**注意**：
- Windows 上通常缺 `cairo-2.dll`，原包 `generate-diagram.sh` 的 cairosvg 分支会失败，**不要用它导出 PNG**。
- 原包 `svg2png.js` 直接 `require("puppeteer")` 会触发下载浏览器；统一改用本技能的 `scripts/png_export.js`（puppeteer-core + 系统 Chrome/Edge）。

## 工作流

> **默认只交付 SVG**：不主动导出 PNG/GIF；用户明确要求 PNG/GIF 时再转换。视觉审查结合 `layoutfix check` 几何断言与 SVG 源码/按需渲染核查。

1. **分类**图型：`architecture | data-flow | flowchart | sequence | comparison | timeline | mind-map | agent | memory | use-case | class | state-machine | er-diagram | network-topology`
2. **读参考**：优先从 `fireworks-tech-graph` 技能目录读 `references/style-N-*.md` + `references/composition-quality-contract.md`（未安装上游包时回退本技能内置的 `style-1-flat-icon.md`）
3. **生成 SVG**：用 Python 写 `.svg`（列表 join + XML 转义），避免 shell 引号转义或截断
4. **校验**：优先直调 Python（避开 Windows `.sh` 路径问题）：
   `python "<fireworks-skill>/scripts/validate_svg.py" <file>.svg --check geometry --check composition`
   并用 `layoutfix check --strict` 做几何门禁
5. **（按需）PNG 导出**：`node "<visual-diagrams-skill>/scripts/png_export.js" arch.svg arch.png 1920`
6. **（按需）GIF**：先 `python "<fireworks-skill>/scripts/fireworks.py" doctor` 探测，可行再走 `motion.py`

## 样式清单（styles 1–12）

1 Flat Icon · 2 Dark Terminal · 3 Blueprint · 4 Notion Clean · 5 Glassmorphism ·
6 Claude Official · 7 OpenAI · 8 Dark Luxury · 9 C4 Review Canvas · 10 Cloud Fabric ·
11 Event Transit · 12 Ops Pulse

默认 1（flat-icon）。用户指定风格时读上游对应 `references/style-N-*.md` 拿精确色板与排版。

## 已知限制

- **PNG**：`png_export.js` 默认搜索常见 Chrome/Edge 路径，非常规路径可设环境变量 `FIREWORKS_CHROME_PATH`。
- **GIF**：依赖 PATH 中的 `ffmpeg`；`doctor` 输出 `animation_export.ok=false` 时直接告知用户缺 ffmpeg，不强行生成。

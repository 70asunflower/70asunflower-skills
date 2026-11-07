---
name: code-video
description: 用代码出片（Opus 5.5 式）：单文件确定性 HTML 动画 → Playwright 逐帧截图 → ffmpeg 合成 MP4，配 edge-tts 中文旁白与关键帧质检闭环，零脚手架。当用户说「做视频、出片、代码做视频、动画视频、科普视频、做个视频讲 X」时使用，适合科普讲解/叙事动画/动态图形/MV；静态长图归 visual-diagrams，产品宣传片归 video-shotcraft。
agent_created: true
---

# code-video —— 代码出片：确定性动画 → 逐帧截图 → MP4

模型不会生成像素，会写代码画每一帧：画面完全由时间参数 t 决定（确定性渲染），
无头浏览器逐帧截图，ffmpeg 合成。同一份代码跑一百遍结果一模一样，可改可重渲。

## 与其他技能的边界

| 需求 | 走哪个 |
|---|---|
| 科普讲解 / 叙事动画 / 动态图形 / MV（本技能） | 单文件 HTML + 截帧 + ffmpeg |
| 静态信息卡、示意图、架构图 | `visual-diagrams` |
| 产品宣传片（真实页面运镜、镜头卡、卡点） | `video-shotcraft`（vendor，Remotion 重型工程） |
| 10 分钟级长片、复杂工程化 | Remotion 路线：参考已有 `cpu-video` 工程（dsh 杂活目录），其 AGENTS.md 记了沙箱渲染队列、TEMP 指向等坑 |

## 管线五步

1. **分镜节拍表先行**：先给用户一份分镜表（幕/镜/时长/画面要点/旁白句），**确认后再写代码**——
   先审脚本再做画面，防止做完才发现方向不对（cpu-video 项目实测教训）。
2. **写 `index.html`**：单文件自包含，遵守下方契约。
3. **渲染**：`node scripts/render.mjs <项目目录>` 出帧并合成。
4. **关键帧质检**：`--still` 抽静态帧逐张看排版/重叠/可读性（模型看不了视频，只能看帧），
   发现问题改代码重渲；正式交付前可派 visual-judge 子代理过一遍关键帧。
5. **合成**：`--audio` 混入旁白/配乐出 MP4。

## index.html 契约（render.mjs 靠它工作）

- `window.DURATION`：片长秒数（number）。
- `window.seek(t)`：把整个画面重绘到第 t 秒的纯函数。渲染器逐帧调它，不重载页面。
- **确定性纪律**：禁 `Date.now()` / `Math.random()` / CSS transition/animation / 帧间状态
  （全局变量累积）。伪随机用固定种子 PRNG（mulberry32，seed 由内容派生）。
  画面只依赖 `t`，同帧永远同像素。
- 字体：中文 webfont 用本地/内嵌字体并在 `document.fonts.ready` 后才算首帧就绪（渲染器会等）。
- 画布即视口：按 1920×1080 设计，别依赖滚动条。

## scripts/render.mjs

```bash
node scripts/render.mjs <项目目录>                    # 全量渲 → <项目目录>/out/video.mp4
node scripts/render.mjs <项目目录> --still 2.5        # 只出第 2.5s 关键帧 → qa/still-2.5s.png
node scripts/render.mjs <项目目录> --still 1,3,7.5    # 多张关键帧
node scripts/render.mjs <项目目录> --fps 30 --audio narration.mp3 -o out/final.mp4
```

- 依赖解析：优先找本技能目录下的 node_modules（当前未安装，不需要装），回退
  `csdn-publish-mcp/scripts/node_modules` 的共享依赖（勿重复 npm i）。
- ffmpeg 路径：默认 `D:\Software\ffmpeg\bin\ffmpeg.exe`，可用环境变量 `FFMPEG` 覆盖。
- `frames/` 是弃置物（每帧一张图，几千张），放项目 `out/` 或临时区，不入 git。

## 旁白（edge-tts）

```bash
pip install edge-tts
edge-tts --voice zh-CN-XiaoxiaoNeural --text "……" --write-media sentence-01.mp3
```

- **先旁白后画面**：逐句合成 → ffprobe 实测每句时长 → 反推每镜时间码 → 分镜按实测时长定。
  别凭字数估算时长（cpu-video 项目实测过，估算全偏）。
- 多句拼接：`ffmpeg -f concat -safe 0 -i list.txt -c copy narration.mp3`。

## 坑位

1. **ffmpeg 输入用 `-framerate`**（不是 `-r`）：`-framerate 30 -i frames/%05d.png`，输出再加
   `-r 30`；缺 `-pix_fmt yuv420p` 部分播放器打不开。
2. **渲前清空 frames/**：上一次渲的残帧会被序列号续上，成片凭空变长（渲染器已自动清，自己手搓时记得）。
3. **长片分块**：超 2 分钟分段渲，再 `concat` 合并——单进程连渲几千帧容易内存涨满。
4. 截图默认 PNG（无损）；赶速度用 `--jpeg`（质量 92），注意 JPEG 压缩痕迹在深色渐变上可见。
5. headless Chrome 不走自动化 profile（`~/.csdn-publish-mcp/chrome-profile` 是登录态专用，渲染用干净实例）。
6. 出片自检最后一步：ffprobe 实测成片时长 = 预期帧数/fps，差一帧都说明有帧没渲出来。

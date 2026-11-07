#!/usr/bin/env node
// code-video 渲染器：确定性 index.html → 逐帧截图 → ffmpeg 合成 MP4
// 契约：页面必须定义 window.DURATION（秒，number）与 window.seek(t)（把画面重绘到第 t 秒的纯函数）。
// 用法：
//   node render.mjs <项目目录>                       # 全量渲 → <项目目录>/out/video.mp4
//   node render.mjs <项目目录> --still 2.5           # 关键帧 → <项目目录>/qa/still-2_5s.png（逗号分隔多张）
//   node render.mjs <项目目录> --fps 30 --audio n.mp3 -o out/final.mp4 --jpeg
import { createRequire } from "node:module";
import { existsSync, mkdirSync, rmSync } from "node:fs";
import { spawnSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const SCRIPTS_DIR = path.dirname(fileURLToPath(import.meta.url));

// ---------- 参数 ----------
const argv = process.argv.slice(2);
function take(flag) {
  const i = argv.indexOf(flag);
  return i >= 0 ? argv.splice(i, 2)[1] : undefined;
}
const projectDir = path.resolve(argv.find((a) => !a.startsWith("-")) || ".");
const fps = Number(take("--fps") || 30);
const stills = take("--still");
const audio = take("--audio");
const outRel = take("-o") || "out/video.mp4";
const jpeg = argv.includes("--jpeg");
const scale = Number(take("--scale") || 1);
const width = Number(take("--width") || 1920);
const height = Number(take("--height") || 1080);
const ext = jpeg ? ".jpg" : ".png";
if (!existsSync(projectDir)) {
  console.error(`项目目录不存在: ${projectDir}`);
  process.exit(1);
}
const htmlPath = path.join(projectDir, "index.html");
if (!existsSync(htmlPath)) {
  console.error(`缺少 index.html: ${htmlPath}`);
  process.exit(1);
}

// ---------- 依赖解析：本技能 node_modules → csdn-publish-mcp 回退 ----------
const requireLocal = createRequire(path.join(SCRIPTS_DIR, "noop.js"));
let chromium;
try {
  ({ chromium } = requireLocal("playwright-core"));
} catch {
  const fallback = path.join(
    SCRIPTS_DIR, "..", "..", "csdn-publish-mcp", "scripts", "node_modules", "playwright-core"
  );
  if (!existsSync(fallback)) {
    console.error("找不到 playwright-core：先在 scripts/ 下 npm i playwright-core，或确认 csdn-publish-mcp 依赖存在");
    process.exit(1);
  }
  ({ chromium } = requireLocal(fallback));
}

// ---------- Chrome ----------
const CHROME = process.env.CHROME || "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
if (!existsSync(CHROME)) {
  console.error(`找不到 Chrome（可用环境变量 CHROME 覆盖）: ${CHROME}`);
  process.exit(1);
}

// ---------- ffmpeg ----------
const FFMPEG = process.env.FFMPEG || "D:\\Software\\ffmpeg\\bin\\ffmpeg.exe";
const ffmpegBin = existsSync(FFMPEG) ? FFMPEG : "ffmpeg";

// ---------- 打开页面并校验契约 ----------
const browser = await chromium.launch({ headless: true, executablePath: CHROME });
const page = await browser.newPage({
  viewport: { width, height },
  deviceScaleFactor: scale,
});
try {
  await page.goto(pathToFileURL(htmlPath).href, { waitUntil: "load", timeout: 60000 });
  await page.evaluate(async () => {
    if (typeof window.DURATION !== "number" || !(window.DURATION > 0))
      throw new Error("index.html 必须定义 window.DURATION（秒，number）");
    if (typeof window.seek !== "function")
      throw new Error("index.html 必须定义 window.seek(t)：把画面重绘到第 t 秒的纯函数");
    await document.fonts.ready;
  });
} catch (e) {
  console.error(`契约校验失败: ${e.message.split("\n")[0]}`);
  await browser.close();
  process.exit(1);
}
const duration = await page.evaluate(() => window.DURATION);
const total = Math.round(duration * fps);

// ---------- 关键帧模式 ----------
if (stills) {
  const qaDir = path.join(projectDir, "qa");
  mkdirSync(qaDir, { recursive: true });
  for (const t of stills.split(",").map(Number)) {
    const label = String(t).replace(".", "_");
    const frame = Math.min(Math.round(t * fps), total - 1);
    await page.evaluate((tt) => window.seek(tt), frame / fps);
    const shot = path.join(qaDir, `still-${label}s${ext}`);
    await page.screenshot(jpeg ? { path: shot, type: "jpeg", quality: 92 } : { path: shot });
    console.log(`still ${t}s -> ${shot}`);
  }
  await browser.close();
  process.exit(0);
}

// ---------- 逐帧渲染 ----------
const framesDir = path.join(projectDir, "frames");
rmSync(framesDir, { recursive: true, force: true }); // 残帧会被序列号续上，必须清空
mkdirSync(framesDir, { recursive: true });
const t0 = Date.now();
for (let i = 1; i <= total; i++) {
  await page.evaluate((t) => window.seek(t), (i - 1) / fps);
  const name = String(i).padStart(5, "0") + ext;
  const shot = path.join(framesDir, name);
  await page.screenshot(jpeg ? { path: shot, type: "jpeg", quality: 92 } : { path: shot });
  if (i % 30 === 0 || i === total)
    console.log(`frame ${i}/${total} (${((Date.now() - t0) / 1000).toFixed(0)}s)`);
}
await browser.close();

// ---------- 合成 ----------
const outPath = path.resolve(projectDir, outRel);
mkdirSync(path.dirname(outPath), { recursive: true });
const ffargs = ["-y", "-framerate", String(fps), "-i", path.join(framesDir, `%05d${ext}`)];
if (audio) {
  if (!existsSync(audio)) {
    console.error(`音频不存在: ${audio}`);
    process.exit(1);
  }
  // apad 补齐到片长（旁白短于画面→尾部静音），-t 截断到片长（旁白长于画面→截断）
  ffargs.push("-i", path.resolve(audio), "-af", "apad", "-t", String(duration));
}
ffargs.push(
  "-c:v", "libx264", "-preset", "medium", "-crf", "18",
  "-pix_fmt", "yuv420p", "-r", String(fps), outPath
);
const ff = spawnSync(ffmpegBin, ffargs, { stdio: ["ignore", "ignore", "inherit"] });
if (ff.status !== 0) {
  console.error(`ffmpeg 失败（exit ${ff.status}）；若命令未找到，装 ffmpeg 或设 FFMPEG 环境变量`);
  process.exit(1);
}
console.log(`DONE ${outPath}  ${total} frames @ ${fps}fps  ${duration}s`);

# 分步过程动画：纯 DOM + CSS transition + 状态机

讲**机制/过程**（有先后顺序、元素要"动起来"才能讲清的内容：调度循环、捕获/回放、握手时序、内存流转）时，静态 SVG 讲不清"先后"，就用这条路径。成品是嵌进任意页面的一个 HTML 块：无库、无构建、无视频。

代表实现：vLLM 教程 4.3 的 CUDA Graph 捕获/回放演示（`projects/inference-engine-tutorial/vllm-request-timeline.html`）。

## Contents

- 四件套骨架
- 常用动效配方
- 硬规则
- 两个实测坑
- 交付前自检

## 四件套骨架

全部机制 ≈ 60 行，直接抄改：

```html
<div id="demo-x">  <!-- 唯一根 id，所有类名/样式/JS 变量用它做命名空间 -->
<style>
/* 每条选择器都带 #demo-x 前缀；颜色全用宿主 CSS 变量，暗色自动跟 */
#demo-x .frag{opacity:0;transform:translateY(5px);transition:opacity .22s ease,transform .22s ease}
#demo-x .frag.show{opacity:1;transform:none}
#demo-x [hidden]{display:none!important}          /* 防 display:flex 压过 hidden（坑②） */
#demo-x .stage{position:relative}                  /* 飞点/播放头的定位基准 */
</style>

<div class="stage">
  <div class="lane"><div class="track" id="xLaneA"></div></div>
  <div class="lane"><div class="track" id="xLaneB"></div></div>
</div>
<div id="xCap" aria-live="polite"></div>
<button type="button" id="xPlay">播放</button>
<button type="button" id="xPrev">上一步</button>
<button type="button" id="xNext">下一步</button>

<script>
(function(){
  'use strict';
  const $ = id => document.getElementById(id);
  const laneA = $('xLaneA'), laneB = $('xLaneB');
  const RM = matchMedia('(prefers-reduced-motion: reduce)').matches;   // 降级为瞬时切换

  /* ① 排程器：可整体作废的 setTimeout 队列 */
  let timers = [], gen = 0, cur = -1, playing = false;
  function at(ms, fn){ const g = gen; const t = setTimeout(() => { if (g === gen) fn(); }, ms); timers.push(t); }
  function clearTimers(){ gen++; timers.forEach(clearTimeout); timers = []; }

  /* ② DOM 工具：mk 造元素，pop 插入并触发过渡 */
  function mk(cls, css, html){ const d = document.createElement('div'); d.className = cls;
    if (css) d.style.cssText = css; if (html != null) d.innerHTML = html; return d; }
  function pop(el, parent){ (parent || laneB).appendChild(el); void el.offsetWidth; el.classList.add('show'); }
  /* void offsetWidth 强制回流：保证"初始态插入→加 class"是两次渲染，transition 才会动 */

  /* ③ 剧本表：每步 = 清场 + 按毫秒排程 */
  const STEPS = [
    { title:'…', dur:4000, cap:'这一步讲什么',
      enter(){ /* 清场后：at(t, () => pop(mk('frag', 'left:' + (3 + i*12) + '%', 'K1'))); */ } },
    /* … */
  ];

  /* ④ 单入口 enter(i)：播放 = 自动续 enter(i+1)；逐步/跳转/重置全复用同一条路 */
  function enter(i){
    clearTimers(); cur = i;
    $('xCap').textContent = STEPS[i].cap;
    STEPS[i].enter();
    if (playing) at(STEPS[i].dur, () => {
      if (playing && cur === i) { cur < STEPS.length - 1 ? enter(cur + 1) : (playing = false, syncPlay()); }
    });
  }
  function syncPlay(){ $('xPlay').textContent = playing ? '暂停' : '播放'; }
  $('xPlay').addEventListener('click', () => {
    if (playing) { playing = false; clearTimers(); syncPlay(); return; }
    playing = true; syncPlay(); enter(cur >= STEPS.length - 1 ? 0 : cur);
  });
  $('xPrev').addEventListener('click', () => { playing = false; syncPlay(); if (cur > 0) enter(cur - 1); });
  $('xNext').addEventListener('click', () => { playing = false; syncPlay(); if (cur < STEPS.length - 1) enter(cur + 1); });

  enter(0);
})();
</script>
</div>
```

## 常用动效配方

| 要什么 | 做法 |
|---|---|
| 元素依次出现 | `at(i*STAG, () => pop(mk('frag', 'left:' + (start + i*stride) + '%', label)))` |
| 时间播放头 | 2px 竖线，`transition:'left '+dur+'ms linear'`，`left` 0%→100%，JS 只设终点 |
| 跨容器飞点 | `getBoundingClientRect()` 取起终点，插入小圆点，双 rAF 后设 `transform:translate(dx,dy)`；落地回调里填目标 |
| 对比条增长 | 容器 flex 分段（宽度按数据比例 %），`width` 从 0 transition 到终值 |
| 快进蒙太奇 | 周期循环：残影元素用 CSS animation 淡入淡出后自删，卡片逐个点亮 |

## 硬规则

1. **零依赖**：不用 GSAP/Lottie/D3/视频。动画全是 CSS transition，JS 只改 class 和排时间表。
2. **几何用百分比**：元素坐标、宽度全用 `%` + CSS 变量（如 `--knw:4.6%`），窄屏只改变量值（媒体查询）。禁像素坐标。
3. **颜色用宿主变量**：不写死色值，暗色主题零适配成本。
4. **状态机单入口**：一切操作落到 `enter(i)`；暂停 = `clearTimers()` 冻结，续播 = 重进当前步。
5. **切步必清场**：每步 `enter()` 先清泳道/重置状态，再排程；`clearTimers()` 的 gen 计数器保证迟到的回调作废，不留半截动画。
6. **reduced-motion**：命中时去掉飞点/扫掠，出现改为瞬时（`RM` 分支 + `animation:none!important` 兜底）。
7. **无障碍**：字幕容器 `aria-live="polite"`；控件用原生 `button`；舞台加 `role="img"` + 一句话 aria-label。
8. **嵌入现成页面时**：先读该页 AGENTS.md/项目记忆——样式块位置（是否集中在 head）、换行符（LF）、`<style>` 内禁 HTML 注释等都有约定；脚本追加为页尾独立块，不动既有脚本。

## 两个实测坑

- **`[hidden]` 被压**：给元素设了 `display:flex` 的类会压过 `hidden` 属性的 UA 样式，"隐藏"的东西照样可见。根级补一条 `[hidden]{display:none!important}`。
- **特异性反噬**：给一组按钮写的工具样式（如 `.ctl button{padding:5px 16px}`）会压过圆点/小方块这类自定义小控件自己的宽高。小控件的选择器提级（加父级前缀，如 `.ctl .dot`），别裸写类名。

## 交付前自检

1. headless Chrome 过明/暗/窄屏（375px）三档：console 0 错、0 横向溢出、0 文字裁切
2. 逐步骤截图核对：每步终态元素齐全、无上一步残渣；播放态中段抽 1-2 帧看动效真在动
3. 中途点"上一步/下一步/重置"再切回，状态干净（gen 机制生效）
4. 用一次性 CDP/Playwright 驱动脚本点按钮截图，别靠肉眼等动画

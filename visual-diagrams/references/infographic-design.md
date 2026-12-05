# 信息卡与长图：HTML/CSS 设计规范

从文章或 URL 生成深色杂志风格的信息卡 HTML，支持 draw.io 或 Playwright 导出 PNG 图片。

## Contents

- 工作流程
- 设计规范
- 输出格式
- HTML 文件命名
- 移动端自检

## 工作流程

### Step 1: 分析内容

分析传入的信息密度，决定布局策略：

- **低密度（内容少）**：采用"大字符主义" — 标题字号撑满，数据放大至 120px+ 作为背景视觉元素
- **中密度**：采用"双栏网格" — 2 列内容区格
- **高密度（内容多）**：采用"多栏网格" — 3 栏参考报纸排版

### Step 2: 生成 HTML

使用下面的设计规范生成完整的 HTML 文件。

### Step 3: 导出 PNG

运行截图脚本（紧凑裁切，优先对准 `.card` 节点，严禁残留大片空白）：

```bash
cd <skill-path>/scripts
python screenshot.py <path-to-html> [--output <output-png>] [--viewport 900x800]
```

如果指定了 `--output`，图片保存到指定路径；否则默认保存到 HTML 同目录下，文件名加 `_card.png` 后缀。截图前确保外层容器无多余空白，图片尺寸紧贴卡片。

---

## 设计规范

### 紧凑排版与留白极小化原则

1. **内边距紧致**：卡片容器 padding 采用 `20px~28px`，杜绝 50px+ 巨幅外边空旷带；
2. **内容密度自然饱满**：平行项采用 2~3 栏网格，卡片高度由内容自适应撑开，杜绝大框装小字；
3. **视口精准贴合**：截图高度严禁盲目设为 1200+，须与卡片真实高度一致（加 8~16px 安全余量）。

### 字体

```html
<link href="https://fonts.googleapis.com/css2?family=Noto+Serif+SC:wght@700;900&family=Noto+Sans+SC:wght@400;500;700&family=Oswald:wght@500;700&family=Inter:wght@400;600;700&display=swap" rel="stylesheet">
```

### 字号层级

| 用途 | 字号 | 字体 |
|------|------|------|
| 超大标题 | 72-84px, line-height: 1.0, weight: 900, letter-spacing: -0.04em | Noto Serif SC |
| 大标题 | 56px, line-height: 1.1 | Noto Serif SC |
| 中标题 | 32px, line-height: 1.2 | Noto Serif SC |
| 正文 | 18-20px, line-height: 1.6 | Inter / Noto Sans SC |
| 辅助信息 | 15-16px, line-height: 1.5 | Inter / Noto Sans SC |
| 元数据/标签 | 13px, letter-spacing: 0.15em, weight: 700, uppercase | Oswald |

### 色彩变量（深色杂志风）

```css
--accent: #e8613a;        /* 橙红色强调 */
--accent-light: #ff6b4a;  /* 浅强调色 */
--bg: #1a1a1a;            /* 深色背景 */
--bg-card: #222222;        /* 卡片背景 */
--text: #f0ece4;          /* 主文字（暖白） */
--muted: #888888;         /* 次要文字 */
--divider: rgba(255,255,255,0.08); /* 分割线 */
```

### 卡片框架（深色风格）

```css
.card {
  width: 900px;
  background: var(--bg);
  padding: 24px 28px; /* 紧凑内边距，留白极小化，防占地方 */
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  gap: 16px;          /* 紧凑组件间距 */
  box-shadow: 0 10px 30px rgba(0,0,0,0.4);
}
```

- 无噪点纹理 — 保持深色背景干净现代
- 左侧可加竖向强调条：`border-left: 5px solid var(--accent)`

### 移动端适配

```css
@media (max-width: 600px) {
  .card { padding: 28px 22px; }
  .main-title { font-size: 42px; }
  .grid-2 { grid-template-columns: 1fr; }
  .grid-cell { margin-bottom: 12px; }
  .card-num { font-size: 44px; }
}
```

### 内容布局模式

**2栏网格（一般内容）：**
```css
.grid-2 {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0;
}
.grid-cell {
  padding: 24px 28px;
  border: 1px solid var(--divider);
  border-radius: 2px;
  background: var(--bg-card);
}
/* 每个卡片：编号（超大数字） + 标题（粗体衬线） + 描述 */
.card-num {
  font-family: 'Oswald', sans-serif;
  font-size: 60px;
  font-weight: 700;
  color: var(--accent);
  line-height: 1;
  margin-bottom: 6px;
}
.card-title {
  font-family: 'Noto Serif SC', serif;
  font-size: 22px;
  font-weight: 900;
  color: var(--text);
  margin-bottom: 8px;
}
.card-desc {
  font-size: 14px;
  line-height: 1.6;
  color: var(--muted);
}
```

**3栏网格（高密度）：**
```css
.concept-row {
  display: grid;
  grid-template-columns: 1fr 1fr 1fr;
}
.concept-item {
  padding: 16px 20px;
  border-top: 3px solid var(--accent);
  background: var(--bg-card);
}
```

---

## 输出格式

1. 先输出 1 句话分析：「分析：高/中/低信息密度 — 采用 X 栏布局」
2. 输出完整 HTML（含 CSS）
3. 用 draw.io MCP 或 `scripts/screenshot.py`（Playwright，HTML → PNG）导出

## HTML 文件命名

使用 kebab-case，英文优先：`coding-agent-components.html`

## 移动端自检

生成后确认：正文文字在 600px 以下屏幕能否一眼看清。网格栏自动切换为单栏。

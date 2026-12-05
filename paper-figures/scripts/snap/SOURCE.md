# snap（随附副本）

本目录的 `snap.mjs` 是从主项目**复制**过来的副本，目的是让 paper-figures 在被单独安装时也能截图，不必依赖 snap 技能先装好。

## 真相源

```
<skills hub>/snap/scripts/snap.mjs     ← 唯一真相源，所有修改在 snap 技能内完成
```

## 同步

`snap` 技能更新后，把 `snap/scripts/snap.mjs` 覆盖到本目录的 `snap.mjs`，并运行 `node snap/tests/run-tests.mjs` 回归。

## 什么时候用它

| 输入 | 用什么 |
|---|---|
| `.svg` / `.pdf`（论文图、示意图） | **`scripts/preview.py`**（PyMuPDF 直出，零额外依赖） |
| `.html`（海报、演示页、网页） | 本目录 `snap.mjs` |
| 需要 audit / 像素对比 / 基线回归 | 本目录 `snap.mjs` |

## 依赖

Node.js 22+ 与本机 Chrome 或 Edge。论文图渲染不需要这些——用 `preview.py` 即可。

---
name: 3d-printing-cad-design
description: >-
  3D 打印机械 CAD 设计、参数化建模（build123d / CadQuery）、水密性校验与离线 Three.js 3D 网页预览全流程。Triggers: 3D打印, 参数化建模, CAD建模, 机械支架, 夹具, 电机底座, build123d, CadQuery, STEP预览, STL预览, 3D网页预览. Covers both custom 3D printed parts/assemblies and large imported STEP assemblies via STEP→GLB single-file offline preview.
---

# 3D 打印机械 CAD 建模与工程交付全流程规范 (3D Printing CAD Design Workflow)

本 Skill 沉淀了一套工业级、高可靠的 **3D 打印机械结构设计、参数化 CAD 建模、模型质检与交付闭环流程**。无论是设计电机安装底座、碳纤维管夹具、连接铰链还是复杂多件装配体，均应遵循以下五阶段工程标准执行。

---

## 运行环境

CAD 依赖（`trimesh`、`build123d`、`matplotlib`、`numpy`、`cascadio`、`fast-simplification`、`Pillow`）装在本地 miniconda/conda 环境（例如 Windows 下 `%USERPROFILE%\miniconda3\python.exe`），并需 Node.js 22+ 做预览 JS 语法校验。托管隔离 Python 运行时未装这些包，直接调 `python` 会报 `ModuleNotFoundError`——动工前先确认解释器能 `import build123d, trimesh`。

---

## 核心设计准则

1. **结构强度优先**：薄壁件、碳管等易劈裂件优先采用摩擦对夹/抱箍而非穿孔；相邻正交槽/孔之间预留 ≥3.0 mm 纯实心隔离壁，严禁空间贯通。
2. **传力路径清晰，拒绝死板方块**：按受力方向加加强筋、倒角与贴合轮廓，避免盲目做大实心块。
3. **Z 轴标高绝对受控（Z-Elevation Budgeting）**：建模前先写全局坐标分配注释，标定每层接触面、隔离壁与配合面的绝对标高，从源头杜绝干涉。
4. **100% 水密性（Watertight）自动化质检**：每个导出 STL 交付前必须过 `trimesh` 流形检验（无破面、无反向法线、无非流形边）。
5. **零插件离线 3D 预览**：交付包附带单文件 `preview.html`（Three.js 内嵌，提供爆炸分解、图层显隐与剖切透视）。

---

## 阶段一：需求与物理约束梳理

动手写代码前确认四类参数：

1. **安装基准 / 接口**：电机或安装面 PCD 孔心距、定位凸台直径与高度、走线避空孔、沉头螺钉下沉深度（确保螺钉头不干涉运动/贴合件）。
2. **主传力构件与装配公差**：构件截面尺寸；3D 打印内孔/槽按打印机精度预留 `+0.05 ~ +0.15 mm` 单边装配间隙。
3. **配合件与变体规格**：是否需要多规格参数化（如不同板厚/孔径/长度），采用统一参数函数生成，不手改复制代码。
4. **标准紧固件 BOM**：推荐 12.9 级 DIN912 内六角螺栓；防转六角螺母槽按外接圆半径 $R_{hex} = s / \sqrt{3}$、深度 = 螺母厚度 $+0.2\text{ mm}$ 设计。详见 [标准紧固件与沉槽公差规范](./references/hardware_fasteners.md)。

---

## 阶段二：参数化 CAD 建模（build123d）

使用 `build123d` 做 Brep 实体建模，动手前先读 [build123d 最佳实践](./references/build123d_best_practices.md)（Builder vs Algebra 模式、Sketch 约束、定位与镜像、常见报错）。

1. **先写 Z 轴标高分配注释**：把底面基准、各组件占用区间、隔离壁厚和顶面标高写成常量，全部零件引用同一组基准变量。
2. **函数化多规格变体**：把可变尺寸（壁厚、槽深、孔距）做成函数参数，同套逻辑导出全部变体。
3. **多件装配体实战示例**（电机底座 + 正交碳管抱箍 + 1/2/3mm 夹具）：见 [案例参考](./references/hub-clamp-case.md)。

---

## 阶段三：多重严苛质检与几何验证 (Verification & QA)

在向用户汇报或交付 STL 前，必须完成以下 4 项自动化验证：

1. **水密流形检测（Watertight Check）**：
   运行质检脚本：
   ```powershell
   python scripts/check_stl_watertight.py <folder_path>
   ```
   - 验证所有 STL 的 `is_watertight == True`。
   - 检查是否有非流形边、法线反转。
2. **三维包围盒与高度校准（Bounds Check）**：
   - 打印每个零件的 `mesh.bounds`，确认零件的 Z 高程与初始标高规划表完全吻合（无翻转、无位移偏置）。
3. **干涉与零碰撞校验（Interference Check）**：
   - 在 `build123d` 中构建装配 Compound，并导出完整的总成 STEP 文件。
4. **多视角渲染确认**：用 `matplotlib` 3D 或离线预览渲染多个关键视角，确认壁厚、沉头避让、隔离层与装配方向无干涉。
5. **外部大型装配体（导入的 100MB+ STEP）的替代质检闭环**：
   - 第三方装配体无法逐件水密检测，改用：转换返回码 `rc=0` → 预览 HTML 用 snap 体检 **0 控制台错误** → 多角度截图目检（模型完整、无散架、无穿模）；
   - 目检发现"异物"时，先用数据定位再动手删：解析 glTF JSON 查零件名/颜色/包围盒（OCCT 导出会保留 STEP 零件名），或用"隐藏颜色组 + 截图"二分法锁定（见阶段四与避坑手册）。

---

## 阶段四：零插件 3D 网页预览生成 (Three.js Interactive Preview)

生成包含在交付包中的本地 HTML 3D 预览。**先判断模型规模，再选路线**（两条路线均要求：完全离线单文件、双击即开、Three.js 一并内嵌）。

### 路线 A：自建小模型（≤ 50 件，STL 均在手）

1. **网格数据内嵌**：用 `trimesh` 读取 STL 的 vertices/normals/faces，顶点取整到 0.01mm，`json.dumps(..., separators=(',', ':'))` 紧凑 JSON 内嵌。
2. **Three.js 一并内嵌**：`three.min.js` 与 `OrbitControls.js`（r128）放进 `<script data-lib="...">` 属性标签内嵌——带属性的标签会被语法检查器自动跳过，且文件彻底离线（答辩现场无网也不白屏；依赖 CDN 的预览在现场是有白屏风险的）。
3. **核心交互能力**：爆炸分解滑块（Explode Slider）、零件图层显隐勾选框、多规格变体切换按钮（有变体时）、剖切平面透视（`THREE.Plane` 检查壁厚与内部孔槽）。

### 路线 B：外部大型装配体（100MB+ STEP，整机/板卡级参考设计）

**严禁把全精度网格转成 JSON 数组内嵌**（360 万面 ≈ 145MB 文本，浏览器解析即卡死）。正确做法：

1. **转换**：`python scripts/step_to_glb.py <input.stp> <output.glb>`，cascadio（OCCT 并行）转 GLB，tol_linear=0.1mm / tol_angular=0.5°。实测 251MB STEP 约 205s 转 44MB GLB。**输出路径必须纯 ASCII**——OCCT 写不了中文路径，会在耗尽数分钟的转换*结束*时报 `Cannot open output file` 前功尽弃；脚本已自动先落临时目录再移回。
2. **内嵌**：GLB 以 base64 放入 `<script type="text/plain" data-payload="glb-base64">`（严禁作为 JS 字符串拼接），浏览器端 `GLTFLoader.parse(ArrayBuffer)` 直读。251MB STEP → 约 60MB 单文件，**零简化、零精度损失**。
3. **未经用户明确要求，不做任何面数简化/预算**。确需简化时用 `fast_simplification` 并单独征得确认。
4. **合并几何的铁律（违反 = 整个装配散架，已踩坑一次）**：
   - 每件先 `geometry.applyMatrix4(mesh.matrixWorld)` 烘焙节点世界变换——glTF 装配的位置/旋转挂在节点树上，几何体本身只是局部坐标；
   - 烘焙前必须 clone 位置/法线/索引属性——同一 meshDef 会被多节点实例复用，直接改共享缓冲区会互相污染；
   - 按材质颜色合并成组（1.4 万零件 → 约百个 draw call），侧栏提供颜色组显隐。
5. **显示正确性**：
   - r128 GLTFLoader 不做 sRGB 转换：保持默认 Linear 管线 + `NoToneMapping`，CAD 颜色原样还原；
   - **灯光只用中性白光**——彩色补光会把黑色橡胶脚垫照成"蓝色异物"、把灰色机壳照成金色，诱发误判删错零件；
   - 不全局覆盖 metalness/roughness（假高光误导材质判断）；
   - 模型单位常为米：整体 `scale.setScalar(1000)` 转毫米，剖切滑块/包围尺寸才有物理意义。
6. **参考 CAD 的垃圾几何**（丝印面片、冗余备用外壳、虚拟网络节点）：用 `EXCLUDED_COLORS` 颜色黑名单剔除。定位"屏幕上某个异物是什么"禁止靠猜，用二分法：复制 HTML → 正则替换排除集 → 每轮 snap 截图对比，2~3 轮锁定颜色组（详见 [Three.js 预览避坑与调试手册](./references/threejs_preview_pitfalls.md)）。

### 展示级电子硬件渲染与 4K 报告出图

面向方案报告/评审展示的电子整机、多卡算力样机或高密度板卡，除上述离线交互预览外，遵循 [电子硬件展示渲染与 4K 报告出图规范](./references/hardware_showcase_rendering.md)：
- **布局与电路真实性**：嵌入真实模组 CAD 与板卡化重构（拒塞商用成品盒）；连续整板不乱加隔墙；高速光口紧贴各卡自身连接器；用 2K 阻焊微带线 + `bumpMap` + 接触 AO 与多相 VRM/EMI 屏蔽罩替代假 3D 走线。
- **展示 PBR 与 4K 报告闭环**：展示级预览用中性白棚拍 `PMREM` + 低环境光 + `ACESFilmicToneMapping`（禁 `EdgesGeometry` 描边）；报告主图走「3D 白底锁拓扑 → 棚拍重绘 → 4K 升采样 + 4 点透视修字」闭环；外圈指示图先用 50 px 网格探针定锚并顺时针零交叉排布；严禁位图套壳 `<svg><image>` 冒充高清矢量 SVG。

### 界面风格规范（unslop 定稿）

预览的侧栏/面板 UI 按「仪器面板」方向执行：墨蓝中性 ramp（`#0b0f19` 底与场景同色 / `#111827` 侧栏 / `#1f2937` 卡片）+ 单一强调色 `#38bdf8`（只用于交互态与列头/提示框左细线）；3D 视口是屏上唯一主视觉，多色内容只出现在模型与光束里。硬禁项：徽章药丸、`uppercase`/宽字距、字重 >600、`transition: all`、彩色底提示框；间距走 4px 网格（侧栏/卡片 padding 16、行距 8、组头 12/8）、数字 `tabular-nums`、文案无感叹号。精确值表与渲染门禁见 [预览界面风格规范](./references/preview_ui_style.md)；灯光与材质还原的正确性规则仍以路线 B 第 5 条为准，两线勿混。

### 语法与渲染双重校验

```powershell
python scripts/check_preview_syntax.py preview.html
```
- 有 node 时自动对每个应用脚本块跑 `node --check` 强校验，无 node 退回括号配对检查；
- `data-lib` 库块与 `type="text/plain"` 数据块自动跳过（旧版对 three.min.js 里的 `isNaN` 会误报 NaN）；
- 再用 snap 体检（0 控制台错误）+ 截图目检作为渲染门禁。

### 交付说明文件（强制工序）

**每一个预览 HTML 都必须配套同名 README**：`<预览文件名>.README.md`，与 HTML 同目录、同名前缀，随交付包一起发出。**缺 README 的预览视为未交付。** README 必须包含以下七项：

1. **这是什么**：一句话说明预览对象与数据来源（源模型文件 / 方案文档路径）
2. **打开方式**：双击即开、是否离线、首次加载时长与硬件建议
3. **内容概览**：面数 / 尺寸 / 颜色分组等统计，或场景构成清单（与示意图序号一一对应）
4. **交互功能**：逐项列出滑块、显隐、剖切、跨距等操作
5. **已剔除 / 近似说明**：被剔除的冗余几何（颜色组）与程序化近似器件同真实件的差异
6. **再生成方法**：生成脚本、依赖与执行步骤（模型更新后可一键重建）
7. **已知限制** 与必要的安全提示（如激光安全）

> 工序位置：生成预览 → 语法/渲染双重校验 → **写 `<name>.README.md`** → 交付。README 写完应自查：一个拿到文件的新人，不问任何人就能打开、看懂、改出自己需要的版本。

---

## 阶段五：交付物规范与发包打包 (Packaging & Fabrication)

完成建模与质检后，按统一结构整理交付目录（完整多件装配体目录样例见 `references/hub-clamp-case.md`）：

```text
3D打印交付文件_<项目规格名>/
├── preview.html & preview.README.md    # 离线 3D 交互预览 + 使用说明
├── 3D打印与装配说明_<项目规格名>.txt     # 打印店切片友好纯文本发包清单（材料/壁厚/填充/五金 BOM）
├── 设计尺寸与装配工程规范_<项目名>.md    # 工程尺寸、Z 轴标高与公差记录
├── 完整总成_<项目规格名>.step            # 通用 CAD 总成（SolidWorks / Fusion360 可开）
└── <零件名>.stl / .step                 # 各独立零件（按需含变体规格）
```

### 打印参数推荐标准
- **材料选择**：优先选用 PETG、ABS、ASA 或 尼龙 PA12（避免高温软化，韧性好抗开裂）。
- **壁厚与填充**：外圈壁厚（Wall Loops）$\ge 4$ 层（厚度 $\ge 1.6\text{mm}$），填充率（Infill）$\ge 40\%$（推荐螺旋或蜂窝填充 Gyroid），保证螺栓大扭矩夹紧时不破裂。


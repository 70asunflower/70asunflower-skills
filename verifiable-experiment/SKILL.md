---
name: verifiable-experiment
description: "把刚设计完的实验改造成可检验、可复算、防伪造的实验记录（Triggers: 试验设计完了, 加日志, 加监控, 可检验, 防 AI 乱编数据, 人工核查实验）。按命题与计时区间设计 L0–L3 可开关的日志与监控（不落在计时区间），每次运行独立目录、manifest/哈希/原始事件流，生成 verify_run 核查脚本并做日志开销对照试验。适用于需要让 AI 跑实验、由人核查是否真实执行与数据是否可信的场景。"
agent_created: true
---

# verifiable-experiment —— 把设计完的实验改造成可检验记录

## 何时使用

- 用户刚设计完一个实验、基准或对照试验，要求加日志、监控、审计、可复算、防偷懒、防幻觉、防乱编数据。
- 已有实验只能给出汇总数字，原始日志会被覆盖，或无法证明是否真实运行。
- 需要让 AI 跑实验、由人核查它是否真的跑了、数据是否可信。
- 不适用：纯文档整理；与实验证据无关的普通业务代码改造。

## 核心目标

报告里的每个数字都能从落盘的原始事件重新算出来，并且能证明这些事件没有被事后改写、确实在目标环境发生过。

四条底线：

1. **原始事件是唯一事实**：汇总由脚本从原始事件重算；AI 只产出 `run_id`，不手写结论数字。
2. **记录者独立于执行者**：日志由控制端（人的电脑）通过 SSH 拉取并归档，不信任执行侧副本；哈希只能防误改，防不了有全权限的执行者。
3. **采集不落在计时区间**：事件时刻用 `perf_counter_ns()` 当场取，序列化与写盘放到请求计时结束之后或独立进程。
4. **每次运行独立目录、只追加、不覆盖**：`tmp/` 不是归档区；报告引用的运行必须落到 `logs/runs/<run_id>/` 或控制端归档目录。

## 工作流

按顺序执行五步，每一步产出可检查的交付物。

### 第 1 步：读实验设计，列命题与计时区间

先读实验代码与配置，产出两张表，不要先写日志代码。

| 要证明的命题 | 证据 | 事件 / 字段 | 对应检查 |
|---|---|---|---|
| 真的在目标设备跑过 | 运行窗口 + 资源曲线 + 设备指纹 | `manifest`、`resources.jsonl`、`raw/env.json` | 执行痕迹、时序自洽 |
| 每次试验/调用耗时 | 逐次计时事件（零 I/O 采集） | `trials.jsonl`（或 `client/server_calls.jsonl`） | 重算对比 |
| TTFT / TPOT / 输出（推理类） | 逐词元到达时刻 | `tokens.jsonl`、`result.json` | 重算对比、输出一致 |
| 配置按预期生效且非合成数据 | 请求/生效对照 + 数据来源标记 | `requested/effective`、`source=measured` | 配置合规、数据来源 |
| 结果没被改写 | 控制端归档 + 哈希 + 外部 nonce | `checksums.sha256`、`EXP_RUN_NONCE` | 完整性、Nonce 绑定 |

同时标出**计时区间**：哪些耗时字段是实验要报告的（如 `request_s`、`model_s`、`compute_ms`、`grpc_ms`），这些区间内禁止任何日志 I/O、JSON 序列化、`fsync`、子进程调用。把区间边界写进改造清单。

### 第 2 步：定分级与开关

在实验配置里加 `[telemetry] level = 0|1|2|3`，支持命令行 `--telemetry` > 环境变量 `EXP_TELEMETRY_LEVEL` > 配置文件 > 默认值（模板提供 `resolve_telemetry_level()`）；控制端另通过 `EXP_RUN_NONCE` 下发随机串（可用 `python assets/evidence.py nonce` 生成）。实际级别与 `source`（`measured`/`mock`/`synthetic`）写入 `manifest.json`，使"带日志"与"不带日志"成为同代码同配置的单变量对照。

| 级别 | 记录内容 | 用途 | 开销定位 |
|---|---|---|---|
| L0 关闭 | 只写 `result.json` 汇总 | 纯性能基线 | 基线 |
| L1 摘要 | 每请求分阶段耗时、逐词时间、路由/拓扑、低频资源采样 | 常规性能实验 | 低 |
| L2 审计 | L1 + 逐调用 JSONL、manifest、环境快照、哈希清单 | 对外引用、人工核查（默认） | 目标 <1%，计时区外 |
| L3 取证 | L2 + 原始 stdout/stderr、`dmesg`/`nvidia-smi -L`/`ethtool`/`docker ps`、控制端看门狗 | 异常排查、争议复核 | 仅排查用 |

### 第 3 步：改造代码

按 `references/patterns.md` 的挂点改：

1. 删掉所有 `filemode='w'` 的日志打开方式，改为按 `run_id` 追加 JSONL。
2. 计时区内只记录时间戳与事件字典到内存列表（推荐 `with rec.measure("trials", ...)`，零 I/O）；请求计时停止后统一 `rec.flush()` 刷盘；队列有上限且溢出记 `dropped_events`。
3. 资源采样放独立进程/线程，避免在主进程里每秒 fork `nvidia-smi`。
4. 每次运行写 `manifest.json`（schema `experiment.evidence.v2`）：代码版本与未提交改动、配置哈希与同名防冲突副本、脚本/权重哈希、设备指纹（L2 同步落盘 `raw/env.json`）、起止时间、`source` 与 `nonce`。
5. 控制端在运行结束后通过 SSH 拉取原始日志到自己的归档目录，计算哈希并生成 `checksums.sha256`（自动排除 `checksums.sha256` 与 `verify.json`，重复核查不自毁）。
6. 失败运行同样归档，用 `with RunRecorder(...) as rec:` 自动记录 `status.json`（`ok`、`exit_code`、`pid`、`duration_s` 与异常栈）。

可直接复制 `assets/evidence.py` 作为记录器模板（零外部依赖、跨 Windows/Linux）。

### 第 4 步：写核查脚本

基于 `assets/verify_run_template.py` 生成项目自己的 `verify_run.py`，接入本项目的重算函数（内置通用 `duration_ms` 指标重算），执行全链路核查：

```bash
python verify_run.py <run_dir> --expected-nonce <ctrl_nonce> [--tolerance 0.01] [--json]
```

检查项覆盖：

1. 完整性：`manifest.run_id == 目录名`，`checksums.sha256` 哈希与文件一一对应、无越界路径、无未登记文件。
2. 数据来源与 Nonce：`source == "measured"`（默认拒绝 `mock`/`synthetic`，除非显式 `--allow-non-measured`）；`nonce` 匹配 `--expected-nonce` 且出现在**每个非空事件流的全部事件**中（防中间拼接）。
3. 可重算：从事件流重算调用次数、均值（`duration_ms` / `compute_ms` / TTFT / TPOT / 词元数），与 `result.json` 在容差内一致；L2 至少有 1 项可对比指标。
4. 时序自洽：`dropped_events == 0`；单调时钟 `ts_mono_ns` 递增且不早于 `created_mono_ns`；`epoch` 与 `mono` 漂移 < 1 s；事件时间戳落在 `[started_epoch, ended_epoch]` 内。
5. 真实执行痕迹：`raw/env.json` 与 `manifest.env` 主机名/`boot_id` 一致；`status.ok` 为真、退出码为 0、PID 存在；存在 GPU 时资源采样出现非零负载。
6. 配置合规与输出一致：`effective` 与 `requested` 共享键一致；`output_sha256`、生成词元数与事件流一致。

产出 `verify.json`（`ok`、逐项 `checks`、`recomputed`、`reported`、`compared`、`digest`）。人工只跑这一条命令，看 `ok` 与重算指标；争议时再查 L3 原始日志。字段与判定细则见 `references/schema.md`。

### 第 5 步：做日志开销对照试验

用开关本身做矩阵：同一任务、同一设备、同一配置，`telemetry=0 / 1 / 2 / 3` 各跑 5 次（预热 1 次、交错顺序），运行内置对照脚本自动汇总中位数、P95、标准差及相对 L0 差值：

```bash
python scripts/compare_overhead.py --runs-dir logs/runs [--metric request_s] [--warmup 1] [--max-pct 1.0] [--max-ms 10.0] [--json]
```

- 判定：L2 相对 L0 的关键耗时中位数差异满足 `<= max-pct` 且 `<= max-ms`（默认 `<1%` 且 `<10 ms`，且拒绝混入 `mock`/`synthetic` 运行）即返回退出码 0，可作为默认审计级别。
- 若超标：把逐调用事件改为请求结束一次性 `flush()`，或把资源采样间隔从 1 s 放到 2 s，再复测。
- 把对照的原始目录与 `--out` 报告一并归档，作为"日志不干扰性能"的证据。

## 反偷懒 / 反幻觉检查表

| 偷懒或编造方式 | 对应证据与检查 |
|---|---|
| 没跑，复述旧结果 | 控制端下发的 `nonce`、新运行窗口、资源曲线、新时间戳 |
| 换小模型、换参数、换设备 | 配置哈希、`effective` 字段、权重索引哈希、设备指纹、生成词元数 |
| 改日志、改 JSON、补数字 | 控制端归档、`checksums.sha256`、`verify_run` 重算对比、提交时间线 |
| 只留成功运行，删失败 | 失败目录与 `status.json` 强制保留，台账记录尝试次数 |
| 手写摘要代替原始数据 | 只信 `verify_run` 的重算结果；摘要必须能由事件复现 |
| 报告数字与日志对不上 | 重算与容差比对，任何一项不通过即判运行无效 |
| 采样缺失但不说 | `missing_or_not_recorded` 字段显式列出缺失项与原因 |

## 常见坑

- 在计时区间内写文件、`fsync`、做 JSON 序列化或调用子进程。
- 每秒 fork `nvidia-smi`；心跳里每次全量采集 `cpuinfo`。
- 日志用 `filemode='w'` 覆盖；把 `tmp/` 当归档；只保存汇总不保存原始事件。
- 只记录成功请求；异常被静默吞掉；事件队列满了静默丢弃而不记 `dropped`。
- 单位口径混乱（MiB、GB、GiB 混写）；把合成数据或单元测试产物当成实测。
- 让 AI 自己验证自己；`nonce` 只写在 manifest 而不进入事件流。
- 只看哈希不看内容：哈希能防误改，防不了有写权限的执行者，必须配合控制端采集。

## 文件指针

- 运行目录布局、`manifest` 字段、事件字段、`verify.json` 结构与判定细则：`references/schema.md`
- 计时区间规则、异步写入模式、采样器开销、控制端采集、nonce 与设备指纹、开销对照协议：`references/patterns.md`
- 记录器模板（复制到项目后按需改，支持 `measure()` 与 `nonce` 子命令）：`assets/evidence.py`
- 核查脚本模板（复制到项目后接入重算函数，支持 `--expected-nonce` 与 `--json`）：`assets/verify_run_template.py`
- 日志开销对照脚本（自动汇总 L0–L3 指标并判定阈值）：`scripts/compare_overhead.py`
- 自动化反篡改测试（验证模板与对照脚本）：`python -B tests/test_verifiable_experiment.py`

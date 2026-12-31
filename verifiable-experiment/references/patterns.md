# 无侵入采集与防伪造模式

> 本文档总结跨语言通用的低开销采集与防伪造模式；下方代码与配置以 Python/TOML 示意，C++/CUDA、Rust、Shell 批处理或嵌入式项目可按自身惯用原语等价实现，不必死套固定类或文件名。

## 目录

- 计时区间规则
- 缓冲与刷盘
- 采样器开销与隔离
- 开关接线
- 控制端采集与 nonce
- 设备指纹与执行痕迹
- 开销对照试验协议
- 边界

## 计时区间规则

先标出实验要报告的耗时字段，把它们当作"禁区"：

```text
request_s  ├─ 预处理 ─┬─ 模型/计算 ─┬─ 传输等待 ─┬─ 后处理 ─┤
           ↑ 只允许在此记录时间戳与事件字典，禁止 I/O、JSON、fsync、子进程
```

- 事件时刻在发生时用 `time.perf_counter_ns()` 取；`epoch` 只在请求开始/结束各取一次，用锚点换算。
- 事件先放内存列表；请求计时停止并写入 `samples` 之后，再统一追加到 JSONL。
- 需要实时落盘时，用独立 writer 进程（管道/队列）；队列满时记 `dropped` 计数并标记运行降级，不能让推理线程阻塞。
- 写盘用缓冲追加，结束时 `fsync` 一次；不要每行 `fsync`，不要写网络盘。

## 缓冲与刷盘

```python
# 方式 A：推理/核心循环内手工记录（零 I/O）
t0 = time.perf_counter_ns()
out = layer(x)
t1 = time.perf_counter_ns()
buffer.append({"ts_mono_ns": t1, "layer": i, "compute_ms": (t1 - t0) / 1e6})

# 方式 B：直接用 RunRecorder.measure() 上下文（退出时仅写入内存缓冲）
with rec.measure("trials", {"trial": i}):
    out = run_once(x)

# 请求计时结束、sample 已记录之后：刷盘
rec.flush()
```

- 逐调用事件数量 = 调用次数（如 52 词元 × 33 层 = 1716 行），一次请求结束写一次只有几百 KB，放在 `request_s` 之外。
- 线程安全：每线程/每请求独立缓冲，刷盘时加锁或由单线程汇总，避免交错写坏行。

## 采样器开销与隔离

| 采集项 | 典型成本 | 处理 |
|---|---|---|
| `nvidia-smi` 查询 | 子进程启动，几十到几百毫秒 | 独立进程；间隔 ≥1 s；能用 `pynvml` 或 `tegrastats` 替代就替代 |
| `cpuinfo.get_cpu_info()` | 较重的库调用 | 注册时采一次，心跳只传动态字段 |
| `/proc/meminfo`、`/proc/stat` | 微秒到毫秒级 | 可留在采样线程；按差值算 CPU 利用率 |
| `psutil` 进程 RSS | 毫秒级 | 采样线程内调用即可 |
| `dmesg`、`ethtool`、`docker ps` | 十到百毫秒级 | 只在运行开始/结束各采一次，放 `env.json` |

- 采样器与推理分进程最稳；至少分线程，且不要与推理线程争同一把锁。
- 采样结果先放内存，运行结束写 `resources.jsonl`；采样失败保留 `null` 并在 `missing_or_not_recorded` 写明原因。
- 1 s 间隔适合分钟级请求；毫秒级请求用 2–5 s 或事件触发采样，并在报告里注明间隔。

## 开关接线

```toml
[telemetry]
level = 2          # 0 关闭 / 1 摘要 / 2 审计 / 3 取证
sample_interval_s = 1.0
```

- 优先级：命令行参数 > 环境变量 > 配置文件 > 默认值。档位数量（如 2 档 `off/on` 或 4 档 `0–3`）与开关命名按项目既有习惯定制即可（Python 参考模板默认使用 `EXP_TELEMETRY_LEVEL` 与 `resolve_telemetry_level()`）。
- 实际生效级别写入 `manifest.json` 与 `result.json` 的 `requested/effective`；关闭时不得偷偷写 L2 文件。
- 每个级别在代码里对应明确的开关判断，不要用"文件是否存在"猜级别。

## 控制端采集与 nonce

- 控制端（人的电脑）在运行前生成随机 `nonce`（可借助 `python assets/evidence.py nonce` 或任意随机串工具），通过环境变量（如 `EXP_RUN_NONCE`）或命令行参数传给执行端，同时写入自己的记录。
- 运行结束后，控制端用 SSH 直接拉取设备上的原始日志与结果到自己的归档目录，计算哈希并写 `checksums.sha256`；不要只接收执行端复制过来的文件。
- 校验时用 `verify_run.py <run_dir> --expected-nonce <nonce>`，要求 `nonce` 出现在 `manifest.json` 与每个非空事件流的全部事件中；只出现在 manifest 或首末事件都可能被补写或中间拼接。
- 最稳的形态：控制端启动一个看门狗，在运行窗口内周期性记录设备上的进程、GPU 利用率与时间戳，和结果里的运行窗口对齐。

## 设备指纹与执行痕迹

- `env.json` 记录：`hostname`、网卡 MAC、`/proc/sys/kernel/random/boot_id`、`nvidia-smi -L` 的 GPU UUID、驱动与 CUDA 版本、Python/torch/transformers 版本。
- 运行窗口内资源采样应出现与负载一致的 GPU 利用率/功耗上升；全零或恒定值判为可疑。
- 保留进程 PID、退出码、加载进度日志；失败运行同样保留。
- 权重目录记录索引文件哈希与分片大小，防止换模型或换分片。

## 开销对照试验协议

1. 固定任务、图片、生成长度、设备、代码版本与配置，只改 `telemetry.level`。
2. 每个级别先预热 1 次，再跑 5 次正式请求；级别顺序交错（0,2,1,3,0,2…）避免温度/频率漂移只影响某一级。
3. 指标：`request_s`、`model_s`、`ttft_model_s`、`tpot_s`、整批墙钟时间；报告中位数、P95、样本标准差。
4. 判定：L2 相对 L0 的请求耗时中位数差异落在重复测量波动内（如 <1% 且 <10 ms）即可接受；否则降级写入方式或降低采样频率后复测。
5. 把对照的原始事件按同一目录格式落盘，运行 `python scripts/compare_overhead.py --runs-dir <dir>` 自动产出 Markdown/JSON 对照报告作为"日志不干扰性能"的证据；报告里写清 L2 相对 L0 的差值。

## 边界

- 执行者对设备与仓库有完全写权限时，本地哈希、nonce、manifest 都可能被整体伪造；真正的约束是"控制端采集 + 人工触发/见证 + 人工执行校验"。
- 单元测试、mock 与合成仿真产物必须标 `source: mock|synthetic`，与 `measured` 目录分开，不能进入实测归档。
- 日志级别切换本身会改变运行时间，报告性能数字时必须注明该次运行使用的级别。

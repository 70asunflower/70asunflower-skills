# 运行目录、字段与核查规则

> 本文档为**参考范式**而非强制代码契约。不同语言或已有日志框架的项目可自由选用 JSONL、CSV、原生文本 log 或二进制转存，核心是保证等价证据完备、不覆盖历史运行、便于核查脚本重算且方便人工通读全部实验与原始日志。

## 目录

- 目录布局
- manifest.json
- 事件流字段
- result.json 要求
- verify.json 与判定规则
- 单位与命名

## 目录布局

```text
logs/runs/<run_id>/            # run_id = 时间戳-git短号-随机号
├── manifest.json              # 身份与完整性锚点
├── config/
│   ├── requested.json         # 请求侧配置（或 TOML 原样副本）
│   ├── effective.json         # 实际生效值
│   ├── topology.json          # 执行位置、层分配、远程层列表
│   └── routes.json            # 路由快照（分布式时）
├── raw/
│   ├── master.log
│   ├── worker-<host>.log
│   ├── infer.log
│   ├── client_calls.jsonl     # 逐次远程调用（核心）
│   ├── server_calls.jsonl     # 服务端逐段计算（核心）
│   ├── tokens.jsonl           # 逐词元到达时刻
│   ├── resources.jsonl        # 资源采样原始序列
│   └── env.json               # 设备与链路快照
├── result.json                # 汇总结果，可由 raw 重算
├── checksums.sha256           # 除自身与 verify.json 外所有文件的 SHA256
├── verify.json                # verify_run.py 产出
└── status.json                # 成功/失败、退出码、PID、时长与错误摘要
```

规则：只追加、不覆盖；失败运行保留；建议在根目录下维护追加式运行台账（如 `runs_index.jsonl` 或 `ledger.csv`，记录每次成功/失败的 `run_id`、档位、退出码与路径），便于人工逐条核验全部实验与原始 log。`tmp/exp_runs/` 只作草稿，报告引用的运行必须落到正式归档目录或控制端归档目录。

## manifest.json

| 字段 | 说明 |
|---|---|
| `schema` | 固定字符串，默认 `experiment.evidence.v2` |
| `run_id` | 与目录名一致 |
| `source` | 数据来源：`measured`（默认）/ `mock` / `synthetic`，非实测不得进入实测归档 |
| `nonce` | 控制端/人工下发的随机串（`EXP_RUN_NONCE`），同时写入每条落盘事件 |
| `telemetry_level` | 0–3，实际生效级别（`EXP_TELEMETRY_LEVEL` 可覆盖） |
| `created_epoch` / `created_mono_ns` | 墙钟（秒）与单调时钟（纳秒）锚点 |
| `started_epoch` / `ended_epoch` / `ended_mono_ns` | 运行起止窗口 |
| `dropped_events` | 事件缓冲溢出丢弃条数；正常核查要求为 `0` |
| `git` | `commit`、`branch`、`dirty`、`status_lines`、`untracked_count`、`diff_sha256` |
| `config_hashes` | 配置文件路径 → SHA256 |
| `file_hashes` | 部署代码/脚本路径 → SHA256 |
| `weights` | 权重或数据集目录、索引文件、分片大小与哈希（可只哈希索引） |
| `env` | 主机名、OS/CPU/Python、PID、工作目录、torch/CUDA/驱动、GPU UUID、`boot_id` |
| `executor` | 执行者标识（`pid`、`argv` 及调用方说明） |
| `missing_or_not_recorded` | 缺失字段与原因列表 |

## 事件流字段

所有 JSONL 每行一个对象，必须带 `ts_epoch`（秒）与 `ts_mono_ns`（`perf_counter_ns()`），并用 `run_id`、`nonce` 关联。

| 文件 | 必记字段 |
|---|---|
| 通用计时流（如 `trials.jsonl`、`steps.jsonl`） | `duration_ms`、`ok`、`error`（可选）及实验自定字段；推荐用 `RunRecorder.measure()` 记录 |
| `client_calls.jsonl` | `session_id`、`call_seq`、`token_index`、`layer` 或段范围、`endpoint`、`request_bytes`、`response_bytes`、`encode_ms`、`grpc_ms`、`decode_ms`、`total_ms`、`status`、`retry` |
| `server_calls.jsonl` | `session_id`、`start_layer`、`layers`、`compute_ms`、`to_device_ms`、`seq_len`、`unpack_ms`、`input_bytes`、`pid`、`device`、`allocated_mib`、`peak_mib`、`error` |
| `tokens.jsonl` | `request_index`、`token_index`、`token_id`、`ts_model_s`、`ts_request_s`、`finish_reason` |
| `resources.jsonl` | `t_s`、`mem_free_mib`、`mem_available_mib`、`cpu_util_pct`、`gpu_util_pct`、`gpu_freq_mhz`、`gpu_power_w`、`gpu_temp_c`、`gpu_mem_used_mib`、`rss_mib`；缺失字段保留 `null` 并登记原因 |

`env.json` 至少包含：`hostname`、`platform`、`python`、`torch`、`cuda`、`driver`、`boot_id`、`gpu_list`（`nvidia-smi -L`）、`link`（`ethtool` 协商速率与双工）、`occupancy`（`docker ps` 或常驻推理进程）、`nvm_oom_count`（`dmesg` 中 NVRM 内存分配失败条数）。

## result.json 要求

顶层至少区分三组，避免"请求配置"与"实际执行"混写：

- `requested`：请求侧配置（模式、开关、任务、图片、生成长度）。
- `effective`：实际生效值（`use_cache`、`output_hidden_states`、dtype、device、生效提示词）。
- `topology`：执行位置（单机全本地 / 分布式层分配 / 远程调用次数）。
- `samples`：逐请求指标（`request_s`、`model_s`、`ttft_request_s`、`ttft_model_s`、`tpot_s`、`generated_tokens`、`phase_s`、`peak_alloc_mib`）。
- `stats`：由 `samples` 计算的均值、中位数、样本标准差、最小、最大、样本数。
- `missing_or_not_recorded`：缺失字段与原因列表。

## verify.json 与判定规则

```json
{
  "ok": true,
  "run_id": "...",
  "verified_at": "...",
  "checks": [{"name": "integrity", "ok": true, "detail": "..."}],
  "recomputed": {"calls": 1716, "tpot_s": 0.1521},
  "digest": "<sha256 of canonical checks+recomputed>"
}
```

| 检查 | 通过条件 |
|---|---|
| 完整性 | `manifest.run_id == 目录名`；每个文件哈希与 `checksums.sha256` 一致且无越界路径；无缺失或未登记文件 |
| 数据来源 | `manifest.source == "measured"`（默认拒绝 `mock` / `synthetic`，除非显式 `--allow-non-measured`） |
| Nonce 绑定 | `nonce` 出现在 `manifest.json`（可选校验 `--expected-nonce`）且每个非空事件流的全部事件都匹配该 `nonce` |
| 可重算 | 重算指标与 `result.json` 的差值在容差内（默认相对 1% 或绝对 1e-6，按字段类型定）；L2 至少有 1 项可对比指标 |
| 时序自洽 | `dropped_events == 0`；事件 `ts_mono_ns` 递增且不早于 `created_mono_ns`；`epoch` 与 `mono` 差值漂移 < 1 s；事件时间戳落在 `[started_epoch, ended_epoch]` 窗口内 |
| 执行痕迹 | `raw/env.json` 与 `manifest.env` 的主机名、`boot_id` 一致；`status.ok` 为真且退出码为 0、PID 存在；存在 GPU 时资源采样出现非零负载 |
| 配置合规 | `requested == 预期`；`effective` 与 `requested` 共享键一致；`topology` 为预期模式；任务开关一致 |
| 输出一致 | 输出文本哈希、输入样本哈希、生成词元数与 `result.json` 一致 |

任何一项失败即 `ok=false`，退出码 1。核查脚本负责快速机械交叉印证（输出 `ok`、失败项与 `recomputed`），同时保留未截断的原始 log、配置快照与运行台账，支持人工逐条深查全部实验。

## 单位与命名

- 时间：事件用 `ms` 或 `s` 并在字段名带单位；模拟/校准原始样本可用 `us`，字段名同样带单位。
- 容量：统一 `MiB`、`GiB`，与 `MB`、`GB` 区分；引用外部记录时注明原口径。
- 事件名：小写加下划线，不带版本号；格式变更改 `schema` 字段，不在文件名加 `_v2`。

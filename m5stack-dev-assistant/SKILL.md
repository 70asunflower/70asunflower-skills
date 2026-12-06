---
name: m5stack-dev-assistant
description: M5Stack 开发全流程助手（默认板子 M5StickS3）：环境初始化、编译、烧录、串口监视、恢复默认程序五条子流程合并为一个技能，按用户意图路由到对应参考文件。当用户要求初始化 M5Stack 开发环境、安装 arduino-cli 或 ESP32 工具链、编译或构建 Arduino sketch、烧录或上传固件、查看串口日志、恢复默认程序或重置板子时使用。Triggers include /m5-setup, /m5-compile, /m5-flash, /m5-monitor, /m5-reset, "初始化 M5Stack 环境", "安装 arduino-cli", "编译 sketch", "烧录", "上传固件", "看串口日志", "串口监视器", "恢复默认程序"; compile, build, flash, upload or monitor an M5Stack sketch.
---

# M5Stack 开发助手

一个技能覆盖五条子流程。按用户意图选子流程，先读完本文件（共用逻辑都在这里），再读对应参考文件执行。

| 用户意图 | 子流程 | 参考文件 |
|----------|--------|----------|
| 初始化环境 / 装 arduino-cli / 准备工具链 | setup | [references/setup.md](references/setup.md) |
| 编译 / 构建 sketch | compile | [references/compile.md](references/compile.md) |
| 烧录 / 上传固件 | flash | [references/flash.md](references/flash.md) |
| 串口日志 / 串口监视器 | monitor | [references/monitor.md](references/monitor.md) |
| 恢复默认程序 / 重置板子 | reset | [references/reset.md](references/reset.md) |

## 环境扫描（所有子流程共用）

确定 `ARDUINO_CLI` 与 `CONFIG_FILE`，按优先级：

1. 从当前目录向上找 `tools/bin/arduino-cli` 和 `tools/arduino-cli.yaml`；版本 >= 1.5.1 直接用。
2. 系统 PATH 中的 `arduino-cli`，搭配私有配置 `~/.qoder-m5stack-dev/arduino-cli.yaml`（Windows 为 `%USERPROFILE%\.qoder-m5stack-dev\arduino-cli.yaml`；不存在则按 setup 子流程创建）。
3. 常见安装路径：macOS/Linux 查 `/usr/local/bin/`、`/opt/homebrew/bin/`、`/usr/bin/`、`~/.local/bin/`、`~/bin/`、`/Applications/Arduino IDE.app/Contents/Resources/app/bin/`（IDE 2.x 自带）；Windows 查 `%USERPROFILE%\bin\arduino-cli.exe`、`%LOCALAPPDATA%\Programs\Arduino IDE\arduino-cli.exe`。
4. 私有目录 `~/.qoder-m5stack-dev/bin/arduino-cli`（Windows 为 `arduino-cli.exe`）；不存在则先走 setup 子流程。

本机（Windows）现状：arduino-cli 1.5.1、私有配置与 M5Unified/M5GFX 已就位（`~/.qoder-m5stack-dev/`，GitHub 大文件需走代理 `127.0.0.1:7897`）；esp32 core 是否就绪以 `core list` 实测为准。目录名保留 qoder 前缀仅为历史命名，任意 agent 均可使用。

## 板子与 FQBN

| `--board` | FQBN |
| --- | --- |
| `m5sticks3`（默认） | `esp32:esp32:esp32s3:USBMode=hwcdc,CDCOnBoot=cdc,FlashSize=8M,PartitionScheme=default_8MB,PSRAM=opi` |
| `m5cores3` | `esp32:esp32:m5stack_cores3` |
| `m5core2` | `esp32:esp32:m5stack_core2` |
| `m5stickc-plus` | `esp32:esp32:m5stack_stickc_plus` |

## 下载模式与复位（仅 M5StickS3）

烧录优先靠 esptool 自动复位进 bootloader，用户通常无需按键。自动方式失败（端口消失、`Connecting...` 超时、刚刷过 UIFlow2 出厂固件）时，仅对 `m5sticks3` 用以下步骤；其他型号按各自官方文档操作，不要套用。

1. 保持 USB 数据线连接。
2. 长按屏幕左侧侧面电源键，直到内部绿色 LED 闪烁后松开。
3. 重新 `board list` 检测到端口后再上传。

侧键语义：长按 = 下载模式，双击 = 关机，单击 = 开机/复位。正面按键是普通 GPIO（G11/G12），与下载模式无关。烧录成功后 esptool 自动硬复位；仍停留在下载模式（绿灯持续闪、黑屏）时单击侧键复位。

## 通用纪律（五条子流程都适用）

1. 失败即停：任一安装、编译、上传步骤失败即停止后续流程；编译未成功严禁烧录旧产物；安装未完成不要尝试编译。
2. 写入校验通过（`Hash of data verified`、退出码 0）不等于程序已启动——需用户观察屏幕/按键，或监视器收到程序输出。
3. 端口只证明有串口设备，不能据此推断板型；板型以 `--board` 参数为准，板名 `Unknown` 属正常。
4. 库与依赖按需安装：esp32 core 直接装；M5Unified/M5GFX 初始化时询问一次，不静默补装、不默认卸载已有库。
5. 下载或安装前向用户说明来源与大小并征得同意；已满足的条件直接跳过，不重复安装。

## 板载能力速查（M5StickS3，写或改代码时用）

| 模块 | 规格 | API |
| --- | --- | --- |
| 屏幕 | 0.85" IPS，ST7789P3，135×240 | `M5.Lcd`（M5GFX） |
| 按键 | 正面 KEY1（G11）/ KEY2（G12） | `M5.BtnA` / `M5.BtnB`（循环调用 `M5.update()`） |
| IMU | BMI270 六轴加速度计+陀螺仪（I2C 0x68） | `M5.Imu.getAccelData()` / `getGyroData()` |
| 喇叭 | ES8311 编解码 + AW8737 功放 + 8Ω 1W | `M5.Speaker.tone()` / `toneW()` |
| 麦克风 | MEMS 麦克风（SNR 65dB） | `M5.Mic` |
| 红外 | 发射 G46 / 接收 G42 | `M5.Ir`；EXT_5V 默认随 `M5.begin()` 打开，向 Grove/EXT_5V 外供 5V 时用 `M5.Power.setExtOutput(false)` 切输入模式 |
| 扩展口 | Grove PORT.A：GND/5V/G9(SDA)/G10(SCL)；Hat2-Bus 16P：G1–G8、G43、G44、BAT、3V3_L2、5V_IN、Boot | 外部 I2C 用 `Wire` 指定 G9/G10 |
| 无线 | 2.4G Wi-Fi + BLE（ESP32-S3） | `WiFi.h` / `BLEDevice.h` |
| 电源 | 250mAh 电池，USB-C，M5PM1 电源管理（I2C 0x6E） | `M5.Power` |

注意：官方规格未列 RTC 芯片，勿依赖 `M5.Rtc`（M5Unified 源码挂有 RX8130 驱动实例，实际芯片待真机 I2C 探测）；初始化统一 `M5.begin()`，显示用 `M5.Display` 或 `M5.Lcd`；无震动马达，反馈走 `M5.Speaker`。

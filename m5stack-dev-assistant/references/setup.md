# setup — 环境初始化

检测并准备 M5Stack 开发工具链：arduino-cli 1.5.1、esp32:esp32 core 3.3.11、按需的 M5Unified/M5GFX。原则：先扫描后安装、先确认后下载、优先复用已有环境，不全量下载。

环境扫描逻辑见技能主文件；扫描全部落空或版本不满足时，按本文安装。

## 私有目录与配置

所有分支都创建并使用私有配置，保证 core/库缓存位置一致；`bin/` 仅在找不到系统 arduino-cli 时创建：

- 根目录：`$HOME/.qoder-m5stack-dev`（Windows `%USERPROFILE%\.qoder-m5stack-dev`）
- 二进制：`bin/arduino-cli`（Windows `arduino-cli.exe`）
- 配置：`arduino-cli.yaml`
- 缓存：`.arduino/`

配置文件内容（Windows 下 `~` 不保证展开，目录写绝对路径，如 `C:/Users/<用户名>/.qoder-m5stack-dev/.arduino/data`）：

```yaml
directories:
  data: ~/.qoder-m5stack-dev/.arduino/data
  user: ~/.qoder-m5stack-dev/.arduino/user
  downloads: ~/.qoder-m5stack-dev/.arduino/downloads
board_manager:
  additional_urls:
    - https://espressif.github.io/arduino-esp32/package_esp32_index.json
logging:
  level: info
  format: text
```

## 下载安装 arduino-cli（仅扫描全部落空时）

下载前向用户说明来源与大小并取得同意。资产为 GitHub arduino/arduino-cli 官方 release v1.5.1。

### Windows（PowerShell）

```powershell
New-Item -ItemType Directory -Force "$env:USERPROFILE\.qoder-m5stack-dev\bin" | Out-Null
Invoke-WebRequest -Uri "https://github.com/arduino/arduino-cli/releases/download/v1.5.1/arduino-cli_1.5.1_Windows_64bit.zip" -OutFile "$env:TEMP\arduino-cli.zip"
Expand-Archive -Force "$env:TEMP\arduino-cli.zip" "$env:USERPROFILE\.qoder-m5stack-dev\bin"
```

### macOS

```bash
mkdir -p "$HOME/.qoder-m5stack-dev/bin"
curl -fsSL -o /tmp/arduino-cli.tar.gz \
  "https://github.com/arduino/arduino-cli/releases/download/v1.5.1/arduino-cli_1.5.1_macOS_ARM64.tar.gz"
tar -xzf /tmp/arduino-cli.tar.gz -C "$HOME/.qoder-m5stack-dev/bin"
chmod +x "$HOME/.qoder-m5stack-dev/bin/arduino-cli"
```

Intel 芯片改 `arduino-cli_1.5.1_macOS_64bit.tar.gz`；macOS/Linux 资产是 `.tar.gz`，Windows 才是 `.zip`。

### Linux

```bash
mkdir -p "$HOME/.qoder-m5stack-dev/bin"
curl -fsSL -o /tmp/arduino-cli.tar.gz \
  "https://github.com/arduino/arduino-cli/releases/download/v1.5.1/arduino-cli_1.5.1_Linux_64bit.tar.gz"
tar -xzf /tmp/arduino-cli.tar.gz -C "$HOME/.qoder-m5stack-dev/bin"
chmod +x "$HOME/.qoder-m5stack-dev/bin/arduino-cli"
```

ARM64 改 `arduino-cli_1.5.1_Linux_ARM64.tar.gz`。

## 安装 core 与库

```bash
arduino-cli core update-index --config-file "$CONFIG_FILE"
arduino-cli core install esp32:esp32@3.3.11 --config-file "$CONFIG_FILE"
```

esp32 core 是必需项直接装；已装版本 < 3.3.11 时先询问是否升级。

M5Unified/M5GFX（可选）用 AskUserQuestion 询问一次「这次打算开发哪类 M5Stack 程序？」：

- M5Stack 套件（默认）：core + M5Unified/M5GFX，`arduino-cli lib install M5Unified --config-file "$CONFIG_FILE"`（自动带 M5GFX）
- 只写纯 Arduino：只装 core
- 还不确定：只装 core，编译缺库再补

补充规则：lib list 已有则直接复用，用户选择不装时保留已有库不卸载；sketch 已 `#include <M5Unified.h>` 或 `<M5GFX.h>` 视为已确认需要；一次初始化只问一次，汇报写明选择与实际安装项。

## 输出

汇报：arduino-cli 路径与版本、配置文件路径、已装 core 版本、库列表（按选择未装时明确说明）、缺失与补齐项、错误与下一步建议。

## 平台差异

- 端口名：macOS/Linux 为 `/dev/cu.*`、`/dev/ttyUSB*`、`/dev/ttyACM*`；Windows 为 `COMx`，以 `board list` 实测为准，不硬编码。
- Windows 看不到端口：ESP32-S3 原生 USB 一般免驱；CH340/CP210x 串口板需装对应驱动。
- shell 语法：Windows PowerShell 不支持 `FQBN='...'` 写法，用 `$FQBN = "..."` 或直接内联。

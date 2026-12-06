# flash — 烧录固件

检测端口并把编译产物上传到板子。FQBN 表、环境扫描、下载模式（StickS3 侧键步骤）见技能主文件。

## 输入

- `sketch_path`：sketch 目录路径
- 可选 `--board`：板子型号，默认 `m5sticks3`
- 可选 `--port`：显式指定端口（macOS 形如 `/dev/cu.usbmodem1101`，Windows 形如 `COM5`）
- 可选 `--output-dir`：编译产物目录，必须与编译时一致，默认 `./build/<sketch名>`

## 前置条件

core 3.3.11 已装；sketch 已编译成功——编译失败或产物缺失时禁止烧录旧产物。

## 执行

1. 检测端口：

```bash
"$ARDUINO_CLI" board list --config-file "$CONFIG_FILE"
```

- 只有一个 Espressif/ESP32 候选端口：直接使用。
- 多个候选：列出并请用户选择。
- 无候选：按主文件「下载模式与复位」让用户操作后重测。
- 端口只证明存在串口设备，不能推断具体 M5 型号；板型以 `--board` 为准，板名 `Unknown` 属正常。

2. 上传：

```bash
FQBN='<根据 --board 选择>'
OUTPUT_DIR='<与编译时一致的产物目录>'
"$ARDUINO_CLI" upload -p "$PORT" --fqbn "$FQBN" --input-dir "$OUTPUT_DIR" --config-file "$CONFIG_FILE" "$SKETCH_PATH"
```

PowerShell 用 `& "$ARDUINO_CLI" upload ...` 调用。

3. 验证（两层，不可混淆）：
- 写入校验通过：esptool 识别到 ESP32 系列芯片、各段写入出现 `Hash of data verified`、执行 `Hard resetting via RTS pin...`、退出码 0。
- 程序已启动：另需证据——用户观察屏幕/按键效果，或监视器收到程序输出。写入校验通过不能表述为「程序运行正常」。

## 故障排查

- 自动复位失败、端口消失、`Connecting...` 超时：走主文件下载模式步骤（侧键操作仅适用于 StickS3）。
- 端口被占用：关闭其他串口监视器后重试。
- 无端口：检查数据线是否支持数据传输、是否需要 USB 驱动。

## 输出

- 成功：告知板子型号、使用的端口、上传成功
- 失败：输出 esptool 关键错误与对应排查建议

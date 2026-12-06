# reset — 恢复默认程序

「恢复默认程序」= 重新烧录指定的默认 sketch，不是恢复出厂固件（不还原 UIFlow2 等出厂程序）。环境扫描、FQBN 表、下载模式见技能主文件。

## 输入

- 可选 `sketch_path`：默认 `./examples/init_demo`
- 可选 `--board`：板子型号，默认 `m5sticks3`

## 执行

1. 检查 `examples/init_demo`（或用户指定路径）是否存在。
2. 不存在且用户未指定其他 sketch 时，必须询问用户，不得猜测路径或跳过烧录。
3. 编译：

```bash
SKETCH_PATH='<sketch 目录路径>'
OUTPUT_DIR='<--output-dir 指定的目录，默认 ./build/init_demo>'
"$ARDUINO_CLI" compile --fqbn "$FQBN" --output-dir "$OUTPUT_DIR" --config-file "$CONFIG_FILE" "$SKETCH_PATH"
```

4. 编译成功后检测端口并上传同一产物目录：

```bash
"$ARDUINO_CLI" upload -p "$PORT" --fqbn "$FQBN" --input-dir "$OUTPUT_DIR" --config-file "$CONFIG_FILE" "$SKETCH_PATH"
```

路径含空格必须加引号；PowerShell 用 `& "$ARDUINO_CLI" ...` 调用。编译失败时禁止烧录旧产物。

## 输出

- 成功：告知板子型号、默认程序已恢复，可单击侧键复位观察效果
- 失败：按编译或烧录错误排查

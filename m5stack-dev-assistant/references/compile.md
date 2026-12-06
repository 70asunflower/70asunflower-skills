# compile — 编译 sketch

编译指定 Arduino sketch，默认板子 M5StickS3，可通过 `--board` 切换型号。FQBN 表与环境扫描见技能主文件。

## 输入

- `sketch_path`：sketch 目录路径（含 `.ino` 文件的目录）
- 可选 `--board`：板子型号，默认 `m5sticks3`
- 可选 `--output-dir`：输出目录，默认 `./build/<sketch名>`；该值必须原样传给后续烧录

## 前置条件

1. 已按主文件环境扫描确定 `ARDUINO_CLI` 与 `CONFIG_FILE`。
2. `esp32:esp32` core 3.3.11 已安装；缺失时引导先走 setup 子流程。
3. M5Unified/M5GFX 仅当 sketch 引用时才需要，不预装；编译报缺库时提示具体库名并按需安装。

## 执行

```bash
FQBN='<根据 --board 选择>'
OUTPUT_DIR='<--output-dir 指定的目录，默认 ./build/<sketch名>>'
SKETCH_PATH='<sketch 目录路径>'
"$ARDUINO_CLI" compile --fqbn "$FQBN" --output-dir "$OUTPUT_DIR" --config-file "$CONFIG_FILE" "$SKETCH_PATH"
```

`<sketch名>` 取 sketch 目录名；含空格的路径必须加引号。PowerShell 用 `& "$ARDUINO_CLI" compile ...`，变量赋值用 `$FQBN = "..."`。编译完成后记住实际 `OUTPUT_DIR`，烧录时传入同一目录。

## 输出

- 成功：告知板子型号、产物路径
- 失败：输出关键错误信息，停止后续流程，建议检查代码或走 setup 校验环境

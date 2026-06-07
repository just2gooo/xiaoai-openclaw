# 常见问题

## 登录

**securityStatus: 16** — 改用 [passToken](authentication.md)。

**passToken 过期** — 重新从浏览器 Cookie 获取，运行 `scripts/setup_token.py`。

## 设备

**连错音箱** — 设置正确的 `MI_DID` 和 `MI_HARDWARE`，用 `scripts/list_devices.py` 核对。

## TTS

**能识别不播报** — 检查 `MI_HARDWARE`；L05B/C 自动使用 command TTS。

**设备忙 -704220025** — 稍后重试，代码会自动 fallback。

## OpenClaw

**插件缺 zod** — 在 `extensions/xiaogpt` 安装 zod，或链接 OpenClaw 的 `node_modules/zod`。

**说了「小龙虾」无反应** — 确认 sidecar `ready`；须先喊「小爱同学」；触发词在句首。

**OpenClaw 答不了关灯** — 正常，IoT 请直接对小爱说，不要用「小龙虾」。

## 抢答

OpenClaw 指令时小爱可能先答一句，属 xiaogpt 架构限制，见 [xiaogpt FAQ](https://github.com/yihong0618/xiaogpt)。

## Python

使用 3.11 或 3.12，避免 3.14（grpcio 可能失败）。

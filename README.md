# xiaoai-openclaw

让小爱音箱接入 [OpenClaw](https://github.com/openclaw/openclaw)，用语音调用你的 AI Agent。

```text
用户说话 → xiaogpt 识别 → OpenClaw Agent → 音箱播报
```

基于 [xiaogpt](https://github.com/yihong0618/xiaogpt) 连接小米设备，本仓库提供 Python sidecar 与 OpenClaw Channel 插件。

## 语音路由

| 说法 | 行为 |
|------|------|
| `小爱同学，关灯` / `今天天气` | 小爱原生 |
| `小爱同学，小龙虾今天有什么待办` | OpenClaw Agent |

句首触发词 **「小龙虾」** 可在配置中修改（`channels.xiaogpt.keyword`）。

## 环境要求

- Python **3.11 或 3.12**
- 已安装 [OpenClaw](https://github.com/openclaw/openclaw)
- 小米账号 + 小爱音箱

## 安装

```bash
git clone https://github.com/just2gooo/xiaoai-openclaw.git
cd xiaoai-openclaw

python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# 编辑 .env，见 docs/authentication.md
```

加载环境变量：

```bash
set -a && source .env && set +a
```

### 验证连接（可选）

```bash
python scripts/list_devices.py    # 查看音箱，填写 MI_DID / MI_HARDWARE
python scripts/test_tts.py          # 测试播报
```

passToken 用户可运行 `python scripts/setup_token.py` 初始化 token。

## 接入 OpenClaw

```bash
openclaw plugins install -l /path/to/xiaoai-openclaw/extensions/xiaogpt \
  --dangerously-force-unsafe-install
openclaw plugins enable xiaogpt
```

将 [config/openclaw-xiaogpt.example.json](config/openclaw-xiaogpt.example.json) 合并进 `~/.openclaw/openclaw.json`，修改 `pythonPath`、`sidecarCwd`、`miDid`、`hardware`。

详细步骤：[docs/openclaw-setup.md](docs/openclaw-setup.md)

启动：

```bash
set -a && source .env && set +a
openclaw gateway run
```

对音箱说：**「小爱同学，小龙虾你好」**

## 文档

| 文档 | 说明 |
|------|------|
| [docs/authentication.md](docs/authentication.md) | 小米账号与 passToken |
| [docs/openclaw-setup.md](docs/openclaw-setup.md) | 插件安装与配置 |
| [docs/troubleshooting.md](docs/troubleshooting.md) | 常见问题 |

## 仓库结构

```text
lib/                          # 小米连接、TTS（基于 xiaogpt）
openclaw/channels/xiaogpt_channel/   # 监听、路由、sidecar
extensions/xiaogpt/           # OpenClaw 插件
scripts/                      # list_devices、test_tts、setup_token
config/                       # openclaw.json 示例
```

## 已知限制

- OpenClaw 回复时，小爱可能先原生答一句（云端轮询延迟，L05B/L05C 不刷机难以避免）
- 关灯、音乐等 IoT 请直接对小爱说，不要用「小龙虾」触发
- 需先喊「小爱同学」唤醒

## 致谢

- [xiaogpt](https://github.com/yihong0618/xiaogpt)（MIT）— 设备连接与 MiGPT
- [miservice_fork](https://github.com/yihong0618/miservice)（MIT）— 小米 API
- [OpenClaw](https://github.com/openclaw/openclaw) — AI Gateway

## License

[MIT](LICENSE)

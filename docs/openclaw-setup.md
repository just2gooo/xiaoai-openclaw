# OpenClaw 配置

## 安装插件

```bash
export REPO=/path/to/xiaoai-openclaw

openclaw plugins install -l "$REPO/extensions/xiaogpt" \
  --dangerously-force-unsafe-install
openclaw plugins enable xiaogpt
```

插件需 spawn Python 子进程，故需 `--dangerously-force-unsafe-install`。仅安装可信来源。

若缺少 `dist/index.js`，在 `extensions/xiaogpt` 下执行：

```bash
bun build ./index.ts --outdir=dist --target=node --format=esm \
  --external=openclaw --external='openclaw/*' --external=zod
```

## openclaw.json

参考 [config/openclaw-xiaogpt.example.json](../config/openclaw-xiaogpt.example.json)。

必填：

| 字段 | 说明 |
|------|------|
| `pythonPath` | 如 `/path/to/xiaoai-openclaw/.venv/bin/python` |
| `sidecarCwd` | 仓库根目录 |
| `hardware` | 音箱型号，如 `L05C` |
| `miDid` | 音箱 miotDID |

凭证放在 `sidecarCwd/.env` 或环境变量，见 [authentication.md](authentication.md)。

## 启动

```bash
set -a && source /path/to/xiaoai-openclaw/.env && set +a
openclaw gateway run
```

日志出现 `xiaogpt sidecar ready` 即成功。

## 远程 / NAS 部署

- 插件目录属主需与 Gateway 进程用户一致
- 仅重启 OpenClaw Gateway，勿改动同机其他应用
- 配置文件路径因安装方式而异，以 `openclaw config` 输出为准

## 版本

插件面向 OpenClaw 2026.5.x 的 plugin-sdk（`plugin-entry`、`channel-config-schema`、`account-id`）。

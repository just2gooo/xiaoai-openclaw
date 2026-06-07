# 小米账号认证

通过 [xiaogpt](https://github.com/yihong0618/xiaogpt) 连接小米云端。

## passToken（推荐）

账号密码可能触发风控时，使用此方式。

1. 浏览器登录 [account.xiaomi.com](https://account.xiaomi.com)
2. 从 Cookie 复制 `passToken`、`userId`、`deviceId`（16 位，**不是音箱 DID**）
3. 写入 `.env`：

```bash
MI_USER=你的账号ID
MI_PASS_TOKEN=V1:...
MI_USER_ID=...
MI_DEVICE_ID=          # 可留空，自动生成到 .cache/mi_device_id
```

4. 运行 `python scripts/setup_token.py` 生成 `~/.mi.token`

passToken 会过期，失效后重新获取。

## 账号密码

```bash
MI_USER=...
MI_PASS=...
```

## 音箱 DID

```bash
python scripts/list_devices.py
```

将目标音箱的 `miotDID` 写入 `MI_DID`，`hardware` 写入 `MI_HARDWARE`。

## OpenClaw 传参

凭证优先级：`openclaw.json` 字段 > 环境变量 `XIAOGPT_*` / `MI_*` > `sidecarCwd/.env`。

勿将 token 提交到 git。

## passToken 下的 TTS

micoapi（监听）与 xiaomiio（L05B/C command TTS）使用独立 token 文件，由 `lib/mi_login.py` 自动处理。

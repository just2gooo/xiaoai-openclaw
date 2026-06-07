// index.ts
import { emptyPluginConfigSchema } from "openclaw/plugin-sdk/plugin-entry";

// src/channel.ts
import { DEFAULT_ACCOUNT_ID as DEFAULT_ACCOUNT_ID2 } from "openclaw/plugin-sdk/account-id";
import { buildChannelConfigSchema } from "openclaw/plugin-sdk/channel-config-schema";
import { z } from "zod";

// src/accounts.ts
import { DEFAULT_ACCOUNT_ID } from "openclaw/plugin-sdk/account-id";
var DEFAULT_SIDECAR_MODULE = "openclaw.channels.xiaogpt_channel.sidecar";
function pickEnv(...keys) {
  for (const key of keys) {
    const val = process.env[key]?.trim();
    if (val)
      return val;
  }
  return "";
}
function buildSidecarEnv(base, acc) {
  const env = {};
  const set = (key, value) => {
    if (value)
      env[key] = value;
  };
  set("XIAOGPT_ENABLED", "true");
  set("MI_USER", acc.miUser ?? base.miUser ?? pickEnv("XIAOGPT_MI_USER", "MI_USER"));
  set("MI_PASS", acc.miPass ?? base.miPass ?? pickEnv("XIAOGPT_MI_PASS", "MI_PASS"));
  set("MI_PASS_TOKEN", acc.miPassToken ?? base.miPassToken ?? pickEnv("XIAOGPT_MI_PASS_TOKEN", "MI_PASS_TOKEN"));
  set("MI_USER_ID", acc.miUserId ?? base.miUserId ?? pickEnv("XIAOGPT_MI_USER_ID", "MI_USER_ID"));
  set("MI_DEVICE_ID", acc.miDeviceId ?? base.miDeviceId ?? pickEnv("XIAOGPT_MI_DEVICE_ID", "MI_DEVICE_ID"));
  set("MI_DID", acc.miDid ?? base.miDid ?? pickEnv("XIAOGPT_MI_DID", "MI_DID"));
  set("MI_HARDWARE", acc.hardware ?? base.hardware ?? (pickEnv("XIAOGPT_HARDWARE", "MI_HARDWARE") || "LX06"));
  set("XIAOGPT_MUTE_XIAOAI", String(acc.muteXiaoai ?? base.muteXiaoai ?? true));
  set("XIAOGPT_AGENT", acc.agent ?? base.agent ?? (pickEnv("XIAOGPT_AGENT") || "main"));
  set("XIAOGPT_SYSTEM_PROMPT", acc.systemPrompt ?? base.systemPrompt ?? (pickEnv("XIAOGPT_SYSTEM_PROMPT") || "你是运行在小爱音箱上的 OpenClaw 助手，请简洁回答。"));
  if (acc.maxTtsChars ?? base.maxTtsChars) {
    set("XIAOGPT_MAX_TTS_CHARS", String(acc.maxTtsChars ?? base.maxTtsChars));
  }
  const keywords = acc.keyword ?? base.keyword;
  if (keywords?.length) {
    set("XIAOGPT_KEYWORD", keywords.join(","));
  }
  const useCommand = acc.useCommand ?? base.useCommand;
  if (useCommand !== undefined) {
    set("MI_USE_COMMAND", useCommand ? "true" : "false");
  }
  return env;
}
function listAccountIds(cfg) {
  const ch = cfg.channels?.xiaogpt;
  if (!ch)
    return [];
  const ids = new Set(Object.keys(ch.accounts ?? {}));
  if (ch.miUser || ch.miPass || ch.miPassToken || pickEnv("XIAOGPT_MI_USER", "MI_USER") || pickEnv("XIAOGPT_MI_PASS_TOKEN", "MI_PASS_TOKEN")) {
    ids.add(DEFAULT_ACCOUNT_ID);
  }
  return [...ids];
}
function resolveAccount(cfg, accountId) {
  const base = cfg.channels?.xiaogpt ?? {};
  const id = accountId ?? DEFAULT_ACCOUNT_ID;
  const acc = base.accounts?.[id] ?? {};
  const sidecarCwd = acc.sidecarCwd ?? base.sidecarCwd ?? pickEnv("XIAOGPT_SIDECAR_CWD");
  const pythonPath = acc.pythonPath ?? base.pythonPath ?? (pickEnv("XIAOGPT_PYTHON_PATH") || "python3");
  const env = buildSidecarEnv(base, acc);
  const configured = Boolean(sidecarCwd && pythonPath && (env.MI_USER || env.MI_PASS_TOKEN) && (env.MI_PASS || env.MI_PASS_TOKEN));
  return {
    accountId: id,
    enabled: acc.enabled ?? base.enabled ?? true,
    configured,
    pythonPath,
    sidecarCwd,
    sidecarModule: acc.sidecarModule ?? base.sidecarModule ?? DEFAULT_SIDECAR_MODULE,
    agent: acc.agent ?? base.agent ?? env.XIAOGPT_AGENT ?? "main",
    env
  };
}

// src/runtime.ts
var runtime = null;
function setXiaoGPTRuntime(r) {
  runtime = r;
}
function getXiaoGPTRuntime() {
  if (!runtime) {
    throw new Error("XiaoGPT runtime not initialized - plugin not registered");
  }
  return runtime;
}

// src/sidecar.ts
import { spawn } from "node:child_process";
import readline from "node:readline";
function spawnXiaoGPTSidecar(opts) {
  const child = spawn(opts.pythonPath, ["-m", opts.module], {
    cwd: opts.cwd,
    env: { ...process.env, ...opts.env, PYTHONUNBUFFERED: "1" },
    stdio: ["pipe", "pipe", "pipe"]
  });
  const listeners = [];
  const rl = readline.createInterface({ input: child.stdout });
  rl.on("line", (line) => {
    try {
      const evt = JSON.parse(line);
      for (const cb of listeners)
        cb(evt);
    } catch {
      opts.log?.error?.(`xiaogpt-sidecar: invalid json: ${line.slice(0, 120)}`);
    }
  });
  child.stderr.on("data", (chunk) => {
    const text = String(chunk).trim();
    if (text)
      opts.log?.error?.(`xiaogpt-sidecar: ${text}`);
  });
  return {
    send: (msg) => {
      if (child.stdin.writable) {
        child.stdin.write(`${JSON.stringify(msg)}
`);
      }
    },
    onEvent: (cb) => listeners.push(cb),
    stop: () => {
      if (!child.killed)
        child.kill("SIGTERM");
    },
    exited: new Promise((resolve) => {
      child.on("close", (code) => resolve(code));
    })
  };
}

// src/channel.ts
var CHANNEL_ID = "xiaogpt";
var XiaoGPTConfigSchema = buildChannelConfigSchema(z.object({
  enabled: z.boolean().optional(),
  pythonPath: z.string().optional(),
  sidecarCwd: z.string().optional(),
  sidecarModule: z.string().optional(),
  miUser: z.string().optional(),
  miPass: z.string().optional(),
  miPassToken: z.string().optional(),
  miUserId: z.string().optional(),
  miDeviceId: z.string().optional(),
  miDid: z.string().optional(),
  hardware: z.string().optional(),
  muteXiaoai: z.boolean().optional(),
  maxTtsChars: z.number().optional(),
  agent: z.string().optional(),
  systemPrompt: z.string().optional(),
  keyword: z.array(z.string()).optional(),
  useCommand: z.boolean().optional(),
  accounts: z.record(z.string(), z.object({}).passthrough()).optional()
}).passthrough());
var activeSidecars = new Map;
function waitUntilAbort(signal, onAbort) {
  return new Promise((resolve) => {
    const done = () => {
      onAbort?.();
      resolve();
    };
    if (!signal)
      return;
    if (signal.aborted)
      return done();
    signal.addEventListener("abort", done, { once: true });
  });
}
function truncateForTts(text, maxChars = 500) {
  const trimmed = text.trim();
  if (!trimmed)
    return "";
  if (trimmed.length <= maxChars)
    return trimmed;
  return `${trimmed.slice(0, maxChars)}内容较长，后续部分已省略。`;
}
function createXiaoGPTPlugin() {
  return {
    id: CHANNEL_ID,
    meta: {
      id: CHANNEL_ID,
      label: "XiaoGPT",
      selectionLabel: "XiaoGPT (Xiaomi Speaker)",
      detailLabel: "XiaoGPT (Xiaomi Speaker)",
      docsPath: "/channels/xiaogpt",
      blurb: "OpenClaw on Xiaomi speakers via xiaogpt",
      order: 95
    },
    capabilities: {
      chatTypes: ["direct"],
      media: false,
      threads: false,
      reactions: false,
      edit: false,
      unsend: false,
      reply: false,
      effects: false,
      blockStreaming: false
    },
    reload: { configPrefixes: [`channels.${CHANNEL_ID}`] },
    configSchema: XiaoGPTConfigSchema,
    config: {
      listAccountIds: (cfg) => listAccountIds(cfg),
      resolveAccount: (cfg, accountId) => resolveAccount(cfg, accountId),
      defaultAccountId: () => DEFAULT_ACCOUNT_ID2,
      isConfigured: (account) => account.configured,
      isEnabled: (account) => account.enabled
    },
    outbound: {
      deliveryMode: "gateway",
      sendText: async ({ text, cfg, accountId }) => {
        const account = resolveAccount(cfg ?? {}, accountId);
        const handle = activeSidecars.get(account.accountId);
        if (!handle) {
          throw new Error(`xiaogpt sidecar not running for account ${account.accountId}`);
        }
        const speech = truncateForTts(text, Number(account.env.XIAOGPT_MAX_TTS_CHARS ?? 500));
        handle.send({ type: "tts", text: speech });
        return { channel: CHANNEL_ID, messageId: `xgpt-${Date.now()}` };
      }
    },
    gateway: {
      startAccount: async (ctx) => {
        const { cfg, accountId, log, abortSignal } = ctx;
        const account = resolveAccount(cfg, accountId);
        if (!account.enabled) {
          log?.info?.(`xiaogpt account ${accountId} is disabled, skipping`);
          return waitUntilAbort(abortSignal);
        }
        if (!account.configured) {
          log?.warn?.(`xiaogpt account ${accountId} not configured (need sidecarCwd + mi credentials)`);
          return waitUntilAbort(abortSignal);
        }
        const prev = activeSidecars.get(account.accountId);
        if (prev) {
          prev.stop();
          activeSidecars.delete(account.accountId);
        }
        const sidecar = spawnXiaoGPTSidecar({
          pythonPath: account.pythonPath,
          module: account.sidecarModule,
          cwd: account.sidecarCwd,
          env: account.env,
          log
        });
        activeSidecars.set(account.accountId, sidecar);
        const rt = getXiaoGPTRuntime();
        let ready = false;
        sidecar.onEvent(async (evt) => {
          if (evt.type === "ready") {
            ready = true;
            log?.info?.(`xiaogpt sidecar ready (device=${evt.device_id ?? "?"} mi_did=${evt.mi_did ?? "?"})`);
            return;
          }
          if (evt.type === "error") {
            log?.error?.(`xiaogpt sidecar error: ${evt.message ?? "unknown"}`);
            return;
          }
          if (evt.type !== "message" || !evt.text)
            return;
          if (!ready) {
            log?.warn?.("xiaogpt message before sidecar ready, ignoring");
            return;
          }
          const from = evt.from ?? `xiaogpt:${evt.metadata?.device_id ?? "speaker"}`;
          const currentCfg = await rt.config.loadConfig();
          const route = rt.channel.routing.resolveAgentRoute({
            cfg: currentCfg,
            channel: CHANNEL_ID,
            accountId: account.accountId,
            peer: { kind: "direct", id: String(evt.metadata?.device_id ?? from) },
            agentId: account.agent
          });
          const msgCtx = rt.channel.reply.finalizeInboundContext({
            Body: evt.text,
            RawBody: evt.text,
            CommandBody: evt.text,
            From: from,
            To: from,
            SessionKey: route.sessionKey,
            AccountId: account.accountId,
            OriginatingChannel: CHANNEL_ID,
            OriginatingTo: from,
            ChatType: "direct",
            Provider: CHANNEL_ID,
            Surface: CHANNEL_ID,
            Timestamp: Date.now(),
            CommandAuthorized: true
          });
          const maxChars = Number(account.env.XIAOGPT_MAX_TTS_CHARS ?? 500);
          try {
            await rt.channel.reply.dispatchReplyWithBufferedBlockDispatcher({
              ctx: msgCtx,
              cfg: currentCfg,
              dispatcherOptions: {
                deliver: async (payload) => {
                  const reply = payload?.text ?? payload?.body;
                  if (reply) {
                    sidecar.send({
                      type: "tts",
                      text: truncateForTts(reply, maxChars)
                    });
                  }
                },
                onError: (err) => {
                  log?.error?.(`xiaogpt agent error: ${String(err)}`);
                  sidecar.send({
                    type: "tts",
                    text: "OpenClaw 服务暂时不可用，请稍后再试。"
                  });
                }
              }
            });
          } catch (err) {
            log?.error?.(`xiaogpt dispatch failed: ${String(err)}`);
            sidecar.send({
              type: "tts",
              text: "OpenClaw 服务暂时不可用，请稍后再试。"
            });
          }
        });
        sidecar.exited.then((code) => {
          if (!abortSignal?.aborted) {
            log?.warn?.(`xiaogpt sidecar exited unexpectedly (code=${code ?? "?"})`);
          }
        });
        log?.info?.(`Starting xiaogpt sidecar for account ${accountId}`);
        return waitUntilAbort(abortSignal, () => {
          log?.info?.(`Stopping xiaogpt sidecar (account: ${accountId})`);
          sidecar.stop();
          activeSidecars.delete(account.accountId);
        });
      }
    }
  };
}

// index.ts
var plugin = {
  id: "xiaogpt",
  name: "XiaoGPT",
  description: "Xiaomi speaker channel via xiaogpt Python sidecar",
  configSchema: emptyPluginConfigSchema(),
  register(api) {
    setXiaoGPTRuntime(api.runtime);
    api.registerChannel({ plugin: createXiaoGPTPlugin() });
  }
};
var xiaogpt_default = plugin;
export {
  xiaogpt_default as default
};

import { DEFAULT_ACCOUNT_ID } from "openclaw/plugin-sdk/account-id";
import { buildChannelConfigSchema } from "openclaw/plugin-sdk/channel-config-schema";
import { z } from "zod";
import { listAccountIds, resolveAccount } from "./accounts.js";
import { getXiaoGPTRuntime } from "./runtime.js";
import { spawnXiaoGPTSidecar, type SidecarHandle } from "./sidecar.js";

const CHANNEL_ID = "xiaogpt";

const XiaoGPTConfigSchema = buildChannelConfigSchema(
  z
    .object({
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
      accounts: z.record(z.string(), z.object({}).passthrough()).optional(),
    })
    .passthrough(),
);

const activeSidecars = new Map<string, SidecarHandle>();

function waitUntilAbort(signal?: AbortSignal, onAbort?: () => void): Promise<void> {
  return new Promise((resolve) => {
    const done = () => {
      onAbort?.();
      resolve();
    };
    if (!signal) return;
    if (signal.aborted) return done();
    signal.addEventListener("abort", done, { once: true });
  });
}

function truncateForTts(text: string, maxChars = 500): string {
  const trimmed = text.trim();
  if (!trimmed) return "";
  if (trimmed.length <= maxChars) return trimmed;
  return `${trimmed.slice(0, maxChars)}内容较长，后续部分已省略。`;
}

export function createXiaoGPTPlugin() {
  return {
    id: CHANNEL_ID,

    meta: {
      id: CHANNEL_ID,
      label: "XiaoGPT",
      selectionLabel: "XiaoGPT (Xiaomi Speaker)",
      detailLabel: "XiaoGPT (Xiaomi Speaker)",
      docsPath: "/channels/xiaogpt",
      blurb: "OpenClaw on Xiaomi speakers via xiaogpt",
      order: 95,
    },

    capabilities: {
      chatTypes: ["direct" as const],
      media: false,
      threads: false,
      reactions: false,
      edit: false,
      unsend: false,
      reply: false,
      effects: false,
      blockStreaming: false,
    },

    reload: { configPrefixes: [`channels.${CHANNEL_ID}`] },
    configSchema: XiaoGPTConfigSchema,

    config: {
      listAccountIds: (cfg: any) => listAccountIds(cfg),
      resolveAccount: (cfg: any, accountId?: string | null) => resolveAccount(cfg, accountId),
      defaultAccountId: () => DEFAULT_ACCOUNT_ID,
      isConfigured: (account: ReturnType<typeof resolveAccount>) => account.configured,
      isEnabled: (account: ReturnType<typeof resolveAccount>) => account.enabled,
    },

    outbound: {
      deliveryMode: "gateway" as const,
      sendText: async ({ text, cfg, accountId }: any) => {
        const account = resolveAccount(cfg ?? {}, accountId);
        const handle = activeSidecars.get(account.accountId);
        if (!handle) {
          throw new Error(`xiaogpt sidecar not running for account ${account.accountId}`);
        }
        const speech = truncateForTts(
          text,
          Number(account.env.XIAOGPT_MAX_TTS_CHARS ?? 500),
        );
        handle.send({ type: "tts", text: speech });
        return { channel: CHANNEL_ID, messageId: `xgpt-${Date.now()}` };
      },
    },

    gateway: {
      startAccount: async (ctx: any) => {
        const { cfg, accountId, log, abortSignal } = ctx;
        const account = resolveAccount(cfg, accountId);

        if (!account.enabled) {
          log?.info?.(`xiaogpt account ${accountId} is disabled, skipping`);
          return waitUntilAbort(abortSignal);
        }
        if (!account.configured) {
          log?.warn?.(
            `xiaogpt account ${accountId} not configured (need sidecarCwd + mi credentials)`,
          );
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
          log,
        });
        activeSidecars.set(account.accountId, sidecar);

        const rt = getXiaoGPTRuntime();
        let ready = false;

        sidecar.onEvent(async (evt) => {
          if (evt.type === "ready") {
            ready = true;
            log?.info?.(
              `xiaogpt sidecar ready (device=${evt.device_id ?? "?"} mi_did=${evt.mi_did ?? "?"})`,
            );
            return;
          }
          if (evt.type === "error") {
            log?.error?.(`xiaogpt sidecar error: ${evt.message ?? "unknown"}`);
            return;
          }
          if (evt.type !== "message" || !evt.text) return;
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
            agentId: account.agent,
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
            CommandAuthorized: true,
          });

          const maxChars = Number(account.env.XIAOGPT_MAX_TTS_CHARS ?? 500);

          try {
            await rt.channel.reply.dispatchReplyWithBufferedBlockDispatcher({
              ctx: msgCtx,
              cfg: currentCfg,
              dispatcherOptions: {
                deliver: async (payload: { text?: string; body?: string }) => {
                  const reply = payload?.text ?? payload?.body;
                  if (reply) {
                    sidecar.send({
                      type: "tts",
                      text: truncateForTts(reply, maxChars),
                    });
                  }
                },
                onError: (err: unknown) => {
                  log?.error?.(`xiaogpt agent error: ${String(err)}`);
                  sidecar.send({
                    type: "tts",
                    text: "OpenClaw 服务暂时不可用，请稍后再试。",
                  });
                },
              },
            });
          } catch (err) {
            log?.error?.(`xiaogpt dispatch failed: ${String(err)}`);
            sidecar.send({
              type: "tts",
              text: "OpenClaw 服务暂时不可用，请稍后再试。",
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
      },
    },
  };
}

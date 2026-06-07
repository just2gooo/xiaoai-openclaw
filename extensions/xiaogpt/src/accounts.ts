import { DEFAULT_ACCOUNT_ID } from "openclaw/plugin-sdk/account-id";
import type { ResolvedXiaoGPTAccount, XiaoGPTChannelConfig } from "./types.js";

const DEFAULT_SIDECAR_MODULE = "openclaw.channels.xiaogpt_channel.sidecar";

function pickEnv(...keys: string[]): string {
  for (const key of keys) {
    const val = process.env[key]?.trim();
    if (val) return val;
  }
  return "";
}

function buildSidecarEnv(
  base: XiaoGPTChannelConfig,
  acc: Partial<XiaoGPTChannelConfig>,
): Record<string, string> {
  const env: Record<string, string> = {};
  const set = (key: string, value: string | undefined) => {
    if (value) env[key] = value;
  };

  set("XIAOGPT_ENABLED", "true");
  set("MI_USER", acc.miUser ?? base.miUser ?? pickEnv("XIAOGPT_MI_USER", "MI_USER"));
  set("MI_PASS", acc.miPass ?? base.miPass ?? pickEnv("XIAOGPT_MI_PASS", "MI_PASS"));
  set(
    "MI_PASS_TOKEN",
    acc.miPassToken ?? base.miPassToken ?? pickEnv("XIAOGPT_MI_PASS_TOKEN", "MI_PASS_TOKEN"),
  );
  set("MI_USER_ID", acc.miUserId ?? base.miUserId ?? pickEnv("XIAOGPT_MI_USER_ID", "MI_USER_ID"));
  set(
    "MI_DEVICE_ID",
    acc.miDeviceId ?? base.miDeviceId ?? pickEnv("XIAOGPT_MI_DEVICE_ID", "MI_DEVICE_ID"),
  );
  set("MI_DID", acc.miDid ?? base.miDid ?? pickEnv("XIAOGPT_MI_DID", "MI_DID"));
  set(
    "MI_HARDWARE",
    acc.hardware ?? base.hardware ?? (pickEnv("XIAOGPT_HARDWARE", "MI_HARDWARE") || "LX06"),
  );
  set(
    "XIAOGPT_MUTE_XIAOAI",
    String(acc.muteXiaoai ?? base.muteXiaoai ?? true),
  );
  set("XIAOGPT_AGENT", acc.agent ?? base.agent ?? (pickEnv("XIAOGPT_AGENT") || "main"));
  set(
    "XIAOGPT_SYSTEM_PROMPT",
    acc.systemPrompt ??
      base.systemPrompt ??
      (pickEnv("XIAOGPT_SYSTEM_PROMPT") ||
      "你是运行在小爱音箱上的 OpenClaw 助手，请简洁回答。"),
  );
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

export function listAccountIds(cfg: { channels?: { xiaogpt?: XiaoGPTChannelConfig } }): string[] {
  const ch = cfg.channels?.xiaogpt;
  if (!ch) return [];
  const ids = new Set<string>(Object.keys(ch.accounts ?? {}));
  if (
    ch.miUser ||
    ch.miPass ||
    ch.miPassToken ||
    pickEnv("XIAOGPT_MI_USER", "MI_USER") ||
    pickEnv("XIAOGPT_MI_PASS_TOKEN", "MI_PASS_TOKEN")
  ) {
    ids.add(DEFAULT_ACCOUNT_ID);
  }
  return [...ids];
}

export function resolveAccount(
  cfg: { channels?: { xiaogpt?: XiaoGPTChannelConfig } },
  accountId?: string | null,
): ResolvedXiaoGPTAccount {
  const base = cfg.channels?.xiaogpt ?? {};
  const id = accountId ?? DEFAULT_ACCOUNT_ID;
  const acc = base.accounts?.[id] ?? {};
  const sidecarCwd =
    acc.sidecarCwd ??
    base.sidecarCwd ??
    pickEnv("XIAOGPT_SIDECAR_CWD");
  const pythonPath =
    acc.pythonPath ??
    base.pythonPath ??
    (pickEnv("XIAOGPT_PYTHON_PATH") || "python3");
  const env = buildSidecarEnv(base, acc);
  const configured = Boolean(
    sidecarCwd &&
      pythonPath &&
      (env.MI_USER || env.MI_PASS_TOKEN) &&
      (env.MI_PASS || env.MI_PASS_TOKEN),
  );
  return {
    accountId: id,
    enabled: acc.enabled ?? base.enabled ?? true,
    configured,
    pythonPath,
    sidecarCwd,
    sidecarModule: acc.sidecarModule ?? base.sidecarModule ?? DEFAULT_SIDECAR_MODULE,
    agent: acc.agent ?? base.agent ?? env.XIAOGPT_AGENT ?? "main",
    env,
  };
}

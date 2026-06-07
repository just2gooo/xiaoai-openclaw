export type XiaoGPTChannelConfig = {
  enabled?: boolean;
  pythonPath?: string;
  sidecarCwd?: string;
  sidecarModule?: string;
  miUser?: string;
  miPass?: string;
  miPassToken?: string;
  miUserId?: string;
  miDeviceId?: string;
  miDid?: string;
  hardware?: string;
  muteXiaoai?: boolean;
  maxTtsChars?: number;
  agent?: string;
  systemPrompt?: string;
  keyword?: string[];
  useCommand?: boolean;
  accounts?: Record<string, Partial<XiaoGPTChannelConfig>>;
};

export type ResolvedXiaoGPTAccount = {
  accountId: string;
  enabled: boolean;
  configured: boolean;
  pythonPath: string;
  sidecarCwd: string;
  sidecarModule: string;
  agent: string;
  env: Record<string, string>;
};

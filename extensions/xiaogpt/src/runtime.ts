type XiaoGPTRuntime = {
  config: { loadConfig: () => Promise<unknown> };
  channel: {
    routing: { resolveAgentRoute: (opts: unknown) => { sessionKey: string } };
    reply: {
      finalizeInboundContext: (ctx: unknown) => unknown;
      dispatchReplyWithBufferedBlockDispatcher: (opts: unknown) => Promise<void>;
    };
  };
};

let runtime: XiaoGPTRuntime | null = null;

export function setXiaoGPTRuntime(r: XiaoGPTRuntime): void {
  runtime = r;
}

export function getXiaoGPTRuntime(): XiaoGPTRuntime {
  if (!runtime) {
    throw new Error("XiaoGPT runtime not initialized - plugin not registered");
  }
  return runtime;
}

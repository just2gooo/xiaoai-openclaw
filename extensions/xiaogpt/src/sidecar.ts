import { spawn, type ChildProcessWithoutNullStreams } from "node:child_process";
import readline from "node:readline";

export type SidecarEvent = {
  type: string;
  text?: string;
  from?: string;
  metadata?: Record<string, unknown>;
  device_id?: string;
  mi_did?: string;
  message?: string;
};

export type SidecarHandle = {
  send: (msg: object) => void;
  onEvent: (cb: (evt: SidecarEvent) => void) => void;
  stop: () => void;
  exited: Promise<number | null>;
};

export function spawnXiaoGPTSidecar(opts: {
  pythonPath: string;
  module: string;
  cwd: string;
  env?: NodeJS.ProcessEnv;
  log?: { info?: (m: string) => void; error?: (m: string) => void };
}): SidecarHandle {
  const child: ChildProcessWithoutNullStreams = spawn(
    opts.pythonPath,
    ["-m", opts.module],
    {
      cwd: opts.cwd,
      env: { ...process.env, ...opts.env, PYTHONUNBUFFERED: "1" },
      stdio: ["pipe", "pipe", "pipe"],
    },
  );

  const listeners: Array<(evt: SidecarEvent) => void> = [];
  const rl = readline.createInterface({ input: child.stdout });
  rl.on("line", (line) => {
    try {
      const evt = JSON.parse(line) as SidecarEvent;
      for (const cb of listeners) cb(evt);
    } catch {
      opts.log?.error?.(`xiaogpt-sidecar: invalid json: ${line.slice(0, 120)}`);
    }
  });

  child.stderr.on("data", (chunk) => {
    const text = String(chunk).trim();
    if (text) opts.log?.error?.(`xiaogpt-sidecar: ${text}`);
  });

  return {
    send: (msg) => {
      if (child.stdin.writable) {
        child.stdin.write(`${JSON.stringify(msg)}\n`);
      }
    },
    onEvent: (cb) => listeners.push(cb),
    stop: () => {
      if (!child.killed) child.kill("SIGTERM");
    },
    exited: new Promise((resolve) => {
      child.on("close", (code) => resolve(code));
    }),
  };
}

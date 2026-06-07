import { emptyPluginConfigSchema } from "openclaw/plugin-sdk/plugin-entry";
import { createXiaoGPTPlugin } from "./src/channel.js";
import { setXiaoGPTRuntime } from "./src/runtime.js";

const plugin = {
  id: "xiaogpt",
  name: "XiaoGPT",
  description: "Xiaomi speaker channel via xiaogpt Python sidecar",
  configSchema: emptyPluginConfigSchema(),
  register(api: { runtime: unknown; registerChannel: (opts: { plugin: unknown }) => void }) {
    setXiaoGPTRuntime(api.runtime);
    api.registerChannel({ plugin: createXiaoGPTPlugin() });
  },
};

export default plugin;

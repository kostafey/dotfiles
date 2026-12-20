/**
 * Adds /exit, the command Claude Code and the shells quit with, as an
 * alias of Pi's /quit.
 *
 * ctx.shutdown() does what /quit does while Pi is idle. While the agent
 * is working it waits for the run to end, where /quit quits at once.
 */
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

export default function (pi: ExtensionAPI) {
  pi.registerCommand("exit", {
    description: "Quit pi",
    handler: async (_args, ctx) => {
      ctx.shutdown();
    },
  });
}

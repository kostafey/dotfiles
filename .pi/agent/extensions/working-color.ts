/**
 * Draws the working indicator, its spinner and the "Working" text, in the
 * theme's accent color: green in organic-green, the color of Claude Code's
 * spinner. Pi draws both in the editor border color by default, which
 * follows the thinking level: light gray with thinking off.
 */
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

// The frames and interval of pi-tui's default spinner.
const FRAMES = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"];
const INTERVAL_MS = 80;

export default function (pi: ExtensionAPI) {
  pi.on("session_start", async (_event, ctx) => {
    if (!ctx.hasUI) return;
    const accent = (text: string) => ctx.ui.theme.fg("accent", text);
    // Pi draws custom frames as they are, without the border color.
    ctx.ui.setWorkingIndicator({ frames: FRAMES.map(accent), intervalMs: INTERVAL_MS });
    // The border color wraps the message; the inner color wins.
    ctx.ui.setWorkingMessage(accent("Working"));
  });
}

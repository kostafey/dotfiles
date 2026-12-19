/**
 * Compact transcript: removes the blank rows Pi draws inside user prompt,
 * tool, skill and summary blocks.
 *
 * Pi 1.10 hard-codes a vertical padding of one row in these boxes; the
 * outputPad setting changes only the horizontal one. The tool renderers add
 * more blank rows: between a command and its output, and before "Took 1.2s"
 * and truncation warnings. This extension patches the shared component
 * classes in place and wraps every tool renderer. One blank row still
 * separates consecutive blocks.
 */
import {
  BranchSummaryMessageComponent,
  CompactionSummaryMessageComponent,
  type ExtensionAPI,
  SkillInvocationMessageComponent,
  ToolExecutionComponent,
  UserMessageComponent,
} from "@earendil-works/pi-coding-agent";
import { Box, Markdown, Spacer, Text } from "@earendil-works/pi-tui";

// /reload loads this file again, but the classes stay the same: patch once.
const PATCHED = Symbol.for("dotfiles.compact-output");

function patchUpdateDisplay(cls: any, flatten: (self: any) => void) {
  const proto = cls?.prototype;
  if (!proto || proto[PATCHED] || typeof proto.updateDisplay !== "function") return;
  const original = proto.updateDisplay;
  proto.updateDisplay = function (this: any, ...args: unknown[]) {
    flatten(this);
    return original.apply(this, args);
  };
  proto[PATCHED] = true;
}

/**
 * The user prompt is a Markdown that pads and colors its own background, and
 * rebuild() creates it anew: flatten it after every rebuild.
 */
function patchUserMessage(cls: any) {
  const proto = cls?.prototype;
  if (!proto || proto[PATCHED] || typeof proto.rebuild !== "function") return;
  const original = proto.rebuild;
  proto.rebuild = function (this: any, ...args: unknown[]) {
    const result = original.apply(this, args);
    for (const child of this.children ?? []) {
      if (child instanceof Markdown) child.paddingY = 0;
    }
    return result;
  };
  proto[PATCHED] = true;
}

/** Drops the blank rows a tool renderer put into its own component. */
function squeeze(component: any) {
  if (component instanceof Box) component.paddingY = 0;
  if (component instanceof Text && component.text.startsWith("\n")) {
    component.setText(component.text.slice(1));
  }
  if (!(component instanceof Text) && Array.isArray(component?.children)) {
    const kept = component.children.filter((child: unknown) => !(child instanceof Spacer));
    if (kept.length !== component.children.length) component.children = kept;
    for (const child of kept) {
      if (child instanceof Text && child.text.startsWith("\n")) child.setText(child.text.slice(1));
    }
    component.invalidate?.();
  }
  return component;
}

function wrap(render: any) {
  if (typeof render !== "function") return render;
  return (...args: unknown[]) => squeeze(render(...args));
}

export default function (pi: ExtensionAPI) {
  patchUserMessage(UserMessageComponent);
  patchUpdateDisplay(ToolExecutionComponent, (self) => {
    if (self.contentBox) self.contentBox.paddingY = 0;
    if (self.contentText) self.contentText.paddingY = 0;
  });
  for (const cls of [
    SkillInvocationMessageComponent,
    BranchSummaryMessageComponent,
    CompactionSummaryMessageComponent,
  ]) {
    patchUpdateDisplay(cls, (self) => {
      self.paddingY = 0;
    });
  }

  pi.registerToolRenderer((_toolName, next) => {
    const renderers = next();
    if (!renderers) return renderers;
    return {
      ...renderers,
      renderCall: wrap(renderers.renderCall),
      renderResult: wrap(renderers.renderResult),
    };
  });
}

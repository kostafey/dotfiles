/**
 * Footer without the token counters: hides ↑input, ↓output, R (cache
 * read), W (cache write), CH (cache hit rate) and $cost; keeps the context
 * usage, (auto) and the model.
 *
 * Pi 1.10's footer prints each counter only when its total is non-zero, so
 * this extension gives render() the session stats with zero usage totals.
 * The context usage is computed apart from them and stays as it is.
 * With a subscription provider Pi would still print "$0.000 (sub)".
 */
import { FooterComponent } from "@earendil-works/pi-coding-agent";

// /reload loads this file again, but the class stays the same: patch once.
const PATCHED = Symbol.for("dotfiles.footer-context-only");

const NO_USAGE = Object.freeze({
  input: 0,
  output: 0,
  cacheRead: 0,
  cacheWrite: 0,
  cost: 0,
});

function patchFooter(cls: any) {
  const proto = cls?.prototype;
  if (!proto || proto[PATCHED] || typeof proto.getSessionStats !== "function") return;
  const original = proto.getSessionStats;
  // The original caches its result on the instance: return a copy, leave the cache alone.
  proto.getSessionStats = function (this: any, ...args: unknown[]) {
    return { ...original.apply(this, args), usageTotals: NO_USAGE };
  };
  proto[PATCHED] = true;
}

export default function () {
  patchFooter(FooterComponent);
}

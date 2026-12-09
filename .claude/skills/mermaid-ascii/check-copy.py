#!/usr/bin/env python3
"""Claude Code Stop hook: check that every diagram in the reply is an
exact copy of a drawing render.py saved in this session.

render.py saves each checked drawing to
${XDG_CACHE_HOME:-~/.cache}/mermaid-ascii/<session>/*.txt. The hook takes
the text Claude wrote since the last prompt from the transcript, adds the
last message from last_assistant_message of the hook input when the
transcript does not hold it yet, and compares each ```text block with
those drawings, ignoring trailing spaces and taking U+2003 EM SPACE for a
space. A block equal to a drawing passes. A block that shares at least
half its lines with a drawing but is not equal to it is a distorted copy:
the hook names the first differing line on stderr and exits 2, which
makes Claude send the diagram again. Other blocks are none of its
business, nor is a block equal to a drawing of a sibling skill
(graph-easy, hand-drawn), each of which has a copy of this hook of
its own: a reply may show the same graph drawn twice.

It exits 0 on anything unexpected, and when stop_hook_active is set, so
that its own failure never blocks Claude or loops.
"""

import json
import os
import re
import sys
from pathlib import Path

SKILL = "mermaid-ascii"
SIBLINGS = ("graph-easy", "hand-drawn")    # their drawings are checked by their own hook
FENCE = re.compile(r"^([ \t]*)```text[ \t]*\n(.*?)\n[ \t]*```", re.S | re.M)
SIMILAR = 0.5


def normalize(text, indent=""):
    lines = []
    for line in text.split("\n"):
        if indent and line.startswith(indent):
            line = line[len(indent):]
        lines.append(line.replace(" ", " ").rstrip())
    while lines and not lines[0]:
        lines.pop(0)
    while lines and not lines[-1]:
        lines.pop()
    return lines


def reply_text(transcript):
    """The text blocks Claude wrote after the last prompt of the user."""
    entries = []
    with open(transcript, encoding="utf-8") as f:
        for line in f:
            try:
                entries.append(json.loads(line))
            except ValueError:
                pass
    texts = []
    for entry in reversed(entries):
        message = entry.get("message") or {}
        content = message.get("content")
        if entry.get("type") == "assistant" and isinstance(content, list):
            texts += [c.get("text", "") for c in reversed(content)
                      if c.get("type") == "text"]
        elif entry.get("type") == "user":
            if isinstance(content, str):
                break
            if isinstance(content, list) and not any(
                    c.get("type") == "tool_result" for c in content):
                break
    return "\n".join(reversed(texts))


def first_difference(block, drawing):
    for n, (got, want) in enumerate(zip(block, drawing), 1):
        if got != want:
            return f"line {n}: expected {want!r}, got {got!r}"
    return (f"the copy has {len(block)} lines, the drawing {len(drawing)}")


def checked_text(hook):
    """The reply text to check: the transcript since the last prompt, and
    the last message from the hook input. The transcript can lag behind
    the hook and miss that message."""
    try:
        text = reply_text(hook["transcript_path"])
    except (KeyError, OSError):
        text = ""
    last = hook.get("last_assistant_message") or ""
    if last and last not in text:
        text += "\n" + last
    return text


def main():
    # Python on Windows defaults to the ANSI code page (cp1252): the hook
    # input would come in garbled and the box drawing in the message out
    # as \u escapes.
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    hook = json.load(sys.stdin)
    if hook.get("stop_hook_active"):
        return 0
    base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    session = str(hook.get("session_id"))
    folder = base / SKILL / session
    if not folder.is_dir():
        return 0
    drawings = {p: normalize(p.read_text(encoding="utf-8"))
                for p in folder.glob("*.txt")}
    if not drawings:
        return 0
    others = [normalize(p.read_text(encoding="utf-8"))
              for s in SIBLINGS for p in (base / s / session).glob("*.txt")]
    problems = []
    for m in FENCE.finditer(checked_text(hook)):
        block = normalize(m.group(2), m.group(1))
        if not block or block in drawings.values() or block in others:
            continue
        lines = [l for l in block if l]
        def share(d):
            have = set(d)
            return sum(l in have for l in lines) / len(lines)
        path, best = max(drawings.items(), key=lambda kv: share(kv[1]))
        if share(best) >= SIMILAR:
            problems.append(f"{path}: {first_difference(block, best)}")
    if not problems:
        return 0
    problems = list(dict.fromkeys(problems))   # a message seen twice
    print("A diagram in the reply differs from the drawing render.py made. "
          "Send the diagram again, copied character for character from the "
          "file:\n" + "\n".join(problems), file=sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)

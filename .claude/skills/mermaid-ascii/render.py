#!/usr/bin/env python3
"""Render the Mermaid sequenceDiagram or erDiagram on stdin with
mermaid-ascii, checking it before and after.

    render.py [MERMAID-ASCII-ARGS...] < diagram.mmd

Flowcharts, state machines and dependencies are drawn by the graph-easy
skill: exit 3 for a `graph`, a `flowchart` or any other type. In an
`erDiagram`, exit 3 also for an alias inside a relationship
(`p["Name"] ||--o{ ...`), which is drawn with its brackets.

mermaid-ascii runs with `-f - -p 0 -x 4 -y 2`. Extra arguments go after
these and override them, e.g. --ascii. Its own exit code (1 for an
invalid line, 2 for a panic) is passed on.

After rendering, exit 4 when a text of the source is in the drawing
fewer times than the source has it (a line ran through it, or it was
lost): a participant, a message, a note or a block label; an entity, a
relationship label or an attribute name. Counting, not a mere search,
finds `id` lost next to `user_id`. The drawing is still printed, for
diagnosis.

mermaid-ascii's --max-width shapes a graph only: neither type here
shrinks, nor says that it did not fit. So render.py warns when the
drawing is wider than W, the width of the terminal Claude Code runs in
less 4 for the indent of the response, or 100 when there is none: the
Bash tool gives its commands no terminal, and the width is read from the
terminal of the Claude Code process. `--max-width N` sets W, and is not
passed on.

The source and the drawing of each checked diagram are saved to
${XDG_CACHE_HOME:-~/.cache}/mermaid-ascii/<session>/<time>.{mmd,txt}, the
last 50 per Claude Code session: the source to edit and pass back, the
drawing for the Stop hook check-copy.py, which compares it with the copy
in the reply.

Diagnostics go to stderr before the drawing, the drawing to stdout.
"""

import os
import re
import subprocess
import sys
import time
from pathlib import Path

KEEP_PER_SESSION = 50
SESSION_MAX_AGE_DAYS = 30
RENDER_TIMEOUT = 30


class Rejected(Exception):
    pass


def warn(msg):
    print(msg, file=sys.stderr)


# ---------------------------------------------------------------- checks

SEQ_PARTICIPANT = re.compile(r"^(?:participant|actor)\s+(\S+)(?:\s+as\s+(.+))?$")
SEQ_MESSAGE = re.compile(r"^([^:]+?)\s*(?:-->>|->>|-->|->|--x|-x|--\)|-\))"
                         r"\s*([^:]+?)\s*:\s*(.+)$")
SEQ_TEXT = re.compile(r"^(?:Note\s+(?:over|left of|right of)\s+[^:]+:\s*|"
                      r"(?:loop|alt|else|opt|par|and|critical|break)\s+)(.+)$")


ER_REL_OP = re.compile(r"[-.]{2}")
ER_SKIP = re.compile(r"^(direction|style|classDef|class|accTitle|accDescr|title)\b")
ER_NAME = r'(?:"([^"]+)"|([^\s{}\[\]":|]+))'
ER_ALIAS = re.compile(r'^' + ER_NAME + r'\s*\[\s*"?([^"\]]+?)"?\s*\]\s*(\{.*)?$')
ER_ENTITY = re.compile(r'^' + ER_NAME + r'\s*(\{.*)?$')


def parse_er(lines):
    """-> texts the drawing must hold, each as often as it is drawn: every
    entity name once (aliases resolved), relationship labels and attribute
    names."""
    alias, entities, texts, in_block = {}, [], [], False
    for lineno, raw in lines:
        line = raw.strip()
        if in_block:
            if line.startswith("}"):
                in_block = False
            else:
                words = line.split()
                if len(words) >= 2:
                    texts.append(words[1].strip("*`"))
            continue
        if ER_SKIP.match(line):
            continue
        head, colon, label = line.partition(":")
        if colon and ER_REL_OP.search(head):
            if "[" in head:
                raise Rejected(
                    f"line {lineno}: an alias inside a relationship is drawn "
                    f"as written, brackets and all; declare it on a line of "
                    f"its own (p[\"Покупатель\"]) and use the id here")
            names = re.findall(ER_NAME, head)
            entities += [q or b for q, b in (names[0], names[-1])]
            label = label.strip()
            if len(label) >= 2 and label[0] == label[-1] == '"':
                label = label[1:-1]
            if label:
                texts.append(label)
            continue
        m = ER_ALIAS.match(line)
        if m:
            alias[m.group(1) or m.group(2)] = m.group(3).strip()
            entities.append(m.group(1) or m.group(2))
            in_block = bool(m.group(4)) and "}" not in m.group(4)
            continue
        m = ER_ENTITY.match(line)
        if m:
            entities.append(m.group(1) or m.group(2))
            in_block = bool(m.group(3)) and "}" not in m.group(3)
    return list(dict.fromkeys(alias.get(e, e) for e in entities)) + texts


def check_texts(drawing, texts):
    """-> each text the drawing holds fewer times than the texts do: one
    that is part of another (`id` of `user_id`, `ORDER` of `ORDER_ITEM`)
    must still be there on its own."""
    missing = []
    for t in dict.fromkeys(texts):
        if not t:
            continue
        need = sum(s.count(t) for s in texts)
        have = drawing.count(t)
        if have < need:
            missing.append(repr(t) if need == 1
                           else f"{t!r}, drawn {have} of {need} times")
    return missing


def sequence_texts(lines):
    """-> texts the drawing must hold: participants, messages, notes and
    block labels."""
    out = []
    for _, raw in lines:
        line = raw.strip()
        m = SEQ_PARTICIPANT.match(line)
        texts = [m.group(2) or m.group(1)] if m else []
        m = SEQ_MESSAGE.match(line)
        if m:
            texts = [m.group(3)]
        m = SEQ_TEXT.match(line)
        if m:
            texts = [m.group(1)]
        out += [t.strip() for t in texts if t.strip()]
    return out


# ---------------------------------------------------------------- helpers

def term_width():
    """Columns of the terminal of the Claude Code process, else of the
    nearest ancestor that has one."""
    pid = os.environ.get("CLAUDE_PID") or str(os.getpid())
    while pid and pid not in ("0", "1"):
        try:
            out = subprocess.run(["ps", "-o", "tty=,ppid=", "-p", pid],
                                 capture_output=True, text=True).stdout.split()
        except OSError:
            return None
        if len(out) != 2:
            return None
        tty, pid = out
        if tty != "?":
            size = subprocess.run(["stty", "-F", f"/dev/{tty}", "size"],
                                  capture_output=True, text=True).stdout.split()
            return int(size[1]) if len(size) == 2 and size[1].isdigit() else None
    return None


def save(source, drawing):
    base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    root = base / "mermaid-ascii"
    session = os.environ.get("CLAUDE_CODE_SESSION_ID") or "no-session"
    folder = root / session
    folder.mkdir(parents=True, exist_ok=True)
    stem = folder / (time.strftime("%Y%m%dT%H%M%S") + f"-{os.getpid()}")
    stem.with_suffix(".mmd").write_text(source, encoding="utf-8")
    stem.with_suffix(".txt").write_text(drawing + "\n", encoding="utf-8")
    drawings = sorted(folder.glob("*.txt"))
    for old in drawings[:-KEEP_PER_SESSION]:
        old.unlink(missing_ok=True)
        old.with_suffix(".mmd").unlink(missing_ok=True)
    cutoff = time.time() - SESSION_MAX_AGE_DAYS * 86400
    for other in root.iterdir():
        if other != folder and other.is_dir() and other.stat().st_mtime < cutoff:
            for f in other.iterdir():
                f.unlink(missing_ok=True)
            other.rmdir()
    return stem.with_suffix(".mmd")


def main(args):
    # Without UTF-8 mode, Python on Windows reads and writes the streams in
    # the ANSI code page (cp1252), which holds neither Cyrillic nor box
    # drawing.
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    source = sys.stdin.read()
    lines = [(n, l) for n, l in enumerate(source.splitlines(), 1)
             if l.strip() and not l.strip().startswith("%%")]
    if not lines:
        warn("render: the source is empty")
        return 3

    width = term_width()
    width = width - 4 if width and width >= 20 else 100
    passed, i = [], 0
    while i < len(args):
        arg = args[i]
        if arg == "--max-width" or arg.startswith("--max-width="):
            value = (arg.partition("=")[2] if "=" in arg
                     else args[i + 1] if i + 1 < len(args) else "")
            i += 1 if "=" in arg else 2
            if not value.isdigit():
                warn("render: --max-width takes a number of columns")
                return 3
            width = int(value)
            continue
        passed.append(arg)
        i += 1

    header = lines[0][1].strip()
    kind = ("sequence" if header.startswith("sequenceDiagram")
            else "er" if header.startswith("erDiagram")
            else None)
    try:
        if kind is None:
            raise Rejected(
                f"render.py draws a sequenceDiagram or an erDiagram, not "
                f"{header.split()[0]!r}; draw a flowchart, a state machine "
                f"or dependencies with the graph-easy skill")
        if kind == "er":
            er_texts = parse_er(lines[1:])
    except Rejected as e:
        warn(f"rejected, not rendered: {e}")
        return 3

    cmd = ["mermaid-ascii", "-f", "-", "-p", "0", "-x", "4", "-y", "2"] + passed
    try:
        # A failed write to its stdin leaves mermaid-ascii waiting for the
        # end of input, so it must not wait forever.
        run = subprocess.run(cmd, input=source, capture_output=True,
                             encoding="utf-8", timeout=RENDER_TIMEOUT)
    except FileNotFoundError:
        warn("mermaid-ascii: command not found")
        return 127
    except subprocess.TimeoutExpired:
        warn(f"mermaid-ascii did not finish in {RENDER_TIMEOUT} s")
        return 2
    if run.stderr:
        sys.stderr.write(run.stderr if run.stderr.endswith("\n")
                         else run.stderr + "\n")
    drawing = run.stdout.rstrip("\n")
    if run.returncode != 0:
        if drawing:
            print(drawing)
        return run.returncode

    missing = check_texts(drawing, sequence_texts(lines[1:])
                          if kind == "sequence" else er_texts)
    if missing:
        warn("check failed, the drawing is wrong; do not use it. Missing "
             "or cut by a line: " + "; ".join(missing) + ". Simplify the "
             "layout: shorter labels, fewer participants or entities, or "
             "two diagrams")
        print(drawing)
        return 4
    cols = max(len(line) for line in drawing.split("\n"))
    if cols > width:
        warn(f"warning: the drawing is {cols} columns wide, the terminal "
             f"{width}")
    warn(f"source: {save(source, drawing)}")
    print(drawing)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

#!/usr/bin/env python3
"""Render the diagram on stdin with mermaid-ascii, the fork with Graph::Easy's
layout, and report what it found.

    render.py [MERMAID-ASCII-ARGS...] < diagram

The source is a graph, in Graphviz DOT or in Graph::Easy's notation (also a
Mermaid flowchart), or a Mermaid erDiagram or sequenceDiagram. Any other
type, such as stateDiagram-v2 or classDiagram, is exit 3: write it as a
graph. The syntax of a graph is told by its first line, as mermaid-ascii
tells it, and passed to it as --from.

A graph is laid out by the easy layout, which checks itself: it reports an
edge or a label it could not draw (exit 4), a source it cannot read with
the line and what to write instead (exit 1), and with --verify, which
render.py passes, a drawing its checker finds wrong (exit 2). It fits the
width W itself, as far as it can, and warns when it cannot. render.py
passes on its exit code and prints its diagnostics on stderr, one line
each.

An erDiagram or a sequenceDiagram is drawn as upstream mermaid-ascii draws
it, which checks nothing; so render.py exits 4 when a text of the source
is in the drawing fewer times than the source has it (a line ran through
it, or it was lost): a participant, a message, a note or a block label; an
entity, a relationship label or an attribute name. In an erDiagram, an
alias inside a relationship (`p["Name"] ||--o{ ...`), which is drawn with
its brackets, is exit 3. These run with `-p 0 -x 4 -y 2`.

Extra arguments go after render.py's own and override them, e.g. --ascii.
W is the width of the terminal Claude Code runs in less 4 for the indent
of the response, or 100 when there is none: the Bash tool gives its
commands no terminal, and the width is read from the terminal of the
Claude Code process. `--max-width N` sets W. A drawing of exit 4 is
printed too, for diagnosis.

The source and the drawing of each diagram drawn are saved to
${XDG_CACHE_HOME:-~/.cache}/mermaid-ascii/<session>/<time>.{dot,ge,mmd,txt},
the last 50 per Claude Code session: the source to edit and pass back, the
drawing for the Stop hook check-copy.py, which compares it with the copy
in the reply.

Diagnostics go to stderr before the drawing, the drawing to stdout.
"""

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

KEEP_PER_SESSION = 50
SESSION_MAX_AGE_DAYS = 30
RENDER_TIMEOUT = 60          # for the whole mermaid-ascii process


class Rejected(Exception):
    pass


def warn(msg):
    print(msg, file=sys.stderr)


# ---------------------------------------------------------------- kind

MERMAID_DIRECTION = re.compile(r"^(?:TD|TB|BT|LR|RL)$", re.I)


def first_line_at(source):
    """The first line that is not blank, a comment or frontmatter, and the
    lines from it on."""
    lines = source.splitlines()
    i = 0
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i < len(lines) and lines[i].strip() == "---":          # frontmatter
        i += 1
        while i < len(lines) and lines[i].strip() != "---":
            i += 1
        i += 1
    in_comment = False
    for k, raw in enumerate(lines[i:], i):
        line = raw.strip()
        if in_comment:
            if "*/" not in line:
                continue
            in_comment, line = False, line.split("*/", 1)[1].strip()
        line = re.sub(r"/\*.*?\*/", " ", line).strip()
        if line.startswith("/*"):
            in_comment = True
            continue
        if not line or line.startswith(("%%", "//", "#")):
            continue
        return line, lines[k:]
    return "", []


# A Graph::Easy class selector: "node {", "edge.red, .big {", "graph {".
GE_SELECTOR = re.compile(
    r"^(\.\w+|graph|(?:edge|group|node)(?:\.\w+)?)"
    r"(?:\s*,\s*(?:\.\w+|graph|(?:edge|group|node)(?:\.\w+)?))*\s*\{")


def kind_of(source):
    """'dot', 'graph-easy', 'flowchart', 'er', 'sequence', or the first word
    of another type. As mermaid-ascii's DetectSyntax: Graph::Easy's
    notation starts with [ or ( or a class selector; "graph {" is
    Graph::Easy's graph attributes when its block holds "name: value"
    with no = and no edge, else DOT."""
    line, rest = first_line_at(source)
    if line.startswith(("[", "(")):
        return "graph-easy"
    text = "\n".join([line] + rest[1:])
    m = GE_SELECTOR.match(text)
    if m:
        if m.group(1) != "graph":
            return "graph-easy"
        block = text.partition("{")[2].partition("}")[0]
        if (":" in block and "=" not in block and "->" not in block
                and "--" not in block):
            return "graph-easy"
        return "dot"
    words = line.replace("{", " { ").split()
    if not words:
        return ""
    first = words[0].lower()
    if first in ("strict", "digraph"):
        return "dot"
    if first == "graph":
        if len(words) > 1 and not MERMAID_DIRECTION.match(words[1].rstrip(";")):
            return "dot"
        return "flowchart"
    if words[0] == "flowchart":
        return "flowchart"
    if words[0].startswith("erDiagram"):
        return "er"
    if words[0].startswith("sequenceDiagram"):
        return "sequence"
    return words[0]


# ---------------------------------------------------------------- texts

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


def body_lines(source):
    """(line number, line) of the lines after the header, without blank
    lines and comments."""
    lines = [(n, l) for n, l in enumerate(source.splitlines(), 1)
             if l.strip() and not l.strip().startswith("%%")]
    return lines[1:]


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


def save(source, drawing, suffix):
    base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    root = base / "mermaid-ascii"
    session = os.environ.get("CLAUDE_CODE_SESSION_ID") or "no-session"
    folder = root / session
    folder.mkdir(parents=True, exist_ok=True)
    stem = folder / (time.strftime("%Y%m%dT%H%M%S") + f"-{os.getpid()}")
    stem.with_suffix(suffix).write_text(source, encoding="utf-8")
    stem.with_suffix(".txt").write_text(drawing + "\n", encoding="utf-8")
    drawings = sorted(folder.glob("*.txt"))
    for old in drawings[:-KEEP_PER_SESSION]:
        old.unlink(missing_ok=True)
        for src in (".dot", ".ge", ".mmd"):
            old.with_suffix(src).unlink(missing_ok=True)
    cutoff = time.time() - SESSION_MAX_AGE_DAYS * 86400
    for other in root.iterdir():
        if other != folder and other.is_dir() and other.stat().st_mtime < cutoff:
            for f in other.iterdir():
                f.unlink(missing_ok=True)
            other.rmdir()
    return stem.with_suffix(suffix)


def report(stderr):
    """Print mermaid-ascii's diagnostics, one line each; -> them, and the
    binary's version line ("" from a build before --version)."""
    text = stderr.strip()
    try:
        data = json.loads(text.splitlines()[-1]) if text else {}
        diags = data.get("diagnostics", [])
        version = data.get("version", "")
    except (ValueError, AttributeError, TypeError):
        warn(text)        # not --diagnostics json: a flag or config error
        return [], ""
    for d in diags:
        line = d.get("subject", {}).get("line")
        msg = f"{d['severity']}: {d['code']}: "
        msg += f"line {line}: " if line else ""
        msg += d["message"]
        if d.get("fixes"):
            msg += f" (fixes: {', '.join(d['fixes'])})"
        warn(msg)
    return diags, version


def main(args):
    # Without UTF-8 mode, Python on Windows reads and writes the streams in
    # the ANSI code page (cp1252), which holds neither Cyrillic nor box
    # drawing.
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    source = sys.stdin.read()
    if not source.strip():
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

    kind = kind_of(source)
    texts = None
    try:
        if kind in ("dot", "graph-easy", "flowchart"):
            syntax = "mermaid" if kind == "flowchart" else kind
            own = ["--layout", "easy", "--verify", "--partial",
                   "--from", syntax]
        elif kind in ("er", "sequence"):
            own = ["-p", "0", "-x", "4", "-y", "2"]
            texts = (parse_er(body_lines(source)) if kind == "er"
                     else sequence_texts(body_lines(source)))
        else:
            raise Rejected(
                f"render.py draws a graph in DOT or Graph::Easy's notation, "
                f"an erDiagram or a sequenceDiagram, not {kind!r}; write a "
                f"state machine, dependencies or a flow as a graph")
    except Rejected as e:
        warn(f"rejected, not rendered: {e}")
        return 3

    cmd = (["mermaid-ascii", "-f", "-", "--diagnostics", "json",
            "--max-width", str(width)] + own + passed)
    try:
        run = subprocess.run(cmd, input=source, capture_output=True,
                             encoding="utf-8", timeout=RENDER_TIMEOUT)
    except FileNotFoundError:
        warn("mermaid-ascii: command not found")
        return 127
    except subprocess.TimeoutExpired:
        warn(f"mermaid-ascii did not finish in {RENDER_TIMEOUT} s")
        return 2
    if "unknown flag: --diagnostics" in run.stderr:
        warn("render: the mermaid-ascii installed is upstream's, without the "
             "easy layout (unknown flag: --diagnostics); install the fork, "
             "see the skill")
        return 127
    if kind == "graph-easy" and "graph-easy" in run.stderr and "must be" in run.stderr:
        warn("render: the mermaid-ascii installed is older than Graph::Easy's "
             "notation (--from graph-easy); update it, see the skill, or "
             "write the graph in DOT")
        return 127
    diags, version = report(run.stderr)
    drawing = run.stdout.rstrip("\n")
    code = run.returncode
    if code == 0 and texts is not None:
        missing = check_texts(drawing, texts)
        if missing:
            warn("check failed, the drawing is wrong; do not use it. Missing "
                 "or cut by a line: " + "; ".join(missing) + ". Simplify the "
                 "layout: shorter labels, fewer participants or entities, or "
                 "two diagrams")
            code = 4
    if code != 0:
        if code == 4:
            warn("the drawing is incomplete; do not use it: it is printed for "
                 "diagnosis only")
        if drawing:
            print(drawing)
        return code
    cols = max(len(line) for line in drawing.split("\n"))
    if cols > width and not any(d.get("code") == "width" for d in diags):
        warn(f"warning: the drawing is {cols} columns wide, the terminal "
             f"{width}")
    suffix = {"dot": ".dot", "graph-easy": ".ge"}.get(kind, ".mmd")
    drawn_by = f"; drawn by mermaid-ascii {version}" if version else ""
    warn(f"source: {save(source, drawing, suffix)}{drawn_by}")
    print(drawing)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

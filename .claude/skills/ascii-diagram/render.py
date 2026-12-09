#!/usr/bin/env python3
"""Render the Mermaid diagram on stdin with mermaid-ascii, checking it
before and after.

    render.py [MERMAID-ASCII-ARGS...] < diagram.mmd

Before rendering a `graph` / `flowchart`, the source is linted. Exit 3,
with what to change on stderr, for what mermaid-ascii draws wrong:
`subgraph`, styling lines (`class`, `classDef`, `style`, `linkStyle`,
`click`), edge labels written as `A -- text --> B` (also `-. text .->`,
`== text ==>`), anything that is neither a node nor an edge, and two
edges going back up the graph whose spans meet: they share one column
and merge, so the picture shows a transition that is not in the source.
Warnings, still rendered: more than 12 nodes, branching more than two
levels deep. In an `erDiagram`, exit 3 for an alias inside a
relationship (`p["Name"] ||--o{ ...`), which is drawn with its brackets.

mermaid-ascii runs with `-f - -p 0 -x 4 -y 2 --max-width W`, W being the
width of the terminal Claude Code runs in less 4 for the indent of the
response, or 100 when there is none: the Bash tool gives its commands no
terminal, so `--max-width auto` fails there, and the width is read from
the terminal of the Claude Code process. Extra arguments go after these
and override them, e.g. --max-width 120 or --ascii. Its own exit code
(1 for an unknown diagram type, 2 for a panic) is passed on.

In a graph, the spaces inside edge labels become U+2003 EM SPACE first:
mermaid-ascii draws the edge line over ASCII spaces and so cuts a label
centred on it.

After rendering, exit 4 when a text of the source is not in the drawing
(a line ran through it, or it was lost): a node or edge label, a
participant or message, an entity, relationship label or attribute
name; also when Mermaid syntax shows up in a graph. The drawing is
still printed, for diagnosis. --max-width only shapes a graph, and the
other types do not say that they did not fit, so render.py warns when
the drawing is wider than W.

The source and the drawing of each checked diagram are saved to
${XDG_CACHE_HOME:-~/.cache}/ascii-diagram/<session>/<time>.{mmd,txt}, the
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

EM_SPACE = " "
MAX_NODES = 12
MAX_BRANCHING = 2
KEEP_PER_SESSION = 50
SESSION_MAX_AGE_DAYS = 30
RENDER_TIMEOUT = 30

ARROWS = ("<-->", "-.->", "-->", "---", "==>", "--o", "--x")
STYLING = re.compile(r"^(class|classDef|style|linkStyle|click)\b")
LABEL_FORMS = re.compile(r"(--|-\.|==)\s+\S")
BR = re.compile(r"<br\s*/?>", re.I)
SHAPES = (("((", "))"), ("([", "])"), ("[[", "]]"), ("[(", ")]"),
          ("{{", "}}"), ("[", "]"), ("(", ")"), ("{", "}"))


class Rejected(Exception):
    pass


def warn(msg):
    print(msg, file=sys.stderr)


# ---------------------------------------------------------------- graph lint

def split_top(text, seps):
    """Split text at separators outside quotes and brackets.
    Returns [(piece, separator_after_or_None)]."""
    out, buf, depth, quote, i = [], "", 0, False, 0
    while i < len(text):
        c = text[i]
        if c == '"':
            quote = not quote
        elif not quote and c in "[({":
            depth += 1
        elif not quote and c in "])}":
            depth = max(0, depth - 1)
        if not quote and depth == 0:
            sep = next((s for s in seps if text.startswith(s, i)), None)
            if sep:
                out.append((buf, sep))
                buf, i = "", i + len(sep)
                continue
        buf += c
        i += 1
    out.append((buf, None))
    return out


def parse_node(token, lineno):
    """`A`, `A[label]`, `A("label")`, ... -> (id, label lines or None)."""
    token = token.strip()
    m = re.match(r'^([^\s\[\](){}"|<>]+)\s*(.*)$', token)
    if not m:
        raise Rejected(f"line {lineno}: cannot read {token!r} as a node")
    node_id, rest = m.group(1), m.group(2).strip()
    if not rest:
        return node_id, None
    for open_, close in SHAPES:
        if rest.startswith(open_) and rest.endswith(close):
            label = rest[len(open_):len(rest) - len(close)].strip()
            if len(label) >= 2 and label[0] == label[-1] == '"':
                label = label[1:-1]
            return node_id, [part.strip() for part in BR.split(label)]
    if LABEL_FORMS.search(rest):
        raise Rejected(
            f"line {lineno}: {token!r} is Mermaid's other edge label form, "
            f"which mermaid-ascii draws as a node; write `A -->|text| B`")
    raise Rejected(f"line {lineno}: cannot read {token!r} as a node "
                   f"(an id, then an optional [label])")


def parse_graph(lines):
    """-> (labels {id: [lines]}, edges [(from, to, label)], order of first
    appearance as mermaid-ascii records it)."""
    labels, edges, data = {}, [], {}   # data: id -> child ids, ordered

    def remember(node_id, label):
        if label is not None or node_id not in labels:
            labels[node_id] = label if label is not None else [node_id]
        data.setdefault(node_id, [])

    for lineno, raw in lines:
        line = raw.strip()
        if STYLING.match(line):
            raise Rejected(f"line {lineno}: {line.split()[0]} lines are "
                           f"drawn as junk nodes; delete it")
        if re.match(r"^(subgraph\b|end$|direction\b)", line):
            raise Rejected(f"line {lineno}: subgraph breaks the layout, "
                           f"nodes overlap its border; drop it and name the "
                           f"group in the prose, or split the diagram")
        line = line.rstrip(";")
        pieces = split_top(line, ARROWS)
        groups, arrows = [], []
        for idx, (piece, arrow) in enumerate(pieces):
            label = None
            m = re.match(r"^\s*\|([^|]*)\|(.*)$", piece) if idx else None
            if m:
                label, piece = m.group(1).strip(), m.group(2)
            if idx:
                arrows[-1] = (arrows[-1][0], label)
            if not piece.strip():
                raise Rejected(f"line {lineno}: an edge without a node at "
                               f"one end: {raw.strip()!r}")
            group = [parse_node(t, lineno)
                     for t, _ in split_top(piece, ("&",))]
            groups.append(group)
            if arrow:
                arrows.append((arrow, None))
        if len(groups) == 1:
            for node_id, label in groups[0]:
                remember(node_id, label)
            continue
        for (lhs, rhs), (_, label) in zip(zip(groups, groups[1:]), arrows):
            for a, a_label in lhs:
                for b, b_label in rhs:
                    remember(a, a_label)
                    remember(b, b_label)
                    data[a].append(b)
                    edges.append((a, b, label))
    return labels, edges, data


def levels_of(data):
    """Node levels as mermaid-ascii's createMapping assigns them: nodes in
    the order mkGraph lists them, roots at 0, each child one level below
    the first node that lists it."""
    order = []
    for node_id, children in data.items():
        for n in [node_id] + children:
            if n not in order:
                order.append(n)
    found, level = set(), {}
    for n in order:
        if n not in found:
            level[n] = 0
        found.add(n)
        found.update(data.get(n, []))
    placed_by = {}
    for n in order:
        for child in data.get(n, []):
            if child not in level:
                level[child] = level[n] + 1
                placed_by[child] = n
    return level, placed_by


def lint_graph(lines):
    labels, edges, data = parse_graph(lines)
    level, placed_by = levels_of(data)

    upward = [(a, b, label) for a, b, label in edges
              if a != b and level[b] < level[a]]
    for i, (a1, b1, l1) in enumerate(upward):
        for a2, b2, l2 in upward[i + 1:]:
            if level[b1] <= level[a2] and level[b2] <= level[a1]:
                raise Rejected(
                    f"edges {a1} -> {b1} and {a2} -> {b2} both go back up "
                    f"the graph over the same levels: mermaid-ascii runs "
                    f"them in one column and merges them, drawing a "
                    f"transition that is not in the source. Keep one, and "
                    f"name the other in the prose")

    if len(labels) > MAX_NODES:
        warn(f"lint: {len(labels)} nodes, more than {MAX_NODES}: split the "
             f"diagram or keep the part the answer is about")
    children = {}
    for child, parent in placed_by.items():
        children.setdefault(parent, []).append(child)

    def depth(n):
        own = 1 if len(children.get(n, [])) >= 2 else 0
        return own + max((depth(c) for c in children.get(n, [])), default=0)

    deepest = max((depth(n) for n in level if n not in placed_by), default=0)
    if deepest > MAX_BRANCHING:
        warn(f"lint: branching {deepest} levels deep: a child may land under "
             f"the neighbouring branch's node; draw it as a chain or split")
    return labels, edges


# ---------------------------------------------------------------- checks

def check_graph(drawing, labels, edges, ascii_mode):
    missing = []
    for node_id, lines in labels.items():
        for text in lines:
            if text and text not in drawing:
                missing.append(f"node label {text!r}")
    for a, b, label in edges:
        if label and label.replace(" ", EM_SPACE) not in drawing:
            missing.append(f"edge label {label!r} ({a} -> {b})")
    if not ascii_mode:
        for arrow in ("-->", "-.->", "==>"):
            if arrow in drawing:
                missing.append(f"Mermaid syntax {arrow!r} drawn as text")
    return missing


SEQ_PARTICIPANT = re.compile(r"^(?:participant|actor)\s+(\S+)(?:\s+as\s+(.+))?$")
SEQ_MESSAGE = re.compile(r"^([^:]+?)\s*(?:-->>|->>|-->|->|--x|-x|--\)|-\))"
                         r"\s*([^:]+?)\s*:\s*(.+)$")
SEQ_TEXT = re.compile(r"^(?:Note\s+(?:over|left of|right of)\s+[^:]+:|"
                      r"loop|alt|else|opt|par|and|critical|break)\s+(.+)$")


ER_REL_OP = re.compile(r"[-.]{2}")
ER_SKIP = re.compile(r"^(direction|style|classDef|class|accTitle|accDescr|title)\b")
ER_NAME = r'(?:"([^"]+)"|([^\s{}\[\]":|]+))'
ER_ALIAS = re.compile(r'^' + ER_NAME + r'\s*\[\s*"?([^"\]]+?)"?\s*\]\s*(\{.*)?$')
ER_ENTITY = re.compile(r'^' + ER_NAME + r'\s*(\{.*)?$')


def parse_er(lines):
    """-> texts the drawing must hold: entity names (aliases resolved),
    relationship labels and attribute names."""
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
    return [alias.get(e, e) for e in entities] + texts


def check_texts(drawing, texts):
    return [repr(t) for t in dict.fromkeys(texts) if t and t not in drawing]


def check_sequence(drawing, lines):
    missing = []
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
        missing += [repr(t.strip()) for t in texts
                    if t.strip() and t.strip() not in drawing]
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


def save(source, drawing):
    base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    root = base / "ascii-diagram"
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
    header = lines[0][1].strip()
    kind = ("graph" if re.match(r"^(graph|flowchart)\b", header)
            else "sequence" if header.startswith("sequenceDiagram")
            else "er" if header.startswith("erDiagram")
            else "other")

    text = source
    try:
        if kind == "graph":
            labels, edges = lint_graph(lines[1:])
            text = re.sub(r"\|([^|\n]*)\|",
                          lambda m: "|" + m.group(1).replace(" ", EM_SPACE)
                          + "|", source)
        elif kind == "er":
            er_texts = parse_er(lines[1:])
    except Rejected as e:
        warn(f"rejected, not rendered: {e}")
        return 3

    width = term_width()
    width = width - 4 if width and width >= 20 else 100
    cmd = ["mermaid-ascii", "-f", "-", "-p", "0", "-x", "4", "-y", "2",
           "--max-width", str(width)] + args
    for i, arg in enumerate(args):   # a --max-width given wins, as in cmd
        value = (arg.partition("=")[2] if arg.startswith("--max-width=")
                 else args[i + 1] if arg == "--max-width" and i + 1 < len(args)
                 else "")
        if value.isdigit():
            width = int(value)
    try:
        # A failed write to its stdin leaves mermaid-ascii waiting for the
        # end of input, so it must not wait forever.
        run = subprocess.run(cmd, input=text, capture_output=True,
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

    ascii_mode = "-a" in args or "--ascii" in args
    missing = (check_graph(drawing, labels, edges, ascii_mode) if kind == "graph"
               else check_sequence(drawing, lines[1:]) if kind == "sequence"
               else check_texts(drawing, er_texts) if kind == "er"
               else [])
    if missing:
        warn("check failed, the drawing is wrong; do not use it. Missing "
             "or cut by a line: " + "; ".join(missing) + ". Simplify the "
             "layout: shorter labels, a chain, or two diagrams")
        print(drawing)
        return 4
    # --max-width only shapes a graph; the other types neither shrink nor
    # say that they did not fit.
    cols = max(len(line) for line in drawing.split("\n"))
    if cols > width and "could not fit" not in run.stderr:
        warn(f"warning: the drawing is {cols} columns wide, the terminal "
             f"{width}")
    warn(f"source: {save(source, drawing)}")
    print(drawing)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

#!/usr/bin/env python3
"""Render the Graphviz DOT graph on stdin with graph-easy as Unicode box
art, checking it before and after.

    render.py [GRAPH-EASY-ARGS...] < graph.dot

render.py reads the DOT itself, apart from graph-easy, so as to know what
the drawing must show. Before rendering, exit 3, with what to change on
stderr, for what graph-easy draws wrong: an HTML label (`label=<...>`), a
node with `style=invis` (edges to it point at nothing), `{ }` in a record
label (drawn as text, with a broken box), `graph [label=...]` inside a
subgraph (graph-easy makes it the title of the whole graph); also for a
graph without nodes, and for DOT that graph-easy reads but render.py does
not, since the drawing could not be checked. Warnings, still rendered:
more than 15 nodes, layout hints that graph-easy ignores (`rank`,
`weight`, `constraint`), and an edge repeated under `strict`, which
graph-easy draws twice.

graph-easy runs with `--from=graphviz --as=boxart --timeout=30`: --from,
since it would take an undirected `graph { a -- b }` for its own syntax;
--timeout, since it would work on a hard layout for minutes. Extra
arguments go after these and override them; `--ascii` is passed as
`--as=ascii`. Perl's hash order is fixed (PERL_HASH_SEED=0,
PERL_PERTURB_KEYS=0): it changes the layout of about one graph in ten
from run to run otherwise, while with any fixed order a graph loses the
same edges, so the same source always gives the same drawing. Exit 1 when graph-easy could not read the source, 2 when it
gave up on the layout or crashed, its message on stderr.

graph-easy has no option for the width, so render.py warns when the
drawing is wider than W, the width of the terminal Claude Code runs in
less 4 for the indent of the response, or 100 when there is none: the
Bash tool gives its commands no terminal, and the width is read from the
terminal of the Claude Code process. `--max-width N` sets W, and is not
passed on.

After rendering, exit 4 when a text of the source is in the drawing fewer
times than the source has it: a line of a node label or of a record
field, an edge label, a subgraph's title, the graph's title. In a dense
layout graph-easy now and then leaves out an edge, or an edge's label,
mostly next to a self-loop: so in box art, exit 4 also when the drawing
has fewer arrowheads than the edges call for. The drawing is still
printed, for diagnosis.

The source and the drawing of each checked graph are saved to
${XDG_CACHE_HOME:-~/.cache}/graph-easy/<session>/<time>.{dot,txt}, the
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
from collections import Counter
from pathlib import Path

MAX_NODES = 15
KEEP_PER_SESSION = 50
SESSION_MAX_AGE_DAYS = 30
LAYOUT_TIMEOUT = 30          # graph-easy's own --timeout, for the layout
RENDER_TIMEOUT = 60          # for the whole graph-easy process

HEADS = "▶◀▼▲▷◁▽△"           # filled (normal) and empty arrowheads
ID = re.compile(r"-?(?:\.\d+|\d+(?:\.\d*)?)|[^\W\d]\w*")
RECORD_BRACE = re.compile(r"(?<!\\)[{}]")


class Rejected(Exception):
    pass


class ParseError(Exception):
    pass


def warn(msg):
    print(msg, file=sys.stderr)


# ---------------------------------------------------------------- DOT

class Tok:
    def __init__(self, kind, value, line, quoted=False, html=False):
        self.kind, self.value, self.line = kind, value, line
        self.quoted, self.html = quoted, html


class Id(str):
    """An ID of the source, with where it was written."""
    def __new__(cls, value, line, html=False):
        self = super().__new__(cls, value)
        self.line, self.html = line, html
        return self


def first_on_line(text, pos):
    """Whether only blanks precede pos on its line: a `#` there starts a
    comment, as in graph-easy."""
    return not text[text.rfind("\n", 0, pos) + 1:pos].strip()


def tokenize(text):
    toks, pos, line, n = [], 0, 1, len(text)
    while pos < n:
        c = text[pos]
        if c == "\n":
            line, pos = line + 1, pos + 1
        elif c.isspace():
            pos += 1
        elif text.startswith("//", pos) or (c == "#" and first_on_line(
                text, pos)):
            end = text.find("\n", pos)
            pos = n if end < 0 else end
        elif c == "#":                         # an unquoted colour, #ff0000
            m = re.compile(r"#\w*").match(text, pos)
            toks.append(Tok("id", m.group(), line))
            pos = m.end()
        elif text.startswith("/*", pos):
            end = text.find("*/", pos + 2)
            if end < 0:
                raise ParseError(f"line {line}: a /* comment is not closed")
            line += text.count("\n", pos, end)
            pos = end + 2
        elif text.startswith("->", pos) or text.startswith("--", pos):
            toks.append(Tok("edgeop", text[pos:pos + 2], line))
            pos += 2
        elif c in "{}[];,=:+":
            toks.append(Tok(c, c, line))
            pos += 1
        elif c == '"':
            start, buf, j = line, [], pos + 1
            while j < n and text[j] != '"':
                if text[j] == "\\" and j + 1 < n:
                    nxt = text[j + 1]
                    if nxt == "\n":              # a line continued
                        line += 1
                    elif nxt == '"':
                        buf.append('"')
                    else:                        # \n, \l, \N ... stay
                        buf.append(text[j:j + 2])
                    j += 2
                    continue
                if text[j] == "\n":
                    line += 1
                buf.append(text[j])
                j += 1
            if j >= n:
                raise ParseError(f"line {start}: a quoted string is not "
                                 f"closed")
            toks.append(Tok("id", "".join(buf), start, quoted=True))
            pos = j + 1
        elif c == "<":
            depth, j = 0, pos
            while j < n:
                depth += {"<": 1, ">": -1}.get(text[j], 0)
                if depth == 0:
                    break
                j += 1
            if j >= n:
                raise ParseError(f"line {line}: an HTML string <...> is not "
                                 f"closed")
            toks.append(Tok("id", text[pos + 1:j], line, html=True))
            line += text.count("\n", pos, j)
            pos = j + 1
        else:
            m = ID.match(text, pos)
            if not m:
                raise ParseError(f"line {line}: unexpected {c!r}")
            toks.append(Tok("id", m.group(), line))
            pos = m.end()
    return toks


class Node:
    def __init__(self, node_id, attrs, line):
        self.id, self.attrs, self.line = node_id, attrs, line


class Edge:
    def __init__(self, tail, head, attrs, line):
        self.tail, self.head, self.attrs, self.line = tail, head, attrs, line


class Subgraph:
    def __init__(self, name, line):
        self.name, self.line, self.attrs, self.members = name, line, {}, []


class Graph:
    def __init__(self):
        self.strict = self.directed = False
        self.name = ""
        self.attrs, self.nodes, self.edges, self.subgraphs = {}, {}, [], []
        self.hints = []        # (line, attribute) of ignored layout hints
        self.ports = []        # (line, node, port) at the ends of edges


class Parser:
    """Recursive descent over the DOT grammar of graphviz.org/doc/info/lang."""

    def __init__(self, toks):
        self.toks, self.i, self.g = toks, 0, Graph()

    def peek(self, k=0):
        j = self.i + k
        return self.toks[j] if j < len(self.toks) else None

    def at(self, kind, k=0):
        t = self.peek(k)
        return t is not None and t.kind == kind

    def at_kw(self, word, k=0):
        t = self.peek(k)
        return (t is not None and t.kind == "id" and not t.quoted
                and not t.html and t.value.lower() == word)

    def take(self, kind, what):
        t = self.peek()
        if t is None or t.kind != kind:
            raise ParseError(
                f"line {t.line}: expected {what}, found {t.value!r}" if t
                else f"the end of the input: expected {what}")
        self.i += 1
        return t

    def ident(self, what):
        t = self.take("id", what)
        value = t.value
        while t.quoted and self.at("+") and self.at("id", 1):
            self.i += 1
            value += self.take("id", what).value
        return Id(value, t.line, t.html)

    def attr(self, key, value):
        """Lint one attribute where it is written."""
        if key == "label" and value.html:
            raise Rejected(
                f"line {value.line}: an HTML label (label=<...>): graph-easy "
                f"fails on inline tags such as <b> or <br/>, and drops the "
                f"markup of the rest; write a quoted label")
        if key in ("rank", "weight", "constraint"):
            self.g.hints.append((key.line, str(key)))

    def attr_list(self):
        attrs = {}
        while self.at("["):
            self.i += 1
            while not self.at("]"):
                key = self.ident("an attribute or ']'")
                value = Id("true", key.line)
                if self.at("="):
                    self.i += 1
                    value = self.ident("an attribute value")
                self.attr(key, value)
                attrs[str(key)] = value
                if self.at(",") or self.at(";"):
                    self.i += 1
            self.take("]", "']'")
        return attrs

    def graph(self):
        if self.at_kw("strict"):
            self.i += 1
            self.g.strict = True
        if not (self.at_kw("digraph") or self.at_kw("graph")):
            t = self.peek()
            raise ParseError(f"line {t.line if t else 1}: a DOT graph starts "
                             f"with `digraph {{` or `graph {{`")
        self.g.directed = self.peek().value.lower() == "digraph"
        self.i += 1
        if self.at("id"):
            self.g.name = str(self.ident("a graph name"))
        self.take("{", "'{'")
        self.stmt_list({"node": {}, "edge": {}}, None)
        self.take("}", "'}'")
        if self.peek():
            raise ParseError(f"line {self.peek().line}: text after the "
                             f"closing '}}'")
        return self.g

    def stmt_list(self, scope, sub):
        members = []
        while not self.at("}"):
            if self.peek() is None:
                raise ParseError("the end of the input: expected '}'")
            if self.at(";"):
                self.i += 1
                continue
            self.stmt(scope, sub, members)
        return members

    def stmt(self, scope, sub, members):
        t = self.peek()
        target = sub.attrs if sub else self.g.attrs
        for word in ("graph", "node", "edge"):
            if self.at_kw(word) and self.at("[", 1):
                self.i += 1
                attrs = self.attr_list()
                if word != "graph":
                    scope[word].update(attrs)
                elif sub and "label" in attrs:
                    raise Rejected(
                        f"line {t.line}: graph-easy takes `graph [label=...]` "
                        f"inside a subgraph for the title of the whole graph; "
                        f"write `label=\"...\"` as a statement of the "
                        f"subgraph")
                else:
                    target.update(attrs)
                return
        if self.at("id") and self.at("=", 1):
            key = self.ident("an attribute")
            self.i += 1
            value = self.ident("an attribute value")
            self.attr(key, value)
            target[str(key)] = value
            return
        ends = [self.endpoint(scope, members)]
        while self.at("edgeop"):
            op = self.take("edgeop", "an edge")
            if (op.value == "->") != self.g.directed:
                raise ParseError(
                    f"line {op.line}: {op.value} in a "
                    f"{'digraph' if self.g.directed else 'graph'}; write "
                    f"{'->' if self.g.directed else '--'}")
            ends.append(self.endpoint(scope, members))
        attrs = self.attr_list()
        if len(ends) == 1:
            ids, is_node = ends[0]
            if is_node:
                self.g.nodes[ids[0]].attrs.update(attrs)
            return
        for (tails, _), (heads, _) in zip(ends, ends[1:]):
            for a in tails:
                for b in heads:
                    self.g.edges.append(
                        Edge(a, b, {**scope["edge"], **attrs}, t.line))

    def endpoint(self, scope, members):
        """-> (node ids, whether it is a single node)."""
        if self.at("{") or self.at_kw("subgraph"):
            return self.subgraph(scope, members), False
        node = self.ident("a node, an edge or an attribute")
        key = str(node)
        if self.at(":"):
            self.i += 1
            port = self.ident("a port")
            self.g.ports.append((port.line, key, str(port)))
            if self.at(":"):
                self.i += 1
                self.ident("a compass point")
        if key not in self.g.nodes:
            self.g.nodes[key] = Node(key, dict(scope["node"]), node.line)
        members.append(key)
        return [key], True

    def subgraph(self, scope, members):
        sg = Subgraph(None, self.peek().line)
        if self.at_kw("subgraph"):
            self.i += 1
            if self.at("id"):
                sg.name = str(self.ident("a subgraph name"))
        self.take("{", "'{'")
        self.g.subgraphs.append(sg)
        inner = {"node": dict(scope["node"]), "edge": dict(scope["edge"])}
        sg.members = self.stmt_list(inner, sg)
        self.take("}", "'}'")
        members.extend(sg.members)
        return sg.members


def parse_dot(text):
    return Parser(tokenize(text)).graph()


# ---------------------------------------------------------------- lint

def lint(g):
    if not g.nodes:
        raise Rejected("the graph has no nodes")
    for n in g.nodes.values():
        if "invis" in [s.strip() for s in n.attrs.get("style", "").split(",")]:
            raise Rejected(
                f"line {n.line}: node {n.id} has style=invis: graph-easy "
                f"hides it, and edges to it point at nothing; leave it out")
        if (n.attrs.get("shape", "").lower() == "record"
                and RECORD_BRACE.search(n.attrs.get("label", ""))):
            raise Rejected(
                f"line {n.line}: the record label of {n.id} has {{ }}, which "
                f"graph-easy draws as text, breaking the box; write the "
                f"fields side by side, a|b|c")
    for line, node, port in g.ports:
        if g.nodes[node].attrs.get("shape", "").lower() != "record":
            raise Rejected(
                f"line {line}: {node}:{port} is a port, which graph-easy "
                f"knows on shape=record nodes only; drop :{port}")
    if len(g.nodes) > MAX_NODES:
        warn(f"lint: {len(g.nodes)} nodes, more than {MAX_NODES}: split the "
             f"graph or keep the part the answer is about")
    if g.hints:
        where = ", ".join(f"{name} on line {line}" for line, name in g.hints)
        many = len(g.hints) > 1
        warn(f"lint: graph-easy places the nodes itself, so {where} "
             f"{'change' if many else 'changes'} nothing: leave "
             f"{'them' if many else 'it'} out")
    if g.strict:
        pairs = Counter((e.tail, e.head) if g.directed
                        else tuple(sorted((e.tail, e.head))) for e in g.edges)
        for (a, b), times in pairs.items():
            if times > 1:
                warn(f"lint: graph-easy ignores strict and draws {a} "
                     f"{'->' if g.directed else '--'} {b} {times} times: "
                     f"write it once")


# ---------------------------------------------------------------- checks

def lines_of(raw, subst):
    """The lines of a DOT escString as graph-easy draws them: \\n, \\l and
    \\r break the line, \\N, \\E, \\T, \\H and \\G are replaced, any other
    escaped character stands for itself; each line is trimmed."""
    out, buf, i = [], "", 0
    while i < len(raw):
        c = raw[i]
        if c == "\\" and i + 1 < len(raw):
            nxt = raw[i + 1]
            i += 2
            if nxt in "nlr":
                out.append(buf)
                buf = ""
            else:
                buf += subst.get(nxt, nxt)
            continue
        buf += c
        i += 1
    out.append(buf)
    return [line.strip() for line in out if line.strip()]


def record_fields(label):
    """The fields of a record label, split at `|`, without their <port>."""
    fields, buf, i = [], "", 0
    while i < len(label):
        if label[i] == "\\" and i + 1 < len(label):
            buf += label[i:i + 2]
            i += 2
            continue
        if label[i] == "|":
            fields.append(buf)
            buf = ""
        else:
            buf += label[i]
        i += 1
    fields.append(buf)
    return [re.sub(r"^\s*<[^>]*>", "", f) for f in fields]


def texts_of(g):
    """[(text, what it is)] for every line of text the drawing must show,
    as often as the source has it."""
    out = []
    for n in g.nodes.values():
        shape = n.attrs.get("shape", "").lower()
        if shape == "point":                  # drawn as a star
            continue
        label = n.attrs.get("label") or "\\N"  # "" too shows the id
        fields = record_fields(label) if shape == "record" else [label]
        for field in fields:
            for line in lines_of(field, {"N": n.id, "G": ""}):
                out.append((line, f"node label {line!r}"))
    for e in g.edges:
        label = e.attrs.get("label")
        if not label or e.attrs.get("style") == "invis":
            continue
        subst = {"E": f"{e.tail}->{e.head}", "T": e.tail, "H": e.head,
                 "N": "", "G": ""}
        for line in lines_of(label, subst):
            out.append((line, f"edge label {line!r} ({e.tail} -> {e.head})"))
    titled = set()
    for sg in g.subgraphs:                    # a named one gets a frame
        if sg.name is None or sg.name in titled or not sg.members:
            continue
        titled.add(sg.name)
        for line in lines_of(sg.attrs.get("label") or sg.name, {"G": ""}):
            out.append((line, f"subgraph title {line!r}"))
    for line in lines_of(g.attrs.get("label", ""), {"G": ""}):
        out.append((line, f"graph title {line!r}"))
    return out


def expected_heads(g):
    """The arrowheads the edges call for, or None when some edge has a
    head that is not counted (vee, dot, diamond, ... drawn as ∨ or >)."""
    total = 0
    for e in g.edges:
        if e.attrs.get("style") == "invis":
            continue
        head = e.attrs.get("arrowhead", "normal").lower()
        if head == "none":            # no head at either end, even with both
            continue
        if head not in ("normal", "empty"):
            return None
        direction = e.attrs.get("dir", "forward" if g.directed else "none")
        total += {"none": 0, "both": 2}.get(direction.lower(), 1)
    return total


def check(drawing, texts, g, boxart):
    missing, every, first = [], [t for t, _ in texts], {}
    for text, what in texts:
        first.setdefault(text, what)
    for text, what in first.items():
        need = sum(s.count(text) for s in every)
        have = drawing.count(text)
        if have < need:
            missing.append(what if need == 1
                           else f"{text!r}, drawn {have} of {need} times")
    need = expected_heads(g) if boxart else None
    if need:
        in_texts = sum(s.count(c) for s in every for c in HEADS)
        have = sum(drawing.count(c) for c in HEADS) - in_texts
        if have < need:
            missing.append(f"an edge: {have} arrowheads drawn, the "
                           f"{len(g.edges)} edges call for {need}")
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
    root = base / "graph-easy"
    session = os.environ.get("CLAUDE_CODE_SESSION_ID") or "no-session"
    folder = root / session
    folder.mkdir(parents=True, exist_ok=True)
    stem = folder / (time.strftime("%Y%m%dT%H%M%S") + f"-{os.getpid()}")
    stem.with_suffix(".dot").write_text(source, encoding="utf-8")
    stem.with_suffix(".txt").write_text(drawing + "\n", encoding="utf-8")
    drawings = sorted(folder.glob("*.txt"))
    for old in drawings[:-KEEP_PER_SESSION]:
        old.unlink(missing_ok=True)
        old.with_suffix(".dot").unlink(missing_ok=True)
    cutoff = time.time() - SESSION_MAX_AGE_DAYS * 86400
    for other in root.iterdir():
        if other != folder and other.is_dir() and other.stat().st_mtime < cutoff:
            for f in other.iterdir():
                f.unlink(missing_ok=True)
            other.rmdir()
    return stem.with_suffix(".dot")


def trim(text):
    """The text without its blank first and last lines."""
    lines = text.split("\n")
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines)


def graph_easy_command():
    """The command that starts graph-easy. Windows cannot start the Perl
    script itself, and its .bat wrapper runs the perl first in PATH, which
    may be one without Graph::Easy (Git's MSYS perl): run the script with
    the perl its #! line names instead."""
    if os.name != "nt":
        return ["graph-easy"]
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        script = Path(folder) / "graph-easy"
        if not folder or not script.is_file():
            continue
        try:
            with open(script, encoding="utf-8", errors="replace") as f:
                first = f.readline()
        except OSError:
            continue
        m = re.match(r"#!\s*(.+?perl(?:\.exe)?)(?:\s|$)", first, re.I)
        if m and Path(m.group(1)).is_file():
            return [m.group(1), str(script)]
    return ["graph-easy"]


def graph_easy(cmd, source):
    """Run graph-easy -> (exit code for render.py, drawing, stderr)."""
    env = dict(os.environ, PERL_HASH_SEED="0", PERL_PERTURB_KEYS="0")
    try:
        run = subprocess.run(cmd, input=source, capture_output=True,
                             encoding="utf-8", timeout=RENDER_TIMEOUT,
                             env=env)
    except FileNotFoundError:
        warn("graph-easy: command not found")
        return 127, "", ""
    except subprocess.TimeoutExpired:
        warn(f"graph-easy did not finish in {RENDER_TIMEOUT} s")
        return 2, "", ""
    if run.stderr:
        sys.stderr.write(run.stderr if run.stderr.endswith("\n")
                         else run.stderr + "\n")
    drawing = trim(run.stdout)
    if run.returncode == 0:
        return 0, drawing, run.stderr
    if "did not finish in time" in run.stderr:
        return 2, drawing, run.stderr  # gave up on the layout
    # A Perl die exits with $! when it is set, 25 (ENOTTY) on Windows, and
    # with 255 only otherwise: the code cannot tell a source graph-easy
    # does not read from a crash, so ask it to parse the source alone.
    if readable(source, env):
        return 2, drawing, run.stderr  # crashed
    return 1, drawing, run.stderr      # could not read the source


def readable(source, env):
    """Whether graph-easy reads the source: --parse, with no layout."""
    try:
        run = subprocess.run(
            graph_easy_command() + ["--from=graphviz", "--parse"],
            input=source, capture_output=True, encoding="utf-8",
            timeout=RENDER_TIMEOUT, env=env)
    except (OSError, subprocess.TimeoutExpired):
        return True
    return run.returncode == 0


def main(args):
    # Without UTF-8 mode, Python on Windows reads and writes the streams in
    # the ANSI code page (cp1252), which holds neither Cyrillic nor box
    # drawing.
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    source = sys.stdin.read()
    width = term_width()
    width = width - 4 if width and width >= 20 else 100
    passed, fmt, i = [], "boxart", 0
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
        if arg == "--ascii":
            arg = "--as=ascii"
        if arg.startswith(("--as=", "--as_")):
            fmt = arg[5:]
        passed.append(arg)
        i += 1
    if fmt not in ("boxart", "ascii"):
        warn(f"render: render.py draws --as=boxart or --as=ascii, not {fmt}")
        return 3
    if not source.strip():
        warn("render: the source is empty")
        return 3
    cmd = graph_easy_command() + ["--from=graphviz", "--as=boxart",
           f"--timeout={LAYOUT_TIMEOUT}"] + passed

    try:
        g = parse_dot(source)
        lint(g)
    except Rejected as e:
        warn(f"rejected, not rendered: {e}")
        return 3
    except ParseError as e:
        warn(f"render: {e}")
        code, _, _ = graph_easy(cmd, source)
        if code:
            return code
        warn("rejected, not rendered: graph-easy reads it, but render.py "
             "does not, so the drawing could not be checked; keep to the DOT "
             "the skill describes")
        return 3

    code, drawing, stderr = graph_easy(cmd, source)
    if code:
        if drawing:
            print(drawing)
        return code
    missing = (check(drawing, texts_of(g), g, fmt == "boxart") if drawing
               else ["everything: graph-easy drew nothing"])
    if "could only place" in stderr:   # its Layouter gave up on a part
        missing.insert(0, "what graph-easy could not place, as it says")
    if missing:
        warn("check failed, the drawing is wrong; do not use it. Missing: "
             + "; ".join(missing) + ". graph-easy loses an edge or a label "
             "in a dense layout: drop a self-loop, or else another edge, "
             "and name it in the prose; or split the graph")
        if drawing:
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

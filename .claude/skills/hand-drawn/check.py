#!/usr/bin/env python3
"""Check a diagram drawn by hand, as text, before it goes into a reply.

    check.py [--max-width N] < drawing.txt

The drawing is the source: there is no layout engine, so the check looks
for the ways a hand layout drifts.

- Boxes. A top edge is a run of corners and horizontal lines whose ends
  both have a vertical line under them. From there each row must keep a
  vertical line (or a junction) at both ends until a bottom edge closes
  the box. A row of corners and lines with vertical lines under both
  ends again is a separator inside the box (a table row), not its
  bottom. A border off by a column, a missing one or a box never closed
  is a problem.
- Lines between boxes. A vertical line outside every box needs something
  above it and under it: a missing neighbour means the line was put a
  column away from the one above or below, or ends in the air. The same
  goes for a standalone arrowhead `v` `^` `▼` `▲`: it needs the line
  above (below) it and something to point at. A `|` between two letters
  or digits is text (`<aws|yandex>`) and is skipped; one with blanks
  around it, as in "a | b" outside a box, reads as a line and is
  checked.
- Characters. A tab, a wide character (CJK, emoji) or a combining mark
  would break the column count the reader sees: exit 3, rejected before
  any other check.

ASCII (`+ - | v ^ < >`) and the box-drawing characters (`┌ ─ │ ┼` ...,
dashed `╎ ╴ −` too) are both understood, and may be mixed.

Exit 0: the drawing is on stdout. It is saved to
${XDG_CACHE_HOME:-~/.cache}/hand-drawn/<session>/<time>.txt, the last 50
per Claude Code session, for the Stop hook check-copy.py, which compares
it with the copy in the reply; the path is on stderr. A drawing wider
than W - the width of the terminal Claude Code runs in less 4 for the
indent of the response, or 100 when there is none - gets a `warning:`
on stderr; `--max-width N` sets W.

Exit 4: the problems are on stderr, one per line, with 1-based line and
column; the drawing is printed with line numbers, for diagnosis only.
Exit 3: rejected, nothing checked.
"""

import os
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

KEEP_PER_SESSION = 50
SESSION_MAX_AGE_DAYS = 30

VERT = set("|│┃╎┆┊║")
HORZ = set("-─━╴╌┄┈═−")
CORNER = set("+┌┐└┘├┤┬┴┼╭╮╯╰╔╗╚╝╠╣╦╩╬")
DOWN = set("v▼")
UP = set("^▲")
HEADS = set("<>◄►◀▶")
EDGE = HORZ | CORNER
# Ends of a relationship line in an ER drawing: `||`, `|o`, `}o`, `o{`.
MARKER = VERT | CORNER | set("o{}")


def warn(msg):
    print(msg, file=sys.stderr)


# ---------------------------------------------------------------- checks

def reject_chars(lines):
    """-> the first character that breaks the column count, described."""
    for n, line in enumerate(lines, 1):
        for c, ch in enumerate(line, 1):
            if ch == "\t":
                return f"line {n}, column {c}: a tab; use spaces"
            if unicodedata.east_asian_width(ch) in ("W", "F"):
                return (f"line {n}, column {c}: {ch!r} takes two columns in "
                        f"a terminal; use a narrow character")
            if unicodedata.combining(ch) or unicodedata.category(ch) in (
                    "Mn", "Me", "Cf"):
                return (f"line {n}, column {c}: U+{ord(ch):04X} takes no "
                        f"column of its own; use the precomposed letter")
    return None


class Grid:
    def __init__(self, lines):
        self.lines = lines

    def at(self, r, c):
        """The character at row r, column c; a blank past the end of a
        line, None above the first line or under the last."""
        if not 0 <= r < len(self.lines):
            return None
        line = self.lines[r]
        return line[c] if 0 <= c < len(line) else " "

    def edge_run(self, r, left, right):
        return all(self.at(r, c) in EDGE for c in range(left, right + 1))

    def bottom(self, r, left, right):
        """Row r closes a box: a corner at one end at least, a border or a
        corner at the other, a line between them. An arrowhead may sit in
        the line: a self-message of a sequence diagram (`│◄─┘`) is a box
        whose left border is the lifeline."""
        a, b = self.at(r, left), self.at(r, right)
        middle = [self.at(r, c) for c in range(left + 1, right)]
        return (a in VERT | CORNER and b in VERT | CORNER
                and (a in CORNER or b in CORNER)
                and all(ch in EDGE | HEADS for ch in middle)
                and any(ch in HORZ for ch in middle))

    def covered(self, r, c):
        """Something is at row r, column c for a line to meet: a
        character, the edge of the drawing, or the blank between two words
        of a label."""
        ch = self.at(r, c)
        if ch is None or ch != " ":
            return True
        return self.at(r, c - 1) not in (" ", None) and \
            self.at(r, c + 1) not in (" ", None)

    def points_at(self, r, c):
        """An arrowhead has a target at row r, column c: covered, but not
        by the edge of the drawing."""
        return self.at(r, c) is not None and self.covered(r, c)


def near_side(grid, r, c):
    return any(grid.at(r, cc) in VERT | CORNER for cc in (c, c - 1, c + 1))


def top_edges(grid):
    """-> (row, left, right) of every run that can open a box."""
    found = []
    for r, line in enumerate(grid.lines):
        c = 0
        while c < len(line):
            if line[c] not in CORNER:
                c += 1
                continue
            end = c
            while end + 1 < len(line) and line[end + 1] in EDGE:
                end += 1
            while end > c and line[end] not in CORNER:
                end -= 1
            # A side a column off still opens the box, so that check_boxes
            # reports the drift instead of passing over it.
            if (end - c >= 2
                    and any(line[i] in HORZ for i in range(c, end + 1))
                    and near_side(grid, r + 1, c)
                    and near_side(grid, r + 1, end)):
                found.append((r, c, end))
            c = max(end, c) + 1
    return found


def nearest(grid, r, c, chars, reach=3):
    for d in range(1, reach + 1):
        for cc in (c - d, c + d):
            if grid.at(r, cc) in chars:
                return cc
    return None


def check_boxes(grid):
    """-> (problems, cells the line check skips: the border of every box,
    and the inside of a box that holds no other box)."""
    problems, boxes, sides = [], [], set()
    for top, left, right in top_edges(grid):
        if (top, left) in sides or (top, right) in sides:
            continue    # a line between two boxes, from border to border
        r, status = top + 1, "open"
        while r < len(grid.lines):
            a, b = grid.at(r, left), grid.at(r, right)
            if grid.bottom(r, left, right):
                if grid.at(r + 1, left) in VERT and grid.at(r + 1, right) in VERT:
                    r += 1          # a separator inside the box
                    continue
                status = "closed"
                break
            bad = [(side, col, ch) for side, col, ch in
                   (("left", left, a), ("right", right, b))
                   if ch not in VERT | CORNER]
            if bad and all(ch in DOWN for _, _, ch in bad):
                status = "fork"     # a line that splits in two: `+--+--+`
                break               # over `|  |`, then `v  v`
            if bad:
                for side, col, ch in bad:
                    hint = nearest(grid, r, col, VERT)
                    found = (f", and there is a border at column {hint + 1}"
                             if hint is not None else "")
                    problems.append(
                        f"line {r + 1}, column {col + 1}: the box opened on "
                        f"line {top + 1} (columns {left + 1}-{right + 1}) "
                        f"needs its {side} border here, found {ch!r}{found}")
                status = "broken"
                break
            r += 1
        if status == "open":
            problems.append(
                f"line {top + 1}, columns {left + 1}-{right + 1}: the box "
                f"opened here is never closed")
        elif status == "closed":
            boxes.append((top, left, r, right))
            sides |= {(rr, cc) for rr in range(top + 1, r)
                      for cc in (left, right)}
    # The inside of a group (a box around boxes) holds the lines between
    # them, which the line check must see.
    inside = set()
    for box in boxes:
        t, l, b, rt = box
        group = any(o != box and t <= o[0] and o[2] <= b and l <= o[1]
                    and o[3] <= rt for o in boxes)
        if group:
            inside |= {(rr, cc) for rr in (t, b) for cc in range(l, rt + 1)}
            inside |= {(rr, cc) for rr in range(t, b + 1) for cc in (l, rt)}
        else:
            inside |= {(rr, cc) for rr in range(t, b + 1)
                       for cc in range(l, rt + 1)}
    return problems, inside


def is_not_vertical(grid, r, c):
    """A `|` that is not a vertical line: text between two letters or
    digits (`<aws|yandex>`), or a marker in a horizontal ER line."""
    left, right = grid.at(r, c - 1), grid.at(r, c + 1)
    return ((left.isalnum() and right.isalnum())
            or left in MARKER or right in MARKER)


def is_arrowhead(grid, r, c, chars):
    ch = grid.at(r, c)
    if ch not in chars:
        return False
    if ch in ("v", "^"):
        return (not grid.at(r, c - 1).isalnum()
                and not grid.at(r, c + 1).isalnum())
    return True


def check_lines(grid, inside):
    problems = []
    for r, line in enumerate(grid.lines):
        for c, ch in enumerate(line):
            if (r, c) in inside:
                continue
            if ch in VERT and not is_not_vertical(grid, r, c):
                for dr, where in ((-1, "above"), (1, "under")):
                    if not grid.covered(r + dr, c):
                        hint = nearest(grid, r + dr, c, VERT | CORNER | DOWN | UP, 2)
                        found = (f"; the line {where} is at column {hint + 1}"
                                 if hint is not None else "")
                        problems.append(
                            f"line {r + 1}, column {c + 1}: the vertical line "
                            f"has nothing {where} it{found}")
            elif is_arrowhead(grid, r, c, DOWN):
                if not grid.covered(r - 1, c):
                    problems.append(
                        f"line {r + 1}, column {c + 1}: the arrowhead {ch!r} "
                        f"has no line above it")
                if not grid.points_at(r + 1, c):
                    problems.append(
                        f"line {r + 1}, column {c + 1}: the arrowhead {ch!r} "
                        f"points at nothing")
            elif is_arrowhead(grid, r, c, UP):
                if not grid.covered(r + 1, c):
                    problems.append(
                        f"line {r + 1}, column {c + 1}: the arrowhead {ch!r} "
                        f"has no line under it")
                if not grid.points_at(r - 1, c):
                    problems.append(
                        f"line {r + 1}, column {c + 1}: the arrowhead {ch!r} "
                        f"points at nothing")
    return problems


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


def save(drawing):
    base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    root = base / "hand-drawn"
    session = os.environ.get("CLAUDE_CODE_SESSION_ID") or "no-session"
    folder = root / session
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (time.strftime("%Y%m%dT%H%M%S") + f"-{os.getpid()}.txt")
    path.write_text(drawing + "\n", encoding="utf-8")
    for old in sorted(folder.glob("*.txt"))[:-KEEP_PER_SESSION]:
        old.unlink(missing_ok=True)
    cutoff = time.time() - SESSION_MAX_AGE_DAYS * 86400
    for other in root.iterdir():
        if other != folder and other.is_dir() and other.stat().st_mtime < cutoff:
            for f in other.iterdir():
                f.unlink(missing_ok=True)
            other.rmdir()
    return path


def main(args):
    # Without UTF-8 mode, Python on Windows reads and writes the streams in
    # the ANSI code page (cp1252), which holds neither Cyrillic nor box
    # drawing.
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")

    width = term_width()
    width = width - 4 if width and width >= 20 else 100
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--max-width" or arg.startswith("--max-width="):
            value = (arg.partition("=")[2] if "=" in arg
                     else args[i + 1] if i + 1 < len(args) else "")
            i += 1 if "=" in arg else 2
            if not value.isdigit():
                warn("check: --max-width takes a number of columns")
                return 3
            width = int(value)
            continue
        warn(f"check: unknown argument {arg!r}")
        return 3

    lines = [l.rstrip() for l in sys.stdin.read().split("\n")]
    while lines and not lines[0]:
        lines.pop(0)
    while lines and not lines[-1]:
        lines.pop()
    if not lines:
        warn("check: the drawing is empty")
        return 3
    bad = reject_chars(lines)
    if bad:
        warn(f"rejected, not checked: {bad}")
        return 3

    grid = Grid(lines)
    problems, inside = check_boxes(grid)
    problems += check_lines(grid, inside)
    drawing = "\n".join(lines)
    if problems:
        problems = list(dict.fromkeys(problems))
        warn("check failed, do not use the drawing; fix it and check it "
             "again:\n" + "\n".join(problems))
        digits = len(str(len(lines)))
        for n, line in enumerate(lines, 1):
            print(f"{n:>{digits}}: {line}")
        return 4
    cols = max(len(line) for line in lines)
    if cols > width:
        warn(f"warning: the drawing is {cols} columns wide, the terminal "
             f"{width}")
    warn(f"saved: {save(drawing)}")
    print(drawing)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

---
name: hand-drawn
description: Draw a diagram in the response by hand, as text typed character by character, and check it with this skill's check.py before it is shown. Use when the point of a part of the answer is in where things stand - an architecture or documentation diagram (hosts, services, request paths, pipelines, groups side by side, a side input next to a chain) or a call sequence between participants - that boxes and arrows show better than prose; also when the user asks for a diagram, a scheme or a picture of how something works, or invokes /hand-drawn. State machines, dependencies, flows with cycles or back edges, and database tables go to mermaid-ascii.
---

# Diagram drawn by hand

A layout engine keeps every box aligned, but it decides where the boxes
go: it cannot put two groups side by side, keep a side input next to the
step it feeds, or write a note along a lifeline. A hand layout can, and
drifts instead: a border off by a column, a line that misses its box,
an arrow that points at nothing. `check.py` finds those drifts. Nothing
drawn by hand is shown before it passes.

## When

Draw by hand when the point of the diagram is in where things stand:

- architecture and documentation diagrams: hosts, services, request
  paths, pipelines; groups side by side (two hosts, two providers,
  client and server); a side input or a side branch next to a main
  chain (a rate source feeding one step, a cache beside an object),
  which the mermaid-ascii layout either widens past the terminal or
  reorders;
- call sequences between participants, with notes along the lifelines
  (`|-- parse`), which mermaid-ascii turns into four-line self-messages.

A graph whose point is in its edges - a state machine, dependencies, a
flow with cycles or back edges - goes to mermaid-ascii: routing those
edges around the boxes is where a hand layout fails, and `check.py` does
not see a wrong route. Database tables go to mermaid-ascii too.

## Steps

1. Draw the diagram.
2. Check it with `check.py` from this skill's directory (the base
   directory shown when the skill loads), passing the drawing on stdin
   with a quoted heredoc:

   ```bash
   <skill-dir>/check.py <<'EOF'
    +---------+        +---------+
    | browser | -----> |  nginx  |
    +---------+        +---------+
   EOF
   ```

3. Act on the exit code; stderr says what is wrong.
   - `0`: the drawing is on stdout. The lines on stderr are not part of
     it: `saved:` (see "Drawing"), and `warning:` about the width, which
     means the drawing does not fit: shorten the labels, stack the
     groups, or split the diagram.
   - `4`: the problems are on stderr, each with its 1-based line and
     column, and where the neighbouring line really is (`the line under
     is at column 19`). The drawing is printed with line numbers, for
     diagnosis only. Fix it and check the whole drawing again.
   - `3`: rejected, nothing checked: an empty drawing, a tab, a wide
     character (CJK, emoji) or a combining mark, which break the column
     count the reader sees.
4. Copy the drawing into the response in a ```` ```text ```` block,
   character for character. A Stop hook compares the copy with the
   saved drawing and asks for the diagram again when they differ. To
   change the picture, change the drawing and check it again.

## Form

- Characters: ASCII `+ - | v ^ < >` is the safest choice and is what
  the reader's terminal shows the same way everywhere. Box drawing
  (`┌ ─ ┐ │ └ ┘ ├ ┤ ┬ ┴ ┼`, dashed `╎ ╴`) and the arrowheads `▼ ▲ ◄ ►`
  are understood too. Write `->` rather than an arrow glyph inside a
  label. Cyrillic is fine: one letter, one column.
- A box is a top edge, the two sides on the same columns on every row,
  and a bottom edge. A separator row inside it (`+----+----+` with the
  sides going on under it) makes a table.
- A vertical line between boxes is continuous: every `|` has a
  character above and under it - another `|`, a corner, an arrowhead, a
  box edge or a label. An arrowhead `v` or `^` has a line behind it and
  a target in front of it. A lifeline may simply end at the last line.
- A `|` with blanks around it outside a box reads as a line: in free
  text write "or" or "/" instead of "a | b". Between two letters or
  digits (`<aws|yandex>`) it is text.
- Lines made only of `+--+` with a vertical line down from both ends
  read as a box: put an arrowhead or a label into such a connector.
- Short labels, in the language of the response; the detail goes into
  the prose around the diagram, which says what to look at.
- Keep within the terminal width: `check.py` warns past it.

## What the check does not see

- An arrow that runs horizontally into a box a column short of its
  border, when the border itself is straight.
- A line that lands in the blank between two words of a label: that
  blank counts as part of the label.
- Whether an arrow goes to the right box. The meaning is yours: read
  the drawing once more after it passes.

## Options

`--max-width N` sets W, the width past which `check.py` warns. Without
it W is the width of the terminal Claude Code runs in less 4 for the
indent of the response, or 100 when there is none.

## Drawing

`check.py` keeps each drawing that passed in
`${XDG_CACHE_HOME:-~/.cache}/hand-drawn/<session>/`, the last 50 per
session, and prints its path as `saved:`. The drawing is its own source:
when the user wants to change a diagram, give them that path; when they
hand back an edited drawing, check it as it is.

---
name: ascii-diagram
description: Draw a diagram in the response as text, rendered from Mermaid by the mermaid-ascii CLI. Use when a part of the answer is a flow, a call sequence, a state machine, module or service dependencies, a request path, or database tables and their relations that boxes and arrows show better than prose; also when the user asks for a diagram, a scheme or a picture of how something works, or invokes /ascii-diagram. Not for tables, plain lists or directory trees.
---

# ASCII diagram

Layout by hand drifts: boxes misalign and arrows miss them. Write the
diagram in Mermaid, let `render.py` lay it out with `mermaid-ascii` and
check the result, then put its output into the response unchanged.

## Steps

1. Write the diagram in Mermaid: a `graph TD`, a `sequenceDiagram` for
   calls between participants, or an `erDiagram` for tables and their
   relations.
2. Render it with `render.py` from this skill's directory (the base
   directory shown when the skill loads), passing the source on stdin
   with a quoted heredoc:

   ```bash
   <skill-dir>/render.py <<'EOF'
   graph TD
     A[Request] -->|valid token| B[Response]
     A -->|expired| C[401]
   EOF
   ```

3. Act on the exit code; stderr says what is wrong.
   - `0`: the drawing is on stdout. The lines on stderr are not part of
     it: `source:` (see "Source and drawing"), `lint:` warnings, and
     mermaid-ascii's `note:` or `warning:` about the width. After a
     `lint:` warning or a width `warning:`, split or simplify the
     diagram and render again, unless it cannot be helped.
   - `3`: rejected before rendering. Change the source as the message
     says.
   - `4`: the drawing lost a label, or a line runs through one. It is
     printed for diagnosis only. Simplify the layout: shorter labels, a
     chain instead of branches, or two diagrams.
   - `1`: mermaid-ascii could not read the source (an unknown diagram
     type, an invalid `sequenceDiagram` or `erDiagram` line); `2`: it
     crashed.
4. Copy the drawing into the response in a ```` ```text ```` block,
   character for character. Do not realign, shorten or translate it;
   to change the picture, change the source and render again. A Stop
   hook compares the copy with the saved drawing and asks for the
   diagram again when they differ.

## Form

- Prefer `graph TD`; `LR` outgrows the terminal width quickly.
- At most about 12 nodes; split a larger picture into several, or keep
  only the part the answer is about.
- Branches may join again: fan-in and a diamond are drawn cleanly. But
  branching more than two levels deep puts a child under the
  neighbouring branch's node, where it seems to belong to that node:
  draw such content as a chain, or split it.
- A state machine is a `graph TD` with the event on each edge
  (`I -->|start| R`). Edges going back up the graph over the same
  levels run in one column and merge, so `render.py` lets only one of
  them through: name the others in the prose.
- Short labels, in the language of the response; Cyrillic is laid out
  correctly. Short edge labels too, in `graph` and `sequenceDiagram`
  alike: a long one runs past the arrow. Put the detail into the node,
  or into the prose around the diagram.
- Add `--ascii` only when the user asks for plain ASCII.
- One diagram serves one point of the answer; the prose around it says
  what to look at, and does not repeat the picture.

## Options

`render.py` runs `mermaid-ascii -f - -p 0 -x 4 -y 2 --max-width W`, W
being the width of the terminal Claude Code runs in, less 4 for the
indent of the response, or 100 when there is none. Arguments given to
`render.py` are added after these and override them, e.g.
`--max-width 120` or `--ascii`. `--max-width auto` fails here: it needs
stdout to be a terminal, and the Bash tool gives its commands none.

In a `graph`, `render.py` turns the spaces inside edge labels into
U+2003 EM SPACE, since mermaid-ascii otherwise cuts a label with the
edge line: write labels with plain spaces, never U+2003 yourself.

## Syntax

Checked against the installed mermaid-ascii on Dec 8 and 9, 2026;
anything not listed here is unverified, render it and look before using
it.

### `graph` / `flowchart`

- Direction `TD` (also `TB`) or `LR`; `RL` is drawn as `LR`, `BT` as
  `TD`.
- Nodes `A`, `A[label]`, `A["label, with (punctuation)"]`. `(round)`,
  `{diamond}` and `((circle))` are drawn as rectangles too; `[/para/]`
  keeps the slashes as text. `<br>` breaks a label and adds an empty
  line, so use it only where a node really needs two lines.
- Edges `-->`, `---` (no arrowhead), `-.->` (dotted), `==>` (thick),
  `<-->`; a label as `A -->|text| B`; chains `A --> B --> C`; fan-in
  `A & B --> C`; self-loops `A --> A`, though the loop can cut a short
  label (`render.py` then exits with 4).
- `%%` comment lines.
- `render.py` rejects `subgraph`, the styling lines `class`, `classDef`,
  `style`, `linkStyle` and `click`, and the edge label forms
  `A -- text --> B`, `A -. text .-> B` and `A == text ==> B`.

### `sequenceDiagram`

- `participant X as Name`, `actor X` (drawn as a box).
- Messages `->>` (solid), `-->>` (dotted reply), `-x` (lost message),
  self-messages `A->>A: text`.
- `Note over A,B: text`, `loop label ... end`,
  `alt label ... else label ... end`.

Each participant adds a column of about 15 characters, so six of them
already fill a 100-column terminal: keep the participants to the ones
the answer is about, and shorten long names in `as` (for functions,
drop the common prefix and say so in the prose). Example, with short
ids, one-word messages, replies dotted and the branch in `alt`:

```bash
<skill-dir>/render.py <<'EOF'
sequenceDiagram
  participant C as Client
  participant S as Server
  participant D as DB
  C->>S: login
  S->>D: query
  D-->>S: user
  alt valid
    S-->>C: token
  else invalid
    S-->>C: 401
  end
EOF
```

### `erDiagram`

- Relationships `A ||--o{ B : places`. Ends: `||` exactly one, `|o`
  (`o|`) zero or one, `|{` (`}|`) one or more, `o{` (`}o`) zero or more;
  the words `only one`, `zero or one`, `one or more`, `zero or many` work
  too (`A one or more -- only one B : x`). `--` is drawn solid
  (identifying), `..` dotted.
- The label follows the colon, quoted when it has spaces
  (`: "is in"`); `: ""` leaves it out. Self-relationships
  (`EMPLOYEE ||--o{ EMPLOYEE : manages`) work.
- Attribute blocks are drawn as a table under the name:

  ```
  CUSTOMER {
    string email PK "login"
    int age
  }
  ```

  Keys `PK`, `FK`, `UK`, and a quoted comment, are optional.
- A name with spaces or in Cyrillic: quote it (`"Покупатель"`), or
  declare an alias on a line of its own (`p["Покупатель"]`) and write
  `p` in the relationships. `render.py` rejects an alias inside a
  relationship, which would be drawn with its brackets.
- An entity on a line of its own is drawn without relationships.
  `direction`, `style` and `classDef` lines are skipped.
- An invalid line exits with 1 and names the line.

Entities are laid out in rows of up to three, in the order they first
appear, and the relationships are routed around them. A chain of four
entities stays readable; once an entity has two or three
relationships, the lines cross (`┼`) and the ends are hard to tell
apart. Keep to about four entities, and split a larger schema.
`--max-width` does not shrink an `erDiagram` (nor a `sequenceDiagram`);
`render.py` warns when it is wider than the terminal.

### Other types

Any other type, such as `stateDiagram-v2` or `classDiagram`, exits
with 1: draw such content as a `graph`.

## Source and drawing

`render.py` keeps the source (`.mmd`) and the drawing (`.txt`) of each
diagram that passed its checks in
`${XDG_CACHE_HOME:-~/.cache}/ascii-diagram/<session>/`, the last 50 per
session, and prints the source's path as `source:`. When the user wants
to change a diagram, give them that path; when they hand back an edited
source, render it as it is.

## When mermaid-ascii is missing

If `render.py` reports `mermaid-ascii: command not found`, say so and
give the install command
`go install github.com/AlexanderGrooff/mermaid-ascii@latest`; do not draw
the diagram by hand instead.

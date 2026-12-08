---
name: ascii-diagram
description: Draw a diagram in the response as text, rendered from Mermaid by the mermaid-ascii CLI. Use when a part of the answer is a flow, a call sequence, a state machine, module or service dependencies, or a request path that boxes and arrows show better than prose; also when the user asks for a diagram, a scheme or a picture of how something works, or invokes /ascii-diagram. Not for tables, plain lists or directory trees.
---

# ASCII diagram

Layout by hand drifts: boxes misalign and arrows miss them. Write the
diagram in Mermaid and let `mermaid-ascii` lay it out, then put its output
into the response unchanged.

## Steps

1. Write the diagram in Mermaid, using only the syntax listed under
   "Supported syntax" below.
2. Render it with `render.sh` from this skill's directory (the base
   directory shown when the skill loads), passing the source on stdin
   with a quoted heredoc:

   ```bash
   <skill-dir>/render.sh <<'EOF'
   graph TD
     A[Request] -->|valid token| B[Response]
     A -->|expired| C[401]
   EOF
   ```

   The script runs `mermaid-ascii -f - -p 0 -x 4 -y 2`; arguments given
   to it are added after these, e.g. `--max-width auto`. In a `graph`
   it first turns the spaces inside edge labels (`-->|...|`) into
   U+2003 EM SPACE: mermaid-ascii draws the edge line over ASCII spaces
   and cuts a label centred on it (`valid│token`). So write labels with
   plain spaces, and never type U+2003 or an escape for it yourself.
3. Check the drawing against the source: every node and edge is there,
   no Mermaid syntax shows up as a node label, and no label runs over a
   line. The tool exits with 0 on unsupported input and draws the bad
   text as a node, so the exit code proves nothing. On a bad result fix
   the source and render again.
4. Copy the output into the response in a ```` ```text ```` block,
   character for character. Do not realign, shorten or translate it;
   to change the picture, change the source and render again.

## Form

- Prefer `graph TD`; `LR` outgrows the terminal width quickly. When a
  graph is wide anyway, add `--max-width auto`.
- At most about 12 nodes; split a larger picture into several, or keep
  only the part the answer is about.
- Keep the graph a tree: one parent per node, at most two levels of
  branching. Deeper branching, or an edge from one branch into another
  branch's column, breaks the layout: labels land across lines, arrows
  enter boxes from the side, a line runs through a label. Neither
  shorter labels nor `LR` fix that; draw the same content as a chain,
  or split it into two diagrams.
- Short labels, in the language of the response. Cyrillic is laid out
  correctly.
- Short edge labels, in `graph` and in `sequenceDiagram` alike: a long
  one is drawn across the edge line or past the arrow. Put the detail
  into the node, or into the prose around the diagram.
- Add `--ascii` only when the user asks for plain ASCII.
- One diagram serves one point of the answer; the prose around it says
  what to look at, and does not repeat the picture.

## Options

`render.sh` sets `-f -`, `-p 0`, `-x 4` and `-y 2`; pass others after it.

| Flag | Meaning |
|---|---|
| `-f -` | read the source from stdin (`-f FILE` reads a file) |
| `-p N` | padding between text and border, default 1 |
| `-x N`, `-y N` | horizontal and vertical space between nodes, default 5 |
| `--max-width N\|auto` | maximum width in terminal columns |
| `-a`, `--ascii` | plain ASCII instead of box-drawing characters |

## Supported syntax

Checked against the installed mermaid-ascii on Dec 8, 2026; anything not
listed here is unverified, render it and look before using it.

### `graph` / `flowchart`

Works:

- `graph TD` (also `TB`) and `graph LR`; `flowchart` is the same.
- Nodes `A`, `A[label]`, `A["label, with (punctuation)"]`; `<br>` in a
  label breaks the line, and also adds an empty line between the two,
  so each such node grows by two lines. In a long chain keep labels on
  one line, and use `<br>` only where a node really needs a second
  line.
- Edges `A --> B`, `A --- B` (no arrowhead), `A -->|label| B`,
  `A -.-> B` (dotted: `┄`, `┆`), `A ==> B` (thick: `━`, `┃`); chains
  `A --> B --> C`, also mixed: `A --- B --> C`; fan-in `A & B --> C`;
  self-loops `A --> A`.
- `%%` comment lines.

Drawn differently from Mermaid:

- Every shape is a rectangle: `(round)`, `{diamond}` and `((circle))`
  lose their brackets, `[/para/]` keeps the slashes as text.
- With `-y 1` a vertical edge has no room for its line, only the arrow
  head `▼` is drawn, so dotted and thick edges look plain.
- `graph RL` is drawn as `LR` and `graph BT` as `TD`.

Do not use:

- `A -- text --> B`, Mermaid's other edge label form: it is not parsed
  as a label, `A -- text` becomes the label of node A. Use
  `A -->|text| B`.
- `class`, `style`, `linkStyle` lines: drawn as junk nodes.
- `subgraph`: the layout breaks, nodes overlap the group border.
- `-y 1`: a self-loop `A --> A` then makes the tool panic (exit 2). With
  `-y 2` or more it is drawn fine, so keep `-y` at 2 or above.

### `sequenceDiagram`

Works:

- `participant X as Name`, `actor X` (drawn as a box).
- Messages `->>` (solid), `-->>` (dotted reply), `-x` (lost message),
  self-messages `A->>A: text`.
- `Note over A,B: text`, `loop label ... end`,
  `alt label ... else label ... end`.

Example: short ids with `as` names, one-word messages, replies dotted,
the branch in `alt`:

```bash
<skill-dir>/render.sh <<'EOF'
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

Each participant adds a column of about 15 characters, so six of them
already fill a 100-column terminal: keep the participants to the ones
the answer is about, and shorten long names in `as` (for functions,
drop the common prefix and say so in the prose).

## When mermaid-ascii is missing

If `render.sh` reports `mermaid-ascii: command not found`, say so and
give the install command
`go install github.com/AlexanderGrooff/mermaid-ascii@latest`; do not draw
the diagram by hand instead.

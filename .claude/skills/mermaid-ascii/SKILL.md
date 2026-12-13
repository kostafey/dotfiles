---
name: mermaid-ascii
description: Draw a graph whose point is in its edges, or database tables, in the response as text, rendered by the mermaid-ascii CLI (a fork with Graph::Easy's layout) - the graph written in Graph::Easy's notation or in Graphviz DOT, the tables as a Mermaid erDiagram. Use when a part of the answer is a state machine, module or service dependencies, a flow with cycles or back edges, or a database schema with its relations, that boxes and arrows show better than prose; also when the user asks for a state diagram, a dependency graph, an ER diagram or a Mermaid sequence diagram, or invokes /mermaid-ascii. Architecture and documentation diagrams and other call sequences go to the hand-drawn skill. Not for a table of values, plain lists or directory trees.
---

# Diagrams with mermaid-ascii

A graph whose point is in its edges is where a hand layout fails: a back
edge routed around the boxes, a cycle, lines crossing between branches;
and boxes of tables drift by hand. Write the diagram as a source, let
`render.py` lay it out with `mermaid-ascii` and report what it found,
then put its output into the response unchanged.

`mermaid-ascii` here is a fork whose `easy` layout is translated from
Perl's Graph::Easy: it places nodes and routes edges itself, checks its
own drawing, and never drops an edge or a label without saying so.

- A state machine, dependencies, a flow: a graph, in one of two
  notations (see "Choosing the notation"):
  - **Graph::Easy's notation**, where a node is its text and an edge
    carries its label inline, `[ Idle ] -- start --> [ Running ]`: the
    shorter source for a state machine or a flow;
  - **Graphviz DOT**, within the subset under "DOT as mermaid-ascii
    draws it": short ids with long labels, and placement hints.
- Database tables and their relations: a Mermaid **`erDiagram`**.
- A Mermaid **`sequenceDiagram`** only when the user asks for one: a call
  sequence otherwise goes to the hand-drawn skill, which keeps it
  compact and can note along the lifelines.

## Steps

1. Write the source.
2. Render it with `render.py` from this skill's directory (the base
   directory shown when the skill loads), passing the source on stdin
   with a quoted heredoc:

   ```bash
   <skill-dir>/render.py <<'EOF'
   digraph {
     req -> resp [label="valid token"];
     req -> e401 [label="expired"];
     req [label="Request"]; resp [label="Response"]; e401 [label="401"];
   }
   EOF
   ```

3. Act on the exit code; stderr says what is wrong, one line each:
   `severity: code: line N: message (fixes: ...)`. A fix names a change
   to the source that is expected to help.
   - `0`: the drawing is on stdout. The lines on stderr are not part of
     it: `source:` (see "Source and drawing"), `info:` (an attribute
     that is ignored, a step taken to fit the width), `warning:`.
     After `warning: hint-ignored`, the placement asked for could not be
     kept: change or drop the hint. After `warning: width`, the drawing
     does not fit even folded: shorten the labels, move edge labels into
     the prose, or split the diagram, unless it cannot be helped.
   - `1`: the source cannot be read. The message names the line and
     what to write instead.
   - `3`: rejected before rendering: an empty graph, a diagram type not
     drawn here, an alias inside an erDiagram relationship. Change the
     source as the message says.
   - `4`: the drawing is incomplete, printed for diagnosis only. In a
     graph an edge found no way (`edge-unroutable`), a label no place
     (`label-unplaced`), or the layout ran out of time (`timeout`); do
     what the fixes say: `drop-edge-label:A->B`, `remove-self-loop:A`,
     `split-diagram`. Name what you dropped in the prose. In an
     erDiagram or a sequenceDiagram, a text of the source is missing or
     cut by a line: shorter labels, fewer entities or participants, or
     two diagrams. Rendering the same source again never helps: the
     layout is deterministic.
   - `2`: a fault of mermaid-ascii (an internal error, or its checker
     found the drawing wrong): simplify the diagram or split it.
4. Copy the drawing into the response in a ```` ```text ```` block,
   character for character. Do not realign, shorten or translate it;
   to change the picture, change the source and render again. A Stop
   hook compares the copy with the saved drawing and asks for the
   diagram again when they differ.

## Form

- At most about 15 nodes; split a larger picture into several, or keep
  only the part the answer is about.
- Draw the structure as it is, with no need to bend it into a tree: the
  layout routes cycles with several edges going back up, branching three
  levels deep and more, fan-in, a diamond, parallel edges, clusters with
  edges in and out, and edges crossing between branches (`┼`). Only a
  dense graph, the more so with labelled self-loops, can lose an edge or
  a label (exit 4).
- The layout decides where a node goes: of `a -> {b c}` one child may
  land below `a` and the other beside it. When the point needs two nodes
  side by side, say so with `{ rank=same; b; c }` (see "Placement
  hints"); otherwise let the edges carry the meaning, and do not refer
  to "the box on the left".
- Several sources, nodes no edge goes into (the inputs of a pipeline,
  two clients of one service), start on the first rank by themselves,
  top to bottom and left to right, in an order the layout picks. When
  the order matters, write it: `{ rank=same; a; b }` in DOT keeps the
  order written, `[ a ], [ b ] { rank: same; }` keeps none. Bottom to
  top (`flow: north`, `rankdir=BT`), the sources may end up on different
  rows: put them on one rank the same way. Parts of a graph that share
  no edge are drawn one under the other.
- Two edges between the same two nodes, one each way, in one style:
  write one edge with both labels, the way there first,
  `[ a ] <-- send / ack --> [ b ]` or `a -> b [dir=both, label="send / ack"]`.
  One edge fewer keeps the layout straighter, and one label reads better
  than two side by side. Keep two edges when their styles differ (one
  dashed), or when only one has a label.
- No common end that many branches lead to (`done`, `ok`, `placed`):
  with five or six edges into one node, the box grows wide to take them
  and the edges go round the whole drawing to reach it. Let the last
  step of each branch be its end, and say in the prose what the ends
  have in common.
- In DOT, leave `rankdir` out: top to bottom is the default and fits the
  terminal. In Graph::Easy's notation the default is left to right
  (`flow: east`), which suits a chain of three or four nodes; for a
  longer one, or long labels, start with `graph { flow: south; }`. A
  side-by-side chain that is too wide is laid out top to bottom anyway,
  with an `info: width-step`.
- In DOT, short ids with the text in `label`; in Graph::Easy's notation
  the text is the name. Short labels, in the language of the response.
  Cyrillic is laid out correctly, in ids, names and labels alike.
- Short edge labels: put the detail into the node, or into the prose
  around the diagram. A long label on a horizontal edge widens
  everything around it.
- Add `--ascii` only when the user asks for plain ASCII.
- One diagram serves one point of the answer; the prose around it says
  what to look at, and does not repeat the picture.

## Options

`render.py` runs `mermaid-ascii -f - --diagnostics json --max-width W`,
for a graph with `--layout easy --verify --partial --from SYNTAX` (the
syntax told by the first line: `graph-easy` for `[`, `(`, a class
selector such as `node {`, or `graph {` holding `name: value`; `dot`
for `digraph`, `strict` and other `graph {`; `mermaid` for `graph TD`
and `flowchart`), for an erDiagram or a sequenceDiagram with `-p 0 -x 4
-y 2`. Arguments given to `render.py`
are added after these and override them, e.g. `--ascii`. W is the width
of the terminal Claude Code runs in less 4 for the indent of the
response, or 100 when there is none; `--max-width N` sets W. A graph is
fitted to W where it can be: smaller spacing, node labels wrapped at
spaces, then top to bottom instead of left to right. An erDiagram or a
sequenceDiagram does not shrink: `render.py` warns when it is wider.

## DOT as mermaid-ascii draws it

Checked against the fork on Dec 13, 2026; anything not listed here is
unverified, render it and look before using it.

### Drawn

- `digraph` and `graph` (`--`), with an optional name and `strict` (a
  repeated edge is drawn once); chains `a -> b -> c`; `a -> {b c}` and
  `{a b} -> c`; statements ended by `;` or a new line.
- Ids bare, numeric or quoted; quoted labels need no escaping beyond
  DOT's own `\"`. `\n`, `\l` and `\r` break the line, in node and edge
  labels; `\N` is the node's id, `\G` the graph's name, `\E` the edge
  (`a->b`), `\T` and `\H` its ends. A node with `label=""` shows its id.
- `rankdir`: `TB` (the default), `LR`, `BT`, `RL`.
- Every node is a box, whatever its `shape`.
- Edges: `style=dashed` and `dotted` (`┄`, `┆`), `bold` or `penwidth`
  above 1 (`━`, `┃`); `dir=both`, `back`, `none`; `arrowhead=none`;
  `arrowhead=dot` or `odot` (`●`), `tee` (`✕`); any other head is an
  arrow (`►`).
- `subgraph cluster_x { label="Backend"; ... }` draws a frame with the
  label on its top line, holding exactly its nodes; without a label, a
  frame without a title. Clusters nest. A node belongs to the cluster it
  is mentioned in, also by an edge. A subgraph whose name does not start
  with `cluster`, or an anonymous `{ ... }`, draws no frame.
- `label` on the graph itself is drawn as a title above it.
- `//` and `/* */` comments, and `#` first on a line; `node [...]`,
  `edge [...]` and `graph [...]` defaults.

### Placement hints

- `{ rank=same; a; b; c }` puts the nodes on one rank, in the order they
  are written; `rank=min` (`source`) on the first rank, `rank=max`
  (`sink`) on the last. It works in an anonymous subgraph, a named one
  or a cluster.
- `a -> b [style=invis]`: the edge counts for placement and is not
  drawn; between two nodes of one `rank=same` set it puts them side by
  side.
- `a -> b [constraint=false]`: the edge takes no part in ranking, and is
  drawn. Give it to an edge that goes back up, such as a result fed back
  to an input: otherwise it ranks its head below its tail and drags an
  input to the bottom.
- A hint that cannot be kept is a `warning: hint-ignored` with its line;
  the drawing is made without it.

### Ignored

Colours, fonts, fills, sizes and spacing (`color`, `fillcolor`,
`fontname`, `fontsize`, `style=filled`, `splines`, `nodesep`, `ranksep`),
`weight`, a node's `style`, `shape=point` and `plaintext` (drawn as
boxes), and every other attribute not listed above: each name once, as
an `info: ignored-attribute`, never drawn as text.

### Not read (exit 1)

Each with a fix on stderr:

- HTML labels, `label=<...>`: write a quoted label, `\n` for a break.
- Ports, `a:p -> b` and `a:n`: name the node alone.
- `shape=record` with fields (`|`, `{ }`): write the fields as label
  lines, or as separate nodes.
- `--` in a `digraph`, `->` in a `graph`; unclosed braces, brackets,
  quotes or comments.

## Graph::Easy's notation as mermaid-ascii reads it

Checked against the fork on Dec 13, 2026, which reads this notation as
Graph::Easy 0.76 does (compared file by file with Graph::Easy's own
reading of its test files).

### Drawn

- A node is `[ text ]`: its name is its label, so a node mentioned again
  is the same node. Blanks around the text do not count; `\n` breaks the
  line; `[ a ] { label: Other text; }` shows other text.
- Edges: `-->` (or `->`) solid, `==>` bold (`━`), `..>`, `- >`, `~~>` and
  `.->` dotted (`┄`), `<-->` both ways, `--` without heads.
- A label goes between the same pattern on both sides, with blanks:
  `-- text -->`, `== text ==>`, `.. text ..>`. A `label` in the edge's
  attributes is over it.
- Chains `[ a ] --> [ b ] --> [ c ]`; lists: `[ a ], [ b ] --> [ c ]`
  is an edge from each, `[ a ] --> [ b ], [ c ]` one to each. A line
  that starts with an edge goes on from the last node of the one
  before.
- Edge attributes stand between the edge and its node:
  `[ a ] -> { style: dashed; } [ b ]`. `style`: `dotted`, `dashed`,
  `dot-dash`, `wave` (dotted), `bold`, `broad`, `wide`, `double` (bold),
  `invisible`; `arrowstyle: none` (no heads); `arrowshape: dot` (`●`) or
  `x` (`✕`); `label`.
- Groups: `( Backend [ api ] --> [ worker ] )` draws a frame titled
  Backend holding exactly its nodes; groups nest; `( [ a ] [ b ] )` is a
  frame without a title; `( G ... ) { label: Other; }` retitles it. A
  node mentioned in a group is in it; mentioned in two, it is in the
  last.
- The graph: `graph { flow: south; label: Title; }`. `flow` is `east`
  (the default, left to right), `south`, `west` or `north` (also
  `right`, `down`, `left`, `up`); the label is a title above.
- Classes: `node { ... }`, `edge { ... }`, `group { ... }` for every one
  of a kind; `edge.async { style: dashed; }` for an edge with
  `{ class: async; }`, `.async` for any kind.
- `#` starts a comment, to the end of the line. A backslash escapes `[`,
  `]`, `{`, `}`, `(`, `)`, `|` and `#` in a name: `[ char\[\] ]`.

### Placement hints

- `rank: same` on a list puts its nodes on one rank, in no set order:
  `[ a ], [ b ] { rank: same; }`; nodes with one number, `{ rank: 2; }`,
  share a rank too. When the order matters, write the graph in DOT,
  whose `rank=same` keeps the order written.
- `{ style: invisible; }`: the edge counts for placement and is not
  drawn.
- There is no `constraint=false` and no side-by-side pair: when a back
  edge drags a node out of place, or two nodes must stand side by side,
  write the graph in DOT.

### Ignored

`origin` and `offset` (a node placed by hand), `start` and `end` (the
side an edge leaves from), a `flow` on a node or an edge, shapes,
colours, borders, fonts: each name once, as an
`info: ignored-attribute`. An anonymous node `[ ]` is an empty box, with
an `info: anonymous-node`.

### Not read (exit 1)

Each with a fix on stderr:

- A node of several cells, `[ a | b ]`: write separate nodes, or `\|` for
  a bar in the name.
- An edge to or from a group, `( G ... ) --> [ x ]`: draw it to or from a
  node in the group.
- An edge written otherwise, such as `--x-->` or a label without blanks:
  `-- x -->`.
- An unclosed `[` or `{`, a `)` that closes no group, an attribute
  without a colon.

### Choosing the notation

- Graph::Easy's notation when the nodes are their text and the edges
  carry short labels: a state machine, a flow, a pipeline. A labelled
  transition is one line, with no declarations.
- DOT when the ids are short and the labels long, when the placement
  needs `constraint=false` or two nodes side by side, or when the user
  gives DOT.
- Either draws the same: groups are clusters, `rank: same` is
  `rank=same`, edge styles and heads match.

## Mermaid

Checked against mermaid-ascii on Dec 8 and 9, 2026, whose rendering of
these two types the fork keeps unchanged.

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

Entities are laid out in rows of up to three, in the order they first
appear, and the relationships are routed around them. A chain of four
entities stays readable; once an entity has two or three
relationships, the lines cross (`┼`) and the ends are hard to tell
apart. Keep to about four entities, and split a larger schema.

### `sequenceDiagram`

- `participant X as Name`, `actor X` (drawn as a box).
- Messages `->>` (solid), `-->>` (dotted reply), `-x` (lost message),
  self-messages `A->>A: text`.
- `Note over A,B: text`, `loop label ... end`,
  `alt label ... else label ... end`.

Each participant adds a column of about 15 characters, so six of them
already fill a 100-column terminal: keep the participants to the ones
the answer is about, and shorten long names in `as`. Short messages: a
long one runs past the arrow.

### Other types

`render.py` rejects `stateDiagram-v2`, `classDiagram` and any other type
(exit 3): write a state machine or a dependency graph as a graph, in
Graph::Easy's notation or in DOT. A Mermaid `graph`/`flowchart` given by
the user is drawn by the same layout; write new graphs in Graph::Easy's
notation or in DOT.

## Examples

A state machine in Graph::Easy's notation, with every transition back
drawn where it belongs:

```bash
<skill-dir>/render.py <<'EOF'
[ Idle ] -- start --> [ Running ] -- pause --> [ Paused ]
[ Paused ] -- resume --> [ Running ] -- stop --> [ Idle ]
EOF
```

The same in DOT:

```bash
<skill-dir>/render.py <<'EOF'
digraph {
  Idle -> Running [label="start"];
  Running -> Paused [label="pause"];
  Paused -> Running [label="resume"];
  Running -> Idle [label="stop"];
}
EOF
```

A flow top to bottom, with a group, in Graph::Easy's notation:

```bash
<skill-dir>/render.py <<'EOF'
graph { flow: south; }
[ Новый ] -- оплата --> [ Оплачен ] == отгрузка ==> [ Отправлен ]
[ Оплачен ] .. отмена ..> [ Отменён ]
( Склад [ Отправлен ] --> [ Доставлен ] )
EOF
```

A cluster, with edges into it and out of it:

```bash
<skill-dir>/render.py <<'EOF'
digraph {
  subgraph cluster_back { label="Backend"; api -> worker; }
  browser -> api;
  worker -> db [style=dashed, label="async"];
}
EOF
```

Dependencies, edges crossing:

```bash
<skill-dir>/render.py <<'EOF'
digraph {
  app -> {api ui config};
  api -> {db auth config};
  ui -> {auth config};
  auth -> db;
  db -> config;
}
EOF
```

A retry loop whose log stands beside the check it reports on:

```bash
<skill-dir>/render.py <<'EOF'
digraph {
  start -> parse -> check -> done;
  start -> log;
  check -> retry [label="bad"];
  retry -> parse;
  { rank=same; check; log }
}
EOF
```

Tables:

```bash
<skill-dir>/render.py <<'EOF'
erDiagram
  CUSTOMER ||--o{ ORDER : places
  ORDER ||--|{ LINE_ITEM : contains
  CUSTOMER {
    string email PK
  }
EOF
```

## Source and drawing

`render.py` keeps the source (`.ge`, `.dot` or `.mmd`) and the drawing
(`.txt`) of each diagram it drew in
`${XDG_CACHE_HOME:-~/.cache}/mermaid-ascii/<session>/`, the last 50 per
session, and prints the source's path as `source:`, followed by
`drawn by` and the version of the mermaid-ascii that drew it, as
`mermaid-ascii --version` prints it. When the user wants
to change a diagram, give them that path; when they hand back an edited
source, render it as it is.

## When mermaid-ascii is missing

If `render.py` reports `mermaid-ascii: command not found` (exit 127),
that the installed one is upstream's (`unknown flag: --diagnostics`), or
that it is older than Graph::Easy's notation, say so and give the
install command of the fork; do not draw the diagram by
hand instead. Every push to the fork's `gridlayout` branch is built into
the release `gridlayout-latest`, so this fetches its current binary into
`~/.local/bin`, which must be on `PATH`:

```bash
curl -sSL "https://github.com/kostafey/mermaid-ascii/releases/download/gridlayout-latest/mermaid-ascii_$(uname)_$(uname -m).tar.gz" | tar xz -C ~/.local/bin mermaid-ascii
```

On 64-bit ARM Linux, where `uname -m` says `aarch64`, the archive is
`..._Linux_arm64.tar.gz`. On Windows, the binary is in
`mermaid-ascii_Windows_x86_64.zip` of the same release
(https://github.com/kostafey/mermaid-ascii/releases/tag/gridlayout-latest).
Without a download, build it with Go 1.21 or later:
`git clone -b gridlayout https://github.com/kostafey/mermaid-ascii && cd mermaid-ascii && go install .`
(`go install ...@latest` does not work for the fork).

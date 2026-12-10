---
name: graph-easy
description: Draw a graph whose point is in its edges in the response as text: write it in Graphviz DOT and have the graph-easy CLI (Perl Graph::Easy) lay it out as Unicode box art. Use when a part of the answer is a state machine, module or service dependencies, or a flow with cycles or back edges that boxes and arrows show better than prose; also when the user asks for a state diagram or a dependency graph, or invokes /graph-easy. Architecture and documentation diagrams and call sequences go to the hand-drawn skill, database tables to the mermaid-ascii skill. Not for tables, plain lists or directory trees.
---

# Graph::Easy diagram from DOT

A graph whose point is in its edges is where a hand layout fails: a
back edge routed around the boxes, a cycle, lines crossing between
branches. Write the graph in Graphviz DOT, let `render.py` lay it out
with `graph-easy` and check the result, then put its output into the
response unchanged.

graph-easy reads DOT into a model of its own and lays it out itself, not
with Graphviz. So only part of DOT reaches the picture: write the DOT
you know, within the limits under "DOT as graph-easy draws it".

## Steps

1. Write the graph in DOT.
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

3. Act on the exit code; stderr says what is wrong.
   - `0`: the drawing is on stdout. The lines on stderr are not part of
     it: `source:` (see "Source and drawing"), `lint:` warnings,
     graph-easy's own warnings, and `warning:` about the width. `Warning:
     Ignoring unknown attribute 'penwidth'` is no problem. After a
     `lint:` warning, change the source as it says and render again.
     The width `warning:` means the drawing does not fit: shorten the
     labels, move edge labels into the prose, drop `rankdir=LR`, or
     split the diagram, unless it cannot be helped.
   - `3`: rejected before rendering. Change the source as the message
     says.
   - `4`: the drawing lost a node label, an edge label or a whole edge.
     It is printed for diagnosis only. graph-easy does that in a dense
     layout, mostly next to a self-loop: drop the self-loop, or else
     another edge, and name it in the prose; or split the graph.
     Writing the statements in another order seldom helps, and
     rendering the same source again never does: `render.py` fixes the
     layout, which would otherwise vary from run to run.
   - `1`: graph-easy could not read the source. It quotes the part it
     could not read (`... not recognized by
     Graph::Easy::Parser::Graphviz`, `Expected '}'`), and `render.py`
     names the line before that. `2`: graph-easy gave up on the layout
     (`layout did not finish in time`) or crashed: simplify the graph or
     split it.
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
  levels deep and more, fan-in, a diamond, parallel edges, and edges
  crossing between branches (`┼`). Only a dense graph, the more so with
  self-loops, can lose an edge or a label (exit 4).
- graph-easy decides where a node goes: of `a -> {b c}` one child may
  land below `a` and the other beside it, and `rank=same`, `weight` or
  `constraint` change nothing. Only the edges carry meaning, so the
  prose does not refer to "the box on the left".
- Leave `rankdir` out: top to bottom is the default and fits the
  terminal. `rankdir=LR` puts a chain side by side, and seven short
  nodes already take 110 columns.
- Short ids, with the text in `label`; short labels, in the language of
  the response. Cyrillic is laid out correctly, in ids and labels alike.
- Short edge labels: put the detail into the node, or into the prose
  around the diagram.
- Add `--ascii` only when the user asks for plain ASCII.
- One diagram serves one point of the answer; the prose around it says
  what to look at, and does not repeat the picture.

## Options

`render.py` runs `graph-easy --from=graphviz --as=boxart --timeout=30`.
Arguments given to `render.py` are added after these and override them;
`--ascii` is passed as `--as=ascii`. graph-easy has no option for the
width of the drawing, so `render.py` warns when it is wider than W, the
width of the terminal Claude Code runs in less 4 for the indent of the
response, or 100 when there is none; `--max-width N` sets W.

## DOT as graph-easy draws it

Checked against Graph::Easy 0.76 on Dec 9, 2026; anything not listed
here is unverified, render it and look before using it.

### Drawn

- `digraph` and `graph` (`--`); chains `a -> b -> c`; `a -> {b c}`.
- Quoted labels need no escaping beyond DOT's own `\"`: `#`, `[ ]`,
  `{ }`, `|`, `->` and `;` are drawn as written. `\n`, `\l` and `\r`
  break the line, in node and edge labels; `\N` is the node's id, `\E`
  the edge (`a->b`), `\T` and `\H` its ends. A node with `label=""`
  shows its id.
- `rankdir`: `TB` (the default), `LR`, `BT`, `RL`.
- Every shape is a rectangle, the default `ellipse` too, except:
  `style=rounded` (rounded corners), `shape=plaintext` (no border),
  `shape=point` (`★`), and `shape=record`, whose `|` splits the node into
  cells side by side, with ports (`a:left -> b`). Only a record has
  ports: on any other node `render.py` rejects them, and the compass
  points (`a:n`) too.
- Edges: `style=dashed` (`╴╴▶`), `dotted` (`··▶`), `bold` (`┃`, `━`);
  `dir=both`, `dir=none`; `arrowhead=none`, `empty` (`▽`), `vee` and
  `dot` (both an open `<`). Arrowheads are filled (`▼`, `▶`) by default.
- `subgraph cluster_x { label="Backend"; ... }` draws a dashed frame
  with the label as its title, or with its name when it has no label. A
  named subgraph without the `cluster_` prefix gets a frame too; an
  anonymous `{ ... }` gets none. Write the title as `label="..."` in the
  subgraph: `graph [label="..."]` there would title the whole graph, and
  `render.py` rejects it.
- `label` on the graph itself is drawn as a title above it.
- `//` and `/* */` comments, and `#` first on a line; `node [...]` and
  `edge [...]` defaults.

### Ignored

- Colours, fonts, fills, sizes and spacing: `color`, `fillcolor`,
  `fontcolor`, `fontname`, `fontsize`, `style=filled`, `splines`,
  `nodesep`, `ranksep`. Most go without a word; some, such as `penwidth`,
  `xlabel`, `headlabel` and `taillabel`, print an `Ignoring unknown
  attribute` warning.
- Layout hints: `rank=same`, `weight`, `constraint=false`; `render.py`
  warns about them.
- `strict`: a repeated edge is drawn twice, and `render.py` warns.

### Do not use

`render.py` rejects these (exit 3):

- HTML labels, `label=<...>`: graph-easy fails on inline tags such as
  `<b>` or `<br/>`, and what does parse loses its markup. Write quoted
  labels.
- `style=invis` on a node: the node is hidden, and edges to it point at
  nothing. (An invisible edge is hidden properly.)
- `{ }` in a record label, which turns the fields in DOT: graph-easy
  draws the braces as text and breaks the box.

`shape=Mrecord` exits with 1 (`not a valid shape`): write
`shape=record`.

### Not supported

Sequence diagrams, with participants and lifelines: draw them with the
hand-drawn skill. Tables with their relations: with the mermaid-ascii
skill.

## Examples

A state machine, with every transition back up drawn where it belongs:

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

A cluster, with edges into it from outside:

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

## Source and drawing

`render.py` keeps the source (`.dot`) and the drawing (`.txt`) of each
graph that passed its checks in
`${XDG_CACHE_HOME:-~/.cache}/graph-easy/<session>/`, the last 50 per
session, and prints the source's path as `source:`. When the user wants
to change a diagram, give them that path; when they hand back an edited
source, render it as it is.

## When graph-easy is missing

If `render.py` reports `graph-easy: command not found`, say so and give
the install command `cpanm Graph::Easy` (or `cpan Graph::Easy`); do not
draw the diagram by hand instead.

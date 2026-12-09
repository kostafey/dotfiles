---
name: graph-easy
description: Draw a diagram in the response as text: write it in Graphviz DOT and have the graph-easy CLI (Perl Graph::Easy) lay it out as Unicode box art. Use when the user invokes /graph-easy or asks for a Graph::Easy or DOT diagram; otherwise the ascii-diagram skill is the default. It routes cycles, deep branching, crossing edges and clusters, but draws no sequence diagrams.
---

# Graph::Easy diagram from DOT

Layout by hand drifts: boxes misalign and arrows miss them. Write the
graph in Graphviz DOT and let `graph-easy` lay it out, then put its
output into the response unchanged.

graph-easy reads DOT into a model of its own and lays it out itself, not
with Graphviz. So only part of DOT reaches the picture: write the DOT
you know, within the limits under "DOT as graph-easy draws it".

## Steps

1. Write the graph in DOT.
2. Render it with `render.sh` from this skill's directory (the base
   directory shown when the skill loads), passing the source on stdin
   with a quoted heredoc:

   ```bash
   <skill-dir>/render.sh <<'EOF'
   digraph {
     req -> resp [label="valid token"];
     req -> e401 [label="expired"];
     req [label="Request"]; resp [label="Response"]; e401 [label="401"];
   }
   EOF
   ```

   The script runs `graph-easy --from=graphviz --as=boxart --timeout=30`;
   arguments given to it are added after these and override them.
3. A syntax error exits with 255 and quotes the part it could not read
   (`... not recognized by Graph::Easy::Parser::Graphviz`, `Expected
   '}'`). Fix the source and render again. On exit 0 check the drawing
   against the source anyway: every node and edge is there, and each
   label sits by its edge.

   Lines before the drawing are not part of it and do not go into the
   response. `Warning: Ignoring unknown attribute 'penwidth'` is no
   problem. `warning: the drawing is N columns wide, the terminal W`
   means it does not fit: shorten the labels, move edge labels into the
   prose, drop `rankdir=LR`, or split the diagram.
4. Copy the output into the response in a ```` ```text ```` block,
   character for character. Do not realign, shorten or translate it;
   to change the picture, change the source and render again.

## Form

- At most about 15 nodes; split a larger picture into several, or keep
  only the part the answer is about.
- Draw the structure as it is, with no need to bend it into a tree: the
  layout routes cycles with several edges going back up, branching three
  levels deep and more, fan-in, a diamond, parallel edges, and edges
  crossing between branches (`┼`).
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
- Add `--as=ascii` only when the user asks for plain ASCII.
- One diagram serves one point of the answer; the prose around it says
  what to look at, and does not repeat the picture.

## DOT as graph-easy draws it

Checked against Graph::Easy 0.76 on Dec 9, 2026; anything not listed
here is unverified, render it and look before using it.

### Drawn

- `digraph` and `graph` (`--`); chains `a -> b -> c`; `a -> {b c}`.
- Quoted labels need no escaping beyond DOT's own `\"`: `#`, `[ ]`,
  `{ }`, `|`, `->` and `;` are drawn as written. `\n` and `\l` break the
  line, in node and edge labels.
- `rankdir`: `TB` (the default), `LR`, `BT`, `RL`.
- Every shape is a rectangle, the default `ellipse` too, except:
  `style=rounded` (rounded corners), `shape=plaintext` (no border),
  `shape=point` (`★`), and `shape=record`, whose `|` splits the node into
  cells side by side, with ports (`a:left -> b`).
- Edges: `style=dashed` (`╴╴▶`), `dotted` (`··▶`), `bold` (`┃`, `━`);
  `dir=both`, `dir=none`; `arrowhead=none`, `empty` (`▽`), `vee` and
  `dot` (both an open `<`). Arrowheads are filled (`▼`, `▶`) by default.
- `subgraph cluster_x { label="Backend"; ... }` draws a dashed frame
  with the label as its title. A named subgraph without the `cluster_`
  prefix gets a frame too, titled with its name; an anonymous `{ ... }`
  gets none.
- `label` on the graph itself is drawn as a title above it.
- `//`, `/* */` and `#` comments, `node [...]` and `edge [...]` defaults.

### Ignored

- Colours, fonts, fills, sizes and spacing: `color`, `fillcolor`,
  `fontcolor`, `fontname`, `fontsize`, `style=filled`, `splines`,
  `nodesep`, `ranksep`. Most go without a word; some, such as `penwidth`
  and `xlabel`, print an `Ignoring unknown attribute` warning.
- Layout hints: `rank=same`, `weight`, `constraint=false`.
- `strict`: a repeated edge is drawn twice.

### Do not use

- HTML labels, `label=<...>`: inline tags such as `<b>` or `<br/>` exit
  with 255, and what does parse loses its markup. Write quoted labels.
- `style=invis` on a node: the node is hidden, and edges to it point at
  nothing. (An invisible edge is hidden properly.)

### Not supported

Sequence diagrams: DOT has no participants or lifelines. Use the
ascii-diagram skill's `sequenceDiagram`, or a chain with numbered edge
labels (`[label="1. login"]`).

## Examples

A state machine, with every transition back up drawn where it belongs:

```bash
<skill-dir>/render.sh <<'EOF'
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
<skill-dir>/render.sh <<'EOF'
digraph {
  subgraph cluster_back { label="Backend"; api -> worker; }
  browser -> api;
  worker -> db [style=dashed, label="async"];
}
EOF
```

Dependencies, edges crossing:

```bash
<skill-dir>/render.sh <<'EOF'
digraph {
  app -> {api ui config};
  api -> {db auth config};
  ui -> {auth config};
  auth -> db;
  db -> config;
}
EOF
```

## When graph-easy is missing

If `render.sh` reports `graph-easy: command not found`, say so and give
the install command `cpanm Graph::Easy` (or `cpan Graph::Easy`); do not
draw the diagram by hand instead.

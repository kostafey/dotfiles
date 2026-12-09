## Reply language

I write in Russian or in English; always answer me in Russian, whatever the
language of my message. This covers chat replies only: code, comments, commit
messages, logs and documentation follow the conventions of the project.
Technical terms inside Russian text stay in English (`iframe`, `commit`), not
calques.

## Databases

Reach databases only through the `ejc-sql` MCP server, never by other means
(psql, mysql, sqlplus, JDBC or database drivers in scripts). If the server is
unavailable, or the database is missing from `list_connections`, ask me to
connect to it with `M-x ejc-connect` in Emacs.

## Long command output

Commands expected to print more than ~50 lines (test suites, builds, log
scans, large diffs) go through `pi-delegate`: see the `local-delegate` skill.

## Diagrams

When part of an answer is a flow, a state machine, dependencies between
modules or services, a call sequence, or tables and their relations, with
more than two or three steps or parts, show it as a diagram next to the
prose. Skip it for short answers and for anything a list or a table shows
as well.

Draw it with a skill:

- `graph-easy` - flows, state machines, dependencies.
- `mermaid-ascii` - call sequences, tables and their relations.
- `hand-drawn` - when the layout of the two above would lose what the
  diagram is about: groups side by side, a side input or a side branch next
  to a main chain, notes along lifelines, a schema split into more than two
  ER diagrams.

Never show a hand-drawn diagram that its `check.py` has not passed.

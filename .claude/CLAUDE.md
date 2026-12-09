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

When part of an answer is a flow, a call sequence, a state machine, or
dependencies between modules or services with more than two or three steps,
show it as a diagram made with the `ascii-diagram` skill, next to the prose.
Never draw boxes and arrows by hand. Skip it for short answers and for
anything a list or a table shows as well.

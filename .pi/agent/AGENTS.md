## Databases

Reach databases only through the `ejc-sql` MCP server, never by other means
(psql, mysql, sqlplus, JDBC or database drivers in scripts). If the server is
unavailable, or the database is missing from `list_connections`, ask me to
connect to it with `M-x ejc-connect` in Emacs.

## Git

Never run `git commit` unless my current message contains the word "commit".
Never run `git push` unless my current message contains the word "push".

- "commit" → run `git commit` only. Then stop and show the commit hash.
- "commit and push", "commit & push" → commit, then run `git push`.
- "push" → run `git push` only.

Permission covers one message only. If unsure, do not commit or push: ask.

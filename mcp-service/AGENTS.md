# mcp-service

The MCP server, plus the routes that save a finished run. Shared rules are in the root `AGENTS.md`.

## Layout

```
main.py              FastAPI app: /health + MCP server mounted at /mcp
app/server.py        Creates the FastMCP instance (`mcp`) and registers every tool
app/db.py            Postgres connection helper (`get_connection()`)
app/tools/           Tool modules, plain Python functions grouped by topic (public and read-only)
app/ingest.py        POST /ingest, POST /hold (need INGEST_TOKEN), GET /snapshot/latest
app/snapshots.py     Which issue is public: released Mondays at 9am New York time
```

## Adding an MCP tool

1. Write a plain, typed function with a docstring in `app/tools/<topic>.py`.
   The type hints and docstring become the tool's schema and description, so keep them accurate.
2. Register it in `app/server.py`: `mcp.add_tool(<topic>.<fn>)`.
3. Add a test in `tests/test_<topic>.py` that calls the function directly.

The MCP server is public with no login, so tools must be read-only and only return released issues.
Anything that writes is a plain route in `app/ingest.py` behind `require_token`.

Keep tool functions free of FastMCP decorators so they stay easy to unit-test.
In `main.py`, the MCP app must be mounted **last** and FastAPI must use `mcp_app.lifespan`, or MCP requests fail.

## Database

Postgres on [Neon](https://neon.com), accessed with `psycopg` (v3). The tables are described in
`db-migration/AGENTS.md`, and schema changes are made there.

- Open connections with `with get_connection() as conn:` so they always close.
- Always pass values as query parameters (`conn.execute("... where id = %s", (id,))`), never f-strings.

## Environment variables

A real environment variable takes priority over `.env.local`.

- `DATABASE_URL`: the Neon connection string, written to `.env.local` by `neon link`.
- `INGEST_TOKEN`: the key `/ingest` and `/hold` need. With none set, both refuse everything.
- `SITE_DEPLOY_HOOK_URL`: Render deploy hook of the public site, called after each saved run.
  The URL itself is a secret, so never log it.

Database tests run only with `TEST_DATABASE_URL`: see the warning in `db-migration/AGENTS.md`.

## Deploys

- Render redeploys this service when a merge to `main` changes `mcp-service/` or `db-migration/`. The build also applies pending changesets.

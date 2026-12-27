# AGENTS.md

Guidance for AI coding agents working in this repo. This file holds what every part shares.
Read the `AGENTS.md` in a service's folder before changing that service.

## Project

NYC Today: a weekly NYC newsletter (picks for each day, Monday to Sunday) made by a team of Claude agents (an "office"). The repo holds four
independent parts. Each has its own `requirements.txt`, its own `.venv`, and runs on its own.
Python 3.13. No shared code between services: import only from inside the service you're in.

## Layout

| Folder | What it is | Rules |
|---|---|---|
| `mcp-service/` | MCP server (FastMCP served by FastAPI), port 8000. The only service that reads and writes data at runtime | [AGENTS.md](mcp-service/AGENTS.md) |
| `agent-service/` | Agent prompts as markdown, served over HTTP, port 8001. Also holds the office page | [AGENTS.md](agent-service/AGENTS.md) |
| `public-site/` | The public website: static files, no way to start runs | [AGENTS.md](public-site/AGENTS.md) |
| `db-migration/` | SQL changesets and the database tables; a script, not a server | [AGENTS.md](db-migration/AGENTS.md) |

- `render.yaml`: Render Blueprint for both services and the public site.
- `.env.example`: copy to `.env.local` in the repo root; every service loads it.

## Commands

Run from the repo root. Each script creates the service's `.venv` and installs its requirements.

```bash
./mcp-service/start.sh                   # :8000 (MCP at /mcp, docs at /docs); PORT=9000 to change
./agent-service/start.sh                 # :8001 (offices at /offices)
./db-migration/migrate.sh                # apply pending changesets
./db-migration/migrate.sh --status       # applied / pending / edited
python3 public-site/build.py             # public site from seed.json; SNAPSHOT_URL=http://localhost:8000 for live data
cd <service> && .venv/bin/python -m pytest   # tests for one service
```

## Conventions

- Each module starts with a short docstring explaining its purpose; comments are brief and explain *why*.
- When adding a dependency, add it to that service's `requirements.txt` only.
- Each rule lives in one `AGENTS.md`: the service's own, or this one if every service needs it.
  Each `CLAUDE.md` only points to the `AGENTS.md` beside it.

## Don'ts

- Never commit `.env` / `.env.*` files (except `.env.example`) or secrets.
- Don't commit `.neon` or `.venv/`.
- Don't import one service's code from another.

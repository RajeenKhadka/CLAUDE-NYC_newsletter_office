# db-migration

SQL changesets for the Neon database. It only changes the schema. Shared rules are in the root `AGENTS.md`.

## Layout

```
migrate.py           Applies migrations/ in order (tracked in public.schema_migrations)
migrations/          NNN_short_name.sql
```

`DATABASE_URL` lives in `.env.local` in the repo root (git-ignored), written by `neon link`.
A real `DATABASE_URL` environment variable takes priority.

## Schema changes (changesets)

Every schema change is a new SQL file in `migrations/`, named with the next number: `002_add_issues.sql`.

- Applied files are recorded in `public.schema_migrations` with a checksum. **Never edit a file that has
  been applied**: the runner refuses it. Change the schema with a new file instead.
- Try a changeset on a Neon branch first, then run it on the main branch.
- Render runs pending changesets in every `nyc-today-mcp` build, so a merged one reaches the live database.
- DB tests (here and in `mcp-service`) run only when `TEST_DATABASE_URL` points at a throwaway Postgres.
  They drop the `nyc_today` schema, so **never point it at the live database**.

## NYC Today tables (schema `nyc_today`)

- `runs`: one row per agent run (researcher, Vera check or Boss), with model and token usage.
- `items`: one row per item a researcher found, linked to its run by `run_id`.
  `date` is the week's Monday and `days` lists the dates the item runs.
  Absent optional values are `NULL`, never `''`; the constraints reject anything else.
- `run_id` in both is `<runId>:<agent>`, because the office can give several agents one run id.
- `snapshots`: one row per published issue, with the office documents, `publish_at` and `held`.

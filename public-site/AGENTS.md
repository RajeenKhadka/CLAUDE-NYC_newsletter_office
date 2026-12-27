# public-site

The public website: plain static files. Shared rules are in the root `AGENTS.md`.

## Layout

```
build.py             agent-service's office page + latest snapshot + agent files -> dist/
assets/              public.js (read-only data, week view, agent setup), public.css, preview.png
seed.json            Shown until the first issue is published
```

## Rules

- The page itself is `agent-service/web/nyc_today/index.html`. Change it there; only public-only parts belong
  in `assets/`. The build reads those files but never imports `agent-service` code.
- `dist/` is build output and git-ignored. Never edit it by hand.
- Nothing on the site may start a run or link to a Claude account.
- `SNAPSHOT_URL` is the `mcp-service` address to get the latest issue from. Without it, the build uses `seed.json`.
- After a change, build the site and run its tests.
- Render rebuilds the site when a merge to `main` changes one of the paths in its `buildFilter` (`render.yaml`).

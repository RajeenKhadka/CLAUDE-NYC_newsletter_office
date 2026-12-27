# agent-service

Agent prompts as markdown, served over HTTP. Shared rules are in the root `AGENTS.md`.

## Layout

```
main.py              FastAPI app: /health + /offices routes
app/loader.py        Reads agents/<office>/*.md (frontmatter + body), builds the full prompt
app/routes.py        /offices, /offices/{office}, /offices/{office}/agents/{agent}, /offices/{office}/prompt
agents/<office>/     office.md (orchestration) + one <agent>.md per agent
web/<office>/        the office page, published as a Claude Artifact (not served here)
```

## Agents

- One file per agent: `agents/<office>/<id>.md`. Frontmatter `id` must equal the file name.
- Every `.md` file in `agents/<office>/` is loaded as an agent, so keep notes and docs out of it.
- `office.md` frontmatter `prompt_order` sets the order agents appear in the stitched prompt.
- `GET /offices/<office>/prompt` is the exact text for the office's scheduled task. Keep agent bodies
  self-contained: the orchestration in `office.md` refers to them by their `=== ... ===` headings.
- Don't change the database document shapes described in `office.md`: the office page reads them.
- A new office is a new folder with its own `office.md`.

## Office page

`public-site/build.py` reuses the office page. After changing the page, build the site and run its tests.

## Deploys

- Render redeploys this service when a merge to `main` changes `agent-service/`.

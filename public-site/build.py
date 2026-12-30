"""Build the public NYC Today site into dist/.

Takes the office page from agent-service, adds the latest published issue and the agents'
setup, and swaps the private database for that saved copy. The result is plain static files:
nothing on it can start a run or reach a Claude account.

    python build.py            # uses SNAPSHOT_URL, or seed.json when it is not set
"""

import html
import json
import os
import re
import shutil
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
OFFICE = HERE.parent / "agent-service"
PAGE = OFFICE / "web" / "nyc_today" / "index.html"
AGENTS = OFFICE / "agents" / "nyc_today"
PROFILES = HERE / "profiles.json"
AGENT_ORDER = ["rio", "fern", "basil", "juno", "vera", "boss"]

TITLE = "NYC Today: a newsletter made by an office of AI agents"
DESCRIPTION = ("Four AI researchers find what's on in New York City, a fact-checker re-opens every source, "
               "and a manager builds the week's issue. Watch the office and read the latest one.")
REPO_URL = "https://github.com/RajeenKhadka/NYC_newsletter_agent_office"
OFFICE_FONTS = "family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@400;600&family=Press+Start+2P"
SITE_FONTS = "family=Figtree:wght@400;600;700&family=Gabarito:wght@600;700"
# The first thing after the office page's own styles
BODY_START = '<nav class="topnav"'


def fetch_snapshot(base_url: str, tries: int = 15, wait: float = 30) -> dict:
    """Get the published issue. The free service sleeps, so allow it a few minutes to wake up."""
    url = base_url.rstrip("/") + "/snapshot/latest"
    for attempt in range(1, tries + 1):
        try:
            with urllib.request.urlopen(url, timeout=90) as response:
                return json.load(response)
        except (OSError, ValueError) as error:
            print(f"Try {attempt}/{tries}: {error}", file=sys.stderr)
            if attempt < tries:
                time.sleep(wait)
    raise SystemExit("Could not get the latest issue. Stopping, so the site already online stays up.")


def load_snapshot() -> dict:
    """The live snapshot, or the seed issue before the first one is published."""
    base_url = os.environ.get("SNAPSHOT_URL")
    snapshot = fetch_snapshot(base_url) if base_url else {}
    if not snapshot.get("current"):
        seed = json.loads((HERE / "seed.json").read_text(encoding="utf-8"))
        snapshot = {**seed, "next": snapshot.get("next")}
    return snapshot


def load_agents() -> list[dict]:
    """Each agent's frontmatter and full instructions."""
    agents = []
    for name in AGENT_ORDER:
        head, _, body = (AGENTS / f"{name}.md").read_text(encoding="utf-8")[4:].partition("\n---\n")
        meta = dict(re.findall(r"^(\w+): (.+)$", head, flags=re.M))
        agents.append({**meta, "body": body.strip()})
    return agents


def load_profiles() -> list[dict]:
    """The personality text for Meet the agents, in the order it is shown."""
    return json.loads(PROFILES.read_text(encoding="utf-8"))


def script_json(value: object) -> str:
    """JSON that is safe inside a <script> element."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def render(page: str, snapshot: dict, agents: list[dict], profiles: list[dict],
           mcp_url: str, site_url: str) -> str:
    """Add the head tags, data and public script to the office page."""
    def meta(prop: str, content: str) -> str:
        return f'<meta property="{prop}" content="{html.escape(content)}">'

    tags = [f"<title>{html.escape(TITLE)}</title>",
            f'<meta name="description" content="{html.escape(DESCRIPTION)}">',
            meta("og:type", "website"), meta("og:title", TITLE), meta("og:description", DESCRIPTION),
            '<meta name="twitter:card" content="summary_large_image">']
    if site_url:
        site_url = site_url.rstrip("/")
        tags += [meta("og:url", site_url + "/"), meta("og:image", site_url + "/preview.png")]
    data = {"snapshot": snapshot, "agents": agents, "profiles": profiles, "mcpUrl": mcp_url, "repoUrl": REPO_URL}
    # Loaded before the page's own script, which asks for its data as it starts
    tags += [f"<script>window.NYC_PUBLIC={script_json(data)};</script>", '<script src="public.js"></script>']

    page, titles = re.subn(r"<title>.*?</title>\n?", "", page, count=1)
    if titles != 1 or page.count("</head>") != 1:
        raise SystemExit("The office page changed shape: expected one <title> and one </head>.")
    # The page's private data source becomes the read-only copy in public.js
    if "window.claude.use('db')" not in page:
        raise SystemExit("The office page changed how it reads its data. Update public.js to match.")
    page = page.replace("window.claude", "window.NYC_CLAUDE")
    if page.count(BODY_START) != 1 or page.count(OFFICE_FONTS) != 1:
        raise SystemExit("The office page changed its styles or fonts. Update build.py to match.")
    page = page.replace(OFFICE_FONTS, SITE_FONTS)
    # After the office page's styles, so the public look wins
    page = page.replace(BODY_START, f'<link rel="stylesheet" href="public.css">\n{BODY_START}')
    page = page.replace("<!doctype html><html>", '<!doctype html><html lang="en">', 1)
    return page.replace("</head>", "\n".join(["", *tags, "</head>"]), 1)


def main() -> None:
    base_url = os.environ.get("SNAPSHOT_URL", "").rstrip("/")
    out = render(PAGE.read_text(encoding="utf-8"), load_snapshot(), load_agents(), load_profiles(),
                 f"{base_url}/mcp" if base_url else "", os.environ.get("RENDER_EXTERNAL_URL", ""))
    dist = HERE / "dist"
    shutil.rmtree(dist, ignore_errors=True)
    shutil.copytree(HERE / "assets", dist)
    (dist / "index.html").write_text(out, encoding="utf-8")
    print(f"Built {dist / 'index.html'} ({len(out) // 1024} KB)")


if __name__ == "__main__":
    main()

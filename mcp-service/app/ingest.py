"""HTTP routes that save a finished run, hold an issue, and feed the public site's build.

Writes need the INGEST_TOKEN secret. These are plain routes, not MCP tools, so the
public MCP server stays read-only.
"""

import json
import logging
import os
import secrets
import urllib.request
from datetime import date, datetime, timezone
from typing import Any, Literal

import psycopg
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from psycopg.types.json import Jsonb
from pydantic import BaseModel

from app import snapshots
from app.db import get_connection

log = logging.getLogger(__name__)
router = APIRouter()

MAX_BODY_BYTES = 5_000_000
RESEARCHERS = {"rio": "Happy Hours", "fern": "Free Events", "basil": "Food", "juno": "Music"}
# Only these documents are kept. "control" and anything unknown stays private.
PUBLIC_DOCUMENTS = {
    "issue", "review", "scorecard", "history", "run-boss",
    *(f"{kind}-{agent}" for kind in ("run", "results", "checks") for agent in RESEARCHERS),
}
FIXABLE = {"summary", "overview", "venue", "address", "neighborhood", "borough", "time", "price", "condition", "days"}


def require_token(authorization: str = Header(default="")) -> None:
    """Refuse the request unless it carries INGEST_TOKEN. With no token set, refuse everything."""
    expected = os.environ.get("INGEST_TOKEN", "")
    given = authorization.removeprefix("Bearer ").strip()
    if not expected or not secrets.compare_digest(given.encode(), expected.encode()):
        raise HTTPException(401, "Missing or wrong token")


def _time(ms: Any) -> datetime:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc)


def _save_runs(conn: psycopg.Connection, runs: list[Any], problems: list[str]) -> None:
    for run in runs:
        try:
            with conn.transaction():
                conn.execute(
                    """
                    insert into nyc_today.runs (run_id, date, agent, target, model, items,
                                                total_tokens, tool_uses, duration_ms, finished_at)
                    values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    on conflict (run_id) do nothing
                    """,
                    (snapshots.stored_run_id(run["runId"], run["agent"]), run["date"], run["agent"], run.get("target"), run["model"], run.get("items"),
                     run.get("totalTokens"), run.get("toolUses"), run.get("durationMs"), _time(run["finishedAt"])),
                )
        except (psycopg.Error, KeyError, TypeError, ValueError, AttributeError, OverflowError):
            log.warning("Skipped a run row", exc_info=True)
            problems.append(f"run {run.get('runId') if isinstance(run, dict) else run}: not saved")


def _save_items(conn: psycopg.Connection, agent: str, documents: dict[str, Any], problems: list[str]) -> int:
    """Save one researcher's list with Vera's verdicts and corrections. Returns how many were saved."""
    results = documents.get(f"results-{agent}") or {}
    check = documents.get(f"checks-{agent}") or {}
    run_id = results.get("runId")
    if not run_id:
        return 0
    stored_id = snapshots.stored_run_id(run_id, agent)
    checked = check.get("status") == "done" and check.get("forRunId") == run_id
    verdicts = {v.get("index"): v for v in check.get("verdicts") or []} if checked else {}
    # A run sent twice replaces its own items instead of doubling them
    conn.execute("delete from nyc_today.items where run_id = %s", (stored_id,))
    saved = 0
    for index, original in enumerate(results.get("items") or []):
        ref = f"{agent}:{index}"
        verdict = verdicts.get(index) or {}
        try:
            fixes = {k: v for k, v in (verdict.get("fixes") or {}).items() if k in FIXABLE}
            item = {**original, **(fixes if verdict.get("verdict") == "fix" else {})}
            with conn.transaction():
                conn.execute(
                    """
                    insert into nyc_today.items (run_id, ref, date, agent, section, days, name, venue, url, summary,
                        neighborhood, borough, time, price, address, condition, overview, confirmed_on,
                        source_date, verdict)
                    values (%s, %s, %s, %s, %s, %s::date[], %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (stored_id, ref, results.get("date"), agent, RESEARCHERS[agent],
                     item.get("days") or [results.get("date")], item.get("name"), item.get("venue"), item.get("url"),
                     item.get("summary"), item.get("neighborhood"), item.get("borough"), item.get("time"),
                     item.get("price"), item.get("address"), item.get("condition"), item.get("overview"),
                     item.get("confirmedOn"), item.get("sourceDate"), verdict.get("verdict")),
                )
            saved += 1
        except (psycopg.Error, TypeError, ValueError, AttributeError) as error:
            rule = getattr(getattr(error, "diag", None), "constraint_name", None)
            problems.append(f"{ref}: not saved" + (f" (breaks {rule})" if rule else ""))
    return saved


def save(documents: dict[str, Any]) -> dict[str, Any]:
    """Save one finished run. Rows that break a database rule are skipped and reported."""
    documents = {k: v for k, v in documents.items() if k in PUBLIC_DOCUMENTS and isinstance(v, dict)}
    issue = documents.get("issue") or {}
    try:
        run_id, week_start = str(issue["runId"]), date.fromisoformat(issue["date"])
    except (KeyError, TypeError, ValueError):
        raise HTTPException(422, "documents.issue needs a runId and a date (YYYY-MM-DD)")
    publish_at = snapshots.release_at(week_start)
    problems: list[str] = []
    try:
        with get_connection() as conn:
            conn.execute(
                """
                insert into nyc_today.snapshots (run_id, week_start, documents, publish_at)
                values (%s, %s, %s, %s)
                on conflict (run_id) do update set documents = excluded.documents
                """,
                (run_id, week_start, Jsonb(documents), publish_at),
            )
            _save_runs(conn, (documents.get("history") or {}).get("runs") or [], problems)
            items = sum(_save_items(conn, agent, documents, problems) for agent in RESEARCHERS)
    except (psycopg.DataError, psycopg.IntegrityError):
        log.exception("Snapshot refused by the database")
        raise HTTPException(422, "The database refused this snapshot")
    return {"runId": run_id, "weekStart": week_start.isoformat(), "publishAt": publish_at.isoformat(),
            "items": items, "problems": problems}


def rebuild_site() -> Literal["started", "failed", "not configured"]:
    """Ask Render to rebuild the public site. Never raises: the data is already saved."""
    url = os.environ.get("SITE_DEPLOY_HOOK_URL")
    if not url:
        return "not configured"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="POST"), timeout=15):
            return "started"
    except (OSError, ValueError) as error:
        # The URL is a secret, so log only the kind of error
        log.warning("Site rebuild failed: %s", type(error).__name__)
        return "failed"


async def _read_json(request: Request) -> Any:
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BODY_BYTES:
            raise HTTPException(413, "Body is too large")
    try:
        return json.loads(body)
    except ValueError:
        raise HTTPException(422, "Body must be JSON")


@router.post("/ingest", dependencies=[Depends(require_token)])
async def ingest(request: Request) -> dict[str, Any]:
    """Save a finished run: {"documents": {"issue": {...}, "results-rio": {...}, ...}}."""
    body = await _read_json(request)
    documents = body.get("documents") if isinstance(body, dict) else None
    if not isinstance(documents, dict):
        raise HTTPException(422, "Body needs a documents object")
    saved = await run_in_threadpool(save, documents)
    return {**saved, "site": await run_in_threadpool(rebuild_site)}


class Hold(BaseModel):
    weekStart: date
    held: bool = True


@router.post("/hold", dependencies=[Depends(require_token)])
def hold(body: Hold) -> dict[str, Any]:
    """Keep a week's issue off the public site, or release it again with held=false."""
    with get_connection() as conn:
        changed = conn.execute(
            "update nyc_today.snapshots set held = %s where week_start = %s", (body.held, body.weekStart)
        ).rowcount
    if not changed:
        raise HTTPException(404, "No issue for that week")
    return {"weekStart": body.weekStart.isoformat(), "held": body.held, "site": rebuild_site()}


@router.get("/snapshot/latest")
def latest() -> dict[str, Any]:
    """The public issue and the next one, for the site build. The page switches at publishAt."""
    def shape(row: dict[str, Any] | None) -> dict[str, Any] | None:
        return row and {"publishAt": row["publish_at"].isoformat(), "documents": row["documents"]}

    with get_connection() as conn:
        return {"current": shape(snapshots.current(conn)), "next": shape(snapshots.upcoming(conn))}

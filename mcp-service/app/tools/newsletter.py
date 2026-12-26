"""Read-only tools over the published NYC Today issue. Safe for anyone to call."""

from datetime import date
from typing import Any, Literal

from psycopg.rows import dict_row

from app import snapshots
from app.db import get_connection

Section = Literal["Happy Hours", "Free Events", "Food", "Music"]
Borough = Literal["Manhattan", "Brooklyn", "Queens", "Bronx", "Staten Island"]

# What readers see. How an item was confirmed is internal.
READER_FIELDS = ("name", "venue", "url", "summary", "neighborhood", "borough", "time", "price",
                 "address", "condition", "overview", "days")
RESEARCHERS = ("rio", "fern", "basil", "juno")


def _reader_item(item: dict[str, Any], week_start: date) -> dict[str, Any]:
    out = {k: item.get(k) for k in READER_FIELDS}
    out["days"] = out["days"] or [week_start.isoformat()]
    return out


def get_latest_issue() -> dict[str, Any]:
    """Get the current NYC Today issue: the intro, editor's picks, each day's picks, and every section.

    Each item lists the days it runs, as YYYY-MM-DD.
    """
    with get_connection() as conn:
        row = snapshots.current(conn)
    if row is None:
        return {"message": "No issue has been published yet."}
    week_start, issue = row["week_start"], row["documents"]["issue"]

    # A day's picks only point at items in the sections
    by_ref = {i.get("ref"): i for s in issue.get("sections") or [] for i in s.get("items") or []}

    def picks(entries: list[dict] | None) -> list[dict]:
        found = [(p.get("why"), p.get("item") or by_ref.get(p.get("ref"))) for p in entries or []]
        return [{"why": why, **_reader_item(item, week_start)} for why, item in found if item]

    return {
        "week_start": week_start.isoformat(),
        "intro": issue.get("intro"),
        "picks": picks(issue.get("picks")),
        "days": [{"date": d.get("date"), "intro": d.get("intro"), "picks": picks(d.get("picks"))}
                 for d in issue.get("days") or []],
        "sections": [{"section": s.get("section"),
                      "items": [_reader_item(i, week_start) for i in s.get("items") or []]}
                     for s in issue.get("sections") or []],
    }


def search_picks(
    section: Section | None = None,
    borough: Borough | None = None,
    day: date | None = None,
    max_results: int = 20,
) -> list[dict[str, Any]]:
    """Search the current issue's fact-checked picks by section, borough and day (YYYY-MM-DD).

    Leave a filter out to match everything. Returns at most 50 picks.
    """
    with get_connection() as conn:
        row = snapshots.current(conn)
        if row is None:
            return []
        lists = {a: row["documents"].get(f"results-{a}") or {} for a in RESEARCHERS}
        run_ids = [snapshots.stored_run_id(r["runId"], a) for a, r in lists.items() if r.get("runId")]
        rows = conn.cursor(row_factory=dict_row).execute(
            """
            select section, name, venue, url, summary, neighborhood, borough, time, price, address,
                   condition, overview, days
            from nyc_today.items
            where run_id = any(%(runs)s) and date = %(week)s and verdict in ('ok', 'fix')
              and (%(section)s::text is null or section = %(section)s)
              and (%(borough)s::text is null or borough = %(borough)s)
              and (%(day)s::date is null or %(day)s::date = any(days))
            order by days[1], section, id
            limit %(limit)s
            """,
            {"runs": run_ids, "week": row["week_start"], "section": section,
             "borough": borough, "day": day, "limit": max(1, min(max_results, 50))},
        ).fetchall()
    return [{**r, "days": [d.isoformat() for d in r["days"]]} for r in rows]


def get_team_stats() -> list[dict[str, Any]]:
    """Get each AI agent's track record: runs, average tokens and time per run, and Vera's fact-check results.

    checked, ok, fixed and dropped count a researcher's items. They are null for Vera and the Boss.
    """
    with get_connection() as conn:
        rows = conn.cursor(row_factory=dict_row).execute(
            """
            with checks as (
                select agent, count(*) as checked,
                       count(*) filter (where verdict = 'ok') as ok,
                       count(*) filter (where verdict = 'fix') as fixed,
                       count(*) filter (where verdict = 'drop') as dropped
                from nyc_today.items where verdict is not null group by agent
            )
            select r.agent, count(*) as runs,
                   round(avg(r.total_tokens))::int as avg_tokens,
                   round(avg(r.duration_ms) / 1000)::int as avg_seconds,
                   c.checked, c.ok, c.fixed, c.dropped
            from nyc_today.runs r left join checks c using (agent)
            group by r.agent, c.checked, c.ok, c.fixed, c.dropped
            order by r.agent
            """
        ).fetchall()
    return rows

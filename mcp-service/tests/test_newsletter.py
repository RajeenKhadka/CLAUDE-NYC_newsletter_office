"""Tests for the public, read-only MCP tools."""

import asyncio
from datetime import date, datetime, timedelta, timezone

from fastmcp import Client

from app.server import mcp
from app.tools.newsletter import get_latest_issue, get_team_stats, search_picks
from tests.conftest import WEEK, make_documents


def test_empty_database(db) -> None:
    assert "message" in get_latest_issue()
    assert search_picks() == [] and get_team_stats() == []


def test_latest_issue_has_reader_fields_only(db, send) -> None:
    send(make_documents())
    issue = get_latest_issue()
    assert issue["week_start"] == WEEK and issue["picks"][0]["why"] == "Cheap."
    assert [(p["name"], p["why"]) for p in issue["days"][0]["picks"]] == [("Fixed Bar", "Later.")]
    items = issue["sections"][0]["items"]
    assert [i["name"] for i in items] == ["Ok Bar", "Fixed Bar"]
    assert "confirmedOn" not in items[0]


def test_search_leaves_out_dropped_and_uses_corrections(db, send) -> None:
    send(make_documents())
    found = search_picks()
    assert [(i["name"], i["time"]) for i in found] == [("Ok Bar", "4–7pm"), ("Fixed Bar", "5–7pm")]


def test_search_filters(db, send) -> None:
    send(make_documents())
    assert len(search_picks(section="Happy Hours", borough="Queens", day=date.fromisoformat(WEEK))) == 2
    assert search_picks(section="Music") == []
    assert search_picks(borough="Bronx") == []
    assert search_picks(day=date(2026, 11, 8)) == []
    assert len(search_picks(max_results=1)) == 1


def test_unreleased_issue_stays_hidden(db, send) -> None:
    send(make_documents((datetime.now(timezone.utc).date() + timedelta(days=5)).isoformat()))
    assert "message" in get_latest_issue() and search_picks() == []


def test_team_stats(db, send) -> None:
    send(make_documents())
    rio = next(s for s in get_team_stats() if s["agent"] == "rio")
    assert (rio["runs"], rio["checked"], rio["ok"], rio["fixed"], rio["dropped"]) == (1, 3, 1, 1, 1)


def test_tools_work_over_mcp(db, send) -> None:
    send(make_documents())

    async def call():
        async with Client(mcp) as c:
            names = {t.name for t in await c.list_tools()}
            result = await c.call_tool("search_picks", {"day": WEEK})
            return names, result

    names, result = asyncio.run(call())
    assert names == {"get_latest_issue", "search_picks", "get_team_stats"}
    assert "Fixed Bar" in str(result)

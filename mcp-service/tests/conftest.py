"""Shared fixtures. Database tests need a throwaway Postgres in TEST_DATABASE_URL: they drop nyc_today."""

import copy
import os
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

from main import app

DB_URL = os.environ.get("TEST_DATABASE_URL")
MIGRATIONS = Path(__file__).resolve().parents[2] / "db-migration" / "migrations"
TOKEN = "test-token"
WEEK = "2026-11-02"  # a Monday in the past, so its issue is already public


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("INGEST_TOKEN", TOKEN)
    monkeypatch.delenv("SITE_DEPLOY_HOOK_URL", raising=False)
    with TestClient(app) as c:
        yield c


@pytest.fixture
def db(monkeypatch):
    if not DB_URL:
        pytest.skip("set TEST_DATABASE_URL to a throwaway Postgres")
    monkeypatch.setenv("DATABASE_URL", DB_URL)
    with psycopg.connect(DB_URL, autocommit=True) as conn:
        conn.execute("drop schema if exists nyc_today cascade")
        for f in sorted(MIGRATIONS.glob("*.sql")):
            conn.execute(f.read_text())
        yield conn
        conn.execute("drop schema if exists nyc_today cascade")


ITEM = {
    "name": "Test Bar", "venue": "Test Bar", "url": "https://example.com/hh", "summary": "$6 beer",
    "neighborhood": "Astoria", "borough": "Queens", "time": "4–7pm", "price": "$", "address": "1 Main St",
    "condition": None, "overview": "A bar.", "confirmedOn": "menu page", "sourceDate": None,
    "days": ["2026-11-02", "2026-11-03"],
}


def make_documents(week: str = WEEK, n: int = 1) -> dict:
    """One small run: Rio finds three items, Vera marks them ok, fix and drop."""
    rio, vera, boss = f"run-{n}", f"chk-{n}", f"mgr-{n}"
    done = 1793600000000
    days = [week]
    items = [copy.deepcopy({**ITEM, "name": name, "days": days}) for name in ("Ok Bar", "Fixed Bar", "Dropped Bar")]
    fixed = {**items[1], "time": "5–7pm"}
    run = {"date": week, "finishedAt": done, "totalTokens": 1000, "toolUses": 5, "durationMs": 60000}
    return {
        "results-rio": {"runId": rio, "agent": "rio", "date": week, "items": items},
        "checks-rio": {"checkId": vera, "forRunId": rio, "status": "done", "verdicts": [
            {"index": 0, "verdict": "ok", "fixes": {}},
            {"index": 1, "verdict": "fix", "fixes": {"time": "5–7pm", "url": "https://evil.example"}},
            {"index": 2, "verdict": "drop", "fixes": {}},
        ]},
        "history": {"runs": [
            {**run, "runId": rio, "agent": "rio", "model": "opus", "items": 3},
            {**run, "runId": vera, "agent": "vera", "target": "rio", "model": "opus", "items": 2},
            {**run, "runId": boss, "agent": "boss", "model": "sonnet", "items": 2},
        ]},
        "issue": {"runId": boss, "date": week, "intro": "Hello.",
                  "picks": [{"ref": "rio:0", "why": "Cheap.", "item": items[0]}],
                  "days": [{"date": week, "intro": "Monday.", "picks": [{"ref": "rio:1", "why": "Later."}]}],
                  "sections": [{"section": "Happy Hours", "items": [{**items[0], "ref": "rio:0"}, {**fixed, "ref": "rio:1"}]}]},
        "control": {"cancelAt": 1},
    }


@pytest.fixture
def send(client):
    def _send(documents: dict, token: str = TOKEN):
        return client.post("/ingest", json={"documents": documents}, headers={"Authorization": f"Bearer {token}"})
    return _send

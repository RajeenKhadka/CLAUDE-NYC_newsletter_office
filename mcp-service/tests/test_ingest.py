"""Tests for saving runs, holding an issue and the public snapshot."""

import urllib.request
from datetime import date, datetime, timedelta, timezone

import pytest

from app import ingest, snapshots
from tests.conftest import TOKEN, WEEK, make_documents

AUTH = {"Authorization": f"Bearer {TOKEN}"}


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer nope"}, {"Authorization": "Bearer "}])
@pytest.mark.parametrize("path", ["/ingest", "/hold"])
def test_writes_need_the_token(client, path, headers) -> None:
    assert client.post(path, json={}, headers=headers).status_code == 401


def test_no_token_configured_refuses_everything(client, monkeypatch) -> None:
    monkeypatch.delenv("INGEST_TOKEN")
    assert client.post("/ingest", json={}, headers={"Authorization": "Bearer "}).status_code == 401


@pytest.mark.parametrize("body", [b"nope", b"[]", b'{"documents": []}', b'{"documents": {}}',
                                  b'{"documents": {"issue": {"runId": "mgr-1", "date": "soon"}}}'])
def test_bad_bodies_rejected(client, body) -> None:
    assert client.post("/ingest", content=body, headers=AUTH).status_code == 422


def test_huge_body_rejected(client, monkeypatch) -> None:
    monkeypatch.setattr(ingest, "MAX_BODY_BYTES", 10)
    assert client.post("/ingest", content=b"x" * 11, headers=AUTH).status_code == 413


def test_release_is_9am_new_york_in_summer_and_winter() -> None:
    assert snapshots.release_at(date(2027, 1, 4)).astimezone(timezone.utc).hour == 14
    assert snapshots.release_at(date(2027, 7, 5)).astimezone(timezone.utc).hour == 13


def test_saves_corrections_and_verdicts(db, send) -> None:
    r = send(make_documents())
    assert r.status_code == 200, r.text
    assert r.json()["items"] == 3 and r.json()["problems"] == [] and r.json()["site"] == "not configured"
    rows = db.execute("select ref, time, url, verdict from nyc_today.items order by ref").fetchall()
    assert rows == [("rio:0", "4–7pm", "https://example.com/hh", "ok"),
                    ("rio:1", "5–7pm", "https://example.com/hh", "fix"),
                    ("rio:2", "4–7pm", "https://example.com/hh", "drop")]


def test_sending_twice_is_safe(db, send) -> None:
    send(make_documents())
    assert send(make_documents()).status_code == 200
    assert db.execute("select count(*) from nyc_today.items").fetchone() == (3,)
    assert db.execute("select count(*) from nyc_today.runs").fetchone() == (3,)


def test_researchers_sharing_a_run_id_all_save(db, send) -> None:
    docs = make_documents()
    docs["results-fern"] = {**docs["results-rio"], "agent": "fern"}
    docs["history"]["runs"].append({**docs["history"]["runs"][0], "agent": "fern"})
    r = send(docs)
    assert r.json()["items"] == 6 and r.json()["problems"] == []
    send(docs)
    assert db.execute("select agent, count(*) from nyc_today.items group by 1 order by 1").fetchall() == [
        ("fern", 3), ("rio", 3)]


def test_bad_rows_are_skipped_and_reported(db, send) -> None:
    docs = make_documents()
    docs["results-rio"]["items"][0]["borough"] = "NYC"
    docs["results-rio"]["items"].append("not an item")
    docs["history"]["runs"].append({"runId": "run-x"})
    r = send(docs)
    assert r.status_code == 200, r.text
    assert r.json()["items"] == 2
    assert len(r.json()["problems"]) == 3


def test_items_from_a_stale_check_have_no_verdict(db, send) -> None:
    docs = make_documents()
    docs["checks-rio"]["forRunId"] = "run-older"
    send(docs)
    assert db.execute("select distinct verdict from nyc_today.items").fetchall() == [(None,)]


def test_snapshot_hides_control(db, send, client) -> None:
    send(make_documents())
    body = client.get("/snapshot/latest").json()
    assert "issue" in body["current"]["documents"] and "control" not in body["current"]["documents"]
    assert body["next"] is None


def test_next_issue_waits_and_can_be_held(db, send, client) -> None:
    future = (datetime.now(timezone.utc).date() + timedelta(days=5)).isoformat()
    send(make_documents())
    send(make_documents(future, 2))
    body = client.get("/snapshot/latest").json()
    assert body["current"]["documents"]["issue"]["date"] == WEEK
    assert body["next"]["documents"]["issue"]["date"] == future

    assert client.post("/hold", json={"weekStart": future}, headers=AUTH).json()["held"] is True
    assert client.get("/snapshot/latest").json()["next"] is None
    client.post("/hold", json={"weekStart": future, "held": False}, headers=AUTH)
    assert client.get("/snapshot/latest").json()["next"]


def test_hold_unknown_week(db, client) -> None:
    assert client.post("/hold", json={"weekStart": "2020-01-06"}, headers=AUTH).status_code == 404


def test_failed_rebuild_does_not_lose_data(db, send, monkeypatch) -> None:
    monkeypatch.setenv("SITE_DEPLOY_HOOK_URL", "https://hook.example/secret")

    def broken(*_, **__):
        raise OSError("down")

    monkeypatch.setattr(urllib.request, "urlopen", broken)
    r = send(make_documents())
    assert r.status_code == 200 and r.json()["site"] == "failed"
    assert db.execute("select count(*) from nyc_today.snapshots").fetchone() == (1,)

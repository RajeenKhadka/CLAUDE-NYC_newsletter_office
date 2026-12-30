"""Tests for building the public site."""

import json
import re

import pytest

import build


def rendered(snapshot: dict | None = None) -> str:
    snapshot = snapshot or json.loads((build.HERE / "seed.json").read_text(encoding="utf-8"))
    return build.render(build.PAGE.read_text(encoding="utf-8"), snapshot, build.load_agents(),
                        build.load_profiles(), "https://site.example/")


def test_public_script_loads_before_the_page_script() -> None:
    page = rendered()
    assert page.index("window.NYC_PUBLIC=") < page.index("public.js") < page.index("function connect()")
    assert page.count("<title>") == 1 and 'content="https://site.example/preview.png"' in page


def test_page_has_no_link_to_claude_capabilities() -> None:
    assert "window.claude" not in rendered()


def test_data_cannot_close_the_script_tag() -> None:
    evil = {"current": {"publishAt": "2026-11-02T09:00:00-05:00",
                        "documents": {"issue": {"intro": "</script><script>alert(1)</script>"}}}, "next": None}
    page = rendered(evil)
    assert "<script>alert(1)" not in page
    data = re.search(r"window\.NYC_PUBLIC=(.*?);</script>", page).group(1)
    assert json.loads(data)["snapshot"] == evil


def test_seed_has_no_private_documents() -> None:
    seed = json.loads((build.HERE / "seed.json").read_text(encoding="utf-8"))
    assert "issue" in seed["current"]["documents"] and "control" not in seed["current"]["documents"]


def test_all_agents_load() -> None:
    agents = build.load_agents()
    assert [a["id"] for a in agents] == build.AGENT_ORDER
    assert all(a["name"] and a["model"] and a["body"] for a in agents)


def test_every_agent_has_a_complete_profile() -> None:
    profiles = {p["id"]: p for p in build.load_profiles()}
    assert set(profiles) == {*build.AGENT_ORDER, "mochi"}
    for name in build.AGENT_ORDER:
        profile = profiles[name]
        assert profile["job"] and profile["line"] and profile["bio"] and len(profile["habits"]) == 2


def test_profiles_are_in_the_page_and_cannot_close_the_script_tag() -> None:
    evil = [{"id": "rio", "job": "", "line": "", "bio": "</script><script>alert(1)</script>", "habits": []}]
    page = build.render(build.PAGE.read_text(encoding="utf-8"), {"current": {"documents": {}}, "next": None},
                        [], evil, "")
    assert "<script>alert(1)" not in page
    data = re.search(r"window\.NYC_PUBLIC=(.*?);</script>", page).group(1)
    assert json.loads(data)["profiles"] == evil


def test_page_does_not_show_the_data_service_address(monkeypatch) -> None:
    snapshot = json.loads((build.HERE / "seed.json").read_text(encoding="utf-8"))
    monkeypatch.setenv("SNAPSHOT_URL", "https://data.example")
    monkeypatch.setattr(build, "fetch_snapshot", lambda _: snapshot)
    assert "data.example" not in rendered(build.load_snapshot())


def test_public_styles_come_after_the_office_styles() -> None:
    page = rendered()
    assert page.rindex("</style>") < page.index('href="public.css"') < page.index("<nav")


def test_unreachable_service_stops_the_build(monkeypatch) -> None:
    def down(*_, **__):
        raise OSError("down")

    monkeypatch.setattr(build.urllib.request, "urlopen", down)
    with pytest.raises(SystemExit):
        build.fetch_snapshot("https://mcp.example", tries=2, wait=0)


def test_seed_used_until_something_is_published(monkeypatch) -> None:
    monkeypatch.setenv("SNAPSHOT_URL", "https://mcp.example")
    waiting = {"publishAt": "2099-01-05T09:00:00-05:00", "documents": {}}
    monkeypatch.setattr(build, "fetch_snapshot", lambda _: {"current": None, "next": waiting})
    snapshot = build.load_snapshot()
    assert snapshot["current"]["documents"]["issue"] and snapshot["next"] == waiting

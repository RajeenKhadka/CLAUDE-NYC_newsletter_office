"""Published runs: which weekly issue the public may see, and when a new one goes live."""

from datetime import date, datetime, time
from typing import Any
from zoneinfo import ZoneInfo

import psycopg
from psycopg.rows import dict_row

NEW_YORK = ZoneInfo("America/New_York")
RELEASE_TIME = time(9, 0)

_COLUMNS = "run_id, week_start, documents, publish_at"


def stored_run_id(run_id: str, agent: str) -> str:
    """The run's id in Postgres. The office often gives all four researchers one shared run id."""
    return f"{run_id}:{agent}"


def release_at(week_start: date) -> datetime:
    """9:00am New York time on the issue's first day."""
    return datetime.combine(week_start, RELEASE_TIME, tzinfo=NEW_YORK)


def current(conn: psycopg.Connection) -> dict[str, Any] | None:
    """The newest issue that is already public, or None."""
    return conn.cursor(row_factory=dict_row).execute(
        f"""
        select {_COLUMNS} from nyc_today.snapshots
        where publish_at <= now() and not held
        order by publish_at desc, created_at desc limit 1
        """
    ).fetchone()


def upcoming(conn: psycopg.Connection) -> dict[str, Any] | None:
    """The next issue waiting for its release time, or None."""
    return conn.cursor(row_factory=dict_row).execute(
        f"""
        select {_COLUMNS} from nyc_today.snapshots
        where publish_at > now() and not held
        order by publish_at, created_at desc limit 1
        """
    ).fetchone()

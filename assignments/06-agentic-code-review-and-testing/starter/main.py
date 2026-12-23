"""Habit Tracker — starter app for Week 6.

A tiny FastAPI service for habits and daily check-ins. You'll add features on
branches, open PRs, and compare your manual review with an AI reviewer.

Guardrails (run before every commit; CI runs the same):
    pip install -r requirements-dev.txt && ./check.sh
Run:
    pip install -r requirements.txt
    uvicorn main:app --reload
Test:
    pytest
"""

import re
import sqlite3
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel

DB_PATH = Path(__file__).parent / "habits.db"

app = FastAPI(title="Habit Tracker")


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with closing(get_db()) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS habits (
                id   INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL
            )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS checkins (
                id       INTEGER PRIMARY KEY AUTOINCREMENT,
                habit_id INTEGER NOT NULL,
                day      TEXT NOT NULL,
                FOREIGN KEY (habit_id) REFERENCES habits (id)
            )""")
        conn.commit()


init_db()


class HabitIn(BaseModel):
    name: str


class CheckinIn(BaseModel):
    day: str  # ISO date, e.g. "2026-09-22"


@app.post("/habits")
def create_habit(habit: HabitIn):
    with closing(get_db()) as conn:
        cur = conn.execute("INSERT INTO habits (name) VALUES (?)", (habit.name,))
        conn.commit()
        return {"id": cur.lastrowid, "name": habit.name}


@app.get("/habits")
def list_habits():
    with closing(get_db()) as conn:
        rows = conn.execute("SELECT id, name FROM habits ORDER BY id").fetchall()
    return [dict(r) for r in rows]


@app.post("/habits/{habit_id}/checkin")
def add_checkin(habit_id: int, checkin: CheckinIn):
    with closing(get_db()) as conn:
        habit = conn.execute("SELECT id FROM habits WHERE id = ?", (habit_id,)).fetchone()
        if habit is None:
            raise HTTPException(status_code=404, detail="unknown habit")
        conn.execute("INSERT INTO checkins (habit_id, day) VALUES (?, ?)", (habit_id, checkin.day))
        conn.commit()
    return {"habit_id": habit_id, "day": checkin.day}


@app.get("/habits/{habit_id}/checkins")
def list_checkins(habit_id: int):
    with closing(get_db()) as conn:
        rows = conn.execute(
            "SELECT day FROM checkins WHERE habit_id = ? ORDER BY day", (habit_id,)
        ).fetchall()
    return [r["day"] for r in rows]


def today() -> date:
    """Current date; a separate function so tests can pin "today"."""
    return date.today()


def _checked_days(days: list[str]) -> set[date]:
    checked: set[date] = set()
    for d in days:
        try:
            checked.add(date.fromisoformat(d))
        except ValueError:
            continue
    return checked


def compute_streak(days: list[str], as_of: date) -> int:
    """Count consecutive days with a check-in, ending at ``as_of``.

    Grace rule: if ``as_of`` itself has no check-in *yet*, the run ending yesterday
    still counts (the day isn't over). A streak only breaks once a whole day is missed.
    Duplicate and unparseable ``day`` values are ignored. The walk stops at
    ``date.min`` instead of overflowing.
    """
    checked = _checked_days(days)
    if as_of in checked:
        current = as_of
    elif as_of == date.min:
        return 0
    else:
        current = as_of - timedelta(days=1)
    streak = 0
    while current in checked:
        streak += 1
        if current == date.min:
            break
        current -= timedelta(days=1)
    return streak


AS_OF_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def _parse_as_of(value: str | None) -> date | None:
    """Accept exactly YYYY-MM-DD (ASCII digits) and a real calendar date; else 422."""
    if value is None:
        return None
    if not AS_OF_PATTERN.fullmatch(value):
        raise HTTPException(status_code=422, detail="as_of must be a date in YYYY-MM-DD format")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise HTTPException(
            status_code=422, detail=f"as_of {value!r} is not a real calendar date"
        ) from None


@app.get("/habits/{habit_id}/streak")
def get_streak(
    habit_id: int,
    as_of: str | None = Query(
        default=None,
        description="The caller's local date (YYYY-MM-DD). Defaults to the server's date; "
        "pass it so users in other time zones get the right streak around midnight.",
    ),
):
    day = _parse_as_of(as_of) or today()
    with closing(get_db()) as conn:
        habit = conn.execute("SELECT id FROM habits WHERE id = ?", (habit_id,)).fetchone()
        if habit is None:
            raise HTTPException(status_code=404, detail="unknown habit")
        rows = conn.execute("SELECT day FROM checkins WHERE habit_id = ?", (habit_id,)).fetchall()
    checked = [r["day"] for r in rows]
    return {
        "habit_id": habit_id,
        "as_of": day.isoformat(),
        "streak": compute_streak(checked, day),
        "checked_in_today": day in _checked_days(checked),
    }

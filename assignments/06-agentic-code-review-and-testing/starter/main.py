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
import unicodedata
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, field_validator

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
        # The database, not a check-then-insert, guarantees one check-in per habit per
        # day (two concurrent requests could both pass a SELECT before either INSERTs).
        # An older DB that already holds duplicates keeps working without the index.
        try:
            conn.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS ux_checkins_habit_day"
                " ON checkins (habit_id, day)"
            )
        except sqlite3.IntegrityError:
            pass
        conn.commit()


init_db()


MAX_NAME_LENGTH = 100
# [0-9], not \d: \d also matches Arabic-Indic and other Unicode digits.
DAY_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
# Allow one day ahead of the server's date so users east of the server's timezone
# can check in on their own "today".
MAX_DAYS_AHEAD = 1


# Unicode "Default_Ignorable_Code_Point" ranges that are not in category Cf
# (e.g. U+034F COMBINING GRAPHEME JOINER, Hangul fillers, variation selectors).
_IGNORABLE_RANGES = (
    (0x034F, 0x034F),
    (0x115F, 0x1160),
    (0x17B4, 0x17B5),
    (0x180B, 0x180F),
    (0x3164, 0x3164),
    (0xFE00, 0xFE0F),
    (0xFFA0, 0xFFA0),
    (0x1D173, 0x1D17A),
    (0xE0100, 0xE01EF),
)


def _invisible(ch: str) -> bool:
    if unicodedata.category(ch) == "Cf" or ch.isspace():
        return True
    cp = ord(ch)
    return any(lo <= cp <= hi for lo, hi in _IGNORABLE_RANGES)


def _visible(text: str) -> str:
    """Drop invisible characters (format characters such as zero-width space, and other
    default-ignorables such as U+034F). Visible combining marks are kept."""
    return "".join(ch for ch in text if not _invisible(ch)).strip()


class HabitIn(BaseModel):
    name: str

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, value: str) -> str:
        name = value.strip()
        if not _visible(name):
            raise ValueError("habit name must not be empty or whitespace")
        if len(name) > MAX_NAME_LENGTH:
            raise ValueError(f"habit name must be at most {MAX_NAME_LENGTH} characters")
        return name


class CheckinIn(BaseModel):
    day: str  # ISO date, e.g. "2026-09-22"

    @field_validator("day")
    @classmethod
    def day_is_iso_date(cls, value: str) -> str:
        # fullmatch first: date.fromisoformat also accepts forms like "20260922".
        if not DAY_PATTERN.fullmatch(value):
            raise ValueError("day must be a date in YYYY-MM-DD format, e.g. 2026-09-22")
        try:
            date.fromisoformat(value)
        except ValueError:
            raise ValueError(f"day {value!r} is not a real calendar date") from None
        if date.fromisoformat(value) > date.today() + timedelta(days=MAX_DAYS_AHEAD):
            raise ValueError(f"day {value!r} is in the future; you can only check in for past days")
        return value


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
        already = conn.execute(
            "SELECT 1 FROM checkins WHERE habit_id = ? AND day = ?", (habit_id, checkin.day)
        ).fetchone()
        duplicate = HTTPException(
            status_code=409, detail=f"habit {habit_id} is already checked in for {checkin.day}"
        )
        if already is not None:
            raise duplicate
        try:
            conn.execute(
                "INSERT INTO checkins (habit_id, day) VALUES (?, ?)", (habit_id, checkin.day)
            )
            conn.commit()
        except sqlite3.IntegrityError:  # lost a race with a concurrent identical request
            raise duplicate from None
    return {"habit_id": habit_id, "day": checkin.day}


@app.get("/habits/{habit_id}/checkins")
def list_checkins(habit_id: int):
    with closing(get_db()) as conn:
        rows = conn.execute(
            "SELECT day FROM checkins WHERE habit_id = ? ORDER BY day", (habit_id,)
        ).fetchall()
    return [r["day"] for r in rows]

from datetime import date

import pytest
from fastapi.testclient import TestClient

import main
from main import app, compute_streak

client = TestClient(app)


def test_create_and_list_habit():
    r = client.post("/habits", json={"name": "Read 20 minutes"})
    assert r.status_code == 200
    hid = r.json()["id"]
    r2 = client.get("/habits")
    assert r2.status_code == 200
    assert any(h["id"] == hid for h in r2.json())


def test_checkin_flow():
    hid = client.post("/habits", json={"name": "Stretch"}).json()["id"]
    r = client.post(f"/habits/{hid}/checkin", json={"day": "2026-09-22"})
    assert r.status_code == 200
    r2 = client.get(f"/habits/{hid}/checkins")
    assert r2.json() == ["2026-09-22"]


def test_checkin_unknown_habit_404():
    r = client.post("/habits/99999/checkin", json={"day": "2026-09-22"})
    assert r.status_code == 404


TODAY = date(2026, 9, 22)


@pytest.fixture
def pinned_today(monkeypatch):
    monkeypatch.setattr(main, "today", lambda: TODAY)


def _habit_with_checkins(days):
    hid = client.post("/habits", json={"name": "Streaky"}).json()["id"]
    for d in days:
        client.post(f"/habits/{hid}/checkin", json={"day": d})
    return hid


def test_compute_streak_consecutive_days_ending_today():
    assert compute_streak(["2026-09-20", "2026-09-21", "2026-09-22"], TODAY) == 3


def test_compute_streak_grace_when_today_not_checked_in_yet():
    # The day isn't over: yesterday's run still counts until a whole day is missed.
    assert compute_streak(["2026-09-20", "2026-09-21"], TODAY) == 2


def test_compute_streak_zero_after_a_fully_missed_day():
    assert compute_streak(["2026-09-19", "2026-09-20"], TODAY) == 0


def test_compute_streak_stops_at_gap():
    assert compute_streak(["2026-09-18", "2026-09-19", "2026-09-21", "2026-09-22"], TODAY) == 2


def test_compute_streak_ignores_duplicates_and_future_and_bad_values():
    days = ["2026-09-22", "2026-09-22", "2026-09-21", "2026-09-23", "not-a-date"]
    assert compute_streak(days, TODAY) == 2


def test_compute_streak_crosses_month_boundary():
    assert compute_streak(["2026-08-31", "2026-09-01"], date(2026, 9, 1)) == 2


def test_compute_streak_empty():
    assert compute_streak([], TODAY) == 0


def test_streak_endpoint(pinned_today):
    hid = _habit_with_checkins(["2026-09-19", "2026-09-20", "2026-09-21", "2026-09-22"])
    r = client.get(f"/habits/{hid}/streak")
    assert r.status_code == 200
    assert r.json() == {
        "habit_id": hid,
        "as_of": "2026-09-22",
        "streak": 4,
        "checked_in_today": True,
    }


def test_streak_endpoint_no_checkins(pinned_today):
    hid = _habit_with_checkins([])
    r = client.get(f"/habits/{hid}/streak")
    assert r.status_code == 200
    assert r.json()["streak"] == 0


def test_streak_endpoint_not_yet_checked_in_today(pinned_today):
    hid = _habit_with_checkins(["2026-09-20", "2026-09-21"])
    body = client.get(f"/habits/{hid}/streak").json()
    assert body["streak"] == 2 and body["checked_in_today"] is False


def test_streak_endpoint_broken_by_missed_day(pinned_today):
    hid = _habit_with_checkins(["2026-09-19", "2026-09-20"])
    assert client.get(f"/habits/{hid}/streak").json()["streak"] == 0


def test_streak_uses_callers_local_date(pinned_today):
    # Server says 2026-09-22, but it's already 2026-09-23 for the user (e.g. Istanbul).
    hid = _habit_with_checkins(["2026-09-21", "2026-09-22", "2026-09-23"])
    body = client.get(f"/habits/{hid}/streak", params={"as_of": "2026-09-23"}).json()
    assert body == {"habit_id": hid, "as_of": "2026-09-23", "streak": 3, "checked_in_today": True}


def test_streak_rejects_malformed_as_of(pinned_today):
    hid = _habit_with_checkins([])
    assert client.get(f"/habits/{hid}/streak", params={"as_of": "tomorrow"}).status_code == 422


def test_streak_unknown_habit_404():
    r = client.get("/habits/99999/streak")
    assert r.status_code == 404


def _error_messages(response):
    return " ".join(err["msg"] for err in response.json()["detail"])


@pytest.mark.parametrize("name", ["", "   ", "\t\n"])
def test_create_habit_rejects_blank_name(name):
    r = client.post("/habits", json={"name": name})
    assert r.status_code == 422
    assert "must not be empty" in _error_messages(r)


def test_create_habit_rejects_missing_name():
    r = client.post("/habits", json={})
    assert r.status_code == 422


def test_create_habit_rejects_too_long_name():
    r = client.post("/habits", json={"name": "x" * 101})
    assert r.status_code == 422
    assert "at most 100 characters" in _error_messages(r)


def test_create_habit_strips_whitespace():
    r = client.post("/habits", json={"name": "  Meditate  "})
    assert r.status_code == 200
    assert r.json()["name"] == "Meditate"


@pytest.mark.parametrize(
    "day",
    ["", "yesterday", "22-09-2026", "2026/09/22", "20260922", "2026-9-22", "2026-09-22T10:00"],
)
def test_checkin_rejects_malformed_day(day):
    hid = client.post("/habits", json={"name": "Walk"}).json()["id"]
    r = client.post(f"/habits/{hid}/checkin", json={"day": day})
    assert r.status_code == 422
    assert "YYYY-MM-DD" in _error_messages(r)
    assert client.get(f"/habits/{hid}/checkins").json() == []


@pytest.mark.parametrize("day", ["2026-02-30", "2026-13-01", "2025-02-29"])
def test_checkin_rejects_impossible_date(day):
    hid = client.post("/habits", json={"name": "Journal"}).json()["id"]
    r = client.post(f"/habits/{hid}/checkin", json={"day": day})
    assert r.status_code == 422
    assert "not a real calendar date" in _error_messages(r)


def test_checkin_accepts_leap_day():
    hid = client.post("/habits", json={"name": "Swim"}).json()["id"]
    r = client.post(f"/habits/{hid}/checkin", json={"day": "2024-02-29"})
    assert r.status_code == 200


# ---- fixes from manual review ------------------------------------------------


def _new_habit():
    return client.post("/habits", json={"name": "Review fixes"}).json()["id"]


def test_non_ascii_digits_get_the_format_error():
    hid = _new_habit()
    r = client.post(f"/habits/{hid}/checkin", json={"day": "٢٠٢٦-٠٩-٢٢"})
    assert r.status_code == 422
    assert "YYYY-MM-DD" in r.json()["detail"][0]["msg"]


def test_future_day_rejected():
    hid = _new_habit()
    r = client.post(f"/habits/{hid}/checkin", json={"day": "9999-12-31"})
    assert r.status_code == 422
    assert "future" in r.json()["detail"][0]["msg"]


def test_duplicate_checkin_same_day_is_409_and_not_stored_twice():
    hid = _new_habit()
    assert client.post(f"/habits/{hid}/checkin", json={"day": "2026-09-22"}).status_code == 200
    r = client.post(f"/habits/{hid}/checkin", json={"day": "2026-09-22"})
    assert r.status_code == 409
    assert client.get(f"/habits/{hid}/checkins").json() == ["2026-09-22"]


@pytest.mark.parametrize("name", ["\u200b", " \ufeff ", "\u200b\u200c", "\u034f", "\u3164"])
def test_invisible_only_name_rejected(name):
    assert client.post("/habits", json={"name": name}).status_code == 422


# ---- fixes from CodeRabbit review ---------------------------------------------


def test_compute_streak_at_date_min_does_not_overflow():
    assert compute_streak([], date.min) == 0
    assert compute_streak(["0001-01-01"], date.min) == 1
    assert compute_streak(["0001-01-01", "0001-01-02"], date(1, 1, 2)) == 2
    assert compute_streak(["0001-01-01"], date(1, 1, 2)) == 1  # grace day


@pytest.mark.parametrize("as_of", ["0", "2026-09-22T00:00:00", "20260922", "2026-02-30"])
def test_streak_rejects_non_iso_as_of(pinned_today, as_of):
    hid = _habit_with_checkins([])
    assert client.get(f"/habits/{hid}/streak", params={"as_of": as_of}).status_code == 422


def test_streak_as_of_date_min_returns_zero(pinned_today):
    hid = _habit_with_checkins([])
    r = client.get(f"/habits/{hid}/streak", params={"as_of": "0001-01-01"})
    assert r.status_code == 200 and r.json()["streak"] == 0


def test_name_with_visible_combining_mark_is_kept():
    r = client.post("/habits", json={"name": "Cafe\u0301 visit"})
    assert r.status_code == 200 and r.json()["name"] == "Cafe\u0301 visit"


def test_database_rejects_duplicate_checkin_even_if_app_check_is_bypassed():
    # Simulates the race: insert directly twice, the second must hit the unique index.
    import sqlite3

    import main

    hid = client.post("/habits", json={"name": "Race"}).json()["id"]
    with sqlite3.connect(main.DB_PATH) as conn:
        conn.execute("INSERT INTO checkins (habit_id, day) VALUES (?, ?)", (hid, "2026-09-20"))
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO checkins (habit_id, day) VALUES (?, ?)", (hid, "2026-09-20"))

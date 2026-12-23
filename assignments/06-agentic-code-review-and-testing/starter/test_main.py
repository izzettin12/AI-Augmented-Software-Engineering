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

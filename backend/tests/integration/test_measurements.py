from concurrent.futures import ThreadPoolExecutor
from datetime import date
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import get_settings
from app.services import profile_service
from tests.integration.test_access import ACCOUNT, BASE, ME, login, send


pytestmark = pytest.mark.parametrize("feature_configuration", ["weight_history"], indirect=True)
LOG = BASE + "/stats/body-weight"
ENTRY = BASE + "/body-weight"


@pytest.fixture(autouse=True)
def server_date(monkeypatch):
    monkeypatch.setattr(profile_service, "app_today", lambda: date(2026, 10, 10))


@pytest.fixture
def headers(client):
    assert send(client, "register").status_code == 201
    return login(client)


def add(client, headers, day, kg):
    return client.post(ENTRY, headers=headers, json={"measured_on": day, "weight": kg})


def require_error(reply, status, code, field=None):
    assert reply.status_code == status, reply.text
    error = reply.json()["error"]
    assert error["code"] == code
    if field:
        assert error["details"] == {"field": field}


def test_it11_chronology_and_same_day_profile_upsert(client, headers):
    assert client.get(LOG).json() == []
    older = add(client, headers, "2026-10-09", 70)
    newer = add(client, headers, "2026-10-10", 70.5)
    assert older.status_code == newer.status_code == 201
    assert older.json() == {"id": older.json()["id"], "measured_on": "2026-10-09", "weight": 70}
    changed = client.patch(ENTRY + "/" + str(older.json()["id"]), headers=headers, json={"weight": 69.8})
    assert changed.status_code == 200 and changed.json()["weight"] == 69.8
    require_error(add(client, headers, "2026-10-10", 83), 409, "CONFLICT", "measured_on")
    assert client.get(LOG).json() == [changed.json(), newer.json()]
    assert client.get(ME).json()["current_weight"] == 70.5
    updated = client.patch(ME, headers=headers, json={"current_weight": 71.25, "name": "Участник"})
    assert updated.status_code == 200 and updated.json()["current_weight"] == 71.25
    assert client.get(LOG).json() == [changed.json(), {**newer.json(), "weight": 71.25}]
    assert client.get(ME).json()["name"] == "Участник"


def test_profile_creates_today_only_when_weight_supplied(client, headers):
    assert client.patch(ME, headers=headers, json={"current_weight": None}).status_code == 200
    assert client.patch(ME, headers=headers, json={"goal": "Сила"}).status_code == 200
    assert client.get(LOG).json() == []
    add(client, headers, "2026-10-02", 73)
    assert client.patch(ME, headers=headers, json={"goal": "Техника"}).status_code == 200
    assert len(client.get(LOG).json()) == 1
    assert client.patch(ME, headers=headers, json={"current_weight": 73}).status_code == 200
    rows = client.get(LOG).json()
    assert [(r["measured_on"], r["weight"]) for r in rows] == [("2026-10-02", 73), ("2026-10-10", 73)]
    require_error(client.patch(ME, headers=headers, json={"goal": "Отменить", "current_weight": None}),
                  422, "INVALID_INPUT", "current_weight")
    assert client.get(LOG).json() == rows
    profile = client.get(ME).json()
    assert (profile["goal"], profile["current_weight"]) == ("Техника", 73)


def test_moving_a_date_recalculates_latest_and_conflicts_roll_back(client, headers):
    newer = add(client, headers, "2026-10-09", 71).json()
    older = add(client, headers, "2026-10-08", 70).json()
    assert client.get(ME).json()["current_weight"] == 71
    url = ENTRY + "/" + str(newer["id"])
    for day, status, code in [("2026-10-08", 409, "CONFLICT"), ("2026-10-11", 422, "INVALID_INPUT")]:
        require_error(client.patch(url, headers=headers, json={"measured_on": day, "weight": 80}),
                      status, code, "measured_on")
        assert client.get(LOG).json() == [older, newer]
    moved = client.patch(url, headers=headers, json={"measured_on": "2026-10-04"})
    assert moved.status_code == 200 and moved.json() == {**newer, "measured_on": "2026-10-04"}
    assert client.get(LOG).json() == [moved.json(), older] and client.get(ME).json()["current_weight"] == 70
    require_error(add(client, headers, "2026-10-11", 72), 422, "INVALID_INPUT", "measured_on")
    for patch, field in [({"weight": None}, "weight"), ({"measured_on": None}, "measured_on"),
                         ({"weight": 0}, "weight"), ({}, "body"), ({"user_id": 2}, "user_id")]:
        require_error(client.patch(url, headers=headers, json=patch), 422, "INVALID_INPUT", field)
    assert client.get(LOG).json() == [moved.json(), older]


def test_owner_scope_and_inclusive_date_bounds(client, headers):
    days = ["2026-10-02", "2026-10-05", "2026-10-10"]
    rows = [add(client, headers, d, 70 + i).json() for i, d in enumerate(days)]
    for params, expected in [({"date_to": days[1]}, rows[:2]), ({"date_from": days[1]}, rows[1:]),
                             ({"date_from": days[1], "date_to": days[1]}, rows[1:2]),
                             ({"date_from": "2026-10-11"}, [])]:
        assert client.get(LOG, params=params).json() == expected
    for params, field in [({"date_to": days[0], "date_from": days[-1]}, "date_to"), ({"user_id": 1}, "user_id")]:
        require_error(client.get(LOG, params=params), 422, "INVALID_INPUT", field)
    origin = {"Origin": get_settings().frontend_origin}
    foreign_url = ENTRY + "/" + str(rows[0]["id"])
    with TestClient(client.app) as other:
        assert other.get(LOG).status_code == 401
        assert other.post(ENTRY, headers=origin, json={"measured_on": days[0], "weight": 60}).status_code == 401
        account = {**ACCOUNT, "email": "second@example.test"}
        send(other, "register", account)
        token = send(other, "login", account).headers["X-CSRF-Token"]
        auth = {**origin, "X-CSRF-Token": token}
        assert other.get(LOG).json() == []
        assert other.patch(foreign_url, headers=origin, json={"weight": 99}).status_code == 403
        hidden = other.patch(foreign_url, headers=auth, json={"weight": 99})
        missing = other.patch(ENTRY + "/99999", headers=auth, json={"weight": 99})
        require_error(hidden, 404, "NOT_FOUND")
        assert hidden.json() == missing.json()
        assert add(other, auth, days[0], 60).status_code == 201
        assert other.get(ME).json()["current_weight"] == 60
    assert client.get(LOG).json() == rows


def test_failed_profile_write_rolls_back_measurement_and_profile(client, headers, db_engine):
    add(client, headers, "2026-10-10", 70)
    with db_engine.begin() as db:
        db.execute(text("ALTER TABLE profiles ADD CONSTRAINT test_weight_write CHECK (current_weight < 80)"))
    assert client.patch(ME, json={"current_weight": 85, "name": "Отменено"}, headers=headers).status_code == 500
    row, = client.get(LOG).json()
    assert row["weight"] == 70 and client.get(ME).json()["name"] == ""
    assert client.patch(ENTRY + "/" + str(row["id"]), json={"weight": 85}, headers=headers).status_code == 500
    assert client.get(LOG).json() == [row] and client.get(ME).json()["current_weight"] == 70


def test_two_owner_sessions_serialize_concurrent_writes(client, headers):
    with TestClient(client.app) as second, ThreadPoolExecutor(max_workers=2) as pool:
        other = login(second)

        def race(one, two):
            barrier = Barrier(2)
            def submit(operation):
                barrier.wait(timeout=10)
                return operation().status_code
            return [future.result(timeout=20) for future in [pool.submit(submit, one), pool.submit(submit, two)]]

        assert sorted(race(lambda: add(client, headers, "2026-10-07", 68),
                           lambda: add(second, other, "2026-10-07", 69))) == [201, 409]
        assert race(lambda: add(client, headers, "2026-10-08", 70),
                    lambda: add(second, other, "2026-10-09", 71)) == [201, 201]
        assert client.get(ME).json()["current_weight"] == 71
        codes = race(lambda: client.patch(ME, headers=headers, json={"current_weight": 72}),
                     lambda: add(second, other, "2026-10-10", 89))
        assert codes[0] == 200 and codes[1] in (201, 409)
    rows = client.get(LOG).json()
    assert len(rows) == 4 and rows[-1]["weight"] == client.get(ME).json()["current_weight"] == 72

import json

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import Workout, WorkoutExercise, WorkoutSet
from tests.integration.test_access import ACCOUNT, BASE, login, send


WORKOUTS = BASE + "/workouts"
SUMMARY = BASE + "/stats/summary"


def attempt(number, reps, weight):
    return {"set_number": number, "repetitions": reps, "weight": weight}


def activity(exercise=10, position=1, sets=None):
    return {"exercise_id": exercise, "position": position,
            "sets": sets if sets is not None else [attempt(1, 10, 30)]}


def session_body(day="2026-10-09", comment="Вечерняя", entries=None):
    return {"date": day, "comment": comment, "exercises": entries if entries is not None else [activity()]}


def counts(engine):
    with Session(engine) as db:
        return tuple(db.scalar(sa.select(sa.func.count()).select_from(model))
                     for model in (Workout, WorkoutExercise, WorkoutSet))


@pytest.fixture
def headers(client):
    assert send(client, "register").status_code == 201
    return login(client)


def test_it08_create_and_read_all_sets(client, headers, db_engine):
    catalog = client.get(BASE + "/exercises").json()["items"]
    press = next(item["id"] for item in catalog if item["name"] == "Жим гантелей")
    body = session_body(entries=[activity(press, sets=[attempt(1, 10, 30), attempt(2, 8, 30), attempt(3, 6, 32)])])
    assert client.get(WORKOUTS).json() == {"items": []}
    response = client.post(WORKOUTS, headers=headers, json=body)
    assert response.status_code == 201, response.text
    saved = response.json()
    assert set(saved) == {"id", "date", "comment", "exercises"}
    assert saved["date"] == body["date"] and saved["comment"] == body["comment"]
    entry, = saved["exercises"]
    assert set(entry) == {"id", "exercise_id", "exercise_name", "position", "sets"}
    assert entry["exercise_name"] == "Жим гантелей" and entry["exercise_id"] == press
    assert [(s["set_number"], s["repetitions"], s["weight"]) for s in entry["sets"]] == [(1, 10, 30), (2, 8, 30), (3, 6, 32)]
    assert all(set(s) == {"id", "set_number", "repetitions", "weight"} and s["id"] > 0 for s in entry["sets"])
    with TestClient(client.app) as fresh:
        login(fresh)
        assert fresh.get(f"{WORKOUTS}/{saved['id']}").json() == saved
    assert counts(db_engine) == (1, 1, 3)
    assert client.get(WORKOUTS).json() == {"items": [{"id": saved["id"], "date": body["date"], "comment": "Вечерняя",
                                                     "exercise_count": 1, "set_count": 3}]}
    assert client.get(SUMMARY).json()["workout_count"] == 1


def test_positions_and_history_sort_by_date_then_id(client, headers):
    repeated = [activity(10, 7, [attempt(3, 2, 12.55), attempt(1, 0, 0)]), activity(10, 2)]
    first, earlier, latest = [client.post(WORKOUTS, headers=headers, json=payload).json() for payload in (
        session_body(comment="Первая"), session_body("2026-10-02"), session_body(comment=None, entries=repeated))]
    assert latest["comment"] is None
    assert [entry["position"] for entry in latest["exercises"]] == [2, 7]
    assert [s["set_number"] for s in latest["exercises"][1]["sets"]] == [1, 3]
    assert latest["exercises"][1]["sets"][1]["weight"] == 12.55
    assert isinstance(latest["exercises"][1]["sets"][1]["weight"], (int, float))
    history = client.get(WORKOUTS).json()["items"]
    assert [w["id"] for w in history] == [latest["id"], first["id"], earlier["id"]]
    assert [(w["exercise_count"], w["set_count"]) for w in history] == [(2, 3), (1, 1), (1, 1)]


def test_json_decimal_precision_is_checked_before_rounding(client, headers, db_engine):
    template = json.dumps(session_body(entries=[activity(sets=[attempt(1, 8, "WEIGHT")])]))
    def post(number):
        return client.post(WORKOUTS, headers={**headers, "Content-Type": "application/json"},
                           content=template.replace('"WEIGHT"', number))

    rejected = post("12.5000000000000000000000000000000001")
    assert rejected.status_code == 422
    assert rejected.json()["error"]["details"]["field"] == "exercises.0.sets.0.weight"
    assert counts(db_engine) == (0, 0, 0)
    saved = post("12.5000000000000000000000000000000000")
    assert saved.status_code == 201
    assert saved.json()["exercises"][0]["sets"][0]["weight"] == 12.5


def test_it04_foreign_details_and_unknown_id_are_indistinguishable(client, headers):
    own = client.post(WORKOUTS, headers=headers, json=session_body()).json()
    path = f"{WORKOUTS}/{own['id']}"
    with TestClient(client.app) as other:
        credentials = {**ACCOUNT, "email": "other@example.test"}
        assert send(other, "register", credentials).status_code == 201
        csrf = send(other, "login", credentials).headers["X-CSRF-Token"]
        other_headers = {"Origin": get_settings().frontend_origin, "X-CSRF-Token": csrf}
        assert other.get(WORKOUTS).json() == {"items": []}
        hidden = other.get(path)
        missing = other.get(f"{WORKOUTS}/999999")
        assert hidden.status_code == missing.status_code == 404 and hidden.json() == missing.json()
        created = other.post(WORKOUTS, headers=other_headers, json=session_body(comment="Своя"))
        assert created.status_code == 201
        assert other.get(SUMMARY).json() == {"workout_count": 1}
    assert client.get(path).json() == own
    assert [row["id"] for row in client.get(WORKOUTS).json()["items"]] == [own["id"]]


def test_it05_write_denials_do_not_create_rows(client, headers, db_engine):
    origin = {"Origin": get_settings().frontend_origin}
    body = session_body()
    with TestClient(client.app) as guest:
        assert guest.post(WORKOUTS, headers=origin, json=body).status_code == 401
        assert guest.get(WORKOUTS).status_code == 401
        assert guest.get(WORKOUTS + "/1").status_code == 401
    for controls in [origin, {**headers, "Origin": "http://other.test"}, {**origin, "X-CSRF-Token": "wrong"}]:
        assert client.post(WORKOUTS, headers=controls, json=body).status_code == 403
    owner = client.post(WORKOUTS, headers=headers, json={**body, "user_id": 1})
    assert owner.status_code == 422 and owner.json()["error"]["details"]["field"] == "user_id"
    assert counts(db_engine) == (0, 0, 0)


def test_it20_error_field_and_unknown_exercise(client, headers, db_engine):
    for entries, code, field in [
        ([activity(sets=[attempt(1, 10, 30), attempt(2, 8, -5)])], 422, "exercises.0.sets.1.weight"),
        ([activity(sets=[attempt(1, 0, 0), attempt(1, 8, 5)])], 422, "exercises.0.sets.1.set_number"),
        ([activity(), activity(11)], 422, "exercises.1.position"),
        ([activity(), activity(999999, 2)], 404, "exercises.1.exercise_id"),
        ([activity(sets=[])], 422, "exercises.0.sets"),
    ]:
        rejected = client.post(WORKOUTS, headers=headers, json=session_body(entries=entries))
        assert rejected.status_code == code
        error = rejected.json()["error"]
        assert error["code"] == ("INVALID_INPUT" if code == 422 else "NOT_FOUND")
        assert error["details"] == {"field": field}
    assert counts(db_engine) == (0, 0, 0)


@pytest.mark.parametrize(("table", "unavailable"), [("workout_exercises", False), ("workout_sets", False),
                                                      ("workout_sets", True)])
def test_it09_failure_after_child_insert_rolls_back(client, headers, db_engine, table, unavailable):
    baseline = client.post(WORKOUTS, headers=headers, json=session_body()).json()
    before = counts(db_engine)
    reached = []
    def fail_after_write(conn, cursor, statement, parameters, context, executemany):
        if statement.startswith("INSERT INTO " + table + " "):
            reached.append(table)
            if unavailable:
                raise sa.exc.OperationalError(None, None, OSError("controlled disconnect"), connection_invalidated=True)
            raise sa.exc.SQLAlchemyError("controlled write failure")
    sa.event.listen(db_engine, "after_cursor_execute", fail_after_write)
    try:
        reply = client.post(WORKOUTS, headers=headers, json=session_body(entries=[activity(), activity(11, 2)]))
    finally:
        sa.event.remove(db_engine, "after_cursor_execute", fail_after_write)
    assert reached
    assert reply.status_code == (503 if unavailable else 500)
    assert reply.json()["error"]["code"] == ("STORAGE_UNAVAILABLE" if unavailable else "DATABASE_ERROR")
    assert counts(db_engine) == before
    assert client.get(SUMMARY).json()["workout_count"] == 1
    assert client.get(f"{WORKOUTS}/{baseline['id']}").json() == baseline

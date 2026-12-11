from concurrent.futures import ThreadPoolExecutor
from datetime import date
from threading import Barrier

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import Workout, WorkoutExercise, WorkoutSet
from tests.integration.test_access import ACCOUNT, BASE, login, send


PROGRAMS = BASE + "/programs"
EXERCISES = BASE + "/exercises"


def item(exercise=10, position=1, sets=3, reps=10):
    return dict(exercise_id=exercise, position=position, planned_sets=sets, planned_reps=reps)


def draft(plan):
    return [{k: v for k, v in entry.items() if k != "name"} for entry in plan["exercises"]]


@pytest.fixture
def headers(client):
    assert send(client, "register").status_code == 201
    return login(client)


def create(client, headers, name="Тренировка груди", entries=()):
    reply = client.post(PROGRAMS, headers=headers, json={"name": name, "exercises": list(entries)})
    assert reply.status_code == 201, reply.text
    return reply.json()


def test_catalog_and_access(client, headers):
    rows = client.get(EXERCISES).json()["items"]
    assert {row["id"] for row in rows} == set(range(10, 16))
    assert [row["name"] for row in rows] == sorted(row["name"] for row in rows)
    assert {row["load_type"] for row in rows} == {"external", "bodyweight"}
    assert all(set(row) == {"id", "name", "description", "load_type"} for row in rows)
    assert client.get(EXERCISES, params={"search": "Жим"}).status_code == 422
    with TestClient(client.app) as guest:
        assert guest.get(EXERCISES).status_code == 401
        assert guest.get(PROGRAMS).status_code == 401
    origin = {"Origin": get_settings().frontend_origin}
    assert client.post(PROGRAMS, headers=origin, json={"name": "План"}).status_code == 403
    assert client.get(PROGRAMS).json() == []


def test_it06_full_edit_and_stale_revision(client, headers):
    plan = create(client, headers, entries=[item(), item(11, 2, 2, 12)])
    path = f"{PROGRAMS}/{plan['id']}"
    assert client.get(path).json() == plan
    a, b = draft(plan)
    payload = {"expected_revision": plan["revision"], "name": "  Тяга и жим  ",
               "exercises": [{**b, "position": 1}, {**a, "position": 2, "planned_reps": 8}]}
    reply = client.patch(path, headers=headers, json=payload)
    assert reply.status_code == 200
    saved = reply.json()
    assert saved["name"] == "Тяга и жим" and saved["revision"] != plan["revision"]
    assert [row["id"] for row in saved["exercises"]] == [b["id"], a["id"]]
    assert saved["exercises"][1]["planned_reps"] == 8
    stale = client.patch(path, headers=headers, json={"expected_revision": plan["revision"], "exercises": [a]})
    assert stale.status_code == 409 and stale.json()["error"]["code"] == "CONFLICT"
    assert client.get(path).json() == saved
    assert client.get(PROGRAMS).json() == [{"name": "Тяга и жим", "id": plan["id"], "exercise_count": 2}]
    assert client.patch(path, headers=headers, json={"name": "Новая"}).json()["exercises"] == saved["exercises"]


def test_concurrent_edits_from_independent_sessions(client, headers):
    plan = create(client, headers, entries=[item()])
    path = f"{PROGRAMS}/{plan['id']}"
    ready = Barrier(2)

    def submit(name):
        with TestClient(client.app) as browser:
            csrf = login(browser)
            initial = browser.get(path).json()
            ready.wait(timeout=10)
            reply = browser.patch(path, headers=csrf, json={"name": name, "exercises": draft(initial),
                                                            "expected_revision": initial["revision"]})
            return reply.status_code, name

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = dict(pool.map(submit, ["Первая правка", "Вторая правка"]))
    assert set(outcomes) == {200, 409}
    assert client.get(path).json()["name"] == outcomes[200]


def test_it07_database_failure_rolls_back_program(client, headers, db_engine):
    plan = create(client, headers, entries=[item(), item(11, 2)])
    path = f"{PROGRAMS}/{plan['id']}"
    entries = draft(plan)
    entries[0]["planned_sets"] = 5
    entries[1]["position"] = 3
    def fail_after_update(conn, cursor, statement, parameters, context, executemany):
        if statement.startswith("UPDATE program_exercises"):
            raise sa.exc.SQLAlchemyError("simulated failure after row update")
    sa.event.listen(db_engine, "after_cursor_execute", fail_after_update)
    try:
        failed = client.patch(path, headers=headers, json={"name": "Не сохранится", "exercises": entries,
                                                          "expected_revision": plan["revision"]})
        assert failed.status_code == 500 and failed.json()["error"]["code"] == "DATABASE_ERROR"
    finally:
        sa.event.remove(db_engine, "after_cursor_execute", fail_after_update)
    assert client.get(path).json() == plan


def test_it19_individual_operations_and_position_conflict(client, headers):
    plan = create(client, headers)
    path = f"{PROGRAMS}/{plan['id']}"
    entry_path = path + "/exercises"
    added = client.post(entry_path, headers=headers, json=item())
    assert added.status_code == 201
    first = added.json()["exercises"][0]
    entry = entry_path + "/" + str(first["id"])
    changed = client.patch(entry, headers=headers, json={"planned_reps": 8})
    assert changed.status_code == 200 and changed.json()["exercises"][0]["planned_reps"] == 8
    assert client.post(entry_path, headers=headers, json=item()).status_code == 409
    duplicate = client.post(entry_path, headers=headers, json=item(position=3))
    assert duplicate.status_code == 201
    assert client.patch(entry, headers=headers, json={"position": 3}).status_code == 409
    assert client.patch(entry, headers=headers, json={"position": 2, "planned_reps": 0}).status_code == 200
    assert client.patch(entry, headers=headers, json={}).status_code == 422
    assert client.patch(entry, headers=headers, json={"exercise_id": 15}).status_code == 422
    assert client.post(entry_path, headers=headers, json=item(999, 4)).status_code == 404
    other = create(client, headers, name="Другой план")
    assert client.delete(f"{PROGRAMS}/{other['id']}/exercises/{first['id']}", headers=headers).status_code == 404
    assert client.delete(entry, headers=headers).status_code == 200
    assert client.delete(entry, headers=headers).status_code == 404
    last = duplicate.json()["exercises"][1]["id"]
    empty = client.delete(f"{entry_path}/{last}", headers=headers).json()
    assert empty["exercises"] == [] and client.get(path).json() == empty


def test_it04_owner_and_invalid_rows(client, headers):
    plan = create(client, headers, entries=[item()])
    other = create(client, headers, name="Другой план", entries=[item()])
    path = f"{PROGRAMS}/{plan['id']}"
    entry = draft(plan)[0]
    with TestClient(client.app) as second:
        details = {**ACCOUNT, "email": "second@example.test"}
        send(second, "register", details)
        csrf = send(second, "login", details).headers["X-CSRF-Token"]
        b = {"Origin": get_settings().frontend_origin, "X-CSRF-Token": csrf}
        assert second.get(PROGRAMS).json() == []
        assert second.get(path).status_code == 404
        assert second.patch(path, headers=b, json={"name": "Чужая"}).status_code == 404
        assert second.post(path + "/exercises", headers=b, json=item()).status_code == 404
        assert second.delete(f"{path}/exercises/{entry['id']}", headers=b).status_code == 404
    for entries, status, field in [([entry, {**entry, "position": 2}], 422, "exercises.1.id"),
                                   ([entry, item(11)], 422, "exercises.1.position"),
                                   (draft(other), 404, "exercises.0.id"),
                                   ([item(91919)], 404, "exercises.0.exercise_id")]:
        r = client.patch(path, headers=headers, json={"name": "Не сохранять", "expected_revision": plan["revision"],
                                                      "exercises": entries})
        assert r.status_code == status and r.json()["error"]["details"]["field"] == field
        assert client.get(path).json() == plan
    failed_create = client.post(PROGRAMS, headers=headers, json={"name": "Ошибка", "exercises": [item(), item(91919, 2)]})
    assert failed_create.status_code == 404
    assert len(client.get(PROGRAMS).json()) == 2


def test_detail_read_and_full_replacement(client, headers, db_engine):
    plan = create(client, headers, entries=[item(), item(11, 2)])
    path = f"{PROGRAMS}/{plan['id']}"
    initial = draft(plan)
    statements = []
    def trace(connection, cursor, statement, parameters, context, executemany):
        if statement.lstrip().startswith("SELECT") and "auth_sessions" not in statement:
            statements.append(statement)
    sa.event.listen(db_engine, "before_cursor_execute", trace)
    try:
        assert client.get(path).json() == plan
    finally:
        sa.event.remove(db_engine, "before_cursor_execute", trace)
    assert len(statements) == 1
    assert all(table in statements[0] for table in ("programs", "program_exercises", "exercises"))
    reply = client.patch(path, headers=headers, json={"exercises": [item(10, 1), initial[1]],
                                                      "expected_revision": plan["revision"]})
    assert reply.status_code == 200
    new, retained = reply.json()["exercises"]
    assert new["id"] != initial[0]["id"] and retained["id"] == initial[1]["id"]
    assert client.patch(f"{path}/exercises/{initial[0]['id']}", headers=headers, json={"planned_sets": 2}).status_code == 404


def test_plan_changes_preserve_recorded_workout(client, headers, db_engine):
    user_id = client.get(BASE + "/users/me").json()["id"]
    with Session(db_engine) as db, db.begin():
        workout = Workout(user_id=user_id, date=date(2026, 10, 9), comment="Контрольная")
        db.add(workout)
        db.flush()
        activity = WorkoutExercise(workout_id=workout.id, exercise_id=10, position=1)
        db.add(activity)
        db.flush()
        for i, (weight, reps) in enumerate([(30, 10), (30, 8), (32, 6)], 1):
            db.add(WorkoutSet(workout_exercise_id=activity.id, set_number=i, repetitions=reps, weight=weight))
    plan = create(client, headers, entries=[item()])
    path = f"{PROGRAMS}/{plan['id']}"
    saved = client.patch(path, headers=headers, json={"expected_revision": plan["revision"],
                                                      "exercises": [{**draft(plan)[0], "planned_reps": 8}, item(11, 2, 2, 12)]})
    assert saved.status_code == 200
    cleared = client.patch(path, headers=headers, json={"expected_revision": saved.json()["revision"], "exercises": []})
    assert cleared.status_code == 200 and cleared.json()["exercises"] == []
    assert client.get(BASE + "/stats/summary").json() == {"workout_count": 1}
    history = client.get(BASE + "/workouts").json()["items"]
    assert len(history) == 1 and history[0]["date"] == "2026-10-09" and history[0]["set_count"] == 3
    with Session(db_engine) as db:
        rows = db.execute(sa.select(WorkoutExercise.exercise_id, WorkoutSet.weight, WorkoutSet.repetitions)
                          .join(WorkoutSet).order_by(WorkoutSet.set_number)).all()
        assert rows == [(10, 30, 10), (10, 30, 8), (10, 32, 6)]

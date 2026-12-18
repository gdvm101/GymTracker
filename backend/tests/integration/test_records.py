from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.db.models import Exercise
from app.repositories.users import UsersRepository
from tests.integration.test_access import ACCOUNT, BASE, login, send
from tests.integration.test_workouts import SUMMARY, WORKOUTS, activity, attempt, counts, session_body


pytestmark = pytest.mark.parametrize("feature_configuration", ["records"], indirect=True)
RECORDS = BASE + "/stats/records"


@pytest.fixture
def headers(client):
    assert send(client, "register").status_code == 201
    return login(client)


def save(client, headers, *entries, day="2026-10-09"):
    response = client.post(WORKOUTS, headers=headers, json=session_body(day, entries=list(entries)))
    assert response.status_code == 201, response.text
    return response.json()


def maxima(client):
    response = client.get(RECORDS)
    assert response.status_code == 200, response.text
    assert set(response.json()) == {"items"}
    return response.json()["items"]


def test_it14_records_baseline_improvement_and_equality(client, headers):
    assert maxima(client) == []
    first = save(client, headers, activity(sets=[attempt(1, 10, 30), attempt(2, 8, 30), attempt(3, 6, 32)]))
    assert first["new_records"] == []
    expected = {"exercise_id": 10, "exercise_name": "Жим гантелей", "max_weight": 32}
    assert maxima(client) == [expected]
    second = save(client, headers, activity(sets=[attempt(1, 8, 34), attempt(2, 6, 34)]), day="2026-10-10")
    expected["max_weight"] = 34
    assert second["new_records"] == maxima(client) == [expected]
    assert save(client, headers, activity(sets=[attempt(1, 5, 34)]), day="2026-10-11")["new_records"] == []
    assert save(client, headers, activity(sets=[attempt(1, 10, 33)]))["new_records"] == []
    assert maxima(client) == [expected]
    details = client.get(f"{WORKOUTS}/{second['id']}").json()
    assert details == {k: v for k, v in second.items() if k != "new_records"}
    assert client.get(SUMMARY).json()["workout_count"] == 4


def test_records_by_exercise_filter_reps_and_load_type_and_use_saved_order(client, headers):
    seed = save(client, headers,
                activity(10, 1, [attempt(1, 1, 30.24), attempt(2, 0, 99999.99)]),
                activity(11, 2, [attempt(1, 2, 0)]), activity(14, 3, [attempt(1, 4, 85)]),
                activity(12, 4, [attempt(1, 0, 90)]))
    assert seed["new_records"] == []
    assert {r["exercise_id"]: r["max_weight"] for r in maxima(client)} == {10: 30.24, 11: 0}
    # The newly saved workout is backdated. Its two entries for exercise 10 yield one record.
    changed = save(client, headers, activity(10, 8, [attempt(1, 1, 30.25), attempt(2, 0, 999)]),
                   activity(14, 2, [attempt(1, 8, 99)]), activity(10, 4, [attempt(1, 3, 30.27)]),
                   activity(11, 5, [attempt(1, 2, 0.01)]), activity(12, 6, [attempt(1, 2, 20)]),
                   day="2026-09-28")
    assert [(r["exercise_id"], r["max_weight"]) for r in changed["new_records"]] == [(10, 30.27), (11, 0.01)]
    assert {r["exercise_id"]: r["max_weight"] for r in maxima(client)} == {10: 30.27, 11: 0.01, 12: 20}
    assert save(client, headers, activity(10, 1, [attempt(1, 0, 99999.99)]))["new_records"] == []


def test_records_are_private_and_all_time(client, headers):
    save(client, headers, activity())
    with TestClient(client.app) as second:
        assert second.get(RECORDS).status_code == 401
        credentials = {**ACCOUNT, "email": "other@example.test"}
        send(second, "register", credentials)
        session = send(second, "login", credentials)
        other = {"Origin": get_settings().frontend_origin, "X-CSRF-Token": session.headers["X-CSRF-Token"]}
        assert maxima(second) == []
        assert save(second, other, activity(sets=[attempt(1, 10, 80)]))["new_records"] == []
        assert maxima(second)[0]["max_weight"] == 80
    assert save(client, headers, activity(sets=[attempt(1, 1, 31)]))["new_records"][0]["max_weight"] == 31
    for extra in ("date_from", "exercise_id", "user_id"):
        response = client.get(RECORDS, params={extra: "1"})
        assert response.status_code == 422 and response.json()["error"]["details"]["field"] == extra
    assert maxima(client)[0]["max_weight"] == 31


def test_equal_exercise_names_have_independent_maxima(client, headers, db_engine):
    with db_engine.begin() as db:
        other_id = db.scalar(sa.insert(Exercise).values(name="Жим гантелей", load_type="external").returning(Exercise.id))
    save(client, headers, activity(10, 1, [attempt(1, 1, 30)]), activity(other_id, 2, [attempt(1, 1, 12)]))
    changed = save(client, headers, activity(other_id, 1, [attempt(1, 1, 13)]))
    assert [r["exercise_id"] for r in changed["new_records"]] == [other_id]
    assert [(r["exercise_id"], r["max_weight"]) for r in maxima(client)] == [(10, 30), (other_id, 13)]


def test_record_is_not_published_if_transaction_fails_at_commit(client, headers, db_engine):
    save(client, headers, activity())
    with db_engine.begin() as db:
        db.execute(sa.text("""
            CREATE FUNCTION fail_record_commit() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN RAISE EXCEPTION 'test commit failure'; END $$"""))
        db.execute(sa.text("""CREATE CONSTRAINT TRIGGER test_records_rollback
            AFTER INSERT ON workout_sets DEFERRABLE INITIALLY DEFERRED FOR EACH ROW
            EXECUTE FUNCTION fail_record_commit()"""))
    data = activity(sets=[attempt(1, 7, 32.5)])
    failed = client.post(WORKOUTS, headers=headers, json=session_body(entries=[data]))
    assert failed.status_code == 500 and failed.json()["error"]["code"] == "DATABASE_ERROR"
    assert "new_records" not in failed.json()
    assert counts(db_engine) == (1, 1, 1) and maxima(client)[0]["max_weight"] == 30
    with db_engine.begin() as db:
        db.execute(sa.text("DROP TRIGGER test_records_rollback ON workout_sets"))
    assert save(client, headers, data)["new_records"] == maxima(client)
    assert maxima(client)[0]["max_weight"] == 32.5


def test_equal_improvements_from_two_sessions_announce_once(client, headers, monkeypatch):
    save(client, headers, activity(sets=[attempt(1, 5, 32)]))
    with TestClient(client.app) as other, ThreadPoolExecutor(max_workers=2) as workers:
        second_headers = login(other)
        barrier = Barrier(2)
        lock = UsersRepository.lock_user

        def together(repo, user_id):
            barrier.wait(timeout=10)
            return lock(repo, user_id)

        monkeypatch.setattr(UsersRepository, "lock_user", together)
        entry = activity(sets=[attempt(1, 5, 34)])
        jobs = [workers.submit(save, http, auth, entry) for http, auth in [(client, headers), (other, second_headers)]]
        replies = [job.result(timeout=20) for job in jobs]
    assert sorted(len(reply["new_records"]) for reply in replies) == [0, 1]
    assert len({reply["id"] for reply in replies}) == 2
    assert maxima(client)[0]["max_weight"] == 34 and client.get(SUMMARY).json()["workout_count"] == 3

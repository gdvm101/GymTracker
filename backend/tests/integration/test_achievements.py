from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import Barrier

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.models import Workout
from app.repositories.social import SocialRepository
from app.repositories.training import TrainingRepository
from app.repositories.users import UsersRepository
from app.schemas.training import WorkoutCreateDTO
from app.services.achievements_service import AchievementsService
from tests.integration.test_access import ACCOUNT, BASE, ME, login, send
from tests.integration.test_workouts import SUMMARY, WORKOUTS, activity, attempt, counts, session_body


AWARDS = BASE + "/achievements"
RECORDS = BASE + "/stats/records"


@pytest.fixture
def headers(client):
    assert send(client, "register").status_code == 201
    return login(client)


def save(client, headers, body=None):
    result = client.post(WORKOUTS, headers=headers, json=body if body is not None else session_body())
    assert result.status_code == 201, result.text
    return result.json()


def awards(client):
    result = client.get(AWARDS)
    assert result.status_code == 200, result.text
    return result.json()


@pytest.mark.parametrize("feature_configuration", ["records,achievements"], indirect=True)
def test_it14_first_award_and_record_have_independent_receipts(client, headers):
    assert awards(client) == []
    first = save(client, headers, session_body(comment=None, entries=[activity(sets=[attempt(1, 6, 32)])]))
    award, = first["new_achievements"]
    assert set(award) == {"code", "title", "awarded_at"}
    assert (award["code"], award["title"]) == ("workout_1", "Первая тренировка")
    assert datetime.fromisoformat(award["awarded_at"]).utcoffset() is not None
    assert first["new_records"] == [] and first["comment"] is None
    second = save(client, headers, session_body("2026-10-10", entries=[activity(sets=[attempt(1, 8, 34)])]))
    assert second["new_records"] == client.get(RECORDS).json()["items"]
    assert second["new_records"][0]["max_weight"] == 34 and second["new_achievements"] == []
    repeat = save(client, headers, session_body("2026-10-11", entries=[activity(sets=[attempt(1, 5, 34)])]))
    assert repeat["new_achievements"] == repeat["new_records"] == []
    assert awards(client) == [award]
    details = client.get(f"{WORKOUTS}/{first['id']}").json()
    assert details == {key: value for key, value in first.items() if key not in {"new_records", "new_achievements"}}


@pytest.mark.parametrize("feature_configuration", ["achievements"], indirect=True)
def test_one_ten_and_hundred_count_workouts_not_sets_dates_or_weight(client, headers, db_engine):
    body = session_body(entries=[activity(14, sets=[attempt(1, 0, 0), attempt(2, 5, 0)]), activity(10, 2)])
    grants = []
    for number in range(1, 102):
        saved = save(client, headers, body)
        assert "new_records" not in saved
        fresh = saved["new_achievements"]
        expected = [f"workout_{number}"] if number in (1, 10, 100) else []
        assert [a["code"] for a in fresh] == expected
        grants.extend(fresh)
    assert [a["title"] for a in grants] == ["Первая тренировка", "10 тренировок", "100 тренировок"]
    assert awards(client) == list(reversed(grants))
    assert client.get(SUMMARY).json()["workout_count"] == 101
    with db_engine.begin() as db:
        db.execute(sa.delete(Workout).where(Workout.user_id == client.get(ME).json()["id"]))
    assert client.get(SUMMARY).json()["workout_count"] == 0
    assert save(client, headers)["new_achievements"] == []
    assert awards(client) == list(reversed(grants))


@pytest.mark.parametrize("feature_configuration", ["achievements"], indirect=True)
def test_previous_workouts_count_on_next_save_and_reprocessing_keeps_original_dates(client, headers, db_engine):
    user_id = client.get(ME).json()["id"]
    old = WorkoutCreateDTO.model_validate(session_body("2026-10-15"))
    with Session(db_engine) as db, db.begin():
        training = TrainingRepository(db)
        for _ in range(9):
            training.insert_workout(user_id, old)
    assert awards(client) == []   # R27 reads persisted grants.
    fresh = save(client, headers, session_body("2026-10-01"))["new_achievements"]
    assert [a["code"] for a in fresh] == ["workout_1", "workout_10"]
    assert len({a["awarded_at"] for a in fresh}) == 1
    assert awards(client) == fresh  # Same timestamp, ordered by code.
    with Session(db_engine) as db, db.begin():
        repo = SocialRepository(db)
        assert AchievementsService(repo).award_for_workout(user_id, 10) == []
        assert repo.insert_awards(user_id, ["workout_1"]) == []
    assert awards(client) == fresh


@pytest.mark.parametrize("feature_configuration", ["achievements"], indirect=True)
def test_read_and_award_are_scoped_to_the_authenticated_athlete(client, headers, db_engine):
    assert client.post(WORKOUTS, json=session_body()).status_code == 403
    for key, value in [("user_id", 7), ("new_achievements", [{"code": "workout_100"}])]:
        assert client.post(WORKOUTS, headers=headers, json={**session_body(), key: value}).status_code == 422
    assert counts(db_engine) == (0, 0, 0) and awards(client) == []
    first = save(client, headers)["new_achievements"]
    with TestClient(client.app) as other:
        assert other.get(AWARDS).status_code == 401
        credentials = {**ACCOUNT, "email": "another@example.test"}
        assert send(other, "register", credentials).status_code == 201
        second = send(other, "login", credentials)
        assert awards(other) == []
        for query in ({"user_id": client.get(ME).json()["id"]}, {"code": "workout_1"}):
            denied = other.get(AWARDS, params=query)
            assert denied.status_code == 422 and denied.json()["error"]["code"] == "INVALID_INPUT"
        other_headers = {**headers, "X-CSRF-Token": second.headers["X-CSRF-Token"]}
        own = save(other, other_headers)["new_achievements"]
        assert awards(other) == own and [a["code"] for a in own] == ["workout_1"]
    assert awards(client) == first


@pytest.mark.parametrize("feature_configuration", ["records,achievements"], indirect=True)
@pytest.mark.parametrize("deferred", [False, True], ids=["award_insert", "commit"])
def test_award_failure_rolls_back_the_entire_workout_and_allows_retry(client, headers, db_engine, deferred):
    with db_engine.begin() as db:
        db.execute(sa.text("""CREATE FUNCTION reject_award() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN RAISE EXCEPTION 'controlled award failure'; END $$"""))
        trigger = ("CONSTRAINT TRIGGER reject_grant AFTER INSERT ON user_achievements DEFERRABLE INITIALLY DEFERRED"
                   if deferred else "TRIGGER reject_grant BEFORE INSERT ON user_achievements")
        db.execute(sa.text("CREATE " + trigger + " FOR EACH ROW EXECUTE FUNCTION reject_award()"))
    failed = client.post(WORKOUTS, headers=headers, json=session_body())
    assert failed.status_code == 500 and failed.json()["error"]["code"] == "DATABASE_ERROR"
    assert "new_achievements" not in failed.json() and "new_records" not in failed.json()
    assert counts(db_engine) == (0, 0, 0) and awards(client) == []
    assert client.get(RECORDS).json()["items"] == []
    with db_engine.begin() as db:
        db.execute(sa.text("DROP TRIGGER reject_grant ON user_achievements"))
    saved = save(client, headers)
    assert counts(db_engine) == (1, 1, 1) and saved["new_achievements"] == awards(client)
    assert [a["code"] for a in awards(client)] == ["workout_1"]


@pytest.mark.parametrize("feature_configuration", ["achievements"], indirect=True)
@pytest.mark.parametrize(("before", "code"), [(0, "workout_1"), (8, "workout_10")])
def test_two_simultaneous_saves_cross_a_milestone_once(client, headers, db_engine, monkeypatch, before, code):
    for _ in range(before):
        save(client, headers)
    with TestClient(client.app) as other, ThreadPoolExecutor(max_workers=2) as workers:
        second_headers = login(other)
        barrier = Barrier(2)
        lock = UsersRepository.lock_user

        def together(repo, user_id):
            barrier.wait(timeout=10)
            return lock(repo, user_id)

        monkeypatch.setattr(UsersRepository, "lock_user", together)
        jobs = [workers.submit(save, http, auth) for http, auth in [(client, headers), (other, second_headers)]]
        responses = [job.result(timeout=20) for job in jobs]
    assert len({r["id"] for r in responses}) == 2
    assert [a["code"] for r in responses for a in r["new_achievements"]] == [code]
    assert counts(db_engine) == (before + 2,) * 3
    assert [a["code"] for a in awards(client)].count(code) == 1

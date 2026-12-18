import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from app.repositories.training import TrainingRepository
from tests.integration.test_access import ACCOUNT, BASE, login, send
from tests.integration.test_workouts import WORKOUTS, activity, attempt, counts, session_body


FEATURES = "history_filters,workout_edit,workout_delete,volume,records,achievements"
expanded = pytest.mark.parametrize("feature_configuration", [FEATURES], indirect=True)


@pytest.fixture
def writer(client):
    assert send(client, "register").status_code == 201
    return login(client)


def add(client, headers, body):
    response = client.post(WORKOUTS, headers=headers, json=body)
    assert response.status_code == 201
    return WORKOUTS + "/" + str(response.json()["id"])


@expanded
def test_it17_replace_recalculate_and_delete(client, writer, db_engine):
    def assert_stats(maxima, volume):
        points = client.get(BASE + "/stats/exercises/10/progress").json()["points"]
        assert [row["value"] for row in points] == maxima
        assert client.get(BASE + "/stats/volume").json()["volume"] == volume
        assert client.get(BASE + "/stats/records").json()["items"][0]["max_weight"] == max(maxima)
        assert client.get(BASE + "/stats/summary").json()["workout_count"] == len(maxima)

    def bench(load):
        return [activity(sets=[attempt(1, 8, load), attempt(2, 6, load)])]

    first = [activity(sets=[attempt(1, 10, 30), attempt(2, 8, 30), attempt(3, 6, 32)])]
    add(client, writer, session_body(entries=first))
    path = add(client, writer, session_body("2026-10-10", entries=bench(34)))
    before = client.get(path).json()
    assert_stats([32, 34], 1208)
    edited = client.patch(path, headers=writer, json={"exercises": bench(35)})
    assert edited.status_code == 200
    assert edited.json()["id"] == before["id"] and edited.json()["comment"] == before["comment"]
    assert_stats([32, 35], 1222)
    assert client.delete(path, headers=writer).status_code == 204
    assert client.delete(path, headers=writer).status_code == 404
    assert client.get(path).status_code == 404
    assert counts(db_engine) == (1, 1, 3)
    assert any(item["id"] == 10 for item in client.get(BASE + "/exercises").json()["items"])
    assert_stats([32], 732)


@expanded
def test_it10_history_filters_keep_counts_for_the_whole_workout(client, writer):
    add(client, writer, session_body())
    add(client, writer, session_body("2026-10-10", entries=[activity(), activity(11, 2)]))
    add(client, writer, session_body("2026-10-11", entries=[activity(11)]))
    params = {"date_from": "2026-10-10", "date_to": "2026-10-11"}
    row, = client.get(WORKOUTS, params={**params, "exercise_id": 10}).json()["items"]
    assert (row["date"], row["exercise_count"], row["set_count"]) == ("2026-10-10", 2, 2)
    assert [r["date"] for r in client.get(WORKOUTS, params=params).json()["items"]] == ["2026-10-11", "2026-10-10"]
    assert len(client.get(WORKOUTS).json()["items"]) == 3
    assert client.get(WORKOUTS, params={"date_to": "2026-10-08"}).json()["items"] == []
    assert client.get(WORKOUTS, params={"date_to": "2026-10-08", "date_from": "2026-10-09"}).status_code == 422
    assert client.get(WORKOUTS, params={"exercise_id": 999999}).status_code == 404


@expanded
def test_it17_patch_keeps_omitted_fields_and_rejects_bad_exercise(client, writer):
    path = add(client, writer, session_body())
    before = client.get(path).json()
    rejected = client.patch(path, headers=writer, json={"comment": None, "exercises": [activity(999999)]})
    assert rejected.status_code == 404
    assert client.get(path).json() == before
    result = client.patch(path, headers=writer, json={"comment": None, "date": "2026-11-02"})
    assert result.json() == {**before, "comment": None, "date": "2026-11-02"}


@expanded
def test_it17_failed_replacement_rolls_back_all_rows(client, writer, monkeypatch):
    path = add(client, writer, session_body())
    before = client.get(path).json()

    def fail_after_delete(*args):
        raise SQLAlchemyError("rollback")

    monkeypatch.setattr(TrainingRepository, "_insert_workout_exercises", fail_after_delete)
    result = client.patch(path, headers=writer, json={"date": "2026-11-01", "exercises": [activity(11)]})
    assert result.status_code == 500
    assert client.get(path).json() == before


@expanded
def test_it04_own_workouts_only_and_it05_write_requires_csrf(client, writer):
    path = add(client, writer, session_body())
    before = client.get(path).json()
    assert client.delete(path, headers={"Origin": writer["Origin"]}).status_code == 403
    with TestClient(client.app) as other:
        credentials = {**ACCOUNT, "email": "second@example.test"}
        assert send(other, "register", credentials).status_code == 201
        token = send(other, "login", credentials).headers["X-CSRF-Token"]
        headers = {"Origin": writer["Origin"], "X-CSRF-Token": token}
        assert other.get(WORKOUTS, params={"exercise_id": 10}).json()["items"] == []
        assert other.patch(path, json={"comment": None}, headers=headers).status_code == 404
        assert other.delete(path, headers=headers).status_code == 404
    assert client.get(path).json() == before


def test_h_has_read_only_history(client, writer):
    path = add(client, writer, session_body())
    assert client.get(WORKOUTS, params={"exercise_id": 10}).status_code == 422
    assert client.patch(path, headers=writer, json={"comment": None}).status_code == 405
    assert client.delete(path, headers=writer).status_code == 405

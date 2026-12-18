import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.tools.seed_exercises import seed_exercises
from tests.integration.test_access import BASE, login
from tests.integration.test_admin import CATALOGUE, administrator
from tests.integration.test_friends import member, together
from tests.integration.test_programs import EXERCISES, PROGRAMS, create, item
from tests.integration.test_records import maxima
from tests.integration.test_statistics import save
from tests.integration.test_volume import total
from tests.integration.test_workouts import WORKOUTS, activity


pytestmark = pytest.mark.parametrize("feature_configuration", ["admin,volume,records"], indirect=True)
PRESS = CATALOGUE + "/10"


def test_writes_require_admin_session_origin_and_csrf(client, administrator, member):
    user = member("Алина", "member")
    before = user.http.get(EXERCISES).json()
    with TestClient(client.app) as guest:
        for verb, path in [("POST", CATALOGUE), ("PATCH", PRESS)]:
            data = {"name": "Новое упражнение"}
            assert guest.request(verb, path, json=data).status_code == 401
            assert user.http.request(verb, path, json=data).status_code == 403
            assert user.http.request(verb, path, json={"role": "admin"}).status_code == 403
            for headers, code in [({"X-CSRF-Token": ""}, "CSRF_FAILED"),
                                  ({"Origin": "https://other.test"}, "FORBIDDEN")]:
                reply = client.request(verb, path, json=data, headers=headers)
                assert reply.status_code == 403 and reply.json()["error"]["code"] == code
    assert user.http.get(EXERCISES).json() == before


def test_validation_and_missing_exercise_leave_catalogue_intact(client, administrator):
    before = client.get(EXERCISES).json()
    for method, path in [(client.post, CATALOGUE), (client.patch, PRESS)]:
        for key, value in [("name", " "), ("name", None), ("name", "я" * 161), ("description", True),
                           ("id", 100), ("load_type", "kg"), ("role", "admin")]:
            response = method(path, json={"name": "Жим", key: value})
            assert response.status_code == 422 and response.json()["error"]["details"] == {"field": key}
        assert method(path, json={}).status_code == 422
        assert method(path + "?id=11", json={"name": "Жим"}).status_code == 422
    assert client.patch(CATALOGUE + "/0", json={"description": None}).status_code == 422
    assert client.patch(CATALOGUE + "/500", json={"name": "Жим"}).status_code == 404
    assert client.get(EXERCISES).json() == before


def test_edit_preserves_program_revision_and_workout_sets_and_changes_volume(client, administrator, member, db_engine):
    user = member("Анна", "user").http
    program = create(user, {}, entries=[item()])
    workout_id = save(user, {}, "2026-10-10", activity())
    path = f"{WORKOUTS}/{workout_id}"
    workout = user.get(path).json()
    assert total(user) == 300
    change = {"name": "  Жим лёжа  ", "load_type": "bodyweight", "description": "Новая техника"}
    updated = client.patch(PRESS, json=change).json()
    assert updated == {**change, "name": "Жим лёжа", "id": 10}
    cleared = client.patch(PRESS, json={"description": None})
    assert cleared.json() == {**updated, "description": None}
    with Session(db_engine) as db, db.begin():
        assert seed_exercises(db) == []
    assert cleared.json() in user.get(EXERCISES).json()["items"]
    program["exercises"][0]["name"] = "Жим лёжа"
    workout["exercises"][0]["exercise_name"] = "Жим лёжа"
    assert user.get(f"{PROGRAMS}/{program['id']}").json() == program
    assert user.get(path).json() == workout
    assert total(user) == 0 and maxima(user) == []
    assert client.patch(PRESS, json={"load_type": "external"}).status_code == 200
    assert total(user) == 300
    assert maxima(user) == [{"exercise_id": 10, "exercise_name": "Жим лёжа", "max_weight": 30}]
    assert user.get(path).json() == workout


def test_simultaneous_partial_edits_preserve_other_fields(client, administrator):
    with TestClient(client.app) as second:
        second.headers.update(login(second))
        first, other = together(lambda: client.patch(PRESS, json={"description": "Две гантели"}),
                                lambda: second.patch(PRESS, json={"load_type": "bodyweight"}))
        assert first.status_code == other.status_code == 200
    items = client.get(EXERCISES).json()["items"]
    assert next(row for row in items if row["id"] == 10) == {
        "id": 10, "name": "Жим гантелей", "description": "Две гантели", "load_type": "bodyweight",
    }


def test_failed_catalogue_commit_rolls_back_create_and_edit(client, administrator, monkeypatch):
    before = client.get(EXERCISES).json()

    def fail_commit(db):
        db.flush()
        raise sa.exc.SQLAlchemyError("failed commit")

    with monkeypatch.context() as patch:
        patch.setattr(Session, "commit", fail_commit)
        for method, path in [(client.post, CATALOGUE), (client.patch, PRESS)]:
            result = method(path, json={"name": "Жим лёжа"})
            assert result.status_code == 500 and result.json()["error"]["code"] == "DATABASE_ERROR"
    assert client.get(EXERCISES).json() == before

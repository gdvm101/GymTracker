import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from tests.integration.test_access import login
from tests.integration.test_achievements import awards
from tests.integration.test_friends import member, together
from tests.integration.test_programs import PROGRAMS, create, item
from tests.integration.test_records import maxima
from tests.integration.test_statistics import progress, save
from tests.integration.test_volume import total
from tests.integration.test_workouts import SUMMARY, WORKOUTS, activity, attempt, counts, headers


def pair(weight):
    return activity(sets=[attempt(1, 8, weight), attempt(2, 6, weight)])


@pytest.mark.parametrize("feature_configuration", ["", "program_delete,workout_edit_extra"], indirect=True)
def test_edit_is_disabled_without_its_flag(client, headers):
    path = f"{WORKOUTS}/{save(client, headers, '2026-10-10', pair(34))}"
    assert set(client.app.openapi()["paths"][WORKOUTS + "/{workout_id}"]) == {"get"}
    assert client.patch(path, headers=headers, json={"comment": None}).status_code == 405
    assert client.get(path).json()["comment"] == "Вечерняя"


@pytest.mark.parametrize("feature_configuration", ["workout_edit,records,volume,achievements,charts"], indirect=True)
def test_it17_replace_sets_and_recalculate_statistics(client, headers, db_engine):
    plan = create(client, headers, entries=[item()])
    first = save(client, headers, "2026-10-09", activity(sets=[
        attempt(1, 10, 30), attempt(2, 8, 30), attempt(3, 6, 32),
    ]))
    second = save(client, headers, "2026-10-10", pair(34))
    first_path, path = f"{WORKOUTS}/{first}", f"{WORKOUTS}/{second}"
    untouched, previous = client.get(first_path).json(), client.get(path).json()
    earned = awards(client)
    assert total(client) == 1208 and maxima(client)[0]["max_weight"] == 34

    response = client.patch(path, headers=headers, json={"exercises": [pair(35)]})
    assert response.status_code == 200, response.text
    updated = response.json()
    assert updated == client.get(path).json()
    assert set(updated) == {"id", "date", "comment", "exercises"}
    assert (updated["id"], updated["date"], updated["comment"]) == (second, "2026-10-10", "Вечерняя")
    entry, = updated["exercises"]
    assert entry["exercise_id"] == 10 and entry["id"] != previous["exercises"][0]["id"]
    assert [(s["repetitions"], s["weight"]) for s in entry["sets"]] == [(8, 35), (6, 35)]
    assert counts(db_engine) == (2, 2, 5)
    assert client.get(first_path).json() == untouched
    assert client.get(f"{PROGRAMS}/{plan['id']}").json() == plan
    assert awards(client) == earned
    assert client.get(SUMMARY).json()["workout_count"] == 2
    bounds = {"date_from": "2026-10-09", "date_to": "2026-10-10"}
    assert client.get(progress(), params=bounds).json()["points"] == [
        {"workout_id": first, "date": "2026-10-09", "value": 32},
        {"workout_id": second, "date": "2026-10-10", "value": 35},
    ]
    assert total(client, **bounds) == 1222 and maxima(client)[0]["max_weight"] == 35

    # Replacing the record exercise must also let the maximum decrease.
    changed = client.patch(path, headers=headers, json={"exercises": [activity(14), activity(14, 2)]})
    assert changed.status_code == 200
    assert counts(db_engine) == (2, 3, 5)
    assert total(client) == 732 and maxima(client)[0]["max_weight"] == 32
    assert [point["value"] for point in client.get(progress()).json()["points"]] == [32]


@pytest.mark.parametrize("feature_configuration", ["workout_edit"], indirect=True)
def test_metadata_patch_keeps_nested_ids_and_resorts_history(client, headers):
    first = save(client, headers, "2026-10-09", activity())
    second = save(client, headers, "2026-10-10", activity(position=7, sets=[attempt(3, 0, 0)]))
    path = f"{WORKOUTS}/{second}"
    before = client.get(path).json()
    moved = client.patch(path, headers=headers, json={"date": "2026-10-08"})
    assert moved.json() == {**before, "date": "2026-10-08"}
    assert [row["id"] for row in client.get(WORKOUTS).json()["items"]] == [first, second]
    cleared = client.patch(path, headers=headers, json={"comment": None})
    assert cleared.json() == {**moved.json(), "comment": None}
    assert client.get(path).json() == cleared.json()
    assert set(client.app.openapi()["paths"][WORKOUTS + "/{workout_id}"]) == {"get", "patch"}


@pytest.mark.parametrize("feature_configuration", ["workout_edit"], indirect=True)
def test_it04_only_owner_can_edit_with_valid_session_and_csrf(client, headers, member):
    path = f"{WORKOUTS}/{save(client, headers, '2026-10-10', pair(34))}"
    before = client.get(path).json()
    patch = {"comment": "Обновление"}
    with TestClient(client.app) as guest:
        assert guest.patch(path, headers=headers, json=patch).status_code == 401
    assert client.patch(path, headers={"Origin": headers["Origin"]}, json=patch).status_code == 403
    assert client.patch(path, headers={**headers, "Origin": "https://other.test"}, json=patch).status_code == 403
    foreign = member("Вера", "other").http
    denied = foreign.patch(path, json=patch)
    unknown = foreign.patch(WORKOUTS + "/999999", json=patch)
    assert denied.status_code == unknown.status_code == 404
    assert denied.json() == unknown.json()
    for target in [WORKOUTS + "/0", WORKOUTS + "/9223372036854775808", path + "?user_id=1"]:
        assert client.patch(target, headers=headers, json=patch).status_code == 422
    assert client.get(path).json() == before


@pytest.mark.parametrize("feature_configuration", ["workout_edit"], indirect=True)
def test_invalid_or_unknown_exercise_preserves_whole_workout(client, headers, db_engine):
    path = f"{WORKOUTS}/{save(client, headers, '2026-10-10', pair(34))}"
    before = client.get(path).json()
    for patch in [
        {}, {"date": None}, {"date": "2026-02-29"}, {"comment": 4}, {"user_id": 1}, {"exercises": None},
        {"exercises": []}, {"exercises": [activity(sets=[])]}, {"exercises": [activity(), activity(11)]},
        {"exercises": [activity(sets=[attempt(1, 3, 1), attempt(1, 0, 0)])]},
        {"exercises": [activity(sets=[attempt(1, -1, 10)])]}, {"exercises": [pair(12.345)]},
        {"exercises": [pair("35")]}, {"exercises": [{**pair(35), "id": 8}]},
    ]:
        invalid = client.patch(path, headers=headers, json=patch)
        assert invalid.status_code == 422, (patch, invalid.text)
    missing = client.patch(path, headers=headers, json={
        "date": "2026-10-11", "comment": None, "exercises": [pair(35), activity(999999, 2)],
    })
    assert missing.status_code == 404
    assert missing.json()["error"]["details"]["field"] == "exercises.1.exercise_id"
    assert client.get(path).json() == before
    assert counts(db_engine) == (1, 1, 2)


@pytest.mark.parametrize("feature_configuration", ["workout_edit"], indirect=True)
def test_failure_after_new_sets_rolls_back_replacement(client, headers, db_engine):
    path = f"{WORKOUTS}/{save(client, headers, '2026-10-10', pair(34))}"
    before = client.get(path).json()

    def fail_after_insert(conn, cursor, statement, params, ctx, many):
        if statement.startswith("INSERT INTO workout_sets "):
            raise sa.exc.SQLAlchemyError("simulated failure after inserting replacement sets")

    sa.event.listen(db_engine, "after_cursor_execute", fail_after_insert)
    try:
        failed = client.patch(path, headers=headers, json={"comment": None, "exercises": [activity(11)]})
        assert failed.status_code == 500 and failed.json()["error"]["code"] == "DATABASE_ERROR"
    finally:
        sa.event.remove(db_engine, "after_cursor_execute", fail_after_insert)
    assert client.get(path).json() == before
    assert counts(db_engine) == (1, 1, 2)


@pytest.mark.parametrize("feature_configuration", ["workout_edit"], indirect=True)
def test_two_sessions_preserve_disjoint_edits(client, headers, db_engine):
    path = f"{WORKOUTS}/{save(client, headers, '2026-10-10', pair(34))}"
    with TestClient(client.app) as second:
        other = login(second)
        results = together(
            lambda: client.patch(path, headers=headers, json={"comment": "Утро"}),
            lambda: second.patch(path, headers=other, json={"exercises": [pair(35)]}),
        )
    assert all(result.status_code == 200 for result in results)
    saved = client.get(path).json()
    assert saved["comment"] == "Утро"
    assert [s["weight"] for s in saved["exercises"][0]["sets"]] == [35, 35]
    assert counts(db_engine) == (1, 1, 2)

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from tests.integration.test_access import login
from tests.integration.test_achievements import awards
from tests.integration.test_friends import member, together
from tests.integration.test_privacy import SETTINGS, STATS, connect
from tests.integration.test_programs import EXERCISES, PROGRAMS, create, item
from tests.integration.test_records import maxima
from tests.integration.test_statistics import progress, save
from tests.integration.test_volume import total
from tests.integration.test_workout_edit import pair
from tests.integration.test_workouts import SUMMARY, WORKOUTS, activity, attempt, counts, headers, session_body


@pytest.mark.parametrize("feature_configuration", ["", "workout_edit,program_delete,workout_delete_extra"], indirect=True)
def test_deletion_requires_its_own_flag(client, headers):
    path = f"{WORKOUTS}/{save(client, headers, '2026-10-10', pair(34))}"
    assert "delete" not in client.app.openapi()["paths"][WORKOUTS + "/{workout_id}"]
    before = client.get(path).json()
    assert client.delete(path, headers=headers).status_code == 405
    assert client.get(path).json() == before


@pytest.mark.parametrize("feature_configuration", ["workout_delete"], indirect=True)
def test_delete_requires_owner_origin_and_csrf(client, headers, member):
    path = f"{WORKOUTS}/{save(client, headers, '2026-10-10', pair(34))}"
    before = client.get(path).json()
    methods = client.app.openapi()["paths"][WORKOUTS + "/{workout_id}"]
    assert set(methods) == {"get", "delete"} and "204" in methods["delete"]["responses"]
    with TestClient(client.app) as guest:
        assert guest.delete(path, headers=headers).status_code == 401
    for invalid in [{"Origin": headers["Origin"]}, {**headers, "X-CSRF-Token": "invalid"},
                    {**headers, "Origin": "https://other.test"}]:
        assert client.delete(path, headers=invalid).status_code == 403
    foreign = member("Вера", "other").http
    denied = foreign.delete(path)
    unknown = foreign.delete(WORKOUTS + "/999999")
    assert denied.status_code == unknown.status_code == 404
    assert denied.json() == unknown.json() and denied.json()["error"]["code"] == "NOT_FOUND"
    for target in [WORKOUTS + "/0", WORKOUTS + "/9223372036854775808", path + "?user_id=1"]:
        assert client.delete(target, headers=headers).status_code == 422
    assert client.get(path).json() == before


@pytest.mark.parametrize("feature_configuration", ["workout_edit,workout_delete,volume,records,achievements"], indirect=True)
def test_it17_edit_then_delete_recomputes_progress_and_preserves_catalogue(client, headers, db_engine):
    plan = create(client, headers, entries=[item()])
    catalogue = client.get(EXERCISES).json()
    first = save(client, headers, "2026-10-09", activity(sets=[
        attempt(1, 10, 30), attempt(2, 8, 30), attempt(3, 6, 32),
    ]))
    second = save(client, headers, "2026-10-10", pair(34))
    first_path, path = f"{WORKOUTS}/{first}", f"{WORKOUTS}/{second}"
    kept = client.get(first_path).json()
    earned = awards(client)
    bounds = {"date_from": "2026-10-09", "date_to": "2026-10-10"}
    assert client.patch(path, headers=headers, json={"exercises": [pair(35)]}).status_code == 200
    assert [row["value"] for row in client.get(progress(), params=bounds).json()["points"]] == [32, 35]
    assert total(client, **bounds) == 1222 and maxima(client)[0]["max_weight"] == 35
    assert counts(db_engine) == (2, 2, 5)

    reply = client.delete(path, headers=headers)
    assert reply.status_code == 204 and reply.content == b""
    assert client.get(path).status_code == client.delete(path, headers=headers).status_code == 404
    assert client.patch(path, headers=headers, json={"comment": "Позже"}).status_code == 404
    assert counts(db_engine) == (1, 1, 3)
    assert client.get(first_path).json() == kept
    assert [row["id"] for row in client.get(WORKOUTS).json()["items"]] == [first]
    assert client.get(SUMMARY).json() == {"workout_count": 1}
    assert client.get(progress(), params=bounds).json()["points"] == [
        {"workout_id": first, "date": "2026-10-09", "value": 32},
    ]
    assert total(client, **bounds) == 732 and maxima(client)[0]["max_weight"] == 32
    assert total(client, date_from="2026-10-10") == 0
    assert client.get(EXERCISES).json() == catalogue
    assert client.get(f"{PROGRAMS}/{plan['id']}").json() == plan
    assert awards(client) == earned


@pytest.mark.parametrize("feature_configuration", ["workout_delete,volume,records,achievements,friends,privacy"], indirect=True)
def test_last_workout_updates_shared_count_and_keeps_earned_awards(member, db_engine):
    owner, friend = member("Анна", "anna"), member("Борис", "boris")
    connect(owner, friend)
    http = owner.http
    assert http.patch(SETTINGS, json={STATS: True}).status_code == 200
    body = session_body(entries=[pair(34), activity(11, 2)])
    wid = http.post(WORKOUTS, json=body).json()["id"]
    other = friend.http.post(WORKOUTS, json=body).json()["id"]
    earned = awards(http)
    assert len(earned) == 1 and friend.card(owner).json()["workout_count"] == 1
    assert friend.http.delete(f"{WORKOUTS}/{wid}").status_code == 404
    assert http.delete(f"{WORKOUTS}/{wid}").status_code == 204
    assert http.get(WORKOUTS).json() == {"items": []}
    assert http.get(SUMMARY).json()["workout_count"] == friend.card(owner).json()["workout_count"] == 0
    assert total(http) == 0 and maxima(http) == [] and http.get(progress()).json()["points"] == []
    assert friend.http.get(f"{WORKOUTS}/{other}").status_code == 200
    assert counts(db_engine) == (1, 2, 3)
    assert awards(http) == earned
    again = http.post(WORKOUTS, json=body).json()
    assert again["new_achievements"] == [] and awards(http) == earned


@pytest.mark.parametrize("feature_configuration", ["workout_delete,volume"], indirect=True)
def test_failure_after_cascade_restores_workout_and_sets(client, headers, db_engine):
    path = f"{WORKOUTS}/{save(client, headers, '2026-10-10', pair(34), activity(11, 2))}"
    before = client.get(path).json()
    previous_volume = total(client)

    def fail_after_delete(conn, cursor, statement, params, ctx, many):
        if statement.startswith("DELETE FROM workouts "):
            raise sa.exc.SQLAlchemyError("simulated failure after the cascade")

    sa.event.listen(db_engine, "after_cursor_execute", fail_after_delete)
    try:
        failed = client.delete(path, headers=headers)
        assert failed.status_code == 500 and failed.json()["error"]["code"] == "DATABASE_ERROR"
    finally:
        sa.event.remove(db_engine, "after_cursor_execute", fail_after_delete)
    assert client.get(path).json() == before
    assert counts(db_engine) == (1, 2, 3) and total(client) == previous_volume
    assert client.delete(path, headers=headers).status_code == 204
    assert counts(db_engine) == (0, 0, 0)


@pytest.mark.parametrize("feature_configuration", ["workout_edit,workout_delete"], indirect=True)
@pytest.mark.parametrize("other_method", ["delete", "edit"])
def test_two_sessions_cannot_leave_orphan_sets(client, headers, db_engine, other_method):
    path = f"{WORKOUTS}/{save(client, headers, '2026-10-10', pair(34))}"
    with TestClient(client.app) as second:
        other = login(second)

        def second_request():
            if other_method == "edit":
                return second.patch(path, headers=other, json={"exercises": [pair(35)]})
            return second.delete(path, headers=other)

        deleted, concurrent = together(lambda: client.delete(path, headers=headers), second_request)
    if other_method == "edit":
        assert deleted.status_code == 204 and concurrent.status_code in {200, 404}
    else:
        assert sorted([deleted.status_code, concurrent.status_code]) == [204, 404]
    assert client.get(path).status_code == 404 and counts(db_engine) == (0, 0, 0)

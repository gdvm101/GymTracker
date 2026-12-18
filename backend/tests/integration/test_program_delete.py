import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from tests.integration.test_access import login
from tests.integration.test_friends import member, together
from tests.integration.test_programs import PROGRAMS, create, headers, item
from tests.integration.test_records import maxima
from tests.integration.test_statistics import progress, save
from tests.integration.test_volume import total
from tests.integration.test_workouts import SUMMARY, WORKOUTS, activity, attempt


@pytest.mark.parametrize("feature_configuration", ["", "exercise_search,exercise_details"], indirect=True)
def test_delete_is_disabled_without_program_delete(client, headers):
    plan = create(client, headers, entries=[item()])
    path = f"{PROGRAMS}/{plan['id']}"
    methods = client.app.openapi()["paths"][PROGRAMS + "/{program_id}"]
    assert "delete" not in methods
    assert client.delete(path, headers=headers).status_code == 405
    assert client.get(path).json() == plan


@pytest.mark.parametrize("feature_configuration", ["program_delete"], indirect=True)
def test_delete_requires_owner_origin_and_csrf(client, headers, member):
    plan = create(client, headers, entries=[item()])
    path = f"{PROGRAMS}/{plan['id']}"
    with TestClient(client.app) as guest:
        assert guest.delete(path, headers=headers).status_code == 401
    denied = client.delete(path, headers={"Origin": headers["Origin"]})
    assert denied.status_code == 403 and denied.json()["error"]["code"] == "CSRF_FAILED"
    assert client.delete(path, headers={**headers, "Origin": "https://other.test"}).status_code == 403
    foreign = member("Вера", "other").http
    for target in [path, PROGRAMS + "/999999"]:
        missing = foreign.delete(target)
        assert missing.status_code == 404 and missing.json()["error"]["code"] == "NOT_FOUND"
    for target in [PROGRAMS + "/0", PROGRAMS + "/9223372036854775808", path + "?user_id=1"]:
        assert client.delete(target, headers=headers).status_code == 422
    assert client.get(path).json() == plan
    assert client.delete(path, headers=headers).status_code == 204
    assert client.delete(path, headers=headers).status_code == 404


@pytest.mark.parametrize("feature_configuration", ["program_delete,records,volume"], indirect=True)
def test_delete_preserves_sets_and_statistics(client, headers):
    plan = create(client, headers, entries=[item()])
    ids = []
    for day, weight in [("2026-10-09", 32), ("2026-10-10", 34)]:
        entry = activity(sets=[attempt(1, 10, 30), attempt(2, 8, weight)])
        ids.append(save(client, headers, day, entry))

    def snapshot():
        rows = []
        for url in [WORKOUTS, progress(), SUMMARY, *(f"{WORKOUTS}/{wid}" for wid in ids)]:
            reply = client.get(url)
            assert reply.status_code == 200
            rows.append(reply.json())
        return rows, total(client), maxima(client)

    before = snapshot()
    assert before[1] == 1128 and before[2][0]["max_weight"] == 34
    assert client.delete(f"{PROGRAMS}/{plan['id']}", headers=headers).status_code == 204
    assert snapshot() == before


@pytest.mark.parametrize("feature_configuration", ["program_delete"], indirect=True)
def test_failed_delete_rolls_back_composition(client, headers, db_engine):
    plan = create(client, headers, entries=[item(), item(11, 2)])
    path = f"{PROGRAMS}/{plan['id']}"

    def fail_after_delete(conn, cursor, statement, params, ctx, many):
        if statement.startswith("DELETE FROM programs "):
            raise sa.exc.SQLAlchemyError("simulated failure after the cascade")

    sa.event.listen(db_engine, "after_cursor_execute", fail_after_delete)
    try:
        failed = client.delete(path, headers=headers)
        assert failed.status_code == 500 and failed.json()["error"]["code"] == "DATABASE_ERROR"
    finally:
        sa.event.remove(db_engine, "after_cursor_execute", fail_after_delete)
    assert client.get(path).json() == plan


@pytest.mark.parametrize("feature_configuration", ["program_delete"], indirect=True)
def test_simultaneous_deletes_from_two_sessions(client, headers):
    plan = create(client, headers)
    path = f"{PROGRAMS}/{plan['id']}"
    with TestClient(client.app) as second:
        other = login(second)
        results = together(lambda: client.delete(path, headers=headers),
                           lambda: second.delete(path, headers=other))
    assert sorted(response.status_code for response in results) == [204, 404]
    assert client.get(PROGRAMS).json() == []

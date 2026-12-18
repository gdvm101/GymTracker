import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.db.models import Exercise, ProgramExercise
from tests.integration.test_admin import CATALOGUE, administrator
from tests.integration.test_friends import member
from tests.integration.test_programs import EXERCISES, PROGRAMS, create, headers, item
from tests.integration.test_statistics import save
from tests.integration.test_workouts import WORKOUTS, activity


FEATURES = "exercise_search,exercise_details"


def search(client, term):
    response = client.get(EXERCISES, params={"search": term})
    assert response.status_code == 200
    return response.json()["items"]


@pytest.mark.parametrize("feature_configuration,can_search,can_read", [
    ("", False, False), ("exercise_search", True, False), ("exercise_details", False, True), (FEATURES, True, True),
], indirect=["feature_configuration"])
def test_search_and_details_are_independent(client, headers, can_search, can_read):
    enabled = client.app.openapi()["paths"]
    params = enabled[EXERCISES]["get"].get("parameters", [])
    assert any(p["name"] == "search" for p in params) == can_search
    assert (EXERCISES + "/{id}" in enabled) == can_read
    assert len(client.get(EXERCISES).json()["items"]) == 6
    query = client.get(EXERCISES, params={"search": "ГАНТЕЛЕЙ"})
    if can_search:
        assert [row["id"] for row in query.json()["items"]] == [10]
    else:
        assert query.status_code == 422 and query.json()["error"]["code"] == "INVALID_INPUT"
        assert query.json()["error"]["details"] == {"field": "search"}
        assert client.get(EXERCISES + "?search=").status_code == 422
    assert client.get(EXERCISES + "/10").status_code == (200 if can_read else 404)


@pytest.mark.parametrize("feature_configuration", [FEATURES + ",program_delete"], indirect=True)
def test_it21_search_card_and_delete_only_the_selected_plan(client, headers, db_engine):
    # IT-21 uses a catalogue with one press and one pull in this isolated test schema.
    with db_engine.begin() as conn:
        conn.execute(delete(Exercise).where(Exercise.id.not_in([10, 11])))
    matches = search(client, "ЖиМ")
    assert len(matches) == 1 and matches[0]["id"] == 10
    card = client.get(EXERCISES + "/10")
    assert card.status_code == 200 and card.json() == matches[0]
    plan = create(client, headers, entries=[item(exercise=card.json()["id"])])
    assert plan["exercises"][0]["name"] == "Жим гантелей"
    other = create(client, headers, entries=[item(10), item(11, 2)])
    save(client, headers, "2026-10-09", activity())
    catalog = client.get(EXERCISES).json()
    history = client.get(WORKOUTS).json()
    path = f"{PROGRAMS}/{plan['id']}"
    reply = client.delete(path, headers=headers)
    assert reply.status_code == 204 and reply.content == b""
    assert client.get(path).status_code == 404
    assert client.get(PROGRAMS).json() == [{"name": other["name"], "id": other["id"], "exercise_count": 2}]
    assert client.get(f"{PROGRAMS}/{other['id']}").json() == other
    assert client.get(EXERCISES).json() == catalog
    assert client.get(WORKOUTS).json() == history
    with db_engine.connect() as conn:
        assert conn.scalar(select(ProgramExercise.id).where(ProgramExercise.program_id == plan["id"])) is None


@pytest.mark.parametrize("feature_configuration", [FEATURES], indirect=True)
def test_literal_name_substring_clear_and_empty_result(client, headers):
    all_rows = client.get(EXERCISES).json()["items"]
    assert search(client, "") == search(client, "   ") == all_rows
    assert [row["id"] for row in search(client, "  жИм ")] == [10, 15]
    assert [row["id"] for row in search(client, "ЯГА")] == [13, 11]
    assert search(client, "несуществующее000") == []
    assert search(client, "скамье") == []  # Only the description contains this word.
    assert search(client, "х" * 161) == []
    for term in ["%", "_", "/", "\\"]:
        assert search(client, term) == []


@pytest.mark.parametrize("feature_configuration", [FEATURES + ",admin"], indirect=True)
def test_special_characters_and_admin_changes_are_visible_to_another_user(client, administrator, member):
    user = member("Михаил", "athlete").http
    name = "Тяга 50%_A/B\\C + резинка"
    first, second = [client.post(CATALOGUE, json={"name": name}).json() for _ in range(2)]
    for term in ["%", "_", "/", "\\", "50%_a/b\\c + РеЗ"]:
        assert search(user, term) == [first, second]
    path = "/" + str(first["id"])
    assert user.get(EXERCISES + path).json() == first
    updated = {"name": "Планка", "description": "Упор на предплечья.", "load_type": "bodyweight"}
    assert client.patch(CATALOGUE + path, json=updated).status_code == 200
    assert search(user, "50%") == [second]
    assert search(user, "Ланк") == [{**updated, "id": first["id"]}]
    assert user.get(EXERCISES + path).json() == {**updated, "id": first["id"]}


@pytest.mark.parametrize("feature_configuration", [FEATURES], indirect=True)
def test_session_required_invalid_params_and_unknown_id(client, headers):
    with TestClient(client.app) as guest:
        assert guest.get(EXERCISES, params={"search": "жим"}).status_code == 401
        assert guest.get(EXERCISES + "/10").status_code == 401
    missing = client.get(EXERCISES + "/123456")
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "NOT_FOUND"
    for suffix in ["/0", "/-1", "/abc", "/9223372036854775808", "/10?search=x", "?q=x", "?search=%00"]:
        response = client.get(EXERCISES + suffix)
        assert response.status_code == 422 and response.json()["error"]["code"] == "INVALID_INPUT"

import pytest

from tests.integration.test_friends import member
from tests.integration.test_statistics import save
from tests.integration.test_workouts import SUMMARY, WORKOUTS, activity, attempt, headers


def query_fields(client):
    operation = client.app.openapi()["paths"][WORKOUTS]["get"]
    return {p["name"] for p in operation.get("parameters", []) if p["in"] == "query"}


def history(client, **filters):
    result = client.get(WORKOUTS, params=filters)
    assert result.status_code == 200, result.text
    return result.json()["items"]


@pytest.mark.parametrize("feature_configuration", ["", "workout_edit,workout_delete,history_filters_extra"], indirect=True)
def test_filters_require_their_own_flag(client, headers):
    assert not query_fields(client)
    assert history(client) == []
    for field, value in [("date_from", "2026-10-10"), ("date_to", "2026-10-11"), ("exercise_id", 10)]:
        result = client.get(WORKOUTS, params={field: value})
        assert result.status_code == 422
        assert result.json()["error"]["code"] == "INVALID_INPUT"
        assert result.json()["error"]["details"] == {"field": field}


@pytest.mark.parametrize("feature_configuration", ["history_filters"], indirect=True)
def test_it10_intersection_inclusive_open_and_single_day(client, headers):
    assert query_fields(client) == {"date_from", "date_to", "exercise_id"}
    last = save(client, headers, "2026-10-11", activity(11))
    first = save(client, headers, "2026-10-09", activity())
    middle = save(client, headers, "2026-10-10", activity())
    for filters, expected in [
        ({"date_from": "2026-10-10", "date_to": "2026-10-11", "exercise_id": 10}, [middle]),
        ({"date_from": "2026-10-10", "date_to": "2026-10-11"}, [last, middle]),
        ({"date_from": "2026-10-10"}, [last, middle]),
        ({"date_to": "2026-10-10"}, [middle, first]),
        ({"date_from": "2026-10-10", "date_to": "2026-10-10"}, [middle]),
        ({"exercise_id": 10}, [middle, first]),
        ({"exercise_id": 11, "date_to": "2026-10-10"}, []),
        ({"exercise_id": 12}, []),
        ({"date_from": "2026-10-12"}, []),
        ({}, [last, middle, first]),
    ]:
        assert [row["id"] for row in history(client, **filters)] == expected
    assert client.get(SUMMARY).json() == {"workout_count": 3}


@pytest.mark.parametrize("feature_configuration", ["history_filters"], indirect=True)
def test_it10_repeated_exercise_preserves_whole_workout_and_owner(client, headers, member):
    day = "2026-10-10"
    first = save(client, headers, day, activity(sets=[attempt(1, 0, 40)]))
    second = save(client, headers, day, activity(), activity(11, 2, [attempt(1, 5, 15), attempt(2, 8, 10)]),
                  activity(10, 3))
    other = member("Иван", "other").http
    foreign = save(other, {}, day, activity())
    before = history(client)
    assert [row["id"] for row in before] == [second, first]
    assert history(client, exercise_id=10, date_from=day, date_to=day) == before
    assert history(client, exercise_id=11) == [before[0]]
    assert (before[0]["exercise_count"], before[0]["set_count"]) == (3, 4)
    assert [row["id"] for row in history(other, exercise_id=10)] == [foreign]
    assert other.get(f"{WORKOUTS}/{second}").status_code == 404


@pytest.mark.parametrize("feature_configuration", ["history_filters"], indirect=True)
def test_filter_input_and_unknown_exercise(client, headers):
    for query, field in [
        ({"date_from": "2026-10-11", "date_to": "2026-10-10"}, "date_to"),
        ({"date_from": "2026-02-29"}, "date_from"), ({"date_to": "10.10.2026"}, "date_to"),
        ({"exercise_id": 0}, "exercise_id"), ({"exercise_id": 2**63}, "exercise_id"),
        ({"exercise_id": "abc"}, "exercise_id"), ({"user_id": 1}, "user_id"),
    ]:
        result = client.get(WORKOUTS, params=query)
        assert result.status_code == 422
        assert result.json()["error"]["code"] == "INVALID_INPUT"
        assert result.json()["error"]["details"] == {"field": field}
    assert history(client, exercise_id=10, date_from="2024-02-29") == []
    unknown = client.get(WORKOUTS, params={"exercise_id": 999999})
    assert unknown.status_code == 404
    assert unknown.json()["error"]["code"] == "NOT_FOUND"


@pytest.mark.parametrize("feature_configuration", ["history_filters"], indirect=True)
def test_filters_require_a_session(client):
    assert client.get(WORKOUTS, params={"exercise_id": 10}).status_code == 401


@pytest.mark.parametrize("feature_configuration", ["workout_edit,workout_delete,history_filters"], indirect=True)
def test_filtered_history_follows_changes_to_date_and_exercises(client, headers):
    wid = save(client, headers, "2026-10-10", activity())
    path = f"{WORKOUTS}/{wid}"
    filters = {"exercise_id": 10, "date_from": "2026-10-10"}
    assert history(client, **filters)[0]["id"] == wid
    assert client.patch(path, headers=headers, json={"date": "2026-10-09"}).status_code == 200
    assert history(client, **filters) == []
    assert client.patch(path, headers=headers, json={"exercises": [activity(11)]}).status_code == 200
    assert history(client, exercise_id=10) == []
    assert history(client, exercise_id=11)[0]["id"] == wid
    assert client.delete(path, headers=headers).status_code == 204
    assert history(client, exercise_id=11) == []

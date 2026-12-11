import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from tests.integration.test_access import ACCOUNT, BASE, login, send
from tests.integration.test_workouts import SUMMARY, WORKOUTS, activity, attempt, session_body


def progress(exercise=10):
    return f"{BASE}/stats/exercises/{exercise}/progress"


@pytest.fixture
def headers(client):
    assert send(client, "register").status_code == 201
    return login(client)


def save(client, headers, day, *entries):
    response = client.post(WORKOUTS, headers=headers, json=session_body(day, entries=list(entries)))
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_it10_owner_maxima_and_other_exercise(client, headers):
    # Insert the later date first so chronological ordering differs from ID ordering.
    second = save(client, headers, "2026-10-10", activity(sets=[attempt(1, 8, 34), attempt(2, 6, 34)]))
    first = save(client, headers, "2026-10-09",
                 activity(sets=[attempt(1, 10, 30), attempt(2, 8, 30), attempt(3, 6, 32), attempt(4, 0, 99)]),
                 activity(11, 2, [attempt(1, 3, 76.25)]))
    other_account = {**ACCOUNT, "email": "other@example.test"}
    with TestClient(client.app) as other:
        assert send(other, "register", other_account).status_code == 201
        other_login = send(other, "login", other_account)
        other_headers = {"Origin": get_settings().frontend_origin, "X-CSRF-Token": other_login.headers["X-CSRF-Token"]}
        foreign = save(other, other_headers, "2026-10-09", activity(sets=[attempt(1, 10, 100)]))
        assert other.get(SUMMARY).json() == {"workout_count": 1}
        assert other.get(progress()).json()["points"] == [{"workout_id": foreign, "date": "2026-10-09", "value": 100}]
    assert client.get(SUMMARY).json() == {"workout_count": 2}
    assert client.get(progress()).json() == {"exercise_id": 10, "unit": "kg", "points": [
        {"workout_id": first, "date": "2026-10-09", "value": 32},
        {"workout_id": second, "date": "2026-10-10", "value": 34},
    ]}
    assert client.get(progress(11)).json()["points"] == [{"workout_id": first, "date": "2026-10-09", "value": 76.25}]


def test_same_day_workouts_and_zero_weight_with_completed_repetitions(client, headers):
    day = "2026-10-09"
    first = save(client, headers, day, activity(sets=[attempt(1, 6, 10)]), activity(10, 2, [attempt(1, 1, 12.55)]))
    second = save(client, headers, day, activity(sets=[attempt(1, 4, 0)]))
    save(client, headers, day, activity(sets=[attempt(1, 0, 50), attempt(2, 0, 0)]))
    save(client, headers, day, activity(11))
    assert client.get(SUMMARY).json()["workout_count"] == 4
    assert client.get(progress()).json()["points"] == [
        {"workout_id": first, "date": day, "value": 12.55},
        {"workout_id": second, "date": day, "value": 0},
    ]


def test_period_is_inclusive_open_or_empty_for_both_reads(client, headers):
    a = save(client, headers, "2026-10-09", activity())
    b = save(client, headers, "2026-10-10", activity())
    c = save(client, headers, "2026-10-11", activity())
    for bounds, ids in [
        ({}, [a, b, c]), ({"date_from": "2026-10-10"}, [b, c]), ({"date_to": "2026-10-10"}, [a, b]),
        ({"date_from": "2026-10-10", "date_to": "2026-10-10"}, [b]),
        ({"date_from": "2026-10-12"}, []), ({"date_to": "2026-10-08"}, []),
    ]:
        assert client.get(SUMMARY, params=bounds).json() == {"workout_count": len(ids)}
        assert [p["workout_id"] for p in client.get(progress(), params=bounds).json()["points"]] == ids


def test_empty_catalogue_exercise_unknown_id_and_auth(client):
    for path in [SUMMARY, progress(), progress(888888)]:
        assert client.get(path).status_code == 401
    assert send(client, "register").status_code == 201
    login(client)
    assert client.get(progress()).json() == {"exercise_id": 10, "unit": "kg", "points": []}
    unknown = client.get(progress(888888))
    assert unknown.status_code == 404
    assert unknown.json()["error"]["code"] == "NOT_FOUND"
    for exercise in ["wrong", 0, 2**63]:
        response = client.get(progress(exercise))
        assert response.status_code == 422
        assert response.json()["error"]["details"]["field"] == "exercise_id"


def test_invalid_query_returns_a_field_for_both_read_routes(client, headers):
    for path in [SUMMARY, progress()]:
        for args, field in [
            ({"date_from": "2026-10-10", "date_to": "2026-10-09"}, "date_to"),
            ({"date_from": "2026-02-30"}, "date_from"), ({"date_to": "10.10.2026"}, "date_to"),
            ({"user_id": "2"}, "user_id"),
        ]:
            response = client.get(path, params=args)
            assert response.status_code == 422
            assert response.json()["error"]["code"] == "INVALID_INPUT"
            assert response.json()["error"]["details"]["field"] == field

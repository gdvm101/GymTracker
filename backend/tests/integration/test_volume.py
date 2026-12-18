import json
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import Workout
from tests.integration.test_access import ACCOUNT, BASE, login, send
from tests.integration.test_statistics import save
from tests.integration.test_workouts import activity, attempt


pytestmark = pytest.mark.parametrize("feature_configuration", ["volume"], indirect=True)
VOLUME = BASE + "/stats/volume"


def total(client, **bounds):
    response = client.get(VOLUME, params=bounds)
    assert response.status_code == 200, response.text
    payload = json.loads(response.content, parse_float=Decimal)
    assert set(payload) == {"volume", "unit"} and payload["unit"] == "kg_reps"
    assert isinstance(payload["volume"], (int, Decimal))
    return payload["volume"]


def test_it10_volume_uses_owner_external_load_and_inclusive_period(client):
    assert send(client, "register").status_code == 201
    headers = login(client)
    save(client, headers, "2026-10-09",
         activity(sets=[attempt(1, 10, 30), attempt(2, 8, 30), attempt(3, 6, 32), attempt(4, 0, 99)]),
         activity(14, 2, [attempt(1, 10, 80)]))
    save(client, headers, "2026-10-10", activity(sets=[attempt(1, 8, 34), attempt(2, 6, 34)]))
    with TestClient(client.app) as other:
        account = {**ACCOUNT, "email": "other@example.test"}
        assert send(other, "register", account).status_code == 201
        session = send(other, "login", account)
        auth = {"Origin": get_settings().frontend_origin, "X-CSRF-Token": session.headers["X-CSRF-Token"]}
        save(other, auth, "2026-10-10", activity(sets=[attempt(1, 10, 100)]))
        assert total(other) == 1000
    assert total(client) == total(client, date_from="2026-10-09", date_to="2026-10-10") == 1208
    assert total(client, date_to="2026-10-09") == 732
    assert total(client, date_from="2026-10-10") == total(client, date_from="2026-10-10", date_to="2026-10-10") == 476
    assert total(client, date_from="2026-10-11") == 0


def test_all_exercises_and_repeated_sessions_use_current_saved_sets(client, db_engine):
    send(client, "register")
    headers = login(client)
    day = "2026-10-10"
    first = save(client, headers, day, activity(sets=[attempt(1, 3, 12.55), attempt(2, 4, 0)]),
                 activity(11, 2, [attempt(1, 2, 10)]), activity(10, 3, [attempt(1, 3, 12.55)]))
    save(client, headers, day, activity(sets=[attempt(1, 2, 10)]))
    assert total(client) == Decimal("115.30")
    with Session(db_engine) as db:
        db.delete(db.get(Workout, first))
        db.commit()
    assert total(client) == 20


def test_volume_preserves_hundredths_for_largest_valid_set(client):
    send(client, "register")
    save(client, login(client), "2026-10-10", activity(sets=[attempt(1, 2147483647, 99999.99)]))
    assert total(client) == Decimal("214748343225163.53")


def test_volume_auth_empty_history_and_invalid_filters(client):
    assert client.get(VOLUME).status_code == 401
    send(client, "register")
    headers = login(client)
    assert total(client) == 0
    save(client, headers, "2026-10-10", activity(14, 1, [attempt(1, 8, 80)]))
    assert total(client) == 0
    for args, field in [
        ({"date_from": "2026-10-11", "date_to": "2026-10-10"}, "date_to"),
        ({"date_to": "2026-02-29"}, "date_to"), ({"user_id": 2}, "user_id"), ({"exercise_id": 10}, "exercise_id"),
    ]:
        response = client.get(VOLUME, params=args)
        assert response.status_code == 422
        assert response.json()["error"]["details"]["field"] == field

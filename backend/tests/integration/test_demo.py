from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import User, Workout
from app.tools import seed_demo
from tests.integration.test_access import BASE, send


@pytest.mark.parametrize("feature_configuration", [
    "admin,groups,friends,privacy,achievements,notifications,weight_history",
], indirect=True)
def test_demo_is_atomic_and_repeatable(db_engine, client, feature_configuration):
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(seed_demo.initialize_profiles, [db_engine, db_engine]))
    assert sorted(map(len, results)) == [0, 3]
    passwords = next(result for result in results if result)
    assert len(set(passwords.values())) == 3

    for email, count in [("max@example.org", 36), ("lena@example.org", 29), ("admin@example.org", 0)]:
        login = send(client, "login", {"email": email, "password": passwords[email]})
        assert login.status_code == 200
        assert client.get(BASE + "/stats/summary").json()["workout_count"] == count
        if email == "admin@example.org":
            assert login.json()["role"] == "admin"
            assert len(client.get(BASE + "/admin/users").json()) == 3
        else:
            assert login.json()["role"] == "user"
            assert len(client.get(BASE + "/programs").json()) == 3
            assert len(client.get(BASE + "/stats/body-weight").json()) == 14
            assert len(client.get(BASE + "/friends").json()) == 1
            assert len(client.get(BASE + "/notifications").json()) >= 2
            group = client.get(BASE + "/groups").json()[0]
            assert group["joined"] and group["name"] == "Силовые тренировки"


def test_skip_populated_database(client, db_engine):
    assert send(client, "register").status_code == 201
    assert not seed_demo.initialize_profiles(db_engine)
    with Session(db_engine) as db:
        assert db.scalar(select(func.count()).select_from(User)) == 1
        assert db.scalar(select(func.count()).select_from(Workout)) == 0


def test_demo_rolls_back_after_service_commits(db_engine, monkeypatch):
    def fail(*args):
        raise RuntimeError("no exercises")

    monkeypatch.setattr(seed_demo, "exercise_ids", fail)
    with pytest.raises(RuntimeError, match="no exercises"):
        seed_demo.initialize_profiles(db_engine)
    with Session(db_engine) as db:
        assert db.scalar(select(func.count()).select_from(User)) == 0

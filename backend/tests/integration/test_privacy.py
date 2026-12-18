from datetime import date

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.db.models import Profile, User, UserSettings
from app.services import profile_service
from tests.integration.test_access import ACCOUNT, BASE, ME, send
from tests.integration.test_friends import FRIENDS, REQUESTS, SEARCH, member, together
from tests.integration.test_workouts import WORKOUTS, activity, attempt, session_body


SETTINGS = ME + "/settings"
WEIGHT = "show_weight_to_friends"
STATS = "show_stats_to_friends"
PRIVATE = {WEIGHT: False, STATS: False}
SHARED = {WEIGHT: True, STATS: True}


def connect(a, b):
    sent = a.invite(b)
    assert sent.status_code == 201
    assert b.decide(sent.json()["id"], "accept").status_code == 200


@pytest.mark.parametrize("feature_configuration", ["", "friends"], indirect=True)
def test_privacy_disabled_even_with_saved_consent(member, db_engine, feature_configuration):
    a = member("Анна", "a")
    assert SETTINGS not in a.http.get(BASE + "/openapi.json").json()["paths"]
    assert a.http.get(SETTINGS).status_code == 404
    assert a.http.patch(SETTINGS, json=SHARED).status_code == 404
    if get_settings().feature_enabled("friends"):
        b = member("Борис", "b")
        connect(a, b)
        with db_engine.begin() as conn:
            conn.execute(sa.insert(UserSettings).values(user_id=a.id, **SHARED))
        assert b.card(a).json() == a.public


@pytest.mark.parametrize("feature_configuration", ["privacy"], indirect=True)
def test_r06_r07_owner_defaults_partial_updates_and_isolation(member, db_engine):
    a, b = member("Анна", "a"), member("Борис", "b")
    before = a.http.get(ME).json()
    assert a.http.get(SETTINGS).json() == PRIVATE
    assert a.http.get(FRIENDS).status_code == 404
    with db_engine.connect() as conn:
        assert conn.scalar(sa.select(sa.func.count()).select_from(UserSettings)) == 0
    assert a.http.patch(SETTINGS, json={WEIGHT: True}).json() == {WEIGHT: True, STATS: False}
    assert a.http.patch(SETTINGS, json={STATS: True}).json() == SHARED
    assert a.http.patch(SETTINGS, json={WEIGHT: False}).json() == {WEIGHT: False, STATS: True}
    assert a.http.get(SETTINGS).json() == {WEIGHT: False, STATS: True}
    assert a.http.get(ME).json() == before
    assert b.http.get(SETTINGS).json() == PRIVATE
    assert b.http.patch(ME, json={STATS: True}).status_code == 422
    with db_engine.connect() as conn:
        assert conn.scalars(sa.select(UserSettings.user_id)).all() == [a.id]


@pytest.mark.parametrize("feature_configuration", ["privacy,friends"], indirect=True)
class TestPrivacy:
    def test_strict_booleans_session_csrf_and_no_owner_override(self, member, client):
        assert client.get(SETTINGS).status_code == 401
        assert client.patch(SETTINGS, json=SHARED).status_code == 401
        a = member("Анна", "a")
        b = member("Борис", "b")
        for invalid in [{}, {WEIGHT: True, "user_id": b.id}, {"id": a.id}, {STATS: "true"},
                        {STATS: None}, {WEIGHT: 1}, {STATS: False, WEIGHT: 0}, {WEIGHT: []}, {WEIGHT: "false"}]:
            reply = a.http.patch(SETTINGS, json=invalid)
            assert reply.status_code == 422 and reply.json()["error"]["code"] == "INVALID_INPUT"
        assert a.http.get(SETTINGS, params={"user_id": b.id}).status_code == 422
        assert a.http.patch(SETTINGS, params={"user_id": b.id}, json=SHARED).status_code == 422
        for bad in [{"X-CSRF-Token": "invalid"}, {"Origin": "https://other.example.test"}]:
            assert a.http.patch(SETTINGS, headers=bad, json=SHARED).status_code == 403
        assert a.http.get(SETTINGS).json() == b.http.get(SETTINGS).json() == PRIVATE

    def test_it12_current_consent_and_friendship_guard_the_only_public_metrics(self, member):
        a, b, outsider = member("Анна", "a"), member("Борис", "b"), member("Вера", "c")
        for payload in [session_body(entries=[activity(sets=[attempt(1, 8, 32), attempt(2, 6, 34)])]),
                        session_body(comment="Второе занятие в тот же день")]:
            assert a.http.post(WORKOUTS, json=payload).status_code == 201
        assert a.http.patch(SETTINGS, json={STATS: True}).status_code == 200
        assert b.card(a).status_code == 404
        sent = a.invite(b).json()
        assert b.card(a).status_code == 404
        assert b.http.get(REQUESTS).json() == [sent]
        assert sent["sender"] == a.public
        assert b.decide(sent["id"], "accept").status_code == 200
        reply = b.card(a)
        assert reply.status_code == 200 and reply.headers["Cache-Control"] == "no-store"
        assert reply.json() == {**a.public, "workout_count": 2}
        assert a.card(b).json() == b.public
        assert a.http.patch(SETTINGS, json={WEIGHT: True, STATS: False}).status_code == 200
        assert b.card(a).json() == {**a.public, "current_weight": 70.5}
        assert a.http.patch(SETTINGS, json=SHARED).json() == SHARED
        assert b.card(a).json() == {**a.public, "current_weight": 70.5, "workout_count": 2}
        assert b.http.get(SEARCH, params={"q": "Анна"}).json() == [a.public]
        assert b.http.get(FRIENDS).json() == [a.public]
        assert outsider.card(a).status_code == a.card(a).status_code == 404
        assert a.http.patch(SETTINGS, json=PRIVATE).json() == PRIVATE
        assert b.card(a).json() == a.public
        assert a.http.patch(SETTINGS, json=SHARED).status_code == 200
        assert b.remove(a).status_code == 204
        assert b.card(a).status_code == 404
        assert a.http.get(SETTINGS).json() == SHARED

    def test_shared_missing_weight_and_zero_count_differ_from_hidden_keys(self, member, db_engine):
        a, b = member("Анна", "a"), member("Борис", "b")
        connect(b, a)
        assert a.http.patch(ME, json={"current_weight": None}).status_code == 200
        assert b.card(a).json() == a.public
        assert a.http.patch(SETTINGS, json=SHARED).status_code == 200
        assert b.card(a).json() == {**a.public, "current_weight": None, "workout_count": 0}
        assert a.http.patch(ME, json={"current_weight": 76.25}).status_code == 200
        assert b.card(a).json() == {**a.public, "current_weight": 76.25, "workout_count": 0}
        with db_engine.begin() as db:
            db.execute(sa.update(User).where(User.id == a.id).values(is_blocked=True))
        assert b.card(a).status_code == 404
        assert a.http.get(SETTINGS).status_code == 403

    def test_independent_first_patches_from_two_sessions_do_not_overwrite_each_other(self, member, db_engine):
        a = member("Анна", "a")
        with TestClient(a.http.app) as second:
            login = send(second, "login", ACCOUNT)
            assert login.status_code == 200
            headers = {"Origin": get_settings().frontend_origin, "X-CSRF-Token": login.headers["X-CSRF-Token"]}
            results = together(lambda: a.http.patch(SETTINGS, json={WEIGHT: True}),
                               lambda: second.patch(SETTINGS, headers=headers, json={STATS: True}))
        assert [response.status_code for response in results] == [200, 200]
        assert a.http.get(SETTINGS).json() == SHARED
        with db_engine.connect() as conn:
            assert conn.scalars(sa.select(UserSettings.user_id)).all() == [a.id]

    def test_commit_failure_preserves_previous_consent(self, member, db_engine):
        a, b = member("Анна", "a"), member("Борис", "b")
        connect(a, b)
        assert a.http.patch(SETTINGS, json=PRIVATE).status_code == 200
        with db_engine.begin() as db:
            db.execute(sa.text("""CREATE FUNCTION reject_settings() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN RAISE EXCEPTION 'controlled failure'; END $$"""))
            db.execute(sa.text("""CREATE CONSTRAINT TRIGGER fail_settings AFTER UPDATE ON user_settings
                DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION reject_settings()"""))
        failed = a.http.patch(SETTINGS, json=SHARED)
        assert failed.status_code == 500 and failed.json()["error"]["code"] == "DATABASE_ERROR"
        assert a.http.get(SETTINGS).json() == PRIVATE
        assert b.card(a).json() == a.public
        with db_engine.begin() as db:
            db.execute(sa.text("DROP TRIGGER fail_settings ON user_settings"))
        assert a.http.patch(SETTINGS, json=SHARED).status_code == 200


@pytest.mark.parametrize("feature_configuration", ["friends,privacy,weight_history"], indirect=True)
def test_shared_weight_matches_latest_measurement_even_after_legacy_profile_edit(member, db_engine, monkeypatch):
    monkeypatch.setattr(profile_service, "app_today", lambda: date(2026, 10, 10))
    a, b = member("Анна", "a"), member("Борис", "b")
    connect(a, b)
    assert a.http.patch(SETTINGS, json={WEIGHT: True}).status_code == 200
    assert a.http.post(BASE + "/body-weight", json={"measured_on": "2026-10-09", "weight": 64}).status_code == 201
    with db_engine.begin() as db:
        db.execute(sa.update(Profile).where(Profile.user_id == a.id).values(current_weight=89))
    assert a.http.get(ME).json()["current_weight"] == 70.5
    assert b.card(a).json() == {**a.public, "current_weight": 70.5}

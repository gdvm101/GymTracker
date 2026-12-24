from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from http.cookies import SimpleCookie

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import COOKIE_NAME
from app.db.models import AuthSession
from tests.integration.test_access import ACCOUNT, BASE, ME, login, send
from tests.integration.test_admin import ATHLETE, BLOCK, UNBLOCK, administrator, status


REMEMBER = {**ACCOUNT, "remember_me": True}


@pytest.mark.parametrize("feature_configuration", ["", "history_filters,remember_me_extra"], indirect=True)
def test_disabled_flag_rejects_persistence_and_accepts_normal_login(client, db_engine):
    assert send(client, "register").status_code == 201
    rejected = send(client, "login", REMEMBER)
    assert rejected.status_code == 422 and "set-cookie" not in rejected.headers
    error = rejected.json()["error"]
    assert error["code"] == "INVALID_INPUT" and error["details"] == {"field": "remember_me"}
    with Session(db_engine) as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(AuthSession)) == 0
    reply = send(client, "login", {**ACCOUNT, "remember_me": False})
    assert reply.status_code == 200
    assert "expires" not in reply.headers["set-cookie"].lower()


@pytest.mark.parametrize("feature_configuration", ["remember_me"], indirect=True)
@pytest.mark.parametrize("hours,secure", [(24, False), (3, True)])
def test_cookie_deadline_matches_the_same_server_session(client, db_engine, monkeypatch, hours, secure):
    monkeypatch.setenv("SESSION_TTL_HOURS", str(hours))
    monkeypatch.setenv("SESSION_COOKIE_SECURE", str(secure))
    get_settings.cache_clear()
    with TestClient(client.app, base_url="https://testserver") as browser:
        account = send(browser, "register").json()
        reply = send(browser, "login", REMEMBER)
        assert reply.status_code == 200 and reply.json() == account
        cookie = SimpleCookie(reply.headers["set-cookie"])[COOKIE_NAME]
        assert cookie["path"] == "/" and cookie["httponly"] and cookie["samesite"].lower() == "lax"
        assert bool(cookie["secure"]) is secure
        deadline = parsedate_to_datetime(cookie["expires"])
        for _ in range(2):
            profile = browser.get(ME)
            assert profile.status_code == 200 and "set-cookie" not in profile.headers
            assert profile.headers["X-CSRF-Token"] == reply.headers["X-CSRF-Token"]
        with Session(db_engine) as db:
            session = db.scalars(sa.select(AuthSession)).one()
            assert session.expires_at - session.created_at == timedelta(hours=hours)
            assert deadline == session.expires_at.replace(microsecond=0)


@pytest.mark.parametrize("feature_configuration", ["remember_me"], indirect=True)
def test_persistence_requires_explicit_consent_on_each_login(client):
    assert send(client, "register").status_code == 201
    for extra in [{}, {"remember_me": False}]:
        assert "expires=" in send(client, "login", REMEMBER).headers["set-cookie"].lower()
        reply = send(client, "login", {**ACCOUNT, **extra})
        assert reply.status_code == 200
        cookie = SimpleCookie(reply.headers["set-cookie"])[COOKIE_NAME]
        assert not cookie["expires"] and not cookie["max-age"]


@pytest.mark.parametrize("feature_configuration", ["remember_me"], indirect=True)
def test_invalid_requests_never_create_saved_sessions(client, db_engine):
    assert send(client, "register", REMEMBER).status_code == 422
    assert send(client, "register").status_code == 201
    for payload, expected in [({**ACCOUNT, "remember_me": "true"}, 422),
                              ({**REMEMBER, "password": "WrongPassword"}, 401)]:
        result = send(client, "login", payload)
        assert result.status_code == expected and "set-cookie" not in result.headers
    assert client.post(BASE + "/auth/login", json=REMEMBER).status_code == 403
    with Session(db_engine) as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(AuthSession)) == 0


@pytest.mark.parametrize("feature_configuration", ["remember_me"], indirect=True)
def test_it03_logout_revokes_only_the_current_saved_session(client, db_engine):
    assert send(client, "register").status_code == 201
    assert send(client, "login", REMEMBER).status_code == 200
    profile = client.get(ME)
    headers = {"Origin": get_settings().frontend_origin, "X-CSRF-Token": profile.headers["X-CSRF-Token"]}
    with TestClient(client.app) as other:
        other_headers = login(other)
        assert client.post(BASE + "/auth/logout", headers=other_headers).status_code == 403
        assert client.patch(ME, json={"name": "Иван"}, headers=headers).status_code == 200
        assert client.post(BASE + "/auth/logout", headers=headers).status_code == 204
        assert COOKIE_NAME not in client.cookies and client.get(ME).status_code == 401
        assert other.get(ME).json()["name"] == "Иван"
    with Session(db_engine) as db:
        sessions = db.scalars(sa.select(AuthSession).order_by(AuthSession.id)).all()
        assert len(sessions) == 2
        assert sessions[0].revoked_at and sessions[1].revoked_at is None


@pytest.mark.parametrize("feature_configuration", ["remember_me"], indirect=True)
def test_expired_session_requires_login_while_cookie_is_still_present(client, db_engine):
    assert send(client, "register").status_code == 201
    assert send(client, "login", REMEMBER).status_code == 200
    with db_engine.begin() as conn:
        conn.execute(sa.update(AuthSession).values(expires_at=datetime.now(timezone.utc) - timedelta(seconds=1)))
    assert COOKIE_NAME in client.cookies
    expired = client.get(ME)
    assert expired.status_code == 401 and expired.json()["error"]["code"] == "SESSION_EXPIRED"
    login(client)
    assert client.get(ME).status_code == 200


@pytest.mark.parametrize("feature_configuration", ["admin,remember_me"], indirect=True)
def test_unblocking_does_not_restore_saved_session(client, administrator):
    with TestClient(client.app) as athlete:
        user = send(athlete, "register", ATHLETE).json()
        credentials = {**ATHLETE, "remember_me": True}
        assert send(athlete, "login", credentials).status_code == 200
        assert client.patch(status(user["id"]), json=BLOCK).status_code == 200
        assert athlete.get(ME).status_code == 401
        rejected = send(athlete, "login", credentials)
        assert rejected.status_code == 403 and "set-cookie" not in rejected.headers
        assert client.patch(status(user["id"]), json=UNBLOCK).status_code == 200
        assert athlete.get(ME).status_code == 401
        assert send(athlete, "login", credentials).status_code == 200

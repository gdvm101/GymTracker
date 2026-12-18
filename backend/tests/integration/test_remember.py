from email.utils import parsedate_to_datetime

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AuthSession
from tests.integration.test_access import ACCOUNT, BASE, ME, login, send


@pytest.mark.parametrize("feature_configuration", ["remember_me"], indirect=True)
def test_it01_cookie_expires_with_session_and_logout_revokes_it(client, db_engine):
    assert send(client, "register").status_code == 201
    response = send(client, "login", {**ACCOUNT, "remember_me": True})
    assert response.status_code == 200
    cookie = response.headers["set-cookie"]
    expires = parsedate_to_datetime(cookie.split("expires=", 1)[1].split(";")[0])
    with Session(db_engine) as db:
        assert expires == db.scalar(select(AuthSession.expires_at)).replace(microsecond=0)
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie
    headers = {"Origin": response.request.headers["origin"], "X-CSRF-Token": response.headers["X-CSRF-Token"]}
    assert client.post(BASE + "/auth/logout", headers=headers).status_code == 204
    assert client.get(ME).status_code == 401
    assert "expires=" not in send(client, "login").headers["set-cookie"].lower()


def test_h_disallows_persistent_cookie(client):
    assert send(client, "register").status_code == 201
    assert send(client, "login", {**ACCOUNT, "remember_me": True}).status_code == 422
    login(client)
    assert client.get(ME).status_code == 200

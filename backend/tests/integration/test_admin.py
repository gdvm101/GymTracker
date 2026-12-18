from datetime import datetime, timedelta, timezone

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.errors import DomainError
from app.db.models import AuthSession, User
from app.tools.grant_admin import grant_admin
from tests.integration.test_access import ACCOUNT, BASE, ME, login, send
from tests.integration.test_friends import member, together


USERS = BASE + "/admin/users"
CATALOGUE = BASE + "/admin/exercises"
BLOCK = {"is_blocked": True}
UNBLOCK = {"is_blocked": False}
ATHLETE = {**ACCOUNT, "email": "athlete@example.test"}


def status(user_id):
    return f"{USERS}/{user_id}/status"


@pytest.fixture
def administrator(client, db_engine):
    registered = send(client, "register")
    assert registered.status_code == 201
    with Session(db_engine) as db, db.begin():
        assert grant_admin(db, ACCOUNT["email"])
    client.headers.update(login(client))
    return {**registered.json(), "role": "admin"}


@pytest.mark.parametrize("feature_configuration", ["", "friends,privacy"], indirect=True)
def test_disabled_admin_has_no_routes_even_for_admin(client, administrator):
    paths = client.get(BASE + "/openapi.json").json()["paths"]
    assert not any(path.startswith(BASE + "/admin/") for path in paths)
    assert client.get(USERS).status_code == 404
    assert client.patch(status(2), json=BLOCK).status_code == 404
    assert client.post(CATALOGUE, json={"name": "Тяга"}).status_code == 404
    assert client.patch(CATALOGUE + "/10", json={"name": "Жим"}).status_code == 404


@pytest.mark.parametrize("feature_configuration", ["admin"], indirect=True)
class TestAccountStatus:
    def test_it13_multiple_sessions_and_fresh_login_after_unblock(self, client, administrator, member):
        b = member("Борис", "athlete")
        c = member("Борис", "other")
        public = {"id": b.id, "email": ATHLETE["email"], "role": "user", **UNBLOCK}
        other = {**public, "id": c.id, "email": "other@example.test"}
        assert c.http.get(USERS).status_code == 403
        assert client.get(USERS).json() == [administrator, public, other]
        with TestClient(client.app) as second:
            assert send(second, "login", ATHLETE).status_code == 200
            for _ in range(2):
                reply = client.patch(status(b.id), json=BLOCK)
                assert reply.status_code == 200
                assert reply.json() == {**public, **BLOCK}
            assert client.get(USERS).json() == [administrator, {**public, **BLOCK}, other]
            assert b.http.get(ME).status_code == second.get(ME).status_code == 401
            assert b.http.patch(ME, json={"name": "После блокировки"}).status_code == 401
            blocked = send(second, "login", ATHLETE)
            assert blocked.status_code == 403 and blocked.json()["error"]["code"] == "ACCOUNT_BLOCKED"
            created = client.post(CATALOGUE, json={"name": "Подъём на носки"})
            assert created.status_code == 201
            exercise = created.json()
            assert exercise["id"] >= 100
            assert exercise == {"id": exercise["id"], "name": "Подъём на носки",
                                "description": None, "load_type": "external"}
            patch = {"description": "Стоя в тренажёре"}
            changed = client.patch(f"{CATALOGUE}/{exercise['id']}", json=patch)
            assert changed.status_code == 200 and changed.json() == {**exercise, **patch}
            rows = c.http.get(BASE + "/exercises").json()["items"]
            assert [row for row in rows if row["name"] == exercise["name"]] == [changed.json()]
            assert c.http.get(ME).status_code == 200
            assert client.patch(status(b.id), json=UNBLOCK).json() == public
            assert b.http.get(ME).status_code == second.get(ME).status_code == 401
            assert send(second, "login", ATHLETE).status_code == 200
            assert client.patch(status(b.id), json=UNBLOCK).json() == public
            assert second.get(ME).json()["name"] == "Борис"
            assert b.http.get(ME).status_code == 401

    def test_permissions_are_checked_for_each_request(self, client, administrator, member, db_engine):
        b = member("Борис", "athlete")
        with TestClient(client.app) as guest:
            assert guest.get(USERS).status_code == 401
            assert guest.patch(status(b.id), json=BLOCK).status_code == 401
        assert b.http.get(USERS).status_code == 403
        assert b.http.patch(status(administrator["id"]), json={"is_blocked": "x"}).status_code == 403
        for action in (BLOCK, UNBLOCK):
            assert client.patch(status(administrator["id"]), json=action).status_code == 403
        for headers, code in [({"X-CSRF-Token": ""}, "CSRF_FAILED"),
                              ({"Origin": "https://other.test"}, "FORBIDDEN")]:
            response = client.patch(status(b.id), headers=headers, json=BLOCK)
            assert response.status_code == 403 and response.json()["error"]["code"] == code
        with db_engine.begin() as conn:
            conn.execute(sa.update(User).where(User.id == administrator["id"]).values(role="user"))
        assert client.get(USERS).status_code == 403
        assert client.patch(status(b.id), json=BLOCK).status_code == 403
        assert b.http.get(ME).status_code == 200

    def test_status_and_list_reject_invalid_requests(self, client, administrator, member):
        b = member("Борис", "athlete")
        assert client.get(USERS + "?role=admin").status_code == 422
        assert client.patch(status(b.id) + "?role=admin", json=BLOCK).status_code == 422
        assert client.patch(status(0), json=BLOCK).status_code == 422
        assert client.patch(status(b.id + 100), json=BLOCK).status_code == 404
        bad = client.patch(status(b.id), json={"is_blocked": "true"})
        assert bad.status_code == 422 and bad.json()["error"]["details"] == {"field": "is_blocked"}
        assert client.patch(status(b.id), json={**BLOCK, "id": b.id}).status_code == 422
        assert b.http.get(ME).status_code == 200

    def test_revoke_only_live_sessions_and_discard_legacy_sessions(self, client, administrator, db_engine, member):
        b = member("Борис", "athlete")
        past = datetime.now(timezone.utc) - timedelta(days=2)
        with db_engine.begin() as conn:
            conn.execute(sa.update(User).where(User.id == b.id).values(is_blocked=True))
            for token, revoked, expires in [("a", past, past + timedelta(days=4)),
                                            ("b", None, past + timedelta(hours=1))]:
                conn.execute(sa.insert(AuthSession).values(user_id=b.id, token_hash=token * 64, created_at=past,
                                                           revoked_at=revoked, expires_at=expires))
        assert client.patch(status(b.id), json=UNBLOCK).status_code == 200
        assert b.http.get(ME).status_code == 401
        with db_engine.connect() as conn:
            rows = conn.execute(sa.select(AuthSession.revoked_at).where(AuthSession.user_id == b.id)
                                .order_by(AuthSession.id)).scalars().all()
            assert rows[0] is not None and rows[1:] == [past, None]

    def test_failed_commit_rolls_back_status_and_revocations(self, client, administrator, member, monkeypatch):
        b = member("Борис", "athlete")

        def fail_commit(db):
            db.flush()
            raise sa.exc.SQLAlchemyError("failed commit")

        with monkeypatch.context() as patch:
            patch.setattr(Session, "commit", fail_commit)
            result = client.patch(status(b.id), json=BLOCK)
            assert result.status_code == 500 and result.json()["error"]["code"] == "DATABASE_ERROR"
        assert client.get(USERS).json()[1]["is_blocked"] is False
        assert b.http.get(ME).status_code == 200

    def test_conflicting_write_rolls_back_all_sessions_then_allows_retry(self, client, administrator, member, db_engine):
        b = member("Борис", "athlete")
        with TestClient(client.app) as second:
            assert send(second, "login", ATHLETE).status_code == 200
            with db_engine.begin() as conn:
                conn.execute(sa.select(AuthSession.id).where(AuthSession.user_id == b.id)
                             .order_by(AuthSession.id.desc()).limit(1).with_for_update())
                reply = client.patch(status(b.id), json=BLOCK)
                assert reply.status_code == 409 and reply.json()["error"]["code"] == "CONFLICT"
            assert b.http.get(ME).status_code == second.get(ME).status_code == 200
            assert client.patch(status(b.id), json=BLOCK).status_code == 200
            assert b.http.get(ME).status_code == second.get(ME).status_code == 401

    def test_simultaneous_login_cannot_outlive_block(self, client, administrator, member):
        b = member("Борис", "athlete")
        with TestClient(client.app) as second:
            attempt, change = together(lambda: send(second, "login", ATHLETE),
                                       lambda: client.patch(status(b.id), json=BLOCK))
            assert attempt.status_code in {200, 403} and change.status_code == 200
            assert client.patch(status(b.id), json=UNBLOCK).status_code == 200
            assert second.get(ME).status_code == b.http.get(ME).status_code == 401

    def test_grant_admin_requires_existing_active_account_and_new_login(self, client, db_engine):
        with Session(db_engine) as db, pytest.raises(DomainError, match="NOT_FOUND"):
            grant_admin(db, ACCOUNT["email"])
        send(client, "register")
        login(client)
        with Session(db_engine) as db, db.begin():
            assert grant_admin(db, " A@EXAMPLE.test ")
        assert client.get(USERS).status_code == 401
        login(client)
        with Session(db_engine) as db, db.begin():
            assert not grant_admin(db, ACCOUNT["email"])
        assert client.get(USERS).status_code == 200
        with db_engine.begin() as conn:
            conn.execute(sa.update(User).values(is_blocked=True))
        with Session(db_engine) as db, pytest.raises(DomainError, match="ACCOUNT_BLOCKED"):
            grant_admin(db, ACCOUNT["email"])

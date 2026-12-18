from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from dataclasses import dataclass
from threading import Barrier

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.db.models import User
from app.db.models_social import FriendLink
from tests.integration.test_access import ACCOUNT, BASE, ME, send


SEARCH = BASE + "/users/search"
FRIENDS = BASE + "/friends"
REQUESTS = FRIENDS + "/requests"
PUBLIC = BASE + "/users/{id}/public"


@dataclass
class Member:
    http: TestClient
    id: int
    name: str

    @property
    def public(self):
        return {"id": self.id, "name": self.name}

    def invite(self, other):
        return self.http.post(REQUESTS, json={"recipient_id": other.id})

    def decide(self, request_id, action):
        return self.http.patch(f"{REQUESTS}/{request_id}", json={"action": action})

    def card(self, other):
        return self.http.get(PUBLIC.format(id=other.id))

    def remove(self, other):
        return self.http.delete(f"{FRIENDS}/{other.id}")


@pytest.fixture
def member(client):
    with ExitStack() as stack:
        def create(name, address):
            http = stack.enter_context(TestClient(client.app))
            credentials = {**ACCOUNT, "email": address + "@example.test"}
            registered = send(http, "register", credentials)
            assert registered.status_code == 201
            login = send(http, "login", credentials)
            assert login.status_code == 200
            http.headers.update({"Origin": get_settings().frontend_origin,
                                 "X-CSRF-Token": login.headers["X-CSRF-Token"]})
            profile = {"name": name, "current_weight": 70.5, "height": 182, "goal": "Выносливость"}
            assert http.patch(ME, json=profile).status_code == 200
            return Member(http, registered.json()["id"], name)
        yield create


def together(first, second):
    barrier = Barrier(2, timeout=5)

    def run(operation):
        barrier.wait()
        return operation()

    with ThreadPoolExecutor(max_workers=2) as pool:
        return list(pool.map(run, [first, second]))


def test_base_app_has_no_social_routes(client):
    paths = client.get(BASE + "/openapi.json").json()["paths"]
    assert not any(path in paths for path in (
        SEARCH, FRIENDS, REQUESTS, REQUESTS + "/{id}", FRIENDS + "/{id}", PUBLIC,
    ))
    assert client.get(FRIENDS).status_code == 404


@pytest.mark.parametrize("feature_configuration", ["friends"], indirect=True)
class TestFriends:
    def test_search_is_literal_case_insensitive_sorted_and_public(self, member, db_engine):
        owner = member("Иван", "owner")
        first = member("Иван_%", "first")
        second = member("Иван_%", "second")
        earlier = member("Алина Иванова", "third")
        hidden = member("Иван", "blocked")
        with db_engine.begin() as conn:
            conn.execute(sa.update(User).where(User.id == hidden.id).values(is_blocked=True))
        search = owner.http.get(SEARCH, params={"q": "  иВАН "})
        assert search.status_code == 200, search.text
        assert search.json() == [earlier.public, first.public, second.public]
        assert owner.http.get(SEARCH, params={"q": "_%"}).json() == [first.public, second.public]
        assert owner.http.get(SEARCH, params={"q": "example.test"}).json() == []
        assert owner.http.get(SEARCH, params={"q": "я" * 120}).json() == []
        assert owner.invite(hidden).status_code == 404
        assert hidden.http.get(FRIENDS).status_code == 403

    def test_access_validation_and_csrf(self, client, member):
        for path in (FRIENDS, REQUESTS, SEARCH + "?q=Иван", PUBLIC.format(id=1)):
            assert client.get(path).status_code == 401
        assert client.post(REQUESTS, json={"recipient_id": 1}).status_code == 401
        a = member("Анна", "a")
        b = member("Борис", "b")
        for params in ({}, {"q": "  "}, {"q": "\x00"}, {"q": "я" * 121}, {"q": "a", "user_id": 1}):
            assert a.http.get(SEARCH, params=params).status_code == 422
        for path in (FRIENDS, REQUESTS, PUBLIC.format(id=b.id)):
            assert a.http.get(path, params={"user_id": b.id}).status_code == 422
        for invalid in (a.id, -1, 0, 2**63, 2.5, True, str(b.id), None):
            reply = a.http.post(REQUESTS, json={"recipient_id": invalid})
            assert reply.status_code == 422 and reply.json()["error"]["details"]["field"] == "recipient_id"
        assert a.http.post(REQUESTS, json={"sender_id": b.id, "recipient_id": a.id}).status_code == 422
        assert a.http.post(REQUESTS, json={"recipient_id": 999999}).status_code == 404
        assert a.decide(1, "approved").status_code == 422
        for method, path, body in (("POST", REQUESTS, {"recipient_id": b.id}),
                                   ("PATCH", REQUESTS + "/1", {"action": "accept"}),
                                   ("DELETE", FRIENDS + "/2", None)):
            reply = a.http.request(method, path, json=body, headers={"X-CSRF-Token": "invalid"})
            assert reply.status_code == 403 and reply.json()["error"]["code"] == "CSRF_FAILED"
        assert b.http.get(REQUESTS).json() == []

    def test_it12_card_requires_an_accepted_pair_and_closes_on_removal(self, member):
        a, b, outsider = member("Андрей", "a"), member("Борис", "b"), member("Вера", "c")
        assert b.card(a).status_code == a.card(a).status_code == 404
        sent = a.invite(b)
        assert sent.status_code == 201, sent.text
        request_id = sent.json()["id"]
        expected = {"id": request_id, "sender": a.public, "recipient_id": b.id, "status": "pending"}
        assert sent.json() == expected
        assert b.http.get(REQUESTS).json() == [expected]
        assert a.http.get(REQUESTS).json() == outsider.http.get(REQUESTS).json() == []
        assert a.http.get(FRIENDS).json() == b.http.get(FRIENDS).json() == []
        assert a.card(b).status_code == b.card(a).status_code == 404
        assert a.remove(b).status_code == 404
        assert a.invite(b).status_code == b.invite(a).status_code == 409
        assert outsider.decide(request_id, "reject").status_code == a.decide(request_id, "accept").status_code == 404
        search = a.http.get(SEARCH, params={"q": "Бор"})
        assert search.json() == [b.public] and search.headers["X-Pending-Recipients"] == str(b.id)
        assert "X-Pending-Recipients" not in outsider.http.get(SEARCH, params={"q": "Бор"}).headers
        accepted = b.decide(request_id, "accept")
        assert accepted.status_code == 200 and accepted.json() == {**expected, "status": "accepted"}
        assert b.decide(request_id, "reject").status_code == a.invite(b).status_code == 409
        assert b.http.get(REQUESTS).json() == []
        assert b.http.get(FRIENDS).json() == [a.public]
        assert a.http.get(FRIENDS).json() == [b.public]
        assert a.card(b).json() == b.public and b.card(a).json() == a.public
        assert outsider.card(a).status_code == outsider.remove(b).status_code == 404
        assert b.http.patch(PUBLIC.format(id=a.id), json={"name": "Другое имя"}).status_code == 405
        removed = b.remove(a)
        assert removed.status_code == 204 and removed.content == b""
        assert a.http.get(FRIENDS).json() == b.http.get(FRIENDS).json() == []
        assert a.card(b).status_code == b.card(a).status_code == a.remove(b).status_code == 404
        assert a.http.get(ME).json()["current_weight"] == 70.5

    def test_rejection_retry_and_failed_replacement_preserve_the_right_id(self, member, db_engine):
        a, b = member("", "a"), member("Борис", "b")
        old = a.invite(b).json()
        assert old["sender"] == {"id": a.id, "name": ""}
        assert b.decide(old["id"], "reject").json()["status"] == "rejected"
        assert b.decide(old["id"], "accept").status_code == 409
        assert b.http.get(FRIENDS).json() == b.http.get(REQUESTS).json() == []
        assert "X-Pending-Recipients" not in a.http.get(SEARCH, params={"q": "Борис"}).headers
        with db_engine.begin() as conn:
            conn.execute(sa.text("""CREATE FUNCTION reject_link() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN RAISE EXCEPTION 'controlled failure'; END $$"""))
            conn.execute(sa.text("""CREATE CONSTRAINT TRIGGER fail_link AFTER INSERT ON friend_links
                DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION reject_link()"""))
        failed = b.invite(a)
        assert failed.status_code == 500 and failed.json()["error"]["code"] == "DATABASE_ERROR"
        with db_engine.begin() as conn:
            assert conn.execute(sa.select(FriendLink.id, FriendLink.status)).one() == (old["id"], "rejected")
            conn.execute(sa.text("DROP TRIGGER fail_link ON friend_links"))
        again = b.invite(a).json()
        assert again["id"] != old["id"] and again["sender"] == b.public
        assert b.decide(old["id"], "accept").status_code == 404
        assert a.http.get(REQUESTS).json() == [again]
        assert a.decide(again["id"], "accept").status_code == 200
        assert a.card(b).json() == b.public

    def test_blocked_people_disappear_from_pending_and_accepted_links(self, member, db_engine):
        a, b, c = member("Анна", "a"), member("Борис", "b"), member("Вера", "c")
        assert b.decide(a.invite(b).json()["id"], "accept").status_code == 200
        incoming_id = c.invite(b).json()["id"]
        with db_engine.begin() as db:
            db.execute(sa.update(User).where(User.id.in_([a.id, c.id])).values(is_blocked=True))
        assert b.http.get(FRIENDS).json() == b.http.get(REQUESTS).json() == []
        assert b.card(a).status_code == b.decide(incoming_id, "accept").status_code == 404
        assert b.remove(a).status_code == 404

    def test_crossed_invitations_and_competing_decisions_have_one_winner(self, member, db_engine):
        a, b = member("Анна", "a"), member("Борис", "b")
        attempts = together(lambda: a.invite(b), lambda: b.invite(a))
        assert sorted(reply.status_code for reply in attempts) == [201, 409]
        saved = next(reply.json() for reply in attempts if reply.status_code == 201)
        receiver, address = (a, "a") if a.id == saved["recipient_id"] else (b, "b")
        with TestClient(receiver.http.app) as second:
            login = send(second, "login", {**ACCOUNT, "email": address + "@example.test"})
            headers = {"Origin": get_settings().frontend_origin, "X-CSRF-Token": login.headers["X-CSRF-Token"]}
            request_id = saved["id"]
            decisions = together(lambda: receiver.decide(request_id, "accept"),
                                 lambda: second.patch(f"{REQUESTS}/{request_id}", json={"action": "reject"}, headers=headers))
        assert sorted(reply.status_code for reply in decisions) == [200, 409]
        winner = next(reply.json() for reply in decisions if reply.status_code == 200)
        with db_engine.connect() as conn:
            assert conn.execute(sa.select(FriendLink.id, FriendLink.status)).one() == (request_id, winner["status"])
        assert receiver.http.get(REQUESTS).json() == []
        assert a.http.get(FRIENDS).json() == ([b.public] if winner["status"] == "accepted" else [])

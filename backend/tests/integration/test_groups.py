from datetime import date

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from app.db.models import User, UserSettings
from app.db.models_social import FriendLink, GroupMember, TrainingGroup
from app.services import groups_service
from tests.integration.test_access import BASE, login
from tests.integration.test_friends import member, together
from tests.integration.test_privacy import SETTINGS, SHARED, STATS, connect
from tests.integration.test_workouts import WORKOUTS, activity, attempt, session_body


GROUPS = BASE + "/groups"


def create(owner, name="Секция"):
    result = owner.http.post(GROUPS, json={"name": name})
    assert result.status_code == 201, result.text
    group = result.json()
    assert group == {"id": group["id"], "name": name.strip(), "joined": True}
    return GROUPS + "/" + str(group["id"])


def rank(person, count=0, place=1):
    return {"place": place, "user": person.public, "workout_count": count}


@pytest.mark.parametrize("feature_configuration", ["friends,privacy,groups_extra"], indirect=True)
def test_groups_are_optional(client):
    paths = client.get(BASE + "/openapi.json").json()["paths"]
    assert not any(path.startswith(GROUPS) for path in paths)
    for path in ("", "/1/members", "/1/ranking"):
        assert client.get(GROUPS + path).status_code == 404
    assert client.post(GROUPS, json={"name": "Секция"}).status_code == 404
    assert client.post(GROUPS + "/1/membership").status_code == 404
    assert client.delete(GROUPS + "/1/membership").status_code == 404


@pytest.mark.parametrize("feature_configuration", ["groups"], indirect=True)
class TestGroups:
    def test_creation_validation_session_origin_and_csrf(self, client, member):
        assert client.get(GROUPS).status_code == 401
        a = member("Анна", "a")
        assert a.http.get(GROUPS).json() == []
        for body in [{}, {"name": 1}, {"name": " \t"}, {"name": "Я" * 121}, {"name": "а\x00б"},
                     {"name": "Группа", "created_by": a.id}]:
            assert a.http.post(GROUPS, json=body).status_code == 422
        assert a.http.post(GROUPS, json={"name": "Группа"}, headers={"Origin": "https://other.test"}).status_code == 403
        assert a.http.get(GROUPS).json() == []
        url = create(a, "  " + "Я" * 120 + "  ")
        for method in ["POST", "DELETE"]:
            path = url + "/membership"
            assert a.http.request(method, path, headers={"X-CSRF-Token": "bad"}).status_code == 403
            assert a.http.request(method, path, json={"user_id": 25}).status_code == 422
            assert a.http.request(method, path, params={"user_id": 25}).status_code == 422
            assert a.http.request(method, GROUPS + "/999/membership").status_code == 404
        assert a.http.get(url + "/members").json() == [a.public]
        assert a.http.get(GROUPS + "/0/members").status_code == 422
        assert a.http.get(GROUPS, params={"user_id": 1}).status_code == 422

    def test_owner_can_leave_and_rejoin_an_empty_group(self, member, db_engine):
        owner = member("Иван", "a")
        url = create(owner)
        other = create(owner)
        for _ in range(2):
            assert owner.http.delete(url + "/membership").status_code == 204
        assert owner.http.get(url + "/members").status_code == 404
        assert owner.http.get(url + "/ranking").status_code == 404
        assert owner.http.get(other + "/members").json() == [owner.public]
        assert [row["joined"] for row in owner.http.get(GROUPS).json()] == [True, False]
        with TestClient(owner.http.app) as second:
            headers = login(second)
            responses = together(lambda: owner.http.post(url + "/membership"),
                                 lambda: second.post(url + "/membership", headers=headers))
        assert [r.status_code for r in responses] == [204, 204]
        assert owner.http.get(url + "/members").json() == [owner.public]
        with db_engine.connect() as db:
            assert db.scalars(sa.select(TrainingGroup.created_by)).all() == [owner.id, owner.id]
            assert db.scalar(sa.select(sa.func.count()).select_from(GroupMember)) == 2

    def test_membership_failure_rolls_back_group(self, member, db_engine):
        a = member("Анна", "a")
        with db_engine.begin() as db:
            db.execute(sa.text("""CREATE FUNCTION reject_member() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN RAISE EXCEPTION 'controlled failure'; END $$"""))
            db.execute(sa.text("""CREATE CONSTRAINT TRIGGER fail_member AFTER INSERT ON group_members
                DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION reject_member()"""))
        failed = a.http.post(GROUPS, json={"name": "Секция"})
        assert failed.status_code == 500 and failed.json()["error"]["code"] == "DATABASE_ERROR"
        assert a.http.get(GROUPS).json() == []
        with db_engine.connect() as db:
            assert db.scalar(sa.select(sa.func.count()).select_from(GroupMember)) == 0

    def test_current_week_open_boundaries_and_same_day_sessions(self, member, monkeypatch):
        monkeypatch.setattr(groups_service, "app_today", lambda: date(2026, 10, 11))
        a = member("Анна", "a")
        url = create(a) + "/ranking"
        for day in ("04", "05", "11", "11", "12"):
            payload = session_body("2026-10-" + day, entries=[activity(sets=[attempt(1, 8, 30), attempt(2, 6, 32)])])
            assert a.http.post(WORKOUTS, json=payload).status_code == 201
        assert a.http.get(url).json() == [rank(a, 3)]
        assert a.http.get(url + "?date_from=2026-10-11&date_to=2026-10-11").json() == [rank(a, 2)]
        assert a.http.get(url + "?date_from=2026-10-12").json() == [rank(a, 1)]
        assert a.http.get(url + "?date_to=2026-10-05").json() == [rank(a, 2)]
        assert a.http.get(url + "?date_to=2026-10-03").json() == [rank(a)]
        for query in ("date_to=2026-02-29", "date_from=2026-10-05&date_to=2026-10-04", "user_id=1"):
            assert a.http.get(url + "?" + query).status_code == 422


@pytest.mark.parametrize("feature_configuration", ["groups,friends,privacy"], indirect=True)
def test_it15_membership_ranking_and_revocation(member, monkeypatch):
    monkeypatch.setattr(groups_service, "app_today", lambda: date(2026, 10, 9))
    a, b = member("Анна", "a"), member("Борис", "b")
    c, outsider = member("Вера", "c"), member("Глеб", "d")
    connect(b, a)
    connect(a, c)
    assert b.http.patch(SETTINGS, json=SHARED).status_code == 200
    for person, count in [(a, 2), (b, 3), (c, 4)]:
        for _ in range(count):
            assert person.http.post(WORKOUTS, json=session_body()).status_code == 201
    url = create(a)
    for person in (b, c):
        assert person.http.get(GROUPS).json()[0]["joined"] is False
        for _ in range(2):
            assert person.http.post(url + "/membership").status_code == 204
    assert a.http.get(url + "/members").json() == [a.public, b.public, c.public]
    response = a.http.get(url + "/ranking")
    assert response.headers["Cache-Control"] == "no-store"
    assert response.json() == [rank(b, 3), rank(a, 2, 2)]
    assert b.http.get(url + "/ranking").json() == [rank(b, 3)]
    for suffix in ["/members", "/ranking"]:
        denied = outsider.http.get(url + suffix)
        assert denied.status_code == 404
        assert denied.json() == outsider.http.get(GROUPS + "/999" + suffix).json()
    assert c.http.patch(SETTINGS, json={STATS: True}).status_code == 200
    assert a.http.get(url + "/ranking").json() == [rank(c, 4), rank(b, 3, 2), rank(a, 2, 3)]
    assert c.http.patch(SETTINGS, json={STATS: False}).status_code == 200
    assert b.http.delete(url + "/membership").status_code == 204
    assert b.http.get(url + "/members").status_code == 404
    assert b.http.get(url + "/ranking").status_code == 404
    assert a.http.get(url + "/members").json() == [a.public, c.public]
    assert a.http.get(url + "/ranking").json() == [rank(a, 2)]


@pytest.mark.parametrize("feature_configuration", ["groups,privacy,friends"], indirect=True)
def test_public_consent_requires_active_friendship_and_membership(member, db_engine):
    a, b, c = member("Яна", "a"), member("Алексей", "b"), member("Алексей", "c")
    url = create(a)
    for person in (c, b):
        assert person.http.post(url + "/membership").status_code == 204
        assert person.http.patch(SETTINGS, json=SHARED).status_code == 200
    invite = a.invite(b).json()
    assert a.http.get(url + "/ranking").json() == [rank(a)]
    assert b.decide(invite["id"], "accept").status_code == 200
    assert a.http.get(url + "/members").json() == [b.public, c.public, a.public]
    assert a.http.get(url + "/ranking").json() == [rank(a), rank(b, place=2)]
    assert a.remove(b).status_code == 204
    assert a.http.get(url + "/ranking").json() == [rank(a)]
    connect(a, c)
    with db_engine.begin() as db:
        db.execute(sa.update(User).where(User.id == c.id).values(is_blocked=True))
    assert a.http.get(url + "/ranking").json() == [rank(a)]
    assert a.http.get(url + "/members").json() == [b.public, a.public]


@pytest.mark.parametrize("feature_configuration", ["groups", "groups,privacy", "groups,friends"], indirect=True)
def test_missing_feature_hides_saved_friend_counters(member, db_engine):
    a, b = member("Анна", "a"), member("Борис", "b")
    url = create(a)
    assert b.http.post(url + "/membership").status_code == 204
    with db_engine.begin() as db:
        db.execute(sa.insert(FriendLink).values(sender_id=b.id, recipient_id=a.id, status="accepted"))
        db.execute(sa.insert(UserSettings).values(user_id=b.id, **SHARED))
    assert a.http.get(url + "/members").json() == [a.public, b.public]
    assert a.http.get(url + "/ranking").json() == [rank(a)]

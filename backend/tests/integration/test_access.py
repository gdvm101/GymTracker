from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from threading import Barrier

from fastapi.testclient import TestClient
import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import COOKIE_NAME, decode_session_token, hash_session_token, verify_password
from app.db.models import AuthSession, Profile, Program, ProgramExercise, User, Workout, WorkoutExercise, WorkoutSet
from app.repositories.users import UsersRepository


BASE = "/api/v1"
ME = BASE + "/users/me"
ACCOUNT = {"email": "a@example.test", "password": "TestPass10"}


def send(client, action, credentials=ACCOUNT, **kwargs):
    return client.post(f"{BASE}/auth/{action}", json=credentials,
                       headers={"Origin": get_settings().frontend_origin}, **kwargs)


def login(client):
    result = send(client, "login")
    assert result.status_code == 200
    return {"Origin": get_settings().frontend_origin, "X-CSRF-Token": result.headers["X-CSRF-Token"]}


def test_it_01_account_session_and_hash(client, db_engine):
    registration = send(client, "register", {**ACCOUNT, "email": " A@Example.TEST "})
    assert registration.status_code == 201 and "set-cookie" not in registration.headers
    registered = registration.json()
    assert registered == {"id": registered["id"], "email": ACCOUNT["email"], "role": "user", "is_blocked": False}
    result = send(client, "login")
    assert result.status_code == 200 and result.json() == registered
    cookie = result.headers["Set-Cookie"].lower()
    assert all(value in cookie for value in ("httponly", "samesite=lax", "path=/"))
    assert "max-age" not in cookie and "expires=" not in cookie
    me = client.get(ME)
    assert me.status_code == 200 and me.headers["Cache-Control"] == "no-store"
    assert result.headers["X-CSRF-Token"] == me.headers["X-CSRF-Token"]
    assert me.json() == {"id": registered["id"], "email": ACCOUNT["email"], "role": "user",
                         "name": "", "height": None, "current_weight": None, "goal": None}
    with Session(db_engine) as db:
        user = db.scalars(sa.select(User)).one()
        assert user.password_hash.startswith("$argon2id$") and verify_password(user.password_hash, ACCOUNT["password"])
        assert db.scalars(sa.select(Profile.user_id)).one() == user.id
        session = db.scalars(sa.select(AuthSession)).one()
        assert session.token_hash == hash_session_token(decode_session_token(client.cookies[COOKIE_NAME]))
        assert session.revoked_at is None
        assert session.expires_at - session.created_at == timedelta(hours=24)


def test_it_02_input_uniqueness_and_credentials(client, db_engine):
    assert send(client, "register").status_code == 201
    conflict = send(client, "register", {**ACCOUNT, "email": " A@Example.test "})
    assert conflict.status_code == 409 and conflict.json()["error"]["code"] == "EMAIL_TAKEN"
    for field, value in [("email", "invalid"), ("password", "1234567"), ("role", "admin")]:
        reply = send(client, "register", {**ACCOUNT, field: value})
        assert reply.status_code == 422 and reply.json()["error"]["details"]["field"] == field
    unknown = send(client, "login", {**ACCOUNT, "email": "missing@example.test"})
    wrong = send(client, "login", {**ACCOUNT, "password": "incorrect"})
    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json() == wrong.json() and wrong.json()["error"]["code"] == "INVALID_CREDENTIALS"
    with Session(db_engine) as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(User)) == 1
        assert not db.scalar(sa.select(sa.func.count()).select_from(AuthSession))


def test_it_03_independent_logins_and_logout(client, db_engine):
    send(client, "register")
    first = login(client)
    with TestClient(client.app) as second:
        second_header = login(second)
        assert first["X-CSRF-Token"] != second_header["X-CSRF-Token"]
        raw = client.cookies[COOKIE_NAME]
        result = client.post(BASE + "/auth/logout", headers=first)
        assert result.status_code == 204 and not result.content and COOKIE_NAME not in client.cookies
        assert client.get(ME).status_code == 401
        client.cookies.set(COOKIE_NAME, raw)
        assert client.get(ME).status_code == 401
        assert second.get(ME).status_code == 200
    with Session(db_engine) as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(AuthSession).where(AuthSession.revoked_at.is_(None))) == 1


def test_origin_csrf_and_profile_ownership(client):
    for action in ("register", "login"):
        for headers in ({}, {"Origin": "http://other.test"}):
            assert client.post(f"{BASE}/auth/{action}", json=ACCOUNT, headers=headers).status_code == 403
    assert client.patch(ME, json={"name": "А"}, headers={"Origin": get_settings().frontend_origin}).status_code == 401
    send(client, "register")
    headers = login(client)
    account_b = {**ACCOUNT, "email": "b@example.test"}
    with TestClient(client.app) as second:
        send(second, "register", account_b)
        other = send(second, "login", account_b)
        for supplied, code in [
            ({"Origin": get_settings().frontend_origin}, "CSRF_FAILED"),
            ({**headers, "X-CSRF-Token": other.headers["X-CSRF-Token"]}, "CSRF_FAILED"),
            ({**headers, "Origin": "http://other.test"}, "FORBIDDEN"),
        ]:
            denied = client.patch(ME, json={"name": "Новая запись"}, headers=supplied)
            assert denied.status_code == 403 and denied.json()["error"]["code"] == code
        assert client.get(ME).json()["name"] == ""
        good = client.patch(ME, json={"name": "Александр", "height": 180, "current_weight": 70.5, "goal": "Набор массы"}, headers=headers)
        assert good.status_code == 200
        assert set(good.json()) == {"name", "height", "current_weight", "goal"}
        assert isinstance(good.json()["current_weight"], float)
        assert second.get(ME).json()["name"] == ""
        assert client.patch(ME, json={"user_id": other.json()["id"]}, headers=headers).status_code == 422
        assert client.patch(ME, json={}, headers=headers).status_code == 422
        assert client.patch(ME, json={"height": 0}, headers=headers).status_code == 422
        assert client.patch(ME, json={"goal": None, "current_weight": None}, headers=headers).status_code == 200
        data = client.get(ME).json()
        assert data["height"] == 180 and data["name"] == "Александр" and data["goal"] is data["current_weight"] is None


def test_expiry_and_blocked_account(client, db_engine):
    send(client, "register")
    headers = login(client)
    with db_engine.begin() as conn:
        conn.execute(sa.update(AuthSession).values(expires_at=datetime.now(timezone.utc)-timedelta(seconds=1)))
    expired = client.patch(ME, json={"name": "Истёкший сеанс"}, headers=headers)
    assert expired.status_code == 401 and expired.json()["error"]["code"] == "SESSION_EXPIRED"
    login(client)
    with db_engine.begin() as conn:
        conn.execute(sa.update(User).values(is_blocked=True))
    blocked = client.get(ME)
    assert blocked.status_code == 403 and blocked.json()["error"]["code"] == "ACCOUNT_BLOCKED"
    assert send(client, "login").status_code == 403


def test_it_22_two_requests_one_normalized_account(client, db_engine, monkeypatch):
    barrier = Barrier(2)
    insert = UsersRepository.insert_account
    def synchronized_insert(repo, email, password_hash):
        barrier.wait(timeout=10)
        return insert(repo, email, password_hash)
    monkeypatch.setattr(UsersRepository, "insert_account", synchronized_insert)

    def attempt(address):
        with TestClient(client.app) as one_client:
            reply = send(one_client, "register", {**ACCOUNT, "email": address})
            if reply.status_code != 201:
                assert reply.json()["error"]["code"] == "EMAIL_TAKEN"
            return reply.status_code
    with ThreadPoolExecutor(max_workers=2) as threads:
        assert sorted(threads.map(attempt, ["a@example.test", " A@Example.test "])) == [201, 409]
    with Session(db_engine) as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(User)) == 1
        assert db.scalar(sa.select(sa.func.count()).select_from(Profile)) == 1


def test_registration_rolls_back_user_if_profile_write_fails(client, db_engine):
    def fail_profile(connection, cursor, statement, parameters, context, executemany):
        if statement.startswith("INSERT INTO profiles"):
            raise sa.exc.SQLAlchemyError("simulated write failure")
    sa.event.listen(db_engine, "before_cursor_execute", fail_profile)
    try:
        result = send(client, "register")
        assert result.status_code == 500 and result.json()["error"]["code"] == "DATABASE_ERROR"
    finally:
        sa.event.remove(db_engine, "before_cursor_execute", fail_profile)
    with Session(db_engine) as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(User)) == 0


def test_dashboard_reads_only_current_users_data(client, db_engine):
    for path in ("/programs", "/workouts", "/stats/summary"):
        assert client.get(BASE + path).status_code == 401
    owner = send(client, "register").json()["id"]
    other = send(client, "register", {**ACCOUNT, "email": "b@example.test"}).json()["id"]
    login(client)
    assert client.get(BASE + "/programs").json() == []
    assert client.get(BASE + "/workouts").json() == {"items": []}
    assert client.get(BASE + "/stats/summary").json() == {"workout_count": 0}
    with Session(db_engine) as db, db.begin():
        for who in (owner, other):
            plan = Program(user_id=who, name="План")
            db.add(plan)
            db.flush()
            db.add(ProgramExercise(program_id=plan.id, exercise_id=10, planned_sets=3, planned_reps=8, position=1))
            for day in (9, 10):
                activity = Workout(user_id=who, date=date(2026, 10, day), comment=f"Занятие {who}")
                db.add(activity)
                db.flush()
                exercise = WorkoutExercise(workout_id=activity.id, exercise_id=10, position=1)
                db.add(exercise)
                db.flush()
                for number in (1, 2):
                    db.add(WorkoutSet(workout_exercise_id=exercise.id, set_number=number, repetitions=8, weight=30))
    plans = client.get(BASE + "/programs").json()
    assert len(plans) == 1 and plans[0]["exercise_count"] == 1
    rows = client.get(BASE + "/workouts").json()["items"]
    assert [row["date"] for row in rows] == ["2026-10-10", "2026-10-09"]
    assert all(row["comment"] == f"Занятие {owner}" and row["set_count"] == 2 and row["exercise_count"] == 1 for row in rows)
    assert client.get(BASE + "/stats/summary").json() == {"workout_count": 2}
    summary = BASE + "/stats/summary"
    assert client.get(summary, params={"date_from": "2026-10-10", "date_to": "2026-10-10"}).json() == {"workout_count": 1}
    assert client.get(summary, params={"date_from": "2026-10-11", "date_to": "2026-10-10"}).status_code == 422
    assert client.get(BASE + "/workouts", params={"exercise_id": 10}).status_code == 422

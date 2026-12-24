from datetime import datetime, timedelta, timezone

import pytest
import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.db.models_social import Notification
from app.repositories.social import SocialRepository
from app.repositories.training import TrainingRepository
from app.schemas.training import WorkoutCreateDTO
from app.services.notifications_service import NotificationsService
from tests.integration.test_access import BASE
from tests.integration.test_achievements import RECORDS, awards, save
from tests.integration.test_friends import REQUESTS, member, together
from tests.integration.test_workouts import WORKOUTS, activity, attempt, counts, session_body


EVENTS = BASE + "/notifications"
BOTH = "notifications,achievements,friends"


def events(person):
    response = person.http.get(EVENTS)
    assert response.status_code == 200 and response.headers["Cache-Control"] == "no-store"
    return response.json()


def replay(engine, user_id, event):
    with Session(engine) as db, db.begin():
        service = NotificationsService(SocialRepository(db))
        service.record_event(user_id, event["kind"], event["subject_id"])


@pytest.mark.parametrize("feature_configuration", ["", "notifications", "notifications_extra,achievements,friends"],
                         indirect=True)
def test_r46_requires_notifications_and_at_least_one_source(client):
    assert EVENTS not in client.get(BASE + "/openapi.json").json()["paths"]
    assert client.get(EVENTS).status_code == 404


@pytest.mark.parametrize("feature_configuration", ["achievements,friends"], indirect=True)
def test_disabled_sources_keep_their_own_results_without_events(member, db_engine):
    a, b = member("Анна", "a"), member("Борис", "b")
    assert a.invite(b).status_code == 201
    assert save(b.http, {})["new_achievements"][0]["code"] == "workout_1"
    with db_engine.connect() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(Notification)) == 0


@pytest.mark.parametrize("feature_configuration", ["records,achievements,notifications"], indirect=True)
def test_it14_record_and_award_produce_one_private_event(member, db_engine):
    a, b = member("Анна", "a"), member("Борис", "b")
    assert events(a) == []
    first = save(a.http, {}, session_body(entries=[activity(sets=[attempt(1, 6, 32)])]))
    award, = first["new_achievements"]
    original, = events(a)
    assert set(original) == {"id", "kind", "subject_id", "title", "created_at"}
    assert original["kind"] == "achievement_awarded"
    assert original["subject_id"] == award["code"] == "workout_1"
    assert original["title"] == award["title"] == "Первая тренировка"
    assert datetime.fromisoformat(original["created_at"]).utcoffset() is not None
    second = save(a.http, {}, session_body("2026-10-10", entries=[activity(sets=[attempt(1, 8, 34)])]))
    assert second["new_records"] == a.http.get(RECORDS).json()["items"]
    assert second["new_records"][0]["max_weight"] == 34
    assert second["new_achievements"] == [] and awards(a.http) == [award]
    replay(db_engine, a.id, original)
    assert events(a) == [original] and events(b) == []


@pytest.mark.parametrize("feature_configuration", ["notifications,achievements,workout_delete"], indirect=True)
def test_each_new_award_gets_an_event_when_previous_workouts_cross_multiple_thresholds(member, db_engine):
    a = member("Анна", "a")
    previous = WorkoutCreateDTO.model_validate(session_body())
    with Session(db_engine) as db, db.begin():
        training = TrainingRepository(db)
        for _ in range(99):
            training.insert_workout(a.id, previous)
    assert events(a) == []
    saved = save(a.http, {})
    messages = events(a)
    assert [row["subject_id"] for row in messages] == ["workout_100", "workout_10", "workout_1"]
    assert [row["title"] for row in messages] == [award["title"] for award in reversed(saved["new_achievements"])]
    assert a.http.delete(f"{WORKOUTS}/{saved['id']}").status_code == 204
    assert save(a.http, {})["new_achievements"] == []
    assert events(a) == messages


@pytest.mark.parametrize("feature_configuration", ["friends,notifications"], indirect=True)
def test_it18_only_recipient_sees_request_even_after_decision_or_replacement(client, member, db_engine):
    a, b, c = member("Анна", "a"), member("Борис", "b"), member("Вера", "c")
    assert client.get(EVENTS).status_code == 401
    assert a.http.get(EVENTS, params={"user_id": b.id}).status_code == 422
    assert a.http.post(EVENTS, json={"user_id": b.id}).status_code == 405
    sent = a.invite(b)
    assert sent.status_code == 201
    request_id = sent.json()["id"]
    event, = events(b)
    assert set(event) == {"id", "kind", "subject_id", "title", "created_at"}
    assert event["kind"] == "friend_request" and event["subject_id"] == str(request_id)
    assert event["title"] == "Запрос в друзья"
    assert a.invite(b).status_code == 409
    replay(db_engine, b.id, event)
    assert events(a) == events(c) == [] and events(b) == [event]

    assert b.decide(request_id, "reject").status_code == 200
    assert b.http.get(REQUESTS).json() == [] and events(b) == [event]
    replacement = a.invite(b).json()
    assert replacement["id"] != request_id
    fresh, saved = events(b)
    assert saved == event and fresh["subject_id"] == str(replacement["id"])
    assert b.decide(replacement["id"], "accept").status_code == 200
    assert b.remove(a).status_code == 204
    assert events(b) == [fresh, event] and events(a) == []


@pytest.mark.parametrize("feature_configuration", [BOTH], indirect=True)
def test_order_by_timestamp_then_id_and_parallel_replay(member, db_engine):
    a, b, c = member("Анна", "a"), member("Борис", "b"), member("Вера", "c")
    save(a.http, {})
    assert b.invite(a).status_code == c.invite(a).status_code == 201
    newest, middle, first = events(a)
    when = datetime(2026, 10, 10, 9, 15, tzinfo=timezone.utc)
    with db_engine.begin() as db:
        db.execute(sa.update(Notification).where(Notification.user_id == a.id).values(created_at=when))
        db.execute(sa.update(Notification).where(Notification.id == newest["id"])
                   .values(created_at=when - timedelta(days=1)))
    before = events(a)
    assert [row["id"] for row in before] == [middle["id"], first["id"], newest["id"]]
    together(lambda: replay(db_engine, a.id, middle), lambda: replay(db_engine, a.id, middle))
    assert events(a) == before


@pytest.mark.parametrize("feature_configuration", [BOTH], indirect=True)
@pytest.mark.parametrize("source", ["achievement", "request"])
def test_failed_notification_reverts_source_and_allows_retry(member, db_engine, source):
    a, b = member("Анна", "a"), member("Борис", "b")
    with db_engine.begin() as db:
        db.execute(sa.text("""CREATE FUNCTION reject_event() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN RAISE EXCEPTION 'controlled notification failure'; END $$"""))
        db.execute(sa.text("""CREATE CONSTRAINT TRIGGER reject_notification AFTER INSERT ON notifications
            DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION reject_event()"""))

    def send():
        if source == "request":
            return b.invite(a)
        return a.http.post(WORKOUTS, json=session_body())

    failed = send()
    assert failed.status_code == 500 and failed.json()["error"]["code"] == "DATABASE_ERROR"
    assert events(a) == [] and a.http.get(REQUESTS).json() == []
    assert awards(a.http) == [] and counts(db_engine) == (0, 0, 0)
    with db_engine.begin() as db:
        db.execute(sa.text("DROP TRIGGER reject_notification ON notifications"))
    assert send().status_code == 201
    assert len(events(a)) == 1 and events(b) == []

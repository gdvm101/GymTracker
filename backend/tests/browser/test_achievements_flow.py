from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from playwright.sync_api import expect
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.repositories.training import TrainingRepository
from app.schemas.training import WorkoutCreateDTO
from tests.browser.helpers import authenticate
from tests.browser.test_charts_flow import workout
from tests.browser.test_measurements_flow import navigate
from tests.browser.test_records_flow import record_rows
from tests.browser.test_statistics_flow import record_workout


def award_rows(page):
    return page.get_by_role("table", name="Полученные достижения").locator("tbody tr")


def feedback(page):
    return page.get_by_role("status").filter(has_text="Тренировка сохранена.")


@pytest.mark.parametrize("site", ["achievements"], indirect=True)
def test_first_award_survives_reload_and_confirmation_is_shown_once(site, screen):
    page, width = screen
    authenticate(page, site)
    page.goto(site + "/app/profile")
    expect(page.get_by_text("Пока нет достижений.", exact=False)).to_be_visible()
    expect(page.get_by_role("heading", name="Личные рекорды")).to_have_count(0)
    navigate(page, width, "История")
    record_workout(page, "2026-10-09", "Первое занятие", [(8, 32)])
    expect(feedback(page).get_by_text("Новое достижение", exact=True)).to_be_visible()
    expect(feedback(page).get_by_role("listitem")).to_have_text(["Первая тренировка"])
    assert "workout_1" not in str(page.evaluate("history.state"))
    page.reload()
    expect(feedback(page)).to_be_visible()
    expect(feedback(page).get_by_role("listitem")).to_have_count(0)
    navigate(page, width, "Профиль")
    award, = page.request.get(site + "/api/v1/achievements").json()
    day = datetime.fromisoformat(award["awarded_at"]).astimezone(ZoneInfo(get_settings().app_tz))
    expect(award_rows(page).locator("td")).to_have_text(["Первая тренировка", day.strftime("%d.%m.%Y")])
    expect(award_rows(page).locator("time")).to_have_attribute("datetime", award["awarded_at"])
    page.reload()
    expect(award_rows(page)).to_have_count(1)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    navigate(page, width, "История")
    record_workout(page, "2026-10-09", "Ещё одно занятие", [(4, 34)])
    expect(feedback(page).get_by_role("listitem")).to_have_count(0)


@pytest.mark.parametrize("site", ["charts,volume,weight_history,records,achievements"], indirect=True)
def test_tenth_workout_shows_award_and_record_together(site, screen):
    page, width = screen
    headers = authenticate(page, site)
    for _ in range(9):
        workout(page, site, headers, "2026-10-09", [(4, 32)])
    page.goto(site + "/app/workouts")
    record_workout(page, "2026-10-10", "Десятая", [(5, 34)])
    expect(feedback(page).get_by_role("listitem")).to_have_text(["Жим гантелей — 34 кг", "10 тренировок"])
    navigate(page, width, "Профиль")
    expect(award_rows(page).locator("td:first-child")).to_have_text(["10 тренировок", "Первая тренировка"])
    expect(record_rows(page).locator("td")).to_have_text(["Жим гантелей", "34"])
    navigate(page, width, "История")
    record_workout(page, "2026-10-10", "Одиннадцатая", [(5, 34)])
    expect(feedback(page).get_by_role("listitem")).to_have_count(0)


@pytest.mark.parametrize("site", ["achievements"], indirect=True)
def test_first_save_with_previous_history_shows_all_new_awards(site, screen, db_engine):
    page, width = screen
    authenticate(page, site)
    user_id = page.request.get(site + "/api/v1/users/me").json()["id"]
    old = WorkoutCreateDTO.model_validate({"date": "2026-10-10", "exercises": [
        {"exercise_id": 10, "position": 1, "sets": [{"set_number": 1, "weight": 32, "repetitions": 4}]}]})
    with Session(db_engine) as db, db.begin():
        repo = TrainingRepository(db)
        for _ in range(9):
            repo.insert_workout(user_id, old)
    page.goto(site + "/app/workouts")
    record_workout(page, "2026-10-01", "Добавлена задним числом", [(5, 30)])
    expect(feedback(page).get_by_text("Новые достижения", exact=True)).to_be_visible()
    expect(feedback(page).get_by_role("listitem")).to_have_text(["Первая тренировка", "10 тренировок"])
    navigate(page, width, "Профиль")
    expect(award_rows(page).locator("td:first-child")).to_have_text(["Первая тренировка", "10 тренировок"])


@pytest.mark.parametrize("site", ["achievements"], indirect=True)
def test_awards_retry_preserves_profile_draft_and_other_user_sees_own_history(site, screen):
    page, _ = screen
    headers = authenticate(page, site)
    workout(page, site, headers, "2026-10-09", [(5, 32)])
    pattern = "**/api/v1/achievements"
    page.route(pattern, lambda route: route.fulfill(status=503, json={
        "error": {"code": "STORAGE_UNAVAILABLE", "message": "Достижения временно недоступны."}}))
    page.goto(site + "/app/profile")
    section = page.get_by_role("region", name="Мои достижения")
    expect(section.get_by_role("alert")).to_have_text("Достижения временно недоступны.")
    goal = page.get_by_label("Цель тренировок")
    goal.fill("Выносливость")
    page.unroute(pattern)
    section.get_by_role("button", name="Повторить").click()
    expect(award_rows(page).locator("td:first-child")).to_have_text(["Первая тренировка"])
    expect(goal).to_have_value("Выносливость")
    with page.context.browser.new_context() as context:
        other = context.new_page()
        authenticate(other, site, "other@example.test")
        other.goto(site + "/app/profile")
        expect(other.get_by_text("Пока нет достижений.", exact=False)).to_be_visible()
        expect(award_rows(other)).to_have_count(0)


@pytest.mark.parametrize("site", ["", "records"], ids=["H", "records_only"], indirect=True)
def test_disabled_achievements_do_not_publish_the_route_or_fetch_awards(site, screen):
    page, width = screen
    authenticate(page, site)
    reads = []
    page.on("request", lambda req: reads.append(req.url) if "/api/v1/achievements" in req.url else None)
    page.goto(site + "/app/profile")
    expect(page.get_by_role("heading", name="Мой профиль")).to_be_visible()
    expect(page.get_by_role("region", name="Мои достижения")).to_have_count(0)
    navigate(page, width, "История")
    record_workout(page, "2026-10-09", "Базовая тренировка", [(5, 32)])
    expect(feedback(page).get_by_role("listitem")).to_have_count(0)
    assert reads == []
    assert page.request.get(site + "/api/v1/achievements").status == 404

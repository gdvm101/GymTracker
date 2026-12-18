import pytest
from playwright.sync_api import expect

from tests.browser.helpers import authenticate
from tests.browser.test_achievements_flow import award_rows, feedback
from tests.browser.test_charts_flow import workout
from tests.browser.test_measurements_flow import navigate
from tests.browser.test_records_flow import open_records, record_rows
from tests.browser.test_statistics_flow import counter, record_workout, sign_in


def profile_progress(page):
    return page.get_by_role("region", name="Показатели прогресса", exact=True)


@pytest.mark.parametrize("site", ["profile_progress,records,achievements"], indirect=True)
def test_at19_two_workouts_one_award_and_a_record_then_repeat(site, screen):
    page, width = screen
    authenticate(page, site)
    page.goto(site + "/app/profile")
    progress = profile_progress(page)
    expect(counter(progress)).to_have_text("0")
    expect(progress.get_by_text("Пока нет рекордов.", exact=False)).to_be_visible()
    expect(page.get_by_text("Пока нет достижений.", exact=False)).to_be_visible()

    navigate(page, width, "История")
    record_workout(page, "2026-10-09", "Первое занятие", [(10, 30), (8, 30), (6, 32)])
    expect(feedback(page).get_by_role("listitem")).to_have_text(["Первая тренировка"])
    record_workout(page, "2026-10-10", "Прибавка", [(8, 34), (6, 34)])
    expect(feedback(page).get_by_text("Новый личный рекорд", exact=True)).to_be_visible()
    expect(feedback(page).get_by_role("listitem")).to_have_text(["Жим гантелей — 34 кг"])
    navigate(page, width, "Статистика")
    expect(counter(page)).to_have_text("2")
    open_records(page)
    expect(record_rows(page).locator("td")).to_have_text(["Жим гантелей", "34"])
    navigate(page, width, "Профиль")
    expect(counter(progress)).to_have_text("2")
    expect(record_rows(progress).locator("td")).to_have_text(["Жим гантелей", "34"])
    expect(award_rows(page).locator("td:first-child")).to_have_text(["Первая тренировка"])
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    navigate(page, width, "История")
    record_workout(page, "2026-10-11", "Тот же вес", [(6, 34)])
    expect(feedback(page).get_by_role("listitem")).to_have_count(0)
    navigate(page, width, "Профиль")
    expect(counter(progress)).to_have_text("3")
    expect(record_rows(progress).locator("td")).to_have_text(["Жим гантелей", "34"])
    expect(award_rows(page).locator("td:first-child")).to_have_text(["Первая тренировка"])


@pytest.mark.parametrize("site", ["profile_progress"], indirect=True)
def test_count_alone_reads_saved_workouts_for_the_signed_in_athlete(site, screen):
    page, width = screen
    headers = authenticate(page, site)
    workout(page, site, headers, "2026-09-01", [(5, 32), (3, 30)])
    workout(page, site, headers, "2026-09-01", [(0, 0)], exercise=14)
    reads = []
    page.on("request", lambda req: reads.append(req.url) if "/api/v1/" in req.url else None)
    page.goto(site + "/app/profile")
    expect(counter(profile_progress(page))).to_have_text("2")
    expect(page.get_by_role("heading", name="Личные рекорды")).to_have_count(0)
    expect(page.get_by_role("heading", name="Мои достижения")).to_have_count(0)
    assert set(reads) == {site + "/api/v1/users/me", site + "/api/v1/stats/summary"}
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    with page.context.browser.new_context() as context:
        other = context.new_page()
        authenticate(other, site, "other@example.test")
    page.get_by_role("button", name="Выйти").click()
    expect(page).to_have_url(site + "/")
    page.goto(site + "/app/profile")
    expect(page).to_have_url(site + "/login")
    sign_in(page, "other@example.test")
    navigate(page, width, "Профиль")
    expect(counter(profile_progress(page))).to_have_text("0")


@pytest.mark.parametrize("site", ["records,achievements,profile_progress"], indirect=True)
def test_count_retry_preserves_records_awards_and_unsaved_profile_fields(site, screen):
    page, _ = screen
    headers = authenticate(page, site)
    workout(page, site, headers, "2026-10-09", [(6, 32)])
    path = "**/api/v1/stats/summary"
    page.route(path, lambda route: route.fulfill(status=503, json={"error": {
        "code": "STORAGE_UNAVAILABLE", "message": "Число тренировок временно недоступно."}}))
    page.goto(site + "/app/profile")
    card = profile_progress(page).get_by_role("region", name="Всего тренировок")
    expect(card.get_by_role("alert")).to_have_text("Число тренировок временно недоступно.")
    expect(card.locator("strong")).to_have_count(0)
    expect(record_rows(page).locator("td")).to_have_text(["Жим гантелей", "32"])
    expect(award_rows(page)).to_have_count(1)
    goal = page.get_by_label("Цель тренировок")
    goal.fill("Увеличение силы")
    reads = []
    page.on("request", lambda req: reads.append(req.url) if "/api/v1/" in req.url else None)
    page.unroute(path)
    page.route(path, lambda route: route.fulfill(status=200, json={}))
    card.get_by_role("button", name="Повторить").click()
    expect(card.get_by_role("alert")).to_have_text("Не удалось прочитать число тренировок.")
    expect(card.locator("strong")).to_have_count(0)
    page.unroute(path)
    card.get_by_role("button", name="Повторить").click()
    expect(card.locator("strong")).to_have_text("1")
    expect(goal).to_have_value("Увеличение силы")
    assert set(reads) == {site + "/api/v1/stats/summary"}
    page.get_by_role("button", name="Сохранить изменения").click()
    expect(page.get_by_text("Изменения сохранены.", exact=True)).to_be_visible()


@pytest.mark.parametrize(("site", "has_extensions"), [
    ("", False), ("charts,volume,weight_history,records,achievements", True),
], indirect=["site"], ids=["H", "M5"])
def test_profile_without_flag_does_not_request_count_but_statistics_still_works(site, screen, has_extensions):
    page, width = screen
    authenticate(page, site)
    reads = []
    page.on("request", lambda req: reads.append(req.url) if "/stats/summary" in req.url else None)
    page.goto(site + "/app/profile")
    expect(page.get_by_role("heading", name="Мой профиль")).to_be_visible()
    expect(profile_progress(page)).to_have_count(0)
    expect(counter(page)).to_have_count(0)
    if has_extensions:
        expect(page.get_by_text("Пока нет рекордов.", exact=False)).to_be_visible()
        expect(page.get_by_text("Пока нет достижений.", exact=False)).to_be_visible()
    assert reads == []
    navigate(page, width, "Статистика")
    expect(counter(page)).to_have_text("0")
    assert set(reads) == {site + "/api/v1/stats/summary"}

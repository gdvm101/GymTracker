import pytest
from playwright.sync_api import expect

from tests.browser.helpers import authenticate
from tests.browser.test_charts_flow import set_range, workout
from tests.browser.test_measurements_flow import navigate
from tests.browser.test_statistics_flow import record_workout
from tests.browser.test_volume_flow import open_volume
from tests.browser.test_workout_flow import input_set, pick_exercise


def record_rows(page):
    return page.get_by_role("table", name="Личные рекорды по упражнениям").locator("tbody tr")


def open_records(page):
    toggle = page.get_by_role("button", name="Личные рекорды", exact=True)
    toggle.focus()
    page.keyboard.press("Enter")
    expect(toggle).to_have_attribute("aria-expanded", "true")


@pytest.mark.parametrize("site", ["records"], indirect=True)
def test_at19_record_confirmation_statistics_and_profile(site, screen):
    page, width = screen
    authenticate(page, site)
    page.goto(site + "/app/workouts")
    record_workout(page, "2026-10-09", "Исходный вес", [(10, 30), (8, 30), (6, 32)])
    expect(page.get_by_text("Новый личный рекорд", exact=True)).to_have_count(0)
    record_workout(page, "2026-10-10", "Прибавка", [(8, 34), (6, 34)])
    status = page.get_by_role("status").filter(has_text="Тренировка сохранена.")
    expect(status.get_by_text("Новый личный рекорд", exact=True)).to_be_visible()
    expect(status.get_by_role("listitem")).to_have_text(["Жим гантелей — 34 кг"])
    assert "records" not in str(page.evaluate("history.state"))
    page.reload()
    expect(page.get_by_text("Тренировка сохранена.", exact=True)).to_be_visible()
    expect(page.get_by_text("Новый личный рекорд", exact=True)).to_have_count(0)
    navigate(page, width, "Статистика")
    open_records(page)
    expect(record_rows(page).locator("td")).to_have_text(["Жим гантелей", "34"])
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    navigate(page, width, "Профиль")
    expect(record_rows(page).locator("td")).to_have_text(["Жим гантелей", "34"])
    navigate(page, width, "История")
    record_workout(page, "2026-10-11", "Повторение", [(6, 34), (0, 99)])
    expect(status.get_by_role("listitem")).to_have_count(0)
    assert page.context.request.get(site + "/api/v1/stats/summary").json()["workout_count"] == 3


@pytest.mark.parametrize("site", ["charts,volume,weight_history,records"], indirect=True)
def test_all_time_records_stay_independent_of_graph_and_volume_period(site, screen):
    page, _ = screen
    headers = authenticate(page, site)
    workout(page, site, headers, "2026-10-09", [(8, 32), (0, 100)])
    workout(page, site, headers, "2026-10-10", [(6, 34.25)])
    workout(page, site, headers, "2026-10-10", [(10, 90)], exercise=14)
    reads = []
    page.on("request", lambda req: reads.append(req.url) if "/stats/records" in req.url else None)
    page.goto(site + "/app/stats")
    open_volume(page)
    set_range(page, "2026-10-11", "")
    expect(page.get_by_label("Объём за выбранный период")).to_have_text("0 кг·повт.")
    assert not reads
    open_records(page)
    expect(record_rows(page).locator("td")).to_have_text(["Жим гантелей", "34,25"])
    count = len(reads)
    page.get_by_label("Упражнение", exact=True).select_option(label="Тяга верхнего блока")
    page.get_by_role("button", name="График", exact=True).click()
    set_range(page, "2026-10-09", "2026-10-09")
    expect(page.get_by_label("Объём за выбранный период")).to_have_text("256 кг·повт.")
    expect(record_rows(page).locator("td")).to_have_text(["Жим гантелей", "34,25"])
    assert len(reads) == count and all(url == site + "/api/v1/stats/records" for url in reads)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("site", ["records"], indirect=True)
def test_retry_keeps_profile_draft_and_blocks_foreign_records(site, screen):
    page, _ = screen
    headers = authenticate(page, site)
    workout(page, site, headers, "2026-10-09", [(5, 40.5)])
    pattern = "**/api/v1/stats/records"
    page.route(pattern, lambda route: route.fulfill(status=503, json={
        "error": {"code": "STORAGE_UNAVAILABLE", "message": "Рекорды временно недоступны."}}))
    page.goto(site + "/app/profile")
    expect(page.get_by_role("alert")).to_have_text("Рекорды временно недоступны.")
    goal = page.get_by_label("Цель тренировок")
    goal.fill("Сила")
    page.unroute(pattern)
    page.get_by_role("button", name="Повторить", exact=True).click()
    expect(record_rows(page).locator("td")).to_have_text(["Жим гантелей", "40,5"])
    expect(goal).to_have_value("Сила")
    page.get_by_role("button", name="Сохранить изменения").click()
    expect(page.get_by_text("Изменения сохранены.")).to_be_visible()
    with page.context.browser.new_context() as context:
        other = context.new_page()
        authenticate(other, site, "second@example.test")
        other.goto(site + "/app/profile")
        expect(other.get_by_text("Пока нет рекордов.", exact=False)).to_be_visible()
        expect(record_rows(other)).to_have_count(0)


@pytest.mark.parametrize("site", ["records"], indirect=True)
def test_one_confirmation_lists_all_improved_exercises(site, screen):
    page, _ = screen
    headers = authenticate(page, site)
    workout(page, site, headers, "2026-10-09", [(4, 20)])
    workout(page, site, headers, "2026-10-09", [(4, 40)], exercise=11)
    page.goto(site + "/app/workouts/new")
    for name, weight in [("Жим гантелей", "20,25"), ("Тяга верхнего блока", "42,5")]:
        pick_exercise(page, name)
        input_set(page.get_by_role("region", name=name, exact=True), 1, "4", weight)
    page.get_by_role("button", name="Сохранить тренировку").click()
    status = page.get_by_role("status").filter(has_text="Новые личные рекорды")
    expect(status.get_by_role("listitem")).to_have_text(["Жим гантелей — 20,25 кг", "Тяга верхнего блока — 42,5 кг"])


def test_h_has_no_records_controls_and_r26_is_unregistered(site, screen):
    page, _ = screen
    authenticate(page, site)
    page.goto(site + "/app/stats")
    expect(page.get_by_role("heading", name="Статистика прогресса")).to_be_visible()
    expect(page.get_by_role("button", name="Личные рекорды", exact=True)).to_have_count(0)
    page.goto(site + "/app/profile")
    expect(page.get_by_role("heading", name="Мой профиль")).to_be_visible()
    expect(page.get_by_role("heading", name="Личные рекорды", exact=True)).to_have_count(0)
    assert page.context.request.get(site + "/api/v1/stats/records").status == 404

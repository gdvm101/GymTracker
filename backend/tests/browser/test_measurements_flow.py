import pytest
from playwright.sync_api import expect

from tests.browser.helpers import authenticate


def navigate(page, width, label):
    if width < 768:
        page.get_by_role("button", name="Меню").click()
    page.get_by_role("navigation", name="Личный кабинет").get_by_role("link", name=label, exact=True).click()


def fill_measurement(page, day, kg):
    page.get_by_label("Дата", exact=True).fill(day)
    page.get_by_label("Вес, кг").fill(kg)
    page.get_by_role("button", name="Сохранить измерение").click()


def rows(page):
    return page.get_by_role("table", name="Измерения").locator("tbody tr")


@pytest.mark.parametrize("site", ["weight_history"], indirect=True)
def test_at18_latest_date_and_duplicate_keeps_draft(site, screen):
    page, width = screen
    authenticate(page, site)
    page.goto(site + "/app")
    navigate(page, width, "Измерения")
    expect(page.get_by_text("Добавьте первое измерение, чтобы начать историю.")).to_be_visible()
    fill_measurement(page, "2026-10-09", "70,0")
    expect(rows(page)).to_have_count(1)
    fill_measurement(page, "2026-10-10", "70,5")
    expect(rows(page)).to_have_count(2)
    rows(page).first.get_by_role("button", name="Изменить").click()
    expect(page.get_by_label("Дата", exact=True)).to_have_value("2026-10-09")
    page.get_by_label("Вес, кг").fill("69,8")
    page.get_by_role("button", name="Сохранить исправление").click()
    expect(rows(page).locator("td:nth-child(2)")).to_have_text(["69,8", "70,5"])
    expect(rows(page).locator("time")).to_have_text(["09.10.2026", "10.10.2026"])
    card = page.get_by_role("region", name="Текущая масса")
    expect(card.locator("strong")).to_have_text("70,5 кг")
    expect(card.locator("time")).to_have_text("10.10.2026")
    navigate(page, width, "Профиль")
    expect(page.get_by_label("Масса тела, кг")).to_have_value("70,5")
    navigate(page, width, "Статистика")
    page.get_by_role("link", name="Масса тела").click()
    fill_measurement(page, "2026-10-10", "71.25")
    expect(page.get_by_role("alert")).to_contain_text("На эту дату уже есть измерение")
    expect(page.get_by_label("Вес, кг")).to_have_value("71.25")
    expect(page.get_by_label("Дата", exact=True)).to_have_value("2026-10-10")
    expect(rows(page).locator("td:nth-child(2)")).to_have_text(["69,8", "70,5"])
    page.get_by_role("link", name="К статистике").click()
    expect(page.get_by_role("dialog")).to_be_visible()
    page.get_by_role("button", name="Остаться").click()
    expect(page.get_by_label("Вес, кг")).to_have_value("71.25")
    page.get_by_role("button", name="Отменить").click()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.get_by_role("link", name="К статистике").click()
    expect(page).to_have_url(site + "/app/stats")


@pytest.mark.parametrize("site", ["charts,volume,weight_history"], indirect=True)
def test_profile_and_measurement_form_share_one_daily_weight(site, screen):
    page, width = screen
    authenticate(page, site)
    page.goto(site + "/app/body-weight")
    day = page.get_by_label("Дата", exact=True)
    expect(day).to_be_visible()
    today = day.input_value()
    fill_measurement(page, "2099-01-01", "0")
    expect(day).to_have_attribute("aria-invalid", "true")
    expect(page.get_by_label("Вес, кг")).to_have_attribute("aria-invalid", "true")
    fill_measurement(page, today, "70,25")
    expect(rows(page)).to_have_count(1)
    navigate(page, width, "Профиль")
    weight = page.get_by_label("Масса тела, кг")
    expect(weight).to_have_value("70,25")
    weight.fill("")
    save = page.get_by_role("button", name="Сохранить изменения")
    save.click()
    expect(page.get_by_role("alert")).to_contain_text("В журнале есть измерения")
    weight.fill("70,75")
    save.click()
    expect(page.get_by_text("Изменения сохранены.")).to_be_visible()
    navigate(page, width, "Измерения")
    expect(rows(page).locator("td:nth-child(2)")).to_have_text(["70,75"])
    rows(page).get_by_role("button", name="Изменить").click()
    day.fill("2020-01-02")
    page.get_by_role("button", name="Сохранить исправление").click()
    expect(rows(page).locator("time")).to_have_text(["02.01.2020"])
    expect(page.get_by_role("region", name="Текущая масса").locator("time")).to_have_text("02.01.2020")
    page.reload()
    expect(rows(page).locator("td:nth-child(2)")).to_have_text(["70,75"])


@pytest.mark.parametrize("site", ["weight_history"], indirect=True)
def test_read_retry_and_lost_write_reply(site, screen):
    page, _ = screen
    authenticate(page, site)
    pattern = "**/api/v1/stats/body-weight"
    page.route(pattern, lambda route: route.fulfill(status=503, json={
        "error": {"code": "STORAGE_UNAVAILABLE", "message": "Журнал временно недоступен."}
    }))
    page.goto(site + "/app/body-weight")
    expect(page.get_by_text("Журнал временно недоступен.")).to_be_visible()
    expect(page.get_by_text("Добавьте первое измерение, чтобы начать историю.")).to_have_count(0)
    page.unroute(pattern)
    page.get_by_role("button", name="Повторить").click()
    expect(page.get_by_text("Добавьте первое измерение, чтобы начать историю.")).to_be_visible()
    writes = []

    def lose_reply(route):
        writes.append(route.request.method)
        assert route.fetch().status == 201
        route.fulfill(status=200, json={})

    page.route("**/api/v1/body-weight", lose_reply)
    fill_measurement(page, "2026-10-09", "72,55")
    expect(page.get_by_role("alert")).to_contain_text("Подтверждение не пришло")
    expect(page.get_by_role("button", name="Сохранить измерение")).to_be_disabled()
    expect(page.get_by_label("Вес, кг")).to_have_value("72,55")
    page.get_by_role("button", name="Проверить сохранение").click()
    expect(page.get_by_text("В журнале есть запись с указанными значениями.")).to_be_visible()
    expect(rows(page).locator("td:nth-child(2)")).to_have_text(["72,55"])
    assert writes == ["POST"]


def test_h_has_no_measurement_screen_or_api(site, screen):
    page, _ = screen
    authenticate(page, site)
    page.goto(site + "/app/body-weight")
    expect(page.get_by_role("heading", name="Страница не найдена")).to_be_visible()
    assert page.locator('nav a[href="/app/body-weight"]').count() == 0
    page.goto(site + "/app/stats")
    expect(page.get_by_role("heading", name="Статистика прогресса")).to_be_visible()
    expect(page.get_by_role("link", name="Масса тела")).to_have_count(0)
    assert page.context.request.get(site + "/api/v1/stats/body-weight").status == 404

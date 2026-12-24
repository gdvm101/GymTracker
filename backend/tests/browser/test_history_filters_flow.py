from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect

from tests.browser.helpers import authenticate
from tests.browser.test_charts_flow import workout
from tests.browser.test_friends_flow import click
from tests.browser.test_workout_flow import history_rows


def seed(page, site):
    headers = authenticate(page, site)
    workout(page, site, headers, "2026-10-09", [(10, 30), (8, 30), (6, 32)])
    middle = workout(page, site, headers, "2026-10-10", [(8, 34), (6, 34)])
    workout(page, site, headers, "2026-10-11", [(8, 15)], exercise=11)
    return middle


def dates(page, *days):
    expect(history_rows(page).locator("time")).to_have_text([day + ".10.2026" for day in days])


def period(page):
    return page.get_by_role("combobox", name="Период", exact=True)


def exercise(page):
    return page.get_by_role("combobox", name="Упражнение", exact=True)


def set_dates(page, first, last):
    period(page).select_option(label="Свой период")
    page.get_by_label("Дата начала").fill(first)
    page.get_by_label("Дата окончания").fill(last)
    click(page, "Применить")


@pytest.mark.parametrize("site", ["history_filters"], indirect=True)
def test_at16_both_filters_reload_details_and_independent_reset(site, screen):
    page, _ = screen
    middle = seed(page, site)
    url = site + "/app/workouts"
    page.goto(url)
    dates(page, "11", "10", "09")
    history_rows(page).first.get_by_role("radio").check()
    set_dates(page, "2026-10-10", "2026-10-11")
    dates(page, "11", "10")
    expect(page.get_by_role("button", name="Открыть тренировку")).to_be_disabled()
    exercise(page).select_option(label="Жим гантелей")
    dates(page, "10")
    filtered = url + "?date_from=2026-10-10&date_to=2026-10-11&exercise_id=10"
    expect(page).to_have_url(filtered)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.reload()
    dates(page, "10")
    expect(exercise(page)).to_have_value("10")
    expect(page.get_by_label("Дата начала")).to_have_value("2026-10-10")
    expect(page.get_by_label("Дата окончания")).to_have_value("2026-10-11")
    history_rows(page).get_by_role("radio").check()
    # The return link is already available while the selected workout is loading.
    detail = site + "/api/v1/workouts/" + str(middle)
    deferred = []
    page.route(detail, lambda route: deferred.append(route))
    with page.expect_request(detail):
        click(page, "Открыть тренировку")
    expect(page).to_have_url(url + "/" + str(middle))
    expect(page.get_by_text("Загружаем…")).to_be_visible()
    page.get_by_role("link", name="Вернуться к истории").click()
    assert deferred
    page.unroute(detail)
    expect(page).to_have_url(filtered)
    dates(page, "10")
    expect(history_rows(page).get_by_role("radio")).to_be_checked()
    exercise(page).select_option(label="Все упражнения")
    dates(page, "11", "10")
    period(page).select_option(label="За всё время")
    dates(page, "11", "10", "09")
    expect(page).to_have_url(url)
    page.go_back()
    dates(page, "11", "10")
    page.go_forward()
    dates(page, "11", "10", "09")


@pytest.mark.parametrize("site", ["history_filters"], indirect=True)
def test_open_dates_invalid_ranges_empty_result_and_stale_links(site, screen):
    page, _ = screen
    seed(page, site)
    requests = []
    page.on("request", lambda r: requests.append(r.url) if urlsplit(r.url).path == "/api/v1/workouts" else None)
    url = site + "/app/workouts"
    page.goto(url + "?date_to=2026-10-10")
    dates(page, "10", "09")
    expect(page.get_by_label("Дата начала")).to_have_value("")
    sent = requests.copy()
    set_dates(page, "2026-10-11", "2026-10-10")
    expect(page.get_by_role("alert")).to_contain_text("Дата окончания")
    dates(page, "10", "09")
    assert requests == sent
    set_dates(page, "2026-10-11", "")
    dates(page, "11")
    exercise(page).select_option(label="Жим гантелей")
    expect(page.get_by_text("По этим фильтрам тренировок нет.", exact=False)).to_be_visible()
    expect(page.get_by_text("Тренировок пока нет.", exact=False)).to_have_count(0)
    period(page).select_option(label="За всё время")
    dates(page, "10", "09")
    expect(page).to_have_url(url + "?exercise_id=10")
    for query, message in [("exercise_id=999999", "Упражнение не найдено"),
                           ("date_from=2026-10-11&date_to=2026-10-10", "Проверьте период")]:
        page.goto(url + "?" + query)
        expect(page.get_by_role("alert")).to_contain_text(message)
        expect(history_rows(page)).to_have_count(0)
        click(page, "Сбросить фильтры")
        dates(page, "11", "10", "09")
        expect(page).to_have_url(url)


@pytest.mark.parametrize("site", ["history_filters"], indirect=True)
def test_history_and_catalogue_retry_separately_and_ignore_old_response(site, screen):
    page, _ = screen
    seed(page, site)
    url = site + "/api/v1/workouts"
    page.route(site + "/api/v1/exercises", lambda route: route.abort())
    page.add_init_script("""
      const network = window.fetch.bind(window);
      window.fetch = async (input, options) => {
        const url = new URL(input, location.origin);
        if (url.pathname !== "/api/v1/workouts" || url.searchParams.get("exercise_id") !== "10")
          return network(input, options);
        const response = await network(input, { ...options, signal: null });
        await new Promise(resolve => { window.releaseHistory = resolve; });
        window.historyDelivered = true;
        return response;
      };
    """)
    page.goto(site + "/app/workouts")
    dates(page, "11", "10", "09")
    filters = page.get_by_role("region", name="Фильтры истории")
    expect(filters.get_by_role("alert")).to_be_visible()
    set_dates(page, "2026-10-10", "2026-10-11")
    dates(page, "11", "10")
    page.unroute(site + "/api/v1/exercises")
    click(filters, "Повторить")
    exercise(page).select_option(label="Жим гантелей")
    page.wait_for_function("typeof window.releaseHistory === 'function'")
    current = url + "?date_from=2026-10-10&date_to=2026-10-11&exercise_id=11"
    page.route(current, lambda route: route.abort())
    exercise(page).select_option(label="Тяга верхнего блока")
    expect(page.get_by_role("alert")).to_be_visible()
    expect(history_rows(page)).to_have_count(0)
    page.unroute(current)
    click(page, "Повторить")
    dates(page, "11")
    page.evaluate("window.releaseHistory()")
    page.wait_for_function("window.historyDelivered === true")
    page.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")
    dates(page, "11")
    expect(exercise(page)).to_have_value("11")


@pytest.mark.parametrize("site", ["history_filters,workout_edit,workout_delete"], indirect=True)
def test_edit_and_delete_return_to_current_filters(site, screen):
    page, _ = screen
    middle = seed(page, site)
    filtered = site + "/app/workouts?exercise_id=10"
    page.goto(filtered)
    dates(page, "10", "09")
    history_rows(page).first.get_by_role("radio").check()
    click(page, "Открыть тренировку")
    page.get_by_role("link", name="Редактировать").click()
    page.get_by_label("Дата тренировки").fill("2026-10-08")
    # Return before the details GET completes, while the saved workout is still loading.
    url = site + "/api/v1/workouts/" + str(middle)
    deferred = []

    def slow_get(route):
        if route.request.method == "GET":
            deferred.append(route)
        else:
            route.continue_()

    page.route(url, slow_get)
    with page.expect_request(lambda r: r.url == url and r.method == "GET"):
        click(page, "Сохранить тренировку")
    expect(page.get_by_text("Загружаем…")).to_be_visible()
    page.get_by_role("link", name="Вернуться к истории").click()
    expect(page).to_have_url(filtered)
    assert deferred
    page.unroute(url)
    dates(page, "09", "08")
    expect(history_rows(page).last.get_by_role("radio")).to_be_checked()
    click(page, "Открыть тренировку")
    click(page, "Удалить")
    click(page.get_by_role("dialog"), "Удалить")
    expect(page).to_have_url(filtered)
    dates(page, "09")
    expect(page.get_by_text("Тренировка удалена.", exact=True)).to_be_visible()
    click(page, "Сбросить фильтры")
    dates(page, "11", "09")


@pytest.mark.parametrize("site", ["", "exercise_search,charts,workout_edit,workout_delete"], indirect=True)
def test_disabled_filters_skip_catalogue_and_keep_base_request(site, screen):
    page, _ = screen
    seed(page, site)
    requests = []
    page.on("request", lambda r: requests.append(r.url) if urlsplit(r.url).path in
            ("/api/v1/exercises", "/api/v1/workouts") else None)
    page.goto(site + "/app/workouts?date_from=2026-10-11&exercise_id=10")
    dates(page, "11", "10", "09")
    expect(period(page)).to_have_count(0)
    expect(exercise(page)).to_have_count(0)
    assert set(requests) == {site + "/api/v1/workouts"}

from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import expect

from tests.browser.helpers import authenticate
from tests.browser.test_statistics_flow import counter, stats_rows


pytestmark = pytest.mark.parametrize("site", ["charts"], indirect=True)


def workout(page, site, headers, day, sets, exercise=10):
    response = page.context.request.post(site + "/api/v1/workouts", headers=headers, data={
        "date": day, "exercises": [{"exercise_id": exercise, "position": 1, "sets": [
            {"set_number": i, "repetitions": reps, "weight": weight} for i, (reps, weight) in enumerate(sets, 1)
        ]}],
    })
    assert response.status == 201, response.text()
    return response.json()["id"]


def open_chart(page, site):
    page.goto(site + "/app/stats")
    toggle = page.get_by_role("button", name="График", exact=True)
    expect(toggle).to_be_disabled()
    page.get_by_label("Упражнение", exact=True).select_option(label="Жим гантелей")
    toggle.focus()
    page.keyboard.press("Enter")
    chart = page.get_by_role("region", name="График рабочего веса")
    expect(chart).to_be_visible()
    return chart


def set_range(page, first, last):
    form = page.get_by_role("form", name="Выбор периода")
    form.get_by_role("combobox").select_option(label="Свой период")
    form.get_by_label("Дата начала").fill(first)
    form.get_by_label("Дата окончания").fill(last)
    form.get_by_role("button", name="Применить").click()


def chart_rows(chart):
    details = chart.locator("details")
    if details.get_attribute("open") is None:
        details.locator("summary").press("Enter")
    return details.get_by_role("table", name="Значения графика по тренировкам").locator("tbody tr")


def test_at17_chart_select_period_without_changing_summary_or_history(site, screen):
    page, _ = screen
    headers = authenticate(page, site)
    workout(page, site, headers, "2026-10-09", [(10, 30), (8, 30), (6, 32)])
    workout(page, site, headers, "2026-10-10", [(8, 34), (6, 34)])
    requests = []
    page.on("request", lambda request: requests.append(urlsplit(request.url)))
    chart = open_chart(page, site)
    canvas = chart.get_by_role("img", name="График рабочего веса, Жим гантелей")
    expect(page.get_by_role("button", name="Тренировочный объём")).to_have_count(0)
    expect(canvas).to_be_visible()
    set_range(page, "2026-10-09", "2026-10-10")
    rows = chart_rows(chart)
    expect(rows.locator("td:last-child")).to_have_text(["32", "34"])
    expect(rows.locator("time")).to_have_text(["09.10.2026", "10.10.2026"])
    single = {"date_from": ["2026-10-10"], "date_to": ["2026-10-10"]}
    set_range(page, "2026-10-10", "2026-10-10")
    expect(chart_rows(chart).locator("td:last-child")).to_have_text(["34"])
    assert any(parse_qs(url.query) == single for url in requests if url.path.endswith("/10/progress"))
    set_range(page, "2026-10-11", "")
    expect(chart.get_by_text("Пока нет результатов по упражнению за этот период.")).to_be_visible()
    expect(canvas).to_have_count(0)
    expect(stats_rows(page).get_by_role("cell")).to_have_text(["09.10.2026", "32", "10.10.2026", "34"])
    expect(counter(page)).to_have_text("2")
    assert all(not url.query for url in requests if url.path.endswith("/stats/summary"))
    page.get_by_label("Период графика").select_option(label="За всё время")
    expect(chart_rows(chart).locator("td:last-child")).to_have_text(["32", "34"])
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.get_by_role("button", name="График", exact=True).click()
    expect(chart).to_have_count(0)
    expect(stats_rows(page)).to_have_count(2)


def test_same_date_equal_weights_zero_and_invalid_range(site, screen):
    page, _ = screen
    headers = authenticate(page, site)
    day = "2026-10-10"
    first = workout(page, site, headers, day, [(1, 12.55)])
    second = workout(page, site, headers, day, [(0, 80), (2, 12.55)])
    third = workout(page, site, headers, day, [(3, 0)])
    workout(page, site, headers, day, [(0, 90)])
    chart = open_chart(page, site)
    set_range(page, "", day)
    rows = chart_rows(chart)
    expect(rows.locator("td:nth-child(2)")).to_have_text([f"№ {i}" for i in (first, second, third)])
    expect(rows.locator("td:last-child")).to_have_text(["12,55", "12,55", "0"])
    expect(counter(page)).to_have_text("4")
    requests = []
    page.on("request", lambda req: requests.append(req.url) if "/progress" in req.url else None)
    set_range(page, "2026-10-11", day)
    expect(page.get_by_label("Дата окончания")).to_have_attribute("aria-invalid", "true")
    expect(page.get_by_role("form", name="Выбор периода").get_by_role("alert")).to_be_visible()
    expect(page.get_by_text("По 10.10.2026", exact=True)).to_be_visible()
    expect(rows).to_have_count(3)
    assert not requests


def test_calendar_presets_include_first_and_last_day(site, screen):
    page, _ = screen
    headers = authenticate(page, site)
    for day, weight in [("2026-09-10", 10), ("2026-09-11", 11), ("2026-10-03", 13),
                        ("2026-10-04", 14), ("2026-10-10", 20)]:
        workout(page, site, headers, day, [(2, weight)])
    page.clock.set_fixed_time("2026-10-10T12:00:00Z")
    chart = open_chart(page, site)
    select = page.get_by_label("Период графика")
    select.select_option(label="Последние 7 дней")
    expect(chart_rows(chart).locator("td:last-child")).to_have_text(["14", "20"])
    select.select_option(label="Последние 30 дней")
    expect(chart_rows(chart).locator("td:last-child")).to_have_text(["11", "13", "14", "20"])
    select.select_option(label="За всё время")
    expect(chart_rows(chart).locator("td:last-child")).to_have_text(["10", "11", "13", "14", "20"])


def test_late_chart_and_independent_retry_after_switching_exercise(site, screen):
    page, _ = screen
    headers = authenticate(page, site)
    workout(page, site, headers, "2026-10-09", [(1, 32)])
    workout(page, site, headers, "2026-10-10", [(2, 34)])
    workout(page, site, headers, "2026-10-10", [(2, 16.75)], exercise=11)
    # Hold a real period reply across another date range and another exercise, including after cancellation.
    page.add_init_script("""
      const network = window.fetch.bind(window);
      window.fetch = async (input, options) => {
        const url = new URL(input, location.origin);
        if (!url.pathname.endsWith("/10/progress") || url.searchParams.get("date_from") !== "2026-10-09")
          return network(input, options);
        const response = await network(input, { ...options, signal: null });
        await new Promise(resolve => { window.releaseChart = resolve; });
        window.oldChartDelivered = true;
        return response;
      };
    """)
    chart = open_chart(page, site)
    expect(chart.get_by_role("img")).to_be_visible()
    set_range(page, "2026-10-09", "2026-10-09")
    page.wait_for_function("typeof window.releaseChart === 'function'")
    set_range(page, "2026-10-10", "2026-10-10")
    expect(chart_rows(chart).locator("td:last-child")).to_have_text(["34"])
    pattern = "**/stats/exercises/11/progress?*"
    page.route(pattern, lambda route: route.fulfill(status=503, json={
        "error": {"code": "STORAGE_UNAVAILABLE", "message": "База данных временно недоступна.", "details": None}
    }))
    page.get_by_label("Упражнение", exact=True).select_option(label="Тяга верхнего блока")
    expect(chart.get_by_role("alert")).to_be_visible()
    expect(stats_rows(page).locator("td:last-child")).to_have_text(["16,75"])
    page.unroute(pattern)
    chart.get_by_role("button", name="Повторить").click()
    expect(chart_rows(chart).locator("td:last-child")).to_have_text(["16,75"])
    page.evaluate("window.releaseChart()")
    page.wait_for_function("window.oldChartDelivered === true")
    page.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")
    expect(chart_rows(chart).locator("td:last-child")).to_have_text(["16,75"])
    expect(chart.get_by_role("img", name="График рабочего веса, Тяга верхнего блока")).to_be_visible()
    expect(page.get_by_label("Дата начала")).to_have_value("2026-10-10")

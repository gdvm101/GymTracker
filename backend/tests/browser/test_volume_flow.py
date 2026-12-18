import re
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import expect

from tests.browser.helpers import authenticate
from tests.browser.test_charts_flow import chart_rows, open_chart, set_range, workout
from tests.browser.test_statistics_flow import counter, stats_rows


def open_volume(page):
    toggle = page.get_by_role("button", name="Тренировочный объём", exact=True)
    toggle.focus()
    page.keyboard.press("Enter")
    expect(toggle).to_have_attribute("aria-expanded", "true")
    return page.get_by_role("region", name="Тренировочный объём", exact=True)


def control_workouts(page, site):
    headers = authenticate(page, site)
    workout(page, site, headers, "2026-10-09", [(10, 30), (8, 30), (6, 32)])
    workout(page, site, headers, "2026-10-10", [(8, 34), (6, 34)])


@pytest.mark.parametrize("site", ["charts,volume"], indirect=True)
def test_at17_shared_period_graph_and_total(site, screen):
    page, _ = screen
    control_workouts(page, site)
    requests = []
    page.on("request", lambda r: requests.append(urlsplit(r.url)) if "/stats/volume" in r.url else None)
    chart = open_chart(page, site)
    set_range(page, "2026-10-09", "2026-10-10")
    expect(chart_rows(chart).locator("td:last-child")).to_have_text(["32", "34"])
    assert not requests
    volume = open_volume(page)
    amount = volume.get_by_label("Объём за выбранный период")
    expect(amount).to_have_text(re.compile(r"1\s?208\s*кг·повт\."))
    assert all(parse_qs(url.query) == {"date_from": ["2026-10-09"], "date_to": ["2026-10-10"]} for url in requests)
    expect(page.get_by_role("form", name="Выбор периода")).to_have_count(1)
    set_range(page, "2026-10-10", "2026-10-10")
    expect(amount).to_have_text("476 кг·повт.")
    expect(chart_rows(chart).locator("td:last-child")).to_have_text(["34"])
    before = len(requests)
    exercise = page.get_by_label("Упражнение", exact=True)
    exercise.select_option(label="Тяга верхнего блока")
    expect(chart.get_by_text("Пока нет результатов по упражнению за этот период.")).to_be_visible()
    expect(amount).to_have_text("476 кг·повт.")
    assert len(requests) == before
    exercise.select_option(label="Жим гантелей")
    set_range(page, "2026-10-11", "")
    expect(amount).to_have_text("0 кг·повт.")
    expect(chart.get_by_text("Пока нет результатов по упражнению за этот период.")).to_be_visible()
    expect(stats_rows(page).locator("td:last-child")).to_have_text(["32", "34"])
    expect(counter(page)).to_have_text("2")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("site", ["volume"], indirect=True)
def test_standalone_volume_works_without_catalogue_and_keeps_precision(site, screen):
    page, _ = screen
    headers = authenticate(page, site)
    workout(page, site, headers, "2026-10-09", [(2147483647, 99999.99)])
    workout(page, site, headers, "2026-10-10", [(3, 12.55)], exercise=11)
    page.route("**/api/v1/exercises", lambda route: route.fulfill(status=503, json={
        "error": {"code": "STORAGE_UNAVAILABLE", "message": "Справочник временно недоступен."}
    }))
    page.goto(site + "/app/stats")
    expect(page.get_by_text("Справочник временно недоступен.")).to_be_visible()
    expect(page.get_by_role("button", name="График", exact=True)).to_have_count(0)
    volume = open_volume(page)
    expect(page.get_by_label("Период объёма")).to_be_visible()
    set_range(page, "", "2026-10-09")
    amount = volume.get_by_label("Объём за выбранный период")
    expect(amount).to_have_text(re.compile(r"214\s?748\s?343\s?225\s?163,53\s*кг·повт\."))
    set_range(page, "2026-10-10", "")
    expect(amount).to_have_text("37,65 кг·повт.")
    page.get_by_role("button", name="Тренировочный объём").click()
    expect(page.get_by_role("form", name="Выбор периода")).to_have_count(0)
    open_volume(page)
    expect(amount).to_have_text("37,65 кг·повт.")
    expect(page.get_by_label("Дата начала")).to_have_value("2026-10-10")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("site", ["charts,volume"], indirect=True)
def test_volume_retry_and_late_reply_keep_current_period(site, screen):
    page, _ = screen
    control_workouts(page, site)
    page.add_init_script("""
      const network = window.fetch.bind(window);
      window.fetch = async (input, options) => {
        const url = new URL(input, location.origin);
        if (!url.pathname.endsWith("/stats/volume") || url.searchParams.get("date_from") !== "2026-10-09")
          return network(input, options);
        const response = await network(input, { ...options, signal: null });
        await new Promise(resolve => { window.releaseVolume = resolve; });
        window.oldVolumeDelivered = true;
        return response;
      };
    """)
    chart = open_chart(page, site)
    volume = open_volume(page)
    amount = volume.get_by_label("Объём за выбранный период")
    expect(amount).to_be_visible()
    set_range(page, "2026-10-09", "2026-10-09")
    page.wait_for_function("typeof window.releaseVolume === 'function'")
    expect(chart_rows(chart).locator("td:last-child")).to_have_text(["32"])
    pattern = "**/stats/volume?date_from=2026-10-10*"
    page.route(pattern, lambda route: route.fulfill(status=503, json={
        "error": {"code": "STORAGE_UNAVAILABLE", "message": "База данных временно недоступна."}
    }))
    set_range(page, "2026-10-10", "2026-10-10")
    expect(volume.get_by_role("alert")).to_be_visible()
    expect(amount).to_have_count(0)
    expect(chart_rows(chart).locator("td:last-child")).to_have_text(["34"])
    page.unroute(pattern)
    volume.get_by_role("button", name="Повторить").click()
    expect(amount).to_have_text("476 кг·повт.")
    page.evaluate("window.releaseVolume()")
    page.wait_for_function("window.oldVolumeDelivered === true")
    page.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")
    expect(amount).to_have_text("476 кг·повт.")
    page.get_by_role("button", name="График", exact=True).click()
    expect(page.get_by_label("Период объёма")).to_have_value("custom")
    expect(amount).to_have_text("476 кг·повт.")

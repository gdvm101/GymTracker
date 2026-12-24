import re

import pytest
from playwright.sync_api import expect

from tests.browser.helpers import authenticate
from tests.browser.test_charts_flow import workout
from tests.browser.test_friends_flow import click
from tests.browser.test_measurements_flow import navigate
from tests.browser.test_profile_progress_flow import profile_progress
from tests.browser.test_records_flow import open_records, record_rows
from tests.browser.test_statistics_flow import counter, stats_rows
from tests.browser.test_volume_flow import open_volume
from tests.browser.test_workout_flow import history_rows, set_rows


def confirm_delete(page):
    click(page, "Удалить")
    click(page.get_by_role("dialog", name="Удалить тренировку?"), "Удалить")


def check_results(page, width, values, volume, record):
    navigate(page, width, "Статистика")
    expect(counter(page)).to_have_text(str(len(values)))
    page.get_by_role("combobox", name="Упражнение").select_option(label="Жим гантелей")
    expect(stats_rows(page).locator("td:last-child")).to_have_text(values)
    amount = open_volume(page).get_by_label("Объём за выбранный период")
    expect(amount).to_have_text(re.compile(volume + r"\s*кг·повт\."))
    open_records(page)
    expect(record_rows(page).locator("td")).to_have_text(["Жим гантелей", record])


@pytest.mark.parametrize("site", ["workout_edit,workout_delete,charts,volume,records,profile_progress,achievements"],
                         indirect=True)
def test_at15_edit_cancel_confirm_and_recalculate(site, screen):
    page, width = screen
    headers = authenticate(page, site)
    first = workout(page, site, headers, "2026-10-09", [(10, 30), (8, 30), (6, 32)])
    second = workout(page, site, headers, "2026-10-10", [(8, 34), (6, 34)])
    details = site + "/app/workouts/" + str(second)
    url = site + "/api/v1/workouts/" + str(second)
    calls = []
    page.on("request", lambda r: calls.append(r.url) if r.method == "DELETE" else None)
    page.goto(details)
    page.get_by_role("link", name="Редактировать").click()
    expect(page.get_by_role("heading", name="Редактирование тренировки")).to_be_visible()
    expect(page.get_by_role("button", name="Удалить", exact=True)).to_have_count(0)
    for i in [1, 2]:
        page.get_by_label(f"Вес, кг, подход {i}").fill("35")
    click(page, "Сохранить тренировку")
    expect(set_rows(page).locator("td")).to_have_text(["1", "8", "35", "2", "6", "35"])
    check_results(page, width, ["32", "35"], r"1\s?222", "35")

    navigate(page, width, "История")
    rows = history_rows(page)
    rows.first.get_by_role("radio").check()
    click(page, "Открыть тренировку")
    expect(page).to_have_url(details)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    click(page, "Удалить")
    dialog = page.get_by_role("dialog", name="Удалить тренировку?")
    expect(dialog).to_contain_text("10.10.2026")
    expect(dialog).to_contain_text("все её подходы")
    expect(dialog.get_by_role("button", name="Отмена")).to_be_focused()
    click(dialog, "Отмена")
    expect(set_rows(page)).to_have_count(2)
    click(page, "Удалить")
    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)
    assert not calls and page.request.get(url).status == 200
    click(page, "Удалить")
    with page.expect_response(lambda r: r.request.method == "DELETE" and r.url == url) as response:
        dialog.get_by_role("button", name="Удалить", exact=True).evaluate("btn => { btn.click(); btn.click(); }")
    assert response.value.status == 204 and calls == [url]
    expect(page).to_have_url(site + "/app/workouts")
    expect(page.get_by_text("Тренировка удалена.", exact=True)).to_be_visible()
    expect(rows).to_have_count(1)
    expect(rows.locator("time")).to_have_text("09.10.2026")
    expect(page.get_by_role("button", name="Открыть тренировку")).to_be_disabled()
    rows.get_by_role("radio").check()
    click(page, "Открыть тренировку")
    expect(page).to_have_url(site + "/app/workouts/" + str(first))
    expect(set_rows(page)).to_have_count(3)
    check_results(page, width, ["32"], "732", "32")
    navigate(page, width, "Профиль")
    expect(counter(profile_progress(page))).to_have_text("1")
    page.goto(details)
    expect(page.get_by_text("Запись не найдена.")).to_be_visible()
    assert calls == [url]


@pytest.mark.parametrize("site", ["workout_delete"], indirect=True)
def test_stale_details_and_lost_history_read(site, screen):
    page, _ = screen
    headers = authenticate(page, site)
    wid = workout(page, site, headers, "2026-10-10", [(8, 34)])
    history = site + "/api/v1/workouts"
    resource = history + "/" + str(wid)
    page.goto(site + "/app/workouts/" + str(wid))
    expect(set_rows(page)).to_have_count(1)
    expect(page.get_by_role("link", name="Редактировать")).to_have_count(0)
    assert page.request.delete(resource, headers=headers).status == 204
    calls = []
    page.on("request", lambda r: calls.append(r.url) if r.method == "DELETE" else None)
    page.route(history, lambda route: route.abort())
    confirm_delete(page)
    expect(page).to_have_url(site + "/app/workouts")
    expect(page.get_by_role("alert")).to_be_visible()
    page.unroute(history)
    click(page, "Повторить")
    expect(page.get_by_text("Этой тренировки уже нет в истории.")).to_be_visible()
    expect(page.get_by_text("Тренировок пока нет.", exact=False)).to_be_visible()
    assert calls == [resource]


@pytest.mark.parametrize("site", ["workout_delete"], indirect=True)
@pytest.mark.parametrize("committed", [True, False], ids=["committed", "not-sent"])
def test_verify_interrupted_delete_before_another_attempt(site, screen, committed):
    page, _ = screen
    wid = workout(page, site, authenticate(page, site), "2026-10-10", [(8, 34)])
    url = site + "/api/v1/workouts/" + str(wid)
    page.goto(site + "/app/workouts/" + str(wid))
    expect(set_rows(page)).to_have_count(1)
    calls = []
    online = False

    def interrupt(route):
        calls.append(route.request.method)
        if online:
            route.continue_()
        else:
            if route.request.method == "DELETE" and committed:
                assert route.fetch().status == 204
            route.abort()

    page.route(url, interrupt)
    confirm_delete(page)
    expect(page.get_by_role("alert")).to_be_visible()
    assert calls[0] == "DELETE" and "GET" in calls
    online = True
    click(page, "Повторить")
    if committed:
        expect(page.get_by_text("Этой тренировки уже нет в истории.")).to_be_visible()
    else:
        expect(page.get_by_role("alert")).to_contain_text("Тренировка осталась в истории")
        expect(set_rows(page)).to_have_count(1)
        assert calls.count("DELETE") == 1
        confirm_delete(page)
        expect(page.get_by_text("Тренировка удалена.", exact=True)).to_be_visible()
    expect(page.get_by_text("Тренировок пока нет.", exact=False)).to_be_visible()
    assert calls.count("DELETE") == (1 if committed else 2)


@pytest.mark.parametrize("site", ["", "workout_edit,program_delete"], indirect=True)
def test_workout_delete_disabled(site, screen):
    page, _ = screen
    wid = workout(page, site, authenticate(page, site), "2026-10-10", [(8, 34)])
    page.goto(site + "/app/workouts/" + str(wid))
    expect(set_rows(page)).to_have_count(1)
    expect(page.get_by_role("button", name="Удалить", exact=True)).to_have_count(0)

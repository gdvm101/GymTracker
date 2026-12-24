import re

import pytest
from playwright.sync_api import expect

from tests.browser.helpers import authenticate
from tests.browser.test_charts_flow import workout
from tests.browser.test_friends_flow import click
from tests.browser.test_measurements_flow import navigate
from tests.browser.test_records_flow import open_records, record_rows
from tests.browser.test_statistics_flow import counter, stats_rows
from tests.browser.test_volume_flow import open_volume
from tests.browser.test_workout_flow import history_rows, input_set, pick_exercise, set_rows


@pytest.mark.parametrize("site", ["workout_edit,charts,volume,records,achievements"], indirect=True)
def test_at15_edit_from_history_and_recalculate(site, screen):
    page, width = screen
    headers = authenticate(page, site)
    workout(page, site, headers, "2026-10-09", [(10, 30), (8, 30), (6, 32)])
    wid = workout(page, site, headers, "2026-10-10", [(8, 34), (6, 34)])
    details = site + "/app/workouts/" + str(wid)
    writes = []
    page.on("request", lambda r: writes.append((r.method, r.post_data_json)) if r.method in ("PATCH", "POST") else None)
    page.goto(site + "/app/workouts")
    history_rows(page).first.get_by_role("radio").check()
    click(page, "Открыть тренировку")
    expect(page).to_have_url(details)
    page.get_by_role("link", name="Редактировать").click()
    expect(page).to_have_url(details + "/edit")
    expect(page.get_by_label("Дата тренировки")).to_have_value("2026-10-10")
    save = page.get_by_role("button", name="Сохранить тренировку")
    expect(save).to_be_disabled()
    for i, reps in [(1, "8"), (2, "6")]:
        expect(page.get_by_label(f"Повторения, подход {i}")).to_have_value(reps)
        weight = page.get_by_label(f"Вес, кг, подход {i}")
        expect(weight).to_have_value("34")
        weight.fill("35")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    save.evaluate("button => { button.click(); button.form.requestSubmit(); }")
    expect(page).to_have_url(details)
    expect(page.get_by_text("Изменения сохранены.", exact=True)).to_be_visible()
    expect(set_rows(page).locator("td")).to_have_text(["1", "8", "35", "2", "6", "35"])
    assert len(writes) == 1 and writes[0][0] == "PATCH" and set(writes[0][1]) == {"exercises"}
    page.get_by_role("link", name="Вернуться к истории").click()
    expect(history_rows(page)).to_have_count(2)
    expect(history_rows(page).first.get_by_role("radio")).to_be_checked()
    navigate(page, width, "Статистика")
    expect(counter(page)).to_have_text("2")
    page.get_by_role("combobox", name="Упражнение").select_option(label="Жим гантелей")
    expect(stats_rows(page).locator("td")).to_have_text(["09.10.2026", "32", "10.10.2026", "35"])
    volume = open_volume(page)
    expect(volume.get_by_label("Объём за выбранный период")).to_have_text(re.compile(r"1\s?222\s*кг·повт\."))
    open_records(page)
    expect(record_rows(page).locator("td")).to_have_text(["Жим гантелей", "35"])


@pytest.mark.parametrize("site", ["workout_edit"], indirect=True)
def test_edit_cancel_validation_and_replace_exercises(site, screen):
    page, _ = screen
    wid = workout(page, site, authenticate(page, site), "2026-10-10", [(8, 12.5)])
    details = site + "/app/workouts/" + str(wid)
    page.goto(details + "/edit")
    expect(page.get_by_label("Вес, кг, подход 1")).to_have_value("12,5")
    page.get_by_label("Комментарий").fill("Черновик")
    page.get_by_role("link", name="Отмена").click()
    click(page.get_by_role("dialog"), "Остаться")
    expect(page.get_by_label("Комментарий")).to_have_value("Черновик")
    page.get_by_role("link", name="Отмена").click()
    click(page.get_by_role("dialog"), "Уйти")
    expect(page).to_have_url(details)
    expect(set_rows(page).locator("td")).to_have_text(["1", "8", "12,5"])
    expect(page.get_by_text("Черновик")).to_have_count(0)
    page.get_by_role("link", name="Редактировать").click()
    page.get_by_label("Комментарий").fill("Утро")
    page.get_by_label("Дата тренировки").fill("2026-10-11")
    click(page, "Удалить упражнение")
    click(page, "Сохранить тренировку")
    expect(page.get_by_text("Добавьте хотя бы одно упражнение.")).to_be_visible()
    pick_exercise(page, "Тяга верхнего блока")
    input_set(page, 1, "8", "12,345")
    click(page, "Сохранить тренировку")
    expect(page.get_by_label("Вес, кг, подход 1")).to_be_focused()
    expect(page.get_by_label("Комментарий")).to_have_value("Утро")
    input_set(page, 1, "8", "12,25")
    click(page, "+ Подход")
    input_set(page, 2, "0", "0")
    click(page, "Сохранить тренировку")
    expect(page).to_have_url(details)
    page.reload()
    expect(page.get_by_role("heading", name="Тренировка 11.10.2026")).to_be_visible()
    expect(page.get_by_text("Утро", exact=True)).to_be_visible()
    table = page.get_by_role("table", name="Подходы — Тяга верхнего блока")
    expect(table.locator("tbody td")).to_have_text(["1", "8", "12,25", "2", "0", "0"])
    expect(set_rows(page)).to_have_count(0)


@pytest.mark.parametrize("site", ["workout_edit"], indirect=True)
@pytest.mark.parametrize("committed", [True, False], ids=["committed", "not-sent"])
def test_verify_interrupted_patch_by_id(site, screen, committed):
    page, _ = screen
    wid = workout(page, site, authenticate(page, site), "2026-10-10", [(8, 34)])
    details = site + "/app/workouts/" + str(wid)
    url = site + "/api/v1/workouts/" + str(wid)
    original = page.request.get(url).json()
    page.goto(details + "/edit")
    page.get_by_label("Комментарий").fill("После правки")
    requests = []
    online = False

    def interrupted(route):
        requests.append(route.request.method)
        if online:
            route.continue_()
        elif route.request.method == "PATCH":
            assert route.request.post_data_json == {"comment": "После правки"}
            if committed:
                assert route.fetch().status == 200
            route.abort()
        else:
            route.abort()

    page.route(url, interrupted)
    click(page, "Сохранить тренировку")
    check = page.get_by_role("region", name="Проверка изменений")
    expect(check.get_by_role("alert")).to_be_visible()
    expect(page.get_by_role("button", name="Сохранить тренировку")).to_be_disabled()
    assert requests[0] == "PATCH" and "GET" in requests
    online = True
    click(check, "Повторить")
    if committed:
        click(check, "Открыть тренировку")
    else:
        click(check, "Продолжить редактирование")
        expect(page.get_by_label("Комментарий")).to_have_value("После правки")
        assert requests.count("PATCH") == 1
        click(page, "Сохранить тренировку")
    expect(page).to_have_url(details)
    expect(page.get_by_text("После правки", exact=True)).to_be_visible()
    assert requests.count("PATCH") == (1 if committed else 2)
    assert page.request.get(url).json() == {**original, "comment": "После правки"}


def test_h_has_read_only_details_and_no_edit_page(site, screen):
    page, _ = screen
    wid = workout(page, site, authenticate(page, site), "2026-10-10", [(8, 34)])
    details = site + "/app/workouts/" + str(wid)
    page.goto(details)
    expect(set_rows(page)).to_have_count(1)
    expect(page.get_by_role("link", name="Редактировать")).to_have_count(0)
    page.goto(details + "/edit")
    expect(page.get_by_role("heading", name="Страница не найдена")).to_be_visible()

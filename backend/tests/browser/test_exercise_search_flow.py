from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import expect

from tests.browser.helpers import authenticate
from tests.browser.test_admin_flow import M8, sign_in_admin
from tests.browser.test_catalogue_flow import ADMIN_EXERCISES, EXERCISES
from tests.browser.test_friends_flow import click
from tests.browser.test_measurements_flow import navigate
from tests.browser.test_workout_flow import input_set


FEATURES = "exercise_search,exercise_details"
PRESS = "Жим гантелей"


def searchbox(page):
    return page.get_by_role("searchbox", name="Поиск по названию")


@pytest.mark.parametrize("site", [FEATURES], indirect=True)
def test_at07_search_select_read_clear(site, screen):
    page, width = screen
    authenticate(page, site)
    page.goto(site + "/app")
    navigate(page, width, "Упражнения")
    rows = page.get_by_role("radio")
    more = page.get_by_role("button", name="Подробнее")
    expect(rows).to_have_count(6)
    expect(more).to_be_disabled()
    field = searchbox(page)
    with page.expect_response(site + EXERCISES + "?*") as response:
        field.fill("жИм")
    assert parse_qs(urlsplit(response.value.url).query) == {"search": ["жИм"]}
    expect(rows).to_have_count(2)
    expect(page.get_by_role("radio", name="Отжимания от пола")).to_be_visible()
    selected = page.get_by_role("radio", name=PRESS)
    selected.check()
    with page.expect_response(site + EXERCISES + "/10") as card:
        more.click()
    dialog = page.get_by_role("dialog", name=PRESS)
    expect(dialog).to_contain_text(card.value.json()["description"])
    expect(dialog).to_contain_text("Внешний вес")
    click(dialog, "Закрыть")
    expect(more).to_be_focused()
    expect(selected).to_be_checked()
    expect(field).to_have_value("жИм")
    field.fill("несуществующее000")
    expect(page.get_by_text("Упражнения не найдены.")).to_be_visible()
    expect(more).to_be_disabled()
    expect(rows).to_have_count(0)
    with page.expect_response(site + EXERCISES):
        click(page, "Очистить поиск")
    expect(field).to_be_focused()
    expect(rows).to_have_count(6)
    expect(selected).not_to_be_checked()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("site", [M8 + ",admin," + FEATURES], indirect=True)
def test_picker_preserves_both_drafts_and_returns_selected_id(site, screen):
    page, _ = screen
    authenticate(page, site)
    page.goto(site + "/app/programs/new")
    name = page.get_by_label("Название программы")
    name.fill("Спина")
    click(page, "+ Добавить упражнение")
    picker = page.get_by_role("dialog", name="Выберите упражнение")
    searchbox(picker).fill("верхнего")
    chosen = picker.get_by_role("radio", name="Тяга верхнего блока")
    chosen.check()
    click(picker, "Подробнее")
    card = page.get_by_role("dialog", name="Тяга верхнего блока")
    expect(card).to_contain_text("Внешний вес")
    page.keyboard.press("Escape")
    expect(card).to_have_count(0)
    expect(chosen).to_be_checked()
    expect(searchbox(picker)).to_have_value("верхнего")
    click(picker, "Выбрать")
    expect(name).to_have_value("Спина")
    expect(page.locator(".plan-row")).to_have_count(1)
    with page.expect_response(lambda r: r.url.endswith("/api/v1/programs") and r.request.method == "POST") as plan:
        click(page, "Сохранить")
    assert [entry["exercise_id"] for entry in plan.value.json()["exercises"]] == [11]

    page.goto(site + "/app/workouts/new")
    page.get_by_label("Дата тренировки").fill("2026-10-10")
    page.get_by_label("Комментарий").fill("Утренняя")
    click(page, "+ Упражнение")
    searchbox(picker).fill("отжи")
    picker.get_by_role("radio", name="Отжимания от пола").check()
    click(picker, "Подробнее")
    card = page.get_by_role("dialog", name="Отжимания от пола")
    expect(card).to_contain_text("Собственный вес")
    click(card, "Закрыть")
    click(picker, "Выбрать")
    input_set(page, 1, "10", "0")
    click(page, "+ Упражнение")
    searchbox(picker).fill("гантел")
    picker.get_by_role("radio", name=PRESS).check()
    searchbox(picker).fill("верхнего")
    expect(picker.get_by_role("button", name="Выбрать")).to_be_disabled()
    click(picker, "Отмена")
    click(page, "+ Упражнение")
    searchbox(picker).fill("жим")
    page.keyboard.press("Escape")
    expect(picker).to_have_count(0)
    expect(page.get_by_label("Комментарий")).to_have_value("Утренняя")
    expect(page.get_by_label("Повторения, подход 1")).to_have_value("10")
    with page.expect_response(lambda r: r.url.endswith("/api/v1/workouts") and r.request.method == "POST") as saved:
        click(page, "Сохранить тренировку")
    assert saved.value.status == 201
    assert [entry["exercise_id"] for entry in saved.value.request.post_data_json["exercises"]] == [15]


@pytest.mark.parametrize("site", [FEATURES], indirect=True)
def test_search_retry_and_card_error_keep_current_query(site, screen):
    page, _ = screen
    authenticate(page, site)
    page.goto(site + "/app/exercises")
    field = searchbox(page)
    expect(page.get_by_role("radio")).to_have_count(6)
    page.route(site + EXERCISES + "?*", lambda route: route.abort(), times=1)
    field.fill("гантел")
    expect(page.get_by_role("alert")).to_be_visible()
    click(page, "Повторить")
    selected = page.get_by_role("radio", name=PRESS)
    selected.check()
    path = site + EXERCISES + "/10"
    page.route(path, lambda route: route.abort())
    click(page, "Подробнее")
    dialog = page.get_by_role("dialog")
    expect(dialog.get_by_role("alert")).to_be_visible()
    page.unroute(path)
    click(dialog, "Повторить")
    expect(dialog.get_by_role("heading")).to_have_text(PRESS)
    click(dialog, "Закрыть")
    page.route(path, lambda route: route.fulfill(status=404, json={"error": {"code": "NOT_FOUND"}}))
    click(page, "Подробнее")
    expect(dialog.get_by_role("alert")).to_have_text("Упражнение не найдено.")
    click(dialog, "Закрыть")
    expect(field).to_have_value("гантел")
    expect(selected).to_be_checked()
    expect(page.get_by_role("radio")).to_have_count(1)


@pytest.mark.parametrize("site", [FEATURES + ",admin"], indirect=True)
def test_card_reads_current_data_after_admin_edit(site, screen, db_engine):
    page, _ = screen
    authenticate(page, site)
    page.goto(site + "/app/exercises")
    searchbox(page).fill("гантел")
    page.get_by_role("radio", name=PRESS).check()
    with page.context.browser.new_context() as other:
        admin = other.new_page()
        sign_in_admin(admin, site, db_engine)
        csrf = admin.request.get(site + "/api/v1/users/me").headers["x-csrf-token"]
        response = admin.request.patch(site + ADMIN_EXERCISES + "/10", headers={"Origin": site, "X-CSRF-Token": csrf},
                                       data={"name": "Жим лёжа", "description": None})
        assert response.status == 200
    click(page, "Подробнее")
    card = page.get_by_role("dialog", name="Жим лёжа")
    expect(card).to_contain_text("Описание пока не добавлено.")
    click(card, "Закрыть")
    expect(page.get_by_text("Упражнения не найдены.")).to_be_visible()
    click(page, "Очистить поиск")
    expect(page.get_by_role("radio", name="Жим лёжа")).to_be_visible()


@pytest.mark.parametrize("site,search,details", [
    ("", False, False), ("exercise_search", True, False), ("exercise_details", False, True),
], indirect=["site"])
def test_catalogue_feature_visibility(site, search, details, screen):
    page, _ = screen
    authenticate(page, site)
    page.goto(site + "/app/exercises")
    expect(page.get_by_role("radio")).to_have_count(6)
    expect(searchbox(page)).to_have_count(int(search))
    expect(page.get_by_role("button", name="Подробнее")).to_have_count(int(details))
    if search:
        searchbox(page).fill("отжи")
        expect(page.get_by_role("radio")).to_have_count(1)
    if details:
        page.get_by_role("radio", name=PRESS).check()
        click(page, "Подробнее")
        expect(page.get_by_role("dialog", name=PRESS)).to_be_visible()

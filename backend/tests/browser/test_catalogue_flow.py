import pytest
from playwright.sync_api import expect

from tests.browser.helpers import authenticate
from tests.browser.test_admin_flow import M8, sign_in_admin
from tests.browser.test_friends_flow import click, region
from tests.browser.test_measurements_flow import navigate


EXERCISES = "/api/v1/exercises"
ADMIN_EXERCISES = "/api/v1/admin/exercises"
CALF_RAISE = "Подъём на носки"


def catalogue(page):
    return region(page, "Справочник упражнений")


def rows(page):
    return page.get_by_role("table", name="Справочник упражнений").locator("tbody tr")


@pytest.mark.parametrize("site", ["admin"], indirect=True)
def test_at23_admin_adds_and_edits_one_entry_visible_to_athlete(site, screen, db_engine):
    page, width = screen
    sign_in_admin(page, site, db_engine)
    with page.context.browser.new_context(viewport={"width": width, "height": 844}) as other:
        athlete = other.new_page()
        authenticate(athlete, site)
        athlete.goto(site + "/app")
        page.goto(site + "/app/admin")
        click(catalogue(page), "+ Добавить упражнение")
        dialog = page.get_by_role("dialog")
        dialog.get_by_label("Название").fill("  " + CALF_RAISE + "  ")
        expect(dialog.get_by_label("Тип нагрузки")).to_have_value("external")
        with page.expect_response(site + ADMIN_EXERCISES) as create:
            click(dialog, "Сохранить")
        assert create.value.status == 201
        exercise = create.value.json()
        assert exercise["name"] == CALF_RAISE and exercise["description"] is None
        expect(catalogue(page)).to_contain_text("Упражнение «Подъём на носки» добавлено.")
        click(rows(page).filter(has_text=CALF_RAISE), "Изменить")
        expect(dialog.get_by_role("button", name="Сохранить")).to_be_disabled()
        description = "Поднимитесь на носки и плавно опустите пятки."
        dialog.get_by_label("Описание").fill(description)
        with page.expect_response(site + ADMIN_EXERCISES + "/" + str(exercise["id"])) as edit:
            click(dialog, "Сохранить")
        assert edit.value.request.method == "PATCH"
        assert edit.value.request.post_data_json == {"description": description}
        assert edit.value.json() == {**exercise, "description": description}
        expect(rows(page).filter(has_text=CALF_RAISE)).to_contain_text(description)
        with athlete.expect_response(site + EXERCISES) as read:
            navigate(athlete, width, "Упражнения")
        entries = [item for item in read.value.json()["items"] if item["name"] == CALF_RAISE]
        assert entries == [edit.value.json()]
        row = rows(athlete).filter(has_text=CALF_RAISE)
        expect(row).to_have_count(1)
        expect(row).to_contain_text(description)
        expect(row).to_contain_text("Внешний вес")
        expect(athlete.get_by_role("button", name="Изменить")).to_have_count(0)
        expect(athlete.get_by_role("button", name="+ Добавить упражнение")).to_have_count(0)


@pytest.mark.parametrize("site", [M8 + ",admin"], indirect=True)
def test_local_search_validation_cancel_and_correction(site, screen, db_engine):
    page, _ = screen
    sign_in_admin(page, site, db_engine)
    page.goto(site + "/app/admin")
    panel = catalogue(page)
    expect(rows(page).first).to_be_visible()
    calls = []
    page.on("request", lambda r: calls.append(r.method) if r.url.endswith(EXERCISES) or ADMIN_EXERCISES in r.url else None)
    search = panel.get_by_role("searchbox", name="Поиск упражнения")
    search.fill("несуществующее")
    expect(panel).to_contain_text("Упражнения не найдены.")
    search.fill("  ГанТЕ  ")
    expect(rows(page)).to_have_count(1)
    expect(rows(page)).to_contain_text("Жим гантелей")
    click(rows(page), "Изменить")
    dialog = page.get_by_role("dialog")
    name = dialog.get_by_label("Название")
    for value, error in [("   ", "Введите название упражнения."), ("Я" * 161, "Допустимо до 160 символов.")]:
        name.fill(value)
        click(dialog, "Сохранить")
        expect(dialog.get_by_role("alert")).to_have_text(error)
        expect(name).to_be_focused()
    click(dialog, "Отмена")
    click(panel, "+ Добавить упражнение")
    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)
    assert calls == []
    click(rows(page), "Изменить")
    expect(name).to_have_value("Жим гантелей")
    name.fill("Отжимания с опорой")
    dialog.get_by_label("Описание").fill("")
    dialog.get_by_label("Тип нагрузки").select_option(label="Собственный вес")
    expect(dialog).to_contain_text("за прошлые тренировки")
    with page.expect_response(site + ADMIN_EXERCISES + "/10") as edit:
        click(dialog, "Сохранить")
    assert edit.value.request.post_data_json == {
        "name": "Отжимания с опорой", "description": None, "load_type": "bodyweight",
    }
    expect(search).to_have_value("")
    updated = rows(page).filter(has_text="Отжимания с опорой")
    expect(updated).to_contain_text("Собственный вес")
    expect(updated).to_contain_text("—")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("site", ["admin"], indirect=True)
def test_lost_create_receipt_is_confirmed_by_read_without_duplicate(site, screen, db_engine):
    page, _ = screen
    sign_in_admin(page, site, db_engine)
    page.goto(site + "/app/admin")
    click(catalogue(page), "+ Добавить упражнение")
    dialog = page.get_by_role("dialog")
    dialog.get_by_label("Название").fill(CALF_RAISE)
    writes = []

    def lose_response(route):
        writes.append(route.fetch().status)
        route.abort()

    page.route(site + ADMIN_EXERCISES, lose_response)
    page.route(site + EXERCISES, lambda route: route.abort())
    click(dialog, "Сохранить")
    expect(dialog.get_by_role("alert")).to_contain_text("Не удалось проверить сохранение")
    expect(dialog.get_by_label("Название")).to_have_value(CALF_RAISE)
    expect(dialog.get_by_label("Название")).to_be_disabled()
    page.unroute(site + EXERCISES)
    click(dialog, "Проверить сохранение")
    expect(dialog).to_have_count(0)
    expect(rows(page).filter(has_text=CALF_RAISE)).to_have_count(1)
    assert writes == [201]


@pytest.mark.parametrize("site", ["admin"], indirect=True)
def test_read_retry_and_server_error_keep_admin_draft(site, screen, db_engine):
    page, _ = screen
    sign_in_admin(page, site, db_engine)
    page.route(site + EXERCISES, lambda route: route.abort())
    page.goto(site + "/app/admin")
    panel = catalogue(page)
    expect(panel.get_by_role("alert")).to_be_visible()
    expect(panel.get_by_role("button", name="+ Добавить упражнение")).to_be_disabled()
    page.unroute(site + EXERCISES)
    click(panel, "Повторить")
    click(panel, "+ Добавить упражнение")
    dialog = page.get_by_role("dialog")
    dialog.get_by_label("Название").fill(CALF_RAISE)
    dialog.get_by_label("Описание").fill("Стоя на платформе")
    error = {"code": "INVALID_INPUT", "message": "Уточните название.", "details": {"field": "name"}}
    page.route(site + ADMIN_EXERCISES, lambda route: route.fulfill(status=422, json={"error": error}), times=1)
    click(dialog, "Сохранить")
    expect(dialog.get_by_role("alert")).to_have_text(error["message"])
    expect(dialog.get_by_label("Название")).to_be_focused()
    expect(dialog.get_by_label("Описание")).to_have_value("Стоя на платформе")
    dialog.get_by_label("Название").fill(CALF_RAISE + " стоя")
    click(dialog, "Сохранить")
    expect(rows(page).filter(has_text=CALF_RAISE)).to_contain_text("Стоя на платформе")

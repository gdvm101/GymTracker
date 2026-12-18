import pytest
from playwright.sync_api import expect

from tests.browser.helpers import authenticate


def pick(page, exercise):
    page.get_by_role("button", name="+ Добавить упражнение").click()
    dialog = page.get_by_role("dialog", name="Выберите упражнение")
    dialog.get_by_role("radio", name=exercise, exact=True).check()
    dialog.get_by_role("button", name="Выбрать", exact=True).click()
    expect(dialog).not_to_be_visible()


def test_catalog_create_edit_view_and_cancel(site, screen):
    """AT-06, AT-08, AT-09 and direct navigation of AT-28."""
    page, width = screen
    faults, writes = [], []
    page.on("pageerror", lambda err: faults.append(str(err)))
    page.on("request", lambda req: writes.append(req.method) if "/api/v1/programs" in req.url
            and req.method in ("POST", "PATCH", "DELETE") else None)
    headers = authenticate(page, site)
    workout = page.context.request.post(site + "/api/v1/workouts", headers=headers, data={
        "date": "2026-10-09", "comment": "Вечерняя", "exercises": [{"exercise_id": 10, "position": 1, "sets": [
            {"set_number": number, "repetitions": reps, "weight": weight}
            for number, (reps, weight) in enumerate([(10, 30), (8, 30), (6, 32)], 1)
        ]}],
    })
    assert workout.status == 201
    page.goto(site + "/app")
    nav = page.get_by_role("navigation", name="Личный кабинет")
    if width < 768:
        page.get_by_role("button", name="Меню").click()
    nav.get_by_role("link", name="Упражнения").click()
    catalogue = page.get_by_role("table", name="Справочник упражнений")
    expect(catalogue.get_by_role("radio")).to_have_count(6)
    names = catalogue.locator(".radio-name").all_text_contents()
    expect(catalogue.get_by_text("Собственный вес", exact=True).first).to_be_visible()
    if width < 768:
        page.get_by_role("button", name="Меню").click()
    nav.get_by_role("link", name="Программы").focus()
    page.keyboard.press("Enter")
    expect(page.get_by_text("У вас пока нет программ.", exact=False)).to_be_visible()
    page.get_by_role("link", name="+ Новая программа").click()
    name = page.get_by_label("Название программы")
    save = page.get_by_role("button", name="Сохранить", exact=True)
    save.click()
    expect(name).to_have_attribute("aria-invalid", "true")
    name.fill("Тренировка груди")
    save.click()
    expect(page.get_by_text("Программа сохранена.", exact=True)).to_be_visible()
    expect(page.get_by_role("radio", name="Тренировка груди")).to_be_checked()
    expect(page.get_by_role("button", name="Удалить", exact=True)).to_have_count(0)
    edit = page.get_by_role("button", name="Изменить", exact=True)
    edit.click()
    add = page.get_by_role("button", name="+ Добавить упражнение")
    add.click()
    dialog = page.get_by_role("dialog", name="Выберите упражнение")
    expect(dialog.get_by_role("radio")).to_have_count(6)
    assert dialog.locator(".radio-name").all_text_contents() == names
    dialog.get_by_role("radio", name="Тяга верхнего блока").check()
    page.keyboard.press("Escape")
    expect(dialog).not_to_be_visible()
    expect(add).to_be_focused()
    expect(page.locator(".plan-row")).to_have_count(0)
    pick(page, "Жим гантелей")
    page.get_by_role("textbox", name="Подходы, строка 1").fill("3")
    reps = page.get_by_role("textbox", name="Повторения, строка 1")
    reps.fill("10")
    save.click()
    expect(page.get_by_role("heading", name="Мои программы")).to_be_visible()
    edit.click()
    expect(reps).to_have_value("10")
    reps.fill("8")
    pick(page, "Тяга верхнего блока")
    page.get_by_role("textbox", name="Подходы, строка 2").fill("2")
    page.get_by_role("textbox", name="Повторения, строка 2").fill("12")
    save.click()
    page.get_by_role("button", name="Открыть", exact=True).click()
    table = page.get_by_role("table", name="Упражнения программы")
    expect(table.locator("tbody tr").nth(0)).to_have_text("1Жим гантелей38")
    expect(table.locator("tbody tr").nth(1)).to_have_text("2Тяга верхнего блока212")
    assert writes == ["POST", "PATCH", "PATCH"]
    if width < 768:
        page.get_by_role("button", name="Меню").click()
    nav.get_by_role("link", name="История").click()
    options = page.get_by_role("radio")
    expect(options).to_have_count(1)
    page.get_by_role("radio", name="Тренировка 09.10.2026, Вечерняя").check()
    page.get_by_role("button", name="Открыть тренировку").click()
    actual = page.get_by_role("table", name="Подходы — Жим гантелей")
    expect(actual.locator("tbody tr")).to_have_count(3)
    assert [row.get_by_role("cell").all_text_contents() for row in actual.locator("tbody tr").all()] == [
        ["1", "10", "30"], ["2", "8", "30"], ["3", "6", "32"]]
    page.go_back()
    expect(page.get_by_role("heading", name="История тренировок")).to_be_visible()
    page.go_back()
    page.get_by_role("link", name="Изменить", exact=True).click()
    sets = page.get_by_role("textbox", name="Подходы, строка 1")
    for invalid in ["0", "1,5"]:
        sets.fill(invalid)
        save.click()
        expect(sets).to_have_attribute("aria-invalid", "true")
    sets.fill("1")
    for invalid in ["-1", "1,5"]:
        reps.fill(invalid)
        save.click()
        expect(reps).to_have_attribute("aria-invalid", "true")
    reps.fill("0")
    save.click()
    expect(page.get_by_role("heading", name="Мои программы")).to_be_visible()
    edit.click()
    expect(reps).to_have_value("0")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.get_by_role("button", name="Удалить строку 1").click()
    page.get_by_role("link", name="Отмена").click()
    confirmation = page.get_by_role("dialog", name="Уйти без сохранения?")
    confirmation.get_by_role("button", name="Остаться").click()
    expect(page.locator(".plan-row")).to_have_count(1)
    page.get_by_role("link", name="Отмена").click()
    confirmation.get_by_role("button", name="Уйти", exact=True).click()
    page.get_by_role("radio", name="Тренировка груди").check()
    page.get_by_role("button", name="Открыть", exact=True).click()
    expect(table.locator("tbody tr")).to_have_count(2)
    expect(table.locator("tbody tr").first).to_have_text("1Жим гантелей10")
    assert not faults, faults


def test_two_tabs_conflict_preserves_draft(site, screen):
    page, _ = screen
    headers = authenticate(page, site)
    api = page.context.request
    program = api.post(site + "/api/v1/programs", headers=headers, data={"name": "Основа", "exercises": [
        {"exercise_id": 10, "position": 1, "planned_sets": 3, "planned_reps": 10},
        {"exercise_id": 11, "position": 2, "planned_sets": 2, "planned_reps": 12},
    ]}).json()
    path = site + "/app/programs/" + str(program["id"]) + "/edit"
    page.goto(path)
    other = page.context.new_page()
    other.goto(path)
    old_name = other.get_by_label("Название программы")
    expect(old_name).to_have_value("Основа")
    old_name.fill("Мой черновик")
    other.get_by_role("button", name="Удалить строку 2").click()
    page.get_by_role("button", name="Поднять строку 2").click()
    page.get_by_label("Название программы").fill("Финальный план")
    page.get_by_role("button", name="Сохранить", exact=True).click()
    expect(page.get_by_role("heading", name="Мои программы")).to_be_visible()
    with other.expect_response(lambda reply: reply.request.method == "PATCH") as attempt:
        other.get_by_role("button", name="Сохранить", exact=True).click()
    assert attempt.value.status == 409
    expect(other.get_by_role("alert")).to_contain_text("другой вкладке")
    expect(old_name).to_have_value("Мой черновик")
    reload_button = other.get_by_role("button", name="Перечитать", exact=True)
    reload_button.click()
    confirmation = other.get_by_role("dialog", name="Перечитать программу?")
    confirmation.get_by_role("button", name="Остаться").click()
    expect(old_name).to_have_value("Мой черновик")
    reload_button.click()
    confirmation.get_by_role("button", name="Перечитать", exact=True).click()
    expect(old_name).to_have_value("Финальный план")
    expect(other.locator(".plan-row").first).to_contain_text("Тяга верхнего блока")
    expect(other.locator(".plan-row")).to_have_count(2)
    other.close()


@pytest.mark.parametrize("committed", [True, False], ids=["saved", "not-sent"])
def test_lost_create_response_requires_list_check(site, screen, committed):
    page, _ = screen
    authenticate(page, site)
    page.goto(site + "/app/programs/new")
    name = page.get_by_label("Название программы")
    name.fill("После потери связи")
    attempts = []

    def lose_post(route):
        if route.request.method == "POST":
            attempts.append(route.request.method)
            if committed:
                assert route.fetch().status == 201
            route.abort()
        else:
            route.continue_()
    page.route("**/api/v1/programs", lose_post)
    save = page.get_by_role("button", name="Сохранить", exact=True)
    save.click()
    check = page.get_by_role("region", name="Проверка сохранения")
    expect(save).to_be_disabled()
    expect(name).to_have_value("После потери связи")
    assert len(attempts) == 1
    if not committed:
        expect(check.get_by_text("Список программ пуст.")).to_be_visible()
        page.unroute("**/api/v1/programs")
        check.get_by_role("button", name="Программы нет, разрешить повтор").click()
        save.click()
        expect(page.get_by_role("radio", name="После потери связи")).to_be_checked()
        assert len(page.context.request.get(site + "/api/v1/programs").json()) == 1
        return
    expect(check.get_by_role("link", name="После потери связи")).to_be_visible()
    assert len(page.context.request.get(site + "/api/v1/programs").json()) == 1
    page.get_by_role("link", name="Отмена").click()
    page.get_by_role("dialog").get_by_role("button", name="Уйти", exact=True).click()
    expect(page.get_by_role("radio", name="После потери связи")).to_have_count(1)

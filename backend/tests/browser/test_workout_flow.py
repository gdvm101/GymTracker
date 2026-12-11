import pytest
from playwright.sync_api import expect

from tests.browser.helpers import authenticate


def pick_exercise(page, name="Жим гантелей"):
    page.get_by_role("button", name="+ Упражнение", exact=True).click()
    dialog = page.get_by_role("dialog", name="Выберите упражнение")
    dialog.get_by_role("radio", name=name, exact=True).check()
    dialog.get_by_role("button", name="Выбрать", exact=True).click()
    expect(dialog).not_to_be_visible()


def input_set(page, number, reps, weight):
    page.get_by_role("textbox", name=f"Повторения, подход {number}", exact=True).fill(reps)
    page.get_by_role("textbox", name=f"Вес, кг, подход {number}", exact=True).fill(weight)


def history_rows(page):
    return page.get_by_role("table", name="Сохранённые тренировки").locator("tbody tr")


def set_rows(page):
    return page.get_by_role("table", name="Подходы — Жим гантелей").locator("tbody tr")


def check_active_section(page, width, name):
    if width < 768:
        page.get_by_role("button", name="Меню").click()
    nav = page.get_by_role("navigation", name="Личный кабинет")
    expect(nav.get_by_role("link", name=name, exact=True)).to_have_attribute("aria-current", "page")
    expect(nav.locator("[aria-current=page]")).to_have_count(1)
    if width < 768:
        page.keyboard.press("Escape")


def test_record_history_and_private_details(site, screen):
    """AT-11, AT-14 and direct links to screens 09–11."""
    page, width = screen
    errors, posts = [], []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.on("request", lambda req: posts.append(req.post_data_json) if req.method == "POST"
            and req.url == site + "/api/v1/workouts" else None)
    headers = authenticate(page, site)
    api = page.context.request
    program = api.post(site + "/api/v1/programs", headers=headers, data={"name": "Личный план"}).json()
    page.goto(site + "/app")
    page.get_by_role("link", name="Открыть историю").click()
    expect(page.get_by_text("Тренировок пока нет.", exact=False)).to_be_visible()
    page.get_by_role("link", name="Начать тренировку").click()
    check_active_section(page, width, "Тренировка")
    page.get_by_label("Дата тренировки").fill("2026-10-09")
    page.get_by_label("Комментарий").fill("Вечерняя")
    pick_exercise(page)
    for number, reps, kg in [(1, "10", "30"), (2, "8", "30"), (3, "6", "32")]:
        if number > 1:
            page.get_by_role("button", name="+ Подход").click()
        input_set(page, number, reps, kg)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    # A second submit in the same event loop must not enqueue a duplicate POST.
    save = page.get_by_role("button", name="Сохранить тренировку")
    save.evaluate("button => { button.click(); button.form.requestSubmit(); }")
    expect(page.get_by_text("Тренировка сохранена.", exact=True)).to_be_visible()
    row = history_rows(page)
    expect(row).to_have_count(1)
    expect(row.get_by_role("radio")).to_be_checked()
    cells = row.get_by_role("cell")
    expect(cells.nth(0)).to_contain_text("09.10.2026")
    expect(cells.nth(1)).to_have_text("Вечерняя")
    expect(cells.nth(2)).to_contain_text("1")
    expect(cells.nth(3)).to_contain_text("3")
    assert len(posts) == 1
    page.goto(site + "/app")
    page.get_by_role("link", name="Открыть историю").click()
    open_workout = page.get_by_role("button", name="Открыть тренировку")
    expect(open_workout).to_be_disabled()
    row.get_by_role("radio").focus()
    page.keyboard.press("Space")
    open_workout.click()
    check_active_section(page, width, "История")
    details_url = page.url
    page.reload()
    expect(page.get_by_role("heading", name="Тренировка 09.10.2026")).to_be_visible()
    expect(page.get_by_text("Вечерняя", exact=True)).to_be_visible()
    sets = set_rows(page)
    expect(sets).to_have_count(3)
    assert [r.get_by_role("cell").all_text_contents() for r in sets.all()] == [
        ["1", "10", "30"], ["2", "8", "30"], ["3", "6", "32"]]
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    other_context = page.context.browser.new_context(viewport={"width": width, "height": 844})
    try:
        other = other_context.new_page()
        authenticate(other, site, "second@example.test")
        other.goto(site + "/app/profile")
        expect(other.get_by_text("second@example.test", exact=True).last).to_be_visible()
        other.goto(site + "/app/workouts")
        expect(other.get_by_text("Тренировок пока нет.", exact=False)).to_be_visible()
        for target in [details_url, site + "/app/workouts/999999", site + f"/app/programs/{program['id']}/edit"]:
            other.goto(target)
            expect(other.get_by_role("alert")).to_have_text("Запись не найдена.")
            expect(other.get_by_text("Вечерняя", exact=True)).to_have_count(0)
    finally:
        other_context.close()
    page.get_by_role("link", name="Вернуться к истории").click()
    expect(row.get_by_role("radio")).to_be_checked()
    assert api.get(site + f"/api/v1/programs/{program['id']}").json()["name"] == "Личный план"
    assert not errors, errors


def test_validation_zero_set_and_discard(site, screen):
    """AT-12 input, count and empty progress, AT-28 draft navigation."""
    page, _ = screen
    authenticate(page, site)
    page.goto(site + "/app/workouts/new")
    pick_exercise(page)
    input_set(page, 1, "10", "-5")
    page.get_by_role("button", name="+ Подход").click()
    input_set(page, 2, "4", "1")
    page.get_by_role("button", name="Убрать подход 2").click()
    pick_exercise(page, "Тяга верхнего блока")
    page.get_by_role("region", name="Тяга верхнего блока").get_by_role("button", name="Удалить упражнение").click()
    save = page.get_by_role("button", name="Сохранить тренировку")
    save.click()
    fix = page.get_by_role("button", name="Исправить")
    fix.click()
    kg = page.get_by_role("textbox", name="Вес, кг, подход 1")
    reps = page.get_by_role("textbox", name="Повторения, подход 1")
    expect(kg).to_have_attribute("aria-invalid", "true")
    expect(kg).to_be_focused()
    expect(reps).to_have_value("10")
    kg.fill("0")
    for invalid in ["-1", "1,5", ""]:
        reps.fill(invalid)
        save.click()
        expect(reps).to_have_attribute("aria-invalid", "true")
    assert page.context.request.get(site + "/api/v1/workouts").json()["items"] == []
    reps.fill("0")
    page.get_by_role("link", name="Отмена").click()
    page.get_by_role("dialog", name="Уйти без сохранения?").get_by_role("button", name="Остаться").click()
    expect(reps).to_have_value("0")
    save.click()
    page.get_by_role("button", name="Открыть тренировку").click()
    expect(set_rows(page).get_by_role("cell")).to_have_text(["1", "0", "0"])
    page.goto(site + "/app")
    expect(page.locator(".metric").filter(has=page.get_by_role("heading", name="Всего тренировок")).locator("strong")).to_have_text("1")
    page.get_by_role("link", name="Открыть статистику").click()
    expect(page.get_by_role("region", name="Всего тренировок").locator("strong")).to_have_text("1")
    page.get_by_role("combobox", name="Упражнение").select_option(label="Жим гантелей")
    expect(page.get_by_text("Для этого упражнения пока нет подходов с выполненными повторениями.")).to_be_visible()
    expect(page.get_by_role("table")).to_have_count(0)
    page.get_by_role("link", name="GymTracker, главная").click()
    page.get_by_role("link", name="Начать тренировку").click()
    page.get_by_label("Комментарий").fill("Черновик")
    page.get_by_role("link", name="Отмена").click()
    page.get_by_role("dialog", name="Уйти без сохранения?").get_by_role("button", name="Уйти", exact=True).click()
    expect(page.get_by_role("heading", name="Главная")).to_be_visible()
    assert len(page.context.request.get(site + "/api/v1/workouts").json()["items"]) == 1


@pytest.mark.parametrize("committed", [True, False], ids=["committed", "not-sent"])
def test_lost_response_requires_checked_history(site, screen, committed):
    """AT-30 either side of the commit, first history read is also unavailable."""
    page, _ = screen
    authenticate(page, site)
    page.goto(site + "/app/workouts/new")
    page.get_by_label("Дата тренировки").fill("2026-10-09")
    page.get_by_label("Комментарий").fill("После обрыва")
    pick_exercise(page)
    input_set(page, 1, "8", "12,5")
    posts = []
    connected = False

    def lose_connection(route):
        if route.request.method == "POST":
            posts.append(route.request.method)
            if committed:
                assert route.fetch().status == 201
            route.abort()
        elif not connected:
            route.abort()
        else:
            route.continue_()
    page.route("**/api/v1/workouts", lose_connection)
    save = page.get_by_role("button", name="Сохранить тренировку")
    save.click()
    check = page.get_by_role("region", name="Проверка сохранения тренировки")
    expect(check.get_by_role("alert")).to_be_visible()
    retry = check.get_by_role("button", name="Записи нет, разрешить повтор")
    expect(retry).to_have_count(0)
    expect(save).to_be_disabled()
    expect(page.get_by_role("textbox", name="Вес, кг, подход 1")).to_have_value("12,5")
    connected = True
    check.get_by_role("button", name="Повторить").click()
    if committed:
        link = check.get_by_role("link", name="После обрыва")
        expect(link).to_be_visible()
        with page.expect_popup() as new_tab:
            link.click()
        details = new_tab.value
        expect(set_rows(details).get_by_role("cell")).to_have_text(["1", "8", "12,5"])
        details.close()
        expect(save).to_be_disabled()
        page.get_by_role("link", name="Отмена").click()
        page.get_by_role("dialog").get_by_role("button", name="Уйти", exact=True).click()
        page.get_by_role("link", name="Открыть историю").click()
    else:
        expect(check.get_by_text("За эту дату в истории нет тренировок.")).to_be_visible()
        page.unroute("**/api/v1/workouts")
        retry.click()
        save.click()
    expect(history_rows(page)).to_have_count(1)
    expect(history_rows(page)).to_contain_text("После обрыва")
    assert len(posts) == 1
    assert len(page.context.request.get(site + "/api/v1/workouts").json()["items"]) == 1


def test_known_rollback_allows_retry_with_same_draft(site, screen):
    page, _ = screen
    authenticate(page, site)
    page.goto(site + "/app/workouts/new")
    pick_exercise(page)
    input_set(page, 1, "8", "10")
    page.route("**/api/v1/workouts", lambda route: route.fulfill(status=500, json={
        "error": {"code": "DATABASE_ERROR", "message": "Не удалось сохранить данные.", "details": None}
    }), times=1)
    save = page.get_by_role("button", name="Сохранить тренировку")
    save.click()
    expect(page.get_by_role("alert")).to_have_text("Не удалось сохранить данные.")
    expect(save).to_be_enabled()
    expect(page.get_by_role("textbox", name="Повторения, подход 1")).to_have_value("8")
    save.click()
    page.get_by_role("button", name="Открыть тренировку").click()
    expect(set_rows(page).get_by_role("cell")).to_have_text(["1", "8", "10"])

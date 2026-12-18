from playwright.sync_api import expect

from tests.browser.helpers import authenticate
from tests.browser.test_workout_flow import history_rows, input_set, pick_exercise, set_rows


def stats_rows(page):
    return page.get_by_role("table", name="Максимальный рабочий вес по тренировкам").locator("tbody tr")


def counter(page):
    return page.get_by_role("region", name="Всего тренировок").locator("strong")


def record_workout(page, day, comment, sets):
    page.get_by_role("link", name="Начать тренировку").click()
    page.get_by_label("Дата тренировки").fill(day)
    page.get_by_label("Комментарий").fill(comment)
    pick_exercise(page)
    for number, (reps, weight) in enumerate(sets, 1):
        if number > 1:
            page.get_by_role("button", name="+ Подход").click()
        input_set(page, number, str(reps), str(weight))
    page.get_by_role("button", name="Сохранить тренировку").click()
    expect(page.get_by_text("Тренировка сохранена.", exact=True)).to_be_visible()
    expect(history_rows(page).get_by_role("radio", name=f"Тренировка {day[8:]}.{day[5:7]}.{day[:4]}, {comment}")).to_be_checked()


def seed_exercise(page, site, headers, exercise_id, weight):
    response = page.context.request.post(site + "/api/v1/workouts", headers=headers, data={
        "date": "2026-10-09", "exercises": [{"exercise_id": exercise_id, "position": 1, "sets": [
            {"set_number": 1, "repetitions": 10, "weight": weight}]}],
    })
    assert response.status == 201, response.text()


def sign_in(page, user="athlete@example.test"):
    page.get_by_label("Электронная почта").fill(user)
    page.get_by_label("Пароль", exact=True).fill("ProgramExample")
    page.get_by_role("button", name="Войти", exact=True).click()
    expect(page.get_by_role("heading", name="Главная", exact=True)).to_be_visible()


def test_at13_record_two_workouts_and_read_statistics_after_login(site, screen):
    page, width = screen
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    authenticate(page, site)
    other_context = page.context.browser.new_context(viewport={"width": width, "height": 844})
    try:
        other = other_context.new_page()
        headers = authenticate(other, site, "other@example.test")
        seed_exercise(other, site, headers, 10, 100)
        page.goto(site + "/app")
        record_workout(page, "2026-10-09", "Вечерняя", [(10, 30), (8, 30), (6, 32)])
        record_workout(page, "2026-10-10", "Жим", [(8, 34), (6, 34)])
        rows = history_rows(page)
        expect(rows.locator("time")).to_have_text(["10.10.2026", "09.10.2026"])
        page.get_by_role("button", name="Открыть тренировку").click()
        expect(set_rows(page).get_by_role("cell")).to_have_text(["1", "8", "34", "2", "6", "34"])
        page.get_by_role("link", name="Вернуться к истории").click()
        expect(rows).to_have_count(2)
        page.get_by_role("button", name="Выйти").click()
        expect(page).to_have_url(site + "/")
        page.get_by_role("navigation", name="Вход и регистрация").get_by_role("link", name="Войти").click()
        sign_in(page)
        page.get_by_role("link", name="Открыть статистику").click()
        expect(counter(page)).to_have_text("2")
        select = page.get_by_role("combobox", name="Упражнение")
        select.select_option(label="Жим гантелей")
        expect(stats_rows(page).get_by_role("cell")).to_have_text(["09.10.2026", "32", "10.10.2026", "34"])
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        select.select_option(label="Тяга верхнего блока")
        expect(page.get_by_text("Для этого упражнения пока нет подходов с выполненными повторениями.")).to_be_visible()
        expect(counter(page)).to_have_text("2")
        other.goto(site + "/app/stats")
        other.get_by_role("combobox", name="Упражнение").select_option(label="Жим гантелей")
        expect(counter(other)).to_have_text("1")
        expect(stats_rows(other).get_by_role("cell")).to_have_text(["09.10.2026", "100"])
        assert not errors, errors
    finally:
        other_context.close()


def test_at33_seven_sections_and_protected_direct_links(site, screen):
    page, width = screen
    api = page.context.request
    credentials = {"email": "athlete@example.test", "password": "ProgramExample"}
    assert api.post(site + "/api/v1/auth/register", headers={"Origin": site}, data=credentials).status == 201
    page.goto(site + "/app/stats")
    expect(page).to_have_url(site + "/login")
    sign_in(page)
    record_workout(page, "2026-10-09", "Ручной ввод", [(8, 10)])
    page.get_by_role("link", name="GymTracker, главная").click()
    sections = [("Главная", ""), ("Профиль", "/profile"), ("Упражнения", "/exercises"),
                ("Программы", "/programs"), ("Тренировка", "/workouts/new"),
                ("История", "/workouts"), ("Статистика", "/stats")]
    nav = page.get_by_role("navigation", name="Личный кабинет")
    for index, (title, path) in enumerate(sections):
        expect(page.get_by_role("heading", name="Главная", exact=True)).to_be_visible()
        if width < 768:
            page.get_by_role("button", name="Меню").click()
        links = nav.get_by_role("link")
        expect(links).to_have_text([name for name, _ in sections])
        links.first.focus()
        for _ in range(index):
            page.keyboard.press("Tab")
        expect(nav.get_by_role("link", name=title, exact=True)).to_be_focused()
        page.keyboard.press("Enter")
        expect(page).to_have_url(site + "/app" + path)
        expect(page.locator("#personal-nav a[aria-current=page]")).to_have_text(title)
        if path == "/stats":
            expect(counter(page)).to_have_text("1")
            page.get_by_role("combobox", name="Упражнение").select_option(label="Жим гантелей")
            expect(stats_rows(page).get_by_role("cell")).to_have_text(["09.10.2026", "10"])
            expect(page.get_by_role("button", name="График", exact=True)).to_have_count(0)
            expect(page.get_by_label("Период графика")).to_have_count(0)
            expect(page.get_by_role("button", name="Тренировочный объём")).to_have_count(0)
        page.get_by_role("link", name="GymTracker, главная").click()
    for path in ["/app/admin", "/app/assistant"]:
        page.goto(site + path)
        expect(page.get_by_role("heading", name="Страница не найдена")).to_be_visible()
    routes = api.get(site + "/api/v1/openapi.json").json()["paths"]
    assert "/api/v1/stats/exercises/{exercise_id}/progress" in routes
    assert all(not any(part in path for part in ["/admin/", "/ai/", "/stats/volume", "/stats/body-weight"])
               for path in routes)
    assert api.get(site + "/api/v1/admin/users").status == 404


def test_late_progress_response_cannot_replace_current_exercise(site, screen):
    page, _ = screen
    headers = authenticate(page, site)
    seed_exercise(page, site, headers, 10, 32)
    seed_exercise(page, site, headers, 11, 12.55)
    # Deliver the first real response late, even after the page cancels its fetch.
    page.add_init_script("""
      const network = window.fetch.bind(window);
      window.fetch = async (input, options) => {
        if (!String(input).endsWith("/stats/exercises/10/progress")) return network(input, options);
        const response = await network(input, { ...options, signal: null });
        await new Promise(resolve => { window.releaseFirstProgress = resolve; });
        window.firstProgressDelivered = true;
        return response;
      };
    """)
    page.goto(site + "/app/stats")
    select = page.get_by_role("combobox", name="Упражнение")
    select.select_option(label="Жим гантелей")
    page.wait_for_function("typeof window.releaseFirstProgress === 'function'")
    select.select_option(label="Тяга верхнего блока")
    expect(stats_rows(page).get_by_role("cell")).to_have_text(["09.10.2026", "12,55"])
    page.evaluate("window.releaseFirstProgress()")
    page.wait_for_function("window.firstProgressDelivered === true")
    page.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")
    expect(select).to_have_value("11")
    expect(stats_rows(page).get_by_role("cell")).to_have_text(["09.10.2026", "12,55"])


def test_independent_retry_and_empty_catalogue(site, screen):
    page, _ = screen
    headers = authenticate(page, site)
    seed_exercise(page, site, headers, 10, 14.75)
    unavailable = {"summary", "exercises", "progress"}
    empty_catalog = False

    def reply(route):
        resource = route.request.url.rsplit("/", 1)[-1]
        if resource in unavailable:
            route.fulfill(status=503, json={"error": {"code": "STORAGE_UNAVAILABLE",
                                                      "message": "База данных временно недоступна.", "details": None}})
        elif empty_catalog and resource == "exercises":
            route.fulfill(json={"items": []})
        else:
            route.continue_()

    for path in ["**/stats/summary", "**/api/v1/exercises", "**/progress"]:
        page.route(path, reply)
    page.goto(site + "/app/stats")
    summary = page.get_by_role("region", name="Всего тренировок")
    work = page.get_by_role("region", name="Изменение рабочего веса")
    expect(summary.get_by_role("alert")).to_be_visible()
    expect(work.get_by_role("alert")).to_be_visible()
    unavailable.remove("summary")
    summary.get_by_role("button", name="Повторить").click()
    expect(counter(page)).to_have_text("1")
    unavailable.remove("exercises")
    work.get_by_role("button", name="Повторить").click()
    select = work.get_by_role("combobox")
    select.select_option(label="Жим гантелей")
    expect(work.get_by_role("alert")).to_be_visible()
    expect(select).to_have_value("10")
    unavailable.clear()
    work.get_by_role("button", name="Повторить").click()
    expect(stats_rows(page).get_by_role("cell")).to_have_text(["09.10.2026", "14,75"])
    empty_catalog = True
    page.reload()
    expect(work.get_by_text("В справочнике пока нет упражнений.")).to_be_visible()
    expect(counter(page)).to_have_text("1")

import pytest
from playwright.sync_api import expect

from tests.browser.helpers import authenticate
from tests.browser.test_measurements_flow import navigate


M6 = "charts,volume,weight_history,records,achievements,profile_progress"


def create_person(page, site, email, name):
    headers = authenticate(page, site, email + "@example.test")
    response = page.request.patch(site + "/api/v1/users/me", headers=headers,
                                  data={"name": name, "current_weight": 70.5, "goal": "Выносливость"})
    assert response.status == 200
    return headers


def region(page, name):
    return page.get_by_role("region", name=name, exact=True)


def click(page, name):
    page.get_by_role("button", name=name, exact=True).click()


def search(page, name):
    page.get_by_role("searchbox", name="Имя пользователя").fill(name)
    click(page, "Найти")
    return region(page, "Поиск пользователей")


@pytest.mark.parametrize("site", ["friends"], indirect=True)
def test_at20_three_people_invite_accept_decline_and_remove(site, screen):
    a, width = screen
    browser = a.context.browser
    viewport = {"width": width, "height": 844}
    with browser.new_context(viewport=viewport) as second, browser.new_context(viewport=viewport) as third:
        b, c = second.new_page(), third.new_page()
        create_person(a, site, "first", "Анна П.")
        create_person(b, site, "second", "Борис С.")
        create_person(c, site, "third", "Вера М.")
        a.goto(site + "/app")
        navigate(a, width, "Друзья")
        expect(a).to_have_url(site + "/app/friends")
        result = search(a, "  орИС  ")
        expect(result.get_by_role("listitem")).to_have_count(1)
        expect(result).to_contain_text("Борис С.")
        click(result, "Добавить в друзья")
        expect(result.get_by_role("button", name="Запрос отправлен")).to_be_disabled()
        a.reload()
        result = search(a, "Борис")
        expect(result.get_by_role("button", name="Запрос отправлен")).to_be_disabled()

        b.goto(site + "/app/friends")
        incoming = region(b, "Входящие запросы")
        expect(incoming).to_contain_text("Анна П.")
        expect(search(b, "анна").get_by_role("button", name="Во входящих")).to_be_disabled()
        click(incoming, "Принять")
        friends_b = region(b, "Мои друзья")
        expect(friends_b).to_contain_text("Анна П.")
        expect(incoming).to_contain_text("Входящих запросов нет.")
        click(a, "Обновить")
        friends_a = region(a, "Мои друзья")
        expect(friends_a).to_contain_text("Борис С.")
        expect(result.get_by_role("button", name="Уже в друзьях")).to_be_disabled()
        view = friends_a.get_by_role("button", name="Просмотреть")
        view.click()
        card = a.get_by_role("dialog", name="Профиль друга")
        expect(card).to_contain_text("Борис С.")
        for value in ("example.test", "70", "Выносливость", "тренировок"):
            expect(card).not_to_contain_text(value)
        a.keyboard.press("Escape")
        expect(card).to_have_count(0)
        expect(view).to_be_focused()
        view.click()
        click(card, "Закрыть")
        expect(friends_a.get_by_role("radio", name="Борис С.")).to_be_checked()

        c.goto(site + "/app/friends")
        click(search(c, "Борис"), "Добавить в друзья")
        expect(c.get_by_role("button", name="Запрос отправлен")).to_be_disabled()
        click(b, "Обновить")
        expect(incoming).to_contain_text("Вера М.")
        click(incoming, "Отклонить")
        expect(b.get_by_text("Запрос отклонён.")).to_be_visible()
        expect(incoming).to_contain_text("Входящих запросов нет.")
        expect(friends_b.get_by_role("radio")).to_have_count(1)
        expect(friends_b).not_to_contain_text("Вера М.")
        click(c, "Обновить")
        expect(c.get_by_role("button", name="Добавить в друзья")).to_be_enabled()
        expect(region(c, "Мои друзья")).to_contain_text("Список друзей пока пуст.")

        click(friends_a, "Удалить из друзей")
        click(a.get_by_role("dialog"), "Отмена")
        expect(friends_a).to_contain_text("Борис С.")
        click(friends_a, "Удалить из друзей")
        click(a.get_by_role("dialog"), "Удалить")
        expect(friends_a).to_contain_text("Список друзей пока пуст.")
        expect(result.get_by_role("button", name="Добавить в друзья")).to_be_enabled()
        click(friends_b, "Просмотреть")
        expect(b.get_by_role("dialog")).to_contain_text("Профиль недоступен")
        click(b.get_by_role("dialog"), "Закрыть")
        click(b, "Обновить")
        expect(friends_b).to_contain_text("Список друзей пока пуст.")


@pytest.mark.parametrize("site", [M6 + ",friends"], indirect=True)
def test_search_retry_and_lost_receipt_do_not_resend(site, screen):
    page, width = screen
    page.goto(site + "/app/friends")
    expect(page).to_have_url(site + "/login")
    create_person(page, site, "owner", "")
    with page.context.browser.new_context() as other:
        friend = other.new_page()
        create_person(friend, site, "guest", "Д" * 120)
        page.goto(site + "/app/friends")
        expect(page.get_by_text("Чтобы друзья могли найти вас", exact=False)).to_be_visible()
        search(page, "  ")
        expect(page.get_by_role("alert")).to_have_text("Введите имя или часть имени.")
        expect(search(page, "пусто")).to_contain_text("Никого не нашли")
        search_url = "**/api/v1/users/search?*"
        page.route(search_url, lambda route: route.abort())
        results = search(page, "ддд")
        expect(results.get_by_role("alert")).to_be_visible()
        expect(region(page, "Мои друзья")).to_contain_text("Список друзей пока пуст.")
        page.unroute(search_url)
        click(results, "Повторить")
        expect(results.get_by_role("searchbox")).to_have_value("ддд")
        expect(results).to_contain_text("Д" * 120)
        posts = []

        def drop_confirmation(route):
            if route.request.method != "POST":
                return route.continue_()
            posts.append(route.fetch().status)
            route.abort()

        page.route("**/api/v1/friends/requests", drop_confirmation)
        click(results, "Добавить в друзья")
        expect(results.get_by_role("button", name="Запрос отправлен")).to_be_disabled()
        assert posts == [201]
        friend.goto(site + "/app/friends")
        expect(region(friend, "Входящие запросы")).to_contain_text("Пользователь №")
        click(friend, "Принять")
        expect(region(friend, "Мои друзья").get_by_role("radio")).to_have_count(1)
        click(page, "Обновить")
        expect(region(page, "Мои друзья")).to_contain_text("Д" * 120)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        click(page, "Просмотреть")
        expect(page.get_by_role("dialog")).to_contain_text("Д" * 120)
        assert page.get_by_role("dialog").evaluate("node => node.scrollWidth <= node.clientWidth")
        click(page, "Закрыть")
        navigate(page, width, "Профиль")
        expect(page.get_by_role("heading", name="Показатели прогресса")).to_be_visible()


@pytest.mark.parametrize("site", ["friends"], indirect=True)
def test_incoming_retry_loads_only_the_failed_list(site, screen):
    page, _ = screen
    create_person(page, site, "alone", "Светлана")
    requests = site + "/api/v1/friends/requests"
    page.route(requests, lambda route: route.fulfill(status=503, json={"error": {
        "message": "Список временно недоступен.", "code": "STORAGE_UNAVAILABLE"}}))
    page.goto(site + "/app/friends")
    incoming = region(page, "Входящие запросы")
    expect(incoming.get_by_role("alert")).to_have_text("Список временно недоступен.")
    expect(region(page, "Мои друзья")).to_contain_text("Список друзей пока пуст.")
    reads = []
    page.on("request", lambda req: reads.append(req.url) if "/api/v1/" in req.url else None)
    page.unroute(requests)
    click(incoming, "Повторить")
    expect(incoming).to_contain_text("Входящих запросов нет.")
    assert reads == [requests]


@pytest.mark.parametrize("site", ["", M6], indirect=True, ids=["H", "M6"])
def test_friends_disabled_hides_the_page_and_skips_social_calls(site, screen):
    page, width = screen
    authenticate(page, site)
    calls = []
    page.on("request", lambda req: calls.append(req.url) if "/api/v1/" in req.url else None)
    page.goto(site + "/app/friends")
    expect(page.get_by_role("heading", name="Страница не найдена")).to_be_visible()
    if width < 768:
        click(page, "Меню")
    expect(page.get_by_role("link", name="Друзья", exact=True)).to_have_count(0)
    assert set(calls) == {site + "/api/v1/users/me"}

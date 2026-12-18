import pytest
from playwright.sync_api import expect

from tests.browser.helpers import authenticate
from tests.browser.test_charts_flow import workout
from tests.browser.test_friends_flow import M6, click, create_person, region
from tests.browser.test_measurements_flow import navigate


M7 = M6 + ",friends"
SETTINGS = "/api/v1/users/me/settings"
WEIGHT = "show_weight_to_friends"
STATS = "show_stats_to_friends"


def choose(form, label, value):
    form.get_by_role("combobox", name=label, exact=True).select_option(label=value)


def save(form):
    click(form, "Сохранить настройки")
    expect(form.get_by_role("status")).to_have_text("Настройки сохранены.")


def open_card(page, site, owner):
    with page.expect_response(site + f"/api/v1/users/{owner['id']}/public") as response:
        click(region(page, "Мои друзья"), "Просмотреть")
    dialog = page.get_by_role("dialog", name="Профиль друга")
    expect(dialog).to_contain_text(owner["name"])
    assert response.value.status == 200
    return dialog, response.value.json()


@pytest.mark.parametrize("site", ["friends,privacy"], indirect=True)
def test_at21_switch_shared_metrics_and_reopen_card_in_another_session(site, screen):
    a, width = screen
    headers = create_person(a, site, "first", "Анна П.")
    workout(a, site, headers, "2026-10-09", [(8, 30), (6, 32)])
    workout(a, site, headers, "2026-10-10", [(8, 34)])
    with a.context.browser.new_context(viewport={"width": width, "height": 844}) as other:
        b = other.new_page()
        create_person(b, site, "second", "Борис С.")
        friend_id = b.request.get(site + "/api/v1/users/me").json()["id"]
        invitation = a.request.post(site + "/api/v1/friends/requests", headers=headers, data={"recipient_id": friend_id})
        assert invitation.status == 201
        owner = invitation.json()["sender"]
        b.goto(site + "/app/friends")
        click(b, "Принять")
        dialog, private = open_card(b, site, owner)
        assert private == owner
        expect(dialog.locator("dl")).to_have_count(0)
        click(dialog, "Закрыть")

        a.goto(site + "/app/profile")
        form = region(a, "Приватность")
        expect(form.get_by_role("combobox")).to_have_count(2)
        expect(form.locator("option:checked")).to_have_text(["Только я", "Только я"])
        choose(form, "Статистика тренировок", "Друзья")
        save(form)
        dialog, stats = open_card(b, site, owner)
        assert stats == {**owner, "workout_count": 2}
        expect(dialog.locator("dt")).to_have_text(["Всего тренировок"])
        expect(dialog.locator("dd")).to_have_text(["2"])
        expect(dialog).not_to_contain_text("70,5")
        click(dialog, "Закрыть")

        choose(form, "Статистика тренировок", "Только я")
        choose(form, "Масса тела", "Друзья")
        save(form)
        a.reload()
        expect(form.locator("option:checked")).to_have_text(["Друзья", "Только я"])
        dialog, weight = open_card(b, site, owner)
        assert weight == {**owner, "current_weight": 70.5}
        expect(dialog.locator("dt")).to_have_text(["Масса тела"])
        expect(dialog.locator("dd")).to_have_text(["70,5 кг"])
        b.keyboard.press("Escape")
        expect(dialog).to_have_count(0)

        choose(form, "Статистика тренировок", "Друзья")
        save(form)
        dialog, shared = open_card(b, site, owner)
        assert shared == {**owner, "current_weight": 70.5, "workout_count": 2}
        expect(dialog.locator("dd")).to_have_text(["70,5 кг", "2"])
        assert dialog.evaluate("node => node.scrollWidth <= node.clientWidth")
        click(dialog, "Закрыть")
        choose(form, "Масса тела", "Только я")
        choose(form, "Статистика тренировок", "Только я")
        save(form)
        dialog, private = open_card(b, site, owner)
        assert private == owner
        expect(dialog.locator("dl")).to_have_count(0)
        click(dialog, "Закрыть")
        click(b, "Выйти")
        expect(b).to_have_url(site + "/")
        b.goto(site + "/app/friends")
        expect(b).to_have_url(site + "/login")


@pytest.mark.parametrize("site", [M7 + ",privacy"], indirect=True)
def test_profile_and_privacy_have_separate_submissions_and_dirty_state(site, screen):
    page, width = screen
    headers = create_person(page, site, "first", "Алексей")
    page.goto(site + "/app/profile")
    form = region(page, "Приватность")
    goal = page.get_by_label("Цель тренировок")
    goal.fill("Больше выносливости")
    choose(form, "Масса тела", "Друзья")
    # Another session updates the other flag while the form is open.
    assert page.request.patch(site + SETTINGS, headers=headers, data={STATS: True}).status == 200
    with page.expect_request(lambda r: r.url == site + SETTINGS and r.method == "PATCH") as write:
        save(form)
    assert write.value.post_data_json == {WEIGHT: True}
    expect(form.locator("option:checked")).to_have_text(["Друзья", "Друзья"])
    expect(goal).to_have_value("Больше выносливости")
    assert page.request.get(site + "/api/v1/users/me").json()["goal"] == "Выносливость"
    click(page, "Выйти")
    click(page.get_by_role("dialog"), "Остаться")
    choose(form, "Статистика тренировок", "Только я")
    click(page, "Сохранить изменения")
    expect(page.get_by_text("Изменения сохранены.", exact=True)).to_be_visible()
    assert page.request.get(site + SETTINGS).json() == {WEIGHT: True, STATS: True}
    expect(form.locator("option:checked")).to_have_text(["Друзья", "Только я"])
    navigate(page, width, "История")
    click(page.get_by_role("dialog"), "Остаться")
    save(form)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    navigate(page, width, "История")
    expect(page).to_have_url(site + "/app/workouts")


@pytest.mark.parametrize("site", ["privacy"], indirect=True)
def test_settings_retry_preserves_profile_draft_and_checks_a_lost_receipt(site, screen):
    page, _ = screen
    authenticate(page, site)
    url = site + SETTINGS
    page.route(url, lambda route: route.fulfill(json={WEIGHT: True}))
    page.goto(site + "/app/profile")
    form = region(page, "Приватность")
    expect(form.get_by_role("alert")).to_be_visible()
    expect(form.get_by_role("combobox")).to_have_count(0)
    name = page.get_by_label("Имя", exact=True)
    name.fill("Мой черновик")
    page.unroute(url)
    click(form, "Повторить")
    choose(form, "Масса тела", "Друзья")
    writes = []

    def drop_response(route):
        if route.request.method != "PATCH":
            return route.continue_()
        writes.append(route.fetch().status)
        route.abort()

    page.route(url, drop_response)
    save(form)
    assert writes == [200]
    assert page.request.get(url).json() == {WEIGHT: True, STATS: False}
    expect(name).to_have_value("Мой черновик")
    expect(page.get_by_role("link", name="Друзья", exact=True)).to_have_count(0)


@pytest.mark.parametrize("site", ["privacy"], indirect=True)
def test_offline_change_can_be_reversed_before_retry(site, screen):
    page, _ = screen
    authenticate(page, site)
    page.goto(site + "/app/profile")
    form = region(page, "Приватность")
    choose(form, "Масса тела", "Друзья")
    page.route(site + SETTINGS, lambda route: route.abort())
    click(form, "Сохранить настройки")
    expect(form.get_by_role("alert")).to_contain_text("Не удалось проверить сохранение")
    expect(form.locator("option:checked")).to_have_text(["Друзья", "Только я"])
    page.unroute(site + SETTINGS)
    choose(form, "Масса тела", "Только я")
    save(form)
    assert page.request.get(site + SETTINGS).json() == {WEIGHT: False, STATS: False}


@pytest.mark.parametrize("site", ["", M7], indirect=True, ids=["H", "M7"])
def test_no_settings_request_when_privacy_is_off(site, screen):
    page, _ = screen
    authenticate(page, site)
    reads = []
    page.on("request", lambda r: reads.append(r.url) if r.url.endswith(SETTINGS) else None)
    page.goto(site + "/app/profile")
    expect(page.get_by_role("heading", name="Мой профиль")).to_be_visible()
    expect(region(page, "Приватность")).to_have_count(0)
    assert reads == []

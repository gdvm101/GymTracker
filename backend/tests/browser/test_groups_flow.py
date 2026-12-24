from datetime import timedelta

import pytest
from playwright.sync_api import expect

from app.services.profile_service import app_today
from tests.browser.helpers import authenticate
from tests.browser.test_charts_flow import workout
from tests.browser.test_friends_flow import click, create_person
from tests.browser.test_measurements_flow import navigate
from tests.browser.test_privacy_flow import SETTINGS, STATS


def create(page, site, name):
    page.get_by_label("Название", exact=True).fill(name)
    with page.expect_response(lambda r: r.url == site + "/api/v1/groups" and r.request.method == "POST") as reply:
        click(page, "Создать группу")
    assert reply.value.status == 201
    group = reply.value.json()
    expect(page).to_have_url(site + "/app/groups/" + str(group["id"]))
    expect(page.get_by_role("radio", name=group["name"], exact=True)).to_be_checked()
    return group["id"]


def participants(page):
    return page.get_by_role("list", name="Участники").get_by_role("listitem")


def scores(page):
    return page.get_by_role("table", name="Рейтинг").locator("tbody td")


@pytest.mark.parametrize("site", ["groups,friends,privacy"], indirect=True)
def test_at24_three_members_two_visible_scores_and_exit(site, screen):
    a, width = screen
    browser = a.context.browser
    viewport = {"width": width, "height": 844}
    with browser.new_context(viewport=viewport) as second, browser.new_context(viewport=viewport) as third:
        b, c = second.new_page(), third.new_page()
        anna = create_person(a, site, "first", "Анна")
        boris = create_person(b, site, "second", "Борис")
        vera = create_person(c, site, "third", "Вера")
        invitations = site + "/api/v1/friends/requests"
        for page, headers in ((b, boris), (c, vera)):
            recipient = page.request.get(site + "/api/v1/users/me").json()["id"]
            invite = a.request.post(invitations, headers=anna, data={"recipient_id": recipient})
            assert invite.status == 201
            assert page.request.patch(invitations + "/" + str(invite.json()["id"]), headers=headers,
                                      data={"action": "accept"}).status == 200
        assert b.request.patch(site + SETTINGS, headers=boris, data={STATS: True}).status == 200
        today = app_today()
        for page, headers, count in [(a, anna, 2), (b, boris, 3), (c, vera, 1)]:
            for _ in range(count):
                workout(page, site, headers, today.isoformat(), [(8, 30), (6, 32)])
        workout(a, site, anna, (today - timedelta(days=8)).isoformat(), [(8, 30)])

        a.goto(site + "/app")
        navigate(a, width, "Группы")
        group_id = create(a, site, " Секция ")
        link = a.url
        expect(participants(a)).to_have_text(["Анна"])
        expect(a.get_by_role("button", name="Вступить")).to_be_disabled()
        for page in (b, c):
            page.goto(site + "/app/groups")
            page.get_by_role("radio", name="Секция").check()
            expect(page.get_by_role("button", name="Рейтинг")).to_have_count(0)
            click(page, "Вступить")
            expect(page).to_have_url(link)
            expect(participants(page).first).to_have_text("Анна")
        click(a, "Обновить")
        expect(participants(a)).to_have_text(["Анна", "Борис", "Вера"])
        click(a, "Рейтинг")
        expect(a.locator("option:checked")).to_have_text("Текущая неделя")
        expect(scores(a)).to_have_text(["1", "Борис", "3", "2", "Анна", "2"])
        assert b.request.patch(site + SETTINGS, headers=boris, data={STATS: False}).status == 200
        click(a, "Участники")
        click(a, "Рейтинг")
        expect(scores(a)).to_have_text(["1", "Анна", "2"])

        b.reload()
        expect(participants(b)).to_have_count(3)
        click(b, "Покинуть")
        dialog = b.get_by_role("dialog", name="Покинуть группу?")
        expect(dialog.get_by_role("button", name="Отмена")).to_be_focused()
        b.keyboard.press("Escape")
        expect(dialog).to_have_count(0)
        expect(participants(b)).to_have_count(3)
        click(b, "Покинуть")
        click(dialog, "Покинуть")
        expect(b.get_by_role("button", name="Вступить")).to_be_enabled()
        b.goto(link)
        expect(b.get_by_role("radio", name="Секция")).to_be_checked()
        expect(participants(b)).to_have_count(0)
        for endpoint in ("members", "ranking"):
            assert b.request.get(site + f"/api/v1/groups/{group_id}/{endpoint}").status == 404
        click(a, "Участники")
        expect(participants(a)).to_have_text(["Анна", "Вера"])


@pytest.mark.parametrize("site", ["groups"], indirect=True)
def test_group_names_periods_selection_and_stale_membership(site, screen):
    page, _ = screen
    headers = authenticate(page, site)
    day = (app_today() - timedelta(days=14)).isoformat()
    workout(page, site, headers, day, [(8, 30)])
    page.goto(site + "/app/groups")
    field = page.get_by_label("Название", exact=True)
    for invalid in ("   ", "Ж" * 121):
        field.fill(invalid)
        click(page, "Создать группу")
        expect(page.get_by_role("alert")).to_contain_text("120")
    long_name = "Ж" * 120
    first = create(page, site, long_name)
    expect(participants(page).first).to_contain_text("Пользователь №")
    click(page, "Рейтинг")
    expect(scores(page).last).to_have_text("0")
    period = page.get_by_label("Период", exact=True)
    period.select_option(label="Свой период")
    page.get_by_label("Дата начала").fill(day)
    page.get_by_label("Дата окончания").fill("2000-01-01")
    click(page, "Применить")
    expect(page.get_by_role("alert")).to_contain_text("позже")
    page.get_by_label("Дата окончания").fill(day)
    click(page, "Применить")
    expect(scores(page).last).to_have_text("1")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    period.select_option(label="Текущая неделя")
    expect(scores(page).last).to_have_text("0")
    create(page, site, "Бег")
    expect(page.get_by_role("table", name="Рейтинг")).to_have_count(0)
    page.get_by_role("radio", name=long_name).check()
    expect(page).to_have_url(site + f"/app/groups/{first}")
    expect(participants(page)).to_have_count(1)
    assert page.request.delete(site + f"/api/v1/groups/{first}/membership", headers=headers).status == 204
    click(page, "Рейтинг")
    expect(page.get_by_role("alert")).to_contain_text("Доступ к группе закрыт")
    expect(participants(page)).to_have_count(0)
    click(page, "Обновить")
    expect(page.get_by_role("button", name="Вступить")).to_be_enabled()
    click(page, "Вступить")
    expect(participants(page)).to_have_count(1)
    duplicate = page.request.post(site + "/api/v1/groups", headers=headers, data={"name": long_name})
    assert duplicate.status == 201
    click(page, "Обновить")
    original = page.get_by_role("radio", name=f"{long_name} №{first}", exact=True)
    expect(original).to_be_checked()
    second = duplicate.json()["id"]
    page.get_by_role("radio", name=f"{long_name} №{second}", exact=True).check()
    expect(page).to_have_url(site + f"/app/groups/{second}")
    expect(original).not_to_be_checked()


@pytest.mark.parametrize("site", ["groups"], indirect=True)
def test_interrupted_create_and_leave_read_back_the_catalogue(site, screen):
    page, _ = screen
    create_person(page, site, "first", "Анна")
    page.goto(site + "/app/groups")
    writes = []

    def interrupted(route):
        if route.request.method == "GET":
            route.continue_()
            return
        writes.append(route.request.method)
        assert route.fetch().ok
        route.abort()

    page.route(site + "/api/v1/groups**", interrupted)
    page.get_by_label("Название", exact=True).fill("Секция")
    page.get_by_role("button", name="Создать группу").evaluate("btn => { btn.click(); btn.click(); }")
    expect(page.get_by_role("alert")).to_contain_text("Проверьте список групп")
    choice = page.get_by_role("radio", name="Секция")
    expect(choice).to_have_count(1)
    choice.check()
    expect(participants(page)).to_have_text(["Анна"])
    click(page, "Покинуть")
    click(page.get_by_role("dialog"), "Покинуть")
    expect(page.get_by_role("alert")).to_contain_text("Проверьте список групп")
    expect(page.get_by_role("button", name="Вступить")).to_be_enabled()
    expect(participants(page)).to_have_count(0)
    assert writes == ["POST", "DELETE"]


@pytest.mark.parametrize("site", ["", "friends,privacy,groups_extra"], indirect=True)
def test_groups_disabled_hides_navigation_and_direct_routes(site, screen):
    page, width = screen
    authenticate(page, site)
    requested = []
    page.on("request", lambda r: requested.append(r.url) if "/api/v1/groups" in r.url else None)
    for path in ("/app/groups", "/app/groups/1"):
        page.goto(site + path)
        expect(page.get_by_role("heading", name="Страница не найдена")).to_be_visible()
        if width < 768:
            click(page, "Меню")
        expect(page.get_by_role("link", name="Группы")).to_have_count(0)
    assert not requested

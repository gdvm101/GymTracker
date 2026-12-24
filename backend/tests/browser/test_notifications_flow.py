from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from playwright.sync_api import expect

from app.core.config import get_settings
from tests.browser.helpers import authenticate
from tests.browser.test_achievements_flow import award_rows
from tests.browser.test_charts_flow import workout
from tests.browser.test_friends_flow import click, create_person, region, search
from tests.browser.test_measurements_flow import navigate
from tests.browser.test_statistics_flow import record_workout


def rows(page):
    return page.get_by_role("table", name="Последние события").locator("tbody tr")


@pytest.mark.parametrize("site", ["notifications,achievements,friends"], indirect=True)
def test_at27_refresh_open_both_events_and_revisit_processed_request(site, screen):
    page, width = screen
    page.goto(site + "/app/notifications")
    expect(page).to_have_url(site + "/login")
    create_person(page, site, "first", "Анна П.")
    page.goto(site + "/app")
    navigate(page, width, "Уведомления")
    expect(page.get_by_text("Уведомлений пока нет.")).to_be_visible()
    navigate(page, width, "Главная")
    record_workout(page, "2026-10-09", "Занятие", [(6, 32)])
    navigate(page, width, "Уведомления")
    expect(rows(page)).to_have_count(1)
    expect(rows(page)).to_contain_text("Первая тренировка")
    with page.context.browser.new_context(viewport={"width": width, "height": 844}) as other:
        sender = other.new_page()
        create_person(sender, site, "second", "Борис С.")
        sender.goto(site + "/app/friends")
        click(search(sender, "Анна"), "Добавить в друзья")
        expect(sender.get_by_text("Запрос в друзья отправлен.")).to_be_visible()
        click(page, "Обновить")
        expect(rows(page).locator("td:nth-child(2)")).to_have_text(["Запрос в друзья", "Первая тренировка"])
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        events = page.request.get(site + "/api/v1/notifications").json()
        stamp = events[0]["created_at"]
        local = datetime.fromisoformat(stamp).astimezone(ZoneInfo(get_settings().app_tz))
        expect(rows(page).first.locator("time")).to_have_attribute("datetime", stamp)
        expect(rows(page).first.locator("time")).to_contain_text(local.strftime("%H:%M"))
        navigate(sender, width, "Уведомления")
        expect(sender.get_by_text("Уведомлений пока нет.")).to_be_visible()

        page.get_by_role("link", name="Открыть достижение").click()
        expect(award_rows(page)).to_contain_text("Первая тренировка")
        heading = page.get_by_role("heading", name="Мои достижения")
        expect(heading).to_be_focused()
        expect(heading).to_be_in_viewport()
        page.go_back()
        expect(rows(page)).to_have_count(2)
        link = page.get_by_role("link", name="Перейти к запросам в друзья")
        link.focus()
        page.keyboard.press("Enter")
        incoming = region(page, "Входящие запросы")
        expect(incoming).to_contain_text("Борис С.")
        expect(incoming.get_by_role("heading")).to_be_focused()
        expect(incoming.get_by_role("heading")).to_be_in_viewport()
        click(incoming, "Принять")
        expect(incoming).to_contain_text("Входящих запросов нет.")
        navigate(page, width, "Уведомления")
        expect(rows(page)).to_have_count(2)
        link.click()
        expect(incoming).to_contain_text("Входящих запросов нет.")
        expect(region(page, "Мои друзья")).to_contain_text("Борис С.")


@pytest.mark.parametrize("site,source", [
    ("achievements,notifications", "achievements"), ("notifications,friends", "friends"),
], indirect=["site"])
def test_single_source_retry_and_refresh(site, source, screen):
    page, _ = screen
    headers = authenticate(page, site)
    if source == "achievements":
        workout(page, site, headers, "2026-10-09", [(8, 30)])
    else:
        with page.context.browser.new_context() as other:
            sender = other.new_page()
            auth = authenticate(sender, site, "sender@example.test")
            owner_id = page.request.get(site + "/api/v1/users/me").json()["id"]
            invite = sender.request.post(site + "/api/v1/friends/requests", headers=auth,
                                         data={"recipient_id": owner_id})
            assert invite.status == 201
    url = site + "/api/v1/notifications"
    page.route(url, lambda route: route.abort())
    page.goto(site + "/app/notifications")
    expect(page.get_by_role("alert")).to_be_visible()
    expect(page.get_by_text("Уведомлений пока нет.")).to_have_count(0)
    page.unroute(url)
    click(page, "Повторить")
    expect(rows(page)).to_have_count(1)
    expected = "Первая тренировка" if source == "achievements" else "Запрос в друзья"
    expect(rows(page)).to_contain_text(expected)
    with page.expect_response(url):
        click(page, "Обновить")
    expect(rows(page)).to_have_count(1)
    expect(rows(page)).to_contain_text(expected)


@pytest.mark.parametrize("site", ["notifications", "friends,achievements"], indirect=True)
def test_inactive_notifications_are_hidden_and_not_loaded(site, screen):
    page, _ = screen
    authenticate(page, site)
    requests = []
    page.on("request", lambda req: requests.append(req.url) if "/api/v1/notifications" in req.url else None)
    page.goto(site + "/app/notifications")
    expect(page.get_by_role("heading", name="Страница не найдена")).to_be_visible()
    expect(page.locator('a[href="/app/notifications"]')).to_have_count(0)
    assert requests == []

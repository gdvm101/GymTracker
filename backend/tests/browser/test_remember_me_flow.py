from datetime import datetime, timedelta, timezone

import pytest
from playwright.sync_api import expect
from sqlalchemy import update

from app.core.security import COOKIE_NAME
from app.db.models import AuthSession
from tests.integration.test_access import ACCOUNT, BASE


def start_login(page, site):
    response = page.request.post(site + BASE + "/auth/register", headers={"Origin": site}, data=ACCOUNT)
    assert response.status == 201
    page.goto(site + "/login")
    page.get_by_label("Электронная почта").fill(ACCOUNT["email"])
    page.get_by_label("Пароль", exact=True).fill(ACCOUNT["password"])
    return page.get_by_role("checkbox", name="Запомнить меня")


def submit_login(page, site):
    with page.expect_request(site + BASE + "/auth/login") as submitted:
        page.get_by_label("Пароль", exact=True).press("Enter")
    expect(page).to_have_url(site + "/app")
    expect(page.get_by_role("heading", name="Главная", exact=True)).to_be_visible()
    return submitted.value.post_data_json


@pytest.mark.parametrize("site", ["remember_me"], indirect=True)
@pytest.mark.parametrize("remember", [True, False], ids=["persistent", "session"])
def test_at04_restart_browser_with_same_profile(site, browser_config, tmp_path, remember):
    engine, width, options = browser_config

    def open_browser():
        return engine.launch_persistent_context(tmp_path / "profile", viewport={"width": width, "height": 844}, **options)

    with open_browser() as browser:
        page = browser.new_page()
        checkbox = start_login(page, site)
        expect(checkbox).not_to_be_checked()
        checkbox.check()
        if not remember:
            checkbox.uncheck()
        assert submit_login(page, site) == {**ACCOUNT, "remember_me": remember}
        cookie, = [c for c in browser.cookies(site) if c["name"] == COOKIE_NAME]
        assert cookie["httpOnly"] and cookie["sameSite"] == "Lax"
        assert (cookie["expires"] > 0) == remember

    # Start a new browser process with the same profile, without copying cookies or tabs.
    with open_browser() as browser:
        page = browser.new_page()
        page.goto(site + "/app")
        if remember:
            expect(page.get_by_role("heading", name="Главная", exact=True)).to_be_visible()
            assert page.request.get(site + BASE + "/users/me").json()["email"] == ACCOUNT["email"]
            page.get_by_role("button", name="Выйти").click()
            expect(page).to_have_url(site + "/")
            page.goto(site + "/app")
        expect(page).to_have_url(site + "/login")
        expect(page.get_by_role("checkbox", name="Запомнить меня")).not_to_be_checked()
        assert all(c["name"] != COOKIE_NAME for c in browser.cookies(site))


@pytest.mark.parametrize("site", ["remember_me"], indirect=True)
def test_login_retry_and_expired_saved_session(site, screen, db_engine):
    page, _ = screen
    page.goto(site + "/register")
    expect(page.get_by_role("heading", name="Регистрация", exact=True)).to_be_visible()
    expect(page.get_by_role("checkbox")).to_have_count(0)
    checkbox = start_login(page, site)
    checkbox.press("Space")
    password = page.get_by_label("Пароль", exact=True)
    password.fill("InvalidPassword")
    password.press("Enter")
    expect(page.get_by_role("alert")).to_contain_text("Неверный e-mail или пароль")
    expect(checkbox).to_be_checked()
    expect(page.get_by_label("Электронная почта")).to_have_value(ACCOUNT["email"])
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    password.fill(ACCOUNT["password"])
    assert submit_login(page, site)["remember_me"] is True
    with db_engine.begin() as conn:
        conn.execute(update(AuthSession).values(expires_at=datetime.now(timezone.utc) - timedelta(seconds=1)))
    page.reload()
    expect(page).to_have_url(site + "/login")
    expect(page.get_by_role("status")).to_contain_text("Срок сеанса истёк")
    expect(checkbox).not_to_be_checked()


@pytest.mark.parametrize("site", ["", "history_filters,remember_me_extra"], indirect=True)
def test_disabled_feature_keeps_original_login(site, screen):
    page, _ = screen
    expect(start_login(page, site)).to_have_count(0)
    assert submit_login(page, site) == ACCOUNT
    cookie, = [c for c in page.context.cookies(site) if c["name"] == COOKIE_NAME]
    assert cookie["expires"] == -1

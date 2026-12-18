import os

import pytest
from playwright.sync_api import expect, sync_playwright


@pytest.mark.parametrize("site", ["remember_me"], indirect=True)
@pytest.mark.parametrize("browser,width", [
    ("chromium", 1280), ("chromium", 390), ("firefox", 1280), ("firefox", 390),
], ids=["chromium-wide", "chromium-mobile", "firefox-wide", "firefox-mobile"])
def test_at04_remember_login_until_logout(site, browser, width, tmp_path):
    """Перезапустить браузер с тем же профилем до и после явного выхода."""
    with sync_playwright() as pw:
        def reopen():
            options = {"viewport": {"width": width, "height": 844}}
            if browser == "chromium":
                options.update(executable_path=os.environ.get("GYMTRACKER_CHROMIUM"),
                               args=["--disable-dev-shm-usage", "--disable-gpu", "--no-proxy-server"])
            else:
                options.update(firefox_user_prefs={"network.proxy.type": 0, "browser.startup.page": 0})
            return getattr(pw, browser).launch_persistent_context(str(tmp_path / "profile"), **options)

        credentials = {"email": "return@example.test", "password": "SessionExample"}
        with reopen() as first:
            response = first.request.post(site + "/api/v1/auth/register", headers={"Origin": site}, data=credentials)
            assert response.status == 201
            page = first.new_page()
            page.goto(site + "/login")
            page.get_by_label("Электронная почта").fill(credentials["email"])
            page.get_by_label("Пароль", exact=True).fill(credentials["password"])
            page.get_by_label("Запомнить меня").check()
            page.get_by_role("button", name="Войти", exact=True).click()
            expect(page).to_have_url(site + "/app")
        with reopen() as second:
            page = second.new_page()
            page.goto(site + "/app")
            page.get_by_role("button", name="Выйти", exact=True).click(timeout=10000)
            expect(page.get_by_role("button", name="Выйти", exact=True)).to_have_count(0)
        with reopen() as third:
            page = third.new_page()
            page.goto(site + "/app")
            expect(page.get_by_label("Пароль", exact=True)).to_be_visible()

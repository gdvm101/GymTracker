import pytest
from playwright.sync_api import expect
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.db.models import User
from app.tools.grant_admin import grant_admin
from tests.browser.helpers import authenticate
from tests.browser.test_friends_flow import click
from tests.browser.test_measurements_flow import navigate
from tests.browser.test_privacy_flow import M7


M8 = M7 + ",privacy"
ADMIN = "coach@example.test"
ATHLETE = "athlete@example.test"
USERS = "/api/v1/admin/users"


def sign_in_admin(page, site, db_engine):
    authenticate(page, site, ADMIN)
    with Session(db_engine) as db, db.begin():
        assert grant_admin(db, ADMIN)
    login = page.request.post(site + "/api/v1/auth/login", headers={"Origin": site},
                              data={"email": ADMIN, "password": "ProgramExample"})
    assert login.status == 200 and login.json()["role"] == "admin"


def account_row(page, email):
    return page.get_by_role("table", name="Пользователи").get_by_role("row").filter(has_text=email)


def login_athlete(page):
    page.get_by_label("Электронная почта").fill(ATHLETE)
    page.get_by_label("Пароль", exact=True).fill("ProgramExample")
    click(page, "Войти")


@pytest.mark.parametrize("site", ["admin"], indirect=True)
def test_admin_creates_regular_account_without_switching_session(site, screen, db_engine):
    page, width = screen
    sign_in_admin(page, site, db_engine)
    page.goto(site + "/app/admin")
    click(page, "Добавить пользователя")
    page.get_by_label("Электронная почта").fill(ADMIN)
    page.get_by_label("Пароль", exact=True).fill("ProgramExample")
    page.get_by_label("Подтверждение пароля").fill("ProgramExample")
    click(page, "Создать аккаунт")
    expect(page.get_by_role("alert")).to_have_text("Этот e-mail уже зарегистрирован.")
    page.get_by_label("Электронная почта").fill(ATHLETE)
    click(page, "Создать аккаунт")
    expect(account_row(page, ATHLETE)).to_contain_text("Пользователь")
    expect(account_row(page, ADMIN)).to_contain_text("Ваш аккаунт")
    assert page.request.get(site + "/api/v1/users/me").json()["email"] == ADMIN
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("site", ["admin"], indirect=True)
def test_at22_admin_and_athlete_in_separate_sessions(site, screen, db_engine):
    admin, width = screen
    sign_in_admin(admin, site, db_engine)
    with admin.context.browser.new_context(viewport={"width": width, "height": 844}) as other:
        athlete = other.new_page()
        athlete.goto(site + "/app/admin")
        expect(athlete).to_have_url(site + "/login")
        authenticate(athlete, site)
        requests = []
        athlete.on("request", lambda r: requests.append(r.url) if USERS in r.url else None)
        for path in ["/app/admin", "/app/%61dmin"]:
            athlete.goto(site + path)
            expect(athlete.get_by_role("heading", name="Нет доступа")).to_be_visible()
            expect(athlete.get_by_role("table")).to_have_count(0)
        athlete.get_by_role("link", name="На главную").click()
        expect(athlete.get_by_role("link", name="Администратор", include_hidden=True)).to_have_count(0)
        assert requests == []
        expect(athlete).to_have_url(site + "/app")

        calls = []
        admin.on("request", lambda r: calls.append(r.method) if USERS in r.url else None)
        admin.goto(site + "/app")
        navigate(admin, width, "Администратор")
        expect(admin).to_have_url(site + "/app/admin")
        expect(admin.get_by_role("button", name="Открыть список")).to_be_visible()
        assert calls == []
        click(admin, "Открыть список")
        own, row = account_row(admin, ADMIN), account_row(admin, ATHLETE)
        expect(own).to_contain_text("Ваш аккаунт")
        expect(own.get_by_role("button")).to_have_count(0)
        expect(row).to_contain_text("Активен")
        click(row, "Заблокировать")
        dialog = admin.get_by_role("dialog")
        expect(dialog).to_contain_text(ATHLETE)
        click(dialog, "Отмена")
        expect(dialog).to_have_count(0)
        assert calls == ["GET"]
        click(row, "Заблокировать")
        click(dialog, "Заблокировать")
        expect(row).to_contain_text("Заблокирован")
        expect(admin.get_by_role("status")).to_contain_text(ATHLETE + " заблокирован")
        navigate(athlete, width, "История")
        expect(athlete).to_have_url(site + "/login")
        login_athlete(athlete)
        expect(athlete.get_by_role("alert")).to_have_text("Аккаунт заблокирован.")
        click(row, "Разблокировать")
        expect(dialog).to_contain_text(ATHLETE)
        click(dialog, "Разблокировать")
        expect(row).to_contain_text("Активен")
        expect(admin.get_by_role("status")).to_contain_text(ATHLETE + " разблокирован")
        assert calls == ["GET", "PATCH", "PATCH"]
        assert athlete.request.get(site + "/api/v1/users/me").status == 401
        login_athlete(athlete)
        expect(athlete).to_have_url(site + "/app")
        assert admin.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("site", [M8 + ", admin"], indirect=True)
def test_retry_list_lost_receipt_and_role_change(site, screen, db_engine):
    admin, width = screen
    sign_in_admin(admin, site, db_engine)
    long_email = "a" * 64 + "@example.test"
    with admin.context.browser.new_context() as other:
        authenticate(other.new_page(), site, long_email)
    admin.goto(site + "/app/admin")
    admin.set_viewport_size({"width": 320, "height": 844})
    heading = admin.get_by_role("heading", name="Администрирование", exact=True)
    expect(heading).to_be_visible()
    assert heading.evaluate("h => h.clientHeight <= parseFloat(getComputedStyle(h).lineHeight) + 1")
    admin.set_viewport_size({"width": width, "height": 844})
    admin.route(site + USERS, lambda route: route.abort())
    click(admin, "Открыть список")
    expect(admin.get_by_role("alert")).to_be_visible()
    admin.unroute(site + USERS)
    click(admin, "Повторить")
    row = account_row(admin, long_email)
    click(row, "Заблокировать")
    dialog = admin.get_by_role("dialog")
    expect(dialog).to_contain_text(long_email)
    assert dialog.evaluate("node => node.scrollWidth <= node.clientWidth")
    admin.keyboard.press("Escape")
    expect(dialog).to_have_count(0)
    writes = []

    def lose_response(route):
        writes.append(route.fetch().status)
        route.abort()

    admin.route(site + USERS + "/*/status", lose_response)
    click(row, "Заблокировать")
    click(dialog, "Заблокировать")
    expect(row).to_contain_text("Заблокирован")
    expect(admin.get_by_role("status")).to_contain_text(long_email)
    assert writes == [200]
    assert admin.evaluate("document.documentElement.scrollWidth <= innerWidth")
    with db_engine.begin() as conn:
        conn.execute(update(User).where(User.email == ADMIN).values(role="user"))
    click(admin, "Обновить список")
    expect(admin.get_by_role("heading", name="Нет доступа")).to_be_visible()
    expect(admin.get_by_text(long_email, exact=True)).to_have_count(0)


@pytest.mark.parametrize("site", ["", M8], indirect=True, ids=["H", "M8"])
def test_admin_panel_disabled_even_for_server_admin(site, screen, db_engine):
    page, _ = screen
    sign_in_admin(page, site, db_engine)
    page.goto(site + "/app/admin")
    expect(page.get_by_role("heading", name="Страница не найдена")).to_be_visible()
    expect(page.locator("a[href='/app/admin']")).to_have_count(0)
    assert page.request.get(site + USERS).status == 404

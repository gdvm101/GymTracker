from datetime import datetime, timedelta, timezone

from playwright.sync_api import expect
from sqlalchemy import update

from app.db.models import AuthSession


def test_access_and_profile(site, screen):
    """AT-01, AT-02, AT-05 and the available navigation checks of AT-03/28/29."""
    page, width = screen
    faults = []
    page.on("pageerror", lambda error: faults.append(str(error)))
    email = "athlete@example.test"
    password = "GymExample"
    page.goto(site + "/app/workouts/new")
    expect(page).to_have_url(site + "/login")
    logo = page.get_by_role("link", name="GymTracker, главная")
    logo.click()
    page.get_by_role("link", name="Создать аккаунт").click()
    expect(page.get_by_role("heading", name="Регистрация", exact=True)).to_be_visible()
    address = page.get_by_label("Электронная почта")
    secret = page.get_by_label("Пароль", exact=True)
    confirmation = page.get_by_label("Подтверждение пароля")
    submit = page.get_by_role("button", name="Создать аккаунт")
    address.fill("wrong")
    secret.fill("1234567")
    confirmation.fill("1234567")
    submit.click()
    expect(address).to_have_attribute("aria-invalid", "true")
    expect(secret).to_have_attribute("aria-invalid", "true")
    address.fill(email)
    secret.fill(password)
    submit.click()
    expect(confirmation).to_have_attribute("aria-invalid", "true")
    confirmation.fill(password)
    submit.click()
    expect(page).to_have_url(site + "/login")
    expect(page.get_by_role("status")).to_contain_text("Аккаунт создан")
    page.get_by_role("link", name="Зарегистрироваться").click()
    expect(page.get_by_role("heading", name="Регистрация", exact=True)).to_be_visible()
    address.fill(email)
    secret.fill(password)
    confirmation.fill(password)
    submit.click()
    expect(page.get_by_role("alert")).to_contain_text("уже зарегистрирован")
    page.get_by_role("navigation", name="Вход и регистрация").get_by_role("link", name="Войти").click()
    expect(page.get_by_role("heading", name="Вход в GymTracker")).to_be_visible()
    address.fill(email)
    secret.fill("incorrect")
    login = page.get_by_role("button", name="Войти", exact=True)
    login.click()
    expect(page.get_by_role("alert")).to_contain_text("Неверный e-mail или пароль")
    expect(address).to_have_value(email)
    expect(secret).to_have_attribute("type", "password")
    secret.fill(password)
    secret.press("Enter")
    expect(page).to_have_url(site + "/app")
    expect(page.get_by_text("Тренировок пока нет", exact=True)).to_be_visible()
    expect(page.get_by_role("link", name="Открыть профиль")).to_be_visible()
    if width < 768:
        toggle = page.get_by_role("button", name="Меню")
        toggle.click()
        expect(toggle).to_have_attribute("aria-expanded", "true")
        page.keyboard.press("Escape")
        expect(toggle).to_be_focused()
        toggle.click()
    nav = page.get_by_role("navigation", name="Личный кабинет")
    nav.get_by_role("link", name="Профиль").click()
    expect(page).to_have_url(site + "/app/profile")
    if width < 768:
        expect(toggle).to_have_attribute("aria-expanded", "false")
    name = page.get_by_label("Имя", exact=True)
    height = page.get_by_label("Рост, см")
    weight = page.get_by_label("Масса тела, кг")
    goal = page.get_by_label("Цель тренировок")
    save = page.get_by_role("button", name="Сохранить изменения")
    name.fill("Александр")
    height.fill("180")
    weight.fill("70,5")
    goal.fill("Набор массы")
    save.click()
    expect(page.get_by_role("status")).to_have_text("Изменения сохранены.")
    page.reload()
    expect(name).to_have_value("Александр")
    expect(height).to_have_value("180")
    expect(weight).to_have_value("70,5")
    expect(goal).to_have_value("Набор массы")
    height.fill("0")
    save.click()
    expect(height).to_have_attribute("aria-invalid", "true")
    height.fill("180")
    weight.fill("-1")
    save.click()
    expect(weight).to_have_attribute("aria-invalid", "true")
    logo.click()
    dialog = page.get_by_role("dialog", name="Уйти без сохранения?")
    expect(dialog).to_be_visible()
    dialog.get_by_role("button", name="Остаться").click()
    expect(weight).to_have_value("-1")
    logo.click()
    dialog.get_by_role("button", name="Уйти").click()
    expect(page).to_have_url(site + "/app")
    page.get_by_role("link", name="Открыть профиль").click()
    expect(weight).to_have_value("70,5")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")

    # A failed session check offers a read retry. A failed logout keeps the session until confirmed.
    page.route("**/api/v1/users/me", lambda route: route.abort())
    page.reload()
    expect(page.get_by_role("heading", name="Не удалось проверить сеанс")).to_be_visible()
    page.unroute("**/api/v1/users/me")
    page.get_by_role("button", name="Повторить", exact=True).click()
    expect(weight).to_have_value("70,5")
    page.route("**/api/v1/auth/logout", lambda route: route.abort())
    page.get_by_role("button", name="Выйти").click()
    expect(page.get_by_role("button", name="Повторить выход")).to_be_visible()
    expect(name).to_have_value("Александр")
    page.unroute("**/api/v1/auth/logout")
    page.get_by_role("button", name="Повторить выход").click()
    expect(page).to_have_url(site + "/")
    for path in ["/app/profile", "/app/workouts/new", "/app/workouts"]:
        page.goto(site + path)
        expect(page).to_have_url(site + "/login")
    assert not faults, faults


def test_shared_tabs_logout_and_expired_profile(site, screen, db_engine):
    page, _ = screen
    origin = {"Origin": site}
    data = {"email": "two-tabs@example.test", "password": "TabsExample"}
    api = page.context.request
    assert api.post(site + "/api/v1/auth/register", data=data, headers=origin).status == 201
    assert api.post(site + "/api/v1/auth/login", data=data, headers=origin).status == 200
    page.goto(site + "/app/profile")
    another = page.context.new_page()
    another.goto(site + "/app")
    expect(another.get_by_text("Тренировок пока нет", exact=True)).to_be_visible()
    name = page.get_by_label("Имя", exact=True)
    name.fill("Черновик")
    page.get_by_role("button", name="Выйти").click()
    dialog = page.get_by_role("dialog")
    dialog.get_by_role("button", name="Остаться").click()
    expect(name).to_have_value("Черновик")
    page.get_by_role("button", name="Выйти").click()
    dialog.get_by_role("button", name="Уйти").click()
    expect(page).to_have_url(site + "/")
    expect(another).to_have_url(site + "/login")
    another.close()

    assert api.post(site + "/api/v1/auth/login", data=data, headers=origin).status == 200
    page.goto(site + "/app")
    expect(page.get_by_text("Тренировок пока нет", exact=True)).to_be_visible()
    with db_engine.begin() as conn:
        conn.execute(update(AuthSession).where(AuthSession.revoked_at.is_(None))
                     .values(expires_at=datetime.now(timezone.utc) - timedelta(seconds=1)))
    page.get_by_role("link", name="Открыть профиль").click()
    expect(page).to_have_url(site + "/login")
    expect(page.get_by_role("status")).to_contain_text("Срок сеанса истёк")

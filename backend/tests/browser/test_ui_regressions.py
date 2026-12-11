"""Граничные сценарии интерфейса GymTracker H. Нужен изолированный стенд tests/browser."""
from playwright.sync_api import expect

from tests.browser.helpers import authenticate


def test_gt001_program_title_fits_viewport(site, screen):
    """H-QA-01. Открытая программа с допустимым названием помещается в окно."""
    page, width = screen
    headers = authenticate(page, site)
    title = "Ж" * 120
    response = page.context.request.post(site + "/api/v1/programs", headers=headers,
                                         data={"name": title, "exercises": []})
    assert response.status == 201
    page.goto(f"{site}/app/programs/{response.json()['id']}")
    expect(page.get_by_role("heading", name=title, exact=True)).to_be_visible()
    document_width = page.evaluate("document.documentElement.scrollWidth")
    viewport = page.evaluate("document.documentElement.clientWidth")
    assert document_width <= viewport, f"scrollWidth={document_width}, clientWidth={viewport}, viewport={width}"


def test_gt002_login_error_focus(site, screen):
    """H-QA-02. Ошибочный пароль можно исправить сразу с клавиатуры."""
    page, _ = screen
    email = "keyboard@example.test"
    created = page.context.request.post(site + "/api/v1/auth/register", headers={"Origin": site},
                                        data={"email": email, "password": "CorrectExample"})
    assert created.status == 201
    page.goto(site + "/login")
    page.get_by_label("Электронная почта").fill(email)
    password = page.get_by_label("Пароль", exact=True)
    password.fill("WrongExample")
    password.press("Enter")
    expect(page.get_by_role("alert")).to_contain_text("Неверный e-mail или пароль")
    expect(password).to_be_enabled()
    active = page.evaluate("document.activeElement.name || document.activeElement.tagName")
    assert active == 'password', f"activeElement={active}; expected=password"
    password.fill("CorrectExample")
    password.press("Enter")
    expect(page).to_have_url(site + "/app")

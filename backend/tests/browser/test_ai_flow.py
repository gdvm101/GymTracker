import pytest
from playwright.sync_api import expect

from tests.browser.helpers import authenticate
from tests.browser.test_charts_flow import workout
from tests.browser.test_friends_flow import click, region
from tests.browser.test_measurements_flow import navigate
from tests.browser.test_statistics_flow import record_workout
from tests.browser.test_workout_flow import history_rows, set_rows


@pytest.mark.parametrize("ai_enabled", [True])
def test_at25_three_modes_text_only_and_unchanged_diary(site, screen, ai_enabled):
    page, width = screen
    page.goto(site + "/app/assistant")
    expect(page).to_have_url(site + "/login")
    headers = authenticate(page, site)
    workout(page, site, headers, "2026-10-09", [(8, 32)])
    workout(page, site, headers, "2026-10-10", [(6, 34)])
    posts = []
    page.on("request", lambda req: posts.append(req.post_data_json) if req.url.endswith("/ai/answer") else None)
    page.goto(site + "/app")
    navigate(page, width, "AI-помощник")
    expect(page).to_have_url(site + "/app/assistant")
    mode = page.get_by_label("Режим")
    result = region(page, "Ответ помощника")
    note = result.get_by_text("Ответ носит информационный характер. По медицинским вопросам обратитесь к врачу.")
    question = page.get_by_label("Вопрос", exact=True)
    question.fill("  ")
    click(page, "Отправить")
    expect(question).to_be_focused()
    expect(page.get_by_role("alert")).to_contain_text("1000")
    question.fill(" Каким был мой прогресс? ")
    click(page, "Отправить")
    expect(page.locator(".ai-form button")).to_be_disabled()
    expect(result).to_contain_text("<b>Обычный текст</b>")
    expect(result.locator("b")).to_have_count(0)
    expect(note).to_be_visible()

    mode.select_option(label="Анализ истории")
    expect(question).to_have_count(0)
    expect(result).not_to_contain_text("Обычный текст")
    page.get_by_label("Период истории").select_option(label="Свой период")
    page.get_by_label("Дата начала").fill("2026-10-09")
    page.get_by_label("Дата окончания").fill("2026-10-08")
    click(page, "Отправить")
    expect(page.get_by_label("Дата окончания")).to_be_focused()
    page.get_by_label("Дата окончания").fill("2026-10-10")
    click(page, "Отправить")
    expect(result).to_contain_text("Тренировок за период — 2.")
    expect(note).to_be_visible()

    mode.select_option(label="Пример тренировки")
    expect(page.get_by_label("Период истории")).to_have_count(0)
    page.get_by_label("Цель").fill(" Сила ")
    page.get_by_label("Длительность, мин").fill("181")
    page.get_by_label("Оборудование").fill("Гантели")
    click(page, "Отправить")
    expect(page.get_by_role("alert")).to_contain_text("180")
    page.get_by_label("Длительность, мин").fill("45")
    click(page, "Отправить")
    expect(result).to_contain_text("Сила, 45 мин. Оборудование — Гантели.")
    expect(note).to_be_visible()
    assert posts == [
        {"mode": "text", "text": "Каким был мой прогресс?"},
        {"mode": "history", "date_from": "2026-10-09", "date_to": "2026-10-10"},
        {"mode": "sample", "goal": "Сила", "duration_min": 45, "equipment": "Гантели"},
    ]
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    navigate(page, width, "История")
    expect(history_rows(page).locator("time")).to_have_text(["10.10.2026", "09.10.2026"])
    assert page.request.get(site + "/api/v1/programs").json() == []


@pytest.mark.parametrize("ai_enabled", [False, True], ids=["off", "timeout"])
def test_at26_diary_works_without_provider(site, screen, ai_enabled):
    page, width = screen
    authenticate(page, site)
    page.goto(site + "/app")
    expect(page.get_by_role("heading", name="Главная", exact=True)).to_be_visible()
    if ai_enabled:
        navigate(page, width, "AI-помощник")
        page.get_by_label("Вопрос", exact=True).fill("Тайм-аут")
        click(page, "Отправить")
        expect(page.get_by_role("alert")).to_contain_text("AI-помощник временно недоступен")
        expect(page.get_by_label("Вопрос", exact=True)).to_have_value("Тайм-аут")
        expect(page.get_by_role("button", name="Отправить")).to_be_enabled()
        navigate(page, width, "Главная")
    else:
        expect(page.locator('a[href="/app/assistant"]')).to_have_count(0)
    record_workout(page, "2026-10-10", "Занятие", [(6, 34)])
    click(page, "Открыть тренировку")
    expect(set_rows(page).get_by_role("cell")).to_have_text(["1", "6", "34"])

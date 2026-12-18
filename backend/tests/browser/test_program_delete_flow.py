import pytest
from playwright.sync_api import expect

from tests.browser.helpers import authenticate
from tests.browser.test_friends_flow import click
from tests.browser.test_measurements_flow import navigate
from tests.browser.test_workout_flow import history_rows, set_rows
from tests.integration.test_programs import item
from tests.integration.test_workouts import activity, attempt, session_body


@pytest.mark.parametrize("site", ["program_delete"], indirect=True)
def test_at10_cancel_delete_and_read_both_workouts(site, screen):
    page, width = screen
    headers = authenticate(page, site)
    api = page.context.request
    base = site + "/api/v1"
    plan = api.post(base + "/programs", headers=headers, data={"name": "План спины", "exercises": [item()]})
    assert plan.status == 201
    url = base + "/programs/" + str(plan.json()["id"])
    for day, weight in [("09", 32), ("10", 34)]:
        entry = activity(sets=[attempt(1, 10, 30), attempt(2, 8, weight)])
        body = session_body("2026-10-" + day, entries=[entry])
        assert api.post(base + "/workouts", headers=headers, data=body).status == 201

    calls = []
    page.on("request", lambda r: calls.append(r.url) if r.method == "DELETE" else None)
    page.goto(site + "/app/programs")
    row = page.get_by_role("radio", name="План спины")
    button = page.get_by_role("button", name="Удалить", exact=True)
    expect(button).to_be_disabled()
    expect(page.get_by_text("Сохранённые тренировки остаются в истории после удаления программы.")).to_be_visible()
    row.check()
    dialog = page.get_by_role("dialog", name="Удалить программу?")
    button.click()
    expect(dialog).to_contain_text("План спины")
    expect(dialog).to_contain_text("тренировки и подходы сохранятся")
    expect(dialog.get_by_role("button", name="Отмена")).to_be_focused()
    click(dialog, "Отмена")
    expect(row).to_be_checked()
    button.click()
    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)
    expect(row).to_be_checked()
    assert not calls and api.get(url).status == 200

    button.click()
    with page.expect_response(lambda r: r.url == url and r.request.method == "DELETE") as reply:
        dialog.get_by_role("button", name="Удалить", exact=True).evaluate("btn => { btn.click(); btn.click(); }")
    assert reply.value.status == 204 and calls == [url]
    expect(page.get_by_text("Программа «План спины» удалена.")).to_be_visible()
    expect(row).to_have_count(0)
    page.reload()
    expect(page.get_by_text("У вас пока нет программ.", exact=False)).to_be_visible()
    assert api.get(url).status == 404

    navigate(page, width, "История")
    rows = history_rows(page)
    expect(rows).to_have_count(2)
    for index, (day, weight) in enumerate([("10", "34"), ("09", "32")]):
        rows.nth(index).get_by_role("radio").check()
        click(page, "Открыть тренировку")
        expect(page.get_by_role("heading", name=f"Тренировка {day}.10.2026")).to_be_visible()
        sets = set_rows(page)
        expect(sets).to_have_count(2)
        assert [r.get_by_role("cell").all_text_contents() for r in sets.all()] == [
            ["1", "10", "30"], ["2", "8", weight]]
        page.get_by_role("link", name="Вернуться к истории").click()
    expect(rows).to_have_count(2)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("site", ["program_delete,exercise_search,exercise_details"], indirect=True)
def test_lost_delete_receipt_and_stale_list(site, screen):
    page, _ = screen
    headers = authenticate(page, site)
    address = site + "/api/v1/programs"
    other = page.request.post(address, headers=headers, data={"name": "План"}).json()
    page.goto(site + "/app/programs/new")
    page.get_by_label("Название программы").fill("План")
    click(page, "Сохранить")
    expect(page.get_by_text("Программа сохранена.")).to_be_visible()
    choices = page.get_by_role("radio", name="План", exact=True)
    expect(choices.first).to_be_checked()
    current = page.request.get(address).json()[0]["id"]
    assert current != other["id"]
    received = []

    def lost(route):
        received.append(route.request.method)
        if len(received) == 2:
            assert route.fetch().status == 204
        route.abort()

    def confirm():
        click(page, "Удалить")
        click(page.get_by_role("dialog"), "Удалить")

    page.route(f"{address}/{current}", lost)
    confirm()
    expect(page.get_by_role("alert")).to_contain_text("осталась в списке")
    expect(choices).to_have_count(2)
    expect(page.get_by_text("Программа сохранена.")).to_have_count(0)
    assert received == ["DELETE"]
    choices.first.check()
    confirm()
    expect(page.get_by_text("Программы «План» уже нет в списке.")).to_be_visible()
    expect(choices).to_have_count(1)
    assert received == ["DELETE", "DELETE"]
    assert page.request.delete(f"{address}/{other['id']}", headers=headers).status == 204
    choices.check()
    confirm()
    expect(page.get_by_text("У вас пока нет программ.", exact=False)).to_be_visible()
    expect(page.get_by_text("Программы «План» уже нет в списке.")).to_be_visible()

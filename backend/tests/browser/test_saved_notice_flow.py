import pytest
from playwright.sync_api import expect

from tests.browser.helpers import authenticate
from tests.browser.test_workout_flow import input_set, pick_exercise


def remove_and_reload(page, site, headers, resource, message, empty_text):
    notice = page.get_by_text(message, exact=True)
    expect(notice).to_be_visible()
    api = page.context.request
    url = site + "/api/v1/" + resource
    rows = api.get(url).json()
    item, = rows if resource == "programs" else rows["items"]
    assert api.delete(url + "/" + str(item["id"]), headers=headers).status == 204
    page.reload()
    expect(page.get_by_text(empty_text, exact=False)).to_be_visible()
    expect(notice).to_have_count(0, timeout=1000)


@pytest.mark.parametrize("site", ["program_delete"], indirect=True)
def test_gt003_deleted_program_has_no_saved_notice(site, screen):
    """После удаления программы другим запросом пустой список не подтверждает сохранение."""
    page, _ = screen
    headers = authenticate(page, site)
    page.goto(site + "/app/programs/new")
    page.get_by_label("Название программы").fill("Вечерний план")
    page.get_by_role("button", name="Сохранить", exact=True).click()
    remove_and_reload(page, site, headers, "programs", "Программа сохранена.", "У вас пока нет программ.")


@pytest.mark.parametrize("site", ["workout_delete"], indirect=True)
def test_gt004_deleted_workout_has_no_saved_notice(site, screen):
    """При повторном чтении пустой истории убрать подтверждение удалённой тренировки."""
    page, _ = screen
    headers = authenticate(page, site)
    page.goto(site + "/app/workouts/new")
    pick_exercise(page)
    input_set(page, 1, "10", "30")
    page.get_by_role("button", name="Сохранить тренировку", exact=True).click()
    remove_and_reload(page, site, headers, "workouts", "Тренировка сохранена.", "Тренировок пока нет.")

import pytest
from playwright.sync_api import expect

from tests.browser.helpers import authenticate
from tests.browser.test_charts_flow import workout
from tests.browser.test_history_filters_flow import set_dates
from tests.browser.test_statistics_flow import counter, stats_rows
from tests.browser.test_workout_flow import history_rows, input_set, set_rows


FEATURES = ("charts,volume,weight_history,records,achievements,profile_progress,friends,privacy,admin,"
            "exercise_search,exercise_details,program_delete,remember_me,history_filters,workout_edit,workout_delete")
pytestmark = pytest.mark.parametrize("site", [FEATURES], indirect=True, ids=["expanded"])


def test_at15_edit_and_delete_workout(site, screen):
    """Сохранить идентификатор при правке, пересчитать максимумы и подтвердить удаление."""
    page, _ = screen
    headers = authenticate(page, site)
    workout(page, site, headers, "2026-10-09", [(10, 30), (8, 30), (6, 32)])
    last = workout(page, site, headers, "2026-10-10", [(8, 34), (6, 34)])
    details = site + "/app/workouts/" + str(last)
    page.goto(details)
    page.get_by_role("link", name="Редактировать").click()
    input_set(page, 1, "8", "35")
    input_set(page, 2, "6", "35")
    page.get_by_role("button", name="Сохранить тренировку").click()
    expect(page).to_have_url(details)
    expect(set_rows(page)).to_have_count(2)
    expect(set_rows(page).nth(0)).to_contain_text("35")
    expect(set_rows(page).nth(1)).to_contain_text("35")
    page.goto(site + "/app/stats")
    page.get_by_label("Упражнение", exact=True).select_option(label="Жим гантелей")
    expect(stats_rows(page)).to_have_count(2)
    expect(stats_rows(page).nth(0)).to_contain_text("32")
    expect(stats_rows(page).nth(1)).to_contain_text("35")
    page.goto(details)
    delete = page.get_by_role("button", name="Удалить", exact=True)
    delete.click()
    dialog = page.get_by_role("dialog")
    dialog.get_by_role("button", name="Отмена").click()
    expect(set_rows(page)).to_have_count(2)
    delete.click()
    dialog.get_by_role("button", name="Удалить", exact=True).click()
    expect(history_rows(page)).to_have_count(1)
    page.goto(site + "/app/stats")
    page.get_by_label("Упражнение", exact=True).select_option(label="Жим гантелей")
    expect(counter(page)).to_have_text("1")
    expect(stats_rows(page)).to_have_count(1)
    expect(stats_rows(page)).to_contain_text("32")


def test_at16_combine_filters_and_clear_each(site, screen):
    """Проверить обе границы периода, пересечение с упражнением и сброс ограничений."""
    page, _ = screen
    headers = authenticate(page, site)
    workout(page, site, headers, "2026-10-09", [(10, 30)])
    workout(page, site, headers, "2026-10-10", [(8, 34)])
    workout(page, site, headers, "2026-10-11", [(8, 40)], exercise=11)
    page.goto(site + "/app/workouts")
    expect(history_rows(page)).to_have_count(3)
    set_dates(page, "2026-10-10", "2026-10-11")
    expect(history_rows(page)).to_have_count(2)
    selection = page.get_by_label("Упражнение", exact=True)
    selection.select_option(label="Жим гантелей")
    expect(history_rows(page)).to_have_count(1)
    expect(history_rows(page)).to_contain_text("10.10.2026")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    selection.select_option(label="Все упражнения")
    expect(history_rows(page)).to_have_count(2)
    set_dates(page, "2026-10-08", "2026-10-08")
    expect(page.get_by_text("По этим фильтрам тренировок нет.", exact=False)).to_be_visible()
    page.get_by_label("Период", exact=True).select_option(label="За всё время")
    expect(history_rows(page)).to_have_count(3)

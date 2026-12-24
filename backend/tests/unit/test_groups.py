from datetime import date

import pytest

from app.schemas.social import PublicUserDTO
from app.schemas.statistics import DateRangeDTO
from app.services import groups_service
from app.services.groups_service import rank_visible_members, ranking_period


def test_ut15_ranking_breaks_ties_by_user_id_and_assigns_consecutive_places():
    rows = [(PublicUserDTO(id=key, name="Алексей"), count) for key, count in [(11, 2), (9, 2), (8, 3)]]
    result = rank_visible_members(rows)
    assert [(row.place, row.user.id, row.workout_count) for row in result] == [(1, 8, 3), (2, 9, 2), (3, 11, 2)]
    assert rank_visible_members([]) == []


@pytest.mark.parametrize("day", [date(2026, 12, 28), date(2027, 1, 3)])
def test_week_crosses_year_and_preserves_partial_ranges(day, monkeypatch):
    monkeypatch.setattr(groups_service, "app_today", lambda: day)
    assert ranking_period(DateRangeDTO()) == DateRangeDTO(date_from="2026-12-28", date_to="2027-01-03")
    for period in (DateRangeDTO(date_from=day), DateRangeDTO(date_to=day)):
        assert ranking_period(period) == period

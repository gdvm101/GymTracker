from datetime import date
from decimal import Decimal
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from app.core.errors import DomainError
from app.core.config import get_settings
from app.main import create_app
from app.repositories.training import TrainingRepository
from app.schemas.auth import AuthContext
from app.schemas.statistics import DateRangeDTO
from app.services.statistics_service import StatisticsService


def test_ut09_calendar_ranges():
    day = date(2026, 10, 9)
    assert DateRangeDTO(date_from="2026-10-09", date_to="2026-10-09").model_dump() == {"date_from": day, "date_to": day}
    assert DateRangeDTO(date_from="2026-10-09").date_to is None
    assert DateRangeDTO(date_to="2026-10-09").date_from is None
    assert DateRangeDTO(date_from="2024-02-29").date_from == date(2024, 2, 29)


@pytest.mark.parametrize(("values", "field"), [
    ({"date_from": "2026-10-10", "date_to": "2026-10-09"}, "date_to"),
    ({"date_from": "2026-02-29"}, "date_from"), ({"date_to": "09.10.2026"}, "date_to"),
    ({"date_from": "2026-10-09T00:00:00Z"}, "date_from"), ({"date_to": 1791504000}, "date_to"),
])
def test_invalid_ranges_identify_the_field(values, field):
    with pytest.raises(ValidationError) as error:
        DateRangeDTO.model_validate(values)
    assert error.value.errors()[0]["loc"] == (field,)


def test_progress_uses_authenticated_owner_and_preserves_decimal():
    repo = Mock(spec=TrainingRepository)
    repo.existing_exercises.return_value = {10}
    repo.progress_rows.return_value = [{"workout_id": 6, "date": date(2026, 10, 9), "value": Decimal("12.55")}]
    period = DateRangeDTO(date_from="2026-10-09")
    point, = StatisticsService(repo).exercise_progress(AuthContext(7, 21, "user"), 10, period)
    repo.progress_rows.assert_called_once_with(7, 10, date(2026, 10, 9), None)
    assert point.value == Decimal("12.55")
    assert point.model_dump(mode="json") == {"workout_id": 6, "date": "2026-10-09", "value": 12.55}


def test_unknown_exercise_is_distinct_from_an_empty_history():
    repo = Mock(spec=TrainingRepository)
    repo.existing_exercises.return_value = set()
    with pytest.raises(DomainError) as error:
        StatisticsService(repo).exercise_progress(AuthContext(7, 21, "user"), 9000, DateRangeDTO())
    assert error.value.code == "NOT_FOUND"
    repo.progress_rows.assert_not_called()


def test_volume_forwards_owner_and_period_to_repository():
    repo = Mock(spec=TrainingRepository)
    repo.sum_volume.return_value = Decimal("37.65")
    period = DateRangeDTO(date_to="2026-10-10")
    result = StatisticsService(repo).training_volume(AuthContext(7, 21, "user"), period)
    repo.sum_volume.assert_called_once_with(7, None, date(2026, 10, 10))
    assert result.volume == Decimal("37.65") and result.unit == "kg_reps"


@pytest.mark.parametrize(("flags", "registered"), [
    ("", False), ("charts", False), ("volume_preview", False), (" charts, volume ", True), ("volume", True),
])
def test_volume_flag_controls_api_registration(monkeypatch, flags, registered):
    monkeypatch.setenv("FEATURES", flags)
    get_settings.cache_clear()
    paths = create_app().openapi()["paths"]
    assert ("/api/v1/stats/volume" in paths) is registered
    assert "/api/v1/stats/summary" in paths and "/api/v1/stats/exercises/{exercise_id}/progress" in paths

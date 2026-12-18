from decimal import Decimal
from unittest.mock import Mock

import pytest

from app.core.config import get_settings
from app.main import create_app
from app.repositories.training import TrainingRepository
from app.schemas.auth import AuthContext
from app.schemas.training import WorkoutCreateDTO
from app.services.statistics_service import StatisticsService, is_new_record


@pytest.mark.parametrize(("previous", "candidate", "expected"), [
    (32, 34, True), (34, 34, False), (34, 32, False), (None, 32, False),
    (0, Decimal("0.01"), True), (Decimal("34.01"), Decimal("34.010"), False),
])
def test_ut11_new_record_requires_a_previous_result_and_strict_improvement(previous, candidate, expected):
    assert is_new_record(previous, candidate) is expected


def test_only_attempted_exercises_are_compared_once_per_workout():
    repo = Mock(spec=TrainingRepository)
    repo.record_maxima.return_value = [{"exercise_id": 10, "exercise_name": "Жим", "max_weight": Decimal("31.99")}]
    workout = WorkoutCreateDTO.model_validate({"date": "2026-10-09", "exercises": [
        {"exercise_id": 10, "position": 1, "sets": [{"set_number": 1, "repetitions": 1, "weight": 32}]},
        {"exercise_id": 11, "position": 2, "sets": [{"set_number": 1, "repetitions": 0, "weight": 99}]},
        {"exercise_id": 10, "position": 3, "sets": [{"set_number": 1, "repetitions": 2, "weight": 31.99}]},
    ]})
    result, = StatisticsService(repo).find_new_records(AuthContext(7, 3, "user"), workout)
    repo.record_maxima.assert_called_once_with(7, {10})
    assert result.model_dump(mode="json") == {"exercise_id": 10, "exercise_name": "Жим", "max_weight": 32}


@pytest.mark.parametrize(("flags", "enabled"), [
    ("", False), ("charts,volume,weight_history", False), ("records_preview", False),
    ("records", True), (" charts, volume, records ", True),
])
def test_records_flag_controls_r26_and_only_the_r15_response(monkeypatch, flags, enabled):
    monkeypatch.setenv("FEATURES", flags)
    get_settings.cache_clear()
    spec = create_app().openapi()
    paths = spec["paths"]
    assert ("/api/v1/stats/records" in paths) is enabled
    create = paths["/api/v1/workouts"]["post"]["responses"]["201"]["content"]["application/json"]["schema"]["$ref"]
    get = paths["/api/v1/workouts/{workout_id}"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]["$ref"]
    schemas = spec["components"]["schemas"]
    assert ("new_records" in schemas[create.split("/")[-1]]["properties"]) is enabled
    assert "new_records" not in schemas[get.split("/")[-1]]["properties"]
    if enabled:
        assert schemas["RecordDTO"]["properties"]["max_weight"]["type"] == "number"

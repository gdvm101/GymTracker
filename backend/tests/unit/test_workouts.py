from decimal import Decimal
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from app.core.errors import DomainError
from app.repositories.training import TrainingRepository
from app.schemas.auth import AuthContext
from app.schemas.training import SetInput, WorkoutCreateDTO
from app.services.training_service import TrainingService


def test_ut07_workout_tree_and_order_numbers():
    entry = {"exercise_id": 10, "position": 1, "sets": [{"set_number": 1, "repetitions": 10, "weight": 30}]}
    def parse(items):
        return WorkoutCreateDTO.model_validate({"date": "2026-10-09", "exercises": items})

    assert parse([entry]).date.isoformat() == "2026-10-09"
    for items, at in [([], ("exercises",)), ([{**entry, "sets": []}], ("exercises", 0, "sets")),
                      ([entry, entry], ("exercises", 1, "position")),
                      ([{**entry, "sets": entry["sets"] * 2}], ("exercises", 0, "sets", 1, "set_number"))]:
        with pytest.raises(ValidationError) as exc:
            parse(items)
        assert exc.value.errors()[0]["loc"] == at


@pytest.mark.parametrize(("reps", "weight", "field"), [
    (0, 0, None), (1, 0.01, None), (2, 99999.99, None), (-1, 30, "repetitions"),
    (2.5, 30, "repetitions"), (1, -0.01, "weight"), (1, 100000, "weight"), (1, 0.001, "weight"),
    (1, "12.5", "weight"), (True, 0, "repetitions"), (0, False, "weight"),
])
def test_ut08_numeric_set_limits(reps, weight, field):
    data = {"set_number": 1, "repetitions": reps, "weight": weight}
    if field is None:
        row = SetInput.model_validate(data)
        assert row.repetitions == reps and row.weight == Decimal(str(weight))
    else:
        with pytest.raises(ValidationError) as exc:
            SetInput.model_validate(data)
        assert exc.value.errors()[0]["loc"] == (field,)


def test_requires_real_calendar_date_and_explicit_results():
    body = {"date": "2024-02-29", "exercises": [{"exercise_id": 10, "position": 1,
            "sets": [{"set_number": 1, "weight": 0, "repetitions": 0}]}]}
    assert WorkoutCreateDTO.model_validate(body).comment is None
    for value in ["2026-02-29", "20261009", "2026-10-09T00:00:00", 1791504000]:
        with pytest.raises(ValidationError) as exc:
            WorkoutCreateDTO.model_validate({**body, "date": value})
        assert exc.value.errors()[0]["loc"] == ("date",)
    with pytest.raises(ValidationError):
        SetInput(set_number=1, weight=0)


def test_ut24_details_are_looked_up_only_for_the_owner():
    repository = Mock(spec=TrainingRepository)
    repository.get_workout.return_value = []
    ctx = AuthContext(user_id=17, session_id=5, role="user")
    with pytest.raises(DomainError) as exc:
        TrainingService(repository).get_workout(ctx, 101)
    assert exc.value.code == "NOT_FOUND"
    repository.get_workout.assert_called_once_with(17, 101)

import pytest
from pydantic import ValidationError

from app.schemas.training import WorkoutFiltersDTO, WorkoutPatchDTO


@pytest.mark.parametrize("changes", [
    {}, {"date": None}, {"date": "2026-02-29"}, {"exercises": None}, {"exercises": []},
    {"exercises": [{"exercise_id": 10, "position": 1, "sets": []}]},
])
def test_patch_requires_an_actual_valid_change(changes):
    with pytest.raises(ValidationError):
        WorkoutPatchDTO.model_validate(changes)


def test_patch_distinguishes_comment_clear_from_omission():
    assert WorkoutPatchDTO(comment=None).model_fields_set == {"comment"}
    assert WorkoutPatchDTO(date="2026-12-17").model_fields_set == {"date"}


def test_ut09_history_dates_are_inclusive_and_ordered():
    filters = WorkoutFiltersDTO(date_from="2026-10-10", date_to="2026-10-10", exercise_id=10)
    assert filters.date_from == filters.date_to
    with pytest.raises(ValidationError):
        WorkoutFiltersDTO(date_from="2026-10-11", date_to="2026-10-10")

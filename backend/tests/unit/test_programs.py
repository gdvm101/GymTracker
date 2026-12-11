import hashlib

import pytest
from pydantic import ValidationError

from app.schemas.training import ProgramCreateDTO, ProgramExerciseDTO, ProgramExerciseInput, ProgramPatchDTO
from app.services.training_service import program_revision


@pytest.mark.parametrize(("sets", "reps", "field"), [(1, 0, None), (0, 1, "planned_sets"),
                                                      (1, -1, "planned_reps"), (1.5, 2, "planned_sets"),
                                                      (True, 0, "planned_sets"), (1, "2", "planned_reps")])
def test_ut06_plan_numbers(sets, reps, field):
    item = dict(exercise_id=10, planned_sets=sets, planned_reps=reps, position=1)
    if field is None:
        assert ProgramExerciseInput.model_validate(item).planned_reps == 0
    else:
        with pytest.raises(ValidationError) as exc:
            ProgramExerciseInput.model_validate(item)
        assert exc.value.errors()[0]["loc"] == (field,)


def test_ut10_canonical_revision():
    first = ProgramExerciseDTO(id=21, exercise_id=10, name="Жим", planned_sets=3, planned_reps=10, position=1)
    second = ProgramExerciseDTO(id=22, exercise_id=11, name="Тяга", planned_sets=2, planned_reps=12, position=2)
    wire = '[5,"Тренировка груди",[[21,10,3,10,1],[22,11,2,12,2]]]'
    expected = hashlib.sha256(wire.encode()).hexdigest()
    assert program_revision(5, "Тренировка груди", [second, first]) == expected
    assert program_revision(5, "Тренировка груди", [first.model_copy(update={"name": "Новое имя"}), second]) == expected
    assert program_revision(5, "Тренировка груди", [first.model_copy(update={"planned_reps": 8}), second]) != expected


def test_ut19_explicit_empty_plan_and_optional_name():
    with pytest.raises(ValidationError):
        ProgramPatchDTO(exercises=[])
    assert ProgramPatchDTO(exercises=[], expected_revision="a" * 64).exercises == []
    assert ProgramPatchDTO(name="  Новый план  ").name == "Новый план"
    assert ProgramCreateDTO(name="План").exercises == []
    for data in ({}, {"name": " "}, {"exercises": None}, {"name": "План", "expected_revision": "A"*64}):
        with pytest.raises(ValidationError):
            ProgramPatchDTO.model_validate(data)

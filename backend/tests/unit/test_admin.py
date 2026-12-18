import pytest
from pydantic import ValidationError

from app.core.errors import DomainError
from app.schemas.auth import AuthContext
from app.schemas.social import AccountStatusDTO
from app.schemas.training import ExerciseInputDTO, ExercisePatchDTO
from app.services.admin_service import AdminService


@pytest.mark.parametrize("body", [
    {}, {"is_blocked": 1}, {"is_blocked": "false"}, {"is_blocked": None},
    {"is_blocked": False, "role": "admin"},
])
def test_status_is_a_required_boolean_without_extra_fields(body):
    with pytest.raises(ValidationError):
        AccountStatusDTO.model_validate(body)


def test_service_rejects_non_admin_and_self_before_accessing_storage():
    service = AdminService(None)
    user = AuthContext(user_id=1, session_id=1, role="user")
    admin = AuthContext(user_id=2, session_id=2, role="admin")
    with pytest.raises(DomainError, match="FORBIDDEN"):
        service.list_users(user)
    with pytest.raises(DomainError, match="FORBIDDEN"):
        service.create_exercise(user, ExerciseInputDTO(name="Тяга"))
    with pytest.raises(DomainError, match="FORBIDDEN"):
        service.update_exercise(user, 10, ExercisePatchDTO(description=None))
    for actor in (user, admin):
        with pytest.raises(DomainError, match="FORBIDDEN"):
            service.set_user_status(actor, admin.user_id, AccountStatusDTO(is_blocked=True))


def test_catalogue_defaults_and_partial_changes():
    name = "Я" * 160
    exercise = ExerciseInputDTO(name="  " + name + "  ")
    assert exercise.model_dump() == {"name": name, "description": None, "load_type": "external"}
    assert ExercisePatchDTO(description=None).model_dump(exclude_unset=True) == {"description": None}
    assert ExercisePatchDTO(name="  Тяга  ").model_dump(exclude_unset=True) == {"name": "Тяга"}
    assert ExercisePatchDTO(load_type="bodyweight").model_dump(exclude_unset=True) == {"load_type": "bodyweight"}


@pytest.mark.parametrize("data", [
    {}, {"name": " \t "}, {"name": None}, {"name": "я" * 161}, {"name": "Жим\x00"},
    {"name": "Жим", "description": 5}, {"name": "Жим", "description": "a\x00b"},
    {"name": "Жим", "load_type": "unknown"}, {"name": "Жим", "load_type": None},
    {"name": "Жим", "id": 10},
])
def test_reject_invalid_catalogue_fields(data):
    for model in (ExerciseInputDTO, ExercisePatchDTO):
        with pytest.raises(ValidationError):
            model.model_validate(data)

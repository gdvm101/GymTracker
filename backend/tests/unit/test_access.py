import base64
import hashlib
import hmac
from decimal import Decimal
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from app.core.security import hash_password, make_csrf, verify_csrf, verify_password
from app.schemas.auth import AuthContext, LoginDTO, ProfilePatchDTO, RegisterDTO, normalize_email
from app.schemas.statistics import DateRangeDTO
from app.services.statistics_service import StatisticsService


def test_ut_01_email_normalization_preserves_password():
    assert normalize_email("  Athlete@Example.TEST  ") == "athlete@example.test"
    dto = RegisterDTO(email="  Athlete@Example.TEST  ", password=" spaces ")
    assert dto.email == "athlete@example.test"
    assert dto.password == " spaces "


@pytest.mark.parametrize("length,allowed", [(7, False), (8, True), (128, True), (129, False)])
def test_ut_02_registration_bounds(length, allowed):
    fields = dict(email="a@example.test", password="x" * length)
    if allowed:
        assert len(RegisterDTO(**fields).password) == length
    else:
        with pytest.raises(ValidationError) as error:
            RegisterDTO(**fields)
        assert error.value.errors()[0]["loc"] == ("password",)


def test_ut_03_argon2id():
    encoded = hash_password("unit-password")
    assert encoded.startswith("$argon2id$")
    assert verify_password(encoded, "unit-password")
    assert not verify_password(encoded, "unit-other")


def test_ut_04_session_bound_csrf():
    key = bytes(range(32))
    expected = base64.urlsafe_b64encode(hmac.digest(key, b"gymtracker-csrf:7", hashlib.sha256)).decode().rstrip("=")
    assert make_csrf(key, 7) == expected
    assert verify_csrf(key, 7, expected)
    assert not verify_csrf(key, 8, expected)
    assert not verify_csrf(bytes(reversed(key)), 7, expected)
    assert not verify_csrf(key, 7, None)


def test_ut_05_profile_numbers_and_omitted_fields():
    profile = ProfilePatchDTO(height=180.5, current_weight=70.25)
    assert profile.model_dump(exclude_unset=True) == {"height": Decimal("180.5"), "current_weight": Decimal("70.25")}
    assert ProfilePatchDTO(goal=None).model_dump(exclude_unset=True) == {"goal": None}


@pytest.mark.parametrize("key,value", [
    ("height", 0), ("height", 180.55), ("current_weight", -0.01), ("current_weight", 70.251),
    ("current_weight", 10000), ("current_weight", "70.5"), ("height", True), ("name", None), ("user_id", 4),
])
def test_ut_05_invalid_profile_values_identify_field(key, value):
    with pytest.raises(ValidationError) as error:
        ProfilePatchDTO.model_validate({key: value})
    assert error.value.errors()[0]["loc"] == (key,)


def test_h_login_only_issues_a_session_cookie():
    fields = dict(email="a@example.test", password="x")
    assert LoginDTO(**fields, remember_me=False).remember_me is False
    with pytest.raises(ValidationError):
        LoginDTO(**fields, remember_me=True)


@pytest.mark.parametrize("feature_configuration", ["history_filters, remember_me"], indirect=True)
def test_remember_me_is_optional_and_only_accepts_a_boolean_on_login():
    fields = dict(email="a@example.test", password="Example1")
    assert LoginDTO(**fields).remember_me is False
    assert LoginDTO(**fields, remember_me=True).remember_me is True
    for invalid in [1, "true", None]:
        with pytest.raises(ValidationError):
            LoginDTO(**fields, remember_me=invalid)
    with pytest.raises(ValidationError):
        RegisterDTO(**fields, remember_me=True)


def test_ut_23_summary_scopes_count_to_current_user():
    repository = Mock()
    repository.count_workouts.side_effect = [2, 0]
    service = StatisticsService(repository)
    ctx = AuthContext(user_id=8, session_id=7, role="user")
    assert [service.workout_count(ctx, DateRangeDTO()).workout_count for _ in range(2)] == [2, 0]
    assert all(call.args == (8, None, None) for call in repository.count_workouts.call_args_list)

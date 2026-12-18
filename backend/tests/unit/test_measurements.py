from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.core.config import get_settings
from app.main import create_app
from app.schemas.auth import BodyWeightInputDTO, BodyWeightPatchDTO
from app.services import profile_service


def test_ut14_positive_exact_mass():
    row = BodyWeightInputDTO(measured_on="2026-10-09", weight=70.25)
    assert (row.measured_on, row.weight) == (date(2026, 10, 9), Decimal("70.25"))
    assert BodyWeightPatchDTO(weight=Decimal("0.01")).model_dump(exclude_unset=True) == {"weight": Decimal("0.01")}
    assert BodyWeightPatchDTO(measured_on="2099-01-01").weight is None  # The service checks the clock.


@pytest.mark.parametrize("value", [0, -1, 10000, True, "70.25", Decimal("70.251"), None])
def test_invalid_weight_identifies_field(value):
    with pytest.raises(ValidationError) as error:
        BodyWeightInputDTO(measured_on="2026-10-09", weight=value)
    assert error.value.errors()[0]["loc"] == ("weight",)


@pytest.mark.parametrize("patch", [{}, {"weight": None}, {"measured_on": None}, {"measured_on": "2026-02-29"},
                                   {"user_id": 7}])
def test_patch_requires_supplied_nonnull_fields(patch):
    with pytest.raises(ValidationError):
        BodyWeightPatchDTO.model_validate(patch)


def test_calendar_day_uses_configured_timezone_at_midnight(monkeypatch):
    instant = datetime(2026, 10, 9, 21, 0, tzinfo=timezone.utc)

    class Clock:
        @staticmethod
        def now(tz):
            return instant.astimezone(tz)

    monkeypatch.setattr(profile_service, "datetime", Clock)
    for zone, expected in [("Europe/Moscow", 10), ("America/New_York", 9)]:
        monkeypatch.setenv("APP_TZ", zone)
        get_settings.cache_clear()
        assert profile_service.app_today() == date(2026, 10, expected)


@pytest.mark.parametrize(("flags", "enabled"), [("", False), ("charts,volume", False), ("weight_history_extra", False),
                                                ("weight_history", True), (" charts, volume, weight_history ", True)])
def test_measurement_routes_and_openapi(monkeypatch, flags, enabled):
    monkeypatch.setenv("FEATURES", flags)
    get_settings.cache_clear()
    spec = create_app().openapi()
    for suffix in ("stats/body-weight", "body-weight", "body-weight/{id}"):
        assert ("/api/v1/" + suffix in spec["paths"]) is enabled
    if enabled:
        patch = spec["components"]["schemas"]["BodyWeightPatchDTO"]
        assert patch["properties"]["weight"]["type"] == "number"
        assert patch["properties"]["measured_on"]["format"] == "date" and patch["minProperties"] == 1

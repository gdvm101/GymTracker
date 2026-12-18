from decimal import Decimal

import pytest

from app.schemas.auth import SettingsPatchDTO
from app.services.social_service import visible_metrics


@pytest.mark.parametrize(("weight", "stats", "expected"), [
    (False, False, {}),
    (True, False, {"current_weight": 70.5}),
    (False, True, {"workout_count": 2}),
    (True, True, {"current_weight": 70.5, "workout_count": 2}),
])
def test_ut13_independent_visibility(weight, stats, expected):
    row = {"show_weight_to_friends": weight, "show_stats_to_friends": stats,
           "current_weight": Decimal("70.50"), "workout_count": 2, "height": 180, "email": "a@example.test"}
    assert visible_metrics(row) == expected


def test_unset_consent_hides_both_fields_even_if_values_are_available():
    assert visible_metrics({"current_weight": 70.5, "workout_count": 2}) == {}
    assert visible_metrics({"show_weight_to_friends": None, "show_stats_to_friends": None}) == {}


def test_patch_distinguishes_revoking_access_from_omitting_a_field():
    patch = SettingsPatchDTO(show_weight_to_friends=False)
    assert patch.model_dump(exclude_unset=True) == {"show_weight_to_friends": False}

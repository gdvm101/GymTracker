import pytest

from app.core.config import get_settings
from app.main import create_app
from app.services.achievements_service import new_award_codes


@pytest.mark.parametrize(("count", "awarded", "expected"), [
    (0, set(), []),
    (1, set(), ["workout_1"]),
    (9, {"workout_1"}, []),
    (10, {"workout_1"}, ["workout_10"]),
    (100, {"workout_1", "workout_10"}, ["workout_100"]),
    (99, set(), ["workout_1", "workout_10"]),
    (101, set(), ["workout_1", "workout_10", "workout_100"]),
    (101, {"workout_1", "workout_10", "workout_100"}, []),
])
def test_ut12_returns_only_reached_unawarded_milestones(count, awarded, expected):
    assert new_award_codes(count, awarded) == expected


@pytest.mark.parametrize(("flags", "records", "awards"), [
    ("", False, False), ("achievements_preview", False, False), ("achievements", False, True),
    ("charts,volume,weight_history,records", True, False), (" records, achievements ", True, True),
])
def test_r27_and_r15_publish_independently_selected_contracts(monkeypatch, flags, records, awards):
    monkeypatch.setenv("FEATURES", flags)
    get_settings.cache_clear()
    spec = create_app().openapi()
    paths = spec["paths"]
    schemas = spec["components"]["schemas"]
    assert ("/api/v1/achievements" in paths) is awards
    assert ("/api/v1/stats/records" in paths) is records
    if awards:
        response = paths["/api/v1/achievements"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]
        assert response["type"] == "array" and response["items"]["$ref"].endswith("/AchievementDTO")
        assert set(schemas["AchievementDTO"]["required"]) == {"code", "title", "awarded_at"}
        assert schemas["AchievementDTO"]["properties"]["awarded_at"]["format"] == "date-time"
    base = {"id", "date", "comment", "exercises"}
    for path, method, status in [("/api/v1/workouts", "post", "201"), ("/api/v1/workouts/{workout_id}", "get", "200")]:
        response = paths[path][method]["responses"][status]["content"]["application/json"]["schema"]
        model = schemas[response["$ref"].split("/")[-1]]
        expected = set(base)
        if method == "post" and records:
            expected.add("new_records")
        if method == "post" and awards:
            expected.add("new_achievements")
        assert set(model["required"]) == set(model["properties"]) == expected

import anyio
import httpx
import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.errors import DomainError
from app.integrations.ai import AIAdapter, normalize_response
from app.schemas.ai import AIRequestDTO


@pytest.mark.parametrize("minutes", [1, 180])
def test_ut16_sample_boundaries_and_whitespace(minutes):
    dto = AIRequestDTO.model_validate({"mode": "sample", "goal": "  Сила ", "duration_min": minutes,
                                       "equipment": "  Гантели\n"})
    assert dto.model_dump() == {"mode": "sample", "goal": "Сила", "duration_min": minutes, "equipment": "Гантели"}


@pytest.mark.parametrize("minutes", [0, 181, 1.5, True, "45", None])
def test_ut16_minutes_must_be_an_integer(minutes):
    with pytest.raises(ValidationError) as error:
        AIRequestDTO.model_validate({"mode": "sample", "goal": "Сила", "duration_min": minutes})
    assert error.value.errors()[0]["loc"][-1] == "duration_min"


@pytest.mark.parametrize("body", [
    {"mode": "text", "text": " \t\n "},
    {"mode": "text", "text": "Я" * 1001},
    {"mode": "text", "text": "Вопрос", "date_to": "2026-10-10"},
    {"mode": "history", "date_to": "2026-02-29"},
    {"mode": "history", "date_from": "2026-10-11", "date_to": "2026-10-10"},
    {"mode": "history", "user_id": 1},
    {"mode": "sample", "duration_min": 45, "goal": "  "},
    {"mode": "sample", "duration_min": 45, "goal": "Я" * 201},
    {"mode": "sample", "duration_min": 45, "goal": "Сила", "equipment": "Я" * 201},
])
def test_ut16_rejects_bad_fields_and_mixed_modes(body):
    with pytest.raises(ValidationError):
        AIRequestDTO.model_validate(body)


def test_ut16_lengths_after_trimming():
    assert AIRequestDTO.model_validate({"mode": "text", "text": " " + "Я" * 1000}).root.text == "Я" * 1000
    dto = AIRequestDTO.model_validate({"mode": "sample", "goal": "Я" * 200, "duration_min": 90,
                                       "equipment": "Я" * 200 + " "})
    assert dto.root.equipment == "Я" * 200


def test_ut17_answer_is_plain_text():
    assert normalize_response({"choices": [{"message": {"content": " Готово "}}]}) == "Готово"


def test_ai_timeout_default_and_validation(monkeypatch):
    monkeypatch.delenv("AI_TIMEOUT_SECONDS", raising=False)
    options = dict(_env_file=None, database_url="postgresql://localhost/test")
    assert Settings(**options).ai_timeout_seconds == 120
    with pytest.raises(ValidationError):
        Settings(**options, ai_timeout_seconds=0)


def test_ai_deadline_stops_a_provider_that_never_replies():
    async def hold(request):
        await anyio.sleep(3)
        pytest.fail("Истёк общий срок ожидания")

    settings = Settings(_env_file=None, database_url="postgresql://localhost/test",
                        ai_enabled=True, ai_api_url="https://provider.invalid", ai_api_key="test-key",
                        ai_model="test", ai_timeout_seconds=1)
    adapter = AIAdapter(settings, httpx.MockTransport(hold))
    with pytest.raises(DomainError, match="AI_UNAVAILABLE"):
        anyio.run(adapter.generate, "text", "Вопрос")


@pytest.mark.parametrize("payload", [
    None, [], {}, {"choices": []}, {"choices": [None]}, {"choices": [{"message": {}}]},
    {"choices": [{"message": {"content": "  \n "}}]}, {"choices": [{"message": {"content": ["текст"]}}]},
    {"choices": [{"message": {"content": "\udc80"}}]},
])
def test_ut17_bad_provider_answer(payload):
    with pytest.raises(DomainError, match="AI_UNAVAILABLE"):
        normalize_response(payload)


@pytest.mark.parametrize("override", [
    {"ai_enabled": False}, {"ai_api_key": "  "}, {"ai_model": ""}, {"ai_api_url": ""},
    {"ai_api_url": "http://provider.invalid"}, {"ai_api_url": "https://name:password@provider.invalid"},
])
def test_provider_requires_https_and_server_configuration(override):
    values = {"ai_enabled": True, "ai_api_url": "https://provider.invalid", "ai_api_key": "server-only-key",
              "ai_model": "test"}
    settings = Settings(_env_file=None, database_url="postgresql://localhost/test", **{**values, **override})
    assert "server-only-key" not in repr(settings)
    adapter = AIAdapter(settings, httpx.MockTransport(lambda req: pytest.fail("Неожиданный внешний запрос")))
    with pytest.raises(DomainError, match="AI_UNAVAILABLE"):
        anyio.run(adapter.generate, "text", "Вопрос")

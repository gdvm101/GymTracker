import json
from concurrent.futures import ThreadPoolExecutor
from threading import Event

import anyio
import httpx
import pytest

from app.api.ai import get_ai_adapter
from app.core.config import get_settings
from app.integrations.ai import AIAdapter
from tests.integration.test_access import BASE, ME, login, send
from tests.integration.test_friends import member
from tests.integration.test_workouts import WORKOUTS, activity, attempt, session_body


ANSWER = BASE + "/ai/answer"
ENDPOINT = "https://provider.invalid/v1/chat/completions"
QUESTION = {"mode": "text", "text": "Мой личный вопрос"}
PROGRAMS = BASE + "/programs"


def reply(text):
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})


def test_r45_disabled_by_default(client):
    assert ANSWER not in client.get(BASE + "/openapi.json").json()["paths"]
    assert client.post(ANSWER, json=QUESTION).status_code == 404


class TestAI:
    @pytest.fixture(autouse=True)
    def enable_ai(self, feature_configuration, monkeypatch):
        monkeypatch.setenv("AI_ENABLED", "true")
        monkeypatch.setenv("AI_API_URL", ENDPOINT)
        monkeypatch.setenv("AI_API_KEY", "server-only-key")
        monkeypatch.setenv("AI_MODEL", "test-model")
        monkeypatch.setenv("AI_TIMEOUT_SECONDS", "45")
        get_settings.cache_clear()

    @pytest.fixture
    def provider(self, client):
        def install(handler):
            adapter = AIAdapter(get_settings(), httpx.MockTransport(handler))
            client.app.dependency_overrides[get_ai_adapter] = lambda: adapter
        return install

    def test_r45_access_and_field_paths(self, client, provider):
        provider(lambda request: pytest.fail("Запрос должен завершиться до вызова провайдера"))
        spec = client.get(BASE + "/openapi.json").json()
        assert ANSWER in spec["paths"] and "server-only-key" not in str(spec)
        assert client.post(ANSWER, json=QUESTION).status_code == 401
        send(client, "register")
        headers = login(client)
        for missing in headers:
            incomplete = {key: value for key, value in headers.items() if key != missing}
            assert client.post(ANSWER, headers=incomplete, json=QUESTION).status_code == 403
        for body, field in [
            ({}, "mode"), ({"mode": "wrong"}, "mode"), ({"mode": "text", "text": " "}, "text"),
            ({"mode": "history", "date_from": "2026-10-11", "date_to": "2026-10-10"}, "date_to"),
            ({"mode": "history", "user_id": 2}, "user_id"), ({**QUESTION, "goal": "Сила"}, "goal"),
            ({"mode": "sample", "goal": "Сила", "duration_min": 181}, "duration_min"),
        ]:
            result = client.post(ANSWER, headers=headers, json=body)
            assert result.status_code == 422 and result.json()["error"]["details"] == {"field": field}
        assert client.post(ANSWER + "?user_id=2", headers=headers, json=QUESTION).status_code == 422

    def test_it16_three_modes_and_private_history(self, provider, member):
        a, b = member("Анна", "alice"), member("Борис", "bob")
        entries = [activity(11, 2), activity(10, 1, [attempt(2, 8, 32.25), attempt(1, 10, 30)])]
        for owner, body in [(a, session_body()), (b, session_body(entries=[activity(11)])),
                            (a, session_body("2026-10-10", "Личный комментарий", entries))]:
            assert owner.http.post(WORKOUTS, json=body).status_code == 201
        assert a.http.post(PROGRAMS, json={"name": "План"}).status_code == 201
        paths = [WORKOUTS, ME, PROGRAMS]
        before = [a.http.get(path).json() for path in paths]
        calls = []

        def capture(request):
            assert request.method == "POST" and str(request.url) == ENDPOINT
            assert request.headers["Authorization"] == "Bearer server-only-key"
            assert "Cookie" not in request.headers and "X-CSRF-Token" not in request.headers
            assert set(request.extensions["timeout"].values()) == {45}
            payload = json.loads(request.content)
            assert set(payload) == {"model", "messages"} and payload["model"] == "test-model"
            system, user = payload["messages"]
            assert system["role"] == "system" and "информационный характер" in system["content"]
            assert user["role"] == "user"
            calls.append(user["content"])
            return reply(f" Ответ {len(calls)} ")

        provider(capture)
        for number, body in enumerate([
            QUESTION, {"mode": "history", "date_from": "2026-10-09", "date_to": "2026-10-10"},
            {"mode": "sample", "goal": " Сила ", "duration_min": 45, "equipment": " Гантели "},
        ], 1):
            response = a.http.post(ANSWER, json=body)
            assert response.status_code == 200 and response.headers["Cache-Control"] == "no-store"
            assert response.json() == {"mode": body["mode"], "text": f"Ответ {number}"}
        assert calls[0] == QUESTION["text"]
        one = {"set_number": 1, "repetitions": 10, "weight_kg": 30}
        two = {"set_number": 2, "repetitions": 8, "weight_kg": 32.25}
        assert json.loads(calls[1]) == {
            "date_from": "2026-10-09", "date_to": "2026-10-10", "workouts": [
                {"date": "2026-10-10", "exercises": [{"name": "Жим гантелей", "sets": [one, two]},
                                                     {"name": "Тяга верхнего блока", "sets": [one]}]},
                {"date": "2026-10-09", "exercises": [{"name": "Жим гантелей", "sets": [one]}]},
            ],
        }
        assert json.loads(calls[2]) == {"goal": "Сила", "duration_min": 45, "equipment": "Гантели"}
        assert [a.http.get(path).json() for path in paths] == before

    def test_history_limits_workouts_before_sets_and_orders_ties(self, provider, member):
        owner = member("Анна", "owner").http
        for weight in range(1, 23):
            entries = [activity(sets=[attempt(1, 5, weight), attempt(2, 4, weight)])]
            body = session_body("2026-10-10" if weight == 22 else "2026-10-09", entries=entries)
            assert owner.post(WORKOUTS, json=body).status_code == 201
        contexts = []

        def capture(request):
            contexts.append(json.loads(json.loads(request.content)["messages"][1]["content"])["workouts"])
            return reply("Готово")

        provider(capture)
        for dates in [{}, {"date_to": "2026-10-09"}, {"date_from": "2026-10-11"}]:
            assert owner.post(ANSWER, json={"mode": "history", **dates}).status_code == 200
        for rows, last in zip(contexts[:2], [22, 21], strict=True):
            sets = [row["exercises"][0]["sets"] for row in rows]
            assert [pair[0]["weight_kg"] for pair in sets] == list(range(last, last - 20, -1))
            assert all(len(pair) == 2 for pair in sets)
        assert contexts[2] == []

    def test_it16_provider_failures_are_local_and_retryable(self, provider, member, caplog):
        owner = member("Анна", "alice").http
        for day in ("2026-10-09", "2026-10-10"):
            assert owner.post(WORKOUTS, json=session_body(day)).status_code == 201

        def timeout(request):
            raise httpx.ReadTimeout("Секрет провайдера")

        for handler in [timeout, lambda req: httpx.Response(200, json={"choices": []}),
                        lambda req: httpx.Response(200, content=b"broken"),
                        lambda req: httpx.Response(302, headers={"location": "https://other.invalid"}),
                        lambda req: httpx.Response(429, text="Секрет провайдера"), lambda req: reply(" ")]:
            provider(handler)
            response = owner.post(ANSWER, json=QUESTION)
            assert response.status_code == 503 and response.json()["error"]["code"] == "AI_UNAVAILABLE"
            for secret in ("Секрет провайдера", "server-only-key", QUESTION["text"]):
                assert secret not in response.text and secret not in caplog.text
        assert len(owner.get(WORKOUTS).json()["items"]) == 2
        provider(lambda req: reply("Снова работает"))
        assert owner.post(ANSWER, json=QUESTION).json()["text"] == "Снова работает"

    def test_timeout_and_quota_messages(self, provider, member):
        owner = member("Анна", "alice").http

        def timeout(request):
            raise httpx.ReadTimeout("Секрет провайдера")

        provider(timeout)
        error = owner.post(ANSWER, json=QUESTION).json()["error"]
        assert error["code"] == "AI_UNAVAILABLE" and "45 с" in error["message"]
        provider(lambda request: httpx.Response(429, text="Секрет провайдера"))
        error = owner.post(ANSWER, json=QUESTION).json()["error"]
        assert "HTTP 429" in error["message"] and "Секрет провайдера" not in error["message"]

    def test_provider_wait_does_not_lock_diary(self, provider, member):
        owner = member("Анна", "alice").http
        started, release = Event(), Event()

        async def hold(request):
            started.set()
            while not release.is_set():
                await anyio.sleep(0.01)
            return reply("Ответ")

        provider(hold)
        with ThreadPoolExecutor(max_workers=2) as pool:
            answer = pool.submit(owner.post, ANSWER, json={"mode": "history"})
            try:
                assert started.wait(timeout=5)
                saving = pool.submit(owner.post, WORKOUTS, json=session_body())
                assert saving.result(timeout=5).status_code == 201
                assert not answer.done()
            finally:
                release.set()
            assert answer.result(timeout=5).status_code == 200

"""Browser test server with only the outbound HTTP transport replaced."""

import json

import anyio
import httpx

from app.api.ai import get_ai_adapter
from app.core.config import get_settings
from app.integrations.ai import AIAdapter
from app.main import app


async def provider(request):
    message = json.loads(request.content)["messages"][1]["content"]
    if message == "Тайм-аут":
        raise httpx.ReadTimeout("timeout")
    if message.startswith("{"):
        data = json.loads(message)
        if "workouts" in data:
            text = f"Тренировок за период — {len(data['workouts'])}."
        else:
            text = f"{data['goal']}, {data['duration_min']} мин. Оборудование — {data['equipment']}."
    else:
        await anyio.sleep(0.5)
        text = "Ответ на вопрос.\n<b>Обычный текст</b>"
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})


app.dependency_overrides[get_ai_adapter] = lambda: AIAdapter(get_settings(), httpx.MockTransport(provider))

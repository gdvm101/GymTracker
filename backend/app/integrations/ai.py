import httpx
from anyio import fail_after

from app.core.config import Settings
from app.core.errors import DomainError


TIMEOUT_SECONDS = 10
INSTRUCTIONS = {
    "text": "Ответь на вопрос о тренировках. У тебя есть только текст вопроса.",
    "history": (
        "Проанализируй динамику по переданным тренировкам, начиная с самых ранних. "
        "В списке до 20 последних занятий, вес указан в килограммах. "
        "Если данных для сравнения мало, укажи это. Если список пуст, сообщи об отсутствии занятий."
    ),
    "sample": "Составь пример одной тренировки с учётом цели, длительности в минутах и доступного оборудования.",
}


def normalize_response(payload: object) -> str:
    if not isinstance(payload, dict) or not isinstance(payload.get("choices"), list):
        raise DomainError("AI_UNAVAILABLE")
    try:
        content = payload["choices"][0]["message"]["content"]
        if not isinstance(content, str) or not content.strip():
            raise DomainError("AI_UNAVAILABLE")
        # A JSON escape can represent an unpaired surrogate, which cannot be sent as UTF-8.
        content.encode("utf-8")
    except (KeyError, IndexError, TypeError, UnicodeEncodeError):
        raise DomainError("AI_UNAVAILABLE") from None
    return content.strip()


class AIAdapter:
    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None):
        self.settings = settings
        self.transport = transport

    async def generate(self, mode: str, message: str) -> str:
        key = self.settings.ai_api_key.get_secret_value().strip()
        model = self.settings.ai_model.strip()
        if not self.settings.ai_enabled or not key or not model:
            raise DomainError("AI_UNAVAILABLE")
        instructions = (
            "Ты помощник тренировочного дневника GymTracker. Отвечай по-русски обычным текстом без разметки. "
            "Ответ носит информационный характер. По медицинским вопросам направляй к врачу. "
            "Ты не можешь изменять дневник. " + INSTRUCTIONS[mode]
        )
        body = {"model": model, "messages": [
            {"role": "system", "content": instructions},
            {"role": "user", "content": message},
        ]}
        try:
            url = httpx.URL(self.settings.ai_api_url.strip())
            if url.scheme != "https" or not url.host or url.userinfo or url.fragment:
                raise DomainError("AI_UNAVAILABLE")
            # Bound the entire call, including a provider that keeps sending small chunks.
            with fail_after(TIMEOUT_SECONDS):
                async with httpx.AsyncClient(transport=self.transport, timeout=TIMEOUT_SECONDS,
                                             follow_redirects=False) as client:
                    response = await client.post(url, headers={"Authorization": "Bearer " + key}, json=body)
                    response.raise_for_status()
                    return normalize_response(response.json())
        except (httpx.HTTPError, httpx.InvalidURL, OSError, ValueError, OverflowError, RecursionError):
            raise DomainError("AI_UNAVAILABLE") from None

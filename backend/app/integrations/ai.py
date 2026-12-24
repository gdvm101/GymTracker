import os
import socket
import ssl

import httpx
from anyio import fail_after

from app.core.config import Settings
from app.core.errors import AIUnavailable


INSTRUCTIONS = {
    "text": "Ответь на вопрос о тренировках. У тебя есть только текст вопроса.",
    "history": (
        "Проанализируй динамику по переданным тренировкам, начиная с самых ранних. "
        "В списке до 20 последних занятий, вес указан в килограммах. "
        "Если данных для сравнения мало, укажи это. Если список пуст, сообщи об отсутствии занятий."
    ),
    "sample": "Составь пример одной тренировки с учётом цели, длительности в минутах и доступного оборудования.",
}


STATUS_HINTS = {
    400: "Проверьте название модели и параметры запроса.",
    401: "Сервис отклонил авторизацию. Проверьте срок действия ключа и значение AI_API_KEY.",
    402: "Проверьте баланс и условия оплаты модели в проекте.",
    403: "Доступ запрещён. Проверьте разрешённые модели и права ключа в проекте.",
    404: "Проверьте адрес Chat Completions и идентификатор доступной модели.",
    405: "Укажите адрес метода Chat Completions, который принимает POST.",
    413: "Сократите запрос или выберите меньший период истории.",
    422: "Сервис отклонил параметры. Проверьте модель и формат запроса.",
    429: "Проверьте квоту и лимит запросов в проекте. Повторите позже.",
}


def connection_failure(exc: Exception) -> AIUnavailable:
    cause = exc
    while cause is not None:
        if isinstance(cause, ssl.SSLError):
            return AIUnavailable("TLS. Проверьте дату и время компьютера и доверенные сертификаты.")
        if isinstance(cause, socket.gaierror):
            return AIUnavailable("DNS. Не удалось определить адрес сервиса. Проверьте сеть и AI_API_URL.")
        cause = cause.__cause__
    return AIUnavailable("Нет соединения с сервисом. Проверьте доступ в интернет и настройки прокси.")


def normalize_response(payload: object) -> str:
    if not isinstance(payload, dict) or not isinstance(payload.get("choices"), list):
        raise AIUnavailable("Сервис не вернул текст ответа. Проверьте поддержку Chat Completions.")
    try:
        content = payload["choices"][0]["message"]["content"]
        if not isinstance(content, str) or not content.strip():
            raise AIUnavailable("Сервис не вернул текст ответа. Проверьте поддержку Chat Completions.")
        # A JSON escape can represent an unpaired surrogate, which cannot be sent as UTF-8.
        content.encode("utf-8")
    except (KeyError, IndexError, TypeError, UnicodeEncodeError):
        raise AIUnavailable("Сервис не вернул текст ответа. Проверьте поддержку Chat Completions.") from None
    return content.strip()


class AIAdapter:
    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None):
        self.settings = settings
        self.transport = transport

    async def generate(self, mode: str, message: str) -> str:
        key = self.settings.ai_api_key.get_secret_value().strip()
        model = self.settings.ai_model.strip()
        if not self.settings.ai_enabled or not key or not model:
            raise AIUnavailable("Проверьте настройки помощника и перезапустите приложение.")
        if not key.isascii() or not key.isprintable() or " " in key:
            raise AIUnavailable("В ключе есть пробелы или посторонние символы. Проверьте AI_API_KEY.")
        try:
            url = httpx.URL(self.settings.ai_api_url.strip())
        except (httpx.InvalidURL, ValueError):
            raise AIUnavailable("Проверьте адрес AI_API_URL.") from None
        if url.scheme != "https" or not url.host or url.userinfo or url.fragment:
            raise AIUnavailable("Укажите полный HTTPS-адрес Chat Completions.")
        instructions = (
            "Ты помощник тренировочного дневника GymTracker. Отвечай по-русски обычным текстом без разметки. "
            "Ответ носит информационный характер. По медицинским вопросам направляй к врачу. "
            "Ты не можешь изменять дневник. " + INSTRUCTIONS[mode]
        )
        body = {"model": model, "messages": [
            {"role": "system", "content": instructions},
            {"role": "user", "content": message},
        ]}
        if url.host == "foundation-models.api.cloud.ru":
            body["max_tokens"] = 384
            body["messages"][0]["content"] += " Ответь кратко, до 100 слов."
        try:
            timeout = self.settings.ai_timeout_seconds
            with fail_after(timeout):
                context = httpx.create_ssl_context()
                if os.name == "nt":
                    context.load_default_certs()
                async with httpx.AsyncClient(transport=self.transport, timeout=timeout,
                                             verify=context, follow_redirects=False) as client:
                    response = await client.post(url, headers={"Authorization": "Bearer " + key}, json=body)
        except (TimeoutError, httpx.TimeoutException):
            raise AIUnavailable(f"Время ожидания истекло ({timeout} с). Повторите запрос позже.") from None
        except httpx.ProxyError:
            raise AIUnavailable("Прокси отклонил подключение. Проверьте настройки сети.") from None
        except (httpx.RequestError, OSError) as exc:
            raise connection_failure(exc) from None
        except (httpx.InvalidURL, ValueError, OverflowError, RecursionError):
            raise AIUnavailable("Проверьте адрес сервиса и настройки HTTPS.") from None

        if not response.is_success:
            status = response.status_code
            if response.is_redirect:
                hint = "Сервис перенаправил запрос. Проверьте конечный адрес API."
            elif status >= 500:
                hint = "Ошибка на стороне сервиса. Повторите запрос позже."
            else:
                hint = STATUS_HINTS.get(status, "Сервис отклонил запрос. Проверьте доступ к модели.")
            raise AIUnavailable(f"HTTP {status}. {hint}")
        try:
            return normalize_response(response.json())
        except (ValueError, RecursionError, OverflowError):
            raise AIUnavailable("Сервис вернул некорректный JSON. Проверьте адрес API.") from None

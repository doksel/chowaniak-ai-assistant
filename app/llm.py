import asyncio
import logging
import re
from dataclasses import dataclass

import anthropic
import openai

from app.config import settings
from app.errors import AIServiceError, AIServiceUnavailableError

# Два SDK, один интерфейс complete(). Ollama/Groq/Gemini — OpenAI-совместимые,
# Claude — через родной anthropic SDK. Остальной код не знает, какой провайдер выбран.
client = openai.AsyncOpenAI(
    base_url=settings.llm_base_url or None,
    api_key=settings.llm_api_key.get_secret_value(),
    max_retries=0,  # 429 повторяем сами в complete(), чтобы измерить ожидание отдельно от скорости модели
)
anthropic_client = anthropic.AsyncAnthropic(api_key=settings.llm_api_key.get_secret_value(), max_retries=0)

# Ошибки обоих SDK, которые обрабатываем одинаково
RATE_LIMIT_ERRORS = (openai.RateLimitError, anthropic.RateLimitError)
SERVER_ERRORS = (openai.InternalServerError, anthropic.InternalServerError)  # 5xx, в т.ч. 503/529 overloaded
CONNECTION_ERRORS = (openai.APIConnectionError, anthropic.APIConnectionError)
STATUS_ERRORS = (openai.APIStatusError, anthropic.APIStatusError)

DEFAULT_RETRY_AFTER_S = 5.0
CODE_FENCE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Completion:
    text: str
    prompt_tokens: int = 0
    completion_tokens: int = 0  # сотни-тысячи на короткий ответ = модель «думает» (thinking не выключен)
    rate_limit_wait_s: float = 0.0  # сколько ждали из-за 429/перегрузки провайдера, а не из-за модели


async def complete(system: str, user: str, *, max_tokens: int = 600, json_mode: bool = False) -> Completion:
    call = call_anthropic if settings.llm_provider == "anthropic" else call_openai_compatible
    waited = 0.0
    for attempt in range(settings.llm_max_retries + 1):
        try:
            completion = await call(system, user, max_tokens + settings.llm_reasoning_tokens, json_mode)
            break
        except RATE_LIMIT_ERRORS as error:
            if attempt == settings.llm_max_retries:  # лимит исчерпан даже после ретраев
                raise AIServiceUnavailableError(f"LLM rate limit exceeded: {error.message}") from error
            delay = retry_after_seconds(error)
            if delay > settings.llm_max_retry_wait_s:  # минутный лимит ждём, дневной — нет
                # текст провайдера говорит, какой лимит кончился (TPM или дневной TPD) — нужен для диагностики
                raise AIServiceUnavailableError(f"LLM rate limit: retry after {delay:.0f}s ({error.message})") from error
            # warning виден в терминале и без настройки logging — ожидание больше не «молчаливое»
            logger.warning("LLM rate limited (429), waiting %.1fs (attempt %d): %s", delay, attempt + 1, error.message)
            waited += delay
            await asyncio.sleep(delay)
        except SERVER_ERRORS as error:
            # 5xx (Gemini 503 / Claude 529 = «overloaded») — временная перегрузка: короткий backoff 1, 2, 4… с
            if attempt == settings.llm_max_retries:
                raise AIServiceUnavailableError(f"LLM overloaded: status {error.status_code} ({error.message})") from error
            delay = 2.0**attempt
            logger.warning("LLM returned %d, retrying in %.0fs (attempt %d): %s", error.status_code, delay, attempt + 1, error.message)
            waited += delay
            await asyncio.sleep(delay)
        except CONNECTION_ERRORS as error:
            raise AIServiceUnavailableError("LLM is unreachable") from error
        except STATUS_ERRORS as error:
            # текст провайдера («model not found», «limit: 0»…) — только в логи/эвалы; API отдаёт клиенту общий 502
            raise AIServiceError(f"LLM returned status {error.status_code}: {error.message}") from error

    text = strip_code_fence(completion.text) if json_mode else completion.text
    return Completion(text, completion.prompt_tokens, completion.completion_tokens, rate_limit_wait_s=waited)


async def call_openai_compatible(system: str, user: str, max_tokens: int, json_mode: bool) -> Completion:
    extra: dict = {"response_format": {"type": "json_object"}} if json_mode else {}
    if settings.llm_reasoning_effort:
        extra["reasoning_effort"] = settings.llm_reasoning_effort
    response = await client.chat.completions.create(
        model=settings.llm_model,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        temperature=0,
        max_tokens=max_tokens,
        **extra,
    )
    usage = response.usage
    return Completion(
        text=response.choices[0].message.content or "",
        prompt_tokens=usage.prompt_tokens if usage else 0,
        completion_tokens=usage.completion_tokens if usage else 0,
    )


async def call_anthropic(system: str, user: str, max_tokens: int, json_mode: bool) -> Completion:
    # Без temperature: у текущих моделей Claude sampling-параметры отклоняются (400).
    # Thinking у них не выключается — глубину задаёт effort (LLM_REASONING_EFFORT=low).
    # json_mode: формат JSON задают наши prompts; ```json-обёртку снимает strip_code_fence.
    extra: dict = {"output_config": {"effort": settings.llm_reasoning_effort}} if settings.llm_reasoning_effort else {}
    response = await anthropic_client.messages.create(
        model=settings.llm_model,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
        **extra,
    )
    # content — список блоков (thinking, text…); ответ — только text-блоки
    text = "".join(block.text for block in response.content if block.type == "text")
    return Completion(
        text=text,
        prompt_tokens=response.usage.input_tokens,
        completion_tokens=response.usage.output_tokens,
    )


def strip_code_fence(text: str) -> str:
    """Модели иногда заворачивают JSON в ```json ... ``` — парсеру нужен чистый JSON."""
    match = CODE_FENCE.match(text.strip())
    return match.group(1) if match else text


def retry_after_seconds(error: openai.APIStatusError | anthropic.APIStatusError) -> float:
    try:
        return float(error.response.headers.get("retry-after", DEFAULT_RETRY_AFTER_S)) + 0.5
    except ValueError:
        return DEFAULT_RETRY_AFTER_S

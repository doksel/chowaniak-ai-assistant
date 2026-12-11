import asyncio
import logging
from dataclasses import dataclass

from openai import (
    APIConnectionError,
    APIStatusError,
    AsyncOpenAI,
    InternalServerError,
    RateLimitError,
)

from app.config import settings
from app.errors import AIServiceError, AIServiceUnavailableError

client = AsyncOpenAI(
    base_url=settings.llm_base_url,
    api_key=settings.llm_api_key.get_secret_value(),
    max_retries=0,  # 429 повторяем сами в complete(), чтобы измерить ожидание отдельно от скорости модели
)

DEFAULT_RETRY_AFTER_S = 5.0

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Completion:
    text: str
    prompt_tokens: int = 0
    completion_tokens: int = 0  # сотни-тысячи на короткий ответ = модель «думает» (thinking не выключен)
    rate_limit_wait_s: float = 0.0  # сколько ждали из-за 429 (лимит free tier), а не из-за модели


async def complete(system: str, user: str, *, max_tokens: int = 600, json_mode: bool = False) -> Completion:
    extra: dict = {"response_format": {"type": "json_object"}} if json_mode else {}
    if settings.llm_reasoning_effort:
        extra["reasoning_effort"] = settings.llm_reasoning_effort
    waited = 0.0
    for attempt in range(settings.llm_max_retries + 1):
        try:
            response = await client.chat.completions.create(
                model=settings.llm_model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                temperature=0,
                max_tokens=max_tokens + settings.llm_reasoning_tokens,
                **extra,
            )
            break
        except RateLimitError as error:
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
        except InternalServerError as error:
            # 5xx (у Gemini 503 = «model overloaded») — временная перегрузка: короткий backoff 1, 2, 4… с
            if attempt == settings.llm_max_retries:
                raise AIServiceUnavailableError(f"LLM overloaded: status {error.status_code} ({error.message})") from error
            delay = 2.0**attempt
            logger.warning("LLM returned %d, retrying in %.0fs (attempt %d): %s", error.status_code, delay, attempt + 1, error.message)
            waited += delay
            await asyncio.sleep(delay)
        except APIConnectionError as error:
            raise AIServiceUnavailableError("LLM is unreachable") from error
        except APIStatusError as error:
            raise AIServiceError(f"LLM returned status {error.status_code}") from error

    usage = response.usage
    return Completion(
        text=response.choices[0].message.content or "",
        prompt_tokens=usage.prompt_tokens if usage else 0,
        completion_tokens=usage.completion_tokens if usage else 0,
        rate_limit_wait_s=waited,
    )


def retry_after_seconds(error: RateLimitError) -> float:
    try:
        return float(error.response.headers.get("retry-after", DEFAULT_RETRY_AFTER_S)) + 0.5
    except ValueError:
        return DEFAULT_RETRY_AFTER_S

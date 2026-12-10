from dataclasses import dataclass

from openai import APIConnectionError, APIStatusError, AsyncOpenAI, RateLimitError

from app.config import settings
from app.errors import AIServiceError, AIServiceUnavailableError

client = AsyncOpenAI(
    base_url=settings.llm_base_url,
    api_key=settings.llm_api_key.get_secret_value(),
    max_retries=settings.llm_max_retries,
)


@dataclass(frozen=True)
class Completion:
    text: str
    prompt_tokens: int = 0
    completion_tokens: int = 0  # сотни-тысячи на короткий ответ = модель «думает» (thinking не выключен)


async def complete(system: str, user: str, *, max_tokens: int = 600, json_mode: bool = False) -> Completion:
    extra: dict = {"response_format": {"type": "json_object"}} if json_mode else {}
    if settings.llm_reasoning_effort:
        extra["reasoning_effort"] = settings.llm_reasoning_effort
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
    except APIConnectionError as error:
        raise AIServiceUnavailableError("LLM is unreachable") from error
    except RateLimitError as error:  # лимит провайдера исчерпан даже после ретраев
        raise AIServiceUnavailableError("LLM rate limit exceeded") from error
    except APIStatusError as error:
        raise AIServiceError(f"LLM returned status {error.status_code}") from error

    usage = response.usage
    return Completion(
        text=response.choices[0].message.content or "",
        prompt_tokens=usage.prompt_tokens if usage else 0,
        completion_tokens=usage.completion_tokens if usage else 0,
    )

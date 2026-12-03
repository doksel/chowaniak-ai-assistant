from openai import APIConnectionError, APIStatusError, AsyncOpenAI

from app.config import settings
from app.errors import AIServiceError, AIServiceUnavailableError

client = AsyncOpenAI(base_url=settings.llm_base_url, api_key=settings.llm_api_key)


async def complete(system: str, user: str, *, max_tokens: int = 600, json_mode: bool = False) -> str:
    extra = {"response_format": {"type": "json_object"}} if json_mode else {}
    try:
        response = await client.chat.completions.create(
            model=settings.llm_model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=0,
            max_tokens=max_tokens,
            reasoning_effort="none",  # отключить рассуждения у thinking-моделей (qwen3)
            **extra,
        )
    except APIConnectionError as error:
        raise AIServiceUnavailableError("LLM is unreachable") from error
    except APIStatusError as error:
        raise AIServiceError(f"LLM returned status {error.status_code}") from error

    return response.choices[0].message.content or ""
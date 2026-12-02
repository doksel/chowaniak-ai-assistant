from openai import AsyncOpenAI

from app.config import settings

client = AsyncOpenAI(base_url=settings.llm_base_url, api_key=settings.llm_api_key)


async def complete(system: str, user: str) -> str:
    response = await client.chat.completions.create(
        model=settings.llm_model,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        temperature=0.2,
        max_tokens=600,
        reasoning_effort="none",  # qwen3 в Ollama: отвечать без длинных рассуждений
    )
    
    return response.choices[0].message.content or ""
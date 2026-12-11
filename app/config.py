from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Любой OpenAI-совместимый провайдер: Ollama (по умолчанию), Groq, OpenRouter...
    # Провайдер меняется только через .env, код не трогаем.
    llm_base_url: str = "http://localhost:11434/v1"
    llm_api_key: SecretStr = SecretStr("ollama")  # SecretStr не печатается в логах и repr
    llm_model: str  # без дефолта — обязательная
    # qwen3 в Ollama: "none" выключает thinking. gpt-oss на Groq принимает только low/medium/high.
    llm_reasoning_effort: str | None = "none"
    # Скрытые рассуждения reasoning-моделей тратят тот же лимит max_tokens, что и ответ.
    # Без запаса router (max_tokens=20) у gpt-oss вернёт пустой ответ. Для Ollama qwen3 с "none" — 0.
    llm_reasoning_tokens: int = 0
    # Ретраи SDK на 429/5xx с учётом retry-after. Для free tier Groq (8k токенов/мин) ставим больше.
    llm_max_retries: int = 2
    # Если провайдер просит ждать дольше (исчерпан дневной лимит), не висим, а сразу отдаём 503.
    llm_max_retry_wait_s: float = 60
    embedding_model: str = "embeddinggemma"
    site_base_url: str = "https://chowaniak-school.pl"
    # «Сегодня» считаем по времени школы, а не сервера (в облаке сервер обычно в UTC).
    timezone: str = "Europe/Warsaw"
    # Сколько chunks отдаём модели. Меньше — быстрее (короче prompt), но выше риск промаха retrieval.
    rag_top_k: int = 8
    # С каких сайтов браузер может звать API. "*" — для демо на любом сайте;
    # в проде — только домен школы: CORS_ORIGINS='["https://chowaniak-school.pl"]'
    cors_origins: list[str] = ["*"]


settings = Settings()

from typing import Any, Literal, Self

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LLMProvider = Literal["ollama", "groq", "gemini", "anthropic"]

# Пресеты провайдеров: LLM_PROVIDER выбирает один, явные LLM_* в .env переопределяют его поля.
# ollama/groq/gemini — OpenAI-совместимые (один клиент), anthropic — родной SDK (см. app/llm.py).
PROVIDER_PRESETS: dict[LLMProvider, dict[str, Any]] = {
    "ollama": {
        "llm_base_url": "http://localhost:11434/v1",
        "llm_model": "qwen3-8b-16k",
        "llm_reasoning_effort": "none",  # qwen3: выключает thinking
        "llm_reasoning_tokens": 0,
        "llm_max_retries": 2,
    },
    "groq": {
        "llm_base_url": "https://api.groq.com/openai/v1",
        "llm_model": "openai/gpt-oss-120b",
        "llm_reasoning_effort": "low",  # gpt-oss не принимает "none"
        "llm_reasoning_tokens": 1024,
        "llm_max_retries": 6,  # free tier: 8k токенов/мин
    },
    "gemini": {
        "llm_base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        # free tier: 3.1-flash-lite = 15 RPM / 500 RPD; 3.8-flash всего 20 RPD (прогон эвалов = 52 запроса)
        "llm_model": "gemini-3.1-flash-lite",
        "llm_reasoning_effort": "low",  # у Gemini 3 thinking не выключается
        "llm_reasoning_tokens": 1024,
        "llm_max_retries": 6,  # free tier + 503 «model overloaded»
    },
    "anthropic": {
        "llm_base_url": "",  # не нужен: anthropic SDK знает свой endpoint
        "llm_model": "claude-opus-5-5",  # дешевле: LLM_MODEL=claude-haiku-5-5
        "llm_reasoning_effort": "low",  # thinking у текущих Claude не выключается; effort = его глубина
        "llm_reasoning_tokens": 2048,
        "llm_max_retries": 4,
    },
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Провайдер меняется одной строкой в .env: LLM_PROVIDER=ollama|groq|gemini|anthropic. Код не трогаем.
    llm_provider: LLMProvider = "ollama"
    # Ключи хранятся по провайдеру, чтобы переключаться без копирования. SecretStr не печатается в логах.
    groq_api_key: SecretStr | None = None
    gemini_api_key: SecretStr | None = None
    anthropic_api_key: SecretStr | None = None

    # Значения ниже берутся из пресета провайдера, если не заданы в .env явно.
    llm_base_url: str = ""
    llm_api_key: SecretStr = SecretStr("ollama")
    llm_model: str = ""
    # qwen3 в Ollama: "none" выключает thinking. gpt-oss на Groq принимает только low/medium/high.
    llm_reasoning_effort: str | None = None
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

    @model_validator(mode="after")
    def apply_provider_preset(self) -> Self:
        explicit = self.model_fields_set  # поля, которые реально пришли из .env / окружения
        for field, value in PROVIDER_PRESETS[self.llm_provider].items():
            if field not in explicit:
                setattr(self, field, value)
        if "llm_api_key" not in explicit and self.llm_provider != "ollama":
            key = {
                "groq": self.groq_api_key,
                "gemini": self.gemini_api_key,
                "anthropic": self.anthropic_api_key,
            }[self.llm_provider]
            if key is None:
                raise ValueError(f"LLM_PROVIDER={self.llm_provider} needs {self.llm_provider.upper()}_API_KEY in .env")
            self.llm_api_key = key
        return self


settings = Settings()

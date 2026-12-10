from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    llm_base_url: str = "http://localhost:11434/v1"
    llm_api_key: str = "ollama"
    llm_model: str  # без дефолта — обязательная
    embedding_model: str = "embeddinggemma"
    site_base_url: str = "https://chowaniak-school.pl"
    # Сколько chunks отдаём модели. Меньше — быстрее (короче prompt), но выше риск промаха retrieval.
    rag_top_k: int = 8
    # С каких сайтов браузер может звать API. "*" — для демо на любом сайте;
    # в проде — только домен школы: CORS_ORIGINS='["https://chowaniak-school.pl"]'
    cors_origins: list[str] = ["*"]


settings = Settings()

import pytest
from pydantic import ValidationError

from app.config import Settings


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    # conftest задаёт LLM_MODEL для остальных тестов; здесь проверяем пресеты без него
    monkeypatch.delenv("LLM_MODEL", raising=False)


def make(**values) -> Settings:
    return Settings(_env_file=None, **values)


def test_default_provider_is_local_ollama():
    settings = make()
    assert settings.llm_base_url == "http://localhost:11434/v1"
    assert settings.llm_model == "qwen3-8b-16k"
    assert settings.llm_reasoning_effort == "none"


def test_groq_preset_uses_groq_key():
    settings = make(llm_provider="groq", groq_api_key="gsk_test")
    assert settings.llm_base_url == "https://api.groq.com/openai/v1"
    assert settings.llm_model == "openai/gpt-oss-120b"
    assert settings.llm_api_key.get_secret_value() == "gsk_test"


def test_explicit_values_override_preset():
    settings = make(llm_provider="gemini", gemini_api_key="g_test", llm_model="gemini-3.8-flash")
    assert settings.llm_model == "gemini-3.8-flash"
    assert settings.llm_reasoning_effort == "low"  # остальное — из пресета


def test_missing_provider_key_fails_at_startup():
    with pytest.raises(ValidationError, match="GEMINI_API_KEY"):
        make(llm_provider="gemini")


def test_anthropic_preset_uses_anthropic_key():
    settings = make(llm_provider="anthropic", anthropic_api_key="sk-ant-test")
    assert settings.llm_model == "claude-opus-5-5"
    assert settings.llm_api_key.get_secret_value() == "sk-ant-test"

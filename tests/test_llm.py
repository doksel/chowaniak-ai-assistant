import asyncio
from types import SimpleNamespace

import anthropic
import httpx
import httpx2
import pytest
from openai import InternalServerError, RateLimitError

from app import llm
from app.errors import AIServiceUnavailableError


def rate_limit_error(retry_after: str = "2") -> RateLimitError:
    response = httpx.Response(429, headers={"retry-after": retry_after}, request=httpx.Request("POST", "http://llm"))
    return RateLimitError("rate limited", response=response, body=None)


def ok_response(text: str):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=text))],
        usage=SimpleNamespace(prompt_tokens=10, completion_tokens=2),
    )


@pytest.fixture
def no_sleep(monkeypatch):
    slept: list[float] = []

    async def fake_sleep(seconds):
        slept.append(seconds)

    monkeypatch.setattr(llm.asyncio, "sleep", fake_sleep)
    return slept


def fake_create(outcomes):
    async def create(**kwargs):
        outcome = outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    return create


def test_retries_429_and_reports_wait(monkeypatch, no_sleep):
    monkeypatch.setattr(llm.client.chat.completions, "create", fake_create([rate_limit_error("2"), ok_response("hi")]))
    completion = asyncio.run(llm.complete("s", "u"))
    assert completion.text == "hi"
    assert completion.rate_limit_wait_s == pytest.approx(2.5)
    assert no_sleep == [2.5]


def test_gives_up_after_max_retries(monkeypatch, no_sleep):
    monkeypatch.setattr(llm.settings, "llm_max_retries", 1)
    monkeypatch.setattr(llm.client.chat.completions, "create", fake_create([rate_limit_error(), rate_limit_error()]))
    with pytest.raises(AIServiceUnavailableError):
        asyncio.run(llm.complete("s", "u"))


def test_does_not_wait_for_daily_limit(monkeypatch, no_sleep):
    monkeypatch.setattr(llm.client.chat.completions, "create", fake_create([rate_limit_error("3600")]))
    with pytest.raises(AIServiceUnavailableError, match="3600"):
        asyncio.run(llm.complete("s", "u"))
    assert no_sleep == []


def overloaded_error() -> InternalServerError:
    response = httpx.Response(503, request=httpx.Request("POST", "http://llm"))
    return InternalServerError("model overloaded", response=response, body=None)


def test_retries_overloaded_model_with_backoff(monkeypatch, no_sleep):
    monkeypatch.setattr(llm.settings, "llm_max_retries", 3)
    outcomes = [overloaded_error(), overloaded_error(), ok_response("hi")]
    monkeypatch.setattr(llm.client.chat.completions, "create", fake_create(outcomes))
    assert asyncio.run(llm.complete("s", "u")).text == "hi"
    assert no_sleep == [1.0, 2.0]


def test_overloaded_model_gives_up_as_unavailable(monkeypatch, no_sleep):
    monkeypatch.setattr(llm.settings, "llm_max_retries", 1)
    monkeypatch.setattr(llm.client.chat.completions, "create", fake_create([overloaded_error(), overloaded_error()]))
    with pytest.raises(AIServiceUnavailableError):
        asyncio.run(llm.complete("s", "u"))


def anthropic_response(text: str):
    return SimpleNamespace(
        content=[SimpleNamespace(type="thinking", thinking=""), SimpleNamespace(type="text", text=text)],
        usage=SimpleNamespace(input_tokens=100, output_tokens=7),
    )


def anthropic_overloaded_error() -> anthropic.OverloadedError:
    response = httpx2.Response(529, request=httpx2.Request("POST", "http://claude"))
    return anthropic.OverloadedError("overloaded", response=response, body=None)


def test_anthropic_provider_reads_only_text_blocks(monkeypatch, no_sleep):
    monkeypatch.setattr(llm.settings, "llm_provider", "anthropic")
    sent: dict = {}

    async def create(**kwargs):
        sent.update(kwargs)
        return anthropic_response('```json\n{"intent": "question"}\n```')

    monkeypatch.setattr(llm.anthropic_client.messages, "create", create)
    completion = asyncio.run(llm.complete("s", "u", json_mode=True))
    assert completion.text == '{"intent": "question"}'  # thinking-блок пропущен, ```json снят
    assert (completion.prompt_tokens, completion.completion_tokens) == (100, 7)
    assert "temperature" not in sent  # Claude отклоняет sampling-параметры
    assert sent["system"] == "s"


def test_anthropic_overloaded_is_retried(monkeypatch, no_sleep):
    monkeypatch.setattr(llm.settings, "llm_provider", "anthropic")
    outcomes = [anthropic_overloaded_error(), anthropic_response("hi")]
    monkeypatch.setattr(llm.anthropic_client.messages, "create", fake_create(outcomes))
    assert asyncio.run(llm.complete("s", "u")).text == "hi"
    assert no_sleep == [1.0]


def test_plain_text_is_not_touched_by_fence_stripping():
    assert llm.strip_code_fence("Ціна 150 zł") == "Ціна 150 zł"


def gemini_rate_limit_error(retry_delay: str | None) -> RateLimitError:
    details = [{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": retry_delay}] if retry_delay else []
    body = [{"error": {"code": 429, "message": "You exceeded your current quota", "details": details}}]
    response = httpx.Response(429, json=body, request=httpx.Request("POST", "http://llm"))
    return RateLimitError("Error code: 429", response=response, body=body)


def test_gemini_retry_delay_from_body():
    assert llm.retry_after_seconds(gemini_rate_limit_error("32s")) == pytest.approx(32.5)
    assert llm.provider_message(gemini_rate_limit_error("32s")) == "You exceeded your current quota"


def test_exponential_backoff_without_any_hint():
    assert [llm.retry_after_seconds(gemini_rate_limit_error(None), attempt) for attempt in range(3)] == [5.0, 10.0, 20.0]

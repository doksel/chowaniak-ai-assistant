import asyncio
from types import SimpleNamespace

import httpx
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

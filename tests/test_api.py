from fastapi.testclient import TestClient

from app import main
from app.errors import AIServiceUnavailableError

client = TestClient(main.app)


def test_chat_returns_answer_and_allows_cross_origin(monkeypatch):
    async def fake_answer(question, page_language):
        return {"answer": "ok", "sources": [], "language": page_language, "answered_from_sources": False}

    monkeypatch.setattr(main, "answer", fake_answer)
    response = client.post(
        "/chat", json={"question": "string", "page_language": "ru"}, headers={"Origin": "https://example.com"}
    )
    assert response.status_code == 200
    assert response.json()["language"] == "ru"
    assert response.headers["access-control-allow-origin"] == "*"


def test_cors_preflight():
    response = client.options(
        "/chat",
        headers={
            "Origin": "https://example.com",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert response.status_code == 200


def test_internal_error_details_do_not_leak(monkeypatch):
    async def broken(question, page_language):
        raise AIServiceUnavailableError("ollama at localhost:11434 refused")

    monkeypatch.setattr(main, "answer", broken)
    response = client.post("/chat", json={"question": "Скільки коштує?"})
    assert response.status_code == 503
    assert "11434" not in response.text


def test_rejects_unknown_page_language():
    assert client.post("/chat", json={"question": "Hello", "page_language": "en"}).status_code == 422


def test_serves_widget_and_demo():
    widget = client.get("/widget.js")
    assert widget.status_code == 200
    assert "javascript" in widget.headers["content-type"]
    assert client.get("/demo").status_code == 200

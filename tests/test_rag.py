import asyncio

import pytest

from app import rag
from app.llm import Completion

CHUNKS = [
    {"id": "a-0", "title": "Exam", "url": "https://x/uk/page/egzamin", "text": "..."},
    {"id": "a-1", "title": "Exam", "url": "https://x/uk/page/egzamin", "text": "..."},
    {"id": "b-0", "title": "Contacts", "url": "https://x/uk/page/contacts", "text": "..."},
]


def test_cited_sources_deduplicates_pages_and_ignores_bad_numbers():
    assert rag.cited_sources([2, 1, 3, 99, 0], CHUNKS) == [
        {"title": "Exam", "url": "https://x/uk/page/egzamin"},
        {"title": "Contacts", "url": "https://x/uk/page/contacts"},
    ]


def test_clean_answer_text_strips_markers():
    assert rag.clean_answer_text("Коштує 150 євро [1], [2]. Адреса [3].") == "Коштує 150 євро. Адреса."


def test_clean_answer_text_normalizes_unicode_spaces_and_hyphens():
    assert rag.clean_answer_text("+48\u202f727\u00a0777 775, 31\u2011072") == "+48 727 777 775, 31-072"


def test_invalid_json_is_shown_as_text_and_not_grounded():
    parsed = rag.parse_rag_answer("not json")
    assert parsed.answer == "not json"
    assert parsed.missing


def fake_llm(raw: str):
    async def complete(system, user, **kwargs):
        if kwargs.get("max_tokens") == 20:  # router
            return Completion('{"intent": "question"}')
        return Completion(raw, prompt_tokens=100, completion_tokens=10)

    return complete


@pytest.fixture
def no_search(monkeypatch):
    monkeypatch.setattr(rag, "search", lambda question, limit: CHUNKS)


async def run(monkeypatch, raw: str, question: str = "Скільки коштує іспит?"):
    monkeypatch.setattr(rag, "complete", fake_llm(raw))
    monkeypatch.setattr("app.router.complete", fake_llm(raw))
    return await rag.answer(question)


def test_answer_with_sources_is_grounded(monkeypatch, no_search):
    result = asyncio.run(run(monkeypatch, '{"answer": "150 євро [1]", "sources": [1], "missing": ""}'))
    assert result["answer"] == "150 євро"
    assert result["sources"] == [{"title": "Exam", "url": "https://x/uk/page/egzamin"}]
    assert result["answered_from_sources"] is True


def test_claim_without_sources_gets_manager_contact(monkeypatch, no_search):
    raw = '{"answer": "Ні, японської немає.", "sources": [], "missing": ""}'
    result = asyncio.run(run(monkeypatch, raw, "Чи є курси японської?"))
    assert result["answered_from_sources"] is False
    assert "+48 727 777 775" in result["answer"]


def test_contact_line_follows_question_language(monkeypatch, no_search):
    raw = '{"answer": "Nie ma.", "sources": [], "missing": "kurs japońskiego"}'
    result = asyncio.run(run(monkeypatch, raw, "Czy jest kurs japońskiego?"))
    assert result["language"] == "pl"
    assert "chowaniak-school.pl/page/rejestracja-online" in result["answer"]


def test_partial_answer_with_source_gets_manager_contact(monkeypatch, no_search):
    raw = '{"answer": "Ціни паспорта немає, свідоцтво 100 PLN.", "sources": [1], "missing": "ціна перекладу паспорта"}'
    result = asyncio.run(run(monkeypatch, raw, "Скільки коштує переклад паспорта?"))
    assert result["answered_from_sources"] is False
    assert result["sources"]  # источник всё равно показываем
    assert "+48 727 777 775" in result["answer"]

import asyncio
import re
from datetime import date

from pydantic import BaseModel, ValidationError

from app.llm import complete
from app.prompts import SYSTEM_PROMPT, build_user_message
from app.router import classify
from app.search import search

TOP_K = 8
CITATION_PATTERN = re.compile(r"\[(\d+)\]")

REGISTRATION_URL = "https://chowaniak-school.pl/uk/page/rejestracja-online"

FALLBACK_ANSWERS = {
    "greeting": (
        "Вітаю! Я асистент Centrum Edukacyjne Chowaniak. Чим можу допомогти? "
        "Можу розповісти про курси польської, державні іспити та telc, вступ до ВНЗ і присяжні переклади."
    ),
    "off_topic": (
        "З цим, на жаль, не допоможу: я відповідаю на питання про Centrum Edukacyjne Chowaniak. "
        f"Для консультації телефонуйте +48 727 777 775 або залиште заявку: {REGISTRATION_URL}"
    ),
    "unclear": (
        "Не зовсім зрозумів ваше повідомлення. Уточніть, будь ласка, що вас цікавить, "
        "або телефонуйте +48 727 777 775."
    ),
}

CONTACT_LINES = {
    "uk": f"Точну інформацію підкаже менеджер: +48 727 777 775 або заявка {REGISTRATION_URL}",
    "ru": f"Точную информацию подскажет менеджер: +48 727 777 775 или заявка {REGISTRATION_URL}",
    "pl": f"Szczegóły przekaże menedżer: +48 727 777 775 lub zgłoszenie {REGISTRATION_URL}",
}


class RagAnswer(BaseModel):
    answer: str
    answered_from_sources: bool
    language: str = "uk"


def parse_rag_answer(raw: str) -> RagAnswer:
    try:
        return RagAnswer.model_validate_json(raw)
    except ValidationError:
        return RagAnswer(answer=raw, answered_from_sources=True)  # fail-open: показываем текст как есть


def cited_sources(answer_text: str, chunks: list[dict]) -> list[dict]:
    cited_numbers = {int(number) for number in CITATION_PATTERN.findall(answer_text)}
    sources: list[dict] = []
    seen_urls: set[str] = set()

    for number, chunk in enumerate(chunks, start=1):
        if number in cited_numbers and chunk["url"] not in seen_urls:
            seen_urls.add(chunk["url"])
            sources.append({"title": chunk["title"], "url": chunk["url"]})
    return sources


async def answer(question: str) -> dict:
    intent = await classify(question)
    if intent != "question":
        return {"answer": FALLBACK_ANSWERS[intent], "sources": [], "chunks": [], "intent": intent}

    chunks = await asyncio.to_thread(search, question, TOP_K)

    system = SYSTEM_PROMPT.format(today=date.today().isoformat())
    raw = await complete(system, build_user_message(question, chunks), json_mode=True)
    parsed = parse_rag_answer(raw)

    text = parsed.answer
    if not parsed.answered_from_sources:
        text += "\n\n" + CONTACT_LINES.get(parsed.language, CONTACT_LINES["uk"])

    return {
        "answer": text,
        "sources": cited_sources(parsed.answer, chunks),
        "chunks": chunks,
        "intent": intent,
        "answered_from_sources": parsed.answered_from_sources,
    }
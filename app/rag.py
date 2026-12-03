import asyncio
import re
from datetime import date

from app.llm import complete
from app.prompts import SYSTEM_PROMPT, build_user_message
from app.search import search
from app.router import classify

TOP_K = 8
CITATION_PATTERN = re.compile(r"\[(\d+)\]")


FALLBACK_ANSWERS = {
    "greeting": (
        "Вітаю! Я асистент Centrum Edukacyjne Chowaniak. Чим можу допомогти? "
        "Можу розповісти про курси польської, державні іспити та telc, вступ до ВНЗ і присяжні переклади."
    ),
    "off_topic": (
        "З цим, на жаль, не допоможу: я відповідаю на питання про Centrum Edukacyjne Chowaniak. "
        "Для консультації телефонуйте +48 727 777 775 або залиште заявку: "
        "https://chowaniak-school.pl/uk/page/rejestracja-online"
    ),
    "unclear": (
        "Не зовсім зрозумів ваше повідомлення. Уточніть, будь ласка, що вас цікавить, "
        "або телефонуйте +48 727 777 775."
    ),
}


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
    text = await complete(system, build_user_message(question, chunks))

    return {"answer": text, "sources": cited_sources(text, chunks), "chunks": chunks}
import asyncio
import logging
import re
import time
from datetime import date

from pydantic import BaseModel, ValidationError

from app.config import settings
from app.dates import mark_past_dates, today_local
from app.language import DEFAULT_LANGUAGE, LANGUAGE_NAMES, Language, detect_language
from app.llm import complete
from app.prompts import SYSTEM_PROMPT, build_user_message
from app.router import classify
from app.search import search

logger = logging.getLogger(__name__)

# gpt-oss пишет «727 777 775» через узкие неразрывные пробелы и «31‑072» через U+2011:
# выглядит так же, но ломает поиск по тексту, копирование и tel:-ссылки.
UNICODE_LOOKALIKES = str.maketrans({"\u00a0": " ", "\u202f": " ", "\u2009": " ", "\u2007": " ", "\u2011": "-", "\u2010": "-"})
CITATION_MARKER = re.compile(r"\s*\[\d+\](?:\s*,\s*\[\d+\])*")

PHONE = "+48 727 777 775"
REGISTRATION_URLS: dict[Language, str] = {
    "uk": "https://chowaniak-school.pl/uk/page/rejestracja-online",
    "ru": "https://chowaniak-school.pl/ru/page/rejestracja-online",
    "pl": "https://chowaniak-school.pl/page/rejestracja-online",
}

FALLBACK_ANSWERS: dict[str, dict[Language, str]] = {
    "greeting": {
        "uk": "Вітаю! Я асистент Centrum Edukacyjne Chowaniak. Чим можу допомогти? "
        "Можу розповісти про курси польської, державні іспити та telc, вступ до ВНЗ і присяжні переклади.",
        "ru": "Здравствуйте! Я ассистент Centrum Edukacyjne Chowaniak. Чем могу помочь? "
        "Могу рассказать о курсах польского, государственных экзаменах и telc, поступлении в вузы и присяжных переводах.",
        "pl": "Dzień dobry! Jestem asystentem Centrum Edukacyjnego Chowaniak. W czym mogę pomóc? "
        "Mogę opowiedzieć o kursach polskiego, egzaminach państwowych i telc, rekrutacji na studia i tłumaczeniach przysięgłych.",
    },
    "off_topic": {
        "uk": "З цим, на жаль, не допоможу: я відповідаю на питання про Centrum Edukacyjne Chowaniak. "
        f"Для консультації телефонуйте {PHONE} або залиште заявку: {REGISTRATION_URLS['uk']}",
        "ru": "С этим, к сожалению, не помогу: я отвечаю на вопросы о Centrum Edukacyjne Chowaniak. "
        f"Для консультации звоните {PHONE} или оставьте заявку: {REGISTRATION_URLS['ru']}",
        "pl": "Niestety, w tym nie pomogę: odpowiadam na pytania o Centrum Edukacyjne Chowaniak. "
        f"Zadzwoń {PHONE} lub zostaw zgłoszenie: {REGISTRATION_URLS['pl']}",
    },
    "unclear": {
        "uk": f"Не зовсім зрозумів ваше повідомлення. Уточніть, будь ласка, що вас цікавить, або телефонуйте {PHONE}.",
        "ru": f"Не совсем понял ваше сообщение. Уточните, пожалуйста, что вас интересует, или звоните {PHONE}.",
        "pl": f"Nie do końca rozumiem wiadomość. Doprecyzuj, proszę, czego szukasz, lub zadzwoń {PHONE}.",
    },
}

CONTACT_LINES: dict[Language, str] = {
    "uk": f"Точну інформацію підкаже менеджер: {PHONE} або заявка {REGISTRATION_URLS['uk']}",
    "ru": f"Точную информацию подскажет менеджер: {PHONE} или заявка {REGISTRATION_URLS['ru']}",
    "pl": f"Szczegóły przekaże menedżer: {PHONE} lub zgłoszenie {REGISTRATION_URLS['pl']}",
}


class RagAnswer(BaseModel):
    answer: str
    sources: list[int] = []
    # Что из вопроса не нашлось в источниках. Текстовое поле вместо true/false:
    # маленькой модели проще назвать пробел, чем правильно выставить флаг на частичном ответе.
    missing: str = ""


def parse_rag_answer(raw: str) -> RagAnswer:
    try:
        return RagAnswer.model_validate_json(raw)
    except ValidationError:
        logger.warning("Unparseable model output (expected JSON): %.300s", raw)
        # fail-open: показываем текст, но без источников → код добавит контакт менеджера
        return RagAnswer(answer=raw, sources=[], missing="unparseable model output")


def clean_answer_text(text: str) -> str:
    return CITATION_MARKER.sub("", text.translate(UNICODE_LOOKALIKES)).strip()


def cited_sources(numbers: list[int], chunks: list[dict]) -> list[dict]:
    """Номера источников из JSON → уникальные страницы. Несуществующие номера игнорируем."""
    sources: list[dict] = []
    seen_urls: set[str] = set()
    for number in sorted(set(numbers)):
        if not 1 <= number <= len(chunks):
            continue
        chunk = chunks[number - 1]
        if chunk["url"] not in seen_urls:
            seen_urls.add(chunk["url"])
            sources.append({"title": chunk["title"], "url": chunk["url"]})
    return sources


async def answer(question: str, page_language: Language = DEFAULT_LANGUAGE, today: date | None = None) -> dict:
    """today можно передать явно — так эвалы с датами не зависят от реального календаря."""
    today = today or today_local()
    language = detect_language(question, fallback=page_language)
    timings: dict[str, float] = {}

    started = time.perf_counter()
    intent = await classify(question)
    timings["router_s"] = time.perf_counter() - started
    if intent != "question":
        return {
            "answer": FALLBACK_ANSWERS[intent][language],
            "sources": [],
            "chunks": [],
            "intent": intent,
            "language": language,
            "answered_from_sources": False,
            "timings": timings,
        }

    started = time.perf_counter()
    chunks = await asyncio.to_thread(search, question, settings.rag_top_k)
    timings["search_s"] = time.perf_counter() - started

    system = SYSTEM_PROMPT.format(today=today.isoformat())
    # В prompt — копии chunks с метками [PAST]; в ответ API и эвалам уходят исходные chunks.
    prompt_chunks = [{**chunk, "text": mark_past_dates(chunk["text"], today)} for chunk in chunks]
    started = time.perf_counter()
    completion = await complete(
        system, build_user_message(question, prompt_chunks, LANGUAGE_NAMES[language]), json_mode=True
    )
    timings["llm_s"] = time.perf_counter() - started
    timings["prompt_tokens"] = completion.prompt_tokens
    timings["completion_tokens"] = completion.completion_tokens
    timings["rate_limit_wait_s"] = completion.rate_limit_wait_s
    parsed = parse_rag_answer(completion.text)

    sources = cited_sources(parsed.sources, chunks)
    # Обоснован = есть источник и модель не назвала пробел. «Ні, японської немає» без ссылки
    # и «цены паспорта нет, но свидетельство стоит 100 PLN» → контакт менеджера.
    grounded = bool(sources) and not parsed.missing.strip()

    text = clean_answer_text(parsed.answer)
    if not grounded:
        text += "\n\n" + CONTACT_LINES[language]

    return {
        "answer": text,
        "sources": sources,
        "chunks": chunks,
        "intent": intent,
        "language": language,
        "answered_from_sources": grounded,
        "timings": timings,
    }

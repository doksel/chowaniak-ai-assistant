"""Детерминированное определение языка вопроса (uk / ru / pl).

Маленькая модель путает язык ответа (польский вопрос → русский ответ),
поэтому язык определяем в коде и явно передаём в prompt.
"""
import re
from typing import Literal

Language = Literal["uk", "ru", "pl"]
LANGUAGES: tuple[Language, ...] = ("uk", "ru", "pl")
DEFAULT_LANGUAGE: Language = "uk"

LANGUAGE_NAMES: dict[Language, str] = {"uk": "Ukrainian", "ru": "Russian", "pl": "Polish"}

UKRAINIAN_LETTERS = re.compile(r"[іїєґІЇЄҐ']")
RUSSIAN_LETTERS = re.compile(r"[ыэъёЫЭЪЁ]")
CYRILLIC = re.compile(r"[а-яА-Я]")
# Частые слова без «особых» букв: «Как с вами связаться?» иначе не различить.
RUSSIAN_WORDS = re.compile(
    r"\b(как|где|что|сколько|когда|есть|можно|вы|вас|какие|нужно|или|для|с|чего|мне|меня|это|его|уже|только|тоже|если|ли)\b",
    re.IGNORECASE,
)
UKRAINIAN_WORDS = re.compile(
    r"\b(як|де|що|скільки|коли|є|можна|ви|вас|які|потрібно|чи|або|для|з|чого|мені|мене|це|його|вже|тільки|також|якщо)\b",
    re.IGNORECASE,
)
POLISH_LETTERS = re.compile(r"[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ]")
POLISH_WORDS = re.compile(
    r"\b(ile|jak|jest|czy|kurs|kosztuje|gdzie|kiedy|dla|egzamin|jaki|jakie|mozna|prosze|dzien dobry)\b",
    re.IGNORECASE,
)


def detect_language(text: str, fallback: Language = DEFAULT_LANGUAGE) -> Language:
    """Буквы, которых нет в соседних языках, решают; иначе — fallback (язык страницы)."""
    if CYRILLIC.search(text):
        ukrainian = len(UKRAINIAN_LETTERS.findall(text)) * 2 + len(UKRAINIAN_WORDS.findall(text))
        russian = len(RUSSIAN_LETTERS.findall(text)) * 2 + len(RUSSIAN_WORDS.findall(text))
        if ukrainian > russian:
            return "uk"
        if russian > ukrainian:
            return "ru"
        return fallback if fallback in ("uk", "ru") else "uk"

    if POLISH_LETTERS.search(text) or POLISH_WORDS.search(text):
        return "pl"
    return fallback

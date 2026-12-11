"""Пометка прошедших дат в тексте источников.

Модель получает «Today is ...» в prompt, но всё равно называет прошедшую дату «ближайшей»
(живой вопрос 2026-12-11 → «5–6 грудня 2026»). Сравнение дат — детерминированная задача,
поэтому её решает код: каждая дата с годом, которая уже прошла, получает метку [PAST].
"""
import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.config import settings

PAST_MARK = " [PAST]"

UKRAINIAN_MONTHS = {
    "січня": 1, "лютого": 2, "березня": 3, "квітня": 4, "травня": 5, "червня": 6,
    "липня": 7, "серпня": 8, "вересня": 9, "жовтня": 10, "листопада": 11, "грудня": 12,
}

# «5–6 грудня 2026», «12-13 червня 2027», «16 січня 2027 р.» — сравниваем по последнему дню диапазона.
DATE_PATTERN = re.compile(
    r"\b(\d{1,2})(?:\s*[–-]\s*(\d{1,2}))?\s+(" + "|".join(UKRAINIAN_MONTHS) + r")\s+(\d{4})(?:\s*р\.)?",
    re.IGNORECASE,
)


def today_local() -> date:
    return datetime.now(ZoneInfo(settings.timezone)).date()


def mark_past_dates(text: str, today: date) -> str:
    def mark(match: re.Match) -> str:
        last_day = int(match.group(2) or match.group(1))
        month = UKRAINIAN_MONTHS[match.group(3).lower()]
        try:
            is_past = date(int(match.group(4)), month, last_day) < today
        except ValueError:  # «31 лютого» — не трогаем
            return match.group(0)
        return match.group(0) + PAST_MARK if is_past else match.group(0)

    return DATE_PATTERN.sub(mark, text)

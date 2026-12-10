import pytest

from app.language import detect_language


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Скільки коштує іспит B1?", "uk"),
        ("Як з вами зв'язатися?", "uk"),
        ("Сколько стоит курс польского B1 для взрослых?", "ru"),
        ("Как с вами связаться?", "ru"),
        ("Ile kosztuje kurs polskiego dla dorosłych?", "pl"),
        ("Jak mogę się z wami skontaktować?", "pl"),
        ("Що таке zerówka і для кого вона?", "uk"),
        # живые вопросы из виджета 2026-12-10: без ы/э/ё, раньше уходили в fallback (uk)
        ("хочу поступить в медицинский в Польше, с чего начать", "ru"),
        ("мне 16 лет, могу я сдать экзамен на B1 без родителей?", "ru"),
        ("сколько стоит перевод диплома присяжным переводчиком", "ru"),
        ("можна оплатити частинами?", "uk"),
        ("коли наступний іспит б2 і чи є ще місця", "uk"),
    ],
)
def test_detects_language_of_question(text, expected):
    assert detect_language(text) == expected


@pytest.mark.parametrize("fallback", ["uk", "ru", "pl"])
def test_uses_page_language_when_text_is_ambiguous(fallback):
    assert detect_language("string", fallback=fallback) == fallback

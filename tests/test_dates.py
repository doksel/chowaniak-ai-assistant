from datetime import date

from app.dates import mark_past_dates

TODAY = date(2026, 12, 11)


def test_marks_past_range_by_its_last_day():
    assert mark_past_dates("Іспит B1 | 5–6 грудня 2026, Краків", TODAY) == "Іспит B1 | 5–6 грудня 2026 [PAST], Краків"


def test_keeps_future_dates_unmarked():
    text = "6-7 березня 2027 (субота-неділя): рівні В1 та В2"
    assert mark_past_dates(text, TODAY) == text


def test_today_is_not_past():
    assert mark_past_dates("11 грудня 2026", TODAY) == "11 грудня 2026"


def test_range_still_running_is_not_past():
    assert mark_past_dates("10-12 грудня 2026", TODAY) == "10-12 грудня 2026"


def test_handles_year_suffix_and_lists():
    text = "- 16 січня 2027 р.\n- 6, 27 лютого 2027 р."
    assert mark_past_dates(text, date(2027, 1, 20)) == "- 16 січня 2027 р. [PAST]\n- 6, 27 лютого 2027 р."


def test_dates_without_year_are_left_alone():
    text = "6-7 березня (субота-неділя) відбудеться наступний іспит"
    assert mark_past_dates(text, date(2027, 6, 1)) == text

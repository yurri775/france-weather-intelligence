from datetime import date

import pytest

from ingestion.weather.history import scheduled_history_dates

RUN_DATE = date(2026, 12, 4)


def test_default_window_covers_seven_publishable_days():
    assert scheduled_history_dates(None, None, RUN_DATE) == (
        date(2026, 11, 21), date(2026, 11, 27),
    )


def test_manual_window_is_inclusive_and_can_cover_31_days():
    assert scheduled_history_dates("2026-10-28", "2026-11-27", RUN_DATE) == (
        date(2026, 10, 28), date(2026, 11, 27),
    )


@pytest.mark.parametrize(("start", "end", "reason"), [
    ("2026-11-27", None, "both start and end"),
    ("2026-11-25", "2026-11-28", "dates must be ordered"),
    ("2026-11-27", "2026-11-25", "dates must be ordered"),
    ("2026-10-27", "2026-11-27", "31 inclusive UTC days"),
])
def test_invalid_manual_window_is_rejected(start, end, reason):
    with pytest.raises(ValueError, match=reason):
        scheduled_history_dates(start, end, RUN_DATE)

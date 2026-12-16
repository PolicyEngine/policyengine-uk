from datetime import date, timedelta


def qualifying_week(year: int, month: int, monday: int) -> tuple[date, date]:
    """Return the first and last day of a week indexed by its Monday."""
    month_start = date(year, month, 1)
    days_to_monday = -month_start.weekday() % 7 + (monday - 1) * 7
    start = month_start + timedelta(days=days_to_monday)
    return start, start + timedelta(days=6)

import numpy as np


def calendar_day(dates):
    """Convert YYYYMMDD integers to NumPy calendar days."""
    dates = np.asarray(dates, dtype=np.int64)
    months = (dates // 10000 - 1970) * 12 + dates // 100 % 100 - 1
    return months.astype("datetime64[M]").astype("datetime64[D]") + (
        dates % 100 - 1
    ).astype("timedelta64[D]")


def first_monday_after_birthday(birth, age):
    """Find the first Monday in September strictly after the birthday."""
    year = birth // 10000 + age
    september = calendar_day(year * 10000 + 901)
    # 1 January 1970 was a Thursday, three days after Monday.
    monday = september + ((-september.astype(np.int64) - 3) % 7).astype(
        "timedelta64[D]"
    )
    birthday = calendar_day(year * 10000 + birth % 10000)
    next_september = calendar_day((year + 1) * 10000 + 901)
    next_monday = next_september + ((-next_september.astype(np.int64) - 3) % 7).astype(
        "timedelta64[D]"
    )
    return np.where(birthday < monday, monday, next_monday)

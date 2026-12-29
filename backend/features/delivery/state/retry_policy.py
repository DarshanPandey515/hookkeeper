from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

RETRY_DELAYS = (60, 300, 1800, 7200, 21600)


def retry_delay_seconds(failures: int, jitter_fraction: float, retry_after: float | None) -> float:
    if not 1 <= failures <= 5:
        raise ValueError("Only failures one through five can be retried.")
    if not 0 <= jitter_fraction <= 1:
        raise ValueError("The jitter fraction must be between zero and one.")
    scheduled = RETRY_DELAYS[failures - 1] * (0.8 + jitter_fraction * 0.4)
    if retry_after is None:
        return scheduled
    return min(21600.0, max(scheduled, retry_after))


def parse_retry_after(value: str | None, now: datetime) -> float | None:
    if value is None:
        return None
    if value.isdecimal():
        return min(float(value), 21600.0)
    try:
        date = parsedate_to_datetime(value)
        if date.tzinfo is None:
            date = date.replace(tzinfo=UTC)
        return min(21600.0, max(0.0, (date - now).total_seconds()))
    except (TypeError, ValueError, OverflowError):
        return None

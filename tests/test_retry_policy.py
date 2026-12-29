from datetime import UTC, datetime, timedelta
from email.utils import format_datetime

import pytest

from backend.features.delivery.state.retry_policy import parse_retry_after, retry_delay_seconds


@pytest.mark.parametrize("failure,base", [(1, 60), (2, 300), (3, 1800), (4, 7200), (5, 21600)])
def test_bounds_jitter_around_every_retry_delay(failure: int, base: int) -> None:
    assert retry_delay_seconds(failure, 0, None) == pytest.approx(base * 0.8)
    assert retry_delay_seconds(failure, 0.5, None) == pytest.approx(base)
    assert retry_delay_seconds(failure, 1, None) == pytest.approx(base * 1.2)


def test_honors_retry_after_without_exceeding_six_hours() -> None:
    now = datetime(2026, 12, 28, tzinfo=UTC)
    assert parse_retry_after("120", now) == 120
    assert parse_retry_after("999999", now) == 21600
    assert parse_retry_after(format_datetime(now + timedelta(minutes=5)), now) == 300
    assert parse_retry_after("not-a-date", now) is None
    assert retry_delay_seconds(1, 0.5, 120) == 120
    assert retry_delay_seconds(1, 0.5, 10) == 60


def test_invalid_retry_budget_is_rejected() -> None:
    with pytest.raises(ValueError):
        retry_delay_seconds(6, 0.5, None)
    with pytest.raises(ValueError):
        retry_delay_seconds(1, 1.5, None)

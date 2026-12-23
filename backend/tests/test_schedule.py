from datetime import date
from typing import Any

import pytest

from allot.models import Schedule


def schedule(count: int, unit: Any, start: str, end: str | None = None) -> Schedule:
    return Schedule(interval_count=count, interval_unit=unit, start_date=start, end_date=end)


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        ("2027-01-08", True),
        ("2027-01-22", True),
        ("2027-12-24", True),  # 25 paydays later.
        ("2027-01-15", False),  # The week in between.
        ("2027-01-21", False),
        ("2026-12-25", False),  # Two weeks before the first one.
    ],
)
def test_biweekly(day: str, expected: bool) -> None:
    assert schedule(2, "week", "2027-01-08").occurs_on(date.fromisoformat(day)) is expected


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        ("2027-11-15", True),
        ("2028-02-15", True),  # Across a new year.
        ("2027-12-15", False),
        ("2028-02-14", False),
        ("2027-08-15", False),
    ],
)
def test_quarterly(day: str, expected: bool) -> None:
    assert schedule(3, "month", "2027-11-15").occurs_on(date.fromisoformat(day)) is expected


@pytest.mark.parametrize("day", ["2027-02-28", "2027-03-01"])
def test_short_months_have_no_occurrence_until_a_rule_is_chosen(day: str) -> None:
    monthly = schedule(1, "month", "2027-01-31")

    assert not monthly.occurs_on(date.fromisoformat(day))
    assert monthly.occurs_on(date(2027, 3, 31))


def test_end_date_is_the_last_day_included() -> None:
    weekly = schedule(1, "week", "2027-01-01", "2027-01-15")

    assert weekly.occurs_on(date(2027, 1, 15))
    assert not weekly.occurs_on(date(2027, 1, 22))


@pytest.mark.parametrize(
    ("month", "expected"),
    [
        ("2026-12", False),
        ("2027-01", True),  # Starts on the last day.
        ("2027-02", True),
        ("2027-03", True),  # Ends on the first day.
        ("2027-04", False),
    ],
)
def test_applies_in_months_that_overlap_its_dates(month: str, expected: bool) -> None:
    assert schedule(1, "month", "2027-01-31", "2027-03-01").applies_in_month(month) is expected


def test_without_an_end_date_it_keeps_applying() -> None:
    assert schedule(1, "month", "2027-01-31").applies_in_month("2040-06")

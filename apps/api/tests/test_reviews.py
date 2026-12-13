from datetime import UTC, date, datetime, timedelta

import pytest

from app.reviews import MASTERED, schedule, streak

NOW = datetime(2026, 12, 13, 10, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    ("step", "correct", "new_step", "days"),
    [
        (0, False, 0, 1),  # wrong → again tomorrow
        (2, False, 0, 1),  # wrong late in the cycle → start over
        (0, True, 1, 3),
        (1, True, 2, 7),
    ],
)
def test_schedule(step: int, correct: bool, new_step: int, days: int) -> None:
    assert schedule(step, correct, NOW) == (new_step, NOW + timedelta(days=days))


def test_right_after_seven_day_review_is_mastered() -> None:
    assert schedule(2, True, NOW) == (MASTERED, None)


def test_full_cycle_1_3_7() -> None:
    step, due = schedule(0, False, NOW)  # saved after a wrong quiz answer
    gaps = [due - NOW]
    while due is not None:
        prev = due
        step, due = schedule(step, True, prev)
        if due:
            gaps.append(due - prev)
    assert [g.days for g in gaps] == [1, 3, 7] and step == MASTERED


TODAY = date(2026, 12, 13)


def _d(*ago: int) -> list[date]:
    return [TODAY - timedelta(days=n) for n in ago]


@pytest.mark.parametrize(
    ("days", "expected"),
    [
        ([], 0),
        (_d(0), 1),
        (_d(0, 1, 2), 3),
        (_d(1, 2), 2),  # nothing yet today: yesterday's streak still counts
        (_d(0, 2, 3), 1),  # gap breaks it
        (_d(2, 3), 0),  # missed yesterday
    ],
)
def test_streak(days: list[date], expected: int) -> None:
    assert streak(days, TODAY) == expected

"""Spaced repetition and streak rules (spec 007). Pure functions, no database."""

from collections.abc import Iterable
from datetime import date, datetime, timedelta

# Days until the next review after reaching step 0, 1, 2. Step 3 = mastered.
INTERVALS = (1, 3, 7)
MASTERED = len(INTERVALS)


def schedule(step: int, correct: bool, now: datetime) -> tuple[int, datetime | None]:
    """Return (new step, next review time). Wrong → start over; right → next interval."""
    if not correct:
        return 0, now + timedelta(days=INTERVALS[0])
    new = step + 1
    if new >= MASTERED:
        return MASTERED, None
    return new, now + timedelta(days=INTERVALS[new])


def streak(days: Iterable[date], today: date) -> int:
    """Consecutive active days ending today, or ending yesterday if today has no activity yet."""
    active = set(days)
    day = today if today in active else today - timedelta(days=1)
    count = 0
    while day in active:
        count += 1
        day -= timedelta(days=1)
    return count

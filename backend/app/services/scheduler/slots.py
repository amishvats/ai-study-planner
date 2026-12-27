from collections.abc import Iterable, Sequence
from datetime import date, time, timedelta

from app.services.scheduler.types import Slot, TimeBlock, from_min, to_min

Interval = tuple[int, int]   # (start_minute, end_minute) within one day


def _merge(intervals: list[Interval]) -> list[Interval]:
    merged: list[Interval] = []
    for a, b in sorted(intervals):
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    return merged


def _subtract(intervals: list[Interval], cut: Interval) -> list[Interval]:
    s, e = cut
    out: list[Interval] = []
    for a, b in intervals:
        if e <= a or s >= b:          # no overlap
            out.append((a, b))
            continue
        if s > a:
            out.append((a, s))
        if e < b:
            out.append((e, b))
    return out


def build_free_slots(
    availability: Sequence[TimeBlock],
    college_hours: Sequence[TimeBlock],
    start: date,
    end: date,
    now: time | None = None,
    busy: Iterable[Slot] = (),
) -> list[Slot]:
    """Free study time = availability - college hours - already-booked sessions (- the past, for today)."""
    busy_by_date: dict[date, list[Interval]] = {}
    for b in busy:
        busy_by_date.setdefault(b.date, []).append((to_min(b.start), to_min(b.end)))

    slots: list[Slot] = []
    day = start
    while day <= end:
        wd = day.weekday()
        free = _merge([(to_min(b.start), to_min(b.end)) for b in availability if b.day == wd])
        for c in college_hours:
            if c.day == wd:
                free = _subtract(free, (to_min(c.start), to_min(c.end)))
        for cut in busy_by_date.get(day, []):
            free = _subtract(free, cut)
        if day == start and now is not None:
            free = _subtract(free, (0, to_min(now)))
        slots += [Slot(day, from_min(a), from_min(b)) for a, b in free if b > a]
        day += timedelta(days=1)
    return slots

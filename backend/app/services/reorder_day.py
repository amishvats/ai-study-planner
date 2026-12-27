"""Re-time one day's sessions after the student drags them into a new order.

Pure functions (no database): the router turns sessions into minute numbers and back.
"""

Interval = tuple[int, int]   # (start, end) in minutes since midnight


def merge_intervals(intervals: list[Interval]) -> list[Interval]:
    """Join intervals that overlap or touch: 18:00-19:00 + 19:00-20:00 -> 18:00-20:00."""
    merged: list[Interval] = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def reflow(durations: list[int], free: list[Interval]) -> list[int] | None:
    """Start times for sessions studied in the given order, packed into the free intervals.

    Each session starts right after the previous one. If it doesn't fit in what is left of the current free
    interval it moves to the start of the next one. Returns None when the sessions can't all be placed.
    """
    starts: list[int] = []
    i = 0
    cursor = free[0][0] if free else 0
    for d in durations:
        while i < len(free) and free[i][1] - cursor < d:
            i += 1
            cursor = free[i][0] if i < len(free) else cursor
        if i >= len(free):
            return None
        starts.append(cursor)
        cursor += d
    return starts

from datetime import date

from app.services.streaks import compute_streak

D = lambda n: date(2027, 1, n)  # noqa: E731


def test_no_activity():
    assert compute_streak(set(), D(10)) == (0, 0, None)


def test_done_today_counts_one():
    assert compute_streak({D(10)}, D(10)) == (1, 1, D(10))


def test_streak_is_alive_if_last_done_yesterday():
    assert compute_streak({D(8), D(9)}, D(10)) == (2, 2, D(9))


def test_streak_breaks_after_a_missed_day():
    assert compute_streak({D(7), D(8)}, D(10)) == (0, 2, D(8))


def test_gap_resets_current_but_keeps_longest():
    current, longest, _ = compute_streak({D(1), D(2), D(3), D(4), D(8), D(9)}, D(9))
    assert (current, longest) == (2, 4)


def test_several_sessions_on_one_day_count_once():
    assert compute_streak({D(10)}, D(10))[0] == 1

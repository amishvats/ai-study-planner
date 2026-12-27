"""Crash mode with a real time limit: "I have 2 hours" and "my exam is in 2 days"."""

from datetime import date, datetime, timedelta

from app.services.scheduler.crash import crash_window, plan_crash
from tests.scheduler.helpers import TODAY, block, every_day, subject, t, topic

SUBJ = [subject(1)]
BIG = [topic(i, 1, 120, pyq=100 - i * 10) for i in range(1, 7)]        # six 2-hour topics, #1 most important


def total(sessions) -> int:
    return sum(s.minutes for s in sessions)


def as_dt(d: date, tm) -> datetime:
    return datetime.combine(d, tm)


# ---- hours: study starts now and ignores the usual evening window ------------------------------

def test_two_hours_starts_now_even_outside_availability():
    r = plan_crash(SUBJ, BIG, every_day("18:00", "22:00"), [], TODAY, limit=("hours", 2), now=t("15:00"))
    ordered = sorted(r.sessions, key=lambda s: (s.date, s.start))
    assert ordered[0].date == TODAY and ordered[0].start == t("15:00")      # not 18:00
    assert total(r.sessions) == 120 and {s.topic_id for s in r.sessions} == {1}
    assert max(s.end for s in r.sessions) == t("17:00")


def test_hours_start_is_rounded_up_to_five_minutes():
    r = plan_crash(SUBJ, BIG, every_day(), [], TODAY, limit=("hours", 2), now=t("15:02"))
    ordered = sorted(r.sessions, key=lambda s: (s.date, s.start))
    assert ordered[0].start == t("15:05") and max(s.end for s in r.sessions) == t("17:05")


def test_hours_ignore_college_hours_but_respect_already_done_work():
    # college 15:00-16:00 would normally block it; done work 15:30-16:00 is real and stays blocked
    from app.services.scheduler.types import Slot
    r = plan_crash(SUBJ, [topic(1, 1, 30, pyq=10), topic(2, 1, 30, pyq=5)], every_day(), [block(0, "15:00", "16:00")], TODAY,
                   limit=("hours", 2), now=t("15:00"), busy=[Slot(TODAY, t("15:30"), t("16:00"))])
    assert all(not (s.start < t("16:00") and s.end > t("15:30")) for s in r.sessions)
    assert any(s.start == t("15:00") for s in r.sessions)


def test_hours_window_can_cross_midnight_and_never_overruns():
    r = plan_crash(SUBJ, [topic(i, 1, 30, pyq=10) for i in range(1, 9)], every_day(), [], TODAY, limit=("hours", 2), now=t("23:00"))
    start, end = as_dt(TODAY, t("23:00")), as_dt(TODAY, t("23:00")) + timedelta(hours=2)
    assert r.sessions
    for s in r.sessions:
        assert start <= as_dt(s.date, s.start) and as_dt(s.date, s.end) <= end


def test_the_chosen_topics_are_the_most_important_that_fit():
    r = plan_crash(SUBJ, BIG, every_day(), [], TODAY, limit=("hours", 4), now=t("10:00"))
    assert {s.topic_id for s in r.sessions} == {1, 2}
    assert sorted(r.unscheduled_topic_ids) == [3, 4, 5, 6]


def test_less_time_than_the_shortest_topic_is_explained_not_empty_handed():
    r = plan_crash(SUBJ, [topic(1, 1, 90, pyq=10)], every_day(), [], TODAY, limit=("hours", 1), now=t("10:00"))
    assert r.sessions == [] and [w.code for w in r.warnings] == ["too_short"]


# ---- days: the calendar window, inside the student's free hours --------------------------------

def test_two_days_uses_only_today_and_tomorrow_inside_free_hours():
    r = plan_crash(SUBJ, BIG, every_day("18:00", "22:00"), [], TODAY, limit=("days", 2))   # 2 x 240 = 480 min
    assert {s.date for s in r.sessions} == {TODAY, TODAY + timedelta(days=1)}
    assert all(t("18:00") <= s.start and s.end <= t("22:00") for s in r.sessions)
    assert total(r.sessions) == 480 and {s.topic_id for s in r.sessions} == {1, 2, 3, 4}
    assert "overflow" not in [w.code for w in r.warnings]


def test_days_respect_college_hours():
    r = plan_crash(SUBJ, BIG, every_day("18:00", "22:00"), [block(0, "18:00", "20:00"), block(1, "18:00", "20:00")], TODAY, limit=("days", 2))
    assert total(r.sessions) == 240                                     # only 20:00-22:00 on each day is free


def test_seven_days_fits_more_than_two_days():
    two = plan_crash(SUBJ, BIG, every_day(), [], TODAY, limit=("days", 2))
    seven = plan_crash(SUBJ, BIG, every_day(), [], TODAY, limit=("days", 7))
    assert total(seven.sessions) == 720 > total(two.sessions)          # all six 2-hour topics fit in a week
    assert seven.unscheduled_topic_ids == []


def test_no_free_time_in_the_window_is_reported():
    r = plan_crash(SUBJ, BIG, [block(5, "10:00", "12:00")], [], TODAY, limit=("days", 2))    # only Saturdays free
    assert r.sessions == [] and [w.code for w in r.warnings] == ["no_free_time"]


def test_crash_window_reports_capacity():
    _, minutes = crash_window(("days", 3), every_day(), [], TODAY, None)
    assert minutes == 720
    _, minutes = crash_window(("hours", 2), every_day(), [], TODAY, t("09:00"))
    assert minutes == 120


def test_without_a_limit_nothing_changes():
    a = plan_crash(SUBJ, BIG, every_day(), [], TODAY, coverage_percent=70)
    assert min(s.date for s in a.sessions) == TODAY and all(t("18:00") <= s.start for s in a.sessions)
